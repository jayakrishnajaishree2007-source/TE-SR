"""Topology access for intent validation.

Two ways to build a :class:`Topology`:

* :func:`load_enterprise_topology` - used by ``backend/main.py``. It takes the
  backend's own enterprise definition (``ROUTER_ROLES``/``TOPOLOGY_METADATA``
  nodes, ``ENTERPRISE_LINKS``, ``ENTERPRISE_HOSTS``, ``ROUTER_SIDS``), so the
  intent engine validates against exactly the network the path engine, the
  live IS-IS views and the lab configs use: IS-IS metrics, link types,
  router roles/sites, 10.0.0.n loopbacks and the host LANs.
* :func:`load_topology` - reads ``topology.clab.yml`` (the file Containerlab
  deploys). Nodes that do not look like routers (``R1``, ``PE2``...) are
  treated as hosts attached to their single neighbour.

Hosts, sites and roles are exposed as *aliases* ("branch-B users", "the
internet", "DC", "core-2") that resolve to the router they hang off, and link
types are exposed as *link aliases* ("the VPN", "MPLS") that resolve to link
ids, so intents can name them.
"""

from __future__ import annotations

import heapq
import os
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Set, Tuple

DEFAULT_CLAB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "topology.clab.yml",
)

_ROUTER_NAME_RE = re.compile(r"^[A-Za-z]{1,4}-?\d{1,3}$")

# Site -> words people use for it, and the router that represents the site
# when a request names the site rather than a router or host.
_SITE_WORDS = {
    "internet": ["internet", "the internet", "internet edge", "inet"],
    "hq": ["hq", "headquarters", "head office", "campus", "hq campus"],
    "datacenter": ["dc", "data center", "data centre", "datacenter", "datacentre"],
    "branch-a": ["branch-a", "branch a", "branch 1"],
    "branch-b": ["branch-b", "branch b", "branch 2"],
}
# Link type -> phrases. "vpn" means the internet-VPN backup circuits.
_ENTERPRISE_HOST_RULES = [
    (r"(br)-([ab])-users$", r"branch[- ]?{1} (?:users?|clients?|lan|office)"),
    (r"hq-users-([ab])$", r"hq (?:users? )?(?:floor )?{0}"),
    (r"dc-srv-([ab])$", r"(?:(?:the )?dc )?(?:servers? )?(?:in )?pod {0}"),
    (r"dc-srv-([ab])$", r"(?:the )?dc servers? {0}"),
]
_LINK_TYPE_WORDS = {
    "wan-vpn": ["vpn", "the vpn", "vpn links", "vpn backup", "internet-vpn", "internet vpn", "vpn tunnels?", "vpn circuits?"],
    "wan-mpls": ["mpls", "mpls wan", "mpls circuits?", "mpls links?"],
    "branch-metro": ["metro", "metro backup", "metro link", "branch metro"],
    "dci": ["dci", "data ?cent(?:er|re) interconnect"],
}


