"""Atomic persistence for V5 research sidecars.

Sidecars are deliberately separate from the V4 rolling state and KnowledgeBase.
They are useful for ablations and can be discarded without changing a book.
"""
from __future__ import annotations

import json
from pathlib import Path
import re
from typing import Any, Mapping

from .contracts import EventGraph, FabulaEventLedger, NarrativeFeedback
from .humanfeel import SceneHumanFeelReview
SceneRun = Any  # type: ignore


class V5SidecarStore:
    def __init__(self, root: str | Path):
        self.root = Path(root)

    def _write(self, path: Path, payload: Mapping[str, Any]) -> Path:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(dict(payload), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        tmp.replace(path)
        return path

    def save_event_graph(self, graph: EventGraph) -> Path:
        safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", graph.graph_id).strip("._") or "graph"
        path = self._write(self.root / "event_graphs" / f"{safe_id}.json", graph.to_dict())
        return self._write(self.root / "event_graph.json", graph.to_dict())

    def save_fabula_ledger(self, ledger: FabulaEventLedger) -> Path:
        return self._write(self.root / "fabula_event_ledger.json", ledger.to_dict())

    def append_feedback(self, feedback: NarrativeFeedback) -> Path:
        path = self.root / "narrative_feedback.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(feedback.to_dict(), ensure_ascii=False) + "\n")
        return path

    def append_humanfeel_review(self, review: SceneHumanFeelReview, *, include_narrative_feedback: bool = True) -> Path:
        """Persist an advisory scene review outside V4 state.

        The optional NarrativeFeedback projection is still sidecar-only.  It
        never enters the KnowledgeBase or changes the chapter text.
        """
        path = self.root / "humanfeel_reviews.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(review.to_dict(), ensure_ascii=False) + "\n")
        if include_narrative_feedback:
            self.append_feedback(review.to_narrative_feedback())
        return path

    def append_actor_actions(self, chapter: int, advice: Any) -> Path:
        """Record opt-in ActorMind proposals as non-factual experiment data."""
        path = self.root / "actor_actions.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        rows = []
        for item in advice or ():
            if hasattr(item, "to_dict"):
                item = item.to_dict()
            if isinstance(item, Mapping):
                rows.append(dict(item))
        with path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps({"chapter": int(chapter), "advice": rows},
                                    ensure_ascii=False) + "\n")
        return path

    def save_scene_run(self, run: SceneRun) -> Path:
        """Persist a disposable SceneConductor trace beside V4 state."""
        safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", run.scene_id).strip("._") or "scene"
        payload = run.to_dict()
        return self._write(self.root / "scene_runs" / f"{safe_id}.json", payload)

    def save_scene_result(self, packet: Mapping[str, Any], *, scene_id: str = "scene") -> Path:
        """Persist a detached SceneConductor packet beside other V5 artifacts."""
        safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(scene_id)).strip("._") or "scene"
        return self._write(self.root / "scene_results" / f"{safe_id}.json", dict(packet))

    def save_scene_brief(self, packet: Mapping[str, Any], *, scene_id: str = "scene") -> Path:
        """Persist the writer-only SceneBrief outside V4 state."""
        safe_id = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(scene_id)).strip("._") or "scene"
        return self._write(self.root / "scene_briefs" / f"{safe_id}.json", dict(packet))

    def save_dramatic_plan(self, plan: Any) -> Path:
        """Persist a V5 DramaticChapterPlan atomically beside EventGraph."""
        payload = plan.to_dict() if hasattr(plan, "to_dict") else dict(plan)
        ch = int(payload.get("chapter", 0) or 0)
        self._write(self.root / "dramatic_plans" / f"chapter-{ch:04d}.json", payload)
        return self._write(self.root / "dramatic_plan.json", payload)

    def save_payoff_ledger(self, ledger: Any) -> Path:
        """Persist the cross-chapter V5 ReaderPayoffLedger."""
        payload = ledger.to_dict() if hasattr(ledger, "to_dict") else dict(ledger)
        return self._write(self.root / "reader_payoff_ledger.json", payload)

    def load_payoff_ledger(self) -> Any:
        from .dramatic_plan import ReaderPayoffLedger
        path = self.root / "reader_payoff_ledger.json"
        if not path.is_file():
            return ReaderPayoffLedger()
        return ReaderPayoffLedger.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def save_book_roadmap(self, roadmap: Any) -> Path:
        """Persist the V5 ElasticBookRoadmap atomically."""
        payload = roadmap.to_dict() if hasattr(roadmap, "to_dict") else dict(roadmap)
        return self._write(self.root / "book_roadmap.json", payload)

    def load_book_roadmap(self) -> Any | None:
        from .macro_pacing import ElasticBookRoadmap
        path = self.root / "book_roadmap.json"
        if not path.is_file():
            return None
        return ElasticBookRoadmap.from_mapping(json.loads(path.read_text(encoding="utf-8")))

    def save_volume_beat_sheet(self, sheet: Any) -> Path:
        """Persist a V5 Breakout Genesis Council VolumeBeatSheet atomically."""
        payload = sheet.to_dict() if hasattr(sheet, "to_dict") else dict(sheet)
        vid = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(payload.get("volume_id") or "vol_01")).strip("._") or "vol_01"
        self._write(self.root / "volume_beat_sheets" / f"{vid}.json", payload)
        return self._write(self.root / "latest_volume_beat_sheet.json", payload)

    def load_volume_beat_sheet(self, volume_id: str) -> Any | None:
        from .genesis_council import VolumeBeatSheet
        vid = re.sub(r"[^A-Za-z0-9_.-]+", "_", str(volume_id or "")).strip("._")
        path = self.root / "volume_beat_sheets" / f"{vid}.json"
        if not path.is_file():
            return None
        return VolumeBeatSheet.from_mapping(json.loads(path.read_text(encoding="utf-8")))

    def list_volume_beat_sheets(self) -> list[Any]:
        from .genesis_council import VolumeBeatSheet
        d = self.root / "volume_beat_sheets"
        if not d.is_dir():
            return []
        out: list[Any] = []
        for p in sorted(d.glob("*.json")):
            try:
                out.append(VolumeBeatSheet.from_mapping(json.loads(p.read_text(encoding="utf-8"))))
            except Exception:
                continue
        out.sort(key=lambda s: s.volume_index)
        return out

    def find_beat_sheet_for_chapter(self, chapter: int) -> Any | None:
        ch = int(chapter)
        for sheet in self.list_volume_beat_sheets():
            if sheet.start_chapter <= ch <= sheet.end_chapter:
                return sheet
        return None

    def save_concept_glossary(self, glossary: Any) -> Path:
        """Persist the V5.2 reader-comprehension ConceptGlossary atomically."""
        payload = glossary.to_dict() if hasattr(glossary, "to_dict") else dict(glossary)
        return self._write(self.root / "concept_glossary.json", payload)

    def load_concept_glossary(self) -> Any:
        from .concept_glossary import ConceptGlossary
        path = self.root / "concept_glossary.json"
        if not path.is_file():
            return ConceptGlossary()
        return ConceptGlossary.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def save_lorebook(self, lorebook: Any) -> Path:
        """Persist the V5.6 DynamicLorebook atomically."""
        payload = lorebook.to_dict() if hasattr(lorebook, "to_dict") else dict(lorebook)
        return self._write(self.root / "lorebook.json", payload)

    def load_lorebook(self) -> Any:
        from .lorebook_rehearsal import DynamicLorebook
        path = self.root / "lorebook.json"
        if not path.is_file():
            return DynamicLorebook()
        return DynamicLorebook.from_dict(json.loads(path.read_text(encoding="utf-8")))

    def save_rehearsal(self, chapter: int, block_id: str, transcript: Any) -> Path:
        """Persist a V5.6 AsymmetricActorRehearsal transcript for Studio inspection."""
        payload = transcript.to_dict() if hasattr(transcript, "to_dict") else dict(transcript)
        safe_blk = re.sub(r"[^A-Za-z0-9_-]", "_", str(block_id or "blk"))
        return self._write(self.root / "rehearsals" / f"ch{int(chapter):03d}_{safe_blk}.json", payload)

    def list_rehearsals(self, limit: int = 20) -> list[dict[str, Any]]:
        d = self.root / "rehearsals"
        if not d.is_dir():
            return []
        rows: list[dict[str, Any]] = []
        for p in sorted(d.glob("*.json"), reverse=True)[:limit]:
            try:
                rows.append(json.loads(p.read_text(encoding="utf-8")))
            except Exception:
                continue
        return rows

    def snapshot(self) -> dict[str, Any]:
        out: dict[str, Any] = {}
        graph = self.root / "event_graph.json"
        graphs = self.root / "event_graphs"
        ledger = self.root / "fabula_event_ledger.json"
        feedback = self.root / "narrative_feedback.jsonl"
        humanfeel = self.root / "humanfeel_reviews.jsonl"
        actor_actions = self.root / "actor_actions.jsonl"
        scenes = self.root / "scene_results"
        briefs = self.root / "scene_briefs"
        dplans = self.root / "dramatic_plans"
        payoff = self.root / "reader_payoff_ledger.json"
        roadmap = self.root / "book_roadmap.json"
        beat_sheets = self.root / "volume_beat_sheets"
        if graph.is_file():
            out["event_graph"] = json.loads(graph.read_text(encoding="utf-8"))
        if graphs.is_dir():
            out["event_graphs"] = {
                item.stem: json.loads(item.read_text(encoding="utf-8"))
                for item in sorted(graphs.glob("*.json"))
            }
        if ledger.is_file():
            out["fabula_event_ledger"] = json.loads(ledger.read_text(encoding="utf-8"))
        if feedback.is_file():
            out["narrative_feedback"] = [
                json.loads(line) for line in feedback.read_text(encoding="utf-8").splitlines() if line.strip()
            ]
        if humanfeel.is_file():
            out["humanfeel_reviews"] = [
                json.loads(line) for line in humanfeel.read_text(encoding="utf-8").splitlines() if line.strip()
            ]
        if actor_actions.is_file():
            out["actor_actions"] = [
                json.loads(line) for line in actor_actions.read_text(encoding="utf-8").splitlines()
                if line.strip()
            ]
        if scenes.is_dir():
            out["scene_results"] = {
                item.stem: json.loads(item.read_text(encoding="utf-8"))
                for item in sorted(scenes.glob("*.json"))
            }
        if briefs.is_dir():
            out["scene_briefs"] = {
                item.stem: json.loads(item.read_text(encoding="utf-8"))
                for item in sorted(briefs.glob("*.json"))
            }
        if dplans.is_dir():
            out["dramatic_plans"] = {
                item.stem: json.loads(item.read_text(encoding="utf-8"))
                for item in sorted(dplans.glob("*.json"))
            }
        if payoff.is_file():
            out["reader_payoff_ledger"] = json.loads(payoff.read_text(encoding="utf-8"))
        if roadmap.is_file():
            out["book_roadmap"] = json.loads(roadmap.read_text(encoding="utf-8"))
        if beat_sheets.is_dir():
            out["volume_beat_sheets"] = {
                item.stem: json.loads(item.read_text(encoding="utf-8"))
                for item in sorted(beat_sheets.glob("*.json"))
            }
        lore = self.root / "lorebook.json"
        if lore.is_file():
            out["lorebook"] = json.loads(lore.read_text(encoding="utf-8"))
        reh_dir = self.root / "rehearsals"
        if reh_dir.is_dir():
            out["rehearsals"] = {
                item.stem: json.loads(item.read_text(encoding="utf-8"))
                for item in sorted(reh_dir.glob("*.json"))
            }
        return out
