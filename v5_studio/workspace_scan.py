"""Standalone V5 workspace discovery for COUNTER-ERA Studio (scans workspaces/ and examples/)."""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
V5_BOOKS_ROOT = REPO_ROOT / "workspaces"
V5_EXPERIMENTS_ROOT = REPO_ROOT / "examples"


def _read_json_safe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def _infer_title(work_dir: Path) -> str:
    cfg = _read_json_safe(work_dir / "v5_book_config.json")
    if cfg.get("book_title"):
        return str(cfg["book_title"])
    rm = _read_json_safe(work_dir / "v5_sidecar" / "book_roadmap.json")
    if rm.get("book_title"):
        return str(rm["book_title"])
    return work_dir.name


def discover_v5_workspaces(root: Path | None = None) -> list[tuple[str, Path]]:
    roots = [root] if root is not None else [V5_BOOKS_ROOT, V5_EXPERIMENTS_ROOT]
    found: list[tuple[int, float, str, Path]] = []
    seen: set[Path] = set()
    for scan_root in roots:
        if scan_root is None or not scan_root.is_dir():
            continue
        candidates: list[Path] = []
        for cfg in sorted(scan_root.rglob("v5_book_config.json")):
            candidates.append(cfg.parent)
        for sc in sorted(scan_root.rglob("v5_sidecar")):
            if sc.is_dir():
                candidates.append(sc.parent)
        for wd in candidates:
            res = wd.resolve()
            if res in seen:
                continue
            seen.add(res)
            if not (
                (wd / "v5_book_config.json").is_file()
                or (wd / "v5_sidecar" / "book_roadmap.json").is_file()
                or (wd / "v5_sidecar" / "lorebook.json").is_file()
            ):
                continue
            title = _infer_title(wd)
            ch_cnt = sum(1 for p in wd.glob("chapter-*") if p.is_dir() and re.match(r"chapter-\d+$", p.name))
            rel = wd.relative_to(scan_root).as_posix()
            prefix = "workspaces/" if scan_root == V5_BOOKS_ROOT else "examples/"
            label = f"{title} ({ch_cnt}章)  [{prefix}{rel}]"
            prio = (100000 if scan_root == V5_BOOKS_ROOT else 0) + ch_cnt
            found.append((prio, wd.stat().st_mtime, label, wd))
    found.sort(key=lambda it: (it[0], it[1]), reverse=True)
    return [(lbl, wd) for _, _, lbl, wd in found]


def list_v5_chapters(work_dir: Path) -> list[tuple[int, Path, dict[str, Any]]]:
    rows: list[tuple[int, Path, dict[str, Any]]] = []
    if not work_dir.is_dir():
        return rows
    for ch_dir in sorted(work_dir.glob("chapter-*")):
        if not ch_dir.is_dir():
            continue
        m = re.match(r"chapter-(\d+)$", ch_dir.name)
        if not m:
            continue
        ch_num = int(m.group(1))
        rows.append((ch_num, ch_dir, _read_json_safe(ch_dir / "summary.json")))
    rows.sort(key=lambda r: r[0])
    return rows
