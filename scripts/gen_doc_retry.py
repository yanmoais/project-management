import docx
from docx.shared import Pt
import sys
import traceback

try:
    doc = docx.Document()
    style = doc.styles['Normal']
    font = style.font
    font.name = u'Microsoft YaHei'
    font.size = Pt(10)

    def add_heading(text, level):
        h = doc.add_heading(text, level=level)
        for run in h.runs:
            run.font.name = u'Microsoft YaHei'

    add_heading('【PRD】CRM-邮件渠道 (全面优化与奖励集成版)', 0)

    add_heading('一、版本迭代', 1)
    table = doc.add_table(rows=3, cols=4)
    table.style = 'Table Grid'
    headers = ['版本号', '变更人', '变更时间', '更新内容']
    for idx, text in enumerate(headers):
        table.rows[0].cells[idx].text = text

    v1 = table.rows[1].cells
    v1[0].text = 'V1.1.0'
    v1[1].text = '赵雪怡'
    v1[2].text = '2026.03.18'
    v1[3].text = 'CRM邮件渠道初版，SendGrid触达基建。'

    v2 = table.rows[2].cells
    v2[0].text = 'V1.2.0'
    v2[1].text = 'AI 产品经理'
    v2[2].text = '2026.03.24'
    v2[3].text = '1. 深度补充Xtremepush竞品的奖励引擎（Bonus Engine）业务闭环逻辑。\n2. 理清退订机制与数据脱敏的底层安全设计。\n3. 原样保留并强化表结构与字段定义。'

    add_heading('二、历史存疑与产品专业解答 (优化调优项)', 1)
    doc.add_paragraph('鉴于上一版本PRD遗留的几处未决事项，本次迭代根据竞品标杆（Xtremepush）及系统工程最佳实践，统一输出产品决策：')
    doc.add_paragraph('1. 退订维度：应【优先落盘到邮箱维度】，附带关联【User ID维度】。因为在ISP的底层协议中，垃圾邮件和退订投诉是认邮箱地址的；但在CRM精细化运营中，需要映射到User ID以避免其他渠道对该ID重复骚扰。')
    doc.add_paragraph('2. 用户多产品同邮箱发送策略：对于同一个产品如果该玩家用同一邮箱注册多个号，仅派发1封；但对于不同产品（应用），由于品牌隔离，允许各发一次。')
    doc.add_paragraph('3. 邮箱验证接口打通：必须在CRM系统层面落实自动化，通过API请求验证邮件配置（Sender Verification），取消人工依赖。')
    doc.add_paragraph('4. 数据脱敏决断：绝对不能采用前端脱敏，必须在后端接口聚合时对邮箱加密模糊处理（如 tes***@example.com），数据库落盘加密。')

    add_heading('三、文档说明 (名词解释)', 1)
    t_terms = doc.add_table(rows=7, cols=2)
    t_terms.style = 'Table Grid'
    terms = [
        ('邮件模板', '营销邮件的\"蓝图\"，包含发件人、主题、正文、追踪设置等。是运营人员操作的核心单元。'),
        ('发送记录', '每封邮件的详细生命周期数据，存储在发送记录表中，用于追踪和报表。'),
        ('SendGrid', '主力邮件供应商，通过API实现邮件发送与事件追踪。'),
        ('Bonus Engine (奖励引擎)', '[新增项] 专门用于管理与发放用户激励、游戏筹码或促销优惠（Promotions）的引擎系统。需与该CRM深度绑定。'),
        ('Single-stage campaigns (单阶段活动)', '[新增项] 仅包含单一发送逻辑的常规营销发信任务。'),
        ('Promotion Action (奖励动作节点)', '[新增项] 在复杂自动化营销旅程（Journey）中的业务节点，自动下发或移除玩家Bonus。')
    ]
    t_terms.rows[0].cells[0].text = '术语 / 缩略词'
    t_terms.rows[0].cells[1].text = '说明'
    for i, (k, v) in enumerate(terms):
        t_terms.rows[i+1].cells[0].text = k
        t_terms.rows[i+1].cells[1].text = v

    add_heading('四、需求背景&目的', 1)
    doc.add_paragraph('1. 需求背景：目前公司从0到1搭建CRM系统，客服、大R运营向玩家发送营销活动邮件的能力完全空白。本次增加激励闭环，是因为光有触达没有奖励，营销转化将缺个钩子。')
    doc.add_paragraph('2. 需求目的：构建核心邮件发送与SendGrid对接，提供完整的事件追踪（到达、打开、点击、退订）体系，同时与第三方奖励引擎API无感对接。')

    add_heading('五、系统架构优化：奖励引擎集成支撑', 1)
    doc.add_paragraph('1. 应用级配置模块 (Settings > Integrations)：系统新增第三方奖励引擎API配置中心。完成Token等接口对接。')
    doc.add_paragraph('2. 单阶段活动绑定 (Single-stage Bonus)：支持下拉选择 Bonus ID。发件时向对应User_ID分发奖励。')
    doc.add_paragraph('3. 变体测试绑定 (Split test variants)：支持为A/B主活动变体关联不同层级Bonus。')
    doc.add_paragraph('4. 自动化旅程动作 (Promotion Action)：在多分支节点支持针对不同Tiers用户增送/扣减奖励（Add/Remove bonus）。')

    add_heading('六、核心业务表数据详细设计', 1)
    add_heading('1. 邮件发件记录表 (增强关联)', 2)
    t_send = doc.add_table(rows=22, cols=3)
    t_send.style = 'Table Grid'
    t_send_headers = ['字段模块', '字段名称 / 库字段', '说明与详细解释']
    for idx, text in enumerate(t_send_headers):
        t_send.rows[0].cells[idx].text = text

    send_rows = [
        ('供应商关联', 'sg_batch_id', 'SendGrid批次ID'),
        ('供应商关联', 'sg_message_id', 'SendGrid消息ID'),
        ('自有索引', 'crm_message_id', 'CRM系统邮件的唯一流水记录ID'),
        ('商户与应用', '商户ID/主体账号ID/应用ID', '多产品间用户数据的权限物理隔离标识'),
        ('收件人数据', 'user_id', '收件人的平台用户唯一标识'),
        ('收件人数据', 'email', '收件人邮箱（优化：后端接口脱敏输出）'),
        ('发送快照', 'subject_snapshot', '发送时的最终主题（含替换后的个性化变量）'),
        ('发送快照', 'html_snapshot', 'HTML正文快照'),
        ('发件人信息', 'from_email / from_name', '实际发件人及名称'),
        ('附件信息', '附件', '无附件时显示空状态'),
        ('状态机(status)', '1-pending', '待发送'),
        ('状态机(status)', '2-processing', '发送中'),
        ('状态机(status)', '3-delivered', '已送达收信服务器'),
        ('状态机(status)', '4-open / 5-click', '已打开 / 已点击'),
        ('状态机(status)', '6-bounce / 7-dropped', '6退信(满/不存在) / 7丢弃(屏蔽组过滤)'),
        ('状态机(status)', '8-failed / 9-unsubscribe', '8程序错误 / 9用户拒收退订'),
        ('[新增]奖励追踪', 'bonus_id', '引发下发的 Bonus ID'),
        ('[新增]奖励追踪', 'bonus_dispatch_status', '发奖状态(0-未绑定 1-下发中 2-下发成功 3-下发失败)'),
        ('时间追踪', 'request_time', '发起请求时间'),
        ('时间追踪', 'first_open_time', '第一次打开或点击时间'),
        ('时间追踪', 'unsubscribe_time', '退订事件回调的时间记录')
    ]
    for i, (col1, col2, col3) in enumerate(send_rows):
        t_send.rows[i+1].cells[0].text = col1
        t_send.rows[i+1].cells[1].text = col2
        t_send.rows[i+1].cells[2].text = col3

    add_heading('2. 邮件退订记录表', 2)
    doc.add_paragraph('独立退订记录统一由 CRM 与 SendGrid ASM 联动更新，保证账号健康与切换供应商的灵活性。包含字段：unsubscribe_id (主键), 商户ID/应用ID, email(退订邮箱), asm_group_id, source_record_id(定位触因的邮件流水), time, status(已退订/已重订)。')

    add_heading('七、CRM应用配置-全链路渠道与退订配置', 1)
    doc.add_paragraph('位于 TOB运营 -> CRM应用配置 -> 渠道配置 页面。用于承接各邮件、Bonus引擎的基础底层信息管理。')
    doc.add_paragraph('【新增】奖励引擎授权中心 (Bonus Integration)：允许输入外部奖励API Token进行打通。')
    doc.add_paragraph('【保留与细化】原退订页设置需求：\n- 支持配置上传退订顶部Logo (最大高100px. 最大支持2M PNG/JPG).\n- 中英双语文案设置系统（中文提示：您已被取消订阅... / 英文提示：You have been unsubscribed...）。\n- 背景色/高亮色选配。\n- 客服发信邮箱与回复信箱表单检验。')

    add_heading('八、非功能规范', 1)
    doc.add_paragraph('1. 性能：支持单次10万人级别的高并发发信时（包含伴随产生的对应10万次Bonus并发调用），在5分钟内提交API完结。\n2. 可靠：Webhook必须防重、幂等处理，坚决阻断由于网络毛刺触发的重复发奖。\n3. 安全：PII个人信息（邮箱等）全链路加密与后端鉴权脱敏。')

    doc.save(r'D:\project-management-platform\MD\【全景优化版】CRM-邮件渠道_与_奖励引擎闭环规范.docx')
    print('SUCCESS')

except Exception as e:
    print('ERROR:')
    traceback.print_exc()