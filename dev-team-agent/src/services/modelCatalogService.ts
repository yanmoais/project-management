import type {
  ConnectionCheckResult,
  ModelCatalogEntry,
  ProviderConnection,
} from '../config/types.js';

/**
 * 模型目录发现服务。
 *
 * 负责测试连接和发现候选聊天模型。
 */
export class ModelCatalogService {
  /**
   * 测试单个供应商连接。
   *
   * Args:
   * connection: 供应商连接配置。
   * apiKey: 对应密钥。
   *
   * Returns:
   * 返回连接检测结果。
   */
  async testConnection(
    connection: ProviderConnection,
    apiKey?: string,
  ): Promise<ConnectionCheckResult> {
    if (!connection.enabled) {
      return {
        connectionId: connection.id,
        success: false,
        message: '连接未启用。',
      };
    }

    if (connection.discoveryStrategy === 'manual') {
      return {
        connectionId: connection.id,
        success: true,
        message: '当前连接使用手工模型模式，已跳过自动探测。',
      };
    }

    if (!apiKey) {
      return {
        connectionId: connection.id,
        success: false,
        message: '未配置密钥，无法测试。',
      };
    }

    try {
      const models = await this.discoverModels(connection, apiKey);
      return {
        connectionId: connection.id,
        success: true,
        message: `连接成功，发现 ${models.length} 个候选聊天模型。`,
      };
    } catch (error) {
      return {
        connectionId: connection.id,
        success: false,
        message: error instanceof Error ? error.message : '连接失败。',
      };
    }
  }

  /**
   * 发现供应商模型目录。
   *
   * Args:
   * connection: 供应商连接配置。
   * apiKey: 对应密钥。
   *
   * Returns:
   * 返回候选聊天模型数组。
   */
  async discoverModels(
    connection: ProviderConnection,
    apiKey?: string,
  ): Promise<ModelCatalogEntry[]> {
    if (connection.discoveryStrategy === 'manual') {
      throw new Error('当前连接使用手工模型模式，请手工补录模型。');
    }

    if (connection.vendorType === 'anthropic') {
      return this.getAnthropicCatalog(connection.id);
    }

    const endpoint = this.buildModelsEndpoint(connection);
    if (!endpoint) {
      throw new Error('当前连接未实现自动模型发现，请使用手工补录。');
    }

    const response = await fetch(endpoint, {
      method: 'GET',
      headers: this.buildHeaders(connection, apiKey),
    });

    if (!response.ok) {
      const message = await response.text();
      throw new Error(`模型目录请求失败 [${response.status}] ${message}`);
    }

    const payload = (await response.json()) as {
      data?: Array<Record<string, unknown>>;
      models?: Array<Record<string, unknown>>;
    };

    const items = Array.isArray(payload.data)
      ? payload.data
      : Array.isArray(payload.models)
        ? payload.models
        : [];

    if (items.length === 0) {
      throw new Error('供应商未返回可识别的模型目录。');
    }

    return items
      .map((item) => this.mapModelItem(connection.id, item))
      .filter((item) => item.supportsChat);
  }

  /**
   * 构造模型目录接口地址。
   *
   * Args:
   * connection: 供应商连接配置。
   *
   * Returns:
   * 返回目录接口地址；若不支持则返回 undefined。
   */
  private buildModelsEndpoint(
    connection: ProviderConnection,
  ): string | undefined {
    const baseUrl = connection.baseUrl.replace(/\/$/, '');

    if (connection.vendorType === 'azure-openai') {
      return undefined;
    }

    return `${baseUrl}/models`;
  }

  /**
   * 构造请求头。
   *
   * Args:
   * connection: 供应商连接配置。
   * apiKey: 对应密钥。
   *
   * Returns:
   * 返回请求头对象。
   */
  private buildHeaders(
    connection: ProviderConnection,
    apiKey?: string,
  ): Record<string, string> {
    const headers: Record<string, string> = {
      'Content-Type': 'application/json',
      ...(connection.extraHeaders ?? {}),
    };

    if (!apiKey) {
      return headers;
    }

    if (connection.authScheme === 'x-api-key') {
      headers['x-api-key'] = apiKey;
      return headers;
    }

    if (connection.authScheme === 'header-map') {
      headers.Authorization = apiKey;
      return headers;
    }

    headers.Authorization = `Bearer ${apiKey}`;
    return headers;
  }

  /**
   * 将供应商返回的模型条目映射为统一结构。
   *
   * Args:
   * providerConnectionId: 连接标识。
   * item: 原始模型目录条目。
   *
   * Returns:
   * 返回统一后的模型目录条目。
   */
  private mapModelItem(
    providerConnectionId: string,
    item: Record<string, unknown>,
  ): ModelCatalogEntry {
    const id = String(item.id ?? 'unknown-model');
    const displayName = String(item.name ?? item.id ?? 'unknown-model');
    const contextWindow =
      typeof item.context_length === 'number'
        ? item.context_length
        : typeof item.contextWindow === 'number'
          ? item.contextWindow
          : undefined;

    return {
      id,
      providerConnectionId,
      displayName,
      family: typeof item.family === 'string' ? item.family : undefined,
      owner: typeof item.owned_by === 'string'
        ? item.owned_by
        : typeof item.owner === 'string'
          ? item.owner
          : undefined,
      contextWindow,
      supportsChat: this.inferChatCapability(id),
      supportsStreaming: true,
      discoverySource: 'api',
    };
  }

  /**
   * 判断模型是否可用于聊天。
   *
   * Args:
   * modelId: 模型标识。
   *
   * Returns:
   * 若推断为聊天模型则返回 true。
   */
  private inferChatCapability(modelId: string): boolean {
    const lowered = modelId.toLowerCase();
    const blockedKeywords = [
      'embedding',
      'rerank',
      'speech',
      'tts',
      'whisper',
      'moderation',
      'image',
    ];

    return !blockedKeywords.some((keyword) => lowered.includes(keyword));
  }

  /**
   * 返回 Anthropic 静态模型目录。
   *
   * Args:
   * providerConnectionId: 连接标识。
   *
   * Returns:
   * 返回 Anthropic 默认模型列表。
   */
  private getAnthropicCatalog(
    providerConnectionId: string,
  ): ModelCatalogEntry[] {
    return [
      {
        id: 'claude-opus-4-20250514',
        providerConnectionId,
        displayName: 'Claude Opus 4',
        family: 'claude-opus',
        supportsChat: true,
        supportsStreaming: true,
        supportsReasoning: true,
        discoverySource: 'static',
      },
      {
        id: 'claude-sonnet-4-20250514',
        providerConnectionId,
        displayName: 'Claude Sonnet 4',
        family: 'claude-sonnet',
        supportsChat: true,
        supportsStreaming: true,
        supportsReasoning: true,
        discoverySource: 'static',
      },
      {
        id: 'claude-3-5-haiku-20241022',
        providerConnectionId,
        displayName: 'Claude 3.5 Haiku',
        family: 'claude-haiku',
        supportsChat: true,
        supportsStreaming: true,
        discoverySource: 'static',
      },
    ];
  }
}