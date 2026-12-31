"""V5.8 Book-Init LLM Corpus Forger & Golden-Ratio Cerebellar Control-Vector Pack Builder.

Implements the two-phase "Book-Init Forge -> Script Dynamic Dual-Brain Injection" pipeline:
  1. At book creation (ONCE per book), given EITHER a user-supplied human reference sample (.txt/.json) OR target genre/emotion tags, the Author LLM automatically extracts a clean,
     standardized ``BookCorpusPack`` (``book_corpus_pack.json``):
       - Pure source-only ``shield_terms`` for ``-12.0`` Pink-Elephant Logit Shield (zero target
         cast collisions, zero proper-noun leaks);
       - Rough-voice, high-emotion ``brain_cadence_slice`` per micro-scene mode ("文笔糙一点、
         情感饱满一点", rejecting ornate white-glove AI prose poses);
       - Clean multi-window ``cerebellum_excerpts`` per micro-scene mode.
  2. ``mint_cerebellar_pack`` projects the forged excerpts through the cached overdetermined
     cross-brain ridge bridge (``LitMind MAC 768d -> Qwen3.5-9B 4096d``, 5-fold OOS cosine 0.7587)
     and writes lightweight (<150 KB each) native GGUF v3 control vectors using the Golden-Ratio
     Triple-Latent-Shield formula:
       ``v_scene = norm(0.55 * v_deai_base + 0.25 * v_book_static + 0.20 * v_scene_contrast)``
     combining the thick human-likeness foundation (M2: -8.05) with crisp per-block emotional
     steering (M3: 0 stiffness, high D2, dynamic shifts).

Heavy ML libraries (``torch`` / ``transformers``) are imported lazily ONLY inside
``mint_cerebellar_pack``, keeping normal package imports instantaneous.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import struct
import time
from typing import Any, Mapping, Sequence


DEFAULT_ROOT = Path(r"D:\MyMidleAi")
DEFAULT_BRIDGE_PATH = DEFAULT_ROOT / "storage" / "cerebellar_9b_exp3" / "bridge_v2.pt"
DEFAULT_MAC_DIR = DEFAULT_ROOT / "storage" / "polish-089" / "mac"

# Core V5.8 micro-scene & emotion slots (every book pack forges these!)
MICRO_SCENE_MODE_SPECS: tuple[tuple[str, str], ...] = (
    ("banter_friction", "嘴炮拉扯 / 损友互坑 / 直白吐槽"),
    ("undercurrent_chill", "旧伤暗涌 / 沉默压迫 / 压抑悸动"),
    ("unmasked_warmth", "嘴硬破防 / 温柔反差 / 笨拙护短与卸防"),
    ("possessive_vulnerability", "克制在意 / 委屈心酸 / 脆弱与独占欲"),
)

# Register alias resolution so legacy V5 plans (warm_contrast / anxious_drift / absurd_interrupt / crisis_action)
# seamlessly hit the closest forged micro-scene & cerebellar slot!
REGISTER_TO_MODE_ALIAS: dict[str, str] = {
    "banter_friction": "banter_friction",
    "absurd_interrupt": "banter_friction",
    "crisis_action": "undercurrent_chill",
    "undercurrent_chill": "undercurrent_chill",
    "anxious_drift": "undercurrent_chill",
    "warm_contrast": "unmasked_warmth",
    "unmasked_warmth": "unmasked_warmth",
    "quiet_heartbreak": "possessive_vulnerability",
    "possessive_vulnerability": "possessive_vulnerability",
}

# "White-glove ornate AI micro-pose" crutches softly cooled (-1.9) in Rough-Emotional Voice mode:
# breaks Qwen3.5's habit of attaching a manicured finger/eyelash micro-pose to every single dialogue line!
DEFAULT_ORNATE_POSE_COOL_TERMS: tuple[str, ...] = (
    "指尖", "垂着眼", "顿了顿", "弧度", "摩挲", "泛着", "细微的", "微不可察", "轻笑一声", "勾起",
)

# Large pool of 2-character dummy anchor names for tag-based forging & BPE shield collision repair.
# Selection strictly excludes ANY candidate sharing even ONE character with target cast_cards so
# Qwen3.5 BPE never places all sub-tokens under protected_ids (which would nullify the -12.0 shield!).
DUMMY_ANCHOR_NAME_POOL: tuple[str, ...] = (
    "陈七", "顾白", "韩八", "宋四", "裴九", "叶五", "陆六", "方二",
    "唐十", "江三", "苏七", "严九", "秦四", "罗八", "莫二", "姜六",
    "魏五", "贺三", "薛七", "邓九", "卢四", "丁八", "程二", "蔡六",
    "段五", "冯三", "董七", "袁九", "潘四", "梁八", "高二", "孟六",
)


def extract_cast_names_and_chars(cast_cards: Sequence[str]) -> tuple[set[str], set[str]]:
    """Return (clean_cast_names, all_single_characters_used_in_cast_names)."""
    names: set[str] = set()
    chars: set[str] = set()
    for card in cast_cards:
        name = re.split(r"[（(：:]", str(card), maxsplit=1)[0].strip()
        if not name:
            continue
        names.add(name)
        for ch in name:
            if ch.strip():
                chars.add(ch)
    return names, chars


def pick_disjoint_dummy_names(
    cast_cards: Sequence[str],
    *,
    count: int = 5,
    exclude_names: Sequence[str] = (),
) -> list[str]:
    """Pick ``count`` 2-char dummy anchor names sharing ZERO characters with any target cast name."""
    target_names, forbidden_chars = extract_cast_names_and_chars(cast_cards)
    used = set(target_names) | {str(x).strip() for x in exclude_names if str(x).strip()}
    picked: list[str] = []
    for cand in DUMMY_ANCHOR_NAME_POOL:
        if cand in used:
            continue
        if any(ch in forbidden_chars for ch in cand):
            continue
        picked.append(cand)
        used.add(cand)
        if len(picked) >= count:
            return picked
    # Deterministic fallback grid if a huge cast exhausts the preset pool
    surnames = "钱孙吴郑王冯褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜戚谢邹喻柏窦章"
    tails = "二三四五六七八九十甲乙丙丁戊己庚辛"
    for s in surnames:
        if s in forbidden_chars:
            continue
        for t in tails:
            if t in forbidden_chars:
                continue
            cand = s + t
            if cand not in used:
                picked.append(cand)
                used.add(cand)
                if len(picked) >= count:
                    return picked
    return picked


def sanitize_bpe_colliding_shields(
    modes: Mapping[str, "MicroSceneModePack"],
    shield_terms: Sequence[str],
    cast_cards: Sequence[str],
) -> list[str]:
    """Guard against BPE shield bypass: if a shield term's characters ALL appear inside target cast_cards
    (e.g., dummy/source '老周' when cast has '老赵' + '周晚宁'), every BPE sub-token would be protected
    and receive 0.0 logit bias. Replace any such fully-colliding term with a character-disjoint dummy name
    inside brain_cadence_slice & shield_terms.
    """
    target_names, forbidden_chars = extract_cast_names_and_chars(cast_cards)
    cleaned: list[str] = []
    seen: set[str] = set()
    used_replacements: list[str] = []

    for raw_w in shield_terms:
        w = str(raw_w).strip()
        if len(w) < 2 or w in target_names or w in seen:
            continue
        # Only rewrite when EVERY char of w is inside target cast chars (100% BPE-protected collision!)
        if forbidden_chars and all(ch in forbidden_chars for ch in w):
            repls = pick_disjoint_dummy_names(
                cast_cards, count=1, exclude_names=list(seen) + used_replacements + list(shield_terms)
            )
            if repls:
                rep = repls[0]
                used_replacements.append(rep)
                for slot in modes.values():
                    if slot.brain_cadence_slice and w in slot.brain_cadence_slice:
                        slot.brain_cadence_slice = slot.brain_cadence_slice.replace(w, rep)
                if rep not in seen:
                    cleaned.append(rep)
                    seen.add(rep)
            continue
        cleaned.append(w)
        seen.add(w)
    return cleaned


def write_control_vector_gguf(
    path: Path,
    directions: Mapping[int, Sequence[float]],
    *,
    arch_hint: str = "qwen35",
) -> Path:
    """Write a native llama.cpp GGUF v3 control-vector file using pure Python stdlib."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)

    def pack_str(s: str) -> bytes:
        b = s.encode("utf-8")
        return struct.pack("<Q", len(b)) + b

    sorted_layers = sorted(int(k) for k in directions.keys())
    if not sorted_layers:
        raise ValueError("control_vector_directions_empty")

    kvs = [
        ("general.architecture", 8, pack_str("controlvector")),
        ("controlvector.model_hint", 8, pack_str(arch_hint)),
        ("controlvector.layer_count", 4, struct.pack("<I", max(sorted_layers) + 1)),
    ]
    buf = bytearray()
    buf += b"GGUF"
    buf += struct.pack("<IQQ", 3, len(sorted_layers), len(kvs))
    for k, vtype, vraw in kvs:
        buf += pack_str(k) + struct.pack("<I", vtype) + vraw

    data_blobs: list[bytes] = []
    offset = 0
    for l_idx in sorted_layers:
        vec = [float(x) for x in directions[l_idx]]
        raw = struct.pack(f"<{len(vec)}f", *vec)
        pad = (-offset) % 32
        if pad:
            data_blobs.append(b"\x00" * pad)
            offset += pad
        buf += pack_str(f"direction.{l_idx}")
        buf += struct.pack("<I", 1)        # n_dims = 1
        buf += struct.pack("<Q", len(vec)) # dim 0
        buf += struct.pack("<I", 0)        # GGML_TYPE_F32
        buf += struct.pack("<Q", offset)
        data_blobs.append(raw)
        offset += len(raw)

    hpad = (-len(buf)) % 32
    if hpad:
        buf += b"\x00" * hpad
    for b in data_blobs:
        buf += b
    path.write_bytes(bytes(buf))
    return path


