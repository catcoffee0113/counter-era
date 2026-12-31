"""V5 Dramatic AuthorMind & Fanqie/Lobotomy Dual-Layer Chapter Planning.

Replaces V4's rigid 5-beat engineering-ticket schema (which forced WriterMind to
rush outlines and stripped ``ending_question``) with a commercial, human-textured
Syuzhet planner built for 2-3 short-range relay scene blocks (700-900 chars each):

- Surface play vs. Undercurrent slip (《脑叶》双层结构: light lived-in human
  friction on top, half-revealed world mystery underneath).
- Human texture slots (petty subtext, 2-3 lived-in micro-detours, dialogue
  asymmetry) so WriterMind never loops on a static binary dilemma.
- Hard plain-Chinese ``fact_nails`` (spatial & role locks) injected directly
  into every relay block's ``<think>`` tail.
- Mandatory ``ChapterHook`` + cross-chapter ``ReaderPayoffLedger`` enforcing
  Fanqie's Golden Three Chapters, hook-payoff continuity, and emotion wave
  recovery (forbidding consecutive anxiety/crisis-fatigue chapters).

Proposal-only by contract: this module never mutates WorldEngine or
KnowledgeBase directly.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import re
from typing import Any, Callable, Mapping, Sequence


HOOK_TYPES = frozenset({
    "choice_or_question",
    "payoff_cliff",
    "micro_twist",
    "door_kick_in",
    "emotional_bomb",
    "power_upgrade",
    "comic_reversal",
    "secret_reveal",
    "relational_shift",
})

HOOK_ROTATION_ORDER: tuple[str, ...] = (
    "comic_reversal",
    "secret_reveal",
    "emotional_bomb",
    "relational_shift",
    "power_upgrade",
    "door_kick_in",
)

HOOK_TYPE_GUIDES: dict[str, str] = {
    "comic_reversal": "缺德反杀/反差笑点收尾（主角顺手把对手坑进自家规矩或荒诞局面，笑着想点下一章）",
    "secret_reveal": "底牌/旧账翻牌收尾（通过旧物、口误或细节证物掀开一层让人心里一咯噔的新真相）",
    "emotional_bomb": "脱道具走心情感破防收尾（放下武器和表面嘴硬，一句笨拙真话或护短举动直接拉高羁绊张力）",
    "relational_shift": "阵营/关系洗牌收尾（宿敌倒戈、私下定下危险交易，或原同盟突然出现微妙站队变化）",
    "power_upgrade": "主角能力/权限/筹码实打实跃迁收尾（不再只靠嘴硬，主角摸到新底牌或反夺一项实质控制权）",
    "door_kick_in": "突发外部闯入/变故收尾（严禁连章使用，仅在真正需要大场面切场时偶尔启用）",
    "micro_twist": "轻量小反转收尾（眼前看似谈妥的小局突然冒出意料之外的小折转）",
    "payoff_cliff": "大爽点刚亮牌未落地收尾（反杀布局刚扣下扳机，悬着最终打脸结果）",
    "choice_or_question": "两难抉择/直球追问收尾（角色把最尖锐的二选一直接摆到桌面上）",
}

EMOTION_REGISTERS = frozenset({
    "anxious_drift",
    "banter_friction",
    "absurd_interrupt",
    "undercurrent_chill",
    "warm_contrast",
    "crisis_action",
    "unmasked_warmth",
    "quiet_heartbreak",
    "possessive_vulnerability",
})

POV_MODES = frozenset({
    "first_person",
    "third_person_close",
})

_CRISIS_KEYWORDS_RE = re.compile(
    r"焦虑|窒息|绝境|崩溃|失败|压抑|危机|警报|故障|逃生|死局"
)
_RELIEF_KEYWORDS_RE = re.compile(
    r"轻松|搞笑|吐槽|反差|爽|反杀|占便宜|暖|护短|破冰|解气|松弛|日常|扯皮"
)
_INTIMACY_KEYWORDS_RE = re.compile(
    r"走心|私密|破防|交心|护短|真心|软话|旧事|坦白|温柔|信任|依赖|卸下|贴贴|温差|动容"
)
_UPGRADE_KEYWORDS_RE = re.compile(
    r"升级|解锁|夺取|掌控|拿到|共鸣|权限|筹码|底牌|晋升|反客为主|新能力|新玩法|接管|突破"
)
_RETIRED_PROP_HINT_RE = re.compile(
    r"(?:已断|断掉|断开|已毁|损毁|报废|退休|已退场|拆下|收进兜里|揣进兜|不再佩戴|彻底失效)"
)


def _req_text(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(name)
    cleaned = value.strip()
    if not cleaned:
        raise ValueError(f"{name}_required")
    return cleaned


def _opt_text(value: Any) -> str:
    return str(value or "").strip()


def _str_tuple(value: Any, *, limit: int = 8) -> tuple[str, ...]:
    if isinstance(value, str):
        value = (value,)
    out: list[str] = []
    for item in value or ():
        s = str(item).strip()
        if s and s not in out:
            out.append(s)
        if len(out) >= limit:
            break
    return tuple(out)


def _clean_cast_names(value: Any, *, limit: int = 8) -> tuple[str, ...]:
    """Strip parenthetical role bios (e.g. '沈青澄（女主...）' -> '沈青澄')."""
    raw = _str_tuple(value, limit=limit)
    out: list[str] = []
    for item in raw:
        name = re.split(r"[（(：:]", item, maxsplit=1)[0].strip()
        if name and name not in out:
            out.append(name)
    return tuple(out)


def normalize_chinese_quotes(text: str) -> str:
    """Convert ASCII/mixed/curly single dialogue quotes containing CJK into proper Chinese “...”."""
    s = str(text or "")
    if not s:
        return ""
    # 0) Fix mixed Chinese-open + ASCII-close (e.g. “你……") and vice versa
    s = re.sub(r'“([^”"\n]{1,120})"', r"“\1”", s)
    s = re.sub(r'"([^”"\n]{1,120})”', r"“\1”", s)
    # 1) Replace paired straight double quotes containing at least 1 CJK char
    s = re.sub(r'"([^"\n]*[\u4e00-\u9fff][^"\n]*)"', r"“\1”", s)
    # 2) Replace paired ASCII single quotes used for Chinese dialogue/quotes
    s = re.sub(r"'([^'\n]*[\u4e00-\u9fff][^'\n]*)'", r"“\1”", s)
    # 2b) Convert light-novel corner quotes 「...」 ONLY when used as spoken dialogue (punctuated or >=10 chars),
    # preserving short prop/concept brackets like 「红批删改刃」 intact.
    def _corner_repl(m: re.Match[str]) -> str:
        inner = m.group(1)
        if re.search(r"[，。！？…]", inner) or len(inner) >= 10:
            return f"“{inner}”"
        return m.group(0)

    s = re.sub(r"「([^」\n]*[\u4e00-\u9fff][^」\n]*)」", _corner_repl, s)
    # 3) Convert top-level curly single quotes ‘...’ used as speech (NOT nested inside “...”)
    # Walk line-by-line tracking double-quote depth so nested terms inside dialogue stay ‘...’.
    out_lines: list[str] = []
    for line in s.splitlines():
        if "‘" not in line and "’" not in line:
            out_lines.append(line)
            continue
        # Only convert curly single quotes that are outside “...” and enclose >=4 chars or speech punctuation
        buf: list[str] = []
        in_double = False
        i = 0
        n = len(line)
        while i < n:
            ch = line[i]
            if ch == "“":
                in_double = True
                buf.append(ch)
                i += 1
            elif ch == "”":
                in_double = False
                buf.append(ch)
                i += 1
            elif ch == "‘" and not in_double:
                end = line.find("’", i + 1)
                if end == -1:
                    # Handle broken quote like ‘... ' or unclosed quote at end of clause
                    alt_end = line.find("'", i + 1)
                    if alt_end != -1:
                        inner = line[i + 1 : alt_end]
                        if re.search(r"[\u4e00-\u9fff]", inner) and (len(inner) >= 4 or re.search(r"[，。！？…]", inner)):
                            buf.append("“" + inner + "”")
                            i = alt_end + 1
                            continue
                    buf.append(ch)
                    i += 1
                else:
                    inner = line[i + 1 : end]
                    # Only promote to “...” when it looks like spoken dialogue (has punctuation or follows speech intro)
                    prev_ctx = line[max(0, i - 4) : i]
                    is_dialogue = bool(
                        re.search(r"[，。！？…]", inner)
                        or re.search(r"[：:]\s*$", prev_ctx)
                        or i == 0
                    )
                    if is_dialogue and re.search(r"[\u4e00-\u9fff]", inner):
                        buf.append("“" + inner + "”")
                    else:
                        buf.append("‘" + inner + "’")
                    i = end + 1
            else:
                buf.append(ch)
                i += 1
        out_lines.append("".join(buf))
    return "\n".join(out_lines)


def extract_gender_map(cast_cards: Sequence[str]) -> dict[str, str]:
    """Deterministically infer {'Name': '女'|'男'} from cast card descriptions."""
    out: dict[str, str] = {}
    for card in cast_cards or ():
        s = str(card or "").strip()
        if not s:
            continue
        name = re.split(r"[（(：:]", s, maxsplit=1)[0].strip()
        if not name or len(name) > 8 or name in {"陌生女声", "陌生男声"}:
            continue
        if re.search(r"女性|女主|女外勤|女工程师|女孩|少女|姑娘|坏女人|御姐|女AI|女体|姐妹|闺蜜|女仆|女王|主母|病娇女", s):
            out[name] = "女"
        elif re.search(r"男性|男主|男外勤|男工程师|老油条|老头|大叔|少年|男AI|男体", s):
            out[name] = "男"
    return out


def infer_protagonist_name(cast_cards: Sequence[str]) -> str:
    """Infer the protagonist's clean name from cast_cards (first card tagged 主角/女主/主脑/我, else first card)."""
    first_clean = ""
    for card in cast_cards or ():
        s = str(card or "").strip()
        if not s:
            continue
        name = re.split(r"[（(：:]", s, maxsplit=1)[0].strip()
        if not name:
            continue
        if not first_clean:
            first_clean = name
        if re.search(r"主角|女主|主脑|第一人称|「我」|即“我”", s) and "双女主" not in s:
            return name
    return first_clean


