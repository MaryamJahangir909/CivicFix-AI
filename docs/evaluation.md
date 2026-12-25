# Civnava evaluation audit

The author supplied CivicFix_AI_Model.ipynb separately. Cell numbers here start at zero. This review checked saved code and outputs, including the arithmetic of the final confusion matrix. It did not re-fetch the records, fit a replacement model or establish the performance of the running service.

## Which model was evaluated?

The notebook has two collection and training sequences. The first exports a four-field grouped model in cell 41. The second fits several candidate pipelines. The four-field comparison model called “Baseline” in cell 49 is a fresh fit, distinct from the earlier baseline artifact. Cell 56 refits a four-field class-balanced logistic regression on all 47,661 retained rows and reports a 100,162-byte export. That size and architecture are consistent with the active artifact. The notebook recorded no artifact hash.

## How the second sample was collected

Cell 45 queries [NYC Open Data, dataset erm2-nwe9](https://data.cityofnewyork.us/resource/erm2-nwe9.json) separately for each month of 2024 and 2025. It requires category, descriptor and agency and takes up to 2,000 records ordered by descending creation time. This selects the latest eligible records of each month. Time of day, weekday and month-end events can therefore dominate. No stable secondary sort key or service request ID was selected. Exact deduplication across the 11 selected columns may combine separate requests.

The saved extract has 47,686 distinct rows. Cell 47 trims and normalizes text, then excludes agencies with fewer than 100 records across the full period. This removes 25 rows from DOE, OOS and OTI. The remaining 12 classes include 31,413 NYPD assignments (65.91%). Location type is missing in 4,166 records (8.74%). The full-period class filter uses future label counts. A prospective test should define supported classes on training data and count unsupported test labels explicitly.

## What the saved outputs support

| Experiment | Scored rows | Historical label agreement | Macro F1 |
| --- | ---: | ---: | ---: |
| Four fields, grouped by nine (cell 49) | 9,442 | 99.14% | 0.9607 |
| Nine fields, same groups (cell 49) | 9,442 | 99.12% | 0.9607 |
| Four fields, chronological, excluding encampments (cells 54–55) | 9,476 | 99.96% | 0.9992 |

The additional fields were ZIP, address type, community board, submission channel and park borough. They supplied no clear gain here. Grouping by nine fields prevents identical nine-field records crossing the split. Identical four-field inputs can still recur across groups. Measure that overlap before claiming generalization to unseen combinations. The earlier experiment in cell 8 grouped on the four inputs themselves using a different extract.

In the later grouped error audit (cells 50–52), the refitted four-field candidate predicted DHS for all 97 encampments. Historical assignments were 27 DHS and 70 NYPD. This supports requiring staff review. Neither label establishes the best response.

The chronological model trained through August 31, 2025 at 21:51:44. The test started five seconds later and ended December 31. Of 9,533 later rows, 57 encampments were set aside, leaving 99.40% coverage. The diagonal of the saved matrix sums to 9,472 of 9,476. Recalculation from that matrix gives 99.96% agreement, 99.96% balanced accuracy and 0.9992 macro F1. Three NYPD labels and one DEP label differed from the predictions. The four errors disappear in a report rounded to two decimal places.

These results measure agreement with recorded agencies. The final refit included these test rows. Policy 2 also withholds missing or unsupported locations and unknown categories. Its coverage, error rate and workload cannot be inferred from the encampment-only exclusion.

## Before selecting a threshold

Cell 38 keeps the original label when the DHS score falls below the cutoff. An existing DHS prediction therefore stays DHS even below the cutoff. This experiment cannot establish a review threshold. Cells 15, 23, 24 and 26 also contain saved execution errors. Use fresh preprocessing pipelines per fit and rerun in a clean environment.

1. Recover the frozen extract if available. Preserve a checksum, software versions and a collection manifest. Keep raw data out of Git.
2. Compare a training-only category lookup, four-field model and nine-field model on identical chronological splits. Check whether each field was available before assignment. Measure seen and unseen input combinations separately.
3. On validation data, check score calibration and explicitly withhold low-scoring suggestions. Report coverage, error among suggested cases, review counts and per-agency and borough results. Include missing locations and optional descriptors.
4. Freeze the policy and assess it on an untouched later period outside the final fit. A separate set of staff-adjudicated outcomes is needed to assess routing quality beyond historical agreement.

No additional dataset is needed for the first comparison. The current sample lacks narratives, urgency labels and verified duplicate links. Adding unrelated text labels would not validate those tasks.
