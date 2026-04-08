/**
 * Anthropic 原生供应商适配器。
 *
 * 实现 Anthropic Messages API 的专用适配器，
 * 处理 Anthropic 特有的请求/响应格式和 SSE 事件类型。
 *
 * 覆盖 VendorType: 'anthropic'。
 */

import type { ResolvedProviderConnection } from '../config/types.js';
import type {
  AIProvider,
  ChatCompletionRequest,
  ChatCompletionResponse,
  StreamDeltaCallback,
  ModelInfo,
  ProviderUsageInfo,
  HealthCheckResult,
} from './aiProvider.js';

/** Anthropic API 版本 */
const ANTHROPIC_API_VERSION = '2023-06-01';

/* ------------------------------------------------------------------ */
/*  AnthropicProvider                                                 */
/* ------------------------------------------------------------------ */

/**
 * Anthropic 原生供应商适配器。
 *
 * 差异点：
 * - 使用 /messages 端点（非 /chat/completions）
 * - system 提示词单独传递（非嵌入 messages 数组）
 * - 认证使用 x-api-key 头
 * - SSE 事件类型为 content_block_delta
 */
export class AnthropicProvider implements AIProvider {
  readonly vendorType = 'anthropic' as const;
  readonly connection: ResolvedProviderConnection;

  /**
   * 构造器。
   *
   * 参数：
   *   connection (ResolvedProviderConnection): 已解析的连接信息。
   */
  constructor(connection: ResolvedProviderConnection) {
    this.connection = connection;
  }

  /**
   * 获取可用模型列表。
   *
   * Anthropic 不提供公开的模型列表端点，返回已知模型。
   *
   * 返回：
   *   ModelInfo[]: 已知 Anthropic 模型列表。
   */
  async listModels(): Promise<ModelInfo[]> {
    // Anthropic 不支持 /models 端点，返回已知模型
    return [
      { id: 'claude-sonnet-4-20250514', name: 'Claude Sonnet 4', contextWindow: 200_000, maxOutputTokens: 64_000 },
      { id: 'claude-opus-4-20250514', name: 'Claude Opus 4', contextWindow: 200_000, maxOutputTokens: 32_000 },
      { id: 'claude-3-5-haiku-20241022', name: 'Claude 3.5 Haiku', contextWindow: 200_000, maxOutputTokens: 8_192 },
    ];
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
    const url = `${this.normalizeBaseUrl()}/messages`;
    const headers = this.buildHeaders();
    const body = this.buildRequestBody(request, false);

    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`Anthropic 调用失败 [${response.status}]：${errorText}`);
    }

    const result = await response.json() as {
      content?: Array<{ type: string; text?: string }>;
      stop_reason?: string;
      usage?: {
        input_tokens?: number;
        output_tokens?: number;
      };
    };

    const content = result.content
      ?.filter((b) => b.type === 'text')
      .map((b) => b.text ?? '')
      .join('') ?? '';

    return {
      content,
      usage: result.usage ? {
        promptTokens: result.usage.input_tokens ?? 0,
        completionTokens: result.usage.output_tokens ?? 0,
        totalTokens: (result.usage.input_tokens ?? 0) + (result.usage.output_tokens ?? 0),
      } : undefined,
      finishReason: result.stop_reason,
      rawResponse: result,
    };
  }

  /**
   * 流式聊天补全。
   *
   * 解析 Anthropic SSE 事件格式（event: content_block_delta）。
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
    const url = `${this.normalizeBaseUrl()}/messages`;
    const headers = this.buildHeaders();
    const body = this.buildRequestBody(request, true);

    const response = await fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
    });

    if (!response.ok) {
      const errorText = await response.text();
      throw new Error(`Anthropic 流式调用失败 [${response.status}]：${errorText}`);
    }

    if (!response.body) {
      throw new Error('流式响应缺少 body。');
    }

    let accumulated = '';
    let finishReason: string | undefined;

    const reader = response.body.getReader();
    const decoder = new TextDecoder('utf-8');
    let buffer = '';
    let currentEventType = '';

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

          // 解析事件类型
          if (trimmed.startsWith('event:')) {
            currentEventType = trimmed.slice(6).trim();
            continue;
          }

          // 解析数据行
          if (!trimmed.startsWith('data:')) {
            continue;
          }

          const data = trimmed.slice(5).trim();
          if (!data) {
            continue;
          }

          try {
            const payload = JSON.parse(data) as {
              type?: string;
              delta?: { type?: string; text?: string };
              message?: { stop_reason?: string };
            };

            // Anthropic 流式事件处理
            if (
              currentEventType === 'content_block_delta' &&
              payload.delta?.type === 'text_delta' &&
              payload.delta.text
            ) {
              accumulated += payload.delta.text;
              onDelta(payload.delta.text, accumulated);
            }

            if (currentEventType === 'message_delta' && payload.delta) {
              const deltaAny = payload.delta as Record<string, unknown>;
              if (typeof deltaAny.stop_reason === 'string') {
                finishReason = deltaAny.stop_reason;
              }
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
   * 健康检查 — 发送最小请求验证连接。
   *
   * 返回：
   *   HealthCheckResult: 检查结果。
   */
  async healthCheck(): Promise<HealthCheckResult> {
    const start = Date.now();
    try {
      await this.chatCompletion({
        model: 'claude-3-5-haiku-20241022',
        messages: [{ role: 'user', content: 'ping' }],
        maxTokens: 1,
      });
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
   * Anthropic 不提供独立的用量端点。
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
      'anthropic-version': ANTHROPIC_API_VERSION,
      'x-api-key': this.connection.apiKey ?? '',
    };

    if (this.connection.extraHeaders) {
      Object.assign(headers, this.connection.extraHeaders);
    }

    return headers;
  }

  /**
   * 构建 Anthropic Messages API 请求体。
   *
   * 关键差异：system 提示词不在 messages 数组中，而是顶级字段。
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
    // 分离 system 消息和对话消息
    const systemMessages = request.messages.filter((m) => m.role === 'system');
    const conversationMessages = request.messages.filter((m) => m.role !== 'system');

    const body: Record<string, unknown> = {
      model: request.model,
      messages: conversationMessages.map((m) => ({
        role: m.role,
        content: m.content,
      })),
      max_tokens: request.maxTokens ?? 4096,
      stream,
    };

    // system 提示词作为顶级字段
    if (systemMessages.length > 0) {
      body.system = systemMessages.map((m) => m.content).join('\n');
    }

    if (request.temperature !== undefined) {
      body.temperature = request.temperature;
    }
    if (request.stop) {
      body.stop_sequences = request.stop;
    }

    return body;
  }

  /**
   * 标准化 baseUrl。
   *
   * 返回：
   *   string: 标准化后的 URL。
   */
  private normalizeBaseUrl(): string {
    let url = this.connection.baseUrl.replace(/\/+$/, '');
    // Anthropic API 端点通常是 /v1/messages
    if (!url.endsWith('/v1')) {
      url += '/v1';
    }
    return url;
  }
}
