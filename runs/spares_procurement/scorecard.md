# Scorecard - per iteration

Dev = cases the optimizer was allowed to look at. Holdout = never shown to the critic/optimizer (overfitting check).

| Iter | Change | Category | Dev | Holdout | Overall | Decision | Fixed | Regressed | Failures by category |
|---|---|---|---|---|---|---|---|---|---|
| 0 | baseline |  | 88.2% | 100.0% | 91.7% |  |  |  | {'prompt_defect': 2} |
| 1 | rewrote prompt section 'scope_rules' | prompt_defect | 88.2% | 100.0% | 91.7% | reverted |  |  | {'prompt_defect': 2} |
| 2 | rewrote prompt section 'grounding_rules' | prompt_defect | 88.2% | 100.0% | 91.7% |  |  |  | {'prompt_defect': 2} |
