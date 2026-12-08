"""Router, path-hint and application extraction."""

from __future__ import annotations

import re
from typing import List, Optional, Tuple

from . import lexicon
from .schemas import ApplicationMatch, Entities, RouterMention
from .topology import Topology

# Router references: "R1", "r-7", "router 3", "router R3", "node 5", "PE1", "N4".
_ROUTER_RE = re.compile(
    r"\b(?:(?P<kw>router|node|rtr|device)s?\s+(?P<kwname>[A-Za-z]{0,4}-?\d{1,3})"
    r"|(?P<name>(?:R|PE|CE|RTR|SW|N|CORE|EDGE|AGG|BR|RR|P)-?\d{1,3}))\b",   # + ISP: P5, AGG3, BR1, RR2
    re.IGNORECASE,
)


def _alt(patterns: List[str]) -> str:
    return "|".join(sorted(patterns, key=len, reverse=True))


# A cue followed by optional filler right before a router mention.
_FILLER = r"(?:\s+(?:the|router|routers|node|nodes|edge|core|site|pe|ce))*\s*$"
_CUE_RES = [
    ("excluded", re.compile(r"(?:^|[^\w])(?P<cue>" + _alt(lexicon.EXCLUDE_CUES) + r")" + _FILLER, re.IGNORECASE)),
    ("waypoint", re.compile(r"(?:^|[^\w])(?P<cue>" + _alt(lexicon.WAYPOINT_CUES) + r")" + _FILLER, re.IGNORECASE)),
    ("source", re.compile(r"(?:^|[^\w])(?P<cue>" + _alt(lexicon.SOURCE_CUES) + r")" + _FILLER, re.IGNORECASE)),
    ("destination", re.compile(r"(?:^|[^\w])(?P<cue>" + _alt(lexicon.DEST_CUES) + r"|->|→|=>|--?>)" + _FILLER, re.IGNORECASE)),
]
_BETWEEN_RE = re.compile(r"(?:^|[^\w])between" + _FILLER, re.IGNORECASE)
_AND_RE = re.compile(r"^\s*(?:,|and|or|&|,\s*and)\s*(?:the\s+)?(?:router|node)?s?\s*$", re.IGNORECASE)
_ARROW_RE = re.compile(r"^\s*(?:->|→|=>|--?>|to|-)(?:\s+the)?\s*$", re.IGNORECASE)


def _canonical_name(raw: str, from_keyword: bool) -> str:
    token = raw.replace(" ", "").replace("-", "")
    m = re.fullmatch(r"([A-Za-z]*)0*(\d+)", token)
    if not m:
        return token.upper()
    prefix, num = m.group(1).upper(), m.group(2)
    if not prefix and from_keyword:
        prefix = "R"  # "router 3" -> R3
    return f"{prefix}{num}"


def extract_router_mentions(text: str, topology: Topology) -> List[RouterMention]:
    mentions: List[RouterMention] = []
    for m in _ROUTER_RE.finditer(text):
        if m.group("kwname"):
            raw = m.group(0)
            candidate = _canonical_name(m.group("kwname"), from_keyword=True)
        else:
            raw = m.group("name")
            candidate = _canonical_name(raw, from_keyword=False)
        canonical = topology.canonical(candidate)
        mentions.append(
            RouterMention(
                raw=raw,
                router=canonical or candidate,
                in_topology=canonical is not None,
                start=m.start(),
                end=m.end(),
            )
        )
    # Hosts, sites, roles and loopbacks of the enterprise topology ("branch-B users", "the internet", "DC").
    taken = [(m.start, m.end) for m in mentions]
    taken += [(l["start"], l["end"]) for l in topology.find_link_aliases(text)]
    for a in topology.find_aliases(text):
        if any(not (a["end"] <= s or a["start"] >= e) for s, e in taken):
            continue
        mentions.append(RouterMention(raw=a["raw"], router=a["router"], in_topology=True, start=a["start"],
                                      end=a["end"], entity_kind=a["kind"], entity_name=a["name"]))
    mentions.sort(key=lambda m: m.start)
    return mentions


_TRAFFIC_AFTER_RE = re.compile(r"^\s*(?:users?'?\s+)?(?:traffic|flows?|packets)\b", re.IGNORECASE)


def extract_excluded_links(text: str, topology: Topology) -> List[str]:
    """Link ids the request says to avoid ("avoiding the VPN" -> wan-vpn links)."""
    out: List[str] = []
    excl = next(regex for role, regex in _CUE_RES if role == "excluded")
    prev_end = 0
    for la in topology.find_link_aliases(text):
        window = text[max(prev_end, la["start"] - 60):la["start"]]
        listed = out and re.match(r"^\s*(?:,|and|or|&)\s*(?:the\s+)?$", text[prev_end:la["start"]] or "x")
        if excl.search(window) or listed:
            for lid in la["links"]:
                if lid not in out:
                    out.append(lid)
        prev_end = la["end"]
    return out


