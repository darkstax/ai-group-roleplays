"""Update KB entries: better keywords, richer content, seeded match_count.

Run after import_kb_entries.py has been executed.
"""
import asyncio
import json
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kb import KnowledgeBaseManager

# ── Keyword updates (match real user speech) ──────────────────────────────
KEYWORD_UPDATES = {
    # body_part male — users say "有点弯" not "弯曲"
    "body_male_shape": ["肉棒", "有点弯", "上翘", "笔直", "龟头", "蘑菇头", "柱身", "青筋", "粗大", "形状"],
    "body_male_color": ["颜色", "发红", "发紫", "充血", "龟头颜色", "血管明显", "皮肤色", "深色", "肿胀"],
    "body_male_smell": ["气味", "味道", "闻起来", "腥味", "体味", "汗味", "麝香", "雄性味道", "洗干净"],
    "body_male_texture": ["触感", "摸着", "皮肤", "血管", "温度", "发烫", "光滑", "硬", "热"],
    "body_male_erection": ["硬了", "勃起", "翘起来", "充血", "抬头", "站起来", "苏醒", "弹出来", "完全勃起"],
    "body_male_proportion": ["体型差", "对比", "尺寸", "好大", "塞进去", "装得下", "比例", "撑开", "反差"],
    "body_male_small": ["短小", "太小", "细细的", "不够长", "发育", "袖珍", "小", "细小", "对比"],
    "body_male_premature": ["早泄", "忍不住", "想射", "没几下", "太快了", "秒射", "控制不住", "射精"],
    "body_male_dysfunction": ["不举", "硬不起来", "软的", "起不来", "不行", "没反应", "勃起障碍", "疲软"],
    "body_male_contrast": ["两根", "对比", "大小", "同框", "差别", "差距", "一起看", "摆在一起", "比较"],
    # body_part futa
    "body_futa_growth": ["扶她", "长出来", "激活", "变身", "出现", "从下面", "伸出", "硬起来", "唤醒"],
    "body_futa_dual": ["双性", "扶她", "两个都有", "阴道", "肉棒", "同时", "一起", "两根", "并存"],
    "body_futa_visual": ["反差", "白丝", "旗袍", "撑起来", "帐篷", "扶她", "校服", "裙子", "轮廓"],
    "body_futa_self": ["自交", "口交自己", "自己玩", "舔自己", "自慰", "扶她", "角度", "自己来"],
    # body_part female
    "body_hands": ["手", "手指", "握紧", "指甲", "抓", "掐", "掌心", "手心", "攥着"],
    "body_waist": ["腰", "细腰", "弓起来", "扶着腰", "腰线", "腰窝", "掐着腰", "腰部", "弓起"],
    "body_neck": ["脖子", "后颈", "吻痕", "颈窝", "喉结", "颈部", "锁骨", "脖颈", "吻脖子"],
    "body_stomach": ["肚子", "小腹", "腹部", "鼓起来", "腹肌", "平坦", "按压", "受不住"],
    # language
    "lang_moan": ["呻吟", "叫床", "喘息", "声音", "叫出声", "忍不住", "喘气", "呼吸", "哼哼"],
    "lang_gibberish": ["齁", "乱叫", "胡言乱语", "失去理智", "啊哦哦", "语气词", "无意义", "语无伦次"],
    "lang_slutty": ["骚话", "浪叫", "脏话", "下流", "说骚话", "粗口", "淫语", "母猪", "母狗"],
    "lang_dirtytalk_sub": ["求饶", "轻点", "慢点", "受不了", "还要", "不要了", "太快了", "好深", "别"],
    "lang_dirtytalk_dom": ["命令", "羞辱", "挑逗", "说话", "训话", "骂人", "控制", "说你呢", "听话"],
    "lang_inner_arousal": ["心理", "内心", "想", "觉得", "明明", "忍不住", "脑子", "控制不住", "怎么回事"],
    "lang_inner_shame": ["羞耻", "太难为情", "不敢看", "丢人", "矛盾", "不该", "可是", "但是", "被看到"],
    "lang_inner_obsession": ["上瘾", "离不开", "戒不掉", "沉沦", "沦陷", "回不去", "渴望", "想要"],
    "lang_whisper": ["耳语", "耳边", "悄悄话", "低声", "气音", "贴近", "耳边说", "小声", "呵气"],
    "lang_teasing": ["逗", "调戏", "开玩笑", "调侃", "故意", "戏弄", "笑着说", "逗他"],
    # state
    "state_arousal": ["兴奋", "发情", "湿了", "硬了", "控制不住", "想要", "忍不住", "有感觉", "情动"],
    "state_sleep": ["睡着", "累", "疲惫", "昏睡", "事后", "动不了", "不想动", "瘫", "休息"],
    "state_tease": ["挑逗", "差一点", "不给", "将到未到", "急", "马上就到", "故意", "折磨", "求饶"],
    # scene
    "scene_school": ["学校", "教室", "天台", "保健室", "图书馆", "楼梯间", "校园", "上课", "放学"],
    "scene_changing": ["更衣室", "换衣服", "公共浴室", "澡堂", "更衣", "脱衣服", "浴场", "裸体"],
    # progression
    "progress_continue": ["继续", "接着写", "然后", "后面呢", "继续剧情", "再写", "续写", "接着来"],
    "progress_speedup": ["加速", "快进", "跳过", "快点", "直接", "简短些", "别废话", "快点到"],
    "progress_detail": ["详细", "展开", "具体点", "细写", "放大", "细致", "细节", "慢慢写", "仔细写"],
    "progress_next": ["下一步", "接下来", "新场景", "换场景", "之后呢", "转到", "切换", "之后"],
    # sensory copies
    "sensory_touch": ["抚摸", "摸", "触感", "皮肤", "触碰", "爱抚", "手感", "摸着", "接触"],
    "sensory_scent": ["味道", "闻", "气味", "体味", "气息", "闻起来", "香", "嗅", "鼻尖"],
    "sensory_taste": ["尝", "味道", "咸", "腥", "甜", "口水", "唾液", "舔", "滋味"],
    "fluid_love": ["湿", "流水", "爱液", "淫水", "湿润", "滑", "泛滥", "湿透了"],
    "fluid_saliva": ["口水", "唾液", "银丝", "拉丝", "咂", "舔", "嘴角", "唾沫"],
    "fluid_sweat": ["汗", "出汗", "汗珠", "湿透", "汗水", "黏", "汗味", "潮"],
    # summary
    "summary_mode": ["总结", "回顾", "整理一下", "汇总", "助手模式", "状态", "检查", "看看", "梳理"],
    # style
    "style_vocab": ["用词", "直白", "露骨", "不说人话", "别扭", "太文艺", "直接点"],
    "style_pacing": ["节奏", "段落", "长短", "张弛", "太长了", "没有节奏", "短句"],
    "style_onomatopoeia": ["拟声词", "声音", "咕", "啪", "水声", "音效", "太安静"],
}

