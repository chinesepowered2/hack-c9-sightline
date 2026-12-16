"""Static JSON aggregate exporter with size budget enforcement."""

from __future__ import annotations

import gzip
import json
import shutil
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from sightline import CODE_VERSION
from sightline.build import DENSITY_BINS, UTILITY_BINS, load_build_artifacts
from sightline.counterplans import COUNTER_MIN_ROUNDS, COUNTER_MIN_SUPPORT, MIN_SAMPLE_DEFAULT

MAX_EXPORT_BYTES = 40 * 1024 * 1024


@dataclass(frozen=True)
class ExportSummary:
    """Measured size report and metadata from an export run."""

    out_dir: Path
    n_files: int
    total_bytes: int
    largest_file: str
    largest_bytes: int
    category_bytes: dict[str, int]
    pruned_dimensions: list[str]


def _write_json(path: Path, payload: Any, *, compress: bool) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)
    if compress:
        with path.open("wb") as handle, gzip.GzipFile(
            filename="", mode="wb", fileobj=handle, compresslevel=9, mtime=0
        ) as gz:
            gz.write(text.encode("utf-8"))
    else:
        path.write_text(text, encoding="utf-8")
    return path.stat().st_size


def _round_coord(val: float) -> float:
    return round(float(val), 1)


def _round_weight(val: float) -> float:
    return round(float(val), 2)


