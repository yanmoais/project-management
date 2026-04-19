# -*- coding: utf-8 -*-
"""
AI 测试用例生成平台 — LangGraph 状态定义
定义主状态图在中断前后流转时使用的状态结构
"""

from typing import Any, Optional, TypedDict


class TestCaseMainState(TypedDict):
    """
    主状态图状态定义
    参数：
        session_id (int): 会话主键
        thread_id (str): LangGraph 线程标识
        project_id (int | None): 项目ID
        user_id (str): 用户标识
        user_message (str): 用户输入的测试需求描述
        context_config (dict): 上下文配置
        structured_context (str): 合并后的结构化上下文文本
        requirement_context (str): 需求上下文文本
        defect_context (str): 缺陷上下文文本
        testcase_context (str): 历史用例上下文文本
        knowledge_context (str): 知识库检索摘要
        attachment_context (str): 附件解析内容
        user_preference_context (str): 用户偏好摘要
        rag_retrieved_docs (list[str]): 检索到的文档标识
        extracted_test_points (list[dict]): 提取出的测试点列表
        confirmed_test_points (list[dict]): 用户确认后的测试点列表
        generated_cases (list[dict]): 生成出的测试用例列表
        quality_review (dict): 质量评审结果
        automation_results (list[dict]): 自动化执行结果
        context_budget (dict): 上下文预算信息
        current_phase (str): 当前阶段标识
        retry_count (int): 当前重试次数
        error_message (str | None): 错误信息
        warnings (list[str]): 警告信息
        metrics (dict): 执行指标
    返回：
        TypedDict: LangGraph 主状态对象
    """

    session_id: int
    thread_id: str
    project_id: Optional[int]
    user_id: str
    user_message: str

    context_config: dict[str, Any]
    structured_context: str
    requirement_context: str
    defect_context: str
    testcase_context: str
    knowledge_context: str
    attachment_context: str
    user_preference_context: str
    rag_retrieved_docs: list[str]

    extracted_test_points: list[dict[str, Any]]
    confirmed_test_points: list[dict[str, Any]]
    generated_cases: list[dict[str, Any]]
    quality_review: dict[str, Any]
    automation_results: list[dict[str, Any]]
    context_budget: dict[str, Any]

    current_phase: str
    retry_count: int
    error_message: Optional[str]
    warnings: list[str]
    metrics: dict[str, Any]