# ── Content rewrites (说明书风格 → 参考素材风格) ─────────────────────────
CONTENT_REWRITES = {
    "sensory_touch": "被碰到腰侧的时候那里的皮肤先是一紧然后像被电到一样麻麻的顺着脊椎往上爬。手指在背上划过时指甲留下一道若有若无的白痕过几秒才消退变成淡淡的粉。大腿内侧的皮肤最薄最嫩摸上去能感觉到下面血管的跳动稍微用力就会留下红印。掌心贴上后背的时候隔着薄薄的布料能传过去的体温是最直接的信号——烫不烫稳不稳有没有在出汗全都在掌心里写着了。",

    "sensory_scent": "头发上有洗发水的香味被体温烘了一整天之后变得暖暖的甜甜的跟早上刚洗好的时候不太一样。凑近脖子的时候能闻到皮肤自身的味道混着淡淡的汗味不重但要凑很近才能捕捉到的那种——是对方靠近时第一个传过来的信号。最浓的地方是锁骨上方和耳后体温最高气味被催得最厉害每次呼吸都能换一轮新的。",

    "sensory_taste": "脖子上的皮肤舔起来是微微咸的带一点点涩舌尖过处留下一道亮晶晶的水痕风一吹凉凉的。指尖放进嘴里的时候能尝到汗的咸和皮肤的淡混在一起的味道。最浓的地方是嘴唇——吻过之后留下的味道里有对方刚从外面带回来的空气。",

    "fluid_love": "一开始只是缝隙里渗出一点透明的液体亮晶晶的黏在唇瓣上。慢慢地越流越多顺着大腿往下淌留下一条反光的轨迹。手指碰上去的时候能拉出细细的丝在光下闪一下然后断了。爱液的气味不重但凑近了能闻到——淡淡的有点腥带一点点甜。",

    "fluid_saliva": "接吻的时候嘴角溢出的唾液拉成一条银丝挂在两个人的嘴唇之间等分开了才断掉在下巴上留下一道湿痕。口交的时候唾液顺着柱身往下流混着前液一起把整根都涂得亮晶晶的。咽下去的时候喉结上下一滚声音在安静的房间里特别响。",

    "fluid_sweat": "额前的碎发被汗水黏在皮肤上细密的汗珠在鼻尖上亮晶晶的。后背的汗把衬衫浸透了一大块贴着的面料颜色比周围深一圈。汗水顺着脊背往下流在腰窝那里汇成一小洼沿着中线一路滑到股缝里。混合着体液的气味在空气里积攒起来越到后面越浓。",

    "state_arousal": "一开始还能正常说话只是呼吸比平时快了一点脸颊有点热手心在出汗。然后发现自己坐不住了老想换姿势大腿不自觉地夹紧又松开。声音开始发颤一句话说到后面几个字就跑了调。到后面脑子里什么都不剩了浑身上下只有一个念头——快点。要受不了了。",

    "state_sleep": "被子卷成一团整个人蜷在里面只露出一小片后背随着呼吸慢慢起伏。脸埋在枕头里嘴角还有一点干涸的唾液痕迹。手指微微蜷着像是睡着前抓着什么。偶尔腿抽搐一下或者喉咙里发出一声含混的哼但翻个身又沉回去了。完全放松的时候身体的线条软得像没有骨头。",

    "state_tease": "被吊在高潮的边缘进不去也退不出来。身体已经完全准备好了——呼吸急促全身的皮肤都处在只要轻轻一碰就会炸开的敏感状态。但他就是不给你。手指在你最痒的地方绕着圈划过就是不落下去。你忍不住自己往前送他就退开朝你笑。想骂他说不出口想求他又太丢脸——就卡在这个上不去下不来的地方煎熬。",

    "scene_school": "午休时的空教室桌椅都空着窗帘被风吹得一鼓一鼓的光线在课桌上切成一条一条的。走廊里偶尔有人走过的脚步声和说话声——你得在那声音靠近之前恢复到正常的状态。天台上风很大把喘息都吹散了。傍晚的阳光是斜的把你靠在墙上的影子拉得很长。校园里到处都是藏不住秘密但也到处都能找到可以藏身的角落。",

    "scene_changing": "更衣室里到处都是半裸露的身体——有人在脱上衣有人在解裙子有人在换袜子。大家都在忙自己的事没空看你。储物柜打开时刚好挡住一个方向的视线。隔壁传来聊天的声音和柜门关上的哐当声。你在这片嘈杂和热气里做着自己的事——一半暴露一半隐藏。随时可能有人走过来打开你旁边的柜子。",
}

