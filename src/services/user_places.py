"""Quản lý địa điểm yêu thích (Nhà, Trường, Công ty) và lịch sử tìm kiếm gần đây của từng người dùng."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, and_, delete, desc, select, update

from src.db import favorite_places, now_vn, search_history

PLACE_CATEGORY_ICONS: dict[str, str] = {
    "home": "🏠",
    "school": "🎓",
    "work": "🏢",
    "other": "📍",
}


def save_favorite_place(
    engine: Engine,
    user_id: int,
    label: str,
    address_text: str,
    category: str = "other",
    lat: float | None = None,
    lon: float | None = None,
) -> dict[str, Any]:
    """Lưu hoặc cập nhật địa điểm quen thuộc (vd: Nhà, Trường, Công ty)."""
    clean_label = label.strip()[:64]
    clean_addr = address_text.strip()[:255]
    if not clean_label or not clean_addr:
        raise ValueError("Tên địa điểm và địa chỉ không được để trống.")
    cat = category if category in PLACE_CATEGORY_ICONS else "other"
    now = now_vn()

    with engine.begin() as conn:
        existing = conn.execute(
            select(favorite_places).where(
                and_(favorite_places.c.user_id == user_id, favorite_places.c.label == clean_label)
            )
        ).mappings().first()
        if existing is not None:
            conn.execute(
                update(favorite_places)
                .where(favorite_places.c.id == existing["id"])
                .values(
                    category=cat,
                    address_text=clean_addr,
                    lat=lat,
                    lon=lon,
                    updated_at=now,
                )
            )
            pid = int(existing["id"])
        else:
            res = conn.execute(
                favorite_places.insert().values(
                    user_id=user_id,
                    label=clean_label,
                    category=cat,
                    address_text=clean_addr,
                    lat=lat,
                    lon=lon,
                    created_at=now,
                    updated_at=now,
                )
            )
            pid = int(res.inserted_primary_key[0])
        row = conn.execute(select(favorite_places).where(favorite_places.c.id == pid)).mappings().one()
    return dict(row)


def list_favorite_places(engine: Engine, user_id: int) -> list[dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(favorite_places)
            .where(favorite_places.c.user_id == user_id)
            .order_by(favorite_places.c.category, favorite_places.c.label)
        ).mappings().all()
    return [dict(r) for r in rows]


def delete_favorite_place(engine: Engine, user_id: int, place_id: int) -> bool:
    with engine.begin() as conn:
        row = conn.execute(
            select(favorite_places.c.user_id).where(favorite_places.c.id == place_id)
        ).first()
        if row is None:
            return False
        if int(row[0]) != int(user_id):
            raise PermissionError("Bạn không có quyền xóa địa điểm của người dùng khác.")
        conn.execute(delete(favorite_places).where(favorite_places.c.id == place_id))
        return True


def record_search_history(
    engine: Engine,
    user_id: int,
    origin_query: str,
    dest_query: str | None = None,
    max_items: int = 12,
) -> None:
    """Ghi nhận tìm kiếm gần đây (gộp trùng liên tiếp và giới hạn số dòng lưu)."""
    origin_clean = origin_query.strip()[:255]
    dest_clean = (dest_query or "").strip()[:255] or None
    if not origin_clean:
        return
    now = now_vn()

    with engine.begin() as conn:
        # Xóa bản ghi trùng cũ để đưa tìm kiếm mới nhất lên đầu
        conn.execute(
            delete(search_history).where(
                and_(
                    search_history.c.user_id == user_id,
                    search_history.c.origin_query == origin_clean,
                    search_history.c.dest_query == dest_clean
                    if dest_clean is not None
                    else search_history.c.dest_query.is_(None),
                )
            )
        )
        conn.execute(
            search_history.insert().values(
                user_id=user_id,
                origin_query=origin_clean,
                dest_query=dest_clean,
                searched_at=now,
            )
        )
        # Giữ tối đa max_items bản ghi mới nhất
        ids = conn.execute(
            select(search_history.c.id)
            .where(search_history.c.user_id == user_id)
            .order_by(desc(search_history.c.searched_at), desc(search_history.c.id))
        ).scalars().all()
        if len(ids) > max_items:
            conn.execute(delete(search_history).where(search_history.c.id.in_(ids[max_items:])))


def list_search_history(engine: Engine, user_id: int, limit: int = 6) -> list[dict[str, Any]]:
    with engine.connect() as conn:
        rows = conn.execute(
            select(search_history)
            .where(search_history.c.user_id == user_id)
            .order_by(desc(search_history.c.searched_at), desc(search_history.c.id))
            .limit(limit)
        ).mappings().all()
    return [dict(r) for r in rows]
