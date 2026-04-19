import type {
  ExtendedRoleDefinition,
  ResolvedProviderConnection,
  RuntimePayload,
} from '../config/types.js';
import { ModelRouter } from '../providers/modelRouter.js';
import { ProviderManager } from '../providers/providerManager.js';
import type {
  RoleExecutionHooks,
  RoleExecutionRequestPayload,
  RoleExecutionResult,
} from './llmClient.js';

/**
 * 本地模拟大模型客户端。
 *
 * 用于无密钥回归、离线调试和 VSIX 安装验证。
 */
export class MockLlmClient {
  private readonly providerManager: ProviderManager;
  private readonly modelRouter: ModelRouter;

  /**
   * 初始化模拟客户端。
   *
   * Args:
   * payload: 运行时配置。
   */
  constructor(private readonly payload: RuntimePayload) {
    this.providerManager = new ProviderManager({
      primaryConnectionId: payload.providers[0]?.id ?? '',
      secondaryConnectionId: payload.providers[1]?.id,
      selectionStrategy: payload.settings.defaultSelectionStrategy,
      quotaWarningThreshold: 20,
      autoSwitchOnQuotaExhausted: true,
    });
    this.providerManager.updateConnections(
      payload.providers.map((item) => ({
        ...item,
        apiKey: item.apiKey ?? '__mock__',
      })),
    );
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
   * contextBlocks: 可选上下文块。
   *
   * Returns:
   * 返回模拟角色结果。
   */
  async executeRole(
    roleId: string,
    task: string,
    contextBlocks: string[] = [],
    hooks?: RoleExecutionHooks,
  ): Promise<RoleExecutionResult> {
    const {
      role,
      provider,
      modelId,
      routingMode,
      executionPoolId,
      executionPoolName,
      routeReason,
    } = this.resolveExecutionTarget(roleId);
    const userPrompt = this.buildUserPrompt(task, contextBlocks);

    await hooks?.onRequest?.({
      role,
      provider,
      modelId,
      routingMode,
      executionPoolId,
      executionPoolName,
      routeReason,
      systemPrompt: role.promptTemplate,
      userPrompt,
      supportsStreaming: true,
    } satisfies RoleExecutionRequestPayload);

    if (this.isReviewLikeRole(role)) {
      const content = JSON.stringify(
        {
          decision: 'approved',
          summary: '模拟模式下审查通过。',
          issues: [],
        },
        null,
        2,
      );
      await this.emitMockDeltas(provider, role, modelId, content, hooks);

      return {
        role,
        provider,
        modelId,
        routingMode,
        executionPoolId,
        executionPoolName,
        routeReason,
        content,
      };
    }

    const content =
      `模拟模式输出：${role.name} 已完成任务。\n` +
      `任务摘要：${task}` +
      (contextBlocks.length > 0
        ? `\n上下文块数量：${contextBlocks.length}`
        : '');

    await this.emitMockDeltas(provider, role, modelId, content, hooks);

    return {
      role,
      provider,
      modelId,
      routingMode,
      executionPoolId,
      executionPoolName,
      routeReason,
      content,
    };
  }

  /**
   * 解析模拟执行目标。
   *
   * Args:
   * roleId: 角色标识。
   *
   * Returns:
   * 返回角色、连接和实际模型。
   */
  private resolveExecutionTarget(roleId: string): {
    role: ExtendedRoleDefinition;
    provider: ResolvedProviderConnection;
    modelId: string;
    routingMode: 'fixed' | 'pool';
    executionPoolId?: string;
    executionPoolName?: string;
    routeReason: string;
  } {
    const role = this.requireRole(roleId);
    const selection = this.modelRouter.routeForRole(role);
    const provider = this.requireProvider(selection.connection.id);
    const modelId = selection.modelId || role.modelId;

    if (!modelId) {
      throw new Error(`模拟客户端未找到角色 ${role.name} 的可用模型。`);
    }

    return {
      role,
      provider,
      modelId,
      routingMode: selection.routingMode ?? (role.routingMode ?? 'fixed'),
      executionPoolId: selection.executionPoolId ?? role.executionPoolId,
      executionPoolName:
        selection.executionPoolName
        ?? this.resolveExecutionPoolName(selection.executionPoolId ?? role.executionPoolId),
      routeReason: selection.reason,
    };
  }

  /**
   * 构造模拟用户提示词。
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
   * 以固定片段模拟流式输出。
   *
   * Args:
   * provider: 连接定义。
   * role: 角色定义。
   * content: 完整输出。
   * hooks: 过程钩子。
   *
   * Returns:
   * 返回发送完成后的 Promise。
   */
  private async emitMockDeltas(
    provider: ResolvedProviderConnection,
    role: ExtendedRoleDefinition,
    modelId: string,
    content: string,
    hooks?: RoleExecutionHooks,
  ): Promise<void> {
    if (!hooks?.onDelta || !content) {
      return;
    }

    let accumulatedText = '';
    let chunkIndex = 0;

    for (const piece of this.splitIntoChunks(content, 32)) {
      accumulatedText += piece;
      chunkIndex += 1;
      await hooks.onDelta({
        role,
        provider,
        modelId,
        text: piece,
        accumulatedText,
        chunkIndex,
      });
    }
  }

  /**
   * 按固定长度切分文本。
   *
   * Args:
   * content: 原始文本。
   * size: 单片段长度。
   *
   * Returns:
   * 返回片段数组。
   */
  private splitIntoChunks(content: string, size: number): string[] {
    const chunks: string[] = [];
    for (let index = 0; index < content.length; index += size) {
      chunks.push(content.slice(index, index + size));
    }
    return chunks;
  }

  /**
   * 判断是否属于审查类角色。
   *
   * Args:
   * role: 角色定义。
   *
   * Returns:
   * 若属于审查类角色则返回 true。
   */
  private isReviewLikeRole(role: ExtendedRoleDefinition): boolean {
    return (
      role.id.includes('review') ||
      role.id.includes('approver') ||
      Boolean(role.reviewTargets?.length)
    );
  }

  /**
   * 要求角色存在。
   *
   * Args:
   * roleId: 角色标识。
   *
   * Returns:
   * 返回角色定义。
   */
  private requireRole(roleId: string): ExtendedRoleDefinition {
    const role = this.payload.roles.find((item) => item.id === roleId);
    if (!role) {
      throw new Error(`模拟客户端未找到角色 ${roleId}。`);
    }

    return role;
  }

  /**
   * 要求连接存在。
   *
   * Args:
   * providerConnectionId: 连接标识。
   *
   * Returns:
   * 返回连接定义。
   */
  private requireProvider(
    providerConnectionId: string,
  ): ResolvedProviderConnection {
    const provider = this.payload.providers.find(
      (item) => item.id === providerConnectionId,
    );
    if (!provider) {
      throw new Error(`模拟客户端未找到连接 ${providerConnectionId}。`);
    }

    return provider;
  }

  /**
   * 解析执行池名称。
   *
   * Args:
   * executionPoolId: 执行池标识。
   *
   * Returns:
   * 返回执行池名称；若不存在则返回 undefined。
   */
  private resolveExecutionPoolName(executionPoolId?: string): string | undefined {
    if (!executionPoolId) {
      return undefined;
    }

    return this.payload.settings.executionPools.find((item) => item.id === executionPoolId)?.name;
  }
}