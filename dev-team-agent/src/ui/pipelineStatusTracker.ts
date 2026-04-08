/**
 * 流水线状态跟踪器。
 *
 * 监听 WorkflowEngine 的节点事件，维护流水线状态快照，
 * 并通过回调将状态变更推送给 Webview。
 *
 * 本模块是 M6（UI 集成）的核心桥梁，连接引擎事件与前端展示。
 */

import type {
  NodeStatus,
  PipelineNodeSnapshot,
  PipelineStatusSnapshot,
  ProviderStatusSnapshot,
  ArtifactSummary,
  WebviewPushMessage,
  WorkflowNode,
  WorkflowDefinition,
} from '../config/types.js';

/* ------------------------------------------------------------------ */
/*  类型定义                                                            */
/* ------------------------------------------------------------------ */

/** 消息推送回调 */
export type MessagePushCallback = (message: WebviewPushMessage) => void;

/** 跟踪器配置 */
export interface PipelineTrackerOptions {
  /** 流水线 ID */
  pipelineId: string;
  /** 工作流定义 */
  workflow: WorkflowDefinition;
  /** 用户目标 */
  goal: string;
  /** 编排模式 */
  mode: 'manual' | 'ai-manager';
  /** 消息推送回调 */
  onMessage: MessagePushCallback;
}

/* ------------------------------------------------------------------ */
/*  PipelineStatusTracker                                             */
/* ------------------------------------------------------------------ */

/**
 * 流水线状态跟踪器。
 *
 * 功能：
 * - 维护所有节点的实时状态
 * - 将引擎事件翻译为 Webview 推送消息
 * - 提供快照查询接口
 */
export class PipelineStatusTracker {
  /** 流水线 ID */
  private readonly pipelineId: string;

  /** 工作流名称 */
  private readonly workflowName: string;

  /** 用户目标 */
  private readonly goal: string;

  /** 编排模式 */
  private readonly mode: 'manual' | 'ai-manager';

  /** 消息推送回调 */
  private readonly onMessage: MessagePushCallback;

  /** 节点状态映射 */
  private nodeSnapshots: Map<string, PipelineNodeSnapshot> = new Map();

  /** 整体状态 */
  private pipelineStatus: PipelineStatusSnapshot['status'] = 'planned';

  /** 已完成步数 */
  private completedSteps: number = 0;

  /** 总步数 */
  private totalSteps: number = 0;

  /** 开始时间 */
  private startedAt: string;

  /** 最后更新时间 */
  private updatedAt: string;

  /**
   * 构造器。
   *
   * 参数：
   *   options (PipelineTrackerOptions): 跟踪器配置。
   */
  constructor(options: PipelineTrackerOptions) {
    this.pipelineId = options.pipelineId;
    this.workflowName = options.workflow.name;
    this.goal = options.goal;
    this.mode = options.mode;
    this.onMessage = options.onMessage;
    this.startedAt = new Date().toISOString();
    this.updatedAt = this.startedAt;

    // 初始化所有节点为 pending 状态
    this.initializeNodes(options.workflow.nodes);
  }

  /* ================================================================ */
  /*  引擎事件处理方法                                                   */
  /* ================================================================ */

  /**
   * 处理流水线开始事件。
   */
  onPipelineStarted(): void {
    this.pipelineStatus = 'running';
    this.updatedAt = new Date().toISOString();
    this.pushStatusUpdate();
  }

  /**
   * 处理节点开始执行事件。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   *   roleName (string): 可选角色名称。
   *   providerName (string): 可选供应商名称。
   *   modelId (string): 可选模型 ID。
   */
  onNodeStarted(
    nodeId: string,
    roleName?: string,
    providerName?: string,
    modelId?: string,
  ): void {
    const snapshot = this.nodeSnapshots.get(nodeId);
    if (!snapshot) {
      return;
    }

    snapshot.status = 'running';
    snapshot.startedAt = new Date().toISOString();
    if (roleName) {
      snapshot.roleName = roleName;
    }
    if (providerName) {
      snapshot.providerName = providerName;
    }
    if (modelId) {
      snapshot.modelId = modelId;
    }

    this.updatedAt = new Date().toISOString();

    this.onMessage({
      type: 'node:status-change',
      nodeId,
      status: 'running',
    });
    this.pushStatusUpdate();
  }

  /**
   * 处理节点流式输出增量。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   *   roleName (string): 角色名称。
   *   delta (string): 增量文本。
   */
  onNodeOutputDelta(nodeId: string, roleName: string, delta: string): void {
    this.onMessage({
      type: 'node:output-delta',
      nodeId,
      roleName,
      delta,
    });
  }

  /**
   * 处理节点执行完成事件。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   *   outputPreview (string): 可选输出摘要。
   */
  onNodeCompleted(nodeId: string, outputPreview?: string): void {
    const snapshot = this.nodeSnapshots.get(nodeId);
    if (!snapshot) {
      return;
    }

    snapshot.status = 'completed';
    snapshot.completedAt = new Date().toISOString();
    if (outputPreview) {
      snapshot.outputPreview = outputPreview;
    }

    this.completedSteps++;
    this.updatedAt = new Date().toISOString();

    this.onMessage({
      type: 'node:status-change',
      nodeId,
      status: 'completed',
    });
    this.pushStatusUpdate();
  }

