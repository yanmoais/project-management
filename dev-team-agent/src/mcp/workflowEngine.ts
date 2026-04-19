import { randomUUID } from 'node:crypto';
import type {
  ExecutionMode,
  RoleDefinition,
  RuntimePayload,
  WorkflowArtifact,
  WorkflowCondition,
  WorkflowDefinition,
  WorkflowEdge,
  WorkflowExecutionState,
  WorkflowNode,
  WorkflowPendingApproval,
  WorkflowRunResult,
} from '../config/types.js';
import { CommandExecutor } from './commandExecutor.js';
import type { RoleExecutionHooks, RoleExecutionResult } from './llmClient.js';

/**
 * 工作流使用的大模型执行器接口。
 */
interface WorkflowRoleExecutor {
  /**
   * 执行单个角色任务。
   *
   * Args:
   * roleId: 角色标识。
   * task: 任务说明。
   * contextBlocks: 上下文块。
   *
   * Returns:
   * 返回角色执行结果。
   */
  executeRole(
    roleId: string,
    task: string,
    contextBlocks?: string[],
    hooks?: RoleExecutionHooks,
  ): Promise<RoleExecutionResult>;
}

/**
 * 节点执行结果。
 */
interface NodeExecutionResult {
  conditions: WorkflowCondition[];
  summary: string;
  artifact?: WorkflowArtifact;
  halt?: boolean;
  pendingApproval?: WorkflowPendingApproval;
  eventContext?: WorkflowNodeEventContext;
}

/**
 * 工作流节点遥测上下文定义。
 */
interface WorkflowNodeEventContext {
  roleId?: string;
  roleName?: string;
  routingMode?: string;
  executionPoolId?: string;
  executionPoolName?: string;
  routeReason?: string;
  providerId?: string;
  providerName?: string;
  modelId?: string;
  outputPreview?: string;
  promptPreview?: string;
  deltaText?: string;
  streamId?: string;
  chunkIndex?: number;
}

/**
 * 工作流恢复选项。
 */
interface WorkflowResumeOptions {
  executionState?: WorkflowExecutionState;
  approvedNodeId?: string;
  approvalInstruction?: string;
}

/**
 * 工作流内部可变执行状态定义。
 */
interface MutableWorkflowState {
  queue: string[];
  logs: string[];
  artifacts: WorkflowArtifact[];
  totalStepCount: number;
  visitCounts: Map<string, number>;
  mergeArrivals: Map<string, Set<string>>;
}

/**
 * 并行分支执行结果定义。
 */
interface ParallelBranchResult {
  node: WorkflowNode;
  result?: NodeExecutionResult;
  visitCount: number;
  matchedEdges: WorkflowEdge[];
  eventContext?: WorkflowNodeEventContext;
  error?: Error;
}

/**
 * 结构化审查结果。
 */
interface ReviewResult {
  decision: 'approved' | 'changes_requested';
  summary: string;
  issues: string[];
  raw: string;
}

/**
 * 工作流节点事件定义。
 */
export interface WorkflowNodeEvent {
  type:
    | 'node-started'
    | 'node-completed'
    | 'model-call-started'
    | 'model-call-prompt'
    | 'model-call-delta'
    | 'model-call-completed'
    | 'model-call-failed';
  workflowId: string;
  workflowName: string;
  nodeId: string;
  nodeName: string;
  summary?: string;
  conditions?: WorkflowCondition[];
  roleId?: string;
  roleName?: string;
  routingMode?: string;
  executionPoolId?: string;
  executionPoolName?: string;
  routeReason?: string;
  providerId?: string;
  providerName?: string;
  modelId?: string;
  outputPreview?: string;
  promptPreview?: string;
  deltaText?: string;
  streamId?: string;
  chunkIndex?: number;
}

/**
 * 工作流节点事件回调定义。
 */
export type WorkflowNodeEventReporter = (
  event: WorkflowNodeEvent,
) => Promise<void> | void;

/**
 * 工作流执行引擎。
 *
 * 负责按图执行角色节点、审查节点、修复节点和命令节点。
 */
export class WorkflowEngine {
  private readonly commandExecutor: CommandExecutor;
  private readonly deltaReportIntervalMs = 1000;
  private readonly deltaReportCharStep = 180;
  private readonly deltaReportChunkStep = 24;
  private readonly deltaSnapshotMaxLength = 960;

  /**
   * 初始化工作流引擎。
   *
   * Args:
   * payload: 运行时配置载荷。
   * llmClient: 大模型调用客户端。
   */
  constructor(
    private readonly payload: RuntimePayload,
    private readonly llmClient: WorkflowRoleExecutor,
  ) {
    this.commandExecutor = new CommandExecutor(payload);
  }

