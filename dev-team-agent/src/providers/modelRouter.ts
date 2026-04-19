import type {
  ExecutionPoolDefinition,
  ExtendedRoleDefinition,
  ModelRouteRule,
  ModelTier,
  ProviderSelection,
} from '../config/types.js';
import type { ProviderManager } from './providerManager.js';

/**
 * 模型路由请求选项。
 */
export interface ModelRouteRequestOptions {
  /** 本次路由需要排除的连接 ID 列表。 */
  excludedConnectionIds?: string[];
}

/**
 * 模型路由器。
 *
 * 根据角色的 preferredModelTier 和用户配置的路由规则，
 * 自动为角色选择最合适的供应商连接和模型。
 * 支持层级升降级、回退和手动覆盖。
 */
export class ModelRouter {
  /** 路由规则表 */
  private readonly rules: Map<ModelTier, ModelRouteRule> = new Map();
  /** 执行池表 */
  private readonly executionPools: Map<string, ExecutionPoolDefinition> = new Map();

  /**
   * 初始化模型路由器。
   *
   * 参数：
   *   providerManager (ProviderManager): 供应商管理器实例
   */
  constructor(private readonly providerManager: ProviderManager) {}

  /**
   * 配置路由规则。
   *
   * 参数：
   *   rules (ModelRouteRule[]): 路由规则列表
   * 返回：
   *   void
   */
  configureRules(rules: ModelRouteRule[]): void {
    this.rules.clear();
    for (const rule of rules) {
      this.rules.set(rule.tier, rule);
    }
  }

  /**
   * 配置执行池。
   *
   * 参数：
   *   pools (ExecutionPoolDefinition[]): 执行池列表
   * 返回：
   *   void
   */
  configureExecutionPools(pools: ExecutionPoolDefinition[]): void {
    this.executionPools.clear();
    for (const pool of pools) {
      this.executionPools.set(pool.id, pool);
    }
  }

  /**
   * 为角色路由到最佳供应商和模型。
   *
   * 路由优先级：
   * 1. 角色自身绑定了 providerConnectionId + modelId → 直接使用
   * 2. 角色有 preferredModelTier → 查路由规则表匹配
   * 3. 路由规则表命中 → 使用首选连接+模型，配额不足时回退
   * 4. 以上均不命中 → 由 ProviderManager 按默认策略选择
   *
   * 参数：
   *   role (ExtendedRoleDefinition): 扩展角色定义
   * 返回：
   *   ProviderSelection: 选中的连接和模型
   */
  routeForRole(
    role: ExtendedRoleDefinition,
    options?: ModelRouteRequestOptions,
  ): ProviderSelection {
    const excludedConnectionIds = new Set(options?.excludedConnectionIds ?? []);

    /* 优先级 1：角色显式使用固定连接和模型 */
    if ((role.routingMode ?? 'fixed') === 'fixed' && role.providerConnectionId && role.modelId) {
      if (excludedConnectionIds.has(role.providerConnectionId)) {
        throw new Error(`角色固定连接 ${role.providerConnectionId} 已被排除，无法继续路由。`);
      }

      const selection = this.providerManager.selectProvider(
        role.providerConnectionId,
      );
      return {
        ...selection,
        routingMode: 'fixed',
        modelId: role.modelId,
        reason: `角色已绑定连接 ${role.providerConnectionId} / 模型 ${role.modelId}`,
      };
    }

    /* 优先级 2：角色显式使用执行池 */
    if (role.executionPoolId) {
      return this.resolvePool(
        role.executionPoolId,
        role.preferredModelTier ?? 'standard',
        role.modelId || undefined,
        undefined,
        excludedConnectionIds,
      );
    }

    /* 优先级 3：角色有推荐层级，查路由规则 */
    const tier = role.preferredModelTier ?? 'standard';
    const rule = this.rules.get(tier);

    if (rule) {
      return this.resolveRouteRule(
        rule,
        tier,
        role.modelId || undefined,
        excludedConnectionIds,
      );
    }

    /* 优先级 4：无规则命中，由 ProviderManager 按默认策略选择 */
    const fallbackSelection = this.selectProviderWithExclusions(
      role.providerConnectionId || undefined,
      excludedConnectionIds,
    );
    return {
      ...fallbackSelection,
      routingMode: 'fixed',
      modelId: role.modelId || '',
      reason: `层级 ${tier} 无路由规则，使用默认策略：${fallbackSelection.reason}`,
    };
  }

