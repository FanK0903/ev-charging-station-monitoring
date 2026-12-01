# Implemented schema inventory

Generated from the migrated DuckDB catalog. `ev_chargers`, `current_prices`, and `active_sessions` are derived views, not physical tables.

## Corrected relationship overview

```mermaid
erDiagram
    sa4_regions |o--o{ chargers : "nullable SA4_CODE26 FK"
    chargers ||--o| charger_augmentation : "record_id PK/FK"
    chargers ||--o{ event_facts : "station_id FK"
    chargers ||--o{ price_updates : "station_id FK"
    chargers ||--o{ charging_sessions : "station_id FK"
    event_facts ||--o| price_updates : "event_key PK/FK"
    event_facts ||--o| charging_sessions : "start_event_key UNIQUE/FK"
    event_facts ||--o| session_ends : "event_key PK/FK"
    event_facts ||--o| meter_readings : "event_key PK/FK"
    charging_sessions ||--o| session_ends : "session_id UNIQUE/FK"
    charging_sessions ||--o{ meter_readings : "session_id FK"
```

The `sa4_regions |o--o{ chargers` notation means each charger references zero or one SA4 region, and each region can have zero or many chargers. A charger has exactly one region only when its nullable FK is populated.

## Cardinality verification

| Parent → child | Parent per child | Children per parent | Database evidence and limits |
|---|---|---|---|
| `sa4_regions` → `chargers` | 0..1 | 0..many | `chargers.SA4_CODE26` is nullable FK; region code is PK. |
| `chargers` → `charger_augmentation` | exactly 1 | 0..1 | augmentation `record_id` is PK and non-null FK. |
| `chargers` → `event_facts` | exactly 1 | 0..many | fact `station_id` is non-null FK; key mapping is direct to A1 `record_id`. |
| `chargers` → `price_updates` | exactly 1 | 0..many | price `station_id` is non-null FK; no unique constraint on it. |
| `chargers` → `charging_sessions` | exactly 1 | 0..many | session `station_id` is non-null FK; no unique constraint on it. |
| `event_facts` → each typed projection | exactly 1 for each projected row | 0..1 per projection | Each projection event key is a PK/FK or unique FK. Event-type agreement is checked by application code, not FK alone. |
| `charging_sessions` → `session_ends` | exactly 1 for each end | 0..1 | end `session_id` is non-null unique FK. |
| `charging_sessions` → `meter_readings` | exactly 1 for each meter | 0..many | meter `session_id` is non-null FK; no unique constraint on it. |

No FK relates `event_receipts` to `event_facts`: rejected raw payloads have no fact, and duplicates can create multiple receipts for one fact. `current_prices`, `active_sessions`, and `ev_chargers` are views.

## Complete physical column inventory

### `sa4_regions`

| Column | DuckDB type | Nullable |
|---|---|---|
| `SA4_CODE26` | `VARCHAR` | NO |
| `SA4_NAME26` | `VARCHAR` | YES |
| `STE_CODE26` | `VARCHAR` | YES |

### `chargers`

