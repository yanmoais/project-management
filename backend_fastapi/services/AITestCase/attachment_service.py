# -*- coding: utf-8 -*-
"""
附件解析服务
负责解析用户上传的文件和URL链接，提取文本内容用于 AI 分析
支持的文件格式：.txt .md .csv .docx .xlsx .pdf .json .yaml .yml .html .png .jpg .jpeg .gif .bmp .webp
支持的链接类型：普通网页链接、飞书文档链接
"""

import io
import re
import logging
from typing import Optional
import uuid
import httpx
from bs4 import BeautifulSoup
from backend_fastapi.core.config import settings

logger = logging.getLogger(__name__)

# 允许的文件扩展名
ALLOWED_EXTENSIONS = {'.txt', '.md', '.csv', '.docx', '.xlsx', '.pdf', '.json', '.yaml', '.yml', '.html',
                      '.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'}
# 图片类型扩展名
IMAGE_EXTENSIONS = {'.png', '.jpg', '.jpeg', '.gif', '.bmp', '.webp'}
# 单个文件最大大小（10MB）
MAX_FILE_SIZE = 10 * 1024 * 1024
# URL 抓取超时（秒）
URL_FETCH_TIMEOUT = 30


class AttachmentService:
    """
    附件解析服务
    将多种格式的文件和链接内容统一提取为纯文本
    """

    async def parse_uploaded_file(self, filename: str, content: bytes) -> dict:
        """
        解析上传的文件，提取文本内容
        参数：
            filename (str): 文件名
            content (bytes): 文件二进制内容
        返回：
            dict: 包含 name(文件名)、text(提取的文本)、source_type('file')
        """
        ext = self._get_extension(filename)
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"不支持的文件格式: {ext}，支持: {', '.join(ALLOWED_EXTENSIONS)}")

        if len(content) > MAX_FILE_SIZE:
            raise ValueError(f"文件过大（{len(content) / 1024 / 1024:.1f}MB），最大支持 10MB")

        try:
            if ext in ('.txt', '.md', '.csv', '.json', '.yaml', '.yml'):
                text = self._parse_text_file(content)
            elif ext == '.docx':
                text = self._parse_docx(content)
            elif ext == '.xlsx':
                text = self._parse_xlsx(content)
            elif ext == '.pdf':
                text = self._parse_pdf(content)
            elif ext == '.html':
                text = self._parse_html_content(content.decode('utf-8', errors='ignore'))
            elif ext in IMAGE_EXTENSIONS:
                text = self._parse_image(filename, content)
            else:
                text = content.decode('utf-8', errors='ignore')
        except Exception as e:
            logger.error(f"解析文件 {filename} 失败: {e}")
            raise ValueError(f"解析文件 {filename} 失败: {str(e)}")

        # 截取前 50000 字符，避免上下文过长
        if len(text) > 50000:
            text = text[:50000] + f"\n\n[内容过长，已截取前 50000 字符，原始长度 {len(text)} 字符]"

        return {
            "attachment_id": uuid.uuid4().hex,
            "name": filename,
            "text": text.strip(),
            "source_type": "file",
            "is_primary": False
        }

    async def parse_url(self, url: str) -> dict:
        """
        抓取并解析 URL 内容
        参数：
            url (str): 链接地址（支持普通网页和飞书文档链接）
        返回：
            dict: 包含 name(链接标题)、text(提取的文本)、url(原始链接)、source_type('url')
        """
        if not url or not url.startswith(('http://', 'https://')):
            raise ValueError("请输入有效的 HTTP/HTTPS 链接")

        if self._is_feishu_url(url):
            return await self._parse_feishu_url(url)

        title, text = await self._fetch_webpage_content(url)

        if not text.strip():
            raise ValueError("无法从链接中提取有效文本内容（可能是需要登录的页面或动态渲染页面）")

        return {
            "attachment_id": uuid.uuid4().hex,
            "name": title or url,
            "text": self._truncate_text(text),
            "url": url,
            "source_type": "url",
            "is_primary": False
        }

    async def _fetch_webpage_content(self, url: str) -> tuple:
        """
        抓取普通网页正文
        参数：
            url (str): 网页链接
        返回：
            tuple: (标题, 正文文本)
        """

        try:
            async with httpx.AsyncClient(
                timeout=URL_FETCH_TIMEOUT,
                follow_redirects=True,
                headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                }
            ) as client:
                response = await client.get(url)
                response.raise_for_status()
                html_content = response.text
        except httpx.TimeoutException:
            raise ValueError(f"链接请求超时（{URL_FETCH_TIMEOUT}秒）: {url}")
        except httpx.HTTPStatusError as e:
            raise ValueError(f"链接请求失败（{e.response.status_code}）: {url}")
        except Exception as e:
            raise ValueError(f"链接请求失败: {str(e)}")

        return self._extract_from_html(html_content)

    async def _parse_feishu_url(self, url: str) -> dict:
        """
        通过飞书开放平台鉴权后解析文档内容
        参数：
            url (str): 飞书文档链接
        返回：
            dict: 包含标题、正文、原始链接等信息
        """
        if not settings.FEISHU_APP_ID or not settings.FEISHU_APP_SECRET:
            raise ValueError("飞书应用凭证未配置，请联系管理员在 Apollo 中设置 FEISHU_APP_ID 和 FEISHU_APP_SECRET")

        token, doc_type = self._extract_feishu_token_and_type(url)
        if not token:
            raise ValueError("不支持的飞书链接格式，当前支持 wiki、docx、sheet、doc、mindnote")

        access_token = await self._get_feishu_access_token()
        headers = {
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json; charset=utf-8"
        }

        title = ""
        text = ""
        resolved_type = doc_type
        resolved_token = token

        if doc_type == "wiki":
            node_data = await self._get_feishu_wiki_node(token, headers)
            title = node_data.get("title", "")
            resolved_type = node_data.get("obj_type", "") or doc_type
            resolved_token = node_data.get("obj_token", "") or token

        if resolved_type in ("docx", "doc"):
            doc_title, text = await self._get_feishu_docx_content(resolved_token, headers)
            title = title or doc_title
        elif resolved_type in ("sheet", "sheets"):
            sheet_title, text = await self._get_feishu_sheet_content(resolved_token, headers)
            title = title or sheet_title
        elif resolved_type == "mindnote":
            title = title or await self._get_feishu_meta_title(resolved_token, "mindnote", headers)
        else:
            title = title or await self._get_feishu_meta_title(resolved_token, resolved_type or doc_type, headers)

        if not text.strip():
            text = f"飞书文档标题：{title or '未获取到标题'}\n飞书文档类型：{resolved_type or doc_type}\n说明：当前已完成飞书鉴权，但该类型文档未提取到稳定正文内容，建议同时补充本地导出文件或复制正文作为主分析材料。"

        return {
            "attachment_id": uuid.uuid4().hex,
            "name": title or url,
            "text": self._truncate_text(text),
            "url": url,
            "source_type": "url",
            "is_primary": False
        }

    def _is_feishu_url(self, url: str) -> bool:
        """
        判断是否为飞书链接
        参数：
            url (str): 原始链接
        返回：
            bool: 是否为飞书域名链接
        """
        return any(domain in url for domain in ["feishu.cn", "larksuite.com", "feishu.cn", "feishu-pre.cn"])

    def _extract_feishu_token_and_type(self, url: str) -> tuple:
        """
        从飞书链接中提取 token 和文档类型
        参数：
            url (str): 飞书文档链接
        返回：
            tuple: (token, doc_type)
        """
        patterns = [
            (r"/wiki/([^/?#]+)", "wiki"),
            (r"/docx/([^/?#]+)", "docx"),
            (r"/docs/([^/?#]+)", "docx"),
            (r"/sheets/([^/?#]+)", "sheet"),
            (r"/sheet/([^/?#]+)", "sheet"),
            (r"/doc/([^/?#]+)", "doc"),
            (r"/mindnotes/([^/?#]+)", "mindnote")
        ]
        for pattern, doc_type in patterns:
            match = re.search(pattern, url)
            if match:
                return match.group(1), doc_type
        return "", ""

    async def _get_feishu_access_token(self) -> str:
        """
        获取飞书租户访问令牌
        参数：
            无
        返回：
            str: tenant_access_token
        """
        payload = {
            "app_id": settings.FEISHU_APP_ID,
            "app_secret": settings.FEISHU_APP_SECRET
        }
        async with httpx.AsyncClient(timeout=URL_FETCH_TIMEOUT) as client:
            response = await client.post(
                "https://open.feishu.cn/open-apis/auth/v3/tenant_access_token/internal",
                json=payload
            )
            response.raise_for_status()
            data = response.json()

        access_token = data.get("tenant_access_token", "")
        if not access_token:
            raise ValueError(f"获取飞书租户访问令牌失败：{data.get('msg', '未知错误')}")
        return access_token

    async def _get_feishu_wiki_node(self, token: str, headers: dict) -> dict:
        """
        获取飞书知识库节点信息
        参数：
            token (str): wiki token
            headers (dict): 认证请求头
        返回：
            dict: 节点信息
        """
        async with httpx.AsyncClient(timeout=URL_FETCH_TIMEOUT) as client:
            response = await client.get(
                f"https://open.feishu.cn/open-apis/wiki/v2/spaces/get_node?token={token}",
                headers=headers
            )
            response.raise_for_status()
            data = response.json()

        if data.get("code") != 0:
            raise ValueError(f"获取飞书知识库节点失败：{data.get('msg', '未知错误')}")
        return data.get("data", {}).get("node", {})

    async def _get_feishu_meta_title(self, token: str, doc_type: str, headers: dict) -> str:
        """
        获取飞书文档标题
        参数：
            token (str): 文档 token
            doc_type (str): 文档类型
            headers (dict): 认证请求头
        返回：
            str: 文档标题
        """
        async with httpx.AsyncClient(timeout=URL_FETCH_TIMEOUT) as client:
            response = await client.post(
                "https://open.feishu.cn/open-apis/drive/v1/metas/batch_query",
                headers=headers,
                json={
                    "request_docs": [
                        {"doc_token": token, "doc_type": doc_type}
                    ]
                }
            )
            response.raise_for_status()
            data = response.json()

        if data.get("code") != 0:
            raise ValueError(f"获取飞书文档标题失败：{data.get('msg', '未知错误')}")

        metas = data.get("data", {}).get("metas", [])
        if metas:
            return metas[0].get("title", "")
        return ""

    async def _get_feishu_docx_content(self, token: str, headers: dict) -> tuple:
        """
        获取飞书新版文档正文
        参数：
            token (str): 文档 token
            headers (dict): 认证请求头
        返回：
            tuple: (标题, 正文)
        """
        title = await self._get_feishu_meta_title(token, "docx", headers)
        async with httpx.AsyncClient(timeout=URL_FETCH_TIMEOUT) as client:
            response = await client.get(
                f"https://open.feishu.cn/open-apis/docx/v1/documents/{token}/raw_content",
                headers=headers
            )
            response.raise_for_status()
            data = response.json()

        if data.get("code") != 0:
            if title:
                return title, ""
            raise ValueError(f"获取飞书文档正文失败：{data.get('msg', '未知错误')}")

        text = data.get("data", {}).get("content", "")
        return title, text

    async def _get_feishu_sheet_content(self, token: str, headers: dict) -> tuple:
        """
        获取飞书表格正文（读取前若干工作表和行）
        参数：
            token (str): 表格 token
            headers (dict): 认证请求头
        返回：
            tuple: (标题, 正文)
        """
        title = await self._get_feishu_meta_title(token, "sheet", headers)

        async with httpx.AsyncClient(timeout=URL_FETCH_TIMEOUT) as client:
            meta_response = await client.get(
                f"https://open.feishu.cn/open-apis/sheets/v3/spreadsheets/{token}/sheets/query",
                headers=headers
            )
            meta_response.raise_for_status()
            meta_data = meta_response.json()

        if meta_data.get("code") != 0:
            if title:
                return title, ""
            raise ValueError(f"获取飞书表格元数据失败：{meta_data.get('msg', '未知错误')}")

        sheets = meta_data.get("data", {}).get("sheets", [])[:3]
        parts = []

        async with httpx.AsyncClient(timeout=URL_FETCH_TIMEOUT) as client:
            for sheet in sheets:
                sheet_id = sheet.get("sheet_id", "")
                sheet_title = sheet.get("title", sheet_id)
                if not sheet_id:
                    continue

                value_response = await client.get(
                    f"https://open.feishu.cn/open-apis/sheets/v2/spreadsheets/{token}/values/{sheet_id}!A1:Z200",
                    headers=headers
                )
                value_response.raise_for_status()
                value_data = value_response.json()
                if value_data.get("code") != 0:
                    continue

                parts.append(f"## 工作表: {sheet_title}")
                values = value_data.get("data", {}).get("valueRange", {}).get("values", [])
                for row in values:
                    parts.append(" | ".join(str(cell) for cell in row))
                parts.append("")

        return title, "\n".join(parts)

    def _truncate_text(self, text: str) -> str:
        """
        截断超长文本，避免上下文过长
        参数：
            text (str): 原始文本
        返回：
            str: 截断后的文本
        """
        if len(text) > 50000:
            return text[:50000] + f"\n\n[内容过长，已截取前 50000 字符，原始长度 {len(text)} 字符]"
        return text.strip()

    def _get_extension(self, filename: str) -> str:
        """
        获取文件扩展名（小写）
        参数：
            filename (str): 文件名
        返回：
            str: 扩展名，如 '.docx'
        """
        if '.' not in filename:
            return ''
        return '.' + filename.rsplit('.', 1)[-1].lower()

    def _parse_text_file(self, content: bytes) -> str:
        """
        解析纯文本文件
        参数：
            content (bytes): 文件二进制内容
        返回：
            str: 文本内容
        """
        # 尝试多种编码
        for encoding in ['utf-8', 'gbk', 'gb2312', 'utf-16', 'latin-1']:
            try:
                return content.decode(encoding)
            except (UnicodeDecodeError, LookupError):
                continue
        return content.decode('utf-8', errors='ignore')

    def _parse_docx(self, content: bytes) -> str:
        """
        解析 Word 文档（.docx），提取段落和表格文本
        参数：
            content (bytes): 文件二进制内容
        返回：
            str: 提取的文本内容
        """
        try:
            from docx import Document
        except ImportError:
            raise ValueError("服务器未安装 python-docx 库，无法解析 .docx 文件")

        doc = Document(io.BytesIO(content))
        parts = []

        # 提取段落
        for para in doc.paragraphs:
            text = para.text.strip()
            if text:
                parts.append(text)

        # 提取表格
        for table in doc.tables:
            for row in table.rows:
                row_text = ' | '.join(cell.text.strip() for cell in row.cells)
                if row_text.strip():
                    parts.append(row_text)

        return '\n'.join(parts)

    def _parse_xlsx(self, content: bytes) -> str:
        """
        解析 Excel 文件（.xlsx），提取所有工作表内容
        参数：
            content (bytes): 文件二进制内容
        返回：
            str: 格式化的表格文本
        """
        from openpyxl import load_workbook

        wb = load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        parts = []

        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            parts.append(f"## 工作表: {sheet_name}")
            row_count = 0
            for row in ws.iter_rows(values_only=True):
                cells = [str(c) if c is not None else '' for c in row]
                if any(cells):
                    parts.append(' | '.join(cells))
                    row_count += 1
                if row_count >= 500:
                    parts.append(f"[工作表 {sheet_name} 数据量大，仅展示前 500 行]")
                    break
            parts.append('')

        wb.close()
        return '\n'.join(parts)

    def _parse_pdf(self, content: bytes) -> str:
        """
        解析 PDF 文件，提取文本内容
        参数：
            content (bytes): 文件二进制内容
        返回：
            str: 提取的文本内容
        """
        try:
            import pdfplumber
        except ImportError:
            raise ValueError("服务器未安装 pdfplumber 库，无法解析 .pdf 文件")

        parts = []
        with pdfplumber.open(io.BytesIO(content)) as pdf:
            for i, page in enumerate(pdf.pages):
                text = page.extract_text()
                if text:
                    parts.append(text)
                if i >= 100:
                    parts.append(f"[PDF 页数过多，仅解析前 100 页]")
                    break
        return '\n'.join(parts)

    def _parse_image(self, filename: str, content: bytes) -> str:
        """
        解析图片文件，提取基本信息描述
        图片内容将以 base64 编码保存，供后续 LLM 多模态接口分析
        参数：
            filename (str): 文件名
            content (bytes): 图片二进制内容
        返回：
            str: 图片描述文本（含 base64 编码数据标记）
        """
        import base64
        ext = self._get_extension(filename).lstrip('.')
        # 统一 jpg 为 jpeg 以符合 MIME 规范
        mime_ext = 'jpeg' if ext == 'jpg' else ext
        b64 = base64.b64encode(content).decode('utf-8')
        size_kb = len(content) / 1024
        text_parts = [
            f"[图片文件] {filename}",
            f"格式: {ext.upper()}, 大小: {size_kb:.1f}KB",
            f"![image](data:image/{mime_ext};base64,{b64})",
        ]
        return '\n'.join(text_parts)

    def _parse_html_content(self, html: str) -> str:
        """
        从 HTML 字符串中提取正文文本
        参数：
            html (str): HTML 内容
        返回：
            str: 提取的纯文本
        """
        _, text = self._extract_from_html(html)
        return text

    def _extract_from_html(self, html: str) -> tuple:
        """
        从 HTML 中提取标题和正文
        参数：
            html (str): HTML 内容
        返回：
            tuple: (标题字符串, 正文文本)
        """
        soup = BeautifulSoup(html, 'lxml')

        # 提取标题
        title = ''
        title_tag = soup.find('title')
        if title_tag:
            title = title_tag.get_text().strip()

        # 移除无关标签
        for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'iframe']):
            tag.decompose()

        # 尝试提取正文区域
        main_content = (
            soup.find('article') or
            soup.find('main') or
            soup.find(class_=re.compile(r'content|article|post|entry|main', re.I)) or
            soup.find('body')
        )

        if main_content:
            text = main_content.get_text(separator='\n', strip=True)
        else:
            text = soup.get_text(separator='\n', strip=True)

        # 清理多余空行
        text = re.sub(r'\n{3,}', '\n\n', text)

        return title, text

    def build_attachment_context(self, attachments: list) -> str:
        """
        将多个附件内容合并为结构化上下文文本
        参数：
            attachments (list): 附件列表，每项包含 name、text、source_type
        返回：
            str: 格式化的附件上下文文本
        """
        if not attachments:
            return ""

        parts = ["## 用户上传的参考材料\n"]
        primary_attachment = next((att for att in attachments if att.get("is_primary")), None)
        other_attachments = [att for att in attachments if att is not primary_attachment]

        if primary_attachment:
            source_label = "文件" if primary_attachment.get("source_type") == "file" else "链接"
            name = primary_attachment.get("name", "主分析材料")
            url = primary_attachment.get("url", "")
            url_info = f"（{url}）" if url else ""
            parts.append(f"### 主分析材料：{source_label} - {name}{url_info}")
            parts.append("以下内容为本次测试点和测试用例生成时优先分析的核心材料：")
            parts.append(primary_attachment.get("text", ""))
            parts.append("")

        if other_attachments:
            parts.append("### 辅助参考材料")
            for i, att in enumerate(other_attachments, 1):
                source_label = "文件" if att.get("source_type") == "file" else "链接"
                name = att.get("name", f"附件{i}")
                url = att.get("url", "")
                url_info = f"（{url}）" if url else ""
                parts.append(f"#### 辅助材料 {i}: {source_label} - {name}{url_info}")
                parts.append(att.get("text", ""))
                parts.append("")

        return "\n".join(parts)
