"""One rule for recording what the drawing said before a code rule changed it (round D1, 7 Dec 2026).

What: ``keep_drawn(item, key, value)`` records ``drawn_<key>`` on a piece, opening, wall, room or door.

Why: two conventions met on one key. The reading writes ``drawn_front_deg: None`` ("the drawing is silent"); the
rules decor (``bath_details.shower_entry`` and ninety more sites) recorded "the value before my change" with a plain
dict default, which does nothing when the key exists with None, so a shower the rules turned kept ``drawn_front_deg``
None and the locked check refused the building (real09, real10: no building, no renders on a pod).

How: the key is missing -> record ``value`` (None too: "the drawing is silent" stays visible, as before). A recorded
value is never overwritten. The key holds None and ``value`` is not None -> record ``value`` only with
``fill_silent=True``: the sites that change a furniture piece, whose drawn values the locked check compares with the
building before (``wenart.furniture.locked``). Openings, walls, rooms and doors keep a None as the drawing's own
answer ("no operation drawn", "no sill drawn"): a later change never turns it into an intermediate code value
(``tests/test_door_types_20261026.py``: the gap's ``drawn_operation`` stays None).

Imports nothing from the pipeline, so every stage (ingest, levels, furniture, Blender scripts) may import it.
"""
from __future__ import annotations

import copy
from typing import Any

_CURRENT: Any = object()


def keep_drawn(item: dict, key: str, value: Any = _CURRENT, *, fill_silent: bool = False) -> bool:
    """Record ``item["drawn_<key>"]`` and return whether it was written. ``key`` is the field without ``drawn_``;
    ``value`` is the value before the change (default: a copy of the item's current ``key``). Never overwrites a
    recorded (not None) drawn value; a recorded None ("the drawing is silent") is filled with ``value`` only when
    ``fill_silent`` is true and ``value`` is not None."""
    name = f"drawn_{key}"
    if value is _CURRENT:
        value = copy.deepcopy(item.get(key))
    if name not in item or (fill_silent and item[name] is None and value is not None):
        item[name] = value
        return True
    return False
