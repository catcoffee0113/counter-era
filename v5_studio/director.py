"""Unified Human + AI Director Command Bus & Live Telemetry Helpers for Zhijie V5 Terminal.

Both the human bottom command bar and AI assistants (via HTTP API or `v5ctl.py`)
route through `execute_director_command()` so every action is logged, auditable,
and broadcast over SSE in real time.
"""
from __future__ import annotations

from datetime import datetime
import difflib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from multimind.v5.concept_glossary import scan_design_doc_jargon
from multimind.v5.catalyst_engine import CATALYST_STRENGTHS, CatalystEngine, fetch_live_web_catalyst
from multimind.v5.dramatic_plan import extract_gender_map, extract_id_map, extract_prop_map
from multimind.v5.humanfeel_patch import scan_deterministic_glitches


def now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def read_json_safe(path: Path) -> dict[str, Any]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def atomic_write_json(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def append_jsonl(path: Path, row: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    rec = {"ts": now_iso(), **row}
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(rec, ensure_ascii=False) + "\n")


def read_jsonl_tail(path: Path, *, limit: int = 80) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        lines = path.read_text(encoding="utf-8", errors="replace").splitlines()
    except Exception:
        return []
    out: list[dict[str, Any]] = []
    for ln in lines[-max(1, limit) :]:
        ln = ln.strip()
        if not ln:
            continue
        try:
            obj = json.loads(ln)
            if isinstance(obj, dict):
                out.append(obj)
        except Exception:
            continue
    return out


def is_pid_alive(pid: int) -> bool:
    if not pid or pid <= 0:
        return False
    if os.name == "nt":
        try:
            import ctypes
            PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
            STILL_ACTIVE = 259
            h = ctypes.windll.kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, int(pid))
            if not h:
                return False
            try:
                code = ctypes.c_ulong(0)
                if ctypes.windll.kernel32.GetExitCodeProcess(h, ctypes.byref(code)):
                    return code.value == STILL_ACTIVE
                return False
            finally:
                ctypes.windll.kernel32.CloseHandle(h)
        except Exception:
            return False
    try:
        os.kill(pid, 0)
        return True
    except OSError:
        return False


def detect_live_gpu_substage(work_dir: Path, runner_status: dict[str, Any]) -> dict[str, Any]:
    """Infer exact active sub-mind (COUNCIL / AUTHOR / WRITER / PATCHER) from freshest llama-server log."""
    pid = int(runner_status.get("pid") or 0)
    alive = is_pid_alive(pid) and str(runner_status.get("state") or "") == "running"
    if not alive:
        return {
            "alive": False,
            "pid": pid,
            "state": "idle" if str(runner_status.get("state") or "") == "running" else str(runner_status.get("state") or "idle"),
            "substage": "IDLE",
            "substage_label": "待命（GPU 空闲）",
            "active_log": "",
            "current_chapter": int(runner_status.get("current_chapter") or 0),
        }

    logs_dir = work_dir / "logs"
    substage = "INIT"
    substage_label = "初始化中"
    active_log = ""
    if logs_dir.is_dir():
        candidates = sorted(logs_dir.glob("*.log"), key=lambda p: p.stat().st_mtime, reverse=True)
        if candidates:
            newest = candidates[0]
            active_log = newest.name
            n = newest.name.lower()
            if "genesis" in n or "council" in n:
                substage = "COUNCIL"
                substage_label = "三脑集体越狱创世会议（分幕细纲生成）"
            elif "author" in n:
                substage = "AUTHOR"
                substage_label = "作者脑 AuthorMind（构建戏剧节拍与事实钉子）"
            elif "writer" in n:
                substage = "WRITER"
                substage_label = "粉红大象污染主笔 CoT Relay（短程接力手敲正文）"
            elif "audit" in n or "patch" in n:
                substage = "PATCHER"
                substage_label = "0ms 敬称护栏 + 9B 手术刀微创审计"
            elif "roadmap" in n:
                substage = "ROADMAP"
                substage_label = "10 卷百万字弹性路线图推演"

    return {
        "alive": True,
        "pid": pid,
        "state": "running",
        "substage": substage,
        "substage_label": substage_label,
        "active_log": active_log,
        "current_chapter": int(runner_status.get("current_chapter") or 0),
    }


