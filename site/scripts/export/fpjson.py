"""JSON writing for the website's data: NaN and infinity become null (browsers reject NaN), numpy scalars become numbers."""
import json, math


def _clean(o):
    if isinstance(o, float):
        return None if math.isnan(o) or math.isinf(o) else o
    if isinstance(o, dict):
        return {str(k): _clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_clean(v) for v in o]
    if hasattr(o, "item"):
        return _clean(o.item())
    return o


def dumps(o):
    return json.dumps(_clean(o), separators=(",", ":"), default=str, allow_nan=False)


def dump(path, o):
    path.write_text(dumps(o))
