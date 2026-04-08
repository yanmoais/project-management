/**
 * 内置供应商注册。
 *
 * 将所有内置供应商适配器注册到 ProviderRegistry。
 */

import { ProviderRegistry } from './aiProvider.js';
import type { AIProviderFactory } from './aiProvider.js';
import { OpenAiCompatibleProvider } from './openAiCompatibleProvider.js';
import { AnthropicProvider } from './anthropicProvider.js';

/**
 * 注册所有内置供应商适配器。
 *
 * 参数：
 *   registry (ProviderRegistry): 供应商注册表实例。
 *
 * 返回：
 *   ProviderRegistry: 同一实例（便于链式调用）。
 */
export function registerBuiltinProviders(registry: ProviderRegistry): ProviderRegistry {
  // OpenAI 兼容系列
  const openAiFactory: AIProviderFactory = (conn) => new OpenAiCompatibleProvider(conn);

  registry.register('openai', openAiFactory);
  registry.register('openrouter', openAiFactory);
  registry.register('deepseek', openAiFactory);
  registry.register('siliconflow', openAiFactory);
  registry.register('azure-openai', openAiFactory);
  registry.register('custom-openai', openAiFactory);
  registry.register('custom-http', openAiFactory);

  // Anthropic 原生
  registry.register('anthropic', (conn) => new AnthropicProvider(conn));

  return registry;
}

/**
 * 创建并注册所有内置供应商的默认注册表实例。
 *
 * 返回：
 *   ProviderRegistry: 完成注册的注册表。
 */
export function createDefaultRegistry(): ProviderRegistry {
  return registerBuiltinProviders(new ProviderRegistry());
}
