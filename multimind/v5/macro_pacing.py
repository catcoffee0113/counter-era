"""V5 Macro Book-Level Pacing Engine (inspired by 《恐吓小说网》 8-volume cadence
+ 《双层悬疑模拟器》 lived-in texture + Fanqie serialization completion-rate rules).

Solves long-form AI fatigue & flat "new map, same loop" sprawl by enforcing:
1. Elastic volume lengths (fast Vol 1 & Vol 2 <= 30 chs, 36-58 ch standard arcs,
   and 10-16 ch high-intensity ``sprint_short`` fatigue-breaker volumes).
2. Paradigm Shift Guard: every volume must declare a distinct ``subgenre_gameplay``,
   ``ceiling_reveal``, and ``mechanism_upgrade`` (blocking consecutive loop clones).
3. Four-phase intra-volume breathing rhythm (Phase A cold-open / decompression ->
   Phase B rule trigger -> Phase C escalation & reversals -> Phase D climax +
   short ``VolumeEpilogue`` bombshell hook).
4. Dynamic block-driven chapter sizing (``ChannelLengthProfile``): WriterMind
   never pads to a fixed word KPI; chapter length scales naturally via relay block
   count (2-4 blocks x 720-950 pure chars each, plus 1-block 450-800 char epilogues).
5. Cross-volume foreshadowing queue ("远雷近爆"): casually planted in Phase A
   daily banter, detonated 1-2 volumes later in Phase D or Volume Epilogue.

Sidecar / proposal-only: never mutates WorldEngine or KnowledgeBase directly.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import re
from typing import Any, Callable, Mapping, Sequence


VOLUME_KINDS = frozenset({"fast_intro", "standard_arc", "sprint_short", "finale_arc"})
COLD_OPEN_MODES = frozenset({
    "in_media_res_friction",
    "stranger_pov_cold_open",
    "post_victory_comedy_decompression",
})
VOLUME_PHASES = frozenset({
    "phase_a_cold_open",
    "phase_b_trigger",
    "phase_c_escalation",
    "phase_d_climax",
})

CHANNEL_LENGTH_PROFILES: dict[str, dict[str, tuple[int, int]]] = {
    # Each entry: (recommended_block_count, target_pure_words_per_block)
    # Fanqie sweet spot: 2,150-2,650 pure chars (~2,500-3,050 w/ punct) daily;
    # 3,200-3,600 pure chars on volume climaxes so climaxes are never truncated.
    "fanqie_serial": {
        "golden_opening": (3, 780),       # ~2,340 pure chars
        "phase_a_cold_open": (3, 780),    # ~2,340 pure chars
        "phase_b_trigger": (3, 820),      # ~2,460 pure chars
        "phase_c_escalation": (3, 860),   # ~2,580 pure chars
        "phase_d_climax": (4, 850),       # ~3,400 pure chars
        "sprint_short": (3, 840),         # ~2,520 pure chars
        "volume_epilogue": (1, 600),      # ~450-800 pure chars
    },
    # Paid subscription / SF / Ciweimao immersive pace (matching 《恐吓》 late vols & 《脑叶》 ~3.3k pure)
    "subscription_immersive": {
        "golden_opening": (3, 900),       # ~2,700 pure chars
        "phase_a_cold_open": (3, 940),    # ~2,820 pure chars
        "phase_b_trigger": (4, 820),      # ~3,280 pure chars
        "phase_c_escalation": (4, 850),   # ~3,400 pure chars
        "phase_d_climax": (4, 960),       # ~3,840 pure chars
        "sprint_short": (3, 950),         # ~2,850 pure chars
        "volume_epilogue": (1, 650),      # ~500-850 pure chars
    },
    # Unconstrained 《双层悬疑模拟器》 free-breathing pace (3,400-4,600 pure chars; zero Tomato word-count cramming!)
    "unconstrained_dual_layer": {
        "golden_opening": (4, 920),       # ~3,680 pure chars (ground-zero solo orientation -> 1st encounter -> rule demo -> reversal)
        "phase_a_cold_open": (4, 900),    # ~3,600 pure chars
        "phase_b_trigger": (4, 950),      # ~3,800 pure chars
        "phase_c_escalation": (4, 980),   # ~3,920 pure chars
        "phase_d_climax": (5, 920),       # ~4,600 pure chars
        "sprint_short": (4, 920),         # ~3,680 pure chars
        "volume_epilogue": (1, 800),      # ~800 pure chars
    },
}


def _req(value: Any, name: str) -> str:
    if not isinstance(value, str):
        raise TypeError(name)
    s = value.strip()
    if not s:
        raise ValueError(f"{name}_required")
    return s


def _cjk_tokens(text: str) -> set[str]:
    cleaned = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]+", "", str(text or ""))
    if len(cleaned) < 2:
        return {cleaned} if cleaned else set()
    return {cleaned[i : i + 2] for i in range(len(cleaned) - 1)}


@dataclass(frozen=True)
class ElasticVolumeSpec:
    """One volume arc with explicit gameplay shift, ceiling reveal, and epilogue hook."""

    volume_index: int
    volume_id: str
    title: str
    volume_kind: str
    start_chapter: int
    end_chapter: int
    subgenre_gameplay: str
    ceiling_reveal: str
    mechanism_upgrade: str
    cold_open_mode: str = "in_media_res_friction"
    epilogue_hook_intent: str = ""
    core_conflict: str = ""

    def __post_init__(self) -> None:
        if type(self.volume_index) is not int or self.volume_index < 1:
            raise ValueError("volume_index_required")
        object.__setattr__(self, "volume_id", _req(self.volume_id, "volume_id"))
        clean_title = re.sub(r"^第[一二三四五六七八九十百0-9]+[章节回卷][：:\s·\-]*", "", _req(self.title, "title")).strip()
        object.__setattr__(self, "title", clean_title or _req(self.title, "title"))
        kind = str(self.volume_kind or "standard_arc").strip()
        if kind not in VOLUME_KINDS:
            raise ValueError(f"unsupported_volume_kind:{kind}")
        object.__setattr__(self, "volume_kind", kind)
        if type(self.start_chapter) is not int or type(self.end_chapter) is not int:
            raise TypeError("volume_chapter_bounds_must_be_int")
        if self.start_chapter < 1 or self.end_chapter < self.start_chapter:
            raise ValueError("invalid_volume_chapter_range")
        length = self.chapter_count
        if kind == "fast_intro" and not (12 <= length <= 30):
            raise ValueError(f"fast_intro_length_must_be_12_to_30:got_{length}")
        if kind == "sprint_short" and not (8 <= length <= 18):
            raise ValueError(f"sprint_short_length_must_be_8_to_18:got_{length}")
        if kind in ("standard_arc", "finale_arc") and not (25 <= length <= 65):
            raise ValueError(f"{kind}_length_must_be_25_to_65:got_{length}")
        object.__setattr__(self, "subgenre_gameplay", _req(self.subgenre_gameplay, "subgenre_gameplay"))
        object.__setattr__(self, "ceiling_reveal", _req(self.ceiling_reveal, "ceiling_reveal"))
        object.__setattr__(self, "mechanism_upgrade", _req(self.mechanism_upgrade, "mechanism_upgrade"))
        cold = str(self.cold_open_mode or "in_media_res_friction").strip()
        if cold not in COLD_OPEN_MODES:
            cold = "in_media_res_friction"
        object.__setattr__(self, "cold_open_mode", cold)
        object.__setattr__(self, "epilogue_hook_intent", str(self.epilogue_hook_intent or "").strip())
        object.__setattr__(self, "core_conflict", str(self.core_conflict or "").strip())

    @property
    def chapter_count(self) -> int:
        return self.end_chapter - self.start_chapter + 1

    def contains_chapter(self, chapter: int) -> bool:
        return self.start_chapter <= int(chapter) <= self.end_chapter

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any], *, index: int = 1) -> "ElasticVolumeSpec":
        if not isinstance(raw, Mapping):
            raise TypeError("volume_spec_mapping_required")
        v_idx = int(raw.get("volume_index") or index)
        return cls(
            volume_index=v_idx,
            volume_id=str(raw.get("volume_id") or f"vol_{v_idx:02d}"),
            title=str(raw.get("title") or ""),
            volume_kind=str(raw.get("volume_kind") or ("fast_intro" if v_idx <= 2 else "standard_arc")),
            start_chapter=int(raw["start_chapter"]),
            end_chapter=int(raw["end_chapter"]),
            subgenre_gameplay=str(raw.get("subgenre_gameplay") or ""),
            ceiling_reveal=str(raw.get("ceiling_reveal") or ""),
            mechanism_upgrade=str(raw.get("mechanism_upgrade") or ""),
            cold_open_mode=str(raw.get("cold_open_mode") or "in_media_res_friction"),
            epilogue_hook_intent=str(raw.get("epilogue_hook_intent") or ""),
            core_conflict=str(raw.get("core_conflict") or ""),
        )


@dataclass(frozen=True)
class CrossVolumeForeshadow:
    """Distant plot mine planted casually in Phase A and detonated 1-2 volumes later."""

    clue_id: str
    plant_volume: int
    target_payoff_volume: int
    clue_text: str
    payoff_window: str = "epilogue"  # "phase_d" | "epilogue" | "any"
    planted_chapter: int | None = None
    paid_off_chapter: int | None = None
    status: str = "planned"  # "planned" | "planted" | "paid_off"

    def __post_init__(self) -> None:
        object.__setattr__(self, "clue_id", _req(self.clue_id, "clue_id"))
        object.__setattr__(self, "clue_text", _req(self.clue_text, "clue_text"))
        if self.plant_volume < 1 or self.target_payoff_volume < self.plant_volume:
            raise ValueError("invalid_foreshadow_volume_window")
        pw = str(self.payoff_window or "epilogue").strip()
        if pw not in {"phase_d", "epilogue", "any"}:
            pw = "epilogue"
        object.__setattr__(self, "payoff_window", pw)
        st = str(self.status or "planned").strip()
        if st not in {"planned", "planted", "paid_off"}:
            st = "planned"
        object.__setattr__(self, "status", st)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "CrossVolumeForeshadow":
        return cls(
            clue_id=str(raw.get("clue_id") or raw.get("id") or ""),
            plant_volume=int(raw.get("plant_volume", 1)),
            target_payoff_volume=int(raw.get("target_payoff_volume", 2)),
            clue_text=str(raw.get("clue_text") or raw.get("clue") or ""),
            payoff_window=str(raw.get("payoff_window") or "epilogue"),
            planted_chapter=int(raw["planted_chapter"]) if raw.get("planted_chapter") is not None else None,
            paid_off_chapter=int(raw["paid_off_chapter"]) if raw.get("paid_off_chapter") is not None else None,
            status=str(raw.get("status") or "planned"),
        )


def validate_elastic_roadmap(volumes: Sequence[ElasticVolumeSpec]) -> list[str]:
    """Return a list of structural violations; empty list means valid elastic pacing."""
    errors: list[str] = []
    if not volumes:
        return ["empty_volume_roadmap"]
    ordered = sorted(volumes, key=lambda v: v.volume_index)
    expected_start = 1
    for i, vol in enumerate(ordered):
        if vol.start_chapter != expected_start:
            errors.append(f"{vol.volume_id}:expected_start_{expected_start}_got_{vol.start_chapter}")
        expected_start = vol.end_chapter + 1
        if vol.volume_index <= 2 and vol.chapter_count > 30:
            errors.append(f"{vol.volume_id}:early_volume_too_long({vol.chapter_count}>30)")
        if i > 0:
            prev = ordered[i - 1]
            # Paradigm Shift Guard: reject consecutive identical gameplay loops
            t_prev = _cjk_tokens(prev.subgenre_gameplay)
            t_cur = _cjk_tokens(vol.subgenre_gameplay)
            if t_prev and t_cur:
                overlap = len(t_prev & t_cur) / max(min(len(t_prev), len(t_cur)), 1)
                if overlap >= 0.70:
                    errors.append(
                        f"{vol.volume_id}:gameplay_loop_clone_of_{prev.volume_id}(overlap={overlap:.2f})"
                    )
    return errors


@dataclass(frozen=True)
class ElasticBookRoadmap:
    """Multi-volume elastic book pacing blueprint persisted in V5 sidecar."""

    book_title: str
    channel_profile: str
    volumes: tuple[ElasticVolumeSpec, ...]
    foreshadows: tuple[CrossVolumeForeshadow, ...] = ()
    target_total_words: int = 0
    source: str = "v5.macro_pacing"

    def __post_init__(self) -> None:
        object.__setattr__(self, "book_title", _req(self.book_title, "book_title"))
        cp = str(self.channel_profile or "fanqie_serial").strip()
        if cp not in CHANNEL_LENGTH_PROFILES:
            raise ValueError(f"unsupported_channel_length_profile:{cp}")
        object.__setattr__(self, "channel_profile", cp)
        vols = tuple(sorted(self.volumes or (), key=lambda v: v.volume_index))
        errs = validate_elastic_roadmap(vols)
        if errs:
            raise ValueError("invalid_elastic_roadmap:" + ";".join(errs))
        object.__setattr__(self, "volumes", vols)
        object.__setattr__(self, "foreshadows", tuple(self.foreshadows or ()))
        object.__setattr__(self, "target_total_words", max(0, int(self.target_total_words or 0)))

    @property
    def total_chapters(self) -> int:
        return self.volumes[-1].end_chapter if self.volumes else 0

    @property
    def estimated_total_chars(self) -> int:
        """Estimate total published characters (incl. ~15% punctuation) across planned volumes."""
        tbl = CHANNEL_LENGTH_PROFILES[self.channel_profile]
        total_pure = 0
        for v in self.volumes:
            n = v.chapter_count
            if v.volume_kind == "sprint_short":
                b, w = tbl["sprint_short"]
                total_pure += n * b * w
            else:
                # 25% A, 20% B, 40% C, 15% D + 1 epilogue
                n_a = int(round(n * 0.25))
                n_b = int(round(n * 0.20))
                n_d = max(1, int(round(n * 0.15)))
                n_c = max(0, n - n_a - n_b - n_d)
                total_pure += (
                    n_a * tbl["phase_a_cold_open"][0] * tbl["phase_a_cold_open"][1]
                    + n_b * tbl["phase_b_trigger"][0] * tbl["phase_b_trigger"][1]
                    + n_c * tbl["phase_c_escalation"][0] * tbl["phase_c_escalation"][1]
                    + n_d * tbl["phase_d_climax"][0] * tbl["phase_d_climax"][1]
                    + tbl["volume_epilogue"][0] * tbl["volume_epilogue"][1]
                )
        return int(round(total_pure * 1.15))

    def volume_for_chapter(self, chapter: int) -> ElasticVolumeSpec:
        ch = int(chapter)
        for v in self.volumes:
            if v.contains_chapter(ch):
                return v
        return self.volumes[-1]

    def to_dict(self) -> dict[str, Any]:
        return {
            "book_title": self.book_title,
            "channel_profile": self.channel_profile,
            "target_total_words": self.target_total_words,
            "total_chapters": self.total_chapters,
            "estimated_total_chars": self.estimated_total_chars,
            "volumes": [v.to_dict() for v in self.volumes],
            "foreshadows": [f.to_dict() for f in self.foreshadows],
            "source": self.source,
        }

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "ElasticBookRoadmap":
        vols = tuple(
            ElasticVolumeSpec.from_mapping(v, index=i)
            for i, v in enumerate(raw.get("volumes") or (), 1)
            if isinstance(v, Mapping)
        )
        clues = tuple(
            CrossVolumeForeshadow.from_mapping(c)
            for c in (raw.get("foreshadows") or ())
            if isinstance(c, Mapping)
        )
        return cls(
            book_title=str(raw.get("book_title") or ""),
            channel_profile=str(raw.get("channel_profile") or "fanqie_serial"),
            volumes=vols,
            foreshadows=clues,
            target_total_words=int(raw.get("target_total_words") or 0),
            source=str(raw.get("source") or "v5.macro_pacing"),
        )


@dataclass(frozen=True)
class VolumePhaseDirective:
    """Computed macro pacing instruction for one specific chapter."""

    chapter: int
    volume_id: str
    volume_title: str
    volume_kind: str
    phase_code: str
    progress_ratio: float
    channel_profile: str
    recommended_blocks: int
    recommended_block_words: int
    target_pure_range: tuple[int, int]
    is_volume_open: bool
    is_volume_finale: bool
    prompt_directives: tuple[str, ...] = ()
    foreshadows_to_plant: tuple[str, ...] = ()
    foreshadows_to_payoff: tuple[str, ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class MacroPacingController:
    """Computes chapter-level macro phase, dynamic block count, and foreshadow cues."""

    def __init__(self, roadmap: ElasticBookRoadmap) -> None:
        self.roadmap = roadmap
        self.sizing_table = CHANNEL_LENGTH_PROFILES[roadmap.channel_profile]

    def directive_for_chapter(self, chapter: int) -> VolumePhaseDirective:
        ch = int(chapter)
        vol = self.roadmap.volume_for_chapter(ch)
        span = max(vol.chapter_count - 1, 1)
        ratio = max(0.0, min(1.0, (ch - vol.start_chapter) / span))
        is_open = ch == vol.start_chapter
        is_finale = ch == vol.end_chapter

        if vol.volume_kind == "sprint_short":
            phase = "phase_d_climax" if ratio >= 0.78 else ("phase_a_cold_open" if is_open else "phase_c_escalation")
            sizing_key = "phase_d_climax" if is_finale else "sprint_short"
        else:
            if ratio < 0.25:
                phase = "phase_a_cold_open"
            elif ratio < 0.45:
                phase = "phase_b_trigger"
            elif ratio < 0.85:
                phase = "phase_c_escalation"
            else:
                phase = "phase_d_climax"
            sizing_key = "golden_opening" if ch <= 3 else phase

        rec_blocks, rec_words = self.sizing_table[sizing_key]
        center = rec_blocks * rec_words
        target_range = (int(center * 0.88), int(center * 1.12))

        directives: list[str] = [
            f"【全书宏观位置】第 {vol.volume_index} 卷《{vol.title}》（{vol.volume_kind}，第 {vol.start_chapter}–{vol.end_chapter} 章，当前进度 {int(ratio * 100)}%）。",
            f"【本卷玩法与升维目标】玩法：{vol.subgenre_gameplay}｜认知天花板：{vol.ceiling_reveal}｜机制升级：{vol.mechanism_upgrade}。",
            f"【动态篇幅配置（{self.roadmap.channel_profile}）】本章规划正好 {rec_blocks} 个戏剧场景块，每块约 {rec_words} 纯汉字（整章自然落在 {target_range[0]}–{target_range[1]} 纯字，演完即停，绝不注水凑字）。",
        ]
        if phase == "phase_a_cold_open":
            cold_hint = {
                "stranger_pov_cold_open": "本卷开篇优先用陌生配角/边缘人物视角冷切入，迅速拉满新鲜感与违和感。",
                "post_victory_comedy_decompression": "本卷开篇先彻底降压搞笑，用《脑叶》式松弛日常反衬悄然滋生的违和感。",
                "in_media_res_friction": "本卷开篇直接抛进活人摩擦与切身麻烦，前 300 字见奇观与人设反差。",
            }[vol.cold_open_mode]
            directives.append(f"【卷内 Phase A·冷开场蓄势】{cold_hint}")
        elif phase == "phase_b_trigger":
            directives.append("【卷内 Phase B·规则触发与入局】把本卷核心机制升级与可量化胜负/代价规则正式摆上台面，拉紧局势。")
        elif phase == "phase_c_escalation":
            directives.append("【卷内 Phase C·连环智斗与反转】多方试探、代价真实落地、小爽点与小挫折交替，禁止连续两章原地打转。")
        else:
            directives.append("【卷内 Phase D·卷末大爆破】集中兑现本卷所有暗线与高潮冲突，允许放量到 4 拍一气打透，绝不腰斩高潮。")
            if is_finale and vol.epilogue_hook_intent:
                directives.append(
                    f"【卷末收官提示】本章之后将紧接 1 篇 450–800 字独立卷末后记（{vol.epilogue_hook_intent}），本章请把主战线爽点彻底打完。"
                )

        to_plant: list[str] = []
        to_payoff: list[str] = []
        for clue in self.roadmap.foreshadows:
            if clue.status == "planned" and clue.plant_volume == vol.volume_index and phase == "phase_a_cold_open":
                to_plant.append(clue.clue_text)
            if clue.status != "paid_off" and clue.target_payoff_volume == vol.volume_index:
                if clue.payoff_window == "any" or (clue.payoff_window == "phase_d" and phase == "phase_d_climax"):
                    to_payoff.append(clue.clue_text)
        if to_plant:
            directives.append("【跨卷远雷埋设（日常闲笔顺嘴一提即可，绝不展开解释）】" + "；".join(to_plant[:2]))
        if to_payoff:
            directives.append("【跨卷远雷回收引爆】" + "；".join(to_payoff[:2]))

        return VolumePhaseDirective(
            chapter=ch,
            volume_id=vol.volume_id,
            volume_title=vol.title,
            volume_kind=vol.volume_kind,
            phase_code=phase,
            progress_ratio=round(ratio, 3),
            channel_profile=self.roadmap.channel_profile,
            recommended_blocks=rec_blocks,
            recommended_block_words=rec_words,
            target_pure_range=target_range,
            is_volume_open=is_open,
            is_volume_finale=is_finale,
            prompt_directives=tuple(directives),
            foreshadows_to_plant=tuple(to_plant),
            foreshadows_to_payoff=tuple(to_payoff),
        )

    def epilogue_sizing(self) -> tuple[int, int]:
        return self.sizing_table["volume_epilogue"]


def build_elastic_roadmap_prompt(
    *,
    book_title: str,
    premise: str,
    world_axioms: Sequence[str],
    main_cast: Sequence[str],
    channel_profile: str = "fanqie_serial",
    volume_count: int = 5,
    target_total_words: int = 0,
) -> tuple[str, str]:
    """Prompt for generating a 《恐吓小说网》-style elastic multi-volume roadmap (supports 3-12 volumes / 1M+ words)."""
    vc = max(3, min(12, int(volume_count)))
    million_plus = vc >= 8 or int(target_total_words or 0) >= 1_000_000
    if million_plus:
        wave_spec = (
            "1. 这是【百万字以上（110 万至 140 万字、约 370–440 章）超长篇连载】，严禁在前 5–7 卷提前把终极大结局写完！采用《恐吓小说网》式 10 卷四幕弹性波形：\n"
            "   - 第 1 卷 `fast_intro`（20–26 章）：核心危机/清算开局 + 人物锋芒立柱与首次反杀破局；\n"
            "   - 第 2 卷 `fast_intro`（22–28 章）：降压反转 + 规则升级 v1.1 + 封闭异常沙盒/试炼场副本；\n"
            "   - 第 3 卷 `standard_arc`（42–52 章）：走出初始格局，遇上更多异界/外层势力与旧账债主，初探更大世界版图；\n"
            "   - 第 4 卷 `sprint_short`（10–14 章）：第一次极速高压反杀/清算审判/倒计时短卷，瞬间洗刷疲劳；\n"
            "   - 第 5 卷 `standard_arc`（46–56 章）：跨世界/跨派系阵营谍战与权限争夺（只是全书中盘，绝不收尾！）；\n"
            "   - 第 6 卷 `standard_arc`（46–56 章）：核心机制 v2.0 升级 + 更强敌对体系与组织大博弈；\n"
            "   - 第 7 卷 `sprint_short`（12–16 章）：第二次极速反转/大清洗短卷，关键底牌与情感羁绊同步炸裂；\n"
            "   - 第 8 卷 `standard_arc`（50–60 章）：多周目旧账复苏、世界底层真相破壁、各方联合反击；\n"
            "   - 第 9 卷 `standard_arc`（48–58 章）：直插更高层叙事梯阵、与幕后更高存在正面智斗博弈；\n"
            "   - 第 10 卷 `finale_arc`（48–60 章）：终极掀桌决战与归属抉择（同时保留开放式外层世界余韵）。\n"
            "   所有卷 `end_chapter` 累加总章数必须达到 **360 章以上**（以确保按单章均约 2,900–3,200 字稳超 100 万字）！"
        )
        foreshadow_cnt = "4–6 条"
    else:
        wave_spec = (
            "1. 废除死板的“每卷 50 章”！采用弹性波形：\n"
            "   - 第 1 卷必须是 `fast_intro`（18–26 章）：快速完成双人碰撞、立住核心卖点与首次小破局大高潮；\n"
            "   - 第 2 卷必须是 `fast_intro`（20–28 章）：休整降压后立刻升级规则/进封闭险境，打出第二次爽快反转；\n"
            "   - 第 3 卷为 `standard_arc`（38–52 章）：展开更大舞台与阵营/黑幕博弈；\n"
            "   - 第 4 卷必须是 `sprint_short`（10–15 章）：极速高压猎杀/突围反转短卷，瞬间洗刷长卷审美疲劳；\n"
            "   - 第 5 卷为 `standard_arc`（42–55 章）：中盘认知升维与更大势力掀桌（留足后续开放长线，切勿草率完结全书）。"
        )
        foreshadow_cnt = "2–3 条"

    user_prompt = (
        f"你是顶级网文全书总编剧，擅长《恐吓小说网》式的弹性多卷升维节奏与番茄百万字长篇完读率把控。"
        f"请为《{book_title}》规划完整 {vc} 卷【V5 弹性全书节奏蓝图 JSON】。\n\n"
        f"【作品核心卖点】\n{premise.strip()}\n\n"
        f"【核心人物】\n" + "\n".join(f"- {c}" for c in main_cast) + "\n\n"
        f"【世界硬公理】\n" + "\n".join(f"- {a}" for a in world_axioms[:8]) + "\n\n"
        "【硬性全书节奏律（严格遵守，违者判废）】\n"
        f"{wave_spec}\n"
        "2. 严禁“换地图重复同一套玩法”！相邻两卷的 `subgenre_gameplay`（子题材玩法）必须彻底换代，且每卷都要有明确的 `ceiling_reveal`（掀开哪一层认知天花板）和 `mechanism_upgrade`（核心规则/系统版本升级）；严禁违背世界硬公理跑偏题材。\n"
        "3. 每卷 `title` 只写干净卷名（如 `黑屋门栓与迟到回声`），严禁加 `第一章：`/`第二章：` 这种章前缀！每卷必须设计 `cold_open_mode`（`in_media_res_friction` / `stranger_pov_cold_open` / `post_victory_comedy_decompression`）以及 1 句极具爆点的 `epilogue_hook_intent`（300–800 字卷末后记反转钩子）。\n"
        f"4. 设计 {foreshadow_cnt} `foreshadows`（跨卷远雷：在早期卷的日常闲笔顺嘴埋下，2–4 卷后在卷末或后记引爆）。\n"
        "5. 字段简洁精练（每条描述 15–45 字），确保在字数限制内完整闭合 JSON，章号从 1 开始严格连续（`prev.end_chapter + 1 == next.start_chapter`）。\n\n"
        "请只输出合法 JSON 对象，字段如下：\n"
        "{\n"
        f'  "book_title": "{book_title}",\n'
        f'  "channel_profile": "{channel_profile}",\n'
        f'  "target_total_words": {max(int(target_total_words or 0), 1200000 if million_plus else 0)},\n'
        '  "volumes": [\n'
        '    {\n'
        '      "volume_index": 1,\n'
        '      "volume_id": "vol_01",\n'
        '      "title": "...",\n'
        '      "volume_kind": "fast_intro",\n'
        '      "start_chapter": 1,\n'
        '      "end_chapter": 22,\n'
        '      "subgenre_gameplay": "...",\n'
        '      "ceiling_reveal": "...",\n'
        '      "mechanism_upgrade": "...",\n'
        '      "cold_open_mode": "in_media_res_friction",\n'
        '      "core_conflict": "...",\n'
        '      "epilogue_hook_intent": "..."\n'
        '    }\n'
        '  ],\n'
        '  "foreshadows": [\n'
        '    {\n'
        '      "clue_id": "mine_01",\n'
        '      "plant_volume": 1,\n'
        '      "target_payoff_volume": 4,\n'
        '      "clue_text": "...",\n'
        '      "payoff_window": "epilogue"\n'
        '    }\n'
        '  ]\n'
        "}"
    )
    think_prefill = (
        f"用中文总编剧脑子为《{book_title}》搭 {vc} 卷弹性百万字长篇梯阵：确保章号严格从 1 连续递增"
        + ("、总章数 >= 360 章（破百万字）、卷 4 和卷 7 为 10-16 章极速反转短卷、绝不把终局提前塞进卷 5" if million_plus else "")
        + "，相邻两卷玩法彻底换代不重样，每条文字精练确保 JSON 完整闭合。直接输出 JSON。\n</think>\n"
    )
    return user_prompt, think_prefill


def _extract_json_obj(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    if "</think>" in text:
        text = text.split("</think>", 1)[1].strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fence:
        text = fence.group(1).strip()
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e <= s:
        raise ValueError("roadmap_json_not_found")
    return json.loads(text[s : e + 1])


class MacroBookArchitect:
    """Generates and validates an ElasticBookRoadmap over a completion callable."""

    def __init__(self, complete_fn: Callable[[str, str], str]) -> None:
        self.complete_fn = complete_fn

    def plan_book_roadmap(
        self,
        *,
        book_title: str,
        premise: str,
        world_axioms: Sequence[str],
        main_cast: Sequence[str],
        channel_profile: str = "fanqie_serial",
        volume_count: int = 5,
        target_total_words: int = 0,
    ) -> ElasticBookRoadmap:
        up, tp = build_elastic_roadmap_prompt(
            book_title=book_title,
            premise=premise,
            world_axioms=world_axioms,
            main_cast=main_cast,
            channel_profile=channel_profile,
            volume_count=volume_count,
            target_total_words=target_total_words,
        )
        last_err: Exception | None = None
        for attempt in range(2):
            suffix = (
                ""
                if attempt == 0
                else f"\n【纠错重试】上一版校验失败（{last_err}）。务必确保章号从 1 连续递增、前两卷 ≤ 28 章、短卷 10–16 章、相邻卷玩法不重样，且 JSON 精练闭合。"
            )
            raw = self.complete_fn(up + suffix, tp)
            try:
                parsed = _extract_json_obj(raw)
                parsed["book_title"] = book_title
                parsed["channel_profile"] = channel_profile
                if target_total_words:
                    parsed["target_total_words"] = int(target_total_words)
                rm = ElasticBookRoadmap.from_mapping(parsed)
                if target_total_words >= 1_000_000 and rm.estimated_total_chars < 1_000_000:
                    raise ValueError(f"roadmap_too_short_for_million_words:{rm.estimated_total_chars}")
                return rm
            except (ValueError, TypeError, KeyError, json.JSONDecodeError) as exc:
                last_err = exc
        raise ValueError(f"macro_book_architect_failed:{last_err}")


__all__ = [
    "VOLUME_KINDS",
    "COLD_OPEN_MODES",
    "VOLUME_PHASES",
    "CHANNEL_LENGTH_PROFILES",
    "ElasticVolumeSpec",
    "CrossVolumeForeshadow",
    "ElasticBookRoadmap",
    "VolumePhaseDirective",
    "MacroPacingController",
    "MacroBookArchitect",
    "validate_elastic_roadmap",
    "build_elastic_roadmap_prompt",
]
