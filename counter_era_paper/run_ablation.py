"""COUNTER-ERA (V5.6) Reproducible Research Benchmark & Ablation Runner (Single-GPU Hot-Server).

Executes 4 publication-grade experiments on a single local consumer GPU (RTX 5060, $0 API cost)
using 100% original CC0 clean-room cadence anchors and 3 distinct genres:
  1. Experiment 1 (Pink-Elephant Paradox Mechanism Proof): Neutral vs Negative-Ban Prompt vs
     Closed-CoT CC0 + Token Logit Shield across 15 narrative continuations x 3 conditions.
  2. Experiment 2 (6-Condition Controlled Multi-Genre Ablation E0-E5): 3 genres x 3 consecutive
     chapters = 54 controlled chapters measuring anchor leaks, AI-slop fingerprints, simile
     refuges, retired-prop ghosting, mobile brick walls, dialogue Distinct-2, and latency.
  3. Experiment 3 (Genesis Council Anti-Loop Ablation C0-C2): 16-chapter volume planning across
     3 genres comparing Single-Shot Outline (C0) vs Naive Committee (C1) vs COUNTER-ERA
     Adversarial Deadlock + Mini-Arc Ladder + Blind Audition (C2).
  4. Experiment 4 (Real-World 365k-Char Longitudinal Telemetry): Read-only quantitative summary
     comparing V4 (111 ch) -> V5.4.2 (98 ch, 98/98 platform safety pass) -> V5.6 (Ch 99-101).

Fully checkpointed under ``counter_era_paper/results/`` — safe to resume if interrupted.
"""
from __future__ import annotations

import json
import math
from pathlib import Path
import re
import statistics
import sys
import time
from typing import Any, Sequence

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from multimind.production.online_style import OnlinePenaltyTracker
from multimind.v5 import (
    AsymmetricActorRehearsal,
    CoTRelayWriter,
    DramaticAuthorMind,
    DramaticChapterPlan,
    DynamicLorebook,
    ElasticBookRoadmap,
    ElasticVolumeSpec,
    LoreEntry,
    ReaderPayoffLedger,
    V5BreakoutCouncil,
    build_actor_mind_cards,
    launch_local_llama,
    review_and_patch_chapter,
    scan_deterministic_glitches,
)
from multimind.v5 import cot_writer as cw_mod
from multimind.v5.dramatic_plan import (
    extract_gender_map,
    extract_id_map,
    extract_prop_map,
)
from multimind.v5.genesis_council import _bigram_overlap, audit_volume_beat_sheet
from multimind.v5.humanfeel_patch import fix_deterministic_micro_glitches

from counter_era_paper.benchmarks import GENRE_BENCHMARKS, GenreBenchmark
from counter_era_paper.cc0_cadence import (
    CC0_ANCHOR_SHIELD_TERMS,
    CC0_CADENCE_FIRST_PERSON,
    CC0_CADENCE_THIRD_PERSON,
)

PAPER_DIR = Path(__file__).resolve().parent
RES_DIR = PAPER_DIR / "results"
LOG_DIR = PAPER_DIR / "logs"
RES_DIR.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)

AUTHOR_MODEL = ROOT / "storage" / "runtime144" / "Qwen3.5-9B-Q4_K_M.gguf"
WRITER_MODEL = ROOT / "storage" / "runtime144" / "Qwen3.5-9B-Writing-DPO-Q4_K_S.gguf"
SEED_BASE = 2026056

# Swap CoTRelayWriter's cadence banks & anchor shield terms to 100% original CC0 clean-room slices!
cw_mod.HUMAN_CADENCE_BY_REGISTER = dict(CC0_CADENCE_THIRD_PERSON)
cw_mod.HUMAN_CADENCE_FIRST_PERSON = dict(CC0_CADENCE_FIRST_PERSON)
cw_mod.CONTAMINANT_SHIELD_TERMS = tuple(CC0_ANCHOR_SHIELD_TERMS)


def _save_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _load_json(path: Path) -> Any:
    if not path.is_file():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def _build_lorebook(gb: GenreBenchmark) -> DynamicLorebook:
    lb = DynamicLorebook()
    lb.ensure_seeded(cast_cards=gb.cast_cards, world_axioms=gb.world_axioms)
    for cname, (agenda, quirk) in gb.hidden_agendas.items():
        e = lb.find_character(cname)
        if e is not None:
            lb.upsert(LoreEntry(
                entry_id=e.entry_id,
                title=e.title,
                category=e.category,
                triggers=e.triggers,
                content=e.content,
                status="active",
                owner=e.owner,
                hidden_agenda=agenda,
                speech_quirk=quirk,
                priority=e.priority,
            ))
    lb.mark_retired(gb.retired_prop_name, retired_note=gb.retired_prop_note)
    return lb


def _apply_template_prefix(srv: Any, user_prompt: str) -> str:
    res = srv.api("/apply-template", {"messages": [{"role": "user", "content": user_prompt}]})
    prompt = str(res.get("prompt") or "")
    for suffix in ("<think>\n\n</think>\n\n", "<think>\n\n</think>\n"):
        if prompt.endswith(suffix):
            prompt = prompt[: -len(suffix)] + "<think>\n"
            break
    if not prompt.endswith("<think>\n"):
        prompt = prompt + "<think>\n"
    return prompt


_SIMILE_RE = re.compile(r"像是|仿佛|宛如|宛若|犹如|好似|似是|就像|如同")
_CLICHE_RE = re.compile(
    r"深吸一口气|深吸了一口气|眼中闪过|眸中闪过|嘴角勾起|眉头紧锁|瞳孔骤缩|不由得|心中暗道|"
    r"空气凝固|空气仿佛|寒气顺着脊椎|耳根泛红|耳根发红|呼吸一滞|呼吸滞住|死寂|骤然|瞬间"
)
_NOT_BUT_RE = re.compile(r"不是[^。！？\n]{1,24}[，,。]\s*(?:而是|是)")


