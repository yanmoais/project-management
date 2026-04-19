import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import * as vscode from 'vscode';
import {
  BUILTIN_ROLE_IDS,
  DEFAULT_EXECUTION_POOL_IDS,
  DEFAULT_PRESET_MODEL_ID,
  createDefaultConfig,
} from '../templates/defaults.js';
import { applyAutoLayoutToWorkflow } from '../workflow/layout.js';
import type {
  DevTeamStoredConfig,
  ExecutionPoolDefinition,
  ExtendedRoleDefinition,
  ModelRouteRule,
  ProviderConnection,
  RoleCapabilityTags,
  RuntimePayload,
  WorkflowDefinition,
} from './types.js';
import { normalizeExecutionMode } from './types.js';

const BUILTIN_ROLE_ID_SET = new Set<string>(BUILTIN_ROLE_IDS);

/**
 * 配置管理器。
 *
 * 负责普通配置读写、密钥安全存储和运行时配置拼装。
 */
export class ConfigManager {
  private readonly configFilePath: string;

  /**
   * 初始化配置管理器。
   *
   * Args:
   * context: 扩展上下文。
   */
  constructor(private readonly context: vscode.ExtensionContext) {
    this.configFilePath = path.join(
      this.context.globalStorageUri.fsPath,
      'devteam.config.json',
    );
  }

  /**
   * 初始化配置目录和默认配置。
   *
   * Returns:
   * 返回是否创建了全新默认配置。
   */
  async initialize(): Promise<boolean> {
    await fs.mkdir(this.context.globalStorageUri.fsPath, { recursive: true });

    try {
      await fs.access(this.configFilePath);
      return false;
    } catch {
      const fallback = this.normalizeConfig(createDefaultConfig());
      this.validateConfig(fallback);
      await fs.writeFile(
        this.configFilePath,
        JSON.stringify(fallback, null, 2),
        'utf8',
      );
      return true;
    }
  }

  /**
   * 读取当前配置。
   *
   * Returns:
   * 返回当前存储配置。
   */
  async loadConfig(): Promise<DevTeamStoredConfig> {
    try {
      const raw = await fs.readFile(this.configFilePath, 'utf8');
      const parsed = JSON.parse(raw) as DevTeamStoredConfig;
      const normalized = this.normalizeConfig(parsed);
      this.validateConfig(normalized);

      if (JSON.stringify(parsed) !== JSON.stringify(normalized)) {
        await fs.writeFile(
          this.configFilePath,
          JSON.stringify(normalized, null, 2),
          'utf8',
        );
      }

      return normalized;
    } catch {
      const fallback = this.normalizeConfig(createDefaultConfig());
      this.validateConfig(fallback);
      await fs.mkdir(this.context.globalStorageUri.fsPath, { recursive: true });
      await fs.writeFile(
        this.configFilePath,
        JSON.stringify(fallback, null, 2),
        'utf8',
      );
      return fallback;
    }
  }

  /**
   * 保存普通配置并同步密钥变更。
   *
   * Args:
   * config: 需要保存的配置对象。
   * secretUpdates: 连接密钥更新映射。值为空字符串表示不更新，值为 __DELETE__ 表示删除。
   *
   * Returns:
   * 返回保存完成后的 Promise。
   */
  async saveConfig(
    config: DevTeamStoredConfig,
    secretUpdates: Record<string, string> = {},
  ): Promise<void> {
    const previous = await this.loadConfig().catch(() => createDefaultConfig());
    const migrationPlan = this.planSecretMigrations(previous, config.providers);
    const normalized = this.normalizeConfig(config);
    this.validateConfig(normalized);
    const nextProviderIds = new Set(normalized.providers.map((item) => item.id));

    await fs.writeFile(
      this.configFilePath,
      JSON.stringify(normalized, null, 2),
      'utf8',
    );

    for (const migration of migrationPlan) {
      const requestedSecret = secretUpdates[migration.newId];
      if (requestedSecret && requestedSecret !== '__DELETE__') {
        continue;
      }

      const previousSecret = await this.context.secrets.get(
        this.buildSecretKey(migration.oldId),
      );
      if (previousSecret) {
        await this.context.secrets.store(
          this.buildSecretKey(migration.newId),
          previousSecret,
        );
      }
    }

    for (const item of previous.providers) {
      if (!nextProviderIds.has(item.id)) {
        await this.context.secrets.delete(this.buildSecretKey(item.id));
      }
    }

    for (const [connectionId, value] of Object.entries(secretUpdates)) {
      if (value === '__DELETE__') {
        await this.context.secrets.delete(this.buildSecretKey(connectionId));
        continue;
      }

      if (value.trim()) {
        await this.context.secrets.store(
          this.buildSecretKey(connectionId),
          value.trim(),
        );
      }
    }
  }

