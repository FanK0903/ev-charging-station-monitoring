# COMP5339 Assignment 1 — EV Charger Data Integration & Augmentation

## Project Overview

This project integrates NSW electric vehicle (EV) charger data from Transport for NSW with Australian Bureau of Statistics (ABS) SA4 spatial boundaries, and augments DC charger locations with additional information obtained from external EV charging data sources.

The workflow is organised into three stages:

1. Official data acquisition, cleaning and SA4 spatial integration.
2. External EV charging data acquisition.
3. External-data matching, validation and DuckDB construction.

The final processed TfNSW dataset contains 1,958 charger observations, including 433 DC charger observations at 430 distinct exact-coordinate DC location proxies.

The final augmentation contains 225 accepted augmented exact-coordinate locations, corresponding to:

- 225 / 430 = 52.33% exact-coordinate location-proxy coverage;
- 225 / 433 = 51.96% DC-record coverage.

Exact coordinate pairs are used as a reproducible proxy for charger locations and are not claimed to represent perfectly deduplicated physical charging sites.

## Project Structure

```text
COMP5339_Assignment1/
├── README.md
├── requirements.txt
│
├── 01_acquisition_cleaning_spatial/
│   ├── requirements.txt
│   ├── notebooks/
│   │   └── person_a_pipeline.ipynb
│   ├── data/
│   │   ├── raw/
│   │   └── processed/
│   └── outputs/
│       └── quality/
│
├── 02_external_augmentation_acquisition/
│   ├── requirements.txt
│   ├── notebooks/
│   │   └── ocm_augmentation.ipynb
│   ├── data/
│   │   ├── processed/
│   │   ├── interim/
│   │   └── raw/
│   │       └── augmentation/
│   │           └── openchargemap/
│   └── outputs/
│       └── quality/
│
└── 03_augmentation_matching_database/
    ├── README.md
    ├── requirements.txt
    ├── part_c_matching_validation_duckdb.ipynb
    ├── person_a_ev_sa4.csv
    ├── external_augmentation_input.csv
    ├── final_augmentation.csv
    ├── accepted_match_audit.csv
    ├── augmentation_summary.json
    ├── comp5339_assignment1.duckdb
    └── schema.sql
```

## Setup

Python 3.14 was used for the final local validation environment.

Create and activate a virtual environment:

```sh
python3 -m venv .venv
source .venv/bin/activate
```

Install all project dependencies from the root requirements file:

```sh
python -m pip install -r requirements.txt
```

The root `requirements.txt` contains the dependencies required across all three workflow stages.

The DuckDB spatial extension may require network access the first time it is installed.

## Execution Order

The three workflow stages should be executed in order.

### 1. Data Acquisition, Cleaning and SA4 Integration

Notebook:

```text
01_acquisition_cleaning_spatial/notebooks/person_a_pipeline.ipynb
```

This notebook performs the upstream processing workflow, including:

- retrieval and validation of the Transport for NSW EV charger dataset;
- retrieval and validation of ABS ASGS Edition 4 SA4 boundary data;
- preservation of source metadata and provenance;
- inspection of missing values and data-quality issues;
- standardisation of operator and charger-related attributes;
- charger power and plug-count validation;
- postcode and address consistency checks;
- duplicate/shared-coordinate QA;
- spatial integration with ABS SA4 boundaries;
- export of cleaned and spatially integrated charger data.

The final processed dataset contains:

- 1,958 source charger observations;
- 1,958 retained processed observations;
- 433 DC charger observations;
- 1,957 direct SA4 assignments;
- 1 unmatched SA4 observation;
- 0 ambiguous SA4 assignments.

The unmatched record is retained rather than assigned without sufficient evidence.

Important outputs include:

```text
ev_cleaned.csv
person_a_ev_sa4.csv
person_a_ev_sa4.gpkg
qa_summary.csv
unmatched_records.csv
source_provenance.txt
```

### 2. External Augmentation Acquisition

Notebook:

```text
02_external_augmentation_acquisition/notebooks/ocm_augmentation.ipynb
```

