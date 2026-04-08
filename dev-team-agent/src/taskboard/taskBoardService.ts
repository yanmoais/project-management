import { randomUUID } from 'node:crypto';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import * as vscode from 'vscode';

/**
 * 任务板基础状态定义。
 */
export type TaskBoardBaseStatus =
  | 'planned'
  | 'ready'
  | 'running'
  | 'review'
  | 'completed';

/**
 * 任务板显示状态定义。
 */
export type TaskBoardDisplayStatus = TaskBoardBaseStatus | 'blocked';

/**
 * 任务板任务定义。
 */
export interface TaskBoardTask {
  id: string;
  title: string;
  description: string;
  workflowId?: string;
  ownerRoleId?: string;
  dependencyIds: string[];
  baseStatus: TaskBoardBaseStatus;
  blockedManually: boolean;
  blockedReason?: string;
  latestRunId?: string;
  createdAt: string;
  updatedAt: string;
}

/**
 * 任务板存储结构定义。
 */
interface TaskBoardState {
  version: string;
  tasks: TaskBoardTask[];
}

/**
 * 任务板保存输入定义。
 */
export interface TaskBoardTaskInput {
  id?: string;
  title: string;
  description?: string;
  workflowId?: string;
  ownerRoleId?: string;
  dependencyIds?: string[];
  blockedReason?: string;
}

const TASK_BOARD_VERSION = '0.1.0';
const TASK_STATUS_FLOW: TaskBoardBaseStatus[] = [
  'planned',
  'ready',
  'running',
  'review',
  'completed',
];

/**
 * 任务板服务。
 *
 * 负责持久化任务编排板、依赖关系、阻塞状态和手动推进结果。
 */
export class TaskBoardService implements vscode.Disposable {
  private readonly changeEmitter = new vscode.EventEmitter<void>();
  private readonly boardFilePath: string;

  /**
   * 初始化任务板服务。
   *
   * Args:
   * context: 扩展上下文。
   */
  constructor(private readonly context: vscode.ExtensionContext) {
    this.boardFilePath = path.join(
      this.context.globalStorageUri.fsPath,
      'task-board.json',
    );
  }

  /**
   * 任务板变更事件。
   *
   * Returns:
   * 返回事件对象。
   */
  get onDidChange(): vscode.Event<void> {
    return this.changeEmitter.event;
  }

  /**
   * 初始化任务板文件。
   *
   * Returns:
   * 返回初始化完成后的 Promise。
   */
  async initialize(): Promise<void> {
    await fs.mkdir(this.context.globalStorageUri.fsPath, { recursive: true });

    try {
      await fs.access(this.boardFilePath);
    } catch {
      await this.writeState({
        version: TASK_BOARD_VERSION,
        tasks: [],
      });
    }
  }

  /**
   * 获取任务板文件路径。
   *
   * Returns:
   * 返回任务板文件绝对路径。
   */
  getBoardFilePath(): string {
    return this.boardFilePath;
  }

  /**
   * 读取全部任务。
   *
   * Returns:
   * 返回任务数组。
   */
  async listTasks(): Promise<TaskBoardTask[]> {
    const state = await this.readState();
    return state.tasks.map((task) => ({
      ...task,
      dependencyIds: [...task.dependencyIds],
    }));
  }

  /**
   * 新建或更新任务。
   *
   * Args:
   * input: 任务输入。
   *
   * Returns:
   * 返回保存后的任务对象。
   */
  async upsertTask(input: TaskBoardTaskInput): Promise<TaskBoardTask> {
    const state = await this.readState();
    const now = new Date().toISOString();
    const normalizedDependencyIds = this.normalizeDependencyIds(
      input.id,
      input.dependencyIds ?? [],
    );

    let nextTask: TaskBoardTask;
    const existingIndex = state.tasks.findIndex((task) => task.id === input.id);
    if (existingIndex >= 0) {
      const current = state.tasks[existingIndex];
      nextTask = {
        ...current,
        title: input.title.trim(),
        description: (input.description ?? '').trim(),
        workflowId: input.workflowId?.trim() || undefined,
        ownerRoleId: input.ownerRoleId?.trim() || undefined,
        dependencyIds: normalizedDependencyIds,
        blockedReason: (input.blockedReason ?? '').trim() || undefined,
        updatedAt: now,
      };
      state.tasks.splice(existingIndex, 1, nextTask);
    } else {
      nextTask = {
        id: randomUUID(),
        title: input.title.trim(),
        description: (input.description ?? '').trim(),
        workflowId: input.workflowId?.trim() || undefined,
        ownerRoleId: input.ownerRoleId?.trim() || undefined,
        dependencyIds: normalizedDependencyIds,
        baseStatus: 'planned',
        blockedManually: false,
        blockedReason: (input.blockedReason ?? '').trim() || undefined,
        createdAt: now,
        updatedAt: now,
      };
      state.tasks.push(nextTask);
    }

    this.validateState(state);
    await this.writeState(state);
    this.changeEmitter.fire();
    return nextTask;
  }

