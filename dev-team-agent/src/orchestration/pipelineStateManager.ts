/**
 * 流水线状态持久化管理器。
 *
 * 负责将流水线执行状态序列化到文件系统 `.dev-team/pipelines/{id}/state.json`，
 * 支持在中断后恢复执行（断点续跑）。
 *
 * 对应 M7 设计文档中的「流水线状态」持久化层级。
 */

import { mkdir, readFile, writeFile, readdir, rm } from 'node:fs/promises';
import { join } from 'node:path';
import type {
  WorkflowArtifact,
  PipelineStatusSnapshot,
  NodeStatus,
} from '../config/types.js';

/* ------------------------------------------------------------------ */
/*  类型定义                                                            */
/* ------------------------------------------------------------------ */

/**
 * 持久化的流水线状态。
 */
export interface PersistedPipelineState {
  /** 流水线 ID */
  pipelineId: string;
  /** 工作流 ID */
  workflowId: string;
  /** 工作流名称 */
  workflowName: string;
  /** 用户目标 */
  goal: string;
  /** 编排模式 */
  mode: 'manual' | 'ai-manager';
  /** 整体状态 */
  status: PipelineStatusSnapshot['status'];
  /** 各节点执行状态 */
  nodeStates: PersistedNodeState[];
  /** 工件引用列表（不存储完整内容，只存 ID 和类型） */
  artifactRefs: ArtifactRef[];
  /** 执行队列（待执行的节点 ID 列表） */
  pendingQueue: string[];
  /** 节点访问计数 */
  visitCounts: Record<string, number>;
  /** 总步数 */
  totalStepCount: number;
  /** 创建时间 */
  createdAt: string;
  /** 最后更新时间 */
  updatedAt: string;
  /** 版本号（用于格式兼容性） */
  version: number;
}

/**
 * 持久化的节点状态。
 */
export interface PersistedNodeState {
  /** 节点 ID */
  nodeId: string;
  /** 节点名称 */
  nodeName: string;
  /** 节点状态 */
  status: NodeStatus;
  /** 角色 ID */
  roleId?: string;
  /** 输出摘要 */
  outputSummary?: string;
  /** 产出工件 ID */
  artifactId?: string;
}

/**
 * 工件引用（轻量）。
 */
export interface ArtifactRef {
  /** 工件 ID */
  id: string;
  /** 类型 */
  type: string;
  /** 生产者节点 ID */
  producerNodeId: string;
}

/** 当前持久化格式版本 */
const STATE_VERSION = 1;

/* ------------------------------------------------------------------ */
/*  PipelineStateManager                                              */
/* ------------------------------------------------------------------ */

/**
 * 流水线状态持久化管理器。
 *
 * 功能：
 * - savePipelineState：保存流水线快照到文件
 * - loadPipelineState：从文件恢复流水线状态
 * - listPipelines：列出所有已保存的流水线
 * - deletePipelineState：清理历史流水线数据
 */
export class PipelineStateManager {
  /** 存储根目录 */
  private readonly baseDir: string;

  /**
   * 构造器。
   *
   * 参数：
   *   workspaceRoot (string): 工作区根目录路径。
   */
  constructor(workspaceRoot: string) {
    this.baseDir = join(workspaceRoot, '.dev-team', 'pipelines');
  }

  /**
   * 保存流水线执行状态。
   *
   * 参数：
   *   state (PersistedPipelineState): 要保存的状态。
   */
  async savePipelineState(state: PersistedPipelineState): Promise<void> {
    const dir = join(this.baseDir, state.pipelineId);
    await mkdir(dir, { recursive: true });

    const filePath = join(dir, 'state.json');
    const data: PersistedPipelineState = {
      ...state,
      updatedAt: new Date().toISOString(),
      version: STATE_VERSION,
    };
    await writeFile(filePath, JSON.stringify(data, null, 2), 'utf-8');
  }

  /**
   * 加载指定流水线的执行状态。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID。
   *
   * 返回：
   *   PersistedPipelineState | undefined: 状态对象，不存在则返回 undefined。
   */
  async loadPipelineState(pipelineId: string): Promise<PersistedPipelineState | undefined> {
    const filePath = join(this.baseDir, pipelineId, 'state.json');
    try {
      const raw = await readFile(filePath, 'utf-8');
      const parsed = JSON.parse(raw) as PersistedPipelineState;

      // 版本兼容性检查
      if (parsed.version !== STATE_VERSION) {
        return undefined;
      }

      return parsed;
    } catch {
      return undefined;
    }
  }

