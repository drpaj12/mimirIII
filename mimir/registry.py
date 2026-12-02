"""The metric registry: the file `mimir/data/metrics.toml`."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from functools import lru_cache
from importlib import resources


@dataclass(frozen=True)
class Metric:
    key: str
    description: str
    unit: str
    levels: tuple[str, ...]
    kind: str  # "measured" (computed by Mimir) or "imported" (copied from a source)
    measurer: str
    definition_source: str  # "mimir", a tool name, or the citation id of the defining source
    defined_in: str  # where that source defines it (pages, sections); empty for mimir and tools
    citations: tuple[str, ...]  # works the definition or method rests on
    named_after: tuple[str, ...]  # works the name follows; context only, definitions not read
    validation: str
    run_type: str = ""  # walls.*: "one run", "N seeds" or "one run or N seeds"


def _str_list(item: dict[str, object], key: str) -> tuple[str, ...]:
    val = item.get(key, [])
    if not isinstance(val, list) or not all(isinstance(x, str) for x in val):
        raise ValueError(f"metric {item.get('key')!r}: {key} must be a list of strings")
    return tuple(val)


def _text(item: dict[str, object], key: str) -> str:
    val = item.get(key)
    if not isinstance(val, str) or not val:
        raise ValueError(f"metric {item.get('key')!r}: missing {key!r}")
    return val


def _metric(item: dict[str, object]) -> Metric:
    kind = _text(item, "kind")
    if kind not in ("measured", "imported"):
        raise ValueError(f"metric {item['key']!r}: bad kind {kind!r}")
    return Metric(
        key=_text(item, "key"),
        description=_text(item, "description"),
        unit=_text(item, "unit"),
        levels=_str_list(item, "levels"),
        kind=kind,
        measurer=_text(item, "measurer"),
        definition_source=_text(item, "definition_source"),
        defined_in=str(item.get("defined_in", "")),
        citations=_str_list(item, "citations"),
        named_after=_str_list(item, "named_after"),
        validation=_text(item, "validation"),
        run_type=str(item.get("run_type", "")),
    )


@lru_cache(maxsize=1)
def load_registry() -> dict[str, Metric]:
    """The registry, keyed by metric key. Raises ValueError on a duplicate or malformed entry."""
    text = resources.files("mimir").joinpath("data/metrics.toml").read_text(encoding="utf-8")
    items = tomllib.loads(text).get("metric", [])
    out: dict[str, Metric] = {}
    for item in items:
        metric = _metric(item)
        if metric.key in out:
            raise ValueError(f"duplicate metric {metric.key!r}")
        out[metric.key] = metric
    return out


def unit_of(key: str) -> str:
    """The registered unit of a metric; KeyError when the metric is not in the registry."""
    return load_registry()[key].unit