def list_director_queue(work_dir: Path) -> list[dict[str, Any]]:
    q_path = work_dir / "v5_sidecar" / "director_queue.json"
    data = read_json_safe(q_path)
    items = data.get("items")
    return list(items) if isinstance(items, list) else []


def enqueue_director_seed(
    work_dir: Path,
    instruction: str,
    *,
    target_chapter: int | None = None,
    actor: str = "human",
) -> dict[str, Any]:
    """Queue a next-chapter (or specific chapter) steering directive consumed automatically by v5_auto_runner."""
    q_path = work_dir / "v5_sidecar" / "director_queue.json"
    items = list_director_queue(work_dir)
    entry = {
        "id": f"dir-{int(datetime.now().timestamp() * 1000)}",
        "target_chapter": int(target_chapter) if target_chapter else None,
        "instruction": str(instruction).strip(),
        "actor": actor,
        "created_at": now_iso(),
    }
    items.append(entry)
    atomic_write_json(q_path, {"items": items, "updated_at": now_iso()})
    append_jsonl(work_dir / "v5_sidecar" / "director_log.jsonl", {
        "actor": actor,
        "action": "enqueue_seed",
        "entry": entry,
    })
    return entry


def pop_director_seed_for_chapter(work_dir: Path, chapter: int) -> str:
    """Atomically pop matching directive for `chapter` (exact match first, else FIFO wildcard)."""
    q_path = work_dir / "v5_sidecar" / "director_queue.json"
    items = list_director_queue(work_dir)
    if not items:
        return ""
    matched_idx: int | None = None
    for i, it in enumerate(items):
        tc = it.get("target_chapter")
        if tc is not None and int(tc) == int(chapter):
            matched_idx = i
            break
    if matched_idx is None:
        for i, it in enumerate(items):
            if it.get("target_chapter") is None:
                matched_idx = i
                break
    if matched_idx is None:
        return ""
    chosen = items.pop(matched_idx)
    atomic_write_json(q_path, {"items": items, "updated_at": now_iso()})
    append_jsonl(work_dir / "v5_sidecar" / "director_log.jsonl", {
        "actor": "auto_runner",
        "action": "consumed_seed",
        "chapter": chapter,
        "entry": chosen,
    })
    return str(chosen.get("instruction") or "").strip()


def clear_director_queue(work_dir: Path, *, actor: str = "human") -> int:
    q_path = work_dir / "v5_sidecar" / "director_queue.json"
    old_len = len(list_director_queue(work_dir))
    atomic_write_json(q_path, {"items": [], "updated_at": now_iso()})
    append_jsonl(work_dir / "v5_sidecar" / "director_log.jsonl", {
        "actor": actor,
        "action": "clear_queue",
        "cleared": old_len,
    })
    return old_len


def build_paragraph_diffs(raw_text: str, final_text: str) -> list[dict[str, Any]]:
    """Build structured word/paragraph diff list between draft_raw and draft_final for the Diff Inspector."""
    raw_paras = [p.strip() for p in re.split(r"\n\s*\n+", (raw_text or "").strip()) if p.strip()]
    fin_paras = [p.strip() for p in re.split(r"\n\s*\n+", (final_text or "").strip()) if p.strip()]
    sm = difflib.SequenceMatcher(None, raw_paras, fin_paras)
    out: list[dict[str, Any]] = []
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            continue
        out.append({
            "op": tag,
            "raw_index": i1,
            "final_index": j1,
            "before": "\n\n".join(raw_paras[i1:i2]),
            "after": "\n\n".join(fin_paras[j1:j2]),
        })
    return out