  /**
   * 执行工作流。
   *
   * Args:
   * workflow: 工作流定义。
   * goal: 用户目标。
   * mode: 执行模式。
   *
   * Returns:
   * 返回工作流运行结果。
   */
  async execute(
    workflow: WorkflowDefinition,
    goal: string,
    mode: ExecutionMode,
    resumeOptions: WorkflowResumeOptions = {},
    reporter?: WorkflowNodeEventReporter,
  ): Promise<WorkflowRunResult> {
    const nodeMap = new Map(workflow.nodes.map((item) => [item.id, item]));
    const outgoingMap = this.buildOutgoingMap(workflow.edges);
    const incomingMap = this.buildIncomingMap(workflow.edges);
    const startNode =
      workflow.nodes.find((item) => item.type === 'start') ?? workflow.nodes[0];

    if (!startNode) {
      return {
        status: 'failed',
        summary: '工作流中没有可执行节点。',
        artifacts: [],
      };
    }

    const state = this.createMutableState(startNode.id, resumeOptions.executionState);

    if (resumeOptions.approvedNodeId && resumeOptions.approvalInstruction) {
      state.artifacts.push(
        this.buildManualInstructionArtifact(
          resumeOptions.approvedNodeId,
          resumeOptions.approvalInstruction,
        ),
      );
      state.logs.push('## 人工补充说明');
      state.logs.push(`节点：${resumeOptions.approvedNodeId}`);
      state.logs.push(`说明：${resumeOptions.approvalInstruction}`);
      state.logs.push('');
    }

    while (state.queue.length > 0) {
      const nodeId = state.queue.shift();
      if (!nodeId) {
        continue;
      }

      const node = nodeMap.get(nodeId);
      if (!node) {
        continue;
      }

      if (node.type === 'merge') {
        const arrivals = state.mergeArrivals.get(node.id) ?? new Set<string>();
        const expected = incomingMap.get(node.id)?.size ?? 0;
        if (expected > 0 && arrivals.size < expected) {
          continue;
        }
      }

      if (state.totalStepCount >= workflow.runtimePolicy.maxWorkflowIterations) {
        state.logs.push(`## ${node.name}`);
        state.logs.push('执行已停止：超过工作流最大执行步数限制。');
        return {
          status: 'failed',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
        };
      }

      const currentVisitCount = state.visitCounts.get(node.id) ?? 0;
      if (node.maxLoopCount && currentVisitCount >= node.maxLoopCount) {
        state.logs.push(`## ${node.name}`);
        state.logs.push(
          `执行已停止：节点超过最大循环次数限制（${node.maxLoopCount}）。`,
        );
        return {
          status: 'failed',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
        };
      }

      const nodeEventContext = this.resolveNodeEventContext(node);

      await reporter?.({
        type: 'node-started',
        workflowId: workflow.id,
        workflowName: workflow.name,
        nodeId: node.id,
        nodeName: node.name,
        ...nodeEventContext,
      });

      let result: NodeExecutionResult;
      try {
        result = await this.executeNode(
          node,
          workflow,
          goal,
          state.artifacts,
          mode,
          resumeOptions,
          reporter,
        );
      } catch (error) {
        state.logs.push(`## ${node.name}`);
        state.logs.push(
          `执行失败：${error instanceof Error ? error.message : '未知错误。'}`,
        );
        state.logs.push('');
        return {
          status: 'failed',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
        };
      }

      state.logs.push(`## ${node.name}`);
      state.logs.push(result.summary);
      state.logs.push('');

      if (!result.pendingApproval) {
        await reporter?.({
          type: 'node-completed',
          workflowId: workflow.id,
          workflowName: workflow.name,
          nodeId: node.id,
          nodeName: node.name,
          summary: result.summary,
          conditions: [...result.conditions],
          ...(result.eventContext ?? nodeEventContext),
        });
      }

      if (result.artifact) {
        state.artifacts.push(result.artifact);
      }

      if (result.pendingApproval) {
        state.queue.unshift(node.id);
        return {
          status: 'waiting',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
          waitingReason: result.pendingApproval.reason,
          executionState: this.snapshotState(state, result.pendingApproval),
        };
      }

      state.visitCounts.set(node.id, currentVisitCount + 1);
      state.totalStepCount += 1;

      if (node.type === 'end' || result.halt) {
        return {
          status: 'completed',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
        };
      }

      const edges = outgoingMap.get(node.id) ?? [];
      const matchedEdges = edges.filter((edge) =>
        this.edgeMatched(edge, result.conditions),
      );

      if (matchedEdges.length === 0) {
        return {
          status: result.conditions.includes('failed') ||
            result.conditions.includes('tests-failed')
            ? 'failed'
            : 'completed',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
        };
      }

      if (node.type === 'parallel') {
        const parallelRunResult = await this.executeParallelBranches(
          workflow,
          goal,
          matchedEdges,
          nodeMap,
          outgoingMap,
          state,
          mode,
          resumeOptions,
          reporter,
        );

        if (parallelRunResult) {
          return parallelRunResult;
        }

        continue;
      }

      for (const edge of matchedEdges) {
        const currentArrivals = state.mergeArrivals.get(edge.to) ?? new Set<string>();
        currentArrivals.add(edge.from);
        state.mergeArrivals.set(edge.to, currentArrivals);
        state.queue.push(edge.to);
      }
    }

    return {
      status: 'completed',
      summary: state.logs.join('\n'),
      artifacts: state.artifacts,
    };
  }

  /**
   * 执行单个节点。
   *
   * Args:
   * node: 节点定义。
   * workflow: 工作流定义。
   * goal: 用户目标。
   * artifacts: 当前工件列表。
   * mode: 执行模式。
   *
   * Returns:
   * 返回节点执行结果。
   */
  private async executeNode(
    node: WorkflowNode,
    workflow: WorkflowDefinition,
    goal: string,
    artifacts: WorkflowArtifact[],
    mode: ExecutionMode,
    resumeOptions: WorkflowResumeOptions,
    reporter?: WorkflowNodeEventReporter,
  ): Promise<NodeExecutionResult> {
    if (node.type === 'start') {
      return {
        conditions: ['success'],
        summary: `开始执行工作流：${workflow.name}`,
      };
    }

    if (node.type === 'parallel') {
      return {
        conditions: ['success'],
        summary: '并行节点已触发，后续分支将分别执行。',
      };
    }

    if (node.type === 'merge') {
      return {
        conditions: ['success'],
        summary: '并行分支已汇聚。',
      };
    }

    if (node.type === 'decision') {
      return this.executeDecisionNode(node, artifacts);
    }

    if (node.type === 'approval') {
      return this.executeApprovalNode(node, resumeOptions);
    }

    if (node.type === 'command') {
      return this.executeCommandNode(node, workflow, mode, resumeOptions);
    }

    if (node.type === 'review') {
      return this.executeReviewNode(node, workflow, goal, artifacts, reporter);
    }

    if (node.type === 'fix') {
      return this.executeFixNode(node, workflow, goal, artifacts, reporter);
    }

    if (node.type === 'role') {
      return this.executeRoleNode(node, workflow, goal, artifacts, reporter);
    }

    if (node.type === 'end') {
      return {
        conditions: ['success'],
        summary: '工作流执行完成。',
        halt: true,
      };
    }

    return {
      conditions: ['success'],
      summary: '节点类型已跳过。',
    };
  }

  /**
   * 执行决策节点。
   *
   * Args:
   * node: 节点定义。
   * artifacts: 当前工件列表。
   *
   * Returns:
   * 返回节点执行结果。
   */
  private executeDecisionNode(
    node: WorkflowNode,
    artifacts: WorkflowArtifact[],
  ): NodeExecutionResult {
    const targetArtifact = this.pickDecisionArtifact(node, artifacts);
    if (!targetArtifact) {
      return {
        conditions: ['failed'],
        summary: '决策节点未找到可判断的上游工件。',
      };
    }

    const conditions = this.deriveConditionsFromArtifact(targetArtifact);
    return {
      conditions,
      summary:
        `决策来源：${targetArtifact.type}（节点 ${targetArtifact.producerNodeId}）\n` +
        `推导结果：${conditions.join('、')}`,
    };
  }

  /**
   * 执行人工审批节点。
   *
   * Args:
   * node: 节点定义。
   * resumeOptions: 恢复执行参数。
   *
   * Returns:
   * 返回节点执行结果。
   */
  private executeApprovalNode(
    node: WorkflowNode,
    resumeOptions: WorkflowResumeOptions,
  ): NodeExecutionResult {
    if (resumeOptions.approvedNodeId === node.id) {
      return {
        conditions: ['success', 'approved'],
        summary:
          '人工审批已通过。' +
          (resumeOptions.approvalInstruction
            ? `\n审批说明：${resumeOptions.approvalInstruction}`
            : ''),
      };
    }

    return {
      conditions: [],
      summary: '当前节点等待人工审批。',
      pendingApproval: {
        nodeId: node.id,
        nodeName: node.name,
        approvalType: 'approval-node',
        reason: `节点“${node.name}”需要人工审批后才能继续。`,
      },
    };
  }