  /**
   * 处理节点执行失败事件。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   *   errorMessage (string): 可选错误信息。
   */
  onNodeFailed(nodeId: string, errorMessage?: string): void {
    const snapshot = this.nodeSnapshots.get(nodeId);
    if (!snapshot) {
      return;
    }

    snapshot.status = 'failed';
    snapshot.completedAt = new Date().toISOString();
    if (errorMessage) {
      snapshot.outputPreview = errorMessage;
    }

    this.updatedAt = new Date().toISOString();

    this.onMessage({
      type: 'node:status-change',
      nodeId,
      status: 'failed',
    });
    this.pushStatusUpdate();
  }

  /**
   * 处理节点等待审批事件。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   */
  onNodeWaiting(nodeId: string): void {
    const snapshot = this.nodeSnapshots.get(nodeId);
    if (!snapshot) {
      return;
    }

    snapshot.status = 'waiting';
    this.pipelineStatus = 'waiting';
    this.updatedAt = new Date().toISOString();

    this.onMessage({
      type: 'node:status-change',
      nodeId,
      status: 'waiting',
    });
    this.pushStatusUpdate();
  }

  /**
   * 处理节点跳过事件。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   */
  onNodeSkipped(nodeId: string): void {
    const snapshot = this.nodeSnapshots.get(nodeId);
    if (!snapshot) {
      return;
    }

    snapshot.status = 'skipped';
    this.completedSteps++;
    this.updatedAt = new Date().toISOString();

    this.onMessage({
      type: 'node:status-change',
      nodeId,
      status: 'skipped',
    });
    this.pushStatusUpdate();
  }

  /**
   * 处理工件产出事件。
   *
   * 参数：
   *   artifact (ArtifactSummary): 工件摘要信息。
   */
  onArtifactProduced(artifact: ArtifactSummary): void {
    this.onMessage({
      type: 'artifact:produced',
      artifact,
    });
  }

  /**
   * 处理供应商状态更新事件。
   *
   * 参数：
   *   providers (ProviderStatusSnapshot[]): 供应商状态列表。
   */
  onProviderStatusUpdate(providers: ProviderStatusSnapshot[]): void {
    this.onMessage({
      type: 'provider:status',
      providers,
    });
  }

  /**
   * 处理流水线完成事件。
   *
   * 参数：
   *   status ('completed' | 'failed'): 最终状态。
   */
  onPipelineFinished(status: 'completed' | 'failed'): void {
    this.pipelineStatus = status;
    this.updatedAt = new Date().toISOString();
    this.pushStatusUpdate();
  }

  /* ================================================================ */
  /*  快照查询                                                         */
  /* ================================================================ */

  /**
   * 获取当前流水线完整状态快照。
   *
   * 返回：
   *   PipelineStatusSnapshot: 完整状态快照。
   */
  getSnapshot(): PipelineStatusSnapshot {
    return {
      pipelineId: this.pipelineId,
      workflowName: this.workflowName,
      goal: this.goal,
      mode: this.mode,
      status: this.pipelineStatus,
      nodes: [...this.nodeSnapshots.values()],
      totalSteps: this.totalSteps,
      completedSteps: this.completedSteps,
      startedAt: this.startedAt,
      updatedAt: this.updatedAt,
    };
  }

  /**
   * 获取指定节点的状态快照。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   *
   * 返回：
   *   PipelineNodeSnapshot | undefined: 节点快照。
   */
  getNodeSnapshot(nodeId: string): PipelineNodeSnapshot | undefined {
    return this.nodeSnapshots.get(nodeId);
  }

  /**
   * 获取当前正在执行的节点列表。
   *
   * 返回：
   *   PipelineNodeSnapshot[]: 正在执行的节点。
   */
  getRunningNodes(): PipelineNodeSnapshot[] {
    return [...this.nodeSnapshots.values()].filter(
      (n) => n.status === 'running',
    );
  }

  /* ================================================================ */
  /*  私有方法                                                         */
  /* ================================================================ */

  /**
   * 初始化所有节点状态。
   *
   * 参数：
   *   nodes (WorkflowNode[]): 工作流节点定义列表。
   */
  private initializeNodes(nodes: WorkflowNode[]): void {
    for (const node of nodes) {
      this.nodeSnapshots.set(node.id, {
        nodeId: node.id,
        nodeName: node.name,
        nodeType: node.type,
        status: 'pending',
      });
    }
    // 不计 start/end 节点为有效步骤
    this.totalSteps = nodes.filter(
      (n) => n.type !== 'start' && n.type !== 'end' && n.type !== 'merge',
    ).length;
  }

  /**
   * 推送完整状态更新到 Webview。
   */
  private pushStatusUpdate(): void {
    this.onMessage({
      type: 'pipeline:status-update',
      pipeline: this.getSnapshot(),
    });
  }
}