  /**
   * 获取指定连接的密钥。
   *
   * Args:
   * connectionId: 连接标识。
   *
   * Returns:
   * 返回密钥字符串；若不存在则返回 undefined。
   */
  async getConnectionSecret(
    connectionId: string,
  ): Promise<string | undefined> {
    return this.context.secrets.get(this.buildSecretKey(connectionId));
  }

  /**
   * 获取多个连接的密钥存在状态。
   *
   * Args:
   * connectionIds: 连接标识列表。
   *
   * Returns:
   * 返回每个连接是否已保存密钥的映射。
   */
  async listSecretStatus(
    connectionIds: string[],
  ): Promise<Record<string, boolean>> {
    const result: Record<string, boolean> = {};

    for (const connectionId of connectionIds) {
      result[connectionId] = Boolean(
        await this.context.secrets.get(this.buildSecretKey(connectionId)),
      );
    }

    return result;
  }

  /**
   * 构造 MCP 子进程可直接消费的运行时配置。
   *
   * Returns:
   * 返回带解密密钥的运行时配置。
   */
  async buildRuntimePayload(): Promise<RuntimePayload> {
    const config = await this.loadConfig();
    const providers = await Promise.all(
      config.providers.map(async (item) => ({
        ...item,
        apiKey: await this.getConnectionSecret(item.id),
      })),
    );

    return {
      ...config,
      providers,
      generatedAt: new Date().toISOString(),
      workspaceFolders: [],
      isWorkspaceTrusted: false,
    };
  }

  /**
   * 获取配置文件路径。
   *
   * Returns:
   * 返回配置文件绝对路径。
   */
  getConfigFilePath(): string {
    return this.configFilePath;
  }

  /**
   * 构造密钥存储键名。
   *
   * Args:
   * connectionId: 连接标识。
   *
   * Returns:
   * 返回密钥键名。
   */
  private buildSecretKey(connectionId: string): string {
    return `devteam.provider.${connectionId}`;
  }

  /**
   * 归一化配置，补齐新版本默认模板中的缺失项。
   *
   * Args:
   * config: 原始配置对象。
   *
   * Returns:
   * 返回归一化后的配置对象。
   */
  private normalizeConfig(config: DevTeamStoredConfig): DevTeamStoredConfig {
    const defaults = createDefaultConfig();
    const providers = Array.isArray(config.providers)
      ? config.providers.map((item) => this.normalizeProvider(item))
      : defaults.providers.map((item) => this.normalizeProvider(item));
    const providerIds = new Set(providers.map((item) => item.id));
    const defaultRoleMap = new Map(
      defaults.roles.map((item) => [item.id, item]),
    );
    const roles = Array.isArray(config.roles)
      ? config.roles.map((item) => this.normalizeRole(item, defaultRoleMap.get(item.id)))
      : defaults.roles.map((item) => this.normalizeRole(item, item));
    const workflows = Array.isArray(config.workflows)
      ? config.workflows.map((item) => this.normalizeWorkflow(item))
      : defaults.workflows;
    const rawCatalog =
      config.modelCatalog && typeof config.modelCatalog === 'object'
        ? config.modelCatalog
        : defaults.modelCatalog;
    const modelCatalog = Object.fromEntries(
      Object.entries(rawCatalog)
        .filter(([providerId]) => providerIds.has(providerId))
        .map(([providerId, items]) => [
          providerId,
          Array.isArray(items)
            ? items.map((item) => ({
                ...item,
                providerConnectionId: providerId,
              }))
            : [],
        ]),
    );
    const settings = {
      ...defaults.settings,
      ...(config.settings ?? {}),
      executionMode: normalizeExecutionMode(
        config.settings?.executionMode ?? defaults.settings.executionMode,
      ),
      defaultSelectionStrategy:
        config.settings?.defaultSelectionStrategy
        ?? defaults.settings.defaultSelectionStrategy,
      executionPools: this.normalizeExecutionPools(
        config.settings?.executionPools ?? defaults.settings.executionPools,
        providers,
      ),
      modelRouteRules: this.normalizeModelRouteRules(
        config.settings?.modelRouteRules ?? defaults.settings.modelRouteRules,
      ),
      commandAllowList: Array.isArray(config.settings?.commandAllowList)
        ? [...config.settings.commandAllowList]
        : [...defaults.settings.commandAllowList],
    };

    const enabledWorkflows = workflows.filter((item) => item.enabled !== false);
    if (
      !workflows.some(
        (item) =>
          item.id === settings.defaultWorkflowId && item.enabled !== false,
      )
    ) {
      settings.defaultWorkflowId =
        enabledWorkflows[0]?.id ?? workflows[0]?.id ?? '';
    }

    const normalizedRoles = roles.map((item) => {
      if (item.modelId?.trim()) {
        return item;
      }

      const fallbackModelId = this.resolveFallbackModelId(
        item.providerConnectionId,
        roles,
        modelCatalog,
      );
      if (!fallbackModelId) {
        return item;
      }

      return {
        ...item,
        modelId: fallbackModelId,
      };
    });

    return {
      version: defaults.version,
      providers,
      roles: normalizedRoles,
      workflows,
      modelCatalog,
      settings,
    };
  }

