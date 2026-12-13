-- M02: PostgreSQL Schema cho dự án Sài Gòn – Di Chuyển Xanh
-- Tương thích PostgreSQL 15+ (cục bộ và Neon), sử dụng TIMESTAMPTZ (Asia/Ho_Chi_Minh)

SET TIME ZONE 'Asia/Ho_Chi_Minh';

CREATE TABLE IF NOT EXISTS routes (
    route_code VARCHAR(64) PRIMARY KEY,
    bus_ref VARCHAR(32),
    route_name VARCHAR(255) NOT NULL,
    mode VARCHAR(16) NOT NULL CHECK (mode IN ('metro', 'bus')),
    direction VARCHAR(32),
    wait_min DOUBLE PRECISION CHECK (wait_min IS NULL OR wait_min >= 0),
    is_routable BOOLEAN NOT NULL DEFAULT FALSE,
    source_url TEXT,
    data_label VARCHAR(64) NOT NULL DEFAULT 'official_or_collected'
);

CREATE TABLE IF NOT EXISTS stops (
    stop_code VARCHAR(64) PRIMARY KEY,
    stop_name VARCHAR(255) NOT NULL,
    mode VARCHAR(16) NOT NULL CHECK (mode IN ('metro', 'bus')),
    lat DOUBLE PRECISION CHECK (lat IS NULL OR (lat >= -90 AND lat <= 90)),
    lon DOUBLE PRECISION CHECK (lon IS NULL OR (lon >= -180 AND lon <= 180)),
    station_sequence INTEGER,
    is_routable BOOLEAN NOT NULL DEFAULT FALSE,
    source_url TEXT
);

CREATE TABLE IF NOT EXISTS route_stops (
    id SERIAL PRIMARY KEY,
    route_code VARCHAR(64) NOT NULL REFERENCES routes(route_code) ON DELETE CASCADE,
    direction VARCHAR(16) NOT NULL,
    sequence INTEGER NOT NULL CHECK (sequence >= 1),
    stop_occurrence_id VARCHAR(64) NOT NULL UNIQUE,
    stop_code VARCHAR(64) REFERENCES stops(stop_code) ON DELETE SET NULL,
    stop_name VARCHAR(255) NOT NULL,
    source_url TEXT,
    CONSTRAINT uq_route_stops_order UNIQUE (route_code, direction, sequence)
);

CREATE TABLE IF NOT EXISTS route_edges (
    id SERIAL PRIMARY KEY,
    edge_key VARCHAR(180) NOT NULL UNIQUE,
    from_stop_code VARCHAR(64) NOT NULL REFERENCES stops(stop_code) ON DELETE CASCADE,
    to_stop_code VARCHAR(64) NOT NULL REFERENCES stops(stop_code) ON DELETE CASCADE,
    mode VARCHAR(16) NOT NULL CHECK (mode IN ('metro', 'bus', 'walk')),
    route_code VARCHAR(64) REFERENCES routes(route_code) ON DELETE SET NULL,
    bus_ref VARCHAR(32),
    minutes DOUBLE PRECISION NOT NULL CHECK (minutes >= 0),
    distance_m DOUBLE PRECISION CHECK (distance_m IS NULL OR distance_m >= 0),
    minutes_source VARCHAR(128),
    data_label VARCHAR(64) NOT NULL DEFAULT 'sample_estimate'
);

