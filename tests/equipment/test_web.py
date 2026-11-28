import re
from datetime import date

import pytest
from fastapi.testclient import TestClient

from tests.equipment.test_store import DESK, LAPTOP
from volition.equipment.store import create_asset, get_asset, list_assets
from volition.equipment.web import day_month_year, money, parse_amount

FORM: dict[str, str] = {
    "name": "MacBook Pro 14",
    "category": "computer",
    "boughtOn": "2025-03-12",
    "cost": "2,399",
    "supplier": "Apple",
    "serial": "C02XYZ",
    "notes": "Office",
}


def errors(html: str) -> list[str]:
    return re.findall(r"<li>(.*?)</li>", html)


def test_money_and_dates_format_for_people() -> None:
    assert money(123450) == "£1,234.50"
    assert money(5) == "£0.05"
    assert day_month_year(date(2025, 3, 12)) == "12 Mar 2025"


@pytest.mark.parametrize(("text", "pence"), [("12", 1200), ("12.5", 1250), ("1,234.05", 123405)])
def test_amounts_parse_to_pence(text: str, pence: int) -> None:
    found: list[str] = []
    assert parse_amount(text, "Cost", found) == pence
    assert found == []


@pytest.mark.parametrize("text", ["", "abc", "-1", "1.234", "1000000000"])
def test_other_amounts_are_errors(text: str) -> None:
    found: list[str] = []
    assert parse_amount(text, "Cost", found) is None
    assert found == ["Cost must be an amount such as 12.50"]


# --- List ---


def test_without_assets_the_list_asks_for_one(client: TestClient) -> None:
    page = client.get("/equipment/").text
    assert "No assets yet." in page
    assert 'href="/equipment/new"' in page
    assert "Total paid" not in page


def test_the_list_shows_each_asset_and_the_totals(client: TestClient) -> None:
    laptop = create_asset(LAPTOP)
    create_asset(DESK)
    page = client.get("/equipment/").text
    assert re.findall(r'<span class="figure">(.*?)</span>', page) == ["£3,039.00", "2"]
    assert page.index("MacBook Pro 14") < page.index("Standing desk")
    assert f'<a href="/equipment/{laptop.id}">MacBook Pro 14</a>' in page
    assert "Computer · Apple" in page
    assert '<span class="hint">Furniture</span>' in page
    assert '<td class="date">12 Mar 2025</td>' in page
    assert '<td class="amount">£2,399.00</td>' in page


def test_the_home_page_links_to_assets(client: TestClient) -> None:
    page = client.get("/").text
    assert 'href="/equipment/"' in page
    assert "What the business owns, and what each cost." in page


# --- Form ---


def test_new_asset_form(client: TestClient) -> None:
    page = client.get("/equipment/new").text
    assert '<form id="asset" method="post" action="/equipment/">' in page
    assert '<option value="computer" selected>Computer</option>' in page
    assert "Delete" not in page


def test_adding_an_asset_redirects_to_the_list(client: TestClient) -> None:
    res = client.post("/equipment/", data=FORM, follow_redirects=False)
    assert res.status_code == 303
    assert res.headers["location"] == "/equipment/"
    [stored] = list_assets()
    assert stored.model_dump(exclude={"id"}) == LAPTOP.model_dump()


def test_blank_optional_fields_are_left_out(client: TestClient) -> None:
    body = {**FORM, "supplier": "", "serial": " ", "notes": ""}
    assert client.post("/equipment/", data=body, follow_redirects=False).status_code == 303
    [stored] = list_assets()
    assert (stored.supplier, stored.serial, stored.notes) == (None, None, None)


def test_an_invalid_form_is_re_rendered_with_its_errors_and_values(client: TestClient) -> None:
    res = client.post("/equipment/", data={**FORM, "name": "", "boughtOn": "last year", "cost": "abc"})
    assert res.status_code == 422
    assert errors(res.text) == [
        "Name is required",
        "Date bought must be a date",
        "Cost must be an amount such as 12.50",
    ]
    assert 'value="Apple"' in res.text
    assert 'value="last year"' in res.text
    assert list_assets() == []


def test_schema_errors_on_the_form_are_reported(client: TestClient) -> None:
    res = client.post("/equipment/", data={**FORM, "category": "vehicle"})
    assert res.status_code == 422
    assert re.findall(r"<li>(/\w+) ", res.text) == ["/category"]


def test_editing_an_asset(client: TestClient) -> None:
    stored = create_asset(LAPTOP)
    page = client.get(f"/equipment/{stored.id}").text
    assert '<h1 class="page-title">MacBook Pro 14</h1>' in page
    assert 'value="2399.00"' in page
    assert 'value="2025-03-12"' in page
    assert ">Office</textarea>" in page
    assert f'action="/equipment/{stored.id}/delete"' in page

    res = client.post(f"/equipment/{stored.id}", data={**FORM, "category": "other"}, follow_redirects=False)
    assert res.status_code == 303
    edited = get_asset(stored.id)
    assert edited is not None
    assert edited.category == "other"


def test_editing_an_asset_without_optional_fields_leaves_them_blank(client: TestClient) -> None:
    stored = create_asset(DESK)
    page = client.get(f"/equipment/{stored.id}").text
    assert '<input name="supplier" value=""' in page
    assert '<option value="furniture" selected>Furniture</option>' in page


def test_an_invalid_edit_is_re_rendered_and_leaves_the_asset_unchanged(client: TestClient) -> None:
    stored = create_asset(LAPTOP)
    res = client.post(f"/equipment/{stored.id}", data={**FORM, "name": ""})
    assert res.status_code == 422
    assert errors(res.text) == ["Name is required"]
    assert f'action="/equipment/{stored.id}/delete"' in res.text
    assert get_asset(stored.id) == stored


def test_deleting_an_asset(client: TestClient) -> None:
    stored = create_asset(LAPTOP)
    res = client.post(f"/equipment/{stored.id}/delete", follow_redirects=False)
    assert res.status_code == 303
    assert list_assets() == []


def test_missing_assets_are_404s(client: TestClient) -> None:
    assert client.get("/equipment/nope").status_code == 404
    assert client.post("/equipment/nope", data=FORM).status_code == 404
    assert client.post("/equipment/nope/delete").status_code == 404


def test_the_nav_marks_the_page(client: TestClient) -> None:
    assert '<a href="/equipment/" aria-current="page">All assets</a>' in client.get("/equipment/").text
    assert '<a href="/equipment/new" aria-current="page">New asset</a>' in client.get("/equipment/new").text