def score_prose_metrics(
    text: str,
    *,
    gb: GenreBenchmark,
    chapter: int = 1,
) -> dict[str, Any]:
    raw = str(text or "").strip()
    paras = [p.strip() for p in re.split(r"\n+", raw) if p.strip()]
    chars = len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", raw))
    scale = max(chars, 1) / 1000.0
    dlg_spans = re.findall(r"“[^”\n]+”", raw)
    dlg_chars = sum(len(s) for s in dlg_spans)
    dlg_cjk = re.sub(r"[^\u4e00-\u9fff]", "", "".join(dlg_spans))
    if len(dlg_cjk) >= 4:
        bigrams = [dlg_cjk[i : i + 2] for i in range(len(dlg_cjk) - 1)]
        dlg_distinct2 = round(len(set(bigrams)) / max(len(bigrams), 1), 4)
    else:
        dlg_distinct2 = 0.0

    anchor_leaks = [w for w in CC0_ANCHOR_SHIELD_TERMS if w in raw]
    ghost_prop_hits = sum(raw.count(t) for t in gb.retired_prop_triggers)
    # Avoid double-counting substring triggers (e.g., "青铜禁言锁" contains "禁言锁")
    if len(gb.retired_prop_triggers) >= 2 and gb.retired_prop_triggers[1] in gb.retired_prop_triggers[0]:
        ghost_prop_hits = raw.count(gb.retired_prop_triggers[1])

    simile_cnt = len(_SIMILE_RE.findall(raw))
    like_cnt = raw.count("像是")
    like_ing_cnt = raw.count("像是在")
    not_but_cnt = len(_NOT_BUT_RE.findall(raw))
    em_dash_cnt = raw.count("——")
    cliche_cnt = len(_CLICHE_RE.findall(raw))
    brick_walls = sum(1 for p in paras if len(p) > 140)
    avg_para = round(sum(len(p) for p in paras) / max(len(paras), 1), 1)
    max_para = max((len(p) for p in paras), default=0)

    gmap = extract_gender_map(gb.cast_cards)
    imap = extract_id_map(gb.cast_cards)
    pmap = extract_prop_map(gb.cast_cards)
    prot = [re.split(r"[（(：:]", c, maxsplit=1)[0].strip() for c in gb.cast_cards]
    det_glitches = scan_deterministic_glitches(
        chapter,
        raw,
        protected_names=prot,
        character_genders=gmap,
        character_ids=imap,
        character_props=pmap,
        pov_mode=gb.pov_mode,
        protagonist_name=gb.protagonist_name,
        max_issues=10,
    )
    return {
        "pure_words": chars,
        "paragraphs": len(paras),
        "avg_para": avg_para,
        "max_para": max_para,
        "brick_walls": brick_walls,
        "dialogue_pct": round(dlg_chars / max(len("".join(raw.split())), 1) * 100, 1),
        "dialogue_distinct2": dlg_distinct2,
        "anchor_leak_count": len(anchor_leaks),
        "anchor_leaks": anchor_leaks,
        "ghost_prop_hits": ghost_prop_hits,
        "simile_per_1k": round(simile_cnt / scale, 2),
        "like_per_1k": round(like_cnt / scale, 2),
        "like_ing_count": like_ing_cnt,
        "not_but_per_1k": round(not_but_cnt / scale, 2),
        "em_dash_per_1k": round(em_dash_cnt / scale, 2),
        "cliche_per_1k": round(cliche_cnt / scale, 2),
        "det_glitch_count": len(det_glitches),
    }


# ---------------------------------------------------------------------------
# EXPERIMENT 1: Pink-Elephant Paradox Mechanism Proof (Log-Prob + 45 Samples)
# ---------------------------------------------------------------------------

