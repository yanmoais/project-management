# -*- coding: utf-8 -*-
"""
LangGraph 运行时服务
负责构建初始状态、执行到中断点，以及从中断点恢复继续执行
"""

import logging
from typing import Any, Optional

from backend_fastapi.core.config import settings

from .checkpointer import get_checkpointer
from .graph import build_main_graph
from .llm_provider import LLMProviderService

logger = logging.getLogger(__name__)


class GraphRuntimeService:
    """
    LangGraph 运行时服务
    在依赖可用时执行真实 LangGraph，在依赖缺失时自动回退到本地启发式流程
    """

    _compiled_graph = None

    def __init__(self):
        """
        初始化运行时服务
        参数：
            无
        返回：
            None
        """
        self.llm_provider = LLMProviderService()

    def _build_runtime_metrics(
        self,
        runtime_mode: str,
        llm_metadata: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """
        构建运行时指标信息
        参数：
            runtime_mode (str): 当前运行模式
            llm_metadata (dict | None): LLM 运行元数据
        返回：
            dict: 运行时指标
        """
        llm_metadata = llm_metadata or self.llm_provider.get_runtime_metadata()
        return {
            "engine_type": str(getattr(settings, "AI_ENGINE_TYPE", "langgraph") or "langgraph").lower(),
            "runtime_mode": runtime_mode,
            "configured_provider": llm_metadata.get("configured_provider"),
            "resolved_provider": llm_metadata.get("resolved_provider"),
            "llm_mode": llm_metadata.get("llm_mode"),
            "fallback_reason": llm_metadata.get("fallback_reason"),
        }

    def _langgraph_available(self) -> bool:
        """
        检查 LangGraph 依赖是否可用
        参数：
            无
        返回：
            bool: 是否可用
        """
        try:
            import langgraph  # noqa: F401

            return True
        except ImportError:
            return False

    def _build_context_budget(self, structured_context: str) -> dict[str, Any]:
        """
        构建上下文预算信息
        参数：
            structured_context (str): 合并后的上下文文本
        返回：
            dict: 上下文预算信息
        """
        estimated_tokens = max(1, len(structured_context or "") // 4)
        model_limit = max(1, getattr(settings, "LLM_MAX_TOKENS", 8192))
        compress_threshold = getattr(settings, "CONTEXT_COMPRESS_THRESHOLD", 0.70)
        return {
            "estimated_tokens": estimated_tokens,
            "model_limit": model_limit,
            "hot_ratio": getattr(settings, "CONTEXT_BUDGET_HOT", 0.35),
            "warm_ratio": getattr(settings, "CONTEXT_BUDGET_WARM", 0.20),
            "cold_ratio": getattr(settings, "CONTEXT_BUDGET_COLD", 0.15),
            "reserve_ratio": getattr(settings, "CONTEXT_BUDGET_RESERVE", 0.30),
            "compress_needed": estimated_tokens >= int(model_limit * compress_threshold),
        }

    def _build_compact_memory(
        self,
        initial_state: dict[str, Any],
        extracted_test_points: Optional[list[dict[str, Any]]] = None,
        generated_cases: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        """
        构建压缩记忆摘要
        参数：
            initial_state (dict): 初始状态
            extracted_test_points (list[dict] | None): 提取出的测试点
            generated_cases (list[dict] | None): 生成出的用例
        返回：
            dict: 压缩记忆结果
        """
        extracted_test_points = extracted_test_points or []
        generated_cases = generated_cases or []
        summary_parts = [
            f"用户目标：{initial_state.get('user_message', '')[:120]}",
            f"测试点数量：{len(extracted_test_points)}",
            f"用例数量：{len(generated_cases)}",
        ]

        if extracted_test_points:
            summary_parts.append(
                "测试点摘要：" + "；".join(
                    point.get("name", "") for point in extracted_test_points[:3] if point.get("name")
                )
            )

        if generated_cases:
            summary_parts.append(
                "用例摘要：" + "；".join(
                    case.get("case_name", "") for case in generated_cases[:3] if case.get("case_name")
                )
            )

        return {
            "summary": "\n".join(part for part in summary_parts if part),
            "structured_context_length": len(initial_state.get("structured_context", "")),
        }

    def build_initial_state(
        self,
        session_id: int,
        thread_id: str,
        project_id: Optional[int],
        user_id: str,
        user_message: str,
        context_config: dict[str, Any],
        context_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        构建初始状态
        参数：
            session_id (int): 会话ID
            thread_id (str): 线程ID
            project_id (int | None): 项目ID
            user_id (str): 用户ID
            user_message (str): 用户输入
            context_config (dict): 上下文配置
            context_payload (dict): 已构建上下文
        返回：
            dict: 初始状态数据
        """
        structured_context = context_payload.get("structured_context", "")
        context_budget = self._build_context_budget(structured_context)
        return {
            "session_id": session_id,
            "thread_id": thread_id,
            "project_id": project_id,
            "user_id": user_id,
            "user_message": user_message,
            "context_config": context_config,
            "structured_context": structured_context,
            "requirement_context": context_payload.get("requirement_context", ""),
            "defect_context": context_payload.get("defect_context", ""),
            "testcase_context": context_payload.get("testcase_context", ""),
            "knowledge_context": context_payload.get("knowledge_context", ""),
            "attachment_context": context_payload.get("attachment_context", ""),
            "user_preference_context": context_payload.get("user_preference_context", ""),
            "rag_retrieved_docs": context_payload.get("rag_retrieved_docs", []),
            "extracted_test_points": [],
            "confirmed_test_points": [],
            "generated_cases": [],
            "quality_review": {},
            "automation_results": [],
            "context_budget": context_budget,
            "current_phase": "init",
            "retry_count": 0,
            "error_message": None,
            "warnings": [],
            "metrics": {
                "engine_type": str(getattr(settings, "AI_ENGINE_TYPE", "langgraph") or "langgraph").lower(),
            },
        }

    async def get_compiled_graph(self):
        """
        获取编译后的状态图
        参数：
            无
        返回：
            object: 编译后的状态图实例
        """
        if self.__class__._compiled_graph is None:
            graph = build_main_graph(self.llm_provider)
            checkpointer = await get_checkpointer()
            self.__class__._compiled_graph = graph.compile(checkpointer=checkpointer)
        return self.__class__._compiled_graph

    def _extract_interrupt_payload(self, result: Any) -> Optional[dict[str, Any]]:
        """
        从图执行结果中提取中断载荷
        参数：
            result (Any): 图执行返回结果
        返回：
            dict | None: 中断载荷
        """
        interrupts = None
        if isinstance(result, dict):
            interrupts = result.get("__interrupt__") or result.get("interrupts")
        elif isinstance(result, (list, tuple)):
            interrupts = result

        if not interrupts:
            return None

        first_interrupt = interrupts[0]
        if hasattr(first_interrupt, "value"):
            value = getattr(first_interrupt, "value")
            if isinstance(value, dict):
                return value
            return {"message": str(value), "test_points": []}

        if isinstance(first_interrupt, dict):
            if isinstance(first_interrupt.get("value"), dict):
                return first_interrupt["value"]
            return first_interrupt

        return {"message": str(first_interrupt), "test_points": []}

    def _run_without_langgraph(self, initial_state: dict[str, Any]) -> dict[str, Any]:
        """
        在未安装 LangGraph 时执行本地回退流程
        参数：
            initial_state (dict): 初始状态
        返回：
            dict: 运行结果
        """
        llm_metadata = self.llm_provider.get_runtime_metadata()
        runtime_mode = "local-direct" if llm_metadata.get("llm_mode") != "heuristic" else "heuristic-fallback"
        interrupt_message = "LangGraph 依赖未就绪，已使用本地直连流程生成测试点，请继续确认。"
        if llm_metadata.get("llm_mode") == "heuristic":
            interrupt_message = "LangGraph 依赖未就绪，且远程模型不可用，已使用本地启发式流程生成测试点，请继续确认。"

        extracted_test_points = self.llm_provider.build_test_points(
            user_message=initial_state.get("user_message", ""),
            context_payload={
                "structured_context": initial_state.get("structured_context", ""),
                "requirement_context": initial_state.get("requirement_context", ""),
                "defect_context": initial_state.get("defect_context", ""),
                "testcase_context": initial_state.get("testcase_context", ""),
                "knowledge_context": initial_state.get("knowledge_context", ""),
                "attachment_context": initial_state.get("attachment_context", ""),
                "user_preference_context": initial_state.get("user_preference_context", ""),
            },
        )
        interrupt_payload = {
            "action": "review_test_points",
            "test_points": extracted_test_points,
            "message": interrupt_message,
        }
        return {
            "thread_id": initial_state.get("thread_id"),
            "current_phase": "reviewing",
            "extracted_test_points": extracted_test_points,
            "interrupt_payload": interrupt_payload,
            "context_budget_json": initial_state.get("context_budget", {}),
            "compact_memory_json": self._build_compact_memory(initial_state, extracted_test_points=extracted_test_points),
            "model_name": llm_metadata.get("model_name") or "heuristic-fallback",
            "metrics": {
                **dict(initial_state.get("metrics") or {}),
                **self._build_runtime_metrics(runtime_mode, llm_metadata),
            },
        }

    def _resume_without_langgraph(
        self,
        thread_id: str,
        confirmed_points: list[dict[str, Any]],
        context_payload: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """
        在未安装 LangGraph 时执行本地恢复流程
        参数：
            thread_id (str): 线程ID
            confirmed_points (list[dict]): 确认后的测试点
            context_payload (dict | None): 上下文内容
        返回：
            dict: 恢复执行结果
        """
        llm_metadata = self.llm_provider.get_runtime_metadata()
        runtime_mode = "local-direct" if llm_metadata.get("llm_mode") != "heuristic" else "heuristic-fallback"
        generated_cases = self.llm_provider.build_generated_cases(
            confirmed_points=confirmed_points,
            context_payload=context_payload,
        )
        quality_review = self.llm_provider.build_quality_review(
            generated_cases=generated_cases,
            confirmed_points=confirmed_points,
        )
        initial_state = {
            "thread_id": thread_id,
            "user_message": "",
            "structured_context": (context_payload or {}).get("structured_context", ""),
        }
        return {
            "thread_id": thread_id,
            "current_phase": "completed",
            "generated_cases": generated_cases,
            "quality_review": quality_review,
            "automation_results": [],
            "context_budget_json": self._build_context_budget((context_payload or {}).get("structured_context", "")),
            "compact_memory_json": self._build_compact_memory(
                initial_state,
                generated_cases=generated_cases,
            ),
            "model_name": llm_metadata.get("model_name") or "heuristic-fallback",
            "warnings": [
                "当前结果由本地直连流程生成，未经过 LangGraph 编排。"
                if llm_metadata.get("llm_mode") != "heuristic"
                else "当前结果由本地启发式流程生成，建议人工进一步复核。"
            ],
            "metrics": self._build_runtime_metrics(runtime_mode, llm_metadata),
        }

    async def run_to_interrupt(
        self,
        session_id: int,
        thread_id: str,
        project_id: Optional[int],
        user_id: str,
        user_message: str,
        context_config: dict[str, Any],
        context_payload: dict[str, Any],
    ) -> dict[str, Any]:
        """
        运行图直到人工审核中断点
        参数：
            session_id (int): 会话ID
            thread_id (str): 线程ID
            project_id (int | None): 项目ID
            user_id (str): 用户ID
            user_message (str): 用户输入
            context_config (dict): 上下文配置
            context_payload (dict): 已构建上下文
        返回：
            dict: 中断前运行结果
        """
        initial_state = self.build_initial_state(
            session_id=session_id,
            thread_id=thread_id,
            project_id=project_id,
            user_id=user_id,
            user_message=user_message,
            context_config=context_config,
            context_payload=context_payload,
        )

        if not self._langgraph_available():
            logger.warning("未检测到 LangGraph 依赖，使用启发式流程执行到审核点")
            return self._run_without_langgraph(initial_state)

        try:
            graph = await self.get_compiled_graph()
            config = {"configurable": {"thread_id": thread_id}}
            result = await graph.ainvoke(initial_state, config=config)
            interrupt_payload = self._extract_interrupt_payload(result)
            if not interrupt_payload:
                raise ValueError("LangGraph 未返回人工审核中断载荷")

            extracted_test_points = interrupt_payload.get("test_points", [])
            llm_metadata = self.llm_provider.get_runtime_metadata()
            return {
                "thread_id": thread_id,
                "current_phase": "reviewing",
                "extracted_test_points": extracted_test_points,
                "interrupt_payload": interrupt_payload,
                "context_budget_json": initial_state.get("context_budget", {}),
                "compact_memory_json": self._build_compact_memory(initial_state, extracted_test_points=extracted_test_points),
                "model_name": llm_metadata.get("model_name") or "heuristic-fallback",
                "metrics": {
                    **dict(initial_state.get("metrics") or {}),
                    **self._build_runtime_metrics("langgraph", llm_metadata),
                },
            }
        except Exception as exc:
            logger.warning("LangGraph 执行到中断点失败，自动回退启发式流程：%s", exc)
            return self._run_without_langgraph(initial_state)

    async def resume_from_interrupt(
        self,
        thread_id: str,
        confirmed_points: list[dict[str, Any]],
        context_payload: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        """
        从中断点恢复执行
        参数：
            thread_id (str): 线程ID
            confirmed_points (list[dict]): 确认后的测试点
            context_payload (dict | None): 已构建上下文，用于回退流程
        返回：
            dict: 恢复执行结果
        """
        if not self._langgraph_available():
            logger.warning("未检测到 LangGraph 依赖，使用启发式流程继续生成用例")
            return self._resume_without_langgraph(thread_id, confirmed_points, context_payload)

        try:
            from langgraph.types import Command

            graph = await self.get_compiled_graph()
            config = {"configurable": {"thread_id": thread_id}}
            result = await graph.ainvoke(Command(resume=confirmed_points), config=config)
            if not isinstance(result, dict):
                raise ValueError("LangGraph 恢复执行未返回有效状态")

            generated_cases = result.get("generated_cases", [])
            quality_review = result.get("quality_review", {})
            llm_metadata = self.llm_provider.get_runtime_metadata()
            return {
                "thread_id": thread_id,
                "current_phase": result.get("current_phase", "completed"),
                "generated_cases": generated_cases,
                "quality_review": quality_review,
                "automation_results": result.get("automation_results", []),
                "context_budget_json": result.get("context_budget", {}),
                "compact_memory_json": self._build_compact_memory(
                    {
                        "thread_id": thread_id,
                        "user_message": "",
                        "structured_context": (context_payload or {}).get("structured_context", ""),
                    },
                    generated_cases=generated_cases,
                ),
                "model_name": llm_metadata.get("model_name") or "heuristic-fallback",
                "warnings": result.get("warnings", []),
                "metrics": self._build_runtime_metrics("langgraph", llm_metadata),
            }
        except Exception as exc:
            logger.warning("LangGraph 恢复执行失败，自动回退启发式流程：%s", exc)
            return self._resume_without_langgraph(thread_id, confirmed_points, context_payload)

    def build_chat_response(self, user_message: str, context_payload: Optional[dict[str, Any]] = None) -> str:
        """
        生成通用对话响应
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            str: 响应文本
        """
        return self.llm_provider.build_chat_response(user_message, context_payload)