def extract_id_map(cast_cards: Sequence[str]) -> dict[str, str]:
    """Deterministically infer {'Name': '00'|'01'|...} from cast card descriptions."""
    out: dict[str, str] = {}
    for card in cast_cards or ():
        s = str(card or "").strip()
        if not s:
            continue
        name = re.split(r"[（(：:]", s, maxsplit=1)[0].strip()
        if not name or len(name) > 8:
            continue
        m = re.search(r"(?:编号|代号)\s*([0-9]{1,3})", s)
        if m:
            out[name] = m.group(1)
    return out


def extract_prop_map(cast_cards: Sequence[str]) -> dict[str, tuple[str, ...]]:
    """Deterministically infer signature weapons/props per character from cast cards to prevent prop-bleed."""
    prop_keywords = (
        "删改刃", "红批删改刃", "删除刃", "链刃", "契约丝线", "白纱", "长柄钢笔", "钢笔", "黑墨",
        "黑玻璃板", "黑色封条", "混沌废线", "黑羽", "红批锁链", "发条钥匙", "橡皮擦", "怀表",
    )
    out: dict[str, tuple[str, ...]] = {}
    for card in cast_cards or ():
        s = str(card or "").strip()
        if not s:
            continue
        name = re.split(r"[（(：:]", s, maxsplit=1)[0].strip()
        if not name or len(name) > 8:
            continue
        found = [pk for pk in prop_keywords if pk in s]
        for bracket_prop in re.findall(r"「([^」]{2,10})」", s):
            bp = bracket_prop.strip()
            if bp and bp not in found and not re.search(r"黑屋|白厅|城|剧场|馆|室|走廊|门禁", bp):
                found.append(bp)
        if "删改刃" in found and "删除刃" not in found:
            found.append("删除刃")
        props = tuple(dict.fromkeys(found))
        if props:
            out[name] = props
    return out


def inject_gender_fact_nails(
    plan: "DramaticChapterPlan",
    gender_map: Mapping[str, str],
    id_map: Mapping[str, str] | None = None,
    prop_map: Mapping[str, Sequence[str]] | None = None,
    must_ground_concepts: Sequence[Any] = (),
) -> "DramaticChapterPlan":
    """Ensure every block's fact_nails locks POV, character IDs, signature props, and pronoun gender."""
    pov = plan.pov_mode
    protag = plan.protagonist_name
    # Scope ID & signature-prop rosters strictly to characters who actually appear or are named in this chapter
    # (prevents unintroduced cast/props like 温知契/裴疯 from leaking into Ch 1, while keeping hook-entering cast like 虞妄!)
    chapter_cast: set[str] = set()
    if protag:
        chapter_cast.add(protag)
    chapter_text_blob = f"{plan.objective}\n{plan.chapter_hook.hook_payload}\n" + "\n".join(b.surface_play for b in plan.blocks)
    for b in plan.blocks:
        chapter_cast.update(b.present_cast)
        chapter_cast.update(b.offstage_voices)
    for n in set(id_map or ()) | set(prop_map or ()):
        if n and len(n) >= 2 and n in chapter_text_blob:
            chapter_cast.add(n)
    scoped_ids = {n: cid for n, cid in (id_map or {}).items() if not chapter_cast or n in chapter_cast}
    scoped_props = {n: ps for n, ps in (prop_map or {}).items() if (not chapter_cast or n in chapter_cast) and ps}

    id_roster_nail = ""
    if scoped_ids and len(scoped_ids) >= 2:
        pairs = [
            f"{n}=编号{cid}" + ("(即“我”)" if (pov == "first_person" and n == protag) else "")
            for n, cid in scoped_ids.items()
        ]
        id_roster_nail = "角色编号对照（绝不叫错编号，也绝不把同一人的名字和编号重复数成两个人）：" + "、".join(pairs)
    prop_roster_nail = ""
    if scoped_props:
        p_pairs = [f"{n}专属={'/'.join(ps[:2])}" for n, ps in scoped_props.items() if ps]
        if p_pairs:
            prop_roster_nail = "武器道具归属（绝不写串到别人手里）：" + "、".join(p_pairs)
    updated_blocks: list[DramaticSceneBlock] = []
    ground_list = list(must_ground_concepts or ())
    char_grounds = [
        ce for ce in ground_list
        if (getattr(ce, "category", "") if not isinstance(ce, Mapping) else str(ce.get("category") or "")) == "character"
    ]
    non_char_grounds = [ce for ce in ground_list if ce not in char_grounds]
    placed_chars: set[str] = set()
    for b_idx, blk in enumerate(plan.blocks):
        nails = list(blk.fact_nails)
        is_ch1_solo = plan.chapter == 1 and b_idx == 0 and len(blk.present_cast) == 1 and not blk.offstage_voices
        # Inject first-appearance character intro specifically into the FIRST block where that character actually enters!
        for ce in char_grounds:
            cterm = getattr(ce, "term", "") if not isinstance(ce, Mapping) else str(ce.get("term") or "")
            cplain = getattr(ce, "plain_meaning", "") if not isinstance(ce, Mapping) else str(ce.get("plain_meaning") or "")
            if cterm and cterm not in placed_chars and (cterm in blk.present_cast or (not is_ch1_solo and cterm in blk.surface_play)):
                placed_chars.add(cterm)
                if not any(cterm in n and "首次登场" in n for n in nails):
                    nails.insert(
                        0,
                        f"【新人物首次登场必立住】读者第一次见「{cterm}」，本拍她刚出场那两段必须顺着动作或“我”的吐槽用 1–2 句白开水交代清她的一眼外形＋以前和“我”的关系/如今身份（{cplain}），绝不假装读者已经认识！",
                    )
        if b_idx < len(non_char_grounds):
            ce = non_char_grounds[b_idx]
            cterm = getattr(ce, "term", "") if not isinstance(ce, Mapping) else str(ce.get("term") or "")
            cplain = getattr(ce, "plain_meaning", "") if not isinstance(ce, Mapping) else str(ce.get("plain_meaning") or "")
            if cterm and cplain and not any(cterm in n and "首次落地" in n for n in nails):
                nails.insert(
                    0,
                    f"【首次落地必解释】读者第一次见「{cterm}」，本拍必须顺着动作或主角口语吐槽用 1-2 句大白话演清：{cplain}（绝不假装读者已经懂！）",
                )
        if pov == "first_person":
            pov_rule = (
                f"全程第一人称“我”视角（“我”即{protag}，旁白和心理描写一律用“我”，绝不用第三人称“{protag}/她”自称）"
                if protag
                else "全程第一人称“我”视角，旁白和心理描写一律用“我”，绝不切回第三人称自称"
            )
            if not any("第一人称" in n for n in nails):
                nails.insert(0, pov_rule)
        else:
            if not any("第三人称" in n for n in nails):
                nails.append("全程第三人称紧贴主角视角，旁白一律不用“我”，只有引号对话里才说“我”")

        if not is_ch1_solo:
            # V5.4.2 Minimal Per-Block Context Law (all genres!): only inject IDs & props for cast actually in THIS block
            # (or whole chapter when <= 3 total cast), preventing 6-character combinatorial word-salad meltdowns!
            blk_cast: set[str] = set(blk.present_cast) | set(blk.offstage_voices)
            if protag:
                blk_cast.add(protag)
            for n in set(scoped_ids) | set(scoped_props):
                if n and n in blk.surface_play:
                    blk_cast.add(n)
            effective_scope = chapter_cast if len(chapter_cast) <= 3 else blk_cast
            blk_ids = {n: cid for n, cid in scoped_ids.items() if n in effective_scope}
            blk_props = {n: ps for n, ps in scoped_props.items() if n in effective_scope and ps}
            if blk_ids and len(blk_ids) >= 2 and not any("角色编号对照" in n for n in nails):
                b_pairs = [
                    f"{n}=编号{cid}" + ("(即“我”)" if (pov == "first_person" and n == protag) else "")
                    for n, cid in blk_ids.items()
                ]
                nails.append("角色编号对照（平时直呼人名即可，绝不叫错）：" + "、".join(b_pairs))
            if blk_props and not any("武器道具归属" in n for n in nails):
                p_pairs = [f"{n}专属={'/'.join(ps[:2])}" for n, ps in blk_props.items() if ps]
                if p_pairs:
                    nails.append("本拍道具归属（绝不写串）：" + "、".join(p_pairs[:3]))

        mentioned = set(blk.present_cast) | set(blk.offstage_voices)
        # Lock physically present cast so they never randomly teleport into comms channels mid-scene
        phys_others = [c for c in blk.present_cast if c != protag and c not in blk.offstage_voices]
        if phys_others and not any("面对面在场" in n for n in nails):
            nails.append(f"{'、'.join(phys_others)}此刻与主角面对面在场，直接开口对话，绝不写成从通讯频道传声")
        for cname, gender in (gender_map or {}).items():
            if pov == "first_person" and protag and cname == protag:
                # Protagonist narrates as "我" in first-person mode; never tell the model to call her "她" in narration.
                continue
            cid = (id_map or {}).get(cname, "")
            id_mentioned = bool(cid and (f"编号{cid}" in blk.surface_play or f"编号 {cid}" in blk.surface_play or any(cid in m for m in mentioned)))
            if cname not in mentioned and cname not in blk.surface_play and not id_mentioned:
                continue
            pronoun = "她" if gender == "女" else "他"
            other = "他" if gender == "女" else "她"
            honorific_guard = f"，平时直呼名字即可，严禁写成“{other}”或“{cname[0]}先生/大哥/公子”等男性称谓" if gender == "女" else f"，绝不写成“{other}”"
            rule = f"{cname}为{gender}性，代词一律用“{pronoun}”{honorific_guard}"
            if not any(cname in n and pronoun in n for n in nails):
                nails.append(rule)
        updated_blocks.append(DramaticSceneBlock(
            block_id=blk.block_id,
            location=blk.location,
            present_cast=blk.present_cast,
            offstage_voices=blk.offstage_voices,
            surface_play=blk.surface_play,
            undercurrent_slip=blk.undercurrent_slip,
            petty_subtext=blk.petty_subtext,
            micro_detours=blk.micro_detours,
            dialogue_asymmetry=blk.dialogue_asymmetry,
            fact_nails=tuple(nails[:9]),
            emotion_register=blk.emotion_register,
            target_words=blk.target_words,
            opening_seed=blk.opening_seed,
        ))
    return DramaticChapterPlan(
        chapter=plan.chapter,
        title=plan.title,
        objective=plan.objective,
        opening_300_hook=plan.opening_300_hook,
        emotion_wave=plan.emotion_wave,
        micro_payoff=plan.micro_payoff,
        blocks=tuple(updated_blocks),
        chapter_hook=plan.chapter_hook,
        jargon_budget=plan.jargon_budget,
        progression_tick=plan.progression_tick,
        hard_constraints=plan.hard_constraints,
        prev_hook_resolution=plan.prev_hook_resolution,
        volume_id=plan.volume_id,
        phase_code=plan.phase_code,
        is_epilogue=plan.is_epilogue,
        pov_mode=plan.pov_mode,
        protagonist_name=plan.protagonist_name,
        source=plan.source,
    )


