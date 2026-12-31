"""COUNTER-ERA Double-Blind Human Evaluation Kit (Generator + Statistical Scorer).

Designed for rigorous 2-3+ independent external readers (ACL / EMNLP standard):
  1. ``python blind_eval.py build``:
     - Extracts balanced ~420-560 char excerpts from Experiment 2's 100% original CC0
       3-genre chapters (E5 vs. E0 and E5 vs. E1 -> 18 randomized anonymized pairs).
     - Generates a ZERO-INSTALL, single-file standalone HTML questionnaire
       (``blind_eval_app.html``) containing ONLY opaque pair IDs + Passage A/B
       (zero model labels or leaks in DOM or JS!). Send this single HTML file to
       2-3 independent readers (PC or mobile browser); each completes it in ~5-8 min
       and exports a tiny JSON response file.
     - Writes the secret answer key (``blind_eval_key.json``) separately for the
       experimenter (excluded from public sharing until scoring).

  2. ``python blind_eval.py score --key blind_eval_key.json r1.json r2.json [r3.json ...]``:
     - Computes per-dimension and overall Win / Tie / Loss rates for E5 vs. E0 and
       E5 vs. E1 across 4 criteria: Naturalness (Anti-AI Slop), Dialogue Subtext &
       Vitality, Mobile Reading Pacing, and Overall Preference.
     - Computes exact two-sided binomial sign-test p-values (excluding ties).
     - Computes Inter-Annotator Agreement: pairwise Cohen's kappa, Fleiss' kappa
       (3+ raters), and raw % exact agreement.
     - Emits a publication-ready JSON report + ACL/EMNLP LaTeX table snippet.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import random
import re
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
RES_DIR = HERE / "results"
OUT_DIR = HERE / "blind_eval"
DEFAULT_CLOUD_API = "https://counter-era-eval-worker.2807460786.workers.dev"

DIMENSIONS: tuple[tuple[str, str, str], ...] = (
    ("naturalness", "去 AI 味自然度", "Naturalness (Anti-AI Slop)"),
    ("dialogue", "对话活人感与张力", "Dialogue Vitality & Subtext"),
    ("pacing", "手机阅读节奏感", "Mobile Pacing & Readability"),
    ("overall", "综合更想追读", "Overall Preference"),
)

GENRE_CN = {
    "anomaly_horror": "规则怪谈 · 档案室",
    "hard_scifi": "硬核科幻 · 轨道拆船",
    "xianxia_intrigue": "古典仙侠 · 宗门查账",
}


def _clean_excerpt(text: str, *, min_chars: int = 380, max_chars: int = 560) -> str:
    """Slice a clean paragraph-aligned excerpt (~420-560 chars) with zero meta-scaffolding bias."""
    paras = [p.strip() for p in re.split(r"\n+", str(text or "").strip()) if p.strip()]
    # Strip any stray meta-scaffold opener lines identically across ALL conditions so human eval measures prose, not raw prefix artifacts
    meta_pat = re.compile(r"^(?:先接住|【第\d+拍】|本拍[：:])")
    paras = [p for p in paras if not meta_pat.search(p)]
    chosen: list[str] = []
    total = 0
    for p in paras:
        if total >= min_chars and total + len(p) > max_chars:
            break
        chosen.append(p)
        total += len(p)
        if total >= max_chars:
            break
    out = "\n\n".join(chosen)
    if len(out) > max_chars + 90:
        # Trim cleanly at last Chinese sentence boundary
        cut = out[: max_chars + 60]
        m = list(re.finditer(r"[。！？…”]", cut))
        if m and m[-1].end() > min_chars:
            out = cut[: m[-1].end()]
    return out.strip()


def build_blind_eval_kit(
    *,
    exp2_path: Path | None = None,
    out_dir: Path | None = None,
    seed: int = 2026057,
    cloud_api: str = DEFAULT_CLOUD_API,
) -> tuple[Path, Path]:
    src = exp2_path or (RES_DIR / "exp2_ablation_final.json")
    target_dir = out_dir or OUT_DIR
    target_dir.mkdir(parents=True, exist_ok=True)

    data = json.loads(src.read_text(encoding="utf-8"))
    items = list(data["items"].values())
    by_key = {(r["condition"], r["genre"], int(r["chapter"])): r for r in items}

    rng = random.Random(seed)
    comparisons = [
        ("E5_counter_era_full", "E0_vanilla", "E5_vs_E0"),
        ("E5_counter_era_full", "E1_neg_prompt", "E5_vs_E1"),
    ]

    raw_pairs: list[dict[str, Any]] = []
    for genre in ("anomaly_horror", "hard_scifi", "xianxia_intrigue"):
        for ch in (1, 2, 3):
            for c_sys, c_base, comp_tag in comparisons:
                r_sys = by_key[(c_sys, genre, ch)]
                r_base = by_key[(c_base, genre, ch)]
                ex_sys = _clean_excerpt(r_sys["text_final"])
                ex_base = _clean_excerpt(r_base["text_final"])
                sys_is_a = bool(rng.randint(0, 1))
                raw_pairs.append({
                    "genre": genre,
                    "genre_cn": GENRE_CN[genre],
                    "chapter": ch,
                    "comparison": comp_tag,
                    "model_a": c_sys if sys_is_a else c_base,
                    "model_b": c_base if sys_is_a else c_sys,
                    "system_side": "A" if sys_is_a else "B",
                    "passage_a": ex_sys if sys_is_a else ex_base,
                    "passage_b": ex_base if sys_is_a else ex_sys,
                })

    # Shuffle global presentation order so readers cannot detect genre/comparison periodicity
    rng.shuffle(raw_pairs)

    public_pairs: list[dict[str, Any]] = []
    secret_key: dict[str, dict[str, Any]] = {}
    for idx, p in enumerate(raw_pairs, 1):
        pid = f"P{idx:02d}"
        public_pairs.append({
            "pair_id": pid,
            "genre_label": p["genre_cn"],
            "passage_a": p["passage_a"],
            "passage_b": p["passage_b"],
        })
        secret_key[pid] = {
            "pair_id": pid,
            "genre": p["genre"],
            "chapter": p["chapter"],
            "comparison": p["comparison"],
            "model_a": p["model_a"],
            "model_b": p["model_b"],
            "system_side": p["system_side"],
        }

    key_path = target_dir / "blind_eval_key.json"
    key_path.write_text(
        json.dumps({"seed": seed, "n_pairs": len(secret_key), "pairs": secret_key}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    html_path = target_dir / "blind_eval_app.html"
    html_path.write_text(_render_standalone_html(public_pairs, cloud_api=cloud_api), encoding="utf-8")
    return html_path, key_path


def _render_standalone_html(public_pairs: list[dict[str, Any]], *, cloud_api: str = DEFAULT_CLOUD_API) -> str:
    pairs_json = json.dumps(public_pairs, ensure_ascii=False)
    dims_json = json.dumps(
        [{"id": d[0], "cn": d[1], "en": d[2]} for d in DIMENSIONS],
        ensure_ascii=False,
    )
    submit_url = json.dumps(f"{cloud_api.rstrip('/')}/api/submit" if cloud_api else "")
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>小说文本双盲对比评测表（18 组 · 约 6 分钟）</title>
<style>
  :root {{
    --bg: #0f172a;
    --panel: #1e293b;
    --card: #0b1220;
    --border: #334155;
    --text: #e2e8f0;
    --muted: #94a3b8;
    --accent: #38bdf8;
    --green: #10b981;
    --amber: #f59e0b;
  }}
  * {{ box-sizing: border-box; }}
  body {{
    margin: 0; font-family: -apple-system, "PingFang SC", "Microsoft YaHei", sans-serif;
    background: var(--bg); color: var(--text); line-height: 1.72;
  }}
  .wrap {{ max-width: 1120px; margin: 0 auto; padding: 20px 16px 64px; }}
  header {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 18px 22px; margin-bottom: 18px;
  }}
  h1 {{ margin: 0 0 6px; font-size: 20px; color: #f8fafc; }}
  .sub {{ color: var(--muted); font-size: 13.5px; margin: 0; }}
  .topbar {{
    display: flex; flex-wrap: wrap; gap: 12px; align-items: center; justify-content: space-between;
    margin-top: 14px; padding-top: 12px; border-top: 1px solid var(--border);
  }}
  input[type="text"] {{
    background: var(--card); border: 1px solid var(--border); color: var(--text);
    padding: 8px 12px; border-radius: 8px; font-size: 14px; width: 220px;
  }}
  .progress-pill {{
    background: #0c4a6e; color: #bae6fd; padding: 6px 12px; border-radius: 999px;
    font-size: 13px; font-weight: 600;
  }}
  .grid {{
    display: grid; grid-template-columns: 1fr 1fr; gap: 16px; margin-bottom: 18px;
  }}
  @media (max-width: 820px) {{ .grid {{ grid-template-columns: 1fr; }} }}
  .passage {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 18px 20px; display: flex; flex-direction: column;
  }}
  .passage h2 {{
    margin: 0 0 12px; font-size: 15px; display: flex; justify-content: space-between;
    color: var(--accent); border-bottom: 1px dashed var(--border); padding-bottom: 8px;
  }}
  .passage-body {{
    white-space: pre-wrap; font-size: 15.2px; color: #f1f5f9;
  }}
  .vote-panel {{
    background: var(--panel); border: 1px solid var(--border); border-radius: 14px;
    padding: 18px 22px;
  }}
  .dim-row {{
    display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between;
    gap: 10px; padding: 10px 0; border-bottom: 1px solid rgba(148,163,184,0.16);
  }}
  .dim-row:last-of-type {{ border-bottom: none; }}
  .dim-title {{ font-weight: 600; font-size: 14.5px; }}
  .dim-sub {{ font-size: 12px; color: var(--muted); display: block; }}
  .btn-group {{ display: flex; gap: 8px; }}
  .vbtn {{
    border: 1px solid var(--border); background: var(--card); color: var(--text);
    padding: 8px 16px; border-radius: 8px; cursor: pointer; font-size: 13.5px; font-weight: 600;
    transition: all 0.14s ease;
  }}
  .vbtn:hover {{ border-color: var(--accent); }}
  .vbtn.active-a {{ background: #0284c7; border-color: #38bdf8; color: #fff; }}
  .vbtn.active-tie {{ background: #b45309; border-color: #f59e0b; color: #fff; }}
  .vbtn.active-b {{ background: #059669; border-color: #34d399; color: #fff; }}
  .nav-bar {{
    display: flex; justify-content: space-between; align-items: center; margin-top: 16px; gap: 10px; flex-wrap: wrap;
  }}
  .nbtn {{
    background: #334155; color: #f8fafc; border: none; padding: 10px 18px;
    border-radius: 9px; font-size: 14px; font-weight: 600; cursor: pointer;
  }}
  .nbtn.primary {{ background: var(--green); color: #052e16; }}
  .nbtn:disabled {{ opacity: 0.4; cursor: not-allowed; }}
  .note-box {{
    margin-top: 12px; width: 100%; background: var(--card); color: var(--text);
    border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; font-size: 13px;
  }}
</style>
</head>
<body>
<div class="wrap">
  <header>
    <h1>网文片段双盲读者评测（Double-Blind Reader Study）</h1>
    <p class="sub">
      每题展示同一剧情节点下两个匿名系统的开头片段（顺序已完全随机打乱）。请完全按你作为普通读者的真实观感，在 4 个维度上选择 <strong>文本 A 更好 / 平局 / 文本 B 更好</strong>。进度自动保存在本地浏览器，随时可续填。
    </p>
    <div class="topbar">
      <div>
        <label style="font-size:13px;color:var(--muted);margin-right:6px;">你的昵称或代号（如 R1 / 小王）：</label>
        <input id="raterId" type="text" placeholder="随便填个代号，如 R1" />
      </div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
        <span class="progress-pill" id="progPill">已完成 0 / 18 题</span>
        <button class="nbtn primary" id="submitBtn" onclick="submitToCloud()">一键提交到云端 ✓</button>
      </div>
    </div>
    <div id="successWrap" style="display:none;margin-top:14px;padding:16px;background:#064e3b;border:1px solid #10b981;border-radius:10px;color:#ecfdf5;">
      <div id="successTitle" style="font-size:15.5px;font-weight:700;margin-bottom:4px;">✅ 提交成功！结果已自动保存到云端</div>
      <div id="successSub" style="font-size:13px;color:#a7f3d0;">无需下载文件，也无需复制发送，直接关闭页面即可，非常感谢你的参与！</div>
    </div>
    <div id="resultBoxWrap" style="display:none;margin-top:14px;padding:16px;background:#064e3b;border:1px solid #10b981;border-radius:10px;">
      <div id="copyStatus" style="font-size:14.5px;color:#ecfdf5;font-weight:700;margin-bottom:8px;">✅ 答题完成！点下面按钮把这 1 小行回执短码发回微信即可计入统计：</div>
      <div style="display:flex;gap:8px;align-items:center;flex-wrap:wrap;">
        <input id="resultText" type="text" readonly style="flex:1;min-width:220px;background:#022c22;color:#6ee7b7;border:1px solid #34d399;border-radius:8px;padding:10px 12px;font-size:14px;font-family:monospace;font-weight:700;letter-spacing:0.4px;" />
        <button class="nbtn primary" style="padding:10px 18px;" onclick="selectResultText()">一键复制短码</button>
      </div>
      <div style="font-size:12px;color:#a7f3d0;margin-top:6px;">提示：你的作答已自动保存在本机浏览器，无需下载文件，复制这 1 行粘回聊天框就行～</div>
    </div>
  </header>

  <div style="display:flex;justify-content:space-between;align-items:center;margin-bottom:10px;">
    <div id="pairBadge" style="font-weight:700;font-size:15px;color:#f8fafc;"></div>
    <div id="pairDots" style="display:flex;gap:4px;flex-wrap:wrap;"></div>
  </div>

  <div class="grid">
    <section class="passage">
      <h2><span>文本 A</span><span id="lenA" style="color:var(--muted);font-weight:400;font-size:12px;"></span></h2>
      <div class="passage-body" id="textA"></div>
    </section>
    <section class="passage">
      <h2><span>文本 B</span><span id="lenB" style="color:var(--muted);font-weight:400;font-size:12px;"></span></h2>
      <div class="passage-body" id="textB"></div>
    </section>
  </div>

  <section class="vote-panel">
    <div id="dimsBox"></div>
    <input id="commentBox" class="note-box" type="text" placeholder="可选：顺手记一句为什么选这一边（可留空）" />
    <div class="nav-bar">
      <button class="nbtn" id="prevBtn" onclick="move(-1)">← 上一题</button>
      <span id="hintMsg" style="font-size:13px;color:var(--muted);"></span>
      <button class="nbtn primary" id="nextBtn" onclick="move(1)">下一题 →</button>
    </div>
  </section>
</div>

<script>
const PAIRS = {pairs_json};
const DIMS = {dims_json};
const CLOUD_SUBMIT_URL = {submit_url};
const STORAGE_KEY = "counter_era_blind_eval_v1";

let state = {{ rater_id: "", idx: 0, votes: {{}}, comments: {{}} }};
try {{
  const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
  if (saved && saved.votes) state = Object.assign(state, saved);
}} catch (e) {{}}

const raterInput = document.getElementById("raterId");
raterInput.value = state.rater_id || "";
raterInput.addEventListener("input", () => {{
  state.rater_id = raterInput.value.trim();
  saveState();
}});

const commentBox = document.getElementById("commentBox");
commentBox.addEventListener("input", () => {{
  const pid = PAIRS[state.idx].pair_id;
  state.comments[pid] = commentBox.value;
  saveState();
}});

function saveState() {{
  try {{ localStorage.setItem(STORAGE_KEY, JSON.stringify(state)); }} catch (e) {{}}
}}

function isDone(pid) {{
  const v = state.votes[pid] || {{}};
  return DIMS.every(d => v[d.id] === "A" || v[d.id] === "B" || v[d.id] === "Tie");
}}

function vote(dimId, choice) {{
  const pid = PAIRS[state.idx].pair_id;
  if (!state.votes[pid]) state.votes[pid] = {{}};
  state.votes[pid][dimId] = choice;
  saveState();
  render();
}}

function move(delta) {{
  const nxt = state.idx + delta;
  if (nxt >= 0 && nxt < PAIRS.length) {{
    state.idx = nxt;
    saveState();
    render();
    window.scrollTo({{ top: 0, behavior: "smooth" }});
  }}
}}

function jump(i) {{
  state.idx = i;
  saveState();
  render();
}}

function render() {{
  const p = PAIRS[state.idx];
  const curVotes = state.votes[p.pair_id] || {{}};
  document.getElementById("pairBadge").textContent =
    `第 ${{state.idx + 1}} / ${{PAIRS.length}} 题  ·  [${{p.pair_id}}]  ${{p.genre_label}}`;
  document.getElementById("textA").textContent = p.passage_a;
  document.getElementById("textB").textContent = p.passage_b;
  document.getElementById("lenA").textContent = `${{p.passage_a.length}} 字`;
  document.getElementById("lenB").textContent = `${{p.passage_b.length}} 字`;
  commentBox.value = state.comments[p.pair_id] || "";

  const dimsBox = document.getElementById("dimsBox");
  dimsBox.innerHTML = DIMS.map(d => {{
    const val = curVotes[d.id] || "";
    return `<div class="dim-row">
      <div><span class="dim-title">${{d.cn}}</span><span class="dim-sub">${{d.en}}</span></div>
      <div class="btn-group">
        <button class="vbtn ${{val === 'A' ? 'active-a' : ''}}" onclick="vote('${{d.id}}','A')">文本 A 更好</button>
        <button class="vbtn ${{val === 'Tie' ? 'active-tie' : ''}}" onclick="vote('${{d.id}}','Tie')">差不多 / 平局</button>
        <button class="vbtn ${{val === 'B' ? 'active-b' : ''}}" onclick="vote('${{d.id}}','B')">文本 B 更好</button>
      </div>
    </div>`;
  }}).join("");

  const doneCount = PAIRS.filter(x => isDone(x.pair_id)).length;
  document.getElementById("progPill").textContent = `已完成 ${{doneCount}} / ${{PAIRS.length}} 题`;
  document.getElementById("prevBtn").disabled = state.idx === 0;
  const nextBtn = document.getElementById("nextBtn");
  if (state.idx === PAIRS.length - 1) {{
    nextBtn.textContent = "全部完成 · 一键提交到云端 ✓";
    nextBtn.onclick = submitToCloud;
    nextBtn.disabled = false;
  }} else {{
    nextBtn.textContent = "下一题 →";
    nextBtn.onclick = () => move(1);
    nextBtn.disabled = false;
  }}
  document.getElementById("hintMsg").textContent = isDone(p.pair_id)
    ? "本题 4 项均已作答" : "请完成本题全部 4 个维度的选择";

  document.getElementById("pairDots").innerHTML = PAIRS.map((x, i) => {{
    const ok = isDone(x.pair_id);
    const cur = i === state.idx;
    const bg = cur ? "#38bdf8" : (ok ? "#10b981" : "#334155");
    return `<button onclick="jump(${{i}})" title="${{x.pair_id}}" style="width:22px;height:22px;border-radius:6px;border:none;background:${{bg}};color:#0f172a;font-size:11px;font-weight:700;cursor:pointer;">${{i+1}}</button>`;
  }}).join("");
}}

function encodeShortCode() {{
  // Pack 18 pairs x 4 dims x 2 bits = 144 bits = 18 bytes = 24 Base64URL chars!
  const mapVal = {{ "": 0, "A": 1, "Tie": 2, "B": 3 }};
  const bytes = new Uint8Array(PAIRS.length); // 1 byte per pair (4 dims x 2 bits)
  PAIRS.forEach((p, i) => {{
    const v = state.votes[p.pair_id] || {{}};
    let b = 0;
    DIMS.forEach((d, j) => {{
      const code = mapVal[v[d.id] || ""] || 0;
      b |= (code << (j * 2));
    }});
    bytes[i] = b;
  }});
  let bin = "";
  bytes.forEach(x => bin += String.fromCharCode(x));
  const b64 = btoa(bin).replace(/\\+/g, "-").replace(/\\//g, "_").replace(/=+$/, "");
  const rid = (state.rater_id || "R").replace(/[^A-Za-z0-9\\u4e00-\\u9fff_-]/g, "").slice(0, 12) || "R";
  return `CE1:${{rid}}:${{b64}}`;
}}

function selectResultText() {{
  const ta = document.getElementById("resultText");
  ta.focus();
  ta.select();
  ta.setSelectionRange(0, 999);
  let ok = false;
  try {{ ok = document.execCommand("copy"); }} catch (e) {{}}
  if (navigator.clipboard && navigator.clipboard.writeText) {{
    navigator.clipboard.writeText(ta.value).catch(() => {{}});
    ok = true;
  }}
  if (ok) {{
    document.getElementById("copyStatus").textContent = "✅ 已复制到剪贴板！直接切回微信粘贴这一行发送就行，非常感谢！";
  }}
}}

let submitting = false;

async function submitToCloud() {{
  if (submitting) return;
  const doneCount = PAIRS.filter(x => isDone(x.pair_id)).length;
  if (!state.rater_id) {{
    state.rater_id = "R" + (Math.floor(Math.random() * 90) + 10);
    raterInput.value = state.rater_id;
    saveState();
  }}
  if (doneCount < PAIRS.length) {{
    if (!confirm(`还有 ${{PAIRS.length - doneCount}} 题未选完，确定现在提交吗？`)) return;
  }}
  const shortCode = encodeShortCode();
  const payload = {{
    schema: "counter_era_blind_eval_response_v1",
    rater_id: state.rater_id,
    submitted_at: new Date().toISOString(),
    completed_pairs: doneCount,
    total_pairs: PAIRS.length,
    short_code: shortCode,
    votes: state.votes,
    comments: state.comments,
  }};

  const btn = document.getElementById("submitBtn");
  const nextBtn = document.getElementById("nextBtn");
  submitting = true;
  btn.disabled = true;
  btn.textContent = "正在提交云端...";

  let cloudOk = false;
  let subId = "";
  if (CLOUD_SUBMIT_URL) {{
    try {{
      const ctrl = new AbortController();
      const timer = setTimeout(() => ctrl.abort(), 3000);
      const res = await fetch(CLOUD_SUBMIT_URL, {{
        method: "POST",
        headers: {{ "Content-Type": "application/json" }},
        body: JSON.stringify(payload),
        signal: ctrl.signal,
      }});
      clearTimeout(timer);
      const data = await res.json().catch(() => ({{}}));
      if (res.ok && data.ok) {{
        cloudOk = true;
        subId = data.submission_id || "";
      }}
    }} catch (e) {{}}
  }}

  submitting = false;
  btn.disabled = false;
  if (cloudOk) {{
    btn.textContent = "已提交云端 ✓";
    if (state.idx === PAIRS.length - 1) nextBtn.textContent = "已提交云端 ✓";
    document.getElementById("resultBoxWrap").style.display = "none";
    document.getElementById("successWrap").style.display = "block";
    document.getElementById("successTitle").textContent =
      `✅ 提交成功！（代号：${{state.rater_id}}，已完成 ${{doneCount}}/${{PAIRS.length}} 题）`;
    document.getElementById("successSub").textContent =
      `结果已自动保存到云端数据库（回执：${{subId.slice(0, 8)}}），不用下载文件也不用再发回，直接关闭页面即可，非常感谢！`;
    window.scrollTo({{ top: 0, behavior: "smooth" }});
    return;
  }}

  // Fast 3s graceful fallback for mainland mobile networks: friendly green receipt code card!
  btn.textContent = "已完成 · 复制短码 ✓";
  if (state.idx === PAIRS.length - 1) nextBtn.textContent = "已完成 · 复制短码 ✓";
  const wrap = document.getElementById("resultBoxWrap");
  const ta = document.getElementById("resultText");
  wrap.style.display = "block";
  ta.value = shortCode;
  let copied = false;
  try {{
    if (navigator.clipboard && navigator.clipboard.writeText) {{
      await navigator.clipboard.writeText(shortCode);
      copied = true;
    }}
  }} catch (e) {{}}
  if (copied) {{
    document.getElementById("copyStatus").textContent =
      `✅ 答题完成（${{doneCount}}/${{PAIRS.length}} 题）！短码已自动复制，直接回微信粘贴发回即可：`;
  }} else {{
    document.getElementById("copyStatus").textContent =
      `✅ 答题完成（${{doneCount}}/${{PAIRS.length}} 题）！点下面「一键复制短码」发回微信即可：`;
  }}
  window.scrollTo({{ top: 0, behavior: "smooth" }});
}}

render();
</script>
</body>
</html>
"""


