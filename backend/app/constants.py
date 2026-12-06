"""全局常量：角色、稿件/轮次/邀约/报告状态机。

本平台为本地虚构演示系统：所有时间均由“可推进模拟时钟”产生，
所有账号、机构、正文、图表均为虚构数据，不连接任何外部邮箱或论文数据库。
"""

ROLE_AUTHOR = "author"
ROLE_EDITOR = "editor"
ROLE_REVIEWER = "reviewer"
ROLE_CHIEF = "chief"
ROLE_RIGHTSHOLDER = "rightsholder"

ROLE_LABELS = {
    ROLE_AUTHOR: "通讯作者",
    ROLE_EDITOR: "责任编辑",
    ROLE_REVIEWER: "审稿人",
    ROLE_CHIEF: "主编",
    ROLE_RIGHTSHOLDER: "权利人",
}

# ---- 稿件状态 ----
MS_SUBMITTED = "submitted"              # 已投稿，等待责任编辑匿名检查
MS_ANONYMITY_FIX = "anonymity_fix"       # 匿名材料被退回，作者补正
MS_REVIEWING = "reviewing"               # 评审轮进行中（邀稿/审稿/齐备/已建议）
MS_REVISION = "revision_requested"      # 主编已作返修决定，作者处理正式返修
MS_ACCEPTED = "accepted"                 # 主编确认录用
MS_REJECTED = "rejected"                 # 主编确认拒稿
MS_WITHDRAWN = "withdrawn"               # 作者撤稿

MS_STATUS_LABELS = {
    MS_SUBMITTED: "待匿名检查",
    MS_ANONYMITY_FIX: "匿名补正中",
    MS_REVIEWING: "评审中",
    MS_REVISION: "返修中",
    MS_ACCEPTED: "已录用",
    MS_REJECTED: "已拒稿",
    MS_WITHDRAWN: "已撤稿",
}

# ---- 评审轮状态 ----
RND_ANON_CHECK = "anonymity_check"       # 新稿匿名检查（新一轮）
RND_RECRUITING = "recruiting"            # 候选核准 / 发邀请 / 补空席
RND_REVIEWING = "reviewing"              # 已有审稿人接受
RND_REPORTS_READY = "reports_ready"      # 两份有效报告齐备
RND_RECOMMENDED = "recommended"          # 责任编辑已提出建议
RND_DECIDED = "decided"                  # 主编已确认决定
RND_CLOSED_WITHDRAWN = "closed_withdrawn"

RND_STATUS_LABELS = {
    RND_ANON_CHECK: "匿名检查",
    RND_RECRUITING: "组轮邀稿",
    RND_REVIEWING: "审稿中",
    RND_REPORTS_READY: "报告齐备",
    RND_RECOMMENDED: "编辑已建议",
    RND_DECIDED: "决定已发",
    RND_CLOSED_WITHDRAWN: "撤稿关闭",
}

# ---- 邀约 / 评审任务状态 ----
ASG_PENDING = "pending"          # 待回复
ASG_ACCEPTED = "accepted"        # 已接受（正式席位任务，未交报告）
ASG_SUBMITTED = "submitted"      # 已接受且已提交正式报告
ASG_REJECTED = "rejected"        # 审稿人拒绝
ASG_TIMEOUT = "timed_out"        # 超时未回复
ASG_WITHDRAWN = "withdrawn"      # 撤回（编辑撤邀约 / 审稿人接受后退出 / 撤稿关闭 / 报告失效）
ASG_CLOSED_FULL = "closed_full"  # 争最后一席落败，席位已满自动关闭

ASG_STATUS_LABELS = {
    ASG_PENDING: "待回复",
    ASG_ACCEPTED: "已接受",
    ASG_SUBMITTED: "已提交报告",
    ASG_REJECTED: "已拒绝",
    ASG_TIMEOUT: "已超时",
    ASG_WITHDRAWN: "已撤回/退出",
    ASG_CLOSED_FULL: "席位已满关闭",
}

# 占据正式席位的状态（每轮至多 2 个）
FORMAL_ASG_STATUSES = (ASG_ACCEPTED, ASG_SUBMITTED)

# ---- 报告发放状态（本系统只采用“逐份审看后单独开放”一种协议）----
REL_UNRELEASED = "unreleased"   # 审稿人已交，责任编辑尚未审看开放
REL_RELEASED = "released"       # 经编辑审看，已单独开放给作者

