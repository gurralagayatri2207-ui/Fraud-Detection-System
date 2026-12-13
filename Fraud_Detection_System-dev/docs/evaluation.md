# Audit and evaluation · 13 December 2026

## Findings and changes

- The original trainer already separated dates, learned category frequencies on train only, compared seven candidates and computed average precision, ROC-AUC, confusion counts, cost and TreeSHAP. Lifetime counters included same-time peers while the rolling window excluded them. Both now use strictly earlier timestamps. Training rejects duplicate identifiers, missing values, invalid labels, overlapping partitions and single-class windows.
- The archive validator passed 1,296,675 train-file and 555,719 test-file rows. Both unix_time columns disagree with calendar timestamps. Features and split boundaries use the calendar field. The archive SHA-256 was 4e32829b9ba5a6b17af707c513c15204011044df0e8971e431cedca3d8c0a8a1.
- The original global category importance summed absolute values before grouping. The new calculation sums signed one-hot contributions per row first. Previously historical cases could be explained with a newer model. Version mismatches now suppress those explanations.
- PSI dropped missing values. The API now tracks a missing bin and separates current-version API and replay traffic. Some overview counts mixed simulator and replay rows. Overview now filters cases, latency, totals, risk and alerts by source.
- Existing authentication, SQLite cases and replay were functional. Manual simulation scored genuine model outputs. Kafka and Redis were unconfigured. No generated dashboard metric stream was found. The fixed SHAP sample caption and silent refresh failures were misleading. The UI now reads sample sizes from reports and surfaces refresh errors.
- The original project had backend tests, no frontend test command and an empty nested workflow placeholder. CI now lives at the Git root.

## Measured sample

Low host memory limited this run to card hash modulo 10 equal to zero using the locked pandas version. The 155,899 selected events include 77,630 training rows (514 frauds before January 2020), 31,418 validation rows (120 frauds in the remaining training file) and 46,851 publisher test rows (164 frauds). This evaluates later activity including returning cards. Generalization to new cards and full-population performance remain unmeasured.

Run lgbm-20261213-050301-427172 used seed 42. LightGBM validation early stopping used binary log loss with patience 50. The compact candidate used 31 leaves and 168 iterations. Selection used highest validation average precision among LightGBM variants. The validation cutoff minimized $10 per alert plus missed fraud amount among thresholds that flag at least one validation event.

| Candidate | Validation average precision |
| --- | ---: |
| Prior | 0.0038 |
| Weighted logistic | 0.3432 |
| Weighted tree | 0.6249 |
| Weighted forest | 0.9008 |
| LightGBM | 0.9392 |
| Weighted LightGBM | 0.9395 |
| Compact LightGBM | 0.9477 |
| Isolation Forest | 0.2153 |

Test ROC-AUC was **0.998717** and PR-AUC (average precision) was **0.902745**. Secondary cutoffs below are diagnostics only.

| Threshold | Alerts | Precision | Recall | F1 |
| ---: | ---: | ---: | ---: | ---: |
| 0.02454945 (selected) | 224 | 0.6518 | 0.8902 | 0.7526 |
| 0.50 | 132 | 0.9318 | 0.7500 | 0.8311 |
| 0.90 | 101 | 0.9703 | 0.5976 | 0.7396 |

At the selected cutoff there were 146 true positives, 78 false positives, 18 false negatives and 46,609 true negatives. Missed fraud totaled $3,625.81. Online shopping contributed 25 false alerts. Two missed in-person shopping frauds accounted for $1,564.02. Review those cohorts on a future validation window before changing the policy.

Mean absolute grouped SHAP values on 20,000 validation rows were highest for night-time (0.55641), amount (0.44877) and previous 24-hour spend (0.40618), in log-odds units. These are associations. Age and gender remain model inputs and require fairness and suitability review before any real use.

## Scope

The in-process worker, SQLite queue, version snapshots and run log meet single-host needs. There is no Kafka broker, Redis feature store or MLflow server. Multi-worker delivery, retry deduplication, external history verification, delayed-label recall, independent calibration, time-window stability and load testing remain open. No production deployment was attempted.
