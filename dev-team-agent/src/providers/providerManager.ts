import type {
  ProviderManagerConfig,
  ProviderQuota,
  ProviderSelection,
  ProviderSelectionStrategy,
  ResolvedProviderConnection,
} from '../config/types.js';

/**
 * 供应商配额变更事件回调。
 */
export type QuotaChangeCallback = (quota: ProviderQuota) => void;

/**
 * 供应商管理器。
 *
 * 负责多供应商连接的配额追踪、负载均衡、自动切换。
 * 适用于 Copilot 入口层 + API 执行层的多连接池场景。
 */
export class ProviderManager {
  /** 供应商配额快照缓存 */
  private readonly quotas: Map<string, ProviderQuota> = new Map();
  /** 轮询计数器 */
  private roundRobinIndex = 0;
  /** 已解析的供应商连接池 */
  private connections: ResolvedProviderConnection[] = [];
  /** 配额变更回调列表 */
  private readonly quotaCallbacks: QuotaChangeCallback[] = [];

  /**
   * 初始化供应商管理器。
   *
   * 参数：
   *   config (ProviderManagerConfig): 供应商管理配置
   */
  constructor(private readonly config: ProviderManagerConfig) {}

  /**
   * 更新可用连接池。
   *
   * 参数：
   *   connections (ResolvedProviderConnection[]): 已解析的连接列表
   * 返回：
   *   void
   */
  updateConnections(connections: ResolvedProviderConnection[]): void {
    this.connections = connections.filter(
      (conn) => conn.enabled && conn.apiKey,
    );
  }

  /**
   * 获取当前可用连接列表。
   *
   * 返回：
   *   ResolvedProviderConnection[]: 已缓存的可用连接
   */
  getConnections(): ResolvedProviderConnection[] {
    return [...this.connections];
  }

  /**
   * 根据策略选择供应商连接。
   *
   * 参数：
   *   preferredConnectionId (string | undefined): 指定的首选连接 ID（可选）
   * 返回：
   *   ProviderSelection: 选中的连接及原因
   */
  selectProvider(preferredConnectionId?: string): ProviderSelection {
    if (this.connections.length === 0) {
      throw new Error('无可用供应商连接，请先在配置中心添加并启用连接。');
    }

    /* 如果指定了首选连接且可用，直接返回 */
    if (preferredConnectionId) {
      const preferred = this.connections.find(
        (c) => c.id === preferredConnectionId,
      );
      if (preferred && this.hasAvailableQuota(preferred.id)) {
        return {
          connection: preferred,
          modelId: '',
          reason: `使用指定连接：${preferred.name}`,
        };
      }
    }

    /* 按策略选择 */
    return this.selectByStrategy(this.config.selectionStrategy);
  }

  /**
   * 在指定候选连接集合中选择供应商。
   *
   * 参数：
   *   candidateConnectionIds (string[]): 候选连接 ID 列表
   *   preferredConnectionId (string | undefined): 可选首选连接
   * 返回：
   *   ProviderSelection: 选中的连接及原因
   */
  selectProviderFromCandidates(
    candidateConnectionIds: string[],
    preferredConnectionId?: string,
  ): ProviderSelection {
    const candidateIdSet = new Set(candidateConnectionIds);
    const candidates = this.connections.filter((item) => candidateIdSet.has(item.id));

    if (candidates.length === 0) {
      return this.selectProvider(preferredConnectionId);
    }

    if (preferredConnectionId) {
      const preferred = candidates.find((item) => item.id === preferredConnectionId);
      if (preferred && this.hasAvailableQuota(preferred.id)) {
        return {
          connection: preferred,
          modelId: '',
          reason: `候选池命中首选连接：${preferred.name}`,
        };
      }
    }

    return this.selectByStrategy(this.config.selectionStrategy, candidates);
  }

