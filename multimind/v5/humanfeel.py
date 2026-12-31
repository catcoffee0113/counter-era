"""Scene-level human-feel review for the V5 research sidecar.

This module is intentionally advisory.  A review points at prose that a
reader may experience as synthetic and describes a local direction for
revision.  It never supplies replacement prose, world facts, or a commit.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import re
from typing import Any, Mapping


HUMANFEEL_CATEGORIES = frozenset({
    "exposition_dump",
    "voice_merge",
    "emotion_labeling",
    "synthetic_metaphor",
    "action_without_consequence",
    "template_repetition",
    "overwritten_closing",
})
_SEVERITY_RANK = {"high": 3, "medium": 2, "low": 1}
_SCORE_NAMES = (
    "naturalness",
    "voice_distinctness",
    "embodied_action",
    "subtext",
    "restraint",
)


def _text(value: Any, name: str, *, allow_empty: bool = False) -> str:
    if not isinstance(value, str):
        raise TypeError(name)
    value = value.strip()
    if not value and not allow_empty:
        raise ValueError(name)
    return value


def _bounded(value: Any, name: str, default: float = 0.0) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    if number != number or number in (float("inf"), float("-inf")):
        number = default
    return max(0.0, min(1.0, number))


@dataclass(frozen=True)
class SceneHumanFeelIssue:
    """One evidence-backed local prose observation.

    ``quote`` is kept verbatim.  ``start`` and ``end`` are character offsets
    in the exact draft used for review, which makes later human inspection
    deterministic without granting this object rewrite authority.
    """

    scene_id: str
    paragraph_index: int
    quote: str
    category: str
    severity: str
    reason: str
    suggested_direction: str
    confidence: float
    start: int = 0
    end: int = 0

    def __post_init__(self) -> None:
        object.__setattr__(self, "scene_id", _text(self.scene_id, "scene_id"))
        if type(self.paragraph_index) is not int or self.paragraph_index < 0:
            raise ValueError("paragraph_index")
        object.__setattr__(self, "quote", _text(self.quote, "quote"))
        category = str(self.category or "").strip()
        if category not in HUMANFEEL_CATEGORIES:
            raise ValueError("humanfeel_category")
        object.__setattr__(self, "category", category)
        severity = str(self.severity or "medium").strip().lower()
        if severity not in _SEVERITY_RANK:
            raise ValueError("humanfeel_severity")
        object.__setattr__(self, "severity", severity)
        object.__setattr__(self, "reason", _text(self.reason, "reason"))
        object.__setattr__(self, "suggested_direction", _text(self.suggested_direction, "suggested_direction"))
        object.__setattr__(self, "confidence", _bounded(self.confidence, "confidence"))
        if type(self.start) is not int or type(self.end) is not int:
            raise TypeError("quote_offsets")
        if self.start < 0 or self.end < self.start:
            raise ValueError("quote_offsets")

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SceneHumanFeelReview:
    """A bounded, proposal-only review for one chapter."""

    chapter: int
    source_sha256: str
    scores: Mapping[str, float] = field(default_factory=dict)
    issues: tuple[SceneHumanFeelIssue, ...] = ()
    repair_scope: tuple[str, ...] = ()
    confidence: float = 0.0
    source: str = "readermind.humanfeel"

    def __post_init__(self) -> None:
        if type(self.chapter) is not int or self.chapter < 1:
            raise ValueError("humanfeel_chapter")
        digest = _text(self.source_sha256, "source_sha256").lower()
        if len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
            raise ValueError("source_sha256")
        object.__setattr__(self, "source_sha256", digest)
        clean_scores = {str(key): _bounded(value, str(key)) for key, value in dict(self.scores or {}).items()
                        if str(key) in _SCORE_NAMES}
        for name in _SCORE_NAMES:
            clean_scores.setdefault(name, 0.0)
        object.__setattr__(self, "scores", clean_scores)
        rows = tuple(self.issues or ())
        if any(not isinstance(row, SceneHumanFeelIssue) for row in rows):
            raise TypeError("humanfeel_issues")
        if len(rows) > 3:
            raise ValueError("humanfeel_issue_limit")
        object.__setattr__(self, "issues", rows)
        scope: list[str] = []
        for value in self.repair_scope or ():
            value = str(value).strip()
            if value and value not in scope:
                scope.append(value)
        object.__setattr__(self, "repair_scope", tuple(scope))
        object.__setattr__(self, "confidence", _bounded(self.confidence, "confidence"))
        object.__setattr__(self, "source", _text(self.source, "source"))

    @classmethod
    def empty(cls, chapter: int, draft: str, *, source: str = "readermind.humanfeel") -> "SceneHumanFeelReview":
        _text(draft, "draft")
        return cls(chapter=chapter, source_sha256=sha256(draft.encode("utf-8")).hexdigest(), source=source)

    @classmethod
    def from_model_output(
        cls,
        chapter: int,
        draft: str,
        raw: Mapping[str, Any] | None,
        *,
        source: str = "readermind.humanfeel",
        max_issues: int = 3,
    ) -> "SceneHumanFeelReview":
        """Normalize model JSON and discard unverifiable evidence.

        The model may be noisy.  A missing, duplicated, or altered quote is
        rejected locally instead of being guessed or silently rewritten.
        """
        _text(draft, "draft")
        raw = raw if isinstance(raw, Mapping) else {}
        scores_raw = raw.get("scores") if isinstance(raw.get("scores"), Mapping) else {}
        scores = {name: _bounded(scores_raw.get(name, 0.0), name) for name in _SCORE_NAMES}
        accepted: list[SceneHumanFeelIssue] = []
        rows = raw.get("issues", ())
        if isinstance(rows, Mapping) or isinstance(rows, (str, bytes)):
            rows = ()
        for item in rows or ():
            if not isinstance(item, Mapping):
                continue
            quote = item.get("quote")
            if not isinstance(quote, str) or not quote.strip():
                continue
            quote = quote.strip()
            count = draft.count(quote)
            if count != 1:
                continue
            start = draft.find(quote)
            # Derive the location from the verified quote. A model-provided
            # paragraph number is advisory and must not move an evidence span.
            paragraph_index = len([
                part for part in re.split(r"\n\s*\n+", draft[:start])
                if part.strip()
            ])
            category = str(item.get("category", "")).strip()
            severity = str(item.get("severity", "medium")).strip().lower()
            if category not in HUMANFEEL_CATEGORIES or severity not in _SEVERITY_RANK:
                continue
            try:
                issue = SceneHumanFeelIssue(
                    scene_id=str(item.get("scene_id", f"ch{int(chapter):03d}.scene.{len(accepted)+1}")),
                    paragraph_index=paragraph_index,
                    quote=quote,
                    category=category,
                    severity=severity,
                    reason=str(item.get("reason", "")),
                    suggested_direction=str(item.get("suggested_direction", item.get("repair_direction", ""))),
                    confidence=_bounded(item.get("confidence", 0.0), "confidence"),
                    start=start,
                    end=start + len(quote),
                )
            except (TypeError, ValueError):
                continue
            accepted.append(issue)
        accepted.sort(key=lambda row: (-_SEVERITY_RANK[row.severity], -row.confidence, row.start))
        limit = max(0, min(3, int(max_issues)))
        accepted = accepted[:limit]
        scope = raw.get("repair_scope", ())
        if isinstance(scope, str):
            scope = (scope,)
        if not isinstance(scope, (list, tuple, set)):
            scope = ()
        scope = tuple(
            value for value in (str(x).strip() for x in scope)
            if value in HUMANFEEL_CATEGORIES
        )
        if not scope:
            scope = tuple(dict.fromkeys(row.category for row in accepted))
        return cls(
            chapter=int(chapter),
            source_sha256=sha256(draft.encode("utf-8")).hexdigest(),
            scores=scores,
            issues=tuple(accepted),
            repair_scope=tuple(str(x) for x in scope),
            confidence=_bounded(raw.get("confidence", 0.0), "confidence"),
            source=source,
        )

    def to_narrative_feedback(self) -> Any:
        """Convert to the existing V5 feedback vector without adding facts."""
        from .contracts import NarrativeFeedback
        spans = tuple({
            "scene_id": row.scene_id,
            "paragraph_index": row.paragraph_index,
            "quote": row.quote,
            "start": row.start,
            "end": row.end,
            "category": row.category,
            "severity": row.severity,
        } for row in self.issues)
        flags = tuple(f"{row.category}:{row.severity}" for row in self.issues)
        scope = self.repair_scope or tuple(row.category for row in self.issues)
        return NarrativeFeedback(
            chapter=self.chapter,
            source=self.source,
            scores=self.scores,
            evidence_spans=spans,
            risk_flags=flags,
            repair_scope=scope,
            confidence=self.confidence,
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter": self.chapter,
            "source_sha256": self.source_sha256,
            "scores": dict(self.scores),
            "issues": [row.to_dict() for row in self.issues],
            "repair_scope": list(self.repair_scope),
            "confidence": self.confidence,
            "source": self.source,
        }
