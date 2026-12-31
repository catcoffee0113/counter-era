"""V5.4 External Catalyst & World-Refraction Engine (All-Genre Anti-Cliché Recursion).

Cognitive foundation:
Human authors do NOT generate endless original ideas out of a closed vacuum.
They recursively associate *what they already wrote* with *external unfamiliar catalysts*
(a weird cognitive paradox, an auditory illusion, a historical oddity, or a specific
lived-in human quirk), then refract the raw mechanism strictly into the story's own
world axioms ("只借骨架，不借外壳").

Three catalyst sources (with book-wide deduplication in `v5_sidecar/catalyst_history.json`):
1. User / Director hot-dropped sparks (`/spark ...` queued in `v5_sidecar/catalyst_sparks.json`);
2. Live external web fetcher (high-signal Chinese Wikipedia conceptual categories: paradoxes,
   cognitive biases, illusions, acoustics, optics, thought experiments, game theory, folklore —
   filtered against boring stubs, Traditional->Simplified normalized, 4s timeout + offline fallback);
3. Curated offline multi-dimensional `LOCAL_CATALYST_BANK` (universal across all genres,
   including a dedicated `human_quirk` pool designed specifically to murder cheap clichés like
   "耳根发红 / 呼吸一滞 / 刀抵下巴").

Dosage control (`catalyst_strength`):
- ``off``: no catalyst injected.
- ``subtle`` (default for single chapters, ~10-15% seasoning): 1 micro-catalyst (prefers
  `human_quirk` or subtle behavioral irony), forbidden from adding new world-level rules.
- ``medium`` (arc transitions / every 3-4 chapters, ~25-30%): 1 refracted phenomenon skeleton
  (web or bank) + 1 `human_quirk` chemistry spark.
- ``bold`` (Volume Genesis Council only): 2 orthogonal refracted mechanisms (1 live web + 1 bank)
  + 1 `human_quirk` spark fused with existing world facts strictly inside `world_axioms`.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
import json
from pathlib import Path
import random
import re
from typing import Any, Mapping, Sequence
import urllib.parse
import urllib.request

from .cot_writer import normalize_traditional_chars

CATALYST_STRENGTHS = frozenset({"off", "subtle", "medium", "bold"})

# High-signal conceptual Wikipedia categories (avoids dull towns/athletes/disambiguation stubs)
WIKI_CATALYST_CATEGORIES: tuple[str, ...] = (
    "Category:认知偏差",
    "Category:错觉",
    "Category:悖论",
    "Category:心理学现象",
    "Category:思想实验",
    "Category:光学现象",
    "Category:声音现象",
    "Category:记忆",
    "Category:博弈论",
    "Category:都市传说",
    "Category:动物行为",
    "Category:民俗",
)

_WIKI_STUB_NOISE_RE = re.compile(
    r"是一个位于|是位于|是一个镇|是一个村|是美国|是台湾|是日本|是一个市|行政区划|平方公里|人口|"
    r"足球运动员|篮球运动员|演员|歌手|政治人物|出生于|逝世于|铁路车站|小行星|列表|消歧义|"
    r"股份有限公司|有限公司|电影作品|电视剧|专辑|单曲"
)

UNIVERSAL_CLICHE_GUILLOTINE: tuple[str, ...] = (
    "严禁拿“耳根发红/耳根泛红/脸红/呼吸一滞/刀尖抵住下巴/贴近耳廓吹气”这类廉价工业糖精交差",
    "严禁动不动把反转写成“记忆模糊/原来一切都是测试/神秘倒计时归零”",
    "严禁把催化剂原型的现代外壳名词直接搬进正文，必须剥壳转译成当前世界观的本土材质与规则",
)


@dataclass(frozen=True)
class CatalystCard:
    catalyst_id: str
    category: str  # human_quirk | weird_phenomenon | everyday_rule | spatial_paradox | narrative_twist | web_live | user_spark
    title: str
    mechanism_skeleton: str
    refraction_hint: str
    source: str = "local_bank"  # local_bank | web_zh_wiki | user_spark

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any]) -> "CatalystCard":
        return cls(
            catalyst_id=str(raw.get("catalyst_id") or "").strip() or f"cat-{abs(hash(str(raw)))}",
            category=str(raw.get("category") or "weird_phenomenon").strip(),
            title=str(raw.get("title") or "").strip() or "未命名火花",
            mechanism_skeleton=str(raw.get("mechanism_skeleton") or "").strip(),
            refraction_hint=str(raw.get("refraction_hint") or "剥掉外壳，只借底层规律融入当前世界观。").strip(),
            source=str(raw.get("source") or "local_bank").strip(),
        )


# Curated all-genre high-entropy catalyst bank (strictly mechanism skeletons + lived-in quirks)
LOCAL_CATALYST_BANK: tuple[CatalystCard, ...] = (
    # --- 1) Anti-Cliché Human Quirk & Chemistry Catalysts (murder "耳根红了" across ALL genres!) ---
    CatalystCard(
        "hq_01", "human_quirk", "私下给物件起土味小名",
        "高冷死板的人背地里会给身边的工具、盆栽或房间起极其幼稚土气的小名，被主角无意喊破后瞬间端不住架子，跳脚捂嘴却越描越黑。",
        "直接落成两句大白话嘴仗和手忙脚乱的动作，绝不写脸红或耳根发红。",
    ),
    CatalystCard(
        "hq_02", "human_quirk", "吵架时顺手记着对方忌口",
        "两人明明正互相放狠话要算总账，嘴上嫌弃对方死不足惜，手里却顺手把对方讨厌的配料挑出去或把凉水换成温的，被点破后立刻凶巴巴狡辩“只是怕你死了没人背锅”。",
        "用极平淡的顺手动作写口嫌体正直，不要升华煽情。",
    ),
    CatalystCard(
        "hq_03", "human_quirk", "洗缩水/弄坏后偷偷藏起来的旧物",
        "嘴硬的对手其实一直留着主角以前随手丢下的某件便宜旧物，甚至不小心弄坏/弄脏后因为心虚藏在最底下，如今被当场搜出或问破，场面极其社死。",
        "把审讯或对峙瞬间拐成翻旧账式的荒诞尴尬。",
    ),
    CatalystCard(
        "hq_04", "human_quirk", "背靠背给更大烂摊子擦屁股",
        "两秒前还在互相拆台准备下狠手，突然冒出一个更离谱的公共麻烦，两人连眼神都不用对就条件反射配合起来一起撒谎糊弄第三方，演完才发现刚才默契得离谱。",
        "写出“坏人同谋”的活人偷笑感，而不是苦大仇深的并肩作战。",
    ),
    CatalystCard(
        "hq_05", "human_quirk", "荒诞的假装路人/临时入戏演过头",
        "为了躲过眼前的检查或规矩，两人被迫临时扮演毫无关系的角色，结果嘴硬那位入戏太深、借着假身份顺理成章占尽嘴上便宜或使唤对方，演到真动气。",
        "保持白开水口语对白，让荒诞感从一本正经的瞎编里自然冒出来。",
    ),
    CatalystCard(
        "hq_06", "human_quirk", "记仇账本精确到荒谬细节",
        "对手拿出一本记了主角上百条罪状的账本，前面几页全是惊天大罪，翻到后面居然夹着“周三偷喝我半杯茶”“借走铅笔还回来咬了一排牙印”这种鸡毛蒜皮的小怨气。",
        "用宏大罪名和鸡毛小账的落差制造笑点与真实亲近感。",
    ),
    CatalystCard(
        "hq_07", "human_quirk", "互换狼狈后的塑料礼貌",
        "原本占上风的一方突然也踩进了同一个丢人陷阱（弄湿袖口、卡住鞋跟、说秃噜嘴），两人顶着同样狼狈的造型反而突然客气起来，用极其礼貌的废话互相挖苦。",
        "避免大吼大叫，用客套冷笑话制造《脑叶》式荒诞反差。",
    ),
    CatalystCard(
        "hq_08", "human_quirk", "拿公事当借口赖着不走",
        "明明事情已经办完可以收工，某人却硬找出一堆站不住脚的鸡毛蒜皮理由（重新数一遍扣子、再核对一遍废纸页码）磨蹭着不肯出门，被主角一眼看穿直接拆台。",
        "用平庸的日常小动作表现别扭的在意，绝不写眼神拉丝。",
    ),
    CatalystCard(
        "hq_09", "human_quirk", "教训人到一半自己先困/饿/走神",
        "气势汹汹的审问或对峙进行到最紧绷处，其中一方突然肚子咕噜一响、或者因为连续熬夜脑子短路把词念岔了，高冷气场当场漏气，两人硬着头皮假装刚才无事发生。",
        "活人肉体生理小插曲最能打破 AI 僵硬的戏剧腔。",
    ),
    CatalystCard(
        "hq_10", "human_quirk", "用荒诞赌约替真正关心打掩护",
        "不好意思直接帮忙或关心，干脆硬扯一个离谱赌注（“我赌你撑不过十分钟就得求我，先把这件外套穿上别冻死赖我头上”），把照顾包装成挑衅。",
        "全用大白话互损演出来，绝不点破“其实她很在乎”。",
    ),
    CatalystCard(
        "hq_11", "human_quirk", "联手坑第三人时的悄悄递眼神",
        "面对更烦人的第三方规则或人物，原本针锋相对的两人嘴上还在互呛，桌子底下却默契地互相踢鞋尖、顺着对方的离谱谎话无缝接龙把第三人绕晕。",
        "突出小聪明和双人暗度陈仓的坏女人爽感。",
    ),
    CatalystCard(
        "hq_12", "human_quirk", "强迫症式顺手替对方整理小毛病",
        "一边冷脸放狠话威胁，一边实在忍不了主角歪掉的领口、散开的鞋带或蹭在脸颊的墨点，烦躁地伸手替她摁平/擦掉，弄完才嫌弃地甩手嫌脏。",
        "把亲密动作藏在“强迫症犯了/嫌看着碍眼”的实用动作里，零甜腻感。",
    ),
    CatalystCard(
        "hq_13", "human_quirk", "反差极大的私下业余爱好暴露",
        "平时杀伐果断、说话像铁块一样硬的角色，兜里却意外掉出一件画风完全不搭的私人物件（比如涂得歪歪扭扭的便宜糖纸、折了一半的纸鹤、手写冷笑话纸条）。",
        "转译成符合当前世界观的小物件，让主角抓住这个把柄狠狠敲诈。",
    ),
    CatalystCard(
        "hq_14", "human_quirk", "嘴硬不认路/不认错的硬撑",
        "带路或操作机关时明明自己也搞错了方向，却死要面子硬说“我是故意带你绕远路消食的”，主角看破不说破，故意顺着她往死胡同里走看她怎么圆场。",
        "用轻松步调写出活人死要面子的喜感。",
    ),

    # --- 2) Weird Science / Cognitive / Sensory Phenomenon Skeletons ---
    CatalystCard(
        "wp_01", "weird_phenomenon", "延迟听觉反馈（DAF）",
        "把人自己说的话延迟不到半秒放回耳朵里，平时口齿伶俐的人一开口就会瞬间结巴说不出整句；反倒是原本心虚磕巴的人会负负得正、突然口若悬河。",
        "剥掉电子设备外壳，转译成当前世界观的回声墙、传音筒、诡异回音室或声学异常物。",
    ),
    CatalystCard(
        "wp_02", "weird_phenomenon", "全知者悖论（知道太多反吃亏）",
        "在某些博弈规则里，掌握全部真相的一方因为无法装傻、反而处处受制；什么都不知道或装糊涂的一方却因为心里真没底，阴差阳错轻松过关。",
        "直接与现有测谎/契约/审讯规则碰撞，让主角靠“真不知道”反杀“知道太多的对手”。",
    ),
    CatalystCard(
        "wp_03", "weird_phenomenon", "跨感官联觉（听词尝味）",
        "在特定区域或异常影响下，听见特定字眼或违心话时，嘴里会同步尝到极其具体的酸味、苦味或铁锈味，让装镇定的人脸上瞬间藏不住五官扭曲。",
        "严禁写医学术语“联觉”，直接用白开水写“她刚夸完我，嘴里酸得像咬了生青杏”。",
    ),
    CatalystCard(
        "wp_04", "weird_phenomenon", "白熊效应（越禁想越冒头）",
        "被明令禁止想起或说出某件事物时，大脑反而会不受控制反复弹出它；某种读心/显影机关正是专抓人极力想藏的那个念头，唯一解法是故意满脑子想更离谱的垃圾事去淹掉它。",
        "用荒诞的满脑子跑火车去塞满异常规则的检测口，搞笑又贴合智斗。",
    ),
    CatalystCard(
        "wp_05", "weird_phenomenon", "温度差卡死机关（热胀冷缩）",
        "看似高深莫测的死锁或封印，其实只是金属/石材在冷热变化下卡死了半毫米，不用硬撬，浇一壶热水或按一块冷铁反而咔哒一声松开。",
        "用最朴素的物理常识破掉看起来吓人的奇观障碍。",
    ),
    CatalystCard(
        "wp_06", "weird_phenomenon", "条件反射错位",
        "某样东西或某句口头禅长期和特定危险/奖励绑定，结果只要一响起类似声响，原本凶狠的对手或怪物就会下意识做出极其滑稽的本能动作，连自己都控制不住。",
        "只借“声响触发滑稽本能”的骨架，贴合角色过去的习惯或收容所旧规矩。",
    ),
    CatalystCard(
        "wp_07", "weird_phenomenon", "视觉盲点与运动捕捉",
        "某种守卫或异常看不见完全静止的物体，却对微小的眨眼和呼吸极其敏感；或者反过来，只抓“走得规规矩矩的人”，越是怪模怪样蹦着走越当你是背景垃圾。",
        "让端着架子的人被迫做极其丢人的怪动作才能通过，喜剧张力拉满。",
    ),
    CatalystCard(
        "wp_08", "weird_phenomenon", "记忆源头混淆（曼德拉式移花接木）",
        "两个人明明共同经历了同一件事，细节却各自记反了——一个坚持门是红的，一个坚持是绿的，顺藤摸瓜才发现第三方曾把两人的记忆碎片缝错了位。",
        "从小细节争执切入，绝不用“记忆模糊”套话敷衍。",
    ),

    # --- 3) Everyday Absurd Rule Skeletons (MUST strip modern shell!) ---
    CatalystCard(
        "er_01", "everyday_rule", "称重偏差即锁死（严苛秤台法则）",
        "交接台或门禁不认身份只认重量：少放一根头发或顺手多揣了块糖，机关就死活报错不放行，逼得双方当场掏空浑身口袋把私房杂物全摊在台面上核对。",
        "剥掉现代超市外壳，改成收容所交接铁台、古旧天平门或权重闸口。",
    ),
    CatalystCard(
        "er_02", "everyday_rule", "临期打折缩水（期限贬值法则）",
        "凡是贴上特殊过期印记的物件、命令甚至威严气场，都会按倒计时不断“打折缩水”——原本致命的惩罚缩水成挠痒痒，高冷威严缩水成客套赔笑。",
        "剥掉现代贴纸促销外壳，转译成本土世界观的褪色印章、过期封条或折旧符纸。",
    ),
    CatalystCard(
        "er_03", "everyday_rule", "七天无理由退货（反向撤回凭证）",
        "看似铁板钉钉的契约或惩罚，背面藏着一行极小的免责小字：只要原物完好且还没撕掉某张不起眼的封签，当事人就可以厚着脸皮申请“原样退回”。",
        "剥掉电商外壳，写成古老契约背面被墨迹盖住的作废小字或收容所废旧凭条。",
    ),
    CatalystCard(
        "er_04", "everyday_rule", "超重倒行法则",
        "本该载人往高处去的升降梯/通道一旦人数或恶意超标，不会停机也不会爆炸，而是默默开始往反方向最底层开，逼得仇人为了不掉进深坑只能当场把武器全扔出去减重。",
        "剥掉现代电梯术语，适配当前世界观的铁笼滑轮、升降井或阶梯。",
    ),
    CatalystCard(
        "er_05", "everyday_rule", "找零强迫症规则",
        "某个看守或异常极度死板：你欠它一分它要你的命，你故意多给它一厘，它就会为了凑齐那点微不足道的零头陷入死循环，翻箱倒柜甚至把自己的私藏掏出来找给你。",
        "极其适合嘴硬主角用小聪明卡死呆板规则的爽快桥段。",
    ),
    CatalystCard(
        "er_06", "everyday_rule", "匿名投诉箱反噬",
        "场地里藏着一个专收匿名告密的小窗口，投入纸条就能触发对某人的荒诞小惩罚；结果主角发现对手自己以前也往里塞过一堆抱怨上司的匿名牢骚条。",
        "自然融入收容所值班意见箱、旧档案投递口或门缝信槽。",
    ),

    # --- 4) Spatial & Architectural Paradox Skeletons ---
    CatalystCard(
        "sp_01", "spatial_paradox", "倒着走才缩短的走廊",
        "正着往前跑永远走不到尽头的死循环长廊，唯一走出去的方法是背对着目的地倒着退着走——等于逼着你把后背完全亮给身后的“敌人”。",
        "直接把空间怪谈和人物信任/互相提防拧成一股绳。",
    ),
    CatalystCard(
        "sp_02", "spatial_paradox", "说反话才肯开的门",
        "一扇脾气极其别扭的铁门：你越诚恳求它开，它锁得越死；你必须一本正经数落它或者和同伴当着它的面唱反调，它才会赌气啪地自己弹开。",
        "让一本正经的高冷角色被迫说违心怪话，喜剧效果极强。",
    ),
    CatalystCard(
        "sp_03", "spatial_paradox", "延迟三分钟显影的旧镜/玻璃",
        "一面玻璃或水洼映出的不是此时此刻，而是三分钟前这里发生过的画面——于是现在站在这儿的人，正好亲眼看见三分钟前对手以为没人看见时偷偷干的丢人小动作。",
        "零玄乎解释，直接通过玻璃里的延迟画面引爆社死或真相线索。",
    ),
    CatalystCard(
        "sp_04", "spatial_paradox", "按诚实度变窄的桥廊",
        "通道宽度跟着两人之间的敷衍程度实时变化：嘴里每多一句虚情假意的客套话，脚下路就缩窄一寸，逼得两人只能把最难听的大实话往外倒才能站稳脚跟。",
        "极佳的双人边骂边贴近的空间拉扯舞台。",
    ),
    CatalystCard(
        "sp_05", "spatial_paradox", "双面账本房间",
        "同一间屋子从左手门进和从右手门进，屋里的东西摆设完全一样，唯独所有文字的意思全反了过来（“禁止通行”变成“欢迎乱闯”，“绝密罪证”变成“今日菜谱”）。",
        "用极简洁的白开水对比制造诡异又好笑的奇观感。",
    ),

    # --- 5) Narrative Reversal Sparks (Anti-Cliché Plot Twists) ---
    CatalystCard(
        "nt_01", "narrative_twist", "抓捕者自己先触发了通缉警报",
        "气势汹汹来抓主角的执法者刚踏进禁区，头顶警报却先一步把执法者自己标成了“高危逃犯”，瞬间攻守易形，变成主角笑眯眯替她打掩护。",
        "干净利落的反杀翻转，零金手指、纯规则荒诞感。",
    ),
    CatalystCard(
        "nt_02", "narrative_twist", "敌人来谈合作只因为上面欠账/要加班",
        "以为冷酷对手要放大招灭口，结果她偷偷递纸条求和的真实原因极其接地气——再这样折腾下去今晚又要通宵写事故报告、或者上面扣了她的津贴。",
        "用极其真实的打工人怨气瞬间消解假大空反派感。",
    ),
    CatalystCard(
        "nt_03", "narrative_twist", "最值钱的底牌原来是随手捡的破烂",
        "所有人争破头的终极密钥/禁物，其实主角早就顺手拿来垫桌脚或当开瓶器用了好几天，别人一说描述才发现手里这玩意儿居然就是正主。",
        "一秒拉满黑色幽默反差。",
    ),
    CatalystCard(
        "nt_04", "narrative_twist", "预想中的终极怪物其实怕麻烦想准点下班",
        "铺垫得极其吓人的隐藏存在或看守，真推开门却发现对方根本不想毁灭世界，只嫌这帮人半夜太吵吵到它睡觉，顺手把两方一起轰了出来。",
        "防危机疲劳的绝佳泄压反转，极具《脑叶》味。",
    ),
)


def _now_iso() -> str:
    return datetime.now().isoformat(timespec="seconds")


def fetch_live_web_catalyst(
    *,
    used_titles: set[str] | None = None,
    timeout_sec: float = 4.0,
    max_tries: int = 3,
    rng: random.Random | None = None,
) -> CatalystCard | None:
    """Fetch 1 high-signal conceptual curiosity from live Chinese Wikipedia categories.

    Returns ``None`` on timeout/offline so callers seamlessly fall back to ``LOCAL_CATALYST_BANK``.
    """
    r = rng or random.Random()
    used = set(used_titles or ())
    cats = list(WIKI_CATALYST_CATEGORIES)
    r.shuffle(cats)
    headers = {"User-Agent": "ZhijieV5Catalyst/1.0 (local-novel-studio)"}

    for cat in cats[: max(1, int(max_tries))]:
        try:
            q_url = "https://zh.wikipedia.org/w/api.php?" + urllib.parse.urlencode({
                "action": "query",
                "list": "categorymembers",
                "cmtitle": cat,
                "cmnamespace": 0,
                "cmlimit": 60,
                "format": "json",
            })
            req = urllib.request.Request(q_url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout_sec) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            members = data.get("query", {}).get("categorymembers") or []
            if not members:
                continue
            r.shuffle(members)
            for item in members[:5]:
                raw_title = str(item.get("title") or "").strip()
                if not raw_title or len(raw_title) > 18 or ":" in raw_title:
                    continue
                simp_title = normalize_traditional_chars(raw_title)
                if simp_title in used or raw_title in used:
                    continue
                s_url = "https://zh.wikipedia.org/api/rest_v1/page/summary/" + urllib.parse.quote(raw_title)
                with urllib.request.urlopen(urllib.request.Request(s_url, headers=headers), timeout=timeout_sec) as resp2:
                    sd = json.loads(resp2.read().decode("utf-8", errors="replace"))
                extract = normalize_traditional_chars(str(sd.get("extract") or "").strip())
                extract = re.sub(r"\s+", " ", extract)
                if len(extract) < 28 or _WIKI_STUB_NOISE_RE.search(extract[:160]):
                    continue
                # Keep first 1-2 clean sentences (<= 130 chars) so it stays a crisp mechanism skeleton
                sents = [s.strip() for s in re.split(r"(?<=[。！？])", extract) if s.strip()]
                skeleton = "".join(sents[:2])[:130].strip()
                if len(skeleton) < 20:
                    continue
                cat_label = cat.replace("Category:", "")
                return CatalystCard(
                    catalyst_id=f"web_{cat_label}_{simp_title}",
                    category="web_live",
                    title=simp_title,
                    mechanism_skeleton=skeleton,
                    refraction_hint=(
                        f"【外网真实原型·{cat_label}】严禁直接把“{simp_title}”这个百科名词照搬进角色台词！"
                        "必须彻底剥掉学术/现代外壳，只借它背后的反直觉逻辑骨架，改铸成符合当前世界观公理的具象现象或小博弈。"
                    ),
                    source="web_zh_wiki",
                )
        except Exception:
            continue
    return None


class CatalystEngine:
    """Book-scoped External Catalyst Manager with persistence, deduplication & dosage control."""

    def __init__(
        self,
        sidecar_dir: Path | str,
        *,
        allow_web: bool = True,
        default_strength: str = "subtle",
        seed: int | None = None,
    ) -> None:
        self.sidecar_dir = Path(sidecar_dir)
        self.history_path = self.sidecar_dir / "catalyst_history.json"
        self.sparks_path = self.sidecar_dir / "catalyst_sparks.json"
        self.allow_web = bool(allow_web)
        self.default_strength = default_strength if default_strength in CATALYST_STRENGTHS else "subtle"
        self._rng = random.Random(seed)

    def load_history(self) -> dict[str, Any]:
        if not self.history_path.is_file():
            return {"used_ids": [], "used_titles": [], "log": []}
        try:
            data = json.loads(self.history_path.read_text(encoding="utf-8-sig"))
            if isinstance(data, dict):
                data.setdefault("used_ids", [])
                data.setdefault("used_titles", [])
                data.setdefault("log", [])
                return data
        except Exception:
            pass
        return {"used_ids": [], "used_titles": [], "log": []}

    def _save_history(self, data: dict[str, Any]) -> None:
        self.sidecar_dir.mkdir(parents=True, exist_ok=True)
        tmp = self.history_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.history_path)

    def list_user_sparks(self) -> list[dict[str, Any]]:
        if not self.sparks_path.is_file():
            return []
        try:
            data = json.loads(self.sparks_path.read_text(encoding="utf-8-sig"))
            items = data.get("items") if isinstance(data, dict) else None
            return list(items) if isinstance(items, list) else []
        except Exception:
            return []

    def enqueue_user_spark(
        self,
        idea: str,
        *,
        strength: str = "medium",
        actor: str = "human",
    ) -> dict[str, Any]:
        """Drop a custom user/AI inspiration spark into the book's catalyst inbox."""
        self.sidecar_dir.mkdir(parents=True, exist_ok=True)
        items = self.list_user_sparks()
        s_clean = str(idea or "").strip()
        if not s_clean:
            raise ValueError("spark_idea_required")
        entry = {
            "id": f"spark-{int(datetime.now().timestamp() * 1000)}",
            "idea": s_clean,
            "strength": strength if strength in CATALYST_STRENGTHS else "medium",
            "actor": actor,
            "created_at": _now_iso(),
        }
        items.append(entry)
        tmp = self.sparks_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"items": items, "updated_at": _now_iso()}, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.sparks_path)
        return entry

    def pop_user_spark(self) -> CatalystCard | None:
        items = self.list_user_sparks()
        if not items:
            return None
        chosen = items.pop(0)
        tmp = self.sparks_path.with_suffix(".json.tmp")
        tmp.write_text(json.dumps({"items": items, "updated_at": _now_iso()}, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.sparks_path)
        idea = str(chosen.get("idea") or "").strip()
        if not idea:
            return None
        return CatalystCard(
            catalyst_id=str(chosen.get("id") or f"spark-{abs(hash(idea))}"),
            category="user_spark",
            title=idea[:18],
            mechanism_skeleton=idea,
            refraction_hint="这是导演主动投喂的灵感火花！请剥掉可能冲突的外壳词，把它的趣味点或反差逻辑自然揉进当前世界观和人物互动里。",
            source="user_spark",
        )

    def _pick_from_bank(
        self,
        *,
        categories: Sequence[str],
        used_ids: set[str],
    ) -> CatalystCard | None:
        pool = [c for c in LOCAL_CATALYST_BANK if c.category in categories and c.catalyst_id not in used_ids]
        if not pool:
            # All items in these categories used — allow fresh shuffle over same categories
            pool = [c for c in LOCAL_CATALYST_BANK if c.category in categories]
        if not pool:
            return None
        return self._rng.choice(pool)

    def draw_catalysts(
        self,
        *,
        strength: str | None = None,
        chapter: int | None = None,
        volume_index: int | None = None,
        allow_web: bool | None = None,
        record_usage: bool = True,
    ) -> list[CatalystCard]:
        """Draw dosage-calibrated catalysts with strict deduplication and optional live web fetch."""
        eff_strength = strength if strength in CATALYST_STRENGTHS else self.default_strength
        if eff_strength == "off":
            return []
        use_web = self.allow_web if allow_web is None else bool(allow_web)
        hist = self.load_history()
        used_ids = set(hist.get("used_ids") or ())
        used_titles = set(hist.get("used_titles") or ())

        picked: list[CatalystCard] = []

        # Priority 1: Always consume any pending user/director `/spark` first!
        user_card = self.pop_user_spark()
        if user_card is not None:
            picked.append(user_card)

        if eff_strength == "subtle":
            # Subtle dosage (10-15%): only 1 micro-catalyst, preferring non-intrusive lived-in human quirks
            # (every 3rd chapter optionally allows a subtle behavioral/cognitive web spark if no user spark)
            if not picked:
                want_web = use_web and (chapter is not None and chapter % 3 == 0)
                if want_web:
                    wc = fetch_live_web_catalyst(used_titles=used_titles, rng=self._rng)
                    if wc is not None:
                        picked.append(wc)
                if not picked:
                    c = self._pick_from_bank(categories=("human_quirk",), used_ids=used_ids)
                    if c is not None:
                        picked.append(c)

        elif eff_strength == "medium":
            # Medium dosage (25-30%): 1 refracted phenomenon/rule skeleton + 1 anti-cliché human quirk
            if len(picked) < 1:
                wc = fetch_live_web_catalyst(used_titles=used_titles, rng=self._rng) if use_web else None
                if wc is not None:
                    picked.append(wc)
                else:
                    c = self._pick_from_bank(
                        categories=("weird_phenomenon", "everyday_rule", "spatial_paradox", "narrative_twist"),
                        used_ids=used_ids,
                    )
                    if c is not None:
                        picked.append(c)
            hq = self._pick_from_bank(categories=("human_quirk",), used_ids=used_ids)
            if hq is not None:
                picked.append(hq)

        elif eff_strength == "bold":
            # Bold dosage (Volume Genesis Council only): 2 refracted mechanisms (1 live web + 1 bank, or 2 bank offline) + 1 human quirk
            if use_web:
                wc = fetch_live_web_catalyst(used_titles=used_titles, rng=self._rng)
                if wc is not None:
                    picked.append(wc)
            while len(picked) < 2:
                c1 = self._pick_from_bank(
                    categories=("spatial_paradox", "everyday_rule", "weird_phenomenon"),
                    used_ids=used_ids | {p.catalyst_id for p in picked},
                )
                if c1 is None or c1.catalyst_id in {p.catalyst_id for p in picked}:
                    break
                picked.append(c1)
            hq = self._pick_from_bank(
                categories=("human_quirk",),
                used_ids=used_ids | {p.catalyst_id for p in picked},
            )
            if hq is not None:
                picked.append(hq)

        if record_usage and picked:
            for c in picked:
                if c.catalyst_id not in hist["used_ids"]:
                    hist["used_ids"].append(c.catalyst_id)
                if c.title and c.title not in hist["used_titles"]:
                    hist["used_titles"].append(c.title)
            hist["log"].append({
                "ts": _now_iso(),
                "strength": eff_strength,
                "chapter": chapter,
                "volume_index": volume_index,
                "cards": [c.to_dict() for c in picked],
            })
            hist["log"] = hist["log"][-80:]
            self._save_history(hist)
        return picked

    def format_prompt_directive(
        self,
        cards: Sequence[CatalystCard],
        *,
        strength: str = "subtle",
        world_axioms: Sequence[str] = (),
    ) -> str:
        """Format refracted catalyst prompt block with strict dosage & world-boundary guardrails."""
        if not cards or strength == "off":
            return ""
        if strength == "subtle":
            header = (
                "【外部微催化剂（轻度 10–15% 调味｜严守现有世界观与主线，绝不喧宾夺主！）】\n"
                "· 力度铁律：绝不因为这条灵感去硬加新世界大设定或推翻现有剧情骨架！只在当前场景的对话拉扯/细节动作里自然借它擦出 1 个反俗套的活人火花即可。\n"
                "· 折射铁律：严禁把现代名词、百科术语或外部外壳直接塞进正文，必须 100% 融进当前世界观材质里！"
            )
        elif strength == "medium":
            header = (
                "【外部催化剂（中度 25–30% 催化｜只借机制骨架，彻底剥掉外部外壳！）】\n"
                "· 折射铁律：把下面原型的时代/现代/学术外壳彻底剥干净，只抽它反直觉的底层规律，100% 改铸成符合当前世界公理的本土奇观小机关或反俗套活人互动；严禁超出世界观框架！"
            )
        else:
            header = (
                "【跨界外部催化剂（卷级递归碰撞｜严格屈服于世界观硬公理！）】\n"
                "· 折射铁律：把下面外部原型彻底剥壳，只取反直觉机制骨架，与前文已有角色、旧账和道具做化学反应，孵化出绝对意想不到的本卷独有玩法；绝不准把外部现代名词/百科名原样塞进剧情！"
            )
        lines = [header]
        for idx, c in enumerate(cards, 1):
            src_tag = {"web_zh_wiki": "外网实时冷知识", "user_spark": "导演热投喂", "local_bank": "创意库原型"}.get(c.source, c.source)
            lines.append(
                f"{idx}. 「{c.title}」（{src_tag}）—— 核心骨架：{c.mechanism_skeleton}\n"
                f"   ↳ 世界观折射要求：{c.refraction_hint}"
            )
        if world_axioms:
            lines.append("· 世界观红线（催化剂必须 100% 服从，绝不越界）：" + "；".join(str(a).strip() for a in world_axioms[:3]))
        lines.append("· 反俗套斩首令：" + "；".join(UNIVERSAL_CLICHE_GUILLOTINE) + "。")
        return "\n".join(lines)

    def format_think_whisper(
        self,
        cards: Sequence[CatalystCard],
        *,
        strength: str = "subtle",
        world_axioms: Sequence[str] = (),
    ) -> str:
        """Gentle subconscious whisper injected directly into AuthorMind's <think> prefill (never forced!)."""
        if not cards or strength == "off":
            return ""
        bits: list[str] = []
        for c in cards[:2]:
            skel = c.mechanism_skeleton[:95].rstrip("。")
            bits.append(f"『{c.title}』（{skel}）")
        joined = "；".join(bits)
        return (
            f"哦对了，脑子里顺手闪过一点外部灵感火花：{joined}——"
            "完全不必硬塞，顺手贴合当前世界观和人物就剥掉现代/百科外壳借点意思进来，不搭就自然略过；"
            "绝不写“耳根发红/呼吸一滞/刀抵下巴”这种俗套。"
        )


__all__ = [
    "CATALYST_STRENGTHS",
    "WIKI_CATALYST_CATEGORIES",
    "UNIVERSAL_CLICHE_GUILLOTINE",
    "LOCAL_CATALYST_BANK",
    "CatalystCard",
    "fetch_live_web_catalyst",
    "CatalystEngine",
]