  /**
   * 为未绑定模型的角色选择回填模型。
   *
   * Args:
   * providerConnectionId: 当前连接标识。
   * roles: 当前角色列表。
   * modelCatalog: 当前模型目录。
   *
   * Returns:
   * 返回可复用的模型标识；若不存在则返回 undefined。
   */
  private resolveFallbackModelId(
    providerConnectionId: string,
    roles: DevTeamStoredConfig['roles'],
    modelCatalog: DevTeamStoredConfig['modelCatalog'],
  ): string | undefined {
    if (providerConnectionId === 'openrouter-main') {
      return DEFAULT_PRESET_MODEL_ID;
    }

    const existingRoleModelId = roles.find(
      (item) =>
        item.providerConnectionId === providerConnectionId
        && Boolean(item.modelId?.trim()),
    )?.modelId?.trim();

    if (existingRoleModelId) {
      return existingRoleModelId;
    }

    const catalogModelId = modelCatalog[providerConnectionId]
      ?.find((item) => item.supportsChat !== false && Boolean(item.id?.trim()))
      ?.id
      ?.trim();

    return catalogModelId || undefined;
  }

  /**
   * 归一化扩展角色配置。
   *
   * Args:
   * role: 原始角色配置。
   *
   * Returns:
   * 返回归一化后的角色配置。
   */
  private normalizeRole(
    role: ExtendedRoleDefinition,
    defaultRole?: ExtendedRoleDefinition,
  ): ExtendedRoleDefinition {
    const preferredTier = role.preferredModelTier ?? 'standard';
    const shouldUsePool =
      role.routingMode === 'pool'
      || Boolean(role.executionPoolId)
      || (
        BUILTIN_ROLE_ID_SET.has(role.id)
        && role.providerConnectionId === 'openrouter-main'
      );

    return {
      ...role,
      reviewTargets: Array.isArray(role.reviewTargets)
        ? [...role.reviewTargets]
        : undefined,
      capabilityTags: this.mergeRoleCapabilityTags(
        role.capabilityTags,
        defaultRole?.capabilityTags,
      ),
      routingMode: shouldUsePool ? 'pool' : 'fixed',
      executionPoolId: shouldUsePool
        ? (role.executionPoolId || this.resolveDefaultExecutionPoolId(preferredTier))
        : undefined,
      preferredModelTier: preferredTier,
    };
  }

  /**
   * 合并角色能力标签，保留用户已有配置并补齐新版默认能力。
   *
   * Args:
   * current: 当前配置中的能力标签。
   * fallback: 默认配置中的能力标签。
   *
   * Returns:
   * 返回合并后的能力标签。
   */
  private mergeRoleCapabilityTags(
    current?: RoleCapabilityTags,
    fallback?: RoleCapabilityTags,
  ): RoleCapabilityTags | undefined {
    if (!current && !fallback) {
      return undefined;
    }

    return {
      lanes: this.mergeRoleTagArray(current?.lanes, fallback?.lanes),
      functions: this.mergeRoleTagArray(current?.functions, fallback?.functions),
      expertise: this.mergeRoleTagArray(current?.expertise, fallback?.expertise),
      outputArtifacts: this.mergeRoleTagArray(
        current?.outputArtifacts,
        fallback?.outputArtifacts,
      ),
      inputArtifacts: this.mergeRoleTagArray(
        current?.inputArtifacts,
        fallback?.inputArtifacts,
      ),
    };
  }