# ── match_count seeding ──────────────────────────────────────────────────
# High-frequency entries get a head start on match_count so they show up
# in fallback results when zero keyword matches occur.
MATCH_COUNT_SEEDS = {
    "body_male_shape": 5,
    "body_male_color": 3,
    "body_male_smell": 3,
    "body_male_texture": 4,
    "body_male_erection": 6,
    "body_male_proportion": 4,
    "body_male_small": 5,
    "body_male_premature": 4,
    "body_male_dysfunction": 4,
    "body_male_contrast": 5,
    "body_futa_growth": 5,
    "body_futa_dual": 3,
    "body_futa_self": 4,
    "body_hands": 4,
    "body_waist": 4,
    "body_neck": 5,
    "body_stomach": 4,
    "lang_moan": 8,
    "lang_gibberish": 4,
    "lang_slutty": 6,
    "lang_dirtytalk_sub": 6,
    "lang_dirtytalk_dom": 4,
    "lang_inner_arousal": 6,
    "lang_inner_shame": 5,
    "lang_inner_obsession": 4,
    "state_arousal": 6,
    "state_sleep": 4,
    "state_tease": 5,
    "scene_school": 5,
    "scene_changing": 4,
    "sensory_touch": 4,
    "sensory_scent": 3,
    "sensory_taste": 3,
    "fluid_love": 5,
    "fluid_saliva": 4,
    "fluid_sweat": 4,
}


async def main():
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge", "quill_kb.db")
    kb = KnowledgeBaseManager(db_path)
    await kb.initialize()

    # 1. Update keywords
    kw_ok = 0
    kw_err = 0
    for eid, new_kws in KEYWORD_UPDATES.items():
        try:
            await kb.conn.execute(
                "UPDATE knowledge_base SET keywords = ? WHERE entry_id = ?",
                (json.dumps(new_kws, ensure_ascii=False), eid),
            )
            await kb.conn.commit()
            kw_ok += 1
        except Exception as e:
            print(f"  [KW ERR] {eid}: {e}")
            kw_err += 1
    print(f"Keywords updated: {kw_ok}, errors: {kw_err}")

    # 2. Rewrite content
    cw_ok = 0
    cw_err = 0
    for eid, new_content in CONTENT_REWRITES.items():
        try:
            await kb.conn.execute(
                "UPDATE knowledge_base SET content = ? WHERE entry_id = ?",
                (new_content, eid),
            )
            await kb.conn.commit()
            cw_ok += 1
        except Exception as e:
            print(f"  [CW ERR] {eid}: {e}")
            cw_err += 1
    print(f"Content rewritten: {cw_ok}, errors: {cw_err}")

    # 3. Seed match_count
    mc_ok = 0
    mc_err = 0
    for eid, seed in MATCH_COUNT_SEEDS.items():
        try:
            await kb.conn.execute(
                "UPDATE knowledge_base SET match_count = ? WHERE entry_id = ?",
                (seed, eid),
            )
            await kb.conn.commit()
            mc_ok += 1
        except Exception as e:
            print(f"  [MC ERR] {eid}: {e}")
            mc_err += 1
    print(f"match_count seeded: {mc_ok}, errors: {mc_err}")

    # 4. Verify
    all_entries = await kb.get_all_entries(enabled_only=False)
    print(f"\nTotal entries: {len(all_entries)}")
    # Show a sample
    for e in all_entries:
        if e["entry_id"] in KEYWORD_UPDATES:
            kws = json.loads(e["keywords"])
            print(f"  {e['entry_id']}: kws={kws[:4]}... mc={e['match_count']}")
            break

    await kb.close()


if __name__ == "__main__":
    asyncio.run(main())
