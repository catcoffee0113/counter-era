"""Zhijie Lobotomy V5 Terminal — Local Flask + SSE Agent-First Control Plane Server.

Exposes:
- Human UI at `/` (Lobotomy Corp Facility Terminal aesthetic + Antigravity live stream)
- Self-describing AI assistant manifest at `GET /api/agent/schema`
- Complete deterministic JSON REST API for AI assistants & `v5ctl.py`:
  * GET  /api/state                 — full atomic book + GPU + runner + metrics snapshot
  * GET  /api/books                 — list all isolated V5 workspaces
  * POST /api/books/select          — switch active V5 book
  * POST /api/books/new             — create new isolated V5 book
  * GET  /api/chapters/<n>          — draft_final, draft_raw, plan, patch_report, diffs, summary
  * POST /api/chapters/<n>/save     — save edited draft_final (+ auto backup)
  * POST /api/chapters/<n>/patch    — surgical AI text patch (`old_text` -> `new_text`)
  * GET  /api/council               — all VolumeBeatSheets + Mini-Arcs + 3-brain debate transcripts
  * GET  /api/roadmap               — 10-volume elastic roadmap & foreshadow matrix
  * GET  /api/config                — book config + parsed cast cards (ID / gender / exclusive props)
  * POST /api/config                — update cast_cards, premise, world_axioms, pov_mode, writer_profile
  * POST /api/director/command      — unified Human & AI director command bus
  * GET  /api/events                — recent runner & director event timeline
  * GET  /api/export/download       — download latest exported full-book .txt
  * GET  /api/stream                — real-time SSE heartbeat & live event stream

STRICT PRODUCTION FREEZE: never writes to frozen V4 project directories.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
from pathlib import Path
import re
import sys
import threading
import time
from typing import Any

from flask import Flask, Response, jsonify, request, send_file, send_from_directory

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from multimind.v5.concept_glossary import ConceptEntry, ConceptGlossary
from multimind.v5.lorebook_rehearsal import DynamicLorebook, LoreEntry
from multimind.v5.emotional_arc_ledger import EmotionalArcLedger, RelationshipBond, make_pair_key
from multimind.v5.book_corpus_forger import BookCorpusPack
from multimind.v5.dramatic_plan import (
    extract_gender_map,
    extract_id_map,
    extract_prop_map,
    infer_protagonist_name,
)
from v5_studio.director import (
    append_jsonl,
    atomic_write_json,
    audit_chapter_deterministic,
    build_paragraph_diffs,
    detect_live_gpu_substage,
    execute_director_command,
    export_book_txt,
    list_director_queue,
    now_iso,
    read_json_safe,
    read_jsonl_tail,
)
from v5_studio.workspace_scan import V5_BOOKS_ROOT, V5_EXPERIMENTS_ROOT, discover_v5_workspaces, list_v5_chapters


STATIC_DIR = Path(__file__).resolve().parent / "static"
LAST_WD_FILE = Path(__file__).resolve().parent / ".last_work_dir.json"


def _default_work_dir() -> Path:
    # 1) Honor last explicitly selected V5 workspace if it still exists and is isolated
    saved = read_json_safe(LAST_WD_FILE)
    raw_saved = str(saved.get("work_dir") or "").strip()
    if raw_saved:
        sp = Path(raw_saved)
        if sp.is_dir() and ("v5_books" in sp.parts or "experiments" in sp.parts):
            return sp.resolve()
    # 2) Otherwise pick top discovered standalone V5 book (highest chapter count in storage/zhijie/v5_books/)
    ws = discover_v5_workspaces()
    if ws:
        return ws[0][1].resolve()
    V5_BOOKS_ROOT.mkdir(parents=True, exist_ok=True)
    return V5_BOOKS_ROOT.resolve()


def _parse_cast_cards(cards: list[str]) -> list[dict[str, Any]]:
    gmap = extract_gender_map(cards)
    imap = extract_id_map(cards)
    pmap = extract_prop_map(cards)
    out: list[dict[str, Any]] = []
    for raw in cards:
        s = str(raw or "").strip()
        if not s:
            continue
        name = re.split(r"[（(：:]", s, maxsplit=1)[0].strip()
        out.append({
            "name": name,
            "id": imap.get(name, ""),
            "gender": gmap.get(name, "?"),
            "props": list(pmap.get(name, ())),
            "raw": s,
        })
    return out


def _build_book_snapshot(work_dir: Path) -> dict[str, Any]:
    cfg = read_json_safe(work_dir / "v5_book_config.json")
    rm = read_json_safe(work_dir / "v5_sidecar" / "book_roadmap.json")
    runner = read_json_safe(work_dir / "v5_sidecar" / "auto_runner_status.json")
    gpu = detect_live_gpu_substage(work_dir, runner)
    stop_pending = (work_dir / "v5_sidecar" / "auto_runner.stop").is_file()
    queue = list_director_queue(work_dir)
    chapters_raw = list_v5_chapters(work_dir)

    chapters: list[dict[str, Any]] = []
    total_pure = 0
    total_patches = 0
    total_cliches = 0
    total_not_but = 0
    total_leaks = 0
    dial_vals: list[float] = []
    para_vals: list[float] = []

    for ch_num, ch_dir, summary in chapters_raw:
        fm = dict(summary.get("final_metrics") or {})
        tel = dict(summary.get("telemetry") or {})
        pw = int(fm.get("pure_words") or tel.get("chars") or 0)
        if pw == 0 and (ch_dir / "draft_final.txt").is_file():
            txt = (ch_dir / "draft_final.txt").read_text(encoding="utf-8")
            pw = len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", txt))
        total_pure += pw
        pa = int(summary.get("patches_applied") or 0)
        pr = int(summary.get("patches_rejected") or 0)
        total_patches += pa
        total_cliches += int(fm.get("essay_cliche_count") or 0)
        total_not_but += int(fm.get("cross_not_but_count") or 0)
        total_leaks += len(summary.get("anchor_leaks") or ()) + int(tel.get("leaks") or 0)
        avg_p = fm.get("avg_para") if fm.get("avg_para") is not None else tel.get("avg_para")
        dial_p = fm.get("dialogue_pct")
        if dial_p is None and (ch_dir / "draft_final.txt").is_file():
            txt_d = (ch_dir / "draft_final.txt").read_text(encoding="utf-8")
            q_chars = sum(len(s) for s in re.findall(r"“[^”\n]+”", txt_d))
            dial_p = round(q_chars / max(len(re.sub(r"\s+", "", txt_d)), 1) * 100.0, 1)
        if dial_p is not None:
            dial_vals.append(float(dial_p))
        if avg_p is not None:
            para_vals.append(float(avg_p))
        chapters.append({
            "chapter": ch_num,
            "title": str(summary.get("title") or f"第{ch_num}章"),
            "volume_id": str(summary.get("volume_id") or ""),
            "pure_words": pw,
            "avg_para": avg_p,
            "dialogue_pct": dial_p,
            "em_dash": fm.get("em_dash_count", 0),
            "cliche": fm.get("essay_cliche_count", 0),
            "not_but": fm.get("cross_not_but_count", 0),
            "patches_applied": pa,
            "patches_rejected": pr,
            "total_sec": summary.get("total_sec") or summary.get("sec"),
        })

    # Load all volume beat sheets summary
    bs_dir = work_dir / "v5_sidecar" / "volume_beat_sheets"
    council_vols: list[dict[str, Any]] = []
    if bs_dir.is_dir():
        for p in sorted(bs_dir.glob("*.json")):
            d = read_json_safe(p)
            if d:
                council_vols.append({
                    "volume_id": d.get("volume_id"),
                    "volume_index": d.get("volume_index"),
                    "volume_title": d.get("volume_title"),
                    "start_chapter": d.get("start_chapter"),
                    "end_chapter": d.get("end_chapter"),
                    "mini_arcs": d.get("mini_arcs") or [],
                    "gatekeeper_verdict": d.get("gatekeeper_verdict"),
                    "seed_count": len(d.get("chapter_seeds") or ()),
                })
        council_vols.sort(key=lambda x: int(x.get("volume_index") or 0))

    cards = list(cfg.get("cast_cards") or ())
    glossary_raw = read_json_safe(work_dir / "v5_sidecar" / "concept_glossary.json")
    glossary_obj = ConceptGlossary.from_dict(glossary_raw)
    if not glossary_obj.entries and cards:
        glossary_obj.ensure_seeded(
            cast_cards=cards,
            world_axioms=list(cfg.get("world_axioms") or ()),
            premise=str(cfg.get("premise") or ""),
        )
    lore_obj = DynamicLorebook.load(work_dir / "v5_sidecar" / "lorebook.json")
    reh_dir = work_dir / "v5_sidecar" / "rehearsals"
    reh_count = sum(1 for _ in reh_dir.glob("*.json")) if reh_dir.is_dir() else 0

    # V5.8 Dual-Brain Corpus Pack + Irreversible Emotional Arc Ledger telemetry
    pack_path = work_dir / "book_corpus_pack.json"
    v58_pack_info: dict[str, Any] = {"forged": False, "cv_count": 0}
    if pack_path.is_file():
        try:
            pk = BookCorpusPack.load(pack_path)
            cv_cnt = sum(1 for m in pk.modes.values() if pk.get_control_vector_path(m.mode_id) is not None)
            v58_pack_info = {
                "forged": True,
                "source_kind": pk.source_kind,
                "source_label": pk.source_label,
                "rough_voice_enabled": pk.rough_voice_enabled,
                "shield_count": len(pk.shield_terms),
                "modes": list(pk.modes.keys()),
                "cv_count": cv_cnt,
                "cv_scale": pk.cv_scale,
                "bridge_oos_cosine": pk.bridge_oos_cosine,
            }
        except Exception:
            pass
    emo_path = (
        work_dir / "emotional_arc_ledger.json"
        if (work_dir / "emotional_arc_ledger.json").is_file()
        else work_dir / "v5_sidecar" / "emotional_arc_ledger.json"
    )
    emo_ledger = EmotionalArcLedger.load(emo_path) if emo_path.is_file() else EmotionalArcLedger()
    if not emo_ledger.bonds and cards:
        emo_ledger.ensure_seeded_from_cast(
            protagonist=str(cfg.get("protagonist_name") or infer_protagonist_name(cards)),
            cast_cards=cards,
        )
    forge_status = read_json_safe(work_dir / "v5_sidecar" / "v58_forge_status.json")
    v58_status = {
        "rough_emotional_voice": bool(cfg.get("rough_emotional_voice", v58_pack_info.get("forged", True))),
        "enable_cerebellar_cv": bool(cfg.get("enable_cerebellar_cv", True)),
        "pack": v58_pack_info,
        "forge_status": forge_status,
        "emotional_ledger": emo_ledger.to_dict(),
    }
    return {
        "server_time": now_iso(),
        "work_dir": str(work_dir),
        "book_title": str(cfg.get("book_title") or rm.get("book_title") or work_dir.name),
        "pov_mode": str(cfg.get("pov_mode") or "first_person"),
        "protagonist_name": str(cfg.get("protagonist_name") or infer_protagonist_name(cards)),
        "writer_profile": str(cfg.get("writer_profile") or "writing_dpo"),
        "channel_profile": str(cfg.get("channel_profile") or "fanqie_serial"),
        "gpu": gpu,
        "runner": runner,
        "stop_pending": stop_pending,
        "director_queue": queue,
        "glossary": glossary_obj.to_dict(),
        "v56_status": {
            "lore_total": len(lore_obj.entries),
            "lore_retired": sum(1 for e in lore_obj.entries if e.status == "retired"),
            "rehearsal_count": reh_count,
        },
        "v58_status": v58_status,
        "stats": {
            "chapter_count": len(chapters),
            "total_pure_words": total_pure,
            "target_total_words": int(cfg.get("target_total_words") or rm.get("estimated_total_chars") or 1_200_000),
            "total_target_chapters": int(rm.get("total_chapters") or 360),
            "avg_dialogue_pct": round(sum(dial_vals) / len(dial_vals), 1) if dial_vals else 0.0,
            "avg_para_len": round(sum(para_vals) / len(para_vals), 1) if para_vals else 0.0,
            "total_patches_applied": total_patches,
            "total_cliches": total_cliches,
            "total_not_but": total_not_but,
            "total_leaks": total_leaks,
        },
        "volumes": rm.get("volumes") or [],
        "council_summary": council_vols,
        "cast": _parse_cast_cards(cards),
        "chapters": chapters,
        "recent_events": read_jsonl_tail(work_dir / "v5_sidecar" / "auto_runner_events.jsonl", limit=40),
        "director_log": read_jsonl_tail(work_dir / "v5_sidecar" / "director_log.jsonl", limit=30),
    }


def create_app(initial_work_dir: Path | None = None) -> Flask:
    app = Flask(__name__, static_folder=str(STATIC_DIR), static_url_path="/static")
    state_lock = threading.Lock()
    active_holder = {"work_dir": (initial_work_dir or _default_work_dir()).resolve()}

    def get_wd() -> Path:
        with state_lock:
            return active_holder["work_dir"]

    def set_wd(p: Path) -> None:
        resolved = p.resolve()
        with state_lock:
            active_holder["work_dir"] = resolved
        try:
            atomic_write_json(LAST_WD_FILE, {"work_dir": str(resolved), "updated_at": now_iso()})
        except Exception:
            pass

    @app.route("/")
    def index() -> Any:
        return send_from_directory(str(STATIC_DIR), "index.html")

    @app.route("/api/agent/schema", methods=["GET"])
    def agent_schema() -> Any:
        """Self-describing manifest so any AI assistant instantly knows every control endpoint."""
        wd = get_wd()
        return jsonify({
            "service": "Zhijie Lobotomy V5.8 Dual-Brain Terminal",
            "version": "5.8.0",
            "active_work_dir": str(wd),
            "cli_tool": str(ROOT / "v5_studio" / "v5ctl.py"),
            "endpoints": {
                "GET /api/state": "Atomic snapshot of active book, GPU substage, chapters, stats, cast, queue, v58 dual-brain & emotional ledger.",
                "GET /api/v58/status": "V5.8 BookCorpusPack, cerebellar GGUF status, and EmotionalArcLedger bonds/milestones.",
                "POST /api/v58/forge": "Body: {mode?:'tags'|'sample', sample_path?, rough_voice?:true}. Forge BookCorpusPack + Golden-Ratio Cerebellar GGUFs.",
                "POST /api/v58/emotion/bond": "Body: {char_a, char_b, trust?, tension?, unresolved_knot?, milestone?}. Update/seed irreversible relationship bond.",
                "GET /api/books": "List all isolated V5 books.",
                "POST /api/books/select": "Body: {work_dir}. Switch active V5 book.",
                "POST /api/books/new": "Body: {book_title, premise, cast_cards[], world_axioms[], pov_mode}. Create isolated V5 book.",
                "GET /api/chapters/<n>": "Full chapter payload: draft_final, draft_raw, dramatic_plan, patch_report, diffs, summary.",
                "POST /api/chapters/<n>/save": "Body: {content, actor?}. Save full edited draft_final with automatic backup.",
                "POST /api/chapters/<n>/patch": "Body: {old_text, new_text, actor?}. Surgical exact-substring replacement in draft_final.",
                "GET /api/chapters/<n>/audit": "Fast 0ms deterministic guardrail + honorific + metric audit.",
                "GET /api/council": "Full Breakout Genesis Council transcripts (incl. V5.6 Chemistry Audition), mini-arcs, and chapter seeds.",
                "GET /api/roadmap": "Full 10-volume elastic book roadmap & foreshadow ledger.",
                "GET /api/config": "Full v5_book_config.json + parsed cast table.",
                "POST /api/config": "Update cast_cards, premise, world_axioms, pov_mode, writer_profile.",
                "GET /api/glossary": "V5.2 ConceptGlossary (explained green vs ungrounded red proper nouns).",
                "POST /api/glossary": "Body: {entries:[{term, plain_meaning, category, explained_in_chapter?}]}. Upsert concept glossary.",
                "GET /api/lorebook": "V5.6 Dynamic Lorebook (keyword-triggered active/retired cast, props, hidden_agenda & speech_quirk).",
                "POST /api/lorebook": "Body: {entries:[...], retire?:[title_or_id]}. Upsert entries or retire decommissioned props.",
                "GET /api/rehearsals": "V5.6 Asymmetric-Information Dual-Actor Blind Rehearsal transcripts.",
                "POST /api/director/command": "Body: {command, actor?}. Unified command bus (/roll N, /stop, /seed ..., /clear-seed, /audit N, /council V, /export, /status, or natural Chinese).",
                "GET /api/export/download": "Export & download full book UTF-8 .txt.",
                "GET /api/stream": "Real-time Server-Sent Events stream of live state snapshots.",
            },
        })

    @app.route("/api/state", methods=["GET"])
    def api_state() -> Any:
        return jsonify(_build_book_snapshot(get_wd()))

    @app.route("/api/books", methods=["GET"])
    def api_books() -> Any:
        wd = get_wd()
        items = []
        for label, path in discover_v5_workspaces():
            items.append({
                "label": label,
                "work_dir": str(path),
                "active": path.resolve() == wd,
            })
        return jsonify({"books": items, "active_work_dir": str(wd)})

    @app.route("/api/books/select", methods=["POST"])
    def api_books_select() -> Any:
        body = request.get_json(silent=True) or {}
        raw_wd = str(body.get("work_dir") or "").strip()
        p = Path(raw_wd)
        if not raw_wd or not p.is_dir():
            return jsonify({"ok": False, "error": "invalid_work_dir"}), 400
        # Enforce V4 production freeze isolation!
        if "projects" in p.parts and "experiments" not in p.parts and "v5_books" not in p.parts:
            return jsonify({"ok": False, "error": "v4_production_freeze_blocked"}), 403
        set_wd(p)
        return jsonify({"ok": True, "work_dir": str(p.resolve()), "state": _build_book_snapshot(p.resolve())})

    @app.route("/api/books/new", methods=["POST"])
    def api_books_new() -> Any:
        body = request.get_json(silent=True) or {}
        title = str(body.get("book_title") or "").strip()
        if not title:
            return jsonify({"ok": False, "error": "book_title_required"}), 400
        safe = re.sub(r'[\\/:*?"<>|]+', "_", title).strip() or "v5_book"
        wd = (V5_BOOKS_ROOT / safe).resolve()
        wd.mkdir(parents=True, exist_ok=True)
        cards = [str(x).strip() for x in (body.get("cast_cards") or ()) if str(x).strip()]
        axioms = [str(x).strip() for x in (body.get("world_axioms") or ()) if str(x).strip()]
        cfg = {
            "book_title": title,
            "premise": str(body.get("premise") or "").strip(),
            "cast_cards": cards,
            "world_axioms": axioms,
            "channel_profile": str(body.get("channel_profile") or "fanqie_serial"),
            "writer_profile": str(body.get("writer_profile") or "writing_dpo"),
            "pov_mode": str(body.get("pov_mode") or "first_person"),
            "protagonist_name": str(body.get("protagonist_name") or infer_protagonist_name(cards)),
            "tags": [str(x).strip() for x in (body.get("tags") or ()) if str(x).strip()],
            "rough_emotional_voice": bool(body.get("rough_emotional_voice", True)),
            "enable_cerebellar_cv": bool(body.get("enable_cerebellar_cv", True)),
            "volume_count": int(body.get("volume_count") or 10),
            "target_total_words": int(body.get("target_total_words") or 1_200_000),
        }
        atomic_write_json(wd / "v5_book_config.json", cfg)
        set_wd(wd)
        return jsonify({"ok": True, "work_dir": str(wd), "config": cfg})

    @app.route("/api/chapters/<int:chapter>", methods=["GET"])
    def api_chapter_detail(chapter: int) -> Any:
        wd = get_wd()
        ch_dir = wd / f"chapter-{chapter:03d}"
        if not ch_dir.is_dir():
            return jsonify({"ok": False, "error": f"chapter_{chapter}_not_found"}), 404
        draft_final = (ch_dir / "draft_final.txt").read_text(encoding="utf-8") if (ch_dir / "draft_final.txt").is_file() else ""
        draft_raw = (ch_dir / "draft_raw.txt").read_text(encoding="utf-8") if (ch_dir / "draft_raw.txt").is_file() else ""
        return jsonify({
            "ok": True,
            "chapter": chapter,
            "draft_final": draft_final,
            "draft_raw": draft_raw,
            "summary": read_json_safe(ch_dir / "summary.json"),
            "dramatic_plan": read_json_safe(ch_dir / "dramatic_plan.json"),
            "patch_report": read_json_safe(ch_dir / "patch_report.json"),
            "diffs": build_paragraph_diffs(draft_raw, draft_final),
        })

    @app.route("/api/chapters/<int:chapter>/save", methods=["POST"])
    def api_chapter_save(chapter: int) -> Any:
        wd = get_wd()
        ch_dir = wd / f"chapter-{chapter:03d}"
        draft_path = ch_dir / "draft_final.txt"
        if not ch_dir.is_dir():
            return jsonify({"ok": False, "error": f"chapter_{chapter}_not_found"}), 404
        body = request.get_json(silent=True) or {}
        content = str(body.get("content") or "").strip()
        actor = str(body.get("actor") or "human")
        if not content:
            return jsonify({"ok": False, "error": "empty_content"}), 400
        if draft_path.is_file():
            bak_dir = ch_dir / "backups"
            bak_dir.mkdir(exist_ok=True)
            ts_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
            (bak_dir / f"draft_final_{ts_tag}.txt").write_text(draft_path.read_text(encoding="utf-8"), encoding="utf-8")
        draft_path.write_text(content, encoding="utf-8")
        pw = len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", content))
        append_jsonl(wd / "v5_sidecar" / "director_log.jsonl", {
            "actor": actor,
            "action": "save_chapter",
            "chapter": chapter,
            "pure_words": pw,
        })
        return jsonify({"ok": True, "chapter": chapter, "pure_words": pw})

    @app.route("/api/chapters/<int:chapter>/patch", methods=["POST"])
    def api_chapter_patch(chapter: int) -> Any:
        """Surgical exact-substring patch endpoint built specifically for AI assistants."""
        wd = get_wd()
        ch_dir = wd / f"chapter-{chapter:03d}"
        draft_path = ch_dir / "draft_final.txt"
        if not draft_path.is_file():
            return jsonify({"ok": False, "error": f"chapter_{chapter}_not_found"}), 404
        body = request.get_json(silent=True) or {}
        old_text = str(body.get("old_text") or "")
        new_text = str(body.get("new_text") or "")
        actor = str(body.get("actor") or "ai_agent")
        if not old_text:
            return jsonify({"ok": False, "error": "old_text_required"}), 400
        cur = draft_path.read_text(encoding="utf-8")
        count = cur.count(old_text)
        if count == 0:
            return jsonify({"ok": False, "error": "old_text_not_found"}), 404
        bak_dir = ch_dir / "backups"
        bak_dir.mkdir(exist_ok=True)
        ts_tag = datetime.now().strftime("%Y%m%d_%H%M%S")
        (bak_dir / f"draft_final_{ts_tag}.txt").write_text(cur, encoding="utf-8")
        updated = cur.replace(old_text, new_text, 1) if bool(body.get("first_only", True)) else cur.replace(old_text, new_text)
        draft_path.write_text(updated, encoding="utf-8")
        append_jsonl(wd / "v5_sidecar" / "director_log.jsonl", {
            "actor": actor,
            "action": "surgical_patch_chapter",
            "chapter": chapter,
            "occurrences_found": count,
            "old_preview": old_text[:60],
            "new_preview": new_text[:60],
        })
        return jsonify({"ok": True, "chapter": chapter, "occurrences_found": count, "replaced": 1 if body.get("first_only", True) else count})

    @app.route("/api/chapters/<int:chapter>/audit", methods=["GET"])
    def api_chapter_audit(chapter: int) -> Any:
        res = audit_chapter_deterministic(get_wd(), chapter)
        return jsonify(res), (200 if res.get("ok") else 404)

    @app.route("/api/council", methods=["GET"])
    def api_council() -> Any:
        wd = get_wd()
        bs_dir = wd / "v5_sidecar" / "volume_beat_sheets"
        sheets: list[dict[str, Any]] = []
        if bs_dir.is_dir():
            for p in sorted(bs_dir.glob("*.json")):
                d = read_json_safe(p)
                if d:
                    sheets.append(d)
        sheets.sort(key=lambda x: int(x.get("volume_index") or 0))
        return jsonify({"sheets": sheets})

    @app.route("/api/roadmap", methods=["GET"])
    def api_roadmap() -> Any:
        wd = get_wd()
        return jsonify({
            "roadmap": read_json_safe(wd / "v5_sidecar" / "book_roadmap.json"),
            "ledger": read_json_safe(wd / "v5_sidecar" / "reader_payoff_ledger.json"),
        })

    @app.route("/api/config", methods=["GET", "POST"])
    def api_config() -> Any:
        wd = get_wd()
        cfg_path = wd / "v5_book_config.json"
        if request.method == "GET":
            cfg = read_json_safe(cfg_path)
            return jsonify({"config": cfg, "cast": _parse_cast_cards(list(cfg.get("cast_cards") or ()))})
        body = request.get_json(silent=True) or {}
        cfg = read_json_safe(cfg_path)
        for k in ("book_title", "premise", "cast_cards", "world_axioms", "pov_mode", "protagonist_name", "writer_profile", "channel_profile", "volume_count", "target_total_words", "tags", "rough_emotional_voice", "enable_cerebellar_cv"):
            if k in body:
                cfg[k] = body[k]
        if "cast_cards" in body and not body.get("protagonist_name"):
            cfg["protagonist_name"] = infer_protagonist_name(list(cfg.get("cast_cards") or ()))
        atomic_write_json(cfg_path, cfg)
        append_jsonl(wd / "v5_sidecar" / "director_log.jsonl", {
            "actor": str(body.get("actor") or "human"),
            "action": "update_config",
        })
        return jsonify({"ok": True, "config": cfg, "cast": _parse_cast_cards(list(cfg.get("cast_cards") or ()))})

    @app.route("/api/glossary", methods=["GET", "POST"])
    def api_glossary() -> Any:
        wd = get_wd()
        g_path = wd / "v5_sidecar" / "concept_glossary.json"
        if request.method == "GET":
            g = ConceptGlossary.from_dict(read_json_safe(g_path))
            if not g.entries:
                cfg = read_json_safe(wd / "v5_book_config.json")
                g.ensure_seeded(
                    cast_cards=list(cfg.get("cast_cards") or ()),
                    world_axioms=list(cfg.get("world_axioms") or ()),
                    premise=str(cfg.get("premise") or ""),
                )
            return jsonify({"ok": True, "glossary": g.to_dict()})
        body = request.get_json(silent=True) or {}
        g = ConceptGlossary.from_dict(read_json_safe(g_path))
        for row in body.get("entries") or ():
            if isinstance(row, dict) and str(row.get("term") or "").strip():
                g.upsert(ConceptEntry.from_mapping(row))
        atomic_write_json(g_path, g.to_dict())
        append_jsonl(wd / "v5_sidecar" / "director_log.jsonl", {
            "actor": str(body.get("actor") or "human"),
            "action": "update_glossary",
            "total": len(g.entries),
        })
        return jsonify({"ok": True, "glossary": g.to_dict()})

    @app.route("/api/lorebook", methods=["GET", "POST"])
    def api_lorebook() -> Any:
        wd = get_wd()
        lb_path = wd / "v5_sidecar" / "lorebook.json"
        if request.method == "GET":
            lb = DynamicLorebook.load(lb_path)
            if not lb.entries:
                cfg = read_json_safe(wd / "v5_book_config.json")
                lb.ensure_seeded(
                    cast_cards=list(cfg.get("cast_cards") or ()),
                    world_axioms=list(cfg.get("world_axioms") or ()),
                )
            return jsonify({"ok": True, "lorebook": lb.to_dict()})
        body = request.get_json(silent=True) or {}
        lb = DynamicLorebook.load(lb_path)
        for row in body.get("entries") or ():
            if isinstance(row, dict) and str(row.get("title") or row.get("entry_id") or "").strip():
                lb.upsert(LoreEntry.from_mapping(row))
        for ret in body.get("retire") or ():
            if str(ret or "").strip():
                lb.mark_retired(str(ret).strip())
        lb.save(lb_path)
        append_jsonl(wd / "v5_sidecar" / "director_log.jsonl", {
            "actor": str(body.get("actor") or "human"),
            "action": "update_lorebook",
            "total": len(lb.entries),
        })
        return jsonify({"ok": True, "lorebook": lb.to_dict()})

    @app.route("/api/rehearsals", methods=["GET"])
    def api_rehearsals() -> Any:
        wd = get_wd()
        reh_dir = wd / "v5_sidecar" / "rehearsals"
        rows: list[dict[str, Any]] = []
        if reh_dir.is_dir():
            for p in sorted(reh_dir.glob("*.json"), reverse=True)[:25]:
                d = read_json_safe(p)
                if d:
                    rows.append(d)
        return jsonify({"ok": True, "rehearsals": rows})

    @app.route("/api/v58/status", methods=["GET"])
    def api_v58_status() -> Any:
        snap = _build_book_snapshot(get_wd())
        return jsonify({"ok": True, "v58_status": snap.get("v58_status") or {}})

    @app.route("/api/v58/emotion/bond", methods=["POST"])
    def api_v58_emotion_bond() -> Any:
        wd = get_wd()
        body = request.get_json(silent=True) or {}
        ca = str(body.get("char_a") or "").strip()
        cb = str(body.get("char_b") or "").strip()
        if not ca or not cb:
            return jsonify({"ok": False, "error": "char_a_and_char_b_required"}), 400
        emo_path = (
            wd / "emotional_arc_ledger.json"
            if (wd / "emotional_arc_ledger.json").is_file()
            else wd / "v5_sidecar" / "emotional_arc_ledger.json"
        )
        ledger = EmotionalArcLedger.load(emo_path)
        bond = ledger.get_bond(ca, cb)
        if bond is None:
            bond = RelationshipBond(pair_key=make_pair_key(ca, cb), char_a=ca, char_b=cb)
        if "trust" in body:
            bond.trust = max(0, min(100, int(body["trust"])))
            bond.advance_stage()
        if "tension" in body:
            bond.tension = max(0, min(100, int(body["tension"])))
        if "unresolved_knot" in body:
            bond.unresolved_knot = str(body["unresolved_knot"]).strip()
        if str(body.get("milestone") or "").strip():
            bond.record_breakthrough(
                chapter=int(body.get("chapter") or 0),
                summary=str(body["milestone"]).strip(),
                trust_delta=int(body.get("trust_delta") or 0),
                tension_delta=0,
            )
        ledger.upsert_bond(bond)
        ledger.save(emo_path)
        append_jsonl(wd / "v5_sidecar" / "director_log.jsonl", {
            "actor": str(body.get("actor") or "human"),
            "action": "v58_update_bond",
            "pair": f"{ca}↔{cb}",
            "trust": bond.trust,
            "stage": bond.stage,
        })
        return jsonify({"ok": True, "bond": bond.to_dict(), "emotional_ledger": ledger.to_dict()})

    @app.route("/api/v58/forge", methods=["POST"])
    def api_v58_forge() -> Any:
        """Kick off background Book-Init LLM Forge + Golden-Ratio Cerebellar GGUF Minting for active book."""
        import subprocess
        wd = get_wd()
        body = request.get_json(silent=True) or {}
        mode = str(body.get("mode") or "tags").strip().lower()
        sample_path = str(body.get("sample_path") or "").strip()
        rough_voice = bool(body.get("rough_voice", True))
        status_p = wd / "v5_sidecar" / "v58_forge_status.json"
        runner = read_json_safe(wd / "v5_sidecar" / "auto_runner_status.json")
        gpu = detect_live_gpu_substage(wd, runner)
        if gpu.get("alive"):
            return jsonify({"ok": False, "error": "gpu_busy_with_runner", "message": "GPU 正被连跑占用，请先安全停止后再炼制双脑包！"}), 409

        atomic_write_json(status_p, {"state": "forging", "mode": mode, "started_at": now_iso(), "message": "Author 9B 正在炼制双脑语料包与小脑控制向量..."})
        forge_script = (
            "import json, sys, traceback; from pathlib import Path; "
            f"sys.path.insert(0, {str(ROOT)!r}); "
            "from multimind.v5 import BookCorpusForger, launch_local_llama; "
            "from multimind.v5.pipeline import DEFAULT_AUTHOR_MODEL; "
            f"wd = Path({str(wd)!r}); status_p = wd / 'v5_sidecar' / 'v58_forge_status.json'; "
            "cfg = json.loads((wd / 'v5_book_config.json').read_text(encoding='utf-8-sig')); "
            "forger = BookCorpusForger(); "
            "try:\n"
            "  with launch_local_llama(DEFAULT_AUTHOR_MODEL, log_dir=wd/'logs', tag='v58_forge') as cli:\n"
            f"    if {mode!r} == 'sample' and {sample_path!r} and Path({sample_path!r}).is_file():\n"
            f"      pk = forger.forge_from_sample(cli, sample_path=Path({sample_path!r}), book_title=cfg.get('book_title', wd.name), cast_cards=cfg.get('cast_cards', []), pov_mode=cfg.get('pov_mode','first_person'), rough_voice_enabled={rough_voice!r})\n"
            "    else:\n"
            "      tags = cfg.get('tags') or [cfg.get('channel_profile','硬核网文'), '糙笔真情', '强情感拉扯']\n"
            f"      pk = forger.forge_from_tags(cli, book_title=cfg.get('book_title', wd.name), tags=tags, premise=cfg.get('premise',''), cast_cards=cfg.get('cast_cards', []), pov_mode=cfg.get('pov_mode','first_person'), rough_voice_enabled={rough_voice!r})\n"
            "  pk = forger.mint_cerebellar_pack(pk, out_dir=wd/'cerebellar_pack', scale=1.8, layer_range=(22,30), w_deai=0.55, w_static=0.25, w_scene=0.20)\n"
            "  pk.save(wd / 'book_corpus_pack.json')\n"
            "  status_p.write_text(json.dumps({'state':'ready','message':f'炼炉完成！已铸造 {len(pk.modes)} 枚小脑向量 (OOS cos={pk.bridge_oos_cosine})','forged_sec':pk.forged_sec}, ensure_ascii=False, indent=2), encoding='utf-8')\n"
            "except Exception as exc:\n"
            "  status_p.write_text(json.dumps({'state':'error','message':str(exc),'trace':traceback.format_exc()[-800:]}, ensure_ascii=False, indent=2), encoding='utf-8')\n"
        )
        log_dir = wd / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        out_f = (log_dir / "v58_forge_bg.log").open("w", encoding="utf-8")
        flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        proc = subprocess.Popen(
            [sys.executable, "-B", "-X", "utf8", "-c", forge_script],
            cwd=str(ROOT), stdout=out_f, stderr=subprocess.STDOUT, creationflags=flags,
        )
        append_jsonl(wd / "v5_sidecar" / "director_log.jsonl", {
            "actor": str(body.get("actor") or "human"),
            "action": "v58_start_forge",
            "mode": mode,
            "pid": proc.pid,
        })
        return jsonify({"ok": True, "pid": proc.pid, "message": "已启动 V5.8 双脑开书炼炉（约 30 秒自动铸造 4 枚小脑控制向量 + 粉红盾词表）"})

    @app.route("/api/director/command", methods=["POST"])
    def api_director_command() -> Any:
        body = request.get_json(silent=True) or {}
        raw_cmd = str(body.get("command") or "").strip()
        actor = str(body.get("actor") or "human").strip() or "human"
        res = execute_director_command(get_wd(), raw_cmd, actor=actor)
        return jsonify(res)

    @app.route("/api/events", methods=["GET"])
    def api_events() -> Any:
        wd = get_wd()
        return jsonify({
            "runner_events": read_jsonl_tail(wd / "v5_sidecar" / "auto_runner_events.jsonl", limit=60),
            "director_log": read_jsonl_tail(wd / "v5_sidecar" / "director_log.jsonl", limit=40),
        })

    @app.route("/api/export/download", methods=["GET"])
    def api_export_download() -> Any:
        res = export_book_txt(get_wd())
        return send_file(res["path"], as_attachment=True, download_name=res["filename"], mimetype="text/plain; charset=utf-8")

    @app.route("/api/stream", methods=["GET"])
    def api_stream() -> Any:
        """Real-time SSE stream pushing delta-checked facility snapshots every 1.5s."""
        def _gen():
            last_sig = ""
            while True:
                try:
                    snap = _build_book_snapshot(get_wd())
                    sig = json.dumps({
                        "wd": snap["work_dir"],
                        "ch": snap["stats"]["chapter_count"],
                        "pw": snap["stats"]["total_pure_words"],
                        "gpu": snap["gpu"],
                        "stop": snap["stop_pending"],
                        "q": len(snap["director_queue"]),
                        "ev": len(snap["recent_events"]),
                        "dl": len(snap["director_log"]),
                    }, ensure_ascii=False, sort_keys=True)
                    if sig != last_sig:
                        last_sig = sig
                        yield f"event: state\ndata: {json.dumps(snap, ensure_ascii=False)}\n\n"
                    else:
                        yield f": heartbeat {now_iso()}\n\n"
                except Exception as exc:
                    yield f"event: error\ndata: {json.dumps({'error': str(exc)}, ensure_ascii=False)}\n\n"
                time.sleep(1.5)

        return Response(_gen(), mimetype="text/event-stream", headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        })

    return app


def main() -> None:
    parser = argparse.ArgumentParser(description="Zhijie Lobotomy V5 Terminal Server")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=5055)
    parser.add_argument("--work-dir", default="")
    args = parser.parse_args()
    wd = Path(args.work_dir) if args.work_dir else None
    app = create_app(wd)
    print(f"ZHIJIE // LOBOTOMY V5 TERMINAL listening on http://{args.host}:{args.port}", flush=True)
    app.run(host=args.host, port=args.port, threaded=True, use_reloader=False)


if __name__ == "__main__":
    main()