@dataclass
class MicroSceneModePack:
    mode_id: str
    label: str
    scene_indices: list[int] = field(default_factory=list)
    brain_cadence_slice: str = ""
    cerebellum_excerpts: list[str] = field(default_factory=list)
    cv_filename: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, mode_id: str, raw: Mapping[str, Any]) -> "MicroSceneModePack":
        return cls(
            mode_id=str(raw.get("mode_id") or mode_id),
            label=str(raw.get("label") or mode_id),
            scene_indices=[int(x) for x in (raw.get("scene_indices") or ()) if str(x).isdigit()],
            brain_cadence_slice=str(raw.get("brain_cadence_slice") or "").strip(),
            cerebellum_excerpts=[str(x).strip() for x in (raw.get("cerebellum_excerpts") or ()) if str(x).strip()],
            cv_filename=str(raw.get("cv_filename") or "").strip(),
        )


@dataclass
class BookCorpusPack:
    """Book-specific dual-brain corpus & cerebellar control-vector bundle forged ONCE at book init."""

    book_title: str
    pov_mode: str = "first_person"
    source_kind: str = "sample"  # "sample" | "tags"
    source_label: str = ""
    rough_voice_enabled: bool = True
    shield_terms: list[str] = field(default_factory=list)
    ornate_pose_cool_terms: list[str] = field(default_factory=lambda: list(DEFAULT_ORNATE_POSE_COOL_TERMS))
    modes: dict[str, MicroSceneModePack] = field(default_factory=dict)
    static_cv_filename: str = ""
    cv_dir: str = ""
    cv_scale: float = 1.8
    cv_layer_range: tuple[int, int] = (22, 30)
    bridge_oos_cosine: float = 0.0
    forged_sec: float = 0.0

    def resolve_mode_key(self, emotion_register: str) -> str:
        reg = str(emotion_register or "banter_friction").strip()
        if reg in self.modes:
            return reg
        mapped = REGISTER_TO_MODE_ALIAS.get(reg, "banter_friction")
        if mapped in self.modes:
            return mapped
        return next(iter(self.modes.keys()), "banter_friction")

    def get_brain_slice(self, emotion_register: str) -> str:
        key = self.resolve_mode_key(emotion_register)
        slot = self.modes.get(key)
        return slot.brain_cadence_slice if slot is not None else ""

    def get_control_vector_path(self, emotion_register: str, *, base_dir: Path | None = None) -> Path | None:
        root = Path(self.cv_dir) if self.cv_dir else (Path(base_dir) if base_dir else None)
        if root is None:
            return None
        key = self.resolve_mode_key(emotion_register)
        slot = self.modes.get(key)
        fname = (slot.cv_filename if slot and slot.cv_filename else self.static_cv_filename).strip()
        if not fname:
            return None
        cand = root / fname
        return cand if cand.is_file() else None

    def to_dict(self) -> dict[str, Any]:
        return {
            "book_title": self.book_title,
            "pov_mode": self.pov_mode,
            "source_kind": self.source_kind,
            "source_label": self.source_label,
            "rough_voice_enabled": self.rough_voice_enabled,
            "shield_terms": list(self.shield_terms),
            "ornate_pose_cool_terms": list(self.ornate_pose_cool_terms),
            "modes": {k: v.to_dict() for k, v in self.modes.items()},
            "static_cv_filename": self.static_cv_filename,
            "cv_dir": self.cv_dir,
            "cv_scale": self.cv_scale,
            "cv_layer_range": list(self.cv_layer_range),
            "bridge_oos_cosine": self.bridge_oos_cosine,
            "forged_sec": self.forged_sec,
        }

    def save(self, path: Path) -> Path:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)
        return path

    @classmethod
    def load(cls, path: Path) -> "BookCorpusPack":
        path = Path(path)
        raw = json.loads(path.read_text(encoding="utf-8"))
        modes = {
            k: MicroSceneModePack.from_mapping(k, v)
            for k, v in (raw.get("modes") or {}).items()
            if isinstance(v, Mapping)
        }
        lr = raw.get("cv_layer_range") or [22, 30]
        cv_dir = str(raw.get("cv_dir") or "").strip() or str(path.parent)
        return cls(
            book_title=str(raw.get("book_title") or ""),
            pov_mode=str(raw.get("pov_mode") or "first_person"),
            source_kind=str(raw.get("source_kind") or "sample"),
            source_label=str(raw.get("source_label") or ""),
            rough_voice_enabled=bool(raw.get("rough_voice_enabled", True)),
            shield_terms=[str(x).strip() for x in (raw.get("shield_terms") or ()) if str(x).strip()],
            ornate_pose_cool_terms=[
                str(x).strip()
                for x in (raw.get("ornate_pose_cool_terms") or DEFAULT_ORNATE_POSE_COOL_TERMS)
                if str(x).strip()
            ],
            modes=modes,
            static_cv_filename=str(raw.get("static_cv_filename") or "").strip(),
            cv_dir=cv_dir,
            cv_scale=float(raw.get("cv_scale", 1.8)),
            cv_layer_range=(int(lr[0]), int(lr[1])),
            bridge_oos_cosine=float(raw.get("bridge_oos_cosine", 0.0)),
            forged_sec=float(raw.get("forged_sec", 0.0)),
        )


