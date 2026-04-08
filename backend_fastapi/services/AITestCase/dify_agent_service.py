# -*- coding: utf-8 -*-
"""
Dify Agent 服务
负责与 Dify Chatflow 应用的通信、会话管理、流式响应转发
"""

import httpx
import json
import logging
from typing import AsyncGenerator, Optional
from backend_fastapi.core.config import settings

logger = logging.getLogger(__name__)


class DifyAgentService:
    """
    Dify 平台 API 调用封装服务
    负责与 Dify Chatflow 应用的通信、会话管理、知识库操作
    """

    def __init__(self):
        """
        初始化 Dify 服务
        从配置中读取 Dify 连接信息
        """
        self.base_url = settings.DIFY_BASE_URL
        self.api_key = (settings.DIFY_API_KEY or "").strip()

    def _build_headers(self, include_content_type: bool = True) -> dict:
        """
        构建 Dify 请求头
        参数：
            include_content_type (bool): 是否包含 JSON 内容类型头
        返回：
            dict: 请求头字典
        """
        if not self.api_key:
            raise ValueError("AI 服务未配置 DIFY_API_KEY，请联系管理员在 Apollo 配置中心完成配置")

        headers = {
            "Authorization": f"Bearer {self.api_key}"
        }
        if include_content_type:
            headers["Content-Type"] = "application/json"
        return headers

    async def send_message_stream(
        self,
        message: str,
        user_id: str,
        conversation_id: Optional[str] = None,
        inputs: Optional[dict] = None
    ) -> AsyncGenerator[str, None]:
        """
        发送消息并接收流式响应（SSE）
        参数：
            message (str): 用户消息
            user_id (str): 用户标识
            conversation_id (str): 会话ID（可选，首次对话可不传）
            inputs (dict): 额外输入变量（上下文数据等）
        返回：
            AsyncGenerator: SSE 流式文本事件
        """
        url = f"{self.base_url}/chat-messages"
        payload = {
            "inputs": inputs or {},
            "query": message,
            "user": user_id,
            "response_mode": "streaming"
        }
        if conversation_id:
            payload["conversation_id"] = conversation_id

        try:
            headers = self._build_headers()
            async with httpx.AsyncClient(timeout=120.0) as client:
                async with client.stream(
                    "POST", url, json=payload, headers=headers
                ) as response:
                    if response.status_code != 200:
                        error_text = await response.aread()
                        logger.error(f"Dify API 调用失败: {response.status_code} - {error_text}")
                        yield f'data: {json.dumps({"event": "error", "message": f"Dify 服务返回错误: {response.status_code}"}, ensure_ascii=False)}\n\n'
                        return

                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            data_str = line[6:]
                            if data_str.strip() == "[DONE]":
                                yield "data: [DONE]\n\n"
                                return
                            try:
                                data = json.loads(data_str)
                                event_type = data.get("event", "")

                                if event_type == "message":
                                    # 文本流式输出
                                    answer = data.get("answer", "")
                                    conversation_id_new = data.get("conversation_id", "")
                                    sse_data = {
                                        "event": "message",
                                        "content": answer,
                                        "conversation_id": conversation_id_new
                                    }
                                    yield f'data: {json.dumps(sse_data, ensure_ascii=False)}\n\n'

                                elif event_type == "message_end":
                                    # 消息结束
                                    metadata = data.get("metadata", {})
                                    usage = metadata.get("usage", {})
                                    sse_data = {
                                        "event": "message_end",
                                        "conversation_id": data.get("conversation_id", ""),
                                        "total_tokens": usage.get("total_tokens", 0)
                                    }
                                    yield f'data: {json.dumps(sse_data, ensure_ascii=False)}\n\n'
                                    yield "data: [DONE]\n\n"
                                    return

                                elif event_type == "error":
                                    error_msg = data.get("message", "未知错误")
                                    logger.error(f"Dify 流式错误: {error_msg}")
                                    yield f'data: {json.dumps({"event": "error", "message": error_msg}, ensure_ascii=False)}\n\n'
                                    return

                            except json.JSONDecodeError:
                                continue
        except ValueError as e:
            logger.error(f"Dify 配置校验失败: {e}")
            yield f'data: {json.dumps({"event": "error", "message": str(e)}, ensure_ascii=False)}\n\n'
        except httpx.TimeoutException:
            logger.error("Dify API 调用超时")
            yield f'data: {json.dumps({"event": "error", "message": "AI 服务响应超时，请稍后重试"}, ensure_ascii=False)}\n\n'
        except Exception as e:
            logger.error(f"Dify API 调用异常: {e}")
            yield f'data: {json.dumps({"event": "error", "message": f"AI 服务异常: {str(e)}"}, ensure_ascii=False)}\n\n'

    async def upload_document_to_knowledge(
        self,
        dataset_id: str,
        file_path: str,
        doc_name: str
    ) -> Optional[str]:
        """
        上传文档到 Dify 知识库
        参数：
            dataset_id (str): 数据集ID
            file_path (str): 文件路径
            doc_name (str): 文档名称
        返回：
            str: Dify 文档ID，失败返回 None
        """
        url = f"{self.base_url}/datasets/{dataset_id}/document/create_by_file"

        try:
            headers = self._build_headers(include_content_type=False)
            async with httpx.AsyncClient(timeout=60.0) as client:
                with open(file_path, "rb") as f:
                    data_payload = {
                        "indexing_technique": "high_quality",
                        "process_rule": json.dumps({"mode": "automatic"})
                    }
                    files = {"file": (doc_name, f)}
                    response = await client.post(
                        url, data=data_payload, files=files, headers=headers
                    )
                    if response.status_code == 200:
                        result = response.json()
                        document = result.get("document", {})
                        return document.get("id")
                    else:
                        logger.error(f"上传文档到 Dify 失败: {response.status_code} - {response.text}")
                        return None
        except ValueError as e:
            logger.error(f"Dify 配置校验失败: {e}")
            return None
        except Exception as e:
            logger.error(f"上传文档到 Dify 异常: {e}")
            return None

    async def delete_document_from_knowledge(
        self,
        dataset_id: str,
        document_id: str
    ) -> bool:
        """
        从 Dify 知识库删除文档
        参数：
            dataset_id (str): 数据集ID
            document_id (str): 文档ID
        返回：
            bool: 是否删除成功
        """
        url = f"{self.base_url}/datasets/{dataset_id}/documents/{document_id}"
        try:
            headers = self._build_headers()
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.delete(url, headers=headers)
                return response.status_code == 200
        except ValueError as e:
            logger.error(f"Dify 配置校验失败: {e}")
            return False
        except Exception as e:
            logger.error(f"删除 Dify 文档异常: {e}")
            return False