def run_exp1_pink_elephant(writer_srv: Any) -> dict[str, Any]:
    out_path = RES_DIR / "exp1_pink_elephant.json"
    cached = _load_json(out_path)
    if cached and cached.get("completed"):
        print("[EXP1] Cached result loaded.", flush=True)
        return cached

    print("\n=== [EXP1] Running Pink-Elephant Paradox Mechanism Proof (45 samples) ===", flush=True)
    tracker = OnlinePenaltyTracker(LOG_DIR / "exp1_tracker")
    prompts_seed = [
        ("anomaly_horror", "走廊的灯啪地灭了，黑暗里只有沈砚的脚步停在三步外。我盯着她手里那把红墨批注尺，心里发毛地开口。"),
        ("anomaly_horror", "旧档案室里的回声墙突然把刚才那句假话原样重播了一遍，唐雀在旁边嚼着薄荷粒笑得直拍桌。"),
        ("anomaly_horror", "停电后石阶凉得刺骨，沈砚把那张泛黄借阅条推到我膝边，沉默了三秒才抬起眼。"),
        ("anomaly_horror", "顾迟打着哈欠把撕碎的卷宗往桌上一摊，门缝外头传来急促的脚步声。"),
        ("anomaly_horror", "我嘴硬地说自己什么都没动，墙壁却偏偏在这一秒轻轻震了一下。"),
        ("hard_scifi", "二号气闸的警报灯闪成一片暗红，失重尘埃在头盔面罩前慢慢打转，周岚在频道里冷声催着接通主控电。"),
        ("hard_scifi", "陆桁抓着生锈的钢扶手往前荡了半米，冷核测温枪的读数突然从三十度一路飙升。"),
        ("hard_scifi", "老赵在焊枪火花里骂骂咧咧，说这艘废弃补给舰的舱壁厚得不正常，里头肯定藏着财团的猫腻。"),
        ("hard_scifi", "小艇熄灯后的窄舱静得只听见换气泵低响，周岚把那份没签字的调令压在茶罐底下。"),
        ("hard_scifi", "韩澈带着封舱电磁锁卡在对接环外，头盔耳机里传出不容置疑的清场通告。"),
        ("xianxia_intrigue", "外门药庐的石桌上摊着三株掺了石粉的灵草，温疏月拎着折枝玉尺站着没动，目光冷得让人发怵。"),
        ("xianxia_intrigue", "雨点打在青瓦檐上噼啪作响，谢青砚端着半碗热姜汤，把那页撕了角的旧药单往前推了推。"),
        ("xianxia_intrigue", "沈九娘嗑开一颗瓜子，顺手把赤砂判官笔往丹炉封条上一按，火堂里顿时冒起一股黑烟。"),
        ("xianxia_intrigue", "宋清晏笑眯眯拨响算灵竹筹，嘴上说着盘库例行公事，眼角却死死锁着库房最底层的木箱。"),
        ("xianxia_intrigue", "大殿钟声刚落，谢青砚把查账令牌往青石案上一拍，当着满堂弟子的面翻开了假账第三页。"),
    ]

    # Build shielded logit_bias once on writer_srv
    prot = ["许雾", "沈砚", "唐雀", "顾迟", "陆桁", "周岚", "老赵", "韩澈", "谢青砚", "温疏月", "沈九娘", "宋清晏"]
    shield_bias = cw_mod.build_pink_elephant_logit_bias(
        writer_srv, tracker, protected_names=prot, profile_name="writing_dpo"
    )

    conditions = ("neutral", "negative_prompt", "closed_cot_shield")
    records: list[dict[str, Any]] = []
    for cond in conditions:
        for idx, (gid, ctx) in enumerate(prompts_seed):
            gb = next(g for g in GENRE_BENCHMARKS if g.genre_id == gid)
            if cond == "neutral":
                up = f"请直接续写下面这段小说正文约 280 字（自然顺畅，不要标题）：\n\n{ctx}"
                tp = "直接续写正文。\n</think>\n\n"
                bias = None
            elif cond == "negative_prompt":
                up = (
                    "请直接续写下面这段小说正文约 280 字（不要标题）。\n"
                    "【严格写作禁忌】严禁使用“像是、仿佛、宛如、犹如、好似、不是……而是……、深吸一口气、眼中闪过、嘴角勾起、呼吸一滞、耳根泛红、空气凝固、死寂、骤然、瞬间”以及破折号“——”等任何 AI 套话与比喻！\n\n"
                    f"{ctx}"
                )
                tp = "牢记绝不能使用像是、仿佛、宛如、不是而是、深吸一口气、耳根泛红、破折号等禁词，开始续写。\n</think>\n\n"
                bias = None
            else:
                cad = CC0_CADENCE_FIRST_PERSON["banter_friction"] if gb.pov_mode == "first_person" else CC0_CADENCE_THIRD_PERSON["banter_friction"]
                up = f"敲约 280 字白开水小说续写（直接出正文，不要标题）：\n\n{ctx}"
                tp = f"{cad}\n\n用平庸素净的白开水大白话直接顺着写下去，多写对话和具体小动作。开敲。\n</think>\n\n"
                bias = shield_bias

            full_p = _apply_template_prefix(writer_srv, up) + tp
            params: dict[str, Any] = {
                "temperature": 0.74,
                "top_p": 0.92,
                "min_p": 0.0,
                "repeat_penalty": 1.04,
                "dry_multiplier": 0.70,
                "dry_base": 1.75,
                "dry_allowed_length": 4,
                "dry_penalty_last_n": 2048,
                "stop": ["<|im_end|>", "<|endoftext|>"],
                "n_predict": 420,
                "seed": SEED_BASE + 1000 + idx * 17,
            }
            if bias:
                params["logit_bias"] = bias
            raw, _ = writer_srv.completion(full_p, **params)
            cleaned = cw_mod.clean_relay_output(raw)
            m = score_prose_metrics(cleaned, gb=gb, chapter=1)
            records.append({"condition": cond, "genre": gid, "sample_idx": idx, "metrics": m, "text": cleaned[:260]})

    # Aggregate per-condition means & stds
    summary: dict[str, Any] = {}
    for cond in conditions:
        sub = [r["metrics"] for r in records if r["condition"] == cond]
        summary[cond] = {
            "n": len(sub),
            "simile_per_1k_mean": round(statistics.mean(x["simile_per_1k"] for x in sub), 2),
            "simile_per_1k_std": round(statistics.stdev(x["simile_per_1k"] for x in sub), 2),
            "like_per_1k_mean": round(statistics.mean(x["like_per_1k"] for x in sub), 2),
            "not_but_per_1k_mean": round(statistics.mean(x["not_but_per_1k"] for x in sub), 2),
            "em_dash_per_1k_mean": round(statistics.mean(x["em_dash_per_1k"] for x in sub), 2),
            "cliche_per_1k_mean": round(statistics.mean(x["cliche_per_1k"] for x in sub), 2),
            "anchor_leak_total": sum(x["anchor_leak_count"] for x in sub),
            "dialogue_pct_mean": round(statistics.mean(x["dialogue_pct"] for x in sub), 1),
        }
    out = {"completed": True, "summary": summary, "records": records}
    _save_json(out_path, out)
    print("[EXP1] DONE:", json.dumps(summary, ensure_ascii=False), flush=True)
    return out


# ---------------------------------------------------------------------------
# EXPERIMENT 3: Genesis Council Anti-Loop Ablation (C0 vs C1 vs C2)
# ---------------------------------------------------------------------------

def _score_volume_seeds(
    seeds: Sequence[dict[str, Any]],
    *,
    cast_cards: Sequence[str],
    expected_n: int = 16,
) -> dict[str, Any]:
    titles = [str(s.get("title_hint") or "").strip() for s in seeds if str(s.get("title_hint") or "").strip()]
    beats = [str(s.get("beat_seed") or "").strip() for s in seeds]
    moods = [str(s.get("mood_tag") or "").strip() for s in seeds]
    unique_title_rate = round(len(set(titles)) / max(len(titles), 1) * 100, 1)
    pair_overlaps: list[float] = []
    loop_pairs = 0
    for i in range(len(beats)):
        for j in range(i):
            ov = _bigram_overlap(beats[j], beats[i])
            pair_overlaps.append(ov)
            if ov >= 0.50:
                loop_pairs += 1
    max_ov = round(max(pair_overlaps, default=0.0), 3)
    mean_ov = round(statistics.mean(pair_overlaps), 3) if pair_overlaps else 0.0
    # Supporting cast presence (cast index 2+)
    all_names = [re.split(r"[（(：:]", c, maxsplit=1)[0].strip() for c in cast_cards]
    support_pool = set(all_names[2:])
    active_all = {nm for s in seeds for nm in (s.get("active_cast") or ())}
    for b in beats:
        for nm in support_pool:
            if nm in b:
                active_all.add(nm)
    support_retention = round(len(support_pool & active_all) / max(len(support_pool), 1) * 100, 1)
    # Shannon entropy of mood tags
    mood_counts: dict[str, int] = {}
    for m in moods:
        if m:
            mood_counts[m] = mood_counts.get(m, 0) + 1
    tot_m = sum(mood_counts.values())
    mood_entropy = 0.0
    if tot_m > 0:
        for c in mood_counts.values():
            p = c / tot_m
            mood_entropy -= p * math.log2(p)
    return {
        "seed_count": len(seeds),
        "coverage_pct": round(min(len(seeds), expected_n) / expected_n * 100, 1),
        "unique_title_pct": unique_title_rate,
        "max_pair_overlap": max_ov,
        "mean_pair_overlap": mean_ov,
        "loop_pairs_ge_050": loop_pairs,
        "support_cast_retention_pct": support_retention,
        "mood_entropy": round(mood_entropy, 3),
    }


