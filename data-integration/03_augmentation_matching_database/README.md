# COMP5339 Assignment 1 — Part C

This is the submission package. It contains the immutable processed TfNSW charger input, one consolidated external evidence input, the executable matching/database notebook, and final outputs.

## Final result

- 1,958 processed TfNSW charger observations, including 433 DC observations at 430 distinct exact-coordinate DC location proxies.
- 225 accepted augmented exact-coordinate locations.
- The official reproducible metric is 225/430 = 52.33% exact-coordinate location-proxy coverage. Record coverage is 225/433 = 51.96%.
- Every accepted match adds at least one populated attribute not already present in its corresponding processed TfNSW observation.
- 29 BP matches add official host-site opening hours only; those hours are not charger live status. Hardware fields remain null for those records.

## Inputs and provenance

`person_a_ev_sa4.csv` is the frozen processed charger dataset retained under its original filename. Its SHA-256 is asserted by the notebook. It is not edited.

`external_augmentation_input.csv` is the only external data input. It contains the final 465 unique external sites after reviewed duplicate-description consolidation. Each row retains the external source and ID, source URL, retrieval time, coordinates, address/postcode/operator, plug/current types, power, pricing, equipment count, status, raw-response hash where available, transformation notes, consolidated former IDs, and any record-specific review decision. It combines the supplied OCM snapshot with official Evie, Ampol, Exploren and BP evidence. The detailed raw web cache is preserved outside this package in the sibling working archive.

## Matching methodology

The notebook applies the validated method unchanged: text normalisation; candidates within 1 km; distance/postcode/operator/address/name/DC scoring; status, DC and postcode eligibility; ranking without postcode conflict first, then score, distance and ID. Automatic acceptance requires no postcode conflict and either address similarity at least 0.85 or a point within 100 m with operator and postcode support. A supported alternative within the existing 10-point band is deferred. Fourteen documented record-specific evidence decisions are carried in the consolidated input, with two additional notebook-level QA rejections applied during validation. These case-specific reviews do not alter the general matching rule.

A match is published only if its external record adds a meaningful source-relative attribute. IDs, coordinates and repeated operator names alone do not qualify. Provider counts retain their documented semantics: Ampol charging bays, Exploren charger units, Evie physical-reference units, and provider-specific OCM counts.

## Run

Python 3.11+ is required. The final independent test used a clean Python 3.14 environment.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m jupyter nbconvert --to notebook --execute --inplace part_c_matching_validation_duckdb.ipynb --ExecutePreprocessor.kernel_name=python3 --ExecutePreprocessor.timeout=600
```

The first machine-level run may need network access for DuckDB to install its official `spatial` extension. The submitted data workflow itself is offline and uses only the two CSV inputs. The notebook writes a temporary `building.duckdb` and replaces the final database only after every check passes.

## Outputs

- `final_augmentation.csv`: the exact 225 rows loaded into `charger_augmentation`.
- `accepted_match_audit.csv`: all accepted matches with source/external evidence, distance, score, new attributes, provenance and risk status.
- `augmentation_summary.json`: coverage, attribute counts, methodology constants, input hashes and validation results.
- `comp5339_assignment1.duckdb`: 28 SA4 rows, 1,958 charger rows, 225 augmentation rows and a 1,958-row `ev_chargers` view.
- `schema.sql`: verified three-table/one-view DDL. The notebook regenerates DDL from the built database, asserts byte equality, and recreates it in a fresh empty database.

## Limits

Exact coordinate pairs are a reproducible proxy for charger locations and are not claimed to represent unique physical charging sites. WGS84 is inherited from the upstream processed charger dataset. External prices and status are retrieval-time snapshots. The official 52.33% coverage metric is the proportion of the 430 distinct exact-coordinate DC location proxies represented by the 225 accepted augmented exact-coordinate locations; it is not a measured precision rate or grade guarantee.

A duplicate-site audit found 12 external sites mapped to more than one retained DC charger record. One pair appear to represent distinct installations within the same broader site, while 11 appear to be duplicate or near-duplicate representations of the same physical charging location. Illustratively consolidating those 11 pairs gives 214/419 = 51.07%. This is not used as the official metric because unmatched records have not undergone equivalent near-duplicate auditing. The official reproducible metric remains 225/430 = 52.33%.