  /**
   * 执行普通角色节点。
   *
   * Args:
   * node: 节点定义。
   * goal: 用户目标。
   * artifacts: 当前工件列表。
   *
   * Returns:
   * 返回节点执行结果。
   */
  private async executeRoleNode(
    node: WorkflowNode,
    workflow: WorkflowDefinition,
    goal: string,
    artifacts: WorkflowArtifact[],
    reporter?: WorkflowNodeEventReporter,
  ): Promise<NodeExecutionResult> {
    const role = this.requireRole(node.roleId);
    const streamId = this.buildRoleStreamId(workflow.id, node.id, role.id);
    const eventContext = this.resolveNodeEventContext(node, role);
    const resolvedContextRef: { current?: WorkflowNodeEventContext } = {};
    const contextBlocks = this.buildNodeContextBlocks(
      workflow,
      node,
      goal,
      artifacts,
    );

    try {
      const result = await this.llmClient.executeRole(
        role.id,
        `请围绕当前目标完成节点任务：${goal}`,
        contextBlocks,
        this.createRoleExecutionHooks(
          node,
          workflow,
          role,
          reporter,
          resolvedContextRef,
        ),
      );
      const completedContext: WorkflowNodeEventContext = {
        ...this.buildRoleExecutionEventContext(result, streamId),
        outputPreview: this.buildOutputPreview(result.content),
      };

      await reporter?.({
        type: 'model-call-completed',
        workflowId: workflow.id,
        workflowName: workflow.name,
        nodeId: node.id,
        nodeName: node.name,
        summary: '模型调用已完成并返回结果。',
        ...completedContext,
      });

      return {
        conditions: ['success'],
        summary: this.buildRoleSummary(role, result.content, result.modelId),
        artifact: this.buildArtifact(node, result.content),
        eventContext: completedContext,
      };
    } catch (error) {
      await reporter?.({
        type: 'model-call-failed',
        workflowId: workflow.id,
        workflowName: workflow.name,
        nodeId: node.id,
        nodeName: node.name,
        summary: error instanceof Error ? error.message : '模型调用失败。',
        ...(resolvedContextRef.current ?? eventContext ?? {}),
        streamId,
      });
      throw error;
    }
  }

  /**
   * 执行审查节点。
   *
   * Args:
   * node: 节点定义。
   * goal: 用户目标。
   * artifacts: 当前工件列表。
   *
   * Returns:
   * 返回节点执行结果。
   */
  private async executeReviewNode(
    node: WorkflowNode,
    workflow: WorkflowDefinition,
    goal: string,
    artifacts: WorkflowArtifact[],
    reporter?: WorkflowNodeEventReporter,
  ): Promise<NodeExecutionResult> {
    const role = this.requireRole(node.roleId);
    const contextBlocks = this.buildNodeContextBlocks(
      workflow,
      node,
      goal,
      artifacts,
    );
    const streamId = this.buildRoleStreamId(workflow.id, node.id, role.id);
    const eventContext = this.resolveNodeEventContext(node, role);
    const resolvedContextRef: { current?: WorkflowNodeEventContext } = {};

    try {
      const result = await this.llmClient.executeRole(
        role.id,
        `请审查当前目标和上下文，判断是否需要修复。目标：${goal}\n` +
          '请严格返回 JSON，对象格式为：' +
          '{"decision":"approved|changes_requested","summary":"简短结论","issues":["问题1","问题2"]}',
        contextBlocks,
        this.createRoleExecutionHooks(
          node,
          workflow,
          role,
          reporter,
          resolvedContextRef,
        ),
      );
      const review = this.parseReviewResult(result.content);
      const conditions: WorkflowCondition[] =
        review.decision === 'approved'
          ? ['success', 'approved']
          : ['issues-found'];
      const completedContext: WorkflowNodeEventContext = {
        ...this.buildRoleExecutionEventContext(result, streamId),
        outputPreview: this.buildOutputPreview(review.summary),
      };

      await reporter?.({
        type: 'model-call-completed',
        workflowId: workflow.id,
        workflowName: workflow.name,
        nodeId: node.id,
        nodeName: node.name,
        summary: `审查结论：${review.decision === 'approved' ? '通过' : '需修复'}。`,
        ...completedContext,
      });

      return {
        conditions,
        summary:
          `${this.buildRoleSummary(role, review.summary, result.modelId)}\n` +
          `结论：${review.decision === 'approved' ? '通过' : '需修复'}\n` +
          `问题数：${review.issues.length}\n` +
          (review.issues.length > 0
            ? `问题列表：\n- ${review.issues.join('\n- ')}`
            : '问题列表：无'),
        artifact: {
          id: randomUUID(),
          type: node.outputArtifactType ?? 'review-report',
          producerNodeId: node.id,
          content: review.raw,
          metadata: {
            decision: review.decision,
            issueCount: String(review.issues.length),
          },
        },
        eventContext: completedContext,
      };
    } catch (error) {
      await reporter?.({
        type: 'model-call-failed',
        workflowId: workflow.id,
        workflowName: workflow.name,
        nodeId: node.id,
        nodeName: node.name,
        summary: error instanceof Error ? error.message : '审查模型调用失败。',
        ...(resolvedContextRef.current ?? eventContext ?? {}),
        streamId,
      });
      throw error;
    }
  }

  /**
   * 执行修复节点。
   *
   * Args:
   * node: 节点定义。
   * goal: 用户目标。
   * artifacts: 当前工件列表。
   *
   * Returns:
   * 返回节点执行结果。
   */
  private async executeFixNode(
    node: WorkflowNode,
    workflow: WorkflowDefinition,
    goal: string,
    artifacts: WorkflowArtifact[],
    reporter?: WorkflowNodeEventReporter,
  ): Promise<NodeExecutionResult> {
    const role = this.requireRole(node.roleId);
    const streamId = this.buildRoleStreamId(workflow.id, node.id, role.id);
    const eventContext = this.resolveNodeEventContext(node, role);
    const resolvedContextRef: { current?: WorkflowNodeEventContext } = {};
    const contextBlocks = this.buildNodeContextBlocks(
      workflow,
      node,
      goal,
      artifacts,
    );

    try {
      const result = await this.llmClient.executeRole(
        role.id,
        `请基于当前目标执行定向修复。目标：${goal}`,
        contextBlocks,
        this.createRoleExecutionHooks(
          node,
          workflow,
          role,
          reporter,
          resolvedContextRef,
        ),
      );
      const completedContext: WorkflowNodeEventContext = {
        ...this.buildRoleExecutionEventContext(result, streamId),
        outputPreview: this.buildOutputPreview(result.content),
      };

      await reporter?.({
        type: 'model-call-completed',
        workflowId: workflow.id,
        workflowName: workflow.name,
        nodeId: node.id,
        nodeName: node.name,
        summary: '修复模型调用已完成并返回结果。',
        ...completedContext,
      });

      return {
        conditions: ['success'],
        summary: this.buildRoleSummary(role, result.content, result.modelId),
        artifact: this.buildArtifact(node, result.content),
        eventContext: completedContext,
      };
    } catch (error) {
      await reporter?.({
        type: 'model-call-failed',
        workflowId: workflow.id,
        workflowName: workflow.name,
        nodeId: node.id,
        nodeName: node.name,
        summary: error instanceof Error ? error.message : '修复模型调用失败。',
        ...(resolvedContextRef.current ?? eventContext ?? {}),
        streamId,
      });
      throw error;
    }
  }