def _exact_binomial_two_sided_p(wins: int, losses: int) -> float:
    n = wins + losses
    if n == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(n, i) for i in range(k + 1)) / (2 ** n)
    return min(1.0, 2.0 * tail)


def _cohens_kappa(seq1: list[str], seq2: list[str], labels: tuple[str, ...] = ("Win", "Tie", "Loss")) -> float:
    assert len(seq1) == len(seq2)
    n = len(seq1)
    if n == 0:
        return 0.0
    po = sum(1 for a, b in zip(seq1, seq2) if a == b) / n
    pe = sum((seq1.count(lbl) / n) * (seq2.count(lbl) / n) for lbl in labels)
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if abs(po - 1.0) < 1e-12 else 0.0
    return (po - pe) / (1.0 - pe)


def _fleiss_kappa(matrix: list[list[str]], labels: tuple[str, ...] = ("Win", "Tie", "Loss")) -> float:
    """matrix: list of items, each a list of k rater labels."""
    N = len(matrix)
    if N == 0:
        return 0.0
    k = len(matrix[0])
    if k < 2:
        return 0.0
    counts = [[row.count(lbl) for lbl in labels] for row in matrix]
    pj = [sum(c[j] for c in counts) / (N * k) for j in range(len(labels))]
    pe = sum(p * p for p in pj)
    pi_vals = [
        (sum(n_ij * n_ij for n_ij in row_c) - k) / (k * (k - 1))
        for row_c in counts
    ]
    pbar = sum(pi_vals) / N
    if abs(1.0 - pe) < 1e-12:
        return 1.0 if abs(pbar - 1.0) < 1e-12 else 0.0
    return (pbar - pe) / (1.0 - pe)


