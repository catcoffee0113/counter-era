"""Unit tests for V5.8 EmotionalArcLedger, BookCorpusForger/Pack, Rough-Voice cooling, and quote normalization."""
from __future__ import annotations

import json
from pathlib import Path
import struct
import tempfile
import unittest

from multimind.production.online_style import OnlinePenaltyTracker
from multimind.v5 import (
    BookCorpusForger,
    BookCorpusPack,
    ChapterHook,
    DramaticChapterPlan,
    DramaticSceneBlock,
    EmotionalArcLedger,
    MicroSceneModePack,
    ORNATE_POSE_SOFT_COOL_TERMS,
    audit_chapter_emotion,
    build_pink_elephant_logit_bias,
    build_relay_block_prompt,
    write_control_vector_gguf,
)
from multimind.v5.dramatic_plan import normalize_chinese_quotes


class _FakeLlamaBackend:
    def __init__(self) -> None:
        self._vocab: dict[str, int] = {}
        self._next_id = 100

    def api(self, endpoint: str, body=None, timeout: int = 30):
        if endpoint == "/tokenize":
            txt = str((body or {}).get("content") or "")
            if txt not in self._vocab:
                self._vocab[txt] = self._next_id
                self._next_id += 1
            return {"tokens": [self._vocab[txt]]}
        if endpoint == "/apply-template":
            msgs = (body or {}).get("messages") or []
            return {"prompt": msgs[-1]["content"] + "\n<think>\n"}
        raise ValueError(endpoint)

    def completion(self, prompt: str, **kwargs):
        if "分情景双脑语料索引 JSON" in prompt:
            out = json.dumps({
                "shield_terms": ["小夏", "叶索", "奈茨", "林烬", "山茶花", "苏打水"],
                "modes": {
                    "banter_friction": [0, 1],
                    "undercurrent_chill": [0],
                    "unmasked_warmth": [1],
                    "possessive_vulnerability": [1],
                },
            }, ensure_ascii=False)
            return out, {"stop_type": "eos"}
        return "我气得直接把杯子往桌上一顿，嘴上骂着算了算了，心里却酸得不行。\n\n她红着眼眶把旧纸递过来，没躲开我的手。", {"stop_type": "eos"}


