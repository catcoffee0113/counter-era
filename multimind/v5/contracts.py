"""Small, serialisable V5 sidecar contracts.

These contracts do not replace V4's world or production contracts. They keep
research state beside a chapter so an experiment can be replayed without
granting a model direct fact-writing permission.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Mapping, Sequence


def _strings(value: Any) -> tuple[str, ...]:
    if isinstance(value, str):
        value = (value,)
    return tuple(str(item).strip() for item in (value or ()) if str(item).strip())


def _mapping(value: Any) -> dict[str, Any]:
    return dict(value) if isinstance(value, Mapping) else {}


@dataclass(frozen=True)
class EventNode:
    """A planned event node imported from a paper planner or V4 ChapterPlan."""

    event_id: str
    actor_ids: tuple[str, ...] = ()
    place_id: str = ""
    goal_id: str = ""
    action: str = ""
    preconditions: tuple[str, ...] = ()
    planned_consequence: str = ""
    parent_event_ids: tuple[str, ...] = ()
    chapter: int | None = None
    narration_order: int | None = None
    status: str = "planned"
    source: str = ""

    def __post_init__(self) -> None:
        if not str(self.event_id).strip():
            raise ValueError("event_id_required")
        object.__setattr__(self, "event_id", str(self.event_id).strip())
        object.__setattr__(self, "actor_ids", _strings(self.actor_ids))
        object.__setattr__(self, "preconditions", _strings(self.preconditions))
        object.__setattr__(self, "parent_event_ids", _strings(self.parent_event_ids))
        object.__setattr__(self, "place_id", str(self.place_id or "").strip())
        object.__setattr__(self, "goal_id", str(self.goal_id or "").strip())
        object.__setattr__(self, "action", str(self.action or "").strip())
        object.__setattr__(self, "planned_consequence", str(self.planned_consequence or "").strip())
        object.__setattr__(self, "status", str(self.status or "planned").strip())
        object.__setattr__(self, "source", str(self.source or "").strip())

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any], *, source: str = "") -> "EventNode":
        if not isinstance(raw, Mapping):
            raise TypeError("event_node_mapping_required")
        actor_ids = raw.get("actor_ids", raw.get("characters", raw.get("character", ())))
        return cls(
            event_id=str(raw.get("event_id", raw.get("id", ""))),
            actor_ids=_strings(actor_ids),
            place_id=str(raw.get("place_id", raw.get("location", raw.get("setting", "")))),
            goal_id=str(raw.get("goal_id", raw.get("goal", ""))),
            action=str(raw.get("action", raw.get("event", raw.get("plot", "")))),
            preconditions=_strings(raw.get("preconditions", raw.get("constraints", ()))),
            planned_consequence=str(raw.get("planned_consequence", raw.get("consequence", ""))),
            parent_event_ids=_strings(raw.get("parent_event_ids", raw.get("parents", ()))),
            chapter=int(raw["chapter"]) if raw.get("chapter") is not None else None,
            narration_order=int(raw["narration_order"]) if raw.get("narration_order") is not None else None,
            status=str(raw.get("status", "planned")),
            source=str(raw.get("source", source)),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class EventGraph:
    """A read-only causal sidecar. It has no KnowledgeBase write authority."""

    graph_id: str
    nodes: tuple[EventNode, ...] = ()
    source: str = ""
    version: int = 1

    def __post_init__(self) -> None:
        if not str(self.graph_id).strip():
            raise ValueError("graph_id_required")
        rows = tuple(self.nodes or ())
        ids: set[str] = set()
        for node in rows:
            if not isinstance(node, EventNode):
                raise TypeError("event_graph_nodes_must_be_event_nodes")
            if node.event_id in ids:
                raise ValueError(f"duplicate_event_id:{node.event_id}")
            ids.add(node.event_id)
        object.__setattr__(self, "graph_id", str(self.graph_id).strip())
        object.__setattr__(self, "nodes", rows)
        object.__setattr__(self, "source", str(self.source or "").strip())
        object.__setattr__(self, "version", int(self.version or 1))

    @classmethod
    def from_nodes(cls, graph_id: str, rows: Sequence[Mapping[str, Any]], *, source: str = "") -> "EventGraph":
        return cls(graph_id=graph_id, nodes=tuple(EventNode.from_mapping(row, source=source) for row in rows), source=source)

    @classmethod
    def from_chapter_plan(cls, plan: Any, *, graph_id: str, source: str = "v4.chapter_plan") -> "EventGraph":
        beats = (plan.get("beats") if isinstance(plan, Mapping) else getattr(plan, "beats", ())) or ()
        rows: list[dict[str, Any]] = []
        for index, beat in enumerate(beats, 1):
            raw = beat if isinstance(beat, Mapping) else getattr(beat, "to_dict", lambda: {})()
            raw = _mapping(raw)
            rows.append({
                "event_id": raw.get("beat_id", raw.get("event_id", f"{graph_id}.beat.{index}")),
                "actor_ids": raw.get("actor_ids", raw.get("characters", ())),
                "place_id": raw.get("place_id", raw.get("scene_anchor", "")),
                "goal_id": raw.get("goal_id", getattr(plan, "objective", "")),
                "action": raw.get("action", raw.get("purpose", "")),
                "preconditions": raw.get("constraints", raw.get("preconditions", ())),
                "planned_consequence": raw.get("consequence", ""),
                "parent_event_ids": (() if index == 1 else (f"{graph_id}.beat.{index - 1}",)),
                "chapter": getattr(plan, "chapter", None),
                "narration_order": index,
                "source": source,
            })
        return cls.from_nodes(graph_id, rows, source=source)

    def to_dict(self) -> dict[str, Any]:
        return {
            "graph_id": self.graph_id,
            "version": self.version,
            "source": self.source,
            "nodes": [node.to_dict() for node in self.nodes],
        }


@dataclass(frozen=True)
class FabulaEvent:
    """A world event that is allowed into the ledger only after explicit commit."""

    event_id: str
    chapter: int
    action_id: str
    actor_ids: tuple[str, ...] = ()
    target_ids: tuple[str, ...] = ()
    parent_event_ids: tuple[str, ...] = ()
    preconditions: tuple[str, ...] = ()
    outcome: str = ""
    witnessed_by: tuple[str, ...] = ()
    private_reveals: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    unresolved_risks: tuple[str, ...] = ()
    commitments: tuple[str, ...] = ()
    world_commit_id: str = ""
    committed_at: str = ""

    def __post_init__(self) -> None:
        if int(self.chapter) < 1:
            raise ValueError("fabula_chapter_must_be_positive")
        if not str(self.event_id).strip() or not str(self.action_id).strip():
            raise ValueError("fabula_event_and_action_required")
        if not str(self.world_commit_id).strip():
            raise ValueError("fabula_world_commit_id_required")
        object.__setattr__(self, "chapter", int(self.chapter))
        for name in ("actor_ids", "target_ids", "parent_event_ids", "preconditions", "witnessed_by", "unresolved_risks", "commitments"):
            object.__setattr__(self, name, _strings(getattr(self, name)))
        reveals = {
            str(audience): _strings(values)
            for audience, values in dict(self.private_reveals or {}).items()
            if str(audience).strip()
        }
        object.__setattr__(self, "private_reveals", reveals)
        object.__setattr__(self, "committed_at", str(self.committed_at or datetime.now(timezone.utc).isoformat()))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class FabulaEventLedger:
    """Append-only experiment ledger fed by committed WorldEngine events."""

    events: list[FabulaEvent] = field(default_factory=list)

    def append_committed(self, event: FabulaEvent, *, trial: bool = False) -> FabulaEvent:
        if trial:
            raise ValueError("trial_result_cannot_enter_fabula_ledger")
        if any(row.event_id == event.event_id for row in self.events):
            existing = next(row for row in self.events if row.event_id == event.event_id)
            if existing.to_dict() != event.to_dict():
                raise ValueError(f"conflicting_fabula_event:{event.event_id}")
            return existing
        self.events.append(event)
        return event

    def to_dict(self) -> dict[str, Any]:
        return {"events": [row.to_dict() for row in self.events]}

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any] | None) -> "FabulaEventLedger":
        rows = []
        for item in (raw or {}).get("events", ()) if isinstance(raw, Mapping) else ():
            if isinstance(item, Mapping):
                rows.append(FabulaEvent(**item))
        return cls(rows)


@dataclass(frozen=True)
class WorldCommitReceipt:
    """Authoritative receipt returned by the formal world commit boundary."""

    book: str
    branch: str
    chapter: int
    version: int
    world_commit_id: str
    state_digest: str
    draft_sha256: str = ""

    def __post_init__(self) -> None:
        for name in ("book", "branch", "world_commit_id", "state_digest"):
            if not str(getattr(self, name) or "").strip():
                raise ValueError(f"commit_{name}_required")
            object.__setattr__(self, name, str(getattr(self, name)).strip())
        if type(self.chapter) is not int or self.chapter < 1:
            raise ValueError("commit_chapter")
        if type(self.version) is not int or self.version < 0:
            raise ValueError("commit_version")
        object.__setattr__(self, "chapter", int(self.chapter))
        object.__setattr__(self, "version", int(self.version))
        if self.draft_sha256:
            object.__setattr__(self, "draft_sha256", str(self.draft_sha256).strip())

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SceneHandoff:
    """A trial-to-production handoff. It contains intent, never commit proof."""

    scene_id: str
    chapter: int
    action_id: str
    actor_id: str
    operations: tuple[Mapping[str, Any], ...] = ()
    trial_branch: str = ""
    trial_state_digest: str = ""
    trial_world_event_id: str = ""
    commit_evidence_required: bool = True

    def __post_init__(self) -> None:
        for name in ("scene_id", "action_id", "actor_id", "trial_branch",
                     "trial_state_digest", "trial_world_event_id"):
            if not str(getattr(self, name) or "").strip():
                raise ValueError(f"scene_handoff_{name}_required")
            object.__setattr__(self, name, str(getattr(self, name)).strip())
        if type(self.chapter) is not int or self.chapter < 1:
            raise ValueError("scene_handoff_chapter")
        object.__setattr__(self, "chapter", int(self.chapter))
        if isinstance(self.operations, (str, bytes)) or any(
                not isinstance(item, Mapping) for item in self.operations):
            raise TypeError("scene_handoff_operations")
        object.__setattr__(self, "operations", tuple(dict(item) for item in self.operations))
        object.__setattr__(self, "commit_evidence_required", bool(self.commit_evidence_required))

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class NarrativeFeedback:
    """Feedback vector layered on top of existing ReaderReview."""

    chapter: int
    source: str = "readermind"
    scores: Mapping[str, float] = field(default_factory=dict)
    evidence_spans: tuple[Mapping[str, Any], ...] = ()
    risk_flags: tuple[str, ...] = ()
    repair_scope: tuple[str, ...] = ()
    confidence: float | None = None

    def __post_init__(self) -> None:
        if int(self.chapter) < 1:
            raise ValueError("feedback_chapter_must_be_positive")
        clean_scores: dict[str, float] = {}
        for key, value in dict(self.scores or {}).items():
            try:
                clean_scores[str(key)] = float(value)
            except (TypeError, ValueError):
                continue
        object.__setattr__(self, "chapter", int(self.chapter))
        object.__setattr__(self, "scores", clean_scores)
        object.__setattr__(self, "evidence_spans", tuple(dict(x) for x in (self.evidence_spans or ()) if isinstance(x, Mapping)))
        object.__setattr__(self, "risk_flags", _strings(self.risk_flags))
        object.__setattr__(self, "repair_scope", _strings(self.repair_scope))
        if self.confidence is not None:
            object.__setattr__(self, "confidence", max(0.0, min(1.0, float(self.confidence))))

    @classmethod
    def from_reader_review(cls, chapter: int, review: Any, *, source: str = "readermind") -> "NarrativeFeedback":
        raw = review.to_dict() if hasattr(review, "to_dict") else dict(review or {})
        scores: dict[str, Any] = {}
        for key in (
            "agency", "causal_consequence", "character_voice_separation", "theme_overexplanation",
            "temporal_complexity", "affective_motion", "style_diversity", "repetition_risk",
            "engagement", "novelty", "boredom", "confusion",
        ):
            if key in raw and isinstance(raw[key], (int, float)):
                scores[key] = raw[key]
        risk = raw.get("risk_flags", raw.get("must_fix", ()))
        evidence = raw.get("evidence_spans", raw.get("evidence", ()))
        repair = raw.get("repair_scope", ())
        return cls(
            chapter=chapter,
            source=source,
            scores=scores,
            evidence_spans=evidence,
            risk_flags=risk,
            repair_scope=repair,
            confidence=raw.get("confidence"),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
