"""True V5 End-to-End Orchestration Pipeline (Isolated & Opt-In).

Unites V4's deterministic canon & decode shields with V5's Syuzhet upgrades:
1. Local ``llama-server`` single-GPU manager (clean boot/shutdown, raw ``/completion``).
2. Stage 1: ``DramaticAuthorMind`` (2-3 blocks, surface/undercurrent dual-layer,
   mandatory Fanqie ``ChapterHook``, ``ReaderPayoffLedger``).
3. Stage 2: ``EventGraph`` + ``SceneBrief v2`` sidecar persistence (bridging
   rehearsed ``SceneConductor`` ``scene_packet`` & ``fact_nails``).
4. Stage 3: ``CoTRelayWriter`` (default ``Qwen3.5-9B-Writing-DPO`` + compact
   ``<think>`` human-text pollution + pink-elephant decode shield incl. ``-2.8``
   em-dash bias and ``-12.0`` anchor-noun shield).
5. Stage 4: ``review_and_patch_chapter`` (deterministic + 9B fact/logic audit,
   surgical 1-3 span patch with 4-way guardrail).
6. Stage 5: Atomic sidecar write + ``ReaderPayoffLedger`` update.

Never touches frozen formal projects or V4 default routes.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
import json
import os
from pathlib import Path
import re
import secrets
import socket
import subprocess
import time
from typing import Any, Mapping, Sequence
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from ..production.online_style import OnlinePenaltyTracker
from .catalyst_engine import CATALYST_STRENGTHS, CatalystEngine
from .contracts import EventGraph
from .cot_writer import CoTRelayWriter, RelayDraftResult, V5_WRITER_PROFILES
from .dramatic_plan import (
    DramaticAuthorMind,
    DramaticChapterPlan,
    POV_MODES,
    ReaderPayoffLedger,
    extract_gender_map,
    extract_id_map,
    extract_prop_map,
    infer_protagonist_name,
    inject_gender_fact_nails,
)
from .genesis_council import V5BreakoutCouncil, VolumeBeatSheet
from .humanfeel_patch import SurgicalPatchReport, review_and_patch_chapter
from .macro_pacing import (
    ElasticBookRoadmap,
    MacroBookArchitect,
    MacroPacingController,
    VolumePhaseDirective,
)
from .sidecar import V5SidecarStore


DEFAULT_ROOT = Path(r"D:\MyMidleAi")
DEFAULT_RUNTIME = DEFAULT_ROOT / "storage" / "runtime144"
DEFAULT_LLAMA_EXE = DEFAULT_RUNTIME / "build144" / "llama-server.exe"
DEFAULT_CUDA_LIB = DEFAULT_ROOT / "storage" / "polish-031" / "gpu" / "torch" / "lib"
DEFAULT_AUTHOR_MODEL = DEFAULT_RUNTIME / "Qwen3.5-9B-Q4_K_M.gguf"


class LocalLlamaClient:
    """Thin HTTP client for ``llama-server`` supporting raw ``/completion``, ``/apply-template``, and ``/tokenize``."""

    def __init__(self, port: int, key: str) -> None:
        self.url = f"http://127.0.0.1:{port}"
        self.key = key

    def api(self, endpoint: str, body: dict[str, Any] | None = None, timeout: int = 240) -> dict[str, Any]:
        req = Request(
            self.url + endpoint,
            data=None if body is None else json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json", "Authorization": f"Bearer {self.key}"},
        )
        try:
            with build_opener(ProxyHandler({})).open(req, timeout=timeout) as res:
                return json.load(res)
        except HTTPError as exc:
            raise RuntimeError(f"HTTP {exc.code}: {exc.read().decode('utf-8', errors='replace')[:500]}") from None

    def completion(self, prompt: str, **params: Any) -> tuple[str, dict[str, Any]]:
        payload = {"prompt": prompt, "stream": False, **params}
        res = self.api("/completion", payload, timeout=240)
        return str(res.get("content") or ""), {
            "tokens_evaluated": res.get("tokens_evaluated"),
            "tokens_predicted": res.get("tokens_predicted"),
            "stop_type": res.get("stop_type"),
            "stopping_word": res.get("stopping_word"),
        }

    def think_prefill_complete(
        self,
        user_prompt: str,
        think_prefill: str,
        *,
        temperature: float = 0.45,
        top_p: float = 0.90,
        min_p: float = 0.0,
        n_predict: int = 2400,
        seed: int = 42061,
    ) -> str:
        res = self.api("/apply-template", {"messages": [{"role": "user", "content": user_prompt}]})
        prefix = str(res.get("prompt") or "")
        for suffix in ("<think>\n\n</think>\n\n", "<think>\n\n</think>\n"):
            if prefix.endswith(suffix):
                prefix = prefix[: -len(suffix)] + "<think>\n"
                break
        if not prefix.endswith("<think>\n"):
            prefix = prefix + "<think>\n"
        text, _ = self.completion(
            prefix + think_prefill,
            temperature=temperature,
            top_p=top_p,
            min_p=min_p,
            repeat_penalty=1.05,
            stop=["<|im_end|>", "<|endoftext|>"],
            n_predict=n_predict,
            seed=seed,
        )
        return text


@contextmanager
def launch_local_llama(
    model_path: Path,
    *,
    log_dir: Path,
    tag: str = "v5_llama",
    ctx: int = 8192,
    llama_exe: Path = DEFAULT_LLAMA_EXE,
    cuda_lib: Path = DEFAULT_CUDA_LIB,
    control_vector_path: Path | None = None,
    control_vector_scale: float = 1.8,
    control_vector_layers: tuple[int, int] = (22, 30),
    parallel: int = 1,
    embedding: bool = False,
):
    """Spawn an isolated ``llama-server`` process on an ephemeral port and clean it up on exit.

    Supports V5.8 native cerebellar control vectors via ``--control-vector-scaled`` (automatically
    setting ``cwd=control_vector_path.parent`` and passing the relative filename to avoid Windows
    drive-letter colon splitting).
    """
    model_path = Path(model_path)
    if not model_path.is_file():
        raise FileNotFoundError(f"missing_model_weights:{model_path}")
    log_dir = Path(log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    key = secrets.token_hex(16)
    env = os.environ.copy()
    if cuda_lib.is_dir():
        env["PATH"] = str(cuda_lib) + os.pathsep + env["PATH"]
    env["LLAMA_API_KEY"] = key
    cmd = [
        str(llama_exe),
        "-m", str(model_path),
        "--host", "127.0.0.1",
        "--port", str(port),
        "-ngl", "99",
        "-c", str(ctx),
        "-np", str(max(1, int(parallel))),
        "-b", "1024" if embedding else "512",
        "-ub", "1024" if embedding else "256",
        "-fa", "on",
        "--no-webui",
    ]
    if embedding:
        cmd.extend(["--embedding", "--pooling", "mean", "--embd-normalize", "-1"])
    run_cwd = llama_exe.parent
    if control_vector_path is not None and float(control_vector_scale) > 0.0:
        cvp = Path(control_vector_path)
        if not cvp.is_file():
            raise FileNotFoundError(f"missing_control_vector:{cvp}")
        run_cwd = cvp.parent
        cmd.extend([
            "--control-vector-scaled", f"{cvp.name}:{float(control_vector_scale):.3f}",
            "--control-vector-layer-range", str(int(control_vector_layers[0])), str(int(control_vector_layers[1])),
        ])
    log_path = log_dir / f"{tag}.log"
    client = LocalLlamaClient(port, key)
    with log_path.open("wb") as logf:
        proc = subprocess.Popen(
            cmd,
            env=env,
            stdout=logf,
            stderr=subprocess.STDOUT,
            cwd=run_cwd,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        try:
            for _ in range(600):
                if proc.poll() is not None:
                    tail = log_path.read_text(encoding="utf-8", errors="replace")[-1500:]
                    raise RuntimeError(f"llama-server exited {proc.returncode}:\n{tail}")
                try:
                    if client.api("/health", timeout=2).get("status") == "ok":
                        break
                except Exception:
                    pass
                time.sleep(0.15)
            else:
                raise TimeoutError(f"llama-server startup timeout ({tag})")
            yield client
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    proc.wait(timeout=8)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()


@dataclass(frozen=True)
class TrueV5ChapterRun:
    chapter: int
    title: str
    writer_profile: str
    plan: DramaticChapterPlan
    draft_raw: str
    draft_final: str
    relay_result: RelayDraftResult
    patch_report: SurgicalPatchReport
    final_metrics: Mapping[str, Any] = field(default_factory=dict)
    total_sec: float = 0.0

    def to_summary_dict(self) -> dict[str, Any]:
        return {
            "chapter": self.chapter,
            "title": self.title,
            "volume_id": self.plan.volume_id,
            "phase_code": self.plan.phase_code,
            "writer_profile": self.writer_profile,
            "blocks": len(self.plan.blocks),
            "target_words_sum": sum(b.target_words for b in self.plan.blocks),
            "hook_type": self.plan.chapter_hook.hook_type,
            "hook_payload": self.plan.chapter_hook.hook_payload,
            "raw_metrics": dict(self.relay_result.metrics),
            "final_metrics": dict(self.final_metrics),
            "anchor_leaks": list(self.relay_result.anchor_leaks),
            "patches_applied": self.patch_report.applied_count,
            "patches_rejected": self.patch_report.rejected_count,
            "total_sec": self.total_sec,
        }


class TrueV5Pipeline:
    """End-to-end True V5 chapter orchestrator on a single 8GB GPU.

    Uses native ``Qwen3.5-9B`` for crisp Chinese AuthorMind JSON planning and
    surgical fact/logic auditing, and ``Qwen3.5-9B-Writing-DPO`` (default) for
    short-range CoT-polluted relay prose drafting.
    """

    def __init__(
        self,
        work_dir: str | Path,
        *,
        writer_profile: str = "writing_dpo",
        runtime_dir: Path = DEFAULT_RUNTIME,
        author_model: Path = DEFAULT_AUTHOR_MODEL,
        seed: int = 42061,
    ) -> None:
        if writer_profile not in V5_WRITER_PROFILES:
            raise ValueError(f"unknown_v5_writer_profile:{writer_profile}")
        self.work_dir = Path(work_dir)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.sidecar = V5SidecarStore(self.work_dir / "v5_sidecar")
        self.tracker = OnlinePenaltyTracker(self.work_dir / "online_style")
        self.writer_profile = writer_profile
        self.runtime_dir = Path(runtime_dir)
        self.author_model = Path(author_model)
        self.writer_model = self.runtime_dir / V5_WRITER_PROFILES[writer_profile]["model_filename"]
        self.seed = int(seed)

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
        logs_dir = self.work_dir / "logs"
        token_budget = 4200 if int(volume_count) >= 8 else 2600
        with launch_local_llama(self.author_model, log_dir=logs_dir, tag="macro_roadmap") as author_srv:
            architect = MacroBookArchitect(
                lambda up, tp: author_srv.think_prefill_complete(
                    up, tp, temperature=0.45, top_p=0.90, min_p=0.0, n_predict=token_budget, seed=self.seed
                )
            )
            roadmap = architect.plan_book_roadmap(
                book_title=book_title,
                premise=premise,
                world_axioms=world_axioms,
                main_cast=main_cast,
                channel_profile=channel_profile,
                volume_count=volume_count,
                target_total_words=target_total_words,
            )
        self.sidecar.save_book_roadmap(roadmap)
        return roadmap

    def run_volume_genesis_council(
        self,
        *,
        volume_index: int,
        book_title: str = "",
        premise: str = "",
        cast_cards: Sequence[str] = (),
        world_axioms: Sequence[str] = (),
        roadmap: ElasticBookRoadmap | None = None,
        prev_volume_finale: str = "",
        prev_epilogue: str = "",
        sync_new_cast_to_config: bool = True,
        locked_prefix_seeds: Sequence[Any] = (),
        reuse_meta: Mapping[str, Any] | None = None,
        catalyst_strength: str | None = None,
        allow_web_catalyst: bool | None = None,
    ) -> VolumeBeatSheet:
        """Run the V5 Collective-Breakout Genesis Council to auto-plan an entire volume's beat sheet."""
        book_cfg = self._load_book_config()
        active_rm = roadmap if roadmap is not None else self.sidecar.load_book_roadmap()
        if active_rm is None:
            raise ValueError("roadmap_required_before_volume_genesis_council")
        resolved_title = book_title.strip() or str(book_cfg.get("book_title") or active_rm.book_title)
        resolved_premise = premise.strip() or str(book_cfg.get("premise") or "")
        resolved_cast = list(cast_cards) if cast_cards else list(book_cfg.get("cast_cards") or ())
        resolved_axioms = list(world_axioms) if world_axioms else list(book_cfg.get("world_axioms") or ())

        # Auto-load previous volume finale & epilogue if not supplied
        if not prev_volume_finale and volume_index > 1:
            prev_vol = next((v for v in active_rm.volumes if v.volume_index == volume_index - 1), None)
            if prev_vol is not None:
                p_ch = self.work_dir / f"chapter-{prev_vol.end_chapter:03d}" / "draft_final.txt"
                if p_ch.is_file():
                    prev_volume_finale = p_ch.read_text(encoding="utf-8")[-900:]
        if not prev_epilogue and volume_index > 1:
            p_ep = self.work_dir / "v5_sidecar" / f"vol_{volume_index - 1:02d}_epilogue.txt"
            if p_ep.is_file():
                prev_epilogue = p_ep.read_text(encoding="utf-8")[:900]

        logs_dir = self.work_dir / "logs"
        with launch_local_llama(self.author_model, log_dir=logs_dir, tag=f"vol{volume_index:02d}_genesis") as srv:
            call_counter = [0]

            def _council_complete(up: str, tp: str) -> str:
                call_counter[0] += 1
                temp = min(0.74, 0.55 + ((call_counter[0] - 1) % 4) * 0.06)
                return srv.think_prefill_complete(
                    up, tp, temperature=temp, top_p=0.90, min_p=0.0, n_predict=3600,
                    seed=self.seed + volume_index * 31 + call_counter[0] * 13,
                )

            # V5.8 Tone-Aware Multi-Dimensional Catalyst Engine (volume-level collision, strictly refracted inside world_axioms!)
            from .catalyst_engine import infer_catalyst_tone

            cfg_cat_strength = str(book_cfg.get("catalyst_strength") or "subtle").strip().lower()
            council_strength = (
                catalyst_strength
                if catalyst_strength in CATALYST_STRENGTHS
                else ("off" if cfg_cat_strength == "off" else "bold")
            )
            eff_web = (
                bool(allow_web_catalyst)
                if allow_web_catalyst is not None
                else bool(book_cfg.get("allow_web_catalyst", True))
            )
            eff_tone = infer_catalyst_tone(
                premise=resolved_premise,
                world_axioms=resolved_axioms,
                cast_cards=resolved_cast,
                tags=book_cfg.get("tags") or (),
                explicit_tone=str(book_cfg.get("catalyst_tone") or ""),
            )
            cat_engine = CatalystEngine(
                self.work_dir / "v5_sidecar",
                allow_web=eff_web,
                default_strength=council_strength,
                tone_profile=eff_tone,
                seed=self.seed + volume_index * 71,
            )
            cat_cards = cat_engine.draw_catalysts(
                strength=council_strength, volume_index=volume_index, allow_web=eff_web, tone_profile=eff_tone
            )
            cat_directive = cat_engine.format_prompt_directive(
                cat_cards, strength=council_strength, world_axioms=resolved_axioms
            )

            council = V5BreakoutCouncil(_council_complete)
            sheet = council.run_volume_breakout_meeting(
                book_title=resolved_title,
                premise=resolved_premise,
                roadmap=active_rm,
                volume_index=volume_index,
                existing_cast_cards=resolved_cast,
                world_axioms=resolved_axioms,
                prev_volume_finale=prev_volume_finale,
                prev_epilogue=prev_epilogue,
                locked_prefix_seeds=locked_prefix_seeds,
                reuse_meta=reuse_meta,
                catalyst_directive=cat_directive,
                enable_chemistry_audition=True,
                tone_profile=eff_tone,
            )

        self.sidecar.save_volume_beat_sheet(sheet)
        # V5.6 Auto-sync newly minted cast/props/axioms directly into DynamicLorebook!
        lorebook = self.sidecar.load_lorebook()
        lorebook.ensure_seeded(
            cast_cards=list(resolved_cast) + list(sheet.new_cast_cards),
            world_axioms=list(resolved_axioms) + list(sheet.new_world_axioms),
        )
        self.sidecar.save_lorebook(lorebook)
        if sync_new_cast_to_config and sheet.new_cast_cards:
            cfg_path = self.work_dir / "v5_book_config.json"
            if cfg_path.is_file():
                cfg = self._load_book_config()
                cur_cards = list(cfg.get("cast_cards") or ())
                existing_names = {re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in cur_cards}
                added = False
                for nc in sheet.new_cast_cards:
                    n = re.split(r"[（(：:]", str(nc), maxsplit=1)[0].strip()
                    if n and n not in existing_names:
                        cur_cards.append(nc)
                        existing_names.add(n)
                        added = True
                if added:
                    cfg["cast_cards"] = cur_cards
                    cfg_path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
        return sheet

    def _load_book_config(self) -> dict[str, Any]:
        cfg_path = self.work_dir / "v5_book_config.json"
        if not cfg_path.is_file():
            return {}
        try:
            data = json.loads(cfg_path.read_text(encoding="utf-8-sig"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def _collect_recent_chapter_facts(self, chapter: int, *, lookback: int = 2) -> list[str]:
        facts: list[str] = []
        plans_dir = self.work_dir / "v5_sidecar" / "dramatic_plans"
        for prev_ch in range(max(1, chapter - lookback), chapter):
            p = plans_dir / f"chapter-{prev_ch:04d}.json"
            if not p.is_file():
                continue
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
            except Exception:
                continue
            title = str(data.get("title") or "").strip()
            obj = str(data.get("objective") or "").strip()
            tick = str(data.get("progression_tick") or "").strip()
            hook = str((data.get("chapter_hook") or {}).get("hook_payload") or "").strip()
            parts = [f"第{prev_ch}章《{title}》" if title else f"第{prev_ch}章"]
            if obj:
                parts.append(f"已发生：{obj}")
            if tick:
                parts.append(f"进度：{tick}")
            if hook:
                parts.append(f"章尾钩子：{hook}")
            facts.append("｜".join(parts))
        return facts

    def run_chapter(
        self,
        *,
        chapter: int,
        book_title: str,
        premise: str,
        cast_cards: Sequence[str],
        world_axioms: Sequence[str],
        chapter_seed: str,
        world_context: str = "",
        protected_names: Sequence[str] = (),
        affordance_summary: str = "",
        scene_packet_note: str = "",
        previous_tail: str = "",
        block_count: int | None = None,
        target_block_words: int | None = None,
        roadmap: ElasticBookRoadmap | None = None,
        macro_directive: VolumePhaseDirective | None = None,
        pov_mode: str | None = None,
        protagonist_name: str = "",
        enable_humanfeel_patch: bool = True,
        enable_flow_polish: bool | None = None,
        auto_convene_council: bool = True,
        catalyst_strength: str | None = None,
        allow_web_catalyst: bool | None = None,
        override_plan: DramaticChapterPlan | None = None,
        enable_actor_rehearsal: bool = True,
        force_rehearsal_blocks: Sequence[int] = (),
    ) -> TrueV5ChapterRun:
        t0 = time.monotonic()
        ledger = self.sidecar.load_payoff_ledger()
        logs_dir = self.work_dir / "logs"
        book_cfg = self._load_book_config()
        active_roadmap = roadmap if roadmap is not None else self.sidecar.load_book_roadmap()
        active_macro = macro_directive
        if active_macro is None and active_roadmap is not None:
            active_macro = MacroPacingController(active_roadmap).directive_for_chapter(chapter)

        resolved_pov = str(pov_mode or book_cfg.get("pov_mode") or "third_person_close").strip()
        if resolved_pov not in POV_MODES:
            resolved_pov = "third_person_close"
        full_book_cards = list(book_cfg.get("cast_cards") or ())
        resolved_protag = (
            protagonist_name.strip()
            or str(book_cfg.get("protagonist_name") or "").strip()
            or infer_protagonist_name(cast_cards)
            or infer_protagonist_name(full_book_cards)
        )
        # Auto-resolve autonomous VolumeBeatSheet seed & 3-4 active cast subset when chapter_seed is empty/AUTO
        beat_sheet = self.sidecar.find_beat_sheet_for_chapter(chapter)
        resolved_seed = str(chapter_seed or "").strip()
        if (
            beat_sheet is None
            and auto_convene_council
            and override_plan is None
            and (not resolved_seed or resolved_seed.upper() == "AUTO")
            and active_roadmap is not None
        ):
            target_vol = next(
                (v for v in active_roadmap.volumes if v.start_chapter <= chapter <= v.end_chapter),
                None,
            )
            if target_vol is not None:
                # Auto-lock already-written prefix chapters in this volume so Genesis Council NEVER overwrites or contradicts them!
                from .genesis_council import ChapterBeatSeed
                auto_prefix_seeds: list[ChapterBeatSeed] = []
                for prev_ch in range(target_vol.start_chapter, chapter):
                    p_plan = self.work_dir / f"chapter-{prev_ch:03d}" / "dramatic_plan.json"
                    if not p_plan.is_file():
                        p_plan = self.work_dir / "v5_sidecar" / "dramatic_plans" / f"chapter-{prev_ch:04d}.json"
                    if not p_plan.is_file():
                        continue
                    try:
                        pd = json.loads(p_plan.read_text(encoding="utf-8"))
                        p_cast: list[str] = []
                        for blk in pd.get("blocks") or ():
                            for cn in blk.get("present_cast") or ():
                                if cn and cn not in p_cast:
                                    p_cast.append(str(cn))
                        if not p_cast:
                            p_cast = [resolved_protag]
                        obj_txt = str(pd.get("objective") or "").strip()
                        hook_txt = str((pd.get("chapter_hook") or {}).get("hook_payload") or "").strip()
                        seed_txt = f"{obj_txt}；章尾：{hook_txt}" if hook_txt else (obj_txt or f"已定稿第{prev_ch}章")
                        auto_prefix_seeds.append(
                            ChapterBeatSeed(
                                chapter=prev_ch,
                                title_hint=str(pd.get("title") or f"第{prev_ch}章"),
                                phase_tag=str(pd.get("phase_code") or "phase_a_hook"),
                                active_cast=tuple(p_cast[:4]),
                                beat_seed=seed_txt,
                                mood_tag="banter_tension",
                                foreshadow_cue="",
                            )
                        )
                    except Exception:
                        continue
                beat_sheet = self.run_volume_genesis_council(
                    volume_index=target_vol.volume_index,
                    book_title=book_title,
                    premise=premise,
                    cast_cards=list(full_book_cards or cast_cards),
                    world_axioms=list(world_axioms),
                    roadmap=active_roadmap,
                    locked_prefix_seeds=auto_prefix_seeds,
                    sync_new_cast_to_config=True,
                )
                book_cfg = self._load_book_config()
                full_book_cards = list(book_cfg.get("cast_cards") or ())
        effective_cast_cards = list(cast_cards)
        effective_axioms = list(world_axioms)
        if beat_sheet is not None:
            if beat_sheet.new_world_axioms:
                for ax in beat_sheet.new_world_axioms:
                    if ax not in effective_axioms:
                        effective_axioms.append(ax)
            ch_beat = beat_sheet.seed_for_chapter(chapter)
            if ch_beat is not None:
                if not resolved_seed or resolved_seed.upper() == "AUTO":
                    resolved_seed = beat_sheet.format_chapter_seed(chapter)
                # Filter cast_cards to the beat sheet's 2-4 active_cast when all book cards were passed
                all_pool = list(effective_cast_cards)
                pool_names = {re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in all_pool}
                for nc in beat_sheet.new_cast_cards:
                    n = re.split(r"[（(：:]", str(nc), maxsplit=1)[0].strip()
                    if n and n not in pool_names:
                        all_pool.append(nc)
                        pool_names.add(n)
                if len(all_pool) > 4 and ch_beat.active_cast:
                    wanted_list = list(ch_beat.active_cast)
                    # Union any known cast name explicitly named inside beat_seed (capped at 4) so onstage cast never falls into offstage_voices
                    for c in all_pool:
                        cn = re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip()
                        if cn and cn not in wanted_list and cn in ch_beat.beat_seed and len(wanted_list) < 4:
                            wanted_list.append(cn)
                    wanted = set(wanted_list)
                    filtered = [
                        c for c in all_pool
                        if re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() in wanted
                    ]
                    if len(filtered) >= 2:
                        effective_cast_cards = filtered
                    else:
                        effective_cast_cards = all_pool
                else:
                    effective_cast_cards = all_pool
        if not resolved_seed:
            last_hook = ledger.last_entry.hook_payload if ledger.last_entry else ""
            resolved_seed = (
                f"第 {chapter} 章：正面承接上章末尾钩子「{last_hook}」，自然推进双人对手戏摩擦与暗线递进，章尾留新钩子。"
                if last_hook else f"第 {chapter} 章：直接切入核心卖点与活人冲突，章尾留强钩子。"
            )

        # Merge full-book cast gender, ID & signature-prop maps with chapter cast_cards so returning characters never drift
        merged_pool_cards = list(full_book_cards) + list(effective_cast_cards)
        if beat_sheet is not None:
            merged_pool_cards.extend(beat_sheet.new_cast_cards)
        gender_map = extract_gender_map(merged_pool_cards)
        id_map = extract_id_map(merged_pool_cards)
        prop_map = extract_prop_map(merged_pool_cards)
        recent_facts = self._collect_recent_chapter_facts(chapter, lookback=2)

        # V5.2 Concept Glossary: track which proper nouns/props the reader has ALREADY had explained vs. RED-light ungrounded terms
        glossary = self.sidecar.load_concept_glossary()
        glossary.ensure_seeded(cast_cards=merged_pool_cards, world_axioms=effective_axioms, premise=premise)
        glossary_brief = glossary.select_chapter_grounding_brief(
            chapter=chapter,
            seed_text=resolved_seed,
            active_cast_cards=effective_cast_cards,
            max_new_terms=2,
        )
        glossary_directive = glossary.format_prompt_directive(glossary_brief)
        must_ground_concepts = tuple(glossary_brief.get("must_ground_characters") or ()) + tuple(
            glossary_brief.get("must_ground") or ()
        )

        # V5.4 External Catalyst Engine (dosage-controlled: defaults to gentle 'subtle' 10-15% per chapter so world frame stays tight!)
        eff_cat_strength = (
            catalyst_strength
            if catalyst_strength in CATALYST_STRENGTHS
            else str(book_cfg.get("catalyst_strength") or "subtle").strip().lower()
        )
        if eff_cat_strength not in CATALYST_STRENGTHS:
            eff_cat_strength = "subtle"
        eff_cat_web = (
            bool(allow_web_catalyst)
            if allow_web_catalyst is not None
            else bool(book_cfg.get("allow_web_catalyst", True))
        )
        from .catalyst_engine import infer_catalyst_tone

        eff_cat_tone = infer_catalyst_tone(
            premise=premise,
            world_axioms=effective_axioms,
            cast_cards=merged_pool_cards,
            tags=book_cfg.get("tags") or (),
            explicit_tone=str(book_cfg.get("catalyst_tone") or ""),
        )
        cat_engine = CatalystEngine(
            self.work_dir / "v5_sidecar",
            allow_web=eff_cat_web,
            default_strength=eff_cat_strength,
            tone_profile=eff_cat_tone,
            seed=self.seed + chapter * 29,
        )
        cat_cards = cat_engine.draw_catalysts(
            strength=eff_cat_strength, chapter=chapter, allow_web=eff_cat_web, tone_profile=eff_cat_tone
        )
        catalyst_directive = cat_engine.format_think_whisper(
            cat_cards, strength=eff_cat_strength, world_axioms=effective_axioms
        )

        # V5.6 Dynamic Lorebook: auto-seed active/retired cast, props & rules BEFORE Stage 1 so Stage 1 Native-9B can also run high-IQ blind rehearsal while hot in VRAM!
        lorebook = self.sidecar.load_lorebook()
        if lorebook.ensure_seeded(cast_cards=merged_pool_cards, world_axioms=effective_axioms) > 0:
            self.sidecar.save_lorebook(lorebook)

        # V5.8 Optional BookCorpusPack + Irreversible EmotionalArcLedger + Rough-Emotional Voice
        from .book_corpus_forger import BookCorpusPack
        from .emotional_arc_ledger import EmotionalArcLedger

        v58_pack_path = self.work_dir / "book_corpus_pack.json"
        v58_pack: BookCorpusPack | None = BookCorpusPack.load(v58_pack_path) if v58_pack_path.is_file() else None
        v58_rough = bool(book_cfg.get("rough_emotional_voice", v58_pack is not None))
        v58_use_cv = bool(book_cfg.get("enable_cerebellar_cv", True)) and (v58_pack is not None)
        emo_ledger_path = (
            self.work_dir / "emotional_arc_ledger.json"
            if (self.work_dir / "emotional_arc_ledger.json").is_file()
            else self.work_dir / "v5_sidecar" / "emotional_arc_ledger.json"
        )
        v58_emo_ledger: EmotionalArcLedger | None = None
        v58_emo_directive = None
        if emo_ledger_path.is_file() or v58_rough or v58_pack is not None:
            v58_emo_ledger = EmotionalArcLedger.load(emo_ledger_path)
            v58_emo_ledger.ensure_seeded_from_cast(protagonist=resolved_protag, cast_cards=merged_pool_cards)
            active_cnames = [re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip() for c in effective_cast_cards]
            v58_emo_directive = v58_emo_ledger.directive_for_chapter(chapter, active_cast=active_cnames)
            if v58_emo_directive.author_prompt_note:
                resolved_seed = f"{resolved_seed}\n\n{v58_emo_directive.author_prompt_note}"

        # Stage 1: Dramatic AuthorMind (+ V5.6 High-IQ Asymmetric Actor Rehearsal on already-loaded Native Qwen3.5-9B!)
        precomputed_rehearsals: dict[int, str] = {}
        stage1_rehearsal_rows: list[dict[str, Any]] = []
        if override_plan is not None:
            plan = inject_gender_fact_nails(
                override_plan, gender_map, id_map, prop_map, must_ground_concepts=must_ground_concepts
            )
        else:
            with launch_local_llama(self.author_model, log_dir=logs_dir, tag=f"ch{chapter:03d}_author") as author_srv:
                author_calls = [0]

                def _author_complete(up: str, tp: str) -> str:
                    attempt_idx = author_calls[0]
                    author_calls[0] += 1
                    temp = min(0.65, 0.45 + attempt_idx * 0.09)
                    return author_srv.think_prefill_complete(
                        up, tp, temperature=temp, top_p=0.90, min_p=0.0, n_predict=3800,
                        seed=self.seed + chapter + attempt_idx * 19,
                    )

                author = DramaticAuthorMind(_author_complete)
                plan = author.plan_chapter(
                    chapter=chapter,
                    book_title=book_title,
                    premise=premise,
                    cast_cards=effective_cast_cards,
                    world_axioms=effective_axioms,
                    chapter_seed=resolved_seed,
                    affordance_summary=affordance_summary,
                    payoff_ledger=ledger,
                    previous_tail=previous_tail,
                    block_count=block_count,
                    target_block_words=target_block_words,
                    macro_directive=active_macro,
                    pov_mode=resolved_pov,
                    protagonist_name=resolved_protag,
                    recent_facts=recent_facts,
                    glossary_directive=glossary_directive,
                    catalyst_directive=catalyst_directive,
                    must_ground_concepts=must_ground_concepts,
                    gender_map_override=gender_map,
                    id_map_override=id_map,
                    prop_map_override=prop_map,
                    retired_prop_terms=lorebook.retired_prop_terms(query_text=resolved_seed),
                )
                # V5.6 Dual-Model Zero-Reload Magic: run blind actor rehearsal right here on hot Native-9B!
                if enable_actor_rehearsal or force_rehearsal_blocks:
                    from .lorebook_rehearsal import (
                        AsymmetricActorRehearsal,
                        build_actor_mind_cards,
                        should_rehearse_block,
                    )
                    force_set = {int(x) for x in (force_rehearsal_blocks or ())}
                    reh_done = 0
                    for b_idx, blk in enumerate(plan.blocks, 1):
                        run_r, pfree = should_rehearse_block(
                            plan, blk, block_index=b_idx,
                            already_rehearsed_in_chapter=reh_done,
                            force=(b_idx in force_set),
                        )
                        if not run_r:
                            continue
                        try:
                            ca, cb = build_actor_mind_cards(
                                block=blk, lorebook=lorebook, protagonist_name=plan.protagonist_name,
                            )
                            # Extract short quoted motifs from previous chapter tail to prevent cross-chapter rehearsal echoes
                            prev_avoid = [
                                q.strip()[:14]
                                for q in re.findall(r"“([^”\n]{4,24})”", previous_tail or "")
                            ][-4:]
                            tr = AsymmetricActorRehearsal(author_srv, seed=self.seed + chapter * 53 + b_idx).rehearse(
                                chapter=chapter,
                                block_id=blk.block_id,
                                location=blk.location,
                                shared_situation=blk.surface_play,
                                actor_a=ca,
                                actor_b=cb,
                                turns=6,
                                prop_free_mode=pfree,
                                avoid_phrases=prev_avoid,
                            )
                            if tr.is_clean():
                                precomputed_rehearsals[b_idx] = tr.format_for_writer()
                                stage1_rehearsal_rows.append(tr.to_dict())
                                reh_done += 1
                        except Exception:
                            pass

        # Stage 2: Persist DramaticChapterPlan + EventGraph projection to sidecar
        self.sidecar.save_dramatic_plan(plan)
        legacy_dict = plan.to_legacy_chapter_plan_dict()
        graph = EventGraph.from_chapter_plan(
            legacy_dict, graph_id=f"chapter-{chapter:04d}", source="v5.dramatic_authormind"
        )
        self.sidecar.save_event_graph(graph)

        # Stage 3: Short-Range CoT-Polluted Relay WriterMind (V5.8 Dynamic Dual-Brain when BookCorpusPack is present, else V5.6/V5.7!)
        use_flow_polish = bool(enable_flow_polish) if enable_flow_polish is not None else False
        has_any_cv = bool(
            v58_use_cv
            and v58_pack is not None
            and any(v58_pack.get_control_vector_path(blk.emotion_register) is not None for blk in plan.blocks)
        )
        if has_any_cv:
            relay = draft_chapter_dual_brain(
                plan,
                writer_model_path=self.writer_model,
                book_title=book_title,
                tracker=self.tracker,
                log_dir=logs_dir,
                book_corpus_pack=v58_pack,
                emotional_ledger=v58_emo_ledger,
                lorebook=lorebook,
                protected_names=protected_names,
                writer_profile=self.writer_profile,
                rough_emotional_voice=v58_rough,
                seed=self.seed + chapter * 100,
                world_context=world_context,
                use_opening_seed=True,
                precomputed_rehearsals=precomputed_rehearsals,
            )
        else:
            with launch_local_llama(self.writer_model, log_dir=logs_dir, tag=f"ch{chapter:03d}_writer") as writer_srv:
                writer = CoTRelayWriter(
                    writer_srv,
                    tracker=self.tracker,
                    profile=self.writer_profile,
                    seed=self.seed + chapter * 100,
                )
                relay = writer.draft_chapter(
                    plan,
                    book_title=book_title,
                    world_context=world_context,
                    protected_names=protected_names,
                    scene_packet_note=scene_packet_note,
                    use_opening_seed=True,
                    enable_flow_polish=use_flow_polish,
                    lorebook=lorebook,
                    enable_rehearsal=bool(enable_actor_rehearsal and not precomputed_rehearsals),
                    force_rehearsal_blocks=() if precomputed_rehearsals else force_rehearsal_blocks,
                    precomputed_rehearsals=precomputed_rehearsals,
                    book_corpus_pack=v58_pack,
                    rough_emotional_voice=v58_rough,
                    emotional_note=(v58_emo_directive.writer_emotion_note if v58_emo_directive is not None else ""),
                )
        for reh_row in list(stage1_rehearsal_rows) + list(relay.rehearsals):
            self.sidecar.save_rehearsal(chapter, str(reh_row.get("block_id") or "blk"), reh_row)

        # Stage 4: V5 Surgical HumanFeel & Fact-Nail Micro-Patch (1-3 spans max, on native 9B)
        all_chapter_cast: set[str] = set(gender_map.keys())
        for blk in plan.blocks:
            all_chapter_cast.update(blk.present_cast)
            all_chapter_cast.update(blk.offstage_voices)
        block_cast_boundaries = [
            {
                "text": b_art.text,
                "allowed_speakers": list(blk.present_cast) + list(blk.offstage_voices),
                "present_cast": list(blk.present_cast),
                "offstage_voices": list(blk.offstage_voices),
                "all_cast": list(all_chapter_cast),
            }
            for blk, b_art in zip(plan.blocks, relay.blocks)
        ]
        # V5.2 Check whether any RED-light glossary term appeared in relay draft without plain-Chinese grounding
        grounding_pre = glossary.check_draft_grounding(
            chapter=chapter, draft=relay.text, target_entries=must_ground_concepts
        )
        ungrounded_in_draft = grounding_pre.get("ungrounded_in_draft") or ()

        if enable_humanfeel_patch:
            with launch_local_llama(self.author_model, log_dir=logs_dir, tag=f"ch{chapter:03d}_audit") as audit_srv:
                def _audit_or_patch(up: str, tp: str) -> str:
                    # Crisp 0.35 / 1400 tokens for JSON audit; 0.52 / 420 tokens for surgical single-paragraph rewrite (prevents CoT spills)
                    is_audit = "待审正文" in up
                    temp = 0.35 if is_audit else 0.52
                    budget = 1400 if is_audit else 420
                    return audit_srv.think_prefill_complete(
                        up, tp, temperature=temp, top_p=0.90, min_p=0.0, n_predict=budget, seed=self.seed + chapter * 7
                    )

                patch_report = review_and_patch_chapter(
                    chapter=chapter,
                    draft=relay.text,
                    fact_nails=plan.all_fact_nails,
                    protected_names=protected_names,
                    character_genders=gender_map,
                    character_ids=id_map,
                    character_props=prop_map,
                    block_cast_boundaries=block_cast_boundaries,
                    ungrounded_concepts=ungrounded_in_draft,
                    pov_mode=plan.pov_mode,
                    protagonist_name=plan.protagonist_name,
                    complete_fn=_audit_or_patch,
                    max_patches=3,
                )
        else:
            patch_report = review_and_patch_chapter(
                chapter=chapter,
                draft=relay.text,
                fact_nails=plan.all_fact_nails,
                protected_names=protected_names,
                character_genders=gender_map,
                character_ids=id_map,
                character_props=prop_map,
                block_cast_boundaries=block_cast_boundaries,
                ungrounded_concepts=ungrounded_in_draft,
                pov_mode=plan.pov_mode,
                protagonist_name=plan.protagonist_name,
                complete_fn=None,
                max_patches=0,
            )

        # Stage 5: Persist sidecar review, payoff ledger, V5.2 concept glossary, and chapter artifacts
        glossary.record_chapter_result(chapter=chapter, draft=patch_report.draft_after)
        self.sidecar.save_concept_glossary(glossary)
        self.sidecar.append_humanfeel_review(patch_report.review, include_narrative_feedback=True)
        ledger.record_plan(plan, prev_hook_answered=bool(plan.prev_hook_resolution or chapter == 1))
        self.sidecar.save_payoff_ledger(ledger)
        if v58_emo_ledger is not None:
            v58_emo_ledger.record_chapter_outcome(
                chapter=chapter,
                hook_type=plan.chapter_hook.hook_type,
                block_registers=[b.emotion_register for b in plan.blocks],
                chapter_text=patch_report.draft_after,
                focus_pair_key=(v58_emo_directive.focus_pair_key if v58_emo_directive is not None else ""),
                milestone_summary=plan.micro_payoff or plan.title,
            )
            v58_emo_ledger.save(emo_ledger_path)

        final_metrics = self.tracker.score_chapter(patch_report.draft_after)
        ch_dir = self.work_dir / f"chapter-{chapter:03d}"
        ch_dir.mkdir(parents=True, exist_ok=True)
        (ch_dir / "dramatic_plan.json").write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        (ch_dir / "draft_raw.txt").write_text(relay.text, encoding="utf-8")
        (ch_dir / "draft_final.txt").write_text(patch_report.draft_after, encoding="utf-8")
        (ch_dir / "patch_report.json").write_text(json.dumps(patch_report.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")

        run_result = TrueV5ChapterRun(
            chapter=chapter,
            title=plan.title,
            writer_profile=self.writer_profile,
            plan=plan,
            draft_raw=relay.text,
            draft_final=patch_report.draft_after,
            relay_result=relay,
            patch_report=patch_report,
            final_metrics=final_metrics,
            total_sec=round(time.monotonic() - t0, 1),
        )
        (ch_dir / "summary.json").write_text(
            json.dumps(run_result.to_summary_dict(), ensure_ascii=False, indent=2), encoding="utf-8"
        )
        return run_result


def draft_chapter_dual_brain(
    plan: DramaticChapterPlan,
    *,
    writer_model_path: Path,
    book_title: str,
    tracker: OnlinePenaltyTracker,
    log_dir: Path,
    book_corpus_pack: Any = None,
    emotional_ledger: Any = None,
    lorebook: Any = None,
    protected_names: Sequence[str] = (),
    writer_profile: str = "writing_dpo",
    rough_emotional_voice: bool = True,
    seed: int = 42061,
    world_context: str = "",
    use_opening_seed: bool = True,
    precomputed_rehearsals: Mapping[int, str] | None = None,
) -> RelayDraftResult:
    """V5.8 Dynamic Dual-Brain Chapter Drafter.

    Automatically coordinates per-micro-scene Brain `<think>` cadence + Pink-Elephant Shield
    (with opt-in Rough-Emotional Voice cooling) AND per-micro-scene Cerebellar `.gguf` control
    vector switching (~2.8s GPU reload per distinct block mode; zero reloads if blocks share a CV).
    """
    from .cot_writer import (
        CONTAMINANT_SHIELD_TERMS,
        PROMPT_META_LEAK_TERMS,
        RelayBlockArtifact,
        _apply_extra_term_cooling,
        _count_cjk_words,
        build_pink_elephant_logit_bias,
        build_relay_block_prompt,
        clean_relay_output,
        detect_block_overheat_tokens,
        trim_to_sentence_end,
    )

    t_all = time.monotonic()
    emo_note = ""
    if emotional_ledger is not None and hasattr(emotional_ledger, "directive_for_chapter"):
        all_cast = list(dict.fromkeys(c for b in plan.blocks for c in b.present_cast))
        emo_dir = emotional_ledger.directive_for_chapter(plan.chapter, active_cast=all_cast)
        emo_note = emo_dir.writer_emotion_note

    auto_protected: list[str] = list(protected_names)
    for blk in plan.blocks:
        auto_protected.extend(blk.present_cast)
        auto_protected.extend(blk.offstage_voices)
    auto_protected.extend(plan.jargon_budget)

    pack_shields: tuple[str, ...] = tuple(getattr(book_corpus_pack, "shield_terms", ()) or ())
    pack_pose_cool: tuple[str, ...] = tuple(getattr(book_corpus_pack, "ornate_pose_cool_terms", ()) or ())
    use_rough = bool(rough_emotional_voice or (book_corpus_pack is not None and getattr(book_corpus_pack, "rough_voice_enabled", False)))
    cv_scale = float(getattr(book_corpus_pack, "cv_scale", 1.8) if book_corpus_pack is not None else 0.0)
    cv_layers = tuple(getattr(book_corpus_pack, "cv_layer_range", (22, 30)) if book_corpus_pack is not None else (22, 30))

    block_cvs: list[Path | None] = [
        (book_corpus_pack.get_control_vector_path(blk.emotion_register) if book_corpus_pack is not None else None)
        for blk in plan.blocks
    ]
    chapter_cast_names = list(dict.fromkeys(
        [c for b in plan.blocks for c in list(b.present_cast) + list(b.offstage_voices)]
        + ([plan.protagonist_name] if plan.protagonist_name else [])
    ))

    assembled: list[str] = []
    artifacts: list[RelayBlockArtifact] = []
    lore_traces: list[dict[str, Any]] = []
    dynamic_cool_map: dict[str, float] = {}
    prev_tail = ""
    total = len(plan.blocks)

    def _run_block_on_client(client: LocalLlamaClient, idx: int, blk: Any) -> None:
        nonlocal prev_tail
        writer = CoTRelayWriter(client, tracker=tracker, profile=writer_profile, seed=seed)
        logit_bias = build_pink_elephant_logit_bias(
            client,
            tracker,
            protected_names=auto_protected,
            profile_name=writer_profile,
            extra_shield_terms=pack_shields,
            rough_emotional_voice=use_rough,
            ornate_pose_cool_terms=pack_pose_cool,
        )
        lore_note = ""
        retired_cool: tuple[str, ...] = ()
        if lorebook is not None:
            lsel = lorebook.select_for_block(
                present_cast=blk.present_cast,
                offstage_voices=blk.offstage_voices,
                location=blk.location,
                query_text=f"{blk.surface_play} {blk.undercurrent_slip} {' '.join(blk.fact_nails)}",
            )
            lore_note = lsel.prompt_note
            retired_cool = lsel.retired_cool_terms
            lore_traces.append({"block_id": blk.block_id, **lsel.to_dict()})

        cad_ov = (
            str(book_corpus_pack.get_brain_slice(blk.emotion_register) or "")
            if book_corpus_pack is not None and hasattr(book_corpus_pack, "get_brain_slice")
            else ""
        )
        up, tp, ps = build_relay_block_prompt(
            plan=plan,
            block=blk,
            block_index=idx,
            total_blocks=total,
            book_title=book_title,
            world_context=world_context,
            prev_tail=prev_tail,
            lorebook_note=lore_note,
            rehearsal_note=str((precomputed_rehearsals or {}).get(idx) or ""),
            use_opening_seed=use_opening_seed,
            cadence_override=cad_ov,
            rough_emotional_voice=use_rough,
            emotional_note=emo_note,
        )
        full_p = writer._apply_template_prefix(up) + tp + ps
        n_pred = max(1200, min(1950, int(blk.target_words * 1.70)))
        t0 = time.monotonic()
        cleaned = ""
        meta: dict[str, Any] = {}
        retry_cool: dict[str, float] = {}
        for attempt in range(2):
            merged_cool = dict(dynamic_cool_map)
            for rt in retired_cool:
                merged_cool[rt] = min(merged_cool.get(rt, 0.0), -2.8)
            for rt, rv in retry_cool.items():
                merged_cool[rt] = min(merged_cool.get(rt, 0.0), rv)
            block_bias = _apply_extra_term_cooling(client, logit_bias, merged_cool, protected_cast=chapter_cast_names)
            raw_out, meta = client.completion(
                full_p,
                temperature=writer.cfg["temperature"] + attempt * 0.04,
                top_p=writer.cfg["top_p"],
                min_p=writer.cfg["min_p"],
                repeat_penalty=writer.cfg["repeat_penalty"],
                dry_multiplier=writer.cfg["dry_multiplier"],
                dry_base=writer.cfg["dry_base"],
                dry_allowed_length=writer.cfg["dry_allowed_length"],
                dry_penalty_last_n=writer.cfg["dry_penalty_last_n"],
                logit_bias=block_bias,
                stop=["<|im_end|>", "<|endoftext|>"],
                n_predict=n_pred,
                seed=seed + idx * 17 + attempt * 131,
            )
            combined = (ps + raw_out).strip() if idx == 1 else raw_out.strip()
            cleaned = clean_relay_output(combined, prev_tail=prev_tail)
            if str(meta.get("stop_type") or "") == "limit" or (cleaned and cleaned[-1] not in "。！？!?…”』】"):
                cleaned = trim_to_sentence_end(cleaned)
            oh = detect_block_overheat_tokens(cleaned, cast_names=chapter_cast_names)
            if attempt == 0 and (oh["meltdown_tokens"] or oh["repeated_phrases"]):
                for mt in oh["meltdown_tokens"]:
                    retry_cool[mt] = -4.6
                continue
            for ct in oh["cool_next"]:
                prev_p = dynamic_cool_map.get(ct, 0.0)
                dynamic_cool_map[ct] = round(max(-4.5, prev_p - 1.4 if prev_p < 0 else -3.0), 2)
            break

        all_shields = tuple(dict.fromkeys(list(CONTAMINANT_SHIELD_TERMS) + list(pack_shields) + list(PROMPT_META_LEAK_TERMS)))
        leaks = tuple(w for w in all_shields if w in cleaned and w not in auto_protected)
        paras = [p for p in cleaned.split("\n\n") if p.strip()]
        artifacts.append(RelayBlockArtifact(
            block_id=blk.block_id,
            emotion_register=blk.emotion_register,
            pure_words=_count_cjk_words(cleaned),
            paragraphs=len(paras),
            elapsed_sec=round(time.monotonic() - t0, 1),
            stop_type=str(meta.get("stop_type") or ""),
            tokens_predicted=int(meta.get("tokens_predicted") or 0),
            anchor_leaks=leaks,
            text=cleaned,
        ))
        assembled.append(cleaned)
        prev_tail = "\n\n".join(paras[-2:]) if paras else cleaned[-320:]

    unique_cvs = list(dict.fromkeys(block_cvs))
    if len(unique_cvs) == 1:
        cv_only = unique_cvs[0]
        with launch_local_llama(
            writer_model_path,
            log_dir=log_dir,
            tag=f"v58_dual_ch{plan.chapter}",
            control_vector_path=cv_only,
            control_vector_scale=cv_scale if cv_only else 0.0,
            control_vector_layers=(int(cv_layers[0]), int(cv_layers[1])),
        ) as client:
            for idx, blk in enumerate(plan.blocks, 1):
                _run_block_on_client(client, idx, blk)
    else:
        for idx, (blk, cvp) in enumerate(zip(plan.blocks, block_cvs), 1):
            with launch_local_llama(
                writer_model_path,
                log_dir=log_dir,
                tag=f"v58_dual_ch{plan.chapter}_b{idx}",
                control_vector_path=cvp,
                control_vector_scale=cv_scale if cvp else 0.0,
                control_vector_layers=(int(cv_layers[0]), int(cv_layers[1])),
            ) as client:
                _run_block_on_client(client, idx, blk)

    full_text = "\n\n".join(part for part in assembled if part)
    all_leaks = tuple(dict.fromkeys(w for a in artifacts for w in a.anchor_leaks))
    metrics = tracker.score_chapter(full_text)
    return RelayDraftResult(
        chapter=plan.chapter,
        title=plan.title,
        profile=writer_profile,
        text=full_text,
        blocks=tuple(artifacts),
        metrics=metrics,
        anchor_leaks=all_leaks,
        total_sec=round(time.monotonic() - t_all, 1),
        lore_trace=tuple(lore_traces),
    )


__all__ = [
    "LocalLlamaClient",
    "launch_local_llama",
    "draft_chapter_dual_brain",
    "TrueV5ChapterRun",
    "TrueV5Pipeline",
]