@dataclass
class Topology:
    routers: List[str]
    links: List[Tuple[str, str]]
    link_capacity_mbps: Dict[Tuple[str, str], float] = field(default_factory=dict)
    node_sids: Dict[str, int] = field(default_factory=dict)
    source_file: Optional[str] = None
    # Enterprise detail (optional; empty when built from the clab file alone)
    link_metrics: Dict[Tuple[str, str], int] = field(default_factory=dict)
    link_info: Dict[Tuple[str, str], Dict[str, Any]] = field(default_factory=dict)
    node_info: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    hosts: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    site_routers: Dict[str, str] = field(default_factory=dict)
    # Topology vocabulary (backend/topologies/<name>.py); defaults = enterprise words
    site_words: Dict[str, List[str]] = field(default_factory=lambda: dict(_SITE_WORDS))
    link_type_words: Dict[str, List[str]] = field(default_factory=lambda: dict(_LINK_TYPE_WORDS))
    host_alias_rules: List[Tuple[str, str]] = field(default_factory=list)
    no_transit: Set[str] = field(default_factory=set)      # route reflectors (IS-IS overload bit)
    external: Set[str] = field(default_factory=set)        # eBGP neighbours / IXP: leave the AS once

    def __post_init__(self) -> None:
        self._adj: Dict[str, Set[str]] = {r: set() for r in self.routers}
        for a, b in self.links:
            self._adj.setdefault(a, set()).add(b)
            self._adj.setdefault(b, set()).add(a)
        self._lookup = {r.upper(): r for r in self.routers}
        self.aliases: Dict[str, Dict[str, Any]] = self._build_aliases()
        self.link_aliases: Dict[str, Dict[str, Any]] = self._build_link_aliases()

    # ----------------------------------------------------------------- aliases
    def _build_aliases(self) -> Dict[str, Dict[str, Any]]:
        """phrase (regex, lower-case) -> {router, kind, name, label}."""
        out: Dict[str, Dict[str, Any]] = {}

        def add(pattern: str, router: str, kind: str, name: str, label: str) -> None:
            if router in self._adj and pattern not in out:
                out[pattern] = {"router": router, "kind": kind, "name": name, "label": label}

        for hid, h in self.hosts.items():
            r, label = h.get("router"), h.get("label") or hid
            add(re.escape(hid.lower()), r, "host", hid, label)
            add(re.escape(label.lower()), r, "host", hid, label)
            short = re.sub(r"\s*\(.*?\)\s*", "", label).strip().lower()  # "DC servers pod A (app)" -> "dc servers pod a"
            if short and short != label.lower():
                add(re.escape(short), r, "host", hid, label)
            rules = self.host_alias_rules or _ENTERPRISE_HOST_RULES
            for rx, template in rules:
                m = re.match(rx, hid)
                if m:  # e.g. br-b-users -> "branch-b users", sub-n1 -> "north subscribers 1"
                    add(template.format(*m.groups()), r, "host", hid, label)
        for r, info in self.node_info.items():
            role, label = info.get("role_key") or info.get("role"), info.get("label") or r
            if role:
                add(re.escape(role.lower()).replace(r"\-", "[- ]?"), r, "role", role, label)
            if info.get("loopback"):
                add(re.escape(info["loopback"]), r, "loopback", info["loopback"], label)
        for site, r in self.site_routers.items():
            for w in self.site_words.get(site, [site]):
                add(w, r, "site", site, f"{site} (via {r})")
        return out

    def _build_link_aliases(self) -> Dict[str, Dict[str, Any]]:
        out: Dict[str, Dict[str, Any]] = {}
        by_type: Dict[str, List[str]] = {}
        for key, info in self.link_info.items():
            if info.get("type"):
                by_type.setdefault(info["type"], []).append(info["id"])
            if info.get("id"):
                out[re.escape(info["id"].lower())] = {"links": [info["id"]], "label": f"link {info['id']}"}
        for ltype, words in self.link_type_words.items():
            ids = sorted(by_type.get(ltype, []), key=lambda x: (re.sub(r"\d", "", x), int(re.sub(r"\D", "", x) or 0)))
            if ids:
                for w in words:
                    out.setdefault(w, {"links": ids, "label": f"{ltype} links ({', '.join(ids)})"})
        return out

    def find_aliases(self, text: str) -> List[Dict[str, Any]]:
        """Non-overlapping alias matches in ``text``, longest phrase first."""
        hits = []
        for pat, info in self.aliases.items():
            for m in re.finditer(r"(?<![\w.-])(?:" + pat + r")(?![\w-]|\.\d)", text, re.IGNORECASE):
                hits.append((m.start(), m.end(), m.group(0), info))
        hits.sort(key=lambda h: (-(h[1] - h[0]), h[0]))
        kept: List[Tuple[int, int, str, Dict[str, Any]]] = []
        for h in hits:
            if all(h[1] <= k[0] or h[0] >= k[1] for k in kept):
                kept.append(h)
        kept.sort(key=lambda h: h[0])
        return [{"start": s, "end": e, "raw": raw, **info} for s, e, raw, info in kept]

    def find_link_aliases(self, text: str) -> List[Dict[str, Any]]:
        hits = []
        for pat, info in self.link_aliases.items():
            for m in re.finditer(r"(?<![\w-])(?:" + pat + r")(?![\w-])", text, re.IGNORECASE):
                hits.append((m.start(), m.end(), m.group(0), info))
        hits.sort(key=lambda h: (-(h[1] - h[0]), h[0]))
        kept: List[Tuple[int, int, str, Dict[str, Any]]] = []
        for h in hits:
            if all(h[1] <= k[0] or h[0] >= k[1] for k in kept):
                kept.append(h)
        kept.sort(key=lambda h: h[0])
        return [{"start": s, "end": e, "raw": raw, **info} for s, e, raw, info in kept]

    # ------------------------------------------------------------------ lookup
    def has_router(self, name: str) -> bool:
        return name is not None and name.upper() in self._lookup

    def canonical(self, name: str) -> Optional[str]:
        """Router name for a router, host id or alias ("br-b-users" -> "R10")."""
        if name is None:
            return None
        r = self._lookup.get(name.upper())
        if r:
            return r
        h = self.hosts.get(name.strip().lower())
        if h:
            return h.get("router")
        for a in self.find_aliases(name.strip()):
            if a["start"] == 0 and a["end"] == len(name.strip()):
                return a["router"]
        return None

    def neighbors(self, name: str) -> List[str]:
        return sorted(self._adj.get(name, set()), key=_router_sort_key)

    def capacity(self, a: str, b: str) -> Optional[float]:
        return self.link_capacity_mbps.get((a, b)) or self.link_capacity_mbps.get((b, a))

    def metric(self, a: str, b: str) -> Optional[int]:
        return self.link_metrics.get((a, b)) or self.link_metrics.get((b, a))

    def link(self, a: str, b: str) -> Dict[str, Any]:
        return self.link_info.get((a, b)) or self.link_info.get((b, a)) or {}

    def link_id(self, a: str, b: str) -> Optional[str]:
        return self.link(a, b).get("id")

    @property
    def max_link_capacity_mbps(self) -> Optional[float]:
        return max(self.link_capacity_mbps.values()) if self.link_capacity_mbps else None

    @property
    def metric_weighted(self) -> bool:
        return bool(self.link_metrics)

    # ------------------------------------------------------------------- paths
    def path_links(self, path: List[str]) -> List[str]:
        return [lid for lid in (self.link_id(a, b) for a, b in zip(path, path[1:])) if lid]

    def uses_links(self, path: List[str], link_ids: Iterable[str]) -> List[str]:
        bad = set(link_ids)
        return [lid for lid in self.path_links(path) if lid in bad]

    def path_metric(self, path: List[str]) -> Optional[int]:
        if not self.link_metrics or len(path) < 2:
            return None
        ms = [self.metric(a, b) for a, b in zip(path, path[1:])]
        return None if any(m is None for m in ms) else sum(ms)

    def shortest_path(self, src: str, dst: str, exclude: Iterable[str] = (),
                      exclude_links: Iterable[str] = ()) -> List[str]:
        """Shortest path never entering excluded nodes or links.

        IS-IS metric-weighted (Dijkstra; ties broken by hop count, then name -
        the same rule as ``main.find_shortest_path``) when link metrics are
        known, otherwise fewest hops (BFS).
        """
        blocked = set(exclude) - {src, dst}
        bad_links = set(exclude_links)
        if src not in self._adj or dst not in self._adj:
            return []
        if src == dst:
            return [src]

        def ok(a: str, b: str, path: Optional[List[str]] = None) -> bool:
            if bad_links and self.link_id(a, b) in bad_links:
                return False
            if b in self.no_transit and b != dst:
                return False
            if path is not None and b not in self.external and a in self.external \
                    and any(n not in self.external for n in path):
                return False        # left the AS -> never re-enter
            return True

        if self.link_metrics:
            heap = [(0, 1, [src])]
            settled: Set[str] = set()
            while heap:
                cost, hops, path = heapq.heappop(heap)
                node = path[-1]
                if node == dst:
                    return path
                if node in settled:
                    continue
                settled.add(node)
                for nb in self.neighbors(node):
                    if nb in blocked or nb in settled or nb in path or not ok(node, nb, path):
                        continue
                    heapq.heappush(heap, (cost + (self.metric(node, nb) or 10 ** 6), hops + 1, path + [nb]))
            return []

        queue = deque([[src]])
        seen = {src} | blocked
        while queue:
            path = queue.popleft()
            for nb in self.neighbors(path[-1]):
                if nb in seen or not ok(path[-1], nb, path):
                    continue
                if nb == dst:
                    return path + [nb]
                seen.add(nb)
                queue.append(path + [nb])
        return []

    def path_via(self, src: str, dst: str, waypoints: List[str], exclude: Iterable[str] = (),
                 exclude_links: Iterable[str] = ()) -> List[str]:
        """Concatenate shortest segments src -> w1 -> ... -> dst."""
        stops = [src] + list(waypoints) + [dst]
        full: List[str] = [src]
        for a, b in zip(stops, stops[1:]):
            seg = self.shortest_path(a, b, exclude, exclude_links)
            if not seg:
                return []
            full.extend(seg[1:])
        return full

    def bottleneck_capacity(self, path: List[str]) -> Optional[float]:
        caps = [self.capacity(a, b) for a, b in zip(path, path[1:])]
        caps = [c for c in caps if c is not None]
        return min(caps) if caps else None

    def to_dict(self) -> dict:
        return {
            "routers": self.routers,
            "links": [{"a": a, "b": b, "capacity_mbps": self.capacity(a, b), "metric": self.metric(a, b),
                       "id": self.link(a, b).get("id"), "type": self.link(a, b).get("type")} for a, b in self.links],
            "nodes": {r: self.node_info.get(r, {}) for r in self.routers} if self.node_info else {},
            "hosts": self.hosts,
            "sites": self.site_routers,
            "path_metric": "isis" if self.link_metrics else "hops",
            "source_file": os.path.basename(self.source_file) if self.source_file else None,
        }


