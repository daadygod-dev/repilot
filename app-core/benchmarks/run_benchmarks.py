#!/usr/bin/env python3
"""Offline performance benchmark for the ptgen core.

Not part of the unit test suite; machine-dependent. Run from app-core:

    python benchmarks/run_benchmarks.py --json benchmarks/results.json --markdown benchmarks/results.md
"""
from __future__ import annotations

import argparse
import json
import platform
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from ptgen.config.capabilities import KnowledgeBaseCapabilities  # noqa: E402
from ptgen.config.generator import ConfigurationGenerator  # noqa: E402
from ptgen.ir.loader import IrLoader  # noqa: E402
from ptgen.networking.addressing import detect_overlaps  # noqa: E402
from ptgen.networking.vlsm import SubnetRequest, allocate_vlsm  # noqa: E402
from ptgen.topology.engine import TopologyEngine  # noqa: E402
from ptgen.topology.model import Topology  # noqa: E402
from ptgen.validation.context import ValidationContext  # noqa: E402
from ptgen.validation.engine import validate  # noqa: E402

SIZES = (10, 50, 100, 250, 500, 1000)
REPEATS = 3


def build_ir(count: int) -> dict:
    devices = []
    links = []
    segments = []
    addressing = []
    core_interfaces = []
    for index in range(count - 1):
        prefix = f"10.{index // 256}.{index % 256}.0/30"
        core_if = f"CORE-G0/{index}"
        leaf_if = f"D{index}-G0/0"
        core_interfaces.append(
            {
                "id": core_if,
                "name": f"G0/{index}",
                "media": "copper",
                "mode": "routed",
                "ipv4": {"address": f"10.{index // 256}.{index % 256}.1", "prefix_length": 30},
                "vlan_id": None,
                "connected_link_id": f"L{index}",
                "module_id": None,
                "compatibility_status": "unknown",
            }
        )
        devices.append(
            {
                "id": f"D{index}",
                "site_id": None,
                "catalogue_id": "PT-SWITCH-GENERIC",
                "display_name": f"SW{index}",
                "role": "switch",
                "model_name": None,
                "interfaces": [
                    {
                        "id": leaf_if,
                        "name": "G0/0",
                        "media": "copper",
                        "mode": "routed",
                        "ipv4": {"address": f"10.{index // 256}.{index % 256}.2", "prefix_length": 30},
                        "vlan_id": None,
                        "connected_link_id": f"L{index}",
                        "module_id": None,
                        "compatibility_status": "unknown",
                    }
                ],
            }
        )
        links.append(
            {
                "id": f"L{index}",
                "a_device": "CORE",
                "a_interface": core_if,
                "b_device": f"D{index}",
                "b_interface": leaf_if,
                "media": "copper",
                "link_type": "ethernet",
            }
        )
        segments.append(
            {
                "id": f"S{index}",
                "name": f"seg-{index}",
                "kind": "subnet",
                "vlan_id": None,
                "ipv4_prefix": prefix,
                "ipv4_gateway": None,
            }
        )
        addressing.append(
            {
                "segment_id": f"S{index}",
                "prefix": prefix,
                "gateway": None,
                "dhcp_range": None,
                "exclusions": [],
            }
        )
    devices.insert(
        0,
        {
            "id": "CORE",
            "site_id": None,
            "catalogue_id": "PT-ROUTER-GENERIC",
            "display_name": "CORE",
            "role": "router",
            "model_name": None,
            "interfaces": core_interfaces,
        },
    )
    return {
        "ir_version": "1.0",
        "generation_id": f"GEN-BENCH-{count}",
        "target": {"packet_tracer_version": "9.0.1", "output_formats": ["pkt"], "compatibility_profile_id": "CP-9.0.1"},
        "request": {"request_id": f"REQ-{count}", "requirements_ref": f"REQ-OBJ-{count}", "assumptions": [], "open_questions": []},
        "sites": [],
        "devices": devices,
        "links": links,
        "segments": segments,
        "addressing": {"ipv4_networks": addressing},
        "services": {"dhcp_pools": [], "nat_rules": [], "acls": [], "routing": {"static_routes": [], "ospf_processes": []}, "wireless": []},
        "validation": {"report_id": f"VAL-{count}", "status": "pass_with_warnings", "blocking_rule_ids": [], "findings_count": 0},
        "commercial": {"entitlement_decision_id": "ENTDEC-BENCH", "credit_reservation_id": None},
        "provenance": {"created_at": "2026-12-15T00:00:00Z", "generator": "benchmark", "source_llm_provider": None, "notes": []},
    }