@dataclass(frozen=True)
class ChapterHook:
    """Mandatory Fanqie chapter-end hook — replaces V4's deleted ending_question."""

    hook_type: str
    hook_payload: str
    target_next_open: str = ""

    def __post_init__(self) -> None:
        ht = str(self.hook_type or "").strip()
        if ht not in HOOK_TYPES:
            raise ValueError(f"unsupported_hook_type:{ht or 'missing'}")
        object.__setattr__(self, "hook_type", ht)
        object.__setattr__(self, "hook_payload", _req_text(self.hook_payload, "hook_payload"))
        object.__setattr__(self, "target_next_open", _opt_text(self.target_next_open))

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "ChapterHook":
        if not isinstance(raw, Mapping):
            raise TypeError("chapter_hook_mapping_required")
        ht = str(raw.get("hook_type") or "choice_or_question").strip()
        if ht not in HOOK_TYPES:
            ht = "choice_or_question"
        return cls(
            hook_type=ht,
            hook_payload=str(raw.get("hook_payload") or raw.get("payload") or raw.get("hook") or ""),
            target_next_open=str(raw.get("target_next_open") or raw.get("next_open") or ""),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DramaticSceneBlock:
    """One 700-900 char relay block sized to fit inside the CoT-pollution freshness window."""

    block_id: str
    location: str
    present_cast: tuple[str, ...]
    surface_play: str
    fact_nails: tuple[str, ...]
    offstage_voices: tuple[str, ...] = ()
    undercurrent_slip: str = ""
    petty_subtext: tuple[str, ...] = ()
    micro_detours: tuple[str, ...] = ()
    dialogue_asymmetry: str = ""
    emotion_register: str = "banter_friction"
    target_words: int = 780
    opening_seed: str = ""

    def __post_init__(self) -> None:
        object.__setattr__(self, "block_id", _req_text(self.block_id, "block_id"))
        object.__setattr__(self, "location", _req_text(self.location, "location"))
        cast = _clean_cast_names(self.present_cast, limit=8)
        if not cast:
            raise ValueError("present_cast_required")
        object.__setattr__(self, "present_cast", cast)
        object.__setattr__(self, "offstage_voices", _clean_cast_names(self.offstage_voices, limit=6))
        object.__setattr__(self, "surface_play", _req_text(self.surface_play, "surface_play"))
        nails = _str_tuple(self.fact_nails, limit=10)
        if not nails:
            raise ValueError("fact_nails_required")
        object.__setattr__(self, "fact_nails", nails)
        object.__setattr__(self, "undercurrent_slip", _opt_text(self.undercurrent_slip))
        object.__setattr__(self, "petty_subtext", _str_tuple(self.petty_subtext, limit=6))
        object.__setattr__(self, "micro_detours", _str_tuple(self.micro_detours, limit=5))
        object.__setattr__(self, "dialogue_asymmetry", _opt_text(self.dialogue_asymmetry))
        reg = str(self.emotion_register or "banter_friction").strip()
        if reg not in EMOTION_REGISTERS:
            reg = "banter_friction"
        object.__setattr__(self, "emotion_register", reg)
        try:
            tw = int(self.target_words)
        except (TypeError, ValueError):
            tw = 780
        object.__setattr__(self, "target_words", max(600, min(1150, tw)))
        object.__setattr__(self, "opening_seed", normalize_chinese_quotes(_opt_text(self.opening_seed)))

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any], *, index: int = 1) -> "DramaticSceneBlock":
        if not isinstance(raw, Mapping):
            raise TypeError("dramatic_scene_block_mapping_required")
        return cls(
            block_id=str(raw.get("block_id") or raw.get("id") or f"blk-{index}"),
            location=str(raw.get("location") or raw.get("scene_anchor") or "当前场景"),
            present_cast=raw.get("present_cast") or raw.get("cast") or (),
            offstage_voices=raw.get("offstage_voices") or (),
            surface_play=str(raw.get("surface_play") or raw.get("action") or ""),
            undercurrent_slip=str(raw.get("undercurrent_slip") or ""),
            petty_subtext=raw.get("petty_subtext") or (),
            micro_detours=raw.get("micro_detours") or (),
            dialogue_asymmetry=str(raw.get("dialogue_asymmetry") or ""),
            fact_nails=raw.get("fact_nails") or (),
            emotion_register=str(raw.get("emotion_register") or "banter_friction"),
            target_words=raw.get("target_words", 780),
            opening_seed=str(raw.get("opening_seed") or ""),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class DramaticChapterPlan:
    """V5 commercial human-feel chapter plan (2-3 relay blocks + mandatory hook)."""

    chapter: int
    title: str
    objective: str
    opening_300_hook: str
    emotion_wave: str
    micro_payoff: str
    blocks: tuple[DramaticSceneBlock, ...]
    chapter_hook: ChapterHook
    jargon_budget: tuple[str, ...] = ()
    progression_tick: str = ""
    hard_constraints: tuple[str, ...] = ()
    prev_hook_resolution: str = ""
    volume_id: str = ""
    phase_code: str = ""
    is_epilogue: bool = False
    pov_mode: str = "third_person_close"
    protagonist_name: str = ""
    source: str = "v5.dramatic_authormind"

    def __post_init__(self) -> None:
        if type(self.chapter) is not int or self.chapter < 1:
            raise ValueError("chapter_required")
        object.__setattr__(self, "title", _req_text(self.title, "title"))
        object.__setattr__(self, "objective", _req_text(self.objective, "objective"))
        object.__setattr__(self, "opening_300_hook", _req_text(self.opening_300_hook, "opening_300_hook"))
        object.__setattr__(self, "emotion_wave", _req_text(self.emotion_wave, "emotion_wave"))
        object.__setattr__(self, "micro_payoff", _req_text(self.micro_payoff, "micro_payoff"))
        blocks = tuple(self.blocks or ())
        if self.is_epilogue:
            if len(blocks) != 1:
                raise ValueError(f"epilogue_blocks_must_be_1:got_{len(blocks)}")
        elif not 2 <= len(blocks) <= 5:
            raise ValueError(f"dramatic_blocks_must_be_2_to_5:got_{len(blocks)}")
        if any(not isinstance(b, DramaticSceneBlock) for b in blocks):
            raise TypeError("dramatic_scene_block_required")
        object.__setattr__(self, "blocks", blocks)
        if not isinstance(self.chapter_hook, ChapterHook):
            raise TypeError("chapter_hook_required")
        max_jargon = 2 if self.chapter <= 3 else 4
        object.__setattr__(self, "jargon_budget", _str_tuple(self.jargon_budget, limit=max_jargon))
        object.__setattr__(self, "progression_tick", _opt_text(self.progression_tick))
        object.__setattr__(self, "hard_constraints", _str_tuple(self.hard_constraints, limit=10))
        object.__setattr__(self, "prev_hook_resolution", _opt_text(self.prev_hook_resolution))
        object.__setattr__(self, "volume_id", _opt_text(self.volume_id))
        object.__setattr__(self, "phase_code", _opt_text(self.phase_code))
        object.__setattr__(self, "is_epilogue", bool(self.is_epilogue))
        pm = str(self.pov_mode or "third_person_close").strip()
        if pm not in POV_MODES:
            pm = "third_person_close"
        object.__setattr__(self, "pov_mode", pm)
        object.__setattr__(self, "protagonist_name", _opt_text(self.protagonist_name))
        object.__setattr__(self, "source", _opt_text(self.source) or "v5.dramatic_authormind")

    @property
    def all_fact_nails(self) -> tuple[str, ...]:
        seen: list[str] = []
        for blk in self.blocks:
            for nail in blk.fact_nails:
                if nail not in seen:
                    seen.append(nail)
        return tuple(seen)

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter": self.chapter,
            "title": self.title,
            "objective": self.objective,
            "opening_300_hook": self.opening_300_hook,
            "emotion_wave": self.emotion_wave,
            "micro_payoff": self.micro_payoff,
            "jargon_budget": list(self.jargon_budget),
            "progression_tick": self.progression_tick,
            "hard_constraints": list(self.hard_constraints),
            "prev_hook_resolution": self.prev_hook_resolution,
            "volume_id": self.volume_id,
            "phase_code": self.phase_code,
            "is_epilogue": self.is_epilogue,
            "pov_mode": self.pov_mode,
            "protagonist_name": self.protagonist_name,
            "blocks": [b.to_dict() for b in self.blocks],
            "chapter_hook": self.chapter_hook.to_dict(),
            "source": self.source,
        }

    def to_legacy_chapter_plan_dict(self) -> dict[str, Any]:
        """Project into V4 canonical ChapterPlan / EventGraph dict for seamless compatibility."""
        beats = []
        for idx, blk in enumerate(self.blocks, 1):
            trigger = self.opening_300_hook if idx == 1 else f"承接上一拍：{self.blocks[idx - 2].surface_play[:40]}"
            obstacle = blk.dialogue_asymmetry or (blk.petty_subtext[0] if blk.petty_subtext else "双方小算盘错位")
            consequence = (
                self.chapter_hook.hook_payload
                if idx == len(self.blocks)
                else (blk.undercurrent_slip or f"完成本拍拉扯并留下新压力")
            )
            beats.append({
                "id": blk.block_id,
                "purpose": blk.petty_subtext[0] if blk.petty_subtext else self.objective[:60],
                "trigger": trigger,
                "action": blk.surface_play,
                "obstacle": obstacle,
                "constraint": "；".join(blk.fact_nails[:2]),
                "consequence": consequence,
            })
        cast_names: list[str] = []
        for blk in self.blocks:
            for c in blk.present_cast:
                if c not in cast_names:
                    cast_names.append(c)
        return {
            "title": self.title,
            "objective": self.objective,
            "beats": beats,
            "ending_question": self.chapter_hook.hook_payload,
            "hard_constraints": list(self.hard_constraints) + list(self.all_fact_nails[:4]),
            "selected_cast": [{"character_id": c, "label": c} for c in cast_names],
            "used_events": [b["action"] for b in beats],
            "advanced_threads": [x for x in (self.progression_tick, self.chapter_hook.hook_payload) if x],
        }

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any], *, chapter: int | None = None) -> "DramaticChapterPlan":
        if not isinstance(raw, Mapping):
            raise TypeError("dramatic_chapter_plan_mapping_required")
        ch = int(chapter if chapter is not None else raw.get("chapter", 0))
        raw_blocks = raw.get("blocks") or raw.get("scene_blocks") or ()
        if isinstance(raw_blocks, Mapping) or isinstance(raw_blocks, (str, bytes)):
            raw_blocks = ()
        blocks = tuple(
            DramaticSceneBlock.from_mapping(item, index=i)
            for i, item in enumerate(raw_blocks, 1)
            if isinstance(item, Mapping)
        )
        hook_raw = raw.get("chapter_hook")
        if isinstance(hook_raw, str):
            hook = ChapterHook("choice_or_question", hook_raw)
        elif isinstance(hook_raw, Mapping):
            hook = ChapterHook.from_mapping(hook_raw)
        else:
            raise ValueError("chapter_hook_required")
        return cls(
            chapter=ch,
            title=str(raw.get("title") or ""),
            objective=str(raw.get("objective") or ""),
            opening_300_hook=str(raw.get("opening_300_hook") or ""),
            emotion_wave=str(raw.get("emotion_wave") or ""),
            micro_payoff=str(raw.get("micro_payoff") or ""),
            jargon_budget=raw.get("jargon_budget") or (),
            progression_tick=str(raw.get("progression_tick") or ""),
            hard_constraints=raw.get("hard_constraints") or (),
            prev_hook_resolution=str(raw.get("prev_hook_resolution") or ""),
            volume_id=str(raw.get("volume_id") or ""),
            phase_code=str(raw.get("phase_code") or ""),
            is_epilogue=bool(raw.get("is_epilogue", False)),
            pov_mode=str(raw.get("pov_mode") or "third_person_close"),
            protagonist_name=str(raw.get("protagonist_name") or ""),
            blocks=blocks,
            chapter_hook=hook,
            source=str(raw.get("source") or "v5.dramatic_authormind"),
        )


