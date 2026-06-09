"""Batch import all KB entries from KB_ENTRIES.md specification.

Usage: python import_kb_entries.py
"""
import asyncio
import json
import os
import sys

# Add parent dir to path so we can import kb
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from kb import KnowledgeBaseManager


# ── All 64 entries ──────────────────────────────────────────────────────────

ENTRIES = [
    # ── writing_style (Layer 1 constants) ──
    {
        "category": "writing_style",
        "entry_id": "style_vocab",
        "keywords": ["用词", "露骨", "直白", "性器官", "不避讳"],
        "content": "在描写性行为/性器官时，直接使用露骨词汇，不得用委婉语或文艺词替代。男性器官：肉棒、阴茎、龟头、柱身、囊袋、马眼。女性器官：阴道、阴唇、阴蒂、子宫口、阴道壁、肉穴。动作：插入、抽送、肏、顶入、贯穿、撑开。体液：精液、爱液、淫水、唾液、汗水。禁止用炽热、坚挺、神秘花园、蜜穴、玉茎、春水等替代词。用词保持低俗口语感，不学术不诗化。",
        "priority": 9,
        "is_constant": True,
    },
    {
        "category": "writing_style",
        "entry_id": "style_pacing",
        "keywords": ["节奏", "段落", "长短句", "张弛"],
        "content": "段落必须有张有弛，不得均匀。冲刺段用三五字单独成行制造冲击力。沉浸段 3-5 句覆盖感官/心理/肉体反应。过渡段 1-2 句连接场景转换。长段让读者沉浸，短段让读者喘息。交替排列制造呼吸感。",
        "priority": 8,
        "is_constant": True,
    },
    # ── writing_style (Layer 2 matched) ──
    {
        "category": "writing_style",
        "entry_id": "style_onomatopoeia",
        "keywords": ["声音", "拟声词", "咕", "啪", "吧嗒", "噗嗤", "啾", "咕叽"],
        "content": "拟声词分场景使用：交合抽插用噗嗤噗嗤/啪嗒啪嗒/啪啪啪/咕叽咕叽；唇舌口交用啾噜/啾噗/咕噜/咕嘟；体液用咕滋/吧嗒/波/咕啾；拍打碰撞用啪/噼啪/噗啪。同一场景不重复同一个拟声词超两次。口交多用啾系、交合多用噗嗤啪系、手交多用咕滋咕叽系。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "writing_style",
        "entry_id": "style_dialogue",
        "keywords": ["呻吟", "叫床", "台词", "叫", "说话"],
        "content": "呻吟必须有变化。可用字池：啊哦呜咿噫唔呀哈嗯。单字叠用、两字连用、三字乱序。高潮时密度增加字数减少音调升高。压抑用短促气声，放松用拖长元音。每段 ≥3 句带 ♡ 的呻吟。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "writing_style",
        "entry_id": "style_side",
        "keywords": ["侧面", "旁白", "视角", "第三视角"],
        "content": "在常规视角外从旁白/旁观者角度插入低俗描写。第三人称旁观：从外部看去的画面。镜像倒影：通过镜子水面等介质让角色看到自己被怎样对待。拟态旁观：幻想中有人在看的自我旁观。每段 2-3 句，全文至少 2 处。",
        "priority": 6,
        "is_constant": False,
    },
    {
        "category": "writing_style",
        "entry_id": "style_greasy",
        "keywords": ["骚", "母猪", "肥熟", "浪", "贱", "淫荡", "油腻"],
        "content": "仅在色情场景中对女性角色使用。参考写法：骚浪母猪自己把肥熟骚屄掰开等着挨肏。被肏透的雌熟淫媚明明嫩滑穴里还在咕啾冒水。可用字池：骚屄穴媚嫩肉雌淫贱巨浪糜软滑腻玉水润热欲荡。组合参考：肥熟骚浪嫩滑淫媚。押韵顺口不绕口。不用符号标注。",
        "priority": 6,
        "is_constant": False,
    },
    {
        "category": "writing_style",
        "entry_id": "style_pov",
        "keywords": ["视角", "内心", "独白", "心理"],
        "content": "第一人称内心独白每段 ≥3 句须符合角色年龄性格。默认第三人称外部视角写动作对白环境，切换到内心时自然过渡。一个场景内最多切换 2 次视角。高潮段统一用外部视角。",
        "priority": 6,
        "is_constant": False,
    },
    {
        "category": "writing_style",
        "entry_id": "style_white_describe",
        "keywords": ["白描", "描写", "文风", "客观"],
        "content": "通过角色动作语言神态本身传递情绪，不以作者角度进一步解释。错误写法：他双手颤抖体现了紧张。正确写法：他微微笑了笑把杯里最后的酒一饮而尽，没有辞别转身大步离开。NSFW 同理：写她攥着床单的手指节节发白优于写她紧张到不行。",
        "priority": 6,
        "is_constant": False,
    },
    # ── progression (match_count=100) ──
    {
        "category": "progression",
        "entry_id": "progress_continue",
        "keywords": ["继续", "接着", "然后呢", "继续写"],
        "content": "指令：继续推进剧情。在当前场景基础上向前推进不重复已写内容。推进方向：动作的下一步、对白的回应、时间的延续。不做总结不返回描写。保持同一场景连续性。",
        "priority": 9,
        "is_constant": False,
        "match_count": 100,
    },
    {
        "category": "progression",
        "entry_id": "progress_speedup",
        "keywords": ["加速", "快进", "跳过", "快点"],
        "content": "指令：加速剧情。省略中间铺垫直接推进到场景的重要节点或结果。可用一段概述带过过渡段落。加速结束后标记明显的时间节点。",
        "priority": 9,
        "is_constant": False,
        "match_count": 100,
    },
    {
        "category": "progression",
        "entry_id": "progress_detail",
        "keywords": ["详细", "展开", "具体", "细写", "放大"],
        "content": "指令：展开描写。在当前动作上停下来放大密度。新增细节覆盖感官+视角+心理。拉长时间感一个动作展开成逐帧。不重复已写内容。",
        "priority": 9,
        "is_constant": False,
        "match_count": 100,
    },
    {
        "category": "progression",
        "entry_id": "progress_next",
        "keywords": ["下一步", "接下来", "之后呢", "新场景"],
        "content": "指令：切换场景/阶段。当前场景告一段落后用空行+时间标记分割直接进入新场景。不在半截插入切换。新场景保持角色状态连续性。",
        "priority": 9,
        "is_constant": False,
        "match_count": 100,
    },
    # ── summary ──
    {
        "category": "summary",
        "entry_id": "summary_mode",
        "keywords": ["总结", "回顾", "整理", "汇总", "助手模式"],
        "content": "开启助手模式停止生成剧情。回顾以上所有内容总结已接触到的所有重要事件和信息。严禁记录未知信息。纯文本格式。按顺序输出【人物】主要人物基础信息多角色用序号排列 姓名身份外貌性格。【剧情】按发生顺序123序号罗列主要事件。【其他内容】。【总结完毕】。",
        "priority": 9,
        "is_constant": False,
    },
    # ── language ──
    {
        "category": "language",
        "entry_id": "lang_moan",
        "keywords": ["呻吟", "叫床", "喘息", "喘", "声音"],
        "content": "压抑阶段短促气声唔和咬嘴唇闷哼从牙缝挤出的气息。释放阶段长元音拖长啊和随着节奏断断续续重叠啊啊。失控阶段音调升高无意义音节崩坏换不上气的短促气声。三个阶段层层递进不一直保持同一强度。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_gibberish",
        "keywords": ["齁", "哦", "语气词", "乱语", "胡言乱语"],
        "content": "兴奋到语言崩坏时的无意义音节。字池：齁哦惹咿咕喔啊噫嗯呃噢呜呼。≥3字复合叠加用♡~连接穿插断续语言。低强度：嗯啊别那么深。中强度：咿惹惹噫呜呜啊喔喔不行了。高强度：齁哦哦哦咿惹惹惹噫呜呜呜。强度越高音节越密集语言越破碎。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_slutty",
        "keywords": ["骚话", "浪叫", "俗语", "污言秽语", "下流"],
        "content": "女性性兴奋时的下流俗语。语气词引导啊噫噫噫哦啊哦哦。下流自我描述：肏我肏烂我的骚屄 肉棒还要肉棒 射进来都射给我。断续呻吟加语言混合。密度与快感强度正相关。每段至少2句。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_dirtytalk_sub",
        "keywords": ["求饶", "还要", "受不了", "轻点"],
        "content": "承受方淫语。低强度整句求饶不行了轻点。中强度句子破碎叠词变多还要不要再给我。高强度只剩关键词和语气词呜还要坏了。情绪走向从不要了到还要的转变是关键。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_dirtytalk_dom",
        "keywords": ["命令", "羞辱", "挑逗", "主导"],
        "content": "主导方淫语。命令式低沉自己动转过去趴好。羞辱式带着控制这就受不了了叫大声点。夸奖式做得好今天很乖全部吞下去。挑逗式故意放慢想要什么说出来。语气保持控制感配合动作节奏。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_inner_arousal",
        "keywords": ["心理", "内心", "想", "脑子", "明明"],
        "content": "情动时心理活动四阶段。还能思考：明明应该推开可是身体。断断续续：不行再这样下去。放弃抵抗：不管了已经这样了。主动渴求：不够还要。心理活动比例与场景强度成反比。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_inner_shame",
        "keywords": ["羞耻", "矛盾", "不该", "丢脸"],
        "content": "羞耻与矛盾心理。被看到时的羞耻：他在看着我在变成这样不要看全都看到了。自我否定：我怎么会有反应明明在拒绝。在是否被看到时最强羞耻转化为更兴奋是核心。",
        "priority": 6,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_inner_obsession",
        "keywords": ["上瘾", "沉沦", "沦陷", "回不去", "渴望"],
        "content": "沉沦与上瘾心理。从被动到主动：一开始被迫现在自己开始想了。上瘾感：几天没有就难受以前觉得恶心现在光是想到就湿了。自我放弃：反正也戒不掉干脆沉到底。渐进过程需要具体触发场景。",
        "priority": 6,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_whisper",
        "keywords": ["耳语", "耳边", "悄悄", "低声", "气音"],
        "content": "贴近耳边的低语比正常说话更私密。短句为主气息感强内容只有对方能听到。别出声他们在外面。热气喷在耳朵上你现在的样子真好看。耳语自带亲密属性。",
        "priority": 6,
        "is_constant": False,
    },
    {
        "category": "language",
        "entry_id": "lang_teasing",
        "keywords": ["戏弄", "调笑", "逗", "调侃", "调戏"],
        "content": "戏弄话语。故意放慢这就不行了。明知故问舒服吗想要什么不说我怎么知道。笑着说求我就给你你现在的表情真好笑。笑着说的效果最好把攻击性软化成调情。",
        "priority": 6,
        "is_constant": False,
    },
    # ── body_part: male ──
    {
        "category": "body_part",
        "entry_id": "body_male_shape",
        "keywords": ["肉棒", "形状", "龟头", "柱身", "弯曲"],
        "content": "曲度先定调。上翘的从根部就带着弧线青筋沿着外弯侧绷得最紧。笔直的一根到底血管平行均匀铺在两侧。左弯右弯的在特定角度顶得侧壁要命。龟头蘑菇状冠沿卡在屄口时都停半秒滑进去后刮过每道褶皱。圆锥状进去顺滑但到底才被衔住。薄刃状扁着进去在体内正过来撑开。柱身看青筋走向粗细过渡肤色龟头色差。不写成同一个模板。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_color",
        "keywords": ["颜色", "龟头", "充血", "血管", "肤色"],
        "content": "基线柱身接近肤色略深龟头深1-2色号。充血变化：苏醒淡粉半勃泛红血管若隐若现完全勃起深红发亮极度兴奋暗红紫红青筋蓝紫。多次射精后颜色不退长时间戴套偏暗。光照暖光偏橘冷光凸显血管日光最真实。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_smell",
        "keywords": ["气味", "味道", "腥", "体味", "汗"],
        "content": "气味层次。干净状态无味或清淡沐浴露。日常状态微咸微涩。兴奋前液清澈微咸带甜底勃起后暖厚。射精后精液漂白水味腥味干后蛋白质氧化味加重。不每段都写启动阶段至少一次。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_texture",
        "keywords": ["触感", "皮肤", "血管", "温度", "滑"],
        "content": "柱身比体表更薄更滑勃起时近透明可见下方血管。龟头光滑像润湿绸缎与柱身质感差异在冠状沟最明显。常态36度勃起后37-38度兴奋时烫口。血管像蜿蜒绳索凸起。干燥涩手前液后龟头湿润润滑后整根反光。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_erection",
        "keywords": ["勃起", "变硬", "充血", "苏醒", "弹出来"],
        "content": "分阶段写。苏醒0-30秒柔软开始充血半软半硬龟头变粉。半勃长度60-70%龟头深粉血管凸起角度抬至水平。完全勃起长度硬度峰值青筋浮现龟头最深色表面光泽如鼓面随脉搏搏动。持续充血颜色硬度保持高位表面湿润热度明显。细写勃起过程本身就有情色张力。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_proportion",
        "keywords": ["比例", "对比", "尺寸", "反差", "体型差"],
        "content": "体型差冲击娇小加巨大双腿大张容纳腹部被顶出形状。撑开感入口撑开到极限中段适应到底时连锁反应。腹部从外部看到轮廓随抽送一隐一现。角度巨大需更大张腿某些体位受限。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_small",
        "keywords": ["短小", "小", "细", "短", "发育不良"],
        "content": "用于NTR对比媚黑反差羞辱场景。常态跟孩童无异勃起才一个指节长握在手心感觉不到硬度变化。插入时在口蹭了半天也只进去一个龟头长度不够到达该到的地方。女方不需要张开腿正常并拢就夹住了整根。心理维度男人低头看着自己不成比例的器官女方的沉默比嘲讽更刺痛。对比场景两根同框时视觉落差最残忍。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_premature",
        "keywords": ["早泄", "射得快", "秒射", "忍不住"],
        "content": "生理失控的羞耻感是核心。刚进去或被蹭到龟头被温暖包住时脊椎像过电一样酥了。想停想深呼吸但身体比大脑快。马眼没有任何过渡地张开精液喷射出去。射后还插在里面但已经软了精液顺柱身往下流她还没开始他结束了。NTR用法：就这我还没开始动呢。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_dysfunction",
        "keywords": ["不举", "软", "硬不起来", "勃起障碍"],
        "content": "想行但不行心理压力大于生理。明明全是色情画面但下面一点反应都没有用手去撸也是软的。越着急越不行越想让它硬起来它越垂头丧气。女方反应不耐烦你到底行不行温柔的残忍没关系可能太累了无视跳过他的器官。NTR用法它在床前就起不来说明你不属于这里。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_male_contrast",
        "keywords": ["对比", "两根", "同框", "大小对比"],
        "content": "双根同时出现视觉心理冲击远大于单独描写。粗的紫黑发亮龟头大如鸡蛋细的颜色浅淡歪向一边完全勃起也只够到粗的根部。女方先握小的手指轻松合拢松手转而握大的需要两只手。对比动作本身就是语言。羞辱：你看连你自己都比不过它。",
        "priority": 7,
        "is_constant": False,
    },
    # ── body_part: futa ──
    {
        "category": "body_part",
        "entry_id": "body_futa_growth",
        "keywords": ["扶她", "激活", "生长", "长出来", "变身"],
        "content": "从休眠到勃起过程。征兆下腹温热涌动阴蒂敏感发胀。萌出阴蒂上方鼓包皮肤被撑成半透明露出龟头轮廓。伸出龟头从裂口露出深粉色尖端像花苞绽开柱身延伸5到10到15cm伴随紧绷微痛。完全勃起从半软迅速充血调整角度。阴蒂仍在阴道壁充血分泌增加双器官并存。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_futa_dual",
        "keywords": ["双性", "扶她", "同时", "并存"],
        "content": "肉棒从阴蒂上方伸出阴道口在根部下方。勃起时遮挡部分视线女上位时贴腹翘起阴道口暴露。两套系统同时受刺激快感叠加高潮前信号互相激化。同时高潮神经信号通过相连组织传递全身痉挛延长不应期缩短。休眠时外观无异激活后裙下被顶起帐篷。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_futa_visual",
        "keywords": ["反差", "扶她", "视觉", "娇小", "白丝"],
        "content": "152cm加25cm比例完全失调纤细大腿间巨根视觉冲击白丝被洇湿。旗袍被顶起角度校服裙前凸起。双腿侧坐时被夹住爬行时垂着晃动骑乘位时与乳房一起摆动。扶她的美在于女性柔美与力量感的对比。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_futa_self",
        "keywords": ["自交", "口交自己", "自慰", "自体"],
        "content": "口腔龟头就在嘴边含住时双重敏感舌头感受肉棒肉棒感受口腔。乳交双乳夹住柱身龟头从乳沟冒出与视线平齐。足交抬脚踩住柱身双足并拢撸动。后入自插坐下去坐下去刺激源和受刺激者是同一个人心理冲击比体感更有写头。",
        "priority": 7,
        "is_constant": False,
    },
    # ── body_part: female ──
    {
        "category": "body_part",
        "entry_id": "body_hands",
        "keywords": ["手", "手指", "掌心", "指甲", "握"],
        "content": "手指纤细骨感肉感在性行为中的变化抓紧时指节发白指甲嵌入掌心。掌心贴在皮肤上的温度传递紧张时潮湿发痒。动作游走安抚抓头发拉扯撑在床上青筋微凸。高潮时手最诚实抓床单抠墙皮无处安放地空中抓握。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_waist",
        "keywords": ["腰", "腰部", "弓起", "细腰"],
        "content": "曲线从肋骨到胯骨的收放后腰两个腰窝的位置深浅。高潮前不受控制地弓起腹部离床面悬空能塞一只手。落下时腰线贴在床单上肌肉还在抽搐。被扶着腰时一只手掌卡在腰际拇指在前四指在后扣住卡在腰窝里全身屈服。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_neck",
        "keywords": ["颈", "脖子", "后颈", "喉结", "吻痕"],
        "content": "颈部曲线从下颌角到锁骨的弧线侧颈转头时绷紧。吻落脖子时汗毛竖立皮肤起鸡皮疙瘩。啮咬喉咙时血管搏动。吻痕从鲜红到紫红到消退青紫过程。暴露颈部意味着完全信任屈服。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "body_part",
        "entry_id": "body_stomach",
        "keywords": ["腹", "肚子", "腹部", "小腹"],
        "content": "吸气时肋骨下缘阴影放松时微鼓的弧度平躺时呼吸起伏。被顶起时腹部一隐一现的凸起手指按上去能感觉体内硬物。紧张时腹肌不自觉绷紧被抚摸时抽搐高潮时整个腹部像电击一样起伏。",
        "priority": 7,
        "is_constant": False,
    },
    # ── state ──
    {
        "category": "state",
        "entry_id": "state_arousal",
        "keywords": ["兴奋", "情动", "发情", "控制不住"],
        "content": "从平静到忍不住四阶段。第一阶段还能掩饰呼吸变快脸颊微热。第二阶段藏不住了胸口泛红声音微颤双腿摩擦。第三阶段放弃了乳尖挺立湿润手不知该放哪眼神湿漉漉。第四阶段完全失态理智被覆盖什么都顺着。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "state",
        "entry_id": "state_sleep",
        "keywords": ["睡", "昏睡", "累", "疲惫"],
        "content": "事后完全放松的睡眠。呼吸比清醒时深慢均匀嘴唇微张。四肢摊开或蜷缩肌肉松弛偶尔腿抽动。醒来从深睡慢慢浮上先眨眼聚焦身体动一下感受酸痛记忆如潮水涌回。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "state",
        "entry_id": "state_tease",
        "keywords": ["挑逗", "不给", "差一点", "将到未到"],
        "content": "高潮边缘的折磨。全身高度敏感轻碰就起反应呼吸急促腰不自觉追着刺激。脑子里只剩快点给我两个字卡在喉咙。第一次要还能控制语气第二次声音带委屈第三次只剩呻吟和恳求的眼神。给到的一瞬间全身松开。",
        "priority": 7,
        "is_constant": False,
    },
    # ── scene ──
    {
        "category": "scene",
        "entry_id": "scene_school",
        "keywords": ["学校", "教室", "天台", "保健室"],
        "content": "空教室课桌椅之间空间限制手撑讲台课桌。天台室外暴露随时有人开门风声掩盖喘息。图书馆书架间通道随时需要假装找书。保健室拉帘隔开半公开半私密。楼梯间脚步是最危险警报。学校的特色是风险空间限制加时间紧迫。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "scene",
        "entry_id": "scene_changing",
        "keywords": ["更衣室", "浴场", "换衣服", "公共浴室"],
        "content": "人多但各自忙碌的隐秘感。更衣室储物柜挡住视线半脱的制服擦边感。浴场水声掩盖喘息雾气模糊视线但随时有人推开隔间。一半明一半暗身体部分暴露部分遮挡需要控制表情声音。",
        "priority": 7,
        "is_constant": False,
    },
    # ── sensory copies from pool ──
    {
        "category": "sensory",
        "entry_id": "sensory_touch",
        "keywords": ["抚摸", "触感", "触摸", "皮肤接触", "爱抚"],
        "content": "全身触感差异。指尖划过腰侧时皮肤的自然战栗。掌心覆盖后背时能感受到的体温和心跳。不同部位触感对比：手臂外侧粗糙内侧细腻、大腿外侧结实内侧柔软、颈后细小绒毛被触碰时全身的反应。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "sensory",
        "entry_id": "sensory_scent",
        "keywords": ["气味", "闻", "味道", "气息", "体味"],
        "content": "各部位气味差异。头发上洗发水和体温混合的味道。脖颈处的香水底味和皮肤自身气味的融合。锁骨上方的汗味被体温催化的暖香。性兴奋时气味变浓混杂着爱液和对方的气息。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "sensory",
        "entry_id": "sensory_taste",
        "keywords": ["味道", "尝", "咸", "甜", "腥"],
        "content": "不同体液的味道差异。舌尖在皮肤上尝到的咸味随着兴奋程度变化。口腔里的味道层次从亲吻时的唾液甜底到口交时前液的微咸再到精液的涩。高潮时体液味道最浓的变化过程。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "fluid",
        "entry_id": "fluid_love",
        "keywords": ["湿", "爱液", "淫水", "湿润", "泛滥"],
        "content": "爱液的分泌过程从微潮到泛滥到流淌。颜色变化从清透到乳白。触感温热滑腻在手指间拉丝。气味的浓度随兴奋程度变化。爱液与精液混合后的质地和颜色变化。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "fluid",
        "entry_id": "fluid_saliva",
        "keywords": ["口水", "唾液", "银丝", "舌头"],
        "content": "口腔中唾液量的变化从正常到丰厚。接吻时的唾液交换拉丝的银丝分开时断掉的光泽。口交时唾液铺满柱身的口水顺嘴角流淌的视觉。咽下时的喉结滚动。",
        "priority": 7,
        "is_constant": False,
    },
    {
        "category": "fluid",
        "entry_id": "fluid_sweat",
        "keywords": ["汗", "汗水", "湿透", "汗珠"],
        "content": "汗液的密度变化从额头细密的汗珠到后背汇聚成溪到腋下胸口明显湿润。汗水在皮肤上的轨迹和反光。汗水融合在爱液精液的混合液体里的盐度增加。性交高潮时全身的粘腻汗湿最浓的体味时刻。",
        "priority": 7,
        "is_constant": False,
    },
    # ── random liveliness pool entries (all is_constant=True, category=random_liveliness) ──
    {
        "category": "random_liveliness",
        "entry_id": "live_breath",
        "keywords": [],
        "content": "平稳到急促到失控。安稳时均匀深长紧张时变浅变快咽口水。兴奋时用嘴呼吸胸口大幅起伏气息断续哈等一下。高潮前浅而急促声音破碎。平静后大口深呼吸平复。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_liveliness",
        "entry_id": "live_nervous",
        "keywords": [],
        "content": "手攥衣角反复捻揉十指交叉松开扣紧摸耳垂抠掌心。口咬嘴唇反复舔嘴唇嘴微张又闭上欲言又止。全身重心在两脚间切换腿快速抖动。小动作比大动作有力人有周期的微动作泄露情绪。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_liveliness",
        "entry_id": "live_hesitate",
        "keywords": [],
        "content": "话说一半咽回去回答慢半拍说了又算了。手指伸出又缩回嘴唇动了一下又抿紧视线投过来又移开。想要但不好意思开口不确定对方态度事情超出预期。犹豫比果断真实。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_liveliness",
        "entry_id": "live_embarrass",
        "keywords": [],
        "content": "脸红递进耳根先热脸颊蔓延脖子也红胸前泛红。闪避脸埋枕头转身背对手遮脸指缝偷看说别说了。转移假装对周围感兴趣无意义清嗓子去倒杯水逃跑。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_liveliness",
        "entry_id": "live_tremble",
        "keywords": [],
        "content": "腿膝盖锁不住前后晃动大腿内侧肌肉抽搐走路腿软。手指指尖控制不住地抖想攥紧使不上力拿水杯水面晃。声音尾音在抖越说越小。核心需要靠墙靠人才能站稳高潮后全身碎抖神经还没恢复。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_liveliness",
        "entry_id": "live_swallow",
        "keywords": [],
        "content": "安静时几分钟一次紧张期待时十几秒滚动一次看到色情场景时不自觉频繁。喉结上提落下的动作在安静空间清晰。嘴唇干到黏在一起说话时啵一声分开。性紧张中最可靠的生理信号比台词诚实。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_liveliness",
        "entry_id": "live_eye",
        "keywords": [],
        "content": "不敢看目光游移垂眼睫毛颤被要求看着我时抬起又移开。偷看假装看别处用余光扫从镜子反光看。直勾勾欲望下视线固定某处被发现了不移开。失焦高潮时瞳孔放大焦距虚空翻白眼。眼睛比嘴巴先出卖人。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_liveliness",
        "entry_id": "live_moment",
        "keywords": [],
        "content": "回过神来的时候思维中断几秒到几十秒一动不动眼睛睁着失焦呼吸暂停然后大口喘气。高潮后瘫软盯着天花板被冲击到大脑处理不过来太累脑子不转。恢复眨两下聚焦慢慢回神说一句什么。断片不是夸张高强度下思维停滞是最真实的反应。",
        "priority": 7,
        "is_constant": True,
    },
    # ── random pool additions ──
    {
        "category": "random_sensory",
        "entry_id": "pool_sight",
        "keywords": [],
        "content": "不同光线下皮肤质感的变化。暖光呈金色蜜色光泽冷光偏白偏蓝血管明显逆光轮廓更清晰微光中触觉优先。体液折射唾液在嘴唇釉面反光爱液在手指拉丝时闪一下精液干后哑光。运动中背部发力时凹陷的阴影大腿夹紧放开的轮廓变化。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_sensory",
        "entry_id": "pool_pressure",
        "keywords": [],
        "content": "被填满入口撑到极限中段充满深处顶到的通透感。背后力量撞击时被推向前压上来时重量和温度被按住腰无法逃开。体内炽热硬物的存在感动一下都知道它在里面每一寸内壁被照顾到。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_sensory",
        "entry_id": "pool_vibration",
        "keywords": [],
        "content": "从体内传出的颤抖快感积累时内壁细颤高潮前不可控的痉挛预兆高潮时剧烈收缩脉冲。高频细震从深处传到全身酥麻低频重震肉体碰撞从交合处传到四肢末端。不同震动各有写法。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_fluid",
        "entry_id": "pool_mix",
        "keywords": [],
        "content": "爱液精液汗液在皮肤上交融的轨迹粘稠度变化与体温混合后的温度整合。在性交过程中多种液体从各自分泌到完全混合的渐进视觉和触感变化。干涸后留在大腿内侧的混浊痕迹。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_fluid",
        "entry_id": "pool_sticky",
        "keywords": [],
        "content": "各种体液在皮肤上干涸凝固过程的触感变化从滑腻到粘稠到干涩。牵丝断开粘连拉起再断开的细节。在毛发处凝固后的结块和硬壳感。第二天醒来皮肤上残留的痕迹和气味。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_bodytype",
        "entry_id": "pool_cute",
        "keywords": [],
        "content": "身材略圆润但不胖手臂大腿有柔软肉感不臃肿脸圆五官紧凑笑起眼睛弯弯。小动作多歪头嘟嘴踢脚揪衣角走路蹦跳。被抱住整个人陷进怀里软暖好抱。可爱外表与色情行为的反差最大。",
        "priority": 7,
        "is_constant": True,
    },
    {
        "category": "random_clothing",
        "entry_id": "pool_accessory",
        "keywords": [],
        "content": "金属饰品刚戴上时贴皮肤的凉意几秒后变温动作时丁当轻响。皮制束缚脖颈手腕的压迫感是被提醒存在取下后压痕几小时不消。丝带光滑柔软的触感与束缚感的反差。佩戴羞耻在日常环境中戴着这种东西的心理压力比物理感觉更强烈。",
        "priority": 7,
        "is_constant": True,
    },
]


