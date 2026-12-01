"""Topology access for intent validation.

The authoritative router list comes from ``topology.clab.yml`` (the file
Containerlab deploys). Link capacities and node SIDs are not part of that
file, so the backend passes them in from its existing metadata
(``TOPOLOGY_METADATA`` and ``ROUTER_SIDS`` in ``main.py``).
"""

from __future__ import annotations

import os
import re
from collections import deque
from dataclasses import dataclass, field
from typing import Dict, Iterable, List, Optional, Set, Tuple

DEFAULT_CLAB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
    "topology.clab.yml",
)


@dataclass
class Topology:
    routers: List[str]
    links: List[Tuple[str, str]]
    link_capacity_mbps: Dict[Tuple[str, str], float] = field(default_factory=dict)
    node_sids: Dict[str, int] = field(default_factory=dict)
    source_file: Optional[str] = None

    def __post_init__(self) -> None:
        self._adj: Dict[str, Set[str]] = {r: set() for r in self.routers}
        for a, b in self.links:
            self._adj.setdefault(a, set()).add(b)
            self._adj.setdefault(b, set()).add(a)
        self._lookup = {r.upper(): r for r in self.routers}

    # ------------------------------------------------------------------ lookup
    def has_router(self, name: str) -> bool:
        return name is not None and name.upper() in self._lookup

    def canonical(self, name: str) -> Optional[str]:
        if name is None:
            return None
        return self._lookup.get(name.upper())

    def neighbors(self, name: str) -> List[str]:
        return sorted(self._adj.get(name, set()), key=_router_sort_key)

    def capacity(self, a: str, b: str) -> Optional[float]:
        return self.link_capacity_mbps.get((a, b)) or self.link_capacity_mbps.get((b, a))

    @property
    def max_link_capacity_mbps(self) -> Optional[float]:
        return max(self.link_capacity_mbps.values()) if self.link_capacity_mbps else None

    # ------------------------------------------------------------------- paths
    def shortest_path(self, src: str, dst: str, exclude: Iterable[str] = ()) -> List[str]:
        """BFS shortest hop path, never entering excluded nodes."""
        blocked = set(exclude) - {src, dst}
        if src not in self._adj or dst not in self._adj:
            return []
        if src == dst:
            return [src]
        queue = deque([[src]])
        seen = {src} | blocked
        while queue:
            path = queue.popleft()
            for nb in self.neighbors(path[-1]):
                if nb in seen:
                    continue
                if nb == dst:
                    return path + [nb]
                seen.add(nb)
                queue.append(path + [nb])
        return []

    def path_via(self, src: str, dst: str, waypoints: List[str], exclude: Iterable[str] = ()) -> List[str]:
        """Concatenate shortest segments src -> w1 -> ... -> dst."""
        stops = [src] + list(waypoints) + [dst]
        full: List[str] = [src]
        for a, b in zip(stops, stops[1:]):
            seg = self.shortest_path(a, b, exclude)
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
            "links": [{"a": a, "b": b, "capacity_mbps": self.capacity(a, b)} for a, b in self.links],
            "source_file": os.path.basename(self.source_file) if self.source_file else None,
        }


def _router_sort_key(name: str):
    m = re.match(r"([A-Za-z]+)(\d+)$", name)
    return (m.group(1), int(m.group(2))) if m else (name, 0)


def _parse_clab_text(text: str) -> Tuple[List[str], List[Tuple[str, str]]]:
    """Parse the nodes and links of a Containerlab file.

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


def load_topology(
    path: Optional[str] = None,
    link_capacity_mbps: Optional[Dict[Tuple[str, str], float]] = None,
    node_sids: Optional[Dict[str, int]] = None,
) -> Topology:
    path = path or os.environ.get("INTENT_TOPOLOGY_FILE") or DEFAULT_CLAB_PATH
    with open(path, "r", encoding="utf-8") as fh:
        nodes, links = _parse_clab_text(fh.read())
    if not nodes:
        raise ValueError(f"No routers found in topology file {path}")
    nodes = sorted(nodes, key=_router_sort_key)
    return Topology(
        routers=nodes,
        links=links,
        link_capacity_mbps=dict(link_capacity_mbps or {}),
        node_sids=dict(node_sids or {}),
        source_file=path,
    )
