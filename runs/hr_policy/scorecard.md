# Scorecard - per iteration

Dev = cases the optimizer was allowed to look at. Holdout = never shown to the critic/optimizer (overfitting check).

| Iter | Change | Category | Dev | Holdout | Overall | Decision | Fixed | Regressed | Failures by category |
|---|---|---|---|---|---|---|---|---|---|
| 0 | baseline |  | 86.7% | 80.0% | 85.0% |  |  |  | {'prompt_defect': 3} |
| 1 | rewrote prompt section 'scope_rules' | prompt_defect | 93.3% | 80.0% | 90.0% | accepted | B01 |  | {'prompt_defect': 2} |
| 2 | rewrote prompt section 'grounding_rules' | prompt_defect | 93.3% | 80.0% | 90.0% | reverted |  |  | {'prompt_defect': 2} |
