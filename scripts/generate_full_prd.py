import docx
from docx.shared import Pt, Inches, RGBColor
from docx.oxml.ns import qn
from docx.enum.text import WD_PARAGRAPH_ALIGNMENT

doc = docx.Document()
style = doc.styles['Normal']
style.font.name = u'微软雅黑'
style.font.size = Pt(10)
style._element.rPr.rFonts.set(qn('w:eastAsia'), u'微软雅黑')

def add_heading(text, level):
    h = doc.add_heading(text, level=level)
    for run in h.runs:
        run.font.name = u'微软雅黑'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), u'微软雅黑')

def add_p(text, bold=False, color=None):
    p = doc.add_paragraph()
    r = p.add_run(text)
    if bold:
        r.bold = True
    if color:
        r.font.color.rgb = RGBColor(*color)
    return p

add_heading('【PRD】CRM-邮件渠道 (全面优化与奖励集成版)', 0)

add_heading('一、版本迭代', 1)
table = doc.add_table(rows=3, cols=4, style='Table Grid')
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
doc.add_paragraph('1. 退订维度：应【优先落盘到邮箱维度】，附带关联【User ID维度】。因为在ISP（如Gmail等）的底层协议中，垃圾邮件和退订投诉是认邮箱地址的；但在CRM精细化运营中，需要映射到User ID以避免其他渠道（如站内信）对该ID重复骚扰。')
doc.add_paragraph('2. 用户多产品同邮箱发送策略：根据【业务线（租户/App）】隔离。对于同一个产品如果该玩家用同一邮箱注册多个号，仅派发1封（需要发信引擎层做归并去重）；但对于不同产品（应用），允许各发一次。')
doc.add_paragraph('3. 邮箱验证接口打通：建议在CRM系统层面落实自动化，提供通过API请求验证邮件配置，取消对前任业务手动登录Sendgrid处理的依赖。')
doc.add_paragraph('4. 数据脱敏策略决断（前端还是后端脱敏？）：为了最高级的数据安全，绝对不能采用【前端渲染脱敏】，必须在【后端接口聚合时】即对邮箱进行加密模糊（如 tes***@example.com），前端仅负责展示；数据库落盘时采用高强度对称加密或内部鉴权读取。')

add_heading('三、文档说明 (名词解释)', 1)
t_terms = doc.add_table(rows=6, cols=2, style='Table Grid')
terms = [
    ('邮件模板', '营销邮件的\"蓝图\"，包含发件人、主题、正文、追踪设置等。是运营人员操作的核心单元。'),
    ('发送记录', '每封邮件的详细生命周期数据，存储在发送记录表中，用于追踪和报表。'),
    ('SendGrid', '主力邮件供应商，通过API实现邮件发送与事件追踪。'),
    ('Bonus Engine (奖励引擎)', '[本期新增] 专门用于管理与发放用户激励、游戏筹码或促销优惠（Promotions）的引擎系统。需与该CRM深度绑定。'),
    ('Single-stage campaigns (单阶段活动)', '[本期新增] 仅包含单一发送逻辑的常规营销发信任务。'),
    ('Promotion Action (奖励动作节点)', '[本期新增] 在复杂自动化营销旅程（Journey）中的业务节点，自动下发或移除玩家Bonus。')
]
t_terms.rows[0].cells[0].text = '术语 / 缩略词'
t_terms.rows[0].cells[1].text = '说明'
for i, (k, v) in enumerate(terms):
    t_terms.rows[i+1].cells[0].text = k
    t_terms.rows[i+1].cells[1].text = v

add_heading('四、需求背景&目的', 1)
doc.add_paragraph('1. 需求背景：目前公司从0到1搭建CRM系统，客服、大R运营向玩家发送营销活动邮件的能力完全空白。此前依赖运营手动发营销邮件已不可行，无法支撑规模化、精细化的用户运营。本次增加激励闭环，是因为光有触达没有奖励，营销转化将丧失核心抓手。')
doc.add_paragraph('2. 需求目的：\n- 构建核心邮件能力：完成与SendGrid对接。\n- 提升运营效率：减少对三方CRM依赖。\n- 完整的追踪体系：记录发件、到达、打开、点击、退订。\n- 营销激励融合(优化)：基于目标人群，与第三方奖励引擎API无感对接，达到邮件即权益的完整用户体现。')

