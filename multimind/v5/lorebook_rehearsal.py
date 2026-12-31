"""V5.6 Dynamic Lorebook (SillyTavern-inspired) & Asymmetric-Information Actor Rehearsal.

100% local, zero-API-cost, genre-agnostic architecture designed for small models (9B):
1. ``DynamicLorebook``:
   - Replaces static full-cast prompt dumps with keyword-triggered, status-aware entries
     (``active`` | ``retired`` | ``secret``).
   - Injects ONLY entries triggered by the current block's ``present_cast``, ``location``,
     and ``surface_play`` within a tight character budget.
   - Automatically identifies retired/destroyed/decommissioned props (e.g. a broken collar
     pocketed 30 chapters ago) and returns ``retired_cool_terms`` so ``CoTRelayWriter``
     applies mild ``logit_bias`` cooling whenever the retired prop is not explicitly needed,
     curing "ghost prop resurrection" across 100k–1M+ word novels.

2. ``AsymmetricActorRehearsal``:
   - Solves single-pass LLM "symmetric dialogue ping-pong" in emotional/relational scenes.
   - Before drafting a high-tension emotional/relational highlight block, runs 4–6 fast
     alternating blind turns on the ALREADY-LOADED local 9B model:
       * Actor A sees ONLY her own private ``hidden_agenda`` + ``speech_quirk`` + visible lines.
       * Actor B sees ONLY her own private ``hidden_agenda`` + ``speech_quirk`` + visible lines.
   - Neither actor sees the other's hidden motive or inner thoughts, producing genuine
     misreads, defensive pauses, clumsy tenderness, and unscripted emotional friction.
   - Feeds the compact live rehearsal transcript directly into ``CoTRelayWriter`` as the
     scene's dialogue spine (optionally in ``prop_free_mode`` to strip signature-prop crutches).
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import time
from typing import Any, Mapping, Sequence

from .dramatic_plan import DramaticChapterPlan, DramaticSceneBlock, normalize_chinese_quotes


LORE_CATEGORIES = frozenset({"character", "prop", "secret", "location", "rule"})
LORE_STATUSES = frozenset({"active", "retired", "secret"})

_RETIRED_HINT_RE = re.compile(
    r"(?:已断|断掉|断开|已毁|损毁|报废|退休|已退场|拆下|收进兜里|揣进兜|不再佩戴|报废收起|弹开碎裂)"
)
_EMOTIONAL_REHEARSAL_RE = re.compile(
    r"走心|私密|破防|交心|护短|真心|摊牌|旧账|软话|卸下|坦白|沉默|对峙|愧疚|信任|依赖|动容|和解|裂痕|试探|贴贴|告白"
)
_PROP_FREE_RE = re.compile(
    r"脱道具|走心|私密|破防|交心|护短|真心|摊牌|软话|卸下|坦白|愧疚|温柔|安慰|独处"
)


def _clean_str_tuple(raw: Any, *, limit: int = 8) -> tuple[str, ...]:
    if isinstance(raw, str):
        raw = (raw,)
    out: list[str] = []
    for item in raw or ():
        s = str(item or "").strip().strip("'\"")
        if s and s not in out:
            out.append(s)
        if len(out) >= limit:
            break
    return tuple(out)


@dataclass(frozen=True)
class LoreEntry:
    entry_id: str
    title: str
    category: str = "character"
    triggers: tuple[str, ...] = ()
    content: str = ""
    status: str = "active"  # "active" | "retired" | "secret"
    owner: str = ""
    hidden_agenda: str = ""
    speech_quirk: str = ""
    priority: int = 50
    retired_note: str = ""

    def __post_init__(self) -> None:
        cat = self.category if self.category in LORE_CATEGORIES else "character"
        st = self.status if self.status in LORE_STATUSES else "active"
        object.__setattr__(self, "category", cat)
        object.__setattr__(self, "status", st)
        object.__setattr__(self, "triggers", _clean_str_tuple(self.triggers, limit=10))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "LoreEntry":
        return cls(
            entry_id=str(raw.get("entry_id") or raw.get("title") or "lore"),
            title=str(raw.get("title") or "").strip(),
            category=str(raw.get("category") or "character").strip(),
            triggers=_clean_str_tuple(raw.get("triggers") or (raw.get("title"),), limit=10),
            content=str(raw.get("content") or "").strip(),
            status=str(raw.get("status") or "active").strip(),
            owner=str(raw.get("owner") or "").strip(),
            hidden_agenda=str(raw.get("hidden_agenda") or "").strip(),
            speech_quirk=str(raw.get("speech_quirk") or "").strip(),
            priority=int(raw.get("priority", 50)),
            retired_note=str(raw.get("retired_note") or "").strip(),
        )


@dataclass(frozen=True)
class LoreSelection:
    active_entries: tuple[LoreEntry, ...] = ()
    retired_entries: tuple[LoreEntry, ...] = ()
    retired_cool_terms: tuple[str, ...] = ()
    prompt_note: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "active_titles": [e.title for e in self.active_entries],
            "retired_titles": [e.title for e in self.retired_entries],
            "retired_cool_terms": list(self.retired_cool_terms),
            "prompt_note": self.prompt_note,
        }


class DynamicLorebook:
    """Keyword-gated, status-aware dynamic worldbook (0ms retrieval, zero prompt bloat)."""

    def __init__(self, entries: Sequence[LoreEntry] = ()) -> None:
        self._entries: dict[str, LoreEntry] = {}
        for e in entries:
            self.upsert(e)

    @property
    def entries(self) -> tuple[LoreEntry, ...]:
        return tuple(sorted(self._entries.values(), key=lambda e: (-e.priority, e.entry_id)))

    def upsert(self, entry: LoreEntry) -> None:
        if entry.entry_id:
            self._entries[entry.entry_id] = entry

    def get(self, entry_id: str) -> LoreEntry | None:
        return self._entries.get(entry_id)

    def find_character(self, name: str) -> LoreEntry | None:
        target = str(name or "").strip()
        if not target:
            return None
        for e in self._entries.values():
            if e.category == "character" and (e.title == target or target in e.triggers):
                return e
        return None

    def mark_retired(self, title_or_id: str, *, retired_note: str = "") -> bool:
        key = str(title_or_id or "").strip()
        for eid, e in list(self._entries.items()):
            if eid == key or e.title == key or key in e.triggers:
                self._entries[eid] = LoreEntry(
                    entry_id=e.entry_id,
                    title=e.title,
                    category=e.category,
                    triggers=e.triggers,
                    content=e.content,
                    status="retired",
                    owner=e.owner,
                    hidden_agenda=e.hidden_agenda,
                    speech_quirk=e.speech_quirk,
                    priority=e.priority,
                    retired_note=retired_note or e.retired_note or "该物件/设定已退场或损毁，严禁当成现役常规道具刷屏",
                )
                return True
        return False

    def retired_prop_terms(self, *, query_text: str = "") -> tuple[str, ...]:
        """Return trigger tokens of retired props NOT explicitly demanded by query_text (V5.7 Stage-1 guard)."""
        q = str(query_text or "")
        out: list[str] = []
        for entry in self.entries:
            if entry.status != "retired" or entry.category != "prop":
                continue
            if any(t and t in q for t in entry.triggers):
                continue
            for t in entry.triggers:
                if len(t) >= 2 and t not in out:
                    out.append(t)
        return tuple(out)

    def ensure_seeded(
        self,
        *,
        cast_cards: Sequence[str] = (),
        world_axioms: Sequence[str] = (),
    ) -> int:
        """Auto-populate LoreEntries from existing V5 cast_cards & world_axioms (idempotent)."""
        added = 0
        for idx, card in enumerate(cast_cards or ()):
            text = str(card or "").strip()
            if not text:
                continue
            cname = re.split(r"[（(：:]", text, maxsplit=1)[0].strip()
            if not cname:
                continue
            cid_match = re.search(r"(?:编号|代号)\s*([0-9]{1,3})", text)
            triggers: list[str] = [cname]
            if cid_match:
                triggers.append(f"编号{cid_match.group(1)}")
            # Infer speech quirk & hidden agenda lightly from card bio if user hasn't customized one
            bio = text[len(cname) :].strip("：: ")
            quirk = ""
            m_q = re.search(r"(嘴硬|笑眯眯|冷面|毒舌|疯批|记仇|爱吐槽|装无辜|一本正经|慢条斯理|懒散|毒舌)[^，。；\n]{0,16}", bio)
            if m_q:
                quirk = m_q.group(0)
            agenda = ""
            m_a = re.search(r"(?:私心|其实|暗地里|执念|目的|最怕|想|讨厌|在意)[^，。；\n]{2,28}", bio)
            if m_a:
                agenda = m_a.group(0)
            char_id = f"char_{cname}"
            if char_id not in self._entries:
                self._entries[char_id] = LoreEntry(
                    entry_id=char_id,
                    title=cname,
                    category="character",
                    triggers=tuple(triggers),
                    content=bio[:160],
                    status="active",
                    owner=cname,
                    hidden_agenda=agenda or f"嘴上不肯示弱，心里护着自己的底线与真正想保住的东西",
                    speech_quirk=quirk or "直白口语、不爱说废话、被戳到痛点会先转移话题或嘴硬",
                    priority=85 if idx < 4 else 70,
                )
                added += 1

            # Extract 「prop」 items and auto-detect retired/broken status!
            for m_prop in re.finditer(r"「([^」]{2,12})」", text):
                pname = m_prop.group(1).strip()
                prop_id = f"prop_{pname}"
                if prop_id in self._entries:
                    continue
                # Check local window around prop name for retired/broken hints
                win_start = max(0, m_prop.start() - 18)
                win_end = min(len(text), m_prop.end() + 26)
                window = text[win_start:win_end]
                is_retired = bool(_RETIRED_HINT_RE.search(window))
                # Short root noun triggers (e.g. "碎裂引魂铃" -> "引魂铃"+"魂铃"; "痛觉项圈" -> "项圈")
                p_triggers = [pname]
                if len(pname) >= 5:
                    p_triggers.append(pname[-3:])
                if len(pname) >= 4:
                    p_triggers.append(pname[-2:])
                self._entries[prop_id] = LoreEntry(
                    entry_id=prop_id,
                    title=pname,
                    category="prop",
                    triggers=tuple(p_triggers),
                    content=f"归属「{cname}」：{window.strip('，。；： ')}",
                    status="retired" if is_retired else "active",
                    owner=cname,
                    priority=60 if not is_retired else 40,
                    retired_note=f"「{pname}」已断/退场（{window.strip('，。；： ')}），非剧情特需严禁当作现役装备反复刷屏" if is_retired else "",
                )
                added += 1

        for a_idx, ax in enumerate(world_axioms or ()):
            ax_s = str(ax or "").strip()
            if not ax_s:
                continue
            head = re.split(r"[：:，。]", ax_s, maxsplit=1)[0].strip()
            if len(head) < 2:
                continue
            rule_id = f"rule_{a_idx + 1}_{head[:8]}"
            if rule_id not in self._entries:
                is_retired = bool(_RETIRED_HINT_RE.search(ax_s))
                self._entries[rule_id] = LoreEntry(
                    entry_id=rule_id,
                    title=head[:14],
                    category="rule",
                    triggers=(head[:10],),
                    content=ax_s[:140],
                    status="retired" if is_retired else "active",
                    priority=55,
                    retired_note=ax_s[:80] if is_retired else "",
                )
                added += 1
        return added

    def select_for_block(
        self,
        *,
        present_cast: Sequence[str],
        offstage_voices: Sequence[str] = (),
        location: str = "",
        query_text: str = "",
        max_entries: int = 6,
        max_chars: int = 680,
    ) -> LoreSelection:
        """Dynamically select ONLY triggered active LoreEntries + retired-prop cooling terms."""
        active_names = {str(n).strip() for n in list(present_cast) + list(offstage_voices) if str(n).strip()}
        scan_blob = f"{' '.join(active_names)} {location} {query_text}"

        hit_active: list[LoreEntry] = []
        hit_retired: list[LoreEntry] = []
        retired_cool: list[str] = []

        for entry in self.entries:
            if entry.status == "secret":
                continue
            triggered_by_cast = bool(entry.owner and entry.owner in active_names)
            triggered_by_kw = any(t and t in scan_blob for t in entry.triggers)
            if entry.status == "retired":
                # If retired prop is NOT explicitly requested in query_text/surface_play, cool its trigger words!
                explicitly_requested = any(t and t in query_text for t in entry.triggers)
                if explicitly_requested:
                    hit_retired.append(entry)
                elif entry.category == "prop":
                    for t in entry.triggers:
                        if len(t) >= 2 and t not in retired_cool:
                            retired_cool.append(t)
                continue
            if entry.category == "character":
                if entry.title in active_names or triggered_by_kw:
                    hit_active.append(entry)
            elif entry.category == "prop":
                # Only load a character's prop when the owner is on stage OR the prop is explicitly mentioned
                if triggered_by_cast or triggered_by_kw:
                    hit_active.append(entry)
            else:
                if triggered_by_kw:
                    hit_active.append(entry)

        # Enforce tight context budget (highest priority first)
        kept: list[LoreEntry] = []
        used_chars = 0
        for e in hit_active:
            line = f"· {e.title}：{e.content}"
            if len(kept) >= max_entries or (kept and used_chars + len(line) > max_chars):
                break
            kept.append(e)
            used_chars += len(line)

        note_lines: list[str] = []
        if kept:
            note_lines.append("【本拍动态世界书（仅激活当前在场与触发条目）】")
            for e in kept:
                note_lines.append(f"- {e.title}：{e.content}")
        if hit_retired:
            note_lines.append("【已退场/损毁设定提醒】")
            for re_entry in hit_retired[:3]:
                note_lines.append(f"- {re_entry.retired_note or re_entry.title + '已退场'}")
        return LoreSelection(
            active_entries=tuple(kept),
            retired_entries=tuple(hit_retired[:4]),
            retired_cool_terms=tuple(retired_cool[:6]),
            prompt_note="\n".join(note_lines),
        )

    def to_dict(self) -> dict[str, Any]:
        return {"entries": [e.to_dict() for e in self.entries]}

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any] | None) -> "DynamicLorebook":
        if not isinstance(raw, Mapping):
            return cls()
        rows = raw.get("entries") or ()
        return cls([LoreEntry.from_mapping(r) for r in rows if isinstance(r, Mapping)])

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path) -> "DynamicLorebook":
        path = Path(path)
        if not path.is_file():
            return cls()
        try:
            return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except Exception:
            return cls()


# ---------------------------------------------------------------------------
# SillyTavern-Inspired Asymmetric-Information Dual-Actor Blind Rehearsal
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class ActorMindCard:
    """Strictly private character mind sheet: NEVER visible to the opposing actor."""

    name: str
    public_profile: str
    hidden_agenda: str
    speech_quirk: str
    current_subtext: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RehearsalTurn:
    turn_index: int
    speaker: str
    visible_line: str
    elapsed_sec: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RehearsalTranscript:
    chapter: int
    block_id: str
    location: str
    actor_a: str
    actor_b: str
    prop_free_mode: bool
    turns: tuple[RehearsalTurn, ...] = ()
    total_sec: float = 0.0

    def format_for_writer(self) -> str:
        """Render the blind-rehearsed dialogue spine for CoTRelayWriter."""
        if not self.turns:
            return ""
        mode_note = (
            "（本段为脱道具走心私密戏：严禁反复摸武器/拽手腕/摆弄旧道具，专注神态、停顿与口不对心的真话拉扯！）"
            if self.prop_free_mode
            else "（保留盲演中撞出的真实误解、嘴硬试探与情绪转折）"
        )
        lines = [
            f"【酒馆盲演实录（{self.actor_a} × {self.actor_b} 信息不对称实演原声）】{mode_note}",
            "请把下面这段盲演撞出的真实对话节拍、停顿、闪躲与情绪刺痛自然揉进本拍白开水正文（不必机械逐字照抄，但务必保住这份未经粉饰的活人拉扯张力）：",
        ]
        for t in self.turns:
            lines.append(f"- {t.speaker}：{t.visible_line}")
        return "\n".join(lines)

    def is_clean(self) -> bool:
        """0ms quality gate rejecting looped or degenerate rehearsals before they ever touch WriterMind."""
        if len(self.turns) < 3:
            return False
        seen_grams: list[set[str]] = []
        loop_hits = 0
        for t in self.turns:
            cjk = re.sub(r"[^\u4e00-\u9fff]", "", t.visible_line)
            if len(cjk) < 8:
                return False
            grams = {cjk[i : i + 2] for i in range(len(cjk) - 1)}
            for prev_g in seen_grams[-2:]:
                ov = len(grams & prev_g) / max(min(len(grams), len(prev_g)), 1)
                if ov >= 0.48:
                    loop_hits += 1
                    break
            seen_grams.append(grams)
        return loop_hits <= 1

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter": self.chapter,
            "block_id": self.block_id,
            "location": self.location,
            "actor_a": self.actor_a,
            "actor_b": self.actor_b,
            "prop_free_mode": self.prop_free_mode,
            "turns": [t.to_dict() for t in self.turns],
            "total_sec": self.total_sec,
        }


def should_rehearse_block(
    plan: DramaticChapterPlan,
    block: DramaticSceneBlock,
    *,
    block_index: int,
    already_rehearsed_in_chapter: int = 0,
    max_rehearsals_per_chapter: int = 1,
    force: bool = False,
) -> tuple[bool, bool]:
    """Decide ``(should_run, prop_free_mode)`` for a single scene block.

    Auto-triggers ONLY on genuine high-tension emotional/relational highlight blocks so normal
    chapters incur 0s overhead while emotional climaxes get authentic blind-rehearsed chemistry.
    """
    if len(block.present_cast) < 2:
        return False, False
    if force:
        blob = f"{block.surface_play} {' '.join(block.petty_subtext)} {plan.emotion_wave}"
        return True, bool(_PROP_FREE_RE.search(blob) or block.emotion_register == "warm_contrast")
    if already_rehearsed_in_chapter >= max_rehearsals_per_chapter:
        return False, False
    blob = f"{block.surface_play} {block.dialogue_asymmetry} {' '.join(block.petty_subtext)} {plan.emotion_wave} {plan.micro_payoff}"
    is_prop_free = bool(_PROP_FREE_RE.search(blob) or block.emotion_register == "warm_contrast")
    is_last = block_index == len(plan.blocks)
    if block.emotion_register == "warm_contrast":
        return True, True
    if is_last and plan.chapter_hook.hook_type in ("emotional_bomb", "relational_shift"):
        return True, is_prop_free
    if block.emotion_register == "undercurrent_chill" and _EMOTIONAL_REHEARSAL_RE.search(blob):
        return True, is_prop_free
    if _PROP_FREE_RE.search(block.surface_play):
        return True, True
    return False, False


def _clean_rehearsal_line(raw: str, *, speaker: str, other_is_female: bool = False) -> str:
    """Keep 1-2 crisp visible micro-actions + spoken lines (<= 115 chars), strip meta/tags."""
    text = str(raw or "")
    if "</think>" in text:
        text = text.split("</think>", 1)[1]
    text = text.replace("<think>", "").strip()
    text = re.sub(r"^\s*(?:【[^】]+】|\[[^\]]+\])\s*", "", text)
    text = re.sub(rf"^\s*{re.escape(speaker)}\s*[：:]\s*", "", text)
    text = normalize_chinese_quotes(text)
    if other_is_female:
        text = re.sub(r"(?<![其吉])他(?![们人俩妈])", "她", text)
        text = re.sub(r"喉结(?:滚了滚|动了动|上下滑动|微动|发紧)?", "顿了顿", text)
    text = re.sub(r"[，,]?\s*耳根(?:微微|有点|瞬间|悄然)?(?:发烫|泛红|红透|一热|发红)[，,]?", "，", text)
    # Keep first 1-2 non-empty lines, collapse into one tight stage beat
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    joined = " ".join(lines[:2]).strip()
    # Trim if runaway
    if len(joined) > 130:
        for cut in range(min(len(joined) - 1, 128), 35, -1):
            if joined[cut] in "。！？…!?”":
                joined = joined[: cut + 1].strip()
                break
        else:
            joined = joined[:128].strip()
    return joined


_REHEARSAL_BEAT_ARC: tuple[str, ...] = (
    "【第1拍·随口试探】借眼前明面处境里的具体物件先开口破冰，表面漫不经心，暗暗抛出一根试探的线头。",
    "【第2拍·防御顶回】被对方试探到，按你自己的性格拿规矩/冷脸/反问挡回去，绝不轻易顺着认账。",
    "【第3拍·换角度逼近】不要复读前两轮用过的词或小动作！换一个更尖锐或更出其不意的话题角度，直逼眼前真正没说破的核心旧账。",
    "【第4拍·漏出半寸软肋】被对方这句冷不丁戳到痛点，明显停顿或卡壳半秒，不小心漏出半句藏不住的真话或旧细节。",
    "【第5拍·卸下装傻】敏锐接住对面刚漏出的那半句破绽，这回不再用纯胡扯糊弄，轻声追问或反将一军。",
    "【第6拍·笨拙护短收尾】嘴上依然死要面子不肯煽情，但最后一句台词或一个小动作实打实流露出护短与站队，留下极强余韵。",
)


def build_actor_mind_cards(
    *,
    block: DramaticSceneBlock,
    lorebook: DynamicLorebook | None = None,
    protagonist_name: str = "",
) -> tuple[ActorMindCard, ActorMindCard]:
    """Build two strictly isolated ActorMindCards for the focal pair in ``block.present_cast``."""
    cast = [str(c).strip() for c in block.present_cast if str(c).strip()]
    if len(cast) < 2:
        raise ValueError("rehearsal_requires_at_least_two_present_cast")
    protag = protagonist_name.strip()
    if protag and protag in cast:
        actor_a_name = protag
        actor_b_name = next(c for c in cast if c != protag)
    else:
        actor_a_name, actor_b_name = cast[0], cast[1]

    def _subtext_for(name: str, fallback_idx: int) -> str:
        for st in block.petty_subtext:
            if name in st:
                return st
        if 0 <= fallback_idx < len(block.petty_subtext):
            return block.petty_subtext[fallback_idx]
        return ""

    def _card_for(name: str, idx: int) -> ActorMindCard:
        entry = lorebook.find_character(name) if lorebook is not None else None
        pub = entry.content if entry is not None else f"{name}（本场角色）"
        agenda = (
            entry.hidden_agenda
            if (entry is not None and entry.hidden_agenda)
            else "死要面子嘴硬，绝不轻易承认自己的真实软肋或愧疚"
        )
        quirk = (
            entry.speech_quirk
            if (entry is not None and entry.speech_quirk)
            else "短句白话、说话带刺或爱岔开话题"
        )
        return ActorMindCard(
            name=name,
            public_profile=pub,
            hidden_agenda=agenda,
            speech_quirk=quirk,
            current_subtext=_subtext_for(name, idx),
        )

    return _card_for(actor_a_name, 0), _card_for(actor_b_name, 1)


class AsymmetricActorRehearsal:
    """Runs fast 4–6 turn SillyTavern-style blind roleplay on the local 9B backend."""

    def __init__(
        self,
        backend: Any,
        *,
        seed: int = 42061,
        temperature: float = 0.78,
    ) -> None:
        self.backend = backend
        self.seed = int(seed)
        self.temperature = float(temperature)

    def _apply_template_prefix(self, user_prompt: str) -> str:
        res = self.backend.api("/apply-template", {"messages": [{"role": "user", "content": user_prompt}]})
        prompt = str(res.get("prompt") or "")
        for suffix in ("<think>\n\n</think>\n\n", "<think>\n\n</think>\n"):
            if prompt.endswith(suffix):
                prompt = prompt[: -len(suffix)] + "<think>\n"
                break
        if not prompt.endswith("<think>\n"):
            prompt = prompt + "<think>\n"
        return prompt

    def rehearse(
        self,
        *,
        chapter: int,
        block_id: str,
        location: str,
        shared_situation: str,
        actor_a: ActorMindCard,
        actor_b: ActorMindCard,
        turns: int = 6,
        prop_free_mode: bool = True,
        logit_bias: Sequence[Sequence[Any]] | None = None,
        avoid_phrases: Sequence[str] = (),
    ) -> RehearsalTranscript:
        t_all = time.monotonic()
        total_turns = max(4, min(8, int(turns)))
        actors = (actor_a, actor_b)
        history: list[RehearsalTurn] = []
        avoid_clean = [str(p).strip() for p in (avoid_phrases or ()) if len(str(p).strip()) >= 3][:6]
        avoid_rule = (
            f"严禁复读上章已经用过的金句或意象（禁用：{'、'.join(avoid_clean)}），必须换全新切入点！"
            if avoid_clean else ""
        )

        prop_rule = (
            "本场是脱道具私密对手戏：严禁掏武器、拽手腕、摆弄怀表/丝线/刀刃等招牌道具，只许用极细微的日常动作（低头、停顿、移开视线、手指摩挲衣角或杯沿）和口不对心的大白话拉扯！"
            if prop_free_mode
            else "少玩道具复读，重点用带刺或错频的大白话与真实停顿互相试探！"
        )

        for idx in range(total_turns):
            me = actors[idx % 2]
            other = actors[(idx + 1) % 2]
            other_is_female = bool("女性" in other.public_profile or "女" in other.public_profile or "她" in me.hidden_agenda)
            visible_log = (
                "\n".join(f"{h.speaker}：{h.visible_line}" for h in history)
                if history
                else "（两人刚沉默对坐，谁都还没先打破安静，由你先开口或先做一个小动作。）"
            )
            beat_idx = min(len(_REHEARSAL_BEAT_ARC) - 1, int(idx * len(_REHEARSAL_BEAT_ARC) / total_turns))
            beat_dir = _REHEARSAL_BEAT_ARC[beat_idx]
            gender_hint = f"（注意：对面「{other.name}」是女性，旁白与动作里必须用“她”，严禁用“他”！）" if other_is_female else ""
            user_prompt = (
                f"现在进入【盲演排练】：你此刻**就是「{me.name}」本人**。{gender_hint}\n"
                f"场景：{location}\n"
                f"眼前明面处境（严格以此为准，严禁凭空编造没出现过的食物或火灾）：{shared_situation}\n"
                f"你自己的公开身份：{me.public_profile}\n"
                f"你此刻的说话习惯：{me.speech_quirk}\n"
                f"【仅你一人知道的隐藏私心（对面「{other.name}」绝对不知道！）】\n"
                f"- 深层心思：{me.hidden_agenda}\n"
                + (f"- 此刻盘算：{me.current_subtext}\n" if me.current_subtext else "")
                + f"\n【刚才场面上实际说出口的话与动作（你只能凭这些去猜「{other.name}」在想什么）】\n{visible_log}\n\n"
                f"【本轮推进节拍】{beat_dir}\n"
                f"【输出纪律】\n"
                f"1. 只演「{me.name}」这一轮的 1 个小动作 + 1–2 句口语台词（总共 40–90 字，绝不替「{other.name}」说话，绝不复读前两轮已经用过的词或小动作，绝不写旁白心理总结，绝不用“像是在……”或“耳根泛红/呼吸一滞”）；\n"
                f"2. {prop_rule}\n"
                + (f"3. {avoid_rule}\n" if avoid_rule else "")
                + "直接输出这一轮的表现（不要加名字前缀或任何解释）："
            )
            think_prefill = (
                f"我现在就是{me.name}，看不见{other.name}的真实心思。紧扣明面处境和本轮节拍，绝不复读前两轮的词，"
                f"按我自己的口癖说 1–2 句带活人毛边的大白话配一个极轻的动作，把两人张力往前推一步。开演。\n</think>\n"
            )
            full_prompt = self._apply_template_prefix(user_prompt) + think_prefill
            t0 = time.monotonic()
            params: dict[str, Any] = {
                "temperature": self.temperature,
                "top_p": 0.90,
                "min_p": 0.0,
                "repeat_penalty": 1.08,
                "dry_multiplier": 0.85,
                "dry_base": 1.75,
                "dry_allowed_length": 3,
                "dry_penalty_last_n": 1024,
                "stop": ["<|im_end|>", "<|endoftext|>", f"\n{other.name}：", f"\n{other.name}:"],
                "n_predict": 160,
                "seed": self.seed + chapter * 37 + idx * 13,
            }
            if logit_bias:
                params["logit_bias"] = list(logit_bias)
            raw_out, _ = self.backend.completion(full_prompt, **params)
            vis = _clean_rehearsal_line(raw_out, speaker=me.name, other_is_female=other_is_female)
            if not vis:
                vis = "沉默了两秒，移开视线没接话。"
            history.append(RehearsalTurn(
                turn_index=idx + 1,
                speaker=me.name,
                visible_line=vis,
                elapsed_sec=round(time.monotonic() - t0, 2),
            ))

        return RehearsalTranscript(
            chapter=chapter,
            block_id=block_id,
            location=location,
            actor_a=actor_a.name,
            actor_b=actor_b.name,
            prop_free_mode=prop_free_mode,
            turns=tuple(history),
            total_sec=round(time.monotonic() - t_all, 2),
        )


__all__ = [
    "LORE_CATEGORIES",
    "LORE_STATUSES",
    "LoreEntry",
    "LoreSelection",
    "DynamicLorebook",
    "ActorMindCard",
    "RehearsalTurn",
    "RehearsalTranscript",
    "should_rehearse_block",
    "build_actor_mind_cards",
    "AsymmetricActorRehearsal",
]
