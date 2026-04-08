import docx
import shutil
import sys
import traceback
from docx.shared import Pt
from docx.oxml.ns import qn

try:
    source = r'D:\project-management-platform\MD\【PRD】CRM-邮件渠道.docx'
    target = r'D:\project-management-platform\MD\【PRD】CRM-邮件渠道-图片保留完整精装版.docx'

    shutil.copy(source, target)
    doc = docx.Document(target)

    if len(doc.tables) > 0:
        table = doc.tables[0]
        row = table.add_row()
        row.cells[0].text = 'V1.3.0'
        row.cells[1].text = 'AI 产品经理'
        row.cells[2].text = '2026.03.24'
        row.cells[3].text = '基于原有全量图片与结构，扩充Xtremepush竞品（Bonus Engine集成）业务闭环逻辑；解答历史存疑；平滑扩展数据表结构。'
        base_table_style = table.style
    else:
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

    doc.add_page_break()
    add_custom_heading(doc, '十、 业务拓展与全景优化：奖励引擎集成 (Bonus Engine Integrations)', 1)
    
    doc.add_paragraph('在保留上述（一至九章）所有邮件渠道基建原型图、表结构、退订与安全设置【完全不变】的基础上，基于 Xtremepush 等国际一流营销平台最佳实践，对本系统做以下业务闭环扩展。补足以往营销系统有触达无权益分发机制的痛点，赋能后续大R及精细化运营。')

    add_custom_heading(doc, '1. 系统级接入 (Integrations Marketplace)', 2)
    doc.add_paragraph('【场景】：打破孤立系统，引入跨平台发奖能力。\n【功能细化】：在原有九、CRM应用配置-渠道配置平行新增Bonus Engine（奖励引擎）集成全局配置。支持系统管理员输入第三方奖励引擎的 API Token 与 Endpoint。一旦联通，CRM内所有应用、邮件活动均可调用外部奖励池。')

    add_custom_heading(doc, '2. 单阶段营销活动绑定奖励与 A/B 测试 (Single-stage & Split variants)', 2)
    doc.add_paragraph('【场景】：日常营销单次触达。\n【功能细化】：在邮件发送设置页，新增【关联促销/奖励 (Promotions)】模块。运营可以直接勾选/搜索绑定的 Bonus ID。\n【变体测试加持】：兼容邮件发件的 A/B 测试。可为 A 组邮件配置 高层级奖励，为 B 组邮件配置 低层级奖励，全链路监测转化效果。发件指令与发奖指令在后台并行触发。')

    add_custom_heading(doc, '3. 自动化旅程设计：带有奖惩的动作节点 (Multi-Stage campaigns)', 2)
    doc.add_paragraph('【场景】：基于用户行为触发的持续周期触达（如流失挽回、充值返利旅程）。\n【功能细化】：在未来的画布节点中接入全新的促销动作节点 (Promotion Action)。\n- 借助决策拆分 (Decision split)，高净值用户走分支A发送特殊邮件并下发大额筹码，低净值走分支B发小额筹码。\n- 该动作节点既支持增发奖励 (Add Bonus)，在特定违规或状态回退时也能支持撤除奖励 (Remove Bonus)。')

    add_custom_heading(doc, '4. 极少量数据字段扩容说明 (兼容前文第七章发件表)', 2)
    doc.add_paragraph('以不修改原设定为原则，顺滑新增以下字段承载新引擎追踪溯源：')
    t_add = doc.add_table(rows=3, cols=3)
    if base_table_style:
        t_add.style = base_table_style
        
    t_add.rows[0].cells[0].text = '新增字段名'
    t_add.rows[0].cells[1].text = '类型'
    t_add.rows[0].cells[2].text = '说明'
    
    t_add.rows[1].cells[0].text = 'bonus_id'
    t_add.rows[1].cells[1].text = 'varchar(32)'
    t_add.rows[1].cells[2].text = '本次邮件额外挂载下发的 奖励Engine唯一ID'
    
    t_add.rows[2].cells[0].text = 'bonus_dispatch_status'
    t_add.rows[2].cells[1].text = 'tinyint'
    t_add.rows[2].cells[2].text = '发奖状态：0未绑, 1下发中, 2下发成功, 3下发失败。与邮件触达解耦'

    add_custom_heading(doc, '5. 历史预留存疑的产品定调（回答第一章疑问）', 2)
    doc.add_paragraph('1. 【退订维度】：必须底层绑定邮箱维度，因为这受公网ISP管控；上层关联User_ID防止同公司跨渠道打扰。\n2. 【单应用重复邮箱】：同应用（相同产品）下多个账号绑同一邮箱，仅合并发送1封；不同应用正常多次发送，品牌相隔离。\n3. 【邮箱API验证】：出于MVP快速搭建考虑，一期采用后台表单静态配置与Sendgrid手动绑定结合，暂不开发接口。')

    doc.save(target)
    print('SUCCESS')
except Exception as e:
    print('ERROR:')
    traceback.print_exc()