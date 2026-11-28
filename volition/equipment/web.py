"""The pages: the list of assets (/equipment/) and the form that adds and edits them."""

import re
from datetime import date
from typing import Any

from fastapi import APIRouter, HTTPException, Response
from fastapi.responses import HTMLResponse, RedirectResponse

from volition.core.errors import ValidationError
from volition.core.modules import NavLink
from volition.core.web.deps import FormDep
from volition.core.web.forms import FormBody, field, validate_form
from volition.core.web.shell import Shell, ShellDep
from volition.equipment.models import CATEGORIES, AssetDetails, AssetRecord
from volition.equipment.store import create_asset, delete_asset, get_asset, list_assets, update_asset
from volition.equipment.templates import SLUG, templates

NAV = (NavLink("All assets", "/"), NavLink("New asset", "/new"))

PREFIX = f"/{SLUG}"

router = APIRouter()


def money(pence: int) -> str:
    """e.g. "£1,234.50"."""
    return f"£{pence // 100:,}.{pence % 100:02d}"


def day_month_year(day: date) -> str:
    """e.g. "3 Dec 2026"."""
    return f"{day.day} {day:%b %Y}"


templates.filters["money"] = money
templates.filters["dmy"] = day_month_year


def _render(template: str, shell: Shell, **context: Any) -> str:
    return templates.get_template(f"{SLUG}/{template}").render(shell=shell, categories=CATEGORIES, **context)


def _see_list() -> RedirectResponse:
    # 303 so the browser follows a form POST with a GET.
    return RedirectResponse(f"{PREFIX}/", status_code=303)


@router.get("/", response_class=HTMLResponse)
def index(shell: ShellDep) -> HTMLResponse:
    assets = list_assets()
    total = sum(a.cost for a in assets)
    return HTMLResponse(_render("list.html", shell, assets=assets, total=total))


@router.get("/new", response_class=HTMLResponse)
def new_form(shell: ShellDep) -> HTMLResponse:
    return HTMLResponse(render_form(shell, form_values()))


@router.post("/", response_model=None)
def add(form: FormDep, shell: ShellDep) -> Response:
    try:
        create_asset(parse_form(form))
    except ValidationError as e:
        return HTMLResponse(render_form(shell, submitted_values(form), errors=e.errors), status_code=422)
    return _see_list()


@router.get("/{asset_id}", response_class=HTMLResponse)
def edit_form(asset_id: str, shell: ShellDep) -> HTMLResponse:
    asset = get_asset(asset_id)
    if asset is None:
        raise HTTPException(404, "No such asset")
    return HTMLResponse(render_form(shell, form_values(asset), asset_id))


@router.post("/{asset_id}", response_model=None)
def save(asset_id: str, form: FormDep, shell: ShellDep) -> Response:
    try:
        saved = update_asset(asset_id, parse_form(form))
    except ValidationError as e:
        return HTMLResponse(render_form(shell, submitted_values(form), asset_id, e.errors), status_code=422)
    if saved is None:
        raise HTTPException(404, "No such asset")
    return _see_list()


@router.post("/{asset_id}/delete")
def remove(asset_id: str) -> RedirectResponse:
    if not delete_asset(asset_id):
        raise HTTPException(404, "No such asset")
    return _see_list()


def render_form(
    shell: Shell, values: dict[str, Any], asset_id: str | None = None, errors: list[str] | None = None
) -> str:
    return _render("form.html", shell, values=values, asset_id=asset_id, errors=errors or [])


def form_values(asset: AssetRecord | None = None) -> dict[str, Any]:
    """Values for the form: a stored asset's, or blanks for a new one."""
    if asset is None:
        return {"category": "computer"}
    return {
        "name": asset.name,
        "category": asset.category,
        "boughtOn": asset.bought_on.isoformat(),
        "cost": f"{asset.cost // 100}.{asset.cost % 100:02d}",
        "supplier": asset.supplier or "",
        "serial": asset.serial or "",
        "notes": asset.notes or "",
    }


_FIELDS = ("name", "category", "boughtOn", "cost", "supplier", "serial", "notes")


def submitted_values(body: FormBody) -> dict[str, Any]:
    """A submission as values for re-rendering the form, e.g. alongside its errors."""
    return {key: field(body, key) for key in _FIELDS}


# At most 9 digits of pounds, so the pence fit MAX_PENCE.
_AMOUNT = re.compile(r"([0-9]{1,9})(?:\.([0-9]{1,2}))?", re.ASCII)


def parse_amount(text: str, label: str, errors: list[str]) -> int | None:
    """ "12", "12.5" or "12.50" as pence, else None with a message appended to `errors`."""
    match = _AMOUNT.fullmatch(text.replace(",", ""))
    if match is None:
        errors.append(f"{label} must be an amount such as 12.50")
        return None
    return int(match[1]) * 100 + int((match[2] or "0").ljust(2, "0"))


def parse_form(body: FormBody) -> AssetDetails:
    """A form submission as valid AssetDetails, or raises ValidationError."""
    errors: list[str] = []
    if not field(body, "name"):
        errors.append("Name is required")
    bought_on = field(body, "boughtOn")
    try:
        date.fromisoformat(bought_on)
    except ValueError:
        errors.append("Date bought must be a date")
    cost = parse_amount(field(body, "cost"), "Cost", errors)
    if errors:
        raise ValidationError("asset", errors)
    asset = {
        "name": field(body, "name"),
        "category": field(body, "category"),
        "boughtOn": bought_on,
        "cost": cost,
        "supplier": field(body, "supplier") or None,
        "serial": field(body, "serial") or None,
        "notes": field(body, "notes") or None,
    }
    return validate_form(AssetDetails, asset, "asset")