def _router_sort_key(name: str):
    m = re.match(r"([A-Za-z]+)(\d+)$", name)
    return (m.group(1), int(m.group(2))) if m else (name, 0)


def _parse_clab_text(text: str) -> Tuple[List[str], List[Tuple[str, str]]]:
    """Parse the nodes and links of a Containerlab file (routers and hosts).

    Uses PyYAML when it is installed and falls back to a small line parser
    that understands the layout Containerlab files use.
    """
    try:
        import yaml  # type: ignore

        data = yaml.safe_load(text) or {}
        topo = data.get("topology", {}) or {}
        nodes = list((topo.get("nodes") or {}).keys())
        links = []
        for link in topo.get("links") or []:
            eps = link.get("endpoints") or []
            if len(eps) == 2:
                links.append((eps[0].split(":")[0], eps[1].split(":")[0]))
        return nodes, links
    except ImportError:
        pass

    nodes: List[str] = []
    links: List[Tuple[str, str]] = []
    section = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        if stripped == "nodes:":
            section = "nodes"
            continue
        if stripped == "links:":
            section = "links"
            continue
        if section == "nodes":
            m = re.match(r"^ {4}([A-Za-z0-9_\-]+):\s*$", line)
            if m:
                nodes.append(m.group(1))
            elif re.match(r"^ {0,2}\S", line):
                section = None
        elif section == "links":
            m = re.search(r"endpoints:\s*\[\s*\"?([^\":,\]]+):[^\",\]]*\"?\s*,\s*\"?([^\":,\]]+):", line)
            if m:
                links.append((m.group(1).strip(), m.group(2).strip()))
    return nodes, links


