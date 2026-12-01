-- Full database schema.
INSTALL spatial;
LOAD spatial;
SET geometry_always_xy = false;

CREATE TABLE sa4_regions(SA4_CODE26 VARCHAR, SA4_NAME26 VARCHAR, STE_CODE26 VARCHAR, PRIMARY KEY(SA4_CODE26));

CREATE TABLE chargers(record_id VARCHAR, source_row BIGINT, OBJECTID VARCHAR, Station_name VARCHAR, Station_address VARCHAR, "Operator" VARCHAR, Number_of_plugs VARCHAR, Charger_Type VARCHAR, Charger_rating VARCHAR, latitude_raw VARCHAR, longitude_raw VARCHAR, LGANAME VARCHAR, PCODE VARCHAR, "Source" VARCHAR, source_file VARCHAR, operator_raw VARCHAR, operator_clean VARCHAR, site_name VARCHAR, address VARCHAR, charger_type_raw VARCHAR, charger_type_clean VARCHAR, is_dc BOOLEAN, development_status VARCHAR, charger_rating_raw VARCHAR, charger_rating_clean VARCHAR, power_kw DOUBLE, rating_issue VARCHAR, number_of_plugs_clean BIGINT, plug_count_issue BOOLEAN, latitude DOUBLE, longitude DOUBLE, coordinate_status VARCHAR, coordinate_missing BOOLEAN, coordinate_nonnumeric BOOLEAN, postcode_clean VARCHAR, postcode_format_issue BOOLEAN, address_postcode_conflict BOOLEAN, incomplete_address BOOLEAN, potential_duplicate_coordinates BOOLEAN, potential_duplicate_name_coordinates BOOLEAN, potential_duplicate_address_operator BOOLEAN, power_format_class VARCHAR, address_postcode_extracted VARCHAR, address_conflict_review_status VARCHAR, shared_coordinate_group_id VARCHAR, shared_coordinate_review_status VARCHAR, SA4_CODE26 VARCHAR, join_predicate VARCHAR, spatial_status VARCHAR, outside_nsw_polygon BOOLEAN, location_review_required BOOLEAN, spatial_status_original VARCHAR, sa4_assignment_method VARCHAR, sa4_boundary_distance_m DOUBLE, sa4_distance_crs VARCHAR, sa4_resolution_note VARCHAR, PRIMARY KEY(record_id), FOREIGN KEY (SA4_CODE26) REFERENCES sa4_regions(SA4_CODE26));

CREATE TABLE charger_augmentation(record_id VARCHAR, external_site_id VARCHAR, match_distance_m DOUBLE, match_score INTEGER, augmentation_source VARCHAR, external_site_name VARCHAR, external_operator VARCHAR, external_operator_website VARCHAR, external_usage_type VARCHAR, external_usage_cost VARCHAR, external_number_of_points DOUBLE, plug_types VARCHAR, current_types VARCHAR, external_max_power_kw DOUBLE, connection_quantity DOUBLE, external_status VARCHAR, external_last_verified VARCHAR, augmentation_source_url VARCHAR, augmentation_retrieved_utc VARCHAR, PRIMARY KEY(record_id), FOREIGN KEY (record_id) REFERENCES chargers(record_id));

CREATE TABLE a2_schema_migrations("version" INTEGER PRIMARY KEY, applied_at TIMESTAMP WITH TIME ZONE DEFAULT(current_timestamp) NOT NULL);

CREATE TABLE event_receipts(receipt_id VARCHAR PRIMARY KEY, event_key VARCHAR NOT NULL, received_at TIMESTAMP WITH TIME ZONE NOT NULL, raw_json VARCHAR NOT NULL, status VARCHAR NOT NULL, reason VARCHAR, CHECK((status IN ('accepted', 'pending', 'duplicate', 'rejected'))));

