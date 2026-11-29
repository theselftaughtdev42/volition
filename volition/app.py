"""The composition root: the only place that names every module."""

from volition import equipment, invoicing, subscriptions
from volition.core.app import create_app
from volition.upgrade import PRE_MODULE_UPGRADE

app = create_app([invoicing.module, subscriptions.module, equipment.module], PRE_MODULE_UPGRADE)
