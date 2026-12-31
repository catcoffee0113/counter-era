"""Online adaptive style-penalty, real-human KV-anchor, and playful-reward loop for original fiction.

This module operates strictly on the original-fiction writer path and never touches
frozen continuation pipelines. It eliminates the "pink elephant" negative-ban prompt
problem by moving cliché suppression to ``llama-server``'s native decoding layer
(``DRY`` + ``XTC`` + dynamic per-chapter ``logit_bias`` via ``/tokenize``) while
conditioning prose rhythm on KV-cached multi-turn real-human breezy chapters.
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any, Callable, Mapping, Sequence


PROFILES_DIR = Path(__file__).resolve().parent.parent / "profiles"
DEFAULT_HUMAN_ANCHOR_PATH = PROFILES_DIR / "original_human_anchors_v1.json"

# Soft-bounded online penalty catalog for common AI web-novel clichés ("鱼八股").
# Weights stay strictly bounded in [-4.5, 0.0] (never -inf) so normal prose never stalls.
CLICHE_PENALTY_CATALOG: dict[str, dict[str, float]] = {
    "弧度": {"budget": 0, "eta": 2.0, "init": -2.2, "floor": -2.2},
    "喉结": {"budget": 0, "eta": 2.5, "init": -3.0, "floor": -3.0},
    "指腹": {"budget": 0, "eta": 2.0, "init": -2.0, "floor": -1.5},
    "指节": {"budget": 0, "eta": 2.0, "init": -1.8, "floor": -1.2},
    "指尖": {"budget": 1, "eta": 1.2, "init": -0.8, "floor": -0.6},
    "仿佛": {"budget": 1, "eta": 1.5, "init": -1.2, "floor": -0.8},
    "宛如": {"budget": 0, "eta": 2.0, "init": -1.8, "floor": -1.2},
    "如同": {"budget": 0, "eta": 1.8, "init": -1.5, "floor": -1.0},
    "倒像": {"budget": 0, "eta": 2.2, "init": -1.8, "floor": -1.6},
    "冷笑": {"budget": 0, "eta": 1.8, "init": -1.5, "floor": -1.0},
    "凝固": {"budget": 0, "eta": 1.8, "init": -1.2, "floor": -0.8},
    "嘴角": {"budget": 1, "eta": 1.2, "init": -0.8, "floor": -0.6},
    "死灰": {"budget": 0, "eta": 2.0, "init": -1.5, "floor": -1.0},
    "血丝": {"budget": 0, "eta": 2.0, "init": -1.5, "floor": -1.0},
    "瞳孔": {"budget": 0, "eta": 2.0, "init": -1.5, "floor": -1.0},
    "僵硬": {"budget": 1, "eta": 1.5, "init": -1.0, "floor": -0.6},
    "腥气": {"budget": 1, "eta": 1.5, "init": -1.0, "floor": -0.6},
    "像是": {"budget": 2, "eta": 1.0, "init": -1.6, "floor": -1.4},
    "而是": {"budget": 2, "eta": 1.0, "init": -1.4, "floor": -1.0},
    "不是": {"budget": 3, "eta": 0.35, "init": -0.7, "floor": -0.7, "cap": -1.8},
    "反倒": {"budget": 1, "eta": 1.2, "init": -1.2, "floor": -0.8},
    "似的": {"budget": 1, "eta": 1.4, "init": -1.5, "floor": -1.0},
    "——": {"budget": 4, "eta": 0.45, "init": -0.65, "floor": -0.45},
    "成交": {"budget": 1, "eta": 1.1, "init": -0.8, "floor": -0.5},
}

# High-frequency Chinese function characters that MUST NEVER be penalized if a multi-char
# phrase splits into single-char sub-tokens (e.g., "顿了顿" -> ["顿","了","顿"] would harm "了").
_UNSAFE_SINGLE_CHAR_TOKENS: frozenset[str] = frozenset(
    "了的地得是不在有就都也还这那我你他她它一个着过人来去上下中出说看听要会能可以和与跟把被让给向从到对为但可，。！？；：、“”‘’「」『』（）"
)

# Strong decode-layer shield (-6.0) preventing CC0 clean-room reference-anchor proper
# nouns from bleeding into ANY novel without mentioning them in the prompt.
ANCHOR_PROPER_NOUN_SHIELD: tuple[str, ...] = (
    "阿满", "周婶", "老梁", "陈皮糖", "青瓷缸", "修鞋摊", "梧桐巷",
    "黄铜秤", "绿胶鞋", "搪瓷盆", "账本夹", "豆浆摊", "煤球炉", "三轮车",
    "旧电扇", "油纸伞", "算盘珠", "薄荷糖", "红漆凳", "铁皮箱",
)

# Optional modern/sci-fi office & equipment shield applied ONLY for low-tech fantasy
# works (skipped automatically when allows_modern_science() is True).
MODERN_OFFICE_SHIELD: tuple[str, ...] = (
    "泡面", "报警", "办公室", "监控", "空调", "模拟系统", "医院",
    "电源", "培养箱", "培养基", "培养皿", "定时炸弹", "数据流", "屏幕", "百分比",
    "反应堆", "手机", "电脑", "苏打水", "签合同", "遗照", "备用硬盘", "硬盘",
    "骨传导", "数据库", "像素点", "显示器", "广告屏", "打电话", "暂停键",
    "迪斯科", "静音模式", "演唱会", "拆弹", "博物馆", "华尔兹", "毕业生", "睡美人", "香水",
    "电闸", "雷达", "黑板", "扩音器", "机械臂", "自动化终端",
    "指纹", "感应器", "录音", "臭氧", "亮起红灯",
    "牛仔裤", "热成像", "节能模式", "咖啡",
    "草莓味", "辣椒酱", "易拉罐", "垃圾桶",
    "赫兹", "逃生舱", "搅拌机", "静电波", "主节点", "离心机",
    "水泥", "手术刀", "蒸汽机",
)

# Combined legacy alias kept for backwards compatibility with callers/tests.
ANCHOR_AND_MODERN_SHIELD: tuple[str, ...] = ANCHOR_PROPER_NOUN_SHIELD + MODERN_OFFICE_SHIELD

_SCIFI_MODERN_ALLOW_RE = re.compile(
    r"科幻|硬科幻|硬核科幻|三体|行星工程|星际|太空|近现代|近未来|科考站|轨道电梯|"
    r"热力学|生物工程|频谱仪|声呐|光谱分析|气象雷达|允许现代|允许科学|恒温带"
)


def allows_modern_science(source: Any) -> bool:
    """Return True when a book brief/foundation/world explicitly embraces sci-fi or modern science."""
    if source is None:
        return False
    if isinstance(source, str):
        blob = source
    elif isinstance(source, Mapping):
        try:
            blob = json.dumps(source, ensure_ascii=False)
        except Exception:
            blob = str(source)
    else:
        blob = str(source)
    return bool(_SCIFI_MODERN_ALLOW_RE.search(blob))

# Common Chinese discourse/body/action terms excluded from automatic motif-fatigue tracking
# so sliding-window motif cooling targets only overused domain nouns/props/sensory words.
_MOTIF_STOPWORDS: frozenset[str] = frozenset({
    "什么", "怎么", "没有", "不是", "自己", "我们", "你们", "他们", "她们", "它们",
    "这个", "那个", "这些", "那些", "一下", "一点", "一样", "一直", "一边", "一起",
    "已经", "还是", "可以", "应该", "不能", "不会", "不想", "不要", "知道", "觉得",
    "时候", "现在", "刚才", "以前", "以后", "今天", "今晚", "明天", "昨天", "片刻",
    "突然", "忽然", "慢慢", "轻轻", "缓缓", "立刻", "马上", "终于", "其实", "果然",
    "只是", "因为", "所以", "如果", "虽然", "但是", "不过", "然而", "而且", "或者",
    "声音", "眼睛", "手里", "手中", "掌心", "脚下", "脚边", "空气", "风里", "远处",
    "眼前", "身后", "身旁", "旁边", "面前", "头顶", "底下", "里头", "外头", "里面",
    "地方", "东西", "事情", "问题", "办法", "机会", "样子", "感觉", "味道", "气息",
    "看见", "听见", "说话", "开口", "回头", "转身", "点头", "摇头", "抬头", "低头",
    "笑着", "笑声", "皱眉", "站起", "蹲下", "伸手", "抬手", "脚步", "眼神", "脸色",
    "呼吸", "心里", "嘴里", "耳边", "脸上", "肩头", "手腕", "手指", "指尖", "嘴角",
    "两人", "两个人", "两个", "三个", "几个", "一只", "一个", "一道", "一片", "一声",
    "咱们", "人家", "家伙", "丫头", "姑娘", "女人", "男人", "老头", "小孩", "家伙们",
    "出来", "进来", "下去", "上去", "回来", "回去", "过去", "过来", "起来", "下来",
    "玩意儿", "下次", "上次", "这次", "屏幕", "屏幕上", "金属", "边缘", "通道", "门口",
    "窗口", "地板", "墙壁", "走廊", "房间", "光线", "灯光", "玻璃", "外壳", "按钮",
    "数据", "信号", "频率", "曲线", "温度", "读数", "系统", "仪器", "设备", "终端",
    "旋梯", "机库", "穹顶", "峡谷", "前哨", "站区", "外勤", "样本", "报告", "记录",
})


def extract_worldbook_core_terms(book_foundation: Mapping[str, Any] | None) -> list[str]:
    """Extract canonical worldbook nouns (species, core tech, geography) that motif-cooling must NEVER suppress."""
    if not isinstance(book_foundation, Mapping):
        return []
    blobs: list[str] = []
    wf = book_foundation.get("world_foundation")
    if isinstance(wf, Mapping):
        for v in wf.values():
            blobs.append(str(v or ""))
    for m in (book_foundation.get("core_mechanisms") or ()):
        if isinstance(m, Mapping):
            blobs.append(str(m.get("definition", "")) + " " + str(m.get("operation", "")))
    reg = book_foundation.get("opening_region")
    if isinstance(reg, Mapping):
        blobs.append(str(reg.get("name", "")) + " " + " ".join(str(x) for x in (reg.get("routes") or ())))
    for pl in (book_foundation.get("protagonist_links") or ()):
        if isinstance(pl, Mapping):
            blobs.append(str(pl.get("resources", "")) + " " + str(pl.get("position", "")))
    for r in (book_foundation.get("world_rules") or ())[:16]:
        blobs.append(str(r or ""))
    corpus = " ".join(blobs)
    if not corpus.strip():
        return []
    # Collect repeated/salient domain nouns (2-6 CJK chars) from the worldbook itself
    counts: dict[str, int] = {}
    for seg in re.findall(r"[\u4e00-\u9fff]{2,8}", corpus):
        if seg not in _MOTIF_STOPWORDS and not any(ch in "的一了是在不就有这那你我他她它着过得地和与跟把被让给向从到往对" for ch in seg):
            if 2 <= len(seg) <= 6:
                counts[seg] = counts.get(seg, 0) + 1
            for n in (2, 3, 4):
                if len(seg) > n:
                    for i in range(0, len(seg) - n + 1):
                        sub = seg[i : i + n]
                        if sub not in _MOTIF_STOPWORDS and not any(ch in "的一了是在不就有这那你我他她它着过得地和与跟把被让给向从到往对" for ch in sub):
                            counts[sub] = counts.get(sub, 0) + 1
    # Keep terms explicitly appearing >=2 times in the worldbook (canonical nouns like 孢子云/恒温带/热通量/相位阵列/校准仪/调节器/次声波/极光带/游春兽)
    core = [t for t, c in sorted(counts.items(), key=lambda kv: (-kv[1], -len(kv[0]), kv[0])) if c >= 2]
    return core[:48]


def extract_chapter_motifs(text: str, *, min_count: int = 2, max_terms: int = 42) -> list[str]:
    """Extract repeated 2-4 CJK-character domain motifs from a single chapter (book-agnostic)."""
    raw = str(text or "")
    if not raw:
        return []
    counts: dict[str, int] = {}
    # Split on punctuation/whitespace so n-grams never cross clause boundaries.
    for seg in re.findall(r"[\u4e00-\u9fff]{2,}", raw):
        seg_len = len(seg)
        for n in (2, 3, 4):
            if seg_len < n:
                continue
            for i in range(0, seg_len - n + 1):
                tok = seg[i : i + n]
                if tok in _MOTIF_STOPWORDS:
                    continue
                if any(ch in "的一了是在不就有这那你我他她它着过得地和与跟把被让给向从到往对" for ch in tok):
                    continue
                counts[tok] = counts.get(tok, 0) + 1
    # Keep frequent concrete terms, pruning shorter substrings dominated by a longer motif.
    frequent = [(tok, cnt) for tok, cnt in counts.items() if cnt >= min_count]
    frequent.sort(key=lambda item: (-len(item[0]), -item[1], item[0]))
    selected: list[tuple[str, int]] = []
    for tok, cnt in frequent:
        if any(tok in longer and cnt <= lcnt + 1 for longer, lcnt in selected):
            continue
        selected.append((tok, cnt))
    selected.sort(key=lambda item: (-item[1], -len(item[0]), item[0]))
    return [tok for tok, _ in selected[:max_terms]]

CLICHE_METRIC_PATTERNS: dict[str, str] = {
    "像有人_像谁": r"像(?:是)?(?:有人|谁|被|什么)",
    "不是_而是_倒像": r"(?:不是|不像|不似)[^。！？\n]{1,22}(?:而是|倒像|倒是|，是|是)",
    "嘴角_弧度": r"嘴角.{0,6}(?:弧度|扯|勾|撇)",
    "喉结": r"喉结",
    "指尖_指腹_指节": r"指尖|指腹|指节",
    "明喻总计": r"像|仿佛|宛如|如同|好似|似的",
    "解释性破折号": r"——",
    "顿了顿": r"顿了顿",
    "成交": r"成交",
    "声音压低_软了_发紧": r"声音(?:压得极低|压得很低|压低|软了|轻了|发紧)",
}

_NOT_BUT_FULL_RE = re.compile(r"(?:不是|不像|不似)[^。！？\n]{1,25}(?:而是|倒像|倒是|，是|,是)")
_CROSS_SENT_NOT_BUT_RE = re.compile(
    r"(?:不是|不像|那不是|这不是)[^。！？\n]{1,28}[。！？]\s*(?:而是|是|那是|这是)"
)
_EXPLANATORY_DASH_RE = re.compile(r"——")
_PET_PHRASE_RE = re.compile(r"顿了顿|成交|沉默了(?:半秒|一会儿|片刻|几秒|许久|一会)|声音(?:压得极低|压得很低|压低|软了|轻了|发紧)")
_ESSAY_CLICHE_RE = re.compile(
    r"静得只剩|嗡嗡声|眉头拧成|眉头紧锁|猛地抬头|惊慌失措|与此同时|交织成|"
    r"嘴角勾起|空气仿佛凝固|瞳孔骤缩|深吸了一口气|不由得|心中暗道|寒气顺着脊椎|乱成了一锅粥|炸开一片乱麻"
)


def find_severe_ai_paragraphs(
    text: str,
    *,
    max_paragraphs: int = 2,
) -> list[dict[str, Any]]:
    """Locate the worst 1–2 paragraphs with concentrated AI structural tics for targeted micro-edit.

    Preserves natural isolated first uses; only flags paragraphs where multiple
    '不是…是…' reversals, explanatory '——' dashes, or pet-phrase stacks cluster together.
    """
    if not text:
        return []
    total_not_but = len(_NOT_BUT_FULL_RE.findall(text))
    total_dashes = len(_EXPLANATORY_DASH_RE.findall(text))
    if total_not_but < 5 and total_dashes < 10:
        return []
    scored: list[tuple[int, int, dict[str, Any]]] = []
    for idx, para in enumerate(text.split("\n")):
        p = para.strip()
        if len(p) < 25:
            continue
        nb = len(_NOT_BUT_FULL_RE.findall(p))
        em = len(_EXPLANATORY_DASH_RE.findall(p))
        pet = len(_PET_PHRASE_RE.findall(p))
        severity = nb * 3 + (em * 2 if em >= 2 else 0) + pet * 2
        if nb >= 2 or em >= 3 or (nb >= 1 and em >= 2) or (nb + pet >= 3):
            scored.append((
                severity,
                idx,
                {
                    "code": "ai_style_cluster",
                    "paragraph_index": idx,
                    "not_but": nb,
                    "em_dash": em,
                    "pet_phrases": pet,
                    "excerpt": p[:90],
                },
            ))
    scored.sort(key=lambda x: (-x[0], x[1]))
    return [item[2] for item in scored[:max_paragraphs]]

# PG-13 playful banter, cheeky teasing, close-quarters warmth & fluster signals
# that break stiff AI formality and bring consenting adult leads to life.
PLAYFUL_FLIRT_RE = re.compile(
    r"耳根|耳朵红|耳尖|脸红|发烫|领口|锁骨|后腰|细腰|腰侧|贴近|耳边|打趣|"
    r"占便宜|害羞|羞恼|调侃|嘴硬|起哄|误会|心跳|滚烫|笑嘻嘻|揽住|凑近|瞪了|嗔|逗"
)

ORIGINAL_SAMPLING_DEFAULTS: dict[str, Any] = {
    "temperature": 0.68,
    "top_p": 0.88,
    "min_p": 0.06,
    "repeat_penalty": 1.05,
    "dry_multiplier": 0.82,
    "dry_base": 1.75,
    "dry_allowed_length": 3,
    "dry_penalty_last_n": 4096,
    # Keep XTC disabled (0.0): non-zero XTC excludes the top-1 character name or
    # pronoun token whenever a runner-up name exceeds xtc_threshold, causing random
    # character/pronoun swaps. DRY + real-human KV anchors + online logit_bias handle
    # cliché suppression cleanly without sabotaging entity fidelity.
    "xtc_probability": 0.0,
    "xtc_threshold": 0.10,
}


def _clean_word_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", text or ""))


def load_human_anchor_turns(project_path: Path | None = None) -> list[dict[str, str]]:
    """Load multi-turn real-human breezy prose turns for KV-cached style conditioning."""
    anchor_path = DEFAULT_HUMAN_ANCHOR_PATH
    if project_path is not None:
        pfile = Path(project_path) / "project.json"
        if pfile.is_file():
            try:
                custom = str(json.loads(pfile.read_text(encoding="utf-8-sig")).get("human_anchor_file", "")).strip()
                if custom and Path(custom).is_file():
                    anchor_path = Path(custom)
            except Exception:
                pass
    if not anchor_path.is_file():
        return []
    try:
        data = json.loads(anchor_path.read_text(encoding="utf-8-sig"))
    except Exception:
        return []
    turns: list[dict[str, str]] = []
    for item in data.get("turns", ()):
        if not isinstance(item, Mapping):
            continue
        u = str(item.get("user", "")).strip()
        a = str(item.get("assistant", "")).strip()
        if u and a:
            turns.append({"role": "user", "content": u})
            turns.append({"role": "assistant", "content": a})
    return turns


_ROLE_TITLE_SUFFIX_RE = re.compile(
    r"(?:监察员|审计员|巡检员|技术员|研究员|操作员|观测员|维修工|工程师|负责人|副主任|主任|主管|队长|站长|班长|科长|处长|执事|长老|大人|博士|教授|同志|先生|女士|小姐)$"
)


def normalize_retired_name(raw_name: str) -> str:
    """Strip parenthetical notes and trailing job titles from retired NPC names (e.g. '高明监察员' -> '高明')."""
    base = re.split(r"[（(]", str(raw_name or ""), maxsplit=1)[0].strip()
    if not base:
        return ""
    stripped = _ROLE_TITLE_SUFFIX_RE.sub("", base).strip()
    return stripped if len(stripped) >= 2 else base


def matches_retired_npc(cid: str, label: str, retired_entries: Sequence[str]) -> bool:
    """Match a character id/label against volume retired_npcs even when annotations or job titles were appended."""
    if not retired_entries:
        return False
    cid_clean = re.split(r"[（(]", str(cid or ""), maxsplit=1)[0].strip()
    lbl_clean = re.split(r"[（(]", str(label or ""), maxsplit=1)[0].strip()
    for raw in retired_entries:
        r_raw = re.split(r"[（(]", str(raw or ""), maxsplit=1)[0].strip()
        r_norm = normalize_retired_name(raw)
        for cand in (r_raw, r_norm):
            if not cand:
                continue
            if cid_clean == cand or lbl_clean == cand:
                return True
            if len(lbl_clean) >= 2 and (cand.startswith(lbl_clean) and len(cand) <= len(lbl_clean) + 4):
                return True
    return False


def normalize_cooldown_terms(raw_terms: Sequence[str]) -> list[str]:
    """Extract clean bare cooling tokens from volume motif_cooldown entries with parenthetical notes or slashes."""
    out: list[str] = []
    seen: set[str] = set()
    for item in raw_terms or ():
        head = re.split(r"[（(：:→]", str(item or ""), maxsplit=1)[0].strip()
        head = re.sub(r"等(?:手动|常规|旧|常见)?(?:工具|设备|仪器|道具|物品|词汇|词)$", "", head).strip()
        if not head:
            continue
        for part in re.split(r"[/／、,，;；|]+", head):
            tok = part.strip("「」『』“”\"'‘’ ")
            if len(tok) >= 2 and tok not in seen:
                seen.add(tok)
                out.append(tok)
    return out


class OnlinePenaltyTracker:
    """Per-book online adaptive penalty weights, playful-reward scorer, and DPO pair collector."""

    def __init__(self, root: Path, *, min_weight: float = -4.5, decay: float = 0.85):
        self.root = Path(root)
        self.state_path = self.root / "online_penalty_state.json"
        self.pairs_path = self.root / "style_dpo_pairs.jsonl"
        self.min_weight = float(min_weight)
        self.decay = float(decay)
        self._token_cache: dict[tuple[int, str], list[int]] = {}
        self.state = self._load()

    def _default_state(self) -> dict[str, Any]:
        return {
            "schema_version": 1,
            "weights": {k: float(v["init"]) for k, v in CLICHE_PENALTY_CATALOG.items()},
            "dynamic_phrases": {},
            "motif_window": [],
            "history": [],
        }

    def _load(self) -> dict[str, Any]:
        if self.state_path.is_file():
            try:
                raw = json.loads(self.state_path.read_text(encoding="utf-8-sig"))
                if isinstance(raw, dict) and isinstance(raw.get("weights"), dict):
                    merged = {k: float(v["init"]) for k, v in CLICHE_PENALTY_CATALOG.items()}
                    for k, val in raw["weights"].items():
                        merged[str(k)] = max(self.min_weight, min(0.0, float(val)))
                    raw["weights"] = merged
                    raw.setdefault("dynamic_phrases", {})
                    raw.setdefault("motif_window", [])
                    raw.setdefault("history", [])
                    return raw
            except Exception:
                pass
        return self._default_state()

    def overused_motifs(
        self,
        *,
        window: int = 8,
        min_chapters: int = 4,
        protected: Sequence[str] = (),
    ) -> dict[str, float]:
        """Compute gentle decode-layer cooling bias for domain motifs & running gags overused across recent chapters."""
        rows = [
            r for r in (self.state.get("motif_window") or [])
            if isinstance(r, Mapping) and isinstance(r.get("terms"), (list, tuple))
        ][-max(1, int(window)):]
        if len(rows) < min_chapters:
            return {}
        prot = {str(p).strip() for p in protected if str(p).strip()}
        doc_freq: dict[str, int] = {}
        for row in rows:
            for term in set(str(t).strip() for t in row.get("terms", ()) if str(t).strip()):
                doc_freq[term] = doc_freq.get(term, 0) + 1
        cooled: dict[str, float] = {}
        for term, df in doc_freq.items():
            if df < min_chapters:
                continue
            if any(term in p or p in term for p in prot):
                continue
            if df >= 6:
                cooled[term] = -2.2
            elif df == 5:
                cooled[term] = -1.7
            else:
                cooled[term] = -1.2
        return cooled

    def save(self) -> None:
        import time
        self.root.mkdir(parents=True, exist_ok=True)
        tmp = self.state_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
        for attempt in range(12):
            try:
                tmp.replace(self.state_path)
                return
            except PermissionError:
                if attempt == 11:
                    raise
                time.sleep(min(0.025 * (attempt + 1), 0.15))

    def score_chapter(self, text: str) -> dict[str, Any]:
        """Compute cliché telemetry, playful-flirt reward, and composite human-likeness score."""
        pure = _clean_word_count(text)
        paras = [p.strip() for p in (text or "").splitlines() if p.strip()]
        avg_para = sum(len(p) for p in paras) / max(len(paras), 1)
        dial_chars = sum(len(m.group(0)) for m in re.finditer(r"[“\"「][^”\"」]+[”\"」]", text or ""))
        dial_ratio = dial_chars / max(len(text or ""), 1) * 100.0
        cliches = {k: len(re.findall(pat, text or "")) for k, pat in CLICHE_METRIC_PATTERNS.items()}
        k_units = max(pure / 1000.0, 0.1)
        sim_rate = cliches["明喻总计"] / k_units
        not_but_count = len(_NOT_BUT_FULL_RE.findall(text or ""))
        cross_not_but_count = len(_CROSS_SENT_NOT_BUT_RE.findall(text or ""))
        total_not_but = not_but_count + cross_not_but_count
        not_but_per_1k = round(total_not_but / k_units, 2)
        em_dash_count = len(_EXPLANATORY_DASH_RE.findall(text or ""))
        em_dash_per_1k = round(em_dash_count / k_units, 2)
        pet_count = len(_PET_PHRASE_RE.findall(text or ""))
        pet_per_1k = round(pet_count / k_units, 2)
        essay_cliche_matches = _ESSAY_CLICHE_RE.findall(text or "")
        essay_cliche_count = len(essay_cliche_matches)
        # Count consecutive paragraphs repeating the same AI reversal or explanatory-dash structure
        consecutive_repeats = 0
        prev_flags = (False, False)
        for p in paras:
            has_nb = bool(_NOT_BUT_FULL_RE.search(p) or _CROSS_SENT_NOT_BUT_RE.search(p))
            has_em = len(_EXPLANATORY_DASH_RE.findall(p)) >= 2
            if (has_nb and prev_flags[0]) or (has_em and prev_flags[1]):
                consecutive_repeats += 1
            prev_flags = (has_nb, has_em)
        style_diagnostics: list[str] = []
        if not_but_per_1k > 1.8:
            style_diagnostics.append(f"high_not_but_density:{total_not_but}({not_but_per_1k}/1k)")
        if cross_not_but_count >= 2:
            style_diagnostics.append(f"cross_sentence_not_but:{cross_not_but_count}")
        if em_dash_per_1k > 3.5:
            style_diagnostics.append(f"high_em_dash_density:{em_dash_count}({em_dash_per_1k}/1k)")
        if pet_per_1k > 1.2:
            style_diagnostics.append(f"high_pet_phrase_density:{pet_count}({pet_per_1k}/1k)")
        if essay_cliche_count >= 3:
            style_diagnostics.append(f"essay_cliche_cluster:{essay_cliche_count}")
        if consecutive_repeats >= 3:
            style_diagnostics.append(f"consecutive_structure_repeats:{consecutive_repeats}")
        flirt_hits = len(PLAYFUL_FLIRT_RE.findall(text or ""))
        flirt_reward = min(flirt_hits * 0.40, 6.0)
        rhythm_bonus = (
            1.5 if 40.0 <= avg_para <= 95.0 else
            (-3.0 if avg_para < 30.0 else (0.5 if avg_para <= 115.0 else -1.5))
        )
        dial_bonus = 1.5 if 25.0 <= dial_ratio <= 50.0 else 0.0
        cliche_penalty = (
            max(0.0, sim_rate - 3.5) * 1.4
            + cliches["像有人_像谁"] * 1.2
            + total_not_but * 1.0
            + max(0, em_dash_count - 6) * 0.25
            + essay_cliche_count * 0.8
            + cliches["嘴角_弧度"] * 1.8
            + cliches["喉结"] * 2.0
        )
        score = round(10.0 + flirt_reward + rhythm_bonus + dial_bonus - cliche_penalty, 2)
        return {
            "pure_words": pure,
            "paragraphs": len(paras),
            "avg_para": round(avg_para, 1),
            "dialogue_pct": round(dial_ratio, 1),
            "simile_rate": round(sim_rate, 2),
            "not_but_count": not_but_count,
            "cross_not_but_count": cross_not_but_count,
            "not_but_per_1k": not_but_per_1k,
            "em_dash_count": em_dash_count,
            "em_dash_per_1k": em_dash_per_1k,
            "pet_phrase_count": pet_count,
            "pet_phrase_per_1k": pet_per_1k,
            "essay_cliche_count": essay_cliche_count,
            "essay_cliches": list(dict.fromkeys(essay_cliche_matches)),
            "consecutive_structure_repeats": consecutive_repeats,
            "style_diagnostics": style_diagnostics,
            "cliches": cliches,
            "flirt_hits": flirt_hits,
            "flirt_reward": round(flirt_reward, 2),
            "human_score": score,
        }

    def update_after_chapter(self, chapter: int, text: str) -> dict[str, Any]:
        """Online weight update after chapter commit: punish over-budget clichés, decay clean terms."""
        metrics = self.score_chapter(text)
        weights = dict(self.state["weights"])
        updates: dict[str, str] = {}
        for phrase, cfg in CLICHE_PENALTY_CATALOG.items():
            cnt = (text or "").count(phrase)
            old_w = float(weights.get(phrase, cfg["init"]))
            floor_w = float(cfg.get("floor", 0.0))
            term_min = max(self.min_weight, float(cfg.get("cap", self.min_weight)))
            excess = max(0, cnt - int(cfg["budget"]))
            if excess > 0:
                new_w = max(term_min, round(old_w - float(cfg["eta"]) * excess, 2))
                updates[phrase] = f"cnt={cnt} {old_w}->{new_w}"
            else:
                # Never decay weaker than the non-decaying floor so worst AI clichés
                # (e.g. 喉结 / 弧度) cannot rebound after 10+ clean chapters.
                new_w = min(floor_w, round(old_w * self.decay, 2))
            weights[phrase] = new_w

        # Decay dynamic repeated phrases gently across chapters.
        dyn = {}
        for phrase, val in (self.state.get("dynamic_phrases") or {}).items():
            decayed = round(float(val) * 0.80, 2)
            if decayed <= -0.35:
                dyn[phrase] = decayed
        # Update sliding-window motif tracker (last 12 chapters) for cross-chapter fatigue cooling.
        ch_motifs = extract_chapter_motifs(text)
        mwin = [
            row for row in (self.state.get("motif_window") or [])
            if isinstance(row, Mapping) and int(row.get("chapter", -1)) != int(chapter)
        ]
        mwin.append({"chapter": int(chapter), "terms": ch_motifs})
        self.state["motif_window"] = mwin[-12:]
        self.state["weights"] = weights
        self.state["dynamic_phrases"] = dyn
        entry = {
            "chapter": int(chapter),
            **metrics,
            "updates": updates,
        }
        history = [row for row in (self.state.get("history") or []) if int(row.get("chapter", -1)) != int(chapter)]
        history.append(entry)
        self.state["history"] = history[-60:]
        self.save()

        # Append high-reward committed chapters to style_dpo_pairs.jsonl for future LoRA/Control-Vector training.
        if metrics["pure_words"] >= 2000 and metrics["human_score"] >= 10.5:
            self.record_dpo_sample(
                chapter=chapter,
                kind="positive_chapter",
                chosen=text,
                rejected=None,
                metrics=metrics,
            )
        return entry

    def record_dpo_sample(
        self,
        *,
        chapter: int,
        kind: str,
        chosen: str,
        rejected: str | None,
        metrics: Mapping[str, Any] | None = None,
        reason: str = "",
    ) -> None:
        """Persist preference samples for future offline LoRA / DPO / Control-Vector evolution."""
        self.root.mkdir(parents=True, exist_ok=True)
        row = {
            "chapter": int(chapter),
            "kind": str(kind),
            "reason": str(reason),
            "metrics": dict(metrics or self.score_chapter(chosen)),
            "chosen": str(chosen),
            "rejected": str(rejected) if rejected else None,
        }
        with self.pairs_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")

    def author_feedback_hint(self, *, allow_flirt: bool = True) -> str:
        """Close the online loop to AuthorMind while respecting the current relationship stage."""
        hist = self.state.get("history") or []
        if not hist:
            return ""
        last = hist[-1]
        flirt_hits = int(last.get("flirt_hits", 0) or 0)
        sim_rate = float(last.get("simile_rate", 0.0) or 0.0)
        not_but_cnt = int(last.get("not_but_count", 0) or 0)
        notes: list[str] = []
        if allow_flirt and flirt_hits < 6:
            notes.append(
                f"上一章偏紧绷（轻松调侃与暧昧火花仅 {flirt_hits} 处），本章务必在 5 拍中留出 1 至 2 拍写轻松奇幻烟火、"
                "生动奇观插曲，以及符合当前关系阶段的鲜活嘴硬反差与轻撩互动（健康过审、自然有火花）。"
            )
        elif not allow_flirt and flirt_hits < 3:
            notes.append(
                "上一章偏干涩，本章可在符合当前关系阶段的前提下增加具体生活烟火、利益算计与生动行动反差（严禁超越当前关系阶段强行亲密或起哄）。"
            )
        if sim_rate > 5.0 or not_but_cnt >= 5:
            notes.append(
                "上一章比喻或解释性转折偏密，本章请多安排干脆利落的活人行动、移步换景和直白交锋，减少原地感叹与抽象总结。"
            )
        if not notes:
            return ""
        return "\n【在线风格反馈调节（来自上章实测）】" + " ".join(notes)

    def sampling_params(self) -> dict[str, Any]:
        """Return llama-server DRY + XTC sampling overrides for original prose."""
        return dict(ORIGINAL_SAMPLING_DEFAULTS)

    def make_logit_bias_builder(
        self,
        *,
        protected_names: Sequence[str] = (),
        extra_shield_terms: Sequence[str] = (),
        motif_cooldown_terms: Sequence[str] = (),
        retired_terms: Sequence[str] = (),
        shield_bias: float = -6.0,
        motif_bias: float = -1.8,
        retired_bias: float = -2.5,
        extra_shield_bias: float = -10.0,
        include_modern_shield: bool = True,
        soft_ban_terms: Sequence[str] = (),
        soft_ban_bias: float = -4.5,
    ) -> Callable[[Any], dict[str, float]]:
        """Build a callback ``fn(backend) -> {token_id_str: bias}`` using ``llama-server /tokenize``."""
        protected = {str(n).strip() for n in protected_names if str(n).strip()}
        extra_shield = [str(n).strip() for n in extra_shield_terms if str(n).strip()]
        soft_bans = [str(n).strip() for n in soft_ban_terms if str(n).strip()]
        explicit_cooldown = normalize_cooldown_terms(motif_cooldown_terms)
        retired = []
        for raw_r in (retired_terms or ()):
            r_clean = normalize_retired_name(str(raw_r))
            if r_clean and r_clean not in retired:
                retired.append(r_clean)
        auto_motifs = self.overused_motifs(protected=tuple(protected))

        def _tokenize(backend: Any, phrase: str) -> list[int]:
            key = (id(backend), phrase)
            if key in self._token_cache:
                return self._token_cache[key]
            try:
                res = backend.api("/tokenize", {"content": phrase, "add_special": False}, timeout=20)
                tids = [int(t) for t in res.get("tokens", ()) if isinstance(t, int)]
            except Exception:
                tids = []
            self._token_cache[key] = tids
            return tids

        def _safe_bias_tokens(backend: Any, phrase: str, protected_ids: set[int]) -> list[int]:
            """Return verified token IDs safe to penalize without harming common Chinese function chars."""
            tids = _tokenize(backend, phrase)
            if not tids:
                return []
            if len(tids) == 1:
                return [] if tids[0] in protected_ids else tids
            # Multi-token phrase: NEVER penalize if the phrase contains common Chinese function characters
            # (e.g., "顿了顿" splitting into ["顿","了","顿"] would damage "了" across the whole chapter!).
            if any(ch in _UNSAFE_SINGLE_CHAR_TOKENS for ch in phrase):
                return []
            return [tid for tid in tids if tid not in protected_ids]

        def _builder(backend: Any) -> dict[str, float]:
            protected_ids: set[int] = set()
            for pname in protected:
                for tid in _tokenize(backend, pname):
                    protected_ids.add(tid)
            bias_map: dict[str, float] = {}
            # 1) Online adaptive cliché weights (tokenizer-verified safe tokens only)
            for phrase, w in {**(self.state.get("weights") or {}), **(self.state.get("dynamic_phrases") or {})}.items():
                if w >= -0.05 or any(phrase in p for p in protected):
                    continue
                for tid in _safe_bias_tokens(backend, phrase, protected_ids):
                    k = str(tid)
                    bias_map[k] = round(min(bias_map.get(k, 0.0), float(w)), 2)
            # 2) Cross-world anchor-bleed shield (+ optional modern-office shield for low-tech fantasy)
            shield_pool = ANCHOR_AND_MODERN_SHIELD if include_modern_shield else ANCHOR_PROPER_NOUN_SHIELD
            for phrase in shield_pool:
                if any(phrase in p for p in protected):
                    continue
                tids = _tokenize(backend, phrase)
                targets = tids if len(tids) <= 2 else tids[-2:]
                for tid in targets:
                    if tid in protected_ids:
                        continue
                    k = str(tid)
                    bias_map[k] = round(min(bias_map.get(k, 0.0), float(shield_bias)), 2)
            # 3) Sliding-window overused-motif cooling + volume motif_cooldown (-1.2 to -2.0)
            combined_motifs: dict[str, float] = dict(auto_motifs)
            for mterm in explicit_cooldown:
                combined_motifs[mterm] = min(combined_motifs.get(mterm, 0.0), float(motif_bias))
            for phrase, w in combined_motifs.items():
                if w >= -0.05 or any(phrase in p or p in phrase for p in protected):
                    continue
                tids = _tokenize(backend, phrase)
                targets = tids if len(tids) <= 2 else tids[-2:]
                for tid in targets:
                    if tid in protected_ids:
                        continue
                    k = str(tid)
                    bias_map[k] = round(min(bias_map.get(k, 0.0), float(w)), 2)
            # 4) Soft retired-stage cooling (-2.5) for left-behind locations & shelved NPCs
            for rphrase in retired:
                if any(rphrase in p or p in rphrase for p in protected):
                    continue
                tids = _tokenize(backend, rphrase)
                targets = tids if len(tids) <= 2 else tids[-2:]
                for tid in targets:
                    if tid in protected_ids:
                        continue
                    k = str(tid)
                    bias_map[k] = round(min(bias_map.get(k, 0.0), float(retired_bias)), 2)
            # 5) Hard decode-layer block for unintroduced Ch-1 co-protagonists or targeted micro-edit bans.
            #    Always route through _safe_bias_tokens + punctuation protection so multi-token phrases
            #    can NEVER accidentally penalize commas ('，'), periods ('。'), or function chars ('的/那/这/不/是')!
            punct_ids: set[int] = set(protected_ids)
            for pchar in ("，", "。", "！", "？", "；", "：", "、", "“", "”", "的", "不", "是", "了"):
                for tid in _tokenize(backend, pchar):
                    punct_ids.add(tid)
            for hard_phrase in extra_shield:
                if hard_phrase in protected:
                    continue
                for tid in _safe_bias_tokens(backend, hard_phrase, punct_ids):
                    k = str(tid)
                    bias_map[k] = round(min(bias_map.get(k, 0.0), float(extra_shield_bias)), 2)
            # 6) Stage-gated soft suppression (e.g., single-token whole-word '上次/从前/当年/那回'
            #    ONLY during early stranger/temp-alliance chapters; released automatically once
            #    protagonists reach 'familiar' so long-term partners can reminisce freely).
            for s_phrase in soft_bans:
                if s_phrase in protected:
                    continue
                tids = _tokenize(backend, s_phrase)
                if len(tids) == 1 and tids[0] not in punct_ids:
                    k = str(tids[0])
                    bias_map[k] = round(min(bias_map.get(k, 0.0), float(soft_ban_bias)), 2)
            return bias_map

        return _builder
