# NYC 311 sample audit

[Model card](model-card.md) · [Earlier notebook evaluation](evaluation.md)

The two supplied CSVs passed the sampling checks. No new model was trained. Results below describe the sample, not the complete NYC 311 population or a local service in Pakistan.

![Monthly heating share, agency mix and missing location by borough](sample.svg)

## Collection and checks

The plan lists 7,113,357 eligible requests across 731 days. The collection code filters on a non-null category, agency and request ID. Within each month, quotas follow daily volume, rounding down and assigning the remainder by largest fractional part. Each day's rows were ordered by request ID and sampled with seed 42 plus the date ordinal. Daily samples range from 93 to 297 rows.

The audit recalculated every allocation, checked all 24 months of 5,000 records each and found 120,000 distinct nonempty IDs. All dates fell in 2024–25. The result verifies counts, not the precise random draws or the upstream population. Equal monthly quotas give low-volume months more weight per eligible request. For population estimates, use daily population divided by daily sample size as the design weight, subject to the source counts and random sampling assumptions.

## What matters for routing

- Normalizing case and whitespace yields 179 categories from 181 spellings. Elevator and Plumbing each appear in two cases. Illegal parking (18,403), residential noise (14,082) and heat/hot water (9,830) lead the sample. Across both years, December had 1,993 heat reports per 10,000 sampled requests versus 96 in July.
- There are 15 recorded agencies. NYPD accounts for 55,147 requests (45.96%). DOE, OOS and OTI have only 38, 13 and 4 rows. Retain these in coverage calculations even if the model cannot suggest them.
- Location type is blank on 14,231 rows (11.86%), including all 3,566 DOB rows, 6,400 of 6,458 DEP rows and all 13 OOS rows. Dropping blanks removes whole classes. The rate varies from 8.28% in the Bronx to 20.78% on Staten Island. Investigate category mix before interpreting the gap.
- All 766 blank descriptors belong to DHS and the Homeless Person Assistance category. Preserve the 2,473 literal N/A descriptors separately from blanks. Check which fields are recorded before assignment. An agency-specific missing field could reveal a workflow detail unavailable to a resident.
- Six categories have multiple historical agency labels. With category, descriptor, location type and borough together, 24 of 3,833 distinct combinations have conflicting labels. Their 1,547 records comprise 1,527 encampments and 20 highway conditions. Keep all 1,539 encampments under review, including those without observed conflicts. Their historical labels split between NYPD (1,096) and DHS (443). Investigate highway cases before changing policy.

## Estimated review workload

Applying the policy 2 input checks in priority order using the portal vocabulary yields the following mutually exclusive groups. The calculation assumes a healthy model. It does not execute inference or measure accuracy.

| First matching rule | Rows |
| --- | ---: |
| Encampment | 1,539 |
| Unrecognized category | 140 |
| Missing location type or missing/unspecified borough | 14,271 |
| Other unsupported location | 53 |
| Eligible for a suggestion | 103,997 |

That implies 16,003 reviews (13.34%) on historical inputs. The portal requires location choices, so this is a planning scenario for imported records. Monitor review burden by agency and borough before changing the rules.

## Next experiment

Use the first 18 months for training (90,000), July–September 2025 for validation (15,000) and October–December for retrospective testing (15,000). The two later sets have 14,747 and 14,752 rows respectively with four-field combinations already present in training. Repetition is plausible in real operations. Report both familiar and new combinations separately and add a grouped stress test. Keep the 12 final-quarter rows with agency labels absent from training in the denominator.

Fit all preprocessing on training rows only. Compare a category-majority lookup with balanced and unweighted logistic regression. Test a category-only baseline and remove descriptor and location in separate trials to quantify dependence on unavailable inputs. Exclude IDs, target, date and channel from the first feature set. Tune review cutoffs on validation data only after checking calibration. Report macro F1, per-agency recall, suggestion coverage and error among suggestions by borough and month.

The existing deployed model was fitted on a different 2024–25 sample that may overlap this period. Do not use the final quarter as an independent benchmark for that artifact. The sample has already been explored. Reserve later unseen data for a prospective comparison.

## Reproduce locally

Run from the repository root with the Python environment active. Adjust the paths if the files are elsewhere. The script reads both files and prints aggregate checks. Keep CSVs and ZIP backups outside Git.

```bash
python -m scripts.audit_sample ~/Downloads/Civnava_NYC311_2024_2025.csv ~/Downloads/Civnava_Sampling_Plan_2024_2025.csv
```

| Input | SHA-256 |
| --- | --- |
| Sample | `15049ad3771042250e4b82005af6b8839e7808eb82f7cf28b0fc501a0f605ec9` |
| Plan | `20741d881898ccf31aad11ef76b1fc12026523ac52114351caabc8f3bb80537b` |
