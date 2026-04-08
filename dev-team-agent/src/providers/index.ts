/**
 * 供应商层统一导出。
 *
 * 本模块包含 v2.1 架构设计中的供应商管理组件：
 * - ProviderManager：多供应商连接管理（M0）
 * - ModelRouter：模型路由器（M0）
 * - RoleMatcher：角色能力匹配器（M1）
 * - AIProvider：供应商统一接口（M8）
 * - OpenAiCompatibleProvider：OpenAI 兼容适配器（M8）
 * - AnthropicProvider：Anthropic 原生适配器（M8）
 * - ProviderRegistry：供应商工厂注册表（M8）
 */

export { ProviderManager } from './providerManager.js';
export type { QuotaChangeCallback } from './providerManager.js';

export { ModelRouter } from './modelRouter.js';

export { RoleMatcher } from './roleMatcher.js';
export type { RoleMatchResult } from './roleMatcher.js';

export { ProviderRegistry } from './aiProvider.js';
export type {
  AIProvider,
  AIProviderFactory,
  ChatMessage,
  ChatCompletionRequest,
  ChatCompletionResponse,
  StreamDeltaCallback,
  ModelInfo,
  ProviderUsageInfo,
  HealthCheckResult,
} from './aiProvider.js';

export { OpenAiCompatibleProvider } from './openAiCompatibleProvider.js';
export { AnthropicProvider } from './anthropicProvider.js';
export { registerBuiltinProviders, createDefaultRegistry } from './builtinProviders.js';