  /**
   * 解析节点遥测上下文。
   *
   * Args:
   * node: 当前节点。
   * resolvedRole: 可选已解析角色。
   *
   * Returns:
   * 返回角色、连接和模型信息。
   */
  private resolveNodeEventContext(
    node: WorkflowNode,
    resolvedRole?: RoleDefinition,
  ): WorkflowNodeEventContext | undefined {
    const role = resolvedRole
      ?? (node.roleId
        ? this.payload.roles.find((item) => item.id === node.roleId)
        : undefined);

    if (!role) {
      return undefined;
    }

    const provider = this.payload.providers.find(
      (item) => item.id === role.providerConnectionId,
    );
    const routeMode =
      (role as RoleDefinition & { routingMode?: string }).routingMode ?? 'fixed';
    const executionPoolId =
      routeMode === 'pool'
        ? (role as RoleDefinition & { executionPoolId?: string }).executionPoolId
        : undefined;
    const executionPoolName = executionPoolId
      ? this.payload.settings.executionPools.find((item) => item.id === executionPoolId)?.name
      : undefined;

    return {
      roleId: role.id,
      roleName: role.name,
      routingMode: routeMode,
      executionPoolId,
      executionPoolName,
      providerId: routeMode === 'pool' ? undefined : provider?.id,
      providerName: routeMode === 'pool' ? undefined : provider?.name,
      modelId: routeMode === 'pool' ? undefined : role.modelId || undefined,
    };
  }

  /**
   * 根据角色执行结果构造事件上下文。
   *
   * Args:
   * result: 角色执行结果。
   * streamId: 流式会话标识。
   *
   * Returns:
   * 返回包含真实路由结果的事件上下文。
   */
  private buildRoleExecutionEventContext(
    result: RoleExecutionResult,
    streamId: string,
  ): WorkflowNodeEventContext {
    return {
      roleId: result.role.id,
      roleName: result.role.name,
      routingMode: result.routingMode,
      executionPoolId: result.executionPoolId,
      executionPoolName: result.executionPoolName,
      routeReason: result.routeReason,
      providerId: result.provider.id,
      providerName: result.provider.name,
      modelId: result.modelId,
      streamId,
    };
  }

  /**
   * 构造输出摘录。
   *
   * Args:
   * content: 原始输出内容。
   *
   * Returns:
   * 返回压缩后的单行摘录。
   */
  private buildOutputPreview(content: string): string {
    const normalized = content.replace(/\s+/g, ' ').trim();
    if (normalized.length <= 220) {
      return normalized;
    }

    return `${normalized.slice(0, 220)}...`;
  }

  /**
   * 构造模型调用过程钩子。
   *
   * Args:
   * node: 当前节点。
   * workflow: 当前工作流。
   * role: 当前角色。
   * reporter: 事件上报器。
   *
   * Returns:
   * 返回角色执行钩子；若未提供 reporter 则返回 undefined。
   */
  private createRoleExecutionHooks(
    node: WorkflowNode,
    workflow: WorkflowDefinition,
    role: RoleDefinition,
    reporter?: WorkflowNodeEventReporter,
    contextRef?: { current?: WorkflowNodeEventContext },
  ): RoleExecutionHooks | undefined {
    if (!reporter) {
      return undefined;
    }

    const baseContext = this.resolveNodeEventContext(node, role);
    const streamId = this.buildRoleStreamId(workflow.id, node.id, role.id);
    let lastDeltaReportAt = 0;
    let lastDeltaReportLength = 0;
    let lastDeltaReportChunkIndex = 0;

    return {
      onRequest: async ({
        systemPrompt,
        userPrompt,
        provider,
        modelId,
        supportsStreaming,
        routingMode,
        executionPoolId,
        executionPoolName,
        routeReason,
      }) => {
        const promptDetail = this.buildPromptDetail(
          systemPrompt,
          userPrompt,
          supportsStreaming,
        );
        const resolvedContext: WorkflowNodeEventContext = {
          ...(baseContext ?? {}),
          routingMode,
          executionPoolId,
          executionPoolName,
          routeReason,
          providerId: provider.id,
          providerName: provider.name,
          modelId,
          streamId,
        };
        if (contextRef) {
          contextRef.current = resolvedContext;
        }

        await reporter({
          type: 'model-call-started',
          workflowId: workflow.id,
          workflowName: workflow.name,
          nodeId: node.id,
          nodeName: node.name,
          summary: `已解析执行目标：${provider.name} / ${modelId}\n路由：${routeReason}`,
          ...resolvedContext,
        });

        await reporter({
          type: 'model-call-prompt',
          workflowId: workflow.id,
          workflowName: workflow.name,
          nodeId: node.id,
          nodeName: node.name,
          summary: promptDetail,
          ...resolvedContext,
          promptPreview: this.buildPromptPreview(systemPrompt, userPrompt),
        });
      },
      onDelta: async ({ text, accumulatedText, chunkIndex, provider, modelId }) => {
        if (!text) {
          return;
        }

        if (
          !this.shouldReportStreamDelta(
            text,
            accumulatedText,
            chunkIndex,
            lastDeltaReportAt,
            lastDeltaReportLength,
            lastDeltaReportChunkIndex,
          )
        ) {
          return;
        }

        const resolvedContext: WorkflowNodeEventContext = {
          ...(contextRef?.current ?? baseContext ?? {}),
          providerId: provider.id,
          providerName: provider.name,
          modelId,
          streamId,
        };

        await reporter({
          type: 'model-call-delta',
          workflowId: workflow.id,
          workflowName: workflow.name,
          nodeId: node.id,
          nodeName: node.name,
          summary: this.buildStreamSnapshot(accumulatedText),
          ...resolvedContext,
          outputPreview: this.buildOutputPreview(accumulatedText),
          deltaText: text,
          chunkIndex,
        });

        lastDeltaReportAt = Date.now();
        lastDeltaReportLength = accumulatedText.length;
        lastDeltaReportChunkIndex = chunkIndex;
      },
    };
  }

  /**
   * 构造模型请求详情。
   *
   * Args:
   * systemPrompt: 系统提示词。
   * userPrompt: 用户提示词。
   * supportsStreaming: 是否启用流式。
   *
   * Returns:
   * 返回多行详情文本。
   */
  private buildPromptDetail(
    systemPrompt: string,
    userPrompt: string,
    supportsStreaming: boolean,
  ): string {
    return this.truncateStructuredText(
      `流式输出：${supportsStreaming ? '已启用' : '当前连接返回非流式响应'}\n\n` +
        `系统提示词：\n${systemPrompt}\n\n` +
        `用户提示词：\n${userPrompt}`,
      3200,
    );
  }

