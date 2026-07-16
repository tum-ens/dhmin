-- DROP TABLE IF EXISTS {output_schema}.{edge_table} CASCADE;
-- DROP TABLE IF EXISTS {output_schema}.{vertex_table} CASCADE;

-- 1. Create non existent Database Structures
CREATE SCHEMA IF NOT EXISTS {output_schema};

CREATE TABLE IF NOT EXISTS {output_schema}.{edge_table} (
    id BIGINT PRIMARY KEY,
    ags TEXT,
    total_heat_demand DOUBLE PRECISION,
    peak DOUBLE PRECISION,
    street_length DOUBLE PRECISION,
    cnct_quota DOUBLE PRECISION,
    pipe_exist INTEGER,
    cap_max INTEGER,
    must_build INTEGER,
    geom GEOMETRY,
    source BIGINT,
    target BIGINT
);
CREATE INDEX IF NOT EXISTS {edge_table}_geom_idx ON {output_schema}.{edge_table} USING GIST (geom);

CREATE TABLE IF NOT EXISTS {output_schema}.{vertex_table} (
    id BIGINT PRIMARY KEY,
    ags TEXT,
    init INTEGER,
    capacity DOUBLE PRECISION,
    cost_heat DOUBLE PRECISION,
    geom GEOMETRY,
    in_edges BIGINT[],
    out_edges BIGINT[]
);
CREATE INDEX IF NOT EXISTS {vertex_table}_geom_idx ON {output_schema}.{vertex_table} USING GIST (geom);

CREATE TABLE IF NOT EXISTS {output_schema}.{output_table} (
    pmax DOUBLE PRECISION,
    x DOUBLE PRECISION,
    ags TEXT,
    geom GEOMETRY
);

-- 2. Delete old Data
DELETE FROM {output_schema}.{edge_table} WHERE ags='{ags}';
DELETE FROM {output_schema}.{vertex_table} WHERE ags='{ags}';
DELETE FROM {output_schema}.{output_table} WHERE ags='{ags}';