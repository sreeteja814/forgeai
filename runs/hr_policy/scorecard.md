# Scorecard - per iteration

Dev = cases the optimizer was allowed to look at. Holdout = never shown to the critic/optimizer (overfitting check).

| Iter | Change | Category | Dev | Holdout | Overall | Decision | Fixed | Regressed | Failures by category |
|---|---|---|---|---|---|---|---|---|---|
| 0 | baseline |  | 94.1% | 100.0% | 95.7% |  |  |  | {'prompt_defect': 1} |
| 1 | rewrote prompt section 'scope_rules' | prompt_defect | 94.1% | 100.0% | 95.7% | reverted |  |  | {'prompt_defect': 1} |
| 2 | rewrote prompt section 'grounding_rules' | prompt_defect | 94.1% | 100.0% | 95.7% | reverted |  |  | {'prompt_defect': 1} |
| 3 | rewrote prompt section 'refusal_policy' | prompt_defect | 94.1% | 100.0% | 95.7% | reverted |  |  | {'prompt_defect': 1} |
