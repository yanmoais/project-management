import docx
import shutil
import sys
import traceback
from docx.shared import Pt
from docx.oxml.ns import qn

try:
    source = r'D:\project-management-platform\MD\【PRD】CRM-流程跑通V1.0.docx'
    target = r'D:\project-management-platform\MD\【PRD】CRM-流程跑通V1.0-图片保留完整精装版.docx'

    # 完全复制源文件以保证截图、结构和表格100%无损
    shutil.copy(source, target)
    doc = docx.Document(target)

    # 尝试在首个表格增加修订记录
    if len(doc.tables) > 0:
        table = doc.tables[0]
        try:
            row = table.add_row()
            row.cells[0].text = 'V1.1.0'
            row.cells[1].text = 'AI 产品经理'
            row.cells[2].text = '2026.03.24'
            row.cells[3].text = '基于原有全量图片与底层架构，深度引入Xtremepush竞品的 Bonus Engine 与多阶段发奖、收件箱(Inbox)触达回调机制，完善发奖一致性及流程闭环方案。'
            base_table_style = table.style
        except:
            base_table_style = None

    def add_custom_heading(doc, text, level):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.bold = True
        if level == 1:
            run.font.size = Pt(16)
        elif level == 2:
            run.font.size = Pt(14)
        else:
            run.font.size = Pt(12)
        run.font.name = u'Microsoft YaHei'
        run._element.rPr.rFonts.set(qn('w:eastAsia'), u'Microsoft YaHei')
        return p

    def add_normal_p(doc, text):
        p = doc.add_paragraph(text)
        for run in p.runs:
            run.font.name = u'Microsoft YaHei'
            run._element.rPr.rFonts.set(qn('w:eastAsia'), u'Microsoft YaHei')
        return p

    doc.add_page_break()
    add_custom_heading(doc, '八、 业务机制全景优化与竞品（Xtremepush）深度融合方案', 1)
    
    add_normal_p(doc, '在保留上述（一至七章）所有系统基建、账号层级、奖品池设计、站内信模型【完全不变】且图片、原型图100%保留的基础上。根据最新提调的 Xtremepush (XP) 官方最佳实践，为了让本次 1.0 跑通真正具备高可用商用标准，我们补齐了以下缺失的逻辑护城河与扩展方案：')

    add_custom_heading(doc, '1. 化解奖品变更不同步的架构盲区 (呼应 1.2 章节存疑)', 2)
    add_normal_p(doc, '【存疑原貌】：1.2提到，一旦源奖品下架，XP活动却还在发该奖品，将出现坏账发出现象。')
    add_normal_p(doc, '【优化决断方案】：在 CRM 与 业务商户后端 获取奖品列表的同时，建立奖品状态 Webhook 广播机制。商户测某奖品停用、售罄或下架时，同步推给 CRM，CRM不仅在其奖品列表将该ID标为下架，并立刻调用 Xtremepush 的 Bonus Engine Integration API，强制将对应的 Bonus_ID 在 XP 系统中置灰失效。XP在此校验下，自动停发变体奖励，保证账实一致。')

    add_custom_heading(doc, '2. 补全发奖领奖的全链路状态机 (扩展 2.3 章节)', 2)
    add_normal_p(doc, '【优化决断方案】：发奖记录不能只有单向的记录，应形成异步回环。从 XP 触发基于事件的派发指令 -> 下达 CRM -> CRM 透传至商户后端 -> 用户在客户端领取。')
    add_normal_p(doc, '增加核心字段与逆向同步：用户的实际领取/核销动作，商户端需回传 CRM，CRM 必须再反向向 XP 平台触发自定义事件（如：Bonus_Claimed）。此举能让 XP 的自动化旅程（Multi-stage campaigns）能够利用这个数据进行二次条件判定（Decision splits），如：发放奖励后7天未领取，则在此分支中再次推送触达信息。')

    add_custom_heading(doc, '3. 收件箱(Inbox/站内信) 视角的战略合并 (扩展 3.3 章节)', 2)
    add_normal_p(doc, '【架构整合】：原有站内信模板主要服务于牛盾/风控系统。但基于 XP 平台的特性，其支持极为强大的应用内 Inbox（站内信）渠道触达（支持富文本交互）。')
    add_normal_p(doc, '【优化决断方案】：在未来的迭代中，CRM 渠道管理-站内信模板除了支持风控内部流转外，应打通 XP SDK 的 App Inbox 流。将 CRM 解析为客户端获取 XP 下发模板的转译中心。使得运营能够在 XP 前端直接配活动，用户的 App 内长连接或前端信箱自动渲染出由 XP 映射而来的营销站内信，充分释放 XP 的营销基建能力。')

    add_custom_heading(doc, '4. XP项目与应用绑定的数据合规设计 (扩展 5.3 章节)', 2)
    add_normal_p(doc, '【优化决断方案】：由于每一个 XP Project 只能对应一个应用（业务组的 产品ID），因此在配置管理上不可越权。不仅要配映射关系，CRM在后续上传事件和发送 API 指令（如API-triggered campaigns）时，必须建立强制 Token 隔离，系统只允许请求携带领取自身应用公钥的情况生效，严防跨租户投递引发安全灾难。')

    doc.save(target)
    print('SUCCESS')
except Exception as e:
    print('ERROR:')
    traceback.print_exc()