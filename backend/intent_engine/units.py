"""Number and unit normalisation.

All constraint values are normalised to one canonical unit per metric:

- latency, jitter: milliseconds (ms)
- bandwidth:       megabits per second (Mbps)
- loss, utilisation: percent (%)
"""

from __future__ import annotations

import re
from typing import Optional, Tuple

# Spelled-out numbers that show up in operator requests ("ten milliseconds").
_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "fifteen": 15, "twenty": 20, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
    "half": 0.5,
}
_NUMBER_WORD_RE = re.compile(
    r"\b(" + "|".join(sorted(_NUMBER_WORDS, key=len, reverse=True)) + r")\b(?=\s*(?:%|percent|ms|milli|micro|sec|second|[kmgt]?bps|[kmgt]b/?s|kilo|mega|giga|tera))",
    re.IGNORECASE,
)


def replace_number_words(text: str) -> str:
    """Turn "ten ms" into "10 ms". Only words followed by a unit are touched."""
    return _NUMBER_WORD_RE.sub(lambda m: _format_number(_NUMBER_WORDS[m.group(1).lower()]), text)


def _format_number(v: float) -> str:
    return str(int(v)) if float(v).is_integer() else str(v)


# Unit table: regex alternative -> (dimension, factor to canonical unit, canonical label)
# Order matters: longer spellings first.
UNIT_TABLE = [
    # time
    (r"microseconds?|micro-?secs?|µs|us", ("time", 0.001)),
    (r"milliseconds?|milli-?secs?|msecs?|ms", ("time", 1.0)),
    (r"seconds?|secs?|s", ("time", 1000.0)),
    # rate, bits
    (r"terabits?(?:\s*(?:per|/)\s*(?:second|sec|s))?|tbps|tb/s|tbit/s", ("rate", 1_000_000.0)),
    (r"gigabits?(?:\s*(?:per|/)\s*(?:second|sec|s))?|gbps|gb/s|gbit/s|gig", ("rate", 1000.0)),
    (r"megabits?(?:\s*(?:per|/)\s*(?:second|sec|s))?|mbps|mb/s|mbit/s|meg", ("rate", 1.0)),
    (r"kilobits?(?:\s*(?:per|/)\s*(?:second|sec|s))?|kbps|kb/s|kbit/s", ("rate", 0.001)),
    (r"bits?\s*(?:per|/)\s*(?:second|sec|s)|bps", ("rate", 0.000001)),
    # rate, bytes (converted x8, flagged)
    (r"gigabytes?\s*(?:per|/)\s*(?:second|sec|s)|gbytes/s|GBps", ("rate_bytes", 8000.0)),
    (r"megabytes?\s*(?:per|/)\s*(?:second|sec|s)|mbytes/s|MBps", ("rate_bytes", 8.0)),
    # ratio
    (r"%|percent|per\s*cent|pct", ("percent", 1.0)),
]

UNIT_RE = "|".join(f"(?:{p})" for p, _ in UNIT_TABLE)

# A number optionally followed by a unit. The unit must not be followed by a
# letter so "5 messages" never reads as "5 ms".
QUANTITY_RE = re.compile(
    r"(?<![\w.])(?P<num>-?\d+(?:[.,]\d+)?)\s*(?P<unit>" + UNIT_RE + r")?(?![A-Za-z0-9])",
    re.IGNORECASE,
)


def parse_unit(unit: Optional[str]) -> Optional[Tuple[str, float, str]]:
    """Return (dimension, factor, raw) for a unit string, or None if unknown."""
    if not unit:
        return None
    u = unit.strip()
    # Upper-case "B" means bytes ("MB/s", "MBps"); everything else is case-insensitive.
    byte_units = {"MB/s": 8.0, "MBps": 8.0, "GB/s": 8000.0, "GBps": 8000.0}
    if u in byte_units:
        return "rate_bytes", byte_units[u], u
    for pattern, (dim, factor) in UNIT_TABLE:
        if re.fullmatch(pattern, u, re.IGNORECASE):
            return dim, factor, u
    return None


def parse_number(raw: str) -> float:
    # "1,5" (decimal comma) vs "1,000" (thousands separator)
    if "," in raw:
        head, tail = raw.split(",", 1)
        raw = head + ("" if len(tail) == 3 else ".") + tail
    return float(raw)


CANONICAL_UNIT = {
    "latency": "ms",
    "jitter": "ms",
    "bandwidth": "Mbps",
    "packet_loss": "%",
    "utilization": "%",
}

METRIC_DIMENSION = {
    "latency": "time",
    "jitter": "time",
    "bandwidth": "rate",
    "packet_loss": "percent",
    "utilization": "percent",
}


def unit_matches_metric(dimension: Optional[str], metric: str) -> bool:
    if dimension is None:
        return True
    want = METRIC_DIMENSION[metric]
    if want == "rate":
        return dimension in ("rate", "rate_bytes")
    return dimension == want


def round_value(v: float) -> float:
    return float(f"{v:.6g}")