def load_clean_sample_paragraphs(sample_path: Path, *, max_paragraphs: int = 180) -> list[str]:
    """Load clean human paragraphs from either a JSON anchor file or a raw UTF-8/GB18030 .txt novel."""
    sample_path = Path(sample_path)
    if not sample_path.is_file():
        raise FileNotFoundError(f"missing_sample_file:{sample_path}")
    raw_texts: list[str] = []
    if sample_path.suffix.lower() == ".json":
        obj = json.loads(sample_path.read_text(encoding="utf-8"))
        if isinstance(obj, Mapping) and "turns" in obj:
            for t in obj["turns"]:
                if isinstance(t, Mapping) and t.get("assistant"):
                    raw_texts.append(str(t["assistant"]))
        elif isinstance(obj, Mapping) and "text" in obj:
            raw_texts.append(str(obj["text"]))
        elif isinstance(obj, list):
            raw_texts.extend(str(x) for x in obj)
    else:
        b = sample_path.read_bytes()
        decoded = ""
        for enc in ("utf-8", "utf-8-sig", "gb18030"):
            try:
                decoded = b.decode(enc)
                break
            except Exception:
                continue
        if not decoded:
            decoded = b.decode("utf-8", errors="ignore")
        # Take clean middle section if very long novel so we avoid copyright headers/toc
        if len(decoded) > 40_000:
            mid = len(decoded) // 4
            decoded = decoded[mid : mid + 28_000]
        raw_texts.append(decoded)

    paras: list[str] = []
    for txt in raw_texts:
        for p in re.split(r"\n+", txt):
            p = p.strip()
            if not p or len(p) < 6:
                continue
            if p.startswith("[") or p.startswith("——") or re.match(r"^第[一二三四五六七八九十百千万0-9]+章", p):
                continue
            paras.append(p)
            if len(paras) >= max_paragraphs:
                return paras
    return paras


