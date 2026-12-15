---
name: packet-tracer-requirements-analysis
description: Convert a user's network description into a complete, unambiguous, Packet Tracer-scoped requirements object. Use before topology design.
---

# Skill: Requirements analysis

## Objective
Translate natural language into structured network requirements without silently inventing missing facts.

## Required inputs
- User's original request.
- Product scope: Packet Tracer only.
- Target Packet Tracer version, if known.
- Any explicit constraints: device count, sites, VLANs, addressing, routing, services, security, output format.

## Procedure
1. Extract explicit requirements and preserve the user's terminology.
2. Separate requirements into `must`, `should`, and `optional`.
3. Identify missing information that changes topology, addressing, device choice, or feature compatibility.
4. Ask concise clarification questions for blocking unknowns. Do not guess device models, interface counts, routing protocols, or assessment requirements.
5. Identify requested features that may be unsupported or unverified in Packet Tracer.
6. Produce a requirements object conforming to `schemas/network-request.schema.json`.
7. Include assumptions only when they are low-risk, clearly labeled, and accepted by the user or product policy.

## Output requirements
- Valid JSON only when called by the application.
- Include `open_questions`, `assumptions`, and `compatibility_constraints`.
- Every requested feature must have a source/evidence status or be marked `unknown`.
- Never claim a `.pkt` or `.pka` file has been generated at this stage.

## Failure conditions
- Essential information is missing and cannot be safely defaulted.
- User asks for a real-world deployment while the current product scope is Packet Tracer-only.
- Requested feature has no verified or documented Packet Tracer support.

## Acceptance tests
- Missing VLAN count is surfaced if it changes the design.
- Explicit device counts are preserved exactly.
- User-requested output format is not silently changed.
- Unsupported scope is flagged rather than reinterpreted.