def split_routers_hosts(nodes: List[str], links: List[Tuple[str, str]]):
    """Separate router nodes from hosts. Returns (routers, router_links, {host: router})."""
    routers = [n for n in nodes if _ROUTER_NAME_RE.match(n)]
    rset = set(routers)
    router_links = [(a, b) for a, b in links if a in rset and b in rset]
    hosts: Dict[str, str] = {}
    for a, b in links:
        if a in rset and b not in rset:
            hosts[b] = a
        elif b in rset and a not in rset:
            hosts[a] = b
    return routers, router_links, hosts


def load_topology(
    path: Optional[str] = None,
    link_capacity_mbps: Optional[Dict[Tuple[str, str], float]] = None,
    node_sids: Optional[Dict[str, int]] = None,
) -> Topology:
    path = path or os.environ.get("INTENT_TOPOLOGY_FILE") or DEFAULT_CLAB_PATH
    with open(path, "r", encoding="utf-8") as fh:
        nodes, links = _parse_clab_text(fh.read())
    routers, router_links, host_map = split_routers_hosts(nodes, links)
    if not routers:
        raise ValueError(f"No routers found in topology file {path}")
    routers = sorted(routers, key=_router_sort_key)
    return Topology(
        routers=routers,
        links=router_links,
        link_capacity_mbps=dict(link_capacity_mbps or {}),
        node_sids=dict(node_sids or {}),
        source_file=path,
        hosts={h: {"router": r, "label": h} for h, r in host_map.items()},
    )