This workflow retrieves Open Charge Map EV charging data and caches responses locally. Raw API pages are excluded from the public repository because they can contain contact details and user comments. Provide your own OCM_API_KEY to re-run acquisition; the processed matching inputs remain included.

The workflow:

- retrieves Open Charge Map POI data programmatically;
- stores the raw API responses;
- records retrieval metadata in a manifest;
- transforms POI and connection information into tabular intermediate datasets;
- identifies NSW candidates for downstream matching;
- generates QA and coverage outputs.

When acquisition is run, private local Open Charge Map responses are cached under:

```text
02_external_augmentation_acquisition/data/raw/augmentation/openchargemap/
```

The following pages are generated locally and are not tracked in this public edition:

```text
poi_au_page_001.json
poi_au_page_002.json
retrieval_manifest.json
```

Intermediate outputs include:

```text
ocm_poi_au.csv
ocm_connections.csv
ocm_nsw_candidates.csv
```

QA outputs include:

```text
augmentation_handoff_summary.json
augmentation_coverage.csv
external_candidate_issues.csv
```

The final consolidated external augmentation input used in Stage 3 also contains evidence from Evie, Ampol, Exploren and BP.

> The consolidated evidence snapshot is included. Separate acquisition programs for Evie, Ampol, Exploren and BP are not included in this archive; their live collection is not claimed to be reproducible from this repository alone.

### 3. Matching, Validation and DuckDB Construction

Notebook:

```text
03_augmentation_matching_database/part_c_matching_validation_duckdb.ipynb
```

This stage uses the processed TfNSW charger dataset together with the consolidated external augmentation evidence.

The matching workflow includes:

- text and postcode normalisation;
- spatial candidate generation within a 1 km search radius;
- distance, address, postcode, operator and site-name evidence;
- DC/status eligibility checks;
- candidate ranking;
- competing-candidate review;
- documented record-specific decisions;
- additional QA rejection of identified false-positive matches.

Automatic acceptance requires no postcode conflict and either:

- address similarity of at least 0.85; or
- a candidate within 100 m with operator and postcode support.

A supported competing candidate within the existing 10-point score band is deferred for review.

The final validated augmentation contains:

- 225 accepted records;
- 225 distinct accepted exact-coordinate location proxies;
- 52.33% exact-coordinate location-proxy coverage;
- 51.96% DC-record coverage;
- 0 unresolved high-risk accepted matches.

The accepted augmentation sources are:

- Evie official locator: 82;
- Open Charge Map: 65;
- Ampol official locator: 29;
- BP official retail locator: 29;
- Exploren official locator: 20.

Every accepted match adds at least one populated attribute that is not already present in its corresponding processed TfNSW observation.

## Database

The processed and augmented data are stored in DuckDB.

The final database is:

```text
03_augmentation_matching_database/comp5339_assignment1.duckdb
```

The relational schema contains:

- `sa4_regions`;
- `chargers`;
- `charger_augmentation`;
- `ev_chargers` view.

Primary and foreign-key relationships are used to maintain relational integrity.

The `ev_chargers` view joins processed charger observations, SA4 regional information and accepted augmentation records, and exposes a spatial geometry constructed from charger coordinates.

The DuckDB spatial extension is installed and loaded as part of the database workflow.

The DDL required to recreate the schema is provided in:

```text
03_augmentation_matching_database/schema.sql
```

The notebook verifies that the generated DDL matches the submitted DDL and recreates the schema in a fresh database as part of its validation process.

## Final Database Validation

The final Stage 3 notebook was executed successfully after the project files were moved into the submission directory.

The final validation result is:

```text
PASS: 1,958 chargers; 225 accepted augmentations; 1,958-row view; PK/FK, spatial and DDL checks passed.
```

The final database contains:

- `chargers`: 1,958 rows;
- `charger_augmentation`: 225 rows;
- `ev_chargers`: 1,958 rows.

Validation also confirms:

- primary-key and foreign-key integrity;
- view cardinality;
- spatial functionality;
- raw-attribute preservation;
- successful DDL reconstruction.

## Assumptions and Limitations

### Historical TfNSW Source

The project uses the verified December 2025 TfNSW EV charger snapshot `ev_20251216.csv`.