  /**
   * 构造提示词预览。
   *
   * Args:
   * systemPrompt: 系统提示词。
   * userPrompt: 用户提示词。
   *
   * Returns:
   * 返回压缩后的提示词预览。
   */
  private buildPromptPreview(systemPrompt: string, userPrompt: string): string {
    return this.truncateStructuredText(
      `系统：${systemPrompt}\n用户：${userPrompt}`,
      600,
    );
  }

  /**
   * 构造流式输出快照。
   *
   * Args:
   * content: 当前累计输出。
   *
   * Returns:
   * 返回适合日志和进度展示的快照。
   */
  private buildStreamSnapshot(content: string): string {
    return this.truncateStructuredText(content, this.deltaSnapshotMaxLength);
  }

  /**
   * 判断当前增量输出是否需要写入运行日志。
   *
   * Args:
   * deltaText: 最新增量文本。
   * accumulatedText: 当前累计输出。
   * chunkIndex: 当前片段序号。
   * lastReportedAt: 最近一次上报时间戳。
   * lastReportedLength: 最近一次上报时的累计长度。
   * lastReportedChunkIndex: 最近一次上报的片段序号。
   *
   * Returns:
   * 返回是否需要上报。
   */
  private shouldReportStreamDelta(
    deltaText: string,
    accumulatedText: string,
    chunkIndex: number,
    lastReportedAt: number,
    lastReportedLength: number,
    lastReportedChunkIndex: number,
  ): boolean {
    if (chunkIndex <= 1) {
      return true;
    }

    const trimmedDelta = deltaText.trim();
    if (!trimmedDelta) {
      return false;
    }

    if (trimmedDelta.includes('\n')) {
      return true;
    }

    if (/[。！？.!?；;]$/.test(trimmedDelta)) {
      return true;
    }

    if (accumulatedText.length - lastReportedLength >= this.deltaReportCharStep) {
      return true;
    }

    if (chunkIndex - lastReportedChunkIndex >= this.deltaReportChunkStep) {
      return true;
    }

    return Date.now() - lastReportedAt >= this.deltaReportIntervalMs;
  }

  /**
   * 按原有换行结构截断文本。
   *
   * Args:
   * content: 原始文本。
   * maxLength: 最大长度。
   *
   * Returns:
   * 返回截断后的文本。
   */
  private truncateStructuredText(content: string, maxLength: number): string {
    const normalized = content.replace(/\r\n/g, '\n').trim();
    if (normalized.length <= maxLength) {
      return normalized;
    }

    return `${normalized.slice(0, maxLength)}...`;
  }

  /**
   * 构造角色流式会话标识。
   *
   * Args:
   * workflowId: 工作流标识。
   * nodeId: 节点标识。
   * roleId: 角色标识。
   *
   * Returns:
   * 返回稳定的流式会话标识。
   */
  private buildRoleStreamId(
    workflowId: string,
    nodeId: string,
    roleId: string,
  ): string {
    return `${workflowId}:${nodeId}:${roleId}`;
  }

  /**
   * 执行命令节点。
   *
   * Args:
   * node: 节点定义。
   * workflow: 工作流定义。
   * mode: 执行模式。
   *
   * Returns:
   * 返回节点执行结果。
   */
  private async executeCommandNode(
    node: WorkflowNode,
    workflow: WorkflowDefinition,
    mode: ExecutionMode,
    resumeOptions: WorkflowResumeOptions,
  ): Promise<NodeExecutionResult> {
    if (!node.command) {
      return {
        conditions: ['failed'],
        summary: '命令节点未配置命令。',
      };
    }

    if (mode === 'approval' && resumeOptions.approvedNodeId !== node.id) {
      return {
        conditions: [],
        summary: `审批模式下，命令节点等待人工确认：${node.command}`,
        pendingApproval: {
          nodeId: node.id,
          nodeName: node.name,
          approvalType: 'command',
          reason:
            `命令“${node.command}”已到达待执行阶段。` +
            '审批模式会先暂停工作流，待人工确认后继续执行。',
          command: node.command,
        },
      };
    }

    if (!this.payload.isWorkspaceTrusted) {
      return {
        conditions: ['failed'],
        summary: '工作区未受信任，已阻止命令执行。',
      };
    }

    if (
      mode !== 'autopilot' &&
      workflow.runtimePolicy.requireApprovalBeforeRunCommand &&
      resumeOptions.approvedNodeId !== node.id
    ) {
      return {
        conditions: [],
        summary: `命令节点等待人工审批：${node.command}`,
        pendingApproval: {
          nodeId: node.id,
          nodeName: node.name,
          approvalType: 'command',
          reason: `命令“${node.command}”需要人工确认后才能执行。`,
          command: node.command,
        },
      };
    }

    const totalAttempts = Math.max(1, (node.maxRetries ?? 0) + 1);
    const attemptLogs: string[] = [];
    let commandResult;

    for (let attempt = 1; attempt <= totalAttempts; attempt += 1) {
      commandResult = await this.commandExecutor.runAllowedCommand(
        node.command,
        workflow.runtimePolicy,
      );
      attemptLogs.push(
        `第 ${attempt} 次执行：${commandResult.success ? '通过' : '失败'}`,
      );
      if (commandResult.success) {
        break;
      }
    }

    if (!commandResult) {
      return {
        conditions: ['failed'],
        summary: '命令节点未能生成执行结果。',
      };
    }

    return {
      conditions: commandResult.success
        ? ['success', 'tests-passed']
        : ['failed', 'tests-failed'],
      summary:
        `命令：${commandResult.command}\n` +
        `目录：${commandResult.cwd}\n` +
        `结果：${commandResult.success ? '通过' : '失败'}\n` +
        `尝试次数：${attemptLogs.length}\n` +
        `${attemptLogs.join('\n')}\n\n` +
        `标准输出：\n${commandResult.stdout || '无'}\n\n` +
        `错误输出：\n${commandResult.stderr || '无'}`,
      artifact: {
        id: randomUUID(),
        type: node.outputArtifactType ?? 'test-report',
        producerNodeId: node.id,
        content:
          `命令：${commandResult.command}\n` +
          `标准输出：\n${commandResult.stdout || '无'}\n\n` +
          `错误输出：\n${commandResult.stderr || '无'}`,
        metadata: {
          success: String(commandResult.success),
          cwd: commandResult.cwd,
        },
      },
    };
  }

