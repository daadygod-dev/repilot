"""End-to-end offline pipeline with safe failure and structured events.

The pipeline never raises for expected bad input, never reports success when a
required stage failed, and never exports a Packet Tracer file in this phase.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from time import perf_counter

from .canonical import sha256_json
from .catalogue import DeviceCatalogue
from .config.capabilities import CapabilityProvider, KnowledgeBaseCapabilities
from .config.generator import ConfigurationGenerator, ConfigurationPlan
from .errors import Finding, PTGenError, Severity
from .exporter.base import ExportRequest, ExportResult, Exporter, PacketTracerExporter
from .ir.loader import IrLoader
from .limits import DEFAULT_LIMITS, Limits
from .observability import EventRecorder, EventStatus, Stage
from .requirements.compiler import Requirements, compile_ir, parse_requirements
from .topology.engine import TopologyEngine
from .topology.model import Topology
from .validation.context import ValidationContext
from .validation.engine import validate
from .validation.report import ValidationReport
from .versions import read_knowledge_base_version, read_target_versions


@dataclass
class PipelineResult:
    generation_id: str
    status: str  # completed | blocked | failed
    requirements: Requirements | None = None
    ir: dict | None = None
    ir_findings: list[Finding] = field(default_factory=list)
    validation: ValidationReport | None = None
    configuration: ConfigurationPlan | None = None
    export: ExportResult | None = None
    errors: list[Finding] = field(default_factory=list)
    events: list[dict] = field(default_factory=list)

    @property
    def ir_sha256(self) -> str | None:
        return sha256_json(self.ir) if self.ir is not None else None

    @property
    def ready_for_export(self) -> bool:
        return (
            self.status == "completed"
            and not self.errors
            and self.export is not None
            and self.export.succeeded
        )

    def to_dict(self) -> dict:
        return {
            "generation_id": self.generation_id,
            "status": self.status,
            "ready_for_export": self.ready_for_export,
            "ir_sha256": self.ir_sha256,
            "requirements": {
                "device_counts": dict(self.requirements.device_counts) if self.requirements else None,
                "subnets": list(self.requirements.subnets) if self.requirements else None,
                "open_questions": len(self.requirements.open_questions) if self.requirements else None,
                "contradictions": len(self.requirements.contradictions) if self.requirements else None,
            } if self.requirements else None,
            "ir_findings": [finding.to_dict() for finding in self.ir_findings],
            "validation": {
                "overall_status": self.validation.overall_status,
                "findings": len(self.validation.findings),
                "skipped_rules": self.validation.skipped,
            } if self.validation else None,
            "configuration": {
                "ok": self.configuration.ok,
                "sections": len(self.configuration.sections),
                "errors": len(self.configuration.errors),
                "warnings": len(self.configuration.warnings),
                "template_versions": dict(self.configuration.template_versions),
                "knowledge_base_version": self.configuration.knowledge_base_version,
            } if self.configuration else None,
            "export": self.export.to_dict() if self.export else None,
            "errors": [finding.to_dict() for finding in self.errors],
            "events": list(self.events),
        }


def run_generation_pipeline(
    text: str,
    *,
    generation_id: str = "GEN-PIPE-001",
    created_at: str | None = None,
    design: dict | None = None,
    entitlements: set[str] | None = None,
    catalogue: DeviceCatalogue | None = None,
    capabilities: CapabilityProvider | None = None,
    exporter: Exporter | None = None,
    limits: Limits = DEFAULT_LIMITS,
    target_versions: set[str] | None = None,
    interface_areas: dict[str, str] | None = None,
    trunk_policies: list | None = None,
    interface_capacities: dict[str, int] | None = None,
    stp_evidence: bool = False,
    ospf_adjacencies: tuple[tuple[str, str], ...] = (),
) -> PipelineResult:
    recorder = EventRecorder(job_id=generation_id)
    errors: list[Finding] = []
    stage = Stage.REQUIREMENTS
    started = perf_counter()

    def finish(stage_name: Stage, status: EventStatus, details: dict | None = None) -> None:
        recorder.emit(stage_name, status, (perf_counter() - started) * 1000, details)

    try:
        requirements = parse_requirements(text, limits)
        finish(Stage.REQUIREMENTS, EventStatus.COMPLETED, {"devices": requirements.device_total, "contradictions": len(requirements.contradictions)})

        stage = Stage.IR_COMPILE
        try:
            kb_version = read_knowledge_base_version().version
        except PTGenError:
            kb_version = None
        ir = compile_ir(
            requirements,
            design=design,
            generation_id=generation_id,
            created_at=created_at,
            knowledge_base_version=kb_version,
        )
        finish(Stage.IR_COMPILE, EventStatus.COMPLETED, {"has_design_override": design is not None})

        stage = Stage.IR_VALIDATION
        loaded = IrLoader(limits=limits).load_object(ir)
        if not loaded.ok:
            errors.extend(loaded.errors)
            finish(Stage.IR_VALIDATION, EventStatus.FAILED, {"errors": len(loaded.errors)})
            return PipelineResult(generation_id, "failed", requirements, ir, loaded.findings, errors=errors, events=recorder.to_dicts())
        finish(Stage.IR_VALIDATION, EventStatus.COMPLETED, {"findings": len(loaded.findings)})

        stage = Stage.TOPOLOGY
        topology = Topology.from_ir(ir)
        assignment = TopologyEngine(topology).assignment_findings()
        errors.extend(finding for finding in assignment if finding.severity is Severity.ERROR)
        finish(Stage.TOPOLOGY, EventStatus.COMPLETED if not errors else EventStatus.FAILED, {"devices": len(topology.devices), "links": len(topology.links)})
        if errors:
            return PipelineResult(generation_id, "failed", requirements, ir, loaded.findings, errors=errors, events=recorder.to_dicts())

        stage = Stage.VALIDATION
        resolved_catalogue = catalogue if catalogue is not None else DeviceCatalogue.load()
        versions = target_versions if target_versions is not None else read_target_versions()
        report = validate(
            ValidationContext.from_ir(
                ir,
                catalogue=resolved_catalogue,
                entitlements=entitlements,
                target_versions=versions,
                interface_areas=interface_areas,
                trunk_policies=trunk_policies,
                interface_capacities=interface_capacities,
                stp_evidence=stp_evidence,
                ospf_adjacencies=ospf_adjacencies,
            )
        )
        finish(Stage.VALIDATION, EventStatus.COMPLETED, {"overall_status": report.overall_status, "findings": len(report.findings)})

        stage = Stage.CONFIGURATION
        plan = ConfigurationGenerator(capabilities or KnowledgeBaseCapabilities()).generate(ir)
        finish(Stage.CONFIGURATION, EventStatus.COMPLETED if plan.ok else EventStatus.BLOCKED, {"errors": len(plan.errors), "warnings": len(plan.warnings)})

        stage = Stage.EXPORT
        output_format = (ir.get("target") or {}).get("output_formats", ["pkt"])[0]
        export = (exporter or PacketTracerExporter()).export(ExportRequest(ir, output_format, generation_id))
        finish(Stage.EXPORT, EventStatus.COMPLETED if export.succeeded else EventStatus.BLOCKED, {"status": export.status.value, "code": export.code})

        blocked = not report.ok or not plan.ok or not export.succeeded
        status = "completed" if not blocked else "blocked"
        return PipelineResult(
            generation_id,
            status,
            requirements,
            ir,
            loaded.findings,
            validation=report,
            configuration=plan,
            export=export,
            errors=errors,
            events=recorder.to_dicts(),
        )
    except PTGenError as exc:
        errors.append(exc.finding)
        finish(stage, EventStatus.FAILED, {"code": exc.code})
        return PipelineResult(generation_id, "failed", errors=errors, events=recorder.to_dicts())
    except Exception as exc:  # noqa: BLE001 - safe failure boundary
        finding = Finding(
            "PIPELINE_UNEXPECTED",
            Severity.ERROR,
            f"Unexpected failure in stage {stage.value}: {type(exc).__name__}",
            details={"stage": stage.value, "exception": type(exc).__name__},
        )
        errors.append(finding)
        finish(stage, EventStatus.FAILED, {"code": finding.code})
        return PipelineResult(generation_id, "failed", errors=errors, events=recorder.to_dicts())
