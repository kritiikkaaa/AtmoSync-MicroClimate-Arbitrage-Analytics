# AtmoSync: Micro-Climate Arbitrage Analytics — Final Project Report

## Project Overview
End-to-end cold-chain telemetry and micro-climate arbitrage analytics pipeline designed to detect perishable cargo spoilage exposure early and recommend profitable secondary market reroutes.

## Key Outcomes (Weeks 1–4)
- **Telemetry Coverage:** 135 sensor readings across 3 refrigerated containers (`CONT-A-AVO-001`, `CONT-B-AVO-002`, `CONT-C-MNG-003`).
- **Anomaly & Threshold Detection:** Identified **54 at-risk readings** breaching commodity thermal limits (7°C for Avocado, 10°C for Mango).
- **Highest-Impact Arbitrage Decision:** Rerouting `CONT-A-AVO-001` from Bengaluru to **Pune** reduces transit time by **14.0 hours** and protects **₹59.63/kg** in recoverable value despite a **62.7% spoilage risk**.
- **Automated Alerting:** Implemented rule-based severity alerts (`CRITICAL_ALERT`, `WARNING_ALERT`, `NORMAL`) exported to `week4_automated_alerts.json`.

## Automated Alert Log Summary
| severity       | container_id   | action          | message                                                                                                                 |
|:---------------|:---------------|:----------------|:------------------------------------------------------------------------------------------------------------------------|
| CRITICAL_ALERT | CONT-A-AVO-001 | REROUTE         | URGENT REROUTE: CONT-A-AVO-001 (Avocado) spoilage risk at 62.7%. Divert to Pune to protect ₹59.63/kg and save 14.0 hrs. |
| WARNING_ALERT  | CONT-C-MNG-003 | MONITOR CLOSELY | WATCHLIST: CONT-C-MNG-003 (Mango) approaching threshold (Risk: 37.9%). Maintain route to Delhi with active monitoring.  |
| NORMAL         | CONT-B-AVO-002 | CONTINUE ROUTE  | STABLE: CONT-B-AVO-002 (Avocado) within safe temperature bounds.                                                        |
