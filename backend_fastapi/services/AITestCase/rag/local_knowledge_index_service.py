# -*- coding: utf-8 -*-
"""
本地知识索引与检索服务
负责将知识库文档解析为本地索引，并按会话查询构建检索摘要
"""

import hashlib
import json
import logging
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from sqlalchemy import and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from backend_fastapi.core.config import settings
from backend_fastapi.models.ai_testcase_models import AIKnowledgeDocument
from backend_fastapi.services.AITestCase.attachment_service import AttachmentService

logger = logging.getLogger(__name__)

INDEX_ROOT = Path(__file__).resolve().parents[3] / "static" / "knowledge_index"


class LocalKnowledgeIndexService:
    """
    本地知识索引与检索服务
    负责文档解析、索引重建和基于关键词的轻量检索
    """

    def __init__(self):
        """
        初始化索引服务
        参数：
            无
        返回：
            None
        """
        self.attachment_service = AttachmentService()
        INDEX_ROOT.mkdir(parents=True, exist_ok=True)

    def _normalize_text(self, value: str) -> str:
        """
        归一化文本内容
        参数：
            value (str): 原始文本
        返回：
            str: 去除多余空白后的文本
        """
        return re.sub(r"\s+", " ", (value or "")).strip()

    def _build_collection_name(self, project_id: Optional[int], doc_type: str) -> str:
        """
        生成本地索引集合名
        参数：
            project_id (int | None): 项目ID
            doc_type (str): 文档类型
        返回：
            str: 集合名称
        """
        return f"local-rag-{project_id or 0}-{doc_type}"

    def _build_document_hash(self, doc_id: int, text: str) -> str:
        """
        生成文档索引指纹
        参数：
            doc_id (int): 文档ID
            text (str): 文档文本
        返回：
            str: 指纹字符串
        """
        digest = hashlib.sha1(f"{doc_id}:{text}".encode("utf-8")).hexdigest()
        return digest[:24]

    def _resolve_parse_filename(self, doc_name: Optional[str], source_file: Path) -> str:
        """
        解析用于附件识别的文件名
        参数：
            doc_name (str | None): 文档展示名称
            source_file (Path): 原始文件路径
        返回：
            str: 带扩展名的解析文件名
        """
        normalized_doc_name = self._normalize_text(doc_name or "")
        if normalized_doc_name and "." in Path(normalized_doc_name).name:
            return Path(normalized_doc_name).name
        return source_file.name

    def _get_index_file_path(self, doc_id: int) -> Path:
        """
        获取索引文件路径
        参数：
            doc_id (int): 文档ID
        返回：
            Path: 索引文件路径
        """
        return INDEX_ROOT / f"{doc_id}.json"

    def _get_doc_type_label(self, doc_type: str) -> str:
        """
        获取文档类型中文名
        参数：
            doc_type (str): 文档类型编码
        返回：
            str: 中文名称
        """
        label_map = {
            "requirement": "需求文档",
            "api_doc": "接口文档",
            "test_case": "历史用例",
            "defect": "缺陷记录",
            "manual": "测试规范",
        }
        return label_map.get(doc_type, doc_type or "未分类文档")

    def _split_text_to_chunks(self, text: str) -> list[str]:
        """
        将长文本切分为检索片段
        参数：
            text (str): 原始文本
        返回：
            list[str]: 片段列表
        """
        normalized = self._normalize_text(text)
        if not normalized:
            return []

        chunk_size = max(300, int(getattr(settings, "RAG_CHUNK_SIZE", 900) or 900))
        chunk_overlap = max(0, int(getattr(settings, "RAG_CHUNK_OVERLAP", 120) or 120))

        chunks: list[str] = []
        start = 0
        while start < len(normalized):
            end = min(len(normalized), start + chunk_size)
            if end < len(normalized):
                split_candidates = [
                    normalized.rfind(symbol, start, end)
                    for symbol in ("。", "！", "？", "；", "\n")
                ]
                split_pos = max(split_candidates)
                if split_pos > start + (chunk_size // 2):
                    end = split_pos + 1

            chunk_text = normalized[start:end].strip()
            if chunk_text:
                chunks.append(chunk_text)

            if end >= len(normalized):
                break
            start = max(end - chunk_overlap, start + 1)

        return chunks[:60]

    def _extract_query_tokens(self, query_text: str) -> list[str]:
        """
        提取查询关键词
        参数：
            query_text (str): 查询文本
        返回：
            list[str]: 关键词列表
        """
        normalized = self._normalize_text(query_text)
        if not normalized:
            return []

        tokens: set[str] = set(re.findall(r"[a-z0-9_\-/]{2,}", normalized.lower()))
        chinese_segments = re.findall(r"[\u4e00-\u9fff]{2,}", normalized)
        for segment in chinese_segments:
            segment_length = len(segment)
            for window in range(min(4, segment_length), 1, -1):
                for index in range(0, segment_length - window + 1):
                    tokens.add(segment[index:index + window])
                    if len(tokens) >= 48:
                        break
                if len(tokens) >= 48:
                    break
            if len(tokens) >= 48:
                break

        return sorted(tokens, key=len, reverse=True)

    def _score_chunk(self, query_text: str, doc_type: str, chunk_text: str) -> float:
        """
        计算片段与查询的匹配分
        参数：
            query_text (str): 查询文本
            doc_type (str): 文档类型
            chunk_text (str): 文档片段
        返回：
            float: 匹配分数
        """
        tokens = self._extract_query_tokens(query_text)
        if not tokens:
            return 0.0

        score = 0.0
        lower_chunk = chunk_text.lower()
        for token in tokens:
            if token in lower_chunk:
                score += min(lower_chunk.count(token), 3) * max(1.0, len(token) / 2)

        query_lower = query_text.lower()
        doc_type_boost_map = {
            "requirement": ("需求", "功能", "场景", "流程"),
            "api_doc": ("接口", "api", "请求", "响应"),
            "test_case": ("用例", "步骤", "断言", "回归"),
            "defect": ("缺陷", "异常", "报错", "失败"),
            "manual": ("规范", "标准", "模板", "格式"),
        }
        if any(keyword in query_lower for keyword in doc_type_boost_map.get(doc_type, ())):
            score += 3.0

        if len(chunk_text) <= 260:
            score += 0.2
        return score

    async def build_document_index(self, doc: AIKnowledgeDocument) -> dict[str, Any]:
        """
        为单篇知识文档构建本地索引
        参数：
            doc (AIKnowledgeDocument): 知识文档对象
        返回：
            dict: 索引结果摘要
        """
        if not doc.file_path:
            raise ValueError("知识文档未记录文件路径")

        source_file = Path(doc.file_path)
        if not source_file.exists():
            raise ValueError(f"知识文档文件不存在：{doc.file_path}")

        file_bytes = source_file.read_bytes()
        parsed_result = await self.attachment_service.parse_uploaded_file(
            filename=self._resolve_parse_filename(doc.doc_name, source_file),
            content=file_bytes,
        )
        parsed_text = self._normalize_text(parsed_result.get("text", ""))
        if not parsed_text:
            raise ValueError("知识文档未解析出有效文本")

        chunks = self._split_text_to_chunks(parsed_text)
        if not chunks:
            raise ValueError("知识文档切片后无可用片段")

        document_hash = self._build_document_hash(doc.doc_id, parsed_text)
        index_payload = {
            "doc_id": doc.doc_id,
            "project_id": doc.project_id,
            "doc_name": doc.doc_name,
            "doc_type": doc.doc_type,
            "file_path": doc.file_path,
            "indexed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "text_hash": document_hash,
            "chunk_count": len(chunks),
            "chunks": [
                {
                    "chunk_id": f"{doc.doc_id}-{index + 1}",
                    "content": chunk,
                    "excerpt": chunk[:220],
                }
                for index, chunk in enumerate(chunks)
            ],
        }

        self._get_index_file_path(doc.doc_id).write_text(
            json.dumps(index_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

        return {
            "vector_collection_name": self._build_collection_name(doc.project_id, doc.doc_type),
            "vector_document_id": document_hash,
            "chunk_count": len(chunks),
            "text_length": len(parsed_text),
        }

    def load_document_index(self, doc_id: int) -> Optional[dict[str, Any]]:
        """
        读取本地索引文件
        参数：
            doc_id (int): 文档ID
        返回：
            dict | None: 索引内容，不存在时返回空
        """
        index_file = self._get_index_file_path(doc_id)
        if not index_file.exists():
            return None
        try:
            return json.loads(index_file.read_text(encoding="utf-8"))
        except Exception as exc:
            logger.warning("读取知识索引失败，doc_id=%s: %s", doc_id, exc)
            return None

    def delete_document_index(self, doc_id: int) -> None:
        """
        删除本地索引文件
        参数：
            doc_id (int): 文档ID
        返回：
            None
        """
        index_file = self._get_index_file_path(doc_id)
        if index_file.exists():
            index_file.unlink(missing_ok=True)

    async def retrieve_context(
        self,
        db: AsyncSession,
        doc_ids: list[int],
        query_text: str,
    ) -> dict[str, Any]:
        """
        基于已选知识文档执行检索并生成上下文摘要
        参数：
            db (AsyncSession): 数据库会话
            doc_ids (list[int]): 已选知识文档ID
            query_text (str): 本轮检索查询
        返回：
            dict: 包含知识库上下文和命中摘要
        """
        normalized_doc_ids = [int(doc_id) for doc_id in (doc_ids or []) if str(doc_id).isdigit()]
        if not normalized_doc_ids:
            return {
                "knowledge_context": "",
                "rag_retrieved_docs": [],
                "knowledge_metrics": {"selected_doc_count": 0, "retrieved_chunk_count": 0},
            }

        result = await db.execute(
            select(AIKnowledgeDocument)
            .where(
                and_(
                    AIKnowledgeDocument.del_flag == 0,
                    AIKnowledgeDocument.doc_id.in_(normalized_doc_ids),
                )
            )
        )
        docs = result.scalars().all()
        if not docs:
            return {
                "knowledge_context": "",
                "rag_retrieved_docs": [],
                "knowledge_metrics": {"selected_doc_count": 0, "retrieved_chunk_count": 0},
            }

        top_k = max(1, int(getattr(settings, "RAG_TOP_K", 6) or 6))
        max_context_chars = max(800, int(getattr(settings, "RAG_MAX_CONTEXT_CHARS", 4000) or 4000))
        scored_chunks: list[dict[str, Any]] = []

        for doc in docs:
            index_payload = self.load_document_index(doc.doc_id)
            if index_payload is None:
                try:
                    sync_result = await self.build_document_index(doc)
                    doc.vector_collection_name = sync_result.get("vector_collection_name")
                    doc.vector_document_id = sync_result.get("vector_document_id")
                    doc.sync_status = "synced"
                    doc.sync_time = datetime.now()
                    await db.commit()
                    index_payload = self.load_document_index(doc.doc_id)
                except Exception as exc:
                    logger.warning("按需构建知识索引失败，doc_id=%s: %s", doc.doc_id, exc)
                    doc.sync_status = "failed"
                    await db.commit()
                    continue

            for chunk in index_payload.get("chunks", []):
                content = self._normalize_text(chunk.get("content", ""))
                if not content:
                    continue
                score = self._score_chunk(query_text=query_text, doc_type=doc.doc_type, chunk_text=content)
                if score <= 0:
                    continue
                scored_chunks.append({
                    "doc_id": doc.doc_id,
                    "doc_name": doc.doc_name,
                    "doc_type": doc.doc_type,
                    "chunk_id": chunk.get("chunk_id"),
                    "content": content,
                    "score": score,
                })

        if not scored_chunks:
            for doc in docs[:top_k]:
                index_payload = self.load_document_index(doc.doc_id)
                if not index_payload:
                    continue
                first_chunk = (index_payload.get("chunks") or [{}])[0]
                content = self._normalize_text(first_chunk.get("content", ""))
                if not content:
                    continue
                scored_chunks.append({
                    "doc_id": doc.doc_id,
                    "doc_name": doc.doc_name,
                    "doc_type": doc.doc_type,
                    "chunk_id": first_chunk.get("chunk_id"),
                    "content": content,
                    "score": 1.0,
                })

        top_chunks = sorted(scored_chunks, key=lambda item: item.get("score", 0), reverse=True)[:top_k]

        context_lines = ["## 知识库检索命中\n"]
        rag_retrieved_docs: list[str] = []
        current_chars = 0
        for index, chunk in enumerate(top_chunks, start=1):
            snippet = chunk.get("content", "")[:600]
            block = (
                f"### 命中片段 {index}：{chunk.get('doc_name', '未命名文档')}"
                f"（{self._get_doc_type_label(chunk.get('doc_type', ''))}）\n"
                f"{snippet}\n"
            )
            if current_chars + len(block) > max_context_chars:
                break
            context_lines.append(block)
            rag_retrieved_docs.append(f"{chunk.get('doc_name', '未命名文档')}#{chunk.get('chunk_id', index)}")
            current_chars += len(block)

        return {
            "knowledge_context": "\n".join(context_lines).strip() if rag_retrieved_docs else "",
            "rag_retrieved_docs": rag_retrieved_docs,
            "knowledge_metrics": {
                "selected_doc_count": len(docs),
                "retrieved_chunk_count": len(rag_retrieved_docs),
            },
        }