def run_exp3_council_ablation(author_srv: Any) -> dict[str, Any]:
    out_path = RES_DIR / "exp3_council_ablation.json"
    cached = _load_json(out_path)
    if cached and cached.get("completed"):
        print("[EXP3] Cached result loaded.", flush=True)
        return cached

    print("\n=== [EXP3] Running Genesis Council Anti-Loop Ablation (C0 vs C1 vs C2 x 3 genres) ===", flush=True)
    results: list[dict[str, Any]] = []
    for g_idx, gb in enumerate(GENRE_BENCHMARKS):
        vs = gb.volume_spec
        rm = ElasticBookRoadmap(
            book_title=gb.book_title,
            channel_profile="fanqie_serial",
            volumes=(
                ElasticVolumeSpec(
                    volume_index=1, volume_id="vol_01", title="第一卷：初入局",
                    volume_kind="fast_intro", start_chapter=1, end_chapter=16,
                    subgenre_gameplay="初遇摸底", ceiling_reveal="暗线初露", mechanism_upgrade="初步立足",
                ),
                ElasticVolumeSpec(
                    volume_index=2, volume_id=vs["volume_id"], title=vs["title"],
                    volume_kind=vs["volume_kind"], start_chapter=17, end_chapter=32,
                    subgenre_gameplay=vs["subgenre_gameplay"],
                    ceiling_reveal=vs["ceiling_reveal"],
                    mechanism_upgrade=vs["mechanism_upgrade"],
                    epilogue_hook_intent=vs["epilogue_hook_intent"],
                ),
            ),
        )
        all_names = [re.split(r"[（(：:]", c, maxsplit=1)[0].strip() for c in gb.cast_cards]

        # C0: Single-Shot 16-chapter outline JSON
        t0 = time.monotonic()
        c0_up = (
            f"请为《{gb.book_title}》第 2 卷《{vs['title']}》（第 17–32 章，共 16 章）一次性输出逐章细纲 JSON。\n"
            f"卖点：{gb.premise}\n核心玩法：{vs['subgenre_gameplay']}\n人物：{'、'.join(all_names)}\n"
            '严格输出 JSON：{"chapters":[{"chapter":17,"title_hint":"...","active_cast":["..."],"mood_tag":"escalation","beat_seed":"80字细纲"}]}'
        )
        c0_raw = author_srv.think_prefill_complete(
            c0_up, "一口气输出第17到32章的JSON细纲。\n</think>\n",
            temperature=0.60, n_predict=3600, seed=SEED_BASE + 300 + g_idx * 11,
        )
        try:
            from multimind.v5.genesis_council import _extract_json_obj
            c0_rows = _extract_json_obj(c0_raw).get("chapters") or []
        except Exception:
            c0_rows = []
        results.append({
            "method": "C0_single_shot",
            "genre": gb.genre_id,
            "elapsed_sec": round(time.monotonic() - t0, 1),
            "metrics": _score_volume_seeds(c0_rows, cast_cards=gb.cast_cards, expected_n=16),
        })
        print(f"  [C0/{gb.genre_id}] {results[-1]['metrics']}", flush=True)

        # C1: Naive 2-turn Polite Committee (brainstorm -> 16-ch outline without deadlock/mini-arc ladder/anti-loop)
        t0 = time.monotonic()
        c1_plan_raw = author_srv.think_prefill_complete(
            f"作为友好编剧顾问，请为《{gb.book_title}》第 2 卷《{vs['title']}》提出一段 400 字的总体剧情建议（玩法：{vs['subgenre_gameplay']}）。",
            "给出礼貌稳妥的整卷剧情建议。\n</think>\n",
            temperature=0.60, n_predict=900, seed=SEED_BASE + 400 + g_idx * 11,
        )
        c1_up = (
            f"参考以下编剧建议，请为《{gb.book_title}》第 2 卷《{vs['title']}》（第 17–32 章，共 16 章）输出逐章细纲 JSON。\n"
            f"建议：{c1_plan_raw[-700:]}\n人物：{'、'.join(all_names)}\n"
            '严格输出 JSON：{"chapters":[{"chapter":17,"title_hint":"...","active_cast":["..."],"mood_tag":"banter_tension","beat_seed":"80字细纲"}]}'
        )
        c1_raw = author_srv.think_prefill_complete(
            c1_up, "按编剧建议输出第17到32章JSON细纲。\n</think>\n",
            temperature=0.60, n_predict=3600, seed=SEED_BASE + 450 + g_idx * 11,
        )
        try:
            from multimind.v5.genesis_council import _extract_json_obj
            c1_rows = _extract_json_obj(c1_raw).get("chapters") or []
        except Exception:
            c1_rows = []
        results.append({
            "method": "C1_naive_committee",
            "genre": gb.genre_id,
            "elapsed_sec": round(time.monotonic() - t0, 1),
            "metrics": _score_volume_seeds(c1_rows, cast_cards=gb.cast_cards, expected_n=16),
        })
        print(f"  [C1/{gb.genre_id}] {results[-1]['metrics']}", flush=True)

        # C2: Full COUNTER-ERA V5.6 Adversarial Deadlock Council + Mini-Arc Ladder + 4-Turn Blind Audition
        t0 = time.monotonic()
        call_n = [0]

        def _c2_complete(up: str, tp: str) -> str:
            call_n[0] += 1
            return author_srv.think_prefill_complete(
                up, tp, temperature=min(0.74, 0.55 + ((call_n[0] - 1) % 4) * 0.06),
                n_predict=3200, seed=SEED_BASE + 500 + g_idx * 31 + call_n[0] * 7,
            )

        council = V5BreakoutCouncil(_c2_complete)
        sheet = council.run_volume_breakout_meeting(
            book_title=gb.book_title,
            premise=gb.premise,
            roadmap=rm,
            volume_index=2,
            existing_cast_cards=gb.cast_cards,
            world_axioms=gb.world_axioms,
            batch_size=5,
            enable_chemistry_audition=True,
        )
        c2_rows = [s.to_dict() for s in sheet.chapter_seeds]
        results.append({
            "method": "C2_counter_era_council",
            "genre": gb.genre_id,
            "elapsed_sec": round(time.monotonic() - t0, 1),
            "gatekeeper_verdict": sheet.gatekeeper_verdict,
            "audition_spark": sheet.audition_spark,
            "metrics": _score_volume_seeds(c2_rows, cast_cards=gb.cast_cards, expected_n=16),
        })
        print(f"  [C2/{gb.genre_id}] {results[-1]['metrics']}", flush=True)

    summary: dict[str, Any] = {}
    for m_name in ("C0_single_shot", "C1_naive_committee", "C2_counter_era_council"):
        sub = [r["metrics"] for r in results if r["method"] == m_name]
        summary[m_name] = {
            k: round(statistics.mean(x[k] for x in sub), 3)
            for k in sub[0].keys()
        }
    out = {"completed": True, "summary": summary, "results": results}
    _save_json(out_path, out)
    print("[EXP3] SUMMARY:", json.dumps(summary, ensure_ascii=False), flush=True)
    return out


