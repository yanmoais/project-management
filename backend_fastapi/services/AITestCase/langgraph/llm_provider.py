# -*- coding: utf-8 -*-
"""
LLM 提供商抽象层
支持 Ofox OpenAI 兼容协议和 Gemini 原生协议，并在配置或调用异常时自动回退到启发式实现
"""

import json
import logging
import re
from typing import Any, Optional

import requests

from backend_fastapi.core.config import settings

logger = logging.getLogger(__name__)


class LLMProviderService:
    """
    LLM 提供商服务
    封装测试点提取、用例生成和自由问答的统一入口，并提供远程模型优先、启发式回退能力
    """

    def _normalize_text(self, value: str) -> str:
        """
        归一化文本内容
        参数：
            value (str): 原始文本
        返回：
            str: 去除多余空白后的文本
        """
        return re.sub(r"\s+", " ", (value or "").strip())

    def _get_provider(self) -> str:
        """
        获取当前配置的 LLM 提供商
        参数：
            无
        返回：
            str: 归一化后的提供商名称
        """
        return self._normalize_text(getattr(settings, "LLM_PROVIDER", "")).lower()

    def _get_model_name(self) -> str:
        """
        获取当前模型名称
        参数：
            无
        返回：
            str: 模型名称
        """
        model_name = self._normalize_text(getattr(settings, "LLM_MODEL_NAME", ""))
        if model_name:
            return model_name
        if self._get_provider() == "gemini":
            return "gemini-2.5-flash"
        if self._get_provider() in {"ofox", "openai", "openai-compatible"}:
            return "openai/gpt-5.4-nano"
        return "heuristic-fallback"

    def _get_api_base(self) -> str:
        """
        获取当前模型服务基地址
        参数：
            无
        返回：
            str: 接口基地址
        """
        api_base = self._normalize_text(getattr(settings, "LLM_API_BASE", ""))
        if api_base:
            return api_base.rstrip("/")
        if self._get_provider() in {"ofox", "openai", "openai-compatible"}:
            return "https://api.ofox.ai/v1"
        return ""

    def _get_request_timeout(self) -> int:
        """
        获取请求超时时间
        参数：
            无
        返回：
            int: 超时秒数
        """
        try:
            timeout = int(getattr(settings, "LLM_REQUEST_TIMEOUT", 60) or 60)
        except (TypeError, ValueError):
            timeout = 60
        return max(10, min(timeout, 180))

    def _get_provider_routing(self) -> str:
        """
        获取供应商路由策略
        参数：
            无
        返回：
            str: 路由策略
        """
        return self._normalize_text(getattr(settings, "LLM_PROVIDER_ROUTING", ""))

    def _get_fallback_models(self) -> list[str]:
        """
        获取供应商故障回退模型列表
        参数：
            无
        返回：
            list[str]: 回退模型列表
        """
        raw_value = self._normalize_text(getattr(settings, "LLM_FALLBACK_MODELS", ""))
        if not raw_value:
            return []
        return [item.strip() for item in raw_value.split(",") if item.strip()]

    def _get_temperature(self) -> float:
        """
        获取采样温度
        参数：
            无
        返回：
            float: 温度值
        """
        try:
            return float(getattr(settings, "LLM_TEMPERATURE", 0.3) or 0.3)
        except (TypeError, ValueError):
            return 0.3

    def _get_max_tokens(self) -> int:
        """
        获取最大输出 Token 数
        参数：
            无
        返回：
            int: 最大输出 Token 数
        """
        try:
            max_tokens = int(getattr(settings, "LLM_MAX_TOKENS", 8192) or 8192)
        except (TypeError, ValueError):
            max_tokens = 8192
        return max(512, min(max_tokens, 8192))

    def get_runtime_metadata(self) -> dict[str, Optional[str]]:
        """
        获取当前 LLM 的实际运行元数据
        参数：
            无
        返回：
            dict: 包含配置提供商、实际提供商、模型名和回退原因
        """
        provider = self._get_provider()
        if provider in {"ofox", "openai", "openai-compatible"}:
            api_key = self._normalize_text(getattr(settings, "LLM_API_KEY", ""))
            if not api_key:
                return {
                    "configured_provider": provider,
                    "resolved_provider": "heuristic",
                    "model_name": "heuristic-fallback",
                    "llm_mode": "heuristic",
                    "fallback_reason": "missing_api_key",
                }
            return {
                "configured_provider": provider,
                "resolved_provider": "ofox",
                "model_name": self._get_model_name(),
                "llm_mode": "ofox-openai",
                "fallback_reason": None,
            }

        if provider == "gemini":
            api_key = self._normalize_text(getattr(settings, "LLM_API_KEY", ""))
            if not api_key:
                return {
                    "configured_provider": "gemini",
                    "resolved_provider": "heuristic",
                    "model_name": "heuristic-fallback",
                    "llm_mode": "heuristic",
                    "fallback_reason": "missing_api_key",
                }

            try:
                from google import genai  # noqa: F401
            except ImportError:
                return {
                    "configured_provider": "gemini",
                    "resolved_provider": "heuristic",
                    "model_name": "heuristic-fallback",
                    "llm_mode": "heuristic",
                    "fallback_reason": "missing_dependency",
                }

            return {
                "configured_provider": "gemini",
                "resolved_provider": "gemini",
                "model_name": self._get_model_name(),
                "llm_mode": "gemini",
                "fallback_reason": None,
            }

        return {
            "configured_provider": provider or "unknown",
            "resolved_provider": "heuristic",
            "model_name": "heuristic-fallback",
            "llm_mode": "heuristic",
            "fallback_reason": "unsupported_provider" if provider else "missing_provider",
        }

    def _log_provider_fallback(self, fallback_reason: Optional[str]) -> None:
        """
        记录远程模型回退原因
        参数：
            fallback_reason (str | None): 回退原因
        返回：
            None
        """
        if fallback_reason == "missing_api_key":
            logger.warning("未配置 LLM_API_KEY，自动回退启发式实现")
            return
        if fallback_reason == "missing_dependency":
            logger.warning("缺少远程模型依赖，已回退到启发式实现")
            return
        if fallback_reason == "unsupported_provider":
            logger.warning("当前 LLM_PROVIDER 未接入实际客户端，自动回退启发式实现")
            return
        if fallback_reason == "missing_provider":
            logger.warning("未配置 LLM_PROVIDER，自动回退启发式实现")

    def _extract_focus_segments(self, user_message: str, context_payload: Optional[dict[str, Any]]) -> list[str]:
        """
        提取待分析的焦点片段
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            list[str]: 去重后的焦点片段列表
        """
        raw_sections = [user_message or ""]
        structured_context = (context_payload or {}).get("structured_context", "")
        if len(self._normalize_text(user_message)) < 12 and structured_context:
            raw_sections.append(structured_context[:1200])

        segments: list[str] = []
        for section in raw_sections:
            for item in re.split(r"[\n；;。！？]+", section):
                normalized = self._normalize_text(item)
                if len(normalized) >= 4:
                    segments.append(normalized)

        unique_segments: list[str] = []
        seen: set[str] = set()
        for segment in segments:
            if segment in seen:
                continue
            seen.add(segment)
            unique_segments.append(segment)

        return unique_segments[:5]

    def _guess_category(self, text: str) -> str:
        """
        预测测试点分类
        参数：
            text (str): 测试点文本
        返回：
            str: 分类名称
        """
        normalized = self._normalize_text(text)
        if re.search(r"接口|api|请求|响应|状态码|返回", normalized, re.IGNORECASE):
            return "接口测试"
        if re.search(r"边界|最大|最小|长度|为空|空值", normalized):
            return "边界测试"
        if re.search(r"异常|失败|报错|错误|拒绝|无权限", normalized):
            return "异常测试"
        if re.search(r"流程|审批|提交|发布|流转|关闭", normalized):
            return "业务流程测试"
        return "功能测试"

    def _guess_priority(self, text: str) -> str:
        """
        预测测试点优先级
        参数：
            text (str): 测试点文本
        返回：
            str: 优先级
        """
        normalized = self._normalize_text(text)
        if re.search(r"登录|支付|权限|发布|核心|删除|创建", normalized):
            return "P0"
        if re.search(r"导出|导入|查询|筛选|编辑", normalized):
            return "P1"
        return "P2"

    def _build_scenarios(self, text: str) -> list[str]:
        """
        生成测试场景描述
        参数：
            text (str): 测试点文本
        返回：
            list[str]: 场景列表
        """
        normalized = self._normalize_text(text)
        return [
            f"验证“{normalized}”的正常处理流程",
            f"验证“{normalized}”在异常输入下的提示与兜底逻辑",
            f"验证“{normalized}”相关数据是否正确落库或正确返回",
        ]

    def _build_context_excerpt(self, context_payload: Optional[dict[str, Any]], limit: int = 3200) -> str:
        """
        构建用于提示词的上下文摘要
        参数：
            context_payload (dict | None): 上下文内容
            limit (int): 最大摘要长度
        返回：
            str: 截断后的上下文摘要
        """
        context_payload = context_payload or {}
        pieces: list[str] = []
        for key, label in (
            ("structured_context", "综合上下文"),
            ("knowledge_context", "知识库检索摘要"),
            ("user_preference_context", "用户偏好摘要"),
            ("requirement_context", "需求上下文"),
            ("defect_context", "缺陷上下文"),
            ("testcase_context", "历史用例上下文"),
            ("attachment_context", "附件上下文"),
        ):
            text = self._normalize_text(str(context_payload.get(key, "")))
            if text:
                pieces.append(f"{label}：{text[:1000]}")

        merged = "\n".join(pieces)
        return merged[:limit] if merged else "无可用上下文"

    def _build_module_name(self, context_payload: Optional[dict[str, Any]]) -> str:
        """
        生成默认模块名称
        参数：
            context_payload (dict | None): 上下文内容
        返回：
            str: 模块名称
        """
        structured_context = self._normalize_text((context_payload or {}).get("structured_context", ""))
        if structured_context:
            return structured_context[:20]
        return "AI测试用例生成"

    def _get_gemini_client(self) -> Optional[Any]:
        """
        获取 Gemini 客户端实例
        参数：
            无
        返回：
            object | None: Gemini 客户端实例，无法使用时返回空
        """
        if self._get_provider() != "gemini":
            return None

        runtime_metadata = self.get_runtime_metadata()
        if runtime_metadata.get("llm_mode") != "gemini":
            self._log_provider_fallback(runtime_metadata.get("fallback_reason"))
            return None

        try:
            from google import genai
            return genai.Client(api_key=self._normalize_text(getattr(settings, "LLM_API_KEY", "")))
        except Exception as exc:
            logger.warning("Gemini 客户端初始化失败，自动回退启发式实现：%s", exc)
            return None

    def _extract_chat_completion_text(self, response_payload: dict[str, Any]) -> str:
        """
        从 OpenAI 兼容响应中提取文本内容
        参数：
            response_payload (dict): 接口响应对象
        返回：
            str: 提取出的文本
        """
        choices = response_payload.get("choices") or []
        if not choices:
            return ""
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, str):
            return self._normalize_text(content)
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict) and item.get("type") == "text":
                    parts.append(self._normalize_text(str(item.get("text", ""))))
            return "\n".join(part for part in parts if part).strip()
        return ""

    def _call_ofox_chat_completion(self, prompt: str, response_mime_type: Optional[str] = None) -> Optional[str]:
        """
        调用 Ofox OpenAI 兼容对话补全接口
        参数：
            prompt (str): 提示词
            response_mime_type (str | None): 期望返回类型
        返回：
            str | None: 响应文本，失败时返回空
        """
        runtime_metadata = self.get_runtime_metadata()
        if runtime_metadata.get("llm_mode") != "ofox-openai":
            self._log_provider_fallback(runtime_metadata.get("fallback_reason"))
            return None

        api_base = self._get_api_base()
        if not api_base:
            logger.warning("Ofox 未配置 LLM_API_BASE，自动回退启发式实现")
            return None

        payload: dict[str, Any] = {
            "model": self._get_model_name(),
            "messages": [{"role": "user", "content": prompt}],
            "temperature": self._get_temperature(),
            "max_tokens": self._get_max_tokens(),
        }
        if response_mime_type == "application/json":
            payload["response_format"] = {"type": "json_object"}

        provider_config: dict[str, Any] = {}
        routing = self._get_provider_routing()
        if routing:
            provider_config["routing"] = routing
        fallback_models = self._get_fallback_models()
        if fallback_models:
            provider_config["fallback"] = fallback_models
        if provider_config:
            payload["provider"] = provider_config

        try:
            response = requests.post(
                url=f"{api_base}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._normalize_text(getattr(settings, 'LLM_API_KEY', ''))}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self._get_request_timeout(),
            )
            response.raise_for_status()
            text = self._extract_chat_completion_text(response.json())
            if not text:
                raise ValueError("Ofox 未返回有效文本")
            return text
        except Exception as exc:
            logger.warning("Ofox 对话补全调用失败，自动回退启发式实现：%s", exc)
            return None

    def _build_gemini_config(self, response_mime_type: Optional[str] = None) -> Any:
        """
        构建 Gemini 生成配置
        参数：
            response_mime_type (str | None): 期望返回的响应类型
        返回：
            Any: 生成配置对象
        """
        config_kwargs: dict[str, Any] = {
            "temperature": self._get_temperature(),
            "max_output_tokens": self._get_max_tokens(),
        }
        if response_mime_type:
            config_kwargs["response_mime_type"] = response_mime_type

        try:
            from google.genai import types

            return types.GenerateContentConfig(**config_kwargs)
        except Exception:
            return config_kwargs

    def _extract_gemini_text(self, response: Any) -> str:
        """
        从 Gemini 响应中提取文本内容
        参数：
            response (Any): Gemini 原始响应对象
        返回：
            str: 提取出的文本内容
        """
        direct_text = self._normalize_text(str(getattr(response, "text", "")))
        if direct_text:
            return direct_text

        text_parts: list[str] = []
        for candidate in getattr(response, "candidates", []) or []:
            content = getattr(candidate, "content", None)
            for part in getattr(content, "parts", []) or []:
                part_text = self._normalize_text(str(getattr(part, "text", "")))
                if part_text:
                    text_parts.append(part_text)

        return "\n".join(text_parts).strip()

    def _call_gemini(self, prompt: str, response_mime_type: Optional[str] = None) -> Optional[str]:
        """
        调用 Gemini 生成内容
        参数：
            prompt (str): 提示词
            response_mime_type (str | None): 期望返回的响应类型
        返回：
            str | None: 返回文本，失败时返回空
        """
        client = self._get_gemini_client()
        if client is None:
            return None

        try:
            response = client.models.generate_content(
                model=self._get_model_name(),
                contents=prompt,
                config=self._build_gemini_config(response_mime_type=response_mime_type),
            )
            text = self._extract_gemini_text(response)
            if not text:
                raise ValueError("Gemini 未返回有效文本")
            return text
        except Exception as exc:
            logger.warning("Gemini 调用失败，自动回退启发式实现：%s", exc)
            return None

    def _call_remote_llm(self, prompt: str, response_mime_type: Optional[str] = None) -> Optional[str]:
        """
        调用当前配置的远程模型
        参数：
            prompt (str): 提示词
            response_mime_type (str | None): 期望响应类型
        返回：
            str | None: 响应文本，失败时返回空
        """
        provider = self._get_provider()
        if provider == "gemini":
            return self._call_gemini(prompt, response_mime_type=response_mime_type)
        if provider in {"ofox", "openai", "openai-compatible"}:
            return self._call_ofox_chat_completion(prompt, response_mime_type=response_mime_type)
        self._log_provider_fallback(self.get_runtime_metadata().get("fallback_reason"))
        return None

    def _parse_json_text(self, text: str) -> Optional[Any]:
        """
        解析远程模型返回的 JSON 文本
        参数：
            text (str): 原始响应文本
        返回：
            Any | None: 解析后的 JSON 对象，失败时返回空
        """
        cleaned = (text or "").strip()
        if not cleaned:
            return None

        if cleaned.startswith("```"):
            cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)
            cleaned = re.sub(r"\s*```$", "", cleaned)

        start_index = cleaned.find("{")
        end_index = cleaned.rfind("}")
        if start_index != -1 and end_index != -1 and start_index < end_index:
            cleaned = cleaned[start_index:end_index + 1]

        try:
            return json.loads(cleaned)
        except json.JSONDecodeError as exc:
            logger.warning("远程模型返回的 JSON 无法解析，自动回退启发式实现：%s", exc)
            return None

    def _normalize_priority_value(self, value: Any, fallback_text: str) -> str:
        """
        归一化优先级字段
        参数：
            value (Any): 原始优先级值
            fallback_text (str): 回退判断文本
        返回：
            str: 归一化后的优先级
        """
        priority = self._normalize_text(str(value)).upper()
        if priority in {"P0", "P1", "P2"}:
            return priority
        return self._guess_priority(fallback_text)

    def _normalize_scenarios(self, scenarios: Any, fallback_text: str) -> list[str]:
        """
        归一化场景列表
        参数：
            scenarios (Any): 原始场景列表
            fallback_text (str): 回退文本
        返回：
            list[str]: 归一化后的场景列表
        """
        if not isinstance(scenarios, list):
            return self._build_scenarios(fallback_text)

        normalized_scenarios = [
            self._normalize_text(str(item))
            for item in scenarios
            if self._normalize_text(str(item))
        ]
        if len(normalized_scenarios) < 2:
            return self._build_scenarios(fallback_text)
        return normalized_scenarios[:5]

    def _normalize_test_points_payload(self, payload: Any) -> list[dict[str, Any]]:
        """
        归一化 Gemini 返回的测试点结构
        参数：
            payload (Any): Gemini 返回的 JSON 对象
        返回：
            list[dict]: 可直接落库的测试点列表
        """
        raw_points = payload.get("test_points", []) if isinstance(payload, dict) else []
        if not isinstance(raw_points, list):
            return []

        normalized_points: list[dict[str, Any]] = []
        seen_names: set[str] = set()
        for index, item in enumerate(raw_points, start=1):
            if not isinstance(item, dict):
                continue

            name = self._normalize_text(str(item.get("name", "")))
            if not name or name in seen_names:
                continue

            point_code = self._normalize_text(str(item.get("point_code") or item.get("id") or f"TP-{index:03d}"))
            if not point_code:
                point_code = f"TP-{index:03d}"

            category = self._normalize_text(str(item.get("category", ""))) or self._guess_category(name)
            description = self._normalize_text(str(item.get("description", ""))) or (
                f"围绕“{name[:60]}”覆盖正常流程、异常处理与关键校验点。"
            )
            source = self._normalize_text(str(item.get("source", ""))) or (
                f"LangGraph 远程模型生成（{self._get_model_name()}）"
            )

            normalized_points.append({
                "id": point_code,
                "point_code": point_code,
                "category": category,
                "name": name[:80],
                "description": description,
                "source": source,
                "priority": self._normalize_priority_value(item.get("priority"), name),
                "scenarios": self._normalize_scenarios(item.get("scenarios"), name),
                "is_manual": 0,
            })
            seen_names.add(name)

        return normalized_points

    def _build_test_points_prompt(self, user_message: str, context_payload: Optional[dict[str, Any]]) -> str:
        """
        构建测试点提取提示词
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            str: Gemini 提示词
        """
        context_excerpt = self._build_context_excerpt(context_payload)
        return f"""
你是项目管理平台的测试分析助手，请基于用户需求和上下文提取高价值测试点。

输出要求：
1. 仅输出 JSON，不要输出 Markdown、解释或多余文字。
2. 顶层结构必须为 {{"test_points": [...]}}。
3. 每个测试点必须包含字段：point_code、category、name、description、priority、scenarios、is_manual。
4. point_code 使用 TP-001 递增格式。
5. category 仅可使用：功能测试、接口测试、边界测试、异常测试、业务流程测试。
6. priority 仅可使用：P0、P1、P2。
7. scenarios 提供 2 到 3 条中文场景描述。
8. is_manual 固定输出 0。
9. 测试点数量控制在 3 到 5 条，优先覆盖主流程、边界、异常和权限相关校验。

用户输入：
{self._normalize_text(user_message) or '未提供明确用户输入'}

上下文摘要：
{context_excerpt}

JSON 模板：
{{
  "test_points": [
    {{
      "point_code": "TP-001",
      "category": "功能测试",
      "name": "示例测试点",
      "description": "说明该测试点需要覆盖的核心校验内容。",
      "priority": "P1",
      "scenarios": ["场景一", "场景二", "场景三"],
      "is_manual": 0
    }}
  ]
}}
""".strip()

    def _build_test_points_by_gemini(
        self,
        user_message: str,
        context_payload: Optional[dict[str, Any]] = None,
    ) -> Optional[list[dict[str, Any]]]:
        """
        使用 Gemini 生成测试点列表
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            list[dict] | None: 成功时返回测试点列表，失败时返回空
        """
        prompt = self._build_test_points_prompt(user_message, context_payload)
        response_text = self._call_remote_llm(prompt, response_mime_type="application/json")
        if not response_text:
            return None

        payload = self._parse_json_text(response_text)
        if payload is None:
            return None

        normalized_points = self._normalize_test_points_payload(payload)
        return normalized_points or None

    def _build_test_points_by_heuristic(
        self,
        user_message: str,
        context_payload: Optional[dict[str, Any]] = None,
    ) -> list[dict[str, Any]]:
        """
        使用启发式规则生成测试点列表
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            list[dict]: 测试点列表
        """
        focus_segments = self._extract_focus_segments(user_message, context_payload)
        if not focus_segments:
            focus_segments = ["根据当前上下文验证主要业务流程与异常分支"]

        test_points: list[dict[str, Any]] = []
        for index, segment in enumerate(focus_segments, start=1):
            point_code = f"TP-{index:03d}"
            category = self._guess_category(segment)
            priority = self._guess_priority(segment)
            test_points.append({
                "id": point_code,
                "point_code": point_code,
                "category": category,
                "name": segment[:80],
                "description": f"围绕“{segment[:60]}”覆盖正常流程、异常处理与关键校验点。",
                "source": "LangGraph 启发式提取",
                "priority": priority,
                "scenarios": self._build_scenarios(segment),
                "is_manual": 0,
            })

        return test_points

    def build_test_points(self, user_message: str, context_payload: Optional[dict[str, Any]] = None) -> list[dict[str, Any]]:
        """
        生成测试点列表
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            list[dict]: 测试点列表
        """
        gemini_points = self._build_test_points_by_gemini(user_message=user_message, context_payload=context_payload)
        if gemini_points:
            return gemini_points
        return self._build_test_points_by_heuristic(user_message=user_message, context_payload=context_payload)

    def _build_case_steps(self, point: dict[str, Any]) -> list[dict[str, Any]]:
        """
        生成单个测试点的步骤列表
        参数：
            point (dict): 测试点数据
        返回：
            list[dict]: 步骤列表
        """
        category = point.get("category", "功能测试")
        name = self._normalize_text(point.get("name", "关键场景"))

        first_action = "进入相关页面并准备测试数据"
        first_expected = "页面或接口前置条件准备完成"
        if category == "接口测试":
            first_action = "准备接口请求参数并确认鉴权信息"
            first_expected = "请求参数与鉴权信息准备正确"

        return [
            {
                "step_no": 1,
                "action": first_action,
                "expected": first_expected,
            },
            {
                "step_no": 2,
                "action": f"执行与“{name}”相关的核心操作",
                "expected": f"系统按预期处理“{name}”操作，不出现异常中断。",
            },
            {
                "step_no": 3,
                "action": "检查界面反馈、返回结果或数据库变更",
                "expected": "执行结果、提示信息和持久化数据均符合预期。",
            },
        ]

    def _normalize_case_steps(self, steps: Any, point: dict[str, Any]) -> list[dict[str, Any]]:
        """
        归一化测试步骤列表
        参数：
            steps (Any): 原始步骤内容
            point (dict): 对应测试点
        返回：
            list[dict]: 归一化后的步骤列表
        """
        if not isinstance(steps, list):
            return self._build_case_steps(point)

        normalized_steps: list[dict[str, Any]] = []
        for index, item in enumerate(steps, start=1):
            if not isinstance(item, dict):
                continue

            action = self._normalize_text(str(item.get("action", "")))
            expected = self._normalize_text(str(item.get("expected", "")))
            if not action or not expected:
                continue

            normalized_steps.append({
                "step_no": index,
                "action": action,
                "expected": expected,
            })

        if len(normalized_steps) < 3:
            return self._build_case_steps(point)
        return normalized_steps

    def _build_generated_cases_by_heuristic(
        self,
        confirmed_points: list[dict[str, Any]],
        context_payload: Optional[dict[str, Any]] = None,
    ) -> list[dict[str, Any]]:
        """
        使用启发式规则生成测试用例列表
        参数：
            confirmed_points (list[dict]): 确认后的测试点列表
            context_payload (dict | None): 上下文内容
        返回：
            list[dict]: 测试用例列表
        """
        generated_cases: list[dict[str, Any]] = []
        default_module = self._build_module_name(context_payload)

        for index, point in enumerate(confirmed_points, start=1):
            point_name = self._normalize_text(point.get("name", f"测试点{index}"))
            generated_cases.append({
                "test_point_id": point.get("point_code", f"TP-{index:03d}"),
                "case_name": f"【{point.get('category', '功能测试')}】{point_name}",
                "case_type": point.get("category", "功能测试"),
                "case_level": point.get("priority", "P1"),
                "module": default_module,
                "pre_condition": "系统可正常访问，且当前测试账号具备对应操作权限。",
                "steps": self._build_case_steps(point),
                "test_data": point_name,
                "notes": "由 LangGraph 第一阶段启发式运行时生成，建议结合实际业务再做细化。",
            })

        return generated_cases

    def _build_generate_cases_prompt(
        self,
        confirmed_points: list[dict[str, Any]],
        context_payload: Optional[dict[str, Any]],
    ) -> str:
        """
        构建测试用例生成提示词
        参数：
            confirmed_points (list[dict]): 已确认测试点
            context_payload (dict | None): 上下文内容
        返回：
            str: Gemini 提示词
        """
        context_excerpt = self._build_context_excerpt(context_payload)
        points_text = json.dumps(confirmed_points, ensure_ascii=False, indent=2)
        return f"""
你是项目管理平台的测试用例设计助手，请基于已确认测试点和上下文生成测试用例。

输出要求：
1. 仅输出 JSON，不要输出 Markdown、解释或额外文字。
2. 顶层结构必须为 {{"generated_cases": [...]}}。
3. 每个测试点至少生成一个测试用例。
4. 每个测试用例必须包含字段：test_point_id、case_name、case_type、case_level、module、pre_condition、steps、test_data、notes。
5. steps 至少 3 步，每一步包含字段：step_no、action、expected。
6. case_level 仅可使用：P0、P1、P2。
7. 所有输出均使用中文。
8. 用例内容要覆盖前置条件、核心操作、结果校验，优先体现真实业务流程和异常校验。

已确认测试点：
{points_text}

上下文摘要：
{context_excerpt}

JSON 模板：
{{
  "generated_cases": [
    {{
      "test_point_id": "TP-001",
      "case_name": "【功能测试】示例用例",
      "case_type": "功能测试",
      "case_level": "P1",
      "module": "模块名称",
      "pre_condition": "前置条件说明",
      "steps": [
        {{"step_no": 1, "action": "步骤一", "expected": "预期一"}},
        {{"step_no": 2, "action": "步骤二", "expected": "预期二"}},
        {{"step_no": 3, "action": "步骤三", "expected": "预期三"}}
      ],
      "test_data": "测试数据说明",
      "notes": "补充说明"
    }}
  ]
}}
""".strip()

    def _normalize_generated_cases_payload(
        self,
        payload: Any,
        confirmed_points: list[dict[str, Any]],
        context_payload: Optional[dict[str, Any]],
    ) -> list[dict[str, Any]]:
        """
        归一化 Gemini 返回的测试用例结构
        参数：
            payload (Any): Gemini 返回的 JSON 对象
            confirmed_points (list[dict]): 已确认测试点
            context_payload (dict | None): 上下文内容
        返回：
            list[dict]: 可直接使用的测试用例列表
        """
        raw_cases = payload.get("generated_cases", []) if isinstance(payload, dict) else []
        if not isinstance(raw_cases, list):
            return []

        point_map: dict[str, dict[str, Any]] = {}
        for index, point in enumerate(confirmed_points, start=1):
            point_code = self._normalize_text(str(point.get("point_code") or f"TP-{index:03d}"))
            point_map[point_code] = point

        default_module = self._build_module_name(context_payload)
        normalized_cases: list[dict[str, Any]] = []
        covered_point_ids: set[str] = set()

        for index, item in enumerate(raw_cases, start=1):
            if not isinstance(item, dict):
                continue

            test_point_id = self._normalize_text(str(item.get("test_point_id") or f"TP-{index:03d}"))
            if not test_point_id:
                continue

            point = point_map.get(test_point_id, {"point_code": test_point_id, "name": f"测试点{index}"})
            point_name = self._normalize_text(str(point.get("name", f"测试点{index}")))
            case_type = self._normalize_text(str(item.get("case_type", ""))) or point.get("category", "功能测试")
            case_name = self._normalize_text(str(item.get("case_name", ""))) or f"【{case_type}】{point_name}"
            notes = self._normalize_text(str(item.get("notes", ""))) or (
                f"由 LangGraph 远程模型生成（{self._get_model_name()}），建议结合实际业务再次确认。"
            )

            normalized_cases.append({
                "test_point_id": test_point_id,
                "case_name": case_name,
                "case_type": case_type,
                "case_level": self._normalize_priority_value(item.get("case_level"), point_name),
                "module": self._normalize_text(str(item.get("module", ""))) or default_module,
                "pre_condition": self._normalize_text(str(item.get("pre_condition", ""))) or (
                    "系统可正常访问，且当前测试账号具备对应操作权限。"
                ),
                "steps": self._normalize_case_steps(item.get("steps"), point),
                "test_data": self._normalize_text(str(item.get("test_data", ""))) or point_name,
                "notes": notes,
            })
            covered_point_ids.add(test_point_id)

        missing_points = [
            point for point in confirmed_points
            if self._normalize_text(str(point.get("point_code", ""))) not in covered_point_ids
        ]
        if missing_points:
            normalized_cases.extend(
                self._build_generated_cases_by_heuristic(
                    confirmed_points=missing_points,
                    context_payload=context_payload,
                )
            )

        return normalized_cases

    def _build_generated_cases_by_gemini(
        self,
        confirmed_points: list[dict[str, Any]],
        context_payload: Optional[dict[str, Any]] = None,
    ) -> Optional[list[dict[str, Any]]]:
        """
        使用 Gemini 生成测试用例列表
        参数：
            confirmed_points (list[dict]): 确认后的测试点列表
            context_payload (dict | None): 上下文内容
        返回：
            list[dict] | None: 成功时返回测试用例列表，失败时返回空
        """
        if not confirmed_points:
            return []

        prompt = self._build_generate_cases_prompt(confirmed_points, context_payload)
        response_text = self._call_remote_llm(prompt, response_mime_type="application/json")
        if not response_text:
            return None

        payload = self._parse_json_text(response_text)
        if payload is None:
            return None

        normalized_cases = self._normalize_generated_cases_payload(payload, confirmed_points, context_payload)
        return normalized_cases or None

    def build_generated_cases(
        self,
        confirmed_points: list[dict[str, Any]],
        context_payload: Optional[dict[str, Any]] = None,
    ) -> list[dict[str, Any]]:
        """
        生成测试用例列表
        参数：
            confirmed_points (list[dict]): 确认后的测试点列表
            context_payload (dict | None): 上下文内容
        返回：
            list[dict]: 测试用例列表
        """
        gemini_cases = self._build_generated_cases_by_gemini(
            confirmed_points=confirmed_points,
            context_payload=context_payload,
        )
        if gemini_cases is not None:
            return gemini_cases
        return self._build_generated_cases_by_heuristic(
            confirmed_points=confirmed_points,
            context_payload=context_payload,
        )

    def build_quality_review(
        self,
        generated_cases: list[dict[str, Any]],
        confirmed_points: Optional[list[dict[str, Any]]] = None,
    ) -> dict[str, Any]:
        """
        生成质量评审结果
        参数：
            generated_cases (list[dict]): 已生成用例列表
            confirmed_points (list[dict] | None): 已确认测试点列表
        返回：
            dict: 质量评审结果
        """
        confirmed_points = confirmed_points or []
        issues: list[str] = []

        if not generated_cases:
            issues.append("未生成任何测试用例")
        if confirmed_points and len(generated_cases) < len(confirmed_points):
            issues.append("生成用例数量少于已确认测试点数量")
        if any(len(case.get("steps", [])) < 3 for case in generated_cases):
            issues.append("部分用例步骤数量不足 3 步")

        score = 92
        if issues:
            score = max(60, 92 - len(issues) * 12)

        return {
            "score": score,
            "issues": issues,
            "suggestion": "建议在人工审核后补充更贴近真实业务的数据准备与边界校验。",
        }

    def _build_chat_response_prompt(self, user_message: str, context_payload: Optional[dict[str, Any]]) -> str:
        """
        构建通用对话提示词
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            str: Gemini 提示词
        """
        context_excerpt = self._build_context_excerpt(context_payload, limit=2400)
        return f"""
你是项目管理平台的 AI 测试用例助手，请基于用户问题和上下文给出中文回答。

回答要求：
1. 使用中文，回复尽量简洁清晰。
2. 优先围绕测试点提取、测试用例生成、上下文使用建议回答。
3. 不要编造未在上下文中出现的系统状态或数据。
4. 可以给出下一步推荐操作，但不要输出 Markdown 列表。

用户问题：
{self._normalize_text(user_message) or '未提供具体问题'}

上下文摘要：
{context_excerpt}
""".strip()

    def _build_chat_response_by_gemini(
        self,
        user_message: str,
        context_payload: Optional[dict[str, Any]] = None,
    ) -> Optional[str]:
        """
        使用 Gemini 生成通用对话响应
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            str | None: 成功时返回文本，失败时返回空
        """
        prompt = self._build_chat_response_prompt(user_message, context_payload)
        response_text = self._call_remote_llm(prompt)
        if not response_text:
            return None
        return response_text.strip()

    def _build_chat_response_by_heuristic(
        self,
        user_message: str,
        context_payload: Optional[dict[str, Any]] = None,
    ) -> str:
        """
        使用启发式规则生成通用对话响应
        参数：
            user_message (str): 用户输入
            context_payload (dict | None): 上下文内容
        返回：
            str: 响应内容
        """
        structured_context = self._normalize_text((context_payload or {}).get("structured_context", ""))
        context_hint = "当前未检测到额外上下文材料。"
        if structured_context:
            context_hint = f"当前已加载上下文，摘要长度约 {len(structured_context)} 字。"

        return (
            f"已收到你的请求：{self._normalize_text(user_message) or '未提供具体问题'}。"
            f"{context_hint}"
            "如果你希望继续生成测试点，请直接发起测试点提取；"
            "如果你已经确认测试点，可以继续执行用例生成。"
        )

    def build_chat_response(self, user_message: str, context_payload: Optional[dict[str, Any]] = None) -> str:
        """
        生成通用对话响应
        参数：
            user_message (str): 用户消息
            context_payload (dict | None): 上下文内容
        返回：
            str: 响应内容
        """
        gemini_response = self._build_chat_response_by_gemini(
            user_message=user_message,
            context_payload=context_payload,
        )
        if gemini_response:
            return gemini_response
        return self._build_chat_response_by_heuristic(user_message, context_payload)
