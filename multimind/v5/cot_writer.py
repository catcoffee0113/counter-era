"""V5 Short-Range CoT-Polluted Relay WriterMind.

Empirical design proven on RTX 5060 (W2 vs N2 & E0-E6):
- Default backbone: ``Qwen3.5-9B-Writing-DPO-Q4_K_S`` (strong scene grip, low
  hallucination/drift under temperature 0.74), with ``Qwen3.5-9B-Q4_K_M`` kept
  as an explicit A/B profile.
- Relay pacing: writes 2-3 ``DramaticSceneBlock`` segments of ~750-900 chars
  each so every paragraph stays inside the ~800-char KV-recency freshness
  window of the polluted ``<think>`` block.
- Controlled closed ``<think>`` pollution: injects 350-480 chars of real human
  rough-edged cadence matched to the block's ``emotion_register`` (never a
  1,350-char wall and never open-ended ``<think>``, preventing 9B loop collapse)
  plus plain-Chinese ``fact_nails`` right before ``</think>``.
- Pink-elephant decode shield: ``min_p=0.0``, ``DRY``, ``-12.0`` logit_bias on
  every source-anchor proper noun (0 leaks verified), ``-4.0`` soft-ban on
  AI clichés / simile triggers, and ``-2.8`` soft-ban on ``——`` (em-dash) to
  cure Writing-DPO's English punctuation tic without hurting prose vitality.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field
import json
from pathlib import Path
import re
import time
from typing import Any, Callable, Mapping, Sequence

from ..production.online_style import OnlinePenaltyTracker
from .concept_glossary import DESIGN_DOC_JARGON_TERMS
from .dramatic_plan import DramaticChapterPlan, DramaticSceneBlock, normalize_chinese_quotes
from .lorebook_rehearsal import (
    AsymmetricActorRehearsal,
    DynamicLorebook,
    build_actor_mind_cards,
    should_rehearse_block,
)


# Curated 350-460 char desensitized real-human cadence slices by emotion register
# (derived from multimind/profiles/original_human_anchors_v1.json, strictly stripped
# of system panels; every proper noun below is auto-shielded at -12.0 logit_bias).
HUMAN_CADENCE_BY_REGISTER: dict[str, str] = {
    "anxious_drift": "阿满赶紧把歪掉的袖口抻平，又低头拍了拍裤腿上的灰，拍完也还是灰扑扑的，但起码看着没那么狼狈。\n\n至少，认错的架势得先摆足……\n\n梧桐巷口那张红漆凳平时坐着挺顺腿，可今天被周婶这么一动不动盯着，阿满坐着浑身不自在，往左挪不是，往右挪也不是。\n\n屋里没话可聊，脑子里转了三圈也没想出个圆过去的由头，尴尬得恨不得钻进墙角那口青瓷缸里躲半天。\n\n阿满自己都有点搞不清在虚什么，除了把老梁那杆黄铜秤偷偷借去压咸菜，正经活儿一件也没耽误。",
    "banter_friction": "“旧账本夹……怎么里头全是白纸。”\n\n毫不意外，阿满进门第一件事就是翻抽屉，也没客气，直接坐上红漆凳晃悠着绿胶鞋。\n\n“有字的那几页我抽走了。”周婶把铁皮箱往脚边勾了勾，手里捏着半颗陈皮糖。\n\n“切，那干嘛还问我要看哪一页。”嘴上嫌弃着，阿满还是啪地合上封皮，伸手来够糖纸。\n\n“随便问问而已。虽然早猜到答案，但就想听你亲口数落两句。”\n\n“路过修鞋摊难道还会问老梁胶水为什么这么呛鼻吗？”",
    "absurd_interrupt": "战火莫名其妙烧到了阿满脚底下，本来缩在旧电扇后面看戏的人，冷不丁被周婶的目光抓了个正着。\n\n“咳咳，我什么都没看见……刚才风太大。”\n\n阿满把搪瓷盆往脸前一挡，低头假装挑豆子，顺脚把桌底下的油纸伞往里踢了半寸。\n\n“行了行了，开个玩笑，别这么盯着我，先撤了。”\n\n门帘哗啦一响，老梁蹬着三轮车溜得比谁都快，只留阿满一个人守着煤球炉硬抗低气压。\n\n顶着对面凉飕飕的视线，阿满在心里又给老梁记了一笔黑账，连着坑了两次，纯属损友。",
    "undercurrent_chill": "“我不太喜欢把旧东西收进铁皮箱里……不对，应该说是怕打开。”\n\n“也说不上是从哪年开始的，大概还在梧桐巷摆豆浆摊之前就这样了。”\n\n老梁的话让阿满下意识低头看向自己掌心的旧疤，那种磨平又长出来的触感让人心里发空。\n\n阿满也记不清这印子是哪一回留下的，怎么想都只剩个模糊轮廓，偏偏直觉提醒这事很要紧——当年是不是亲手把最关键的纸条烧在了煤球炉里？\n\n就在刚升起疑心往下细想时，外头修鞋摊的铁锤当当敲了两声，脆响硬生生把思绪打断，那点发冷的感觉瞬间全散了。",
    "warm_contrast": "并没有预想里的责骂，周婶的话说得很平淡，反倒把对面的人说愣了。\n\n阿满瞪大眼睛，手一滑，刚剥开的薄荷糖骨碌碌滚到了红漆凳底下。\n\n“阿满，你没事吧？”周婶探头看着僵住的家伙，拿不准对方脑子里又转了什么弯。\n\n“没事，麻烦你离我的黄铜秤远一点。我怀疑梧桐巷今早刮了怪风，别传染给我，这比做梦还离谱。”\n\n一边说着怪话，阿满弯腰捡糖时还是顺手把旧电扇往周婶那边偏了两寸，脸色也悄悄松了下来。",
}

# Pure first-person ("我") version of the exact same desensitized CC0 原创白开水 cadence slices:
# unleashes Writing-DPO's maximum human rough-edge voice with zero POV conflict!
HUMAN_CADENCE_FIRST_PERSON: dict[str, str] = {
    "anxious_drift": "我赶紧把歪掉的袖口抻平，又低头把裤腿上蹭到的泥点子拍了拍，其实拍完也还是灰扑扑的，但至少看起来没那么像刚从坑里爬出来。\n\n起码，认错的架势得先摆足……\n\n梧桐巷口那张红漆凳平时坐着挺顺腿的，可今儿被周婶这么一动不动盯着，我屁股底下跟长了刺似的，往左挪也不是，往右挪也不是。\n\n屋里静得没话找话，我脑子里转了三圈也没想出个能圆过去由头，尴尬得恨不得钻进墙角那个青瓷缸里躲半天。\n\n说实在的，我自己都有点搞不清在虚什么，除了把老梁那杆黄铜秤偷偷借去压咸菜以外，正经活儿我可一件没耽误。",
    "banter_friction": "“旧账本夹……哎？怎么里头全是白纸。”\n\n我早就料到阿满进门第一件事就是翻抽屉，这人从来不客气，一屁股坐上我的红漆凳，两条绿胶鞋晃来晃去。\n\n“因为有字的那几页让我抽走了。”我把铁皮箱往脚边勾了勾，自己手里捏着半颗陈皮糖。\n\n“切，那你刚才还装模作样问我要看哪一页。”嘴上嫌弃着，阿满还是啪地把账本夹甩回桌上，伸手来够我的糖纸。\n\n“随便问问呗。虽然早猜到你会挑刺，但我就是想亲耳听你数落两句。”\n\n“你路过修鞋摊难道还会问老梁胶水为什么这么呛鼻吗？”",
    "absurd_interrupt": "我本来缩在旧电扇后面专心看热闹呢，结果火苗莫名其妙就烧到了我脚底下，周婶那双眼睛直勾勾扫了过来。\n\n“咳咳，我什么都没听见……刚才风大。”\n\n我顺手把搪瓷盆往脸前一挡，假装专心挑里头泡着的豆子，顺便把桌底下藏着的油纸伞往里踢了半寸。\n\n“行了行了，我就开个玩笑，别拿这种眼神盯我，我先撤了啊。”\n\n门帘哗啦一响，阿满蹬着三轮车溜得比兔子还快，只留我一个人守着煤球炉硬扛这股冷飕飕的低气压。\n\n好家伙，连着坑了我两次，回头这笔账非记在账本夹首页不可。",
    "undercurrent_chill": "“我不太喜欢把旧东西收进铁皮箱里……不对，应该说是怕打开。”\n\n“也说不上是从哪年养成的毛病，大概还在梧桐巷摆豆浆摊之前就这样了。”\n\n老梁随口念叨的这句话让我低头看了一眼自己掌心那道浅疤，那种磨掉又长出来的粗糙触感让人心里发空。\n\n我也记不太清这印子是哪一回留下的，怎么使劲回想都只剩个模模糊糊的影子，偏偏直觉拼命敲打着我——是不是我当年亲手把最要紧的那张条子烧在煤球炉里了？\n\n刚顺着这个念头往下摸了半步，外头修鞋摊的铁锤突然当当敲了两下，脆响硬生生把思绪截断，那股发冷的感觉一眨眼就散了个干净。",
    "warm_contrast": "我都已经做好被周婶劈头盖脸训半个小时的准备了，结果我平平淡淡丢出那句话，对面那人反倒直接愣在原地。\n\n阿满眼睛瞪得溜圆，手一滑，刚剥开的薄荷糖骨碌碌滚到红漆凳底下去了。\n\n“喂，你没事吧？”我探着脖子瞅这个僵成木头桩子的家伙，实在拿不准她脑子里又转了什么弯。\n\n“没事，麻烦你离我的黄铜秤远点。我怀疑梧桐巷今早刮了什么怪风，别把这毛病传染给我，听着比做白日梦还离谱。”\n\n嘴上嫌弃得要命，弯腰捡糖的时候，她还是顺手把旧电扇往我这边偏了两寸，说话也没刚才那么冲了。",
}

CONTAMINANT_SHIELD_TERMS: tuple[str, ...] = ("阿满", "周婶", "老梁", "陈皮糖", "青瓷缸", "修鞋摊", "梧桐巷", "黄铜秤", "绿胶鞋", "搪瓷盆", "账本夹", "豆浆摊", "煤球炉", "三轮车", "旧电扇", "油纸伞", "算盘珠", "薄荷糖", "红漆凳", "铁皮箱",)

# Meta-instruction & universal structural book-planning terms that must NEVER leak into story prose (all genres!)
PROMPT_META_LEAK_TERMS: tuple[str, ...] = (
    "活人毛边", "毛边感", "毛边", "手打网文", "事实钉子", "章尾钩子", "微跑偏", "表层主戏", "里层暗线",
    "本段硬落实", "绝不写反", "死守站位", "首次落地必解释", "自由舒展",
    "上一拍", "下一拍", "本拍", "先接住", "推进细纲",
    "第1卷", "第2卷", "第3卷", "第4卷", "第5卷", "第6卷", "第7卷", "第8卷", "第9卷", "第10卷",
    "第一卷", "第二卷", "第三卷", "第四卷", "第五卷", "卷末", "章尾", "章纲", "细纲", "大纲",
    "伏笔", "远雷", "金手指", "人设", "男主", "女主", "主角光环", "剧情线", "世界观设定",
)

DEFAULT_CLICHE_SOFT_BANS: tuple[str, ...] = (
    "仿佛", "犹如", "宛如", "好似", "似是", "宛若", "倒像",
    "与此同时", "惊慌失措", "静得只剩", "嗡嗡声", "交织成",
    "嘴角勾起", "眉头紧锁", "瞳孔骤缩", "不由得", "心中暗道",
    "寒气顺着脊椎", "一锅粥", "一片乱麻", "拧成了", "深吸了一口气",
    "物理层面", "教导主任",
)

# Universal AI over-ornamented noir / forced-metaphor / cheap-flirt clichés (all genres, soft-suppressed!)
ORNATE_NOIR_SOFT_BANS: tuple[str, ...] = (
    "烙铁", "碎玻璃", "冰碴", "浓汤", "玫瑰酒", "血腥气", "耳廓",
    "指节", "刀锋", "砧板", "寒光", "骨缝", "活物", "惨白", "嘶鸣",
    "耳根", "泛红", "红透", "呼吸一滞", "呼吸滞住", "喉咙发紧",
    "空气凝固", "抵住下巴", "咽喉", "颤栗", "掠过", "渗出",
)

# Hard-banned AI anatomy / cliché / prompt-meta tokens (-12.0)
HARD_BAN_CLICHE_TERMS: tuple[str, ...] = ("喉结",) + PROMPT_META_LEAK_TERMS

# Calibrated simile-structure cooling: covers Qwen3.5 composite simile tokens so prose matches real 《脑叶》 plain water (1.0-2.0 / 1k chars)
SIMILE_COOLING_TERMS: tuple[str, ...] = (
    "像是", "像是在", "似的", "就像", "如同", "得像", "好像", "仿佛在", "好似在", "倒像是",
    "像被", "像只", "像把", "像个", "像块", "像条", "像根", "像座", "像颗", "像团", "像片",
)
SIMILE_ROOT_CHAR = "像"

# V5.8 "Rough-Voice High-Emotion" soft cooling: gently cools manicured white-glove AI micro-poses (-1.9)
# without banning normal words, freeing budget for raw, unfiltered human emotion ("文笔糙一点，情感饱满一点").
ORNATE_POSE_SOFT_COOL_TERMS: tuple[str, ...] = (
    "指尖", "垂着眼", "顿了顿", "弧度", "摩挲", "泛着", "细微的", "微不可察", "轻笑一声", "勾起",
)

V5_WRITER_PROFILES: dict[str, dict[str, Any]] = {
    "writing_dpo": {
        "model_filename": "Qwen3.5-9B-Writing-DPO-Q4_K_S.gguf",
        "temperature": 0.74,
        "top_p": 0.92,
        "min_p": 0.0,
        "repeat_penalty": 1.04,
        "dry_multiplier": 0.70,
        "dry_base": 1.75,
        "dry_allowed_length": 4,
        "dry_penalty_last_n": 4096,
        "em_dash_bias": -1.8,
        "simile_cool_bias": -4.2,
        "simile_root_bias": -3.5,
        "soft_ban_bias": -3.8,
        "anchor_shield_bias": -12.0,
    },
    "native_9b": {
        "model_filename": "Qwen3.5-9B-Q4_K_M.gguf",
        "temperature": 0.74,
        "top_p": 0.92,
        "min_p": 0.0,
        "repeat_penalty": 1.04,
        "dry_multiplier": 0.70,
        "dry_base": 1.75,
        "dry_allowed_length": 4,
        "dry_penalty_last_n": 4096,
        "em_dash_bias": -1.6,
        "simile_cool_bias": -3.8,
        "simile_root_bias": -3.2,
        "soft_ban_bias": -3.8,
        "anchor_shield_bias": -12.0,
    },
}


@dataclass(frozen=True)
class RelayBlockArtifact:
    block_id: str
    emotion_register: str
    pure_words: int
    paragraphs: int
    elapsed_sec: float
    stop_type: str
    tokens_predicted: int
    anchor_leaks: tuple[str, ...] = ()
    text: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class RelayDraftResult:
    chapter: int
    title: str
    profile: str
    text: str
    blocks: tuple[RelayBlockArtifact, ...]
    metrics: Mapping[str, Any] = field(default_factory=dict)
    anchor_leaks: tuple[str, ...] = ()
    total_sec: float = 0.0
    rehearsals: tuple[dict[str, Any], ...] = ()
    lore_trace: tuple[dict[str, Any], ...] = ()

    def to_dict(self) -> dict[str, Any]:
        return {
            "chapter": self.chapter,
            "title": self.title,
            "profile": self.profile,
            "text": self.text,
            "blocks": [b.to_dict() for b in self.blocks],
            "metrics": dict(self.metrics),
            "anchor_leaks": list(self.anchor_leaks),
            "total_sec": self.total_sec,
            "rehearsals": list(self.rehearsals),
            "lore_trace": list(self.lore_trace),
        }


def _count_cjk_words(text: str) -> int:
    return len(re.findall(r"[\u4e00-\u9fffA-Za-z0-9]", text or ""))


def trim_to_sentence_end(text: str) -> str:
    """Safely trim truncated mid-sentence tails if generation hit n_predict."""
    cleaned = str(text or "").strip()
    if not cleaned:
        return ""
    if cleaned[-1] in "。！？!?…”』】":
        return cleaned
    for idx in range(len(cleaned) - 1, max(-1, len(cleaned) - 160), -1):
        if cleaned[idx] in "。！？!?…”":
            return cleaned[: idx + 1].strip()
    return cleaned


# Unambiguous Traditional-only glyphs + exotic Unicode digits (Persian/Arabic-Indic/Fullwidth/Circled)
# occasionally emitted by Qwen3.5 under strong DRY cooling -> clean Simplified Chinese & ASCII digits (0ms, zero risk)
_TRAD_TO_SIMP_MAP: dict[str, str] = dict(
    zip(
        "戲說這麼為頭門問開關裡實時氣話語體聲聽見覺讓變經過還點動機鎖鍵鏡錯錄鐵銀鐘鏈鋒劍斷壞壓場響臉淚紅紙線細繼續網緊總編號嗎師國圖書寫讀畫筆紙樂",
        "戏说这么为头门问开关里实时气话语体声听见觉让变经过还点动机锁键镜错录铁银钟链锋剑断坏压场响脸泪红纸线细继续网紧总编号吗师国图书写读画笔纸乐",
    )
)
_TRAD_TO_SIMP_MAP.update(zip("۰۱۲۳۴۵۶۷۸۹", "0123456789"))  # Persian / Extended Arabic-Indic
_TRAD_TO_SIMP_MAP.update(zip("٠١٢٣٤٥٦٧٨٩", "0123456789"))  # Arabic-Indic
_TRAD_TO_SIMP_MAP.update(zip("０１２３４５６７８９", "0123456789"))  # Fullwidth
_TRAD_TO_SIMP_MAP.update(zip("⓪①②③④⑤⑥⑦⑧⑨", "0123456789"))  # Circled 0-9
_TRAD_TO_SIMP_MAP.update(
    {chr(0x2469 + idx): str(10 + idx) for idx in range(11)}  # Circled ⑩-⑳ -> 10-20
)
_TRAD_TO_SIMP_TABLE = str.maketrans(_TRAD_TO_SIMP_MAP)


def normalize_traditional_chars(text: str) -> str:
    """Convert unambiguous stray Traditional Chinese glyphs and exotic Unicode digits into clean text."""
    return str(text or "").translate(_TRAD_TO_SIMP_TABLE)


def _sentence_bigram_overlap(a: str, b: str) -> float:
    sa = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", a)
    sb = re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", b)
    if len(sa) < 6 or len(sb) < 6:
        return 0.0
    ba = {sa[i : i + 2] for i in range(len(sa) - 1)}
    bb = {sb[i : i + 2] for i in range(len(sb) - 1)}
    return len(ba & bb) / max(min(len(ba), len(bb)), 1)


def _extract_quoted_cjk(text: str) -> str:
    quotes = re.findall(r"“([^”\n]+)”", text or "")
    return re.sub(r"[^\u4e00-\u9fffA-Za-z0-9]", "", "".join(quotes))


def _strip_prompt_scaffold_blocks(text: str) -> str:
    """Deterministically strip leaked prompt-instruction headers + bullet checklists (e.g. 【本段硬落实...】)."""
    lines = (text or "").splitlines()
    out: list[str] = []
    in_scaffold = False
    header_re = re.compile(r"^\s*【(?:本段硬落实|本拍|硬约束|事实锚点|首次落地必解释|写作纪律|本段要求)[^】\n]*】")
    bullet_re = re.compile(r"^\s*(?:[-*•]|(?:\d+[.、]))\s+")
    meta_bullet_re = re.compile(r"全程第一人称|绝不写反|死守站位|武器与道具归属|角色编号与称谓|不通过通讯频道|绝不要写成系统提示")
    for line in lines:
        s = line.strip()
        if header_re.match(s):
            in_scaffold = True
            continue
        if in_scaffold:
            if not s or bullet_re.match(s):
                continue
            in_scaffold = False
        if bullet_re.match(s) and meta_bullet_re.search(s):
            continue
        out.append(line)
    return "\n".join(out)


# Universal Chinese stopwords exempt from dynamic inter-block overheat cooling (all genres!)
_OVERHEAT_STOPWORDS: frozenset[str] = frozenset({
    "不是", "没有", "什么", "怎么", "自己", "时候", "知道", "看着", "声音", "起来", "一下", "这么", "那个", "这个",
    "一样", "东西", "地方", "现在", "刚才", "已经", "还是", "其实", "不过", "但是", "因为", "所以", "如果", "可以",
    "应该", "只是", "突然", "忽然", "然后", "于是", "最后", "以为", "觉得", "发现", "好像", "有点", "一点", "说话",
    "开口", "抬头", "低头", "转身", "点头", "摇头", "伸手", "抬手", "手里", "手上", "桌上", "门外", "屋里", "里面",
    "外面", "旁边", "面前", "对面", "回头", "继续", "准备", "开始", "问题", "事情", "意思", "表情", "目光", "眼睛",
    "眼神", "手指", "手腕", "嘴角", "呼吸", "心里", "脸上", "身上", "衣服", "袖口", "他们", "她们", "我们", "你们",
    "咱们", "人家", "家伙", "一个", "两个", "三个", "几个", "一声", "一道", "一片", "一只", "一把", "一根", "半步",
    "半寸", "两步", "三秒", "两秒", "轻声", "低声", "冷笑", "笑声", "笑了", "沉默", "安静", "出来", "进来", "下去",
    "上去", "回来", "回去", "过去", "过来", "盯着", "听见", "看见", "想要", "不想", "不能", "不会", "不用", "不要",
    "一定", "可能", "大概", "反正", "算了", "行吧", "好吧", "怎么", "干嘛", "说话", "没说", "没看", "没动", "没接",
})


def detect_block_overheat_tokens(
    text: str,
    *,
    cast_names: Sequence[str] = (),
    cool_threshold: int = 6,
    meltdown_threshold: int = 11,
    phrase_meltdown_threshold: int = 4,
) -> dict[str, list[str]]:
    """Universal, genre-agnostic 0ms detector for autoregressive token-snowball & word-salad loops.

    Works identically across Xianxia (长老/灵气), System (宿主/系统), Sci-fi (机甲/协议),
    Palace (殿下/陛下), and Anomaly (编号/电池) without hardcoding any domain term:
    - ``cool_next``: non-cast 2-char content words appearing >= ``cool_threshold`` times in one block
      (automatically cooled in subsequent blocks so they never snowball);
    - ``meltdown_tokens``: runaway non-cast words appearing >= ``meltdown_threshold`` times in one block
      OR repeated 4-8 char non-name phrases appearing >= ``phrase_meltdown_threshold`` times (triggers
      an immediate single-block retry with targeted cooling!).
    """
    raw = str(text or "")
    if not raw:
        return {"cool_next": [], "meltdown_tokens": [], "repeated_phrases": []}
    cast_set = {str(n).strip() for n in cast_names if len(str(n).strip()) >= 2}
    cast_substrings: set[str] = set()
    for cn in cast_set:
        cast_substrings.add(cn)
        for i in range(max(0, len(cn) - 1)):
            cast_substrings.add(cn[i : i + 2])

    # Count non-overlapping-ish 2-char CJK tokens inside clean CJK runs (skipping pure function chars)
    bad_chars = set("的一了是在不就有这那你我他她它着过得地和与跟把被让给向从到往对也没都还又再很太更最")
    counts_2: dict[str, int] = {}
    for seg in re.findall(r"[\u4e00-\u9fff]{2,}", raw):
        for i in range(len(seg) - 1):
            w = seg[i : i + 2]
            if w in _OVERHEAT_STOPWORDS or w in cast_substrings:
                continue
            if w[0] in bad_chars or w[1] in bad_chars:
                continue
            counts_2[w] = counts_2.get(w, 0) + 1

    cool_next: list[str] = []
    meltdown: list[str] = []
    for w, cnt in sorted(counts_2.items(), key=lambda kv: (-kv[1], kv[0])):
        if cnt >= meltdown_threshold:
            meltdown.append(w)
            cool_next.append(w)
        elif cnt >= cool_threshold:
            cool_next.append(w)

    # Also detect exact 4-8 char non-cast phrase repetition inside a single block (word-salad loops)
    phrase_counts: dict[str, int] = {}
    for clause in re.split(r"[，。！？；：、“”\"'\n\s]+", raw):
        c = clause.strip()
        if 4 <= len(c) <= 18:
            # Check 4-6 char stems (excluding pure character-name mentions)
            stem = c[:6] if len(c) >= 6 else c
            if any(cn == stem for cn in cast_set):
                continue
            phrase_counts[stem] = phrase_counts.get(stem, 0) + 1
    rep_phrases = [
        p for p, cnt in sorted(phrase_counts.items(), key=lambda kv: (-kv[1], kv[0]))
        if cnt >= phrase_meltdown_threshold
    ][:6]
    if rep_phrases and not meltdown:
        # Extract the most salient 2-char non-cast content word from each repeated phrase for targeted retry cooling
        for rp in rep_phrases:
            for seg in re.findall(r"[\u4e00-\u9fff]{2,}", rp):
                for i in range(len(seg) - 1):
                    w = seg[i : i + 2]
                    if w not in _OVERHEAT_STOPWORDS and w not in cast_substrings and w[0] not in bad_chars and w[1] not in bad_chars:
                        if w not in meltdown:
                            meltdown.append(w)
                        break
    # V5.5 Simile-crutch dynamic escalator: catch Qwen3.5's "像是 / 像是在" refuge within a single block
    like_count = raw.count("像是")
    like_ing_count = raw.count("像是在")
    if (like_count >= 2 or like_ing_count >= 2) and "像是" not in cool_next:
        cool_next.insert(0, "像是")
    if (like_count >= 5 or like_ing_count >= 4) and "像是" not in meltdown:
        meltdown.append("像是")

    return {
        "cool_next": cool_next[:10],
        "meltdown_tokens": meltdown[:8],
        "repeated_phrases": rep_phrases,
    }


def _apply_extra_term_cooling(
    backend: Any,
    base_bias: Sequence[Sequence[Any]],
    cool_terms: Mapping[str, float],
    *,
    protected_cast: Sequence[str] = (),
) -> list[list[Any]]:
    """Overlay dynamic per-block overheat cooling onto base logit_bias without harming cast names or pronouns."""
    if not cool_terms:
        return [list(pair) for pair in base_bias]
    bias_map: dict[int, float] = {int(k): float(v) for k, v in base_bias}
    prot_ids: set[int] = set()
    for p in list(protected_cast) + ["她", "他", "我", "你", "我们", "她们", "咱们"]:
        ps = str(p or "").strip()
        if not ps:
            continue
        try:
            res = backend.api("/tokenize", {"content": ps, "add_special": False}, timeout=10)
            for tid in res.get("tokens", ()):
                if isinstance(tid, int):
                    prot_ids.add(tid)
        except Exception:
            pass
    for term, penalty in cool_terms.items():
        ts = str(term or "").strip()
        if len(ts) < 2 or float(penalty) >= -0.05:
            continue
        try:
            res = backend.api("/tokenize", {"content": ts, "add_special": False}, timeout=10)
            tids = [int(t) for t in res.get("tokens", ()) if isinstance(t, int)]
        except Exception:
            tids = []
        # Cool single-token words directly, or the first non-protected token of a 2-token compound
        if len(tids) == 1 and tids[0] not in prot_ids:
            bias_map[tids[0]] = round(min(bias_map.get(tids[0], 0.0), float(penalty)), 2)
        elif len(tids) == 2 and tids[0] not in prot_ids:
            bias_map[tids[0]] = round(min(bias_map.get(tids[0], 0.0), float(penalty) * 0.75), 2)
    return [[tid, val] for tid, val in bias_map.items()]


def _split_brick_wall_paragraph(para: str, *, max_len: int = 130) -> list[str]:
    """Deterministically break long mobile-unfriendly paragraph walls on dialogue or mid-sentence boundaries (0ms)."""
    s = str(para or "").strip()
    if len(s) <= max_len:
        return [s] if s else []
    # 1) Split cleanly between a completed dialogue turn and next narration/dialogue
    s = re.sub(r"([。！？…])”(?=[^，。！？、；：）”\s])", r"\1”\n\n", s)
    s = re.sub(r"([。！？])(?=“(?!编号))", r"\1\n\n", s)
    parts = [p.strip() for p in re.split(r"\n\s*\n+", s) if p.strip()]
    # 2) V5.5 Mobile Breath Split: break remaining >140-char pure-narration walls at a clean sentence boundary near midpoint
    breath_parts: list[str] = []
    for p in parts:
        if len(p) <= max(max_len + 10, 140):
            breath_parts.append(p)
            continue
        # Only split outside quoted dialogue so we never tear a multi-sentence speech in half
        sents: list[str] = []
        buf: list[str] = []
        in_q = False
        for idx, ch in enumerate(p):
            buf.append(ch)
            if ch == "“":
                in_q = True
            elif ch == "”":
                in_q = False
            elif not in_q and ch in "。！？" and (idx + 1 >= len(p) or p[idx + 1] not in "”’」』）)"):
                sents.append("".join(buf).strip())
                buf = []
        if buf:
            tail_s = "".join(buf).strip()
            if tail_s:
                if sents:
                    sents[-1] = sents[-1] + tail_s
                else:
                    sents.append(tail_s)
        if len(sents) >= 2:
            half = len(p) / 2.0
            best_i = 1
            best_dist = abs(len(sents[0]) - half)
            acc = 0
            for si in range(1, len(sents)):
                acc += len(sents[si - 1])
                dist = abs(acc - half)
                if dist < best_dist:
                    best_dist = dist
                    best_i = si
            left = "".join(sents[:best_i]).strip()
            right = "".join(sents[best_i:]).strip()
            if len(left) >= 24 and len(right) >= 24:
                breath_parts.extend([left, right])
            else:
                breath_parts.append(p)
        else:
            breath_parts.append(p)
    # 3) Merge tiny accidental fragments (<18 chars non-dialogue) back into neighbor
    merged: list[str] = []
    for p in breath_parts:
        if merged and len(p) < 18 and "“" not in p and "”" not in p and len(merged[-1]) + len(p) <= max_len:
            merged[-1] = merged[-1] + p
        else:
            merged.append(p)
    return merged


def clean_relay_output(raw_text: str, *, prev_tail: str = "") -> str:
    """Strip stray think tags, leaked prompt scaffolds, markdown bold, Traditional slips, or duplicated seam sentences."""
    text = str(raw_text or "")
    if "</think>" in text:
        text = text.split("</think>", 1)[1]
    text = text.replace("<think>", "").replace("【本章完】", "").strip()
    text = _strip_prompt_scaffold_blocks(text).strip()
    # Strip stray Markdown bold/italic/inline-code markers (**...**, *...*, `...`) so prose stays pure novel text
    text = re.sub(r"\*\*([^\*\n]{1,60})\*\*", r"\1", text)
    text = re.sub(r"(?<!\*)\*([^\*\n]{1,120})\*(?!\*)", r"\1", text)
    text = re.sub(r"`([^`\n]{1,60})`", r"\1", text)
    # Normalize unambiguous stray Traditional glyphs (e.g. 儿戲 -> 儿戏)
    text = normalize_traditional_chars(text)
    # Normalize stray ASCII/mixed dialogue quotes into Chinese “...”
    text = normalize_chinese_quotes(text)
    # Split accidentally space-merged speaker turns (`……。” “……`) into clean paragraphs
    text = re.sub(r"”[ \t]+“", "”\n\n“", text)
    # Deduplicate if model echoed the last paragraph, last sentence, OR penultimate-paragraph opening dialogue of previous block
    if prev_tail:
        tail_clean = normalize_chinese_quotes(prev_tail)
        tail_candidates: list[str] = []
        raw_tail_paras = [p.strip() for p in re.split(r"\n+", tail_clean) if len(p.strip()) >= 8]
        if raw_tail_paras:
            # Check full closing paragraph FIRST so multi-clause dialogue lines ("走。"老赵……"……！") strip cleanly!
            tail_candidates.append(raw_tail_paras[-1])
        for pat in (r"[。！？\n]+", r"[。！？，；\n]+"):
            parts = [s.strip() for s in re.split(pat, tail_clean) if len(s.strip()) >= 8]
            if parts and parts[-1] not in tail_candidates:
                tail_candidates.append(parts[-1])
        for cand in tail_candidates:
            if text.startswith(cand):
                text = text[len(cand) :].lstrip("。！？!?，；…\n ")
                break
        # Broader 2-paragraph seam echo check (catches Block N opening paras 0-1 re-asking Block N-1's closing dialogue)
        paras_pre = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
        if paras_pre:
            prev_paras = [p.strip() for p in re.split(r"\n+", tail_clean) if p.strip()][-2:]
            prev_quotes = [_extract_quoted_cjk(pp) for pp in prev_paras]

            def _is_seam_echo(cand_p: str) -> bool:
                m_q = re.match(r"^(“[^”\n]{5,24}”)", cand_p)
                cq = _extract_quoted_cjk(cand_p)
                for pp, pq in zip(prev_paras, prev_quotes):
                    if m_q and m_q.group(1) in pp and _sentence_bigram_overlap(cand_p, pp) >= 0.42:
                        return True
                    if _sentence_bigram_overlap(cand_p, pp) >= 0.62:
                        return True
                    if len(cq) >= 10 and len(pq) >= 10 and _sentence_bigram_overlap(cq, pq) >= 0.58:
                        return True
                return False

            kept_pre: list[str] = []
            for p_idx, cand_p in enumerate(paras_pre):
                if ((p_idx == 0 and len(paras_pre) >= 2) or (p_idx == 1 and len(paras_pre) >= 3)) and _is_seam_echo(cand_p):
                    continue
                kept_pre.append(cand_p)
            if len(kept_pre) != len(paras_pre) and kept_pre:
                text = "\n\n".join(kept_pre)
    # Normalize blank lines to single empty line between paragraphs, split any collapsed brick walls, and drop stray non-dialogue orphan fragments (<=6 chars)
    raw_paras = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    paras: list[str] = []
    for rp in raw_paras:
        paras.extend(_split_brick_wall_paragraph(rp))
    if prev_tail and paras and len(paras[0]) <= 6 and not any(q in paras[0] for q in "“\"「！？"):
        paras = paras[1:]
    return "\n\n".join(paras)


def build_pink_elephant_logit_bias(
    backend: Any,
    tracker: OnlinePenaltyTracker,
    *,
    protected_names: Sequence[str],
    profile_name: str = "writing_dpo",
    extra_soft_bans: Sequence[str] = (),
    extra_shield_terms: Sequence[str] = (),
    rough_emotional_voice: bool = False,
    ornate_pose_cool_terms: Sequence[str] = (),
) -> list[list[Any]]:
    """Build llama-server ``logit_bias`` array combining anchor shield, cliché bans, and em-dash control."""
    cfg = V5_WRITER_PROFILES.get(profile_name, V5_WRITER_PROFILES["writing_dpo"])
    protected = list(dict.fromkeys(
        [str(x).strip() for x in protected_names if str(x).strip()]
        + ["她", "他", "我", "你", "我们", "咱们"]
    ))
    soft_bans = list(dict.fromkeys(
        list(DEFAULT_CLICHE_SOFT_BANS)
        + [t for t in ORNATE_NOIR_SOFT_BANS if t not in protected]
        + [t for t in DESIGN_DOC_JARGON_TERMS if t not in protected]
        + [str(x).strip() for x in extra_soft_bans if str(x).strip()]
    ))
    merged_shields = tuple(dict.fromkeys(
        list(CONTAMINANT_SHIELD_TERMS)
        + list(HARD_BAN_CLICHE_TERMS)
        + [str(x).strip() for x in extra_shield_terms if str(x).strip() and str(x).strip() not in protected]
    ))
    bias_fn = tracker.make_logit_bias_builder(
        protected_names=protected,
        extra_shield_terms=merged_shields,
        extra_shield_bias=float(cfg["anchor_shield_bias"]),
        include_modern_shield=False,
        soft_ban_terms=soft_bans,
        soft_ban_bias=float(cfg["soft_ban_bias"]),
    )
    bias_map: dict[str, float] = dict(bias_fn(backend))

    # V5.8 opt-in Rough-Voice High-Emotion gentle cooling on manicured white-glove micro-poses (-1.9)
    if rough_emotional_voice:
        pose_terms = tuple(ornate_pose_cool_terms) if ornate_pose_cool_terms else ORNATE_POSE_SOFT_COOL_TERMS
        prot_ids_pose: set[int] = set()
        for pn in protected:
            try:
                res = backend.api("/tokenize", {"content": pn, "add_special": False}, timeout=20)
                for tid in res.get("tokens", ()):
                    if isinstance(tid, int):
                        prot_ids_pose.add(tid)
            except Exception:
                pass
        for term in pose_terms:
            if not term or term in protected:
                continue
            try:
                res = backend.api("/tokenize", {"content": term, "add_special": False}, timeout=20)
                tids = [int(t) for t in res.get("tokens", ()) if isinstance(t, int)]
            except Exception:
                tids = []
            if tids and tids[0] not in prot_ids_pose:
                k = str(tids[0])
                bias_map[k] = round(min(bias_map.get(k, 0.0), -1.9), 2)

    # Directly suppress em-dash ("——") token(s) to cure Writing-DPO's English punctuation tic
    em_bias = float(cfg.get("em_dash_bias", -2.8))
    if em_bias < -0.05:
        try:
            res = backend.api("/tokenize", {"content": "——", "add_special": False}, timeout=20)
            for tid in res.get("tokens", ()):
                if isinstance(tid, int):
                    k = str(tid)
                    bias_map[k] = round(min(bias_map.get(k, 0.0), em_bias), 2)
        except Exception:
            pass

    # Cool Writing-DPO's frequent simile frames ("像是/像有人/像被/似的/就像") without hurting normal prose
    sim_bias = float(cfg.get("simile_cool_bias", -2.4))
    if sim_bias < -0.05:
        prot_ids: set[int] = set()
        for pn in protected:
            try:
                res = backend.api("/tokenize", {"content": pn, "add_special": False}, timeout=20)
                for tid in res.get("tokens", ()):
                    if isinstance(tid, int):
                        prot_ids.add(tid)
            except Exception:
                pass
        for phrase in SIMILE_COOLING_TERMS:
            try:
                res = backend.api("/tokenize", {"content": phrase, "add_special": False}, timeout=20)
                tids = [int(t) for t in res.get("tokens", ()) if isinstance(t, int)]
            except Exception:
                tids = []
            # Penalize 1-token simile words directly AND 2-token composite simile words (e.g. Qwen3.5 BPE "像"+"是")
            if len(tids) == 1 and tids[0] not in prot_ids:
                k = str(tids[0])
                bias_map[k] = round(min(bias_map.get(k, 0.0), sim_bias), 2)
            elif len(tids) in (2, 3) and tids[0] not in prot_ids and phrase in ("像是", "像是在", "似的", "就像", "好像", "倒像是"):
                k = str(tids[0])
                bias_map[k] = round(min(bias_map.get(k, 0.0), sim_bias * 0.85), 2)
        root_bias = float(cfg.get("simile_root_bias", -1.6))
        if root_bias < -0.05 and not any(SIMILE_ROOT_CHAR in pn for pn in protected):
            try:
                res = backend.api("/tokenize", {"content": SIMILE_ROOT_CHAR, "add_special": False}, timeout=20)
                tids = [int(t) for t in res.get("tokens", ()) if isinstance(t, int)]
            except Exception:
                tids = []
            if len(tids) == 1 and tids[0] not in prot_ids:
                k = str(tids[0])
                bias_map[k] = round(min(bias_map.get(k, 0.0), root_bias), 2)

    return [[int(k), float(v)] for k, v in bias_map.items()]


def build_relay_block_prompt(
    *,
    plan: DramaticChapterPlan,
    block: DramaticSceneBlock,
    block_index: int,
    total_blocks: int,
    book_title: str,
    world_context: str,
    prev_tail: str = "",
    scene_packet_note: str = "",
    lorebook_note: str = "",
    rehearsal_note: str = "",
    use_opening_seed: bool = True,
    cadence_override: str = "",
    rough_emotional_voice: bool = False,
    emotional_note: str = "",
) -> tuple[str, str, str]:
    """Return ``(user_prompt, closed_think_prefill, prose_seed_prefill)`` for one relay block."""
    is_first = block_index == 1
    is_last = block_index == total_blocks

    # 1) Casual, low-friction user prompt (zero 46KB walls, zero negative-ban lists)
    is_fp = getattr(plan, "pov_mode", "third_person_close") == "first_person"
    protag = str(getattr(plan, "protagonist_name", "") or "").strip()
    pov_user_line = (
        f"视角铁律：全程使用【第一人称“我”】叙述（“我”就是主角「{protag or '主角'}」本人，所有动作、吐槽、内心戏和旁白都用“我”，绝不能在旁白里用第三人称称呼自己）。"
        if is_fp
        else "视角铁律：全程使用【第三人称紧贴主角】叙述，旁白绝不能出现“我”（仅双引号对白内允许用“我”）。"
    )
    user_parts = [
        f"敲《{book_title}》第 {plan.chapter} 章的第 {block_index}/{total_blocks} 段正文（约 {block.target_words} 纯汉字，直接出正文，不要标题，不要写【本章完】）。",
        pov_user_line,
        f"\n场景：{block.location}｜现场人物：{'、'.join(block.present_cast)}"
        + (f"｜通讯频道声音：{'、'.join(block.offstage_voices)}" if block.offstage_voices else ""),
    ]
    if world_context.strip():
        user_parts.append(f"背景提醒：{world_context.strip()}")
    if plan.jargon_budget:
        user_parts.append("本场最多自然带到这些概念词（用大白话写清利害）：" + "、".join(plan.jargon_budget))
    if is_first and plan.opening_300_hook:
        user_parts.append(f"开篇入局：{plan.opening_300_hook}")
    if is_first and plan.prev_hook_resolution:
        user_parts.append(f"先接住上章钩子：{plan.prev_hook_resolution}")
    if prev_tail.strip():
        tail_paras = [p.strip() for p in re.split(r"\n\s*\n+", prev_tail.strip()) if p.strip()]
        clean_tail = "\n\n".join(tail_paras[-2:])
        user_parts.append(
            f"\n紧接下面这段刚刚写完的正文时间线严格往下续写（直接开启全新下一秒动作或对话，绝不重复前文最后两句，也绝不能倒序重演上段已经说过或反驳过的提议与台词！）：\n{clean_tail}"
        )

    user_parts.append(f"\n这一段专心演透这件事：{block.surface_play}")
    if block.petty_subtext:
        user_parts.append("人物当下私心：" + "；".join(block.petty_subtext))
    if block.micro_detours:
        user_parts.append("顺手揉进这些生活碎节拍：" + "；".join(block.micro_detours))
    if block.dialogue_asymmetry:
        user_parts.append(f"对话错频感：{block.dialogue_asymmetry}")
    if block.undercurrent_slip:
        user_parts.append(f"暗线只顺嘴漏半截：{block.undercurrent_slip}")
    if lorebook_note.strip():
        user_parts.append("\n" + lorebook_note.strip())
    if rehearsal_note.strip():
        user_parts.append("\n" + rehearsal_note.strip())
    if scene_packet_note.strip():
        user_parts.append(f"世界状态与试演边界：{scene_packet_note.strip()}")
    if emotional_note.strip():
        user_parts.append("\n" + emotional_note.strip())
    if is_last:
        user_parts.append(
            f"\n本段是本章收尾，最后 1–2 句干净利落落地这个章尾钩子就停笔：{plan.chapter_hook.hook_payload}"
        )
    else:
        user_parts.append("\n写完这一段拉扯留个活口就行，不用急着收尾，后面还有下一段。")

    user_prompt = "\n".join(user_parts)

    # 2) Compact closed <think> with matched raw human cadence + plain-Chinese Fact Nails
    cadence_bank = HUMAN_CADENCE_FIRST_PERSON if is_fp else HUMAN_CADENCE_BY_REGISTER
    cadence = (
        cadence_override.strip()
        if cadence_override.strip()
        else cadence_bank.get(block.emotion_register, cadence_bank["banter_friction"])
    )
    nails_text = "\n".join(f"- {n}" for n in block.fact_nails)
    pov_think_line = (
        f"记住：全程死守第一人称“我”视角（“我”即{protag or '主角'}，旁白绝不切成第三人称），直接贴着“我”的嘴硬脑内吐槽写，"
        if is_fp
        else "记住：全程死守第三人称紧贴主角视角（旁白绝不漏出“我”），"
    )
    rough_voice_think = (
        "【V5.8 糙笔真情铁律】故意把文笔放糙、放直、放满真情绪！别端着架子写精致散文，别给每句对白硬塞“指尖敲桌/垂着眼/顿了顿/台灯映影子”这种摆拍微动作；"
        "句子宁可大白话、带点口语碎碎念和直白感叹，也要把人物当下滚烫的委屈、慌张、发狠、护短和心里话痛痛快快砸出来，绝不端着敷衍！"
        if rough_emotional_voice
        else ""
    )
    intimacy_lock_think = ""
    if emotional_note and "情感与亲密对象死锁" in emotional_note:
        for _ln in emotional_note.splitlines():
            if "情感与亲密对象死锁" in _ln:
                intimacy_lock_think = _ln.strip() + " "
                break
    think_prefill = (
        f"{cadence}\n\n"
        f"【本段硬事实（绝不写反，死守站位与逻辑）】\n{nails_text}\n\n"
        f"嗯，把文字当成最平庸、最素净、最顺口的白开水来写（放开写足约 {block.target_words} 字，绝不赶场压缩！）："
        f"{pov_think_line}"
        f"{rough_voice_think}"
        f"{intimacy_lock_think}"
        f"95% 的句子就老老实实直白写谁干了什么、说了什么、心里怎么犯嘀咕，自然多带点“其实、不过、反正、大概、行吧、算了”这类平时说话的口语连接；"
        f"真遇到压抑或大场面，只用一句直白具象的大画面一笔点完就收，绝不往上叠花哨修饰，也绝不写“耳根发红/呼吸一滞/刀抵下巴”这种俗套；"
        f"段落保持 35–75 字的手机端透气长度（绝不写成 150 字砖头长段），双人在场保持 35%–45% 活人对话摩擦；绝不塞入程序/策划案黑话或英文单词（如 fifth/layer/hall）；"
        f"严禁用“像是在确认什么/像是在等什么/像是在提醒我”这类心理翻译腔，直接写具体动作让读者自己品；"
        f"人物平时说话和旁白一律优先直呼人名或“你/我/她”，少重复头衔、代号、手腕动作或已断旧道具，同一个物件隔两句就换顺口说法（如“它/这玩意儿”）绝不原地复读；"
        f"凡是读者第一次见的专属道具、规矩或新登场人物，顺着动作或吐槽用一两句大白话演清用途或外形与旧关系；全章严格只允许提及上面硬事实里列出的在场角色与身份，绝不凭空编造名单外的陌生路人；"
        f"严格承接上段末尾时间线往下演，绝不重复或倒序重演上段刚说过/反驳过的台词，武器道具严格归属本人，现场角色绝不切回通讯频道。"
        + (f"最后一定要把收尾悬念「{plan.chapter_hook.hook_payload}」实打实写出来再停笔。" if is_last else "自然停在冲突过渡口。")
        + "开敲。\n</think>\n\n"
    )

    # 3) Prose prefill right after </think>\n\n:
    #    - Block 1: optional 1-2 sentence free-indirect opening_seed (included in output).
    #    - Block 2..N: assistant-stream seam continuation using the exact last paragraph of the
    #      previous block (NOT re-included in Block N's output), eliminating paraphrase replay at seams!
    prose_seed = ""
    if is_first and use_opening_seed and block.opening_seed.strip():
        seed_paras = [p.strip() for p in re.split(r"\n+", block.opening_seed.strip()) if p.strip()]
        prose_seed = "\n\n".join(seed_paras) + "\n\n"
    elif not is_first and prev_tail.strip():
        tail_paras = [p.strip() for p in re.split(r"\n\s*\n+", prev_tail.strip()) if p.strip()]
        if tail_paras:
            prose_seed = tail_paras[-1] + "\n\n"

    return user_prompt, think_prefill, prose_seed


class CoTRelayWriter:
    """Executes V5 short-range CoT-polluted block-by-block drafting over a llama-server client."""

    def __init__(
        self,
        backend: Any,
        *,
        tracker: OnlinePenaltyTracker,
        profile: str = "writing_dpo",
        seed: int = 42061,
    ) -> None:
        if profile not in V5_WRITER_PROFILES:
            raise ValueError(f"unknown_v5_writer_profile:{profile}")
        self.backend = backend
        self.tracker = tracker
        self.profile = profile
        self.cfg = dict(V5_WRITER_PROFILES[profile])
        self.seed = int(seed)

    def _apply_template_prefix(self, user_prompt: str) -> str:
        res = self.backend.api("/apply-template", {"messages": [{"role": "user", "content": user_prompt}]})
        prompt = str(res.get("prompt") or "")
        for suffix in ("<think>\n\n</think>\n\n", "<think>\n\n</think>\n"):
            if prompt.endswith(suffix):
                prompt = prompt[: -len(suffix)] + "<think>\n"
                break
        if not prompt.endswith("<think>\n"):
            prompt = prompt + "<think>\n"
        return prompt

    def polish_block_flow(
        self,
        *,
        block_text: str,
        block: DramaticSceneBlock,
        plan: DramaticChapterPlan,
        book_title: str,
        logit_bias: list[list[Any]],
        protected_names: Sequence[str],
        block_index: int,
    ) -> str:
        """V5.3 Free-Flow Writing-DPO Loosening Pass: breaks dense walls into breathing 35-55 char
        《脑叶》 short paragraphs, smooths stiff transitions, and allows natural expansion (0.85x-1.50x)
        while atomically preserving every plot beat, protected name, POV lock, and grounded concept.
        """
        orig = str(block_text or "").strip()
        orig_words = _count_cjk_words(orig)
        if orig_words < 180:
            return orig
        is_fp = getattr(plan, "pov_mode", "third_person_close") == "first_person"
        protag = str(getattr(plan, "protagonist_name", "") or "").strip()
        pov_line = (
            f"死守第一人称“我”（即{protag or '主角'}），绝不切回第三人称自称。"
            if is_fp
            else "死守第三人称紧贴主角视角，旁白绝不出现“我”。"
        )
        cadence_bank = HUMAN_CADENCE_FIRST_PERSON if is_fp else HUMAN_CADENCE_BY_REGISTER
        cadence = cadence_bank.get(block.emotion_register, cadence_bank["banter_friction"])
        user_prompt = (
            f"你是资深网文精修主编，请把《{book_title}》第 {plan.chapter} 章下面这一拍正文放开手脚做一次【活人语感舒展润色】：\n"
            f"1. {pov_line}\n"
            "2. 把过密、发紧、像赶场的大段拆松成 **35–65 字透气自然段**，全拍最多留 2–3 处单句心理停顿（如“不对。”“我不想这样……”），**严禁拆成一行三五个字的断句诗/分行诗，绝不允许连续超过两段短于 15 字**！补足生硬跳跃处的微动作、眼神和自然口语衔接；\n"
            "3. **字数完全放开，绝不删减情节或对白**，可自然舒展拉长 10%–35% 让呼吸感彻底活过来；\n"
            "4. 严守原剧情事件、道具归属、编号和已解释的规则大白话，绝不改成文艺腔/播报腔，也绝不塞入策划案黑话！直接输出润色后的完整该拍正文：\n\n"
            f"【待舒展润色的原拍正文】\n{orig}"
        )
        think_prefill = (
            f"先找一下真人松弛、短段透气的网文手感和节奏：\n{cadence}\n\n"
            f"好，现在放开把上面这拍初稿的生硬感和赶场感彻底揉开、拆成 35–65 字舒服自然段（绝不写成一行三五个字的断句诗！），把衔接和微表情补活，"
            f"{pov_line}绝不丢掉任何关键人物、道具和原剧情转折，绝不写文艺腔。直接开始输出润色正文：\n</think>\n\n"
        )
        full_prompt = self._apply_template_prefix(user_prompt) + think_prefill
        n_predict = max(1350, min(2200, int(orig_words * 1.85)))
        raw_out, meta = self.backend.completion(
            full_prompt,
            temperature=0.72,
            top_p=0.92,
            min_p=0.0,
            repeat_penalty=1.03,
            dry_multiplier=0.55,
            dry_base=1.75,
            dry_allowed_length=4,
            dry_penalty_last_n=4096,
            logit_bias=logit_bias,
            stop=["<|im_end|>", "<|endoftext|>"],
            n_predict=n_predict,
            seed=self.seed + 700 + block_index * 23,
        )
        cleaned = clean_relay_output(raw_out)
        if str(meta.get("stop_type") or "") == "limit" or (cleaned and cleaned[-1] not in "。！？!?…”』】"):
            cleaned = trim_to_sentence_end(cleaned)
        new_words = _count_cjk_words(cleaned)
        ratio = new_words / max(orig_words, 1)
        if ratio < 0.80 or ratio > 1.58:
            return orig
        # Guard: reject poem-style over-fragmentation (e.g. Block 4 splitting into 5-char vertical lines)
        c_paras = [p.strip() for p in re.split(r"\n\s*\n+", cleaned) if p.strip()]
        if len(c_paras) >= 8:
            p_lens = sorted(_count_cjk_words(p) for p in c_paras)
            median_len = p_lens[len(p_lens) // 2]
            tiny_ratio = sum(1 for x in p_lens if x <= 15) / len(p_lens)
            if median_len < 24 or tiny_ratio > 0.36:
                return orig
        # Guard: never drop any protected entity that appeared in the original block
        for pn in protected_names:
            p = str(pn).strip()
            if len(p) >= 2 and p in orig and p not in cleaned:
                return orig
        # Guard: never introduce anchor leaks or design-doc jargon
        prot_set = {str(x).strip() for x in protected_names if str(x).strip()}
        if any(w in cleaned and w not in prot_set for w in (CONTAMINANT_SHIELD_TERMS + PROMPT_META_LEAK_TERMS + DESIGN_DOC_JARGON_TERMS)):
            return orig
        return cleaned

    def draft_chapter(
        self,
        plan: DramaticChapterPlan,
        *,
        book_title: str,
        world_context: str = "",
        protected_names: Sequence[str] = (),
        scene_packet_note: str = "",
        extra_soft_bans: Sequence[str] = (),
        use_opening_seed: bool = True,
        enable_flow_polish: bool = False,
        lorebook: DynamicLorebook | None = None,
        enable_rehearsal: bool = False,
        force_rehearsal_blocks: Sequence[int] = (),
        rehearsal_turns: int = 6,
        precomputed_rehearsals: Mapping[int, str] | None = None,
        book_corpus_pack: Any = None,
        rough_emotional_voice: bool = False,
        emotional_note: str = "",
    ) -> RelayDraftResult:
        t_all = time.monotonic()
        # Automatically protect every cast/jargon name in the plan so decode shield never touches them
        auto_protected: list[str] = list(protected_names)
        for blk in plan.blocks:
            auto_protected.extend(blk.present_cast)
            auto_protected.extend(blk.offstage_voices)
        auto_protected.extend(plan.jargon_budget)
        pack_shields: tuple[str, ...] = tuple(getattr(book_corpus_pack, "shield_terms", ()) or ())
        pack_pose_cool: tuple[str, ...] = tuple(getattr(book_corpus_pack, "ornate_pose_cool_terms", ()) or ())
        use_rough = bool(rough_emotional_voice or (book_corpus_pack is not None and getattr(book_corpus_pack, "rough_voice_enabled", False)))
        logit_bias = build_pink_elephant_logit_bias(
            self.backend,
            self.tracker,
            protected_names=auto_protected,
            profile_name=self.profile,
            extra_soft_bans=extra_soft_bans,
            extra_shield_terms=pack_shields,
            rough_emotional_voice=use_rough,
            ornate_pose_cool_terms=pack_pose_cool,
        )

        block_artifacts: list[RelayBlockArtifact] = []
        assembled_parts: list[str] = []
        prev_tail = ""
        rehearsals_out: list[dict[str, Any]] = []
        lore_trace_out: list[dict[str, Any]] = []
        rehearsed_count = 0
        force_reh_set = {int(x) for x in (force_rehearsal_blocks or ())}
        # V5.4.2 Universal Dynamic Inter-Block Overheat Cooling (genre-agnostic!)
        chapter_cast_names: list[str] = []
        for blk_c in plan.blocks:
            for cn in list(blk_c.present_cast) + list(blk_c.offstage_voices):
                if cn and cn not in chapter_cast_names:
                    chapter_cast_names.append(cn)
        if plan.protagonist_name and plan.protagonist_name not in chapter_cast_names:
            chapter_cast_names.append(plan.protagonist_name)
        dynamic_cool_map: dict[str, float] = {}

        total = len(plan.blocks)
        for idx, blk in enumerate(plan.blocks, 1):
            # V5.6 Stage A: 0ms Dynamic Lorebook retrieval + retired-prop ghost suppression
            lore_note = ""
            retired_cool_terms: tuple[str, ...] = ()
            if lorebook is not None:
                lore_sel = lorebook.select_for_block(
                    present_cast=blk.present_cast,
                    offstage_voices=blk.offstage_voices,
                    location=blk.location,
                    query_text=f"{blk.surface_play} {blk.undercurrent_slip} {' '.join(blk.fact_nails)}",
                )
                lore_note = lore_sel.prompt_note
                retired_cool_terms = lore_sel.retired_cool_terms
                lore_trace_out.append({"block_id": blk.block_id, **lore_sel.to_dict()})

            # V5.6 Stage B: Optional Asymmetric-Information Dual-Actor Blind Rehearsal (with 0ms quality gate!)
            rehearsal_note = str((precomputed_rehearsals or {}).get(idx) or "")
            if not rehearsal_note:
                run_reh, prop_free = should_rehearse_block(
                    plan,
                    blk,
                    block_index=idx,
                    already_rehearsed_in_chapter=rehearsed_count,
                    force=(idx in force_reh_set),
                )
                if (enable_rehearsal or idx in force_reh_set) and run_reh:
                    try:
                        actor_a, actor_b = build_actor_mind_cards(
                            block=blk,
                            lorebook=lorebook,
                            protagonist_name=plan.protagonist_name,
                        )
                        rehearser = AsymmetricActorRehearsal(self.backend, seed=self.seed + idx * 53)
                        transcript = rehearser.rehearse(
                            chapter=plan.chapter,
                            block_id=blk.block_id,
                            location=blk.location,
                            shared_situation=blk.surface_play,
                            actor_a=actor_a,
                            actor_b=actor_b,
                            turns=rehearsal_turns,
                            prop_free_mode=prop_free,
                            logit_bias=logit_bias,
                        )
                        if transcript.is_clean():
                            rehearsal_note = transcript.format_for_writer()
                            rehearsals_out.append(transcript.to_dict())
                            rehearsed_count += 1
                    except Exception:
                        rehearsal_note = ""

            cadence_ov = (
                str(book_corpus_pack.get_brain_slice(blk.emotion_register) or "")
                if book_corpus_pack is not None and hasattr(book_corpus_pack, "get_brain_slice")
                else ""
            )
            user_prompt, think_prefill, prose_seed = build_relay_block_prompt(
                plan=plan,
                block=blk,
                block_index=idx,
                total_blocks=total,
                book_title=book_title,
                world_context=world_context,
                prev_tail=prev_tail,
                scene_packet_note=scene_packet_note,
                lorebook_note=lore_note,
                rehearsal_note=rehearsal_note,
                use_opening_seed=use_opening_seed,
                cadence_override=cadence_ov,
                rough_emotional_voice=use_rough,
                emotional_note=emotional_note,
            )
            full_prompt = self._apply_template_prefix(user_prompt) + think_prefill + prose_seed
            # Token budget proportional to block target_words; generous headroom so Writing-DPO never feels cramped
            is_last_block = idx == total
            n_predict = (
                max(1300, min(2050, int(blk.target_words * 1.75)))
                if is_last_block
                else max(1150, min(1850, int(blk.target_words * 1.60)))
            )
            # Extract allowed numeric IDs mentioned in this block's fact_nails / plan so phantom-ID spirals trigger a clean single retry
            allowed_block_ids = set(re.findall(r"(?:编号|代号)\s*([0-9]{1,3})", "\n".join(blk.fact_nails) + "\n" + blk.surface_play))
            t0 = time.monotonic()
            cleaned = ""
            meta: dict[str, Any] = {}
            retry_extra_cool: dict[str, float] = {}
            for blk_attempt in range(2):
                merged_cool = dict(dynamic_cool_map)
                for rterm in retired_cool_terms:
                    merged_cool[rterm] = min(merged_cool.get(rterm, 0.0), -2.8)
                for rt, rv in retry_extra_cool.items():
                    merged_cool[rt] = min(merged_cool.get(rt, 0.0), rv)
                block_bias = _apply_extra_term_cooling(
                    self.backend, logit_bias, merged_cool, protected_cast=chapter_cast_names
                )
                raw_out, meta = self.backend.completion(
                    full_prompt,
                    temperature=self.cfg["temperature"] + blk_attempt * 0.04,
                    top_p=self.cfg["top_p"],
                    min_p=self.cfg["min_p"],
                    repeat_penalty=self.cfg["repeat_penalty"],
                    dry_multiplier=self.cfg["dry_multiplier"],
                    dry_base=self.cfg["dry_base"],
                    dry_allowed_length=self.cfg["dry_allowed_length"],
                    dry_penalty_last_n=self.cfg["dry_penalty_last_n"],
                    logit_bias=block_bias,
                    stop=["<|im_end|>", "<|endoftext|>"],
                    n_predict=n_predict,
                    seed=self.seed + idx * 17 + blk_attempt * 131,
                )
                # For Block 1, prose_seed is the opening_seed (keep in output).
                # For Block 2..N, prose_seed is the previous block's final paragraph (seam bridge only; do not duplicate).
                combined = (prose_seed + raw_out).strip() if idx == 1 else raw_out.strip()
                cleaned = clean_relay_output(combined, prev_tail=prev_tail)
                # Always guard against unfinished cut-off endings (whether limit-stopped or stray trailing fragment)
                if str(meta.get("stop_type") or "") == "limit" or (cleaned and cleaned[-1] not in "。！？!?…”』】"):
                    cleaned = trim_to_sentence_end(cleaned)
                # Guard against collapsed 1-paragraph brick wall, phantom-ID subplot, OR universal token/phrase meltdown!
                c_paras = [p for p in cleaned.split("\n\n") if p.strip()]
                c_words = _count_cjk_words(cleaned)
                is_brick_wall = c_words >= 320 and len(c_paras) <= 2
                phantom_hits = 0
                if allowed_block_ids:
                    for found_id in re.findall(r"(?:编号|代号)\s*([0-9]{1,3})", cleaned):
                        if found_id not in allowed_block_ids:
                            phantom_hits += 1
                oh = detect_block_overheat_tokens(cleaned, cast_names=chapter_cast_names)
                has_meltdown = bool(oh["meltdown_tokens"] or oh["repeated_phrases"])
                if blk_attempt == 0 and (is_brick_wall or phantom_hits >= 3 or has_meltdown):
                    for mt in oh["meltdown_tokens"]:
                        retry_extra_cool[mt] = -4.6
                    continue
                # Carry over mild dynamic cooling for any non-cast word that appeared >= 6 times in this block!
                for ct in oh["cool_next"]:
                    prev_pen = dynamic_cool_map.get(ct, 0.0)
                    dynamic_cool_map[ct] = round(max(-4.5, prev_pen - 1.4 if prev_pen < 0 else -3.0), 2)
                break
            # Optional V5.3 Free-Flow Loosening Pass right on the already-loaded Writing-DPO model!
            if enable_flow_polish:
                cleaned = self.polish_block_flow(
                    block_text=cleaned,
                    block=blk,
                    plan=plan,
                    book_title=book_title,
                    logit_bias=logit_bias,
                    protected_names=auto_protected,
                    block_index=idx,
                )
            sec = round(time.monotonic() - t0, 1)
            all_shield_check = tuple(dict.fromkeys(list(CONTAMINANT_SHIELD_TERMS) + list(pack_shields) + list(PROMPT_META_LEAK_TERMS)))
            leaks = tuple(
                w for w in all_shield_check
                if w in cleaned and w not in auto_protected
            )
            paras = [p for p in cleaned.split("\n\n") if p.strip()]
            block_artifacts.append(RelayBlockArtifact(
                block_id=blk.block_id,
                emotion_register=blk.emotion_register,
                pure_words=_count_cjk_words(cleaned),
                paragraphs=len(paras),
                elapsed_sec=sec,
                stop_type=str(meta.get("stop_type") or ""),
                tokens_predicted=int(meta.get("tokens_predicted") or 0),
                anchor_leaks=leaks,
                text=cleaned,
            ))
            assembled_parts.append(cleaned)
            # Keep last 2 complete paragraphs as clean seam context (no mid-sentence slicing!)
            prev_tail = "\n\n".join(paras[-2:]) if paras else cleaned[-320:]

        full_text = "\n\n".join(part for part in assembled_parts if part)
        all_leaks = tuple(dict.fromkeys(w for b in block_artifacts for w in b.anchor_leaks))
        metrics = self.tracker.score_chapter(full_text)
        return RelayDraftResult(
            chapter=plan.chapter,
            title=plan.title,
            profile=self.profile,
            text=full_text,
            blocks=tuple(block_artifacts),
            metrics=metrics,
            anchor_leaks=all_leaks,
            total_sec=round(time.monotonic() - t_all, 1),
            rehearsals=tuple(rehearsals_out),
            lore_trace=tuple(lore_trace_out),
        )


__all__ = [
    "HUMAN_CADENCE_BY_REGISTER",
    "HUMAN_CADENCE_FIRST_PERSON",
    "CONTAMINANT_SHIELD_TERMS",
    "PROMPT_META_LEAK_TERMS",
    "DEFAULT_CLICHE_SOFT_BANS",
    "ORNATE_NOIR_SOFT_BANS",
    "ORNATE_POSE_SOFT_COOL_TERMS",
    "V5_WRITER_PROFILES",
    "RelayBlockArtifact",
    "RelayDraftResult",
    "trim_to_sentence_end",
    "normalize_traditional_chars",
    "detect_block_overheat_tokens",
    "clean_relay_output",
    "build_pink_elephant_logit_bias",
    "build_relay_block_prompt",
    "CoTRelayWriter",
]