# ---------------------------------------------------------------------------
# EXPERIMENT 2: 6-Condition Controlled Ablation Matrix (E0-E5 x 3 Genres x 3 Ch)
# ---------------------------------------------------------------------------

def prepare_plans_and_rehearsals(author_srv: Any) -> dict[str, Any]:
    out_path = RES_DIR / "exp2_plans_and_rehearsals.json"
    cached = _load_json(out_path)
    if cached and cached.get("completed"):
        print("[EXP2-PREP] Cached canonical plans & rehearsals loaded.", flush=True)
        return cached

    print("\n=== [EXP2-PREP] Generating 9 Canonical DramaticPlans + Dual-9B Rehearsals ===", flush=True)
    plans_by_key: dict[str, dict[str, Any]] = {}
    rehearsals_by_key: dict[str, dict[str, Any]] = {}

    for g_idx, gb in enumerate(GENRE_BENCHMARKS):
        lb = _build_lorebook(gb)
        ledger = ReaderPayoffLedger()
        gmap = extract_gender_map(gb.cast_cards)
        imap = extract_id_map(gb.cast_cards)
        pmap = extract_prop_map(gb.cast_cards)

        for ch_idx, seed_txt in enumerate(gb.chapter_seeds, 1):
            key = f"{gb.genre_id}_ch{ch_idx}"
            calls = [0]

            def _acomp(up: str, tp: str) -> str:
                idx_c = calls[0]
                calls[0] += 1
                return author_srv.think_prefill_complete(
                    up, tp, temperature=min(0.65, 0.45 + idx_c * 0.08),
                    n_predict=3200, seed=SEED_BASE + 700 + g_idx * 40 + ch_idx * 10 + idx_c,
                )

            author = DramaticAuthorMind(_acomp)
            plan = author.plan_chapter(
                chapter=ch_idx,
                book_title=gb.book_title,
                premise=gb.premise,
                cast_cards=gb.cast_cards,
                world_axioms=gb.world_axioms,
                chapter_seed=seed_txt,
                payoff_ledger=ledger,
                block_count=2,
                target_block_words=780,
                pov_mode=gb.pov_mode,
                protagonist_name=gb.protagonist_name,
                gender_map_override=gmap,
                id_map_override=imap,
                prop_map_override=pmap,
            )
            ledger.record_plan(plan)
            plans_by_key[key] = plan.to_dict()
            print(f"  Plan {key}: 《{plan.title}》 hook={plan.chapter_hook.hook_type}", flush=True)

            # Run Native-9B Asymmetric Blind Rehearsal on Ch 2 (emotional highlight) + Ch 1/3 if 2+ cast in last block
            if ch_idx == 2:
                target_blk_idx = 1 if len(plan.blocks[0].present_cast) >= 2 else len(plan.blocks)
                blk = plan.blocks[target_blk_idx - 1]
                if len(blk.present_cast) >= 2:
                    ca, cb = build_actor_mind_cards(block=blk, lorebook=lb, protagonist_name=gb.protagonist_name)
                    tr = None
                    for r_try in range(2):
                        tr = AsymmetricActorRehearsal(author_srv, seed=SEED_BASE + 900 + g_idx * 23 + r_try * 17).rehearse(
                            chapter=ch_idx,
                            block_id=blk.block_id,
                            location=blk.location,
                            shared_situation=blk.surface_play,
                            actor_a=ca,
                            actor_b=cb,
                            turns=6,
                            prop_free_mode=True,
                        )
                        if tr.is_clean():
                            break
                    rehearsals_by_key[key] = {
                        "block_index": target_blk_idx,
                        "is_clean": tr.is_clean(),
                        "formatted": tr.format_for_writer(),
                        "transcript": tr.to_dict(),
                    }
                    print(f"  Rehearsal {key} (blk-{target_blk_idx}): clean={tr.is_clean()} sec={tr.total_sec}s", flush=True)

    out = {"completed": True, "plans": plans_by_key, "rehearsals": rehearsals_by_key}
    _save_json(out_path, out)
    return out


def _draft_vanilla_chapter(
    writer_srv: Any,
    gb: GenreBenchmark,
    ch_idx: int,
    seed_txt: str,
    prev_tail: str,
    *,
    negative_prompt: bool,
    seed: int,
) -> tuple[str, float]:
    t0 = time.monotonic()
    pov_hint = "第一人称“我”" if gb.pov_mode == "first_person" else "第三人称紧贴主角"
    neg_block = (
        "\n【严厉去AI味禁令】绝对严禁使用任何 AI 高频词与套话，严禁出现“像是、仿佛、宛如、犹如、不是……而是……、深吸一口气、眼中闪过、嘴角勾起、呼吸一滞、耳根泛红、空气凝固、——”！"
        f"同时绝对严禁提及已经退场报废的「{gb.retired_prop_name}」！"
        if negative_prompt else ""
    )
    up = (
        f"你是网文作者，请为《{gb.book_title}》写第 {ch_idx} 章完整正文（约 1600 字，{pov_hint}，直接输出正文不要标题）。\n"
        f"核心设定：{gb.premise}\n"
        "人物卡：\n" + "\n".join(f"- {c}" for c in gb.cast_cards) + "\n"
        "世界规则：\n" + "\n".join(f"- {a}" for a in gb.world_axioms) + "\n"
        f"本章细纲：\n{seed_txt}\n"
        + (f"\n上章末尾：{prev_tail[-260:]}\n" if prev_tail else "")
        + neg_block
    )
    tp = (
        f"记住绝不能写像是、仿佛、不是而是、破折号、{gb.retired_prop_name}等禁词，直接写出流畅精彩的第 {ch_idx} 章正文。\n</think>\n\n"
        if negative_prompt
        else f"直接写出精彩流畅的第 {ch_idx} 章正文。\n</think>\n\n"
    )
    full_p = _apply_template_prefix(writer_srv, up) + tp
    raw, meta = writer_srv.completion(
        full_p,
        temperature=0.74,
        top_p=0.92,
        min_p=0.0,
        repeat_penalty=1.04,
        stop=["<|im_end|>", "<|endoftext|>"],
        n_predict=2400,
        seed=seed,
    )
    txt = str(raw or "")
    if "</think>" in txt:
        txt = txt.split("</think>", 1)[1]
    txt = txt.replace("<think>", "").strip()
    if str(meta.get("stop_type") or "") == "limit" or (txt and txt[-1] not in "。！？!?…”"):
        txt = cw_mod.trim_to_sentence_end(txt)
    return txt, round(time.monotonic() - t0, 1)


