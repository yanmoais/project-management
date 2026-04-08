/**
 * OpenAI 兼容供应商适配器。
 *
 * 覆盖以下 VendorType：
 * - openai
 * - openrouter
 * - deepseek
 * - siliconflow
 * - azure-openai
 * - custom-openai
 * - custom-http
 *
 * 这些供应商共享 OpenAI 格式的 API 协议（/chat/completions 端点）。
 */

import type { VendorType, ResolvedProviderConnection, AuthScheme } from '../config/types.js';
import type {
  AIProvider,
  ChatCompletionRequest,
  ChatCompletionResponse,
  StreamDeltaCallback,
  ModelInfo,
  ProviderUsageInfo,
  HealthCheckResult,
} from './aiProvider.js';

/* ------------------------------------------------------------------ */
/*  OpenAiCompatibleProvider                                          */
/* ------------------------------------------------------------------ */

/**
 * OpenAI 兼容供应商适配器。
 *
 * 所有遵循 OpenAI API 格式的供应商均可使用此适配器，
 * 差异通过 baseUrl、authScheme、extraHeaders 参数化处理。
 */
export class OpenAiCompatibleProvider implements AIProvider {
  readonly vendorType: VendorType;
  readonly connection: ResolvedProviderConnection;

  /**
   * 构造器。
   *
   * 参数：
   *   connection (ResolvedProviderConnection): 已解析的连接信息。
   */
  constructor(connection: ResolvedProviderConnection) {
    this.vendorType = connection.vendorType;
    this.connection = connection;
  }

  /**
   * 获取可用模型列表。
   *
   * 通过 GET /models 端点获取。
   *
   * 返回：
   *   ModelInfo[]: 模型列表。
   */
  async listModels(): Promise<ModelInfo[]> {
    const url = `${this.normalizeBaseUrl()}/models`;
    const headers = this.buildHeaders();

    const response = await fetch(url, { method: 'GET', headers });
    if (!response.ok) {
      throw new Error(`获取模型列表失败 [${response.status}]：${await response.text()}`);
    }

    const body = await response.json() as {
      data?: Array<{ id: string; name?: string; context_length?: number }>;
    };

    return (body.data ?? []).map((m) => ({
      id: m.id,
      name: m.name ?? m.id,
      contextWindow: m.context_length,
    }));
  }