Source metadata, provenance information and SHA-256 hashes are retained so that the selected source can be verified.

The historical December 2025 resource is preserved locally because the current TfNSW metadata may no longer expose the same historical resource in the same way.

### Coordinate Reference System

The charger coordinate reference system is treated consistently with the upstream processed dataset.

ABS spatial processing uses the appropriate ASGS Edition 4 spatial reference system, with transformations documented in the acquisition and spatial-integration workflow.

### SA4 Boundary Case

One charger observation remains unmatched to an SA4 polygon.

The point is approximately 1.76 m outside the nearest polygon boundary. Because there is no sufficiently strong evidence for a coordinate correction, the nearest SA4 is not assigned automatically.

This avoids introducing an unsupported spatial correction purely to obtain complete coverage.

### Exact-Coordinate Location Proxy

The 430 distinct exact numeric latitude/longitude pairs are used as a reproducible proxy for DC charger locations.

These coordinate pairs are not claimed to represent perfectly deduplicated physical charging sites.

### Duplicate-Site Audit

A duplicate-site audit found 12 external sites mapping to more than one retained DC charger record.

Of these:

- 1 pair was assessed as representing distinct installations within the same broader site;
- 11 were assessed as duplicate or near-duplicate representations of the same physical charging location.

Illustratively consolidating those 11 pairs produces:

```text
214 / 419 = 51.07%
```

This is not used as the official coverage metric because unmatched records were not subjected to an equivalent near-duplicate audit.

The official reproducible metric remains:

```text
225 / 430 = 52.33%
```

### BP Evidence

The 29 BP matches contribute official host-site opening hours.

These opening hours represent host-site access context and are not interpreted as live charger operational status.

Connector type, charging power, charging-bay count and charger-specific operational status remain null where they are not supplied by the source.

### External Data Snapshots

External pricing, operational status and related attributes represent retrieval-time snapshots and may change after the recorded retrieval date.

## Main Outputs

### Processed Charger Data

`person_a_ev_sa4.csv`

Processed TfNSW charger observations with cleaned attributes, QA fields and SA4 integration.

### Consolidated External Evidence

`external_augmentation_input.csv`

Consolidated external evidence used for matching. Each external site retains source identifiers, provenance, coordinates, address/operator information and available augmentation attributes.

### Final Augmentation

`final_augmentation.csv`

Contains the 225 accepted augmentation records loaded into `charger_augmentation`.

### Match Audit

`accepted_match_audit.csv`

Contains accepted matches together with matching evidence including distance, score, source information, added attributes, provenance and risk status.

### Augmentation Summary

`augmentation_summary.json`

Contains coverage statistics, source counts, new-attribute counts, matching constants, duplicate-site audit information, input SHA-256 hashes, and database validation results.

### DuckDB Database

`comp5339_assignment1.duckdb`

Final relational and spatial database for downstream analysis.

### DDL

`schema.sql`

Verified SQL DDL used to recreate the submitted relational schema and final view.

## Reproducibility

The Stage 3 workflow asserts the SHA-256 hashes of its two frozen input files:

```text
person_a_ev_sa4.csv
external_augmentation_input.csv
```

If either input changes, the validated matching result is treated as no longer reproducible.

The matching/database notebook builds a temporary DuckDB database and only replaces the final submitted database after validation succeeds.

For final verification, execute:

```sh
cd 03_augmentation_matching_database

python -m jupyter nbconvert   --to notebook   --execute   --inplace part_c_matching_validation_duckdb.ipynb   --ExecutePreprocessor.kernel_name=python3   --ExecutePreprocessor.timeout=600
```

A successful run should end with:

```text
PASS: 1,958 chargers; 225 accepted augmentations; 1,958-row view; PK/FK, spatial and DDL checks passed.
```

## Public portfolio edition

Raw Open Charge Map API pages, TfNSW catalogue/discovery response caches and free-text `general_comments` are omitted or cleared. Processed station/matching inputs and their regression hashes are preserved. Acquisition downloads missing response caches and may require network access and an Open Charge Map API key. These local caches are ignored by Git. Original source acknowledgements remain in the notebooks.