  /**
   * 执行 parallel 节点下的并行分支。
   *
   * Args:
   * workflow: 当前工作流定义。
   * goal: 用户目标。
   * branchEdges: 并行节点命中的分支边集合。
   * nodeMap: 节点映射表。
   * outgoingMap: 出边映射表。
   * state: 当前可变执行状态。
   * mode: 执行模式。
   * resumeOptions: 恢复执行参数。
   * reporter: 事件上报器。
   *
   * Returns:
   * 若并行分支导致工作流终止，则返回运行结果；否则返回 undefined。
   */
  private async executeParallelBranches(
    workflow: WorkflowDefinition,
    goal: string,
    branchEdges: WorkflowEdge[],
    nodeMap: Map<string, WorkflowNode>,
    outgoingMap: Map<string, WorkflowEdge[]>,
    state: MutableWorkflowState,
    mode: ExecutionMode,
    resumeOptions: WorkflowResumeOptions,
    reporter?: WorkflowNodeEventReporter,
  ): Promise<WorkflowRunResult | undefined> {
    if (branchEdges.length === 0) {
      return undefined;
    }

    if (
      state.totalStepCount + branchEdges.length
      > workflow.runtimePolicy.maxWorkflowIterations
    ) {
      state.logs.push('## 并行分支执行');
      state.logs.push('执行已停止：并行分支会导致总执行步数超过工作流最大限制。');
      state.logs.push('');
      return {
        status: 'failed',
        summary: state.logs.join('\n'),
        artifacts: state.artifacts,
      };
    }

    const branchResults = await Promise.all(
      branchEdges.map(async (edge) => {
        const branchNode = nodeMap.get(edge.to);
        if (!branchNode) {
          return {
            node: {
              id: edge.to,
              type: 'role',
              name: edge.to,
            } satisfies WorkflowNode,
            visitCount: 0,
            matchedEdges: [],
            error: new Error(`未找到并行分支节点 ${edge.to}。`),
          } satisfies ParallelBranchResult;
        }

        const visitCount = state.visitCounts.get(branchNode.id) ?? 0;
        if (branchNode.maxLoopCount && visitCount >= branchNode.maxLoopCount) {
          return {
            node: branchNode,
            visitCount,
            matchedEdges: [],
            error: new Error(
              `并行分支节点“${branchNode.name}”超过最大循环次数限制（${branchNode.maxLoopCount}）。`,
            ),
          } satisfies ParallelBranchResult;
        }

        const nodeEventContext = this.resolveNodeEventContext(branchNode);

        await reporter?.({
          type: 'node-started',
          workflowId: workflow.id,
          workflowName: workflow.name,
          nodeId: branchNode.id,
          nodeName: branchNode.name,
          ...nodeEventContext,
        });

        try {
          const result = await this.executeNode(
            branchNode,
            workflow,
            goal,
            state.artifacts,
            mode,
            resumeOptions,
            reporter,
          );

          if (!result.pendingApproval) {
            await reporter?.({
              type: 'node-completed',
              workflowId: workflow.id,
              workflowName: workflow.name,
              nodeId: branchNode.id,
              nodeName: branchNode.name,
              summary: result.summary,
              conditions: [...result.conditions],
              ...(result.eventContext ?? nodeEventContext),
            });
          }

          return {
            node: branchNode,
            result,
            visitCount,
            matchedEdges: (outgoingMap.get(branchNode.id) ?? []).filter((item) =>
              this.edgeMatched(item, result.conditions),
            ),
            eventContext: result.eventContext ?? nodeEventContext,
          } satisfies ParallelBranchResult;
        } catch (error) {
          return {
            node: branchNode,
            visitCount,
            matchedEdges: [],
            eventContext: nodeEventContext,
            error: error instanceof Error ? error : new Error('并行分支执行失败。'),
          } satisfies ParallelBranchResult;
        }
      }),
    );

    let pushedNextNode = false;

    for (const branchResult of branchResults) {
      state.logs.push(`## ${branchResult.node.name}`);

      if (branchResult.error) {
        state.logs.push(`执行失败：${branchResult.error.message}`);
        state.logs.push('');
        return {
          status: 'failed',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
        };
      }

      if (!branchResult.result) {
        state.logs.push('执行失败：并行分支未返回执行结果。');
        state.logs.push('');
        return {
          status: 'failed',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
        };
      }

      state.logs.push(branchResult.result.summary);
      state.logs.push('');

      if (branchResult.result.artifact) {
        state.artifacts.push(branchResult.result.artifact);
      }

      if (branchResult.result.pendingApproval) {
        state.queue.unshift(branchResult.node.id);
        return {
          status: 'waiting',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
          waitingReason: branchResult.result.pendingApproval.reason,
          executionState: this.snapshotState(state, branchResult.result.pendingApproval),
        };
      }

      state.visitCounts.set(branchResult.node.id, branchResult.visitCount + 1);
      state.totalStepCount += 1;

      if (branchResult.node.type === 'end' || branchResult.result.halt) {
        return {
          status: 'completed',
          summary: state.logs.join('\n'),
          artifacts: state.artifacts,
        };
      }

      for (const edge of branchResult.matchedEdges) {
        const currentArrivals = state.mergeArrivals.get(edge.to) ?? new Set<string>();
        currentArrivals.add(edge.from);
        state.mergeArrivals.set(edge.to, currentArrivals);
        state.queue.push(edge.to);
        pushedNextNode = true;
      }
    }

    if (!pushedNextNode) {
      return {
        status: 'completed',
        summary: state.logs.join('\n'),
        artifacts: state.artifacts,
      };
    }

    return undefined;
  }

  /**
   * 构造工件对象。
   *
   * Args:
   * node: 节点定义。
   * content: 工件正文。
   *
   * Returns:
   * 返回工件对象。
   */
  private buildArtifact(
    node: WorkflowNode,
    content: string,
  ): WorkflowArtifact | undefined {
    if (!node.outputArtifactType) {
      return undefined;
    }

    return {
      id: randomUUID(),
      type: node.outputArtifactType,
      producerNodeId: node.id,
      content,
    };
  }

  /**
   * 为当前节点构造团队协作上下文。
   *
   * Args:
   * workflow: 当前工作流。
   * node: 当前节点。
   * goal: 用户目标。
   * artifacts: 已产出的工件。
   *
   * Returns:
   * 返回面向当前节点的上下文块数组。
   */
  private buildNodeContextBlocks(
    workflow: WorkflowDefinition,
    node: WorkflowNode,
    goal: string,
    artifacts: WorkflowArtifact[],
  ): string[] {
    const relevantArtifacts = this.resolveRelevantArtifacts(node, artifacts);
    const completedNodes = this.resolveCompletedNodeNames(workflow, artifacts, node.id);
    const pendingNodes = this.resolvePendingNodeNames(workflow, artifacts, node.id);
    const recentArtifacts = artifacts.slice(-3).map((item) => {
      const nodeName = this.resolveWorkflowNodeName(workflow, item.producerNodeId);
      return `- ${item.type} @ ${nodeName}：${this.buildOutputPreview(item.content)}`;
    });
    const contextBlocks = [
      [
        '## 当前任务定位',
        `目标：${goal}`,
        `当前节点：${node.name}`,
        `节点类型：${this.describeWorkflowNodeType(node.type)}`,
        `期望输出：${node.outputArtifactType ?? '未指定'}`,
        `输入约束：${node.inputMapping?.length ? node.inputMapping.join('、') : '未显式限制，优先参考最近团队产出'}`,
      ].join('\n'),
      [
        '## 团队协作状态',
        `已完成节点：${completedNodes.length > 0 ? completedNodes.join('、') : '暂无'}`,
        `待执行节点：${pendingNodes.length > 0 ? pendingNodes.join('、') : '当前节点之后暂无未完成节点'}`,
        `最近工件：${recentArtifacts.length > 0 ? `\n${recentArtifacts.join('\n')}` : '暂无'}`,
        `协作要求：${this.buildCollaborationHint(node, relevantArtifacts)}`,
      ].join('\n'),
    ];

    return [...contextBlocks, ...this.toContextBlocks(relevantArtifacts)];
  }

