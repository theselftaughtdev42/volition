"""The assets table: its schema (one script per version: append new steps, never edit applied ones) and CRUD."""

import sqlite3
import uuid

from volition.core.store.db import transaction
from volition.equipment.models import AssetDetails, AssetRecord

MIGRATIONS = (
    """
    CREATE TABLE equipment_assets (
        id TEXT PRIMARY KEY,
        name TEXT NOT NULL,
        category TEXT NOT NULL CHECK (category IN ('computer', 'phone', 'furniture', 'other')),
        -- ISO date.
        bought_on TEXT NOT NULL,
        -- GBP pence.
        cost INTEGER NOT NULL CHECK (cost >= 0),
        supplier TEXT,
        serial TEXT,
        notes TEXT
    ) STRICT;
    """,
)

_COLUMNS = ("name", "category", "bought_on", "cost", "supplier", "serial", "notes")


def _record(row: sqlite3.Row) -> AssetRecord:
    return AssetRecord.model_validate(dict(row), strict=False)


def _values(asset_id: str, details: AssetDetails) -> dict[str, object]:
    return {"id": asset_id, **details.model_dump(include=set(_COLUMNS), mode="json")}


def list_assets() -> list[AssetRecord]:
    """Most recently bought first, then by name."""
    with transaction() as conn:
        rows = conn.execute(
            "SELECT * FROM equipment_assets ORDER BY bought_on DESC, name COLLATE NOCASE, id"
        ).fetchall()
    return [_record(row) for row in rows]


def get_asset(asset_id: str) -> AssetRecord | None:
    with transaction() as conn:
        row = conn.execute("SELECT * FROM equipment_assets WHERE id = ?", (asset_id,)).fetchone()
    return None if row is None else _record(row)


def create_asset(details: AssetDetails) -> AssetRecord:
    asset_id = str(uuid.uuid7())
    with transaction() as conn:
        conn.execute(
            "INSERT INTO equipment_assets (id, name, category, bought_on, cost, supplier, serial, notes) VALUES"
            " (:id, :name, :category, :bought_on, :cost, :supplier, :serial, :notes)",
            _values(asset_id, details),
        )
    return AssetRecord(id=asset_id, **dict(details))


def update_asset(asset_id: str, details: AssetDetails) -> AssetRecord | None:
    """None if there is no such asset."""
    with transaction() as conn:
        cursor = conn.execute(
            "UPDATE equipment_assets SET name = :name, category = :category, bought_on = :bought_on, cost = :cost,"
            " supplier = :supplier, serial = :serial, notes = :notes WHERE id = :id",
            _values(asset_id, details),
        )
    return None if cursor.rowcount == 0 else AssetRecord(id=asset_id, **dict(details))


def delete_asset(asset_id: str) -> bool:
    """False if there was no such asset."""
    with transaction() as conn:
        return conn.execute("DELETE FROM equipment_assets WHERE id = ?", (asset_id,)).rowcount > 0