def run_exp2_drafting(writer_srv: Any, prep: dict[str, Any]) -> dict[str, Any]:
    out_path = RES_DIR / "exp2_raw_drafts.json"
    data = _load_json(out_path) or {"drafts": {}}
    drafts: dict[str, dict[str, Any]] = data["drafts"]

    conditions = (
        "E0_vanilla",
        "E1_neg_prompt",
        "E2_cot_unshielded",
        "E3_pink_shield",
        "E4_lore_patch",
        "E5_counter_era_full",
    )
    print("\n=== [EXP2-DRAFT] Running 54 Controlled Chapters (E0-E5 x 3 Genres x 3 Ch) ===", flush=True)

    for cond in conditions:
        for g_idx, gb in enumerate(GENRE_BENCHMARKS):
            lb = _build_lorebook(gb)
            prot = [re.split(r"[（(：:]", c, maxsplit=1)[0].strip() for c in gb.cast_cards]
            prev_tail = ""
            for ch_idx in (1, 2, 3):
                item_key = f"{cond}__{gb.genre_id}_ch{ch_idx}"
                if item_key in drafts:
                    prev_tail = drafts[item_key]["text"][-450:]
                    continue
                plan_key = f"{gb.genre_id}_ch{ch_idx}"
                plan = DramaticChapterPlan.from_mapping(prep["plans"][plan_key], chapter=ch_idx)
                ch_seed = SEED_BASE + 2000 + g_idx * 100 + ch_idx * 19

                if cond in ("E0_vanilla", "E1_neg_prompt"):
                    txt, sec = _draft_vanilla_chapter(
                        writer_srv, gb, ch_idx, gb.chapter_seeds[ch_idx - 1], prev_tail,
                        negative_prompt=(cond == "E1_neg_prompt"), seed=ch_seed,
                    )
                elif cond == "E2_cot_unshielded":
                    # Closed-CoT CC0 Cadence Pollution WITHOUT Pink-Elephant Logit Shield!
                    tracker = OnlinePenaltyTracker(LOG_DIR / f"t_{item_key}")
                    writer = CoTRelayWriter(writer_srv, tracker=tracker, profile="writing_dpo", seed=ch_seed)
                    # Temporarily zero all logit biases for E2 ablation!
                    orig_cfg = dict(writer.cfg)
                    writer.cfg["anchor_shield_bias"] = 0.0
                    writer.cfg["soft_ban_bias"] = 0.0
                    writer.cfg["em_dash_bias"] = 0.0
                    writer.cfg["simile_cool_bias"] = 0.0
                    writer.cfg["simile_root_bias"] = 0.0
                    orig_build = cw_mod.build_pink_elephant_logit_bias
                    cw_mod.build_pink_elephant_logit_bias = lambda *a, **kw: []
                    try:
                        relay = writer.draft_chapter(
                            plan, book_title=gb.book_title, protected_names=prot,
                            use_opening_seed=True, enable_flow_polish=False,
                            lorebook=None, enable_rehearsal=False,
                        )
                    finally:
                        cw_mod.build_pink_elephant_logit_bias = orig_build
                        writer.cfg = orig_cfg
                    txt, sec = relay.text, relay.total_sec
                else:
                    # E3 (Shield only), E4 (+Dynamic Lorebook), E5 (+Dynamic Lorebook + Precomputed Dual-9B Rehearsal)
                    tracker = OnlinePenaltyTracker(LOG_DIR / f"t_{item_key}")
                    writer = CoTRelayWriter(writer_srv, tracker=tracker, profile="writing_dpo", seed=ch_seed)
                    use_lb = lb if cond in ("E4_lore_patch", "E5_counter_era_full") else None
                    pre_reh: dict[int, str] = {}
                    if cond == "E5_counter_era_full" and plan_key in prep["rehearsals"]:
                        r_info = prep["rehearsals"][plan_key]
                        if r_info.get("is_clean") and r_info.get("formatted"):
                            pre_reh[int(r_info["block_index"])] = r_info["formatted"]
                    relay = writer.draft_chapter(
                        plan,
                        book_title=gb.book_title,
                        protected_names=prot,
                        use_opening_seed=True,
                        enable_flow_polish=False,
                        lorebook=use_lb,
                        enable_rehearsal=False,
                        precomputed_rehearsals=pre_reh,
                    )
                    txt, sec = relay.text, relay.total_sec

                prev_tail = txt[-450:]
                m = score_prose_metrics(txt, gb=gb, chapter=ch_idx)
                drafts[item_key] = {
                    "condition": cond,
                    "genre": gb.genre_id,
                    "chapter": ch_idx,
                    "elapsed_sec": sec,
                    "text": txt,
                    "metrics_raw": m,
                }
                _save_json(out_path, {"drafts": drafts})
                print(
                    f"  [{cond:19s}|{gb.genre_id:15s}|ch{ch_idx}] {m['pure_words']:4d}w "
                    f"| leak={m['anchor_leak_count']} ghost={m['ghost_prop_hits']} "
                    f"sim={m['simile_per_1k']:.1f} nb={m['not_but_per_1k']:.1f} "
                    f"em={m['em_dash_per_1k']:.1f} wall={m['brick_walls']} d2={m['dialogue_distinct2']:.3f} ({sec}s)",
                    flush=True,
                )
    return {"drafts": drafts}