add_heading('五、系统架构优化：奖励引擎集成支撑', 1)
doc.add_paragraph('参考主流平台规则，增加整合营销中的Bonus功能支持：')
doc.add_paragraph('1. 应用级配置模块 (Settings > Integrations)：系统配置中新增第三方奖励引擎API配置中心。完成Token与接口对接。')
doc.add_paragraph('2. 单阶段活动绑定 (Single-stage Bonus)：创建邮件任务时，支持在设置标签页下拉选择或关联搜索 Bonus ID。系统触发发件时同步向奖励引擎请求为这批对应User_ID分发奖励。')
doc.add_paragraph('3. 变体测试绑定 (Split test variants)：支持为主力活动建立A/B/N组对照，各组不仅能测试不同话术，更能关联【不同层级/面额】的Bonus，精准衡量投产比。')
doc.add_paragraph('4. 自动化旅程动作 (Promotion Action)：针对流失预防等工作流（Journey），在节点上增加增送/扣减奖励（Add/Remove bonus）机制，并且基于条件拆分（Decision split）将用户进行分级发奖。')

add_heading('六、核心业务表数据详细设计', 1)
add_heading('1. 邮件发送记录表 (增强版)', 2)
doc.add_paragraph('独立记录每发出的邮件状态，同时新增跟踪营销下发的奖励状态。前端需做自定义表头管理与分页优化（支持10/20/50/100条切换）。')
t_send = doc.add_table(rows=22, cols=3, style='Table Grid')
t_send_headers = ['字段模块', '字段名称 / 库字段', '说明与详细解释']
for idx, text in enumerate(t_send_headers):
    t_send.rows[0].cells[idx].text = text

send_rows = [
    ('供应商关联', 'sg_batch_id', 'SendGrid批次ID'),
    ('供应商关联', 'sg_message_id', 'SendGrid消息ID'),
    ('自有索引', 'crm_message_id', 'CRM系统邮件的唯一流水记录ID'),
    ('商户与应用', '商户ID/主体账号ID/应用ID', '多产品间用户数据的权限物理隔离标识'),
    ('收件人数据', 'user_id', '收件人的平台用户唯一标识'),
    ('收件人数据', 'email', '收件人邮箱（优化：落库加密，前端强制后端接口脱敏输出保留首3位+***+域名）'),
    ('发送快照', 'subject_snapshot', '发送时的最终主题（含替换后的个性化变量）'),
    ('发送快照', 'html_snapshot', 'HTML正文快照（确保用户修改模板不影响历史溯源）'),
    ('发件人信息', 'from_email / from_name', '实际发件人凭证名称和邮箱地址（同样脱敏防护）'),
    ('附近信息', '附件信息', '无附件时显示空状态'),
    ('状态机(status)', '1-pending', '待发送，等待系统处理'),
    ('状态机(status)', '2-processing', '发送中，已提交SendGrid'),
    ('状态机(status)', '3-delivered', '已送达收信服务器'),
    ('状态机(status)', '4-open / 5-click', '已打开 / 已点击URL（需开启追踪配置）'),
    ('状态机(status)', '6-bounce / 7-dropped', '6退信(满/不存在) / 7丢弃(在SendGrid层被组过滤)'),
    ('状态机(status)', '8-failed / 9-unsubscribe', '8程序错误拦截 / 9用户主动执行了拒收退订'),
    ('[新增]奖励追踪', 'bonus_id', '本次邮件触发连带挂载下发的 奖励Engine ID'),
    ('[新增]奖励追踪', 'bonus_dispatch_status', '发奖状态(0-未绑定 1-下发中 2-下发成功 3-下发失败)，与邮件状态异步解耦'),
    ('时间追踪', 'request_time', '触发派发请求时间'),
    ('时间追踪', 'first_open_time', '第一次打开或点击时间（SendGrid Webhook回调回传）'),
    ('时间追踪', 'unsubscribe_time', '退订事件回调的时间记录')
]
for i, (col1, col2, col3) in enumerate(send_rows):
    t_send.rows[i+1].cells[0].text = col1
    t_send.rows[i+1].cells[1].text = col2
    t_send.rows[i+1].cells[2].text = col3

add_heading('2. 邮件退订记录表 (合规与防骚扰建设)', 2)
doc.add_paragraph('【实现方案调整与优化决策】：原PRD纠结于ASM与自定义管理的冲突。本版定调【必须执行 SendGrid ASM 分组机制，搭配 Webhook 实时同步写回CRM本地数据库进行统一持久化管理】。这样既可以向云服务商证明账号信誉（防止滥发被封号），又能满足CRM随时更换供应商（不受SendGrid云端绑架），双管齐下。')