def audit_chapter_deterministic(work_dir: Path, chapter: int) -> dict[str, Any]:
    """Run fast 0ms deterministic guardrail + honorific + metric audit on any written chapter."""
    ch_dir = work_dir / f"chapter-{int(chapter):03d}"
    draft_path = ch_dir / "draft_final.txt"
    if not draft_path.is_file():
        return {"ok": False, "error": f"chapter_{chapter}_not_found"}
    draft = draft_path.read_text(encoding="utf-8")
    cfg = read_json_safe(work_dir / "v5_book_config.json")
    cards = list(cfg.get("cast_cards") or ())
    gmap = extract_gender_map(cards)
    imap = extract_id_map(cards)
    pmap = extract_prop_map(cards)
    protected = [re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in cards if str(c).strip()]
    pov = str(cfg.get("pov_mode") or "first_person")
    protag = str(cfg.get("protagonist_name") or "许雾")

    issues = scan_deterministic_glitches(
        int(chapter),
        draft,
        protected_names=protected,
        character_genders=gmap,
        character_ids=imap,
        character_props=pmap,
        pov_mode=pov,
        protagonist_name=protag,
        max_issues=10,
    )
    honorific_hits = re.findall(r"(?:白|谢|沈|虞|缄|蚀|零|许雾|沈砚|沈归契|虞妄|缄默|蚀墨|零号)(?:先生|少爷|公子|大哥)", draft)
    jargon_hits = scan_design_doc_jargon(draft, protected_names=protected)
    summary = read_json_safe(ch_dir / "summary.json")
    patch_rep = read_json_safe(ch_dir / "patch_report.json")
    return {
        "ok": True,
        "chapter": int(chapter),
        "title": summary.get("title") or f"第{chapter}章",
        "pure_words": len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", draft)),
        "paragraphs": len([p for p in re.split(r"\n\s*\n+", draft.strip()) if p.strip()]),
        "honorific_slips": honorific_hits,
        "design_doc_jargon": jargon_hits,
        "deterministic_issues": issues,
        "patches_applied": int(patch_rep.get("applied_count") or 0),
        "patches_rejected": int(patch_rep.get("rejected_count") or 0),
        "verdict": "CLEAN" if (not issues and not honorific_hits and not jargon_hits) else "NEEDS_ATTENTION",
    }


def export_book_txt(work_dir: Path) -> dict[str, Any]:
    """Export all finished chapters + volume titles into a clean publication-ready UTF-8 .txt."""
    cfg = read_json_safe(work_dir / "v5_book_config.json")
    rm = read_json_safe(work_dir / "v5_sidecar" / "book_roadmap.json")
    title = str(cfg.get("book_title") or work_dir.name)
    vol_starts: dict[int, str] = {}
    for v in rm.get("volumes") or ():
        sc = int(v.get("start_chapter") or 0)
        if sc:
            vol_starts[sc] = f"第 {v.get('volume_index')} 卷  {v.get('title', '')}"

    ch_dirs: list[tuple[int, Path]] = []
    for d in work_dir.glob("chapter-*"):
        m = re.match(r"^chapter-(\d+)$", d.name)
        if m and (d / "draft_final.txt").is_file():
            ch_dirs.append((int(m.group(1)), d))
    ch_dirs.sort(key=lambda x: x[0])

    parts: list[str] = [f"《{title}》\n", f"导出时间：{now_iso()} ｜ 共 {len(ch_dirs)} 章\n", "=" * 60 + "\n"]
    total_pure = 0
    for ch_num, cdir in ch_dirs:
        if ch_num in vol_starts:
            parts.append(f"\n\n{'#' * 20}  {vol_starts[ch_num]}  {'#' * 20}\n")
        sm = read_json_safe(cdir / "summary.json")
        ctitle = str(sm.get("title") or "").strip()
        heading = f"第{ch_num}章  {ctitle}" if ctitle else f"第{ch_num}章"
        body = (cdir / "draft_final.txt").read_text(encoding="utf-8").strip()
        total_pure += len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", body))
        parts.append(f"\n\n{heading}\n\n{body}\n")

    exports_dir = work_dir / "exports"
    exports_dir.mkdir(parents=True, exist_ok=True)
    safe_name = re.sub(r'[\\/:*?"<>|]+', "_", title).strip() or "v5_book"
    out_file = exports_dir / f"{safe_name}_ch001-{ch_dirs[-1][0]:03d}.txt" if ch_dirs else exports_dir / f"{safe_name}.txt"
    out_file.write_text("".join(parts), encoding="utf-8")
    return {
        "ok": True,
        "path": str(out_file),
        "filename": out_file.name,
        "chapters": len(ch_dirs),
        "total_pure_words": total_pure,
    }