def _assign_roles(text: str, mentions: List[RouterMention]) -> bool:
    """Assign roles from cue words. Returns True if any role was inferred by order."""
    prev_end = 0
    between_open = False
    for i, men in enumerate(mentions):
        window = text[max(prev_end, men.start - 60):men.start]
        assigned = False
        if between_open and i > 0 and _AND_RE.match(window):
            men.role, men.cue = "destination", "between ... and"
            between_open = False
            assigned = True
        if not assigned:
            for role, regex in _CUE_RES:
                cm = regex.search(window)
                if cm:
                    men.role, men.cue = role, cm.group("cue").lower()
                    assigned = True
                    break
        if not assigned and _BETWEEN_RE.search(window):
            men.role, men.cue = "source", "between"
            between_open = True
            assigned = True
        if not assigned and i > 0 and _AND_RE.match(window) and mentions[i - 1].role in ("excluded", "waypoint"):
            # "avoid R4 and R5" -> both excluded
            men.role, men.cue = mentions[i - 1].role, f"{mentions[i - 1].cue} (list)"
            assigned = True
        prev_end = men.end

    # "R1 -> R7" / "R1 to R7": an unassigned mention followed by an arrow to the next one.
    for i, men in enumerate(mentions[:-1]):
        nxt = mentions[i + 1]
        if men.role == "unassigned" and nxt.role == "destination" and _ARROW_RE.match(text[men.end:nxt.start]):
            men.role, men.cue = "source", "word order (X to Y)"

    # "DC traffic ...", "branch-B users traffic ..." -> the named endpoint is where the traffic comes from.
    if not any(m.role == "source" for m in mentions):
        for i, men in enumerate(mentions):
            nxt_start = mentions[i + 1].start if i + 1 < len(mentions) else len(text)
            if men.role == "unassigned" and _TRAFFIC_AFTER_RE.match(text[men.end:nxt_start]):
                men.role, men.cue = "source", "'<endpoint> traffic'"
                break

    inferred = False
    has_src = any(m.role == "source" for m in mentions)
    has_dst = any(m.role == "destination" for m in mentions)
    unassigned = [m for m in mentions if m.role == "unassigned"]
    if not has_src and not has_dst and len(unassigned) >= 2:
        unassigned[0].role, unassigned[0].cue = "source", "inferred from word order"
        unassigned[1].role, unassigned[1].cue = "destination", "inferred from word order"
        inferred = True
    elif has_src and not has_dst and unassigned:
        unassigned[0].role, unassigned[0].cue = "destination", "inferred (only remaining router)"
        inferred = True
    elif has_dst and not has_src and unassigned:
        unassigned[0].role, unassigned[0].cue = "source", "inferred (only remaining router)"
        inferred = True
    return inferred


def extract_applications(text: str) -> List[ApplicationMatch]:
    hits: List[Tuple[int, int, str, str]] = []
    for key, spec in lexicon.APPLICATIONS.items():
        for pat in spec["patterns"]:
            for m in re.finditer(r"\b(?:" + pat + r")\b", text, re.IGNORECASE):
                hits.append((m.start(), m.end(), key, m.group(0)))
    # Drop matches contained in a longer match ("video" inside "video conferencing").
    kept = []
    for h in hits:
        contained = any(o is not h and o[0] <= h[0] and h[1] <= o[1] and (o[1] - o[0]) > (h[1] - h[0]) for o in hits)
        if not contained:
            kept.append(h)
    kept.sort(key=lambda h: h[0])
    seen, result = set(), []
    for start, end, key, matched in kept:
        if key in seen:
            continue
        seen.add(key)
        spec = lexicon.APPLICATIONS[key]
        result.append(ApplicationMatch(key=key, label=spec["label"], traffic_class=spec["traffic_class"], matched_text=matched))
    return result


def extract_entities(text: str, topology: Topology) -> Entities:
    mentions = extract_router_mentions(text, topology)
    inferred = _assign_roles(text, mentions) if mentions else False

    def first(role: str) -> Optional[RouterMention]:
        return next((m for m in mentions if m.role == role), None)

    src, dst = first("source"), first("destination")
    waypoints = []
    excluded = []
    for m in mentions:
        if m.role == "waypoint" and m.router not in waypoints:
            waypoints.append(m.router)
        if m.role == "excluded" and m.router not in excluded:
            excluded.append(m.router)

    apps = extract_applications(text)
    return Entities(
        source=src.router if src else None,
        destination=dst.router if dst else None,
        source_raw=src.raw if src else None,
        destination_raw=dst.raw if dst else None,
        waypoints=waypoints,
        excluded=excluded,
        excluded_links=extract_excluded_links(text, topology),
        routers=mentions,
        application=apps[0] if apps else None,
        applications=apps,
        role_inferred=inferred,
    )