doc.add_paragraph('【合规作用】：\n1. 遵守各国法规保护法（如GDPR, CAN-SPAM），违规将面临高额罚款。\n2. 保护业务域名与IP，防止进黑名单。\n3. 防止重复打扰玩家，支持历史活动追随过滤与分析。\n')

t_unsub = doc.add_table(rows=8, cols=3, style='Table Grid')
unsub_headers = ['字段名', '数据结构', '功能详细说明']
for idx, text in enumerate(unsub_headers):
    t_unsub.rows[0].cells[idx].text = text

unsub_rows = [
    ('唯一记录号', 'unsubscribe_id (varchar 32)', '全局唯一ID，主键'),
    ('商户域数据', '商户ID/主体商户ID/应用ID', '映射其是从哪个项目主体退订的'),
    ('退订邮箱', 'email (varchar 100)', '退订产生的目标邮箱实体（精准精确查询核心）'),
    ('底层管控ID', 'asm_group_id (int)', 'SendGrid维护的高级分组管理ID参数'),
    ('溯源信息', 'source_record_id / template_id', '记录是哪一次、哪一封营销模板导致了用户的反感并进而退订，极具数据分析价值'),
    ('当时时间', 'unsubscribe_time (datetime)', '退订动作触发的准确时间'),
    ('当前状态', 'status (tinyint)', '1: 已退订 (屏蔽) / 2: 已重新订阅 (恢复营销白名单，比如走客服系统申请)')
]
for i, (col1, col2, col3) in enumerate(unsub_rows):
    t_unsub.rows[i+1].cells[0].text = col1
    t_unsub.rows[i+1].cells[1].text = col2
    t_unsub.rows[i+1].cells[2].text = col3

add_heading('七、CRM应用配置-全链路渠道与退订配置', 1)
doc.add_paragraph('位于 TOB运营 -> CRM应用配置 -> 渠道配置 页面。用于承接各邮件、Bonus引擎的基础底层信息管理。')
p = doc.add_paragraph()
p.add_run('核心配置功能：').bold = True
ul = [
    '渠道发信源配置：允许表单设置且自动验证全局【发信邮箱】与【回复邮箱】，格式异常需强校验。',
    'Bonus环境配置层[重点新增]：新增 Bonus API Token 以及 API Endpoint 获取输入框，允许全局开启或关闭激励引擎交互。',
    '自定义退订页面（合乎旧版UI严格要求）：支持配置化生成。可支持上传退订邮件顶部 Logo（最大100px高，自适应宽，大小限2M，仅PNG/JPG）。支持自定义 背景颜色 与 高亮颜色选择器（前端Hex色值组件实现）。',
    '多语言退订文案：此模块用于向退出活动的用户显示。\n中文文案标题：您已被取消订阅。\n中文内容：您已取消订阅所有电子邮件。未来您将不会收到任何营销内容，但仍可能收到交易电子邮件通知。\n英文文案标题：You have been unsubscribed.\n英文内容：You have been unsubscribed from receiving all emails. You won\'t receive any marketing content in the future...',
    '前端重定订阅按钮：包含我想退订 (I don\'t want to...) 与 我想重新订阅 (I want to...)选项。点击保存即刻写入后台，并推送到SendGrid更新ASM池。'
]
for item in ul:
    doc.add_paragraph(item, style='List Bullet')


add_heading('八、非功能系统需求', 1)
doc.add_paragraph('1. 【性能规范】系统执行单次10万人级别的高并发发信时（包含伴随产生的对应10万次Bonus引擎奖励派发并发调用），要求消息队列或底层脚本能在 5分钟内 消费派发完毕，并完成全量的API提交。避免营销出现严重的时间断带。')
doc.add_paragraph('2. 【可靠性原则】所有通过Webhook回调获取的投递事件（点击、打开、送达、退回），系统后端【必须引入防抖防重机制和幂等处理】，尤其对于Bonus下发重试过程绝对避免同一单流水分发两笔奖励资产。')
doc.add_paragraph('3. 【高安全规范】坚守核心资产理念，对于邮箱这种高Pll数据，强约束在后端控制脱敏呈现给业务员，不可在网络包下发后交由前端计算遮蔽。')

doc.save(r'D:\project-management-platform\MD\【全景优化版】CRM-邮件渠道_与_奖励引擎闭环规范.docx')