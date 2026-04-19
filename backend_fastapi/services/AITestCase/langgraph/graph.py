# -*- coding: utf-8 -*-
"""
AI 测试用例生成平台 — 主状态图
构建 LangGraph 主流程图，并在人工审核节点中断等待恢复
"""

from typing import Literal

from .llm_provider import LLMProviderService
from .state import TestCaseMainState


def build_main_graph(llm_provider_service: LLMProviderService):
    """
    构建主状态图
    参数：
        llm_provider_service (LLMProviderService): LLM 抽象服务实例
    返回：
        StateGraph: 未编译状态图
    """
    from langgraph.graph import END, START, StateGraph
    from langgraph.types import interrupt

    def _merge_metrics(state: TestCaseMainState, extra_metrics: dict) -> dict:
        """
        合并执行指标
        参数：
            state (TestCaseMainState): 当前状态
            extra_metrics (dict): 增量指标
        返回：
            dict: 合并后的指标字典
        """
        metrics = dict(state.get("metrics") or {})
        metrics.update(extra_metrics)
        return metrics

    def route_after_extract(state: TestCaseMainState) -> Literal["human_review", "error_handler"]:
        """
        测试点提取后的路由
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            str: 下一个节点名称
        """
        if state.get("error_message"):
            return "error_handler"
        if not state.get("extracted_test_points"):
            return "error_handler"
        return "human_review"

    def route_after_quality(
        state: TestCaseMainState,
    ) -> Literal["format_output", "generate_cases", "format_output_with_warning", "error_handler"]:
        """
        质量评审后的路由
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            str: 下一个节点名称
        """
        if state.get("error_message"):
            return "error_handler"

        review = state.get("quality_review", {})
        score = review.get("score", 0)
        retry_count = state.get("retry_count", 0)

        if score >= 85:
            return "format_output"
        if retry_count < 2 and state.get("generated_cases"):
            return "generate_cases"
        return "format_output_with_warning"

    async def context_prepare_node(state: TestCaseMainState) -> dict:
        """
        上下文准备节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 阶段更新结果
        """
        structured_context = state.get("structured_context", "")
        return {
            "current_phase": "context_preparing",
            "metrics": _merge_metrics(state, {
                "structured_context_length": len(structured_context),
            }),
        }

    async def rag_retrieve_node(state: TestCaseMainState) -> dict:
        """
        RAG 检索节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 阶段更新结果
        """
        retrieved_docs: list[str] = list(state.get("rag_retrieved_docs", []) or [])
        if not retrieved_docs:
            for key, label in (
                ("requirement_context", "requirement"),
                ("defect_context", "defect"),
                ("testcase_context", "testcase"),
                ("knowledge_context", "knowledge"),
                ("attachment_context", "attachment"),
            ):
                if state.get(key):
                    retrieved_docs.append(label)

        return {
            "current_phase": "rag_retrieving",
            "rag_retrieved_docs": retrieved_docs,
            "metrics": _merge_metrics(state, {
                "retrieved_doc_count": len(retrieved_docs),
                "knowledge_context_length": len(state.get("knowledge_context", "") or ""),
            }),
        }

    async def extract_test_points_node(state: TestCaseMainState) -> dict:
        """
        测试点提取节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 提取结果
        """
        context_payload = {
            "structured_context": state.get("structured_context", ""),
            "requirement_context": state.get("requirement_context", ""),
            "defect_context": state.get("defect_context", ""),
            "testcase_context": state.get("testcase_context", ""),
            "knowledge_context": state.get("knowledge_context", ""),
            "attachment_context": state.get("attachment_context", ""),
            "user_preference_context": state.get("user_preference_context", ""),
        }
        extracted_test_points = llm_provider_service.build_test_points(
            user_message=state.get("user_message", ""),
            context_payload=context_payload,
        )
        return {
            "current_phase": "extracting",
            "extracted_test_points": extracted_test_points,
            "metrics": _merge_metrics(state, {
                "extracted_test_point_count": len(extracted_test_points),
            }),
        }

    async def human_review_node(state: TestCaseMainState) -> dict:
        """
        人工审核节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 恢复后写回的确认结果
        """
        confirmed = interrupt({
            "action": "review_test_points",
            "test_points": state.get("extracted_test_points", []),
            "message": "请审核以下测试点，确认后继续生成用例。",
        })
        return {
            "current_phase": "confirmed",
            "confirmed_test_points": confirmed,
        }

    async def generate_cases_node(state: TestCaseMainState) -> dict:
        """
        用例生成节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 生成结果
        """
        retry_count = state.get("retry_count", 0)
        context_payload = {
            "structured_context": state.get("structured_context", ""),
            "requirement_context": state.get("requirement_context", ""),
            "defect_context": state.get("defect_context", ""),
            "testcase_context": state.get("testcase_context", ""),
            "knowledge_context": state.get("knowledge_context", ""),
            "attachment_context": state.get("attachment_context", ""),
            "user_preference_context": state.get("user_preference_context", ""),
        }
        generated_cases = llm_provider_service.build_generated_cases(
            confirmed_points=state.get("confirmed_test_points", []),
            context_payload=context_payload,
        )
        return {
            "current_phase": "generating",
            "generated_cases": generated_cases,
            "retry_count": retry_count + 1,
            "metrics": _merge_metrics(state, {
                "generated_case_count": len(generated_cases),
            }),
        }

    async def quality_review_node(state: TestCaseMainState) -> dict:
        """
        质量评审节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 评审结果
        """
        quality_review = llm_provider_service.build_quality_review(
            generated_cases=state.get("generated_cases", []),
            confirmed_points=state.get("confirmed_test_points", []),
        )
        return {
            "current_phase": "quality_reviewing",
            "quality_review": quality_review,
            "metrics": _merge_metrics(state, {
                "quality_score": quality_review.get("score", 0),
            }),
        }

    async def format_output_node(state: TestCaseMainState) -> dict:
        """
        正常输出整理节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 整理后的输出结果
        """
        return {
            "current_phase": "output_formatting",
        }

    async def format_output_with_warning_node(state: TestCaseMainState) -> dict:
        """
        带告警的输出整理节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 整理后的输出结果
        """
        warnings = list(state.get("warnings") or [])
        warnings.append("当前质量评分未达到目标阈值，建议人工补充复核。")
        return {
            "current_phase": "output_formatting",
            "warnings": warnings,
        }

    async def persist_results_node(state: TestCaseMainState) -> dict:
        """
        结果持久化节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 最终状态
        """
        return {
            "current_phase": "completed",
        }

    async def error_handler_node(state: TestCaseMainState) -> dict:
        """
        错误处理节点
        参数：
            state (TestCaseMainState): 当前状态
        返回：
            dict: 错误状态
        """
        warnings = list(state.get("warnings") or [])
        if state.get("error_message"):
            warnings.append(state.get("error_message"))
        return {
            "current_phase": "failed",
            "warnings": warnings,
        }

    graph = StateGraph(TestCaseMainState)
    graph.add_node("context_prepare", context_prepare_node)
    graph.add_node("rag_retrieve", rag_retrieve_node)
    graph.add_node("extract_test_points", extract_test_points_node)
    graph.add_node("human_review", human_review_node)
    graph.add_node("generate_cases", generate_cases_node)
    graph.add_node("quality_review", quality_review_node)
    graph.add_node("format_output", format_output_node)
    graph.add_node("format_output_with_warning", format_output_with_warning_node)
    graph.add_node("persist_results", persist_results_node)
    graph.add_node("error_handler", error_handler_node)

    graph.add_edge(START, "context_prepare")
    graph.add_edge("context_prepare", "rag_retrieve")
    graph.add_edge("rag_retrieve", "extract_test_points")
    graph.add_conditional_edges("extract_test_points", route_after_extract)
    graph.add_edge("human_review", "generate_cases")
    graph.add_edge("generate_cases", "quality_review")
    graph.add_conditional_edges("quality_review", route_after_quality)
    graph.add_edge("format_output", "persist_results")
    graph.add_edge("format_output_with_warning", "persist_results")
    graph.add_edge("persist_results", END)
    graph.add_edge("error_handler", END)
    return graph
