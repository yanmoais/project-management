/**
 * AI 供应商统一抽象接口。
 *
 * 定义所有供应商适配器必须实现的标准接口，
 * 使上层代码无需关心具体供应商差异。
 *
 * 对应 M8 设计文档中的 2.2 「供应商接口定义」。
 */

import type { VendorType, ResolvedProviderConnection } from '../config/types.js';

/* ------------------------------------------------------------------ */
/*  请求/响应类型定义                                                    */
/* ------------------------------------------------------------------ */

/**
 * 聊天消息定义。
 */
export interface ChatMessage {
  /** 消息角色 */
  role: 'system' | 'user' | 'assistant';
  /** 消息内容 */
  content: string;
}

/**
 * 聊天补全请求参数。
 */
export interface ChatCompletionRequest {
  /** 模型 ID */
  model: string;
  /** 消息列表 */
  messages: ChatMessage[];
  /** 温度参数 */
  temperature?: number;
  /** 最大输出 Token 数 */
  maxTokens?: number;
  /** 停止序列 */
  stop?: string[];
}

/**
 * 聊天补全响应。
 */
export interface ChatCompletionResponse {
  /** 响应文本 */
  content: string;
  /** 使用统计 */
  usage?: {
    promptTokens: number;
    completionTokens: number;
    totalTokens: number;
  };
  /** 完成原因 */
  finishReason?: string;
  /** 原始响应（供调试用） */
  rawResponse?: unknown;
}

/**
 * 流式增量回调。
 */
export type StreamDeltaCallback = (delta: string, accumulatedText: string) => void;

/**
 * 模型信息定义。
 */
export interface ModelInfo {
  /** 模型 ID */
  id: string;
  /** 模型显示名 */
  name: string;
  /** 上下文窗口大小 */
  contextWindow?: number;
  /** 最大输出 Token */
  maxOutputTokens?: number;
  /** 额外元数据 */
  metadata?: Record<string, unknown>;
}

/**
 * 供应商用量信息。
 */
export interface ProviderUsageInfo {
  /** 已用请求数 */
  usedRequests: number;
  /** 最大请求数 */
  maxRequests: number;
  /** 已用 Token 数 */
  usedTokens: number;
  /** 最大 Token 数 */
  maxTokens: number;
  /** 重置时间 */
  resetAt?: string;
}

/**
 * 健康检查结果。
 */
export interface HealthCheckResult {
  /** 是否可用 */
  available: boolean;
  /** 延迟（毫秒） */
  latencyMs?: number;
  /** 错误信息 */
  error?: string;
}

/* ------------------------------------------------------------------ */
/*  AIProvider 核心接口                                                */
/* ------------------------------------------------------------------ */

/**
 * AI 供应商统一接口。
 *
 * 所有供应商适配器（OpenAI、Anthropic、DeepSeek 等）必须实现此接口。
 */
export interface AIProvider {
  /** 供应商类型标识 */
  readonly vendorType: VendorType;

  /** 供应商连接信息 */
  readonly connection: ResolvedProviderConnection;

  /**
   * 获取可用模型列表。
   *
   * 返回：
   *   ModelInfo[]: 模型列表。
   */
  listModels(): Promise<ModelInfo[]>;

  /**
   * 同步聊天补全。
   *
   * 参数：
   *   request (ChatCompletionRequest): 请求参数。
   *
   * 返回：
   *   ChatCompletionResponse: 补全响应。
   */
  chatCompletion(request: ChatCompletionRequest): Promise<ChatCompletionResponse>;

  /**
   * 流式聊天补全。
   *
   * 参数：
   *   request (ChatCompletionRequest): 请求参数。
   *   onDelta (StreamDeltaCallback): 增量回调函数。
   *
   * 返回：
   *   ChatCompletionResponse: 最终完整响应。
   */
  chatCompletionStream(
    request: ChatCompletionRequest,
    onDelta: StreamDeltaCallback,
  ): Promise<ChatCompletionResponse>;

  /**
   * 健康检查。
   *
   * 返回：
   *   HealthCheckResult: 检查结果。
   */
  healthCheck(): Promise<HealthCheckResult>;

  /**
   * 获取用量信息。
   *
   * 返回：
   *   ProviderUsageInfo | undefined: 用量信息，不支持则返回 undefined。
   */
  getUsage(): Promise<ProviderUsageInfo | undefined>;
}

/* ------------------------------------------------------------------ */
/*  供应商工厂注册                                                      */
/* ------------------------------------------------------------------ */

/** 供应商工厂函数类型 */
export type AIProviderFactory = (connection: ResolvedProviderConnection) => AIProvider;

/**
 * 供应商注册表。
 *
 * 管理所有已注册的供应商适配器工厂，
 * 通过 VendorType 查找并创建对应的适配器实例。
 */
export class ProviderRegistry {
  /** 工厂映射 */
  private factories: Map<VendorType, AIProviderFactory> = new Map();

  /**
   * 注册供应商工厂。
   *
   * 参数：
   *   vendorType (VendorType): 供应商类型。
   *   factory (AIProviderFactory): 工厂函数。
   */
  register(vendorType: VendorType, factory: AIProviderFactory): void {
    this.factories.set(vendorType, factory);
  }

  /**
   * 创建供应商实例。
   *
   * 参数：
   *   connection (ResolvedProviderConnection): 连接信息。
   *
   * 返回：
   *   AIProvider: 供应商实例。
   *
   * 异常：
   *   Error: 若对应 vendorType 未注册工厂。
   */
  create(connection: ResolvedProviderConnection): AIProvider {
    const factory = this.factories.get(connection.vendorType);
    if (!factory) {
      throw new Error(`未注册的供应商类型：${connection.vendorType}`);
    }
    return factory(connection);
  }

  /**
   * 检查指定供应商类型是否已注册。
   *
   * 参数：
   *   vendorType (VendorType): 供应商类型。
   *
   * 返回：
   *   boolean: 已注册返回 true。
   */
  has(vendorType: VendorType): boolean {
    return this.factories.has(vendorType);
  }

  /**
   * 获取所有已注册的供应商类型。
   *
   * 返回：
   *   VendorType[]: 已注册类型列表。
   */
  getRegisteredTypes(): VendorType[] {
    return [...this.factories.keys()];
  }
}
