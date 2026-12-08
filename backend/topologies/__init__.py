"""Lab topology definitions.

``TOPOLOGY=enterprise`` (default) selects the 10-router enterprise lab,
``TOPOLOGY=isp`` the ISP backbone. Both modules expose the same names
(ROUTER_ROLES, ROUTER_IDS, ISIS_ROUTERS, BGP_ROUTERS, LINKS, HOSTS, LOOPBACKS,
ROUTER_SIDS, ROUTER_IPS, NODE_POS, DEFAULT_FLOW, CONNECTIVITY_*_PRESETS,
SITE_WORDS, LINK_TYPE_WORDS, SITE_PREFER, HOST_ALIAS_RULES, DEMO_INTENT,
isis_net()), so backend/main.py and the intent engine are topology-agnostic.
"""

import importlib
import os

AVAILABLE = ("enterprise", "isp")


def load(name=None):
    name = (name or os.environ.get("TOPOLOGY") or "enterprise").strip().lower()
    if name not in AVAILABLE:
        raise ValueError(f"TOPOLOGY must be one of {AVAILABLE}, got {name!r}")
    return importlib.import_module(f"{__name__}.{name}")


ACTIVE = load()