  /**
   * 合并字符串标签数组并去重。
   *
   * Args:
   * current: 当前标签数组。
   * fallback: 默认标签数组。
   *
   * Returns:
   * 返回合并后的标签数组。
   */
  private mergeRoleTagArray<T extends string>(
    current?: readonly T[],
    fallback?: readonly T[],
  ): T[] {
    return Array.from(
      new Set(
        [...(current ?? []), ...(fallback ?? [])].filter(
          (item): item is T => typeof item === 'string' && Boolean(item.trim()),
        ),
      ),
    );
  }

  /**
   * 归一化执行池配置。
   *
   * Args:
   * pools: 原始执行池列表。
   * providers: 已归一化连接列表。
   *
   * Returns:
   * 返回归一化后的执行池列表。
   */
  private normalizeExecutionPools(
    pools: ExecutionPoolDefinition[],
    providers: ProviderConnection[],
  ): ExecutionPoolDefinition[] {
    const availableProviderIds = providers.map((item) => item.id);

    return pools.map((pool) => {
      const providerConnectionIds = Array.from(
        new Set(
          (Array.isArray(pool.providerConnectionIds)
            ? pool.providerConnectionIds
            : [])
            .filter((item) => availableProviderIds.includes(item)),
        ),
      );

      return {
        ...pool,
        providerConnectionIds:
          providerConnectionIds.length > 0
            ? providerConnectionIds
            : (availableProviderIds[0] ? [availableProviderIds[0]] : []),
        enabled: pool.enabled !== false,
      };
    });
  }

  /**
   * 归一化模型路由规则。
   *
   * Args:
   * rules: 原始路由规则列表。
   *
   * Returns:
   * 返回归一化后的路由规则列表。
   */
  private normalizeModelRouteRules(rules: ModelRouteRule[]): ModelRouteRule[] {
    return rules.map((rule) => ({
      ...rule,
      preferredPoolId: rule.preferredPoolId?.trim() || undefined,
      preferredConnectionId: rule.preferredConnectionId?.trim() || undefined,
      preferredModelId: rule.preferredModelId?.trim() || undefined,
      fallbackPoolId: rule.fallbackPoolId?.trim() || undefined,
      fallbackConnectionId: rule.fallbackConnectionId?.trim() || undefined,
      fallbackModelId: rule.fallbackModelId?.trim() || undefined,
    }));
  }

  /**
   * 根据层级解析默认执行池 ID。
   *
   * Args:
   * tier: 模型层级。
   *
   * Returns:
   * 返回默认执行池 ID。
   */
  private resolveDefaultExecutionPoolId(
    tier: NonNullable<ExtendedRoleDefinition['preferredModelTier']>,
  ): string {
    switch (tier) {
      case 'light':
        return DEFAULT_EXECUTION_POOL_IDS.light;
      case 'premium':
        return DEFAULT_EXECUTION_POOL_IDS.premium;
      case 'standard':
      default:
        return DEFAULT_EXECUTION_POOL_IDS.standard;
    }
  }

  /**
   * 归一化单个连接对象。
   *
   * Args:
   * provider: 原始连接配置。
   *
   * Returns:
   * 返回归一化后的连接配置。
   */
  private normalizeProvider(provider: ProviderConnection): ProviderConnection {
    const migratedBaseUrl =
      provider.id === 'siliconflow-main' &&
      provider.vendorType === 'siliconflow' &&
      provider.baseUrl === 'https://api.siliconflow.cn/v1'
        ? 'https://api.siliconflow.com/v1'
        : provider.baseUrl;

    return {
      ...provider,
      baseUrl: migratedBaseUrl,
      secretRef: `provider:${provider.id}`,
      extraHeaders: provider.extraHeaders
        ? { ...provider.extraHeaders }
        : undefined,
    };
  }

