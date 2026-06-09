"""Import new KB entries from XP三册 content.

Run after import_kb_entries.py. Adds entries for categories not covered by existing KB.
"""
import asyncio
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kb import KnowledgeBaseManager

NEW_ENTRIES = [
    # ── 女性心理本能系列 (7 instincts, new category: psychology) ──
    {
        "category": "special",
        "entry_id": "psych_instinct_base",
        "keywords": ["本能", "雌性本能", "女性本能", "肉体冲动", "底层心理"],
        "content": "【女性本能】是所有雌性生物基因深处共通的、无法被主观意识察觉的、以'为交合与受孕服务'为唯一目的的底层心理活动程序。它与性格、教育、伦理观无关，如同后台进程持续修正表层人格做出的决定，确保行为轨迹永远朝向张开骚穴和填满子宫这两个原始目标。这份本能是雌性作为肉便器与繁殖容器的终极体现。",
        "priority": 8,
        "is_constant": False,
    },
    {
        "category": "special",
        "entry_id": "psych_forbidden_lust",
        "keywords": ["禁忌", "禁断", "乱伦", "背德", "跨越", "阶级", "权力倒错"],
        "content": "禁断欲望本能：当跨越界线（血缘/阶级/物种/权力）的机会出现时，雌性的身体会先于理智做出反应——骚穴不受控制分泌淫水，子宫为迎接背德播种而悸动。她不会是被动的猎物，而是化身为最积极的猎手。阶级鸿沟：高位女性面对低位男性的粗俗气息时的堕落冲动。权力倒错：支配者面对被支配者性幻想时的沦陷欲望。物种跨越：人类雌性对非人雄性的交合好奇。血缘禁忌：血亲间的共鸣压倒伦理。越禁忌越兴奋，越不该做越想做。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "special",
        "entry_id": "psych_rivalry",
        "keywords": ["嫉妒", "竞争", "争夺", "雌竞", "抢男人", "被抢", "胜负"],
        "content": "竞争唤起本能：当雌性察觉配偶权受到威胁时爆发的肉体争夺行为。与真实感情无关——纯粹是繁殖容器确保优质精源的原始占有欲。即使是毫无兴趣的雄性，一旦被其他雌性觊觎或展现出高播种价值（尺寸巨大、被众多雌性追捧），就立刻成为争夺对象。表现：骚穴的示威性充血、对竞争者产生敌意、向目标主动发起更淫荡的献媚攻击。目的是在竞争者面前用肉体把雄性的精液彻底榨干。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "special",
        "entry_id": "psych_charm_thrill",
        "keywords": ["魅力", "被渴望", "存在价值", "被需要", "引诱快感", "确认"],
        "content": "女性魅力快感本能：通过确认雄性对其肉体有强烈插入与射精欲望而获得存在感满足。纯粹源于肉体被渴望的快感，与情感道德安全完全脱钩。被雄性的肉棒'需要'是确认自己作为雌性身份价值的唯一标准。当她感知到雄性因自己而勃起时——无论自己对他有无好感——骚穴都会不自觉地分泌爱液，产生被确认价值的满足感。这种满足可以压倒恐惧或痛苦。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "special",
        "entry_id": "psych_humiliation_defense",
        "keywords": ["羞辱", "防御", "反击", "被骂", "被贬低", "证明自己", "反杀"],
        "content": "羞辱防御本能：当雌性作为性对象的价值（外表/身材/年龄）被雄性公开攻击贬低时，触发的独特防御机制——以加倍展示并献上自身肉体为反击。底层逻辑：你攻击我作为性对象的资格，我就用肉体以最淫荡的方式证明给你看——我的骚穴和肉体让你无法抗拒，最终只能缴械射精。被否定的瞬间刺痛后骚穴应激收缩，随即产生用肉体证明价值的攻击冲动。不是逃避，是用性的方式赢回来。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "special",
        "entry_id": "psych_maternal",
        "keywords": ["母性", "母爱", "包容", "安抚", "奖励", "教育", "保护"],
        "content": "极端放大的母性本能：将所有雄性视为需要被教育、照顾、包容、用肉体奖励的'孩子'。雌性将自身子宫概念无限扩大，试图将世界纳入母性庇护范围。面对在生理/社会/经济上处于弱势的雄性时，产生无条件的包容保护欲。她会将自己的乳房和子宫视为安抚孩子的终极工具——献上乳房供吸吮，用骚穴包裹不安分的肉棒，作为最直接的母爱表达。",
        "priority": 7,
        "is_constant": False,
    },
    # ── 性行为仪式化系列 (ritual) ──
    {
        "category": "special",
        "entry_id": "special_sex_ritual",
        "keywords": ["性交礼", "待客", "礼仪", "献礼", "社交性交", "仪式"],
        "content": "性行为被仪式化为社交礼仪的世界观体系。核心规则：性交是一种基础且必要的待客方式，如同斟茶倒酒。男性客人进入有女眷的家庭时自觉裸露下体——这是对家中女性的尊重。主家女性通过与客人进行性交来表达欢迎。三种标准礼仪可单独或组合选择：性交礼（核心插入式交合）、臀击礼（纯粹肉体拍击与视觉享受）、舔肛礼（舌头的清洁与取悦）。客人拥有完全自主选择权。行礼者主动摆出极限柔体姿势宣告服务开始。高潮被视为对客人的谢意，内射由客人自由决定是否执行。礼毕后用口红在客人龟头、柱身、睾丸、肛门上留下唇印作为最终标记。",
        "priority": 7,
        "is_constant": False,
    },
    # ── 着衣/隔丝插入 ──
    {
        "category": "special",
        "entry_id": "special_clothed_sex",
        "keywords": ["隔丝", "着衣", "破衣", "衣物", "丝袜", "通过衣服", "不脱"],
        "content": "着衣性交规则：丝袜及紧身贴肉的淫具化服装被定义为神圣不可侵犯的存在——它们不会被任何性行为撕裂损坏。雄性隔着丝袜将肉棒连同布料一起肏入骚穴或后庭，享受丝滑织物紧裹的双层触感，称为隔丝奸淫。常规外衣是注定要被撕碎的凡俗枷锁——雄性用蛮力撕烂布料展现支配欲。服装的设计本身就有开口/留空/缩短等便利化设计，为奸淫服务。核心原则：衣服存在的意义不是遮体，是为了被以不同方式克服和绕过。",
        "priority": 7,
        "is_constant": False,
    },
    # ── 乳孔性交 ──
    {
        "category": "action",
        "entry_id": "action_nipple_fuck",
        "keywords": ["乳孔", "奶子", "奶交", "乳头", "乳房插入", "乳腺", "操奶"],
        "content": "乳孔性交：将肉棒插入雌性乳房顶端的乳孔中，对乳腺组织进行深度摩擦抽送，最终将精液灌满乳房。需要至少 D 罩杯奶水充足的乳房。乳孔天生具备弹性能被龟头撑开并主动分泌乳汁作为润滑。绝对无伤法则——乳孔和乳腺能适应任何尺寸。对雌性而言是被当成另一个骚穴来肏的满足感。单奶奸淫：将龟头滑入乳孔整根深入乳腺组织抽插。双奶齐肏：两名雄性同时插入两侧乳孔比赛。",
        "priority": 7,
        "is_constant": False,
    },
    # ── 精液利用系列 ──
    {
        "category": "fluid",
        "entry_id": "fluid_semen_use",
        "keywords": ["精液", "内射", "灌满", "中出", "浓精", "精液利用", "精液痕迹"],
        "content": "精液的多重用途描写。精液痕迹：射精后留在皮肤上的精液轨迹——从小腹顺着大腿内测流下的白色细流、干涸后形成的哑光薄膜、在毛发上凝结的硬块。精液灌注：子宫被灌满后小腹微隆的形状——那是被精液撑出的弧线，走路时能感觉到体内的精液在晃动。精液作为护身符或献礼：被指定为唯一接受精液的容器，精液被视为滋养和保护的象征。精液在皮肤上干涸的过程本身就是一个时间流逝的信号。",
        "priority": 6,
        "is_constant": False,
    },
]