CREATE TABLE event_facts(event_key VARCHAR PRIMARY KEY, event_type VARCHAR NOT NULL, station_id VARCHAR NOT NULL, event_ts TIMESTAMP WITH TIME ZONE NOT NULL, session_id VARCHAR, connector_id VARCHAR, price_per_kwh DOUBLE, energy_kwh DOUBLE, power_kw DOUBLE, voltage_v DOUBLE, current_a DOUBLE, soc_pct DOUBLE, state VARCHAR NOT NULL, CHECK((event_type IN ('price_update', 'session_start', 'meter', 'session_end'))), FOREIGN KEY (station_id) REFERENCES chargers(record_id), CHECK((state IN ('accepted', 'pending', 'conflict'))), CHECK(((price_per_kwh IS NULL) OR (price_per_kwh >= 0))), CHECK(((energy_kwh IS NULL) OR (energy_kwh >= 0))), CHECK(((power_kw IS NULL) OR (power_kw >= 0))), CHECK(((soc_pct IS NULL) OR ((soc_pct >= 0) AND (soc_pct <= 100)))));

CREATE TABLE price_updates(event_key VARCHAR PRIMARY KEY, station_id VARCHAR NOT NULL, event_ts TIMESTAMP WITH TIME ZONE NOT NULL, price_per_kwh DOUBLE NOT NULL, FOREIGN KEY (event_key) REFERENCES event_facts(event_key), FOREIGN KEY (station_id) REFERENCES chargers(record_id), CHECK((price_per_kwh >= 0)));

CREATE TABLE charging_sessions(session_id VARCHAR PRIMARY KEY, station_id VARCHAR NOT NULL, connector_id VARCHAR NOT NULL, start_ts TIMESTAMP WITH TIME ZONE NOT NULL, start_event_key VARCHAR NOT NULL UNIQUE, FOREIGN KEY (station_id) REFERENCES chargers(record_id), FOREIGN KEY (start_event_key) REFERENCES event_facts(event_key));

CREATE TABLE session_ends(event_key VARCHAR PRIMARY KEY, session_id VARCHAR NOT NULL UNIQUE, end_ts TIMESTAMP WITH TIME ZONE NOT NULL, FOREIGN KEY (event_key) REFERENCES event_facts(event_key), FOREIGN KEY (session_id) REFERENCES charging_sessions(session_id));

CREATE TABLE meter_readings(event_key VARCHAR PRIMARY KEY, session_id VARCHAR NOT NULL, event_ts TIMESTAMP WITH TIME ZONE NOT NULL, energy_kwh DOUBLE NOT NULL, power_kw DOUBLE, voltage_v DOUBLE, current_a DOUBLE, soc_pct DOUBLE, FOREIGN KEY (event_key) REFERENCES event_facts(event_key), FOREIGN KEY (session_id) REFERENCES charging_sessions(session_id), CHECK((energy_kwh >= 0)), CHECK(((soc_pct IS NULL) OR ((soc_pct >= 0) AND (soc_pct <= 100)))));

CREATE VIEW ev_chargers AS SELECT c.* EXCLUDE (SA4_CODE26), c.SA4_CODE26, r.SA4_NAME26, r.STE_CODE26, st_point(c.longitude, c.latitude) AS geometry, a.* EXCLUDE (record_id), (a.record_id IS NOT NULL) AS is_augmented FROM chargers AS c LEFT JOIN sa4_regions AS r USING (SA4_CODE26) LEFT JOIN charger_augmentation AS a USING (record_id);

CREATE VIEW current_prices AS SELECT station_id, price_per_kwh, event_ts FROM price_updates QUALIFY (row_number() OVER (PARTITION BY station_id ORDER BY event_ts DESC, event_key DESC) = 1);

CREATE VIEW active_sessions AS SELECT s.session_id, s.station_id, s.connector_id, s.start_ts FROM charging_sessions AS s LEFT JOIN session_ends AS e USING (session_id) WHERE (e.session_id IS NULL);