  /**
   * 解析当前节点最相关的上游工件。
   *
   * Args:
   * node: 当前节点。
   * artifacts: 全部工件。
   *
   * Returns:
   * 返回推荐注入的工件数组。
   */
  private resolveRelevantArtifacts(
    node: WorkflowNode,
    artifacts: WorkflowArtifact[],
  ): WorkflowArtifact[] {
    if (artifacts.length === 0) {
      return [];
    }

    if (node.inputMapping && node.inputMapping.length > 0) {
      const matchedArtifacts = artifacts.filter(
        (item) =>
          node.inputMapping?.includes(item.type)
          || node.inputMapping?.includes(item.producerNodeId),
      );
      if (matchedArtifacts.length > 0) {
        return matchedArtifacts.slice(-6);
      }
    }

    return artifacts.slice(-6);
  }

  /**
   * 提取已完成节点名称列表。
   *
   * Args:
   * workflow: 当前工作流。
   * artifacts: 已产出的工件。
   * currentNodeId: 当前节点 ID。
   *
   * Returns:
   * 返回已完成节点名称数组。
   */
  private resolveCompletedNodeNames(
    workflow: WorkflowDefinition,
    artifacts: WorkflowArtifact[],
    currentNodeId: string,
  ): string[] {
    const completedNodeIds = new Set(artifacts.map((item) => item.producerNodeId));

    return workflow.nodes
      .filter(
        (item) =>
          item.id !== currentNodeId
          && this.isCollaborativeNode(item)
          && completedNodeIds.has(item.id),
      )
      .map((item) => item.name)
      .slice(-6);
  }

  /**
   * 提取待执行节点名称列表。
   *
   * Args:
   * workflow: 当前工作流。
   * artifacts: 已产出的工件。
   * currentNodeId: 当前节点 ID。
   *
   * Returns:
   * 返回待执行节点名称数组。
   */
  private resolvePendingNodeNames(
    workflow: WorkflowDefinition,
    artifacts: WorkflowArtifact[],
    currentNodeId: string,
  ): string[] {
    const completedNodeIds = new Set(artifacts.map((item) => item.producerNodeId));

    return workflow.nodes
      .filter(
        (item) =>
          item.id !== currentNodeId
          && this.isCollaborativeNode(item)
          && !completedNodeIds.has(item.id),
      )
      .map((item) => item.name)
      .slice(0, 6);
  }

  /**
   * 判断节点是否属于团队协作主链路。
   *
   * Args:
   * node: 工作流节点。
   *
   * Returns:
   * 返回是否纳入团队状态统计。
   */
  private isCollaborativeNode(node: WorkflowNode): boolean {
    return ['role', 'review', 'fix', 'command', 'approval'].includes(node.type);
  }

  /**
   * 解析工作流节点名称。
   *
   * Args:
   * workflow: 当前工作流。
   * nodeId: 节点 ID。
   *
   * Returns:
   * 返回节点名称；若不存在则回退为节点 ID。
   */
  private resolveWorkflowNodeName(
    workflow: WorkflowDefinition,
    nodeId: string,
  ): string {
    return workflow.nodes.find((item) => item.id === nodeId)?.name ?? nodeId;
  }

  /**
   * 描述当前节点类型。
   *
   * Args:
   * nodeType: 节点类型。
   *
   * Returns:
   * 返回中文类型说明。
   */
  private describeWorkflowNodeType(nodeType: WorkflowNode['type']): string {
    switch (nodeType) {
      case 'review':
        return '审查节点';
      case 'fix':
        return '修复节点';
      case 'command':
        return '命令验证节点';
      case 'approval':
        return '人工审批节点';
      case 'role':
        return '角色执行节点';
      default:
        return '流程节点';
    }
  }

  /**
   * 为当前节点生成协作提示。
   *
   * Args:
   * node: 当前节点。
   * relevantArtifacts: 相关工件。
   *
   * Returns:
   * 返回协作提示文本。
   */
  private buildCollaborationHint(
    node: WorkflowNode,
    relevantArtifacts: WorkflowArtifact[],
  ): string {
    if (node.type === 'review') {
      return '请明确给出通过或需修复的结论，问题描述要能直接被修复角色执行。';
    }

    if (node.type === 'fix') {
      return '请优先消化最近的审查报告或缺陷分析，修复后保留可供复审的明确线索。';
    }

    if (relevantArtifacts.length === 0) {
      return '当前缺少上游工件，请在输出中说明假设、风险和后续依赖。';
    }

    return '请先吸收上游交付，再补充当前节点输出，避免与既有结论冲突。';
  }

  /**
   * 将工件转换为上下文块。
   *
   * Args:
   * artifacts: 工件数组。
   *
   * Returns:
   * 返回上下文块数组。
   */
  private toContextBlocks(artifacts: WorkflowArtifact[]): string[] {
    return artifacts.map(
      (item) => `工件类型：${item.type}\n来源节点：${item.producerNodeId}\n${item.content}`,
    );
  }

  /**
   * 构造角色摘要。
   *
   * Args:
   * role: 角色定义。
   * content: 角色输出。
   *
   * Returns:
   * 返回摘要文本。
   */
  private buildRoleSummary(
    role: RoleDefinition,
    content: string,
    modelId?: string,
  ): string {
    return `角色：${role.name}\n模型：${modelId || role.modelId || '未绑定'}\n\n${content}`;
  }

  /**
   * 选择决策节点的判断工件。
   *
   * Args:
   * node: 工作流节点。
   * artifacts: 工件列表。
   *
   * Returns:
   * 返回命中的工件；若不存在则返回 undefined。
   */
  private pickDecisionArtifact(
    node: WorkflowNode,
    artifacts: WorkflowArtifact[],
  ): WorkflowArtifact | undefined {
    if (!node.inputMapping || node.inputMapping.length === 0) {
      return artifacts[artifacts.length - 1];
    }

    const candidates = artifacts.filter(
      (item) =>
        node.inputMapping?.includes(item.type) ||
        node.inputMapping?.includes(item.producerNodeId),
    );

    return candidates[candidates.length - 1];
  }

