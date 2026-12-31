"""V5.8 Irreversible Relationship & Emotional Arc Ledger.

Cures the longitudinal emotional plateau observed across 101-chapter production runs
(68% anxious_drift + 32% banter_friction, 97% door_kick_in hooks, flat trust curve)
by persistently tracking per-pair relationship states, unresolved knots, and
irreversible emotional milestones — and issuing concrete chapter-level emotional
wave directives to ``DramaticAuthorMind`` and ``CoTRelayWriter``.

Pure Python standard library; zero extra model calls on the hot path.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
from typing import Any, Mapping, Sequence


RELATIONSHIP_STAGES: tuple[str, ...] = (
    "guarded_friction",      # 防备试探 / 嘴炮拉扯
    "cracked_armor",         # 防线出现裂缝 / 偶露关心
    "unspoken_debt",         # 暗藏亏欠 / 彼此护短但不说破
    "unmasked_bond",         # 彻底卸防交底 / 不可逆托付
    "ride_or_die",           # 生死绑定 / 并肩反杀
)

EMOTIONAL_SPECTRUM_PATTERNS: dict[str, re.Pattern[str]] = {
    "snark": re.compile(r"嘴硬|装无辜|甩锅|吐槽|算了|行吧|反正|缺德|倒霉|扯皮|翻白眼|笑话|懒得|混账|胡扯"),
    "dread": re.compile(r"发毛|后背发凉|冷汗|发紧|发沉|不敢|心虚|害怕|怕了|发抖|发冷|窒息|发麻|僵住"),
    "vulnerability": re.compile(
        r"委屈|难过|眼眶|鼻酸|发酸|哽咽|心疼|亏欠|对不起|愧疚|孤独|舍不得|软下来|发涩|眼红|发红|颤声|声音发哑|别哭|发抖|嗓子哑"
    ),
    "warmth": re.compile(
        r"护着|挡在|信任|相信|靠着|松了口气|暖|笑得真|没躲|放轻|替她|替他|拉住|握住|抱|接住|掌心|贴着|不走了|我在|别怕|陪着|留着|一起扛|不准再一个人"
    ),
    "raw_outburst": re.compile(
        r"气得|烦死了|闭嘴|滚|凭什么|受够了|疯了|胡说|放屁|混蛋|要命|真够|疼死|笨死|傻|欠揍|气笑|砸|摔"
    ),
}


def make_pair_key(char_a: str, char_b: str) -> str:
    a, b = str(char_a or "").strip(), str(char_b or "").strip()
    return "__".join(sorted([a, b]))


@dataclass
class RelationshipBond:
    """Persistent directional emotional state between two core characters."""

    pair_key: str
    char_a: str
    char_b: str
    trust: int = 25          # 0..100 (monotonically floored after irreversible milestones!)
    tension: int = 60        # 0..100 (dramatic friction / unspoken pull)
    stage: str = "guarded_friction"
    unresolved_knot: str = ""
    last_breakthrough_chapter: int = 0
    milestones: list[str] = field(default_factory=list)

    def advance_stage(self) -> None:
        if self.trust >= 85:
            self.stage = "ride_or_die"
        elif self.trust >= 68:
            self.stage = "unmasked_bond"
        elif self.trust >= 50:
            self.stage = "unspoken_debt"
        elif self.trust >= 35:
            self.stage = "cracked_armor"
        else:
            self.stage = "guarded_friction"

    def record_breakthrough(
        self,
        *,
        chapter: int,
        summary: str,
        trust_delta: int = 16,
        tension_delta: int = -8,
        new_knot: str = "",
    ) -> None:
        self.trust = max(0, min(100, self.trust + int(trust_delta)))
        self.tension = max(10, min(100, self.tension + int(tension_delta)))
        self.last_breakthrough_chapter = max(self.last_breakthrough_chapter, int(chapter))
        clean_sum = str(summary or "").strip()
        if clean_sum:
            tag = f"第{chapter}章：{clean_sum}"
            if tag not in self.milestones:
                self.milestones.append(tag)
        if new_knot.strip():
            self.unresolved_knot = new_knot.strip()
        self.advance_stage()

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "RelationshipBond":
        a = str(raw.get("char_a") or "").strip()
        b = str(raw.get("char_b") or "").strip()
        pk = str(raw.get("pair_key") or make_pair_key(a, b))
        stage = str(raw.get("stage") or "guarded_friction").strip()
        if stage not in RELATIONSHIP_STAGES:
            stage = "guarded_friction"
        return cls(
            pair_key=pk,
            char_a=a,
            char_b=b,
            trust=max(0, min(100, int(raw.get("trust", 25)))),
            tension=max(0, min(100, int(raw.get("tension", 60)))),
            stage=stage,
            unresolved_knot=str(raw.get("unresolved_knot") or "").strip(),
            last_breakthrough_chapter=int(raw.get("last_breakthrough_chapter", 0)),
            milestones=[str(x).strip() for x in (raw.get("milestones") or ()) if str(x).strip()],
        )


@dataclass(frozen=True)
class EmotionalBeatDirective:
    """Chapter-level emotional pacing directive fed into DramaticAuthorMind & CoTRelayWriter."""

    chapter: int
    requires_emotional_peak: bool
    recommended_hook_type: str
    recommended_registers: tuple[str, ...]
    focus_pair_key: str
    forbid_alarm_interruption_in_climax: bool
    author_prompt_note: str
    writer_emotion_note: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def audit_chapter_emotion(text: str) -> dict[str, Any]:
    """Deterministic emotional telemetry across 5 raw-human axes (zero LLM cost)."""
    raw = str(text or "")
    counts = {k: len(rx.findall(raw)) for k, rx in EMOTIONAL_SPECTRUM_PATTERNS.items()}
    chars = max(len(re.sub(r"\s+", "", raw)), 1)
    scale = chars / 1000.0
    depth_score = counts["vulnerability"] * 2 + counts["warmth"] * 2 + counts["raw_outburst"]
    is_emotionally_flat = (counts["vulnerability"] + counts["warmth"] <= 1) and (counts["snark"] + counts["dread"] >= 3)
    return {
        "counts": counts,
        "depth_per_1k": round(depth_score / scale, 2),
        "vuln_plus_warmth": counts["vulnerability"] + counts["warmth"],
        "is_emotionally_flat": is_emotionally_flat,
    }


class EmotionalArcLedger:
    """Tracks irreversible relationship progression and enforces emotional variety across long serials."""

    def __init__(
        self,
        *,
        protagonist: str = "",
        bonds: Mapping[str, RelationshipBond] | None = None,
        recent_hooks: Sequence[str] = (),
        recent_registers: Sequence[str] = (),
        last_emotional_peak_chapter: int = 0,
        peak_cadence_chapters: int = 4,
    ) -> None:
        self.protagonist = str(protagonist or "").strip()
        self.bonds: dict[str, RelationshipBond] = dict(bonds or {})
        self.recent_hooks: list[str] = [str(x) for x in recent_hooks][-12:]
        self.recent_registers: list[str] = [str(x) for x in recent_registers][-24:]
        self.last_emotional_peak_chapter: int = int(last_emotional_peak_chapter)
        self.peak_cadence_chapters: int = max(2, int(peak_cadence_chapters))

    def ensure_seeded_from_cast(
        self,
        *,
        protagonist: str,
        cast_cards: Sequence[str],
        initial_knots: Mapping[str, str] | None = None,
    ) -> None:
        protag = str(protagonist or "").strip()
        if protag:
            self.protagonist = protag
        knots = dict(initial_knots or {})
        for card in cast_cards or ():
            cname = re.split(r"[（(：:]", str(card or ""), maxsplit=1)[0].strip()
            if not cname or cname == self.protagonist:
                continue
            pk = make_pair_key(self.protagonist, cname)
            if pk not in self.bonds:
                knot = knots.get(cname, "") or f"{cname}与{self.protagonist}之间尚未摊开的旧账与真实在意"
                self.bonds[pk] = RelationshipBond(
                    pair_key=pk,
                    char_a=self.protagonist,
                    char_b=cname,
                    trust=25,
                    tension=60,
                    stage="guarded_friction",
                    unresolved_knot=knot,
                )

    def get_bond(self, char_a: str, char_b: str) -> RelationshipBond | None:
        return self.bonds.get(make_pair_key(char_a, char_b))

    def upsert_bond(self, bond: RelationshipBond) -> None:
        self.bonds[bond.pair_key] = bond

    def _classify_bond_role(self, bond: RelationshipBond) -> str:
        """Classify bond as 'intimate_partner' vs 'elder_or_child' so intimacy never misfires onto elders/children!"""
        blob = f"{bond.char_b} {bond.unresolved_knot} {' '.join(bond.milestones[-2:])}"
        if any(kw in blob for kw in ("小女孩", "孩子", "9岁", "8岁", "7岁", "幼童", "儿童")):
            return "child"
        if any(kw in blob for kw in ("父辈", "长辈", "老机械师", "老工头", "老恩人", "大叔", "大伯", "老头", "60岁", "52岁", "50岁", "老人")) or bond.char_b.startswith("老") or bond.char_b.endswith("伯"):
            return "elder"
        return "intimate_partner"

    def _build_intimacy_boundary_lock(self, active_cast: Sequence[str] = ()) -> str:
        """Build an explicit hard boundary locking romantic/intimate gestures strictly to the core partner pair."""
        if not self.bonds:
            return ""
        partners: list[RelationshipBond] = []
        non_romantic: list[str] = []
        for b in self.bonds.values():
            role = self._classify_bond_role(b)
            if role in ("elder", "child"):
                if b.char_b not in non_romantic:
                    non_romantic.append(b.char_b)
            else:
                partners.append(b)
        if not partners:
            return ""
        partners.sort(key=lambda b: (-b.trust, -len(b.milestones)))
        primary = partners[0]
        # Also include any non-partner cast in active_cast whose name signals elder/child (e.g. 陈伯/老赵)
        for nm in active_cast or ():
            s = str(nm or "").strip()
            if s and s not in (primary.char_a, primary.char_b) and s not in non_romantic:
                if s.startswith("老") or s.endswith("伯") or s.startswith("小"):
                    non_romantic.append(s)
        non_rom_str = "、".join(non_romantic[:6]) if non_romantic else "其他长辈/普通配角"
        return (
            f"【情感与亲密对象死锁（绝不写串暧昧对象！）】所有暧昧、贴贴、拥抱、搂腰、埋肩窝、捂手贴脸等亲密肢体互动，"
            f"严格只允许发生在核心情感对象「{primary.char_a} ↔ {primary.char_b}」之间！"
            f"与长辈/老工友/小孩（{non_rom_str}）之间只写朴素袍泽情、长辈护短或并肩托付，"
            f"严禁出现主角或核心搭档与{non_rom_str}互相搂抱、埋肩窝、亲密依偎等错位动作！"
        )

    def _pick_focus_bond(self, active_cast: Sequence[str] = ()) -> RelationshipBond | None:
        if not self.bonds:
            return None
        active_set = {str(x).strip() for x in active_cast if str(x).strip()}
        cands = list(self.bonds.values())
        if active_set:
            in_scene = [b for b in cands if b.char_a in active_set and b.char_b in active_set]
            if in_scene:
                cands = in_scene
        # Prefer intimate_partner bonds over elder/child bonds when picking the chapter's emotional peak pair
        partner_cands = [b for b in cands if self._classify_bond_role(b) == "intimate_partner"]
        if partner_cands:
            cands = partner_cands
        # Prioritize the pair that waited longest since its last emotional breakthrough
        cands.sort(key=lambda b: (b.last_breakthrough_chapter, -b.tension, b.trust))
        return cands[0]

    def directive_for_chapter(
        self,
        chapter: int,
        *,
        active_cast: Sequence[str] = (),
        force_emotional_peak: bool = False,
    ) -> EmotionalBeatDirective:
        ch = int(chapter)
        gap = ch - self.last_emotional_peak_chapter
        door_streak = 0
        for h in reversed(self.recent_hooks):
            if h == "door_kick_in":
                door_streak += 1
            else:
                break

        needs_peak = force_emotional_peak or gap >= self.peak_cadence_chapters or door_streak >= 3
        focus = self._pick_focus_bond(active_cast)
        focus_pk = focus.pair_key if focus else ""

        # Build irreversible state summary for all active/known bonds so Ch 100 NEVER regresses to Ch 1!
        bond_lines: list[str] = []
        stage_cn = {
            "guarded_friction": "防备拉扯",
            "cracked_armor": "防线松动",
            "unspoken_debt": "暗藏亏欠/互护",
            "unmasked_bond": "已卸防交心（不可逆，绝不退回生分客套！）",
            "ride_or_die": "生死绑定（不可逆，直接站同一边！）",
        }
        for b in list(self.bonds.values())[:5]:
            ms_tail = f"｜已发生不可逆节点：{b.milestones[-1]}" if b.milestones else ""
            knot_s = f"｜未解心结：{b.unresolved_knot}" if b.unresolved_knot else ""
            bond_lines.append(
                f"- {b.char_a} ↔ {b.char_b}：阶段【{stage_cn.get(b.stage, b.stage)}】(信任{b.trust}/100){knot_s}{ms_tail}"
            )
        bonds_block = "\n".join(bond_lines) if bond_lines else "- 暂无记录"
        intimacy_lock = self._build_intimacy_boundary_lock(active_cast)

        if needs_peak:
            focus_desc = (
                f"「{focus.char_a} ↔ {focus.char_b}」（当前心结：{focus.unresolved_knot}）"
                if focus else "主角与本场核心搭档"
            )
            rec_hook = "emotional_bomb" if (focus and focus.trust < 65) else "relational_shift"
            rec_regs = ("banter_friction", "undercurrent_chill", "unmasked_warmth")
            author_note = (
                "【V5.8 情感账本强约束｜本章必须打出一次真情裂口，严禁全章只写警报与扯皮！】\n"
                f"1. 当前人物不可逆关系底账（绝不可倒退回生分试探或互称“您”）：\n{bonds_block}\n"
                f"2. 本章焦点关系：{focus_desc}。已连续 {max(gap, door_streak)} 章未触发情感跃迁，本章收尾钩子优先设为 `{rec_hook}`，"
                "严禁在最后情感高潮拍用“突然响起异常警报/陌生人踢门”粗暴打断对话！\n"
                "3. 三拍情感波浪建议：`拍1 嘴炮/常规拉扯 (banter_friction)` → `拍2 旧伤/私心沉底 (undercurrent_chill)` → "
                "`拍3 嘴硬破防或笨拙护短 (unmasked_warmth / quiet_heartbreak)`，让角色实打实往前走一步并留下不可逆的情感变化。"
                + (f"\n4. {intimacy_lock}" if intimacy_lock else "")
            )
            writer_note = (
                "【情感饱满铁律】本拍是人物情绪真正落地的核心戏：别端着写冷静散文，别用“指尖敲桌/垂着眼”逃避情绪！"
                "该心虚慌乱、该气急嘴硬、该眼眶发红却倔着不认、该笨拙直白护短，就放开把那股滚烫真情绪砸实，绝不靠突发警报逃戏！"
                + (f"\n{intimacy_lock}" if intimacy_lock else "")
            )
        else:
            rec_hook = "choice_or_question" if door_streak >= 2 else "info_flip"
            rec_regs = ("banter_friction", "undercurrent_chill", "crisis_action")
            author_note = (
                "【V5.8 不可逆关系底账（严禁角色关系倒退）】\n"
                f"{bonds_block}\n"
                "提示：请延续上面已发生的关系温度与信任水位；若近两章连续用了警报踢门钩子，本章换用人物选择/反转/私心暴露收尾。"
                + (f"\n{intimacy_lock}" if intimacy_lock else "")
            )
            writer_note = (
                "【活人情绪饱满提醒】顺着已有的关系温度写，人物之间已有交情就别重新装客套，情绪反应直给、带体温、不端架子。"
                + (f"\n{intimacy_lock}" if intimacy_lock else "")
            )

        return EmotionalBeatDirective(
            chapter=ch,
            requires_emotional_peak=needs_peak,
            recommended_hook_type=rec_hook,
            recommended_registers=rec_regs,
            focus_pair_key=focus_pk,
            forbid_alarm_interruption_in_climax=needs_peak,
            author_prompt_note=author_note,
            writer_emotion_note=writer_note,
        )

    def record_chapter_outcome(
        self,
        *,
        chapter: int,
        hook_type: str,
        block_registers: Sequence[str],
        chapter_text: str,
        focus_pair_key: str = "",
        milestone_summary: str = "",
    ) -> dict[str, Any]:
        ch = int(chapter)
        ht = str(hook_type or "").strip()
        if ht:
            self.recent_hooks.append(ht)
            self.recent_hooks = self.recent_hooks[-12:]
        for reg in block_registers:
            r = str(reg or "").strip()
            if r:
                self.recent_registers.append(r)
        self.recent_registers = self.recent_registers[-24:]

        emo_audit = audit_chapter_emotion(chapter_text)
        has_emotional_reg = any(
            r in ("warm_contrast", "unmasked_warmth", "quiet_heartbreak", "possessive_vulnerability")
            for r in block_registers
        )
        is_peak = (
            ht in ("emotional_bomb", "relational_shift")
            or (has_emotional_reg and emo_audit["vuln_plus_warmth"] >= 4)
        )
        if is_peak:
            self.last_emotional_peak_chapter = max(self.last_emotional_peak_chapter, ch)
            bond = self.bonds.get(focus_pair_key) if focus_pair_key else self._pick_focus_bond()
            if bond is not None:
                bond.record_breakthrough(
                    chapter=ch,
                    summary=milestone_summary or f"经历情感破防与真情落地（vuln+warmth={emo_audit['vuln_plus_warmth']}）",
                    trust_delta=15,
                    tension_delta=-6,
                )
        return {"chapter": ch, "is_emotional_peak": is_peak, **emo_audit}

    def to_dict(self) -> dict[str, Any]:
        return {
            "protagonist": self.protagonist,
            "bonds": {k: v.to_dict() for k, v in self.bonds.items()},
            "recent_hooks": list(self.recent_hooks),
            "recent_registers": list(self.recent_registers),
            "last_emotional_peak_chapter": self.last_emotional_peak_chapter,
            "peak_cadence_chapters": self.peak_cadence_chapters,
        }

    def save(self, path: Path) -> None:
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(path)

    @classmethod
    def load(cls, path: Path) -> "EmotionalArcLedger":
        path = Path(path)
        if not path.is_file():
            return cls()
        raw = json.loads(path.read_text(encoding="utf-8"))
        bonds = {
            k: RelationshipBond.from_mapping(v)
            for k, v in (raw.get("bonds") or {}).items()
            if isinstance(v, Mapping)
        }
        return cls(
            protagonist=str(raw.get("protagonist") or ""),
            bonds=bonds,
            recent_hooks=raw.get("recent_hooks") or (),
            recent_registers=raw.get("recent_registers") or (),
            last_emotional_peak_chapter=int(raw.get("last_emotional_peak_chapter", 0)),
            peak_cadence_chapters=int(raw.get("peak_cadence_chapters", 4)),
        )


__all__ = [
    "RELATIONSHIP_STAGES",
    "EMOTIONAL_SPECTRUM_PATTERNS",
    "RelationshipBond",
    "EmotionalBeatDirective",
    "EmotionalArcLedger",
    "make_pair_key",
    "audit_chapter_emotion",
]