  /**
   * 为指定层级直接路由（不关联角色）。
   *
   * 参数：
   *   tier (ModelTier): 模型层级
   * 返回：
   *   ProviderSelection: 选中结果
   */
  routeByTier(tier: ModelTier): ProviderSelection {
    const rule = this.rules.get(tier);
    if (rule) {
      return this.resolveRouteRule(rule, tier);
    }

    /* 无匹配规则，降级处理 */
    const fallbackTier = this.findFallbackTier(tier);
    if (fallbackTier) {
      const fallbackRule = this.rules.get(fallbackTier);
      if (fallbackRule) {
        return {
          ...this.resolveRouteRule(fallbackRule, fallbackTier),
          reason: `层级 ${tier} 无路由规则，降级到 ${fallbackTier}`,
        };
      }
    }

    const fallbackSelection = this.providerManager.selectProvider();
    return {
      ...fallbackSelection,
      routingMode: 'fixed',
      reason: `层级 ${tier} 无路由规则，使用默认策略：${fallbackSelection.reason}`,
    };
  }

  /**
   * 获取所有已配置的路由规则。
   *
   * 返回：
   *   ModelRouteRule[]: 路由规则列表
   */
  getConfiguredRules(): ModelRouteRule[] {
    return Array.from(this.rules.values());
  }

  /**
   * 获取所有已配置的执行池。
   *
   * 返回：
   *   ExecutionPoolDefinition[]: 执行池列表
   */
  getConfiguredExecutionPools(): ExecutionPoolDefinition[] {
    return Array.from(this.executionPools.values());
  }

  /**
   * 解析单条路由规则，返回供应商选择结果。
   *
   * 参数：
   *   rule (ModelRouteRule): 路由规则
   *   tier (ModelTier): 对应层级
   * 返回：
   *   ProviderSelection: 选中结果
   */
  private resolveRouteRule(
    rule: ModelRouteRule,
    tier: ModelTier,
    overrideModelId?: string,
    excludedConnectionIds: Set<string> = new Set(),
  ): ProviderSelection {
    let poolFallbackPrefix = '';

    if (rule.preferredPoolId) {
      try {
        return this.resolvePool(
          rule.preferredPoolId,
          tier,
          overrideModelId,
          rule.fallbackPoolId,
          excludedConnectionIds,
        );
      } catch (error) {
        const detail = error instanceof Error ? error.message : `执行池 ${rule.preferredPoolId} 不可用。`;
        poolFallbackPrefix = `${detail} `;
      }
    }

    /* 尝试首选连接 */
    if (rule.preferredConnectionId && !excludedConnectionIds.has(rule.preferredConnectionId)) {
      try {
        const primary = this.selectProviderWithExclusions(
          rule.preferredConnectionId,
          excludedConnectionIds,
        );
        return {
          ...primary,
          routingMode: 'fixed',
          modelId: overrideModelId || rule.preferredModelId || '',
          reason:
            `${poolFallbackPrefix}层级 ${tier} 首选路由：` +
            `${primary.connection.name} / ${overrideModelId || rule.preferredModelId || '未指定模型'}`,
        };
      } catch {
        /* 首选不可用，尝试回退 */
      }
    }

    /* 尝试回退连接 */
    if (
      rule.fallbackConnectionId
      && rule.fallbackModelId
      && !excludedConnectionIds.has(rule.fallbackConnectionId)
    ) {
      try {
        const fallback = this.selectProviderWithExclusions(
          rule.fallbackConnectionId,
          excludedConnectionIds,
        );
        return {
          ...fallback,
          routingMode: 'fixed',
          modelId: overrideModelId || rule.fallbackModelId,
          reason:
            `${poolFallbackPrefix}层级 ${tier} 回退路由：` +
            `${fallback.connection.name} / ${overrideModelId || rule.fallbackModelId}`,
        };
      } catch {
        /* 回退也不可用 */
      }
    }

    /* 全部不可用，由 ProviderManager 兜底 */
    const lastResort = this.selectProviderWithExclusions(undefined, excludedConnectionIds);
    return {
      ...lastResort,
      routingMode: 'fixed',
      modelId: overrideModelId || rule.preferredModelId || '',
      reason:
        `${poolFallbackPrefix}层级 ${tier} 首选及回退均不可用，` +
        `兜底选择：${lastResort.connection.name}`,
    };
  }

