# Week 3 Write-Up — Spoilage Arbitrage and Final Local Review Prototype

## Goal

Week 3 extended baseline monitoring into an explainable spoilage-arbitrage prototype. The goal was to estimate the effect of micro-climate exposure, compare market options, and present a safe review decision rather than automatically executing a route change.

## Work completed

### Days 1–5: spoilage and arbitrage model

- Added commodity shelf-life, temperature, and humidity rules.
- Calculated temperature degree-hours, humidity exposure, shelf-life loss, remaining shelf life, and current quality.
- Evaluated primary and secondary markets using travel time, projected quality at arrival, market price, and handling cost.
- Added a shelf-life feasibility guardrail and explicit **Continue**, **Reroute**, and **Escalate** outcomes.

### Days 6–10: scenario review and policy controls

- Added a bounded +0°C to +5°C temperature stress test.
- Compared the selected scenario with a separately recomputed baseline.
- Added local telemetry readiness checks for required fields, coverage, and per-container cadence.
- Added decision and scenario-comparison CSV exports.
- Added non-executing review playbooks.
- Added bounded reroute-gain and shelf-life-buffer controls.

### Days 11–14: auditable final handoff

- Added a reproducibility manifest with simulator seed, event count, cadence, scenario, policy, and a configuration fingerprint.
- Added a decision guardrail trace that shows freshness and value checks for each outcome.
- Added a JSON review-evidence package that bundles the local dashboard snapshot, manifest, decision rows, readiness, guardrails, playbook, and baseline comparison.
- Added final evaluator checklist and submission documentation.

## Demonstrated result

Under the default local configuration, Container A's shorter route to Pune retains more projected value and passes the freshness/value guards, so it is recommended for reroute. Increasing the reroute threshold to ₹10/kg retains the primary market because the value gain no longer meets policy. Applying +4°C stress makes the avocado options fail freshness and changes the result to manual escalation.

## Why this work was needed

The Week 3 work converts sensor readings into a reviewable commercial decision. It makes the assumptions visible, demonstrates sensitivity to temperature and policy changes, and prevents the prototype from selecting a market automatically when the freshness guardrail fails.

## Scope note

All Week 3 values are based on deterministic local telemetry and mock market inputs. They are suitable for demonstration and model review, not for food-safety certification, live trading, or logistics execution.