  /**
   * 删除任务。
   *
   * Args:
   * taskId: 任务标识。
   *
   * Returns:
   * 返回删除完成后的 Promise。
   */
  async deleteTask(taskId: string): Promise<void> {
    const state = await this.readState();
    state.tasks = state.tasks
      .filter((task) => task.id !== taskId)
      .map((task) => ({
        ...task,
        dependencyIds: task.dependencyIds.filter((dependencyId) => dependencyId !== taskId),
      }));

    await this.writeState(state);
    this.changeEmitter.fire();
  }

  /**
   * 推进任务状态。
   *
   * Args:
   * taskId: 任务标识。
   *
   * Returns:
   * 返回推进后的任务对象。
   */
  async advanceTask(taskId: string): Promise<TaskBoardTask> {
    return this.shiftTaskStatus(taskId, 1);
  }

  /**
   * 回退任务状态。
   *
   * Args:
   * taskId: 任务标识。
   *
   * Returns:
   * 返回回退后的任务对象。
   */
  async retreatTask(taskId: string): Promise<TaskBoardTask> {
    return this.shiftTaskStatus(taskId, -1);
  }

  /**
   * 切换任务阻塞状态。
   *
   * Args:
   * taskId: 任务标识。
   * blockedReason: 阻塞原因。
   *
   * Returns:
   * 返回更新后的任务对象。
   */
  async toggleTaskBlocked(
    taskId: string,
    blockedReason?: string,
  ): Promise<TaskBoardTask> {
    const state = await this.readState();
    const task = state.tasks.find((item) => item.id === taskId);
    if (!task) {
      throw new Error('未找到指定任务。');
    }

    task.blockedManually = !task.blockedManually;
    task.blockedReason = task.blockedManually
      ? (blockedReason ?? task.blockedReason ?? '已手动标记为阻塞。').trim()
      : undefined;
    task.updatedAt = new Date().toISOString();

    await this.writeState(state);
    this.changeEmitter.fire();
    return { ...task, dependencyIds: [...task.dependencyIds] };
  }

  /**
   * 计算任务当前显示状态。
   *
   * Args:
   * task: 当前任务。
   * tasks: 全量任务数组。
   *
   * Returns:
   * 返回显示状态。
   */
  resolveDisplayStatus(
    task: TaskBoardTask,
    tasks: TaskBoardTask[],
  ): TaskBoardDisplayStatus {
    if (task.blockedManually) {
      return 'blocked';
    }

    const dependencyMap = new Map(tasks.map((item) => [item.id, item]));
    for (const dependencyId of task.dependencyIds) {
      const dependency = dependencyMap.get(dependencyId);
      if (!dependency || dependency.baseStatus !== 'completed' || dependency.blockedManually) {
        return 'blocked';
      }
    }

    return task.baseStatus;
  }

  /**
   * 释放服务资源。
   *
   * Returns:
   * 无返回值。
   */
  dispose(): void {
    this.changeEmitter.dispose();
  }

  /**
   * 移动任务状态。
   *
   * Args:
   * taskId: 任务标识。
   * delta: 偏移量。
   *
   * Returns:
   * 返回更新后的任务对象。
   */
  private async shiftTaskStatus(
    taskId: string,
    delta: number,
  ): Promise<TaskBoardTask> {
    const state = await this.readState();
    const task = state.tasks.find((item) => item.id === taskId);
    if (!task) {
      throw new Error('未找到指定任务。');
    }

    const currentIndex = TASK_STATUS_FLOW.indexOf(task.baseStatus);
    const nextIndex = Math.max(
      0,
      Math.min(TASK_STATUS_FLOW.length - 1, currentIndex + delta),
    );
    task.baseStatus = TASK_STATUS_FLOW[nextIndex];
    task.updatedAt = new Date().toISOString();

    await this.writeState(state);
    this.changeEmitter.fire();
    return { ...task, dependencyIds: [...task.dependencyIds] };
  }