def load_enterprise_topology(
    nodes: List[Dict[str, Any]],
    links: List[Dict[str, Any]],
    hosts: List[Dict[str, Any]] = (),
    node_sids: Optional[Dict[str, int]] = None,
    source: str = "backend.main ENTERPRISE_* topology",
    vocabulary: Optional[Any] = None,
) -> Topology:
    """Build the topology from the backend's enterprise definition.

    ``nodes``: TOPOLOGY_METADATA["nodes"] (id, role/role_key, label, site, group, loopback)
    ``links``: ENTERPRISE_LINKS (id, source, target, metric, capacity_mbps, type, meaning)
    ``hosts``: ENTERPRISE_HOSTS (id, label, role, site, router, subnet, ip)
    """
    routers = sorted([n["id"] for n in nodes], key=_router_sort_key)
    node_info = {}
    for n in nodes:
        label = n.get("role") if n.get("role_key") else n.get("label")
        node_info[n["id"]] = {"role_key": n.get("role_key") or n.get("role"), "label": label or n["id"],
                              "site": n.get("site"), "group": n.get("group"), "loopback": n.get("loopback")}
    pairs, caps, metrics, info = [], {}, {}, {}
    for l in links:
        k = (l["source"], l["target"])
        pairs.append(k)
        if l.get("capacity_mbps") is not None:
            caps[k] = float(l["capacity_mbps"])
        if l.get("metric") is not None:
            metrics[k] = int(l["metric"])
        info[k] = {"id": l.get("id"), "type": l.get("type"), "meaning": l.get("meaning")}
    host_map = {h["id"]: {"router": h["router"], "label": h.get("label") or h["id"], "role": h.get("role"),
                          "site": h.get("site"), "subnet": h.get("subnet"), "ip": h.get("ip")} for h in hosts}
    # A site is represented by its core/edge router: the internet by the internet edge, a branch by its WAN
    # router, HQ by Core-1 and the data center by Core-2 (where present).
    site_routers: Dict[str, str] = {}
    prefer = getattr(vocabulary, "SITE_PREFER", None) or {
        "internet": ["internet-edge"], "hq-dmz": ["internet-edge"], "hq": ["core-1"], "datacenter": ["core-2"],
        "branch-a": ["branch-a"], "branch-b": ["branch-b"]}
    for site, roles in prefer.items():
        for r, ni in node_info.items():
            if ni.get("role_key") in roles and (site not in site_routers) and \
                    (ni.get("site") in (site, None) or site not in {x.get("site") for x in node_info.values()}):
                site_routers[site] = r
    for h in host_map.values():
        if h.get("site") and h["site"] not in site_routers:
            site_routers[h["site"]] = h["router"]
    extra = {}
    if vocabulary is not None:
        extra = {"site_words": dict(getattr(vocabulary, "SITE_WORDS", _SITE_WORDS)),
                 "link_type_words": dict(getattr(vocabulary, "LINK_TYPE_WORDS", _LINK_TYPE_WORDS)),
                 "host_alias_rules": list(getattr(vocabulary, "HOST_ALIAS_RULES", []))}
    no_transit = {r for r, ni in node_info.items() if ni.get("role_key") == "route-reflector"}
    external = {r for r, ni in node_info.items() if ni.get("group") in ("external", "ixp")}
    return Topology(routers=routers, links=pairs, link_capacity_mbps=caps, node_sids=dict(node_sids or {}),
                    source_file=None, link_metrics=metrics, link_info=info, node_info=node_info,
                    hosts=host_map, site_routers=site_routers, no_transit=no_transit, external=external, **extra)