def start_unattended_runner_process(work_dir: Path, *, count: int = 20, actor: str = "human") -> dict[str, Any]:
    """Spawn detached v5_auto_runner.py if not already running on this work_dir."""
    status_path = work_dir / "v5_sidecar" / "auto_runner_status.json"
    st = read_json_safe(status_path)
    old_pid = int(st.get("pid") or 0)
    if old_pid and is_pid_alive(old_pid) and str(st.get("state") or "") == "running":
        return {"ok": False, "already_running": True, "pid": old_pid, "message": f"连跑进程已在运行（PID {old_pid}，当前第 {st.get('current_chapter')} 章）"}

    stop_flag = work_dir / "v5_sidecar" / "auto_runner.stop"
    if stop_flag.exists():
        stop_flag.unlink(missing_ok=True)

    log_dir = work_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    out_f = (log_dir / "unattended_runner_stdout.log").open("a", encoding="utf-8")
    err_f = (log_dir / "unattended_runner_stderr.log").open("a", encoding="utf-8")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen(
        [sys.executable, "-B", "-X", "utf8", str(ROOT / "v5_auto_runner.py"),
         "--work-dir", str(work_dir), "--count", str(max(1, int(count)))],
        cwd=str(ROOT),
        stdout=out_f,
        stderr=err_f,
        creationflags=flags,
    )
    append_jsonl(work_dir / "v5_sidecar" / "director_log.jsonl", {
        "actor": actor,
        "action": "start_runner",
        "pid": proc.pid,
        "count": int(count),
    })
    return {"ok": True, "pid": proc.pid, "count": int(count), "message": f"已启动后台全自动连跑（PID {proc.pid}，计划连写 {count} 章，跨卷自动召开创世会议）"}


def request_stop_runner(work_dir: Path, *, actor: str = "human") -> dict[str, Any]:
    """Write graceful stop flag so v5_auto_runner exits cleanly right after current chapter finishes."""
    stop_flag = work_dir / "v5_sidecar" / "auto_runner.stop"
    stop_flag.parent.mkdir(parents=True, exist_ok=True)
    stop_flag.write_text(f"stop_requested_by={actor} at {now_iso()}\n", encoding="utf-8")
    append_jsonl(work_dir / "v5_sidecar" / "director_log.jsonl", {
        "actor": actor,
        "action": "request_stop",
    })
    return {"ok": True, "message": "已下发安全停止信号：后台将在当前章完整落盘后优雅停机（绝不留半截残章）"}


def start_council_subprocess(work_dir: Path, *, volume_index: int, actor: str = "human") -> dict[str, Any]:
    """Spawn background Breakout Genesis Council for `volume_index` if GPU is idle."""
    st = read_json_safe(work_dir / "v5_sidecar" / "auto_runner_status.json")
    old_pid = int(st.get("pid") or 0)
    if old_pid and is_pid_alive(old_pid) and str(st.get("state") or "") == "running":
        return {"ok": False, "message": f"GPU 正被连跑进程（PID {old_pid}）占用，请先执行「安全停止」再手动召开第 {volume_index} 卷创世会议（或让连跑跨卷时自动开会）"}
    code = (
        "import json, sys; from pathlib import Path; "
        f"sys.path.insert(0, {str(ROOT)!r}); "
        "from multimind.v5 import TrueV5Pipeline; "
        f"wd = Path({str(work_dir)!r}); "
        "cfg = json.loads((wd / 'v5_book_config.json').read_text(encoding='utf-8-sig')); "
        "pipe = TrueV5Pipeline(wd, writer_profile=cfg.get('writer_profile','writing_dpo')); "
        f"pipe.run_volume_genesis_council(volume_index={int(volume_index)}, book_title=cfg['book_title'], "
        "premise=cfg['premise'], cast_cards=cfg.get('cast_cards',[]), world_axioms=cfg.get('world_axioms',[]))"
    )
    log_dir = work_dir / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    out_f = (log_dir / f"manual_council_vol{int(volume_index):02d}.log").open("w", encoding="utf-8")
    flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
    proc = subprocess.Popen(
        [sys.executable, "-B", "-X", "utf8", "-c", code],
        cwd=str(ROOT),
        stdout=out_f,
        stderr=subprocess.STDOUT,
        creationflags=flags,
    )
    append_jsonl(work_dir / "v5_sidecar" / "director_log.jsonl", {
        "actor": actor,
        "action": "start_council",
        "volume_index": int(volume_index),
        "pid": proc.pid,
    })
    return {"ok": True, "pid": proc.pid, "volume_index": int(volume_index), "message": f"已启动第 {volume_index} 卷三脑集体越狱创世会议（PID {proc.pid}）"}