| Column | DuckDB type | Nullable |
|---|---|---|
| `record_id` | `VARCHAR` | NO |
| `source_row` | `BIGINT` | YES |
| `OBJECTID` | `VARCHAR` | YES |
| `Station_name` | `VARCHAR` | YES |
| `Station_address` | `VARCHAR` | YES |
| `Operator` | `VARCHAR` | YES |
| `Number_of_plugs` | `VARCHAR` | YES |
| `Charger_Type` | `VARCHAR` | YES |
| `Charger_rating` | `VARCHAR` | YES |
| `latitude_raw` | `VARCHAR` | YES |
| `longitude_raw` | `VARCHAR` | YES |
| `LGANAME` | `VARCHAR` | YES |
| `PCODE` | `VARCHAR` | YES |
| `Source` | `VARCHAR` | YES |
| `source_file` | `VARCHAR` | YES |
| `operator_raw` | `VARCHAR` | YES |
| `operator_clean` | `VARCHAR` | YES |
| `site_name` | `VARCHAR` | YES |
| `address` | `VARCHAR` | YES |
| `charger_type_raw` | `VARCHAR` | YES |
| `charger_type_clean` | `VARCHAR` | YES |
| `is_dc` | `BOOLEAN` | YES |
| `development_status` | `VARCHAR` | YES |
| `charger_rating_raw` | `VARCHAR` | YES |
| `charger_rating_clean` | `VARCHAR` | YES |
| `power_kw` | `DOUBLE` | YES |
| `rating_issue` | `VARCHAR` | YES |
| `number_of_plugs_clean` | `BIGINT` | YES |
| `plug_count_issue` | `BOOLEAN` | YES |
| `latitude` | `DOUBLE` | YES |
| `longitude` | `DOUBLE` | YES |
| `coordinate_status` | `VARCHAR` | YES |
| `coordinate_missing` | `BOOLEAN` | YES |
| `coordinate_nonnumeric` | `BOOLEAN` | YES |
| `postcode_clean` | `VARCHAR` | YES |
| `postcode_format_issue` | `BOOLEAN` | YES |
| `address_postcode_conflict` | `BOOLEAN` | YES |
| `incomplete_address` | `BOOLEAN` | YES |
| `potential_duplicate_coordinates` | `BOOLEAN` | YES |
| `potential_duplicate_name_coordinates` | `BOOLEAN` | YES |
| `potential_duplicate_address_operator` | `BOOLEAN` | YES |
| `power_format_class` | `VARCHAR` | YES |
| `address_postcode_extracted` | `VARCHAR` | YES |
| `address_conflict_review_status` | `VARCHAR` | YES |
| `shared_coordinate_group_id` | `VARCHAR` | YES |
| `shared_coordinate_review_status` | `VARCHAR` | YES |
| `SA4_CODE26` | `VARCHAR` | YES |
| `join_predicate` | `VARCHAR` | YES |
| `spatial_status` | `VARCHAR` | YES |
| `outside_nsw_polygon` | `BOOLEAN` | YES |
| `location_review_required` | `BOOLEAN` | YES |
| `spatial_status_original` | `VARCHAR` | YES |
| `sa4_assignment_method` | `VARCHAR` | YES |
| `sa4_boundary_distance_m` | `DOUBLE` | YES |
| `sa4_distance_crs` | `VARCHAR` | YES |
| `sa4_resolution_note` | `VARCHAR` | YES |

### `charger_augmentation`

| Column | DuckDB type | Nullable |
|---|---|---|
| `record_id` | `VARCHAR` | NO |
| `external_site_id` | `VARCHAR` | YES |
| `match_distance_m` | `DOUBLE` | YES |
| `match_score` | `INTEGER` | YES |
| `augmentation_source` | `VARCHAR` | YES |
| `external_site_name` | `VARCHAR` | YES |
| `external_operator` | `VARCHAR` | YES |
| `external_operator_website` | `VARCHAR` | YES |
| `external_usage_type` | `VARCHAR` | YES |
| `external_usage_cost` | `VARCHAR` | YES |
| `external_number_of_points` | `DOUBLE` | YES |
| `plug_types` | `VARCHAR` | YES |
| `current_types` | `VARCHAR` | YES |
| `external_max_power_kw` | `DOUBLE` | YES |
| `connection_quantity` | `DOUBLE` | YES |
| `external_status` | `VARCHAR` | YES |
| `external_last_verified` | `VARCHAR` | YES |
| `augmentation_source_url` | `VARCHAR` | YES |
| `augmentation_retrieved_utc` | `VARCHAR` | YES |

### `a2_schema_migrations`

| Column | DuckDB type | Nullable |
|---|---|---|
| `version` | `INTEGER` | NO |
| `applied_at` | `TIMESTAMP WITH TIME ZONE` | NO |

### `event_receipts`

| Column | DuckDB type | Nullable |
|---|---|---|
| `receipt_id` | `VARCHAR` | NO |
| `event_key` | `VARCHAR` | NO |
| `received_at` | `TIMESTAMP WITH TIME ZONE` | NO |
| `raw_json` | `VARCHAR` | NO |
| `status` | `VARCHAR` | NO |
| `reason` | `VARCHAR` | YES |

### `event_facts`