@dataclass(frozen=True)
class PayoffLedgerEntry:
    chapter: int
    title: str
    hook_type: str
    hook_payload: str
    prev_hook_answered: bool
    emotion_wave: str
    micro_payoff: str
    jargon_used: tuple[str, ...] = ()
    progression_tick: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any]) -> "PayoffLedgerEntry":
        return cls(
            chapter=int(raw["chapter"]),
            title=str(raw.get("title", "")),
            hook_type=str(raw.get("hook_type", "choice_or_question")),
            hook_payload=str(raw.get("hook_payload", "")),
            prev_hook_answered=bool(raw.get("prev_hook_answered", True)),
            emotion_wave=str(raw.get("emotion_wave", "")),
            micro_payoff=str(raw.get("micro_payoff", "")),
            jargon_used=_str_tuple(raw.get("jargon_used", ()), limit=6),
            progression_tick=str(raw.get("progression_tick", "")),
        )


class ReaderPayoffLedger:
    """Cross-chapter Fanqie pacing, hook-debt, and anti-fatigue tracker (sidecar only)."""

    def __init__(self, entries: Sequence[PayoffLedgerEntry] = ()) -> None:
        self._entries: list[PayoffLedgerEntry] = list(entries)

    @property
    def entries(self) -> tuple[PayoffLedgerEntry, ...]:
        return tuple(self._entries)

    @property
    def last_entry(self) -> PayoffLedgerEntry | None:
        return self._entries[-1] if self._entries else None

    def record_plan(self, plan: DramaticChapterPlan, *, prev_hook_answered: bool = True) -> PayoffLedgerEntry:
        entry = PayoffLedgerEntry(
            chapter=plan.chapter,
            title=plan.title,
            hook_type=plan.chapter_hook.hook_type,
            hook_payload=plan.chapter_hook.hook_payload,
            prev_hook_answered=bool(prev_hook_answered),
            emotion_wave=plan.emotion_wave,
            micro_payoff=plan.micro_payoff,
            jargon_used=plan.jargon_budget,
            progression_tick=plan.progression_tick,
        )
        self._entries = [e for e in self._entries if e.chapter != entry.chapter]
        self._entries.append(entry)
        self._entries.sort(key=lambda e: e.chapter)
        return entry

    def is_crisis_fatigued(self) -> bool:
        """True if the most recent chapter was pure crisis/anxiety without relief."""
        last = self.last_entry
        if last is None:
            return False
        blob = f"{last.emotion_wave} {last.micro_payoff}"
        return bool(_CRISIS_KEYWORDS_RE.search(blob) and not _RELIEF_KEYWORDS_RE.search(blob))

    def recommend_next_hook_type(self, next_chapter: int) -> str:
        """V5.5 deterministic multi-hook rotator: forbids consecutive duplicates and caps door_kick_in."""
        recent = [e.hook_type for e in self._entries[-3:] if e.hook_type]
        last_hook = recent[-1] if recent else ""
        # Cap door_kick_in to at most once every 3 chapters
        recent_has_door = "door_kick_in" in recent[-2:]
        start_idx = max(0, int(next_chapter) - 1) % len(HOOK_ROTATION_ORDER)
        for offset in range(len(HOOK_ROTATION_ORDER)):
            cand = HOOK_ROTATION_ORDER[(start_idx + offset) % len(HOOK_ROTATION_ORDER)]
            if cand == last_hook:
                continue
            if cand == "door_kick_in" and recent_has_door:
                continue
            if cand not in recent[-2:]:
                return cand
        for cand in HOOK_ROTATION_ORDER:
            if cand != last_hook and not (cand == "door_kick_in" and recent_has_door):
                return cand
        return "comic_reversal"

    def needs_emotional_breakthrough(self) -> bool:
        """True if the last 4 chapters lacked a quiet, prop-free emotional deepening beat."""
        if len(self._entries) < 4:
            return False
        window = self._entries[-4:]
        return not any(
            _INTIMACY_KEYWORDS_RE.search(f"{e.emotion_wave} {e.micro_payoff} {e.hook_payload}")
            or e.hook_type in ("emotional_bomb", "relational_shift")
            for e in window
        )

    def needs_power_progression(self) -> bool:
        """True if the last 6 chapters lacked a concrete protagonist capability/leverage step."""
        if len(self._entries) < 6:
            return False
        window = self._entries[-6:]
        return not any(
            _UPGRADE_KEYWORDS_RE.search(f"{e.progression_tick} {e.micro_payoff} {e.hook_payload}")
            or e.hook_type == "power_upgrade"
            for e in window
        )

    def next_chapter_directives(self, next_chapter: int) -> list[str]:
        """Generate crisp Fanqie + Lobotomy pacing constraints for the upcoming chapter."""
        notes: list[str] = []
        if next_chapter == 1:
            notes.append(
                "【第 1 章零前提入场法则（零前提冷开场，彻底杜绝“像从书的半截开写”！）】"
                "第 1 拍（约 850-1000 字）只允许主角独自醒来/入场：从身体体感、束缚与眼前环境写起，回忆刚刚发生的入局契机，"
                "自然冒出和读者完全同步的疑问与心虚吐槽——严禁在第 1 拍提前提没出场的其他人名/编号，严禁一开局就吵读者从未看过的旧账或内部梗！"
                "直到第 2 拍才让唯一一位核心对手推门入场（全章在场活跃人物严格限 2 人），第 3-4 拍再现场演清 1-2 个道具/规则的物理后果并打出一次爽利反咬。"
            )
        elif next_chapter == 2:
            notes.append(
                "【番茄黄金第 2 章铁律】前 400 字正面接住第 1 章章尾钩子，亮出主角与众不同的破局脑回路/底牌或核心搭档碰撞，"
                "必须给读者拿到第一个看得见、拍腿叫绝的反杀小爽点或强情绪反差回报；新概念词不超过 2 个。"
            )
        elif next_chapter == 3:
            notes.append(
                "【番茄黄金第 3 章铁律】完成开篇第一个完整小闭环，同时把全书可视化长期进度条/阶段期待感立死，"
                "章尾抛出更大的新悬念或新问题人物。"
            )
        last = self.last_entry
        if last is not None and last.hook_payload:
            notes.append(
                f"【上章钩子欠债（第 1 拍前 400 字必接）】第 {last.chapter} 章末尾留下的钩子是"
                f"「{last.hook_payload}」，本章开篇必须正面回应或顺势引爆，绝不装作没发生。"
            )
        # V5.5 Multi-Hook Rotation Lock
        rec_hook = self.recommend_next_hook_type(next_chapter)
        rec_desc = HOOK_TYPE_GUIDES.get(rec_hook, "")
        if last is not None and last.hook_type:
            ban_extra = "（尤其严禁再写“远处传来脚步/门开/墙裂”的 door_kick_in 模板！）" if last.hook_type == "door_kick_in" else ""
            notes.append(
                f"【V5.5 钩子多元轮换铁律】上一章已用 `{last.hook_type}`，本章严禁重复同类型钩子{ban_extra}；"
                f"本章优先采用 `{rec_hook}`——{rec_desc}。"
            )
        if self.is_crisis_fatigued():
            notes.append(
                "【防危机疲劳强制换气】上一章偏压抑紧张，本章表层主戏务必切回轻松互损、生活烟火、小聪明占便宜"
                "或人物关系温差反差萌，禁止连续两章纯焦虑/纯故障抢修。"
            )
        if self.needs_emotional_breakthrough():
            notes.append(
                "【V5.5 脱道具走心私密高光配额】最近 4 章多在表层道具摩擦与嘴炮周旋，本章必须安排至少 1 拍**脱掉招牌道具与嘴硬外壳的安静私密对手戏**："
                "少拽手腕、少甩道具，通过一句卸下防备的真话、笨拙护短、或戳破旧心结的沉默拉扯，让核心人物之间的羁绊实打实往前推进一格！"
            )
        if self.needs_power_progression():
            notes.append(
                "【V5.5 主角筹码与能力阶梯】最近 6 章主角筹码增长偏慢，本章务必让主角实打实拿到一项看得见的新杠杆"
                "（如反夺部分权限、摸透新规矩暗门、收服/撬动关键盟友、或升级核心底牌），绝不只靠嘴硬原地打转！"
            )
        recent_titles = [e.title for e in self._entries[-6:] if e.title]
        if recent_titles:
            notes.append(
                "【禁用重复旧章名】近几章已用章名（本章 `title` 必须全新不重名）："
                + "、".join(f"《{t}》" for t in recent_titles)
            )
        return notes

    def to_dict(self) -> dict[str, Any]:
        return {"entries": [e.to_dict() for e in self._entries]}

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any] | None) -> "ReaderPayoffLedger":
        if not isinstance(raw, Mapping):
            return cls()
        rows = raw.get("entries") or ()
        return cls([PayoffLedgerEntry.from_dict(r) for r in rows if isinstance(r, Mapping)])