def measure(function, repeats: int = REPEATS) -> tuple[float, float]:
    times = []
    peaks = []
    for _ in range(repeats):
        tracemalloc.start()
        started = time.perf_counter()
        function()
        times.append(time.perf_counter() - started)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peaks.append(peak)
    return statistics.median(times) * 1000, statistics.median(peaks) / 1024


def run_size(count: int) -> dict:
    ir = build_ir(count)
    text = json.dumps(ir)
    loader = IrLoader()
    capabilities = KnowledgeBaseCapabilities()
    versions = {"9.0.1"}

    stages = {
        "json_parse": lambda: json.loads(text),
        "ir_validation": lambda: loader.load_object(ir),
        "topology": lambda: (
            Topology.from_ir(ir),
            TopologyEngine(Topology.from_ir(ir)).assignment_findings(),
            TopologyEngine(Topology.from_ir(ir)).layer2_cycles(),
        ),
        "network_calculation": lambda: (
            allocate_vlsm("10.0.0.0/8", [SubnetRequest(f"n{i}", 10 + i % 50) for i in range(count)]),
            detect_overlaps([(f"S{i}", f"10.{i // 256}.{i % 256}.0/30") for i in range(count - 1)]),
        ),
        "configuration_planning": lambda: ConfigurationGenerator(capabilities).generate(ir),
        "validation": lambda: validate(
            ValidationContext.from_ir(ir, entitlements={"pkt_generation"}, target_versions=versions)
        ),
    }
    results = {}
    for name, function in stages.items():
        milliseconds, peak_kib = measure(function)
        results[name] = {"median_ms": round(milliseconds, 3), "peak_kib": round(peak_kib, 1)}
        print(f"{count:5d} {name:24s} {milliseconds:9.3f} ms {peak_kib:10.1f} KiB", flush=True)
    return {"devices": count, "ir_bytes": len(text.encode("utf-8")), "stages": results}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", help="write JSON results")
    parser.add_argument("--markdown", help="write a Markdown table")
    parser.add_argument("--sizes", default=",".join(str(size) for size in SIZES))
    args = parser.parse_args()
    sizes = [int(value) for value in args.sizes.split(",") if value.strip()]

    environment = {
        "python": sys.version.split()[0],
        "platform": f"{platform.system()} {platform.release()}",
        "processor": platform.processor() or platform.machine(),
        "repeats": REPEATS,
        "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }
    print(f"Environment: {environment}")
    results = {"environment": environment, "sizes": [run_size(size) for size in sizes]}

    if args.json:
        Path(args.json).write_text(json.dumps(results, indent=2), encoding="utf-8")
    if args.markdown:
        lines = [
            "# Benchmark results",
            "",
            f"- Measured: {environment['measured_at']}",
            f"- Python {environment['python']} on {environment['platform']}",
            f"- Processor: {environment['processor']}",
            f"- Median of {REPEATS} runs; memory is tracemalloc peak.",
            "",
            "| Devices | IR bytes | Stage | Median ms | Peak KiB |",
            "|---:|---:|---|---:|---:|",
        ]
        for size in results["sizes"]:
            for stage, values in size["stages"].items():
                lines.append(f"| {size['devices']} | {size['ir_bytes']} | {stage} | {values['median_ms']} | {values['peak_kib']} |")
        Path(args.markdown).write_text("\n".join(lines) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
