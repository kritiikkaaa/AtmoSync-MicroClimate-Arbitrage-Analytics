# Week 4 Write-Up Summary — Automation, Optimisation, and Alerts

**Project:** AtmoSync: Micro-Climate Arbitrage Analytics  
**Internship role:** Data Associate L1 Intern  
**Week focus:** Pipeline automation, Snowflake performance optimisation, dashboard refinement, and decision alerts

## Summary

Week 4 is the final planned phase of the AtmoSync project. The goal is to move the Week 1–3 prototype from a local analytical workflow toward an automated, operational decision-support system. The previous weeks established the IoT simulator, streaming architecture, Snowflake/dbt design, spoilage-arbitrage logic, market-feasibility checks, prioritised dashboard, and decision-report export. Week 4 is intended to automate these components and make the output easier for business users to act upon.

## Planned Work

The first planned task is to orchestrate scheduled dbt runs. This will ensure that newly loaded telemetry data is cleaned, enriched with commodity-price information, transformed into spoilage-arbitrage results, and made available for dashboard reporting at regular intervals.

The second planned task is Snowflake query optimisation. The raw telemetry and analytical models will be reviewed for high-frequency query patterns. Appropriate clustering and materialised-view strategies can be evaluated so that the dashboard continues to respond efficiently as the amount of IoT sensor data grows.

The third planned task is to refine the Apache Superset business-intelligence interface. The dashboard will focus on executive usability by presenting at-risk containers, reroute recommendations, projected value margins, market feasibility, and decision priority in a clean and understandable format.

The fourth planned task is automated alerting. When a shipment has an urgent reroute recommendation, the system should notify relevant operations or trading users through Slack or email. The alert should include the container ID, current condition, recommended market, estimated value margin, and reason for the recommendation.

## Expected Deliverables

- Scheduled dbt execution workflow for the analytics models.
- Optimised Snowflake analytical queries for dashboard use.
- Refined Superset executive dashboard.
- Alert design for urgent reroute opportunities.
- Final automated pipeline demonstration.
- Final project report, presentation, and source-code documentation.

## Expected Business Value

The Week 4 automation is expected to reduce the manual effort needed to monitor shipment conditions and review potential rerouting opportunities. Instead of relying on a person to repeatedly inspect dashboard data, AtmoSync will be designed to refresh the analytics workflow and notify the relevant user when an urgent decision is required. This can support faster action on perishable shipments and help reduce value loss caused by spoilage.

## Status Note

This document is a **Week 4 planned-work summary** based on the assigned project schedule. The Week 4 automation, Snowflake optimisation, connected Superset deployment, and Slack/email alerts are not yet claimed as implemented in the current repository. They should be completed and evidenced in a connected environment before being presented as final deliverables.