def _repair_inner_json_quotes(blob: str) -> str:
    """Repair unescaped ASCII quotes inside Chinese JSON string values + trailing/double commas."""
    s = re.sub(r",\s*,+", ",", blob)
    s = re.sub(r",\s*([}\]])", r"\1", s)
    out: list[str] = []
    in_str = False
    escaped = False
    inner_open = True
    n = len(s)
    for i, ch in enumerate(s):
        if escaped:
            out.append(ch)
            escaped = False
            continue
        if ch == "\\" and in_str:
            out.append(ch)
            escaped = True
            continue
        if ch == '"':
            if not in_str:
                in_str = True
                inner_open = True
                out.append(ch)
            else:
                # Look ahead to next non-whitespace char: valid closing JSON quote is ONLY followed by , : } ] or EOF
                j = i + 1
                while j < n and s[j] in " \t\r\n":
                    j += 1
                nxt = s[j] if j < n else ""
                if nxt in (",", ":", "}", "]", ""):
                    in_str = False
                    out.append(ch)
                else:
                    out.append("“" if inner_open else "”")
                    inner_open = not inner_open
            continue
        out.append(ch)
    return "".join(out)


def _extract_json_object(raw_text: str) -> dict[str, Any]:
    text = str(raw_text or "").strip()
    if "</think>" in text:
        text = text.split("</think>", 1)[1].strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fence:
        text = fence.group(1).strip()
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("dramatic_plan_json_not_found")
    blob = text[start : end + 1]
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        cleaned = re.sub(r",\s*([}\]])", r"\1", blob)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            repaired = _repair_inner_json_quotes(cleaned)
            return json.loads(repaired)