  /**
   * 从工件推导工作流条件。
   *
   * Args:
   * artifact: 工件对象。
   *
   * Returns:
   * 返回推导出的条件数组。
   */
  private deriveConditionsFromArtifact(
    artifact: WorkflowArtifact,
  ): WorkflowCondition[] {
    const conditions = new Set<WorkflowCondition>();
    const metadata = artifact.metadata ?? {};
    const normalizedContent = artifact.content.toLowerCase();

    if (metadata.decision === 'approved') {
      conditions.add('approved');
      conditions.add('success');
    }

    if (metadata.decision && metadata.decision !== 'approved') {
      conditions.add('issues-found');
    }

    if (metadata.success === 'true') {
      conditions.add('tests-passed');
      conditions.add('success');
    }

    if (metadata.success === 'false') {
      conditions.add('tests-failed');
      conditions.add('failed');
    }

    const issueCount = Number(metadata.issueCount ?? '0');
    if (!Number.isNaN(issueCount) && issueCount > 0) {
      conditions.add('issues-found');
    }

    if (
      normalizedContent.includes('通过') ||
      normalizedContent.includes('approved')
    ) {
      conditions.add('approved');
      conditions.add('success');
    }

    if (
      normalizedContent.includes('失败') ||
      normalizedContent.includes('error') ||
      normalizedContent.includes('不通过')
    ) {
      conditions.add('failed');
    }

    if (
      normalizedContent.includes('测试失败') ||
      normalizedContent.includes('tests-failed')
    ) {
      conditions.add('tests-failed');
    }

    if (
      normalizedContent.includes('需修复') ||
      normalizedContent.includes('问题') ||
      normalizedContent.includes('缺陷')
    ) {
      conditions.add('issues-found');
    }

    if (conditions.size === 0) {
      conditions.add('success');
    }

    return Array.from(conditions);
  }

  /**
   * 解析审查结果。
   *
   * Args:
   * content: 原始文本。
   *
   * Returns:
   * 返回结构化审查结果。
   */
  private parseReviewResult(content: string): ReviewResult {
    const normalized = content.trim();
    const jsonMatch = normalized.match(/\{[\s\S]*\}/);

    if (jsonMatch) {
      try {
        const parsed = JSON.parse(jsonMatch[0]) as {
          decision?: string;
          summary?: string;
          issues?: string[];
        };

        const decision = parsed.decision === 'approved'
          ? 'approved'
          : 'changes_requested';

        return {
          decision,
          summary: parsed.summary ?? '未返回摘要。',
          issues: Array.isArray(parsed.issues) ? parsed.issues : [],
          raw: normalized,
        };
      } catch {
        // 继续走兜底解析。
      }
    }

    const issueSignals = ['需修复', '问题', '缺陷', '不通过', '建议修改'];
    const approvedSignals = ['通过', '无问题', '无需修改', 'approved'];
    const hasIssue = issueSignals.some((item) => normalized.includes(item));
    const approved = approvedSignals.some((item) => normalized.includes(item));

    return {
      decision: approved && !hasIssue ? 'approved' : 'changes_requested',
      summary: normalized,
      issues: hasIssue ? [normalized] : [],
      raw: normalized,
    };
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
  private requireRole(roleId?: string): RoleDefinition {
    if (!roleId) {
      throw new Error('节点未绑定角色。');
    }

    const role = this.payload.roles.find((item) => item.id === roleId);
    if (!role) {
      throw new Error(`未找到角色 ${roleId}。`);
    }

    if (!role.enabled) {
      throw new Error(`角色 ${role.name} 当前未启用。`);
    }

    return role;
  }

  /**
   * 创建可变执行状态。
   *
   * Args:
   * startNodeId: 起始节点标识。
   * executionState: 可选恢复状态。
   *
   * Returns:
   * 返回内部可变状态对象。
   */
  private createMutableState(
    startNodeId: string,
    executionState?: WorkflowExecutionState,
  ): MutableWorkflowState {
    return {
      queue: executionState?.queue ? [...executionState.queue] : [startNodeId],
      logs: executionState?.logs ? [...executionState.logs] : [],
      artifacts: executionState?.artifacts
        ? executionState.artifacts.map((item) => ({
            ...item,
            metadata: item.metadata ? { ...item.metadata } : undefined,
          }))
        : [],
      totalStepCount: executionState?.totalStepCount ?? 0,
      visitCounts: new Map(
        Object.entries(executionState?.visitCounts ?? {}).map(([key, value]) => [
          key,
          value,
        ]),
      ),
      mergeArrivals: new Map(
        Object.entries(executionState?.mergeArrivals ?? {}).map(([key, value]) => [
          key,
          new Set(value),
        ]),
      ),
    };
  }

  /**
   * 将当前执行状态序列化为可恢复对象。
   *
   * Args:
   * state: 内部可变状态。
   * pendingApproval: 可选等待审批信息。
   *
   * Returns:
   * 返回可恢复的执行状态。
   */
  private snapshotState(
    state: MutableWorkflowState,
    pendingApproval?: WorkflowPendingApproval,
  ): WorkflowExecutionState {
    return {
      queue: [...state.queue],
      logs: [...state.logs],
      artifacts: state.artifacts.map((item) => ({
        ...item,
        metadata: item.metadata ? { ...item.metadata } : undefined,
      })),
      totalStepCount: state.totalStepCount,
      visitCounts: Object.fromEntries(state.visitCounts.entries()),
      mergeArrivals: Object.fromEntries(
        Array.from(state.mergeArrivals.entries()).map(([key, value]) => [
          key,
          Array.from(value),
        ]),
      ),
      pendingApproval,
    };
  }

  /**
   * 构造人工说明工件。
   *
   * Args:
   * nodeId: 节点标识。
   * instruction: 人工补充说明。
   *
   * Returns:
   * 返回工件对象。
   */
  private buildManualInstructionArtifact(
    nodeId: string,
    instruction: string,
  ): WorkflowArtifact {
    return {
      id: randomUUID(),
      type: 'approval-note',
      producerNodeId: nodeId,
      content: instruction,
      metadata: {
        source: 'manual-approval',
      },
    };
  }

  /**
   * 构造出边映射。
   *
   * Args:
   * edges: 边数组。
   *
   * Returns:
   * 返回出边映射。
   */
  private buildOutgoingMap(edges: WorkflowEdge[]): Map<string, WorkflowEdge[]> {
    const map = new Map<string, WorkflowEdge[]>();

    for (const edge of edges) {
      const list = map.get(edge.from) ?? [];
      list.push(edge);
      map.set(edge.from, list);
    }

    return map;
  }

  /**
   * 构造入边映射。
   *
   * Args:
   * edges: 边数组。
   *
   * Returns:
   * 返回入边映射。
   */
  private buildIncomingMap(edges: WorkflowEdge[]): Map<string, Set<string>> {
    const map = new Map<string, Set<string>>();

    for (const edge of edges) {
      const set = map.get(edge.to) ?? new Set<string>();
      set.add(edge.from);
      map.set(edge.to, set);
    }

    return map;
  }

  /**
   * 判断边是否命中当前条件。
   *
   * Args:
   * edge: 工作流边。
   * conditions: 节点执行结果条件。
   *
   * Returns:
   * 若命中则返回 true。
   */
  private edgeMatched(
    edge: WorkflowEdge,
    conditions: WorkflowCondition[],
  ): boolean {
    return edge.condition === 'always' || conditions.includes(edge.condition);
  }
}