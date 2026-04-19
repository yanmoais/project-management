import re

path = 'artifacts/agent_workflow/20260417_0000_ai_testcase_ui_enhancement/workflow_board.md'
with open(path, 'r', encoding='utf-8') as f:
    content = f.read()

# Update Role Status
content = re.sub(
    r"\| 前端开发 \| 已完成 \| 前端开发 \| Gemini 3\.1 Pro \(Preview\) \| .*? \| .*? \| .*? \|",
    r"\| 前端开发 \| 已完成 \| 前端开发 \| Gemini 3.1 Pro (Preview) \| 2026-04-17 06:30 \| 已完成第二批中优先级缺陷修复 (BUG-004 ~ BUG-008) \| src/views/AITestCase/components/* 等文件 \| 测试工程师 \|",
    content
)

# Update Bug list
content = re.sub(r"\| BUG-004 \| 前端开发 \| 中 \| CustomModelFormDialog 提交字段名.*? \| src/views/AITestCase/components/CustomModelFormDialog\.vue:142 \| 未修复 \| 待复验 \|", 
    "| BUG-004 | 前端开发 | 中 | CustomModelFormDialog 提交字段名不匹配后端 Schema | src/views/AITestCase/components/CustomModelFormDialog.vue:142 | 已修复 | 待复验 |", content)

content = re.sub(r"\| BUG-005 \| 前端开发 \| 中 \| ModelManageDialog 删除和编辑操作使用 ow\.id.*? \| src/views/AITestCase/components/ModelManageDialog\.vue:43,131 \| 未修复 \| 待复验 \|",
    "| BUG-005 | 前端开发 | 中 | ModelManageDialog 删除和编辑操作使用 ow.id 而非后端返回的 config_id | src/views/AITestCase/components/ModelManageDialog.vue:43,131 | 已修复 | 待复验 |", content)

content = re.sub(r"\| BUG-006 \| 前端开发 \| 中 \| 会话标题双击内联编辑功能未实现.*? \| src/views/AITestCase/AITestCaseView\.vue \| 未修复 \| 待复验 \|",
    "| BUG-006 | 前端开发 | 中 | 会话标题双击内联编辑功能未实现 | src/views/AITestCase/AITestCaseView.vue | 已修复 | 待复验 |", content)

content = re.sub(r"\| BUG-007 \| 前端开发 \| 中 \| ModelManageDialog 表格列 model_name 不匹配后端.*? \| src/views/AITestCase/components/ModelManageDialog\.vue:26 \| 未修复 \| 待复验 \|",
    "| BUG-007 | 前端开发 | 中 | ModelManageDialog 表格列 model_name 不匹配后端返回字段 model_display_name | src/views/AITestCase/components/ModelManageDialog.vue:26 | 已修复 | 待复验 |", content)

content = re.sub(r"\| BUG-008 \| 前端开发 \| 中 \| TestPointEditDialog 分类字段使用 l-input 而非.*? \| src/views/AITestCase/components/TestPointEditDialog\.vue:20 \| 未修复 \| 待复验 \|",
    "| BUG-008 | 前端开发 | 中 | TestPointEditDialog 分类字段使用 l-input 而非 l-select 枚举 | src/views/AITestCase/components/TestPointEditDialog.vue:20 | 已修复 | 待复验 |", content)

# 阶段完成清单
# Just make sure 前端开发 is checked, which it already was.

with open(path, 'w', encoding='utf-8') as f:
    f.write(content)