class TestV58DualBrainAndEmotion(unittest.TestCase):
    def test_corner_quote_normalization_preserves_short_props(self) -> None:
        raw = "她拎着「红批删改刃」拍在桌上：「林烬，你别装无辜了，今天把账算清！」"
        norm = normalize_chinese_quotes(raw)
        self.assertIn("「红批删改刃」", norm)
        self.assertIn("“林烬，你别装无辜了，今天把账算清！”", norm)

    def test_emotional_arc_ledger_breaks_door_kick_in_loop_and_persists_irreversibly(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            ledger = EmotionalArcLedger(peak_cadence_chapters=4)
            ledger.ensure_seeded_from_cast(
                protagonist="林烬",
                cast_cards=["林烬（主角，女）", "陆清霜（副手，女）", "裴疯（看守，女）"],
                initial_knots={"陆清霜": "三年前私签代偿转签单"},
            )
            # Simulate 3 consecutive door_kick_in chapters
            for ch in (1, 2, 3):
                ledger.record_chapter_outcome(
                    chapter=ch,
                    hook_type="door_kick_in",
                    block_registers=("anxious_drift", "banter_friction"),
                    chapter_text="我嘴硬吐槽着算了反正倒霉，后背发凉。",
                )
            d4 = ledger.directive_for_chapter(4, active_cast=("林烬", "陆清霜"))
            self.assertTrue(d4.requires_emotional_peak)
            self.assertIn(d4.recommended_hook_type, ("emotional_bomb", "relational_shift"))
            self.assertTrue(d4.forbid_alarm_interruption_in_climax)
            self.assertIn("三年前私签代偿转签单", d4.author_prompt_note)

            # Record emotional peak -> trust rises irreversibly & persists cleanly across save/load
            res4 = ledger.record_chapter_outcome(
                chapter=4,
                hook_type="emotional_bomb",
                block_registers=("banter_friction", "undercurrent_chill", "unmasked_warmth"),
                chapter_text="她眼眶发红声音发哑却嘴硬不肯认，我握住她发抖的掌心说不准再一个人扛，一起扛。",
                focus_pair_key=d4.focus_pair_key,
                milestone_summary="陆清霜卸下防备不再独自扛反噬",
            )
            self.assertTrue(res4["is_emotional_peak"])
            self.assertGreaterEqual(res4["vuln_plus_warmth"], 4)

            p = Path(td) / "emo_ledger.json"
            ledger.save(p)
            loaded = EmotionalArcLedger.load(p)
            bond = loaded.get_bond("林烬", "陆清霜")
            self.assertIsNotNone(bond)
            assert bond is not None
            self.assertEqual(bond.trust, 40)
            self.assertEqual(bond.stage, "cracked_armor")
            self.assertIn("第4章：陆清霜卸下防备不再独自扛反噬", bond.milestones)

    def test_write_control_vector_gguf_header_and_alignment(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            cv_path = Path(td) / "test_cv.gguf"
            write_control_vector_gguf(cv_path, {22: [0.1, -0.2, 0.3, 0.4], 23: [0.5, 0.6, -0.1, 0.0]})
            raw = cv_path.read_bytes()
            self.assertEqual(raw[:4], b"GGUF")
            ver, n_tensors, n_kv = struct.unpack("<IQQ", raw[4:24])
            self.assertEqual(ver, 3)
            self.assertEqual(n_tensors, 2)
            self.assertEqual(n_kv, 3)

    def test_book_corpus_forger_sample_filters_target_cast_and_roundtrips(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            sample_p = Path(td) / "sample.txt"
            sample_p.write_text("\n\n".join(f"第{i}段测试正文，小夏看着叶索直发毛，奈茨在旁边喝苏打水哈哈哈。" for i in range(16)), encoding="utf-8")
            forger = BookCorpusForger()
            pack = forger.forge_from_sample(
                _FakeLlamaBackend(),
                sample_path=sample_p,
                book_title="收容所坏女人",
                cast_cards=["林烬（主角）", "陆清霜（副手）"],
                pov_mode="first_person",
                rough_voice_enabled=True,
            )
            # Target protagonist "林烬" MUST be auto-filtered out of source shield_terms!
            self.assertNotIn("林烬", pack.shield_terms)
            self.assertIn("叶索", pack.shield_terms)
            self.assertEqual(pack.resolve_mode_key("warm_contrast"), "unmasked_warmth")
            self.assertEqual(pack.resolve_mode_key("anxious_drift"), "undercurrent_chill")

            save_p = Path(td) / "pack.json"
            pack.save(save_p)
            reloaded = BookCorpusPack.load(save_p)
            self.assertEqual(reloaded.book_title, "收容所坏女人")
            self.assertTrue(reloaded.rough_voice_enabled)
            self.assertIn("unmasked_warmth", reloaded.modes)

    def test_rough_emotional_voice_prompt_and_ornate_pose_cooling(self) -> None:
        backend = _FakeLlamaBackend()
        with tempfile.TemporaryDirectory() as td:
            tracker = OnlinePenaltyTracker(Path(td) / "tr")
            bias_v57 = dict(build_pink_elephant_logit_bias(backend, tracker, protected_names=["林烬"], rough_emotional_voice=False))
            bias_v58 = dict(build_pink_elephant_logit_bias(
                backend, tracker, protected_names=["林烬"],
                extra_shield_terms=["山茶花"], rough_emotional_voice=True,
            ))
            # Check ornate pose token ("指尖") is deepened from V5.7 (-0.8) to V5.8 (-1.9), and "垂着眼" is newly cooled
            zhijian_id = backend._vocab["指尖"]
            chuizhe_id = backend._vocab["垂着眼"]
            self.assertGreater(bias_v57.get(zhijian_id, 0.0), -1.0)
            self.assertLessEqual(bias_v58[zhijian_id], -1.9)
            self.assertNotIn(chuizhe_id, bias_v57)
            self.assertLessEqual(bias_v58[chuizhe_id], -1.9)
            # Check extra shield term ("山茶花") gets -12.0
            camellia_id = backend._vocab["山茶花"]
            self.assertLessEqual(bias_v58[camellia_id], -11.9)

        blk = DramaticSceneBlock(
            block_id="blk_01",
            location="档案室",
            present_cast=("林烬", "陆清霜"),
            surface_play="陆清霜红眼质问，林烬卸防接住她。",
            fact_nails=("第一人称我即林烬",),
            emotion_register="unmasked_warmth",
        )
        plan = DramaticChapterPlan(
            chapter=102,
            title="破防测试",
            objective="情感跃迁",
            opening_300_hook="翻出旧单",
            emotion_wave="破防",
            micro_payoff="交底",
            blocks=(blk, blk),
            chapter_hook=ChapterHook(hook_type="emotional_bomb", hook_payload="一起扛"),
            pov_mode="first_person",
            protagonist_name="林烬",
        )
        up, tp, _ = build_relay_block_prompt(
            plan=plan,
            block=blk,
            block_index=1,
            total_blocks=2,
            book_title="收容所坏女人",
            world_context="",
            cadence_override="这是自定义炼炉切片内容。",
            rough_emotional_voice=True,
            emotional_note="本拍严禁逃戏！",
        )
        self.assertIn("本拍严禁逃戏！", up)
        self.assertIn("这是自定义炼炉切片内容。", tp)
        self.assertIn("V5.8 糙笔真情铁律", tp)

    def test_forge_from_tags_and_sample_avoid_bpe_cast_char_overlap(self) -> None:
        from multimind.v5.book_corpus_forger import (
            extract_cast_names_and_chars,
            sanitize_bpe_colliding_shields,
        )

        cast = [
            "沈青澄（主角，24岁，女性）",
            "周晚宁（双女主，25岁，女性）",
            "老赵（老机械师，男性）",
            "小禾（小女孩，女性）",
        ]
        _, cast_chars = extract_cast_names_and_chars(cast)
        forger = BookCorpusForger()
        pack = forger.forge_from_tags(
            _FakeLlamaBackend(),
            book_title="巨兽与恒温带",
            tags=["末日求生", "双女主"],
            premise="零下六十度冰原",
            cast_cards=cast,
        )
        # Every tag-forged dummy anchor name must share ZERO characters with cast_cards
        # (prevents Qwen3.5 BPE from protecting every sub-token of e.g. "老周" via "老赵"+"周晚宁"!)
        self.assertGreaterEqual(len(pack.shield_terms), 5)
        for term in pack.shield_terms:
            self.assertFalse(
                any(ch in cast_chars for ch in term),
                f"dummy shield term {term!r} overlaps target cast chars {cast_chars!r}",
            )

        # Also verify sample sanitizer rewrites fully-colliding source names ("老周") inside brain_cadence_slice
        modes = {
            "undercurrent_chill": MicroSceneModePack(
                mode_id="undercurrent_chill",
                label="暗涌",
                brain_cadence_slice="“老周呢？”我问。“老周死了。”陈七说道。",
            )
        }
        cleaned = sanitize_bpe_colliding_shields(modes, ["老周", "陈七", "周晚宁"], cast)
        self.assertNotIn("老周", cleaned)
        self.assertNotIn("周晚宁", cleaned)
        self.assertIn("陈七", cleaned)
        self.assertNotIn("老周", modes["undercurrent_chill"].brain_cadence_slice)
        self.assertEqual(len(cleaned), 2)

    def test_tone_aware_multidimensional_catalyst_and_council_deadlock(self) -> None:
        from multimind.v5.catalyst_engine import CatalystEngine, infer_catalyst_tone
        from multimind.v5.genesis_council import build_deadlock_brief
        from multimind.v5.macro_pacing import ElasticBookRoadmap, ElasticVolumeSpec

        behemoth_axioms = [
            "【三体极简铁律】严禁凭空生造晦涩物理术语",
            "【双核饱满情感铁律】末日求生壮烈 + 双女主百合贴贴与双向救赎",
        ]
        behemoth_cast = ["沈青澄（主角，24岁，女性）", "周晚宁（双女主，25岁，女性）", "老赵（老机械师，男性）"]
        self.assertEqual(
            infer_catalyst_tone(
                premise="零下六十度冰原追春号", world_axioms=behemoth_axioms, cast_cards=behemoth_cast,
                tags=["硬核末日求生", "双女主百合贴贴"],
            ),
            "epic_emotional",
        )
        self.assertEqual(
            infer_catalyst_tone(
                premise="异常收容所里坏女人每天卡BUG", cast_cards=["林烬（编号09，女性）"],
            ),
            "anomaly_comedy",
        )
        with tempfile.TemporaryDirectory() as td:
            eng = CatalystEngine(Path(td), allow_web=True, default_strength="bold", tone_profile="epic_emotional", seed=7)
            cards = eng.draw_catalysts(strength="bold", volume_index=1)
            cats = [c.category for c in cards]
            self.assertEqual(cats, ["moral_dilemma", "physical_omen", "emotional_spark"])
            self.assertTrue(all(c.source == "local_bank" for c in cards))

        rm = ElasticBookRoadmap(
            book_title="巨兽与恒温带",
            channel_profile="fanqie_serial",
            volumes=(
                ElasticVolumeSpec(
                    volume_id="vol_01", volume_index=1, title="零下六十度的偏执",
                    volume_kind="fast_intro",
                    start_chapter=1, end_chapter=22,
                    subgenre_gameplay="末日生存与双女主护短", mechanism_upgrade="建立双核生死托付",
                    ceiling_reveal="恒温带是巨兽带伤漏出的余温",
                ),
            ),
        )
        brief = build_deadlock_brief(
            volume=rm.volumes[0], roadmap=rm, existing_cast_cards=behemoth_cast,
            world_axioms=behemoth_axioms, premise="零下六十度冰原追春号",
        )
        joined = "\n".join(brief.conflicting_constraints)
        self.assertIn("严禁编造“编号XX”", joined)
        self.assertIn("周晚宁", joined)
        self.assertNotIn("必须写清性别、编号与**全新专属道具**", joined)

    def test_intimacy_target_lock_and_full_paragraph_seam_dedup(self) -> None:
        from multimind.v5.cot_writer import clean_relay_output

        # 1) Intimacy boundary lock separates core romantic partner from elders/children
        ledger = EmotionalArcLedger(peak_cadence_chapters=2)
        ledger.ensure_seeded_from_cast(
            protagonist="沈青澄",
            cast_cards=[
                "沈青澄（主角，24岁，女性）",
                "周晚宁（双女主，25岁，女性）",
                "老赵（52岁，男性，老机械师）",
                "陈伯（60岁，男性，末节车厢老工头）",
                "小禾（9岁，女性，小女孩）",
            ],
            initial_knots={
                "周晚宁": "冰原里生死相依的双女主搭档",
                "老赵": "父辈一样护着主角的老机械师",
                "陈伯": "末节车厢60岁老工头",
                "小禾": "9岁小女孩",
            },
        )
        d = ledger.directive_for_chapter(5, active_cast=("沈青澄", "周晚宁", "老赵", "陈伯"))
        self.assertEqual(d.focus_pair_key, "周晚宁__沈青澄")
        self.assertIn("情感与亲密对象死锁", d.writer_emotion_note)
        self.assertIn("沈青澄 ↔ 周晚宁", d.writer_emotion_note)
        self.assertIn("老赵", d.writer_emotion_note)
        self.assertIn("陈伯", d.writer_emotion_note)

        # 2) Full-paragraph multi-clause dialogue seam echo is stripped cleanly in 0ms
        prev_tail = "巨兽又颤了一下。\n\n“走。”老赵抹了一把脸上的雪，“谁敢掉队……我就把他扔下去！”"
        raw_next = "“走。”老赵抹了一把脸上的雪，“谁敢掉队……我就把他扔下去！” 他这一嗓子，把冰棱都震得往下掉。"
        cleaned = clean_relay_output(raw_next, prev_tail=prev_tail)
        self.assertTrue(cleaned.startswith("他这一嗓子"), f"unexpected cleaned seam: {cleaned!r}")
        self.assertNotIn("谁敢掉队", cleaned)


if __name__ == "__main__":
    unittest.main()