def build_dramatic_author_prompt(
    *,
    chapter: int,
    book_title: str,
    premise: str,
    cast_cards: Sequence[str],
    world_axioms: Sequence[str],
    chapter_seed: str,
    affordance_summary: str = "",
    payoff_ledger: ReaderPayoffLedger | None = None,
    previous_tail: str = "",
    block_count: int | None = None,
    target_block_words: int | None = None,
    macro_directive: Any | None = None,
    pov_mode: str = "third_person_close",
    protagonist_name: str = "",
    recent_facts: Sequence[str] = (),
    glossary_directive: str = "",
    catalyst_directive: str = "",
) -> tuple[str, str]:
    """Build (user_prompt, chinese_showrunner_think_prefill) for V5 Dramatic AuthorMind.

    Supports dynamic 2-4 block sizing driven by ``VolumePhaseDirective`` so WriterMind
    chapter length scales naturally with plot weight instead of padding to a fixed KPI.
    """
    if macro_directive is not None:
        if block_count is None:
            block_count = int(getattr(macro_directive, "recommended_blocks", 3))
        if target_block_words is None:
            target_block_words = int(getattr(macro_directive, "recommended_block_words", 800))
    resolved_blocks = max(2, min(5, int(block_count if block_count is not None else 3)))
    resolved_words = max(650, min(1150, int(target_block_words if target_block_words is not None else 800)))
    ledger_obj = payoff_ledger if payoff_ledger is not None else ReaderPayoffLedger()
    recommended_hook = ledger_obj.recommend_next_hook_type(chapter)
    directives = ledger_obj.next_chapter_directives(chapter)
    # V5.5 Retired-Prop Weight Suppression: prevent broken/decommissioned props from haunting later volumes
    retired_notes = [
        c for c in list(cast_cards) + list(world_axioms)
        if _RETIRED_PROP_HINT_RE.search(str(c))
    ]
    if retired_notes:
        directives = list(directives) + [
            "【V5.5 已退场道具降权锁】人物卡/公理中标明“已断/已毁/拆下/退场/收进兜里”的旧物件严禁再当成正在佩戴或激活的常规武器反复刷屏，除非本章剧情明确需要动用其残片！"
        ]
    if macro_directive is not None:
        directives = list(getattr(macro_directive, "prompt_directives", ()) or ()) + list(directives)
    user_lines = [
        f"你是资深番茄爆款网文主编兼活人节奏编剧。请为《{book_title}》第 {chapter} 章输出一份【V5 活人戏剧章纲 JSON】。",
        f"\n【作品核心卖点】\n{premise.strip()}",
        "\n【本场可用人物卡片】\n" + "\n".join(f"- {c}" for c in cast_cards),
        "\n【世界硬公理（不可违背）】\n" + "\n".join(f"- {a}" for a in world_axioms[:8]),
        f"\n【本章剧情种子与推进目标】\n{chapter_seed.strip()}",
    ]
    if affordance_summary.strip():
        user_lines.append(f"\n【确定性世界可执行边界（AffordanceDiff）】\n{affordance_summary.strip()}")
    if previous_tail.strip():
        user_lines.append(f"\n【上章末尾实写摘录（紧接此处）】\n{previous_tail.strip()[-400:]}")
    if recent_facts:
        user_lines.append(
            "\n【前几章已落盘硬事实（严禁时间线吃书或改口）】\n"
            + "\n".join(f"- {f}" for f in recent_facts[:6])
        )
    if directives:
        user_lines.append("\n【全书宏观相位与番茄签约硬指令】\n" + "\n".join(f"- {d}" for d in directives))
    if glossary_directive.strip():
        user_lines.append("\n" + glossary_directive.strip())

    used_titles: list[str] = [book_title]
    if payoff_ledger is not None:
        for ent in payoff_ledger.entries:
            if ent.title and ent.title not in used_titles:
                used_titles.append(ent.title)
    avoid_titles_str = "、".join(f"《{t}》" for t in used_titles[-8:])

    resolved_pov = pov_mode if pov_mode in POV_MODES else "third_person_close"
    resolved_protag = protagonist_name.strip() or infer_protagonist_name(cast_cards)
    if resolved_pov == "first_person":
        pov_rule_line = (
            f"4. 【视角铁律：纯第一人称“我”】本书锁定**第一人称“我”视角**（“我”就是主角「{resolved_protag or '主角'}」本人）！"
            f"第 1 块的 `opening_seed` 必须是紧接上章结尾之后的**全新下一秒动作或吐槽**（1–2 句短促口语、约 25–65 字，用“我”自述，绝不能照抄或复述上章末尾的句子，也绝不能用第三人称「{resolved_protag or '主角'}/她」做旁白！）。第 2 块起 `opening_seed` 必须留空 `\"\"`。"
        )
        pov_think_hint = f"全程纯第一人称“我”（主角即{resolved_protag or '我'}），opening_seed 必须是全新下一秒起笔，绝不复述上章尾句；"
    else:
        pov_rule_line = (
            "4. 【视角铁律：纯第三人称紧贴主角】第 1 块的 `opening_seed` 必须是紧接上章结尾之后的**全新下一秒动作**（1–2 句短促口语、约 25–60 字，严禁照抄上章尾句，严禁出现旁白“我”）。第 2 块起 `opening_seed` 必须留空 `\"\"`。"
        )
        pov_think_hint = "全程纯第三人称紧贴主角，opening_seed 必须是全新下一秒起笔，严禁复述上章尾句，严禁出现旁白“我”；"

    if chapter == 1:
        block_cast_rule = (
            f"1. 彻底抛弃僵硬的工单压缩！全章排正好 {resolved_blocks} 个舒展场景块（`blocks`，每块约 {resolved_words} 纯汉字，放开呼吸感绝不赶场）：\n"
            "   - **第 1 块（零前提开场）**：只写主角一个人从物理体感苏醒、试探束缚/环境、理清“自己为什么在这儿”，让新读者与主角站在同一条起跑线！严禁在第 1 块提前塞入没出场的其他人名/编号或读者没看过的旧账；\n"
            "   - **第 2 块起**：只让**唯一一位**对手推门入场（全章在场严格限 2 人），通过实时对话交锋与现场试错把核心道具/规则演明白，每块推进不同阶段绝不重复！"
        )
        think_block_hint = "1) 第 1 块务必写主角零前提独自苏醒摸索处境（绝不提前甩没出场的人名和旧账），第 2 块起再让唯一一位核心对手入场展开双人实时交锋；"
    else:
        block_cast_rule = (
            f"1. 彻底抛弃“5 拍工程工单”！全章只排正好 {resolved_blocks} 个戏剧场景块（`blocks`，每块约 {resolved_words} 纯汉字，整章自然随拍数动态成型，放开呼吸感绝不压字赶场），"
            "**严禁任何一块变成“主角一个人对着屏幕发呆/纠结”的独角戏**——每一块都必须有实打实的**双人或小群像实时对话交锋**；"
            "同时**每块在场活跃说话人严格控制在 2–4 人**（切忌把 6–7 个角色挤在同一拍大乱斗导致武器道具串手，其余人分拍出场），每块推进不同阶段，**绝不把同一事件或同一私心句子复制到多个块里**！"
        )
        think_block_hint = "1) 每一块都必须有实打实的双人实时对话交锋，绝不安排主角一个人发呆纠结一整块；"

    user_lines.append(f"""
【核心排纲纪律（必须严格遵守）】
{block_cast_rule}
2. 采用《脑叶》双层结构：
   - `surface_play`（表层主戏）：写轻松好读、带活人毛边与嘴硬反差的对峙摩擦/利益扯皮/情感拉扯；
   - `undercurrent_slip`（里层暗线）：只在对话或走神里**顺嘴漏出半截**世界异变/历史旧账/隐藏权限真相，且**每块漏出的信息必须递进不重复**。
3. 每个块必须写清 `fact_nails`（3–5 条极简大白话事实钉子，明确写死谁在场、谁离场、谁压制谁、关键物件状态），**`opening_300_hook` 和 `opening_seed` 也必须 100% 遵守角色立场与分工，绝不能写反**！
{pov_rule_line}
5. 最后一块必须把 `chapter_hook` 作为本块后半段的核心对手戏实打实演出来（绝不把钩子留到最后一句一笔带过或写漏），让读者读完最后一句立刻想点下一章。`chapter_hook.hook_type` 必须从 `comic_reversal / secret_reveal / emotional_bomb / relational_shift / power_upgrade / door_kick_in / micro_twist / payoff_cliff / choice_or_question` 中按剧情实质精准选择（优先用推荐类型 `{recommended_hook}`，严禁每章机械照抄 `door_kick_in`！）。
6. 【全题材白开水＋反俗套＋零幽灵路人铁律】`opening_300_hook`、`opening_seed`、`surface_play` 必须写得**平庸、直白、通俗易懂**，严禁堆砌暗黑花哨比喻（如“像烧红的烙铁”“像死老鼠”“寒光刺骨”）和廉价工业糖精（严禁写“耳根发红/耳根泛红/呼吸一滞/刀抵下巴”），也少重复“拽手腕/摆弄旧道具”的套路动作，用具体的生活怪癖、规则漏洞、笨拙真心和活人情绪代替！同时**严格只使用本场人物卡中列出的姓名与编号，绝不凭空编造名单外的其他数字编号**，凡首次登场的人物务必顺手交代外形与关系！
7. 严禁照抄下面模板里的说明文字，严禁出现英文词或学术论文标题腔。**本章标题（`title`）必须是 5–13 个汉字的全新具体网文章名，优先直接沿用细纲给出的鲜活标题方向，严禁与书名或前章标题重名，也严禁反复套用“XX里谁先XX”模板（禁止使用：{avoid_titles_str}）**；对白一律使用中文双引号 `“...”`，严禁用英文单引号 `'...'` 或中文单引号 `‘...’` 做对白；避免在同一块里引入与核心设定词高度谐音的道具名。

请严格只输出一个合法 JSON 对象（不要 markdown 以外的多余解释），键名与类型如下：
{{
  "title": "...",
  "objective": "...",
  "opening_300_hook": "...",
  "emotion_wave": "...",
  "micro_payoff": "...",
  "jargon_budget": ["...", "..."],
  "progression_tick": "...",
  "prev_hook_resolution": "",
  "hard_constraints": ["...", "..."],
  "blocks": [
    {{
      "block_id": "blk-1",
      "location": "...",
      "present_cast": ["..."],
      "offstage_voices": ["..."],
      "surface_play": "...",
      "undercurrent_slip": "...",
      "petty_subtext": ["...", "..."],
      "micro_detours": ["...", "...", "..."],
      "dialogue_asymmetry": "...",
      "fact_nails": ["...", "...", "..."],
      "emotion_register": "anxious_drift",
      "target_words": {resolved_words},
      "opening_seed": "..."
    }}
  ],
  "chapter_hook": {{
    "hook_type": "{recommended_hook}",
    "hook_payload": "...",
    "target_next_open": "..."
  }}
}}""")

    catalyst_whisper = f"\n{catalyst_directive.strip()}\n" if catalyst_directive.strip() else ""
    think_prefill = (
        f"别切英文写工单，直接用中文网文主编脑子敲定《{book_title}》第 {chapter} 章的 {resolved_blocks} 块活人章纲（每块约 {resolved_words} 字）："
        f"0) {pov_think_hint}"
        f"{think_block_hint}"
        "2) 第 1 块的 opening_300_hook 与 opening_seed 必须用平庸白开水起笔，严守立场与站位；凡首次登场的新人物必须顺手交代清外形与和主角的旧关系，绝不乱编名单外的幽灵编号；"
        "3) 各块的事件、暗线和 micro_detours 必须递进不重复，最后一块必须把章尾钩子实打实演出来；"
        f"4) 绝不照抄说明文字。{catalyst_whisper}直接输出规范 JSON。\n</think>\n"
    )
    return "\n".join(user_lines), think_prefill


