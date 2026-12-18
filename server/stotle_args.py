"""Check and repair a tool call's arguments against the tool's JSON schema before it runs.

A local model sometimes sends arguments that are almost right: a number as text, one string where a list
is expected, "PNG" for the option "png", a trailing comma, or a required argument left out. Small slips
are repaired here; anything else comes back as a precise message the model can act on in its next step,
instead of a Python error from deep inside the tool.

    args, error = check_args(parameters_schema, raw_arguments)
"""
from __future__ import annotations

import json
import re


SOFT = {"description"}      # shown to the user only: a call without it still runs


def parse_json(raw: str):
    """Arguments text -> value. Tolerates code fences, trailing commas and text after the closing brace."""
    raw = (raw or "").strip()
    if not raw:
        return {}
    try:
        return json.loads(raw)
    except Exception:
        pass
    t = re.sub(r"^```[\w-]*\s*|\s*```$", "", raw).strip()
    a = t.find("{")
    if a < 0:
        raise ValueError("no JSON object found")
    t = t[a:]
    try:
        return json.JSONDecoder().raw_decode(t)[0]          # text after the object is dropped
    except Exception:
        pass
    t2 = re.sub(r",\s*([}\]])", r"\1", t)                    # trailing commas
    try:
        return json.JSONDecoder().raw_decode(t2)[0]
    except Exception:
        pass
    depth_fix = t2 + "]" * max(0, t2.count("[") - t2.count("]")) + "}" * max(0, t2.count("{") - t2.count("}"))
    return json.loads(depth_fix)                              # cut off before the closing brackets


def _describe(schema: dict) -> str:
    props, req = schema.get("properties") or {}, set(schema.get("required") or [])
    rows = []
    for k, v in props.items():
        t = v.get("type") or "any"
        if v.get("enum"):
            t = " | ".join(json.dumps(e) for e in v["enum"])
        rows.append(f"{k} ({t}{', required' if k in req else ''})")
    return ", ".join(rows)


def _coerce(value, spec: dict, where: str):
    """(value, error). Repairs the common near-misses; reports the rest."""
    t = spec.get("type")
    if value is None:
        return None, None
    if t == "string":
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            value = str(value)
        elif not isinstance(value, str):
            return value, f"{where} must be text, not {type(value).__name__}"
        enum = spec.get("enum")
        if enum and value not in enum:
            low = {str(e).lower(): e for e in enum}
            hit = low.get(value.strip().lower())
            if hit is None:
                return value, f"{where} must be one of {', '.join(json.dumps(e) for e in enum)} (got {json.dumps(value)})"
            value = hit
        return value, None
    if t in ("integer", "number"):
        if isinstance(value, bool):
            return value, f"{where} must be a number"
        if isinstance(value, str):
            try:
                value = float(value.strip())
            except ValueError:
                return value, f"{where} must be a number (got {json.dumps(value)})"
        if not isinstance(value, (int, float)):
            return value, f"{where} must be a number"
        if t == "integer":
            if float(value) != int(value):
                return value, f"{where} must be a whole number (got {value})"
            value = int(value)
        return value, None
    if t == "boolean":
        if isinstance(value, str) and value.strip().lower() in ("true", "false", "yes", "no", "1", "0"):
            value = value.strip().lower() in ("true", "yes", "1")
        if not isinstance(value, bool):
            return value, f"{where} must be true or false"
        return value, None
    if t == "array":
        if isinstance(value, str):
            s = value.strip()
            if s.startswith("["):
                try:
                    value = json.loads(s)
                except Exception:
                    return value, f"{where} must be a list, not text"
            elif (spec.get("items") or {}).get("type") == "string":
                value = [value]
            else:
                return value, f"{where} must be a list, not text"
        if not isinstance(value, list):
            return value, f"{where} must be a list"
        items = spec.get("items") or {}
        if items:
            out = []
            for i, x in enumerate(value):
                x, err = _coerce(x, items, f"{where}[{i}]")
                if err:
                    return value, err
                out.append(x)
            value = out
        return value, None
    if t == "object":
        if isinstance(value, str) and value.strip().startswith("{"):
            try:
                value = json.loads(value)
            except Exception:
                pass
        if not isinstance(value, dict):
            return value, f"{where} must be an object"
        return _check_object(value, spec, where + ".")
    return value, None


def _check_object(obj: dict, schema: dict, prefix: str = ""):
    props = schema.get("properties") or {}
    missing = [k for k in schema.get("required") or [] if obj.get(k) is None and k not in SOFT]
    if missing:
        return obj, "missing required argument" + ("s" if len(missing) > 1 else "") + ": " + ", ".join(prefix + k for k in missing)
    out = dict(obj)
    for k, spec in props.items():
        if k in out:
            out[k], err = _coerce(out[k], spec, prefix + k)
            if err:
                return obj, err
    return out, None


def check_args(schema: dict, raw):
    """(arguments dict, None) when they are usable, else (None, a message for the model)."""
    expected = _describe(schema)
    if isinstance(raw, str):
        try:
            raw = parse_json(raw)
        except Exception:
            return None, ("The tool arguments were not valid JSON, so the tool was not run. Send them again as one JSON object. "
                          f"Arguments: {expected or '(none)'}.")
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        return None, f"The tool arguments must be one JSON object. Arguments: {expected or '(none)'}."
    args, err = _check_object(raw, schema)
    if err:
        return None, f"Not run: {err}. Arguments: {expected}."
    return args, None


if __name__ == "__main__":      # python stotle_args.py  -> quick self-check
    S = {"type": "object", "required": ["path", "mode"], "properties": {
        "path": {"type": "string"}, "mode": {"type": "string", "enum": ["read", "write"]},
        "n": {"type": "integer"}, "ok": {"type": "boolean"}, "tags": {"type": "array", "items": {"type": "string"}},
        "edits": {"type": "array", "items": {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}}}}
    cases = [
        ('{"path": "x", "mode": "READ", "n": "5", "ok": "true", "tags": "one"}', True),
        ('```json\n{"path": "x", "mode": "read",}\n``` thanks', True),
        ('{"path": "x", "mode": "read", "edits": [{"a": "1"}', True),
        ('{"path": "x"}', False),
        ('{"path": "x", "mode": "delete"}', False),
        ('{"path": "x", "mode": "read", "n": "five"}', False),
        ('{"path": "x", "mode": "read", "edits": [{}]}', False),
        ("not json at all", False),
    ]
    bad = 0
    for raw, want in cases:
        args, err = check_args(S, raw)
        ok = (err is None) == want
        bad += not ok
        print("ok  " if ok else "FAIL", raw[:60].replace("\n", " "), "->", args if err is None else err)
    raise SystemExit(1 if bad else 0)
