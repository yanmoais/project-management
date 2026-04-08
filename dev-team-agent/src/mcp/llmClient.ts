import type {
  ExtendedRoleDefinition,
  ResolvedProviderConnection,
  RuntimePayload,
} from '../config/types.js';
import { ModelRouter } from '../providers/modelRouter.js';
import { ProviderManager } from '../providers/providerManager.js';

/**
 * 角色执行结果。
 */
export interface RoleExecutionResult {
  role: ExtendedRoleDefinition;
  provider: ResolvedProviderConnection;
  modelId: string;
  content: string;
}

/**
 * 角色执行请求遥测定义。
 */
export interface RoleExecutionRequestPayload {
  role: ExtendedRoleDefinition;
  provider: ResolvedProviderConnection;
  modelId: string;
  systemPrompt: string;
  userPrompt: string;
  supportsStreaming: boolean;
}

/**
 * 角色执行增量遥测定义。
 */
export interface RoleExecutionDeltaPayload {
  role: ExtendedRoleDefinition;
  provider: ResolvedProviderConnection;
  modelId: string;
  text: string;
  accumulatedText: string;
  chunkIndex: number;
}

/**
 * 角色执行目标定义。
 */
interface RoleExecutionTarget {
  role: ExtendedRoleDefinition;
  provider: ResolvedProviderConnection;
  modelId: string;
}

/**
 * 角色执行过程钩子定义。
 */
export interface RoleExecutionHooks {
  onRequest?(payload: RoleExecutionRequestPayload): Promise<void> | void;
  onDelta?(payload: RoleExecutionDeltaPayload): Promise<void> | void;
}

/**
 * 运行时大模型客户端。
 *
 * 负责根据角色绑定的连接和模型发起真实模型调用。
 */
export class RuntimeLlmClient {
  private readonly maxRetries = 2;
  private readonly providerManager: ProviderManager;
  private readonly modelRouter: ModelRouter;

  /**
   * 初始化运行时客户端。
   *
   * Args:
   * payload: 运行时配置载荷。
   */
  constructor(private readonly payload: RuntimePayload) {
    this.providerManager = new ProviderManager({
      primaryConnectionId: payload.providers[0]?.id ?? '',
      secondaryConnectionId: payload.providers[1]?.id,
      selectionStrategy: payload.settings.defaultSelectionStrategy,
      quotaWarningThreshold: 20,
      autoSwitchOnQuotaExhausted: true,
    });
    this.providerManager.updateConnections(payload.providers);
    this.modelRouter = new ModelRouter(this.providerManager);
    this.modelRouter.configureExecutionPools(payload.settings.executionPools);
    this.modelRouter.configureRules(payload.settings.modelRouteRules);
  }

  /**
   * 执行单个角色任务。
   *
   * Args:
   * roleId: 角色标识。
   * task: 任务内容。
   * contextBlocks: 补充上下文块。
   *
   * Returns:
   * 返回角色执行结果。
   */
  async executeRole(
    roleId: string,
    task: string,
    contextBlocks: string[] = [],
    hooks?: RoleExecutionHooks,
  ): Promise<RoleExecutionResult> {
    const target = this.resolveExecutionTarget(roleId);
    const { role, provider, modelId } = target;

    const userPrompt = this.buildUserPrompt(task, contextBlocks);
    const supportsStreaming = this.supportsStreaming(provider, modelId);

    await hooks?.onRequest?.({
      role,
      provider,
      modelId,
      systemPrompt: role.promptTemplate,
      userPrompt,
      supportsStreaming,
    });

    const content = await this.callWithRetry(async () =>
      provider.vendorType === 'anthropic'
        ? this.callAnthropic(provider, role, modelId, userPrompt, supportsStreaming, hooks)
        : this.callOpenAiCompatible(
            provider,
            role,
            modelId,
            userPrompt,
            supportsStreaming,
            hooks,
          ),
    );

    return {
      role,
      provider,
      modelId,
      content,
    };
  }

  /**
   * 解析角色的实际执行目标。
   *
   * Args:
   * roleId: 角色标识。
   *
   * Returns:
   * 返回角色、连接和实际模型。
   */
  private resolveExecutionTarget(roleId: string): RoleExecutionTarget {
    const role = this.payload.roles.find((item) => item.id === roleId);
    if (!role) {
      throw new Error(`未找到角色 ${roleId}。`);
    }

    const selection = this.modelRouter.routeForRole(role);
    const provider = this.payload.providers.find(
      (item) => item.id === selection.connection.id,
    );
    if (!provider) {
      throw new Error(`角色 ${role.name} 未绑定有效连接。`);
    }

    if (!provider.apiKey) {
      throw new Error(`连接 ${provider.name} 未配置密钥。`);
    }

    const modelId = selection.modelId || role.modelId;
    if (!modelId) {
      throw new Error(`角色 ${role.name} 未绑定模型，且未命中执行池默认模型。`);
    }

    return {
      role,
      provider,
      modelId,
    };
  }