def _apply_think_template(backend: Any, user_prompt: str, think_hint: str) -> str:
    res = backend.api("/apply-template", {"messages": [{"role": "user", "content": user_prompt}]})
    prompt = str(res.get("prompt") or "")
    for sfx in ("<think>\n\n</think>\n\n", "<think>\n\n</think>\n"):
        if prompt.endswith(sfx):
            prompt = prompt[: -len(sfx)] + "<think>\n"
            break
    if not prompt.endswith("<think>\n"):
        prompt += "<think>\n"
    return prompt + think_hint + "\n</think>\n"


class BookCorpusForger:
    """Forges book-specific Brain cadence packs + Shield terms + Cerebellar GGUF vectors ONCE at book init."""

    def __init__(self, *, bridge_path: Path = DEFAULT_BRIDGE_PATH, mac_dir: Path = DEFAULT_MAC_DIR) -> None:
        self.bridge_path = Path(bridge_path)
        self.mac_dir = Path(mac_dir)

    def forge_from_sample(
        self,
        backend: Any,
        *,
        sample_path: Path,
        book_title: str,
        cast_cards: Sequence[str] = (),
        pov_mode: str = "first_person",
        rough_voice_enabled: bool = True,
        source_protagonist_hint: str = "小夏",
        seed: int = 2026058,
    ) -> BookCorpusPack:
        """Read a human reference sample ONCE via Author LLM and extract pure shields + 4 micro-scene modes."""
        t0 = time.monotonic()
        paras = load_clean_sample_paragraphs(sample_path)
        if len(paras) < 8:
            raise ValueError(f"sample_too_short:{len(paras)}_paragraphs")

        chunk_sz = max(6, min(12, len(paras) // 12 or 6))
        scenes = [paras[i : i + chunk_sz] for i in range(0, len(paras), chunk_sz)]
        indexed_scenes = "\n\n".join(
            f"[S{si}] " + " / ".join(p[:70] for p in sc) for si, sc in enumerate(scenes)
        )
        modes_desc = "\n".join(f"{i+1}. {mid}（{mlab}）" for i, (mid, mlab) in enumerate(MICRO_SCENE_MODE_SPECS))
        mode_json_stub = ", ".join(f'"{mid}": [整数, 整数]' for mid, _ in MICRO_SCENE_MODE_SPECS)

        up_0a = (
            f"你是网文引擎的「开书语料炼炉专家」。请阅读下面这份真人参考样章（共 {len(scenes)} 个场景块 [S0]..[S{len(scenes)-1}]），"
            "提取一份紧凑的**分情景双脑语料索引 JSON**。\n\n"
            "【任务 1：提取源样章防泄露专名词 shield_terms】\n"
            "只提取样章里出现过的角色名、绰号、部门/地名、饮品食物、特定道具（20~35个）。\n\n"
            f"【任务 2：为下面 {len(MICRO_SCENE_MODE_SPECS)} 个小情节槽位各挑选 2~3 个最精准的场景块整数编号（0 到 {len(scenes)-1}）】：\n"
            f"{modes_desc}\n\n"
            "严格输出紧凑纯 JSON（不要 markdown 代码块，不要解释）：\n"
            '{"shield_terms": ["词1", "词2"], "modes": {' + mode_json_stub + "}}\n\n"
            f"【真人参考样章】\n{indexed_scenes}"
        )
        raw_0a, _ = backend.completion(
            _apply_think_template(
                backend, up_0a,
                "逐个扫完场景块，每个槽位严格只挑 2~3 个最贴切整数编号，绝不罗列全部编号。直接输出紧凑合法 JSON。",
            ),
            temperature=0.2,
            top_p=0.90,
            min_p=0.0,
            n_predict=900,
            seed=seed,
        )
        m = re.search(r"\{[\s\S]*\}", raw_0a)
        if not m:
            raise RuntimeError(f"forger_0a_missing_json:{raw_0a[:400]}")
        parsed = json.loads(re.sub(r",\s*([}\]])", r"\1", m.group(0)))

        raw_modes = parsed.get("modes") or {}
        forged_modes: dict[str, MicroSceneModePack] = {}
        is_fp = pov_mode == "first_person"
        rough_rule = (
            "特别注意：故意保留真人手打网文的“糙笔毛边感”和滚烫饱满的情绪直给（口语碎碎念、大白话重复、不端架子），"
            "绝不要润色成精致工整的AI散文！"
            if rough_voice_enabled
            else "保持真人短段透气和自然口语张力，不要改成文艺腔。"
        )
        for m_idx, (mid, mlab) in enumerate(MICRO_SCENE_MODE_SPECS):
            raw_sids = raw_modes.get(mid, [])
            if isinstance(raw_sids, Mapping):
                raw_sids = raw_sids.get("scene_indices", raw_sids.get("para_indices", []))
            sids = sorted(dict.fromkeys(
                int(str(x).lstrip("Ss"))
                for x in raw_sids
                if str(x).lstrip("Ss").isdigit() and 0 <= int(str(x).lstrip("Ss")) < len(scenes)
            ))
            if not sids:
                sids = [min(m_idx * 2, len(scenes) - 1)]
            sel_paras: list[str] = []
            for sid in sids:
                sel_paras.extend(scenes[sid])
            excerpts: list[str] = []
            for j in range(0, len(sel_paras), 2):
                chunk = "\n\n".join(sel_paras[j : j + 3]).strip()
                if len(chunk) >= 80:
                    excerpts.append(chunk[:320])
            if not excerpts:
                excerpts = ["\n\n".join(sel_paras)[:320]]

            pov_req = (
                f"把主角称呼（如“{source_protagonist_hint}”）自然统一为【第一人称“我”】"
                if is_fp
                else "保持【第三人称紧贴主角】视角"
            )
            src_joined = "\n\n".join(sel_paras[:10])[:1300]
            up_b = (
                f"请把下面这段真人原稿（情景：{mlab}）原汁原味整理为约 320–420 字的白开水节奏切片：\n"
                f"要求：{pov_req}；{rough_rule} 不要加任何说明或标题，直接输出正文切片：\n\n"
                f"{src_joined}"
            )
            raw_b, _ = backend.completion(
                _apply_think_template(backend, up_b, "直接输出干净、情绪饱满、带真人毛边感的短段切片。"),
                temperature=0.35,
                top_p=0.90,
                min_p=0.0,
                n_predict=650,
                seed=seed + m_idx * 17,
            )
            sl = raw_b.split("</think>", 1)[1].strip() if "</think>" in raw_b else raw_b.strip()
            if len(sl) < 120:
                sl = "\n\n".join(excerpts[:2])[:420]
                if is_fp and source_protagonist_hint:
                    sl = sl.replace(source_protagonist_hint, "我")
            forged_modes[mid] = MicroSceneModePack(
                mode_id=mid,
                label=mlab,
                scene_indices=sids,
                brain_cadence_slice=sl[:480],
                cerebellum_excerpts=excerpts,
            )

        raw_shields = [
            str(w).strip()
            for w in (parsed.get("shield_terms") or ())
            if len(str(w).strip()) >= 2
        ]
        shields = sanitize_bpe_colliding_shields(forged_modes, raw_shields, cast_cards)
        return BookCorpusPack(
            book_title=book_title,
            pov_mode=pov_mode,
            source_kind="sample",
            source_label=sample_path.name,
            rough_voice_enabled=rough_voice_enabled,
            shield_terms=shields,
            modes=forged_modes,
            forged_sec=round(time.monotonic() - t0, 1),
        )

    def forge_from_tags(
        self,
        backend: Any,
        *,
        book_title: str,
        tags: Sequence[str],
        premise: str,
        cast_cards: Sequence[str] = (),
        pov_mode: str = "first_person",
        rough_voice_enabled: bool = True,
        seed: int = 2026058,
    ) -> BookCorpusPack:
        """Forge genre-native rough-voice Brain slices + shield terms purely from book tags (no sample file needed)."""
        t0 = time.monotonic()
        is_fp = pov_mode == "first_person"
        pov_str = "第一人称“我”" if is_fp else "第三人称紧贴主角"
        tag_str = "、".join(str(t).strip() for t in tags if str(t).strip())
        forged_modes: dict[str, MicroSceneModePack] = {}
        # Guarantee every dummy anchor name shares ZERO characters with target cast_cards (prevents BPE shield bypass!)
        fake_names = tuple(pick_disjoint_dummy_names(cast_cards, count=5))

        for m_idx, (mid, mlab) in enumerate(MICRO_SCENE_MODE_SPECS):
            up = (
                f"请用【{tag_str}】题材的纯大白话网文手感，写一段约 340 字的无关测试情景样段（情景：{mlab}，视角：{pov_str}）。\n"
                f"虚拟临时路人名只用：{'、'.join(fake_names[:3])}（不要出现任何正书人物，也绝不要把题材标签词或“三体式/标签/网文”等元词写进正文）。\n"
                "核心要求：文笔故意糙一点、直接一点、别端着写文艺散文！多用短段、口语大白话、重复吐槽和滚烫饱满的直白情绪，"
                "严禁“像是/仿佛/不是而是/指尖摩挲/垂着眼/嘴角勾起”等精致AI腔。直接输出样段："
            )
            raw_b, _ = backend.completion(
                _apply_think_template(backend, up, "用最直白糙爽、情绪饱满的活人网文口吻直接写样段。"),
                temperature=0.65,
                top_p=0.92,
                min_p=0.0,
                n_predict=650,
                seed=seed + m_idx * 29,
            )
            sl = raw_b.split("</think>", 1)[1].strip() if "</think>" in raw_b else raw_b.strip()
            forged_modes[mid] = MicroSceneModePack(
                mode_id=mid,
                label=mlab,
                brain_cadence_slice=sl[:480],
                cerebellum_excerpts=[sl[:320]] if sl else [],
            )

        shields = sanitize_bpe_colliding_shields(forged_modes, fake_names, cast_cards)
        return BookCorpusPack(
            book_title=book_title,
            pov_mode=pov_mode,
            source_kind="tags",
            source_label=tag_str,
            rough_voice_enabled=rough_voice_enabled,
            shield_terms=shields,
            modes=forged_modes,
            forged_sec=round(time.monotonic() - t0, 1),
        )

    def mint_cerebellar_pack(
        self,
        pack: BookCorpusPack,
        *,
        out_dir: Path,
        scale: float = 1.8,
        layer_range: tuple[int, int] = (22, 30),
        w_deai: float = 0.55,
        w_static: float = 0.25,
        w_scene: float = 0.20,
    ) -> BookCorpusPack:
        """Mint Golden-Ratio cerebellar GGUF control vectors (`0.55 DeAI + 0.25 Static + 0.20 Scene-Contrast`)
        using the cached overdetermined cross-brain ridge bridge (`LitMind 768d -> 9B 4096d`).
        """
        out_dir = Path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
        if not self.bridge_path.is_file():
            raise FileNotFoundError(f"missing_cross_brain_bridge:{self.bridge_path}")

        # Lazy import PyTorch/Transformers/LitMind only when minting neural vectors!
        import sys
        if str(DEFAULT_ROOT) not in sys.path:
            sys.path.insert(0, str(DEFAULT_ROOT))
        import lit64  # noqa: F401
        from lit64 import torch
        from transformers import BertModel
        from counter_era_paper.train_style_litmind_pilot import encode_mac_penultimate

        bdata = torch.load(self.bridge_path, map_location="cpu", weights_only=True)
        H9: Any = bdata["H9"]
        M768: Any = bdata["M768"]
        W_bridge: Any = bdata["W_bridge"]
        g_slices: dict[str, tuple[int, int]] = bdata["group_slices"]
        oos_cos = float(bdata.get("oos_5fold_cos", 0.0))

        device = "cuda" if torch.cuda.is_available() else "cpu"
        mac = BertModel.from_pretrained(
            self.mac_dir, add_pooling_layer=False, local_files_only=True, weights_only=True
        ).eval().requires_grad_(False).to(device)
        mac_vocab = json.loads((self.mac_dir / "tokenizer.json").read_text(encoding="utf-8"))["model"]["vocab"]

        mode_m768: dict[str, Any] = {}
        all_excerpts: list[str] = []
        for mkey, slot in pack.modes.items():
            exs = list(slot.cerebellum_excerpts) or ([slot.brain_cadence_slice[:320]] if slot.brain_cadence_slice else [])
            if not exs:
                continue
            all_excerpts.extend(exs)
            zs = encode_mac_penultimate(mac, mac_vocab, exs, batch_size=16)
            mode_m768[mkey] = torch.stack([z[1:-1].float().mean(dim=0) for z in zs], dim=0).mean(dim=0).cpu()

        all_zs = encode_mac_penultimate(mac, mac_vocab, all_excerpts[:64], batch_size=16)
        m_book_all = torch.stack([z[1:-1].float().mean(dim=0) for z in all_zs], dim=0).mean(dim=0).cpu()
        del mac
        if torch.cuda.is_available():
            torch.cuda.empty_cache()

        def unit(v: Any) -> Any:
            return v / (v.norm() + 1e-8)

        ai_s, ai_e = g_slices["ai_slop"]
        hum_h = torch.cat([H9[slice(*g_slices[k])] for k in g_slices if k != "ai_slop"], dim=0).mean(0)
        hum_m = torch.cat([M768[slice(*g_slices[k])] for k in g_slices if k != "ai_slop"], dim=0).mean(0)
        ai_h = H9[ai_s:ai_e].mean(0)
        ai_m = M768[ai_s:ai_e].mean(0)

        v_deai_base = unit(0.5 * unit(hum_h - ai_h) + 0.5 * unit((hum_m - ai_m) @ W_bridge))
        v_book_pull = unit((m_book_all - ai_m) @ W_bridge)
        v_static = unit((w_deai / max(w_deai + w_static, 1e-6)) * v_deai_base + (w_static / max(w_deai + w_static, 1e-6)) * v_book_pull)

        l_start, l_end = int(layer_range[0]), int(layer_range[1])
        layer_weights: dict[int, float] = {}
        for l_idx in range(l_start, l_end + 1):
            if l_idx in (l_start, l_end):
                layer_weights[l_idx] = 0.6
            elif l_idx in (l_start + 1, l_end - 1):
                layer_weights[l_idx] = 0.8
            else:
                layer_weights[l_idx] = 1.0

        static_name = "cv_static.gguf"
        write_control_vector_gguf(out_dir / static_name, {l: (v_static * w).tolist() for l, w in layer_weights.items()})
        pack.static_cv_filename = static_name
        pack.cv_dir = str(out_dir)
        pack.cv_scale = float(scale)
        pack.cv_layer_range = (l_start, l_end)
        pack.bridge_oos_cosine = round(oos_cos, 4)

        mkeys = list(mode_m768.keys())
        for mkey in mkeys:
            m_this = mode_m768[mkey]
            if len(mkeys) >= 2:
                m_others = torch.stack([mode_m768[ok] for ok in mkeys if ok != mkey], dim=0).mean(0)
                v_contrast = unit((m_this - m_others) @ W_bridge)
            else:
                v_contrast = v_book_pull
            # Golden-Ratio Formula: thick human-likeness base + book static + sharp micro-scene offset!
            v_scene = unit(w_deai * v_deai_base + w_static * v_book_pull + w_scene * v_contrast)
            fname = f"cv_scene_{mkey}.gguf"
            write_control_vector_gguf(out_dir / fname, {l: (v_scene * w).tolist() for l, w in layer_weights.items()})
            pack.modes[mkey].cv_filename = fname

        return pack


__all__ = [
    "DEFAULT_BRIDGE_PATH",
    "DEFAULT_MAC_DIR",
    "MICRO_SCENE_MODE_SPECS",
    "REGISTER_TO_MODE_ALIAS",
    "DEFAULT_ORNATE_POSE_COOL_TERMS",
    "DUMMY_ANCHOR_NAME_POOL",
    "extract_cast_names_and_chars",
    "pick_disjoint_dummy_names",
    "sanitize_bpe_colliding_shields",
    "MicroSceneModePack",
    "BookCorpusPack",
    "BookCorpusForger",
    "write_control_vector_gguf",
    "load_clean_sample_paragraphs",
]
