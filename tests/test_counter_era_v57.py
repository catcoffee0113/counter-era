"""Standalone unit tests for COUNTER-ERA (V5.7) open-source release (100% CC0 fixtures)."""
from __future__ import annotations

import json
import unittest

from multimind.v5 import (
    AsymmetricActorRehearsal,
    ChapterBeatSeed,
    ChapterHook,
    CONTAMINANT_SHIELD_TERMS,
    DramaticAuthorMind,
    DramaticChapterPlan,
    DramaticSceneBlock,
    DynamicLorebook,
    ElasticBookRoadmap,
    ElasticVolumeSpec,
    HUMAN_CADENCE_BY_REGISTER,
    HUMAN_CADENCE_FIRST_PERSON,
    PROMPT_META_LEAK_TERMS,
    ReaderPayoffLedger,
    V5BreakoutCouncil,
    build_actor_mind_cards,
    build_dramatic_author_prompt,
    fix_deterministic_micro_glitches,
    scan_deterministic_glitches,
    should_rehearse_block,
    strip_echoed_opening_seed,
)
from multimind.v5.cot_writer import _split_brick_wall_paragraph, clean_relay_output, normalize_traditional_chars
from counter_era_paper.benchmarks import GENRE_BENCHMARKS
from counter_era_paper.cc0_cadence import CC0_ANCHOR_SHIELD_TERMS


class FakeLlamaServer:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.calls: list[dict] = []

    def api(self, path: str, payload: dict | None = None, timeout: int = 30) -> dict:
        if path == "/tokenize":
            content = str((payload or {}).get("content") or "")
            return {"tokens": [abs(hash(content)) % 90000 + 100]}
        if path == "/apply-template":
            msgs = (payload or {}).get("messages") or []
            return {"prompt": "\n".join(str(m.get("content") or "") for m in msgs) + "\n<think>\n"}
        if path == "/completion":
            self.calls.append(dict(payload or {}))
            txt = self.responses.pop(0) if self.responses else "默认回复。"
            return {"content": txt, "stop_type": "eos", "tokens_predicted": 32}
        return {"status": "ok"}

    def completion(self, prompt: str, **params: object) -> tuple[str, dict]:
        self.calls.append({"prompt": prompt, **params})
        txt = self.responses.pop(0) if self.responses else "默认回复。"
        return txt, {"stop_type": "eos", "tokens_predicted": 32}


def _sample_plan(chapter: int = 1) -> DramaticChapterPlan:
    return DramaticChapterPlan(
        chapter=chapter,
        title="旧廊回声试探",
        objective="试探回声规则并保住主动权",
        opening_300_hook="走廊断电后，红墨批注尺先落在桌面。",
        emotion_wave="轻松互损 -> 暗流翻涌",
        micro_payoff="用大实话卡死回声漏洞",
        blocks=(
            DramaticSceneBlock(
                block_id="blk-1",
                location="地下三层值班桌",
                present_cast=("许雾", "沈砚"),
                surface_play="许雾故意拿大实话顶撞核查，逼沈砚亮底牌",
                undercurrent_slip="借阅条背后的三年前旧印浮现",
                petty_subtext=("许雾：嘴硬装傻", "沈砚：面冷护短"),
                fact_nails=("两人当面对峙", "青铜禁言锁早已碎裂退场"),
                emotion_register="banter_friction",
                target_words=800,
                opening_seed="灯光啪地灭了，我把借阅条往袖口一塞。",
            ),
            DramaticSceneBlock(
                block_id="blk-2",
                location="旧阅览厅暗门",
                present_cast=("许雾", "沈砚"),
                surface_play="两人围绕旧血印借阅条交锋试探",
                undercurrent_slip="暗格背后传出异常敲击声",
                fact_nails=("暗格弹开",),
                emotion_register="undercurrent_chill",
                target_words=800,
                opening_seed="",
            ),
        ),
        chapter_hook=ChapterHook("secret_reveal", "暗格掉出带血印的借阅条"),
        pov_mode="first_person",
        protagonist_name="许雾",
    )


