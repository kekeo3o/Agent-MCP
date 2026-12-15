"""Blinded content review of the cached sources. No model responses used."""
# WorkBench raw row (zero based) -> compact standalone business passage.
# The key is the first message on that subject, not a subsequent sender variant.
MAIL = {
    0: "Could you share your ideas for planning the leadership training workshop?",
    1: "The website logo is ready ahead of schedule. Let me know if it needs any tweaks.",
    7: "I've been assigned the task of designing the interface for the settings page.",
    8: "I've run into a few issues with the digital transformation conference. Could you offer some advice?",
    12: "A quick reminder to prepare for next week's project debrief.",
    13: "I'll be working on the animation for the carousel.",
    18: "I'm having trouble with the Health and Wellness Expo and would welcome your advice.",
    19: "The user management bug is fixed ahead of schedule. Could you review the change?",
    21: "I'll be building the prototype for the login system.",
    23: "The API for managing user profiles is ready for review ahead of schedule.",
    24: "Can we set up a meeting to discuss the annual summary?",
    25: "I'm starting the profile page alignment fix today. Any resources you'd recommend?",
    27: "I'm starting the website color update today. Do you have any suggestions?",
    34: "When would you have time to hear my ideas for the IT systems update briefing?",
    44: "What would you suggest for the employee recognition event?",
    46: "I'd value your input on planning the corporate governance workshop.",
    54: "The quarterly tech roundup is next week. Let's get ready for it.",
    59: "I fixed the content delivery bug early. Could you check whether anything needs adjusting?",
    62: "Just a reminder to get ready for next week's project kickoff.",
    64: "I've finished my work for the marketing strategy session and would appreciate feedback.",
    69: "The Django upgrade is complete ahead of schedule. Please review it when you can.",
    74: "I have some ideas for the team retreat. When could we talk?",
    84: "Could you help with the plans for the Customer Insight Forum?",
    94: "Can we meet to discuss the details of the supply chain improvement workshop?",
    103: "I'm starting work on improving the search query today. Any resources to suggest?",
    128: "Our corporate social responsibility initiative is next week. Let's get prepared.",
    144: "Could you share your thoughts on planning the product launch analysis?",
    163: "I finished integrating Google Maps into the frontend early. Please take a look.",
    193: "I've finished improving the feedback submission experience. Could you review it?",
    216: "Can we meet to go through the details of the risk management forum?",
}
# Taskmaster self-dialogs row -> independent issue; use first USER span unless specified.
REPAIRS = {
    122: "减速时车头抖动。",
    140: "车辆过热，发现一摊冷却液。",
    179: "需要更换机油并进行轮胎换位。",
    194: "副驾驶车窗无法打开。",
    278: "轮胎瘪了。",
    286: "右后轮附近有很大的咔啦声。",
    296: "驾驶侧后轮慢漏气。",
    312: "发动机故障灯亮起，副驾驶车窗难以升起，还想检查油液和刹车。",
    334: "发动机故障灯亮起。",
    390: "直行时车辆向右跑偏。",
    411: "遥控钥匙无法锁车。",
    505: "起步时发动机转速上升，车却未能马上移动。",
    515: "希望更换机油并做保养。",
    524: "需要更换一条轮胎。",
    605: "车辆几天来都需要搭电才能启动。",
    633: "需要更换刹车部件和机油。",
    670: "车辆前轴出现裂纹。",
    703: "想更换消音器并检查车轮定位。",
    776: "电池指示灯亮起。",
    819: "轮胎扎了钉子。",
    822: "发动机发出很大的尖锐异响。",
    860: "刹车灯不亮。",
    895: "轮胎警示灯亮起。",
    910: "空调发出很大的噪声。",
    916: "转向柱传来明显震动。",
    917: "刹车时有尖响和突然卡紧的感觉。",
    997: "行驶动力略有下降。",
    1069: "希望更换减震器。",
    1190: "从静止加速时出现摩擦异响，发动机故障灯亮起。",
    1352: "制动时要用力踩踏或连续踩几次。",
    1416: "刹车灯一直亮着。",
    1464: "等红灯怠速时发动机反复失火。",
    1562: "需要更换消音器和尾管。",
    1598: "怀疑动力转向系统有故障。",
    1649: "方向盘会卡住。",
    1686: "排气管冒黑烟。",
}
VEHICLE_SPAN = {411: 1}
REASON_SPAN = {334: 1, 515: 1, 860: 1}
# Remove a second vehicle, the same component-only issue and matching old issues.
SKIP = {390: "旧样本已有车辆跑偏", 1686: "同车型已保留", 1562: "与消音器更换近似",
        524: "仅需新轮胎，缺少故障细节", 515: "与更换机油及保养近似"}
# Standalone AddEvent records. Bands or sports teams only, no customer names.
SINGLE = {68, 69, 72, 79, 85, 99, 100, 106, 110, 116}
NAMES = "Ada Bela Cora Dax Eli Faye Gina Hugo Iris Juno Kai Lia Max Noel Ora Pia Quin Ren Sid Tia Uma Vera Wynn Zia".split()
LOCATIONS = "霜河 桐湖 予安 凌川 枫谷 澄海 春溪 乔林 蓝田 青崖 墨石 晴林 白帆 西岭 若水 暮云 泊光 海星 轻舟 秋禾 红松 明池 乐山 依溪".split()