def strip_echoed_opening_seed(
    plan: DramaticChapterPlan,
    previous_tail: str,
    *,
    id_map: Mapping[str, str] | None = None,
    retired_prop_terms: Sequence[str] = (),
    chapter_seed: str = "",
) -> DramaticChapterPlan:
    """Clear Block 1's opening_seed if AuthorMind echoed previous_tail, addressed an absent ID,
    or leaked an unrequested retired prop into the opening prefix (V5.7 Prefix-Copy Dominance guard)."""
    if not plan.blocks:
        return plan
    b0 = plan.blocks[0]
    seed = b0.opening_seed.strip()
    if not seed:
        return plan

    should_clear = False
    tail = re.sub(r"\s+", "", str(previous_tail or ""))
    if tail:
        seed_flat = re.sub(r"\s+", "", seed)
        prefix_hit = len(seed_flat) >= 10 and seed_flat[:10] in tail
        seed_bi = {seed_flat[i : i + 2] for i in range(max(0, len(seed_flat) - 1))}
        tail_bi = {tail[i : i + 2] for i in range(max(0, len(tail) - 1))}
        overlap = (len(seed_bi & tail_bi) / max(len(seed_bi), 1)) if seed_bi else 0.0
        if prefix_hit or overlap >= 0.42:
            should_clear = True

    # Guard against cross-chapter ID bleed in opening_seed (e.g. calling protagonist "编号 05" when 05 is absent)
    if not should_clear and id_map and plan.pov_mode == "first_person":
        present_set = set(b0.present_cast)
        for cname, cid in id_map.items():
            if not cid or cname == plan.protagonist_name or cname in present_set or cname in seed:
                continue
            if re.search(rf"(?:编号|代号)\s*{re.escape(cid)}[，,：:！!…\s]+(?:你|您)", seed):
                should_clear = True
                break

    # V5.7 Guard against retired-prop prefix-copy dominance: if opening_seed drags a retired prop into Block 1's prefix
    # when chapter_seed did NOT explicitly ask for it, clear opening_seed so Stage-3 soft cooling is never overridden.
    if not should_clear and retired_prop_terms:
        cseed = str(chapter_seed or "")
        for rtok in retired_prop_terms:
            tok = str(rtok or "").strip()
            if len(tok) >= 2 and tok in seed and tok not in cseed:
                should_clear = True
                break

    if not should_clear:
        return plan
    cleaned_b0 = DramaticSceneBlock(
        block_id=b0.block_id,
        location=b0.location,
        present_cast=b0.present_cast,
        offstage_voices=b0.offstage_voices,
        surface_play=b0.surface_play,
        undercurrent_slip=b0.undercurrent_slip,
        petty_subtext=b0.petty_subtext,
        micro_detours=b0.micro_detours,
        dialogue_asymmetry=b0.dialogue_asymmetry,
        fact_nails=b0.fact_nails,
        emotion_register=b0.emotion_register,
        target_words=b0.target_words,
        opening_seed="",
    )
    return DramaticChapterPlan(
        chapter=plan.chapter,
        title=plan.title,
        objective=plan.objective,
        opening_300_hook=plan.opening_300_hook,
        emotion_wave=plan.emotion_wave,
        micro_payoff=plan.micro_payoff,
        blocks=(cleaned_b0,) + plan.blocks[1:],
        chapter_hook=plan.chapter_hook,
        jargon_budget=plan.jargon_budget,
        progression_tick=plan.progression_tick,
        hard_constraints=plan.hard_constraints,
        prev_hook_resolution=plan.prev_hook_resolution,
        volume_id=plan.volume_id,
        phase_code=plan.phase_code,
        is_epilogue=plan.is_epilogue,
        pov_mode=plan.pov_mode,
        protagonist_name=plan.protagonist_name,
        source=plan.source,
    )


