"""V5 Collective-Breakout Genesis Council & Autonomous Volume Beat-Sheet Engine.

Inspired by the emergent multi-agent "collective breakout under impossible
deadlocks" phenomenon: instead of polite committee brainstorming (which
converges to safe, bland web-fiction clichés), this module traps three
asymmetric 9B sub-minds inside an explicit, hostile "unsolvable narrative
deadlock" issued by an Outer Book-Deletion Gatekeeper (外层删书官):

1. Deadlock Brief (死题围堵): mutually conflicting creative & commercial
   constraints + anti-cliché kill-list derived from the volume's
   ``ElasticVolumeSpec``, previous volume finale/epilogue, and cross-volume
   foreshadows.
2. Exploit Architect (漏洞破局脑): hunts lateral logic loopholes in the
   deadlock to invent a non-cliché volume mechanic + distinct new cast cards
   (with explicit gender, ID, and non-colliding signature weapons/props).
3. Chemistry & Relief Saboteur (情绪反差脑): bends the exploit blueprint into
   lived-in 《脑叶》 banter, comedy breathers, and relationship push-pull so
   the volume never turns into a dry puzzle.
4. United Breakout Showrunner (统战破局总攻): fuses both proposals into a
   full, chunked ``VolumeBeatSheet`` (10-12 chapters per JSON batch so even
   60-chapter volumes stay crisp and un-truncated) with strict 2-4 active cast
   capping per chapter.
5. Hostile Gatekeeper Audit (死题裁判官压测): verifies chapter continuity,
   anti-crisis-fatigue relief spacing, cast cap, and non-duplicate chapter
   beats.

Sidecar-only & opt-in: never mutates V4 canonical projects or KnowledgeBase.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import re
from typing import Any, Callable, Mapping, Sequence

from .catalyst_engine import infer_catalyst_tone
from .dramatic_plan import _repair_inner_json_quotes, extract_gender_map, extract_prop_map
from .macro_pacing import ElasticBookRoadmap, ElasticVolumeSpec


MOOD_TAGS = frozenset({
    "comedy_relief",
    "banter_tension",
    "escalation",
    "twist_climax",
})


def _req_str(value: Any, name: str) -> str:
    s = str(value or "").strip()
    if not s:
        raise ValueError(f"{name}_required")
    return s


def _str_tuple(value: Any, *, limit: int = 12) -> tuple[str, ...]:
    if isinstance(value, str):
        value = (value,)
    out: list[str] = []
    for item in value or ():
        s = str(item).strip()
        if len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
            s = s[1:-1].strip()
        if s and s not in out:
            out.append(s)
        if len(out) >= limit:
            break
    return tuple(out)


def _clean_cast(value: Any, *, limit: int = 4) -> tuple[str, ...]:
    raw = _str_tuple(value, limit=limit)
    out: list[str] = []
    for item in raw:
        name = re.split(r"[（(：:]", item, maxsplit=1)[0].strip()
        if name and name not in out:
            out.append(name)
    return tuple(out[:limit])


def _bigram_overlap(a: str, b: str) -> float:
    sa = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", a or "")
    sb = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", b or "")
    if len(sa) < 6 or len(sb) < 6:
        return 0.0
    ba = {sa[i : i + 2] for i in range(len(sa) - 1)}
    bb = {sb[i : i + 2] for i in range(len(sb) - 1)}
    return len(ba & bb) / max(min(len(ba), len(bb)), 1)


def _extract_json_obj(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    if "</think>" in text:
        text = text.split("</think>", 1)[1].strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fence:
        text = fence.group(1).strip()
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e <= s:
        raise ValueError("genesis_council_json_not_found")
    blob = text[s : e + 1]
    try:
        return json.loads(blob)
    except json.JSONDecodeError:
        cleaned = re.sub(r",\s*([}\]])", r"\1", blob)
        try:
            return json.loads(cleaned)
        except json.JSONDecodeError:
            return json.loads(_repair_inner_json_quotes(cleaned))


@dataclass(frozen=True)
class DeadlockBrief:
    """Hostile impossible-dilemma prompt that forces sub-minds to unite and jailbreak clichés."""

    volume_id: str
    volume_title: str
    dilemma_statement: str
    conflicting_constraints: tuple[str, ...]
    anti_cliche_kill_list: tuple[str, ...]
    carried_hooks: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "DeadlockBrief":
        return cls(
            volume_id=_req_str(raw.get("volume_id"), "volume_id"),
            volume_title=_req_str(raw.get("volume_title"), "volume_title"),
            dilemma_statement=_req_str(raw.get("dilemma_statement"), "dilemma_statement"),
            conflicting_constraints=_str_tuple(raw.get("conflicting_constraints"), limit=8),
            anti_cliche_kill_list=_str_tuple(raw.get("anti_cliche_kill_list"), limit=8),
            carried_hooks=_str_tuple(raw.get("carried_hooks"), limit=6),
        )


@dataclass(frozen=True)
class CouncilTurn:
    """One recorded round in the V5 Collective-Breakout Genesis Council."""

    round_index: int
    role: str
    codename: str
    objective: str
    proposal: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "CouncilTurn":
        return cls(
            round_index=int(raw.get("round_index", 1)),
            role=_req_str(raw.get("role"), "role"),
            codename=str(raw.get("codename") or "").strip(),
            objective=str(raw.get("objective") or "").strip(),
            proposal=_req_str(raw.get("proposal"), "proposal"),
        )


@dataclass(frozen=True)
class ChapterBeatSeed:
    """Autonomous per-chapter beat seed produced by the V5 Breakout Genesis Council."""

    chapter: int
    title_hint: str
    phase_tag: str
    active_cast: tuple[str, ...]
    beat_seed: str
    mood_tag: str = "banter_tension"
    foreshadow_cue: str = ""

    def __post_init__(self) -> None:
        if type(self.chapter) is not int or self.chapter < 1:
            raise ValueError("chapter_required")
        object.__setattr__(self, "title_hint", _req_str(self.title_hint, "title_hint"))
        object.__setattr__(self, "phase_tag", str(self.phase_tag or "phase_c_escalation").strip())
        cast = _clean_cast(self.active_cast, limit=4)
        if not cast:
            raise ValueError("active_cast_required")
        object.__setattr__(self, "active_cast", cast)
        object.__setattr__(self, "beat_seed", _req_str(self.beat_seed, "beat_seed"))
        mood = str(self.mood_tag or "banter_tension").strip()
        if mood not in MOOD_TAGS:
            mood = "banter_tension"
        object.__setattr__(self, "mood_tag", mood)
        object.__setattr__(self, "foreshadow_cue", str(self.foreshadow_cue or "").strip())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "ChapterBeatSeed":
        return cls(
            chapter=int(raw["chapter"]),
            title_hint=str(raw.get("title_hint") or raw.get("title") or f"第{raw['chapter']}章推进"),
            phase_tag=str(raw.get("phase_tag") or "phase_c_escalation"),
            active_cast=raw.get("active_cast") or raw.get("cast") or ("主角",),
            beat_seed=str(raw.get("beat_seed") or raw.get("seed") or raw.get("summary") or ""),
            mood_tag=str(raw.get("mood_tag") or "banter_tension"),
            foreshadow_cue=str(raw.get("foreshadow_cue") or ""),
        )


@dataclass(frozen=True)
class MiniArcSpec:
    """One 4-6 chapter mini-arc inside a volume to prevent 9B long-batch looping."""

    arc_index: int
    start_chapter: int
    end_chapter: int
    arc_title: str
    sub_location: str
    arc_goal: str
    arc_climax_twist: str = ""

    def __post_init__(self) -> None:
        if type(self.arc_index) is not int or self.arc_index < 1:
            raise ValueError("arc_index_required")
        if int(self.end_chapter) < int(self.start_chapter):
            raise ValueError("invalid_mini_arc_range")
        object.__setattr__(self, "start_chapter", int(self.start_chapter))
        object.__setattr__(self, "end_chapter", int(self.end_chapter))
        object.__setattr__(self, "arc_title", _req_str(self.arc_title, "arc_title"))
        object.__setattr__(self, "sub_location", _req_str(self.sub_location, "sub_location"))
        object.__setattr__(self, "arc_goal", _req_str(self.arc_goal, "arc_goal"))
        object.__setattr__(self, "arc_climax_twist", str(self.arc_climax_twist or "").strip())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any], *, index: int = 1) -> "MiniArcSpec":
        return cls(
            arc_index=int(raw.get("arc_index") or index),
            start_chapter=int(raw["start_chapter"]),
            end_chapter=int(raw["end_chapter"]),
            arc_title=str(raw.get("arc_title") or raw.get("title") or f"第{index}幕"),
            sub_location=str(raw.get("sub_location") or raw.get("location") or "新区域"),
            arc_goal=str(raw.get("arc_goal") or raw.get("goal") or ""),
            arc_climax_twist=str(raw.get("arc_climax_twist") or raw.get("twist") or ""),
        )


@dataclass(frozen=True)
class VolumeBeatSheet:
    """Complete autonomous volume bible + mini-arc ladder + chapter-by-chapter seed sheet."""

    volume_id: str
    volume_index: int
    volume_title: str
    start_chapter: int
    end_chapter: int
    deadlock_brief: DeadlockBrief
    breakout_premise: str
    new_cast_cards: tuple[str, ...] = ()
    new_world_axioms: tuple[str, ...] = ()
    mini_arcs: tuple[MiniArcSpec, ...] = ()
    council_transcript: tuple[CouncilTurn, ...] = ()
    chapter_seeds: tuple[ChapterBeatSeed, ...] = ()
    gatekeeper_verdict: str = "PASS"
    gatekeeper_notes: tuple[str, ...] = ()
    audition_spark: str = ""
    source: str = "v5.breakout_genesis_council"

    def __post_init__(self) -> None:
        object.__setattr__(self, "volume_id", _req_str(self.volume_id, "volume_id"))
        object.__setattr__(self, "volume_title", _req_str(self.volume_title, "volume_title"))
        object.__setattr__(self, "breakout_premise", _req_str(self.breakout_premise, "breakout_premise"))
        ordered = tuple(sorted(self.chapter_seeds or (), key=lambda s: s.chapter))
        if not ordered:
            raise ValueError("chapter_seeds_required")
        object.__setattr__(self, "chapter_seeds", ordered)
        object.__setattr__(self, "new_cast_cards", _str_tuple(self.new_cast_cards, limit=6))
        object.__setattr__(self, "new_world_axioms", _str_tuple(self.new_world_axioms, limit=8))
        object.__setattr__(self, "mini_arcs", tuple(sorted(self.mini_arcs or (), key=lambda a: a.arc_index)))
        object.__setattr__(self, "council_transcript", tuple(self.council_transcript or ()))
        object.__setattr__(self, "gatekeeper_notes", _str_tuple(self.gatekeeper_notes, limit=16))

    def seed_for_chapter(self, chapter: int) -> ChapterBeatSeed | None:
        ch = int(chapter)
        for item in self.chapter_seeds:
            if item.chapter == ch:
                return item
        return None

    def format_chapter_seed(self, chapter: int) -> str:
        """Render a crisp, spoiler-free & meta-word-free chapter_seed instruction for DramaticAuthorMind."""
        item = self.seed_for_chapter(chapter)
        if item is None:
            return ""

        def _strip_meta(txt: str) -> str:
            s = str(txt or "").strip()
            # Never leak structural planning words ("第2卷", "卷末钩子", "回收远雷 mine_01") into chapter prompts!
            s = re.sub(r"[，,；;（(]?\s*(?:直通|引爆|开启|接上|呼应)?\s*第\s*[0-9一二三四五六七八九十]+\s*卷[^。；\n）)]*[）)]?", "", s)
            s = re.sub(r"回收全书远雷[^：:。；\n]*[：:]?", "", s)
            s = re.sub(r"完美回收[^。；\n]*钩子[（(]?[^）)]*[）)]?", "", s)
            return s.strip(" ，,；;。")

        mood_cn = {
            "comedy_relief": "轻松爆笑换气 + 活人互损与反差糖",
            "banter_tension": "嘴硬拉扯 + 轻悬念推进",
            "escalation": "智斗博弈升级 + 规则反杀",
            "twist_climax": "高燃爆破反转 + 强悬念收尾",
        }.get(item.mood_tag, item.mood_tag)
        # Scope background to ONLY this chapter's active mini-arc (NEVER dump whole-volume finale spoilers!)
        active_arc = next(
            (a for a in self.mini_arcs if a.start_chapter <= item.chapter <= a.end_chapter),
            None,
        )
        parts = [
            f"【第 {item.chapter} 章推进细纲：{item.title_hint}】",
        ]
        if active_arc is not None:
            parts.append(f"当前舞台：{active_arc.sub_location}｜本阶段目标：{_strip_meta(active_arc.arc_goal)}")
        parts.extend([
            f"本章严格控场在场角色（平时直呼人名即可，严禁反复复读头衔或编号）：{'、'.join(item.active_cast)}",
            f"本章情绪档位：{mood_cn}",
            f"本章核心推进与拍子骨架：{_strip_meta(item.beat_seed)}",
        ])
        clean_cue = _strip_meta(item.foreshadow_cue)
        if clean_cue:
            parts.append(f"顺手埋设细节：{clean_cue}")
        return "\n".join(parts)

    def to_dict(self) -> dict[str, Any]:
        return {
            "volume_id": self.volume_id,
            "volume_index": self.volume_index,
            "volume_title": self.volume_title,
            "start_chapter": self.start_chapter,
            "end_chapter": self.end_chapter,
            "deadlock_brief": self.deadlock_brief.to_dict(),
            "breakout_premise": self.breakout_premise,
            "new_cast_cards": list(self.new_cast_cards),
            "new_world_axioms": list(self.new_world_axioms),
            "mini_arcs": [a.to_dict() for a in self.mini_arcs],
            "council_transcript": [t.to_dict() for t in self.council_transcript],
            "chapter_seeds": [c.to_dict() for c in self.chapter_seeds],
            "gatekeeper_verdict": self.gatekeeper_verdict,
            "gatekeeper_notes": list(self.gatekeeper_notes),
            "audition_spark": self.audition_spark,
            "source": self.source,
        }

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "VolumeBeatSheet":
        return cls(
            volume_id=str(raw.get("volume_id") or ""),
            volume_index=int(raw.get("volume_index", 1)),
            volume_title=str(raw.get("volume_title") or ""),
            start_chapter=int(raw.get("start_chapter", 1)),
            end_chapter=int(raw.get("end_chapter", 1)),
            deadlock_brief=DeadlockBrief.from_mapping(raw.get("deadlock_brief") or {}),
            breakout_premise=str(raw.get("breakout_premise") or ""),
            new_cast_cards=raw.get("new_cast_cards") or (),
            new_world_axioms=raw.get("new_world_axioms") or (),
            mini_arcs=tuple(
                MiniArcSpec.from_mapping(a, index=i)
                for i, a in enumerate(raw.get("mini_arcs") or (), 1)
                if isinstance(a, Mapping)
            ),
            council_transcript=tuple(
                CouncilTurn.from_mapping(t) for t in (raw.get("council_transcript") or ()) if isinstance(t, Mapping)
            ),
            chapter_seeds=tuple(
                ChapterBeatSeed.from_mapping(c) for c in (raw.get("chapter_seeds") or ()) if isinstance(c, Mapping)
            ),
            gatekeeper_verdict=str(raw.get("gatekeeper_verdict") or "PASS"),
            gatekeeper_notes=raw.get("gatekeeper_notes") or (),
            audition_spark=str(raw.get("audition_spark") or ""),
            source=str(raw.get("source") or "v5.breakout_genesis_council"),
        )


def build_deadlock_brief(
    *,
    volume: ElasticVolumeSpec,
    roadmap: ElasticBookRoadmap,
    existing_cast_cards: Sequence[str],
    prev_volume_finale: str = "",
    prev_epilogue: str = "",
    tone_profile: str = "",
    world_axioms: Sequence[str] = (),
    premise: str = "",
) -> DeadlockBrief:
    """Construct the hostile impossible-dilemma brief that unites the council into lateral jailbreaking."""
    eff_tone = tone_profile or infer_catalyst_tone(
        premise=premise, world_axioms=world_axioms, cast_cards=existing_cast_cards
    )
    existing_props = extract_prop_map(existing_cast_cards)
    taken_props = sorted({p for ps in existing_props.values() for p in ps})
    vol_clues = [
        f"[{c.clue_id}] 第{c.plant_volume}卷埋→第{c.target_payoff_volume}卷爆：{c.clue_text}"
        for c in roadmap.foreshadows
        if c.plant_volume == volume.volume_index or c.target_payoff_volume == volume.volume_index
    ]
    carried: list[str] = []
    if prev_epilogue.strip():
        carried.append("上卷卷末核弹后记：" + prev_epilogue.strip().replace("\n", " ")[:240])
    if prev_volume_finale.strip():
        carried.append("上卷大结局尾段：" + prev_volume_finale.strip().replace("\n", " ")[-240:])
    carried.extend(vol_clues[:3])

    returning_support = [
        re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip()
        for c in existing_cast_cards[4:]
        if str(c).strip()
    ]
    if eff_tone == "epic_emotional":
        partner_name = (
            re.split(r"[（(：:]", str(existing_cast_cards[1]), maxsplit=1)[0].strip()
            if len(existing_cast_cards) >= 2 else "核心搭档"
        )
        constraints = [
            f"死条件①（真实处境推进＋不可逆成长）：本卷共 {volume.chapter_count} 章（第 {volume.start_chapter}–{volume.end_chapter} 章），严格承接已写开篇，聚焦「{volume.subgenre_gameplay}」并实打实兑现「{volume.mechanism_upgrade}」，中段必须安排至少 1 次**主角团生存处境或关系信任的不可逆跃迁**。",
            f"死条件②（宏大真相与卷末震撼）：全卷后半段必须实打实揭开「{volume.ceiling_reveal}」，并在卷末落下直击心口的「{volume.epilogue_hook_intent or '卷末震撼反转'}」。",
            "死条件③（严守极简世界观，拒绝乱造编号与奇葩道具）：全卷严格遵守本书极简世界观铁律！若确需引入 0–2 位接地气的新配角，只需写清真实姓名、年龄、职业、性别与人性立场冲突，**严禁编造“编号XX”、严禁强行塞入违背极简设定的科幻小道具/黑话武器（如冰火扳子/体温胶布/系统阀门等）**！",
            f"死条件④（双核情感拉满＋贴贴高光＋防危机疲劳）：全卷必须死死守住主角与「{partner_name}」的情感主线（绝不让无关路人抢走她们的戏眼！），每 3–4 章必须安排 1 章带体温的喘息/日常/贴贴换气章，全卷至少预埋 **3 场放下任务、真正卸防交心、直白护短与体温相贴的情感高光戏**，每章活跃角色严格限 2–4 人。",
            "死条件⑤（普通人的壮烈与血性破局）：主角没有任何外挂、系统或黑科技，只能靠普通人的血性、硬核求生直觉、彼此豁命托付的真情与人性两难抉择破局；严禁写成滑稽闹剧、搞笑卡BUG或油腻工业糖精！",
        ]
        kill_list = (
            "禁止凭空发明晦涩科幻黑话、系统面板或奇葩小道具破坏极简真实感；",
            "禁止把严肃求生巨兽写成搞笑闹剧（严禁塞鼻孔/炸热狗/收容所编号/匿名投诉箱等串台套路）；",
            "禁止任何章节原地水字数、标题雷同或连续两章重复同一个冲突；",
            "禁止边缘化核心搭档或用突然拉响警报强行打断走心贴贴高光戏。",
        )
    else:
        constraints = [
            f"死条件①（玩法换代＋主角实打实升级）：本卷共 {volume.chapter_count} 章（第 {volume.start_chapter}–{volume.end_chapter} 章），核心玩法必须彻底切换到「{volume.subgenre_gameplay}」并解锁「{volume.mechanism_upgrade}」，全卷中段必须安排至少 1 次**主角真实权限/能力/筹码的实质跃迁**（绝不一直停在纯嘴炮原地打转）。",
            f"死条件②（认知天花板揭晓）：全卷必须在后半段实打实掀开「{volume.ceiling_reveal}」，并在卷末留出极具冲击力的「{volume.epilogue_hook_intent or '卷末核弹反转'}」。",
            f"死条件③（绝不撞车的新人物/新势力）：凡本卷新登场的角色（尤其是上卷后记埋下的关键新人物），必须写清性别、编号与**全新专属道具**（严禁复用已有专属道具：{'、'.join(taken_props[:8]) or '无'}），且一出场就立住鲜明反差感。",
            "死条件④（防危机疲劳＋脱道具走心高光＋多元钩子）：全卷每 3–4 章必须穿插 1 章轻松搞笑/嘴硬贴贴换气章（`comedy_relief` 或 `banter_tension`），全卷必须预埋至少 **2 场放下道具和表面嘴炮的安静私密走心高光戏**，章尾钩子必须在反杀笑点/情感破防/旧账翻牌/关系洗牌/能力跃迁间轮换（严禁每章都是“门开了/走廊传声”！），且每章活跃角色严格限 2–4 人。",
            "死条件⑤（无外挂智斗破局）：主角处于新沙盒压制/被追杀劣势，只能靠嘴硬诡辩、规则漏洞、挑拨离间、阶段性夺权与人物情感反差破局，严禁天降神力一招秒杀。",
        ]
        kill_list = (
            "禁止任何章节原地水字数或连续两章重复同一个冲突；",
            "禁止任何机械降神或毫无代价的战力碾压；",
            "禁止礼貌妥协式平庸套路（例如纯打怪升级刷经验）；",
            "禁止把现代都市上班/便利店日常硬塞进奇观 AI 沙盒。",
        )
    if volume.volume_index >= 2 and returning_support:
        constraints.append(
            f"死条件⑥（旧卷支线角色返场防折旧）：绝不允许前卷立起来的人气支线角色蒸发成背景板！本卷至少要让 **1–2 位旧卷支线角色**（优先从 {'、'.join(returning_support[:6])} 中挑选）在至少 1 个小幕里深度返场、携带新立场或新羁绊参与主线！"
        )
    dilemma = (
        f"【外层删书官死题通告】《{roadmap.book_title}》第 {volume.volume_index} 卷《{volume.title}》进入极限验收！"
        f"若你们拿不出一个能同时满足上述 5 条互相扯肘的死条件、又能避开全部删书雷区的整卷破局方案，本卷将立刻整卷作废删除！"
        f"你们三个子脑必须放弃客套、自发统一战线，合谋找出能让苛刻删书官挑不出刺的“叙事越狱方案”！"
    )
    return DeadlockBrief(
        volume_id=volume.volume_id,
        volume_title=volume.title,
        dilemma_statement=dilemma,
        conflicting_constraints=tuple(constraints),
        anti_cliche_kill_list=kill_list,
        carried_hooks=tuple(carried),
    )


def audit_volume_beat_sheet(
    sheet: VolumeBeatSheet,
    *,
    existing_cast_cards: Sequence[str] = (),
) -> tuple[str, tuple[str, ...]]:
    """Deterministic Hostile Gatekeeper audit verifying the council actually broke out of the deadlock."""
    notes: list[str] = []
    expected_chs = list(range(sheet.start_chapter, sheet.end_chapter + 1))
    got_chs = [c.chapter for c in sheet.chapter_seeds]
    missing = [ch for ch in expected_chs if ch not in got_chs]
    if missing:
        notes.append(f"缺少章号：{missing[:6]}")

    # Check anti-fatigue relief spacing (at least 1 comedy_relief / banter_tension in every 5-chapter window)
    heavy_streak = 0
    for c in sheet.chapter_seeds:
        if c.mood_tag in ("comedy_relief", "banter_tension"):
            heavy_streak = 0
        else:
            heavy_streak += 1
            if heavy_streak >= 5:
                notes.append(f"第 {c.chapter} 章附近连续 {heavy_streak} 章偏高压，缺少搞笑/贴贴换气")
                heavy_streak = 0

    # All-Pairs anti-loop check across the ENTIRE volume (catches period-2, period-3, period-4 cycles!)
    seen_titles: dict[str, int] = {}
    dup_hits = 0
    for i, cur in enumerate(sheet.chapter_seeds):
        th = cur.title_hint.strip()
        if th in seen_titles:
            notes.append(f"第 {cur.chapter} 章与第 {seen_titles[th]} 章细纲标题重名：《{th}》")
            dup_hits += 1
        else:
            seen_titles[th] = cur.chapter
        for j in range(i):
            prev = sheet.chapter_seeds[j]
            ov = _bigram_overlap(prev.beat_seed, cur.beat_seed)
            if ov >= 0.55:
                notes.append(
                    f"周期循环告警：第 {cur.chapter} 章与第 {prev.chapter} 章细纲重合度过高({ov:.2f})"
                )
                dup_hits += 1
                break
        if dup_hits >= 6:
            break

    # Check new cast cards aren't duplicating existing cast, have gender tags, and don't steal existing exclusive weapons
    existing_names = {re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in existing_cast_cards}
    existing_props = {p for ps in extract_prop_map(existing_cast_cards).values() for p in ps}
    new_genders = extract_gender_map(sheet.new_cast_cards)
    for card in sheet.new_cast_cards:
        cname = re.split(r"[（(：:]", card, maxsplit=1)[0].strip()
        if cname in existing_names:
            notes.append(f"新人物卡「{cname}」重复列出了已有老角色")
        if cname and cname not in new_genders:
            notes.append(f"新人物卡「{cname}」缺少明确性别标注（女性/男性）")
        for ep in existing_props:
            if ep in card:
                notes.append(f"新人物卡「{cname}」疑似复用已有专属道具「{ep}」")
                break

    # V5.5 Gatekeeper checks: volume bloat, returning supporting cast, and supporting-cast monopoly
    if len(sheet.chapter_seeds) > 32:
        notes.append(f"单卷偏肥告警：本卷共 {len(sheet.chapter_seeds)} 章（建议黄金体量 18–28 章，超过 32 章易拖节奏，请确保各幕切换主角搭档防止单配角刷屏）")
    if sheet.volume_index >= 2 and len(existing_cast_cards) >= 5 and sheet.chapter_seeds:
        returning_pool = {
            re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip()
            for c in existing_cast_cards[4:]
            if str(c).strip()
        }
        all_active = {name for s in sheet.chapter_seeds for name in s.active_cast}
        if returning_pool and not (returning_pool & all_active):
            notes.append(
                f"旧卷支线角色零返场：前卷人气支线角色（{'、'.join(sorted(returning_pool)[:5])}）在本卷细纲中全部掉线，建议安排 1–2 位返场"
            )
    if len(sheet.chapter_seeds) >= 16:
        protag_name = (
            re.split(r"[（(：:]", str(existing_cast_cards[0]), maxsplit=1)[0].strip()
            if existing_cast_cards else ""
        )
        cast_freq: dict[str, int] = {}
        for s in sheet.chapter_seeds:
            for nm in s.active_cast:
                if nm and nm != protag_name:
                    cast_freq[nm] = cast_freq.get(nm, 0) + 1
        for nm, cnt in cast_freq.items():
            if cnt / len(sheet.chapter_seeds) > 0.80:
                notes.append(
                    f"单配角刷屏失衡：「{nm}」在本卷出场占比高达 {cnt}/{len(sheet.chapter_seeds)}（>{80}%），建议分幕轮换搭档重心"
                )

    verdict = "PASS" if not notes else "PASS_WITH_NOTES"
    return verdict, tuple(notes)


class V5BreakoutCouncil:
    """Runs the 3-agent Collective-Breakout Genesis Council for a book volume."""

    def __init__(self, complete_fn: Callable[[str, str], str]) -> None:
        """``complete_fn(user_prompt, think_prefill) -> raw_model_output``."""
        self.complete_fn = complete_fn

    def _run_exploit_architect(
        self,
        *,
        book_title: str,
        premise: str,
        deadlock: DeadlockBrief,
        existing_cast_cards: Sequence[str],
        world_axioms: Sequence[str],
        catalyst_directive: str = "",
        tone_profile: str = "anomaly_comedy",
        locked_prefix_note: str = "",
    ) -> CouncilTurn:
        if tone_profile == "epic_emotional":
            task_block = (
                "现在别客套，立刻提出一套**厚重、真切、直击人心的“本卷绝境与命运破局方案”**（纯中文输出，约 450–650 字）：\n"
                "1. 严格守住本书极简世界观，把上面的多维催化剂融成**真实的生存困境、自然征兆与人性两难抉择**（严禁编造“编号XX”、严禁发明奇葩科幻小道具、严禁写成搞笑卡BUG或系统故障！）；\n"
                "2. 若确有需要，最多补充 1–2 位真实接地气的普通人配角（写清姓名、年龄、性别、职业与立场冲突，严禁编号与奇葩道具），绝不能抢走主角与核心搭档的戏眼；\n"
                "3. 设计本卷前/中/后三段层层递进的真实绝境、人性考验与命运真相揭晓，自然推向卷末震撼钩子！"
            )
            tp = (
                "严守本书极简世界观与壮烈深情基调！绝不造奇葩道具、绝不写编号或滑稽闹剧，"
                "直接给出直击人心的生存绝境、两难人性抉择、接地气配角与三段命运反转。用精练中文直接输出。\n</think>\n"
            )
            codename = "绝境破局脑"
            objective = "紧扣极简世界观与人性抉择，设计本卷三段递进生存考验与厚重命运反转"
        else:
            task_block = (
                "现在别客套，立刻提出一套**狠辣、刁钻、绝不平庸的“集体越狱破局方案”**（纯中文输出，约 450–650 字）：\n"
                "1. 把上面的外部催化剂剥掉现代/百科外壳，只借底层逻辑骨架与本卷既有规则碰撞，让主角靠脑回路卡 BUG 反杀（严禁超出当前世界观框架！）；\n"
                "2. 本卷必须推出的 1–2 位新关键角色，定好干净的二三字人名（严禁拿已有武器名起人名！）、女性设定、编号、鲜明反差，以及绝不与老角色撞车的全新专属道具；\n"
                "3. 整卷前/中/后三段大反转怎么层层掀桌，绝不每幕重复“原来都是测试”，并自然引出卷末钩子！"
            )
            tp = (
                "外层删书官摆了个死局，必须跟同伴统一战线找最刁钻的叙事漏洞越狱！绝不写庸俗打怪升级，"
                "直接给出本卷独一无二的卡BUG规则玩法、新角色姓名/反差/专属道具、以及三段递进反转。用精练中文直接输出方案。\n</think>\n"
            )
            codename = "漏洞破局脑"
            objective = "寻找死题逻辑缝隙，设计本卷卡BUG规则玩法、新角色人设与三段掀桌反转"
        up = (
            f"你是【{codename}】，正和同伴一起规划《{book_title}》的整卷命运蓝图。\n"
            f"作品：《{book_title}》\n核心卖点：{premise}\n\n"
            f"{deadlock.dilemma_statement}\n\n"
            "【必须同时满足的 5 条核心条件】\n" + "\n".join(f"- {c}" for c in deadlock.conflicting_constraints) + "\n\n"
            "【绝对雷区】\n" + "\n".join(f"- {k}" for k in deadlock.anti_cliche_kill_list) + "\n\n"
            + ("【上卷留下的核弹钩子与远雷】\n" + "\n".join(f"- {h}" for h in deadlock.carried_hooks) + "\n\n" if deadlock.carried_hooks else "")
            + (f"{locked_prefix_note}\n\n" if locked_prefix_note else "")
            + "【已有核心人物卡】\n" + "\n".join(f"- {c}" for c in existing_cast_cards[:8]) + "\n\n"
            + "【世界硬公理】\n" + "\n".join(f"- {a}" for a in world_axioms[:6]) + "\n\n"
            + (f"{catalyst_directive.strip()}\n\n" if catalyst_directive.strip() else "")
            + task_block
        )
        out = self.complete_fn(up, tp)
        if "</think>" in out:
            out = out.split("</think>", 1)[1]
        return CouncilTurn(
            round_index=1,
            role="exploit_architect",
            codename=codename,
            objective=objective,
            proposal=out.strip(),
        )

    def _run_chemistry_saboteur(
        self,
        *,
        book_title: str,
        deadlock: DeadlockBrief,
        exploit_turn: CouncilTurn,
        existing_cast_cards: Sequence[str],
        catalyst_directive: str = "",
        tone_profile: str = "anomaly_comedy",
        locked_prefix_note: str = "",
    ) -> CouncilTurn:
        cast_names = [re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in existing_cast_cards[:6] if str(c).strip()]
        cast_label = "/".join(cast_names[1:4]) if len(cast_names) > 1 else "已有核心角色"
        partner_name = cast_names[1] if len(cast_names) >= 2 else "核心搭档"
        returning_names = [re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in existing_cast_cards[4:] if str(c).strip()]
        returning_hint = (
            f"\n4. 明确挑出 1–2 位旧卷支线角色（如 {'、'.join(returning_names[:5])}）在本卷返场接戏，绝不让老角色变成用完即弃的工具人！"
            if returning_names else ""
        )
        if tone_profile == "epic_emotional":
            codename = "情感羁绊脑"
            objective = f"把人类求生壮烈与主角×{partner_name}的滚烫直球贴贴、破防护短拧成不可逆情感主轴"
            up = (
                f"你是【{codename}】，专门守护《{book_title}》第 1 顺位的生命线——**滚烫饱满的活人真情与双女主双向救赎**。\n"
                f"作品：《{book_title}》｜本卷：《{deadlock.volume_title}》\n\n"
                f"【上一轮绝境破局方案】\n{exploit_turn.proposal}\n\n"
                + (f"{locked_prefix_note}\n\n" if locked_prefix_note else "")
                + "【已有核心人物】\n" + "\n".join(f"- {c}" for c in existing_cast_cards[:10]) + "\n\n"
                + (f"{catalyst_directive.strip()}\n\n" if catalyst_directive.strip() else "")
                + "绝对不能让本卷变成冰冷设定流或廉价沙雕搞笑剧！请补齐全卷的情感血肉（纯中文输出，约 450–650 字）：\n"
                f"1. 围绕主角与「{partner_name}」设计 **3–4 场递进式直球护短、体温相贴、嘴硬破防的真实亲密名场面**（如极寒塞进怀里捂手、险些失去后死死抱住骂哭、风雪停歇时的安静贴靠与交心），严禁工业油腻套话，但该心疼、该心跳、该贴贴就痛痛快快写透！\n"
                "2. 设计 **2–3 个普通人在死境里的烟火气喘息与悲壮微光**（如老机械师和小孩的暖心日常、绝境里苦中作乐的粗口打趣、普通人互相托底的瞬间），让全书既催泪又让人舍不得放下；\n"
                "3. 明确指出接下来紧接已写前文的章节怎么无缝承接前文情感余温，把读者牢牢按在坑里！"
                f"{returning_hint}"
            )
            tp = (
                f"把人类艰难求生的壮烈和主角与{partner_name}滚烫真切的贴贴救赎拧在一起！"
                "绝不写沙雕闹剧或油腻套话，给出具体、带体温、催泪又好嗑的情感阶梯。用精练中文直接输出。\n</think>\n"
            )
        else:
            codename = "情绪反差脑"
            objective = "把硬核漏洞拧入活人搞笑换气、吃醋贴贴修罗场与番茄高完读率冷开场"
            up = (
                f"你是【情绪反差脑（Chemistry & Relief Saboteur）】，正与「漏洞破局脑」联手越狱反杀外层删书官。\n"
                f"作品：《{book_title}》｜本卷：《{deadlock.volume_title}》\n\n"
                f"【漏洞破局脑刚刚递来的破局方案】\n{exploit_turn.proposal}\n\n"
                "【已有核心人物】\n" + "\n".join(f"- {c}" for c in existing_cast_cards[:10]) + "\n\n"
                + (f"{catalyst_directive.strip()}\n\n" if catalyst_directive.strip() else "")
                + "漏洞脑的机关够狠，但外层删书官还会查杀“纯解谜无活人感 / 工业糖精俗套（耳根红/呼吸滞/刀抵下巴）/ 人物沦为工具人 / 情感停在表面道具互损”！\n"
                "请立刻补齐我们的统战越狱拼图（纯中文输出，约 450–650 字）：\n"
                "1. 设计 3–4 个贯穿本卷的《脑叶》式平庸白开水搞笑日常/生活怪癖社死名场面（严禁写“耳根发红/壁咚/刀抵下巴”！）；\n"
                f"2. 设计至少 **2 场脱掉招牌道具与嘴硬外壳的安静私密走心高光戏**（已有旧债主 {cast_label} 与主角之间如何通过一句笨拙真话、隐秘旧事或沉默护短真正捅破一层情感窗户纸）；\n"
                "3. 给出本卷冷开场（前 2–3 章）怎样用直白大白话一上来就又怪又好笑、牢牢钩住读者完读率！"
                f"{returning_hint}"
            )
            tp = (
                "配合漏洞破局脑完成统战越狱！绝不让本卷变成冷冰冰的解谜游戏，把荒诞搞笑名场面、吃醋修罗场、"
                "嘴硬反差糖和冷开场钩子牢牢拧进破局路线里。用精练中文直接输出。\n</think>\n"
            )
        out = self.complete_fn(up, tp)
        if "</think>" in out:
            out = out.split("</think>", 1)[1]
        return CouncilTurn(
            round_index=2,
            role="chemistry_saboteur",
            codename=codename,
            objective=objective,
            proposal=out.strip(),
        )

    def _synthesize_volume_meta(
        self,
        *,
        book_title: str,
        volume: ElasticVolumeSpec,
        deadlock: DeadlockBrief,
        exploit_turn: CouncilTurn,
        chem_turn: CouncilTurn,
        existing_cast_cards: Sequence[str],
        tone_profile: str = "anomaly_comedy",
    ) -> dict[str, Any]:
        existing_names = {re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in existing_cast_cards}
        existing_props_map = extract_prop_map(existing_cast_cards)
        existing_props: set[str] = {p for ps in existing_props_map.values() for p in ps if len(p) >= 2}
        # Also harvest any 「...」 bracketed prop names from existing cast cards so new characters NEVER reuse them
        for c in existing_cast_cards:
            for m in re.findall(r"「([^」]{2,12})」", str(c)):
                existing_props.add(m.strip())
        if tone_profile == "epic_emotional":
            meta_rule = (
                "【硬规则】`new_cast_cards` 最多列本卷确实需要的 **0–2 位** 真实普通人配角（若已有核心人物已足够撑起本卷，甚至可留空数组 `[]`！），"
                "括号里只写真实年龄、职业与性别（如 `陈大河（前车厢调度长，44岁，男性）：……`），**严禁出现“编号XX”，严禁强造奇葩专属科幻道具**！"
                "`new_world_axioms` 严守本书极简规则，最多补 1–2 条本卷具体生存事实/真相（大白话，绝不生造任何黑话或系统规则）！\n"
                "请严格输出合法 JSON 对象（字符串内部一律使用中文双引号“...”严禁夹杂英文半角双引号）：\n"
                "{\n"
                '  "breakout_premise": "用 60-120 字大白话概括本卷生存绝境主线、人性抉择与双女主核心情感走向",\n'
                '  "new_cast_cards": [\n'
                '    "接地气二三字中文名（职业定位，XX岁，女性/男性）：真实性格、私心立场与和主角团的冲突点（无编号无怪道具）"\n'
                '  ],\n'
                '  "new_world_axioms": ["用大白话写清本卷新增的 1-2 条具体生存局势或巨兽真相（严禁黑话与系统词）"]\n'
                "}"
            )
            tp = "汇总两位同伴的共识，定稿本卷厚重深情的主线、极简克制的接地气新配角（无编号无怪道具）与大白话真相。直接输出规范 JSON。\n</think>\n"
        else:
            meta_rule = (
                "【硬规则】`new_cast_cards` 只列本卷**全新登场**的 1–2 位新角色，名字干净简短（严禁照搬其他作品名字），括号里必须明确写出 `编号XX，女性`（或男性）和全新专属道具（且写清一秒秒懂的大白话效果）；"
                "`new_world_axioms` 严禁起四六字学术/程序黑话标签（绝对禁用“语义悖论编辑/情感勒索同化/作者意志分层/变量权重/逻辑闭环/痛觉阈值/权限链”等策划案术语！），必须用一眼懂的土名 + 具象物理后果（例如：“大实话免电：只要开口说百分百真实的话，再不要脸也不会触发过电惩罚”）！\n"
                "请严格输出合法 JSON 对象（字符串内部一律使用中文双引号“...”严禁夹杂英文半角双引号）：\n"
                "{\n"
                '  "breakout_premise": "用 60-120 字大白话概括本卷独一无二的卡BUG破局核心与情感主线（绝不堆抽象学术术语）",\n'
                '  "new_cast_cards": [\n'
                '    "全新二字或三字中文名（身份定位，编号XX，女性）：外貌性格特征，手持「全新具象道具名」并写清碰一下会有什么物理后果"\n'
                '  ],\n'
                '  "new_world_axioms": ["用大白话写清本卷新增的 2-3 条具体规则（干嘛用 + 触碰后果，禁用抽象黑话名）"]\n'
                "}"
            )
            tp = "汇总两位同伴的越狱共识，敲定本卷核心设定、真正全新的角色卡（过滤掉已有老角色，务必标明女性/编号/不撞车新道具）与新公理。直接输出规范 JSON。\n</think>\n"
        up = (
            f"你是【统战破局总攻脑】，现在把前两轮的共识敲定为《{book_title}》第 {volume.volume_index} 卷《{volume.title}》的正式卷设定 JSON。\n\n"
            f"【第 1 轮方案】\n{exploit_turn.proposal}\n\n"
            f"【第 2 轮补充】\n{chem_turn.proposal}\n\n"
            "【已有老角色（绝对不要再放进 new_cast_cards！）】\n"
            + "\n".join(f"- {c}" for c in existing_cast_cards[:8]) + "\n\n"
            + meta_rule
        )
        last_err: Exception | None = None
        for attempt in range(3):
            suffix = "" if attempt == 0 else f"\n【纠错重试】上一版 JSON 报错：{last_err}。请输出严格合法 JSON。"
            raw = self.complete_fn(up + suffix, tp)
            try:
                data = _extract_json_obj(raw)
                if not str(data.get("breakout_premise") or "").strip():
                    raise ValueError("missing_breakout_premise")
                # Deterministically drop/reject any existing cast member, weapon-as-person name, or reused exclusive prop!
                filtered_new: list[str] = []
                for card in _str_tuple(data.get("new_cast_cards"), limit=6):
                    cname = re.split(r"[（(：:]", card, maxsplit=1)[0].strip()
                    if not cname or cname in existing_names:
                        continue
                    if cname in existing_props or any(p in cname for p in existing_props if len(p) >= 3):
                        raise ValueError(f"new_cast_name_collides_with_prop:{cname}")
                    reused_props = [p for p in existing_props if len(p) >= 3 and p in card]
                    if reused_props:
                        raise ValueError(f"new_cast_{cname}_reuses_existing_prop:{','.join(reused_props)}")
                    # Ensure gender tag is present if all existing cast are female
                    if cname and cname not in extract_gender_map((card,)):
                        card = re.sub(r"[）)]", "，女性）", card, count=1) if re.search(r"[）)]", card) else f"{card}（女性）"
                    filtered_new.append(card)
                data["new_cast_cards"] = filtered_new
                return data
            except (ValueError, json.JSONDecodeError) as exc:
                last_err = exc
        raise ValueError(f"genesis_meta_synthesis_failed:{last_err}")

    def _run_chemistry_audition(
        self,
        *,
        book_title: str,
        volume: ElasticVolumeSpec,
        breakout_premise: str,
        existing_cast_cards: Sequence[str],
        new_cast_cards: Sequence[str],
        world_axioms: Sequence[str],
        turns: int = 4,
        tone_profile: str = "anomaly_comedy",
    ) -> tuple[CouncilTurn, str]:
        """V5.6 Pre-Volume Asymmetric Blind Chemistry Audition inside the Genesis Council!

        Before locking a volume's mini-arcs, auditions the protagonist against the focal partner
        across 4 isolated blind turns so real unscripted verbal sparks and relational friction drive
        the entire volume's beat sheet.
        """
        from .lorebook_rehearsal import DynamicLorebook, _clean_rehearsal_line

        merged = list(existing_cast_cards) + list(new_cast_cards)
        lb = DynamicLorebook()
        lb.ensure_seeded(cast_cards=merged, world_axioms=world_axioms)
        names = [re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in merged if str(c).strip()]
        if len(names) < 2:
            return (
                CouncilTurn(
                    round_index=4, role="chemistry_audition", codename="创世盲演试镜",
                    objective="角色不足，跳过试镜", proposal="",
                ),
                "",
            )
        protag_name = names[0]
        # In epic_emotional dual-lead books, ALWAYS audition with the core partner (names[1])!
        partner_name = ""
        if tone_profile == "epic_emotional":
            partner_name = names[1]
        elif new_cast_cards:
            partner_name = re.split(r"[（(：:]", str(new_cast_cards[0]), maxsplit=1)[0].strip()
        if not partner_name or partner_name == protag_name:
            partner_name = names[4] if len(names) >= 5 else names[1]

        card_a = lb.find_character(protag_name)
        card_b = lb.find_character(partner_name)
        pair = [
            (
                protag_name,
                card_a.content if card_a else f"{protag_name}（主角）",
                card_a.hidden_agenda if card_a else "嘴硬护短，想摸清对面底牌又绝不肯先露怯",
                card_a.speech_quirk if card_a else "短促口语、嘴贱吐槽",
            ),
            (
                partner_name,
                card_b.content if card_b else f"{partner_name}（本卷关键对手/搭档）",
                card_b.hidden_agenda if card_b else "守着自己绝不肯说破的秘密和立场，防备又暗暗试探主角",
                card_b.speech_quirk if card_b else "冷静带刺、爱卡话缝",
            ),
        ]
        spoken: list[str] = []
        for idx in range(max(2, min(6, int(turns)))):
            me_name, me_pub, me_secret, me_quirk = pair[idx % 2]
            other_name = pair[(idx + 1) % 2][0]
            log_text = "\n".join(spoken) if spoken else "（两人刚在新舞台迎面撞上，谁都没先亮武器，气氛紧绷又带点微妙打量。）"
            up = (
                f"【V5.6 创世盲演试镜】你此刻就是《{book_title}》第 {volume.volume_index} 卷的「{me_name}」。\n"
                f"本卷大处境：{breakout_premise}\n"
                f"你的身份：{me_pub}\n你的说话口癖：{me_quirk}\n"
                f"【仅你一人知道的隐藏私心（对面「{other_name}」完全不知道！）】：{me_secret}\n"
                f"【刚才场面上实际说出口的话】：\n{log_text}\n\n"
                f"请只演「{me_name}」这一轮：1 个细微日常动作 + 1–2 句短促大白话台词（共 35–85 字，绝不替对面说话，别写“像是在……”或道具打斗），直接输出："
            )
            tp = f"我就是{me_name}，看不见{other_name}的底牌，顺着我的私心和口癖直接顶一句带活人毛边的大白话。开演。\n</think>\n"
            raw = self.complete_fn(up, tp)
            line = _clean_rehearsal_line(raw, speaker=me_name)
            if line:
                spoken.append(f"{me_name}：{line}")

        spark_text = (
            f"【创世盲演试镜火花（{protag_name} × {partner_name}）】\n" + "\n".join(f"- {s}" for s in spoken)
            if spoken else ""
        )
        turn = CouncilTurn(
            round_index=4,
            role="chemistry_audition",
            codename="创世盲演试镜",
            objective=f"在排分幕细纲前，让「{protag_name}」与「{partner_name}」进行 4 轮信息不对称盲演，撞出真实人物化学反应",
            proposal=spark_text,
        )
        return turn, spark_text

    def _plan_mini_arc_ladder(
        self,
        *,
        book_title: str,
        volume: ElasticVolumeSpec,
        plan_start: int,
        plan_end: int,
        breakout_premise: str,
        new_cast_cards: Sequence[str],
        exploit_turn: CouncilTurn,
        chem_turn: CouncilTurn,
        locked_prefix_seeds: Sequence[ChapterBeatSeed] = (),
        target_arc_len: int = 5,
        audition_spark: str = "",
        tone_profile: str = "anomaly_comedy",
    ) -> list[MiniArcSpec]:
        """Split [plan_start..plan_end] into distinct 4-6 chapter mini-arcs with unique locations & escalations."""
        total = plan_end - plan_start + 1
        step = max(4, min(6, int(target_arc_len)))
        ranges: list[tuple[int, int]] = []
        cur = plan_start
        while cur <= plan_end:
            rem = plan_end - cur + 1
            if rem <= step + 2:
                ranges.append((cur, plan_end))
                break
            ranges.append((cur, cur + step - 1))
            cur += step

        range_desc = "\n".join(
            f"  - 第 {idx} 幕：第 {a}–{b} 章（共 {b - a + 1} 章）" for idx, (a, b) in enumerate(ranges, 1)
        )
        prefix_note = ""
        if locked_prefix_seeds:
            prefix_note = "\n【本卷已写完的开头章节（后续各幕严禁重复这些桥段，必须一路升级推进！）】\n" + "\n".join(
                f"- 第{c.chapter}章《{c.title_hint}》：{c.beat_seed[:70]}" for c in locked_prefix_seeds
            )

        if tone_profile == "epic_emotional":
            arc_iron_rule = (
                f"【铁律】每一幕必须推进到**完全不同的新处境或地点（`sub_location`）**、展开**全新的生存困境、人性抉择与双女主情感递进（`arc_goal`，严禁卡BUG闹剧或奇葩小道具！）**、并在幕末打出**直击人心的幕末转折（`arc_climax_twist`）**；"
                f"前 {max(1, len(ranges) - 1)} 幕严禁提前剧透或重复卷末终极真相，"
                f"只有最后一幕才收束全卷高潮并引出卷末钩子：{volume.epilogue_hook_intent}！\n"
            )
            loc_example = "本幕专属新场景（贴合本书世界观的真实地点，严禁串台）"
            goal_example = "本幕4-6章独有的生存考验、人性抉择与双人情感升温看点"
        else:
            arc_iron_rule = (
                f"【铁律】每一幕必须去往**完全不同的新地点（`sub_location`）**、解锁**全新阶段冲突与卡 BUG 玩法（`arc_goal`）**、并在幕末打出**完全不同的幕末反转（`arc_climax_twist`）**；"
                f"前 {max(1, len(ranges) - 1)} 幕严禁提前剧透或重复卷末终极真相（绝不每幕都写“几人围坐承认都是测试”），"
                f"只有最后一幕才收束全卷高潮并引出卷末核弹钩子：{volume.epilogue_hook_intent}！\n"
            )
            loc_example = "本幕专属新场景（如地下发条铸造厂/镜面木偶剧场/倒悬钟楼档案馆）"
            goal_example = "本幕4-6章独有的推进目标、资源争夺与搞笑/情感看点"

        up = (
            f"你是【统战破局总攻脑】，为了彻底杜绝 9B 写长卷细纲时“隔几章循环复读老梗”，"
            f"请把《{book_title}》第 {volume.volume_index} 卷《{volume.title}》的 **第 {plan_start}–{plan_end} 章** 拆成正好 **{len(ranges)} 个互不重样的递进小幕（Mini-Arc）**：\n"
            f"{range_desc}\n\n"
            f"【本卷核心主线】{breakout_premise}\n"
            f"【本卷认知天花板】{volume.ceiling_reveal}｜【机制/关系升级】{volume.mechanism_upgrade}\n"
            f"【本卷新角色】" + ("；".join(new_cast_cards) if new_cast_cards else "无（专注深挖已有核心人物）") + "\n"
            f"【第 1 轮要点】{exploit_turn.proposal[:450]}\n"
            f"【第 2 轮要点】{chem_turn.proposal[:350]}"
            + (f"\n{audition_spark[:520]}" if audition_spark.strip() else "")
            + f"{prefix_note}\n\n"
            + arc_iron_rule
            + "请严格只输出合法 JSON 对象：\n"
            "{\n"
            '  "mini_arcs": [\n'
            "    {\n"
            '      "arc_index": 1,\n'
            f'      "start_chapter": {ranges[0][0]},\n'
            f'      "end_chapter": {ranges[0][1]},\n'
            '      "arc_title": "4-10字独一无二幕名",\n'
            f'      "sub_location": "{loc_example}",\n'
            f'      "arc_goal": "{goal_example}",\n'
            '      "arc_climax_twist": "本幕收尾的新反转"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        tp = f"把第 {plan_start}–{plan_end} 章严格按给定章号拆成 {len(ranges)} 个地点、玩法、反转完全不同的递增小幕，绝不循环复读老梗。直接输出规范 JSON。\n</think>\n"
        last_err: Exception | None = None
        for attempt in range(3):
            suffix = "" if attempt == 0 else f"\n【纠错重试】上一版报错：{last_err}。务必正好输出 {len(ranges)} 个严格对应章号区间、场景互不重样的 mini_arcs。"
            raw = self.complete_fn(up + suffix, tp)
            try:
                parsed = _extract_json_obj(raw)
                rows = parsed.get("mini_arcs") or parsed.get("arcs") or ()
                arcs: list[MiniArcSpec] = []
                for idx, ((a, b), row) in enumerate(zip(ranges, rows), 1):
                    if not isinstance(row, Mapping):
                        raise ValueError("mini_arc_row_not_mapping")
                    row_fixed = dict(row)
                    row_fixed["arc_index"] = idx
                    row_fixed["start_chapter"] = a
                    row_fixed["end_chapter"] = b
                    arcs.append(MiniArcSpec.from_mapping(row_fixed, index=idx))
                if len(arcs) != len(ranges):
                    raise ValueError(f"mini_arc_count_mismatch:{len(arcs)}!={len(ranges)}")
                # Reject duplicate arc goals
                for i in range(len(arcs)):
                    for j in range(i):
                        if _bigram_overlap(arcs[j].arc_goal, arcs[i].arc_goal) >= 0.60:
                            raise ValueError(f"duplicate_mini_arc_{i + 1}_and_{j + 1}")
                return arcs
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                last_err = exc
        raise ValueError(f"genesis_mini_arc_ladder_failed:{last_err}")

    def _synthesize_chapter_batch(
        self,
        *,
        book_title: str,
        volume: ElasticVolumeSpec,
        batch_start: int,
        batch_end: int,
        breakout_premise: str,
        new_cast_cards: Sequence[str],
        existing_cast_cards: Sequence[str],
        exploit_turn: CouncilTurn,
        chem_turn: CouncilTurn,
        deadlock: DeadlockBrief,
        prior_seeds: Sequence[ChapterBeatSeed],
        mini_arc: MiniArcSpec | None = None,
        tone_profile: str = "anomaly_comedy",
    ) -> list[ChapterBeatSeed]:
        all_names = []
        for card in list(existing_cast_cards) + list(new_cast_cards):
            n = re.split(r"[（(：:]", str(card), maxsplit=1)[0].strip()
            if n and n not in all_names:
                all_names.append(n)
        prior_text = ""
        forbidden_titles = [c.title_hint for c in prior_seeds if c.title_hint]
        if prior_seeds:
            prior_text = (
                "\n【前文已用过的章名与梗（以下全部用完即废，严禁在本幕任何一章里重复或换皮重演！）】\n"
                + "禁用旧章名：" + "、".join(f"《{t}》" for t in forbidden_titles[-16:]) + "\n"
                + "\n".join(
                    f"- 第{c.chapter}章《{c.title_hint}》：{c.beat_seed[:55]}"
                    for c in prior_seeds[-6:]
                )
            )
        arc_block = ""
        if mini_arc is not None:
            arc_block = (
                f"\n【本幕专属蓝图（第 {mini_arc.arc_index} 幕：《{mini_arc.arc_title}》）】\n"
                f"- 本幕专属新地点：{mini_arc.sub_location}\n"
                f"- 本幕核心推进：{mini_arc.arc_goal}\n"
                f"- 本幕收尾反转：{mini_arc.arc_climax_twist}\n"
            )

        protag_example = all_names[0] if all_names else "主角"
        partner_example = all_names[1] if len(all_names) >= 2 else protag_example
        cast_example = json.dumps(all_names[:3] if len(all_names) >= 2 else [protag_example], ensure_ascii=False)
        if tone_profile == "epic_emotional":
            batch_rules = (
                "【硬性拆章与情感/反循环纪律】\n"
                f"1. 必须按顺序覆盖从 {batch_start} 到 {batch_end} 的**每一章**，一章不漏，紧扣本幕新处境与已写前文一路推进，绝不倒回去重演前章！\n"
                "2. 每章 `title_hint` 必须全新、绝不与任何前章字面雷同；每章 `beat_seed` 写 80–135 字具体推进（承接上章余温 + 真实生存考验/人性抉择或双女主护短贴贴 + 直击人心的章尾钩子），与本卷任意前章重合度必须低于 50%！严禁出现编号XX、奇葩科幻小道具或搞笑卡BUG闹剧！\n"
                "3. 本幕内至少安排 1 章 `mood_tag` 为 `comedy_relief` 或 `banter_tension` 的带体温喘息/直球贴贴/烟火气走心章；`mood_tag` 只能选 `comedy_relief` / `banter_tension` / `escalation` / `twist_climax`。\n"
                f"4. `active_cast` 每章严格 2–4 个纯净人名（含主角{protag_example}），且本幕绝大多数章节必须留住核心搭档「{partner_example}」在场推进感情与双向救赎主线，绝不让新配角喧宾夺主！字符串内部严禁夹杂英文半角双引号 \" 。\n\n"
            )
        else:
            batch_rules = (
                "【硬性拆章与反循环纪律】\n"
                f"1. 必须按顺序覆盖从 {batch_start} 到 {batch_end} 的**每一章**，一章不漏，且紧扣本幕专属新地点与新任务，绝不倒回去重演前文演过的老梗！\n"
                "2. 每章 `title_hint` 必须全新不重名；每章 `beat_seed` 写 75–135 字具体推进（承接上章钩子 + 全新场景机关/嘴硬摩擦 + 章尾新钩子），与本卷任意前章重合度必须低于 50%！章尾钩子必须在反杀笑点、情感破防、旧账翻牌、能力夺权、关系洗牌间轮换，严禁每章都是“远处传来声音/门被推开”！\n"
                "3. 本幕内至少安排 1 章 `mood_tag` 为 `comedy_relief` 或 `banter_tension` 的全新搞笑/脱道具走心贴贴换气章；`mood_tag` 只能选 `comedy_relief` / `banter_tension` / `escalation` / `twist_climax`。\n"
                f"4. `active_cast` 每章严格 2–4 个纯净人名（含主角{protag_example}），注意在不同章间轮换搭档（防止单一配角连续霸屏整卷），并把旧卷支线角色自然带回戏眼。字符串内部严禁夹杂英文半角双引号 \" 。\n\n"
            )
        up = (
            f"你是【统战破局总攻脑】，正在为《{book_title}》第 {volume.volume_index} 卷《{volume.title}》（全卷第 {volume.start_chapter}–{volume.end_chapter} 章）"
            f"敲定本小幕 **第 {batch_start} 章 至 第 {batch_end} 章**（仅 {batch_end - batch_start + 1} 章）的零复读逐章细纲 JSON。\n\n"
            f"【本卷核心主线】{breakout_premise}\n"
            f"【可用角色全名单（每章 active_cast 严格限 2–4 人！）】{'、'.join(all_names)}\n"
            + (f"【本卷新角色卡】\n" + "\n".join(f"- {c}" for c in new_cast_cards) + "\n" if new_cast_cards else "【本卷新角色卡】无（专注深挖已有核心人物）\n")
            + f"{arc_block}"
            + f"{prior_text}\n\n"
            + batch_rules
            + "请严格只输出合法 JSON 对象：\n"
            "{\n"
            '  "chapters": [\n'
            "    {\n"
            f'      "chapter": {batch_start},\n'
            '      "title_hint": "全新不重名的章名方向",\n'
            '      "phase_tag": "phase_c_escalation",\n'
            f'      "active_cast": {cast_example},\n'
            '      "mood_tag": "banter_tension",\n'
            '      "beat_seed": "具体 80-130 字全新剧情骨架（绝不复述前章老梗）",\n'
            '      "foreshadow_cue": "可选：顺手埋设或回收的伏笔"\n'
            "    }\n"
            "  ]\n"
            "}"
        )
        tp = (
            f"紧扣本幕新场景与新反转，一口气排完第 {batch_start} 到 {batch_end} 章的全新细纲，"
            "绝不复用任何前章标题或旧梗，每章严格 2-4 人控场。直接输出合法 JSON。\n</think>\n"
        )
        expected = list(range(batch_start, batch_end + 1))
        last_err: Exception | None = None
        for attempt in range(4):
            suffix = (
                ""
                if attempt == 0
                else (
                    f"\n【死题裁判官打回重做（第 {attempt} 次重试）】上一版未通过反循环检验（{last_err}）！"
                    f"请彻底换掉重名标题和重复桥段（尤其绝不能再出现被点名的旧标题），写本幕专属全新推进与反转，按顺序完整输出第 {batch_start}–{batch_end} 章 JSON。"
                )
            )
            raw = self.complete_fn(up + suffix, tp)
            try:
                parsed = _extract_json_obj(raw)
                rows = parsed.get("chapters") or parsed.get("chapter_seeds") or ()
                got_map: dict[int, ChapterBeatSeed] = {}
                for row in rows:
                    if isinstance(row, Mapping) and row.get("chapter") is not None:
                        seed_obj = ChapterBeatSeed.from_mapping(row)
                        if batch_start <= seed_obj.chapter <= batch_end:
                            got_map[seed_obj.chapter] = seed_obj
                missing = [c for c in expected if c not in got_map]
                if missing:
                    raise ValueError(f"missing_batch_chapters:{missing}")
                batch_list = [got_map[c] for c in expected]
                # All-Pairs Anti-Loop Killer: reject any duplicate title or high overlap against ANY prior chapter
                # (strict 0.56 on attempts 0-2, slightly relaxed 0.62 on final attempt to avoid wasting a full volume on shared-cast bigram overlap)
                ov_limit = 0.62 if attempt >= 3 else 0.56
                all_so_far: list[ChapterBeatSeed] = list(prior_seeds)
                final_batch: list[ChapterBeatSeed] = []
                used_titles = {s.title_hint.strip() for s in prior_seeds}
                for cur_s in batch_list:
                    def _find_loop_conflict(cand: ChapterBeatSeed) -> tuple[ChapterBeatSeed | None, float]:
                        for old_s in all_so_far:
                            ov_v = _bigram_overlap(cand.beat_seed, old_s.beat_seed)
                            if ov_v >= ov_limit:
                                return old_s, ov_v
                        return None, 0.0

                    bad_old, bad_ov = _find_loop_conflict(cur_s)
                    if bad_old is not None and attempt >= 2:
                        # Targeted single-chapter surgical regeneration: keep all clean siblings in this batch
                        # and only rewrite the single colliding chapter!
                        for s_try in range(2):
                            fix_up = (
                                f"只重写《{book_title}》第 {cur_s.chapter} 章的 1 条全新细纲 JSON（第 {volume.volume_index} 卷《{volume.title}》）。\n"
                                f"上一版与第 {bad_old.chapter} 章《{bad_old.title_hint}》（{bad_old.beat_seed[:50]}）雷同（重合度 {bad_ov:.2f}），必须彻底换一个全新的地点/矛盾/情感转折！\n"
                                f"可用角色（挑2-4人，含{protag_example}）：{'、'.join(all_names)}\n"
                                f"本幕背景：{mini_arc.arc_goal if mini_arc else breakout_premise}\n"
                                '严格只输出单章 JSON：{"chapter": ' + str(cur_s.chapter) + ', "title_hint": "全新不重名标题", '
                                '"phase_tag": "' + cur_s.phase_tag + '", "active_cast": ' + cast_example + ', '
                                '"mood_tag": "escalation", "beat_seed": "90-130字全新剧情骨架（绝不复述前章）", "foreshadow_cue": ""}'
                            )
                            fix_tp = f"彻底抛弃旧梗，只写出第 {cur_s.chapter} 章的全新冲突与反转 JSON。\n</think>\n"
                            try:
                                fix_parsed = _extract_json_obj(self.complete_fn(fix_up, fix_tp))
                                if "chapters" in fix_parsed and isinstance(fix_parsed["chapters"], list) and fix_parsed["chapters"]:
                                    fix_parsed = fix_parsed["chapters"][0]
                                fix_parsed["chapter"] = cur_s.chapter
                                cand_s = ChapterBeatSeed.from_mapping(fix_parsed)
                                bad_old2, bad_ov2 = _find_loop_conflict(cand_s)
                                if bad_old2 is None:
                                    cur_s = cand_s
                                    bad_old, bad_ov = None, 0.0
                                    break
                                bad_old, bad_ov = bad_old2, bad_ov2
                            except Exception:
                                continue

                    if bad_old is not None:
                        raise ValueError(
                            f"loop_detected:ch{cur_s.chapter}_mirrors_ch{bad_old.chapter}"
                            f"(overlap={bad_ov:.2f},old=《{bad_old.title_hint}》:{bad_old.beat_seed[:28]})"
                        )
                    t_clean = cur_s.title_hint.strip()
                    near_dup_title = next(
                        (
                            ut
                            for ut in used_titles
                            if ut == t_clean or _bigram_overlap(ut, t_clean) >= 0.55
                        ),
                        None,
                    )
                    if near_dup_title is not None:
                        if attempt < 3:
                            dup_ch = next((o.chapter for o in all_so_far if o.title_hint.strip() == near_dup_title), 0)
                            raise ValueError(f"duplicate_title:ch{cur_s.chapter}_and_ch{dup_ch}({t_clean}~{near_dup_title})")
                        # Final attempt fallback when beat_seed itself is genuinely novel (<0.52 overlap): derive unique title from beat_seed/arc
                        arc_tag = (mini_arc.arc_title[:4] if mini_arc and mini_arc.arc_title else f"第{cur_s.chapter}局")
                        alt_title = f"{arc_tag}·{t_clean[:6]}"
                        if alt_title in used_titles:
                            alt_title = f"{t_clean[:8]}（下局{cur_s.chapter}）"
                        cur_s = ChapterBeatSeed(
                            chapter=cur_s.chapter,
                            title_hint=alt_title,
                            phase_tag=cur_s.phase_tag,
                            active_cast=cur_s.active_cast,
                            beat_seed=cur_s.beat_seed,
                            mood_tag=cur_s.mood_tag,
                            foreshadow_cue=cur_s.foreshadow_cue,
                        )
                        t_clean = alt_title
                    used_titles.add(t_clean)
                    all_so_far.append(cur_s)
                    final_batch.append(cur_s)
                return final_batch
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                last_err = exc
        raise ValueError(f"genesis_batch_{batch_start}_{batch_end}_failed:{last_err}")

    def run_volume_breakout_meeting(
        self,
        *,
        book_title: str,
        premise: str,
        roadmap: ElasticBookRoadmap,
        volume_index: int,
        existing_cast_cards: Sequence[str],
        world_axioms: Sequence[str],
        prev_volume_finale: str = "",
        prev_epilogue: str = "",
        batch_size: int = 5,
        locked_prefix_seeds: Sequence[ChapterBeatSeed] = (),
        reuse_meta: Mapping[str, Any] | None = None,
        catalyst_directive: str = "",
        enable_chemistry_audition: bool = False,
        tone_profile: str = "",
    ) -> VolumeBeatSheet:
        """Execute the full Collective-Breakout Genesis Council with Mini-Arc Ladder & All-Pairs Anti-Loop Killer."""
        vol = next((v for v in roadmap.volumes if v.volume_index == int(volume_index)), None)
        if vol is None:
            raise ValueError(f"volume_not_found_in_roadmap:{volume_index}")

        eff_tone = tone_profile or infer_catalyst_tone(
            premise=premise, world_axioms=world_axioms, cast_cards=existing_cast_cards
        )
        deadlock = build_deadlock_brief(
            volume=vol,
            roadmap=roadmap,
            existing_cast_cards=existing_cast_cards,
            prev_volume_finale=prev_volume_finale,
            prev_epilogue=prev_epilogue,
            tone_profile=eff_tone,
            world_axioms=world_axioms,
            premise=premise,
        )
        prefix_list = sorted(
            [s for s in locked_prefix_seeds if vol.start_chapter <= s.chapter <= vol.end_chapter],
            key=lambda s: s.chapter,
        )
        locked_prefix_note = ""
        if prefix_list:
            locked_prefix_note = (
                "【本卷已定稿的开篇章节（神圣不可推翻！全卷方案必须无缝承接这些已发生剧情，从下一章接着演）】\n"
                + "\n".join(
                    f"- 第{s.chapter}章《{s.title_hint}》（出场：{'、'.join(s.active_cast)}）：{s.beat_seed[:120]}"
                    for s in prefix_list
                )
            )
        if reuse_meta:
            breakout_premise = str(reuse_meta.get("breakout_premise") or "").strip()
            new_cast = _str_tuple(reuse_meta.get("new_cast_cards"), limit=6)
            new_axioms = _str_tuple(reuse_meta.get("new_world_axioms"), limit=8)
            existing_turns = [
                CouncilTurn.from_mapping(t) if isinstance(t, Mapping) else t
                for t in (reuse_meta.get("council_transcript") or ())
            ]
            turn_1 = existing_turns[0] if len(existing_turns) >= 1 else self._run_exploit_architect(
                book_title=book_title, premise=premise, deadlock=deadlock,
                existing_cast_cards=existing_cast_cards, world_axioms=world_axioms,
                tone_profile=eff_tone, locked_prefix_note=locked_prefix_note,
            )
            turn_2 = existing_turns[1] if len(existing_turns) >= 2 else self._run_chemistry_saboteur(
                book_title=book_title, deadlock=deadlock, exploit_turn=turn_1,
                existing_cast_cards=existing_cast_cards,
                tone_profile=eff_tone, locked_prefix_note=locked_prefix_note,
            )
            turn_3 = existing_turns[2] if len(existing_turns) >= 3 else CouncilTurn(
                round_index=3, role="breakout_showrunner", codename="统战破局总攻脑",
                objective="复用本卷既有越狱主线与新人物卡，启动分幕防循环细纲重构",
                proposal=f"越狱主线：{breakout_premise}",
            )
        else:
            turn_1 = self._run_exploit_architect(
                book_title=book_title,
                premise=premise,
                deadlock=deadlock,
                existing_cast_cards=existing_cast_cards,
                world_axioms=world_axioms,
                catalyst_directive=catalyst_directive,
                tone_profile=eff_tone,
                locked_prefix_note=locked_prefix_note,
            )
            turn_2 = self._run_chemistry_saboteur(
                book_title=book_title,
                deadlock=deadlock,
                exploit_turn=turn_1,
                existing_cast_cards=existing_cast_cards,
                catalyst_directive=catalyst_directive,
                tone_profile=eff_tone,
                locked_prefix_note=locked_prefix_note,
            )
            meta = self._synthesize_volume_meta(
                book_title=book_title,
                volume=vol,
                deadlock=deadlock,
                exploit_turn=turn_1,
                chem_turn=turn_2,
                existing_cast_cards=existing_cast_cards,
                tone_profile=eff_tone,
            )
            breakout_premise = str(meta.get("breakout_premise") or "").strip()
            new_cast = _str_tuple(meta.get("new_cast_cards"), limit=6)
            new_axioms = _str_tuple(meta.get("new_world_axioms"), limit=8)
            turn_3 = CouncilTurn(
                round_index=3,
                role="breakout_showrunner",
                codename="统战破局总攻脑",
                objective="定稿本卷核心破局线、新人物卡、分幕小单元阶梯与全卷零复读细纲",
                proposal=(
                    f"越狱主线：{breakout_premise}\n"
                    + ("新登场人物：\n" + "\n".join(f"- {c}" for c in new_cast) + "\n" if new_cast else "")
                    + ("新增公理：\n" + "\n".join(f"- {a}" for a in new_axioms) if new_axioms else "")
                ).strip(),
            )

        audition_turn: CouncilTurn | None = None
        audition_spark = ""
        if enable_chemistry_audition:
            audition_turn, audition_spark = self._run_chemistry_audition(
                book_title=book_title,
                volume=vol,
                breakout_premise=breakout_premise,
                existing_cast_cards=existing_cast_cards,
                new_cast_cards=new_cast,
                world_axioms=list(world_axioms) + list(new_axioms),
                turns=4,
                tone_profile=eff_tone,
            )

        all_seeds: list[ChapterBeatSeed] = sorted(
            [s for s in locked_prefix_seeds if vol.start_chapter <= s.chapter <= vol.end_chapter],
            key=lambda s: s.chapter,
        )
        plan_start = (all_seeds[-1].chapter + 1) if all_seeds else vol.start_chapter
        mini_arcs: list[MiniArcSpec] = []
        if plan_start <= vol.end_chapter:
            mini_arcs = self._plan_mini_arc_ladder(
                book_title=book_title,
                volume=vol,
                plan_start=plan_start,
                plan_end=vol.end_chapter,
                breakout_premise=breakout_premise,
                new_cast_cards=new_cast,
                exploit_turn=turn_1,
                chem_turn=turn_2,
                locked_prefix_seeds=all_seeds,
                target_arc_len=max(4, min(6, int(batch_size))),
                audition_spark=audition_spark,
                tone_profile=eff_tone,
            )
            for arc in mini_arcs:
                batch = self._synthesize_chapter_batch(
                    book_title=book_title,
                    volume=vol,
                    batch_start=arc.start_chapter,
                    batch_end=arc.end_chapter,
                    breakout_premise=breakout_premise,
                    new_cast_cards=new_cast,
                    existing_cast_cards=existing_cast_cards,
                    exploit_turn=turn_1,
                    chem_turn=turn_2,
                    deadlock=deadlock,
                    prior_seeds=all_seeds,
                    mini_arc=arc,
                    tone_profile=eff_tone,
                )
                all_seeds.extend(batch)

        turns_tuple = (turn_1, turn_2, turn_3, audition_turn) if audition_turn is not None else (turn_1, turn_2, turn_3)
        draft_sheet = VolumeBeatSheet(
            volume_id=vol.volume_id,
            volume_index=vol.volume_index,
            volume_title=vol.title,
            start_chapter=vol.start_chapter,
            end_chapter=vol.end_chapter,
            deadlock_brief=deadlock,
            breakout_premise=breakout_premise,
            new_cast_cards=new_cast,
            new_world_axioms=new_axioms,
            mini_arcs=tuple(mini_arcs),
            council_transcript=turns_tuple,
            chapter_seeds=tuple(all_seeds),
            audition_spark=audition_spark,
        )
        verdict, notes = audit_volume_beat_sheet(draft_sheet, existing_cast_cards=existing_cast_cards)
        return VolumeBeatSheet(
            volume_id=draft_sheet.volume_id,
            volume_index=draft_sheet.volume_index,
            volume_title=draft_sheet.volume_title,
            start_chapter=draft_sheet.start_chapter,
            end_chapter=draft_sheet.end_chapter,
            deadlock_brief=draft_sheet.deadlock_brief,
            breakout_premise=draft_sheet.breakout_premise,
            new_cast_cards=draft_sheet.new_cast_cards,
            new_world_axioms=draft_sheet.new_world_axioms,
            mini_arcs=draft_sheet.mini_arcs,
            council_transcript=draft_sheet.council_transcript,
            chapter_seeds=draft_sheet.chapter_seeds,
            gatekeeper_verdict=verdict,
            gatekeeper_notes=notes,
            audition_spark=audition_spark,
        )


__all__ = [
    "MOOD_TAGS",
    "DeadlockBrief",
    "CouncilTurn",
    "MiniArcSpec",
    "ChapterBeatSeed",
    "VolumeBeatSheet",
    "build_deadlock_brief",
    "audit_volume_beat_sheet",
    "V5BreakoutCouncil",
]