  /**
  * 为并行分支分配不同的供应商连接（主连接 / 备连接交替）。
   *
   * 参数：
   *   branchCount (number): 并行分支数量
   * 返回：
   *   ResolvedProviderConnection[]: 每个分支对应的连接
   */
  assignParallelProviders(branchCount: number): ResolvedProviderConnection[] {
    const primary = this.connections.find(
      (c) => c.id === this.config.primaryConnectionId,
    );
    const secondary = this.config.secondaryConnectionId
      ? this.connections.find(
          (c) => c.id === this.config.secondaryConnectionId,
        )
      : undefined;

    const assignments: ResolvedProviderConnection[] = [];
    for (let i = 0; i < branchCount; i++) {
      if (secondary && i % 2 === 1 && this.hasAvailableQuota(secondary.id)) {
        assignments.push(secondary);
      } else if (primary && this.hasAvailableQuota(primary.id)) {
        assignments.push(primary);
      } else {
        /* 所有首选连接配额不足时，选择配额最充裕的 */
        const fallback = this.selectLeastUsed();
        assignments.push(fallback.connection);
      }
    }
    return assignments;
  }

  /**
   * 记录一次请求消耗。
   *
   * 参数：
   *   connectionId (string): 连接 ID
   *   tokensUsed (number): 本次消耗的 Token 数
   * 返回：
   *   void
   */
  recordUsage(connectionId: string, tokensUsed: number): void {
    const quota = this.getOrCreateQuota(connectionId);
    quota.usedRequests += 1;
    quota.usedTokens += tokensUsed;
    quota.lastUpdatedAt = Date.now();
    this.quotas.set(connectionId, quota);

    /* 检查配额警告 */
    if (this.isQuotaLow(quota)) {
      for (const callback of this.quotaCallbacks) {
        callback(quota);
      }
    }
  }

  /**
   * 注册配额变更回调。
   *
   * 参数：
   *   callback (QuotaChangeCallback): 回调函数
   * 返回：
   *   void
   */
  onQuotaChange(callback: QuotaChangeCallback): void {
    this.quotaCallbacks.push(callback);
  }

  /**
   * 获取指定连接的配额快照。
   *
   * 参数：
   *   connectionId (string): 连接 ID
   * 返回：
   *   ProviderQuota: 配额快照
   */
  getQuota(connectionId: string): ProviderQuota {
    return this.getOrCreateQuota(connectionId);
  }

  /**
   * 获取所有连接的配额快照。
   *
   * 返回：
   *   ProviderQuota[]: 配额快照列表
   */
  getAllQuotas(): ProviderQuota[] {
    return this.connections.map((c) => this.getOrCreateQuota(c.id));
  }

  /**
   * 重置指定连接的配额统计。
   *
   * 参数：
   *   connectionId (string): 连接 ID
   * 返回：
   *   void
   */
  resetQuota(connectionId: string): void {
    this.quotas.delete(connectionId);
  }

  /**
   * 按策略选择供应商。
   *
   * 参数：
   *   strategy (ProviderSelectionStrategy): 选择策略
   * 返回：
   *   ProviderSelection: 选中结果
   */
  private selectByStrategy(
    strategy: ProviderSelectionStrategy,
    candidates: ResolvedProviderConnection[] = this.connections,
  ): ProviderSelection {
    switch (strategy) {
      case 'round-robin':
        return this.selectRoundRobin(candidates);
      case 'least-used':
        return this.selectLeastUsed(candidates);
      case 'primary-fallback':
        return this.selectPrimaryFallback(candidates);
      default:
        return this.selectPrimaryFallback(candidates);
    }
  }

  /**
   * 轮询策略选择。
   *
   * 返回：
   *   ProviderSelection: 选中结果
   */
  private selectRoundRobin(
    candidates: ResolvedProviderConnection[] = this.connections,
  ): ProviderSelection {
    const available = candidates.filter((c) =>
      this.hasAvailableQuota(c.id),
    );
    if (available.length === 0) {
      /* 所有连接配额耗尽时，回退到第一个连接 */
      return {
        connection: candidates[0],
        modelId: '',
        reason: '所有连接配额已耗尽，使用第一个连接。',
      };
    }

    const selected = available[this.roundRobinIndex % available.length];
    this.roundRobinIndex += 1;
    return {
      connection: selected,
      modelId: '',
      reason: `轮询选择：${selected.name}（第 ${this.roundRobinIndex} 次）`,
    };
  }