def _prune_cube_patch_event(
    groups: list[dict[str, Any]],
    cells: list[dict[str, Any]],
    max_rounds: int,
    max_matches: int,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Merge utility cube groups by dropping patch and event from the group key."""
    cells_by_gid: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for cell in cells:
        cells_by_gid[int(cell["group_id"])].append(cell)

    merged_groups_meta: dict[tuple[str, ...], dict[str, Any]] = {}
    merged_cells_acc: dict[tuple[str, ...], dict[tuple[float, float], list[float]]] = defaultdict(
        dict
    )

    for g in groups:
        key = (
            str(g["layer"]),
            str(g["ability"]),
            str(g["side"]),
            str(g["round_type"]),
            str(g["time_bucket"]),
            str(g["phase"]),
            str(g["player"]),
            str(g["agent"]),
            str(g["year"]),
            str(g["opponent_team_id"]),
        )
        entry = merged_groups_meta.get(key)
        if entry is None:
            new_entry: dict[str, Any] = {
                "layer": str(g["layer"]),
                "ability": str(g["ability"]),
                "side": str(g["side"]),
                "round_type": str(g["round_type"]),
                "time_bucket": str(g["time_bucket"]),
                "phase": str(g["phase"]),
                "player": str(g["player"]),
                "agent": str(g["agent"]),
                "year": str(g["year"]),
                "opponent_team_id": str(g["opponent_team_id"]),
                "n_rounds": 0,
                "n_matches": 0,
                "patches": set(),
                "events": set(),
                "first_date": "",
                "last_date": "",
            }
            merged_groups_meta[key] = new_entry
            entry = new_entry

        entry["n_rounds"] = int(entry["n_rounds"]) + int(g["n_rounds"])
        entry["n_matches"] = int(entry["n_matches"]) + int(g["n_matches"])
        for p in g.get("patches", []):
            if p:
                entry["patches"].add(str(p))
        for ev in g.get("events", []):
            if ev:
                entry["events"].add(str(ev))
        fdate = str(g.get("first_date", ""))
        ldate = str(g.get("last_date", ""))
        if fdate and (not entry["first_date"] or fdate < entry["first_date"]):
            entry["first_date"] = fdate
        if ldate and (not entry["last_date"] or ldate > entry["last_date"]):
            entry["last_date"] = ldate

        old_gid = int(g["group_id"])
        for cell in cells_by_gid.get(old_gid, []):
            ck = (_round_coord(float(cell["cx"])), _round_coord(float(cell["cy"])))
            acc = merged_cells_acc[key].get(ck)
            if acc is None:
                merged_cells_acc[key][ck] = [float(cell["weight_sum"]), float(cell["n"])]
            else:
                acc[0] += float(cell["weight_sum"])
                acc[1] += float(cell["n"])

    new_groups: list[dict[str, Any]] = []
    new_cells: list[dict[str, Any]] = []
    for new_gid, mkey in enumerate(sorted(merged_groups_meta.keys())):
        entry = merged_groups_meta[mkey]
        n_r = min(max_rounds, int(entry["n_rounds"])) if max_rounds > 0 else int(entry["n_rounds"])
        raw_nm = int(entry["n_matches"])
        n_m = min(max_matches, raw_nm) if max_matches > 0 else raw_nm
        new_groups.append(
            {
                "group_id": new_gid,
                "layer": entry["layer"],
                "ability": entry["ability"],
                "side": entry["side"],
                "round_type": entry["round_type"],
                "time_bucket": entry["time_bucket"],
                "phase": entry["phase"],
                "player": entry["player"],
                "agent": entry["agent"],
                "year": entry["year"],
                "opponent_team_id": entry["opponent_team_id"],
                "n_rounds": n_r,
                "n_matches": n_m,
                "patches": sorted(entry["patches"]),
                "events": sorted(entry["events"]),
                "first_date": entry["first_date"],
                "last_date": entry["last_date"],
                "low_sample": n_r < MIN_SAMPLE_DEFAULT,
            }
        )
        for (cx, cy), (w_sum, cnt) in sorted(merged_cells_acc[mkey].items()):
            new_cells.append(
                {
                    "group_id": new_gid,
                    "cx": cx,
                    "cy": cy,
                    "weight_sum": _round_weight(w_sum),
                    "n": int(cnt),
                }
            )
    return new_groups, new_cells


def _format_team_map_payload(
    raw: dict[str, Any],
    *,
    prune_patch_event: bool,
) -> dict[str, Any]:
    margins = raw["margins"]
    raw_groups: list[dict[str, Any]] = list(raw.get("groups", []))
    raw_cells: list[dict[str, Any]] = list(raw.get("cells", []))

    if prune_patch_event:
        groups_src, cells_src = _prune_cube_patch_event(
            raw_groups,
            raw_cells,
            max_rounds=int(margins.get("total_rounds", 0)),
            max_matches=int(margins.get("total_matches", 0)),
        )
        pruned_dims = ["patch", "event"]
    else:
        groups_src = raw_groups
        cells_src = raw_cells
        pruned_dims = []

    groups_out: list[dict[str, Any]] = []
    for g in groups_src:
        item: dict[str, Any] = {
            "group_id": int(g["group_id"]),
            "layer": str(g["layer"]),
            "ability": str(g["ability"]),
            "side": str(g["side"]),
            "round_type": str(g["round_type"]),
            "time_bucket": str(g["time_bucket"]),
            "phase": str(g["phase"]),
            "player": str(g["player"]),
            "agent": str(g["agent"]),
            "year": str(g["year"]),
            "opponent_team_id": str(g["opponent_team_id"]),
            "n_rounds": int(g["n_rounds"]),
            "n_matches": int(g["n_matches"]),
            "patches": list(g.get("patches", [])),
            "events": list(g.get("events", [])),
            "first_date": str(g.get("first_date", "")),
            "last_date": str(g.get("last_date", "")),
            "low_sample": bool(g["low_sample"]),
        }
        if not prune_patch_event:
            item["patch"] = str(g["patch"])
            item["event"] = str(g["event"])
        groups_out.append(item)

    cells_out = [
        [
            int(c["group_id"]),
            _round_coord(float(c["cx"])),
            _round_coord(float(c["cy"])),
            _round_weight(float(c["weight_sum"])),
            int(c["n"]),
        ]
        for c in cells_src
    ]

    fps_out = [
        {
            "side": str(fp["side"]),
            "player": str(fp["player"]),
            "agent": str(fp["agent"]),
            "ability": str(fp["ability"]),
            "cx": _round_coord(float(fp["cx"])),
            "cy": _round_coord(float(fp["cy"])),
            "spread_cm": _round_coord(float(fp["spread_cm"])),
            "n_casts": int(fp["n_casts"]),
            "n_rounds": int(fp["n_rounds"]),
            "denom_rounds": int(fp["denom_rounds"]),
            "n_matches": int(fp["n_matches"]),
            "share": round(float(fp["share"]), 3),
            "callout": str(fp["callout"]),
            "low_sample": bool(fp["low_sample"]),
        }
        for fp in raw.get("fingerprints", [])
        if int(fp["n_casts"]) >= 4
    ]

    cov_out = [
        {
            "side": str(cv["side"]),
            "player": str(cv["player"]),
            "agent": str(cv["agent"]),
            "ability": str(cv["ability"]),
            "clustered_casts": int(cv["clustered_casts"]),
            "total_casts": int(cv["total_casts"]),
            "coverage": round(float(cv["coverage"]), 3),
        }
        for cv in raw.get("fingerprint_coverage", [])
    ]

    bounds_raw = raw["bounds"]
    bounds_out = {
        "min_x": _round_coord(float(bounds_raw["min_x"])),
        "max_x": _round_coord(float(bounds_raw["max_x"])),
        "min_y": _round_coord(float(bounds_raw["min_y"])),
        "max_y": _round_coord(float(bounds_raw["max_y"])),
    }

    return {
        "team_id": str(raw["team_id"]),
        "team_name": str(raw["team_name"]),
        "map": str(raw["map_name"]),
        "width_bins": int(raw.get("width_bins", UTILITY_BINS)),
        "bounds": bounds_out,
        "pruned_dimensions": pruned_dims,
        "cell_schema": ["group_id", "cx", "cy", "weight_sum", "n"],
        "margins": {
            "total_rounds": int(margins["total_rounds"]),
            "total_matches": int(margins["total_matches"]),
            "by_side": dict(margins.get("by_side", {})),
            "by_round_type": dict(margins.get("by_round_type", {})),
            "by_side_phase": dict(margins.get("by_side_phase", {})),
        },
        "ability_margins": {
            str(key): {
                "n_rounds": int(val["n_rounds"]),
                "n_matches": int(val["n_matches"]),
            }
            for key, val in sorted(dict(raw.get("ability_margins", {})).items())
        },
        "groups": groups_out,
        "cells": cells_out,
        "fingerprints": fps_out,
        "fingerprint_coverage": cov_out,
    }


def _format_op_map_payload(raw: dict[str, Any]) -> dict[str, Any]:
    bounds_raw = raw["bounds"]
    bounds_out = {
        "min_x": _round_coord(float(bounds_raw["min_x"])),
        "max_x": _round_coord(float(bounds_raw["max_x"])),
        "min_y": _round_coord(float(bounds_raw["min_y"])),
        "max_y": _round_coord(float(bounds_raw["max_y"])),
    }
    def cluster_out(c: dict[str, Any]) -> dict[str, Any]:
        return {
            "cx": _round_coord(float(c["cx"])),
            "cy": _round_coord(float(c["cy"])),
            "callout": str(c["callout"]),
            "n_stretches": int(c["n_stretches"]),
            "n_rounds": int(c["n_rounds"]),
            "n_matches": int(c["n_matches"]),
            "share": round(float(c["share"]), 3),
            "mean_hold_s": _round_weight(float(c["mean_hold_s"])),
            "op_kills": int(c["op_kills"]),
            "died_holding": int(c["died_holding"]),
            "aggression": str(c["aggression"]),
            "top_holder": str(c["top_holder"]),
            "top_agent": str(c["top_agent"]),
            "low_sample": bool(c["low_sample"]),
        }

    windows_out = []
    for w in raw.get("windows", []):
        clusters_out = [
            cluster_out(c) for c in w.get("clusters", []) if int(c["n_stretches"]) >= 4
        ]
        callouts_out = [
            cluster_out(c) for c in w.get("callouts", []) if int(c["n_stretches"]) >= 4
        ]
        windows_out.append(
            {
                "window": str(w["window"]),
                "n_stretches": int(w["n_stretches"]),
                "n_rounds": int(w["n_rounds"]),
                "n_matches": int(w["n_matches"]),
                "mean_hold_s": _round_weight(float(w["mean_hold_s"])),
                "op_kills": int(w["op_kills"]),
                "died_holding": int(w["died_holding"]),
                "aggressive_count": int(w["aggressive_count"]),
                "passive_count": int(w["passive_count"]),
                "low_sample": bool(w["low_sample"]),
                "clusters": clusters_out,
                "callouts": callouts_out,
            }
        )

    return {
        "team_id": str(raw["team_id"]),
        "team_name": str(raw["team_name"]),
        "map": str(raw["map_name"]),
        "width_bins": int(raw.get("width_bins", UTILITY_BINS)),
        "bounds": bounds_out,
        "raw_stretches": int(raw["raw_stretches"]),
        "merged_stretches": int(raw["merged_stretches"]),
        "buy_rates": list(raw.get("buy_rates", [])),
        "player_buy_rates": list(raw.get("player_buy_rates", [])),
        "holders": list(raw.get("holders", [])),
        "windows": windows_out,
        "handoffs": list(raw.get("handoffs", [])),
    }


def _write_all_exports(
    artifacts: dict[str, Any],
    out_dir: Path,
    *,
    prune_patch_event: bool,
) -> ExportSummary:
    for sub in ("maps", "teams", "counter", "selfscout"):
        sub_path = out_dir / sub
        if sub_path.exists():
            shutil.rmtree(sub_path)
    out_dir.mkdir(parents=True, exist_ok=True)

    category_bytes: dict[str, int] = {
        "manifest": 0,
        "maps": 0,
        "teams_maps": 0,
        "teams_op": 0,
        "teams_pistol": 0,
        "counter": 0,
        "selfscout": 0,
    }
    file_sizes: dict[str, int] = {}

    def record(rel_path: str, category: str, data: Any) -> None:
        is_manifest = rel_path == "manifest.json"
        stored_rel = rel_path if is_manifest else f"{rel_path}.gz"
        size = _write_json(out_dir / stored_rel, data, compress=not is_manifest)
        file_sizes[stored_rel] = size
        category_bytes[category] += size

    # 1. maps/<map>/density.json + callouts.json
    for mname, density in sorted(dict(artifacts.get("densities", {})).items()):
        bounds = density["bounds"]
        record(
            f"maps/{mname}/density.json",
            "maps",
            {
                "map": mname,
                "width": int(density.get("width", DENSITY_BINS)),
                "height": int(density.get("height", DENSITY_BINS)),
                "bounds": {
                    "min_x": _round_coord(float(bounds["min_x"])),
                    "max_x": _round_coord(float(bounds["max_x"])),
                    "min_y": _round_coord(float(bounds["min_y"])),
                    "max_y": _round_coord(float(bounds["max_y"])),
                },
                "total_ticks": int(density["total_ticks"]),
                "values": [int(v) for v in density["values"]],
            },
        )

    for mname, callout_data in sorted(dict(artifacts.get("callouts", {})).items()):
        bounds = callout_data["bounds"]
        record(
            f"maps/{mname}/callouts.json",
            "maps",
            {
                "map": mname,
                "width_bins": int(callout_data.get("width_bins", UTILITY_BINS)),
                "bounds": {
                    "min_x": _round_coord(float(bounds["min_x"])),
                    "max_x": _round_coord(float(bounds["max_x"])),
                    "min_y": _round_coord(float(bounds["min_y"])),
                    "max_y": _round_coord(float(bounds["max_y"])),
                },
                "method": {
                    "site_source": str(callout_data.get("site_source", "")),
                    "ab_rule": str(callout_data.get("ab_rule", "")),
                },
                "callouts": [
                    {
                        "label": str(c["label"]),
                        "kind": str(c["kind"]),
                        "cx": _round_coord(float(c["cx"])),
                        "cy": _round_coord(float(c["cy"])),
                        "n_support": int(c["n_support"]),
                    }
                    for c in callout_data.get("callouts", [])
                ],
            },
        )

    # 2. teams/<team_id>/maps/<map>.json
    for tid, maps_dict in sorted(dict(artifacts.get("team_maps", {})).items()):
        for mname, raw_tm in sorted(dict(maps_dict).items()):
            payload = _format_team_map_payload(raw_tm, prune_patch_event=prune_patch_event)
            record(f"teams/{tid}/maps/{mname}.json", "teams_maps", payload)

    # 3. teams/<team_id>/op/<map>.json
    for tid, maps_dict in sorted(dict(artifacts.get("op_profiles", {})).items()):
        for mname, raw_op in sorted(dict(maps_dict).items()):
            payload = _format_op_map_payload(raw_op)
            record(f"teams/{tid}/op/{mname}.json", "teams_op", payload)

    # 4. teams/<team_id>/pistol.json
    for tid, raw_pistol in sorted(dict(artifacts.get("pistol_profiles", {})).items()):
        record(
            f"teams/{tid}/pistol.json",
            "teams_pistol",
            {
                "team_id": str(raw_pistol["team_id"]),
                "team_name": str(raw_pistol["team_name"]),
                "maps": raw_pistol.get("maps", {}),
            },
        )

    # 5. counter/<team_id>.json
    for tid, raw_cp in sorted(dict(artifacts.get("counter_plans", {})).items()):
        cards_out = [
            {
                "id": str(c["id"]),
                "kind": str(c["kind"]),
                "map": str(c["map_name"]),
                "side": str(c["side"]),
                "title": str(c["title"]),
                "text": str(c["text"]),
                "support": round(float(c["support"]), 3),
                "numerator": int(c["numerator"]),
                "denominator": int(c["denominator"]),
                "n_matches": int(c["n_matches"]),
                "patches": list(c.get("patches", [])),
                "callout": c.get("callout"),
                "low_sample": bool(c["low_sample"]),
            }
            for c in raw_cp.get("cards", [])
        ]
        record(
            f"counter/{tid}.json",
            "counter",
            {
                "team_id": str(raw_cp["team_id"]),
                "team_name": str(raw_cp["team_name"]),
                "min_support": COUNTER_MIN_SUPPORT,
                "min_rounds": COUNTER_MIN_ROUNDS,
                "cards": cards_out,
            },
        )

    # 6. selfscout/<team_id>.json
    for tid, raw_ss in sorted(dict(artifacts.get("self_scouts", {})).items()):
        record(
            f"selfscout/{tid}.json",
            "selfscout",
            {
                "team_id": str(raw_ss["team_id"]),
                "team_name": str(raw_ss["team_name"]),
                "seasons": list(raw_ss.get("seasons", [])),
                "maps": raw_ss.get("maps", {}),
            },
        )

    # 7. manifest.json
    pruned_dims = ["patch", "event"] if prune_patch_event else []
    files_list = sorted(["manifest.json", *file_sizes.keys()])
    maps_manifest: dict[str, Any] = {}
    for mname, mdata in sorted(dict(artifacts.get("maps", {})).items()):
        b = mdata["bounds"]
        maps_manifest[mname] = {
            "bounds": {
                "min_x": _round_coord(float(b["min_x"])),
                "max_x": _round_coord(float(b["max_x"])),
                "min_y": _round_coord(float(b["min_y"])),
                "max_y": _round_coord(float(b["max_y"])),
            },
            "width_bins": int(mdata.get("width_bins", UTILITY_BINS)),
            "density_bins": int(mdata.get("density_bins", DENSITY_BINS)),
            "n_rounds": int(mdata["n_rounds"]),
            "n_matches": int(mdata["n_matches"]),
        }

    demo_raw = artifacts.get("demo")
    demo_payload: dict[str, Any] | None = None
    if isinstance(demo_raw, dict) and demo_raw.get("opponent_team_id"):
        demo_payload = {
            "opponent_team_id": str(demo_raw["opponent_team_id"]),
            "basis": str(demo_raw.get("basis", "")),
        }

    manifest_payload = {
        "code_version": str(artifacts.get("code_version", CODE_VERSION)),
        "generated_at": datetime.now(tz=UTC).isoformat(),
        "compression": "gzip",
        "demo": demo_payload,
        "min_sample_default": MIN_SAMPLE_DEFAULT,
        "width_bins": UTILITY_BINS,
        "density_bins": DENSITY_BINS,
        "pruned_dimensions": pruned_dims,
        "teams": list(artifacts.get("teams", [])),
        "maps": maps_manifest,
        "validation": list(artifacts.get("validation", [])),
        "counts": {
            "teams": len(artifacts.get("teams", [])),
            "maps": len(maps_manifest),
            "files": len(files_list),
            "raw_op_stretches": int(artifacts.get("raw_op_stretches", 0)),
            "merged_op_stretches": int(artifacts.get("merged_op_stretches", 0)),
        },
        "files": files_list,
    }
    record("manifest.json", "manifest", manifest_payload)

    total_bytes = sum(file_sizes.values())
    largest_file, largest_bytes = max(file_sizes.items(), key=lambda kv: (kv[1], kv[0]))

    return ExportSummary(
        out_dir=out_dir,
        n_files=len(file_sizes),
        total_bytes=total_bytes,
        largest_file=largest_file,
        largest_bytes=largest_bytes,
        category_bytes=category_bytes,
        pruned_dimensions=pruned_dims,
    )


def run_export(
    *,
    build_dir: Path,
    out_dir: Path,
    db_path: Path | None = None,
    max_bytes: int = MAX_EXPORT_BYTES,
) -> ExportSummary:
    """Export static JSON aggregate files from build_dir to out_dir with size budget check."""
    _ = db_path
    artifacts = load_build_artifacts(build_dir)
    summary = _write_all_exports(artifacts, out_dir, prune_patch_event=False)
    if summary.total_bytes > max_bytes:
        summary = _write_all_exports(artifacts, out_dir, prune_patch_event=True)
    return summary


def format_export_report(summary: ExportSummary) -> str:
    """Format a human-readable size report for stdout."""
    lines = [
        f"Exported {summary.n_files} files to {summary.out_dir}",
        f"Total size: {summary.total_bytes:,} bytes ({summary.total_bytes / (1024 * 1024):.2f} MB)",
        f"Largest file: {summary.largest_file} ({summary.largest_bytes:,} bytes)",
        f"Pruned dimensions: {', '.join(summary.pruned_dimensions) or 'none'}",
        "Per-category sizes:",
    ]
    for cat in sorted(summary.category_bytes.keys()):
        lines.append(f"  {cat}: {summary.category_bytes[cat]:,} bytes")
    return "\n".join(lines)
