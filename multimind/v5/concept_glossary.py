"""V5.2 Concept Glossary & First-Appearance Plain-Language Grounding Engine.

Solves the #1 reader-comprehension barrier in commercial AI web-fiction:
dropping proper nouns, special props, and abstract design-doc buzzwords
without ever showing or explaining in plain, visceral Chinese what they do,
what they look like, or what happens when you touch them.

Core invariants:
1. Track every world term / signature prop / rule in `v5_sidecar/concept_glossary.json`
   with a 1-sentence plain-Chinese `plain_meaning` and `explained_in_chapter` (None = RED/unexplained).
2. Cap brand-new unexplained terms per chapter to <= 2 (prefer 1) so readers are never
   buried under an encyclopedia dump.
3. Inject each chapter's RED-light term's plain meaning into AuthorMind & WriterMind
   `fact_nails` / `<think>` so the prose naturally grounds it via concrete action or a
   1-sentence lived-in aside (never textbook exposition).
4. Actively suppress abstract design-doc buzzwords (`语义悖论编辑`, `情感勒索同化`,
   `作者意志分层`, `逻辑闭环`, `存在性悖论`, `变量权重`, `冗余组件`, etc.) at decode
   time (Pink-Elephant Shield V2) AND in the surgical reader-blindspot auditor!
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import re
from typing import Any, Mapping, Sequence


# Abstract design-doc / engineering-PPT labels that characters must NEVER speak raw in novel prose.
# These belong in planning docs, NEVER inside a living human/character's mouth!
DESIGN_DOC_JARGON_TERMS: tuple[str, ...] = (
    "语义悖论编辑",
    "语义悖论",
    "情感勒索同化",
    "作者意志分层",
    "底层注释协议",
    "存在性悖论",
    "因果律悖论",
    "变量权重",
    "逻辑闭环",
    "物理常数",
    "冗余组件",
    "逆向工程",
    "自我认知修正补丁",
    "自我修正补丁",
    "世界法则补丁",
    "系统底层协议",
    "权限层级",
    "核心参数",
    "数据溢出",
    "算力过载",
    "生理参数",
    "参数校准",
    "情感同步校准协议",
    "组织相容性蛋白",
    "特征匹配度",
    "安全阈值",
    "触发紧急重置协议",
    "结构完整性",
    "应力集中区",
    "唤醒阈值",
    "逻辑锚点",
    "痛觉阈值",
    "权限链",
    "主权解释权",
    "超频记忆缺失",
    "底层协议",
    "应急协议",
    "规则具象",
    "自由舒展",
)

# Plain-Chinese grounding cues that indicate a first-appearing term was actually explained
# through concrete intuition, action-effect, or casual first-person aside (not dropped naked).
_GROUNDING_CUE_RE = re.compile(
    r"就是|说白了|简单说|意思是|相当于|专门用来|专门|用来|只要.{0,12}就|一.{1,4}就|"
    r"能把.{1,16}(?:抹|切|锁|擦|缝|删|改|冻|烧|吞|扯|拉|关|定|封)|"
    r"只要.{1,14}(?:碰|按|划|踩|喊|说|动)|"
    r"这玩意儿|那玩意儿|这东西|那东西|靠它|一旦.{1,12}就|代价是|副作用是|后果是|换句话说|所谓"
)


@dataclass(frozen=True)
class ConceptEntry:
    term: str
    plain_meaning: str
    category: str = "mechanic"  # prop | location | mechanic | faction
    first_seen_chapter: int | None = None
    explained_in_chapter: int | None = None
    aliases: tuple[str, ...] = ()

    @property
    def is_explained(self) -> bool:
        return self.explained_in_chapter is not None

    def all_surface_forms(self) -> tuple[str, ...]:
        forms = [self.term]
        for a in self.aliases:
            if a and a not in forms:
                forms.append(a)
        return tuple(forms)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "ConceptEntry":
        term = str(raw.get("term") or "").strip()
        if not term:
            raise ValueError("concept_term_required")
        plain = str(raw.get("plain_meaning") or "").strip() or f"必须用大白话演清「{term}」长什么样、碰一下会发生什么"
        cat = str(raw.get("category") or "mechanic").strip() or "mechanic"
        fsc = raw.get("first_seen_chapter")
        eic = raw.get("explained_in_chapter")
        aliases = tuple(dict.fromkeys(str(x).strip() for x in (raw.get("aliases") or ()) if str(x).strip()))
        return cls(
            term=term,
            plain_meaning=plain,
            category=cat,
            first_seen_chapter=int(fsc) if fsc is not None else None,
            explained_in_chapter=int(eic) if eic is not None else None,
            aliases=aliases,
        )


def _split_clean_clauses(text: str) -> list[str]:
    return [c.strip() for c in re.split(r"[。！？；;\n]+", text or "") if c.strip()]


def seed_concepts_from_book_config(
    *,
    cast_cards: Sequence[str] = (),
    world_axioms: Sequence[str] = (),
    premise: str = "",
) -> list[ConceptEntry]:
    """Deterministically extract core setting nouns/props/locations and clean plain meanings from config."""
    out: dict[str, ConceptEntry] = {}

    def _add(term: str, meaning: str, category: str, aliases: Sequence[str] = ()) -> None:
        t = term.strip("「」『』《》“”\"' ")
        if len(t) < 2 or len(t) > 12 or t in DESIGN_DOC_JARGON_TERMS:
            return
        if t not in out:
            out[t] = ConceptEntry(
                term=t,
                plain_meaning=meaning.strip(),
                category=category,
                aliases=tuple(dict.fromkeys(a for a in aliases if a and a != t)),
            )

    # 0) Seed non-protagonist characters from cast_cards so every newly entering character
    #    gets a crisp 1-2 sentence plain-Chinese introduction (appearance + relationship/role) on FIRST appearance!
    for raw_card in (cast_cards or ()):
        s = str(raw_card or "").strip()
        if not s:
            continue
        # Skip first-person protagonist self-card (she introduces herself through opening orientation)
        if re.search(r"主角即“我”|第一人称|主角（即我）", s):
            continue
        name = re.split(r"[（(：:]", s, maxsplit=1)[0].strip()
        if len(name) < 2 or len(name) > 8:
            continue
        # Strip technical gender/meta tags and keep crisp appearance + identity + relationship summary
        summary = s[len(name):].strip("（(：: ")
        summary = summary.replace("，女性）", "）").replace("，男性）", "）").replace("女性：", "").replace("男性：", "")
        summary = re.sub(r"[）)]\s*[：:]", "，", summary).strip("）) ")[:78]
        if summary:
            _add(name, summary, "character")

    # 1) Extract explicitly quoted proper nouns 「X」 or 《X》 alongside their explanatory clause
    all_blobs = list(cast_cards or ()) + list(world_axioms or ()) + ([premise] if premise else [])
    for blob in all_blobs:
        for clause in _split_clean_clauses(str(blob)):
            for m in re.finditer(r"[「『]([^」』]{2,10})[」』]", clause):
                term = m.group(1).strip()
                # Skip design-doc buzzwords and pure titles
                if term in DESIGN_DOC_JARGON_TERMS or term in {"我", "她", "他"}:
                    continue
                meaning = clause[:68]
                _add(term, meaning, "prop" if any(k in clause for k in ("手持", "拎着", "拿着", "扣着", "操", "刀", "刃", "笔", "擦", "锁", "线", "板", "铃", "钟", "票", "印")) else "mechanic")

    # 2) Extract signature cast props from cast cards with plain owner + effect summary
    prop_patterns: tuple[tuple[str, str, tuple[str, ...]], ...] = (
        ("红批删改刃", "能直接把角色或台词从当前故事里划掉抹除的猩红刀刃", ("删改刃", "删除刃")),
        ("红批锁链", "扣在失权者手腕上、专封权限还会拉满痛觉的红光镣铐", ()),
        ("雪白契约丝线", "一旦缠上活体就能强行定下规矩、违约就勒紧绞杀的白丝", ("契约丝线",)),
        ("混沌废线", "扯断正常因果、把周围物件拧成怪诞乱码的黑羽细线", ()),
        ("黑玻璃板", "一照就能判真话假话、说谎就当场扣掉核心权限的裁决板", ()),
        ("长柄钢笔", "笔尖滴落黑墨、落笔就能把地形或记忆涂白抹掉的清道夫钢笔", ("滴墨钢笔",)),
        ("橡皮擦·初稿", "一按下去就能把真实物体和人擦回空白草稿纸的白色橡皮", ("橡皮擦",)),
        ("删改笔", "写下什么就能临时篡改眼前现实的违规工具，写错会反噬自己", ()),
        ("痛觉项圈", "限制越界行动、只要说谎或违规就会当场通电刺痛的项圈", ()),
        ("记忆典当票", "用一段真实记忆换取一次临时规则漏洞的纸质票据", ("典当票",)),
        ("回滚怀表", "按一下把局部时间往回拨几秒、代价是消耗使用者记忆的旧怀表", ("怀表",)),
    )
    joined_cards = "\n".join(str(c) for c in (cast_cards or ()))
    for pterm, default_plain, aliases in prop_patterns:
        if pterm in joined_cards or any(a in joined_cards for a in aliases):
            # Prefer exact card sentence if informative, else crisp built-in plain explanation
            _add(pterm, default_plain, "prop", aliases=aliases)

    return list(out.values())


class ConceptGlossary:
    """Persistent book-level tracker of which setting terms the reader has ALREADY had explained."""

    def __init__(self, entries: Sequence[ConceptEntry] = ()) -> None:
        self._entries: dict[str, ConceptEntry] = {}
        for e in entries:
            self._entries[e.term] = e

    @property
    def entries(self) -> tuple[ConceptEntry, ...]:
        return tuple(self._entries.values())

    def get(self, term: str) -> ConceptEntry | None:
        if term in self._entries:
            return self._entries[term]
        for e in self._entries.values():
            if term in e.aliases:
                return e
        return None

    def upsert(self, entry: ConceptEntry) -> None:
        existing = self.get(entry.term)
        if existing is None:
            self._entries[entry.term] = entry
        else:
            # Preserve explained status once grounded!
            self._entries[existing.term] = ConceptEntry(
                term=existing.term,
                plain_meaning=entry.plain_meaning or existing.plain_meaning,
                category=entry.category or existing.category,
                first_seen_chapter=existing.first_seen_chapter if existing.first_seen_chapter is not None else entry.first_seen_chapter,
                explained_in_chapter=existing.explained_in_chapter if existing.explained_in_chapter is not None else entry.explained_in_chapter,
                aliases=tuple(dict.fromkeys(list(existing.aliases) + list(entry.aliases))),
            )

    def ensure_seeded(
        self,
        *,
        cast_cards: Sequence[str] = (),
        world_axioms: Sequence[str] = (),
        premise: str = "",
    ) -> None:
        for e in seed_concepts_from_book_config(cast_cards=cast_cards, world_axioms=world_axioms, premise=premise):
            if self.get(e.term) is None:
                self._entries[e.term] = e

    def select_chapter_grounding_brief(
        self,
        *,
        chapter: int,
        seed_text: str = "",
        active_cast_cards: Sequence[str] = (),
        max_new_terms: int = 2,
    ) -> dict[str, Any]:
        """Partition glossary into already-explained (green), must-ground-now (red <=2), and deferred."""
        context_blob = f"{seed_text}\n" + "\n".join(str(c) for c in (active_cast_cards or ()))
        explained: list[ConceptEntry] = []
        must_ground: list[ConceptEntry] = []
        deferred: list[ConceptEntry] = []

        # Score unexplained terms separately for characters (must introduce on first entrance!) vs props/locations
        unexplained_chars: list[tuple[int, ConceptEntry]] = []
        unexplained_other: list[tuple[int, ConceptEntry]] = []
        active_card_names = {
            re.split(r"[（(：:]", str(c), maxsplit=1)[0].strip()
            for c in (active_cast_cards or ())
            if str(c).strip()
        }
        for e in self._entries.values():
            if e.is_explained:
                explained.append(e)
                continue
            in_seed = any(form in seed_text for form in e.all_surface_forms())
            in_cast = any(form in context_blob for form in e.all_surface_forms())
            if e.category == "character":
                if e.term in active_card_names or in_seed:
                    unexplained_chars.append((2 if e.term in active_card_names else 1, e))
                else:
                    deferred.append(e)
            elif in_seed:
                unexplained_other.append((2, e))
            elif in_cast:
                unexplained_other.append((1, e))
            else:
                deferred.append(e)

        unexplained_chars.sort(key=lambda x: -x[0])
        unexplained_other.sort(key=lambda x: -x[0])
        must_ground_chars: list[ConceptEntry] = []
        for idx, (_, e) in enumerate(unexplained_chars):
            if idx < 2:
                must_ground_chars.append(e)
            else:
                deferred.append(e)
        cap = max(1, min(2, int(max_new_terms)))
        for idx, (_, e) in enumerate(unexplained_other):
            if idx < cap:
                must_ground.append(e)
            else:
                deferred.append(e)

        return {
            "chapter": int(chapter),
            "already_explained": tuple(explained),
            "must_ground": tuple(must_ground),
            "must_ground_characters": tuple(must_ground_chars),
            "deferred": tuple(deferred),
        }

    def format_prompt_directive(self, brief: Mapping[str, Any]) -> str:
        """Render a crisp Chinese grounding directive for AuthorMind & WriterMind."""
        lines: list[str] = [
            "【V5.4 读者零前提认知铁律（彻底根治“专有名词瞎猜”与“新人物像从半截冒出来”！）】",
            "1. 严禁把策划案黑话塞进人物嘴里（禁用：语义悖论编辑、情感勒索同化、作者意志分层、逻辑闭环、存在性悖论、变量权重、核心参数、物理常数、冗余组件、逆向工程、底层注释协议等），所有规则机制一律说人话！",
            "2. 凡是读者第一次见的**新人物**，她推门/出场那两段必须顺着动作或“我”的吐槽用 1–2 句白开水立住“一眼外形＋以前和我的关系/现在身份”，绝不跳过介绍直接像老熟人一样开吵，严格只用本场人物卡里的名字与编号，绝不凭空编造名单外的陌生数字编号！",
            "3. 本章最多只允许首次落地 1–2 个专有名词/道具；首次出场那一段必须用 1–2 句大白话演清“它长啥样、干嘛用的、挨一下/用一次会怎样”，绝不假装读者已经看过设定集！",
        ]
        must_ground: Sequence[ConceptEntry] = brief.get("must_ground") or ()
        mg_chars: Sequence[ConceptEntry] = brief.get("must_ground_characters") or ()
        if mg_chars:
            lines.append("【本章首次登场必须自然立住的新人物（绝不跳过介绍！）】")
            for e in mg_chars:
                lines.append(f"- 「{e.term}」→ 首次登场白开水立人设要点：{e.plain_meaning}")
        if must_ground:
            lines.append("【本章必须用大白话首次演清的红灯名词（未向读者解释过！）】")
            for e in must_ground:
                lines.append(f"- 「{e.term}」→ 大白话落地要点：{e.plain_meaning}")
        already: Sequence[ConceptEntry] = brief.get("already_explained") or ()
        if already:
            lines.append(
                "【前文已向读者解释过的绿灯名词（可直接自然使用，不必重复科普）】： "
                + "、".join(f"{e.term}(第{e.explained_in_chapter}章)" for e in already[:12])
            )
        deferred: Sequence[ConceptEntry] = brief.get("deferred") or ()
        if deferred:
            lines.append(
                "【本章暂缓科普词（若顺带提到，直接用大白话描述其效果，不要光甩生僻词名）】： "
                + "、".join(e.term for e in deferred[:8])
            )
        return "\n".join(lines)

    def check_draft_grounding(
        self,
        *,
        chapter: int,
        draft: str,
        target_entries: Sequence[ConceptEntry] | None = None,
    ) -> dict[str, Any]:
        """Inspect whether every unexplained glossary term appearing in `draft` was actually grounded in plain Chinese."""
        entries_to_check = list(target_entries) if target_entries is not None else [
            e for e in self._entries.values() if not e.is_explained
        ]
        grounded_now: list[ConceptEntry] = []
        ungrounded_in_draft: list[dict[str, Any]] = []

        paras = [p.strip() for p in re.split(r"\n\s*\n+", (draft or "").strip()) if p.strip()]
        for e in entries_to_check:
            if e.is_explained:
                continue
            forms = e.all_surface_forms()
            hit_pidx: int | None = None
            hit_form = e.term
            for i, p in enumerate(paras):
                for f in forms:
                    if f in p:
                        hit_pidx = i
                        hit_form = f
                        break
                if hit_pidx is not None:
                    break
            if hit_pidx is None:
                continue  # Term did not appear in this chapter at all

            # Inspect around THIS specific term's first 2 occurrences (or first 3 for characters, who may be named briefly before physically entering!)
            meaning_cjk = re.findall(r"[\u4e00-\u9fff]{2,}", re.sub(re.escape(e.term), "", e.plain_meaning))
            occ_cap = 3 if e.category == "character" else 2
            occ_indices: list[int] = []
            for i, p in enumerate(paras):
                if any(f in p for f in forms):
                    occ_indices.append(i)
                    if len(occ_indices) >= occ_cap:
                        break
            is_grounded = False
            for oidx in occ_indices:
                op = paras[oidx]
                of = next((f for f in forms if f in op), hit_form)
                pos = op.find(of)
                local_span = op[max(0, pos - 20) : min(len(op), pos + len(of) + 40)]
                # Gather up to ~180 chars following mention (and 1 preceding para for characters whose visual entrance precedes their name!)
                pre_ctx = (paras[oidx - 1] + "\n") if (e.category == "character" and oidx > 0) else ""
                follow = pre_ctx + op[max(0, pos - 20) :]
                k = oidx + 1
                while k < len(paras) and len(follow) < 240:
                    follow += "\n" + paras[k]
                    k += 1
                meaning_hits = sum(
                    1 for tok in meaning_cjk if any(tok[j : j + 2] in follow for j in range(len(tok) - 1))
                )
                has_local_cue = bool(_GROUNDING_CUE_RE.search(local_span))
                if meaning_hits >= 2 or (has_local_cue and meaning_hits >= 1):
                    is_grounded = True
                    break
            if is_grounded:
                grounded_now.append(e)
            else:
                ungrounded_in_draft.append({
                    "term": e.term,
                    "matched_form": hit_form,
                    "plain_meaning": e.plain_meaning,
                    "paragraph_index": hit_pidx,
                    "paragraph": paras[hit_pidx],
                })

        return {
            "chapter": int(chapter),
            "grounded_now": grounded_now,
            "ungrounded_in_draft": ungrounded_in_draft,
        }

    def record_chapter_result(
        self,
        *,
        chapter: int,
        draft: str,
        newly_registered: Sequence[ConceptEntry] = (),
    ) -> dict[str, Any]:
        """Update first_seen_chapter / explained_in_chapter based on the finalized chapter draft."""
        for e in newly_registered:
            self.upsert(e)
        # First update first_seen_chapter for any term appearing in draft
        for e in list(self._entries.values()):
            if e.first_seen_chapter is None and any(f in draft for f in e.all_surface_forms()):
                self._entries[e.term] = ConceptEntry(
                    term=e.term,
                    plain_meaning=e.plain_meaning,
                    category=e.category,
                    first_seen_chapter=int(chapter),
                    explained_in_chapter=e.explained_in_chapter,
                    aliases=e.aliases,
                )
        chk = self.check_draft_grounding(chapter=chapter, draft=draft)
        for e in chk["grounded_now"]:
            cur = self._entries[e.term]
            self._entries[e.term] = ConceptEntry(
                term=cur.term,
                plain_meaning=cur.plain_meaning,
                category=cur.category,
                first_seen_chapter=cur.first_seen_chapter if cur.first_seen_chapter is not None else int(chapter),
                explained_in_chapter=int(chapter),
                aliases=cur.aliases,
            )
        return chk

    def to_dict(self) -> dict[str, Any]:
        entries = list(self._entries.values())
        return {
            "total": len(entries),
            "explained_count": sum(1 for e in entries if e.is_explained),
            "unexplained_count": sum(1 for e in entries if not e.is_explained),
            "entries": [e.to_dict() for e in entries],
        }

    @classmethod
    def from_dict(cls, raw: Mapping[str, Any] | None) -> "ConceptGlossary":
        if not isinstance(raw, Mapping):
            return cls()
        rows = raw.get("entries") or ()
        return cls([ConceptEntry.from_mapping(r) for r in rows if isinstance(r, Mapping)])


def scan_design_doc_jargon(draft: str, *, protected_names: Sequence[str] = ()) -> list[dict[str, Any]]:
    """Find abstract design-doc/PPT buzzwords leaked into chapter prose."""
    protected = {str(x).strip() for x in protected_names if str(x).strip()}
    paras = [p.strip() for p in re.split(r"\n\s*\n+", (draft or "").strip()) if p.strip()]
    hits: list[dict[str, Any]] = []
    for idx, para in enumerate(paras):
        found = [t for t in DESIGN_DOC_JARGON_TERMS if t in para and t not in protected]
        if found:
            hits.append({
                "paragraph_index": idx,
                "paragraph": para,
                "terms": found,
            })
    return hits


__all__ = [
    "DESIGN_DOC_JARGON_TERMS",
    "ConceptEntry",
    "ConceptGlossary",
    "seed_concepts_from_book_config",
    "scan_design_doc_jargon",
]