def execute_director_command(work_dir: Path, raw_command: str, *, actor: str = "human") -> dict[str, Any]:
    """Parse and execute either slash commands OR natural-language Chinese director orders."""
    cmd = str(raw_command or "").strip()
    if not cmd:
        return {"ok": False, "intent": "empty", "message": "指令不能为空"}

    append_jsonl(work_dir / "v5_sidecar" / "director_log.jsonl", {
        "actor": actor,
        "action": "command_received",
        "command": cmd,
    })

    # 1) Help
    if cmd.lower() in ("/help", "help", "帮助", "指令"):
        return {
            "ok": True,
            "intent": "help",
            "message": (
                "【脑叶 V5 导演指令总线（人机共用）】\n"
                "• 连跑20章 / /roll 20 —— 启动全自动跨卷连跑\n"
                "• 安全停止 / /stop —— 本章写完后优雅停机\n"
                "• 下一章让沈砚吃醋… / /seed 第45章：… —— 热注入剧情种子（连跑无需重启自动吃进）\n"
                "• /spark 延迟听觉反馈… —— 投喂外部脑洞催化剂（自动剥壳折射进下一章）\n"
                "• /catalyst subtle|medium|bold|off —— 切换外部催化力度（默认 subtle 轻度不破框架）\n"
                "• 清空导演注入 / /clear-seed —— 清空待执行导演指令队列\n"
                "• 审计第41章 / /audit 41 —— 0ms 全护栏健康扫描\n"
                "• 召开第3卷创世会议 / /council 3 —— 单独启动三脑越狱创世会议\n"
                "• 导出全书 / /export —— 导出全书纯净 UTF-8 TXT\n"
                "• 状态 / /status —— 查看 GPU 实时状态与进度"
            ),
        }

    # 2) Stop
    if re.search(r"^/stop\b|^(?:安全)?停止|暂停连跑|停机", cmd, flags=re.I):
        res = request_stop_runner(work_dir, actor=actor)
        return {"intent": "stop", **res}

    # 3) Roll N chapters
    m_roll = re.search(r"(?:^/roll\s*|连跑|自动跑|续写|再写)\s*(\d{1,3})", cmd, flags=re.I)
    if m_roll or cmd.lower() in ("/roll", "开始连跑", "全自动连跑", "自动跑"):
        cnt = int(m_roll.group(1)) if m_roll else 20
        res = start_unattended_runner_process(work_dir, count=cnt, actor=actor)
        return {"intent": "roll", **res}

    # 4) Clear queue
    if re.search(r"^/clear[-_]?seed\b|清空.*(?:指令|种子|注入|队列)", cmd, flags=re.I):
        n = clear_director_queue(work_dir, actor=actor)
        return {"ok": True, "intent": "clear_seed", "cleared": n, "message": f"已清空 {n} 条待注入导演指令"}

    # 4.5) External Catalyst Spark drop-in & dosage control (/spark ..., /catalyst subtle|medium|bold|off)
    m_spark = re.match(r"^/spark(?:\s+(.*))?$", cmd, flags=re.I)
    if m_spark:
        idea = str(m_spark.group(1) or "").strip()
        eng = CatalystEngine(work_dir / "v5_sidecar", allow_web=True)
        if not idea or idea.lower() in ("web", "random", "抽一条", "随机"):
            card = fetch_live_web_catalyst(used_titles=set(eng.load_history().get("used_titles") or ()))
            if card is None:
                cards = eng.draw_catalysts(strength="subtle", allow_web=False, record_usage=False)
                card = cards[0] if cards else None
            if card is None:
                return {"ok": False, "intent": "spark", "message": "未抽到可用催化剂"}
            entry = eng.enqueue_user_spark(f"{card.title}：{card.mechanism_skeleton}", actor=actor)
            return {
                "ok": True,
                "intent": "spark",
                "source": card.source,
                "entry": entry,
                "message": f"已从「{card.source}」抽入外部催化剂并排队：【{card.title}】{card.mechanism_skeleton}",
            }
        entry = eng.enqueue_user_spark(idea, actor=actor)
        return {
            "ok": True,
            "intent": "spark",
            "source": "user_spark",
            "entry": entry,
            "message": f"已投喂自定义外部催化剂（下一章自动剥壳折射融合）：{idea}",
        }

    m_cat = re.match(r"^/catalyst\s+(off|subtle|medium|bold)\b", cmd, flags=re.I)
    if m_cat:
        lvl = m_cat.group(1).lower()
        cfg_p = work_dir / "v5_book_config.json"
        if cfg_p.is_file():
            cfg = read_json_safe(cfg_p)
            cfg["catalyst_strength"] = lvl
            atomic_write_json(cfg_p, cfg)
        labels = {"off": "关闭", "subtle": "轻度(10-15%调味)", "medium": "中度(25-30%小机关)", "bold": "重度(跨界强催化)"}
        return {"ok": True, "intent": "catalyst", "strength": lvl, "message": f"已将本书外部催化力度切换为：{lvl}（{labels.get(lvl, lvl)}）"}

    # 5) Export book TXT
    if re.search(r"^/export\b|导出全书|导出\s*txt", cmd, flags=re.I):
        res = export_book_txt(work_dir)
        return {"intent": "export", "message": f"已导出全书：{res['filename']}（共 {res['chapters']} 章，{res['total_pure_words']:,} 纯字）", **res}

    # 6) Audit chapter
    m_aud = re.search(r"(?:^/audit\s*|审计(?:第)?|检查(?:第)?)\s*(\d{1,4})", cmd, flags=re.I)
    if m_aud:
        ch = int(m_aud.group(1))
        res = audit_chapter_deterministic(work_dir, ch)
        if not res.get("ok"):
            return {"intent": "audit", "message": f"未找到第 {ch} 章终稿", **res}
        verdict = res["verdict"]
        n_iss = len(res["deterministic_issues"]) + len(res["honorific_slips"])
        msg = (
            f"第 {ch} 章《{res['title']}》审计结论：{verdict} ｜ {res['pure_words']} 纯字 ｜ "
            f"微创 {res['patches_applied']}/{res['patches_rejected']} ｜ 检出残余问题 {n_iss} 处"
        )
        return {"intent": "audit", "message": msg, **res}

    # 7) Convene volume council
    m_cn = re.search(r"(?:^/council\s*|(?:召开|重开|开启)第)\s*(\d{1,2})\s*卷?", cmd, flags=re.I)
    if m_cn:
        vi = int(m_cn.group(1))
        res = start_council_subprocess(work_dir, volume_index=vi, actor=actor)
        return {"intent": "council", **res}

    # 8) Status query
    if cmd.lower() in ("/status", "status", "状态", "进度"):
        st = read_json_safe(work_dir / "v5_sidecar" / "auto_runner_status.json")
        gpu = detect_live_gpu_substage(work_dir, st)
        q = list_director_queue(work_dir)
        msg = (
            f"GPU 状态：{gpu['substage']}（{gpu['substage_label']}）｜ "
            f"当前第 {gpu['current_chapter']} 章 ｜ 本轮已完成 {st.get('completed_count', 0)} 章 ｜ "
            f"待注入导演指令 {len(q)} 条"
        )
        return {"ok": True, "intent": "status", "gpu": gpu, "runner": st, "queue": q, "message": msg}

    # 9) Default / `/seed`: Hot-inject as a next-chapter (or targeted chapter) director steering directive!
    seed_body = re.sub(r"^/seed\s*", "", cmd, flags=re.I).strip()
    target_ch: int | None = None
    m_tch = re.match(r"^(?:第\s*(\d{1,4})\s*章[：:，,\s]*)(.+)$", seed_body)
    if m_tch:
        target_ch = int(m_tch.group(1))
        seed_body = m_tch.group(2).strip()
    entry = enqueue_director_seed(work_dir, seed_body, target_chapter=target_ch, actor=actor)
    tgt_label = f"第 {target_ch} 章" if target_ch else "下一章"
    return {
        "ok": True,
        "intent": "enqueue_seed",
        "entry": entry,
        "message": f"已热注入【{tgt_label}】导演指令：「{seed_body}」（连跑引擎开写该章时自动合并生效，无需中断 GPU！）",
    }