# ---- 主编决定 ----
DEC_ACCEPT = "accept"
DEC_MINOR = "minor_revise"
DEC_MAJOR = "major_revise"
DEC_REJECT = "reject"

DECISION_LABELS = {
    DEC_ACCEPT: "接收",
    DEC_MINOR: "小修后接收",
    DEC_MAJOR: "大修后再审",
    DEC_REJECT: "拒稿",
}

# 回复逐条处理方式
RES_CHANGED = "changed"                # 已按意见修改（须填位置）
RES_NOT_ADOPTED = "not_adopted"       # 未采纳（须说明理由）
RES_DRAFT = "draft"                   # 草稿/未完成

# 模拟时钟起点：虚构故事第 1 日 09:00（2026-03-02 周一）
SIM_BASE_ISO = "2026-03-02T09:00:00"

# 邀请回复时限（模拟天）
INVITATION_DEADLINE_DAYS = 5

# ================================================================
# 插图使用许可（制作候选）域
#
# 本平台只采用一种证据组织协议：可复用总许可。
# 权利人对某内容来源签署一份具具体范围（期刊/语言/渠道/改编/署名要求）与期限的
# 总许可；每个使用实例放行前逐图块计算覆盖证明，单份证据必须独立覆盖全部所需
# 维度，不允许把多份证据的维度拼合；许可缩窄/撤回或作者声明撤回时，找齐所有
# 尚未公开的依赖实例重算，已合法公开的事实保留。
# ================================================================

# ---- 内容来源类型 ----
SRC_AUTHOR_OWN = "author_own"      # 作者自有（由对应作者声明）
SRC_THIRD_PARTY = "third_party"    # 第三方（须权利人明确许可）

SRC_TYPE_LABELS = {
    SRC_AUTHOR_OWN: "作者自有",
    SRC_THIRD_PARTY: "第三方素材",
}

# ---- 使用实例状态 ----
INST_PENDING = "pending"        # 待放行（未放行 / 证据失效回退）
INST_RELEASED = "released"      # 已放行，进入正式制作，待公开
INST_PUBLISHED = "published"    # 已公开（历史事实，不因后续许可变更回退）

INST_STATUS_LABELS = {
    INST_PENDING: "待放行",
    INST_RELEASED: "已放行·待公开",
    INST_PUBLISHED: "已公开",
}

# ---- 渠道 / 语言 ----
CH_WEB = "web"
CH_PRINT = "print"
CHANNEL_LABELS = {CH_WEB: "网页", CH_PRINT: "纸本"}

LANG_ZH = "zh"
LANG_EN = "en"
LANG_LABELS = {LANG_ZH: "中文", LANG_EN: "英文"}

# ---- 作者自有声明状态 ----
DECL_ACTIVE = "active"
DECL_WITHDRAWN = "withdrawn"

DECL_STATUS_LABELS = {
    DECL_ACTIVE: "生效中",
    DECL_WITHDRAWN: "已撤回",
}

# ---- 权利人许可状态 ----
LIC_REQUESTED = "requested"    # 已申请，待权利人确认（权利人任务）
LIC_CONFIRMED = "confirmed"    # 权利人已确认，许可生效
LIC_REJECTED = "rejected"      # 权利人拒绝
LIC_WITHDRAWN = "withdrawn"    # 权利人撤回

LIC_STATUS_LABELS = {
    LIC_REQUESTED: "待权利人确认",
    LIC_CONFIRMED: "已确认生效",
    LIC_REJECTED: "已拒绝",
    LIC_WITHDRAWN: "已撤回",
}

# ---- 覆盖维度（单份证据须独立覆盖全部维度，不拼合） ----
DIM_JOURNAL = "journal"        # 期刊
DIM_LANGUAGE = "language"      # 语言
DIM_CHANNEL = "channel"        # 网页/纸本渠道
DIM_DATE = "date"              # 拟公开日期须落在许可期限内
DIM_ADAPTATION = "adaptation"  # 改编须获明确允许
DIM_CREDIT = "credit"          # 拟署名文字须满足证据的署名要求

DIM_LABELS = {
    DIM_JOURNAL: "期刊",
    DIM_LANGUAGE: "语言",
    DIM_CHANNEL: "渠道",
    DIM_DATE: "公开日期",
    DIM_ADAPTATION: "改编",
    DIM_CREDIT: "署名文字",
    "no_source": "来源未核实",
    "no_evidence": "无有效授权证据",
    "not_verified": "图块未经编辑核查",
}

# 虚构期刊名（本演示平台唯一期刊）
JOURNAL_TITLE = "图情学报"