| Column | DuckDB type | Nullable |
|---|---|---|
| `event_key` | `VARCHAR` | NO |
| `event_type` | `VARCHAR` | NO |
| `station_id` | `VARCHAR` | NO |
| `event_ts` | `TIMESTAMP WITH TIME ZONE` | NO |
| `session_id` | `VARCHAR` | YES |
| `connector_id` | `VARCHAR` | YES |
| `price_per_kwh` | `DOUBLE` | YES |
| `energy_kwh` | `DOUBLE` | YES |
| `power_kw` | `DOUBLE` | YES |
| `voltage_v` | `DOUBLE` | YES |
| `current_a` | `DOUBLE` | YES |
| `soc_pct` | `DOUBLE` | YES |
| `state` | `VARCHAR` | NO |

### `price_updates`

| Column | DuckDB type | Nullable |
|---|---|---|
| `event_key` | `VARCHAR` | NO |
| `station_id` | `VARCHAR` | NO |
| `event_ts` | `TIMESTAMP WITH TIME ZONE` | NO |
| `price_per_kwh` | `DOUBLE` | NO |

### `charging_sessions`

| Column | DuckDB type | Nullable |
|---|---|---|
| `session_id` | `VARCHAR` | NO |
| `station_id` | `VARCHAR` | NO |
| `connector_id` | `VARCHAR` | NO |
| `start_ts` | `TIMESTAMP WITH TIME ZONE` | NO |
| `start_event_key` | `VARCHAR` | NO |

### `session_ends`

| Column | DuckDB type | Nullable |
|---|---|---|
| `event_key` | `VARCHAR` | NO |
| `session_id` | `VARCHAR` | NO |
| `end_ts` | `TIMESTAMP WITH TIME ZONE` | NO |

### `meter_readings`

| Column | DuckDB type | Nullable |
|---|---|---|
| `event_key` | `VARCHAR` | NO |
| `session_id` | `VARCHAR` | NO |
| `event_ts` | `TIMESTAMP WITH TIME ZONE` | NO |
| `energy_kwh` | `DOUBLE` | NO |
| `power_kw` | `DOUBLE` | YES |
| `voltage_v` | `DOUBLE` | YES |
| `current_a` | `DOUBLE` | YES |
| `soc_pct` | `DOUBLE` | YES |

## Catalog constraints