class DramaticAuthorMind:
    """Executes V5 Dramatic AuthorMind over a raw completion client or callable."""

    def __init__(self, complete_fn: Callable[[str, str], str]) -> None:
        """``complete_fn(user_prompt, think_prefill) -> raw_model_output``."""
        self.complete_fn = complete_fn

    def plan_chapter(
        self,
        *,
        chapter: int,
        book_title: str,
        premise: str,
        cast_cards: Sequence[str],
        world_axioms: Sequence[str],
        chapter_seed: str,
        affordance_summary: str = "",
        payoff_ledger: ReaderPayoffLedger | None = None,
        previous_tail: str = "",
        block_count: int | None = None,
        target_block_words: int | None = None,
        macro_directive: Any | None = None,
        pov_mode: str = "third_person_close",
        protagonist_name: str = "",
        recent_facts: Sequence[str] = (),
        glossary_directive: str = "",
        catalyst_directive: str = "",
        must_ground_concepts: Sequence[Any] = (),
        gender_map_override: Mapping[str, str] | None = None,
        id_map_override: Mapping[str, str] | None = None,
        prop_map_override: Mapping[str, Sequence[str]] | None = None,
        retired_prop_terms: Sequence[str] = (),
    ) -> DramaticChapterPlan:
        resolved_pov = pov_mode if pov_mode in POV_MODES else "third_person_close"
        resolved_protag = protagonist_name.strip() or infer_protagonist_name(cast_cards)
        user_prompt, think_prefill = build_dramatic_author_prompt(
            chapter=chapter,
            book_title=book_title,
            premise=premise,
            cast_cards=cast_cards,
            world_axioms=world_axioms,
            chapter_seed=chapter_seed,
            affordance_summary=affordance_summary,
            payoff_ledger=payoff_ledger,
            previous_tail=previous_tail,
            block_count=block_count,
            target_block_words=target_block_words,
            macro_directive=macro_directive,
            pov_mode=resolved_pov,
            protagonist_name=resolved_protag,
            recent_facts=recent_facts,
            glossary_directive=glossary_directive,
            catalyst_directive=catalyst_directive,
        )
        expected_blocks = (
            int(block_count) if block_count is not None
            else (int(getattr(macro_directive, "recommended_blocks", 3)) if macro_directive is not None else 3)
        )
        merged_gender = dict(gender_map_override or {})
        merged_gender.update(extract_gender_map(cast_cards))
        merged_ids = dict(id_map_override or {})
        merged_ids.update(extract_id_map(cast_cards))
        merged_props: dict[str, tuple[str, ...]] = {
            k: tuple(v) for k, v in (prop_map_override or {}).items()
        }
        merged_props.update(extract_prop_map(cast_cards))
        last_err: Exception | None = None
        for attempt in range(3):
            suffix = (
                ""
                if attempt == 0
                else (
                    f"\n【纠错重试】上一版 JSON 校验失败（{last_err}）。"
                    f"请务必精简每条描述确保完整闭合 JSON，字符串内部一律只用中文引号“...”严禁夹杂英文半角双引号 \" ，"
                    f"确保输出正好 {expected_blocks} 个 blocks、每个块有非空 fact_nails、且有合法 chapter_hook。"
                )
            )
            raw_out = self.complete_fn(user_prompt + suffix, think_prefill)
            try:
                parsed = _extract_json_object(raw_out)
                if macro_directive is not None:
                    parsed.setdefault("volume_id", str(getattr(macro_directive, "volume_id", "")))
                    parsed.setdefault("phase_code", str(getattr(macro_directive, "phase_code", "")))
                parsed["pov_mode"] = resolved_pov
                parsed["protagonist_name"] = resolved_protag
                # Deterministic Title Deduplication & Template-Escape Guard:
                # if AuthorMind repeats an earlier title, falls into a consecutive "谁先"/"装无辜" template rut,
                # or emits an under-2-char title (Fanqie -3007), substitute the curated VolumeBeatSheet title_hint!
                prior_titles = {e.title.strip() for e in (payoff_ledger.entries if payoff_ledger else ()) if e.title.strip()}
                recent_titles = [e.title.strip() for e in (payoff_ledger.entries[-3:] if payoff_ledger else ()) if e.title.strip()]
                cand_title = str(parsed.get("title") or "").strip()
                seed_text = str(chapter_seed or "")
                seed_hint = ""
                for hint_pat in (
                    r"【第\s*\d+\s*章推进细纲[：:]\s*([^】\n]{4,20})】",
                    r"标题方向[：:]\s*([^\n｜|《》]{4,20})",
                    r"(?:章名|标题)[^《\n]{0,6}《([^》\n]{4,20})》",
                ):
                    m_hint = re.search(hint_pat, seed_text)
                    if m_hint:
                        seed_hint = m_hint.group(1).strip()
                        break
                template_rut = (
                    ("谁先" in cand_title and sum(1 for rt in recent_titles if "谁先" in rt) >= 1)
                    or ("装无辜" in cand_title and sum(1 for rt in recent_titles if "装无辜" in rt) >= 1)
                )
                if seed_hint and seed_hint not in prior_titles and (
                    len(cand_title) < 2 or cand_title in prior_titles or cand_title == book_title.strip() or template_rut
                ):
                    parsed["title"] = seed_hint
                plan = DramaticChapterPlan.from_mapping(parsed, chapter=chapter)
                # V5.3 Ch1 Block-1 Solo Orientation Lock: if seed asks for solo Block 1, prevent opponent early-entry double-door seams
                if (
                    chapter == 1
                    and len(plan.blocks) >= 3
                    and resolved_protag
                    and re.search(r"独自|纯主角|零前提", chapter_seed)
                ):
                    b0 = plan.blocks[0]
                    solo_nails = list(b0.fact_nails)
                    solo_rule = f"本拍（第1拍）仅主角「{resolved_protag}」一人独自苏醒摸索处境，其他角色尚未推门进屋，严禁提前出场或开口对话"
                    if not any("尚未推门" in n for n in solo_nails):
                        solo_nails.insert(0, solo_rule)
                    fixed_b0 = DramaticSceneBlock(
                        block_id=b0.block_id,
                        location=b0.location,
                        present_cast=(resolved_protag,),
                        offstage_voices=(),
                        surface_play=b0.surface_play,
                        undercurrent_slip=b0.undercurrent_slip,
                        petty_subtext=b0.petty_subtext,
                        micro_detours=b0.micro_detours,
                        dialogue_asymmetry="主角独自醒来摸索处境，与眼前环境/束缚/内心吐槽形成拉扯",
                        fact_nails=tuple(solo_nails[:10]),
                        emotion_register=b0.emotion_register,
                        target_words=b0.target_words,
                        opening_seed=b0.opening_seed,
                    )
                    plan = DramaticChapterPlan(
                        chapter=plan.chapter, title=plan.title, objective=plan.objective,
                        opening_300_hook=plan.opening_300_hook, emotion_wave=plan.emotion_wave,
                        micro_payoff=plan.micro_payoff, blocks=(fixed_b0,) + plan.blocks[1:],
                        chapter_hook=plan.chapter_hook, jargon_budget=plan.jargon_budget,
                        progression_tick=plan.progression_tick, hard_constraints=plan.hard_constraints,
                        prev_hook_resolution=plan.prev_hook_resolution, volume_id=plan.volume_id,
                        phase_code=plan.phase_code, is_epilogue=plan.is_epilogue,
                        pov_mode=plan.pov_mode, protagonist_name=plan.protagonist_name, source=plan.source,
                    )
                plan = strip_echoed_opening_seed(
                    plan,
                    previous_tail,
                    id_map=merged_ids,
                    retired_prop_terms=retired_prop_terms,
                    chapter_seed=chapter_seed,
                )
                return inject_gender_fact_nails(
                    plan, merged_gender, merged_ids, merged_props, must_ground_concepts=must_ground_concepts
                )
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                last_err = exc
        raise ValueError(f"dramatic_authormind_failed:{last_err}")


__all__ = [
    "HOOK_TYPES",
    "EMOTION_REGISTERS",
    "POV_MODES",
    "ChapterHook",
    "DramaticSceneBlock",
    "DramaticChapterPlan",
    "PayoffLedgerEntry",
    "ReaderPayoffLedger",
    "build_dramatic_author_prompt",
    "DramaticAuthorMind",
    "normalize_chinese_quotes",
    "extract_gender_map",
    "extract_id_map",
    "extract_prop_map",
    "infer_protagonist_name",
    "inject_gender_fact_nails",
    "strip_echoed_opening_seed",
]
