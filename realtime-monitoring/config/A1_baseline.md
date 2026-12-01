# Assignment 1 baseline

The A2 database extends the final Group 06 Assignment 1 database:

`COMP5339-2026s2-TUT09-AssignmentGroup-06-A1/03_augmentation_matching_database/comp5339_assignment1.duckdb`

SHA-256: `961db11ccee5936a9c043ac3d5dbcb5836d2fb5fdc06df62598408ff3249a422`

Verification on 1 November 2026 compared the final A1 database with `outputs/database/comp5339_assignment2.duckdb`.

| Table | Rows | Schema differences | Bidirectional row differences |
|---|---:|---:|---:|
| sa4_regions | 28 | 0 | 0 |
| chargers | 1,958 | 0 | 0 |
| charger_augmentation | 225 | 0 | 0 |

The 1,958 input charger records also match the final A1 values for record ID, operator, DC status, development status, coordinates, power, plug count, site name and address. The earlier `part C` database is an intermediate version and is not this baseline.
