"""Configurable plan architecture. Prices are deliberately unset and no billing is active.

Override with PRISM_PLANS_FILE=/path/to/plans.json."""
import json
import os

DEFAULT_PLANS = {
    "free": {"price": None, "audits_per_month": 5, "audit_types": ["quick", "reference", "full"], "exports": ["md", "json", "csv"]},
    "researcher": {"price": None, "audits_per_month": 100, "audit_types": "all", "exports": "all"},
    "professional": {"price": None, "audits_per_month": 500, "audit_types": "all", "exports": "all"},
    "institutional": {"price": None, "audits_per_month": None, "audit_types": "all", "exports": "all"},
}


def load() -> dict:
    path = os.environ.get("PRISM_PLANS_FILE")
    if path:
        with open(path) as fh:
            return json.load(fh)
    return DEFAULT_PLANS
