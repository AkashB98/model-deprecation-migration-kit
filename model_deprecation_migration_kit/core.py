"""Core: inventory every model reference in an estate and gate migration readiness.

Report and gate only. This kit never rewrites a config and never compares
model performance (that is the sibling model-swap-regression-kit).
"""
from __future__ import annotations
import re
from dataclasses import dataclass, asdict
from pathlib import Path
from .parsers import parse_env_text, env_references, json_references, toml_references, text_references, ENV_REF

SURFACES = ["config", "prompt", "eval_suite", "routing"]
DATED = re.compile(r"-\d{4}-\d{2}-\d{2}$")

@dataclass(frozen=True)
class Deprecation:
    model_id: str
    deprecated_on: str
    retire_on: str
    replacement: str
    alias_of: str | None = None

@dataclass(frozen=True)
class Reference:
    file: str
    format: str
    surface: str
    key: str
    raw_value: str
    resolved_model: str
    via_env_var: str | None
    id_kind: str  # dated_snapshot | floating_alias | pinned
    status: str  # retired | current | unknown
    replacement: str | None
    retire_on: str | None
    is_fallback: bool
    flags: tuple

def classify_id_kind(model_id):
    if model_id.endswith("-latest"):
        return "floating_alias"
    if DATED.search(model_id):
        return "dated_snapshot"
    return "pinned"

def load_deprecations(path):
    import json
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    deps = {}
    for e in data["deprecations"]:
        d = Deprecation(e["model_id"], e["deprecated_on"], e["retire_on"], e["replacement"], e.get("alias_of"))
        deps[d.model_id] = d
    current = list(data.get("current_models", []))
    return deps, current

def surface_for(rel_path):
    parts = Path(rel_path).parts
    if "routing" in parts: return "routing"
    if "evals" in parts or "eval" in parts: return "eval_suite"
    if "prompts" in parts: return "prompt"
    return "config"

def load_env_map(estate):
    env = {}
    for p in sorted(Path(estate).rglob("*")):
        if p.is_file() and (p.suffix == ".env" or p.name.endswith(".env")):
            env.update(parse_env_text(p.read_text(encoding="utf-8")))
    return env

def _resolve(raw, env):
    m = ENV_REF.fullmatch(raw.strip())
    if m:
        var = m.group(1) or m.group(2)
        return env.get(var, raw), var
    return raw, None

def inventory_estate(estate, deps, current):
    estate = Path(estate)
    env = load_env_map(estate)
    known = set(deps) | set(current)
    raw_refs = []
    for p in sorted(estate.rglob("*")):
        if not p.is_file(): continue
        rel = str(p.relative_to(estate))
        text = p.read_text(encoding="utf-8")
        if p.suffix == ".json": raw_refs += json_references(text, rel)
        elif p.suffix == ".toml": raw_refs += toml_references(text, rel)
        elif p.suffix == ".env" or p.name.endswith(".env"): raw_refs += env_references(text, rel)
        elif p.suffix in (".txt", ".md", ".prompt"): raw_refs += text_references(text, rel, known)
    refs = []
    for r in raw_refs:
        resolved, var = _resolve(r["raw_value"], env)
        surface = surface_for(r["file"])
        dep = deps.get(resolved)
        status = "retired" if dep else ("current" if resolved in current else "unknown")
        flags = []
        is_fallback = "fallback" in r["key"].lower()
        if var: flags.append("env_indirection")
        if is_fallback and dep: flags.append("fallback_retired")
        if dep and classify_id_kind(resolved) == "floating_alias": flags.append("floating_alias_retired")
        if dep and classify_id_kind(resolved) == "dated_snapshot": flags.append("dated_snapshot_retired")
        if surface == "eval_suite" and dep and "baseline" in r["key"].lower():
            flags.append("eval_baseline_invalidated")
        refs.append(Reference(r["file"], r["format"], surface, r["key"], r["raw_value"],
                              resolved, var, classify_id_kind(resolved), status,
                              dep.replacement if dep else None, dep.retire_on if dep else None,
                              is_fallback, tuple(flags)))
    refs.sort(key=lambda x: (x.file, x.key, x.raw_value))
    return refs

def gate_report(estate, deps_path):
    deps, current = load_deprecations(deps_path)
    refs = inventory_estate(estate, deps, current)
    by_format, by_surface = {}, {}
    for r in refs: by_format[r.format] = by_format.get(r.format, 0) + 1
    surfaces = {}
    for s in SURFACES:
        sub = [r for r in refs if r.surface == s]
        retired = [r for r in sub if r.status == "retired"]
        reasons = sorted({f"{r.resolved_model} in {r.file} ({r.key}) retires {r.retire_on} -> {r.replacement}" for r in retired})
        extra = []
        if any("eval_baseline_invalidated" in r.flags for r in sub): extra.append("pinned eval baseline / golden file invalidated by a retired model")
        if any("fallback_retired" in r.flags for r in sub): extra.append("routing fallback points at a retired model")
        if any("env_indirection" in r.flags and r.status == "retired" for r in sub): extra.append("retired model reached through env-var indirection")
        surfaces[s] = {"verdict": "BLOCKED" if retired else "READY",
                       "references": len(sub), "retired": len(retired),
                       "reasons": reasons + sorted(extra)}
    retired_refs = [r for r in refs if r.status == "retired"]
    timeline = sorted(({"model": r.resolved_model, "retire_on": r.retire_on, "replacement": r.replacement, "file": r.file} for r in retired_refs), key=lambda x: (x["retire_on"], x["model"], x["file"]))
    # dedupe timeline by (model, file)
    seen, tl = set(), []
    for t in timeline:
        k = (t["model"], t["file"])
        if k not in seen: seen.add(k); tl.append(t)
    return {
        "total_references": len(refs),
        "references_by_format": dict(sorted(by_format.items())),
        "retired_references": len(retired_refs),
        "hard_cases": {
            "env_indirection_retired": sum(1 for r in retired_refs if "env_indirection" in r.flags),
            "env_indirection_total": sum(1 for r in refs if "env_indirection" in r.flags),
            "fallback_retired": sum(1 for r in retired_refs if "fallback_retired" in r.flags),
            "floating_alias_retired": sum(1 for r in retired_refs if "floating_alias_retired" in r.flags),
            "dated_snapshot_retired": sum(1 for r in retired_refs if "dated_snapshot_retired" in r.flags),
            "eval_baseline_invalidated": sum(1 for r in retired_refs if "eval_baseline_invalidated" in r.flags),
        },
        "references": [asdict(r) | {"flags": list(r.flags)} for r in refs],
        "surfaces": surfaces,
        "deadline_order": tl,
        "overall_verdict": "BLOCKED" if retired_refs else "READY",
        "note": "Synthetic estate and synthetic deprecation table. Report and gate only; no auto-rewrite, no performance comparison.",
    }

def check_estate(estate, deps_path):
    rep = gate_report(estate, deps_path)
    blocked = [s for s, v in rep["surfaces"].items() if v["verdict"] == "BLOCKED"]
    return rep, blocked