class CounterEraV57Tests(unittest.TestCase):
    def test_cc0_clean_room_anchors_are_default(self) -> None:
        self.assertEqual(CONTAMINANT_SHIELD_TERMS, CC0_ANCHOR_SHIELD_TERMS)
        self.assertIn("梧桐巷", HUMAN_CADENCE_BY_REGISTER["anxious_drift"])
        self.assertIn("梧桐巷", HUMAN_CADENCE_FIRST_PERSON["anxious_drift"])
        self.assertEqual(len(GENRE_BENCHMARKS), 3)

    def test_exotic_unicode_digits_and_mobile_brick_split(self) -> None:
        sample = "编号 ۰۳ 和编号 ۰۵ 刚走出第 ⑦ 通道，怀表停在 ０９ 点 ⑫ 分，٠٢ 格电量还剩儿戲般的光。"
        expected = "编号 03 和编号 05 刚走出第 7 通道，怀表停在 09 点 12 分，02 格电量还剩儿戏般的光。"
        self.assertEqual(normalize_traditional_chars(sample), expected)
        self.assertEqual(clean_relay_output(sample), expected)

        long_para = (
            "陆桁蹲在漏压舱边上拧了半天跨接线，铁锈屑顺着指缝往下掉，头盔面罩里全是自己急促的呼吸声，手腕被冰冷的舱壁磨得生疼。"
            "周岚站在两步外头举着便携示波笔，屏幕上的绿线跳了两下突然拉直，舱尾备用电容发出低沉嗡响，应急灯跟着闪了两回红光。"
            "老赵在频道里骂骂咧咧提醒他们只剩三分钟窗口期，再不锁死主控电财团监查艇就要靠帮了，到时候一船废铁连螺丝钉都抢不着。"
        )
        parts = _split_brick_wall_paragraph(long_para, max_len=130)
        self.assertGreaterEqual(len(parts), 2)
        self.assertTrue(all(len(p) <= 130 for p in parts))

    def test_hook_rotation_and_quotas(self) -> None:
        ledger = ReaderPayoffLedger()
        for ch in range(1, 7):
            p = _sample_plan(chapter=ch)
            p = DramaticChapterPlan(
                **{
                    **p.__dict__,
                    "title": f"档案室第{ch}局",
                    "emotion_wave": "互损 -> 对峙",
                    "micro_payoff": "躲过处罚",
                    "progression_tick": f"试探第{ch}步",
                    "chapter_hook": ChapterHook("door_kick_in", f"走廊门第{ch}次被踹开"),
                }
            )
            ledger.record_plan(p)
        rec = ledger.recommend_next_hook_type(7)
        self.assertNotEqual(rec, "door_kick_in")
        self.assertTrue(ledger.needs_emotional_breakthrough())
        self.assertTrue(ledger.needs_power_progression())
        up, _ = build_dramatic_author_prompt(
            chapter=7,
            book_title="零号回声档案室",
            premise="规则怪谈",
            cast_cards=("许雾（主角，女性）：青铜禁言锁已断退场", "沈砚（审校官，女性）"),
            world_axioms=("大实话免疫回声",),
            chapter_seed="【第 7 章推进细纲：暗格对质】",
            payoff_ledger=ledger,
        )
        self.assertIn(f'"hook_type": "{rec}"', up)

    def test_v57_retired_prop_opening_guard_and_meta_scrubber(self) -> None:
        lb = DynamicLorebook()
        lb.ensure_seeded(
            cast_cards=(
                "谢青砚（主角，女性）：旧时那枚「碎裂引魂铃」早已震碎报废不再使用。",
                "温疏月（师姐，女性）：腰悬「折枝玉尺」。",
            ),
            world_axioms=("假账即作废。",),
        )
        lb.mark_retired("碎裂引魂铃")
        retired = lb.retired_prop_terms(query_text="第1章：盘库查出假灵草")
        self.assertIn("碎裂引魂铃", retired)
        self.assertIn("引魂铃", retired)
        self.assertNotIn("折枝玉尺", retired)
        self.assertEqual(lb.retired_prop_terms(query_text="第4章：打捞碎裂引魂铃残片"), ())

        base_plan = _sample_plan(chapter=1)
        leaky_b0 = DramaticSceneBlock(
            **{
                **base_plan.blocks[0].__dict__,
                "opening_seed": "谢青砚眯起眼，先摸到袖口里那枚碎了一半的引魂铃。",
            }
        )
        leaky_plan = DramaticChapterPlan(**{**base_plan.__dict__, "blocks": (leaky_b0,) + base_plan.blocks[1:]})
        cleared = strip_echoed_opening_seed(
            leaky_plan, "", retired_prop_terms=retired, chapter_seed="第1章：盘库查出假灵草"
        )
        self.assertEqual(cleared.blocks[0].opening_seed, "")

        raw_draft = (
            "暗格里的血印借阅条还在掌心发凉，我把它往兜里一塞。\n\n"
            "先接住上第五段的钩子：那张带血印的借阅条被塞进兜底，成了接下来对话的核心证物。\n\n"
            "【第2拍】：沈砚冷着脸开口试探。\n\n"
            "“这地方停电了，灯管坏了，别赖人。”我故意把声音放平。"
        )
        fixed, decs = fix_deterministic_micro_glitches(raw_draft)
        self.assertNotIn("先接住上第五段的钩子", fixed)
        self.assertNotIn("【第2拍】", fixed)
        self.assertIn("“这地方停电了，灯管坏了，别赖人。”", fixed)
        self.assertEqual(len(decs), 2)

        self.assertIn("上一拍", PROMPT_META_LEAK_TERMS)
        mid_issues = scan_deterministic_glitches(3, "她顺着上一拍留下的线索往回走。", protected_names=["谢青砚"])
        self.assertEqual(len(mid_issues), 1)

    def test_asymmetric_blind_rehearsal_information_isolation(self) -> None:
        gb = GENRE_BENCHMARKS[0]
        lb = DynamicLorebook()
        lb.ensure_seeded(cast_cards=gb.cast_cards, world_axioms=gb.world_axioms)
        warm_plan = _sample_plan(chapter=2)
        warm_blk = DramaticSceneBlock(
            **{
                **warm_plan.blocks[0].__dict__,
                "emotion_register": "warm_contrast",
                "surface_play": "停电后两人脱道具走心私密摊牌三年前旧账",
                "petty_subtext": ("许雾：装傻怕被疏远", "沈砚：嘴硬暗中护短"),
            }
        )
        warm_plan = DramaticChapterPlan(**{**warm_plan.__dict__, "blocks": (warm_blk, warm_plan.blocks[1])})
        should_run, prop_free = should_rehearse_block(warm_plan, warm_blk, block_index=1)
        self.assertTrue(should_run)
        self.assertTrue(prop_free)
        ca, cb = build_actor_mind_cards(block=warm_blk, lorebook=lb, protagonist_name="许雾")

        fake = FakeLlamaServer([
            "我把凉茶推过去：“台阶这么凉，大审校官不嫌冻着？”",
            "她垂眼顿了两秒，冷淡开口：“三年前那份卷宗，我没上报。”",
            "我指尖一僵，嘴上照旧打哈哈：“那合着我还欠您一顿饭呗？”",
            "她把外套扯下来丢我膝上：“闭嘴，披着。”",
        ])
        tr = AsymmetricActorRehearsal(fake, seed=42).rehearse(
            chapter=2,
            block_id="blk-1",
            location="石阶",
            shared_situation="停电独处",
            actor_a=ca,
            actor_b=cb,
            turns=4,
            prop_free_mode=True,
        )
        self.assertEqual(len(tr.turns), 4)
        self.assertTrue(tr.is_clean())
        self.assertIn("装傻怕被疏远", fake.calls[0]["prompt"])
        self.assertNotIn("嘴硬暗中护短", fake.calls[0]["prompt"])
        self.assertIn("嘴硬暗中护短", fake.calls[1]["prompt"])
        self.assertNotIn("装傻怕被疏远", fake.calls[1]["prompt"])


if __name__ == "__main__":
    unittest.main()