- `a2_schema_migrations`: PRIMARY KEY: `PRIMARY KEY("version")`
- `a2_schema_migrations`: NOT NULL: `NOT NULL`
- `a2_schema_migrations`: NOT NULL: `NOT NULL`
- `charger_augmentation`: PRIMARY KEY: `PRIMARY KEY(record_id)`
- `charger_augmentation`: FOREIGN KEY: `FOREIGN KEY (record_id) REFERENCES chargers(record_id)` -> `chargers` ['record_id']
- `charger_augmentation`: NOT NULL: `NOT NULL`
- `chargers`: PRIMARY KEY: `PRIMARY KEY(record_id)`
- `chargers`: FOREIGN KEY: `FOREIGN KEY (SA4_CODE26) REFERENCES sa4_regions(SA4_CODE26)` -> `sa4_regions` ['SA4_CODE26']
- `chargers`: NOT NULL: `NOT NULL`
- `charging_sessions`: PRIMARY KEY: `PRIMARY KEY(session_id)`
- `charging_sessions`: FOREIGN KEY: `FOREIGN KEY (station_id) REFERENCES chargers(record_id)` -> `chargers` ['record_id']
- `charging_sessions`: NOT NULL: `NOT NULL`
- `charging_sessions`: NOT NULL: `NOT NULL`
- `charging_sessions`: NOT NULL: `NOT NULL`
- `charging_sessions`: FOREIGN KEY: `FOREIGN KEY (start_event_key) REFERENCES event_facts(event_key)` -> `event_facts` ['event_key']
- `charging_sessions`: NOT NULL: `NOT NULL`
- `charging_sessions`: UNIQUE: `UNIQUE(start_event_key)`
- `charging_sessions`: NOT NULL: `NOT NULL`
- `event_facts`: PRIMARY KEY: `PRIMARY KEY(event_key)`
- `event_facts`: CHECK: `CHECK((event_type IN ('price_update', 'session_start', 'meter', 'session_end')))`
- `event_facts`: NOT NULL: `NOT NULL`
- `event_facts`: FOREIGN KEY: `FOREIGN KEY (station_id) REFERENCES chargers(record_id)` -> `chargers` ['record_id']
- `event_facts`: NOT NULL: `NOT NULL`
- `event_facts`: NOT NULL: `NOT NULL`
- `event_facts`: CHECK: `CHECK((state IN ('accepted', 'pending', 'conflict')))`
- `event_facts`: NOT NULL: `NOT NULL`
- `event_facts`: CHECK: `CHECK(((price_per_kwh IS NULL) OR (price_per_kwh >= 0)))`
- `event_facts`: CHECK: `CHECK(((energy_kwh IS NULL) OR (energy_kwh >= 0)))`
- `event_facts`: CHECK: `CHECK(((power_kw IS NULL) OR (power_kw >= 0)))`
- `event_facts`: CHECK: `CHECK(((soc_pct IS NULL) OR ((soc_pct >= 0) AND (soc_pct <= 100))))`
- `event_facts`: NOT NULL: `NOT NULL`
- `event_receipts`: PRIMARY KEY: `PRIMARY KEY(receipt_id)`
- `event_receipts`: NOT NULL: `NOT NULL`
- `event_receipts`: NOT NULL: `NOT NULL`
- `event_receipts`: NOT NULL: `NOT NULL`
- `event_receipts`: CHECK: `CHECK((status IN ('accepted', 'pending', 'duplicate', 'rejected')))`
- `event_receipts`: NOT NULL: `NOT NULL`
- `event_receipts`: NOT NULL: `NOT NULL`
- `meter_readings`: FOREIGN KEY: `FOREIGN KEY (event_key) REFERENCES event_facts(event_key)` -> `event_facts` ['event_key']
- `meter_readings`: PRIMARY KEY: `PRIMARY KEY(event_key)`
- `meter_readings`: FOREIGN KEY: `FOREIGN KEY (session_id) REFERENCES charging_sessions(session_id)` -> `charging_sessions` ['session_id']
- `meter_readings`: NOT NULL: `NOT NULL`
- `meter_readings`: NOT NULL: `NOT NULL`
- `meter_readings`: CHECK: `CHECK((energy_kwh >= 0))`
- `meter_readings`: NOT NULL: `NOT NULL`
- `meter_readings`: CHECK: `CHECK(((soc_pct IS NULL) OR ((soc_pct >= 0) AND (soc_pct <= 100))))`
- `meter_readings`: NOT NULL: `NOT NULL`
- `price_updates`: FOREIGN KEY: `FOREIGN KEY (event_key) REFERENCES event_facts(event_key)` -> `event_facts` ['event_key']
- `price_updates`: PRIMARY KEY: `PRIMARY KEY(event_key)`
- `price_updates`: FOREIGN KEY: `FOREIGN KEY (station_id) REFERENCES chargers(record_id)` -> `chargers` ['record_id']
- `price_updates`: NOT NULL: `NOT NULL`
- `price_updates`: NOT NULL: `NOT NULL`
- `price_updates`: CHECK: `CHECK((price_per_kwh >= 0))`
- `price_updates`: NOT NULL: `NOT NULL`
- `price_updates`: NOT NULL: `NOT NULL`
- `sa4_regions`: PRIMARY KEY: `PRIMARY KEY(SA4_CODE26)`
- `sa4_regions`: NOT NULL: `NOT NULL`
- `session_ends`: FOREIGN KEY: `FOREIGN KEY (event_key) REFERENCES event_facts(event_key)` -> `event_facts` ['event_key']
- `session_ends`: PRIMARY KEY: `PRIMARY KEY(event_key)`
- `session_ends`: FOREIGN KEY: `FOREIGN KEY (session_id) REFERENCES charging_sessions(session_id)` -> `charging_sessions` ['session_id']
- `session_ends`: NOT NULL: `NOT NULL`
- `session_ends`: UNIQUE: `UNIQUE(session_id)`
- `session_ends`: NOT NULL: `NOT NULL`
- `session_ends`: NOT NULL: `NOT NULL`

## Cardinality limits

FKs establish each child row's required or optional parent reference and PK/UNIQUE establish at most one child when applied to the FK. They do not require a parent to have any children. `event_receipts.event_key` is deliberately not a foreign key because rejected deliveries may have no validated fact. Session/event cross-column agreement and valid event-time order are enforced by `storage.py`, not by database constraints.