def decode_short_code(code: str, n_pairs: int = 18) -> dict[str, Any]:
    """Decode compact 30-char receipt code ``CE1:<rater_id>:<base64url>`` into standard response dict."""
    import base64
    s = str(code or "").strip()
    parts = s.split(":", 2)
    if len(parts) != 3 or parts[0] != "CE1":
        raise ValueError(f"Invalid COUNTER-ERA receipt code: {s!r}")
    rater_id, b64 = parts[1], parts[2]
    pad = "=" * ((4 - len(b64) % 4) % 4)
    raw = base64.urlsafe_b64decode(b64 + pad)
    rev = {1: "A", 2: "Tie", 3: "B"}
    votes: dict[str, dict[str, str]] = {}
    for i in range(min(len(raw), n_pairs)):
        pid = f"P{i + 1:02d}"
        byte = raw[i]
        pv: dict[str, str] = {}
        for j, (dim_id, _, _) in enumerate(DIMENSIONS):
            v = (byte >> (j * 2)) & 0x3
            if v in rev:
                pv[dim_id] = rev[v]
        votes[pid] = pv
    return {"schema": "counter_era_blind_eval_response_v1", "rater_id": rater_id, "votes": votes}


def score_blind_eval(
    *,
    key_path: Path,
    response_paths: list[Path] | None = None,
    short_codes: list[str] | None = None,
    out_json: Path | None = None,
    out_tex: Path | None = None,
) -> dict[str, Any]:
    key_data = json.loads(key_path.read_text(encoding="utf-8"))
    key_pairs = key_data["pairs"]
    responses: list[dict[str, Any]] = []
    rater_ids: list[str] = []
    for p in response_paths or []:
        r = json.loads(p.read_text(encoding="utf-8"))
        responses.append(r)
        rater_ids.append(str(r.get("rater_id") or p.stem))
    for sc in short_codes or []:
        r = decode_short_code(sc, n_pairs=len(key_pairs))
        responses.append(r)
        rater_ids.append(str(r.get("rater_id") or "R"))

    def map_vote(pid: str, raw_choice: str) -> str:
        if raw_choice == "Tie":
            return "Tie"
        return "Win" if raw_choice == key_pairs[pid]["system_side"] else "Loss"

    summary: dict[str, Any] = {
        "n_raters": len(responses),
        "raters": rater_ids,
        "comparisons": {},
        "agreement": {},
    }

    for comp in ("E5_vs_E0", "E5_vs_E1"):
        comp_pids = [pid for pid, meta in sorted(key_pairs.items()) if meta["comparison"] == comp]
        comp_out: dict[str, Any] = {}
        for dim_id, _, _ in DIMENSIONS:
            wins = ties = losses = 0
            for resp in responses:
                for pid in comp_pids:
                    ch = (resp.get("votes", {}).get(pid) or {}).get(dim_id)
                    if ch not in ("A", "B", "Tie"):
                        continue
                    outcome = map_vote(pid, ch)
                    if outcome == "Win":
                        wins += 1
                    elif outcome == "Tie":
                        ties += 1
                    else:
                        losses += 1
            total = max(wins + ties + losses, 1)
            comp_out[dim_id] = {
                "wins": wins,
                "ties": ties,
                "losses": losses,
                "total": wins + ties + losses,
                "win_pct": round(wins / total * 100.0, 1),
                "tie_pct": round(ties / total * 100.0, 1),
                "loss_pct": round(losses / total * 100.0, 1),
                "non_loss_pct": round((wins + ties) / total * 100.0, 1),
                "sign_test_p": round(_exact_binomial_two_sided_p(wins, losses), 4),
            }
        summary["comparisons"][comp] = comp_out

    # Inter-annotator agreement across all 18 pairs per dimension
    all_pids = sorted(key_pairs.keys())
    for dim_id, _, _ in DIMENSIONS:
        item_rows: list[list[str]] = []
        for pid in all_pids:
            row = []
            for resp in responses:
                ch = (resp.get("votes", {}).get(pid) or {}).get(dim_id)
                if ch in ("A", "B", "Tie"):
                    row.append(map_vote(pid, ch))
            if len(row) == len(responses) and len(responses) >= 2:
                item_rows.append(row)
        pair_kappas: list[float] = []
        pair_raw: list[float] = []
        for i in range(len(responses)):
            for j in range(i + 1, len(responses)):
                s1 = [r[i] for r in item_rows]
                s2 = [r[j] for r in item_rows]
                pair_kappas.append(_cohens_kappa(s1, s2))
                pair_raw.append(sum(1 for a, b in zip(s1, s2) if a == b) / max(len(s1), 1))
        summary["agreement"][dim_id] = {
            "n_shared_items": len(item_rows),
            "mean_cohens_kappa": round(sum(pair_kappas) / len(pair_kappas), 3) if pair_kappas else None,
            "fleiss_kappa": round(_fleiss_kappa(item_rows), 3) if len(responses) >= 2 and item_rows else None,
            "raw_agreement_pct": round(sum(pair_raw) / len(pair_raw) * 100.0, 1) if pair_raw else None,
        }

    # Build ready-to-paste LaTeX table
    lines = [
        r"\begin{table}[t]",
        r"\centering",
        r"\small",
        r"\setlength{\tabcolsep}{3.6pt}",
        r"\begin{tabular}{llcccc}",
        r"\toprule",
        r"\textbf{Comparison} & \textbf{Criterion} & \textbf{Win \%} & \textbf{Tie \%} & \textbf{Loss \%} & \textbf{$p$} \\",
        r"\midrule",
    ]
    for comp, comp_lbl in (("E5_vs_E0", "E5 vs. E0"), ("E5_vs_E1", "E5 vs. E1")):
        for idx_d, (dim_id, _, dim_en) in enumerate(DIMENSIONS):
            st = summary["comparisons"][comp][dim_id]
            prefix = f"\\multirow{{4}}{{*}}{{{comp_lbl}}}" if idx_d == 0 else ""
            lines.append(
                f"{prefix} & {dim_en.split('(')[0].strip()} & \\textbf{{{st['win_pct']:.1f}\\%}} & "
                f"{st['tie_pct']:.1f}\\% & {st['loss_pct']:.1f}\\% & {st['sign_test_p']:.4f} \\\\"
            )
        if comp == "E5_vs_E0":
            lines.append(r"\midrule")
    ov_agr = summary["agreement"]["overall"]
    lines.extend([
        r"\bottomrule",
        r"\end{tabular}",
        rf"\caption{{\textbf{{Double-Blind Independent Human Evaluation}} ($k={len(responses)}$ independent readers, $18$ anonymized pairs across $3$ genres). Overall Fleiss' $\kappa={ov_agr['fleiss_kappa']}$, mean pairwise Cohen's $\kappa={ov_agr['mean_cohens_kappa']}$, raw agreement ${ov_agr['raw_agreement_pct']}\%$; two-sided exact binomial sign-test $p$-values exclude ties.}}",
        r"\label{tab:human_eval}",
        r"\end{table}",
    ])
    tex_str = "\n".join(lines) + "\n"
    if out_json:
        out_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    if out_tex:
        out_tex.write_text(tex_str, encoding="utf-8")
    summary["latex_table"] = tex_str
    return summary