  /**
   * 构造用户提示词。
   *
   * Args:
   * task: 任务内容。
   * contextBlocks: 上下文块。
   *
   * Returns:
   * 返回拼装后的用户提示词。
   */
  private buildUserPrompt(task: string, contextBlocks: string[]): string {
    const lines: string[] = [];
    lines.push(`任务：\n${task}`);

    if (contextBlocks.length > 0) {
      lines.push('');
      lines.push('上下文：');
      contextBlocks.forEach((item, index) => {
        lines.push(`【上下文 ${index + 1}】\n${item}`);
      });
    }

    return lines.join('\n');
  }

  /**
   * 带重试执行模型调用。
   *
   * Args:
   * action: 实际调用逻辑。
   *
   * Returns:
   * 返回模型文本输出。
   */
  private async callWithRetry(action: () => Promise<string>): Promise<string> {
    let lastError: Error | undefined;

    for (let attempt = 0; attempt <= this.maxRetries; attempt += 1) {
      try {
        return await action();
      } catch (error) {
        const normalized =
          error instanceof Error ? error : new Error(String(error));
        lastError = normalized;

        if (!this.shouldRetry(normalized) || attempt === this.maxRetries) {
          break;
        }

        await this.delay((attempt + 1) * 800);
      }
    }

    throw lastError ?? new Error('模型调用失败。');
  }

  /**
   * 判断是否应该重试。
   *
   * Args:
   * error: 当前错误。
   *
   * Returns:
   * 若允许重试则返回 true。
   */
  private shouldRetry(error: Error): boolean {
    const message = error.message;
    return (
      message.includes('[429]') ||
      message.includes('[500]') ||
      message.includes('[502]') ||
      message.includes('[503]') ||
      message.includes('[504]') ||
      message.includes('fetch failed') ||
      message.includes('network')
    );
  }

  /**
   * 等待指定毫秒数。
   *
   * Args:
   * milliseconds: 等待时长。
   *
   * Returns:
   * 返回等待 Promise。
   */
  private async delay(milliseconds: number): Promise<void> {
    await new Promise<void>((resolve) => {
      setTimeout(resolve, milliseconds);
    });
  }

  /**
   * 调用 OpenAI 兼容接口。
   *
   * Args:
   * provider: 已解析连接。
   * role: 角色定义。
   * userPrompt: 用户提示词。
   *
   * Returns:
   * 返回模型文本输出。
   */
  private async callOpenAiCompatible(
    provider: ResolvedProviderConnection,
    role: ExtendedRoleDefinition,
    modelId: string,
    userPrompt: string,
    supportsStreaming: boolean,
    hooks?: RoleExecutionHooks,
  ): Promise<string> {
    if (supportsStreaming) {
      return this.callOpenAiCompatibleStream(provider, role, modelId, userPrompt, hooks);
    }

    return this.callOpenAiCompatibleJson(provider, role, modelId, userPrompt, hooks);
  }

