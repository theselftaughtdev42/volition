"""The Jinja2 environment for the equipment module's templates (as "equipment/...")."""

from pathlib import Path

from volition.core.templates import environment

SLUG = "equipment"
TEMPLATES = Path(__file__).resolve().parent / "templates"

templates = environment({SLUG: TEMPLATES})