def pull_cloud_submissions(
    *,
    cloud_api: str = DEFAULT_CLOUD_API,
    secrets_file: Path,
    save_dir: Path,
) -> list[Path]:
    import urllib.request
    sec = json.loads(secrets_file.read_text(encoding="utf-8"))
    token = str(sec.get("ADMIN_TOKEN") or "").strip()
    if not token:
        raise ValueError("ADMIN_TOKEN missing in secrets file")
    url = f"{cloud_api.rstrip('/')}/api/submissions"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {token}", "User-Agent": "COUNTER-ERA-Scorer/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    subs = data.get("submissions") or []
    save_dir.mkdir(parents=True, exist_ok=True)
    paths: list[Path] = []
    for sub in subs:
        sid = str(sub.get("submission_id") or "unknown")[:8]
        rid = re.sub(r"[^A-Za-z0-9_-]", "_", str(sub.get("rater_id") or "R"))
        fp = save_dir / f"cloud_{rid}_{sid}.json"
        fp.write_text(json.dumps(sub, ensure_ascii=False, indent=2), encoding="utf-8")
        paths.append(fp)
    return paths


def main() -> None:
    ap = argparse.ArgumentParser(description="COUNTER-ERA Double-Blind Human Evaluation Kit")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_b = sub.add_parser("build", help="Generate standalone blind_eval_app.html and secret blind_eval_key.json")
    p_b.add_argument("--exp2", type=Path, default=None)
    p_b.add_argument("--out", type=Path, default=None)
    p_b.add_argument("--seed", type=int, default=2026057)
    p_b.add_argument("--cloud-api", type=str, default=DEFAULT_CLOUD_API)

    p_s = sub.add_parser("score", help="Score 2-3+ returned reader JSON files or CE1:... short codes")
    p_s.add_argument("--key", type=Path, default=OUT_DIR / "blind_eval_key.json")
    p_s.add_argument("--out-json", type=Path, default=OUT_DIR / "blind_eval_report.json")
    p_s.add_argument("--out-tex", type=Path, default=OUT_DIR / "table_human_eval.tex")
    p_s.add_argument("--codes", nargs="*", default=[], help="Compact CE1:<rater>:<b64> receipt codes")
    p_s.add_argument("responses", type=Path, nargs="*")

    p_p = sub.add_parser("pull", help="Fetch all cloud KV submissions and optionally score them immediately")
    p_p.add_argument("--cloud-api", type=str, default=DEFAULT_CLOUD_API)
    p_p.add_argument("--secrets", type=Path, default=Path(r"D:\MyMidleAi\counter_era_eval_worker\.secrets.local.json"))
    p_p.add_argument("--save-dir", type=Path, default=OUT_DIR / "cloud_responses")
    p_p.add_argument("--key", type=Path, default=OUT_DIR / "blind_eval_key.json")
    p_p.add_argument("--score", action="store_true")

    args = ap.parse_args()
    if args.cmd == "build":
        html_p, key_p = build_blind_eval_kit(
            exp2_path=args.exp2, out_dir=args.out, seed=args.seed, cloud_api=args.cloud_api
        )
        print(f"[OK] Shareable reader questionnaire : {html_p}")
        print(f"[OK] Private answer key (DO NOT SHARE): {key_p}")
    elif args.cmd == "score":
        rep = score_blind_eval(
            key_path=args.key,
            response_paths=args.responses,
            short_codes=args.codes,
            out_json=args.out_json,
            out_tex=args.out_tex,
        )
        print(json.dumps({k: v for k, v in rep.items() if k != "latex_table"}, ensure_ascii=False, indent=2))
        print(f"\n[OK] Saved report JSON -> {args.out_json}")
        print(f"[OK] Saved LaTeX table -> {args.out_tex}")
    elif args.cmd == "pull":
        paths = pull_cloud_submissions(cloud_api=args.cloud_api, secrets_file=args.secrets, save_dir=args.save_dir)
        print(f"[OK] Pulled {len(paths)} cloud submission(s) into {args.save_dir}")
        for p in paths:
            print("  -", p.name)
        if args.score and paths:
            rep = score_blind_eval(
                key_path=args.key,
                response_paths=paths,
                out_json=OUT_DIR / "blind_eval_report.json",
                out_tex=OUT_DIR / "table_human_eval.tex",
            )
            print(json.dumps({k: v for k, v in rep.items() if k != "latex_table"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
