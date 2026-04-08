# -*- coding: utf-8 -*-
"""
用例导出服务
支持将 AI 生成的测试用例导出为 Excel(.xlsx) 和 Xmind(.xmind) 格式
"""

import io
import json
import zipfile
import logging
import uuid
from datetime import datetime
from typing import List
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill, Border, Side

logger = logging.getLogger(__name__)


class ExportService:
    """
    测试用例导出服务
    支持 Excel 和 Xmind 两种格式
    """

    def export_to_excel(self, cases: List[dict], session_code: str = "") -> bytes:
        """
        将测试用例导出为 Excel 格式
        参数：
            cases (list): 用例列表，每项包含 case_name、case_type、case_level、steps 等
            session_code (str): 会话编号
        返回：
            bytes: Excel 文件的二进制内容
        """
        wb = Workbook()
        ws = wb.active
        ws.title = "AI生成测试用例"

        # 表头样式
        header_font = Font(name="微软雅黑", bold=True, size=11, color="FFFFFF")
        header_fill = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        thin_border = Border(
            left=Side(style='thin'),
            right=Side(style='thin'),
            top=Side(style='thin'),
            bottom=Side(style='thin')
        )

        # 定义列头
        headers = [
            "序号", "用例名称", "用例类型", "优先级", "所属模块",
            "前置条件", "测试步骤", "预期结果", "总预期结果", "备注"
        ]

        # 设置列宽
        col_widths = [6, 30, 12, 10, 15, 25, 40, 40, 30, 20]
        for i, width in enumerate(col_widths, 1):
            ws.column_dimensions[chr(64 + i) if i <= 26 else 'A'].width = width
        # 用数字索引设置列宽
        for col_idx, width in enumerate(col_widths, 1):
            col_letter = ws.cell(row=1, column=col_idx).column_letter
            ws.column_dimensions[col_letter].width = width

        # 写入表头
        for col_idx, header in enumerate(headers, 1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
            cell.border = thin_border

        # 写入数据
        body_font = Font(name="微软雅黑", size=10)
        body_alignment = Alignment(vertical="top", wrap_text=True)

        for row_idx, case in enumerate(cases, 2):
            steps = case.get("steps", [])
            steps_text = "\n".join(
                f"{s.get('step_no', i + 1)}. {s.get('action', '')}"
                for i, s in enumerate(steps)
            )
            expected_text = "\n".join(
                f"{s.get('step_no', i + 1)}. {s.get('expected', '')}"
                for i, s in enumerate(steps)
            )

            row_data = [
                row_idx - 1,
                case.get("case_name", ""),
                case.get("case_type", "功能测试"),
                case.get("case_level", case.get("priority", "P1")),
                case.get("module", ""),
                case.get("pre_condition", case.get("precondition", "")),
                steps_text,
                expected_text,
                case.get("expected_result", ""),
                case.get("notes", case.get("remark", ""))
            ]

            for col_idx, value in enumerate(row_data, 1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.font = body_font
                cell.alignment = body_alignment
                cell.border = thin_border

        # 冻结首行
        ws.freeze_panes = "A2"

        # 生成统计页
        ws_summary = wb.create_sheet("统计信息")
        ws_summary.cell(row=1, column=1, value="AI 测试用例生成统计").font = Font(bold=True, size=14)
        ws_summary.cell(row=2, column=1, value=f"会话编号: {session_code}")
        ws_summary.cell(row=3, column=1, value=f"生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        ws_summary.cell(row=4, column=1, value=f"用例总数: {len(cases)}")

        # 按优先级统计
        priority_counts = {}
        for c in cases:
            p = c.get("case_level", c.get("priority", "P1"))
            priority_counts[p] = priority_counts.get(p, 0) + 1

        ws_summary.cell(row=6, column=1, value="优先级分布:").font = Font(bold=True)
        for i, (p, count) in enumerate(sorted(priority_counts.items()), 7):
            ws_summary.cell(row=i, column=1, value=f"  {p}: {count} 条")

        # 按类型统计
        type_counts = {}
        for c in cases:
            t = c.get("case_type", "功能测试")
            type_counts[t] = type_counts.get(t, 0) + 1

        row = 7 + len(priority_counts) + 1
        ws_summary.cell(row=row, column=1, value="类型分布:").font = Font(bold=True)
        for i, (t, count) in enumerate(sorted(type_counts.items()), row + 1):
            ws_summary.cell(row=i, column=1, value=f"  {t}: {count} 条")

        # 写入内存
        output = io.BytesIO()
        wb.save(output)
        output.seek(0)
        return output.read()

    def export_to_xmind(self, cases: List[dict], session_code: str = "") -> bytes:
        """
        将测试用例导出为 Xmind 格式（兼容 Xmind 8 的 .xmind 文件）
        使用 ZIP + content.xml 方式构建，无需第三方 xmind 库
        参数：
            cases (list): 用例列表
            session_code (str): 会话编号
        返回：
            bytes: Xmind 文件的二进制内容
        """
        # 按用例类型分组
        groups = {}
        for case in cases:
            case_type = case.get("case_type", "功能测试")
            if case_type not in groups:
                groups[case_type] = []
            groups[case_type].append(case)

        # 构建 Xmind 8 兼容的 JSON 内容格式
        root_topic = {
            "id": str(uuid.uuid4()),
            "class": "topic",
            "title": f"AI测试用例_{session_code or '导出'}",
            "children": {
                "attached": []
            }
        }

        for case_type, type_cases in groups.items():
            type_topic = {
                "id": str(uuid.uuid4()),
                "title": case_type,
                "children": {
                    "attached": []
                }
            }

            for case in type_cases:
                priority = case.get("case_level", case.get("priority", "P1"))
                case_topic = {
                    "id": str(uuid.uuid4()),
                    "title": f"[{priority}] {case.get('case_name', '')}",
                    "children": {
                        "attached": []
                    }
                }

                # 前置条件
                precondition = case.get("pre_condition", case.get("precondition", ""))
                if precondition:
                    case_topic["children"]["attached"].append({
                        "id": str(uuid.uuid4()),
                        "title": f"前置条件: {precondition}"
                    })

                # 测试步骤
                steps = case.get("steps", [])
                if steps:
                    steps_topic = {
                        "id": str(uuid.uuid4()),
                        "title": "测试步骤",
                        "children": {
                            "attached": []
                        }
                    }
                    for s in steps:
                        step_topic = {
                            "id": str(uuid.uuid4()),
                            "title": f"{s.get('step_no', '')}. {s.get('action', '')}",
                            "children": {
                                "attached": [{
                                    "id": str(uuid.uuid4()),
                                    "title": f"预期: {s.get('expected', '')}"
                                }]
                            }
                        }
                        steps_topic["children"]["attached"].append(step_topic)
                    case_topic["children"]["attached"].append(steps_topic)

                # 预期结果
                expected_result = case.get("expected_result", "")
                if expected_result:
                    case_topic["children"]["attached"].append({
                        "id": str(uuid.uuid4()),
                        "title": f"预期结果: {expected_result}"
                    })

                type_topic["children"]["attached"].append(case_topic)

            root_topic["children"]["attached"].append(type_topic)

        # 构建完整的 Xmind 数据结构
        sheet_data = [{
            "id": str(uuid.uuid4()),
            "class": "sheet",
            "title": "AI测试用例",
            "rootTopic": root_topic
        }]

        # 组装 .xmind ZIP 文件
        output = io.BytesIO()
        with zipfile.ZipFile(output, 'w', zipfile.ZIP_DEFLATED) as zf:
            # content.json（Xmind 新版格式）
            zf.writestr("content.json", json.dumps(sheet_data, ensure_ascii=False, indent=2))

            # metadata.json
            metadata = {
                "creator": {
                    "name": "AI测试用例生成平台",
                    "version": "1.0.0"
                }
            }
            zf.writestr("metadata.json", json.dumps(metadata, ensure_ascii=False))

            # manifest.json
            manifest = {
                "file-entries": {
                    "content.json": {},
                    "metadata.json": {}
                }
            }
            zf.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False))

        output.seek(0)
        return output.read()