  /**
   * 最少使用策略选择。
   *
   * 返回：
   *   ProviderSelection: 选中结果
   */
  private selectLeastUsed(
    candidates: ResolvedProviderConnection[] = this.connections,
  ): ProviderSelection {
    let minUsage = Number.MAX_SAFE_INTEGER;
    let selected = candidates[0];

    for (const conn of candidates) {
      const quota = this.getOrCreateQuota(conn.id);
      if (quota.usedRequests < minUsage && this.hasAvailableQuota(conn.id)) {
        minUsage = quota.usedRequests;
        selected = conn;
      }
    }

    return {
      connection: selected,
      modelId: '',
      reason: `最少使用选择：${selected.name}（已用 ${minUsage} 次）`,
    };
  }

  /**
   * 主连接优先策略选择。
   *
   * 返回：
   *   ProviderSelection: 选中结果
   */
  private selectPrimaryFallback(
    candidates: ResolvedProviderConnection[] = this.connections,
  ): ProviderSelection {
    const primary = candidates.find(
      (c) => c.id === this.config.primaryConnectionId,
    );

    if (primary && this.hasAvailableQuota(primary.id)) {
      return {
        connection: primary,
        modelId: '',
        reason: `主连接可用：${primary.name}`,
      };
    }

    /* 主连接不可用，尝试副连接 */
    if (this.config.secondaryConnectionId) {
      const secondary = this.connections.find(
        (c) => c.id === this.config.secondaryConnectionId,
      );
      if (secondary && candidates.some((item) => item.id === secondary.id) && this.hasAvailableQuota(secondary.id)) {
        return {
          connection: secondary,
          modelId: '',
          reason: `主连接配额不足，切换到备连接：${secondary.name}`,
        };
      }
    }

    /* 所有首选连接不可用时，选择任意可用连接 */
    const fallback = candidates.find((c) =>
      this.hasAvailableQuota(c.id),
    );
    if (fallback) {
      return {
        connection: fallback,
        modelId: '',
        reason: `主备连接均不可用，回退到：${fallback.name}`,
      };
    }

    /* 完全无可用配额，返回主连接 */
    return {
      connection: primary ?? candidates[0],
      modelId: '',
      reason: '所有连接配额已耗尽，使用主连接。',
    };
  }

  /**
   * 检查连接是否有可用配额。
   *
   * 参数：
   *   connectionId (string): 连接 ID
   * 返回：
   *   boolean: 是否有可用配额
   */
  private hasAvailableQuota(connectionId: string): boolean {
    const quota = this.quotas.get(connectionId);
    if (!quota) {
      return true;
    }

    /* 检查配额重置 */
    if (quota.resetAt && new Date(quota.resetAt).getTime() <= Date.now()) {
      this.quotas.delete(connectionId);
      return true;
    }

    if (quota.maxRequests > 0 && quota.usedRequests >= quota.maxRequests) {
      return false;
    }
    if (quota.maxTokens > 0 && quota.usedTokens >= quota.maxTokens) {
      return false;
    }
    return true;
  }

  /**
   * 判断配额是否低于警告阈值。
   *
   * 参数：
   *   quota (ProviderQuota): 配额快照
   * 返回：
   *   boolean: 是否低于警告阈值
   */
  private isQuotaLow(quota: ProviderQuota): boolean {
    const threshold = this.config.quotaWarningThreshold / 100;

    if (quota.maxRequests > 0) {
      const remaining = 1 - quota.usedRequests / quota.maxRequests;
      if (remaining <= threshold) {
        return true;
      }
    }
    if (quota.maxTokens > 0) {
      const remaining = 1 - quota.usedTokens / quota.maxTokens;
      if (remaining <= threshold) {
        return true;
      }
    }
    return false;
  }

  /**
   * 获取或创建配额快照。
   *
   * 参数：
   *   connectionId (string): 连接 ID
   * 返回：
   *   ProviderQuota: 配额快照
   */
  private getOrCreateQuota(connectionId: string): ProviderQuota {
    const existing = this.quotas.get(connectionId);
    if (existing) {
      return existing;
    }

    const fresh: ProviderQuota = {
      connectionId,
      usedRequests: 0,
      maxRequests: 0,
      usedTokens: 0,
      maxTokens: 0,
      lastUpdatedAt: Date.now(),
    };
    this.quotas.set(connectionId, fresh);
    return fresh;
  }
}