  /**
   * 以普通 JSON 方式调用 OpenAI 兼容接口。
   *
   * Args:
   * provider: 已解析连接。
   * role: 角色定义。
   * userPrompt: 用户提示词。
   * hooks: 可选过程钩子。
   *
   * Returns:
   * 返回模型文本输出。
   */
  private async callOpenAiCompatibleJson(
    provider: ResolvedProviderConnection,
    role: ExtendedRoleDefinition,
    modelId: string,
    userPrompt: string,
    hooks?: RoleExecutionHooks,
  ): Promise<string> {
    const endpoint = `${provider.baseUrl.replace(/\/$/, '')}/chat/completions`;
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: this.buildHeaders(provider),
      body: JSON.stringify({
        model: modelId,
        messages: [
          { role: 'system', content: role.promptTemplate },
          { role: 'user', content: userPrompt },
        ],
        temperature: role.temperature,
        max_tokens: role.maxTokens,
        stream: false,
      }),
    });

    if (!response.ok) {
      const message = await response.text();
      throw new Error(
        `模型调用失败 [${response.status}] ${message}`,
      );
    }

    const payload = (await response.json()) as {
      choices?: Array<{
        message?: {
          content?: string | Array<{ type?: string; text?: string }>;
        };
      }>;
    };

    const content = this.extractOpenAiMessageText(payload)?.trim();
    if (!content) {
      throw new Error('模型未返回有效文本内容。');
    }

    await this.emitSyntheticDelta(provider, role, modelId, content, hooks);

    return content;
  }

  /**
   * 以流式方式调用 OpenAI 兼容接口。
   *
   * Args:
   * provider: 已解析连接。
   * role: 角色定义。
   * userPrompt: 用户提示词。
   * hooks: 可选过程钩子。
   *
   * Returns:
   * 返回模型文本输出。
   */
  private async callOpenAiCompatibleStream(
    provider: ResolvedProviderConnection,
    role: ExtendedRoleDefinition,
    modelId: string,
    userPrompt: string,
    hooks?: RoleExecutionHooks,
  ): Promise<string> {
    const endpoint = `${provider.baseUrl.replace(/\/$/, '')}/chat/completions`;
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: this.buildHeaders(provider),
      body: JSON.stringify({
        model: modelId,
        messages: [
          { role: 'system', content: role.promptTemplate },
          { role: 'user', content: userPrompt },
        ],
        temperature: role.temperature,
        max_tokens: role.maxTokens,
        stream: true,
      }),
    });

    if (!response.ok) {
      const message = await response.text();
      throw new Error(`模型调用失败 [${response.status}] ${message}`);
    }

    const contentType = response.headers.get('content-type') ?? '';
    if (!contentType.includes('text/event-stream')) {
      const payload = (await response.json()) as {
        choices?: Array<{
          message?: {
            content?: string | Array<{ type?: string; text?: string }>;
          };
        }>;
      };
      const content = this.extractOpenAiMessageText(payload)?.trim();
      if (!content) {
        throw new Error('模型未返回有效文本内容。');
      }

      await this.emitSyntheticDelta(provider, role, modelId, content, hooks);
      return content;
    }

    let accumulatedText = '';
    let chunkIndex = 0;

    await this.readSseStream(response, async ({ data }) => {
      if (data === '[DONE]') {
        return;
      }

      const payload = JSON.parse(data) as {
        choices?: Array<{
          delta?: {
            content?: string | Array<{ type?: string; text?: string }>;
          };
        }>;
      };
      const deltaText = this.extractOpenAiDeltaText(payload);
      if (!deltaText) {
        return;
      }

      accumulatedText += deltaText;
      chunkIndex += 1;
      await hooks?.onDelta?.({
        role,
        provider,
        modelId,
        text: deltaText,
        accumulatedText,
        chunkIndex,
      });
    });

    const content = accumulatedText.trim();
    if (!content) {
      throw new Error('模型未返回有效文本内容。');
    }

    return content;
  }

  /**
   * 调用 Anthropic 原生接口。
   *
   * Args:
   * provider: 已解析连接。
   * role: 角色定义。
   * userPrompt: 用户提示词。
   *
   * Returns:
   * 返回模型文本输出。
   */
  private async callAnthropic(
    provider: ResolvedProviderConnection,
    role: ExtendedRoleDefinition,
    modelId: string,
    userPrompt: string,
    supportsStreaming: boolean,
    hooks?: RoleExecutionHooks,
  ): Promise<string> {
    if (supportsStreaming) {
      return this.callAnthropicStream(provider, role, modelId, userPrompt, hooks);
    }

    return this.callAnthropicJson(provider, role, modelId, userPrompt, hooks);
  }

  /**
   * 以普通 JSON 方式调用 Anthropic 接口。
   *
   * Args:
   * provider: 已解析连接。
   * role: 角色定义。
   * userPrompt: 用户提示词。
   * hooks: 可选过程钩子。
   *
   * Returns:
   * 返回模型文本输出。
   */
  private async callAnthropicJson(
    provider: ResolvedProviderConnection,
    role: ExtendedRoleDefinition,
    modelId: string,
    userPrompt: string,
    hooks?: RoleExecutionHooks,
  ): Promise<string> {
    const endpoint = `${provider.baseUrl.replace(/\/$/, '')}/messages`;
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'anthropic-version': '2023-06-01',
        'x-api-key': provider.apiKey ?? '',
        ...(provider.extraHeaders ?? {}),
      },
      body: JSON.stringify({
        model: modelId,
        system: role.promptTemplate,
        max_tokens: role.maxTokens,
        stream: false,
        messages: [
          {
            role: 'user',
            content: userPrompt,
          },
        ],
      }),
    });

    if (!response.ok) {
      const message = await response.text();
      throw new Error(`Anthropic 调用失败 [${response.status}] ${message}`);
    }

    const payload = (await response.json()) as {
      content?: Array<{ type?: string; text?: string }>;
    };
    const content = payload.content
      ?.filter((item) => item.type === 'text' && item.text)
      .map((item) => item.text)
      .join('\n')
      .trim();

    if (!content) {
      throw new Error('Anthropic 未返回有效文本内容。');
    }

    await this.emitSyntheticDelta(provider, role, modelId, content, hooks);

    return content;
  }

  /**
   * 以流式方式调用 Anthropic 接口。
   *
   * Args:
   * provider: 已解析连接。
   * role: 角色定义。
   * userPrompt: 用户提示词。
   * hooks: 可选过程钩子。
   *
   * Returns:
   * 返回模型文本输出。
   */
  private async callAnthropicStream(
    provider: ResolvedProviderConnection,
    role: ExtendedRoleDefinition,
    modelId: string,
    userPrompt: string,
    hooks?: RoleExecutionHooks,
  ): Promise<string> {
    const endpoint = `${provider.baseUrl.replace(/\/$/, '')}/messages`;
    const response = await fetch(endpoint, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'anthropic-version': '2023-06-01',
        'x-api-key': provider.apiKey ?? '',
        ...(provider.extraHeaders ?? {}),
      },
      body: JSON.stringify({
        model: modelId,
        system: role.promptTemplate,
        max_tokens: role.maxTokens,
        stream: true,
        messages: [
          {
            role: 'user',
            content: userPrompt,
          },
        ],
      }),
    });

    if (!response.ok) {
      const message = await response.text();
      throw new Error(`Anthropic 调用失败 [${response.status}] ${message}`);
    }

    const contentType = response.headers.get('content-type') ?? '';
    if (!contentType.includes('text/event-stream')) {
      const payload = (await response.json()) as {
        content?: Array<{ type?: string; text?: string }>;
      };
      const content = payload.content
        ?.filter((item) => item.type === 'text' && item.text)
        .map((item) => item.text)
        .join('\n')
        .trim();

      if (!content) {
        throw new Error('Anthropic 未返回有效文本内容。');
      }

      await this.emitSyntheticDelta(provider, role, modelId, content, hooks);
      return content;
    }

    let accumulatedText = '';
    let chunkIndex = 0;

    await this.readSseStream(response, async ({ event, data }) => {
      const payload = JSON.parse(data) as {
        type?: string;
        delta?: {
          text?: string;
        };
      };
      const eventType = event ?? payload.type;
      if (eventType !== 'content_block_delta') {
        return;
      }

      const deltaText = payload.delta?.text;
      if (!deltaText) {
        return;
      }

      accumulatedText += deltaText;
      chunkIndex += 1;
      await hooks?.onDelta?.({
        role,
        provider,
        modelId,
        text: deltaText,
        accumulatedText,
        chunkIndex,
      });
    });

    const content = accumulatedText.trim();
    if (!content) {
      throw new Error('Anthropic 未返回有效文本内容。');
    }

    return content;
  }

  /**
   * 判断当前角色是否应启用流式输出。
   *
   * Args:
   * provider: 已解析连接。
   * role: 角色定义。
   *
   * Returns:
   * 若应启用流式输出则返回 true。
   */
  private supportsStreaming(
    provider: ResolvedProviderConnection,
    modelId: string,
  ): boolean {
    const catalog = this.payload.modelCatalog[provider.id] ?? [];
    const matchedModel = catalog.find((item) => item.id === modelId);

    if (matchedModel?.supportsStreaming !== undefined) {
      return matchedModel.supportsStreaming;
    }

    return provider.vendorType !== 'custom-http';
  }

  /**
   * 读取流式 SSE 响应。
   *
   * Args:
   * response: 原始响应对象。
   * onEvent: 单个事件处理器。
   *
   * Returns:
   * 返回读取完成后的 Promise。
   */
  private async readSseStream(
    response: Response,
    onEvent: (payload: { event?: string; data: string }) => Promise<void>,
  ): Promise<void> {
    const reader = response.body?.getReader();
    if (!reader) {
      throw new Error('响应未提供可读取的流式内容。');
    }

    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) {
        break;
      }

      buffer += decoder.decode(value, { stream: true }).replace(/\r\n/g, '\n');
      buffer = await this.flushSseBlocks(buffer, onEvent);
    }

    buffer += decoder.decode().replace(/\r\n/g, '\n');
    const parsed = this.parseSseBlock(buffer);
    if (parsed) {
      await onEvent(parsed);
    }
  }

  /**
   * 刷新当前缓冲区中的 SSE 数据块。
   *
   * Args:
   * buffer: 原始缓冲区。
   * onEvent: 单个事件处理器。
   *
   * Returns:
   * 返回未处理的残余缓冲区。
   */
  private async flushSseBlocks(
    buffer: string,
    onEvent: (payload: { event?: string; data: string }) => Promise<void>,
  ): Promise<string> {
    let separatorIndex = buffer.indexOf('\n\n');
    while (separatorIndex >= 0) {
      const block = buffer.slice(0, separatorIndex);
      buffer = buffer.slice(separatorIndex + 2);
      const parsed = this.parseSseBlock(block);
      if (parsed) {
        await onEvent(parsed);
      }
      separatorIndex = buffer.indexOf('\n\n');
    }

    return buffer;
  }

  /**
   * 解析单个 SSE 数据块。
   *
   * Args:
   * block: 原始数据块。
   *
   * Returns:
   * 返回标准化后的事件对象；若无有效数据则返回 undefined。
   */
  private parseSseBlock(
    block: string,
  ): { event?: string; data: string } | undefined {
    const normalizedBlock = block.trim();
    if (!normalizedBlock) {
      return undefined;
    }

    let event: string | undefined;
    const dataLines: string[] = [];

    for (const line of normalizedBlock.split('\n')) {
      if (!line || line.startsWith(':')) {
        continue;
      }

      if (line.startsWith('event:')) {
        event = line.slice('event:'.length).trim();
        continue;
      }

      if (line.startsWith('data:')) {
        dataLines.push(line.slice('data:'.length).trimStart());
      }
    }

    if (dataLines.length === 0) {
      return undefined;
    }

    return {
      event,
      data: dataLines.join('\n'),
    };
  }

  /**
   * 提取 OpenAI 兼容接口的普通响应文本。
   *
   * Args:
   * payload: JSON 响应对象。
   *
   * Returns:
   * 返回提取出的文本。
   */
  private extractOpenAiMessageText(payload: {
    choices?: Array<{
      message?: {
        content?: string | Array<{ type?: string; text?: string }>;
      };
    }>;
  }): string | undefined {
    const content = payload.choices?.[0]?.message?.content;
    if (typeof content === 'string') {
      return content;
    }

    if (Array.isArray(content)) {
      return content
        .map((item) => (item.type === 'text' ? item.text ?? '' : ''))
        .join('');
    }

    return undefined;
  }

  /**
   * 提取 OpenAI 兼容接口的流式增量文本。
   *
   * Args:
   * payload: SSE 数据对象。
   *
   * Returns:
   * 返回增量文本。
   */
  private extractOpenAiDeltaText(payload: {
    choices?: Array<{
      delta?: {
        content?: string | Array<{ type?: string; text?: string }>;
      };
    }>;
  }): string {
    const content = payload.choices?.[0]?.delta?.content;
    if (typeof content === 'string') {
      return content;
    }

    if (Array.isArray(content)) {
      return content
        .map((item) => (item.type === 'text' ? item.text ?? '' : ''))
        .join('');
    }

    return '';
  }

  /**
   * 在非流式接口上补发一次合成增量。
   *
   * Args:
   * provider: 已解析连接。
   * role: 角色定义。
   * content: 最终输出。
   * hooks: 可选过程钩子。
   *
   * Returns:
   * 返回发送完成后的 Promise。
   */
  private async emitSyntheticDelta(
    provider: ResolvedProviderConnection,
    role: ExtendedRoleDefinition,
    modelId: string,
    content: string,
    hooks?: RoleExecutionHooks,
  ): Promise<void> {
    if (!content.trim()) {
      return;
    }

    await hooks?.onDelta?.({
      role,
      provider,
      modelId,
      text: content,
      accumulatedText: content,
      chunkIndex: 1,
    });
  }

  /**
   * 构造请求头。
   *
   * Args:
   * provider: 已解析连接。
   *
   * Returns:
   * 返回请求头对象。
   */
  private buildHeaders(
    provider: ResolvedProviderConnection,
  ): Record<string, string> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(provider.extraHeaders ?? {}),
    };

    if (provider.authScheme === 'x-api-key') {
      headers['x-api-key'] = provider.apiKey ?? '';
      return headers;
    }

    if (provider.authScheme === 'header-map') {
      headers.Authorization = provider.apiKey ?? '';
      return headers;
    }

    headers.Authorization = `Bearer ${provider.apiKey ?? ''}`;
    return headers;
  }
}