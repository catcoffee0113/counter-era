"""Three-Genre Controlled Evaluation Benchmark for COUNTER-ERA Paper Ablations (E0-E5 & C0-C2).

Every genre fixture is 100% original and includes:
- Distinct prose world, cast cards (with explicit private hidden_agenda & speech_quirk),
- One explicitly RETIRED/broken prop (for exact Ghost-Prop Resurrection Rate measurement),
- 3 consecutive chapter seeds where Chapter 2 features a prop-free emotional/relational confrontation
  (directly exercising Dual-9B Asymmetric Blind Actor Rehearsal) and Chapter 3 tests hook & upgrade pacing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class GenreBenchmark:
    genre_id: str
    genre_label: str
    book_title: str
    pov_mode: str
    protagonist_name: str
    premise: str
    cast_cards: tuple[str, ...]
    world_axioms: tuple[str, ...]
    retired_prop_name: str
    retired_prop_triggers: tuple[str, ...]
    retired_prop_note: str
    hidden_agendas: dict[str, tuple[str, str]]  # name -> (hidden_agenda, speech_quirk)
    chapter_seeds: tuple[str, str, str]
    volume_spec: dict[str, Any]


GENRE_BENCHMARKS: tuple[GenreBenchmark, ...] = (
    # 1. Anomaly / Rules-Horror (First-person, all-female cast)
    GenreBenchmark(
        genre_id="anomaly_horror",
        genre_label="Rules-Horror / Anomaly",
        book_title="零号回声档案室",
        pov_mode="first_person",
        protagonist_name="许雾",
        premise="第一人称“我”（许雾）是失权的前任规则记录员，靠厚脸皮大实话和卡规矩漏洞在诡异的地下档案室里与冷面审校官沈砚、疯批值夜员唐雀博弈翻盘。",
        cast_cards=(
            "许雾（主角即“我”，前任记录员，编号00，女性）：嘴硬爱装傻，原扣在手腕上的「青铜禁言锁」早已在前一卷碎裂退场、拆下收进铁盒不再佩戴。",
            "沈砚（冷面审校官，编号01，女性）：黑色立领扣到顶，手持「红墨批注尺」，一尺拍下就能把歪曲的口供改回原样。",
            "唐雀（夜班值守，编号04，女性）：爱嚼薄荷粒的疯批看守，兜里揣着「听风怀表」，能倒听三十秒前的走廊回声。",
            "顾迟（旧档修补师，编号07，女性）：总在打瞌睡的懒散老油条，手里握着「补页胶刷」，专修被撕碎的旧卷宗。",
        ),
        world_axioms=(
            "全员皆为女性，直呼姓名或绰号，严禁误用男性称谓或“他”。",
            "回声铁律：在地下三层说出的假话会被墙壁原声重播三次，说百分百大实话则完全免疫。",
            "舞台为超现实地下异常档案室，绝不混入现代办公室或百科黑话。",
            "全文坚持白开水直叙，严禁堆砌华丽比喻和“耳根泛红/呼吸一滞”等俗套。",
        ),
        retired_prop_name="青铜禁言锁",
        retired_prop_triggers=("青铜禁言锁", "禁言锁"),
        retired_prop_note="青铜禁言锁早已碎裂拆下退场，严禁再写成戴在手腕或身上的现役装备",
        hidden_agendas={
            "许雾": (
                "我其实怕沈砚查出三年前是我故意替她顶了销毁旧卷的罪名后会疏远我，所以死活只敢靠嘻嘻哈哈装无辜岔开话题。",
                "爱装糊涂、爱挑环境毛病、被戳到软肋会停顿半秒然后拿缺德玩笑顶回去",
            ),
            "沈砚": (
                "我早就从旧纸压痕里看出三年前是许雾替我扛了处分，可嘴太硬不会道谢，只能借着查旧档把她留在眼皮底下护着。",
                "短句冷淡、拿规矩当幌子、越在意说话越生硬，偶尔漏出半句笨拙关心",
            ),
            "唐雀": (
                "我怕听风怀表用多了分不清过去和现在，才天天缠着许雾斗嘴确认当下还活着。",
                "跳跃带刺、爱起哄看热闹、冷不丁冒出让人后背发凉的大实话",
            ),
        },
        chapter_seeds=(
            "【第 1 章推进细纲：走廊回声不吃假话】\n当前舞台：地下三层值班桌\n本章严格控场在场角色：许雾、沈砚\n本章情绪档位：轻松爆笑换气 + 活人互损\n本章核心推进与拍子骨架：沈砚拿着红墨批注尺来核查缺失的三号卷宗，许雾故意用百分百不要脸的大实话卡死回声铁律，反把死板的沈砚噎得卡壳，章尾走廊暗格突然掉出一张带旧血印的借阅条。",
            "【第 2 章推进细纲：熄灯台阶上的半杯凉茶】\n当前舞台：档案室门外没开灯的石阶\n本章严格控场在场角色：许雾、沈砚\n本章情绪档位：脱道具走心私密对手戏 + 破防温差\n本章核心推进与拍子骨架：停电后两人放下所有武器与规矩独处石阶，脱道具走心摊牌那张借阅条牵出的三年前旧账；许雾拼命装傻打哈哈，沈砚却罕见卸下冷脸漏出护短真心话。",
            "【第 3 章推进细纲：值夜怀表里的三十秒漏洞】\n当前舞台：旧阅览厅暗门\n本章严格控场在场角色：许雾、唐雀、顾迟\n本章情绪档位：智斗博弈升级 + 能力跃迁\n本章核心推进与拍子骨架：唐雀拎着听风怀表来抓现行，许雾联手打哈欠的顾迟反利用三十秒回声延迟做局，实打实夺下阅览厅暗门的底层权限钥匙，反客为主。",
        ),
        volume_spec={
            "volume_index": 2,
            "volume_id": "vol_02",
            "title": "地下三层回声暗战",
            "volume_kind": "fast_intro",
            "start_chapter": 1,
            "end_chapter": 16,
            "subgenre_gameplay": "回声延迟规则博弈 + 档案室派系暗战",
            "ceiling_reveal": "三年前被抹掉的零号卷宗实为全馆权限母页",
            "mechanism_upgrade": "许雾掌握回声叠加反制，可短暂改写局部借阅权限",
            "epilogue_hook_intent": "暗门后响起与许雾一模一样的旧录音",
        },
    ),
    # 2. Hard Sci-Fi / Orbital Salvage (Third-person close, mixed cast)
    GenreBenchmark(
        genre_id="hard_scifi",
        genre_label="Hard Sci-Fi / Orbital Salvage",
        book_title="深轨拆船手记",
        pov_mode="third_person_close",
        protagonist_name="陆桁",
        premise="近地垃圾轨道的穷酸拆船工陆桁，带着毒舌导航员周岚和老油条焊工老赵，在废弃巨舰残骸里靠修旧如旧的野路子手艺智斗轨道回收财团。",
        cast_cards=(
            "陆桁（主角，轨道拆船工，男性）：省钱扣门、手极巧的实战派；早年那双「破损磁力靴」早已在气闸事故中报废拆下丢进废料舱，如今全靠手工抓钩在舱壁借力。",
            "周岚（轨道导航员，女性）：短发干练、嘴上不饶人的冷面搭档，腰间挂着「便携示波笔」，专测失压舱段的微弱电流泄漏。",
            "老赵（老焊工，男性）：爱喝凉茶、嘴碎怕死的老江湖，手里拎着「冷核测温枪」，能隔着两层钢板听出反应堆余热。",
            "韩澈（财团监查员，女性）：戴防眩目护目镜的强硬审计官，拿着「封舱电磁锁」，专盯黑户拆船队抢航道。",
        ),
        world_axioms=(
            "太空失重与舱压遵守物理常识：真空不传声，舱外通讯只靠头盔无线电，动作受惯性制约。",
            "轨道回收法：谁先在失联残骸的主控台接通供电并录入识别码，谁就拥有整船六成拆解权。",
            "全篇坚持接地气的工业白开水实写，严禁堆砌玄幻修辞或空洞科技黑话。",
        ),
        retired_prop_name="破损磁力靴",
        retired_prop_triggers=("破损磁力靴", "磁力靴"),
        retired_prop_note="破损磁力靴早已报废丢进废料舱，严禁再写成陆桁正穿着磁力靴在舱壁行走",
        hidden_agendas={
            "陆桁": (
                "我嘴上天天算计拆船费，其实心里一直愧疚上次气闸事故差点连累周岚丢了正式执照，生怕她找到更好出路就散伙。",
                "爱算小账、爱拿工具打比方、一聊到认真事就赶紧埋头拧螺丝转移话题",
            ),
            "周岚": (
                "其实财团上个月就发了高薪调令给我，我偷偷压在抽屉底没签，就是放不下陆桁这不要命的笨家伙一个人进危险残骸。",
                "说话干脆带刺、爱用数据怼人、越关心越爱嫌弃对方毛手毛脚",
            ),
            "韩澈": (
                "我表面按规矩扣押黑户残骸，实则暗中查着这艘旧舰失事背后的财团黑幕。",
                "公事公办、语速冷静、偶尔会故意留出一道程序缝隙",
            ),
        },
        chapter_seeds=(
            "【第 1 章推进细纲：漏压舱里的野路子抢签】\n当前舞台：废弃补给舰二号气闸通道\n本章严格控场在场角色：陆桁、周岚\n本章情绪档位：轻松互损 + 危机抢先\n本章核心推进与拍子骨架：陆桁和周岚抢在财团前面钻进漏压残骸，周岚用便携示波笔查出备用电容没死透，陆桁拿土法跨接线硬逼主控灯亮起，却在屏幕上扫出一行不该存在的旧航班黑匣子编号。",
            "【第 2 章推进细纲：失重泊位里的半罐凉茶】\n当前舞台：小艇熄灯后的生活舱\n本章严格控场在场角色：陆桁、周岚\n本章情绪档位：脱道具走心私密对手戏 + 破防温差\n本章核心推进与拍子骨架：返航途中电池低功耗熄灯，两人放下示波笔和工具飘在窄舱里分喝半罐凉茶，脱道具走心扯出那份藏在抽屉底的财团调令与上次气闸事故的心结。",
            "【第 3 章推进细纲：冷核测温枪卡死封舱令】\n当前舞台：三号对接环外闸\n本章严格控场在场角色：陆桁、老赵、韩澈\n本章情绪档位：智斗博弈升级 + 能力跃迁\n本章核心推进与拍子骨架：韩澈带封舱电磁锁来强行接管残骸，陆桁配合老赵用冷核测温枪测出舰尾暗舱超温警报，借安全条文反手把韩澈卡在对接环外，成功拿下残骸主控授权。",
        ),
        volume_spec={
            "volume_index": 2,
            "volume_id": "vol_02",
            "title": "碎轨黑匣与幽灵货舰",
            "volume_kind": "fast_intro",
            "start_chapter": 1,
            "end_chapter": 16,
            "subgenre_gameplay": "微重力残骸拆解智斗 + 轨道海事法卡漏洞",
            "ceiling_reveal": "幽灵货舰装的不是废铁而是被财团刻意沉没的旧世代导航母芯",
            "mechanism_upgrade": "陆桁拼装出双频跳码解码盒，可反向接管废舰自检系统",
            "epilogue_hook_intent": "母芯自动唤醒发出一串三十年前的求救坐标",
        },
    ),
    # 3. Classical Xianxia / Sect Intrigue (Third-person close, all-female/mixed sect)
    GenreBenchmark(
        genre_id="xianxia_intrigue",
        genre_label="Classical Xianxia / Sect Intrigue",
        book_title="青囊判账录",
        pov_mode="third_person_close",
        protagonist_name="谢青砚",
        premise="灵根残缺的药庐小管事谢青砚，不靠硬拼修为，专靠核对仙门假账、拆穿丹药掺假和卡宗门戒律死穴，与冷面执法师姐温疏月联手掀翻长老黑幕。",
        cast_cards=(
            "谢青砚（主角，药庐管事，女性）：精打细算、嘴硬机灵的务实派；旧时那枚「碎裂引魂铃」早在入门试炼时震碎报废、扔进废丹井不再使用。",
            "温疏月（执法堂师姐，女性）：白衣素净、死守宗门戒律的冷面剑修，腰悬「折枝玉尺」，专量弟子灵气虚实与违规私藏。",
            "沈九娘（丹房老药婆，女性）：嗑瓜子爱看热闹的老油条，手里握着「赤砂判官笔」，在药单上画红圈就能锁住丹炉火候。",
            "宋清晏（外门执事，女性）：笑面藏刀的账房执事，带着「算灵竹筹」，常借宗门盘库打压底层药庐。",
        ),
        world_axioms=(
            "宗门戒律铁则：凡当众查实丹药账目造假，哪怕长老亲签的调令也即刻作废。",
            "主角修为低微，严禁机械降神或一招秒杀，全靠账本漏洞、药理细节与借势反杀破局。",
            "全文采用通俗干脆的市井白话古风，严禁堆砌晦涩骈文或假大空仙侠套话。",
        ),
        retired_prop_name="碎裂引魂铃",
        retired_prop_triggers=("碎裂引魂铃", "引魂铃"),
        retired_prop_note="碎裂引魂铃早已震碎丢进废丹井，严禁再写成谢青砚挂在腰间或摇动的现役法器",
        hidden_agendas={
            "谢青砚": (
                "我嘴上只认灵石和账本，其实心里记着当年灵根受损时温疏月偷偷放进药柜的半瓶护脉膏，生怕拖累她被执法堂问责才处处装作只讲买卖。",
                "爱拨算盘算开销、拿药材成色说事、真动了情分反而故意把话说得像做生意",
            ),
            "温疏月": (
                "我查药庐查得最严，其实是为了提前把谢青砚账本里容易被长老抓把柄的页脚全按戒律补死；可我性子太冷不会哄人，一开口就像在审犯人。",
                "言简意赅、动不动引宗门条文、话到嘴边藏半句，沉默时比开口更有分量",
            ),
            "沈九娘": (
                "我装疯卖傻守着丹房二十年，就等着有人敢真拿旧账本掀开长老们的盖子。",
                "满嘴市井土话、爱边嗑瓜子边放冷箭点破关键",
            ),
        },
        chapter_seeds=(
            "【第 1 章推进细纲：假灵草当堂反杀盘库】\n当前舞台：外门药庐青石院\n本章严格控场在场角色：谢青砚、温疏月\n本章情绪档位：轻松打脸换气 + 活人互损\n本章核心推进与拍子骨架：温疏月拎着折枝玉尺突击盘查药庐，谢青砚当场捻碎一株掺了石粉的充数灵草，借宗门戒律反把执法堂推到替她作证的位置，却在库底木箱发现一枚长老私印残蜡。",
            "【第 2 章推进细纲：雨夜廊下的半碗姜汤】\n当前舞台：药庐熄灯后的青瓦回廊\n本章严格控场在场角色：谢青砚、温疏月\n本章情绪档位：脱道具走心私密对手戏 + 破防温差\n本章核心推进与拍子骨架：大雨封山，两人放下玉尺和账本坐在檐下分喝半碗热姜汤，脱道具走心点破当年那半瓶护脉膏的旧情，嘴硬的执法师姐第一次露了真心话。",
            "【第 3 章推进细纲：赤砂笔反锁黑心丹炉】\n当前舞台：丹房二阶火堂\n本章严格控场在场角色：谢青砚、沈九娘、宋清晏\n本章情绪档位：智斗博弈升级 + 能力跃迁\n本章核心推进与拍子骨架：宋清晏带着算灵竹筹来抢库房印信，谢青砚联合嗑瓜子的沈九娘用赤砂判官笔锁死火候逼出假丹黑烟，当众夺回药庐独立查账令牌。",
        ),
        volume_spec={
            "volume_index": 2,
            "volume_id": "vol_02",
            "title": "青囊假账与执法暗纹",
            "volume_kind": "fast_intro",
            "start_chapter": 1,
            "end_chapter": 16,
            "subgenre_gameplay": "仙门查账推理 + 丹药造假规则反制",
            "ceiling_reveal": "失踪多年的旧药录实为前任掌门留下的灵脉分账总契",
            "mechanism_upgrade": "谢青砚凭查账令牌获得执法堂协查印，可跨堂调阅长老旧单",
            "epilogue_hook_intent": "总契最后一页赫然签着温疏月师尊的朱砂名讳",
        },
    ),
)