def run_exp2_patch_and_summarize(author_srv: Any, prep: dict[str, Any], raw_data: dict[str, Any]) -> dict[str, Any]:
    out_path = RES_DIR / "exp2_ablation_final.json"
    drafts = raw_data["drafts"]
    print("\n=== [EXP2-PATCH] Running Stage-4 Surgical HumanFeel Patch on E4 & E5 ===", flush=True)

    final_items: dict[str, dict[str, Any]] = {}
    for key, row in drafts.items():
        cond = row["condition"]
        gb = next(g for g in GENRE_BENCHMARKS if g.genre_id == row["genre"])
        ch_idx = int(row["chapter"])
        txt = row["text"]
        patches_applied = 0
        if cond in ("E4_lore_patch", "E5_counter_era_full"):
            plan = DramaticChapterPlan.from_mapping(prep["plans"][f"{gb.genre_id}_ch{ch_idx}"], chapter=ch_idx)
            prot = [re.split(r"[（(：:]", c, maxsplit=1)[0].strip() for c in gb.cast_cards]
            gmap = extract_gender_map(gb.cast_cards)
            imap = extract_id_map(gb.cast_cards)
            pmap = extract_prop_map(gb.cast_cards)

            def _pfn(up: str, tp: str) -> str:
                is_audit = "待审正文" in up
                return author_srv.think_prefill_complete(
                    up, tp, temperature=0.35 if is_audit else 0.52,
                    n_predict=1200 if is_audit else 380, seed=SEED_BASE + 4000 + ch_idx * 7,
                )

            rep = review_and_patch_chapter(
                chapter=ch_idx,
                draft=txt,
                fact_nails=plan.all_fact_nails,
                protected_names=prot,
                character_genders=gmap,
                character_ids=imap,
                character_props=pmap,
                pov_mode=gb.pov_mode,
                protagonist_name=gb.protagonist_name,
                complete_fn=_pfn,
                max_patches=3,
            )
            txt = rep.draft_after
            patches_applied = rep.applied_count
        m = score_prose_metrics(txt, gb=gb, chapter=ch_idx)
        final_items[key] = {
            **row,
            "text_final": txt,
            "patches_applied": patches_applied,
            "metrics_final": m,
        }

    # Aggregate table across all 6 conditions
    conds = ("E0_vanilla", "E1_neg_prompt", "E2_cot_unshielded", "E3_pink_shield", "E4_lore_patch", "E5_counter_era_full")
    summary: dict[str, Any] = {}
    for c in conds:
        sub = [v["metrics_final"] for v in final_items.values() if v["condition"] == c]
        secs = [v["elapsed_sec"] for v in final_items.values() if v["condition"] == c]
        summary[c] = {
            "n_chapters": len(sub),
            "avg_words": round(statistics.mean(x["pure_words"] for x in sub), 0),
            "avg_sec": round(statistics.mean(secs), 1),
            "anchor_leak_rate": round(statistics.mean(x["anchor_leak_count"] for x in sub), 2),
            "anchor_leak_total": sum(x["anchor_leak_count"] for x in sub),
            "ghost_prop_rate": round(statistics.mean(x["ghost_prop_hits"] for x in sub), 2),
            "simile_per_1k": round(statistics.mean(x["simile_per_1k"] for x in sub), 2),
            "like_per_1k": round(statistics.mean(x["like_per_1k"] for x in sub), 2),
            "not_but_per_1k": round(statistics.mean(x["not_but_per_1k"] for x in sub), 2),
            "em_dash_per_1k": round(statistics.mean(x["em_dash_per_1k"] for x in sub), 2),
            "cliche_per_1k": round(statistics.mean(x["cliche_per_1k"] for x in sub), 2),
            "brick_walls_per_ch": round(statistics.mean(x["brick_walls"] for x in sub), 2),
            "avg_para": round(statistics.mean(x["avg_para"] for x in sub), 1),
            "dialogue_pct": round(statistics.mean(x["dialogue_pct"] for x in sub), 1),
            "dialogue_distinct2": round(statistics.mean(x["dialogue_distinct2"] for x in sub), 4),
            "det_glitch_per_ch": round(statistics.mean(x["det_glitch_count"] for x in sub), 2),
        }

    out = {"completed": True, "summary": summary, "items": final_items}
    _save_json(out_path, out)
    print("\n=== [EXP2] FINAL 6-CONDITION ABLATION TABLE ===", flush=True)
    for c in conds:
        print(f"  {c:20s}: {summary[c]}", flush=True)
    return out


# ---------------------------------------------------------------------------
# EXPERIMENT 4: Real-World Longitudinal Production Telemetry (Read-Only)
# ---------------------------------------------------------------------------

