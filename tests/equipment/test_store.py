import uuid
from datetime import date

from volition.equipment.models import AssetDetails
from volition.equipment.store import create_asset, delete_asset, get_asset, list_assets, update_asset

LAPTOP = AssetDetails(
    name="MacBook Pro 14",
    category="computer",
    bought_on=date(2025, 3, 12),
    cost=239900,
    supplier="Apple",
    serial="C02XYZ",
    notes="Office",
)
DESK = AssetDetails(name="Standing desk", category="furniture", bought_on=date(2025, 1, 10), cost=64000)


def test_a_created_asset_round_trips_with_a_uuid7_id() -> None:
    created = create_asset(LAPTOP)
    assert uuid.UUID(created.id).version == 7
    assert get_asset(created.id) == created
    assert created.model_dump(exclude={"id"}) == LAPTOP.model_dump()


def test_assets_list_newest_first_then_by_name_ignoring_case() -> None:
    create_asset(DESK)
    for name in ["zeta", "Beta"]:
        create_asset(LAPTOP.model_copy(update={"name": name}))
    assert [a.name for a in list_assets()] == ["Beta", "zeta", "Standing desk"]


def test_updating_replaces_every_field() -> None:
    created = create_asset(LAPTOP)
    updated = update_asset(created.id, DESK)
    assert updated is not None
    assert get_asset(created.id) == updated
    assert (updated.name, updated.supplier, updated.serial, updated.notes) == ("Standing desk", None, None, None)


def test_updating_or_deleting_a_missing_asset_says_so() -> None:
    assert update_asset("nope", LAPTOP) is None
    assert delete_asset("nope") is False
    assert get_asset("nope") is None


def test_deleting_an_asset() -> None:
    created = create_asset(LAPTOP)
    assert delete_asset(created.id) is True
    assert list_assets() == []
