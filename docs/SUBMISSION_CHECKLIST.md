# Final Submission Checklist

| Assignment-letter deliverable | Repository artifact | Status |
| --- | --- | --- |
| Source code | `src/`, `dbt_atmosync/`, `sql/`, `superset/`, `docker-compose.yml` | Complete locally |
| Project documentation | `README.md` and `docs/` | Complete; includes connected-validation evidence |
| Project report | [FINAL_PROJECT_REPORT.md](FINAL_PROJECT_REPORT.md) | Complete and updated with connected execution |
| Presentation (PPT) | `deliverables/AtmoSync_Final_Presentation.pptx` and `scripts/generate_presentation.py` | Complete; regenerate after evidence updates |
| Model evaluation results, if applicable | [EVALUATION_RESULTS.md](EVALUATION_RESULTS.md) | Complete with actual local and connected evidence; no fabricated model metrics |
| Final project demonstration | [FINAL_DEMO_GUIDE.md](FINAL_DEMO_GUIDE.md), local dashboard, connected Superset | Complete for the bounded academic prototype |

Before submitting, run `make test` and `make presentation`. Keep `.env` and `.atmosync/` out of the submission and do not replace the recorded bounded results with production claims.