  /**
   * 解析执行池并返回最终选择。
   *
   * 参数：
   *   poolId (string): 执行池 ID
   *   tier (ModelTier): 当前层级
   *   overrideModelId (string | undefined): 可选模型覆盖
   *   fallbackPoolId (string | undefined): 可选回退池
   * 返回：
   *   ProviderSelection: 选中结果
   */
  private resolvePool(
    poolId: string,
    tier: ModelTier,
    overrideModelId?: string,
    fallbackPoolId?: string,
    excludedConnectionIds: Set<string> = new Set(),
  ): ProviderSelection {
    const pool = this.executionPools.get(poolId);
    if (!pool || pool.enabled === false || pool.providerConnectionIds.length === 0) {
      if (fallbackPoolId && fallbackPoolId !== poolId) {
        const fallbackSelection = this.resolvePool(
          fallbackPoolId,
          tier,
          overrideModelId,
          undefined,
          excludedConnectionIds,
        );
        return {
          ...fallbackSelection,
          reason: `层级 ${tier} 执行池 ${poolId} 不可用，已回退。${fallbackSelection.reason}`,
        };
      }

      throw new Error(`执行池 ${poolId} 不可用。`);
    }

    try {
      const candidateConnectionIds = pool.providerConnectionIds.filter(
        (connectionId) => !excludedConnectionIds.has(connectionId),
      );
      if (candidateConnectionIds.length === 0) {
        throw new Error(`执行池 ${pool.name} 中没有可用连接。`);
      }

      const selection = this.providerManager.selectProviderFromCandidates(
        candidateConnectionIds,
        candidateConnectionIds[0],
      );
      const modelId = overrideModelId || pool.defaultModelId;
      return {
        ...selection,
        routingMode: 'pool',
        executionPoolId: pool.id,
        executionPoolName: pool.name,
        modelId,
        reason: `层级 ${tier} 命中执行池：${pool.name} → ${selection.connection.name} / ${modelId}`,
      };
    } catch {
      if (pool.fallbackPoolId && pool.fallbackPoolId !== pool.id) {
        const fallbackSelection = this.resolvePool(
          pool.fallbackPoolId,
          tier,
          overrideModelId,
          fallbackPoolId,
          excludedConnectionIds,
        );
        return {
          ...fallbackSelection,
          reason: `层级 ${tier} 执行池 ${pool.name} 无可用连接，已回退。${fallbackSelection.reason}`,
        };
      }

      if (fallbackPoolId && fallbackPoolId !== pool.id) {
        const fallbackSelection = this.resolvePool(
          fallbackPoolId,
          tier,
          overrideModelId,
          undefined,
          excludedConnectionIds,
        );
        return {
          ...fallbackSelection,
          reason: `层级 ${tier} 执行池 ${pool.name} 无可用连接，已回退。${fallbackSelection.reason}`,
        };
      }

      throw new Error(`执行池 ${pool.name} 中没有可用连接。`);
    }
  }

  /**
   * 在排除指定连接后选择可用连接。
   *
   * 参数：
   *   preferredConnectionId (string | undefined): 首选连接 ID
   *   excludedConnectionIds (Set<string>): 排除集合
   * 返回：
   *   ProviderSelection: 选中结果
   */
  private selectProviderWithExclusions(
    preferredConnectionId: string | undefined,
    excludedConnectionIds: Set<string>,
  ): ProviderSelection {
    const candidateConnectionIds = this.providerManager
      .getConnections()
      .map((item) => item.id)
      .filter((connectionId) => !excludedConnectionIds.has(connectionId));

    if (candidateConnectionIds.length === 0) {
      throw new Error('排除已失败连接后，没有剩余可用连接。');
    }

    const preferred = preferredConnectionId && !excludedConnectionIds.has(preferredConnectionId)
      ? preferredConnectionId
      : undefined;

    return this.providerManager.selectProviderFromCandidates(
      candidateConnectionIds,
      preferred,
    );
  }

  /**
   * 查找降级层级。
   * premium → standard → light 方向降级。
   *
   * 参数：
   *   tier (ModelTier): 当前层级
   * 返回：
   *   ModelTier | undefined: 降级后的层级
   */
  private findFallbackTier(tier: ModelTier): ModelTier | undefined {
    const tierOrder: ModelTier[] = ['premium', 'standard', 'light'];
    const currentIndex = tierOrder.indexOf(tier);
    if (currentIndex < 0 || currentIndex >= tierOrder.length - 1) {
      return undefined;
    }
    return tierOrder[currentIndex + 1];
  }
}
