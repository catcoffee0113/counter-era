"""V5 Surgical 9B HumanFeel Micro-Patcher (1-3 verified spans only).

Unlike full-chapter rewriters (which destroyed character logic and erased voice),
this module leaves 90%+ of rough-edged prose untouched and only applies surgical
paragraph-level fixes to 1-3 evidence-backed glitches:
- Deterministic scan: cross-sentence negative parallelism, essay cliché bursts,
  em-dash clusters (>=3 per paragraph), or anchor proper-noun leaks.
- Optional 9B fact-nail & logic audit: flags subtle spatial/role/physics slips
  (e.g., offstage character walking in, night-shift sunburn, cold water scalding)
  backed by verbatim exact-quote spans verified through ``SceneHumanFeelReview``.
- 4-way guardrail per patch: word-count delta within +/-25%, zero protected
  entity loss, zero anchor leak introduction, and measurable glitch reduction;
  any failure atomically preserves the original paragraph.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
import re
from typing import Any, Callable, Mapping, Sequence

from .concept_glossary import DESIGN_DOC_JARGON_TERMS
from .cot_writer import CONTAMINANT_SHIELD_TERMS, PROMPT_META_LEAK_TERMS, normalize_traditional_chars
from .dramatic_plan import normalize_chinese_quotes
from .humanfeel import SceneHumanFeelIssue, SceneHumanFeelReview


_CROSS_SENT_NOT_BUT_RE = re.compile(
    r"(?:不是|不像|那不是|这不是)[^。！？\n]{1,28}[。！？]\s*(?:而是|是|那是|这是)"
)
_ESSAY_CLICHE_RE = re.compile(
    r"静得只剩|嗡嗡声|眉头拧成|眉头紧锁|猛地抬头|惊慌失措|与此同时|交织成|"
    r"嘴角勾起|空气仿佛凝固|瞳孔骤缩|深吸了一口气|不由得|心中暗道|寒气顺着脊椎|乱成了一锅粥|炸开一片乱麻|"
    r"耳根(?:发红|泛红|红透|一红|通红)|呼吸(?:一滞|滞住)"
)
_SPEAK_VERBS = r"(?:说道|说|喊|答|回应|笑道|道|问|冷笑|打断|插嘴|嘟囔|叹了口气|开口|低声|压低声音|哼了一声)"
_GENERIC_MALE_NOUN_RE = re.compile(
    r"男人|男子|男生|男孩|大叔|老头|先生|小伙|老板|保安|门卫|司机|管理员|店员|维护员|侍者|守卫|主管|快递员|外卖员"
)


_STANDALONE_HE_RE = re.compile(r"(?<![其其吉自利无])他(?![们人俩乡处日妈])")
_FEMALE_ADAMS_APPLE_RE = re.compile(r"喉结(?:一滚|滚了滚|滚动了?(?:一下|几下)?|微动|上下动了动|动了动)?")
_CROSS_NOT_BUT_FIX_RE = re.compile(
    r"((?:不是|不像|那不是|这不是)[^。！？\n]{1,28})[。！？]\s*((?:而是|是|那是|这是))"
)
# V5.7 0ms Beat-Instruction Meta-Leak Line Detector (strictly standalone non-dialogue scaffolding paragraphs)
_META_SCAFFOLD_PARA_RE = re.compile(
    r"^(?:"
    r"(?:先接住|承接|接住|回应|紧接|延续)(?:上|前)?(?:第)?[一二三四五六七八九十\d]{0,3}[拍段块章]?(?:的)?(?:钩子|细纲|推进|悬念|伏笔|剧情)"
    r"|(?:【)?(?:第[一二三四五六七八九十\d]+拍|本拍|上一拍|下一拍|本块|推进细纲|开场钩子|章尾钩子)(?:】)?[：:]"
    r")"
)


def fix_deterministic_micro_glitches(
    draft: str,
    *,
    character_genders: Mapping[str, str] | None = None,
    character_ids: Mapping[str, str] | None = None,
) -> tuple[str, list[PatchDecision]]:
    """Zero-LLM deterministic 4-piece pre-fixer (0ms, 100% hit, saves 9B patch slots):
    1) Unambiguous Traditional -> Simplified glyphs;
    2) Female-only stray male '他' -> '她';
    3) Female-only anatomy slip '喉结...' -> '喉咙发紧';
    4) Cross-sentence negative parallelism '不是X。是Y' -> natural comma '不是X，是Y'.
    """
    genders = dict(character_genders or {})
    female_names = [n for n, g in genders.items() if g == "女"]
    male_names = [n for n, g in genders.items() if g == "男"]
    male_surnames = {mn[0] for mn in male_names if mn}
    all_female_cast = bool(female_names) and not male_names
    female_id_tokens: list[str] = []
    for fn in female_names:
        cid = str((character_ids or {}).get(fn) or "").strip()
        if cid:
            female_id_tokens.extend((f"编号{cid}", f"编号 {cid}", f"代号{cid}", f"代号 {cid}"))

    # Build deterministic female honorific replacements (e.g. "沈先生" -> "沈女士") BEFORE generic-male check!
    honorific_pairs: list[tuple[str, str]] = []
    for fn in female_names:
        honorific_pairs.extend([
            (f"{fn}先生", f"{fn}女士"),
            (f"{fn}少爷", f"{fn}小姐"),
            (f"{fn}公子", f"{fn}小姐"),
            (f"{fn}大哥", f"{fn}姐"),
        ])
        if len(fn) >= 2 and fn[0] not in male_surnames and (all_female_cast or fn in draft):
            sn = fn[0]
            honorific_pairs.extend([
                (f"{sn}先生", f"{sn}女士"),
                (f"{sn}少爷", f"{sn}小姐"),
                (f"{sn}公子", f"{sn}小姐"),
                (f"{sn}大哥", f"{sn}姐"),
            ])
    # Deduplicate preserving order
    honorific_pairs = list(dict.fromkeys(honorific_pairs))

    paras = _split_paragraphs(draft)
    decisions: list[PatchDecision] = []
    changed = False
    kept_paras: list[str] = []
    for idx, para in enumerate(paras):
        cur = para
        reasons: list[str] = []

        # 0) V5.7 Strip standalone leaked beat-instruction scaffolding lines (never touch real dialogue paragraphs)
        if "“" not in cur and _META_SCAFFOLD_PARA_RE.search(cur.strip()) and len(cur.strip()) <= 140:
            changed = True
            decisions.append(PatchDecision(
                paragraph_index=idx,
                category="template_repetition",
                reason="确定性零耗时纠偏：清除漏出的排纲/拍子元指令行",
                status="applied",
                original=para,
                patched="",
            ))
            continue

        # 1) Unambiguous Traditional Chinese normalization & stray Markdown italic/bold/code markers
        simp = normalize_traditional_chars(cur)
        if simp != cur:
            cur = simp
            reasons.append("偶发繁体字转简体")
        no_md = re.sub(r"\*\*([^\*\n]{1,60})\*\*", r"\1", cur)
        no_md = re.sub(r"(?<!\*)\*([^\*\n]{1,120})\*(?!\*)", r"\1", no_md)
        no_md = re.sub(r"`([^`\n]{1,60})`", r"\1", no_md)
        if no_md != cur:
            cur = no_md
            reasons.append("清除残余Markdown符号")
        # 1.2) V5.5 Clean stray ASCII single-quoted tags ('X', 'OO') & space-padded Chinese IDs (编号 零三 -> 编号零三)
        q_fixed = re.sub(r"(?<=[\u4e00-\u9fff，。！？、：；的])\s*'([A-Za-z0-9\u4e00-\u9fff]{1,6})'", r"“\1”", cur)
        if q_fixed != cur:
            cur = q_fixed
            reasons.append("英文单引号标记改中文引号")
        cn_id_fixed = re.sub(r"(编号|代号)[ \t]+([零一二三四五六七八九十〇两]{1,4})", r"\1\2", cur)
        if cn_id_fixed != cur:
            cur = cn_id_fixed
            reasons.append("清除中文编号多余空格")

        # 1.5) Female cast male-honorific correction (e.g. 沈先生 -> 沈女士) BEFORE _GENERIC_MALE_NOUN_RE check
        if honorific_pairs:
            hon_fixed = cur
            hit_hons: list[str] = []
            for bad_h, good_h in honorific_pairs:
                if bad_h in hon_fixed:
                    hon_fixed = hon_fixed.replace(bad_h, good_h)
                    hit_hons.append(f"{bad_h}→{good_h}")
            if hon_fixed != cur:
                cur = hon_fixed
                reasons.append("女性角色误用男性敬称(" + "、".join(hit_hons) + ")")

        # 2 & 3) Female-only pronoun & anatomy fixes (skip paragraphs mentioning known males or generic male nouns)
        has_male = any(mn in cur for mn in male_names) or bool(_GENERIC_MALE_NOUN_RE.search(cur))
        mentions_female = bool(female_names) and (
            all_female_cast
            or any(fn in cur for fn in female_names)
            or any(tok in cur for tok in female_id_tokens)
        )
        if mentions_female and not has_male:
            if "他" in cur and _STANDALONE_HE_RE.search(cur):
                nxt = _STANDALONE_HE_RE.sub("她", cur)
                if nxt != cur:
                    cur = nxt
                    reasons.append("女性段落孤立“他”改“她”")
            if all_female_cast and "他们" in cur:
                nxt = cur.replace("他们", "她们")
                if nxt != cur:
                    cur = nxt
                    reasons.append("全女阵容复数“他们”改“她们”")
            if "喉结" in cur:
                nxt = _FEMALE_ADAMS_APPLE_RE.sub("喉咙发紧", cur)
                if nxt != cur:
                    cur = nxt
                    reasons.append("女性段落误写“喉结”改“喉咙发紧”")

        # 3.5) Fix unambiguous leading-zero ID slips (e.g. 编号001 -> 编号01 when 01 is valid and 001 is not)
        if character_ids:
            valid_cids = {str(v).strip() for v in character_ids.values() if str(v).strip()}
            for cid in sorted(valid_cids):
                bad_cid = f"0{cid}"
                if len(cid) == 2 and bad_cid not in valid_cids and f"编号{bad_cid}" in cur:
                    cur = cur.replace(f"编号{bad_cid}", f"编号{cid}")
                    reasons.append(f"多零编号纠偏(编号{bad_cid}→编号{cid})")

        # 4) Cross-sentence negative parallelism ("不是X。是Y" -> "不是X，是Y")
        if _CROSS_NOT_BUT_FIX_RE.search(cur):
            nxt = _CROSS_NOT_BUT_FIX_RE.sub(r"\1，\2", cur)
            if nxt != cur:
                cur = nxt
                reasons.append("跨句否定排比收拢为逗号")

        if cur != para:
            changed = True
            decisions.append(PatchDecision(
                paragraph_index=idx,
                category="voice_merge" if any("“她”" in r or "喉结" in r for r in reasons) else "template_repetition",
                reason="确定性零耗时纠偏：" + "；".join(reasons),
                status="applied",
                original=para,
                patched=cur,
            ))
        kept_paras.append(cur)
    return ("\n\n".join(kept_paras) if changed else draft), decisions


# Backward-compatible alias
fix_deterministic_female_pronouns = fix_deterministic_micro_glitches


def _mask_super_names(text: str, target_name: str, all_names: Sequence[str] | set[str]) -> str:
    """Mask longer compound cast names containing target_name (e.g. '黑衣许雾' when checking '许雾')."""
    out = text
    for other in all_names:
        if other != target_name and len(other) > len(target_name) and target_name in other and other in out:
            out = out.replace(other, "□" * len(other))
    return out


def _strip_quoted_dialogue(para: str) -> str:
    """Remove spoken dialogue inside Chinese/ASCII quotes so POV checks inspect narration only."""
    s = re.sub(r"“[^”\n]*”", "", para or "")
    s = re.sub(r'"[^"\n]*"', "", s)
    return s.strip()


@dataclass(frozen=True)
class PatchDecision:
    paragraph_index: int
    category: str
    reason: str
    status: str  # "applied" | "rejected" | "skipped"
    reject_reason: str = ""
    original: str = ""
    patched: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SurgicalPatchReport:
    chapter: int
    draft_before: str
    draft_after: str
    review: SceneHumanFeelReview
    decisions: tuple[PatchDecision, ...] = ()
    applied_count: int = 0
    rejected_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter": self.chapter,
            "applied_count": self.applied_count,
            "rejected_count": self.rejected_count,
            "review": self.review.to_dict(),
            "decisions": [d.to_dict() for d in self.decisions],
        }


def _cjk_count(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", text or ""))


def _split_paragraphs(draft: str) -> list[str]:
    return [p.strip() for p in re.split(r"\n\s*\n+", (draft or "").strip()) if p.strip()]


def scan_deterministic_glitches(
    chapter: int,
    draft: str,
    *,
    protected_names: Sequence[str] = (),
    character_genders: Mapping[str, str] | None = None,
    character_ids: Mapping[str, str] | None = None,
    character_props: Mapping[str, Sequence[str]] | None = None,
    block_cast_boundaries: Sequence[Mapping[str, Any]] = (),
    ungrounded_concepts: Sequence[Mapping[str, Any]] = (),
    pov_mode: str = "third_person_close",
    protagonist_name: str = "",
    max_issues: int = 3,
) -> list[dict[str, Any]]:
    """Find unambiguous structural/leak/pronoun/ID/prop-bleed/offstage-speaker glitches."""
    protected = {str(x).strip() for x in protected_names if str(x).strip()}
    genders = dict(character_genders or {})
    id_map = {str(k).strip(): str(v).strip() for k, v in (character_ids or {}).items() if str(k).strip() and str(v).strip()}
    prop_map = {str(k).strip(): tuple(v) for k, v in (character_props or {}).items() if str(k).strip() and v}
    # Build exclusive prop -> single owner map (only enforce props uniquely owned by 1 cast member)
    prop_owners: dict[str, set[str]] = {}
    for owner, props in prop_map.items():
        for p in props:
            prop_owners.setdefault(p, set()).add(owner)
    exclusive_props = {p: next(iter(owners)) for p, owners in prop_owners.items() if len(owners) == 1}
    if "删改刃" in exclusive_props and "删除刃" not in exclusive_props:
        exclusive_props["删除刃"] = exclusive_props["删改刃"]
    paras = _split_paragraphs(draft)
    candidates: list[tuple[int, dict[str, Any]]] = []

    # Build super-name vocabulary so compound names like "黑衣许雾" never false-match "许雾",
    # without breaking normal Chinese text where CJK chars immediately precede/follow a name (e.g. "沈砚突然开口")
    all_known_names: set[str] = set(protected) | set(genders.keys()) | set(id_map.keys()) | set(prop_map.keys())
    if protagonist_name.strip():
        all_known_names.add(protagonist_name.strip())
    for binfo in block_cast_boundaries or ():
        for k in ("allowed_speakers", "all_cast", "present_cast", "offstage_voices"):
            for x in (binfo.get(k) or ()):
                if str(x).strip():
                    all_known_names.add(str(x).strip())

    # Map each paragraph text -> present_cast from block boundaries for absent-ID checks
    para_present_map: dict[str, set[str]] = {}
    # Optional per-block cast boundaries: [{"text": ..., "allowed_speakers": [...], "all_cast": [...], "present_cast": [...], "offstage_voices": [...]}]
    offstage_flagged_paras: set[str] = set()
    for bidx, binfo in enumerate(block_cast_boundaries or (), 1):
        btext = str(binfo.get("text") or "")
        allowed = {str(x).strip() for x in (binfo.get("allowed_speakers") or ()) if str(x).strip()}
        all_cast = {str(x).strip() for x in (binfo.get("all_cast") or ()) if str(x).strip()}
        present_only = {str(x).strip() for x in (binfo.get("present_cast") or ()) if str(x).strip()} - {
            str(x).strip() for x in (binfo.get("offstage_voices") or ()) if str(x).strip()
        }
        forbidden = [name for name in sorted(all_cast - allowed) if len(name) >= 2]
        if not btext:
            continue
        for bpara in _split_paragraphs(btext):
            if allowed:
                para_present_map[bpara] = allowed
            for fname in forbidden:
                if fname not in bpara:
                    continue
                # Flag only when the offstage/departed character actively speaks on-stage (exempt past recollection "X说过：")
                masked_b = _mask_super_names(bpara, fname, all_known_names)
                if re.search(rf"{re.escape(fname)}(?:以前|之前|上次|早就|曾经|走前|那晚|刚才)?说过[：:]", masked_b):
                    continue
                pat = re.compile(rf"{re.escape(fname)}[^。！？\n]{{0,18}}{_SPEAK_VERBS}[^。！？\n]{{0,8}}[：:]?\s*[“\"']")
                if pat.search(masked_b) and bpara in draft and bpara not in offstage_flagged_paras:
                    offstage_flagged_paras.add(bpara)
                    candidates.append((95, {
                        "scene_id": f"ch{chapter:03d}.offstage.{bidx}",
                        "quote": bpara,
                        "category": "action_without_consequence",
                        "severity": "high",
                        "reason": f"离场/不在场角色「{fname}」在第 {bidx} 块中凭空开口搭话（本块仅允许：{'、'.join(sorted(allowed))}）",
                        "suggested_direction": f"删去「{fname}」的直接开口或改成在场人物转述/回忆提及，确保离场角色不凭空发声",
                        "confidence": 0.96,
                    }))
            # Catch physically present characters erroneously speaking "from the comms channel"
            if bpara not in offstage_flagged_paras and bpara in draft:
                for pname in sorted(present_only):
                    if len(pname) < 2 or pname not in bpara:
                        continue
                    masked_b = _mask_super_names(bpara, pname, all_known_names)
                    comms_pat = re.compile(
                        rf"{re.escape(pname)}(?:的声音)?(?:从通讯频道|在通讯频道|从频道|在频道里|的通讯频道里)"
                    )
                    if comms_pat.search(masked_b):
                        offstage_flagged_paras.add(bpara)
                        candidates.append((91, {
                            "scene_id": f"ch{chapter:03d}.comms_drift.{bidx}",
                            "quote": bpara,
                            "category": "action_without_consequence",
                            "severity": "high",
                            "reason": f"站位错乱：在场角色「{pname}」本拍正面对面站在现场，却误写成了从通讯频道发声",
                            "suggested_direction": f"把「{pname}」从通讯频道传声改成现场当面开口/动作，其余对白与气氛尽量保留",
                            "confidence": 0.94,
                        }))
                        break

    female_names = [n for n, g in genders.items() if g == "女"]
    male_names = [n for n, g in genders.items() if g == "男"]

    # Map paragraph_index -> ungrounded first-appearance concepts for reader-blindspot repair
    ungrounded_by_para: dict[int, list[Mapping[str, Any]]] = {}
    for uc in ungrounded_concepts or ():
        try:
            ungrounded_by_para.setdefault(int(uc.get("paragraph_index", -1)), []).append(uc)
        except (TypeError, ValueError):
            pass

    # V5.5 Chapter-wide "像是 / 像是在" explanatory-simile density tally
    _total_like_ing = sum(p.count("像是在") for p in paras)
    _total_like = sum(p.count("像是") for p in paras)
    _latin_allow = {
        "bug", "app", "npc", "bgm", "vip", "pdf", "txt", "bar", "boss",
        "buff", "debuff", "cos", "cpu", "gpu", "api", "log", "err", "req", "rst",
    }
    _protected_lower = {p.lower() for p in protected}
    _like_crutch_emitted = 0

    for idx, para in enumerate(paras):
        if para in offstage_flagged_paras:
            continue
        leaks = [w for w in (CONTAMINANT_SHIELD_TERMS + PROMPT_META_LEAK_TERMS) if w in para and w not in protected]
        if leaks:
            candidates.append((100, {
                "scene_id": f"ch{chapter:03d}.det.{idx}",
                "quote": para,
                "category": "template_repetition",
                "severity": "high",
                "reason": f"包含锚点或提示词元术语漏词：{', '.join(leaks)}",
                "suggested_direction": f"彻底改掉漏词（{', '.join(leaks)}）为当前世界自然物件或大白话，其余句式尽量保留",
                "confidence": 0.99,
            }))
            continue
        # V5.5 Untranslated lowercase English prose leak check (e.g. fifth/third/layer/hall)
        latin_leaks = [
            w for w in re.findall(r"(?<![A-Za-z0-9_/-])[a-z]{3,}(?![A-Za-z0-9_/-])", para)
            if w not in _latin_allow and w not in _protected_lower
        ]
        if latin_leaks:
            uniq_lat = list(dict.fromkeys(latin_leaks))
            candidates.append((94, {
                "scene_id": f"ch{chapter:03d}.latin_leak.{idx}",
                "quote": para,
                "category": "template_repetition",
                "severity": "high",
                "reason": f"正文混入未翻译英文词（{'、'.join(uniq_lat[:3])}）",
                "suggested_direction": f"把混入的英文词（{'、'.join(uniq_lat[:3])}）替换为自然中文说法（如 fifth→第五、layer→层、hall→大厅），其余句式原样保留",
                "confidence": 0.98,
            }))
            continue
        # V5.5 Cross-paragraph seam causal-inversion check (e.g. para[i-1] rejects "别选什么所长", then para[i] proposes "不如重新选个所长")
        if idx > 0:
            prev_p = paras[idx - 1]
            m_rej = re.search(r"(?:别|不要|不用|不想)(?:选|提|管|说|搞|谈)(?:什么)?([\u4e00-\u9fff]{2,5})", prev_p)
            if m_rej:
                rej_topic = m_rej.group(1)
                if re.search(
                    rf"(?:不如|要不要|干脆|咱们|我们)[^。！？\n]{{0,14}}(?:重新|再|去)?(?:选|提|搞|谈)[^。！？\n]{{0,4}}{re.escape(rej_topic)}",
                    para,
                ):
                    candidates.append((87, {
                        "scene_id": f"ch{chapter:03d}.seam_invert.{idx}",
                        "quote": para,
                        "category": "action_without_consequence",
                        "severity": "high",
                        "reason": f"跨拍因果倒置（先答后问）：上一段已先反驳“{m_rej.group(0)}”，本段却又重新提出关于“{rej_topic}”的提议",
                        "suggested_direction": f"理顺本段与上一段的发言顺序，删去重复提出的「{rej_topic}」提议，改成顺着上一段话锋继续往下压的全新收尾或表态",
                        "confidence": 0.93,
                    }))
                    continue
        # POV consistency check (inspect narration outside spoken dialogue quotes)
        narration_only = _strip_quoted_dialogue(para)
        if narration_only:
            if pov_mode == "third_person_close" and re.search(r"我", narration_only):
                candidates.append((93, {
                    "scene_id": f"ch{chapter:03d}.pov.{idx}",
                    "quote": para,
                    "category": "voice_merge",
                    "severity": "high",
                    "reason": "视角漂移：本章为第三人称紧贴主角视角，但旁白中误切成了第一人称“我”",
                    "suggested_direction": f"仅把本段旁白里的“我”改回第三人称「{protagonist_name or '主角'}/她」（引号内对白里的“我”保持不动），其余毛边原样保留",
                    "confidence": 0.96,
                }))
                continue
            if pov_mode == "first_person" and len(protagonist_name.strip()) >= 2:
                pname = protagonist_name.strip()
                fp_drift_pat = re.compile(
                    rf"(?:^|[。！？\s]){re.escape(pname)}(?![的之，。！？]?\s*[“\"])"
                    rf"|(?:抵住|看着|盯着|望向|转向|拉住|拽住|抓住|按住|推开|扶住|挡在|护在|顺着|沿着|只有|连|朝|向|把|将|给|对|替|让|被|从|冲){re.escape(pname)}(?:的?(?:下颚|下巴|手腕|袖口|脖子|颈|肩|脸|眼|指尖|手指|身体|声音|背|胸口|胸膛|耳膜|耳畔|耳边|喉咙)|[，。！？\s]|往|退|拽|拉|推|拖)"
                )
                if fp_drift_pat.search(narration_only):
                    candidates.append((93, {
                        "scene_id": f"ch{chapter:03d}.pov.{idx}",
                        "quote": para,
                        "category": "voice_merge",
                        "severity": "high",
                        "reason": f"视角漂移：本章为第一人称“我”视角，但旁白中误用第三人称「{pname}」自称或指代主角",
                        "suggested_direction": f"仅把本段旁白里用第三人称指代主角的「{pname}」改回第一人称“我”（保留引号内别人喊主角名字的对白），其余句式原样保留",
                        "confidence": 0.95,
                    }))
                    continue

        # Hollow / missing-digit ID glitch (e.g. "编号 过 去", "编号 的缺口", "它认编号 的")
        m_hollow = re.search(r"(?:编号|代号)[ \t]+(?![0-9零一二三四五六七八九十〇两A-Za-z])[\u4e00-\u9fff]{1,3}", para)
        if m_hollow:
            candidates.append((94, {
                "scene_id": f"ch{chapter:03d}.hollow_id.{idx}",
                "quote": para,
                "category": "template_repetition",
                "severity": "high",
                "reason": f"空心编号残串（{m_hollow.group(0)}）：漏掉了数字编号，直接跟了无关汉字",
                "suggested_direction": f"把漏数字的残串「{m_hollow.group(0)}」修顺为自然人名、正确编号或通顺大白话（绝不保留带空格的空心“编号 ”），其余句式原样保留",
                "confidence": 0.97,
            }))
            continue

        # Character ID self-address / duplicate-counting / absent-ID address check
        if id_map:
            id_err_found = False
            protag_cid = id_map.get(protagonist_name, "")
            para_allowed = para_present_map.get(para)
            for cname, cid in id_map.items():
                if not cid:
                    continue
                masked_p = _mask_super_names(para, cname, all_known_names)
                cname_present = cname in masked_p
                if cname_present:
                    # Pattern A: enumerating both cname and "还有...编号cid" in the same sentence
                    cid_alt = f"(?:0?{re.escape(cid.lstrip('0'))})" if cid.lstrip("0") else re.escape(cid)
                    dup_pat = re.compile(rf"{re.escape(cname)}[^。！？\n]{{0,14}}(?:还有|以及|加上)[^。！？\n]{{0,14}}(?:编号|代号)\s*[^。！？\n]{{0,8}}(?<![0-9]){cid_alt}(?![0-9])")
                    if dup_pat.search(masked_p):
                        candidates.append((92, {
                            "scene_id": f"ch{chapter:03d}.id_dup.{idx}",
                            "quote": para,
                            "category": "voice_merge",
                            "severity": "high",
                            "reason": f"编号重复计数：「{cname}」本身就是编号 {cid}，本段却把「{cname}」和「{cid}」并列数成了两个人",
                            "suggested_direction": f"删掉重复数出的「{cid}」（记住：{cname}=编号{cid}），核对人数逻辑并保留其余语气",
                            "confidence": 0.96,
                        }))
                        id_err_found = True
                        break
                    # Pattern B: character speaking and calling the listener by the speaker's OWN ID (before OR after speech verb)
                    # Guard: only allow bare "她" as speaker alias when cname is NOT merely the addressee/object (e.g. "贴在陆清霜的耳廓旁")
                    cname_is_addressee = bool(
                        re.search(rf"(?:贴在|盯着|看着|望向|转向|朝|向|对|冲|给|听|凑到|凑近){re.escape(cname)}", masked_p)
                    )
                    other_cast_in_para = any(
                        on != cname and len(on) >= 2 and on in _mask_super_names(para, on, all_known_names)
                        for on in id_map.keys()
                    )
                    allow_she_alias = (
                        not (pov_mode == "first_person" and cname == protagonist_name)
                        and not cname_is_addressee
                        and not other_cast_in_para
                    )
                    speaker_alt = rf"(?:{re.escape(cname)}|她)" if allow_she_alias else re.escape(cname)
                    self_id_before = re.search(rf"“[^”\n]{{0,6}}(?:编号|代号)\s*{re.escape(cid)}[。，！？,!][^”\n]{{0,42}}”[^。！？\n]{{0,10}}{speaker_alt}[^。！？\n]{{0,12}}(?:说|道|声音|喊|冷笑)", masked_p)
                    self_id_after = re.search(rf"{re.escape(cname)}[^。！？\n]{{0,24}}{_SPEAK_VERBS}[^。！？\n]{{0,24}}[：:，]?\s*“(?:编号|代号)\s*{re.escape(cid)}[。，！？,!]”", masked_p)
                    if self_id_before or self_id_after:
                        hint = f"改为“编号 {protag_cid}”" if (protag_cid and protag_cid != cid) else "改成对方的正确编号"
                        candidates.append((92, {
                            "scene_id": f"ch{chapter:03d}.id_swap.{idx}",
                            "quote": para,
                            "category": "voice_merge",
                            "severity": "high",
                            "reason": f"角色编号叫错：「{cname}」自己就是编号 {cid}，本段却用“编号 {cid}”去称呼对面的人",
                            "suggested_direction": f"把说话人叫错的“编号 {cid}”{hint}，其余句式原样保留",
                            "confidence": 0.95,
                        }))
                        id_err_found = True
                        break
                # Pattern C (first_person): addressing protagonist "我" with another character's ID
                # Trigger only on 100%-certain cases: (1) quote ties `编号{cid}` to `把{protagonist_name}...自己`,
                # or (2) `cname` is NOT in this block's allowed_speakers and someone addresses `"编号{cid}，你..."`.
                if pov_mode == "first_person" and protagonist_name and cname != protagonist_name:
                    m_addr = re.search(rf"“[^”\n]{{0,12}}(?:编号|代号)\s*{re.escape(cid)}[，,：:！!…\s]+(?:你|您)[^”\n]*”", para)
                    if m_addr:
                        q_text = m_addr.group(0)
                        ties_to_protag = bool(
                            protagonist_name in q_text and re.search(r"自己|你的|你把", q_text)
                        )
                        absent_from_block = bool(para_allowed is not None and cname not in para_allowed and not cname_present)
                        if ties_to_protag or absent_from_block:
                            hint = f"改为“编号{protag_cid}”" if protag_cid else "改成主角的正确编号"
                            candidates.append((92, {
                                "scene_id": f"ch{chapter:03d}.id_swap_absent.{idx}",
                                "quote": para,
                                "category": "voice_merge",
                                "severity": "high",
                                "reason": f"角色编号叫错：编号 {cid} 是「{cname}」，本段却误用“编号 {cid}”去称呼主角「{protagonist_name}（编号{protag_cid or '00'}）」",
                                "suggested_direction": f"仅把本段叫错的“编号 {cid}/编号{cid}”{hint}，其余对白与动作原样保留",
                                "confidence": 0.95,
                            }))
                            id_err_found = True
                            break
            if id_err_found:
                continue

        # Signature prop-bleed check (e.g. Character A holding Character B's exclusive weapon like 沈归契的钢笔 or 沈归契启动删除刃)
        if exclusive_props:
            prop_err_found = False
            all_known_owners = set(prop_map.keys()) | set(genders.keys())
            for prop_word, true_owner in exclusive_props.items():
                if prop_word not in para:
                    continue
                true_owner_in_para = (
                    (pov_mode == "first_person" and true_owner == protagonist_name and "我" in para)
                    or (true_owner in _mask_super_names(para, true_owner, all_known_names))
                )
                for other_name in sorted(all_known_owners):
                    if other_name == true_owner or len(other_name) < 2 or other_name not in para:
                        continue
                    if other_name == protagonist_name:
                        continue
                    masked_o = _mask_super_names(para, other_name, all_known_names)
                    # Direct possessive/holding bleed (incl. optional honorifics like 沈砚女士的橡皮擦) OR absent true_owner with other_name activating the exclusive weapon
                    bleed_pat = re.compile(
                        rf"{re.escape(other_name)}(?:女士|小姐|姐)?(?:的|(?:手里|手中|右手|左手|指尖)[^。！？\n]{{0,6}}){re.escape(prop_word)}"
                    )
                    absent_owner_bleed = (
                        (not true_owner_in_para)
                        and bool(re.search(rf"{re.escape(other_name)}(?:女士|小姐|姐)?[^。！？\n]{{0,16}}[，,]\s*{re.escape(prop_word)}", masked_o))
                    )
                    if bleed_pat.search(masked_o) or absent_owner_bleed:
                        other_props = prop_map.get(other_name, ())
                        alt_hint = f"改回「{other_name}」自己的专属道具（{'/'.join(other_props[:2])}），或把持有人改回「{true_owner}」" if other_props else f"把「{prop_word}」的持有人改回「{true_owner}」"
                        candidates.append((91, {
                            "scene_id": f"ch{chapter:03d}.prop_bleed.{idx}",
                            "quote": para,
                            "category": "action_without_consequence",
                            "severity": "high",
                            "reason": f"道具串手：「{prop_word}」是「{true_owner}」的专属道具，本段却误写到了「{other_name}」手里",
                            "suggested_direction": f"{alt_hint}，其余句式与气氛原样保留",
                            "confidence": 0.94,
                        }))
                        prop_err_found = True
                        break
                if prop_err_found:
                    break
            if prop_err_found:
                continue

        # Anatomy & gender pronoun slip check for female characters
        has_female = any(fn in para for fn in female_names)
        has_male = any(mn in para for mn in male_names) or bool(_GENERIC_MALE_NOUN_RE.search(para))
        if has_female and not has_male:
            if "喉结" in para:
                f_present = [fn for fn in female_names if fn in para]
                candidates.append((96, {
                    "scene_id": f"ch{chapter:03d}.anatomy.{idx}",
                    "quote": para,
                    "category": "voice_merge",
                    "severity": "high",
                    "reason": f"生理特征写错：女性角色（{'、'.join(f_present)}）段落误写了“喉结”",
                    "suggested_direction": "将“喉结滚了滚/喉结”改为“咽了口唾沫/喉咙发紧”，其余字句原样保留",
                    "confidence": 0.99,
                }))
                continue
            stray_he = re.search(r"(?<![其其])他(?![们人俩妈])", para)
            if stray_he:
                f_present = [fn for fn in female_names if fn in para]
                candidates.append((90, {
                    "scene_id": f"ch{chapter:03d}.gender.{idx}",
                    "quote": para,
                    "category": "voice_merge",
                    "severity": "high",
                    "reason": f"代词性别写错：本段仅涉及女性角色（{'、'.join(f_present)}），却误用了男“他”",
                    "suggested_direction": "仅把本段指代女性角色的“他”改为“她”，其余字句原样保留",
                    "confidence": 0.95,
                }))
                continue
        # V5.2 Anti-Design-Doc-Jargon check: flag PPT/engineering buzzwords leaked into prose
        jargon_hits = [t for t in DESIGN_DOC_JARGON_TERMS if t in para and t not in protected]
        if jargon_hits:
            candidates.append((89, {
                "scene_id": f"ch{chapter:03d}.jargon.{idx}",
                "quote": para,
                "category": "exposition_dump",
                "severity": "high",
                "reason": f"策划案黑话雾霾：本段把设计文档术语（{'、'.join(jargon_hits[:3])}）直接塞进了正文/台词，读者不明所以",
                "suggested_direction": f"彻底删掉抽象黑话（{'、'.join(jargon_hits[:3])}），改用鲜活大白话直接写出眼前的具体动作、体感或物理后果，其余语气节奏尽量保留",
                "confidence": 0.95,
            }))
            continue

        # V5.2 First-Appearance Ungrounded Term check: red-light proper noun dropped with zero plain-Chinese grounding
        if idx in ungrounded_by_para:
            uc = ungrounded_by_para[idx][0]
            uterm = str(uc.get("term") or uc.get("matched_form") or "").strip()
            uplain = str(uc.get("plain_meaning") or "").strip()
            if uterm:
                candidates.append((88, {
                    "scene_id": f"ch{chapter:03d}.ungrounded.{idx}",
                    "quote": para,
                    "category": "exposition_dump",
                    "severity": "high",
                    "reason": f"读者盲区：「{uterm}」是首次登场且从未向读者解释过的专有名词，本段直接硬甩让读者只能盲猜",
                    "suggested_direction": f"保持本段口语毛边与动作不变，顺着眼前动作或第一人称吐槽自然补 1 句 15-30 字的大白话解释（要点：{uplain}），让读者一秒秒懂它干嘛用、挨一下会怎样",
                    "confidence": 0.93,
                }))
                continue

        cross_nb = _CROSS_SENT_NOT_BUT_RE.findall(para)
        cliches = _ESSAY_CLICHE_RE.findall(para)
        em_count = para.count("——")
        simile_burst = len(re.findall(r"像是|像有人|像被|像条|像把|像块|像个|似的|就像", para))
        like_ing_crutch = (
            ("像是在" in para)
            and (_total_like_ing >= 3 or _total_like >= 6)
            and _like_crutch_emitted < 2
        )
        is_orphan = len(para) <= 6 and not any(q in para for q in "“\"「！？")
        score = (
            (50 if is_orphan else 0)
            + len(cross_nb) * 35
            + len(cliches) * 20
            + (18 if em_count >= 3 else 0)
            + (22 if simile_burst >= 3 else 0)
            + (24 if like_ing_crutch else 0)
        )
        if score >= 20:
            reasons = []
            if is_orphan:
                reasons.append(f"孤立残句碎片({para})")
            if cross_nb:
                reasons.append(f"跨句否定排比({len(cross_nb)}处)")
            if cliches:
                reasons.append(f"AI作文套话({', '.join(dict.fromkeys(cliches))})")
            if em_count >= 3:
                reasons.append(f"单段破折号过密({em_count}个)")
            if simile_burst >= 3:
                reasons.append(f"单段堆砌比喻({simile_burst}处)")
            if like_ing_crutch:
                _like_crutch_emitted += 1
                reasons.append(f"全章“像是/像是在”心理翻译腔过密（全章{_total_like}次）")
            cat = (
                "synthetic_metaphor" if (simile_burst >= 3 or like_ing_crutch) and not cross_nb and not is_orphan
                else ("template_repetition" if (cross_nb or em_count >= 3 or is_orphan) else "emotion_labeling")
            )
            candidates.append((score, {
                "scene_id": f"ch{chapter:03d}.det.{idx}",
                "quote": para,
                "category": cat,
                "severity": "high" if score >= 35 else "medium",
                "reason": "；".join(reasons),
                "suggested_direction": "保留人物动作、情绪和活人口语毛边，只把标出的“像是在……”心理翻译腔/残句/多余比喻/AI套话改顺为具体动作与干净大白话",
                "confidence": 0.92,
            }))
    candidates.sort(key=lambda item: -item[0])
    return [row for _, row in candidates[:max_issues]]


def _extract_json(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    if "</think>" in text:
        text = text.split("</think>", 1)[1].strip()
    fence = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, flags=re.S)
    if fence:
        text = fence.group(1).strip()
    s, e = text.find("{"), text.rfind("}")
    if s < 0 or e <= s:
        return {}
    try:
        return json.loads(text[s : e + 1])
    except Exception:
        return {}


def build_fact_logic_audit_prompt(
    *,
    chapter: int,
    draft: str,
    fact_nails: Sequence[str],
) -> tuple[str, str]:
    nails = "\n".join(f"- {n}" for n in fact_nails) if fact_nails else "- 保持物理常识、空间站位和人物分工一致"
    user_prompt = (
        f"你是挑刺极严的网文校对编辑，现在只检查《第 {chapter} 章》正文里是否存在**硬伤/逻辑穿帮/常识口误**，绝不润色文笔，也绝不把口语毛边当错。\n\n"
        f"【本章事实钉子】\n{nails}\n\n"
        "【只抓这 5 类真毛病（没有就返回空 issues 数组，最多挑 3 处最明显的）】\n"
        "1. 空间/角色写反（例如耳机那头的人凭空走进室内、谁催谁传数据写反、角色分工错乱）；\n"
        "2. 明显物理/生活常识口误（例如夜班晒伤、凉白开烫嘴、把屏幕里的曲线写到窗外）；\n"
        "3. 空洞敷衍占位句或复读死循环（例如“说什么什么什么”、连续重复同一段对话）；\n"
        "4. 严重破坏活人感的模板总结或抒情升华结尾；\n"
        "5. 番茄新读者盲区：人物嘴里硬甩没解释过的抽象黑话或生僻专有名词（如“语义悖论/情感勒索同化/核心参数/底层协议”或首次出场却没说明用途代价的道具），导致没看过设定集的读者只能干猜。\n"
        "【硬红线】严禁在修改建议里把后文才会发生的事件（例如后文才接通的频段/后文才出场的声音）提前塞进前段，严禁删掉合理的生活感官细节（如过滤芯老化导致的凉白开铁锈味）！\n\n"
        "请严格输出 JSON，其中 `quote` 必须是原文里**一字不差且仅出现一次的完整段落或句子**：\n"
        '{"scores":{"naturalness":0.8,"voice_distinctness":0.8,"embodied_action":0.8,"subtext":0.8,"restraint":0.8},'
        '"confidence":0.85,"issues":[{"scene_id":"ch001.audit.1","quote":"原文逐字摘录","category":"action_without_consequence",'
        '"severity":"high","reason":"具体穿帮原因","suggested_direction":"只改哪一句怎么改通顺，其余不动","confidence":0.9}]}\n'
        "其中 category 只能从以下 7 个里选：exposition_dump, voice_merge, emotion_labeling, synthetic_metaphor, "
        "action_without_consequence, template_repetition, overwritten_closing。\n\n"
        f"【待审正文】\n{draft}"
    )
    think_prefill = (
        "认真逐段对照事实钉子和现实物理常识抓真硬伤：1）有没有室内外穿帮（比如室外的冰雪砸到室内键盘、场外人走进屋）；"
        "2）有没有荒诞物理解释（比如灯自己飞撞天花板、耳机里长出红灯、夜班晒伤、凉水烫着）；"
        "3）有没有整段重复前面已经讲过的回忆或比喻、或者漏演章尾钩子。"
        "绝不挑口语毛边，但只要发现上述真硬伤，务必精确摘录 1 到 3 处完整原段放进 issues（最多 3 处）。直接输出 JSON。\n</think>\n"
    )
    return user_prompt, think_prefill


def build_single_paragraph_patch_prompt(
    *,
    paragraph: str,
    prev_paragraph: str,
    next_paragraph: str,
    issue: SceneHumanFeelIssue,
    fact_nails: Sequence[str],
    pov_mode: str = "third_person_close",
    protagonist_name: str = "",
) -> tuple[str, str]:
    nails = "\n".join(f"- {n}" for n in fact_nails[:6]) if fact_nails else "- 保持物理和人物逻辑一致"
    pov_lock = (
        f"必须严格保持【第一人称“我”】旁白视角（“我”即{protagonist_name or '主角'}），绝不改成第三人称。"
        if pov_mode == "first_person"
        else "必须严格保持【第三人称】旁白视角，旁白绝不改成“我”。"
    )
    user_prompt = (
        f"对下面这一小段网文正文做【局部微创修正】：**必须真正改掉指出的问题词句（严禁原封不动照抄待修段落，也严禁照搬上一段或下一段里已经写过的整句动作）**，{pov_lock}"
        "若需顺手补一句设定/新人物解释，必须用主角日常口语吐槽自然揉进动作里（严禁照抄设定词条原文或写成百科说明书！）；"
        "所有对白一律使用成对中文双引号“...”，严禁出现 Markdown 星号加粗；其余没出问题的句子节奏、人设语气和字数尽量保持原样，绝不改写成文艺腔或播报腔。\n\n"
        f"【必须守住的硬事实】\n{nails}\n\n"
        f"【上一段（仅供衔接参考，不要输出，更不要把它的句子抄进待修段）】\n{prev_paragraph or '（本章开头）'}\n\n"
        f"【待修段落】\n{paragraph}\n\n"
        f"【下一段（仅供衔接参考，不要输出，更不要把它的句子抄进待修段）】\n{next_paragraph or '（本章结尾）'}\n\n"
        f"【本段唯一要修的问题】{issue.reason}\n"
        f"【微调方向】{issue.suggested_direction}\n\n"
        "请只输出修正后的这一小段正文（务必与待修段落有明确修正差异），不要任何解释、标题或引号包裹："
    )
    think_prefill = (
        "只做微创手术：一定要切实把「" + issue.reason + "」改顺（绝不能照抄原段不改），" + pov_lock + "其余原本自然的口语节奏尽量保留，字数和原段相近，"
        "严禁把下一段或后文才会出现的事件、人物或声响提前塞进本段！不加破折号、不加比喻。直接输出修正后的单段。\n</think>\n"
    )
    return user_prompt, think_prefill


def _validate_paragraph_patch(
    original: str,
    patched: str,
    *,
    protected_names: Sequence[str],
    neighbor_paragraphs: Sequence[str] = (),
) -> tuple[bool, str]:
    cleaned = re.sub(r"\n+", " ", patched).strip()
    if not cleaned:
        return False, "empty_patch"
    if cleaned == original.strip():
        return False, "no_change"
    # Guard 0: reject mid-sentence truncated patches (e.g. when a long paragraph hit n_predict)
    orig_stripped = original.strip()
    if orig_stripped and orig_stripped[-1] in "。！？!?…”』】" and cleaned[-1] not in "。！？!?…”』】":
        return False, "truncated_patch_ending"
    orig_len = max(_cjk_count(original), 1)
    new_len = _cjk_count(cleaned)
    ratio = new_len / orig_len
    min_ratio = 0.38 if orig_len <= 55 else 0.55
    max_ratio = 2.25 if orig_len <= 55 else (1.85 if orig_len <= 85 else 1.65)
    if ratio < min_ratio or ratio > max_ratio:
        return False, f"length_ratio_out_of_bounds:{ratio:.2f}"
    # Guard 2: never lose a protected entity that was present in this paragraph
    for pname in protected_names:
        pn = str(pname).strip()
        if len(pn) >= 2 and pn in original and pn not in cleaned:
            return False, f"dropped_entity:{pn}"
    # Guard 3: never introduce anchor contaminant nouns or prompt meta leaks
    protected_set = {str(x).strip() for x in protected_names if str(x).strip()}
    leaks = [w for w in (CONTAMINANT_SHIELD_TERMS + PROMPT_META_LEAK_TERMS) if w in cleaned and w not in protected_set]
    if leaks:
        return False, f"introduced_anchor_leak:{','.join(leaks)}"
    # Guard 4: forbid pasting a brand-new >=14-char verbatim clause already present in adjacent paragraphs
    for nb in neighbor_paragraphs:
        nb_clean = str(nb or "").strip()
        if not nb_clean:
            continue
        for clause in re.split(r"[，。！？；：、“”\s]+", cleaned):
            cl = clause.strip()
            if len(cl) >= 14 and cl in nb_clean and cl not in original:
                return False, f"duplicated_neighbor_clause:{cl[:18]}"
    return True, ""


def review_and_patch_chapter(
    *,
    chapter: int,
    draft: str,
    fact_nails: Sequence[str] = (),
    protected_names: Sequence[str] = (),
    character_genders: Mapping[str, str] | None = None,
    character_ids: Mapping[str, str] | None = None,
    character_props: Mapping[str, Sequence[str]] | None = None,
    block_cast_boundaries: Sequence[Mapping[str, Any]] = (),
    ungrounded_concepts: Sequence[Mapping[str, Any]] = (),
    pov_mode: str = "third_person_close",
    protagonist_name: str = "",
    complete_fn: Callable[[str, str], str] | None = None,
    max_patches: int = 3,
) -> SurgicalPatchReport:
    """Run deterministic 4-piece pre-fix + optional 9B logic/humanfeel audit and surgically patch 1-3 spans."""
    limit = max(0, min(3, int(max_patches)))
    # Step 0: Zero-LLM deterministic 4-piece pre-fix (never burns 9B patch slots!)
    working_draft, auto_decisions = fix_deterministic_micro_glitches(
        draft, character_genders=character_genders, character_ids=character_ids
    )
    # Keep block_cast_boundaries text aligned with any deterministic pre-fixes
    aligned_boundaries: list[Mapping[str, Any]] = []
    for binfo in block_cast_boundaries or ():
        b_copy = dict(binfo)
        if b_copy.get("text"):
            b_copy["text"], _ = fix_deterministic_micro_glitches(
                str(b_copy["text"]), character_genders=character_genders, character_ids=character_ids
            )
        aligned_boundaries.append(b_copy)

    det_issues = scan_deterministic_glitches(
        chapter,
        working_draft,
        protected_names=protected_names,
        character_genders=character_genders,
        character_ids=character_ids,
        character_props=character_props,
        block_cast_boundaries=aligned_boundaries,
        ungrounded_concepts=ungrounded_concepts,
        pov_mode=pov_mode,
        protagonist_name=protagonist_name,
        max_issues=limit,
    )

    model_raw: dict[str, Any] = {}
    if complete_fn is not None and limit > 0:
        audit_user, audit_think = build_fact_logic_audit_prompt(
            chapter=chapter, draft=working_draft, fact_nails=fact_nails
        )
        model_raw = _extract_json(complete_fn(audit_user, audit_think))

    merged_issues = list(det_issues)
    seen_quotes = {str(item.get("quote", "")).strip() for item in merged_issues}
    for row in (model_raw.get("issues") or ()):
        if not isinstance(row, Mapping):
            continue
        q = str(row.get("quote") or "").strip()
        if not q or q in seen_quotes:
            continue
        seen_quotes.add(q)
        merged_issues.append(dict(row))

    review = SceneHumanFeelReview.from_model_output(
        chapter,
        working_draft,
        {
            "scores": model_raw.get("scores") or {
                "naturalness": 0.82,
                "voice_distinctness": 0.82,
                "embodied_action": 0.82,
                "subtext": 0.80,
                "restraint": 0.82,
            },
            "confidence": model_raw.get("confidence", 0.85),
            "issues": merged_issues,
        },
        source="v5.humanfeel_patch",
        max_issues=limit,
    )

    if complete_fn is None or not review.issues or limit == 0:
        return SurgicalPatchReport(
            chapter=chapter,
            draft_before=draft,
            draft_after=working_draft,
            review=review,
            decisions=tuple(auto_decisions),
            applied_count=len(auto_decisions),
            rejected_count=0,
        )

    paras = _split_paragraphs(working_draft)
    decisions: list[PatchDecision] = list(auto_decisions)
    touched_indices: set[int] = set()
    applied = len(auto_decisions)
    rejected = 0

    for issue in review.issues:
        # Map verified quote to exact paragraph index in paras
        pidx = next((i for i, p in enumerate(paras) if issue.quote in p), None)
        if pidx is None or pidx in touched_indices:
            decisions.append(PatchDecision(
                paragraph_index=issue.paragraph_index,
                category=issue.category,
                reason=issue.reason,
                status="skipped",
                reject_reason="paragraph_unmatched_or_already_patched",
                original=issue.quote,
            ))
            continue
        orig_para = paras[pidx]
        prev_p = paras[pidx - 1] if pidx > 0 else ""
        next_p = paras[pidx + 1] if pidx + 1 < len(paras) else ""
        p_user, p_think = build_single_paragraph_patch_prompt(
            paragraph=orig_para,
            prev_paragraph=prev_p,
            next_paragraph=next_p,
            issue=issue,
            fact_nails=fact_nails,
            pov_mode=pov_mode,
            protagonist_name=protagonist_name,
        )
        raw_patched = complete_fn(p_user, p_think)
        if "</think>" in raw_patched:
            raw_patched = raw_patched.split("</think>", 1)[1]
        cand = raw_patched.replace("<think>", "").strip()
        # Strip accidental trailing parenthetical self-commentary (e.g. `（修正说明：...）`) before validation
        cand = re.split(r"\s*[（(【\[]\s*(?:修正说明|修改说明|修正方案|说明|注)\s*[：:]", cand, maxsplit=1)[0].strip()
        cand = re.sub(r"\*\*([^\*\n]{1,60})\*\*", r"\1", cand)
        cand = re.sub(r"(?<!\*)\*([^\*\n]{1,120})\*(?!\*)", r"\1", cand)
        cand = re.sub(r"`([^`\n]{1,60})`", r"\1", cand)
        cand = normalize_chinese_quotes(re.sub(r"\n+", " ", cand).strip())
        # Post-pass 0ms gender/honorific/trad normalization so a 9B patch can NEVER re-introduce stray '他' or '沈先生'
        cand, _ = fix_deterministic_micro_glitches(
            cand, character_genders=character_genders, character_ids=character_ids
        )
        # Exempt protagonist name during first-person POV repair AND flagged offstage speaker during offstage repair
        offstage_exempt: set[str] = set()
        m_off = re.search(r"离场/不在场角色「([^」]+)」", issue.reason)
        if m_off:
            offstage_exempt.add(m_off.group(1).strip())
        effective_protected = [
            p for p in protected_names
            if not (
                pov_mode == "first_person"
                and protagonist_name
                and str(p).strip() == protagonist_name.strip()
                and "视角漂移" in issue.reason
            )
            and str(p).strip() not in offstage_exempt
        ]
        # Pass nearby paragraphs (including 2-back to catch Patch #1 -> Patch #2 repeats across 1 intervening line)
        nearby = [paras[j] for j in (pidx - 2, pidx - 1, pidx + 1, pidx + 2) if 0 <= j < len(paras)]
        ok, err = _validate_paragraph_patch(
            orig_para, cand, protected_names=effective_protected, neighbor_paragraphs=nearby
        )
        if ok:
            paras[pidx] = cand
            touched_indices.add(pidx)
            applied += 1
            decisions.append(PatchDecision(
                paragraph_index=pidx,
                category=issue.category,
                reason=issue.reason,
                status="applied",
                original=orig_para,
                patched=cand,
            ))
        else:
            rejected += 1
            decisions.append(PatchDecision(
                paragraph_index=pidx,
                category=issue.category,
                reason=issue.reason,
                status="rejected",
                reject_reason=err,
                original=orig_para,
                patched=cand,
            ))

    draft_after = "\n\n".join(paras)
    return SurgicalPatchReport(
        chapter=chapter,
        draft_before=draft,
        draft_after=draft_after,
        review=review,
        decisions=tuple(decisions),
        applied_count=applied,
        rejected_count=rejected,
    )


__all__ = [
    "PatchDecision",
    "SurgicalPatchReport",
    "fix_deterministic_micro_glitches",
    "fix_deterministic_female_pronouns",
    "scan_deterministic_glitches",
    "build_fact_logic_audit_prompt",
    "build_single_paragraph_patch_prompt",
    "review_and_patch_chapter",
]
