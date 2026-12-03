# Week 3, Day 5 — Controlled Temperature Stress Test

## Day 5 objective

After producing a ranked decision and downloadable report, the next question is how sensitive that decision is to a warmer container condition. Day 5 adds a controlled what-if scenario to the local dashboard so the group can demonstrate this safely and transparently.

## What was added

| Component | Day 5 implementation |
| --- | --- |
| Scenario control | A dashboard slider selects a uniform `+0°C` to `+5°C` temperature offset. |
| Bounded input | The server rejects offsets outside this range. |
| Recalculation | The selected offset is applied only to a fresh local synthetic snapshot, then risk, shelf life, market feasibility, priority, and recommendation are recalculated. If no configured market has the required shelf-life buffer, the result is `ESCALATE` for manual intervention rather than an unsafe automatic route. |
| Baseline protection | The original simulator events are copied before adjustment, so the baseline result remains unchanged. |
| Report consistency | The CSV download sends the selected offset, records `temperature_offset_c`, and contains the same scenario-specific ranked decisions that are on screen. |
| Automated tests | Tests confirm that a warmer scenario increases calculated temperature exposure and that an unsafe offset is rejected. |

## How to demonstrate it

1. Run `make dashboard` and open `http://localhost:8000`.
2. Point out the **Temperature stress test** panel and the initial **Baseline scenario** state.
3. Move the slider to `+4°C` and click **Apply stress test**.
4. Show that the telemetry chart, at-risk count, decision queue, feasibility explorer, and top-priority card refresh from the selected synthetic scenario. At `+4°C`, the prototype reaches an `ESCALATE` result because no configured market retains the required two-hour shelf-life buffer.
5. Click **Download decision report (CSV)** if an evaluator asks for an auditable scenario record.
6. Click **Reset baseline** to return to the original local simulation.

## What to say

> “This is a controlled sensitivity test, not a forecast. We apply a bounded temperature offset only to the local synthetic snapshot and recompute the same spoilage and market-decision logic. If no configured market is still safe, the model escalates it for manual intervention instead of making an unsafe automatic route choice. Reset returns to the unmodified baseline.”

## Scope note

This is a local presentation feature. It does not claim a live Kafka, Snowflake, dbt, or Superset connection, and it does not make a production reroute decision. Before operational use, the temperature ranges and spoilage assumptions would need validation with approved historical sensor and commodity data.
