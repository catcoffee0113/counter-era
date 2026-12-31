"""Deterministic scene co-construction brief for the V5 writer handoff.

``SceneBrief`` is the narrow bridge between V4's canonical chapter plan and
WriterMind.  It contains intentions and local dramatic relationships, never a
new world fact.  The first implementation is assembled from existing
MuseMind, ActorMind and ChapterPlan packets so V5 can be measured without
adding a hidden model call.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any, Mapping, Sequence


def _text(value: Any, name: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise TypeError(name)
    value = value.strip()
    if not value and not allow_empty:
        raise ValueError(name)
    return value


def _strings(value: Any, *, limit: int = 8) -> tuple[str, ...]:
    if isinstance(value, str):
        value = (value,)
    out: list[str] = []
    for item in value or ():
        text = str(item).strip()
        if text and text not in out:
            out.append(text)
        if len(out) >= limit:
            break
    return tuple(out)


def _rows(value: Any, *, limit: int = 8) -> tuple[Mapping[str, Any], ...]:
    if isinstance(value, Mapping) or isinstance(value, (str, bytes)):
        value = ()
    return tuple(dict(item) for item in (value or ())
                 if isinstance(item, Mapping))[:limit]


@dataclass(frozen=True)
class SceneBrief:
    """Positive scene instructions with proposal-only provenance."""

    chapter: int
    scene_id: str
    scene_anchor: str
    immediate_situation: str
    active_characters: tuple[Mapping[str, Any], ...] = ()
    character_intentions: tuple[Mapping[str, Any], ...] = ()
    character_misalignments: tuple[Mapping[str, Any], ...] = ()
    attention_focus: tuple[str, ...] = ()
    concrete_objects: tuple[Mapping[str, Any], ...] = ()
    action_reactions: tuple[Mapping[str, Any], ...] = ()
    subtext_turns: tuple[str, ...] = ()
    dialogue_pressure: tuple[str, ...] = ()
    local_consequence: str = ""
    sensory_register: tuple[str, ...] = ()
    positive_craft_guidance: tuple[str, ...] = ()
    unresolved_tension: tuple[str, ...] = ()
    source_plan_id: str = ""
    source_snapshot_head: int = 0
    # V5.2 Syuzhet & Fabula bridge extensions (default empty for 100% backward compatibility)
    scene_packet: Mapping[str, Any] = field(default_factory=dict)
    human_texture_slots: Mapping[str, Any] = field(default_factory=dict)
    fact_nails: tuple[str, ...] = ()
    chapter_hook: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        if type(self.chapter) is not int or self.chapter < 1:
            raise ValueError("scene_brief_chapter")
        if type(self.source_snapshot_head) is not int or self.source_snapshot_head < 0:
            raise ValueError("scene_brief_snapshot_head")
        for name in ("scene_id", "scene_anchor", "immediate_situation"):
            object.__setattr__(self, name, _text(getattr(self, name), name))
        object.__setattr__(self, "source_plan_id", _text(self.source_plan_id, "source_plan_id", allow_empty=True))
        for name in (
            "active_characters", "character_intentions", "character_misalignments",
            "concrete_objects", "action_reactions",
        ):
            object.__setattr__(self, name, _rows(getattr(self, name)))
        for name in (
            "attention_focus", "subtext_turns", "dialogue_pressure", "sensory_register",
            "positive_craft_guidance", "unresolved_tension",
        ):
            object.__setattr__(self, name, _strings(getattr(self, name)))
        object.__setattr__(self, "local_consequence", _text(self.local_consequence, "local_consequence", allow_empty=True))
        object.__setattr__(self, "scene_packet", dict(self.scene_packet) if isinstance(self.scene_packet, Mapping) else {})
        object.__setattr__(self, "human_texture_slots", dict(self.human_texture_slots) if isinstance(self.human_texture_slots, Mapping) else {})
        object.__setattr__(self, "fact_nails", _strings(self.fact_nails, limit=12))
        object.__setattr__(self, "chapter_hook", dict(self.chapter_hook) if isinstance(self.chapter_hook, Mapping) else {})

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _beat_dict(beat: Any) -> dict[str, Any]:
    if isinstance(beat, Mapping):
        return dict(beat)
    method = getattr(beat, "to_dict", None)
    if callable(method):
        value = method()
        return dict(value) if isinstance(value, Mapping) else {}
    return {key: getattr(beat, key, "") for key in (
        "id", "purpose", "trigger", "action", "obstacle", "constraint", "consequence")}


def _actor_dict(actor: Any) -> dict[str, Any]:
    if isinstance(actor, Mapping):
        return dict(actor)
    method = getattr(actor, "to_dict", None)
    value = method() if callable(method) else {}
    return dict(value) if isinstance(value, Mapping) else {}


def _positive_guidance(scene_anchor: str, objective: str, style: Mapping[str, Any] | None) -> tuple[str, ...]:
    """Select a few positive craft moves for this scene, without prohibition lists."""
    text = f"{scene_anchor} {objective}"
    guidance = [
        "从人物正在处理的动作、声音或现场变化进入，让读者立刻站在场内",
        "让每个重要动作留下可见反应、关系变化或现实后果",
        "让人物通过选择、停顿、打断和具体物件表现立场，保留各自的说话节奏",
        "让解释嵌入人物当下的争执、判断或操作，信息随着互动逐步显露",
        "在本章最后一个具体动作或答复落地处收束，让余味来自已经发生的变化",
    ]
    if any(key in text for key in ("交锋", "对峙", "争执", "谈判", "交涉")):
        guidance[2] = "让双方带着不同目的说话，先回应对方的动作或话头，再暴露自己的下一步"
    elif any(key in text for key in ("险境", "追击", "逃生", "抢救", "撤离")):
        guidance[2] = "让环境压力不断改变人物的选择，动作、阻力和身体反应紧挨着出现"
    elif any(key in text for key in ("调查", "追查", "核验", "证据", "机制")):
        guidance[3] = "让新信息通过观察、试探和设备反馈逐步出现，每次判断都带来下一步动作"
    if isinstance(style, Mapping):
        traits = _strings(style.get("traits", ()), limit=1)
        if traits:
            guidance.append("把当前文风包的节奏特点落在人物动作和对话中：" + traits[0])
    return tuple(guidance[:6])


def build_scene_brief(
    context: Any,
    plan: Any,
    *,
    actor_advice: Sequence[Any] = (),
    selected_cast: Sequence[Mapping[str, Any]] = (),
    narrative_slice: Mapping[str, Any] | None = None,
    scene_packet: Mapping[str, Any] | None = None,
    dramatic_plan: Any | None = None,
) -> SceneBrief:
    """Assemble a SceneBrief from already-authorized V4 packets."""
    chapter = int(getattr(context, "chapter", 0))
    objective = str(getattr(plan, "objective", "") or getattr(context, "task", "")).strip()
    route = narrative_slice if isinstance(narrative_slice, Mapping) else {}
    target = route.get("chapter_target") if isinstance(route.get("chapter_target"), Mapping) else {}
    scene_anchor = str(
        target.get("scene_anchor") or route.get("scene_anchor") or
        getattr(plan, "scene_anchor", "") or "当前场景"
    ).strip()
    if not scene_anchor:
        scene_anchor = "当前场景"
    beats = tuple(_beat_dict(beat) for beat in (getattr(plan, "beats", ()) or ()))
    first = beats[0] if beats else {}
    last = beats[-1] if beats else {}
    immediate = str(first.get("trigger") or first.get("purpose") or objective).strip()
    actor_rows = tuple(_actor_dict(item) for item in (actor_advice or ()))
    cast_rows = _rows(selected_cast or getattr(context, "selected_cast", ()), limit=8)
    if not cast_rows:
        cast_rows = _rows(getattr(context, "active_characters", ()), limit=8)
    intentions = []
    misalignments = []
    subtext = []
    pressure = []
    for row in actor_rows:
        ident = str(row.get("character_id", "")).strip()
        if not ident:
            continue
        intent = {
            "character_id": ident,
            "goal": str(row.get("goal", "")).strip(),
            "proposed_action": str(row.get("proposed_action", "")).strip(),
            "emotional_trajectory": str(row.get("emotional_trajectory", "")).strip(),
        }
        intentions.append({key: value for key, value in intent.items() if value})
        mismatch = {
            "character_id": ident,
            "constraint": str(row.get("constraint", "")).strip(),
            "possible_deviation": str(row.get("possible_deviation", "")).strip(),
            "fear": str(row.get("fear", "")).strip(),
        }
        mismatch = {key: value for key, value in mismatch.items() if value}
        if len(mismatch) > 1:
            misalignments.append(mismatch)
        if row.get("planned_relationship_change"):
            subtext.append(f"{ident}的关系变化通过当下行动显露：{row['planned_relationship_change']}")
        if row.get("constraint"):
            pressure.append(f"{ident}的选择受到{row['constraint']}牵制")
    # Keep only concrete cards that the approved chapter material actually
    # mentions.  Passing the whole world inventory here would turn SceneBrief
    # into a second world book and prime the writer with unrelated locations or
    # creatures.
    mention_blob = " ".join(
        [objective, scene_anchor, immediate]
        + [str(value) for beat in beats for value in beat.values()]
        + [str(value) for value in target.values()]
    )
    objects = []
    for row in getattr(context, "known_entities", ()) or ():
        if not isinstance(row, Mapping) or str(row.get("kind", "")) == "人物":
            continue
        label = str(row.get("label", "")).strip()
        ident = str(row.get("id", "")).strip()
        if label and label not in mention_blob and ident and ident not in mention_blob:
            continue
        item = {key: row.get(key) for key in ("id", "label", "kind") if row.get(key) is not None}
        if item:
            objects.append(item)
    action_reactions = []
    for index, beat in enumerate(beats[:8], 1):
        if beat.get("action") or beat.get("consequence"):
            action_reactions.append({
                "order": index,
                "action": str(beat.get("action", "")).strip(),
                "reaction": str(beat.get("consequence", "")).strip(),
                "obstacle": str(beat.get("obstacle", "")).strip(),
            })
    unresolved = _strings(
        list(getattr(plan, "advanced_threads", ()) or ()) +
        list(getattr(plan, "relationship_changes", ()) or ()) +
        list(route.get("open_threads", ()) if isinstance(route.get("open_threads"), (list, tuple)) else ()),
        limit=8,
    )
    focus = _strings((objective, str(first.get("action", "")), str(first.get("obstacle", ""))), limit=4)
    style = getattr(context, "style_profile", None)
    plan_id = ""
    outline = getattr(plan, "outline_decision", {})
    if isinstance(outline, Mapping):
        plan_id = str(outline.get("plan_id", outline.get("id", "")) or "")
    scene_id = f"chapter-{chapter:03d}.scene-01"
    packet_dict = dict(scene_packet) if isinstance(scene_packet, Mapping) else {}
    texture_slots: dict[str, Any] = {}
    fact_nails_list: list[str] = []
    hook_dict: dict[str, Any] = {}
    if dramatic_plan is not None:
        d_blocks = getattr(dramatic_plan, "blocks", ()) or ()
        texture_slots = {
            "opening_300_hook": str(getattr(dramatic_plan, "opening_300_hook", "") or ""),
            "emotion_wave": str(getattr(dramatic_plan, "emotion_wave", "") or ""),
            "micro_payoff": str(getattr(dramatic_plan, "micro_payoff", "") or ""),
            "jargon_budget": list(getattr(dramatic_plan, "jargon_budget", ()) or ()),
            "blocks": [b.to_dict() if hasattr(b, "to_dict") else dict(b) for b in d_blocks],
        }
        for b in d_blocks:
            for nail in (getattr(b, "fact_nails", ()) if not isinstance(b, Mapping) else b.get("fact_nails", ())):
                ns = str(nail).strip()
                if ns and ns not in fact_nails_list:
                    fact_nails_list.append(ns)
        ch_hook = getattr(dramatic_plan, "chapter_hook", None)
        if ch_hook is not None:
            hook_dict = ch_hook.to_dict() if hasattr(ch_hook, "to_dict") else dict(ch_hook)
    return SceneBrief(
        chapter=chapter,
        scene_id=scene_id,
        scene_anchor=scene_anchor,
        immediate_situation=immediate or objective,
        active_characters=cast_rows,
        character_intentions=tuple(intentions[:8]),
        character_misalignments=tuple(misalignments[:8]),
        attention_focus=focus,
        concrete_objects=tuple(objects[:8]),
        action_reactions=tuple(action_reactions),
        subtext_turns=_strings(subtext, limit=6),
        dialogue_pressure=_strings(pressure, limit=6),
        local_consequence=str(last.get("consequence", "") or "").strip(),
        sensory_register=_strings((scene_anchor, str((style or {}).get("narration", ""))), limit=3),
        positive_craft_guidance=_positive_guidance(scene_anchor, objective, style),
        unresolved_tension=unresolved,
        source_plan_id=plan_id,
        source_snapshot_head=int(getattr(context, "snapshot_head", 0) or 0),
        scene_packet=packet_dict,
        human_texture_slots=texture_slots,
        fact_nails=tuple(fact_nails_list[:12]),
        chapter_hook=hook_dict,
    )


__all__ = ["SceneBrief", "build_scene_brief"]