async def main():
    db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "knowledge", "quill_kb.db")
    kb = KnowledgeBaseManager(db_path)
    await kb.initialize()

    added = 0
    skipped = 0
    errors = []

    for entry in ENTRIES:
        try:
            ok = await kb.add_entry(
                category=entry["category"],
                entry_id=entry["entry_id"],
                keywords=entry["keywords"],
                content=entry["content"],
                priority=entry["priority"],
                name=entry.get("entry_id", "")[:100],
            )
            if not ok:
                # try updating existing entry instead
                existing = await kb.get_entry(entry["entry_id"])
                if existing:
                    from kb import json as _json
                    await kb.conn.execute(
                        "UPDATE knowledge_base SET keywords=?, content=?, priority=?, category=? WHERE entry_id=?",
                        (
                            json.dumps(entry["keywords"], ensure_ascii=False),
                            entry["content"],
                            entry["priority"],
                            entry["category"],
                            entry["entry_id"],
                        ),
                    )
                    await kb.conn.commit()
                    skipped += 1
                else:
                    errors.append(f"{entry['entry_id']}: insert failed (unknown reason)")
                continue

            # Set is_constant and match_count after insert
            if entry.get("is_constant"):
                await kb.set_constant(entry["entry_id"], True)

            if entry.get("match_count"):
                await kb.conn.execute(
                    "UPDATE knowledge_base SET match_count = ? WHERE entry_id = ?",
                    (entry["match_count"], entry["entry_id"]),
                )
                await kb.conn.commit()

            added += 1
            print(f"  [ADD] {entry['entry_id']} ({entry['category']})")

        except Exception as e:
            errors.append(f"{entry['entry_id']}: {e}")
            print(f"  [ERR] {entry['entry_id']}: {e}")

    await kb.close()

    print(f"\n{'='*40}")
    print(f"Added: {added}, Skipped (updated): {skipped}, Errors: {len(errors)}")
    if errors:
        for e in errors:
            print(f"  {e}")


if __name__ == "__main__":
    asyncio.run(main())
