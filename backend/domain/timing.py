"""Timing-scale markers for flash interval readings.

Two copy machines record the same flash intervals on different scales:

* ``ms``  — legacy sheet, readings in whole milliseconds (the old
  ``gap_ms`` range was 1..1000);
* ``dms`` — fine gear, readings in tenths of a millisecond
  (``1 dms = 0.1 ms``; canonical milliseconds = raw / 10).

Scan sheets archived before the marker existed carry no marker and are
interpreted as ``ms``, so old partitions keep their original meaning.
"""

MS = "ms"
DMS = "dms"

# Request field names that may carry the timing-scale marker.  The scan
# sheet marker is the canonical location; the aliases keep the intake
# tolerant of the machine-side spelling used on paper scan forms.
MARKER_KEYS = (
    "timing_unit",
    "gap_unit",
    "time_unit",
    "interval_unit",
    "unit",
    "timing_scale",
    "gap_scale",
    "time_scale",
    "unit_scale",
    "scale",
    "factor",
    "timing_gear",
    "time_gear",
    "gap_gear",
)

_ALIASES = {
    # whole milliseconds
    "ms": MS,
    "msec": MS,
    "msecs": MS,
    "millisecond": MS,
    "milliseconds": MS,
    "1ms": MS,
    "1": MS,
    "coarse": MS,
    "standard": MS,
    "legacy": MS,
    "normal": MS,
    "毫秒": MS,
    "普通档": MS,
    "粗档": MS,
    "常规档": MS,
    # tenths of a millisecond (fine gear)
    "dms": DMS,
    "deci-ms": DMS,
    "decims": DMS,
    "decimillisecond": DMS,
    "decimilliseconds": DMS,
    "0.1ms": DMS,
    "01ms": DMS,
    "0.1": DMS,
    "0.10": DMS,
    "tenthms": DMS,
    "tenthsms": DMS,
    "tenthofams": DMS,
    "10": DMS,
    "10x": DMS,
    "fine": DMS,
    "finescale": DMS,
    "finegear": DMS,
    "细档": DMS,
    "细档读数": DMS,
    "十分之一毫秒": DMS,
}


def _normalise_key(value: str) -> str:
    return "".join(ch for ch in str(value).strip().lower() if ch not in "_- \t")


def canonical_unit(value) -> str:
    """Return the canonical marker (``ms``/``dms``) for any accepted spelling."""
    if value is None:
        return MS
    if isinstance(value, bool):
        raise ValueError(f"Unsupported timing unit marker: {value!r}")
    if isinstance(value, (int, float)):
        number = float(value)
        if number == 1.0:
            return MS
        if number == 10.0 or abs(number - 0.1) < 1e-9:
            # 10 raw divisions per millisecond, or a 0.1 ms division size.
            return DMS
        raise ValueError(f"Unsupported timing scale factor: {value!r}")
    key = _normalise_key(value)
    unit = _ALIASES.get(key)
    if unit is None:
        raise ValueError(
            f"Unknown timing unit marker {value!r}; expected 'ms' or 'dms' (0.1 ms)"
        )
    return unit


def unit_from_mapping(data, default=MS):
    """Extract a marker from a request mapping (model fields or extra dict)."""
    if not data:
        return default
    for key in MARKER_KEYS:
        if key in data and data[key] is not None:
            return canonical_unit(data[key])
    # Tolerate paper-form spellings such as ``gap_unit_scale``: any marker-like
    # key whose value is a known unit spelling identifies the timing gear.
    for key, value in data.items():
        if value is None or not isinstance(key, str):
            continue
        lowered = key.lower()
        if any(token in lowered for token in ("unit", "scale", "gear", "timing", "gap")):
            try:
                return canonical_unit(value)
            except (ValueError, TypeError):
                continue
    return default


def gap_to_ms(raw, unit=MS) -> float:
    """Convert a recorded gap reading to canonical milliseconds."""
    canonical = canonical_unit(unit) if unit else MS
    raw_value = float(raw)
    return raw_value / 10.0 if canonical == DMS else raw_value