  /**
   * 归一化单个工作流对象。
   *
   * Args:
   * workflow: 原始工作流配置。
   *
   * Returns:
   * 返回归一化后的工作流配置。
   */
  private normalizeWorkflow(workflow: WorkflowDefinition): WorkflowDefinition {
    return applyAutoLayoutToWorkflow({
      ...workflow,
      enabled: workflow.enabled !== false,
      triggerHints: Array.isArray(workflow.triggerHints)
        ? [...workflow.triggerHints]
        : [],
      nodes: Array.isArray(workflow.nodes)
        ? workflow.nodes.map((node) => ({
            ...node,
            inputMapping: Array.isArray(node.inputMapping)
              ? [...node.inputMapping]
              : undefined,
            position:
              node.position &&
              Number.isFinite(node.position.x) &&
              Number.isFinite(node.position.y)
                ? {
                    x: Number(node.position.x),
                    y: Number(node.position.y),
                  }
                : undefined,
          }))
        : [],
      edges: Array.isArray(workflow.edges)
        ? workflow.edges.map((edge) => ({ ...edge }))
        : [],
      runtimePolicy: {
        executionMode: normalizeExecutionMode(
          workflow.runtimePolicy?.executionMode,
        ),
        requireApprovalBeforeWrite:
          workflow.runtimePolicy?.requireApprovalBeforeWrite ?? true,
        requireApprovalBeforeRunCommand:
          workflow.runtimePolicy?.requireApprovalBeforeRunCommand ?? true,
        commandAllowList: Array.isArray(workflow.runtimePolicy?.commandAllowList)
          ? [...workflow.runtimePolicy.commandAllowList]
          : [],
        maxWorkflowIterations:
          workflow.runtimePolicy?.maxWorkflowIterations ?? 8,
      },
    });
  }

  /**
   * 校验配置结构与引用关系。
   *
   * Args:
   * config: 待校验配置。
   *
   * Returns:
   * 无返回值；校验失败时抛出异常。
   */
  private validateConfig(config: DevTeamStoredConfig): void {
    this.ensureUniqueIds(
      config.providers.map((item) => item.id),
      '连接 ID',
    );
    this.ensureUniqueIds(
      config.roles.map((item) => item.id),
      '角色 ID',
    );
    this.ensureUniqueIds(
      config.workflows.map((item) => item.id),
      '工作流 ID',
    );

    const providerIds = new Set(config.providers.map((item) => item.id));
    const roleIds = new Set(config.roles.map((item) => item.id));
    const workflowIds = new Set(config.workflows.map((item) => item.id));
    const executionPoolIds = config.settings.executionPools.map((item) => item.id);
    this.ensureUniqueIds(executionPoolIds, '执行池 ID');
    const executionPoolIdSet = new Set(executionPoolIds);

    this.ensureUniqueIds(
      config.settings.modelRouteRules.map((item) => item.tier),
      '模型层级路由规则',
    );

    for (const pool of config.settings.executionPools) {
      if (pool.providerConnectionIds.length === 0) {
        throw new Error(`执行池 ${pool.id} 未绑定任何连接。`);
      }

      for (const providerId of pool.providerConnectionIds) {
        if (!providerIds.has(providerId)) {
          throw new Error(`执行池 ${pool.id} 绑定了不存在的连接 ${providerId}。`);
        }
      }

      if (pool.fallbackPoolId && !executionPoolIdSet.has(pool.fallbackPoolId)) {
        throw new Error(`执行池 ${pool.id} 的回退池 ${pool.fallbackPoolId} 不存在。`);
      }

      if (!pool.defaultModelId?.trim()) {
        throw new Error(`执行池 ${pool.id} 未配置默认模型。`);
      }
    }

    for (const rule of config.settings.modelRouteRules) {
      if (!rule.preferredPoolId && !rule.preferredConnectionId) {
        throw new Error(`模型层级 ${rule.tier} 未配置首选执行池或首选连接。`);
      }

      if (rule.preferredPoolId && !executionPoolIdSet.has(rule.preferredPoolId)) {
        throw new Error(`模型层级 ${rule.tier} 绑定了不存在的执行池 ${rule.preferredPoolId}。`);
      }

      if (rule.fallbackPoolId && !executionPoolIdSet.has(rule.fallbackPoolId)) {
        throw new Error(`模型层级 ${rule.tier} 绑定了不存在的回退执行池 ${rule.fallbackPoolId}。`);
      }

      if (rule.preferredConnectionId && !providerIds.has(rule.preferredConnectionId)) {
        throw new Error(`模型层级 ${rule.tier} 绑定了不存在的首选连接 ${rule.preferredConnectionId}。`);
      }

      if (rule.fallbackConnectionId && !providerIds.has(rule.fallbackConnectionId)) {
        throw new Error(`模型层级 ${rule.tier} 绑定了不存在的回退连接 ${rule.fallbackConnectionId}。`);
      }
    }

    for (const role of config.roles) {
      if (role.routingMode === 'pool') {
        if (!role.executionPoolId || !executionPoolIdSet.has(role.executionPoolId)) {
          throw new Error(`角色 ${role.id} 绑定了不存在的执行池 ${role.executionPoolId}。`);
        }
      } else if (!role.providerConnectionId || !providerIds.has(role.providerConnectionId)) {
        throw new Error(`角色 ${role.id} 绑定了不存在的连接 ${role.providerConnectionId}。`);
      }

      if (role.routingMode !== 'pool' && !role.modelId?.trim()) {
        throw new Error(`角色 ${role.id} 使用固定连接模式时必须绑定模型。`);
      }
    }

    if (config.settings.defaultWorkflowId && !workflowIds.has(config.settings.defaultWorkflowId)) {
      throw new Error(
        `默认工作流 ${config.settings.defaultWorkflowId} 不存在，请重新选择。`,
      );
    }

    for (const workflow of config.workflows) {
      if (workflow.runtimePolicy.maxWorkflowIterations <= 0) {
        throw new Error(`工作流 ${workflow.id} 的最大执行步数必须大于 0。`);
      }

      const nodeIds = workflow.nodes.map((item) => item.id);
      this.ensureUniqueIds(nodeIds, `工作流 ${workflow.id} 的节点 ID`);
      const nodeIdSet = new Set(nodeIds);

      for (const node of workflow.nodes) {
        if ((node.type === 'role' || node.type === 'review' || node.type === 'fix') && (!node.roleId || !roleIds.has(node.roleId))) {
          throw new Error(`工作流 ${workflow.id} 的节点 ${node.id} 绑定了不存在的角色。`);
        }

        if (node.type === 'command' && !node.command?.trim()) {
          throw new Error(`工作流 ${workflow.id} 的命令节点 ${node.id} 未配置命令。`);
        }

        if (node.maxLoopCount !== undefined && node.maxLoopCount <= 0) {
          throw new Error(`工作流 ${workflow.id} 的节点 ${node.id} 最大循环次数必须大于 0。`);
        }

        if (node.maxRetries !== undefined && node.maxRetries < 0) {
          throw new Error(`工作流 ${workflow.id} 的节点 ${node.id} 最大重试次数不能小于 0。`);
        }
      }

      for (const edge of workflow.edges) {
        if (!nodeIdSet.has(edge.from) || !nodeIdSet.has(edge.to)) {
          throw new Error(
            `工作流 ${workflow.id} 存在指向未知节点的连线：${edge.from} -> ${edge.to}。`,
          );
        }
      }
    }
  }