  /**
   * 列出所有已保存的流水线状态摘要。
   *
   * 返回：
   *   Array<{ pipelineId: string; status: string; updatedAt: string }>: 摘要列表。
   */
  async listPipelines(): Promise<Array<{
    pipelineId: string;
    status: string;
    updatedAt: string;
    goal: string;
  }>> {
    try {
      const entries = await readdir(this.baseDir, { withFileTypes: true });
      const results: Array<{
        pipelineId: string;
        status: string;
        updatedAt: string;
        goal: string;
      }> = [];

      for (const entry of entries) {
        if (entry.isDirectory()) {
          const state = await this.loadPipelineState(entry.name);
          if (state) {
            results.push({
              pipelineId: state.pipelineId,
              status: state.status,
              updatedAt: state.updatedAt,
              goal: state.goal,
            });
          }
        }
      }

      // 按更新时间倒序
      results.sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
      return results;
    } catch {
      return [];
    }
  }

  /**
   * 删除指定流水线的持久化数据。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID。
   *
   * 返回：
   *   boolean: 删除成功返回 true。
   */
  async deletePipelineState(pipelineId: string): Promise<boolean> {
    const dir = join(this.baseDir, pipelineId);
    try {
      await rm(dir, { recursive: true, force: true });
      return true;
    } catch {
      return false;
    }
  }

  /**
   * 清理所有已完成或已失败的旧流水线数据。
   *
   * 参数：
   *   maxAge (number): 最大保留毫秒数，默认 7 天。
   *
   * 返回：
   *   number: 清理的流水线数量。
   */
  async cleanupOldPipelines(maxAge: number = 7 * 24 * 60 * 60 * 1000): Promise<number> {
    const pipelines = await this.listPipelines();
    const cutoff = new Date(Date.now() - maxAge).toISOString();
    let cleaned = 0;

    for (const p of pipelines) {
      if (
        (p.status === 'completed' || p.status === 'failed') &&
        p.updatedAt < cutoff
      ) {
        if (await this.deletePipelineState(p.pipelineId)) {
          cleaned++;
        }
      }
    }

    return cleaned;
  }

  /**
   * 从流水线状态与工件列表构造持久化对象。
   *
   * 便捷工厂方法，将运行时状态转换为可持久化的格式。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID。
   *   workflowId (string): 工作流 ID。
   *   workflowName (string): 工作流名称。
   *   goal (string): 用户目标。
   *   mode ('manual' | 'ai-manager'): 编排模式。
   *   snapshot (PipelineStatusSnapshot): 流水线状态快照。
   *   artifacts (WorkflowArtifact[]): 当前工件列表。
   *   pendingQueue (string[]): 待执行队列。
   *   visitCounts (Map<string, number>): 节点访问计数。
   *   totalStepCount (number): 总步数。
   *
   * 返回：
   *   PersistedPipelineState: 可持久化的状态对象。
   */
  buildPersistedState(
    pipelineId: string,
    workflowId: string,
    workflowName: string,
    goal: string,
    mode: 'manual' | 'ai-manager',
    snapshot: PipelineStatusSnapshot,
    artifacts: WorkflowArtifact[],
    pendingQueue: string[],
    visitCounts: Map<string, number>,
    totalStepCount: number,
  ): PersistedPipelineState {
    const now = new Date().toISOString();
    return {
      pipelineId,
      workflowId,
      workflowName,
      goal,
      mode,
      status: snapshot.status,
      nodeStates: snapshot.nodes.map((n) => ({
        nodeId: n.nodeId,
        nodeName: n.nodeName,
        status: n.status,
        roleId: undefined,
        outputSummary: n.outputPreview,
        artifactId: undefined,
      })),
      artifactRefs: artifacts.map((a) => ({
        id: a.id,
        type: a.type,
        producerNodeId: a.producerNodeId,
      })),
      pendingQueue,
      visitCounts: Object.fromEntries(visitCounts),
      totalStepCount,
      createdAt: snapshot.startedAt || now,
      updatedAt: now,
      version: STATE_VERSION,
    };
  }
}
