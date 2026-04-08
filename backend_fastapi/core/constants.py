# 状态到进度的映射
# 保持与前端 src/utils/constants.js 中 REQUIREMENT_STATUS_PROGRESS_MAP 一致
REQUIREMENT_STATUS_PROGRESS_MAP = {
    'draft': 0,
    'pending': 10,
    'reviewing': 20,
    'tech_review': 30,
    'planning': 40,
    'developing': 60,
    'testing': 60,
    'ready_for_release': 95,
    'completed': 100,
    'rolled_back': 0,
    'closed': 100,
    'suspended': 0,
    'accepting': 90,
    'online': 100,
    'not_started': 0,
    'in_progress': 50
}

# 缺陷状态到进度的映射
DEFECT_STATUS_PROGRESS_MAP = {
    'New': 0,
    'In_Progress': 20,
    'Resolved': 50,
    'Verified': 90,
    'Closed': 100,
    'Rejected': 100,
    'Reopened': 0
}

# 项目概览相关常量
# 排除的项目状态
ACTIVE_PROJECT_EXCLUDED_STATUSES = ['Completed', 'Aborted', 'Suspended', 'Cancelled']

# 风险分布阈值（天）
RISK_DELAY_THRESHOLD_SLIGHT = 7

# 风险等级名称
RISK_LEVEL_NAMES = {
    "normal": "正常",
    "slight": "轻度延期",
    "serious": "严重延期",
    "resource": "资源告急"
}

# 资源告急的优先级列表
RESOURCE_ALERT_PRIORITIES = ['High', 'Urgent', 'Critical']

# 星期映射
WEEKDAYS_MAP = {
    0: '周一',
    1: '周二',
    2: '周三',
    3: '周四',
    4: '周五',
    5: '周六',
    6: '周日'
}