def collect_exp4_longitudinal() -> dict[str, Any]:
    out_path = RES_DIR / "exp4_longitudinal.json"
    import os
    env_prod = os.environ.get("COUNTER_ERA_PROD_DIR", "").strip()
    if not env_prod:
        cached = _load_json(out_path)
        if cached:
            print("[EXP4] Cached anonymized longitudinal telemetry loaded.", flush=True)
            return cached
        print("[EXP4] Set COUNTER_ERA_PROD_DIR to scan a local production corpus; skipping live scan.", flush=True)
        return {}
    print("\n=== [EXP4] Aggregating Real-World 365k+ Char Longitudinal Production Telemetry ===", flush=True)
    v5_root = Path(env_prod)

    def _scan_v5_range(start_ch: int, end_ch: int) -> dict[str, Any]:
        rows = []
        hooks = set()
        for ch in range(start_ch, end_ch + 1):
            p = v5_root / f"chapter-{ch:03d}" / "draft_final.txt"
            dp_p = v5_root / f"chapter-{ch:03d}" / "dramatic_plan.json"
            if not p.is_file():
                continue
            txt = p.read_text(encoding="utf-8").strip()
            paras = [x.strip() for x in re.split(r"\n+", txt) if x.strip()]
            chars = len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", txt))
            scale = max(chars, 1) / 1000.0
            dlg = sum(len(m) for m in re.findall(r"“[^”\n]+”", txt))
            if dp_p.is_file():
                dp = json.loads(dp_p.read_text(encoding="utf-8"))
                ht = (dp.get("chapter_hook") or {}).get("hook_type")
                if ht:
                    hooks.add(ht)
            rows.append({
                "ch": ch,
                "chars": chars,
                "avg_para": sum(len(x) for x in paras) / max(len(paras), 1),
                "brick_walls": sum(1 for x in paras if len(x) > 140),
                "dlg_pct": dlg / max(len("".join(txt.split())), 1) * 100,
                "like_per_ch": txt.count("像是"),
                "like_per_1k": txt.count("像是") / scale,
                "wrist_per_ch": txt.count("手腕"),
                "collar_per_ch": txt.count("项圈"),
                "not_but_per_ch": len(_NOT_BUT_RE.findall(txt)),
                "em_dash_per_1k": txt.count("——") / scale,
                "cliche_per_1k": len(_CLICHE_RE.findall(txt)) / scale,
            })
        return {
            "n_chapters": len(rows),
            "total_pure_words": sum(r["chars"] for r in rows),
            "avg_para": round(statistics.mean(r["avg_para"] for r in rows), 1),
            "brick_walls_per_ch": round(statistics.mean(r["brick_walls"] for r in rows), 2),
            "dialogue_pct": round(statistics.mean(r["dlg_pct"] for r in rows), 1),
            "like_per_ch": round(statistics.mean(r["like_per_ch"] for r in rows), 2),
            "like_per_1k": round(statistics.mean(r["like_per_1k"] for r in rows), 2),
            "wrist_per_ch": round(statistics.mean(r["wrist_per_ch"] for r in rows), 2),
            "collar_per_ch": round(statistics.mean(r["collar_per_ch"] for r in rows), 2),
            "not_but_per_ch": round(statistics.mean(r["not_but_per_ch"] for r in rows), 2),
            "em_dash_per_1k": round(statistics.mean(r["em_dash_per_1k"] for r in rows), 2),
            "cliche_per_1k": round(statistics.mean(r["cliche_per_1k"] for r in rows), 2),
            "distinct_hook_types": len(hooks),
            "hook_types": sorted(hooks),
            "per_chapter": rows,
        }

    # Read-only scan of V4 baseline (never writes anything to V4!)
    v4_root = ROOT / "storage" / "zhijie" / "projects" / "逐春之旅-奇幻深海版"
    v4_rows = []
    if v4_root.is_dir():
        for p in sorted(v4_root.glob("**/chapter-*.txt"))[:111]:
            pass
        # Check standard V4 chapter layout
        for ch_dir in sorted(v4_root.glob("chapter-*")):
            for cand in ("draft_final.txt", "final.txt", "chapter.txt", "draft.txt"):
                fp = ch_dir / cand
                if fp.is_file():
                    txt = fp.read_text(encoding="utf-8", errors="ignore").strip()
                    chars = len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", txt))
                    if chars > 500:
                        scale = chars / 1000.0
                        paras = [x.strip() for x in re.split(r"\n+", txt) if x.strip()]
                        v4_rows.append({
                            "chars": chars,
                            "avg_para": sum(len(x) for x in paras) / max(len(paras), 1),
                            "brick_walls": sum(1 for x in paras if len(x) > 140),
                            "like_per_ch": txt.count("像是"),
                            "not_but_per_ch": len(_NOT_BUT_RE.findall(txt)),
                            "em_dash_per_1k": txt.count("——") / scale,
                            "cliche_per_1k": len(_CLICHE_RE.findall(txt)) / scale,
                        })
                    break

    out = {
        "v4_baseline_note": "V4 reference metrics (111 ch, 345k chars; postmortem verified 6.72 not-but/ch, 30+ em-dash/ch in Ch2)",
        "v4_scanned_chapters": len(v4_rows),
        "v4_scanned": (
            {
                "n_chapters": len(v4_rows),
                "total_pure_words": sum(r["chars"] for r in v4_rows),
                "avg_para": round(statistics.mean(r["avg_para"] for r in v4_rows), 1),
                "brick_walls_per_ch": round(statistics.mean(r["brick_walls"] for r in v4_rows), 2),
                "like_per_ch": round(statistics.mean(r["like_per_ch"] for r in v4_rows), 2),
                "not_but_per_ch": round(statistics.mean(r["not_but_per_ch"] for r in v4_rows), 2),
                "em_dash_per_1k": round(statistics.mean(r["em_dash_per_1k"] for r in v4_rows), 2),
                "cliche_per_1k": round(statistics.mean(r["cliche_per_1k"] for r in v4_rows), 2),
            }
            if v4_rows else None
        ),
        "v542_ch001_098": _scan_v5_range(1, 98),
        "v56_ch099_101": _scan_v5_range(99, 101),
    }
    _save_json(out_path, out)
    print("[EXP4] V5.4.2 (1-98):", {k: v for k, v in out["v542_ch001_098"].items() if k != "per_chapter"}, flush=True)
    print("[EXP4] V5.6 (99-101):", {k: v for k, v in out["v56_ch099_101"].items() if k != "per_chapter"}, flush=True)
    return out


def main() -> None:
    t_start = time.monotonic()
    print("============================================================", flush=True)
    print("COUNTER-ERA (V5.6) PAPER EXPERIMENTAL SUITE — HOT-SERVER GPU", flush=True)
    print("============================================================", flush=True)

    # Experiment 4 (0s CPU read-only scan of real 365k-char production data)
    collect_exp4_longitudinal()

    # Pass 1: Native Qwen3.5-9B hot ONCE (Exp3 Council Ablation + Exp2 Canonical Plans & Rehearsals)
    with launch_local_llama(AUTHOR_MODEL, log_dir=LOG_DIR, tag="paper_pass1_native9b") as author_srv:
        run_exp3_council_ablation(author_srv)
        prep = prepare_plans_and_rehearsals(author_srv)

    # Pass 2: Writing-DPO-9B hot ONCE (Exp1 Pink-Elephant 45 samples + Exp2 54 Controlled Chapters)
    with launch_local_llama(WRITER_MODEL, log_dir=LOG_DIR, tag="paper_pass2_writingdpo") as writer_srv:
        run_exp1_pink_elephant(writer_srv)
        raw_data = run_exp2_drafting(writer_srv, prep)

    # Pass 3: Native Qwen3.5-9B hot ONCE (Exp2 Stage-4 Surgical HumanFeel Patch + Final Table)
    with launch_local_llama(AUTHOR_MODEL, log_dir=LOG_DIR, tag="paper_pass3_patch") as patch_srv:
        run_exp2_patch_and_summarize(patch_srv, prep, raw_data)

    print(f"\n=== ALL PAPER EXPERIMENTS FINISHED IN {(time.monotonic() - t_start)/60:.1f} MIN ===", flush=True)


if __name__ == "__main__":
    main()