async def main():
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge", "quill_kb.db")
    kb = KnowledgeBaseManager(db_path)
    await kb.initialize()

    ok = 0
    err = 0
    for entry in NEW_ENTRIES:
        eid = entry["entry_id"]
        existing = await kb.get_entry(eid)
        if existing:
            # Update
            try:
                await kb.conn.execute(
                    "UPDATE knowledge_base SET keywords=?, content=? WHERE entry_id=?",
                    (json.dumps(entry["keywords"], ensure_ascii=False), entry["content"], eid)
                )
                await kb.conn.commit()
                print(f"  [UPD] {eid}")
                ok += 1
            except Exception as e:
                print(f"  [ERR] {eid}: {e}")
                err += 1
        else:
            # New
            try:
                result = await kb.add_entry(
                    category=entry["category"],
                    entry_id=eid,
                    keywords=entry["keywords"],
                    content=entry["content"],
                    priority=entry.get("priority", 7),
                    name=eid,
                )
                if result:
                    if entry.get("is_constant"):
                        await kb.set_constant(eid, True)
                    await kb.conn.execute(
                        "UPDATE knowledge_base SET match_count=? WHERE entry_id=?",
                        (5, eid)
                    )
                    await kb.conn.commit()
                    print(f"  [ADD] {eid}")
                    ok += 1
                else:
                    print(f"  [SKP] {eid} (insert failed)")
                    err += 1
            except Exception as e:
                print(f"  [ERR] {eid}: {e}")
                err += 1

    await kb.close()
    print(f"\nDone: {ok} ok, {err} errors")


if __name__ == "__main__":
    asyncio.run(main())
