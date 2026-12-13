"""M02: Định nghĩa schema SQLAlchemy Core cho PostgreSQL (tương thích Psycopg 3 & SQLite kiểm thử)."""

from __future__ import annotations

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
)

metadata = MetaData()

# 1. Tuyến giao thông công cộng (Metro và xe buýt)
routes = Table(
    "routes",
    metadata,
    Column("route_code", String(64), primary_key=True),
    Column("bus_ref", String(32), nullable=True),
    Column("route_name", String(255), nullable=False),
    Column("mode", String(16), nullable=False),
    Column("direction", String(32), nullable=True),
    Column("wait_min", Float, nullable=True),
    Column("is_routable", Boolean, nullable=False, default=False),
    Column("source_url", Text, nullable=True),
    Column("data_label", String(64), nullable=False, default="official_or_collected"),
    CheckConstraint("mode IN ('metro', 'bus')", name="ck_routes_mode"),
    CheckConstraint("wait_min IS NULL OR wait_min >= 0", name="ck_routes_wait_nonneg"),
)

# 2. Trạm / Ga
stops = Table(
    "stops",
    metadata,
    Column("stop_code", String(64), primary_key=True),
    Column("stop_name", String(255), nullable=False),
    Column("mode", String(16), nullable=False),
    Column("lat", Float, nullable=True),
    Column("lon", Float, nullable=True),
    Column("station_sequence", Integer, nullable=True),
    Column("is_routable", Boolean, nullable=False, default=False),
    Column("source_url", Text, nullable=True),
    CheckConstraint("mode IN ('metro', 'bus')", name="ck_stops_mode"),
    CheckConstraint("lat IS NULL OR (lat >= -90 AND lat <= 90)", name="ck_stops_lat"),
    CheckConstraint("lon IS NULL OR (lon >= -180 AND lon <= 180)", name="ck_stops_lon"),
)