  /**
   * 读取任务板状态。
   *
   * Returns:
   * 返回任务板状态对象。
   */
  private async readState(): Promise<TaskBoardState> {
    try {
      const raw = await fs.readFile(this.boardFilePath, 'utf8');
      const parsed = JSON.parse(raw) as TaskBoardState;
      const normalized = this.normalizeState(parsed);
      this.validateState(normalized);
      return normalized;
    } catch {
      const fallback = this.normalizeState({
        version: TASK_BOARD_VERSION,
        tasks: [],
      });
      await this.writeState(fallback);
      return fallback;
    }
  }

  /**
   * 写入任务板状态。
   *
   * Args:
   * state: 任务板状态对象。
   *
   * Returns:
   * 返回写入完成后的 Promise。
   */
  private async writeState(state: TaskBoardState): Promise<void> {
    await fs.mkdir(path.dirname(this.boardFilePath), { recursive: true });
    await fs.writeFile(
      this.boardFilePath,
      JSON.stringify(state, null, 2),
      'utf8',
    );
  }

  /**
   * 归一化任务板状态。
   *
   * Args:
   * state: 原始状态对象。
   *
   * Returns:
   * 返回归一化后的状态对象。
   */
  private normalizeState(state: TaskBoardState): TaskBoardState {
    const tasks = Array.isArray(state.tasks)
      ? state.tasks.map((task) => ({
          id: task.id || randomUUID(),
          title: String(task.title || '未命名任务').trim(),
          description: String(task.description || '').trim(),
          workflowId: task.workflowId?.trim() || undefined,
          ownerRoleId: task.ownerRoleId?.trim() || undefined,
          dependencyIds: this.normalizeDependencyIds(task.id, task.dependencyIds || []),
          baseStatus: TASK_STATUS_FLOW.includes(task.baseStatus)
            ? task.baseStatus
            : 'planned',
          blockedManually: Boolean(task.blockedManually),
          blockedReason: task.blockedReason?.trim() || undefined,
          latestRunId: task.latestRunId?.trim() || undefined,
          createdAt: task.createdAt || new Date().toISOString(),
          updatedAt: task.updatedAt || task.createdAt || new Date().toISOString(),
        }))
      : [];

    return {
      version: TASK_BOARD_VERSION,
      tasks,
    };
  }

  /**
   * 校验任务板状态。
   *
   * Args:
   * state: 任务板状态对象。
   *
   * Returns:
   * 无返回值；校验失败时抛出异常。
   */
  private validateState(state: TaskBoardState): void {
    const taskIds = new Set<string>();

    for (const task of state.tasks) {
      if (!task.title.trim()) {
        throw new Error('任务标题不能为空。');
      }

      if (taskIds.has(task.id)) {
        throw new Error(`任务标识重复：${task.id}`);
      }

      taskIds.add(task.id);
    }

    for (const task of state.tasks) {
      for (const dependencyId of task.dependencyIds) {
        if (!taskIds.has(dependencyId)) {
          throw new Error(`任务 ${task.title} 依赖了不存在的任务 ${dependencyId}。`);
        }
      }
    }
  }

  /**
   * 归一化依赖标识数组。
   *
   * Args:
   * taskId: 当前任务标识。
   * dependencyIds: 原始依赖数组。
   *
   * Returns:
   * 返回归一化后的依赖数组。
   */
  private normalizeDependencyIds(
    taskId: string | undefined,
    dependencyIds: string[],
  ): string[] {
    const values: string[] = [];
    const seen = new Set<string>();

    for (const rawId of dependencyIds || []) {
      const dependencyId = String(rawId || '').trim();
      if (!dependencyId || dependencyId === taskId || seen.has(dependencyId)) {
        continue;
      }

      seen.add(dependencyId);
      values.push(dependencyId);
    }

    return values;
  }
}