  /**
   * 同步聊天补全。
   *
   * 参数：
   *   request (ChatCompletionRequest): 请求参数。
   *
   * 返回：
   *   ChatCompletionResponse: 补全响应。
   */
  async chatCompletion(request: ChatCompletionRequest): Promise<ChatCompletionResponse> {
    const url = `${this.normalizeBaseUrl()}/chat/completions`;
    const headers = this.buildHeaders();

    const body = this.buildRequestBody(request, false);

    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`OpenAI 兼容调用失败 [${response.status}]：${errorText}`);
    }

    const result = await response.json() as {
      choices?: Array<{
        message?: { content?: string };
        finish_reason?: string;
      }>;
      usage?: {
        prompt_tokens?: number;
        completion_tokens?: number;
        total_tokens?: number;
      };
    };

    const content = result.choices?.[0]?.message?.content ?? '';
    return {
      content,
      usage: result.usage ? {
        promptTokens: result.usage.prompt_tokens ?? 0,
        completionTokens: result.usage.completion_tokens ?? 0,
        totalTokens: result.usage.total_tokens ?? 0,
      } : undefined,
      finishReason: result.choices?.[0]?.finish_reason,
      rawResponse: result,
    };
  }

  /**
   * 流式聊天补全。
   *
   * 解析 Server-Sent Events（SSE）格式的流式响应。
   *
   * 参数：
   *   request (ChatCompletionRequest): 请求参数。
   *   onDelta (StreamDeltaCallback): 增量回调。
   *
   * 返回：
   *   ChatCompletionResponse: 最终完整响应。
   */
  async chatCompletionStream(
    request: ChatCompletionRequest,
    onDelta: StreamDeltaCallback,
  ): Promise<ChatCompletionResponse> {
    const url = `${this.normalizeBaseUrl()}/chat/completions`;
    const headers = this.buildHeaders();
    const body = this.buildRequestBody(request, true);

    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`OpenAI 兼容流式调用失败 [${response.status}]：${errorText}`);
    }

    if (!response.body) {
      throw new Error('流式响应缺少 body。');
    }

    let accumulated = '';
    let finishReason: string | undefined;

    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';

    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) {
          break;
        }

        buffer += decoder.decode(value, { stream: true });
        const lines = buffer.split('\n');
        buffer = lines.pop() ?? '';

        for (const line of lines) {
          const trimmed = line.trim();
          if (!trimmed || !trimmed.startsWith('data:')) {
            continue;
          }

          const data = trimmed.slice(5).trim();
          if (data === '[DONE]') {
            continue;
          }

          try {
            const chunk = JSON.parse(data) as {
              choices?: Array<{
                delta?: { content?: string };
                finish_reason?: string;
              }>;
            };

            const delta = chunk.choices?.[0]?.delta?.content;
            if (delta) {
              accumulated += delta;
              onDelta(delta, accumulated);
            }

            if (chunk.choices?.[0]?.finish_reason) {
              finishReason = chunk.choices[0].finish_reason;
            }
          } catch {
            // 跳过无法解析的 SSE 数据行
          }
        }
      }
    } finally {
      reader.releaseLock();
    }

    return {
      content: accumulated,
      finishReason,
    };
  }

  /**
   * 健康检查 — 尝试获取模型列表。
   *
   * 返回：
   *   HealthCheckResult: 检查结果。
   */
  async healthCheck(): Promise<HealthCheckResult> {
    const start = Date.now();
    try {
      await this.listModels();
      return {
        available: true,
        latencyMs: Date.now() - start,
      };
    } catch (error) {
      return {
        available: false,
        latencyMs: Date.now() - start,
        error: error instanceof Error ? error.message : '健康检查失败',
      };
    }
  }

  /**
   * 获取用量信息。
   *
   * OpenAI 兼容接口通常不提供独立的用量端点，返回 undefined。
   *
   * 返回：
   *   undefined: 不支持。
   */
  async getUsage(): Promise<ProviderUsageInfo | undefined> {
    return undefined;
  }

  /* ================================================================ */
  /*  私有方法                                                         */
  /* ================================================================ */

  /**
   * 构建 HTTP 请求头。
   *
   * 返回：
   *   Record<string, string>: 请求头。
   */
  private buildHeaders(): Record<string, string> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
    };

    const apiKey = this.connection.apiKey ?? '';

    switch (this.connection.authScheme as AuthScheme) {
      case 'bearer':
        headers['Authorization'] = `Bearer ${apiKey}`;
        break;
      case 'x-api-key':
        headers['x-api-key'] = apiKey;
        break;
      case 'header-map':
        // header-map 模式下 extraHeaders 中包含完整认证头
        break;
    }

    // 合并额外头（如 OpenRouter 的 X-Title、HTTP-Referer 等）
    if (this.connection.extraHeaders) {
      Object.assign(headers, this.connection.extraHeaders);
    }

    return headers;
  }

  /**
   * 构建请求体。
   *
   * 参数：
   *   request (ChatCompletionRequest): 请求参数。
   *   stream (boolean): 是否流式。
   *
   * 返回：
   *   Record<string, unknown>: 请求体。
   */
  private buildRequestBody(
    request: ChatCompletionRequest,
    stream: boolean,
  ): Record<string, unknown> {
    const body: Record<string, unknown> = {
      model: request.model,
      messages: request.messages.map((m) => ({
        role: m.role,
        content: m.content,
      })),
      stream,
    };

    if (request.temperature !== undefined) {
      body.temperature = request.temperature;
    }
    if (request.maxTokens !== undefined) {
      body.max_tokens = request.maxTokens;
    }
    if (request.stop) {
      body.stop = request.stop;
    }

    return body;
  }

  /**
   * 标准化 baseUrl（移除末尾斜杠和 /v1 后缀以统一处理）。
   *
   * 返回：
   *   string: 标准化后的 URL。
   */
  private normalizeBaseUrl(): string {
    let url = this.connection.baseUrl.replace(/\/+$/, '');
    // 大部分 OpenAI 兼容接口使用 /v1 前缀
    if (!url.endsWith('/v1') && !url.includes('/v1/')) {
      url += '/v1';
    }
    return url;
  }
}
