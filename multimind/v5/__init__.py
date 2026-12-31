"""COUNTER-ERA (V5.7) Cognitive Long-Form Fiction Engine (Standalone Open-Source Release)."""
from .contracts import (
    EventGraph,
    EventNode,
    FabulaEvent,
    FabulaEventLedger,
    NarrativeFeedback,
    SceneHandoff,
    WorldCommitReceipt,
)
from .sidecar import V5SidecarStore
from .humanfeel import SceneHumanFeelIssue, SceneHumanFeelReview
from .scene_brief import SceneBrief, build_scene_brief
from .dramatic_plan import (
    POV_MODES,
    ChapterHook,
    DramaticAuthorMind,
    DramaticChapterPlan,
    DramaticSceneBlock,
    PayoffLedgerEntry,
    ReaderPayoffLedger,
    build_dramatic_author_prompt,
    infer_protagonist_name,
    strip_echoed_opening_seed,
)
from .cot_writer import (
    CONTAMINANT_SHIELD_TERMS,
    HUMAN_CADENCE_BY_REGISTER,
    HUMAN_CADENCE_FIRST_PERSON,
    ORNATE_NOIR_SOFT_BANS,
    PROMPT_META_LEAK_TERMS,
    V5_WRITER_PROFILES,
    CoTRelayWriter,
    RelayBlockArtifact,
    RelayDraftResult,
    build_pink_elephant_logit_bias,
    build_relay_block_prompt,
)
from .humanfeel_patch import (
    PatchDecision,
    SurgicalPatchReport,
    fix_deterministic_micro_glitches,
    review_and_patch_chapter,
    scan_deterministic_glitches,
)
from .macro_pacing import (
    CHANNEL_LENGTH_PROFILES,
    COLD_OPEN_MODES,
    VOLUME_KINDS,
    VOLUME_PHASES,
    CrossVolumeForeshadow,
    ElasticBookRoadmap,
    ElasticVolumeSpec,
    MacroBookArchitect,
    MacroPacingController,
    VolumePhaseDirective,
    build_elastic_roadmap_prompt,
    validate_elastic_roadmap,
)
from .genesis_council import (
    MOOD_TAGS,
    ChapterBeatSeed,
    CouncilTurn,
    DeadlockBrief,
    MiniArcSpec,
    V5BreakoutCouncil,
    VolumeBeatSheet,
    audit_volume_beat_sheet,
    build_deadlock_brief,
)
from .concept_glossary import (
    DESIGN_DOC_JARGON_TERMS,
    ConceptEntry,
    ConceptGlossary,
    scan_design_doc_jargon,
    seed_concepts_from_book_config,
)
from .catalyst_engine import (
    CATALYST_STRENGTHS,
    LOCAL_CATALYST_BANK,
    UNIVERSAL_CLICHE_GUILLOTINE,
    CatalystCard,
    CatalystEngine,
    fetch_live_web_catalyst,
)
from .lorebook_rehearsal import (
    LORE_CATEGORIES,
    LORE_STATUSES,
    ActorMindCard,
    AsymmetricActorRehearsal,
    DynamicLorebook,
    LoreEntry,
    LoreSelection,
    RehearsalTranscript,
    RehearsalTurn,
    build_actor_mind_cards,
    should_rehearse_block,
)
from .pipeline import LocalLlamaClient, TrueV5ChapterRun, TrueV5Pipeline, launch_local_llama

__all__ = [
    "EventGraph", "EventNode", "FabulaEvent", "FabulaEventLedger", "NarrativeFeedback",
    "SceneHandoff", "WorldCommitReceipt", "V5SidecarStore", "SceneHumanFeelIssue",
    "SceneHumanFeelReview", "SceneBrief", "build_scene_brief", "POV_MODES", "ChapterHook",
    "DramaticAuthorMind", "DramaticChapterPlan", "DramaticSceneBlock", "PayoffLedgerEntry",
    "ReaderPayoffLedger", "build_dramatic_author_prompt", "infer_protagonist_name",
    "strip_echoed_opening_seed", "CONTAMINANT_SHIELD_TERMS", "HUMAN_CADENCE_BY_REGISTER",
    "HUMAN_CADENCE_FIRST_PERSON", "ORNATE_NOIR_SOFT_BANS", "PROMPT_META_LEAK_TERMS",
    "V5_WRITER_PROFILES", "CoTRelayWriter", "RelayBlockArtifact", "RelayDraftResult",
    "build_pink_elephant_logit_bias", "build_relay_block_prompt", "PatchDecision",
    "SurgicalPatchReport", "fix_deterministic_micro_glitches", "review_and_patch_chapter",
    "scan_deterministic_glitches", "CHANNEL_LENGTH_PROFILES", "COLD_OPEN_MODES",
    "VOLUME_KINDS", "VOLUME_PHASES", "CrossVolumeForeshadow", "ElasticBookRoadmap",
    "ElasticVolumeSpec", "MacroBookArchitect", "MacroPacingController", "VolumePhaseDirective",
    "build_elastic_roadmap_prompt", "validate_elastic_roadmap", "MOOD_TAGS", "ChapterBeatSeed",
    "CouncilTurn", "DeadlockBrief", "MiniArcSpec", "V5BreakoutCouncil", "VolumeBeatSheet",
    "audit_volume_beat_sheet", "build_deadlock_brief", "DESIGN_DOC_JARGON_TERMS",
    "ConceptEntry", "ConceptGlossary", "scan_design_doc_jargon", "seed_concepts_from_book_config",
    "CATALYST_STRENGTHS", "LOCAL_CATALYST_BANK", "UNIVERSAL_CLICHE_GUILLOTINE",
    "CatalystCard", "CatalystEngine", "fetch_live_web_catalyst", "LORE_CATEGORIES",
    "LORE_STATUSES", "ActorMindCard", "AsymmetricActorRehearsal", "DynamicLorebook",
    "LoreEntry", "LoreSelection", "RehearsalTranscript", "RehearsalTurn",
    "build_actor_mind_cards", "should_rehearse_block", "LocalLlamaClient",
    "TrueV5ChapterRun", "TrueV5Pipeline", "launch_local_llama",
]
