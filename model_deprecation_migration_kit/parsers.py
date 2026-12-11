"""Parsers for the four supported formats: JSON, TOML (tomllib), .env, plain text.

No YAML: it is not in the stdlib, and this kit is stdlib-only by design.
Extraction is key-driven for structured formats (any key whose name contains
"model") so counts are exact and auditable, plus token scanning for plain-text
prompt templates against the known-model list from the deprecation table.
"""
from __future__ import annotations
import json, re, tomllib
from pathlib import Path

ENV_REF = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)")

def parse_env_text(text):
    out = {}
    for line in text.splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        out[k.strip()] = v.strip().strip('"').strip("'")
    return out

def env_references(text, rel):
    refs = []
    for line in text.splitlines():
        s = line.strip()
        if not s or s.startswith("#") or "=" not in s:
            continue
        k, v = s.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if "model" in k.lower():
            refs.append({"file": rel, "format": "env", "key": k, "raw_value": v,
                         "surface_hint": None})
    return refs

def _walk(obj, prefix, rel, fmt, out):
    if isinstance(obj, dict):
        for k in sorted(obj):
            v = obj[k]
            path = f"{prefix}.{k}" if prefix else k
            if isinstance(v, str) and "model" in k.lower():
                out.append({"file": rel, "format": fmt, "key": path,
                            "raw_value": v, "surface_hint": None})
            else:
                _walk(v, path, rel, fmt, out)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            _walk(v, f"{prefix}[{i}]", rel, fmt, out)

def json_references(text, rel):
    out = []
    _walk(json.loads(text), "", rel, "json", out)
    return out

def toml_references(text, rel):
    out = []
    _walk(tomllib.loads(text), "", rel, "toml", out)
    return out

def text_references(text, rel, known_models):
    """Plain-text prompt templates: `key: value` / `key = value` model lines,
    ${VAR} indirections on model lines, and bare known-model tokens."""
    out = []
    seen_lines = set()
    for lineno, line in enumerate(text.splitlines(), 1):
        m = re.match(r"\s*#?\s*([A-Za-z_][A-Za-z0-9_-]*model[A-Za-z0-9_-]*)\s*[:=]\s*(\S+)", line, re.I)
        if m:
            out.append({"file": rel, "format": "txt", "key": f"line{lineno}:{m.group(1)}",
                        "raw_value": m.group(2).strip('",'), "surface_hint": None})
            seen_lines.add(lineno)
            continue
        m2 = re.search(r"([A-Za-z_][A-Za-z0-9_-]*)\s*[:=]\s*(\$\{[^}]+\})", line)
        if m2 and "model" in line.lower() or (m2 and m2.group(1).lower().endswith(("_model", "model"))):
            pass
        # generic indirection on a labelled line, e.g. "summarizer: ${SUMMARIZER_MODEL}"
        m3 = re.match(r"\s*#?\s*([A-Za-z_][A-Za-z0-9_-]*)\s*[:=]\s*(\$\{[^}]+\})", line)
        if m3:
            out.append({"file": rel, "format": "txt", "key": f"line{lineno}:{m3.group(1)}",
                        "raw_value": m3.group(2), "surface_hint": None})
            seen_lines.add(lineno)
            continue
        if lineno not in seen_lines:
            for tok in re.findall(r"[A-Za-z0-9][A-Za-z0-9_.-]*", line):
                if tok in known_models:
                    out.append({"file": rel, "format": "txt", "key": f"line{lineno}:token",
                                "raw_value": tok, "surface_hint": None})
    return out