CREATE TABLE IF NOT EXISTS fares (
    id SERIAL PRIMARY KEY,
    fare_key VARCHAR(180) NOT NULL UNIQUE,
    route_code VARCHAR(64) NOT NULL REFERENCES routes(route_code) ON DELETE CASCADE,
    fare_type VARCHAR(16) NOT NULL CHECK (fare_type IN ('flat', 'od')),
    payment_method VARCHAR(16) NOT NULL DEFAULT 'cashless' CHECK (payment_method IN ('cash', 'cashless')),
    origin_stop_code VARCHAR(64) REFERENCES stops(stop_code) ON DELETE CASCADE,
    dest_stop_code VARCHAR(64) REFERENCES stops(stop_code) ON DELETE CASCADE,
    amount_vnd INTEGER NOT NULL CHECK (amount_vnd >= 0),
    source_note TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(64) NOT NULL UNIQUE,
    display_name VARCHAR(128) NOT NULL,
    email VARCHAR(255) UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role VARCHAR(32) NOT NULL DEFAULT 'member',
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS saved_routes (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label VARCHAR(128) NOT NULL,
    origin_stop_code VARCHAR(64) NOT NULL REFERENCES stops(stop_code) ON DELETE RESTRICT,
    dest_stop_code VARCHAR(64) NOT NULL REFERENCES stops(stop_code) ON DELETE RESTRICT,
    preferred_criterion VARCHAR(16) NOT NULL DEFAULT 'time' CHECK (preferred_criterion IN ('time', 'fare', 'transfers')),
    payment_method VARCHAR(16) NOT NULL DEFAULT 'cashless' CHECK (payment_method IN ('cash', 'cashless')),
    default_arrival_time VARCHAR(8),
    route_signature VARCHAR(255),
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_saved_routes_user_label UNIQUE (user_id, label)
);

CREATE TABLE IF NOT EXISTS trips (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    saved_route_id INTEGER REFERENCES saved_routes(id) ON DELETE SET NULL,
    route_label VARCHAR(255) NOT NULL,
    origin_stop_code VARCHAR(64) REFERENCES stops(stop_code) ON DELETE SET NULL,
    origin_name VARCHAR(255) NOT NULL,
    dest_stop_code VARCHAR(64) REFERENCES stops(stop_code) ON DELETE SET NULL,
    dest_name VARCHAR(255) NOT NULL,
    route_signature VARCHAR(255),
    primary_route_code VARCHAR(64),
    criterion VARCHAR(16) NOT NULL DEFAULT 'time',
    status VARCHAR(16) NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'in_progress', 'completed')),
    travel_mode VARCHAR(16) NOT NULL DEFAULT 'normal' CHECK (travel_mode IN ('normal', 'exam')),
    day_type VARCHAR(16) NOT NULL DEFAULT 'weekday' CHECK (day_type IN ('weekday', 'weekend')),
    target_arrival_at TIMESTAMPTZ,
    recommended_departure_at TIMESTAMPTZ,
    planned_minutes DOUBLE PRECISION CHECK (planned_minutes IS NULL OR planned_minutes >= 0),
    planned_fare_vnd INTEGER CHECK (planned_fare_vnd IS NULL OR planned_fare_vnd >= 0),
    planned_transfers INTEGER,
    started_at TIMESTAMPTZ,
    ended_at TIMESTAMPTZ,
    actual_minutes DOUBLE PRECISION CHECK (actual_minutes IS NULL OR actual_minutes >= 0),
    wait_minutes DOUBLE PRECISION CHECK (wait_minutes IS NULL OR wait_minutes >= 0),
    actual_fare_vnd INTEGER CHECK (actual_fare_vnd IS NULL OR actual_fare_vnd >= 0),
    notes TEXT,
    data_source VARCHAR(16) NOT NULL DEFAULT 'real' CHECK (data_source IN ('real', 'demo_sample')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS trip_legs (
    id SERIAL PRIMARY KEY,
    trip_id INTEGER NOT NULL REFERENCES trips(id) ON DELETE CASCADE,
    leg_order INTEGER NOT NULL CHECK (leg_order >= 1),
    mode VARCHAR(16) NOT NULL CHECK (mode IN ('walk', 'bus', 'metro')),
    route_code VARCHAR(64),
    from_stop_code VARCHAR(64),
    from_stop_name VARCHAR(255) NOT NULL,
    to_stop_code VARCHAR(64),
    to_stop_name VARCHAR(255) NOT NULL,
    planned_minutes DOUBLE PRECISION CHECK (planned_minutes IS NULL OR planned_minutes >= 0),
    wait_minutes DOUBLE PRECISION,
    planned_fare_vnd INTEGER,
    actual_minutes DOUBLE PRECISION CHECK (actual_minutes IS NULL OR actual_minutes >= 0),
    is_transfer BOOLEAN NOT NULL DEFAULT FALSE,
    CONSTRAINT uq_trip_legs_order UNIQUE (trip_id, leg_order)
);

CREATE TABLE IF NOT EXISTS favorite_places (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label VARCHAR(64) NOT NULL,
    category VARCHAR(32) NOT NULL DEFAULT 'other' CHECK (category IN ('home', 'school', 'work', 'other')),
    address_text VARCHAR(255) NOT NULL,
    lat DOUBLE PRECISION CHECK (lat IS NULL OR (lat >= -90 AND lat <= 90)),
    lon DOUBLE PRECISION CHECK (lon IS NULL OR (lon >= -180 AND lon <= 180)),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_favorite_places_user_label UNIQUE (user_id, label)
);

CREATE TABLE IF NOT EXISTS search_history (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    origin_query VARCHAR(255) NOT NULL,
    dest_query VARCHAR(255),
    searched_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ix_route_edges_from_to ON route_edges (from_stop_code, to_stop_code);
CREATE INDEX IF NOT EXISTS ix_fares_route_payment ON fares (route_code, payment_method);
CREATE INDEX IF NOT EXISTS ix_trips_user_status ON trips (user_id, status);
CREATE INDEX IF NOT EXISTS ix_trips_user_sig ON trips (user_id, route_signature);
CREATE INDEX IF NOT EXISTS ix_trip_legs_trip ON trip_legs (trip_id);
CREATE INDEX IF NOT EXISTS ix_favorite_places_user ON favorite_places (user_id);
CREATE INDEX IF NOT EXISTS ix_search_history_user_time ON search_history (user_id, searched_at);
