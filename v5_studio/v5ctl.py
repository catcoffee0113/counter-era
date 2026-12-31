"""v5ctl — Agent-First CLI Control Client for COUNTER-ERA V5.7 Desktop Studio.

Built so AI assistants (Antigravity, Codex, Claude Code, scripts) can inspect,
steer, hot-inject, audit, surgically patch, and export any V5 novel with single
deterministic JSON commands against the live local server (http://127.0.0.1:5055).
"""
from __future__ import annotations

import argparse
import json
import sys
from typing import Any
import urllib.error
import urllib.request

DEFAULT_BASE = "http://127.0.0.1:5055"


def _req(base: str, path: str, *, method: str = "GET", payload: dict[str, Any] | None = None) -> Any:
    url = base.rstrip("/") + path
    data = json.dumps(payload, ensure_ascii=False).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(
        url,
        data=data,
        method=method,
        headers={"Content-Type": "application/json; charset=utf-8"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            return json.loads(body)
        except Exception:
            return {"ok": False, "http_status": exc.code, "error": body}
    except Exception as exc:
        return {"ok": False, "error": f"connection_failed:{exc}", "hint": "Ensure v5_studio/server.py is running on " + base}


def main() -> None:
    parser = argparse.ArgumentParser(description="Agent-First CLI for COUNTER-ERA V5.7 Desktop Studio")
    parser.add_argument("--base", default=DEFAULT_BASE, help="Studio server URL (default http://127.0.0.1:5055)")
    parser.add_argument("--actor", default="ai_agent", help="Actor identity tag recorded in director_log")
    sub = parser.add_subparsers(dest="action", required=True)

    sub.add_parser("schema", help="Print self-describing API schema")
    sub.add_parser("status", help="Compact GPU, runner, stats, and director queue snapshot")
    sub.add_parser("books", help="List isolated V5 books")

    p_cmd = sub.add_parser("cmd", help="Send any director command (slash or natural Chinese)")
    p_cmd.add_argument("command", help="Command text")

    p_spark = sub.add_parser("spark", help="Drop a custom or live-web external catalyst spark for next chapter")
    p_spark.add_argument("idea", nargs="?", default="web", help="Spark text, or 'web' to draw live from Wikipedia")

    p_roll = sub.add_parser("roll", help="Start unattended multi-chapter auto-roll")
    p_roll.add_argument("count", type=int, nargs="?", default=20)

    sub.add_parser("stop", help="Request graceful stop after current chapter finishes")
    sub.add_parser("export", help="Export full book UTF-8 .txt")

    p_read = sub.add_parser("read", help="Read chapter draft_final (+ summary & patch count)")
    p_read.add_argument("chapter", type=int)
    p_read.add_argument("--full-json", action="store_true", help="Dump full JSON including plan & diffs")

    p_aud = sub.add_parser("audit", help="Run 0ms deterministic guardrail + honorific audit")
    p_aud.add_argument("chapter", type=int)

    p_patch = sub.add_parser("patch", help="Surgical exact-substring replacement in chapter draft_final")
    p_patch.add_argument("chapter", type=int)
    p_patch.add_argument("--old", required=True, help="Exact substring to replace")
    p_patch.add_argument("--new", required=True, help="Replacement text")

    args = parser.parse_args()
    out: Any
    if args.action == "schema":
        out = _req(args.base, "/api/agent/schema")
    elif args.action == "status":
        st = _req(args.base, "/api/state")
        if st.get("ok") is False:
            out = st
        else:
            out = {
                "book_title": st.get("book_title"),
                "work_dir": st.get("work_dir"),
                "gpu": st.get("gpu"),
                "stop_pending": st.get("stop_pending"),
                "stats": st.get("stats"),
                "director_queue": st.get("director_queue"),
                "latest_chapters": (st.get("chapters") or [])[-5:],
            }
    elif args.action == "books":
        out = _req(args.base, "/api/books")
    elif args.action == "cmd":
        out = _req(args.base, "/api/director/command", method="POST", payload={"command": args.command, "actor": args.actor})
    elif args.action == "spark":
        out = _req(args.base, "/api/director/command", method="POST", payload={"command": f"/spark {args.idea}", "actor": args.actor})
    elif args.action == "roll":
        out = _req(args.base, "/api/director/command", method="POST", payload={"command": f"/roll {args.count}", "actor": args.actor})
    elif args.action == "stop":
        out = _req(args.base, "/api/director/command", method="POST", payload={"command": "/stop", "actor": args.actor})
    elif args.action == "export":
        out = _req(args.base, "/api/director/command", method="POST", payload={"command": "/export", "actor": args.actor})
    elif args.action == "read":
        res = _req(args.base, f"/api/chapters/{args.chapter}")
        if args.full_json or not res.get("ok"):
            out = res
        else:
            print(f"=== Ch {args.chapter} 《{(res.get('summary') or {}).get('title', '')}》 ===")
            print(res.get("draft_final") or "")
            return
    elif args.action == "audit":
        out = _req(args.base, f"/api/chapters/{args.chapter}/audit")
    elif args.action == "patch":
        out = _req(
            args.base,
            f"/api/chapters/{args.chapter}/patch",
            method="POST",
            payload={"old_text": args.old, "new_text": args.new, "actor": args.actor},
        )
    else:
        out = {"ok": False, "error": "unknown_action"}

    print(json.dumps(out, ensure_ascii=False, indent=2))
    if isinstance(out, dict) and out.get("ok") is False:
        sys.exit(1)


if __name__ == "__main__":
    main()