  /**
   * 规划连接改名后的密钥迁移。
   *
   * Args:
   * previous: 旧配置。
   * nextProviders: 新连接列表。
   *
   * Returns:
   * 返回需要迁移的旧 ID 与新 ID 列表。
   */
  private planSecretMigrations(
    previous: DevTeamStoredConfig,
    nextProviders: ProviderConnection[],
  ): Array<{ oldId: string; newId: string }> {
    const previousBySecretRef = new Map(
      previous.providers.map((item) => [item.secretRef, item]),
    );
    const migrations: Array<{ oldId: string; newId: string }> = [];
    const seenNewIds = new Set<string>();

    for (const provider of nextProviders) {
      const previousProvider = previousBySecretRef.get(provider.secretRef);
      if (!previousProvider || previousProvider.id === provider.id) {
        continue;
      }

      if (seenNewIds.has(provider.id)) {
        continue;
      }

      migrations.push({
        oldId: previousProvider.id,
        newId: provider.id,
      });
      seenNewIds.add(provider.id);
    }

    return migrations;
  }

  /**
   * 校验一组标识是否唯一且非空。
   *
   * Args:
   * ids: 标识数组。
   * label: 报错标签。
   *
   * Returns:
   * 无返回值；校验失败时抛出异常。
   */
  private ensureUniqueIds(ids: string[], label: string): void {
    const seen = new Set<string>();

    for (const rawId of ids) {
      const id = rawId.trim();
      if (!id) {
        throw new Error(`${label} 不能为空。`);
      }

      if (seen.has(id)) {
        throw new Error(`${label} 出现重复值：${id}。`);
      }

      seen.add(id);
    }
  }
}