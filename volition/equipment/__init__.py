"""The equipment module: what the business owns (computers, furniture and so on) and what each cost to buy.

Its slug is "equipment" because /assets serves the app's static files. Depreciation is left out until the
accountant's method is confirmed (#46).
"""

from volition.core.modules import Module
from volition.equipment.store import MIGRATIONS
from volition.equipment.templates import SLUG, TEMPLATES
from volition.equipment.web import NAV, router

module = Module(
    slug=SLUG,
    title="Assets",
    description="What the business owns, and what each cost.",
    router=router,
    nav=NAV,
    migrations=MIGRATIONS,
    templates=TEMPLATES,
)