# 3. Thứ tự trạm theo tuyến và chiều (phục vụ tra cứu 178 dòng buýt + 14 ga Metro)
route_stops = Table(
    "route_stops",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "route_code",
        String(64),
        ForeignKey("routes.route_code", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("direction", String(16), nullable=False),
    Column("sequence", Integer, nullable=False),
    Column("stop_occurrence_id", String(64), nullable=False, unique=True),
    Column(
        "stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="SET NULL"),
        nullable=True,
    ),
    Column("stop_name", String(255), nullable=False),
    Column("source_url", Text, nullable=True),
    UniqueConstraint("route_code", "direction", "sequence", name="uq_route_stops_order"),
    CheckConstraint("sequence >= 1", name="ck_route_stops_seq_pos"),
)

# 4. Cạnh đồ thị định tuyến (Metro, Buýt, Đi bộ)
route_edges = Table(
    "route_edges",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("edge_key", String(180), nullable=False, unique=True),
    Column(
        "from_stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "to_stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("mode", String(16), nullable=False),
    Column(
        "route_code",
        String(64),
        ForeignKey("routes.route_code", ondelete="SET NULL"),
        nullable=True,
    ),
    Column("bus_ref", String(32), nullable=True),
    Column("minutes", Float, nullable=False),
    Column("distance_m", Float, nullable=True),
    Column("minutes_source", String(128), nullable=True),
    Column("data_label", String(64), nullable=False, default="sample_estimate"),
    CheckConstraint("mode IN ('metro', 'bus', 'walk')", name="ck_route_edges_mode"),
    CheckConstraint("minutes >= 0", name="ck_route_edges_minutes_nonneg"),
    CheckConstraint("distance_m IS NULL OR distance_m >= 0", name="ck_route_edges_dist_nonneg"),
)

# 5. Bảng giá vé (vé đồng giá buýt và bảng OD 14x14 ga Metro theo hình thức thanh toán)
fares = Table(
    "fares",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("fare_key", String(180), nullable=False, unique=True),
    Column(
        "route_code",
        String(64),
        ForeignKey("routes.route_code", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("fare_type", String(16), nullable=False),
    Column("payment_method", String(16), nullable=False, default="cashless"),
    Column(
        "origin_stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="CASCADE"),
        nullable=True,
    ),
    Column(
        "dest_stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="CASCADE"),
        nullable=True,
    ),
    Column("amount_vnd", Integer, nullable=False),
    Column("source_note", Text, nullable=False),
    CheckConstraint("fare_type IN ('flat', 'od')", name="ck_fares_type"),
    CheckConstraint("payment_method IN ('cash', 'cashless')", name="ck_fares_payment"),
    CheckConstraint("amount_vnd >= 0", name="ck_fares_amount_nonneg"),
)

# 6. Người dùng (M06)
users = Table(
    "users",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column("username", String(64), nullable=False, unique=True),
    Column("display_name", String(128), nullable=False),
    Column("email", String(255), nullable=True, unique=True),
    Column("password_hash", String(255), nullable=False),
    Column("role", String(32), nullable=False, default="member"),
    Column("is_active", Boolean, nullable=False, default=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
)

# 7. Hành trình quen thuộc đã lưu (M07)
saved_routes = Table(
    "saved_routes",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("label", String(128), nullable=False),
    Column(
        "origin_stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column(
        "dest_stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="RESTRICT"),
        nullable=False,
    ),
    Column("preferred_criterion", String(16), nullable=False, default="time"),
    Column("payment_method", String(16), nullable=False, default="cashless"),
    Column("default_arrival_time", String(8), nullable=True),
    Column("route_signature", String(255), nullable=True),
    Column("notes", Text, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("user_id", "label", name="uq_saved_routes_user_label"),
    CheckConstraint(
        "preferred_criterion IN ('time', 'fare', 'transfers')",
        name="ck_saved_routes_criterion",
    ),
    CheckConstraint(
        "payment_method IN ('cash', 'cashless')",
        name="ck_saved_routes_payment",
    ),
)

# 8. Nhật ký chuyến đi (M07)
trips = Table(
    "trips",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column(
        "saved_route_id",
        Integer,
        ForeignKey("saved_routes.id", ondelete="SET NULL"),
        nullable=True,
    ),
    Column("route_label", String(255), nullable=False),
    Column(
        "origin_stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="SET NULL"),
        nullable=True,
    ),
    Column("origin_name", String(255), nullable=False),
    Column(
        "dest_stop_code",
        String(64),
        ForeignKey("stops.stop_code", ondelete="SET NULL"),
        nullable=True,
    ),
    Column("dest_name", String(255), nullable=False),
    Column("route_signature", String(255), nullable=True),
    Column("primary_route_code", String(64), nullable=True),
    Column("criterion", String(16), nullable=False, default="time"),
    Column("status", String(16), nullable=False, default="planned"),
    Column("travel_mode", String(16), nullable=False, default="normal"),
    Column("day_type", String(16), nullable=False, default="weekday"),
    Column("target_arrival_at", DateTime(timezone=True), nullable=True),
    Column("recommended_departure_at", DateTime(timezone=True), nullable=True),
    Column("planned_minutes", Float, nullable=True),
    Column("planned_fare_vnd", Integer, nullable=True),
    Column("planned_transfers", Integer, nullable=True),
    Column("started_at", DateTime(timezone=True), nullable=True),
    Column("ended_at", DateTime(timezone=True), nullable=True),
    Column("actual_minutes", Float, nullable=True),
    Column("wait_minutes", Float, nullable=True),
    # NULL = chưa ghi tiền, 0 = vé 0 đồng (hợp lệ)
    Column("actual_fare_vnd", Integer, nullable=True),
    Column("notes", Text, nullable=True),
    Column("data_source", String(16), nullable=False, default="real"),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    CheckConstraint("status IN ('planned', 'in_progress', 'completed')", name="ck_trips_status"),
    CheckConstraint("travel_mode IN ('normal', 'exam')", name="ck_trips_travel_mode"),
    CheckConstraint("day_type IN ('weekday', 'weekend')", name="ck_trips_day_type"),
    CheckConstraint("data_source IN ('real', 'demo_sample')", name="ck_trips_data_source"),
    CheckConstraint("planned_minutes IS NULL OR planned_minutes >= 0", name="ck_trips_planned_min"),
    CheckConstraint("actual_minutes IS NULL OR actual_minutes >= 0", name="ck_trips_actual_min"),
    CheckConstraint("wait_minutes IS NULL OR wait_minutes >= 0", name="ck_trips_wait_min"),
    CheckConstraint("planned_fare_vnd IS NULL OR planned_fare_vnd >= 0", name="ck_trips_planned_fare"),
    CheckConstraint("actual_fare_vnd IS NULL OR actual_fare_vnd >= 0", name="ck_trips_actual_fare"),
)

# 9. Các chặng của từng chuyến đi (M07)
trip_legs = Table(
    "trip_legs",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "trip_id",
        Integer,
        ForeignKey("trips.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("leg_order", Integer, nullable=False),
    Column("mode", String(16), nullable=False),
    Column("route_code", String(64), nullable=True),
    Column("from_stop_code", String(64), nullable=True),
    Column("from_stop_name", String(255), nullable=False),
    Column("to_stop_code", String(64), nullable=True),
    Column("to_stop_name", String(255), nullable=False),
    Column("planned_minutes", Float, nullable=True),
    Column("wait_minutes", Float, nullable=True),
    Column("planned_fare_vnd", Integer, nullable=True),
    Column("actual_minutes", Float, nullable=True),
    Column("is_transfer", Boolean, nullable=False, default=False),
    UniqueConstraint("trip_id", "leg_order", name="uq_trip_legs_order"),
    CheckConstraint("mode IN ('walk', 'bus', 'metro')", name="ck_trip_legs_mode"),
    CheckConstraint("leg_order >= 1", name="ck_trip_legs_order_pos"),
    CheckConstraint("planned_minutes IS NULL OR planned_minutes >= 0", name="ck_trip_legs_pmin"),
    CheckConstraint("actual_minutes IS NULL OR actual_minutes >= 0", name="ck_trip_legs_amin"),
)

# 10. Địa điểm yêu thích (Nhà, Trường, Công ty...)
favorite_places = Table(
    "favorite_places",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("label", String(64), nullable=False),
    Column("category", String(32), nullable=False, default="other"),
    Column("address_text", String(255), nullable=False),
    Column("lat", Float, nullable=True),
    Column("lon", Float, nullable=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("user_id", "label", name="uq_favorite_places_user_label"),
    CheckConstraint("category IN ('home', 'school', 'work', 'other')", name="ck_favorite_places_cat"),
    CheckConstraint("lat IS NULL OR (lat >= -90 AND lat <= 90)", name="ck_favorite_places_lat"),
    CheckConstraint("lon IS NULL OR (lon >= -180 AND lon <= 180)", name="ck_favorite_places_lon"),
)

# 11. Lịch sử tìm kiếm hành trình gần đây
search_history = Table(
    "search_history",
    metadata,
    Column("id", Integer, primary_key=True, autoincrement=True),
    Column(
        "user_id",
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    ),
    Column("origin_query", String(255), nullable=False),
    Column("dest_query", String(255), nullable=True),
    Column("searched_at", DateTime(timezone=True), nullable=False),
)

Index("ix_route_edges_from_to", route_edges.c.from_stop_code, route_edges.c.to_stop_code)
Index("ix_fares_route_payment", fares.c.route_code, fares.c.payment_method)
Index("ix_trips_user_status", trips.c.user_id, trips.c.status)
Index("ix_trips_user_sig", trips.c.user_id, trips.c.route_signature)
Index("ix_trip_legs_trip", trip_legs.c.trip_id)
Index("ix_favorite_places_user", favorite_places.c.user_id)
Index("ix_search_history_user_time", search_history.c.user_id, search_history.c.searched_at)
