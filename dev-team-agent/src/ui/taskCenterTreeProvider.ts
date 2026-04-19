import * as vscode from 'vscode';
import { parsePatch } from 'diff';
import { ConfigManager } from '../config/configManager.js';
import { mapMcpProviderPhaseLabel } from '../mcp/mcpProvider.js';
import type {
  DevTeamStoredConfig,
  ExecutionMode,
  RoleDefinition,
  WorkflowArtifact,
  WorkflowDefinition,
  WorkflowNode,
} from '../config/types.js';
import { RuntimeLogService } from '../runtime/runtimeLogService.js';
import type { RuntimeEvent } from '../runtime/runtimeEvents.js';
import {
  readWorkflowRunRecords,
  type WorkflowRunRecord,
} from '../runtime/workflowRunRecordStore.js';
import {
  TaskBoardService,
  type TaskBoardTask,
} from '../taskboard/taskBoardService.js';

/**
 * 主面板中使用的 MCP 状态定义。
 */
export interface TaskCenterMcpStatus {
  enabled: boolean;
  available: boolean;
  phase:
    | 'disabled'
    | 'api-unavailable'
    | 'registered'
    | 'definitions-refresh-requested'
    | 'definitions-provided'
    | 'definition-resolved';
  message: string;
}

/**
 * 主面板继续执行回调定义。
 */
type ResumeWorkflowHandler = (
  runId: string,
  promptForInstruction: boolean,
  instruction?: string,
) => Promise<string>;

/**
 * 主面板运行默认工作流回调定义。
 */
type RunWorkflowHandler = () => Promise<string>;

/**
 * Webview 消息定义。
 */
type TaskCenterViewMessage =
  | { type: 'ready' | 'refresh' }
  | { type: 'open-config' | 'open-diagnostics' | 'toggle-agent-tools' | 'clear-logs' | 'run-default-workflow' }
  | { type: 'resume-run'; runId: string; promptForInstruction?: boolean; instruction?: string };

/**
 * 界面色调定义。
 */
type UiTone = 'muted' | 'success' | 'warning' | 'danger';

/**
 * 推导后的运行摘要定义。
 */
interface DerivedRunState {
  runId: string;
  workflowId: string;
  workflowName: string;
  goal: string;
  mode?: ExecutionMode;
  status: 'planned' | 'running' | 'waiting' | 'completed' | 'failed';
  createdAt: string;
  updatedAt: string;
  waitingReason?: string;
  summary?: string;
  currentNodeId?: string;
  currentNodeName?: string;
  toolName?: string;
  lastRoleName?: string;
  lastModelLabel?: string;
  lastRouteLabel?: string;
  modelStatus: 'not-called' | 'running' | 'completed' | 'failed';
  outputPreview?: string;
  canResume: boolean;
  pendingNodeId?: string;
  record?: WorkflowRunRecord;
  events: RuntimeEvent[];
}

/**
 * 概览卡片定义。
 */
interface TaskCenterOverviewItem {
  label: string;
  value: string;
  helper: string;
}

/**
 * 顶部提示定义。
 */
interface TaskCenterNotice {
  tone: UiTone;
  text: string;
}

/**
 * 运行卡片定义。
 */
interface TaskCenterRunCard {
  runId: string;
  workflowName: string;
  goal: string;
  modeLabel: string;
  statusLabel: string;
  statusTone: UiTone;
  currentNodeLabel: string;
  toolLabel: string;
  roleLabel: string;
  modelLabel: string;
  modelStatusLabel: string;
  realtimeLabel: string;
  updatedLabel: string;
  waitingReason?: string;
  summary?: string;
  outputLabel?: string;
  routeLabel?: string;
  canResume: boolean;
}

/**
 * 工作流步骤卡片定义。
 */
interface TaskCenterStepCard {
  id: string;
  name: string;
  typeLabel: string;
  statusLabel: string;
  statusTone: UiTone;
  roleName?: string;
  modelLabel?: string;
  workLabel: string;
  executionLabel?: string;
  outputLabel?: string;
  routeLabel?: string;
  relationLabel?: string;
  reviewLabel?: string;
  canResume: boolean;
  runId?: string;
}

/**
 * 看板卡片定义。
 */
interface TaskCenterBoardCard {
  id: string;
  title: string;
  detail: string;
  statusLabel: string;
  statusTone: UiTone;
  metaLabels: string[];
  canResume: boolean;
  runId?: string;
}

/**
 * 看板列定义。
 */
interface TaskCenterBoardColumn {
  label: string;
  emptyText: string;
  cards: TaskCenterBoardCard[];
}

/**
 * 日志卡片定义。
 */
interface TaskCenterLogCard {
  id: string;
  time: string;
  title: string;
  detail: string;
  tone: UiTone;
  scopeLabel: string;
  metaLabels: string[];
  nodeLabel?: string;
  runLabel?: string;
}

/**
 * 角色执行清单卡片定义。
 */
interface TaskCenterExecutionCard {
  id: string;
  title: string;
  statusLabel: string;
  statusTone: UiTone;
  roleLabel: string;
  modelLabel?: string;
  executionLabel?: string;
  updatedLabel?: string;
  outputLabel?: string;
  routeLabel?: string;
  canResume: boolean;
  runId?: string;
}

/**
 * 按角色流式会话卡片定义。
 */
interface TaskCenterRoleStreamCard {
  id: string;
  title: string;
  eventType: string;
  statusLabel: string;
  statusTone: UiTone;
  activityPriority: number;
  activityLabel?: string;
  activityTone?: UiTone;
  streamLabel: string;
  nodeLabel?: string;
  modelLabel?: string;
  updatedLabel: string;
  updatedAt: string;
  chunkCount: number;
  chunkLabel?: string;
  detailLabel: string;
  detail: string;
  detailFull: string;
  canExpand: boolean;
}

/**
 * 文件变更卡片定义。
 */
interface TaskCenterFileChangeCard {
  id: string;
  actionLabel: string;
  statusLabel: string;
  statusTone: UiTone;
  pathLabel: string;
  sourceLabel: string;
  changeLabel?: string;
  detail?: string;
}

/**
 * 工件卡片定义。
 */
interface TaskCenterArtifactCard {
  id: string;
  title: string;
  tone: UiTone;
  metaLabels: string[];
  summary?: string;
  preview: string;
  fullPreview: string;
  canExpand: boolean;
  previewMono?: boolean;
}

/**
 * 归档运行卡片定义。
 */
interface TaskCenterArchiveCard {
  id: string;
  runId: string;
  workflowName: string;
  goal: string;
  statusLabel: string;
  statusTone: UiTone;
  updatedLabel: string;
  summary: string;
  metaLabels: string[];
  detailPreview?: string;
  detailFull?: string;
  canExpand: boolean;
}

/**
 * Webview 推送状态定义。
 */
interface TaskCenterSnapshot {
  title: string;
  subtitle: string;
  workflowName: string;
  workflowDescription: string;
  notice?: TaskCenterNotice;
  mcpLabel: string;
  mcpTone: UiTone;
  overview: TaskCenterOverviewItem[];
  activeRun?: TaskCenterRunCard;
  workflowSteps: TaskCenterStepCard[];
  roleStreams: TaskCenterRoleStreamCard[];
  executionCards: TaskCenterExecutionCard[];
  fileChanges: TaskCenterFileChangeCard[];
  artifacts: TaskCenterArtifactCard[];
  archivedRuns: TaskCenterArchiveCard[];
  boardSourceLabel: string;
  boardColumns: TaskCenterBoardColumn[];
  logs: TaskCenterLogCard[];
  emptyArchiveText: string;
  emptyLogText: string;
}

/**
 * 工作状态主面板提供器。
 *
 * 负责把真实配置、运行记录、任务板和运行日志聚合成单视图，
 * 并提供继续执行工作流与快速入口操作。
 */
export class TaskCenterViewProvider
  implements vscode.WebviewViewProvider, vscode.Disposable
{
  private readonly disposables: vscode.Disposable[] = [];
  private view: vscode.WebviewView | undefined;
  private readonly snapshotTimeoutMs = 2500;
  private isPostingState = false;
  private hasPendingState = false;

  /**
   * 初始化主面板提供器。
   *
   * Args:
   * configManager: 配置管理器。
   * taskBoardService: 任务板服务。
   * runtimeLogService: 运行日志服务。
   * runRecordFilePath: 工作流运行记录文件路径。
   * resumeWorkflowHandler: 继续执行回调。
  * runWorkflowHandler: 运行默认工作流回调。
   * getMcpStatus: MCP 状态获取回调。
   */
  constructor(
    private readonly configManager: ConfigManager,
    private readonly taskBoardService: TaskBoardService,
    private readonly runtimeLogService: RuntimeLogService,
    private readonly runRecordFilePath: string,
    private readonly resumeWorkflowHandler: ResumeWorkflowHandler,
    private readonly runWorkflowHandler: RunWorkflowHandler,
    private readonly getMcpStatus: () => TaskCenterMcpStatus,
  ) {
    this.disposables.push(
      this.taskBoardService.onDidChange(() => {
        void this.postState();
      }),
    );
    this.disposables.push(
      this.runtimeLogService.onDidChange(() => {
        void this.postState();
      }),
    );
  }

  /**
   * 解析并渲染 Webview 视图。
   *
   * Args:
   * webviewView: 当前视图实例。
   *
   * Returns:
   * 返回解析完成后的 Promise。
   */
  async resolveWebviewView(webviewView: vscode.WebviewView): Promise<void> {
    this.view = webviewView;
    webviewView.webview.options = {
      enableScripts: true,
    };
    webviewView.webview.html = this.buildHtml();

    webviewView.webview.onDidReceiveMessage(
      (message: TaskCenterViewMessage) => {
        void this.handleMessage(message).catch((error) => {
          void vscode.window.showErrorMessage(
            error instanceof Error ? error.message : '工作状态面板消息处理失败。',
          );
        });
      },
      undefined,
      this.disposables,
    );

    webviewView.onDidDispose(() => {
      this.view = undefined;
    }, undefined, this.disposables);

    void this.postState();
  }

  /**
   * 主动刷新视图状态。
   *
   * Returns:
   * 返回刷新完成后的 Promise。
   */
  async refresh(): Promise<void> {
    await this.postState();
  }

  /**
   * 释放提供器资源。
   *
   * Returns:
   * 无返回值。
   */
  dispose(): void {
    while (this.disposables.length > 0) {
      this.disposables.pop()?.dispose();
    }
  }

  /**
   * 处理来自 Webview 的消息。
   *
   * Args:
   * message: 前端消息对象。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async handleMessage(message: TaskCenterViewMessage): Promise<void> {
    switch (message.type) {
      case 'ready':
      case 'refresh': {
        void this.postState();
        return;
      }
      case 'open-config': {
        await vscode.commands.executeCommand('devTeam.openConfig');
        return;
      }
      case 'open-diagnostics': {
        await vscode.commands.executeCommand('devTeam.showDiagnostics');
        return;
      }
      case 'toggle-agent-tools': {
        await vscode.commands.executeCommand('devTeam.toggleAgentTools');
        void this.postState();
        return;
      }
      case 'clear-logs': {
        await vscode.commands.executeCommand('devTeam.clearRuntimeLogs');
        void this.postState();
        return;
      }
      case 'run-default-workflow': {
        await this.runDefaultWorkflow();
        return;
      }
      case 'resume-run': {
        await this.resumeRun(
          message.runId,
          Boolean(message.promptForInstruction),
          message.instruction,
        );
        return;
      }
      default: {
        return;
      }
    }
  }

  /**
   * 执行工作流继续操作。
   *
   * Args:
   * runId: 运行标识。
   * promptForInstruction: 是否先让用户补充说明。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async resumeRun(
    runId: string,
    promptForInstruction: boolean,
    instruction?: string,
  ): Promise<void> {
    try {
      const summary = await this.resumeWorkflowHandler(
        runId,
        promptForInstruction,
        instruction,
      );
      void vscode.window.showInformationMessage(truncateText(summary, 120));
    } catch (error) {
      void vscode.window.showErrorMessage(
        error instanceof Error ? error.message : '继续执行失败。',
      );
    }

    await this.postState();
  }

  /**
   * 触发默认工作流运行。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async runDefaultWorkflow(): Promise<void> {
    try {
      const summary = await this.runWorkflowHandler();
      if (!summary.startsWith('已取消')) {
        void vscode.window.showInformationMessage(truncateText(summary, 120));
      }
    } catch (error) {
      void vscode.window.showErrorMessage(
        error instanceof Error ? error.message : '运行默认工作流失败。',
      );
    }

    await this.postState();
  }

  /**
   * 向前端推送最新状态。
   *
   * Returns:
   * 返回推送完成后的 Promise。
   */
  private async postState(): Promise<void> {
    if (!this.view) {
      return;
    }

    if (this.isPostingState) {
      this.hasPendingState = true;
      return;
    }

    this.isPostingState = true;

    try {
      do {
        this.hasPendingState = false;

        const currentView: vscode.WebviewView | undefined = this.view;
        if (!currentView) {
          return;
        }

        const snapshot = await this.buildSnapshotWithTimeout();

        if (!this.view || this.view !== currentView) {
          continue;
        }

        await currentView.webview.postMessage({
          type: 'state',
          state: snapshot,
        });
      } while (this.hasPendingState);
    } finally {
      this.isPostingState = false;
    }
  }

  /**
   * 在限定时间内构造状态快照，避免面板因单个依赖阻塞而一直停留在加载中。
   *
   * Returns:
   * 返回可供前端渲染的快照对象。
   */
  private async buildSnapshotWithTimeout(): Promise<TaskCenterSnapshot> {
    let timeoutHandle: NodeJS.Timeout | undefined;

    return Promise.race([
      this.buildSnapshot().catch((error) => this.buildErrorSnapshot(error)),
      new Promise<TaskCenterSnapshot>((resolve) => {
        timeoutHandle = setTimeout(() => {
          resolve(
            this.buildErrorSnapshot(
              new Error('工作状态面板加载超时，请点击“刷新”或先打开配置中心检查配置。'),
            ),
          );
        }, this.snapshotTimeoutMs);
      }),
    ]).finally(() => {
      if (timeoutHandle) {
        clearTimeout(timeoutHandle);
      }
    });
  }

  /**
   * 构造前端渲染状态。
   *
   * Returns:
   * 返回聚合后的快照对象。
   */
  private async buildSnapshot(): Promise<TaskCenterSnapshot> {
    const [config, tasks, events, runRecords] = await Promise.all([
      this.configManager.loadConfig(),
      this.taskBoardService.listTasks(),
      this.runtimeLogService.readEvents(400),
      readWorkflowRunRecords(this.runRecordFilePath),
    ]);

    const runs = this.buildRunStates(events, runRecords);
  const activeRun = this.pickActiveRun(runs);
  const archivedRuns = this.buildArchiveCards(runs, activeRun?.runId);
    const activeWorkflow = this.pickActiveWorkflow(config, activeRun);
    const activeSteps = this.buildWorkflowStepCards(
      config,
      activeWorkflow,
      activeRun,
    );
    const roleStreams = this.buildRoleStreamCards(activeRun);
    const executionCards = this.buildExecutionCards(
      activeWorkflow,
      activeSteps,
      activeRun,
    );
    const fileChanges = this.buildFileChangeCards(activeRun);
    const artifacts = this.buildArtifactCards(activeWorkflow, activeRun);
    const boardColumns = this.buildBoardColumns(
      config,
      activeWorkflow,
      tasks,
      activeSteps,
      activeRun,
    );
    const mcpStatus = this.getMcpStatus();
    const latestEvent = events.at(-1);

    return {
      title: '开发团队工作状态',
      subtitle: '顶部只保留最常用入口，下方全部使用真实配置、真实日志和真实运行记录。',
      workflowName: activeWorkflow?.name ?? '未配置工作流',
      workflowDescription:
        activeWorkflow?.description ?? '请先在配置中心确认默认工作流与角色绑定。',
      notice: this.buildNotice(activeRun, boardColumns),
      mcpLabel: this.buildMcpLabel(mcpStatus),
      mcpTone: this.mapMcpTone(mcpStatus),
      overview: this.buildOverviewItems(
        config,
        activeWorkflow,
        activeRun,
        latestEvent,
        mcpStatus,
      ),
      activeRun: activeRun ? this.buildRunCard(activeRun) : undefined,
      workflowSteps: activeSteps,
      roleStreams,
      executionCards,
      fileChanges,
      artifacts,
      archivedRuns,
      boardSourceLabel: boardColumns.sourceLabel,
      boardColumns: boardColumns.columns,
      logs: this.buildLogCards(events, activeRun),
      emptyArchiveText: archivedRuns.length > 0
        ? '当前暂无新的归档运行。'
        : '还没有已完成或已失败的运行归档。',
      emptyLogText: activeRun
        ? '当前运行尚未产生新的操作日志。'
        : archivedRuns.length > 0
          ? '当前没有活动日志，历史结果已转入归档页。'
          : '还没有运行日志，等待工作流被触发。',
    };
  }

  /**
   * 构造错误态快照。
   *
   * Args:
   * error: 捕获到的异常对象。
   *
   * Returns:
   * 返回可供前端渲染的错误态快照。
   */
  private buildErrorSnapshot(error: unknown): TaskCenterSnapshot {
    const message = error instanceof Error ? error.message : '工作状态面板加载失败。';
    return {
      title: '开发团队工作状态',
      subtitle: '面板状态构建失败，请先修复配置或重试。',
      workflowName: '状态加载失败',
      workflowDescription: '当前无法读取工作流、日志或运行记录。',
      notice: {
        tone: 'danger',
        text: message,
      },
      mcpLabel: '状态不可用',
      mcpTone: 'danger',
      overview: [],
      workflowSteps: [],
      roleStreams: [],
      executionCards: [],
      fileChanges: [],
      artifacts: [],
      archivedRuns: [],
      boardSourceLabel: '当前无法生成看板内容。',
      boardColumns: [
        { label: '待处理', emptyText: '状态加载失败。', cards: [] },
        { label: '进行中', emptyText: '状态加载失败。', cards: [] },
        { label: '待审查', emptyText: '状态加载失败。', cards: [] },
      ],
      logs: [],
      emptyArchiveText: '请先修复错误后重新查看归档。',
      emptyLogText: '请先修复错误后重新打开面板。',
    };
  }

  /**
   * 构造顶部提示。
   *
   * Args:
   * activeRun: 当前活跃运行。
   * boardState: 看板状态对象。
   *
   * Returns:
   * 返回提示对象；若无需提示则返回 undefined。
   */
  private buildNotice(
    activeRun: DerivedRunState | undefined,
    boardState: {
      sourceLabel: string;
      columns: TaskCenterBoardColumn[];
    },
  ): TaskCenterNotice | undefined {
    if (activeRun?.status === 'waiting' && activeRun.waitingReason) {
      return {
        tone: 'danger',
        text: `当前运行正在等待人工继续：${activeRun.waitingReason}`,
      };
    }

    if (activeRun?.status === 'failed') {
      return {
        tone: 'danger',
        text: '最近一次工作流执行异常，请优先查看日志与当前节点输出。',
      };
    }

    if (boardState.sourceLabel.includes('自动派生')) {
      return {
        tone: 'warning',
        text: '任务板暂无手工任务，当前三栏内容根据默认工作流和运行状态实时派生。',
      };
    }

    return undefined;
  }

  /**
   * 构造概览卡片数组。
   *
   * Args:
   * config: 当前配置。
   * activeWorkflow: 当前活跃工作流。
   * activeRun: 当前活跃运行。
   * latestEvent: 最新日志事件。
   * mcpStatus: MCP 状态。
   *
   * Returns:
   * 返回概览卡片数组。
   */
  private buildOverviewItems(
    config: DevTeamStoredConfig,
    activeWorkflow: WorkflowDefinition | undefined,
    activeRun: DerivedRunState | undefined,
    latestEvent: RuntimeEvent | undefined,
    mcpStatus: TaskCenterMcpStatus,
  ): TaskCenterOverviewItem[] {
    const enabledProviders = config.providers.filter((item) => item.enabled).length;
    const enabledWorkflows = config.workflows.filter(
      (item) => item.enabled !== false,
    ).length;
    const enabledComposerCount = config.workflows.filter(
      (item) => item.enabled !== false && this.isComposerWorkflow(item),
    ).length;
    const activeWorkflowStepCount = this.countVisibleWorkflowNodes(activeWorkflow);
    const activeWorkflowRoleCount = new Set(
      (activeWorkflow?.nodes ?? [])
        .filter((node) => ['role', 'review', 'fix'].includes(node.type) && node.roleId)
        .map((node) => node.roleId),
    ).size;
    const instanceLabel = enabledComposerCount > 0
      ? `${enabledComposerCount} 个启用编排实例`
      : `${enabledWorkflows} 个可用工作流`;
    const workflowScopeLabel = activeWorkflow && this.isComposerWorkflow(activeWorkflow)
      ? `${Math.max(enabledComposerCount, 1)} 个启用编排实例`
      : `${enabledWorkflows} 个可用工作流`;

    return [
      {
        label: '当前工作流',
        value: activeWorkflow?.name ?? '未配置',
        helper: activeWorkflow
          ? `${activeWorkflowStepCount} 个工作节点，默认模式 ${mapModeLabel(activeWorkflow.runtimePolicy.executionMode)}，${workflowScopeLabel}`
          : '请先在配置中心选择默认工作流。',
      },
      {
        label: '运行状态',
        value: activeRun ? mapRunStatusLabel(activeRun.status) : '待触发',
        helper: activeRun
          ? truncateText(
              `当前节点：${activeRun.currentNodeName ?? '未进入节点'}；` +
                `MCP：${mapMcpToolNameLabel(activeRun.toolName)}；` +
                `模型：${mapModelInvocationLabel(activeRun.modelStatus)}` +
                (activeRun.lastModelLabel
                  ? `（${activeRun.lastModelLabel}）`
                  : ''),
              72,
            )
          : '等待从侧栏入口或桥接入口触发。',
      },
      {
        label: '模型连接',
        value: `${enabledProviders}/${config.providers.length}`,
        helper: `${instanceLabel}，当前实例 ${activeWorkflowRoleCount} 个角色，${this.buildMcpSummary(mcpStatus)}`,
      },
      {
        label: '最近更新',
        value: formatDateTimeText(activeRun?.updatedAt ?? latestEvent?.timestamp),
        helper:
          '看板基于任务板文件和运行日志事件刷新，属于事件驱动的近实时视图；当前会展示模型提示词与流式输出快照。' +
          (mcpStatus.message ? ` ${mcpStatus.message}` : ''),
      },
    ];
  }

  /**
   * 判断是否属于配置中心维护的编排工作流。
   *
   * Args:
   * workflow: 待判断的工作流。
   *
   * Returns:
   * 返回是否属于编排工作流。
   */
  private isComposerWorkflow(workflow: WorkflowDefinition | undefined): boolean {
    return Boolean(
      workflow
      && (
        workflow.origin === 'composer'
        || workflow.id === 'workflow-main'
        || workflow.id.startsWith('workflow-instance-')
      )
    );
  }

  /**
   * 统计当前工作流中用户可感知的工作节点数量。
   *
   * Args:
   * workflow: 当前工作流。
   *
   * Returns:
   * 返回过滤系统节点后的工作节点数。
   */
  private countVisibleWorkflowNodes(
    workflow: WorkflowDefinition | undefined,
  ): number {
    if (!workflow) {
      return 0;
    }

    return workflow.nodes.filter(
      (node) => !['start', 'end', 'parallel', 'merge'].includes(node.type),
    ).length;
  }

  /**
   * 选取当前应展示的工作流。
   *
   * Args:
   * config: 当前配置。
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回命中的工作流定义。
   */
  private pickActiveWorkflow(
    config: DevTeamStoredConfig,
    activeRun: DerivedRunState | undefined,
  ): WorkflowDefinition | undefined {
    if (activeRun?.workflowId) {
      const matched = config.workflows.find((item) => item.id === activeRun.workflowId);
      if (matched) {
        return matched;
      }
    }

    const enabledWorkflows = config.workflows.filter(
      (item) => item.enabled !== false,
    );

    const defaultWorkflow = enabledWorkflows.find(
      (item) => item.id === config.settings.defaultWorkflowId,
    );
    if (defaultWorkflow) {
      return defaultWorkflow;
    }

    return enabledWorkflows[0] ?? config.workflows.find(
      (item) => item.id === config.settings.defaultWorkflowId,
    ) ?? config.workflows[0];
  }

  /**
   * 构造运行摘要卡片。
   *
   * Args:
   * run: 推导后的运行状态。
   *
   * Returns:
   * 返回前端使用的运行卡片。
   */
  private buildRunCard(run: DerivedRunState): TaskCenterRunCard {
    return {
      runId: run.runId,
      workflowName: run.workflowName,
      goal: truncateText(run.goal || '未记录目标。', 160),
      modeLabel: mapModeLabel(run.mode),
      statusLabel: mapRunStatusLabel(run.status),
      statusTone: mapRunTone(run.status),
      currentNodeLabel: run.currentNodeName ?? '等待下一步或尚未开始',
      toolLabel: mapMcpToolNameLabel(run.toolName),
      roleLabel: run.lastRoleName ? `角色：${run.lastRoleName}` : '角色：尚未进入输出阶段',
      modelLabel: run.lastModelLabel ? `模型：${run.lastModelLabel}` : '模型：尚未记录实际调用',
      modelStatusLabel: `模型调用：${mapModelInvocationLabel(run.modelStatus)}`,
      realtimeLabel: '刷新机制：模型提示词与增量输出会实时写入运行日志，并同步驱动面板刷新。',
      updatedLabel: formatDateTimeText(run.updatedAt),
      waitingReason: run.waitingReason ? truncateText(run.waitingReason, 180) : undefined,
      summary: run.summary ? truncateStructuredText(run.summary, 320) : undefined,
      outputLabel: run.outputPreview ? truncateStructuredText(run.outputPreview, 320) : undefined,
      routeLabel: run.lastRouteLabel ? truncateStructuredText(run.lastRouteLabel, 220) : undefined,
      canResume: run.canResume,
    };
  }

  /**
   * 构造工作流步骤卡片数组。
   *
   * Args:
   * config: 当前配置。
   * workflow: 当前工作流。
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回步骤卡片数组。
   */
  private buildWorkflowStepCards(
    config: DevTeamStoredConfig,
    workflow: WorkflowDefinition | undefined,
    activeRun: DerivedRunState | undefined,
  ): TaskCenterStepCard[] {
    if (!workflow) {
      return [];
    }

    const roleMap = new Map(config.roles.map((item) => [item.id, item]));
    const providerMap = new Map(config.providers.map((item) => [item.id, item]));
    const nodeStatusMap = this.buildNodeStatusMap(workflow, activeRun);

    return workflow.nodes.map((node) => {
      const role = node.roleId ? roleMap.get(node.roleId) : undefined;
      const predecessors = this.getPredecessorNames(workflow, node.id);
      const status = nodeStatusMap.get(node.id) ?? 'idle';
      const pendingNodeId = activeRun?.pendingNodeId;
      const runtimeSummary = activeRun
        ? resolveNodeRuntimeSummary(node.id, activeRun.events)
        : undefined;

      return {
        id: node.id,
        name: node.name,
        typeLabel: mapNodeTypeLabel(node.type),
        statusLabel: mapNodeStatusLabel(status),
        statusTone: mapNodeStatusTone(status),
        roleName: runtimeSummary?.roleName ?? role?.name,
        modelLabel:
          runtimeSummary?.modelLabel
          ?? this.buildRoleModelLabel(config, providerMap, role),
        workLabel: truncateText(this.describeNodeWork(node, role), 88),
        executionLabel:
          runtimeSummary?.executionLabel
          ?? buildDefaultNodeExecutionLabel(node.type, status),
        outputLabel: runtimeSummary?.outputLabel,
        routeLabel: runtimeSummary?.routeLabel,
        relationLabel: predecessors.length
          ? `上游：${predecessors.join(' / ')}`
          : node.type === 'start'
            ? '入口节点'
            : undefined,
        reviewLabel: role?.reviewTargets?.length
          ? `审查：${role.reviewTargets.join('、')}`
          : undefined,
        canResume: Boolean(activeRun?.canResume && pendingNodeId === node.id),
        runId: activeRun?.runId,
      };
    });
  }

  /**
   * 构造节点状态映射。
   *
   * Args:
   * workflow: 当前工作流。
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回节点状态映射表。
   */
  private buildNodeStatusMap(
    workflow: WorkflowDefinition,
    activeRun: DerivedRunState | undefined,
  ): Map<string, 'idle' | 'running' | 'waiting' | 'failed' | 'completed'> {
    const result = new Map<string, 'idle' | 'running' | 'waiting' | 'failed' | 'completed'>();

    for (const node of workflow.nodes) {
      result.set(node.id, 'idle');
    }

    if (!activeRun) {
      return result;
    }

    if (activeRun.status !== 'planned') {
      const startNode = workflow.nodes.find((item) => item.type === 'start');
      if (startNode) {
        result.set(startNode.id, 'completed');
      }
    }

    for (const event of activeRun.events) {
      if (!event.nodeId) {
        continue;
      }

      if (event.type === 'node-started') {
        result.set(event.nodeId, 'running');
      }

      if (event.type === 'node-completed') {
        result.set(event.nodeId, 'completed');
      }
    }

    const visitCounts = activeRun.record?.executionState?.visitCounts ?? {};
    for (const [nodeId, count] of Object.entries(visitCounts)) {
      if (count > 0 && result.get(nodeId) !== 'running') {
        result.set(nodeId, 'completed');
      }
    }

    if (activeRun.status === 'waiting' && activeRun.pendingNodeId) {
      result.set(activeRun.pendingNodeId, 'waiting');
    }

    if (activeRun.status === 'failed' && activeRun.currentNodeId) {
      result.set(activeRun.currentNodeId, 'failed');
    }

    if (activeRun.status === 'completed') {
      const endNode = workflow.nodes.find((item) => item.type === 'end');
      if (endNode && activeRun.events.length > 0) {
        result.set(endNode.id, 'completed');
      }
    }

    return result;
  }

  /**
   * 构造三栏看板内容。
   *
   * Args:
   * config: 当前配置。
   * workflow: 当前工作流。
   * tasks: 任务板任务数组。
   * steps: 当前工作流步骤卡片。
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回看板来源说明和列数据。
   */
  private buildBoardColumns(
    config: DevTeamStoredConfig,
    workflow: WorkflowDefinition | undefined,
    tasks: TaskBoardTask[],
    steps: TaskCenterStepCard[],
    activeRun: DerivedRunState | undefined,
  ): {
    sourceLabel: string;
    columns: TaskCenterBoardColumn[];
  } {
    const defaultColumns: TaskCenterBoardColumn[] = [
      { label: '待处理', emptyText: '没有待排队任务。', cards: [] },
      { label: '进行中', emptyText: '没有进行中的任务。', cards: [] },
      { label: '待审查', emptyText: '没有审查阶段任务。', cards: [] },
    ];

    const workflowScopedTasks = tasks.filter((item) => {
      if (!workflow?.id) {
        return true;
      }

      return !item.workflowId || item.workflowId === workflow.id;
    });

    if (workflowScopedTasks.length > 0) {
      const taskMap = new Map(workflowScopedTasks.map((item) => [item.id, item]));

      for (const task of workflowScopedTasks.sort((left, right) =>
        right.updatedAt.localeCompare(left.updatedAt),
      )) {
        const displayStatus = this.taskBoardService.resolveDisplayStatus(
          task,
          workflowScopedTasks,
        );
        const column = pickTaskBoardColumn(defaultColumns, displayStatus);
        const roleName = task.ownerRoleId
          ? config.roles.find((item) => item.id === task.ownerRoleId)?.name
          : undefined;

        column.cards.push({
          id: task.id,
          title: task.title,
          detail: truncateText(
            task.blockedReason || task.description || '任务板未填写更多说明。',
            120,
          ),
          statusLabel: mapTaskBoardStatusLabel(displayStatus),
          statusTone: mapTaskBoardStatusTone(displayStatus),
          metaLabels: [
            roleName ? `角色：${roleName}` : '角色：未指定',
            task.dependencyIds.length
              ? `依赖：${task.dependencyIds.length} 项`
              : '依赖：无',
            task.latestRunId ? `运行：${shortRunId(task.latestRunId)}` : '运行：未绑定',
          ],
          canResume: Boolean(
            activeRun?.canResume && task.latestRunId && task.latestRunId === activeRun.runId,
          ),
          runId: task.latestRunId,
        });

        if (taskMap.has(task.id) && taskMap.get(task.id)?.blockedManually) {
          column.emptyText = '当前存在阻塞任务。';
        }
      }

      return {
        sourceLabel: '当前展示来源：真实任务板数据。刷新方式：任务板文件或运行日志变化后立即刷新，并展示模型提示词与流式输出快照。',
        columns: defaultColumns,
      };
    }

    const workflowNodes = workflow?.nodes.filter((item) =>
      !['start', 'end', 'parallel', 'merge'].includes(item.type),
    ) ?? [];
    const stepMap = new Map(steps.map((item) => [item.id, item]));

    for (const node of workflowNodes) {
      const step = stepMap.get(node.id);
      if (!step) {
        continue;
      }

      const targetColumn = node.type === 'review' || node.type === 'fix' || node.type === 'approval'
        ? defaultColumns[2]
        : step.statusTone === 'muted'
          ? defaultColumns[0]
          : defaultColumns[1];

      targetColumn.cards.push({
        id: step.id,
        title: step.name,
        detail: step.outputLabel ?? step.workLabel,
        statusLabel: step.statusLabel,
        statusTone: step.statusTone,
        metaLabels: [
          step.roleName ? `角色：${step.roleName}` : `类型：${step.typeLabel}`,
          step.modelLabel ?? '模型：未绑定',
          step.executionLabel ?? '执行：等待触发',
          step.relationLabel ?? '关系：入口直达',
        ],
        canResume: step.canResume,
        runId: step.runId,
      });
    }

    return {
      sourceLabel: '当前展示来源：根据默认工作流与最近运行状态自动派生。刷新方式：运行日志文件变化后立即刷新，并展示模型提示词与流式输出快照。',
      columns: defaultColumns,
    };
  }

  /**
   * 构造日志卡片数组。
   *
   * Args:
   * events: 全量运行日志事件。
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回日志卡片数组。
   */
  private buildLogCards(
    events: RuntimeEvent[],
    activeRun: DerivedRunState | undefined,
  ): TaskCenterLogCard[] {
    const scopedEvents = activeRun
      ? events.filter((item) => item.runId === activeRun.runId)
      : events;
    const focusedEvents = compactRuntimeLogEvents(scopedEvents).slice(-22);
    const showRunLabel = new Set(
      focusedEvents
        .map((item) => item.runId)
        .filter((item): item is string => Boolean(item)),
    ).size > 1;

    return focusedEvents.map((event) => ({
      id: event.id,
      time: formatDateTimeText(event.timestamp),
      title: event.title,
      detail: truncateStructuredText(event.detail || '无额外输出。', 420),
      tone: mapRuntimeLevelTone(event.level),
      scopeLabel: mapRuntimeScopeLabel(event.scope, event.type),
      metaLabels: buildRuntimeMetaLabels(event, showRunLabel),
      nodeLabel: event.nodeName,
      runLabel: showRunLabel && event.runId ? `运行 ${shortRunId(event.runId)}` : undefined,
    }));
  }

  /**
   * 构造角色执行清单。
   *
   * Args:
   * workflow: 当前工作流。
   * steps: 当前步骤卡片。
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回角色执行卡片数组。
   */
  private buildExecutionCards(
    workflow: WorkflowDefinition | undefined,
    steps: TaskCenterStepCard[],
    activeRun: DerivedRunState | undefined,
  ): TaskCenterExecutionCard[] {
    if (!workflow || !activeRun) {
      return [];
    }

    const stepMap = new Map(steps.map((item) => [item.id, item]));

    const executionCards: TaskCenterExecutionCard[] = [];

    for (const node of workflow.nodes.filter((item) => ['role', 'review', 'fix'].includes(item.type))) {
      const step = stepMap.get(node.id);
      if (!step) {
        continue;
      }

      if (
        step.statusLabel === '未执行'
        && !step.canResume
        && !step.outputLabel
      ) {
        continue;
      }

      const latestEvent = findLatestNodeEvent(activeRun.events, node.id, [
        'node-completed',
        'model-call-completed',
        'model-call-delta',
        'model-call-prompt',
        'model-call-started',
        'node-started',
      ]);

      executionCards.push({
        id: node.id,
        title: node.name,
        statusLabel: step.statusLabel,
        statusTone: step.statusTone,
        roleLabel: step.roleName ? `角色：${step.roleName}` : `类型：${step.typeLabel}`,
        modelLabel: step.modelLabel,
        executionLabel: step.executionLabel,
        updatedLabel: latestEvent ? formatDateTimeText(latestEvent.timestamp) : undefined,
        outputLabel:
          truncateStructuredText(
            extractStructuredOutputText(latestEvent)
            ?? step.outputLabel
            ?? '',
            420,
          ) || undefined,
        routeLabel:
          buildRouteReasonLabelFromEvent(latestEvent)
          ?? step.routeLabel,
        canResume: step.canResume,
        runId: step.runId,
      });
    }

    return executionCards;
  }

  /**
   * 构造按角色拆分的流式会话卡片。
   *
   * Args:
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回按 streamId 分组后的角色流式会话。
   */
  private buildRoleStreamCards(
    activeRun: DerivedRunState | undefined,
  ): TaskCenterRoleStreamCard[] {
    if (!activeRun) {
      return [];
    }

    const snapshotTimeMs = Date.now();

    const groupedEvents = new Map<string, RuntimeEvent[]>();

    for (const event of activeRun.events) {
      const streamId = readEventMetadata(event, 'streamId');
      if (!streamId || !event.type.startsWith('model-call-')) {
        continue;
      }

      const bucket = groupedEvents.get(streamId) ?? [];
      bucket.push(event);
      groupedEvents.set(streamId, bucket);
    }

    const roleStreams: TaskCenterRoleStreamCard[] = [];

    for (const [streamId, events] of groupedEvents.entries()) {
      const orderedEvents = [...events].sort((left, right) =>
        left.timestamp.localeCompare(right.timestamp),
      );
      const latestEvent = orderedEvents.at(-1);
      if (!latestEvent) {
        continue;
      }

      const latestDeltaEvent = findLatestRunEvent(orderedEvents, ['model-call-delta']);
      const promptEvent = findLatestRunEvent(orderedEvents, ['model-call-prompt']);
      const chunkCount = orderedEvents.filter((item) => item.type === 'model-call-delta').length;
      const activityState = resolveRoleStreamActivityState(
        latestEvent.type,
        latestEvent.timestamp,
        snapshotTimeMs,
      );
      const relatedArtifacts = (activeRun.record?.artifacts ?? []).filter(
        (artifact) => artifact.producerNodeId === latestEvent.nodeId,
      );
      const detailLabel = mapRoleStreamDetailLabel(latestEvent.type);
      const detailPreview = buildRoleStreamDetailPreview(
        latestEvent,
        latestDeltaEvent,
        promptEvent,
      );
      const detailFull = buildRoleStreamFullContext(
        orderedEvents,
        latestEvent,
        latestDeltaEvent,
        promptEvent,
        relatedArtifacts,
      );

      roleStreams.push({
        id: streamId,
        title: readEventMetadata(latestEvent, 'roleName') ?? latestEvent.nodeName ?? '未命名角色会话',
        eventType: latestEvent.type,
        statusLabel: mapRoleStreamStatusLabel(latestEvent.type),
        statusTone: mapRoleStreamStatusTone(latestEvent.type),
        activityPriority: activityState.priority,
        activityLabel: activityState.label,
        activityTone: activityState.tone,
        streamLabel: shortRoleStreamId(streamId),
        nodeLabel: latestEvent.nodeName ? `节点：${latestEvent.nodeName}` : undefined,
        modelLabel: buildModelLabelFromEvent(latestEvent) ?? buildModelLabelFromEvent(promptEvent),
        updatedLabel: formatDateTimeText(latestEvent.timestamp),
        updatedAt: latestEvent.timestamp,
        chunkCount,
        chunkLabel: chunkCount > 0 ? `增量片段：${chunkCount}` : undefined,
        detailLabel,
        detail: detailPreview,
        detailFull,
        canExpand: detailFull !== detailPreview,
      });
    }

    return roleStreams.sort(compareRoleStreamCards);
  }

  /**
   * 构造文件变更清单。
   *
   * Args:
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回文件变更卡片数组。
   */
  private buildFileChangeCards(
    activeRun: DerivedRunState | undefined,
  ): TaskCenterFileChangeCard[] {
    if (!activeRun) {
      return [];
    }

    return activeRun.events
      .filter((event) => isFileChangeEvent(event.type))
      .slice()
      .reverse()
      .map((event) => {
        const created = readBooleanEventMetadata(event, 'created');
        const hasChanges = readBooleanEventMetadata(event, 'hasChanges');
        const added = readNumericEventMetadata(event, 'added');
        const removed = readNumericEventMetadata(event, 'removed');
        const bytesWritten = readNumericEventMetadata(event, 'bytesWritten');
        const returnedChars = readNumericEventMetadata(event, 'returnedChars');
        const overwrite = readBooleanEventMetadata(event, 'overwrite');

        const detailParts: string[] = [];
        if (typeof returnedChars === 'number') {
          detailParts.push(`返回字符数：${returnedChars}`);
        }
        if (typeof bytesWritten === 'number') {
          detailParts.push(`写入字节数：${bytesWritten}`);
        }
        if (typeof overwrite === 'boolean') {
          detailParts.push(`允许覆盖：${overwrite ? '是' : '否'}`);
        }
        if (event.type === 'patch-previewed') {
          detailParts.push(hasChanges === false ? '当前仅预览，无需落地。' : '当前仅预览，尚未写回工作区。');
        }

        return {
          id: event.id,
          actionLabel: mapFileChangeActionLabel(event.type, created, hasChanges),
          statusLabel: mapFileChangeStatusLabel(event.type, hasChanges),
          statusTone: mapRuntimeLevelTone(event.level),
          pathLabel: event.detail || '未记录路径',
          sourceLabel: mapFileChangeSourceLabel(event.type),
          changeLabel:
            typeof added === 'number' || typeof removed === 'number'
              ? `代码变更：+${added ?? 0} / -${removed ?? 0}`
              : undefined,
          detail: detailParts.length > 0 ? detailParts.join('；') : undefined,
        } satisfies TaskCenterFileChangeCard;
      });
  }

  /**
   * 构造工件清单。
   *
   * Args:
   * workflow: 当前工作流。
   * activeRun: 当前活跃运行。
   *
   * Returns:
   * 返回工件卡片数组。
   */
  private buildArtifactCards(
    workflow: WorkflowDefinition | undefined,
    activeRun: DerivedRunState | undefined,
  ): TaskCenterArtifactCard[] {
    const artifacts = activeRun?.record?.artifacts ?? [];
    if (artifacts.length === 0) {
      return [];
    }

    const nodeMap = new Map((workflow?.nodes ?? []).map((item) => [item.id, item.name]));

    return artifacts
      .slice()
      .reverse()
      .map((artifact) => {
        const producerNodeName = nodeMap.get(artifact.producerNodeId) ?? artifact.producerNodeId;
        const patchSummary = summarizeArtifactPatch(artifact);
        const previewText = truncateStructuredText(
          artifact.content || '当前工件没有内容。',
          patchSummary.filePaths.length > 0 ? 900 : 520,
        );
        const fullPreviewText = truncateStructuredText(
          artifact.content || '当前工件没有内容。',
          patchSummary.filePaths.length > 0 ? 12000 : 6000,
        );
        const metaLabels = [
          `类型：${artifact.type}`,
          `产出节点：${producerNodeName}`,
          ...Object.entries(artifact.metadata ?? {}).map(([key, value]) => `${key}：${value}`),
        ];

        if (patchSummary.filePaths.length > 0) {
          metaLabels.push(`涉及文件：${patchSummary.filePaths.length}`);
        }

        if (patchSummary.addedLineCount > 0 || patchSummary.removedLineCount > 0) {
          metaLabels.push(
            `代码变更：+${patchSummary.addedLineCount} / -${patchSummary.removedLineCount}`,
          );
        }

        return {
          id: artifact.id,
          title: `${artifact.type} · ${producerNodeName}`,
          tone: mapArtifactTone(artifact, patchSummary),
          metaLabels,
          summary: patchSummary.fileSummary,
          preview: previewText,
          fullPreview: fullPreviewText,
          canExpand: fullPreviewText !== previewText,
          previewMono: patchSummary.filePaths.length > 0,
        } satisfies TaskCenterArtifactCard;
      });
  }

  /**
   * 构造归档运行清单。
   *
   * Args:
   * runs: 全部运行状态数组。
   * activeRunId: 当前活动运行标识。
   *
   * Returns:
   * 返回归档卡片数组。
   */
  private buildArchiveCards(
    runs: DerivedRunState[],
    activeRunId?: string,
  ): TaskCenterArchiveCard[] {
    return runs
      .filter(
        (item) =>
          item.runId !== activeRunId
          && !isActiveRunState(item)
          && (item.status === 'completed' || item.status === 'failed'),
      )
      .slice(0, 18)
      .map((item) => {
        const artifactCount = item.record?.artifacts.length ?? 0;
        const fileChangeCount = item.events.filter((event) =>
          isFileChangeEvent(event.type),
        ).length;
        const summaryText = truncateStructuredText(
          item.summary || item.outputPreview || '当前归档没有摘要。',
          420,
        );
        const artifactDetails = (item.record?.artifacts ?? [])
          .slice(-3)
          .map(
            (artifact, index) =>
              `${index + 1}. ${artifact.type} · ${artifact.producerNodeId}\n${truncateStructuredText(artifact.content || '当前工件没有内容。', 1200)}`,
          );
        const detailSections = [
          item.waitingReason ? `等待原因：${item.waitingReason}` : '',
          artifactDetails.length > 0
            ? `最近工件：\n${artifactDetails.join('\n\n')}`
            : '',
        ].filter(Boolean);
        const detailFull = detailSections.length > 0 ? detailSections.join('\n\n') : undefined;
        const detailPreview = detailFull
          ? truncateStructuredText(detailFull, 420)
          : undefined;

        return {
          id: item.runId,
          runId: item.runId,
          workflowName: item.workflowName,
          goal: item.goal,
          statusLabel: mapRunStatusLabel(item.status),
          statusTone: mapRunTone(item.status),
          updatedLabel: formatDateTimeText(item.updatedAt),
          summary: summaryText,
          metaLabels: [
            `模式：${mapModeLabel(item.mode)}`,
            `工件：${artifactCount}`,
            `文件变更：${fileChangeCount}`,
            `运行：${item.runId}`,
          ],
          detailPreview,
          detailFull,
          canExpand: Boolean(detailFull && detailFull !== detailPreview),
        } satisfies TaskCenterArchiveCard;
      });
  }

  /**
   * 构造运行状态数组。
   *
   * Args:
   * events: 运行日志事件数组。
   * runRecords: 运行记录数组。
   *
   * Returns:
   * 返回按最近更新时间倒序排列的运行状态数组。
   */
  private buildRunStates(
    events: RuntimeEvent[],
    runRecords: WorkflowRunRecord[],
  ): DerivedRunState[] {
    const groupedEvents = new Map<string, RuntimeEvent[]>();
    const recordMap = new Map(runRecords.map((item) => [item.runId, item]));

    for (const event of events) {
      if (!event.runId) {
        continue;
      }

      const bucket = groupedEvents.get(event.runId) ?? [];
      bucket.push(event);
      groupedEvents.set(event.runId, bucket);
    }

    const runIds = new Set<string>([
      ...groupedEvents.keys(),
      ...recordMap.keys(),
    ]);

    return Array.from(runIds)
      .map((runId) => {
        const runEvents = [...(groupedEvents.get(runId) ?? [])].sort((left, right) =>
          left.timestamp.localeCompare(right.timestamp),
        );
        const record = recordMap.get(runId);
        const firstEvent = runEvents[0];
        const lastEvent = runEvents.at(-1);
        const currentNode = resolveCurrentNode(runEvents, record);
        const status = resolveRunStatus(runEvents, record);
        const createdAt = record?.createdAt ?? firstEvent?.timestamp ?? '';
        const updatedAt = pickLatestTimestamp(record?.updatedAt, lastEvent?.timestamp, createdAt);
        const latestToolEvent = findLatestRunEvent(runEvents, [
          'mcp-tool-completed',
          'mcp-tool-invoked',
          'mcp-tool-failed',
        ]);
        const latestModelEvent = findLatestRunEvent(runEvents, [
          'model-call-failed',
          'model-call-completed',
          'model-call-delta',
          'model-call-prompt',
          'model-call-started',
        ]);
        const latestNodeCompletionEvent = findLatestRunEvent(runEvents, ['node-completed']);
        const latestOutputEvent = pickLatestEvent(
          latestModelEvent,
          latestNodeCompletionEvent,
        );

        return {
          runId,
          workflowId: record?.workflowId ?? firstEvent?.workflowId ?? '',
          workflowName:
            record?.workflowName ?? firstEvent?.workflowName ?? firstEvent?.workflowId ?? '未命名工作流',
          goal: record?.goal ?? firstEvent?.goal ?? '未记录目标。',
          mode: record?.mode,
          status,
          createdAt,
          updatedAt,
          waitingReason: record?.waitingReason,
          summary: record?.summary,
          currentNodeId: currentNode.nodeId,
          currentNodeName: currentNode.nodeName,
          toolName: readEventMetadata(latestToolEvent, 'toolName'),
          lastRoleName: readEventMetadata(latestOutputEvent, 'roleName'),
          lastModelLabel: buildModelLabelFromEvent(latestOutputEvent),
          lastRouteLabel:
            buildRouteReasonLabelFromEvent(latestOutputEvent)
            ?? buildRouteReasonLabelFromEvent(latestModelEvent),
          modelStatus: resolveModelInvocationStatus(
            latestModelEvent,
            latestNodeCompletionEvent,
            status,
          ),
          outputPreview: extractStructuredOutputText(latestOutputEvent),
          canResume: Boolean(
            record?.status === 'waiting' && record.executionState?.pendingApproval,
          ),
          pendingNodeId: record?.executionState?.pendingApproval?.nodeId,
          record,
          events: runEvents,
        } satisfies DerivedRunState;
      })
      .filter((item) => item.workflowId || item.events.length > 0)
      .sort((left, right) => right.updatedAt.localeCompare(left.updatedAt));
  }

  /**
   * 选取当前仍应展示在活动区的运行。
   *
   * Args:
   * runs: 已推导出的运行状态数组。
   *
   * Returns:
   * 返回活动运行；若不存在则返回 undefined。
   */
  private pickActiveRun(
    runs: DerivedRunState[],
  ): DerivedRunState | undefined {
    return runs.find((item) => isActiveRunState(item));
  }

  /**
   * 获取节点的上游节点名称数组。
   *
   * Args:
   * workflow: 当前工作流。
   * nodeId: 目标节点标识。
   *
   * Returns:
   * 返回上游节点名称数组。
   */
  private getPredecessorNames(
    workflow: WorkflowDefinition,
    nodeId: string,
  ): string[] {
    return workflow.edges
      .filter((edge) => edge.to === nodeId)
      .map((edge) => workflow.nodes.find((item) => item.id === edge.from)?.name)
      .filter((item): item is string => Boolean(item));
  }

  /**
   * 构造角色模型标签。
   *
   * Args:
   * config: 当前配置。
   * providerMap: 连接映射表。
   * role: 当前角色。
   *
   * Returns:
   * 返回角色模型标签；若不存在则返回 undefined。
   */
  private buildRoleModelLabel(
    config: DevTeamStoredConfig,
    providerMap: Map<string, DevTeamStoredConfig['providers'][number]>,
    role: RoleDefinition | undefined,
  ): string | undefined {
    if (!role) {
      return undefined;
    }

    const provider = providerMap.get(role.providerConnectionId);
    const catalog = config.modelCatalog[role.providerConnectionId] ?? [];
    const model = catalog.find((item) => item.id === role.modelId);

    return `${provider?.name ?? role.providerConnectionId} / ${model?.displayName ?? role.modelId ?? '未绑定模型'}`;
  }

  /**
   * 描述单个节点的工作内容。
   *
   * Args:
   * node: 当前节点。
   * role: 绑定角色。
   *
   * Returns:
   * 返回节点工作描述文本。
   */
  private describeNodeWork(
    node: WorkflowNode,
    role: RoleDefinition | undefined,
  ): string {
    if (node.type === 'command') {
      return node.command?.trim() || '命令节点未配置命令。';
    }

    if (node.type === 'approval') {
      return '等待人工确认后继续执行。';
    }

    if (node.type === 'decision') {
      return '根据上游工件与条件自动判断走向。';
    }

    if (node.type === 'parallel') {
      return '并行入口，后续多个角色会同时展开。';
    }

    if (node.type === 'merge') {
      return '并行汇聚点，等待所有分支到齐后继续。';
    }

    if (node.type === 'start') {
      return '工作流入口。';
    }

    if (node.type === 'end') {
      return '工作流收尾与交付节点。';
    }

    return role?.description || '节点未补充说明。';
  }

  /**
   * 构造 MCP 标签文本。
   *
   * Args:
   * status: MCP 当前状态。
   *
   * Returns:
   * 返回展示标签。
   */
  private buildMcpLabel(status: TaskCenterMcpStatus): string {
    switch (status.phase) {
      case 'definition-resolved':
        return '智能体工具可调用';
      case 'definitions-provided':
        return '智能体工具等待解析';
      case 'definitions-refresh-requested':
        return '智能体工具等待发现';
      case 'registered':
        return '智能体工具已注册';
      case 'api-unavailable':
        return '动态注册不可用';
      case 'disabled':
      default:
        return '智能体工具未开启';
    }
  }

  /**
   * 映射 MCP 色调。
   *
   * Args:
   * status: MCP 当前状态。
   *
   * Returns:
   * 返回色调值。
   */
  private mapMcpTone(status: TaskCenterMcpStatus): UiTone {
    switch (status.phase) {
      case 'definition-resolved':
        return 'success';
      case 'api-unavailable':
        return 'danger';
      case 'registered':
      case 'definitions-refresh-requested':
      case 'definitions-provided':
        return 'warning';
      case 'disabled':
      default:
        return 'muted';
    }
  }

  /**
   * 构造 MCP 阶段摘要文本。
   *
   * Args:
   * status: MCP 当前状态。
   *
   * Returns:
   * 返回适合在概览卡片中展示的摘要说明。
   */
  private buildMcpSummary(status: TaskCenterMcpStatus): string {
    switch (status.phase) {
      case 'definition-resolved':
        return 'Copilot 已解析 DevTeam 服务，后续命中工具时会调用插件内模型';
      case 'definitions-provided':
        return 'Copilot 已发现 DevTeam 服务，但当前对话未必已经开始调用插件工具';
      case 'definitions-refresh-requested':
        return '已请求 Copilot 刷新定义；在解析完成前，右侧回答仍可能来自 Copilot 自身模型';
      case 'registered':
        return '动态定义已注册，但尚未被 Copilot 发现；此时右侧回答仍是 Copilot 自身模型';
      case 'api-unavailable':
        return '当前环境未暴露动态注册能力，Copilot 无法调用 DevTeam MCP 工具';
      case 'disabled':
      default:
        return `当前阶段：${mapMcpProviderPhaseLabel(status.phase)}；此时右侧回答仍是 Copilot 自身模型`;
    }
  }

  /**
   * 构造 Webview HTML。
   *
   * Returns:
   * 返回完整 HTML 字符串。
   */
  private buildHtml(): string {
    return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>开发团队工作状态</title>
  <style>
    :root {
      color-scheme: light dark;
      --panel-bg: var(--vscode-sideBar-background);
      --surface: color-mix(in srgb, var(--vscode-sideBar-background) 88%, var(--vscode-editor-background));
      --surface-strong: color-mix(in srgb, var(--vscode-sideBar-background) 76%, var(--vscode-editor-background));
      --border: color-mix(in srgb, var(--vscode-panel-border) 88%, transparent);
      --text: var(--vscode-foreground);
      --muted: var(--vscode-descriptionForeground);
      --accent: var(--vscode-textLink-foreground);
      --tone-success: #2f8f5b;
      --tone-success-bg: color-mix(in srgb, #2f8f5b 18%, var(--surface));
      --tone-warning: #b87915;
      --tone-warning-bg: color-mix(in srgb, #b87915 18%, var(--surface));
      --tone-danger: #c74343;
      --tone-danger-bg: color-mix(in srgb, #c74343 18%, var(--surface));
      --tone-muted: var(--surface-strong);
      --tone-muted-fg: var(--muted);
    }
    * { box-sizing: border-box; }
    html, body { margin: 0; padding: 0; height: 100%; background: var(--panel-bg); color: var(--text); font-family: var(--vscode-font-family, sans-serif); font-size: var(--vscode-font-size, 13px); }
    body { overflow-y: auto; }
    button, select, summary { font: inherit; color: inherit; }
    h1, h2, h3, p { margin: 0; }

    .shell { display: flex; flex-direction: column; gap: 6px; padding: 8px 0; }

    .compact-header { display: flex; flex-direction: column; gap: 4px; padding: 6px 12px; }
    .header-row { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .header-info { display: flex; align-items: center; gap: 8px; min-width: 0; }
    .header-info h1 { font-size: 13px; font-weight: 700; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
    .header-actions { display: flex; gap: 3px; flex-shrink: 0; }
    .header-subtitle { color: var(--muted); font-size: 11px; line-height: 1.5; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }

    .tool-button, .action-button { display: inline-flex; align-items: center; justify-content: center; gap: 4px; height: 24px; padding: 0 8px; border: 1px solid var(--border); border-radius: 4px; background: var(--surface); color: var(--text); cursor: pointer; font-size: 11px; }
    .tool-button:hover, .action-button:hover { background: var(--surface-strong); }
    .action-button.primary { border-color: color-mix(in srgb, var(--accent) 50%, transparent); background: color-mix(in srgb, var(--accent) 14%, var(--surface)); color: var(--accent); }

    .pill { display: inline-flex; align-items: center; height: 18px; padding: 0 6px; border-radius: 9px; font-size: 10px; font-weight: 500; border: none; }
    .tone-success { color: var(--tone-success); background: var(--tone-success-bg); }
    .tone-warning { color: var(--tone-warning); background: var(--tone-warning-bg); }
    .tone-danger { color: var(--tone-danger); background: var(--tone-danger-bg); }
    .tone-muted { color: var(--tone-muted-fg); background: var(--tone-muted); }

    .tab-bar { display: flex; gap: 2px; padding: 0 12px 4px; flex-shrink: 0; }
    .tab-bar .tab { flex: none; padding: 3px 10px; border: none; border-radius: 4px; background: transparent; color: var(--muted); cursor: pointer; font-size: 12px; font-weight: 500; }
    .tab-bar .tab:hover { background: var(--surface); color: var(--text); }
    .tab-bar .tab.active { background: var(--surface); color: var(--text); font-weight: 600; }

    .tab-content { display: none; flex-direction: column; gap: 6px; padding: 0 12px; }
    .tab-content.active { display: flex; }

    .notice { display: none; padding: 6px 12px; margin: 0 12px; border-radius: 4px; border: 1px solid var(--border); white-space: pre-wrap; line-height: 1.5; font-size: 12px; background: var(--surface); }
    .notice.visible { display: block; }

    .card { border: 1px solid var(--border); border-radius: 6px; background: var(--surface); overflow: hidden; }
    .section-head { padding: 8px 10px 0; display: flex; align-items: flex-start; justify-content: space-between; gap: 8px; }
    .section-copy { display: flex; flex-direction: column; gap: 2px; min-width: 0; flex: 1; }
    .section-body { padding: 8px 10px 10px; display: flex; flex-direction: column; gap: 6px; }

    .card-title { font-size: 12px; font-weight: 600; line-height: 1.4; }
    .card-subtitle, .board-source, .run-meta, .muted-text, .run-detail, .log-detail, .step-meta { font-size: 11px; color: var(--muted); line-height: 1.5; }
    .run-detail, .log-detail, .step-meta, .board-detail, .structured-text { white-space: pre-wrap; word-break: break-word; }

    .overview-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 6px; }
    .overview-item { padding: 8px 10px; border-radius: 4px; border: 1px solid var(--border); background: var(--panel-bg); }
    .overview-label { color: var(--muted); font-size: 10px; letter-spacing: 0.06em; text-transform: uppercase; margin-bottom: 4px; }
    .overview-value { font-size: 15px; font-weight: 700; line-height: 1.3; }
    .overview-helper { margin-top: 3px; color: var(--muted); font-size: 11px; line-height: 1.4; }

    .run-card { display: flex; flex-direction: column; gap: 6px; }
    .run-card-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; flex-wrap: wrap; }
    .run-summary, .step-card, .board-card, .log-card { border: 1px solid var(--border); border-radius: 4px; background: var(--panel-bg); }
    .run-summary, .board-card, .log-card { padding: 8px 10px; }
    .run-title, .step-name, .board-title, .log-title { font-size: 12px; font-weight: 600; line-height: 1.4; }
    .run-actions, .card-actions, .step-actions { display: flex; flex-wrap: wrap; gap: 6px; }

    .step-stack, .board-stack, .log-stack { display: flex; flex-direction: column; gap: 4px; }
    .step-card { padding: 8px 10px; display: flex; flex-direction: column; gap: 6px; }
    .step-head, .board-head, .log-head { display: flex; align-items: flex-start; justify-content: space-between; gap: 6px; }
    .step-title-row, .board-title-row { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
    .step-work, .board-detail { font-size: 11px; line-height: 1.5; }

    .status-dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; background: var(--tone-muted-fg); }
    .status-dot.tone-success { background: var(--tone-success); }
    .status-dot.tone-warning { background: var(--tone-warning); }
    .status-dot.tone-danger { background: var(--tone-danger); }

    .meta-pills { display: flex; flex-wrap: wrap; gap: 4px; }
    .meta-pill { display: inline-flex; align-items: center; height: 18px; padding: 0 6px; border-radius: 3px; background: var(--surface-strong); font-size: 10px; line-height: 1; }

    .board-grid { display: grid; grid-template-columns: 1fr; gap: 6px; }
    .column { border: 1px solid var(--border); border-radius: 4px; background: var(--surface); overflow: hidden; }
    .column-head { padding: 6px 10px 0; display: flex; align-items: center; justify-content: space-between; gap: 6px; }
    .column-title { font-size: 12px; font-weight: 600; }
    .column-body { padding: 6px 10px 10px; display: flex; flex-direction: column; gap: 4px; }

    .empty { padding: 10px; border-radius: 4px; border: 1px dashed var(--border); background: var(--panel-bg); color: var(--muted); font-size: 11px; line-height: 1.5; text-align: center; }
    .mono { font-family: var(--vscode-editor-font-family, var(--vscode-font-family)); }

    .tab-section-label { display: flex; align-items: center; justify-content: space-between; gap: 6px; color: var(--muted); font-size: 11px; padding: 4px 0 2px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; }

    .detail-disclosure { margin-top: 4px; }
    .detail-disclosure summary { cursor: pointer; font-size: 11px; color: var(--accent); }
    .detail-disclosure summary:hover { text-decoration: underline; }

    .role-stream-actions { margin-top: 4px; }

    .eyebrow { color: var(--muted); font-size: 10px; letter-spacing: 0.1em; text-transform: uppercase; }

    @media (max-width: 1080px) { .overview-grid, .board-grid { grid-template-columns: 1fr; } }
  </style>
</head>
<body>
  <div class="shell">
    <header class="compact-header">
      <div class="header-row">
        <div class="header-info">
          <h1 id="heroTitle">工作状态</h1>
          <div class="pill tone-muted" id="mcpPill">加载中</div>
        </div>
        <div class="header-actions">
          <button class="tool-button" data-action="run-default-workflow" title="运行默认工作流">运行</button>
          <button class="tool-button" data-action="open-config" title="打开配置中心">配置</button>
          <button class="tool-button" data-action="open-diagnostics" title="打开环境诊断">诊断</button>
          <button class="tool-button" data-action="toggle-agent-tools" title="切换智能体工具">桥接</button>
          <button class="tool-button" data-action="refresh" title="刷新面板">刷新</button>
        </div>
      </div>
      <p class="header-subtitle" id="heroSubtitle">加载中…</p>
    </header>

    <nav class="tab-bar" id="mainTabBar">
      <button class="tab active" data-tab="overview">概览</button>
      <button class="tab" data-tab="workflow">流程</button>
      <button class="tab" data-tab="delivery">交付</button>
      <button class="tab" data-tab="board">看板</button>
      <button class="tab" data-tab="archive">归档</button>
      <button class="tab" data-tab="logs">日志</button>
    </nav>

    <section class="notice tone-warning" id="noticeBar"></section>

    <div class="tab-content active" data-panel="overview">
      <section class="card">
        <div class="section-head">
          <div class="section-copy">
            <h2 class="card-title">运行概览</h2>
            <p class="card-subtitle">从默认工作流、桥接状态和最近一次运行汇总当前工作状态。</p>
          </div>
        </div>
        <div class="section-body">
          <section class="overview-grid" id="overviewGrid"></section>
        </div>
      </section>
      <section class="card">
        <div class="section-head">
          <div class="section-copy">
            <h2 class="card-title">当前运行</h2>
            <p class="card-subtitle">聚焦当前活跃运行，等待继续的节点会直接提供继续入口。</p>
          </div>
        </div>
        <div class="section-body run-card" id="runCard"></div>
      </section>
    </div>

    <div class="tab-content" data-panel="workflow">
      <section class="card">
        <div class="section-head">
          <div class="section-copy">
            <h2 class="card-title">流程步骤</h2>
            <p class="card-subtitle">按当前默认工作流展示步骤层级，方便快速判断卡点和下一个节点。</p>
          </div>
        </div>
        <div class="section-body">
          <div class="step-stack" id="workflowSteps"></div>
        </div>
      </section>
    </div>

    <div class="tab-content" data-panel="delivery">
      <section class="card">
        <div class="section-head">
          <div class="section-copy">
            <h2 class="card-title">交付清单</h2>
            <p class="card-subtitle">把角色执行、文件变更和工件内容拆成独立清单，方便判断谁执行了、落地了什么、还缺什么确认。</p>
          </div>
        </div>
        <div class="section-body">
          <div class="tab-section-label">
            <span>按角色流式会话</span>
            <span class="pill tone-muted" id="roleStreamCount">0</span>
          </div>
          <div class="log-stack" id="roleStreamList"></div>

          <div class="tab-section-label">
            <span>角色执行清单</span>
            <span class="pill tone-muted" id="executionCount">0</span>
          </div>
          <div class="log-stack" id="executionList"></div>

          <div class="tab-section-label">
            <span>文件变更清单</span>
            <span class="pill tone-muted" id="fileChangeCount">0</span>
          </div>
          <div class="log-stack" id="fileChangeList"></div>

          <div class="tab-section-label">
            <span>工件清单</span>
            <span class="pill tone-muted" id="artifactCount">0</span>
          </div>
          <div class="log-stack" id="artifactList"></div>
        </div>
      </section>
    </div>

    <div class="tab-content" data-panel="board">
      <section class="card">
        <div class="section-head">
          <div class="section-copy">
            <h2 class="card-title">当前看板</h2>
            <p class="card-subtitle board-source" id="boardSource"></p>
          </div>
        </div>
        <div class="section-body">
          <div class="board-grid" id="boardGrid"></div>
        </div>
      </section>
    </div>

    <div class="tab-content" data-panel="archive">
      <section class="card">
        <div class="section-head">
          <div class="section-copy">
            <h2 class="card-title">运行归档</h2>
            <p class="card-subtitle">已完成或已失败的运行会沉淀到这里，清空活动日志后仍可按层级回看摘要与工件。</p>
          </div>
          <div class="pill tone-muted" id="archiveCount">0</div>
        </div>
        <div class="section-body">
          <div class="log-stack" id="archiveList"></div>
        </div>
      </section>
    </div>

    <div class="tab-content" data-panel="logs">
      <section class="card">
        <div class="section-head">
          <div class="section-copy">
            <h2 class="card-title">最近操作日志</h2>
            <p class="card-subtitle">只保留最近一段关键日志，便于快速回看运行和桥接动作。</p>
          </div>
          <button class="tool-button" data-action="clear-logs" style="min-height:26px;padding:0 8px;font-size:11px">清空日志</button>
        </div>
        <div class="section-body">
          <div class="log-stack" id="logList"></div>
        </div>
      </section>
    </div>
  </div>

  <script>
    const vscode = acquireVsCodeApi();
    const viewState = {
      current: null,
      expandedRoleStreams: Object.create(null),
      hasReceivedState: false,
      readyAttempts: 0,
      readyTimer: undefined
    };

    /**
     * 对文本做基础转义。
     *
     * Args:
     * value: 原始文本。
     *
     * Returns:
     * 返回安全文本。
     */
    function escapeHtml(value) {
      return String(value || '')
        .replace(/&/g, '&amp;')
        .replace(/</g, '&lt;')
        .replace(/>/g, '&gt;')
        .replace(/"/g, '&quot;')
        .replace(/'/g, '&#39;');
    }

    /**
     * 生成色调类名。
     *
     * Args:
     * tone: 色调值。
     *
     * Returns:
     * 返回类名字符串。
     */
    function toneClass(tone) {
      return 'tone-' + (tone || 'muted');
    }

    /**
     * 展示前端异常提示，避免整页卡死时没有反馈。
     *
     * Args:
     * message: 需要展示的提示文本。
     *
     * Returns:
     * 无返回值。
     */
    function showClientFailure(message) {
      var note = document.getElementById('noticeBar');
      if (note) {
        note.className = 'notice visible tone-danger';
        note.textContent = message;
      }

      var subtitle = document.getElementById('heroSubtitle');
      if (subtitle && (!subtitle.textContent || subtitle.textContent === '加载中…')) {
        subtitle.textContent = message;
      }

      console.error('[devTeam.mainView]', message);
    }

    /**
     * 请求宿主同步最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function requestStateSync() {
      if (viewState.hasReceivedState) {
        return;
      }

      viewState.readyAttempts += 1;
      vscode.postMessage({ type: 'ready' });
    }

    /**
     * 启动状态同步重试，避免首次消息丢失后界面一直停留在加载中。
     *
     * Returns:
     * 无返回值。
     */
    function ensureStateBootstrap() {
      requestStateSync();

      if (viewState.readyTimer) {
        return;
      }

      viewState.readyTimer = window.setInterval(function() {
        if (viewState.hasReceivedState) {
          window.clearInterval(viewState.readyTimer);
          viewState.readyTimer = undefined;
          return;
        }

        if (viewState.readyAttempts >= 6) {
          window.clearInterval(viewState.readyTimer);
          viewState.readyTimer = undefined;
          showClientFailure('工作状态面板等待状态同步超时，请点击“刷新”重试。');
          return;
        }

        requestStateSync();
      }, 800);
    }

    /**
     * 生成文件变更确认说明。
     *
     * Args:
     * target: 当前触发按钮。
     *
     * Returns:
     * 返回人工确认说明文本。
     */
    function buildFileChangeInstruction(target) {
      var lines = [
        '已确认以下文件变更，可以继续执行：',
        '- 动作：' + (target.dataset.actionLabel || '未记录'),
        '- 路径：' + (target.dataset.pathLabel || '未记录'),
        '- 来源：' + (target.dataset.sourceLabel || '未记录')
      ];

      if (target.dataset.statusLabel) {
        lines.push('- 状态：' + target.dataset.statusLabel);
      }

      if (target.dataset.changeLabel) {
        lines.push('- 代码变更：' + target.dataset.changeLabel);
      }

      if (target.dataset.detail) {
        lines.push('- 补充说明：' + target.dataset.detail);
      }

      return lines.join('\\n');
    }

    /**
     * 生成工件确认说明。
     *
     * Args:
     * target: 当前触发按钮。
     *
     * Returns:
     * 返回人工确认说明文本。
     */
    function buildArtifactInstruction(target) {
      var lines = [
        '已确认以下工件内容，可以继续执行：',
        '- 工件：' + (target.dataset.title || '未记录')
      ];

      if (target.dataset.summary) {
        lines.push('- 摘要：' + target.dataset.summary);
      }

      if (target.dataset.preview) {
        lines.push('- 预览：' + target.dataset.preview);
      }

      return lines.join('\\n');
    }

    /**
     * 渲染顶部提示。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function renderNotice(state) {
      const note = document.getElementById('noticeBar');
      if (!state.notice) {
        note.className = 'notice';
        note.textContent = '';
        return;
      }

      note.className = 'notice visible ' + toneClass(state.notice.tone);
      note.textContent = state.notice.text;
    }

    /**
     * 渲染概览卡片。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function renderOverview(state) {
      const container = document.getElementById('overviewGrid');
      if (!state.overview.length) {
        container.innerHTML = '';
        return;
      }

      container.innerHTML = state.overview.map(function(item) {
        return '<article class="overview-item">' +
          '<div class="overview-label">' + escapeHtml(item.label) + '</div>' +
          '<div class="overview-value">' + escapeHtml(item.value) + '</div>' +
          '<div class="overview-helper">' + escapeHtml(item.helper) + '</div>' +
          '</article>';
      }).join('');
    }

    /**
     * 渲染运行卡片。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function renderRunCard(state) {
      const container = document.getElementById('runCard');
      if (!state.activeRun) {
        container.innerHTML = '<div class="empty">还没有可展示的运行记录。可以点击顶部“运行”按钮直接触发默认工作流，或等待桥接入口写入真实运行数据。</div>';
        return;
      }

      const run = state.activeRun;
      const actionMarkup = run.canResume
        ? '<div class="run-actions">' +
            '<button class="action-button primary" data-action="resume-run" data-run-id="' + escapeHtml(run.runId) + '">继续执行</button>' +
            '<button class="action-button" data-action="resume-run-input" data-run-id="' + escapeHtml(run.runId) + '">补充说明后继续</button>' +
          '</div>'
        : '';

      container.innerHTML =
        '<div class="run-summary">' +
          '<div class="run-card-head">' +
            '<div>' +
              '<div class="run-title">' + escapeHtml(run.workflowName) + '</div>' +
              '<p class="run-meta">' + escapeHtml(run.goal) + '</p>' +
            '</div>' +
            '<div class="pill ' + toneClass(run.statusTone) + '">' + escapeHtml(run.statusLabel) + '</div>' +
          '</div>' +
          '<div class="meta-pills">' +
            '<span class="meta-pill">模式：' + escapeHtml(run.modeLabel) + '</span>' +
            '<span class="meta-pill">当前节点：' + escapeHtml(run.currentNodeLabel) + '</span>' +
            '<span class="meta-pill">MCP：' + escapeHtml(run.toolLabel) + '</span>' +
            '<span class="meta-pill">' + escapeHtml(run.modelStatusLabel) + '</span>' +
            '<span class="meta-pill mono">运行：' + escapeHtml(run.runId) + '</span>' +
            '<span class="meta-pill">更新时间：' + escapeHtml(run.updatedLabel) + '</span>' +
          '</div>' +
          '<p class="muted-text">' + escapeHtml(run.roleLabel) + '</p>' +
          '<p class="muted-text">' + escapeHtml(run.modelLabel) + '</p>' +
          '<p class="muted-text">' + escapeHtml(run.realtimeLabel) + '</p>' +
          (run.waitingReason ? '<p class="muted-text">等待原因：' + escapeHtml(run.waitingReason) + '</p>' : '') +
          (run.routeLabel ? '<div class="run-detail structured-text">路由说明：\n' + escapeHtml(run.routeLabel) + '</div>' : '') +
          (run.summary ? '<div class="run-detail structured-text">节点摘要：\\n' + escapeHtml(run.summary) + '</div>' : '') +
          (run.outputLabel ? '<div class="run-detail structured-text">最近输出：\\n' + escapeHtml(run.outputLabel) + '</div>' : '') +
          actionMarkup +
        '</div>';
    }

    /**
     * 渲染工作流步骤。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function renderSteps(state) {
      const container = document.getElementById('workflowSteps');
      if (!state.workflowSteps.length) {
        container.innerHTML = '<div class="empty">当前没有可展示的工作流节点。</div>';
        return;
      }

      container.innerHTML = state.workflowSteps.map(function(step) {
        const resumeMarkup = step.canResume && step.runId
          ? '<div class="step-actions">' +
              '<button class="action-button primary" data-action="resume-run" data-run-id="' + escapeHtml(step.runId) + '">继续执行</button>' +
              '<button class="action-button" data-action="resume-run-input" data-run-id="' + escapeHtml(step.runId) + '">补充说明</button>' +
            '</div>'
          : '';

        const pills = [
          '<span class="meta-pill">' + escapeHtml(step.typeLabel) + '</span>',
          step.roleName ? '<span class="meta-pill">角色：' + escapeHtml(step.roleName) + '</span>' : '',
          step.modelLabel ? '<span class="meta-pill">模型：' + escapeHtml(step.modelLabel) + '</span>' : '',
          step.executionLabel ? '<span class="meta-pill">' + escapeHtml(step.executionLabel) + '</span>' : '',
          step.relationLabel ? '<span class="meta-pill">' + escapeHtml(step.relationLabel) + '</span>' : '',
          step.reviewLabel ? '<span class="meta-pill">' + escapeHtml(step.reviewLabel) + '</span>' : ''
        ].filter(Boolean).join('');

        return '<article class="step-card">' +
          '<div class="step-head">' +
            '<div>' +
              '<div class="step-title-row">' +
                '<span class="status-dot ' + toneClass(step.statusTone) + '"></span>' +
                '<div class="step-name">' + escapeHtml(step.name) + '</div>' +
                '<div class="pill ' + toneClass(step.statusTone) + '">' + escapeHtml(step.statusLabel) + '</div>' +
              '</div>' +
            '</div>' +
            resumeMarkup +
          '</div>' +
          '<div class="step-work">' + escapeHtml(step.workLabel) + '</div>' +
          (step.routeLabel ? '<div class="step-meta structured-text">路由说明：\n' + escapeHtml(step.routeLabel) + '</div>' : '') +
          (step.outputLabel ? '<div class="step-meta structured-text">输出摘录：\\n' + escapeHtml(step.outputLabel) + '</div>' : '') +
          '<div class="meta-pills">' + pills + '</div>' +
        '</article>';
      }).join('');
    }

    /**
     * 渲染交付清单。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function renderDelivery(state) {
      const roleStreamContainer = document.getElementById('roleStreamList');
      const executionContainer = document.getElementById('executionList');
      const fileChangeContainer = document.getElementById('fileChangeList');
      const artifactContainer = document.getElementById('artifactList');

      document.getElementById('roleStreamCount').textContent = String(state.roleStreams.length);
      document.getElementById('executionCount').textContent = String(state.executionCards.length);
      document.getElementById('fileChangeCount').textContent = String(state.fileChanges.length);
      document.getElementById('artifactCount').textContent = String(state.artifacts.length);

      if (!state.roleStreams.length) {
        roleStreamContainer.innerHTML = '<div class="empty">当前运行还没有按 streamId 拆分出的角色流式会话。</div>';
      } else {
        roleStreamContainer.innerHTML = state.roleStreams.map(function(stream) {
          var expanded = Boolean(viewState.expandedRoleStreams[stream.id]);
          var detailText = expanded ? stream.detailFull : stream.detail;
          var meta = [
            '<span class="meta-pill">会话：' + escapeHtml(stream.streamLabel) + '</span>',
            stream.nodeLabel ? '<span class="meta-pill">' + escapeHtml(stream.nodeLabel) + '</span>' : '',
            stream.modelLabel ? '<span class="meta-pill">' + escapeHtml(stream.modelLabel) + '</span>' : '',
            '<span class="meta-pill">摘要：' + escapeHtml(stream.detailLabel) + '</span>',
            '<span class="meta-pill">更新时间：' + escapeHtml(stream.updatedLabel) + '</span>',
            stream.chunkLabel ? '<span class="meta-pill">' + escapeHtml(stream.chunkLabel) + '</span>' : ''
          ].filter(Boolean).join('');

          var headPills = [
            stream.activityLabel
              ? '<div class="pill ' + toneClass(stream.activityTone) + '">' + escapeHtml(stream.activityLabel) + '</div>'
              : '',
            '<div class="pill ' + toneClass(stream.statusTone) + '">' + escapeHtml(stream.statusLabel) + '</div>'
          ].filter(Boolean).join('');

          var expandMarkup = stream.canExpand
            ? '<div class="card-actions role-stream-actions">' +
                '<button class="action-button" data-action="toggle-role-stream-detail" data-stream-id="' + escapeHtml(stream.id) + '">' +
                  (expanded ? '收起完整上下文' : '展开完整上下文') +
                '</button>' +
              '</div>'
            : '';

          return '<article class="log-card">' +
            '<div class="log-head">' +
              '<div>' +
                '<div class="board-title-row">' +
                  '<span class="status-dot ' + toneClass(stream.statusTone) + '"></span>' +
                  '<div class="log-title">' + escapeHtml(stream.title) + '</div>' +
                '</div>' +
              '</div>' +
              '<div class="card-actions">' + headPills + '</div>' +
            '</div>' +
            '<div class="meta-pills">' + meta + '</div>' +
            '<div class="log-detail structured-text">' + escapeHtml(detailText) + '</div>' +
            expandMarkup +
          '</article>';
        }).join('');
      }

      if (!state.executionCards.length) {
        executionContainer.innerHTML = '<div class="empty">当前还没有角色进入执行输出阶段。</div>';
      } else {
        executionContainer.innerHTML = state.executionCards.map(function(card) {
          const actionMarkup = card.canResume && card.runId
            ? '<div class="step-actions">' +
                '<button class="action-button primary" data-action="resume-run" data-run-id="' + escapeHtml(card.runId) + '">继续执行</button>' +
                '<button class="action-button" data-action="resume-run-input" data-run-id="' + escapeHtml(card.runId) + '">补充说明</button>' +
              '</div>'
            : '';

          const meta = [
            '<span class="meta-pill">' + escapeHtml(card.roleLabel) + '</span>',
            card.modelLabel ? '<span class="meta-pill">' + escapeHtml(card.modelLabel) + '</span>' : '',
            card.executionLabel ? '<span class="meta-pill">' + escapeHtml(card.executionLabel) + '</span>' : '',
            card.updatedLabel ? '<span class="meta-pill">更新时间：' + escapeHtml(card.updatedLabel) + '</span>' : ''
          ].filter(Boolean).join('');

          return '<article class="log-card">' +
            '<div class="log-head">' +
              '<div>' +
                '<div class="board-title-row">' +
                  '<span class="status-dot ' + toneClass(card.statusTone) + '"></span>' +
                  '<div class="log-title">' + escapeHtml(card.title) + '</div>' +
                '</div>' +
              '</div>' +
              '<div class="pill ' + toneClass(card.statusTone) + '">' + escapeHtml(card.statusLabel) + '</div>' +
            '</div>' +
            '<div class="meta-pills">' + meta + '</div>' +
            (card.routeLabel ? '<div class="log-detail structured-text">路由说明：\n' + escapeHtml(card.routeLabel) + '</div>' : '') +
            (card.outputLabel ? '<div class="log-detail structured-text">' + escapeHtml(card.outputLabel) + '</div>' : '') +
            actionMarkup +
          '</article>';
        }).join('');
      }

      if (!state.fileChanges.length) {
        fileChangeContainer.innerHTML = '<div class="empty">当前运行还没有记录到真实文件落地动作。</div>';
      } else {
        fileChangeContainer.innerHTML = state.fileChanges.map(function(change) {
          var confirmMarkup = state.activeRun && state.activeRun.canResume
            ? '<div class="step-actions">' +
                '<button class="action-button primary" ' +
                  'data-action="confirm-item-and-resume" ' +
                  'data-confirm-kind="file-change" ' +
                  'data-run-id="' + escapeHtml(state.activeRun.runId) + '" ' +
                  'data-action-label="' + escapeHtml(change.actionLabel) + '" ' +
                  'data-status-label="' + escapeHtml(change.statusLabel) + '" ' +
                  'data-path-label="' + escapeHtml(change.pathLabel) + '" ' +
                  'data-source-label="' + escapeHtml(change.sourceLabel) + '" ' +
                  'data-change-label="' + escapeHtml(change.changeLabel || '') + '" ' +
                  'data-detail="' + escapeHtml(change.detail || '') + '">' +
                  '确认此项并继续' +
                '</button>' +
              '</div>'
            : '';

          return '<article class="log-card">' +
            '<div class="log-head">' +
              '<div>' +
                '<div class="board-title-row">' +
                  '<span class="status-dot ' + toneClass(change.statusTone) + '"></span>' +
                  '<div class="log-title">' + escapeHtml(change.actionLabel) + '</div>' +
                '</div>' +
              '</div>' +
              '<div class="pill ' + toneClass(change.statusTone) + '">' + escapeHtml(change.statusLabel) + '</div>' +
            '</div>' +
            '<div class="log-detail structured-text mono">' + escapeHtml(change.pathLabel) + '</div>' +
            '<div class="meta-pills">' +
              '<span class="meta-pill">' + escapeHtml(change.sourceLabel) + '</span>' +
              (change.changeLabel ? '<span class="meta-pill">' + escapeHtml(change.changeLabel) + '</span>' : '') +
            '</div>' +
            (change.detail ? '<div class="log-detail structured-text">' + escapeHtml(change.detail) + '</div>' : '') +
            confirmMarkup +
          '</article>';
        }).join('');
      }

      if (!state.artifacts.length) {
        artifactContainer.innerHTML = '<div class="empty">当前运行还没有沉淀到运行记录里的工件。</div>';
      } else {
        artifactContainer.innerHTML = state.artifacts.map(function(artifact) {
          const meta = artifact.metaLabels.map(function(item) {
            return '<span class="meta-pill">' + escapeHtml(item) + '</span>';
          }).join('');
          const expandMarkup = artifact.canExpand
            ? '<details class="detail-disclosure">' +
                '<summary>展开完整工件</summary>' +
                '<div class="log-detail structured-text ' + (artifact.previewMono ? 'mono' : '') + '">' + escapeHtml(artifact.fullPreview) + '</div>' +
              '</details>'
            : '';

          var confirmMarkup = state.activeRun && state.activeRun.canResume
            ? '<div class="step-actions">' +
                '<button class="action-button primary" ' +
                  'data-action="confirm-item-and-resume" ' +
                  'data-confirm-kind="artifact" ' +
                  'data-run-id="' + escapeHtml(state.activeRun.runId) + '" ' +
                  'data-title="' + escapeHtml(artifact.title) + '" ' +
                  'data-summary="' + escapeHtml(artifact.summary || '') + '" ' +
                  'data-preview="' + escapeHtml((artifact.preview || '').slice(0, 160)) + '">' +
                  '确认此项并继续' +
                '</button>' +
              '</div>'
            : '';

          return '<article class="log-card">' +
            '<div class="log-head">' +
              '<div>' +
                '<div class="board-title-row">' +
                  '<span class="status-dot ' + toneClass(artifact.tone) + '"></span>' +
                  '<div class="log-title">' + escapeHtml(artifact.title) + '</div>' +
                '</div>' +
              '</div>' +
              '<div class="pill ' + toneClass(artifact.tone) + '">工件</div>' +
            '</div>' +
            (artifact.summary ? '<div class="log-detail structured-text">' + escapeHtml(artifact.summary) + '</div>' : '') +
            '<div class="meta-pills">' + meta + '</div>' +
            '<div class="log-detail structured-text ' + (artifact.previewMono ? 'mono' : '') + '">' + escapeHtml(artifact.preview) + '</div>' +
            expandMarkup +
            confirmMarkup +
          '</article>';
        }).join('');
      }
    }

    /**
     * 渲染归档清单。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function renderArchive(state) {
      const container = document.getElementById('archiveList');
      document.getElementById('archiveCount').textContent = String(state.archivedRuns.length);

      if (!state.archivedRuns.length) {
        container.innerHTML = '<div class="empty">' + escapeHtml(state.emptyArchiveText) + '</div>';
        return;
      }

      container.innerHTML = state.archivedRuns.map(function(run) {
        const meta = run.metaLabels.map(function(item) {
          return '<span class="meta-pill">' + escapeHtml(item) + '</span>';
        }).join('');
        const detailMarkup = run.detailPreview
          ? '<div class="log-detail structured-text">' + escapeHtml(run.detailPreview) + '</div>'
          : '';
        const expandMarkup = run.canExpand
          ? '<details class="detail-disclosure">' +
              '<summary>展开归档交付</summary>' +
              '<div class="log-detail structured-text">' + escapeHtml(run.detailFull || '') + '</div>' +
            '</details>'
          : '';

        return '<article class="log-card">' +
          '<div class="log-head">' +
            '<div>' +
              '<div class="board-title-row">' +
                '<span class="status-dot ' + toneClass(run.statusTone) + '"></span>' +
                '<div class="log-title">' + escapeHtml(run.workflowName) + '</div>' +
              '</div>' +
            '</div>' +
            '<div class="pill ' + toneClass(run.statusTone) + '">' + escapeHtml(run.statusLabel) + '</div>' +
          '</div>' +
          '<div class="log-detail structured-text">' + escapeHtml(run.goal) + '</div>' +
          '<div class="meta-pills">' + meta + '<span class="meta-pill">更新时间：' + escapeHtml(run.updatedLabel) + '</span></div>' +
          '<div class="log-detail structured-text">' + escapeHtml(run.summary) + '</div>' +
          detailMarkup +
          expandMarkup +
        '</article>';
      }).join('');
    }

    /**
     * 渲染看板列。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function renderBoard(state) {
      document.getElementById('boardSource').textContent = state.boardSourceLabel;
      const container = document.getElementById('boardGrid');

      container.innerHTML = state.boardColumns.map(function(column) {
        const cardsMarkup = column.cards.length
          ? '<div class="board-stack">' + column.cards.map(function(card) {
              const actionMarkup = card.canResume && card.runId
                ? '<div class="step-actions">' +
                    '<button class="action-button primary" data-action="resume-run" data-run-id="' + escapeHtml(card.runId) + '">继续执行</button>' +
                    '<button class="action-button" data-action="resume-run-input" data-run-id="' + escapeHtml(card.runId) + '">补充说明</button>' +
                  '</div>'
                : '';

              return '<article class="board-card">' +
                '<div class="board-head">' +
                  '<div>' +
                    '<div class="board-title-row">' +
                      '<span class="status-dot ' + toneClass(card.statusTone) + '"></span>' +
                      '<div class="board-title">' + escapeHtml(card.title) + '</div>' +
                    '</div>' +
                  '</div>' +
                  '<div class="pill ' + toneClass(card.statusTone) + '">' + escapeHtml(card.statusLabel) + '</div>' +
                '</div>' +
                '<div class="board-detail">' + escapeHtml(card.detail) + '</div>' +
                '<div class="meta-pills">' + card.metaLabels.map(function(item) {
                  return '<span class="meta-pill">' + escapeHtml(item) + '</span>';
                }).join('') + '</div>' +
                actionMarkup +
              '</article>';
            }).join('') + '</div>'
          : '<div class="empty">' + escapeHtml(column.emptyText) + '</div>';

        return '<section class="column">' +
          '<div class="column-head">' +
            '<h3 class="column-title">' + escapeHtml(column.label) + '</h3>' +
            '<div class="pill tone-muted">' + escapeHtml(String(column.cards.length)) + '</div>' +
          '</div>' +
          '<div class="column-body">' + cardsMarkup + '</div>' +
        '</section>';
      }).join('');
    }

    /**
     * 渲染日志列表。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function renderLogs(state) {
      const container = document.getElementById('logList');
      if (!state.logs.length) {
        container.innerHTML = '<div class="empty">' + escapeHtml(state.emptyLogText) + '</div>';
        return;
      }

      container.innerHTML = state.logs.map(function(log) {
        const meta = log.metaLabels.filter(Boolean).map(function(item) {
          return '<span class="meta-pill">' + escapeHtml(item) + '</span>';
        }).join('');

        return '<article class="log-card">' +
          '<div class="log-head">' +
            '<div>' +
              '<div class="board-title-row">' +
                '<span class="status-dot ' + toneClass(log.tone) + '"></span>' +
                '<div class="log-title">' + escapeHtml(log.title) + '</div>' +
              '</div>' +
            '</div>' +
            '<div class="pill ' + toneClass(log.tone) + '">' + escapeHtml(log.time) + '</div>' +
          '</div>' +
          '<div class="log-detail structured-text">' + escapeHtml(log.detail) + '</div>' +
          '<div class="meta-pills">' + meta + '</div>' +
        '</article>';
      }).join('');
    }

    /**
     * 执行整页渲染。
     *
     * Returns:
     * 无返回值。
     */
    function render() {
      const state = viewState.current;
      if (!state) {
        return;
      }

      document.getElementById('heroTitle').textContent = state.workflowName;
      document.getElementById('heroSubtitle').textContent = state.workflowDescription;

      const mcpPill = document.getElementById('mcpPill');
      mcpPill.className = 'pill ' + toneClass(state.mcpTone);
      mcpPill.textContent = state.mcpLabel;

      renderNotice(state);
      renderOverview(state);
      renderRunCard(state);
      renderSteps(state);
      renderDelivery(state);
      renderBoard(state);
      renderArchive(state);
      renderLogs(state);
    }

    /**
     * 安全执行整页渲染，确保单次渲染异常不会让面板失去响应。
     *
     * Returns:
     * 无返回值。
     */
    function safeRender() {
      try {
        render();
      } catch (error) {
        showClientFailure('工作状态面板渲染失败：' + (error && error.message ? error.message : String(error)));
      }
    }

    /**
     * 统一处理点击事件。
     *
     * Args:
     * event: 点击事件对象。
     *
     * Returns:
     * 无返回值。
     */
    function handleClick(event) {
      try {
        const target = event.target.closest('[data-action]');
        if (!target) {
          return;
        }

        const action = target.dataset.action;
        if (action === 'open-config') {
          vscode.postMessage({ type: 'open-config' });
          return;
        }

        if (action === 'run-default-workflow') {
          vscode.postMessage({ type: 'run-default-workflow' });
          return;
        }

        if (action === 'open-diagnostics') {
          vscode.postMessage({ type: 'open-diagnostics' });
          return;
        }

        if (action === 'toggle-agent-tools') {
          vscode.postMessage({ type: 'toggle-agent-tools' });
          return;
        }

        if (action === 'refresh') {
          vscode.postMessage({ type: 'refresh' });
          return;
        }

        if (action === 'clear-logs') {
          vscode.postMessage({ type: 'clear-logs' });
          return;
        }

        if (action === 'toggle-role-stream-detail') {
          var streamId = target.dataset.streamId;
          if (!streamId) {
            return;
          }

          viewState.expandedRoleStreams[streamId] = !viewState.expandedRoleStreams[streamId];
          safeRender();
          return;
        }

        if (action === 'resume-run') {
          vscode.postMessage({
            type: 'resume-run',
            runId: target.dataset.runId,
            promptForInstruction: false,
          });
          return;
        }

        if (action === 'resume-run-input') {
          vscode.postMessage({
            type: 'resume-run',
            runId: target.dataset.runId,
            promptForInstruction: true,
          });
          return;
        }

        if (action === 'confirm-item-and-resume') {
          var instruction = target.dataset.confirmKind === 'artifact'
            ? buildArtifactInstruction(target)
            : buildFileChangeInstruction(target);

          vscode.postMessage({
            type: 'resume-run',
            runId: target.dataset.runId,
            promptForInstruction: false,
            instruction: instruction,
          });
        }
      } catch (error) {
        showClientFailure('工作状态面板点击事件处理失败：' + (error && error.message ? error.message : String(error)));
      }
    }

    /**
     * 同步角色会话展开状态。
     *
     * Args:
     * state: 最新状态。
     *
     * Returns:
     * 无返回值。
     */
    function syncExpandedRoleStreams(state) {
      var previous = viewState.expandedRoleStreams || Object.create(null);
      var nextExpanded = Object.create(null);

      (state.roleStreams || []).forEach(function(stream) {
        if (previous[stream.id]) {
          nextExpanded[stream.id] = true;
        }
      });

      viewState.expandedRoleStreams = nextExpanded;
    }

    window.addEventListener('message', function(event) {
      try {
        const message = event.data || {};
        if (message.type !== 'state') {
          return;
        }

        viewState.hasReceivedState = true;
        if (viewState.readyTimer) {
          window.clearInterval(viewState.readyTimer);
          viewState.readyTimer = undefined;
        }

        viewState.current = message.state;
        syncExpandedRoleStreams(message.state);
        safeRender();
      } catch (error) {
        showClientFailure('工作状态面板状态同步失败：' + (error && error.message ? error.message : String(error)));
      }
    });

    window.addEventListener('error', function(event) {
      showClientFailure('工作状态面板前端异常：' + (event && event.message ? event.message : '未知错误。'));
    });

    window.addEventListener('unhandledrejection', function(event) {
      var reason = event && event.reason;
      showClientFailure('工作状态面板异步异常：' + (reason && reason.message ? reason.message : String(reason || '未知错误。')));
    });

    document.addEventListener('click', handleClick);

    /**
     * TAB 切换逻辑。
     *
     * Args:
     * tabKey: 目标 TAB 标识。
     *
     * Returns:
     * 无返回值。
     */
    function switchTab(tabKey) {
      document.querySelectorAll('#mainTabBar .tab').forEach(function(btn) {
        btn.classList.toggle('active', btn.getAttribute('data-tab') === tabKey);
      });
      document.querySelectorAll('.tab-content').forEach(function(panel) {
        panel.classList.toggle('active', panel.getAttribute('data-panel') === tabKey);
      });
    }

    document.getElementById('mainTabBar').addEventListener('click', function(event) {
      var target = event.target.closest('.tab');
      if (!target) {
        return;
      }
      var tabKey = target.getAttribute('data-tab');
      if (tabKey) {
        switchTab(tabKey);
      }
    });

    ensureStateBootstrap();
  </script>
</body>
</html>`;
  }
}

/**
 * 解析当前运行状态。
 *
 * Args:
 * runEvents: 当前运行的事件数组。
 * record: 当前运行记录。
 *
 * Returns:
 * 返回推导后的运行状态。
 */
function resolveRunStatus(
  runEvents: RuntimeEvent[],
  record: WorkflowRunRecord | undefined,
): DerivedRunState['status'] {
  const lastEvent = runEvents.at(-1);
  const currentNode = resolveCurrentNode(runEvents, record);

  if (!lastEvent) {
    return record?.status ?? 'planned';
  }

  if (
    lastEvent.type === 'workflow-failed'
    || lastEvent.type === 'mcp-tool-failed'
  ) {
    return 'failed';
  }

  if (lastEvent.type === 'workflow-waiting') {
    return 'waiting';
  }

  if (
    lastEvent.type === 'workflow-completed'
    || lastEvent.type === 'mcp-tool-completed'
  ) {
    return 'completed';
  }

  if (lastEvent.type === 'workflow-planned') {
    return 'planned';
  }

  if (record?.status === 'waiting') {
    return 'waiting';
  }

  if (record?.status === 'failed') {
    return 'failed';
  }

  if (record?.status === 'completed') {
    return 'completed';
  }

  if (currentNode.nodeId) {
    return 'running';
  }

  if (
    lastEvent.type === 'workflow-started'
    || lastEvent.type === 'workflow-resumed'
    || lastEvent.type === 'node-started'
    || lastEvent.type === 'model-call-started'
    || lastEvent.type === 'model-call-prompt'
    || lastEvent.type === 'model-call-delta'
    || lastEvent.type === 'mcp-tool-invoked'
  ) {
    return 'running';
  }

  if (
    lastEvent.type === 'node-completed'
    || lastEvent.type === 'model-call-completed'
  ) {
    return record?.status ?? 'completed';
  }

  return record?.status ?? 'planned';
}

/**
 * 解析当前运行所在节点。
 *
 * Args:
 * runEvents: 当前运行的事件数组。
 * record: 当前运行记录。
 *
 * Returns:
 * 返回节点标识与名称。
 */
function resolveCurrentNode(
  runEvents: RuntimeEvent[],
  record: WorkflowRunRecord | undefined,
): { nodeId?: string; nodeName?: string } {
  if (record?.status === 'waiting' && record.executionState?.pendingApproval) {
    return {
      nodeId: record.executionState.pendingApproval.nodeId,
      nodeName: record.executionState.pendingApproval.nodeName,
    };
  }

  let currentNodeId: string | undefined;
  let currentNodeName: string | undefined;

  for (const event of runEvents) {
    if (event.type === 'node-started' && event.nodeId) {
      currentNodeId = event.nodeId;
      currentNodeName = event.nodeName;
      continue;
    }

    if (event.type === 'node-completed' && event.nodeId === currentNodeId) {
      currentNodeId = undefined;
      currentNodeName = undefined;
    }
  }

  if (currentNodeId || currentNodeName) {
    return {
      nodeId: currentNodeId,
      nodeName: currentNodeName,
    };
  }

  for (let index = runEvents.length - 1; index >= 0; index -= 1) {
    const event = runEvents[index];
    if (event.nodeId || event.nodeName) {
      return {
        nodeId: event.nodeId,
        nodeName: event.nodeName,
      };
    }
  }

  return {};
}

/**
 * 查找最近一条匹配类型的事件。
 *
 * Args:
 * events: 事件数组。
 * types: 目标类型数组。
 *
 * Returns:
 * 返回命中的最近事件；若不存在则返回 undefined。
 */
function findLatestRunEvent(
  events: RuntimeEvent[],
  types: string[],
): RuntimeEvent | undefined {
  for (let index = events.length - 1; index >= 0; index -= 1) {
    const event = events[index];
    if (types.includes(event.type)) {
      return event;
    }
  }

  return undefined;
}

/**
 * 读取事件元数据中的字符串字段。
 *
 * Args:
 * event: 事件对象。
 * key: 元数据键名。
 *
 * Returns:
 * 返回字符串值；若不存在则返回 undefined。
 */
function readEventMetadata(
  event: RuntimeEvent | undefined,
  key: string,
): string | undefined {
  const value = event?.metadata?.[key];
  return value && value.trim() ? value.trim() : undefined;
}

/**
 * 读取事件元数据中的原始字符串字段。
 *
 * Args:
 * event: 事件对象。
 * key: 元数据键名。
 *
 * Returns:
 * 返回未经裁剪的原始字符串；若不存在则返回 undefined。
 */
function readRawEventMetadata(
  event: RuntimeEvent | undefined,
  key: string,
): string | undefined {
  const value = event?.metadata?.[key];
  return typeof value === 'string' && value.length > 0 ? value : undefined;
}

/**
 * 构造事件中的模型标签。
 *
 * Args:
 * event: 事件对象。
 *
 * Returns:
 * 返回“连接 / 模型”格式的标签。
 */
function buildModelLabelFromEvent(
  event: RuntimeEvent | undefined,
): string | undefined {
  const executionPoolName = readEventMetadata(event, 'executionPoolName');
  const providerName = readEventMetadata(event, 'providerName');
  const modelId = readEventMetadata(event, 'modelId');

  if (executionPoolName && providerName && modelId) {
    return `${executionPoolName} · ${providerName} / ${modelId}`;
  }

  if (providerName && modelId) {
    return `${providerName} / ${modelId}`;
  }

  if (executionPoolName && modelId) {
    return `${executionPoolName} · ${modelId}`;
  }

  return modelId ?? providerName ?? executionPoolName;
}

/**
 * 从事件中提取路由原因。
 *
 * Args:
 * event: 运行时事件。
 *
 * Returns:
 * 返回路由原因文本。
 */
function buildRouteReasonLabelFromEvent(
  event: RuntimeEvent | undefined,
): string | undefined {
  const routeReason = readEventMetadata(event, 'routeReason');
  return routeReason ? truncateStructuredText(routeReason, 260) : undefined;
}

/**
 * 解析模型调用状态。
 *
 * Args:
 * event: 模型调用事件。
 *
 * Returns:
 * 返回模型调用状态。
 */
function resolveModelInvocationStatus(
  event: RuntimeEvent | undefined,
  latestNodeCompletionEvent?: RuntimeEvent,
  runStatus?: DerivedRunState['status'],
): DerivedRunState['modelStatus'] {
  if (
    runStatus && runStatus !== 'running'
    && latestNodeCompletionEvent
    && event
    && latestNodeCompletionEvent.timestamp >= event.timestamp
  ) {
    return runStatus === 'failed' ? 'failed' : 'completed';
  }

  switch (event?.type) {
    case 'model-call-started':
    case 'model-call-prompt':
    case 'model-call-delta':
      return 'running';
    case 'model-call-completed':
      return 'completed';
    case 'model-call-failed':
      return 'failed';
    default:
      return 'not-called';
  }
}

/**
 * 映射模型调用状态标签。
 *
 * Args:
 * status: 模型调用状态。
 *
 * Returns:
 * 返回中文标签。
 */
function mapModelInvocationLabel(
  status: DerivedRunState['modelStatus'],
): string {
  switch (status) {
    case 'running':
      return '调用中';
    case 'completed':
      return '已完成';
    case 'failed':
      return '失败';
    default:
      return '未触发';
  }
}

/**
 * 映射 MCP 工具中文标签。
 *
 * Args:
 * toolName: 工具名称。
 *
 * Returns:
 * 返回中文标签。
 */
function mapMcpToolNameLabel(toolName?: string): string {
  switch (toolName) {
    case 'devteam_run_workflow':
      return '运行工作流';
    case 'devteam_get_workflow_status':
      return '获取运行状态';
    case 'devteam_resume_workflow':
      return '继续工作流';
    case 'devteam_run_single_role':
      return '单角色调试';
    case 'devteam_read_workspace_file':
      return '读取工作区文件';
    case 'devteam_write_workspace_file':
      return '写入工作区文件';
    case 'devteam_preview_workspace_patch':
      return '预览工作区补丁';
    case 'devteam_apply_workspace_patch':
      return '应用工作区补丁';
    default:
      return toolName ? `工具 ${toolName}` : '未记录 MCP 工具';
  }
}

/**
 * 解析单个节点的运行态摘要。
 *
 * Args:
 * nodeId: 节点标识。
 * events: 当前运行事件数组。
 *
 * Returns:
 * 返回节点运行态信息；若不存在则返回 undefined。
 */
function resolveNodeRuntimeSummary(
  nodeId: string,
  events: RuntimeEvent[],
):
  | {
      roleName?: string;
      modelLabel?: string;
      executionLabel?: string;
      outputLabel?: string;
      routeLabel?: string;
    }
  | undefined {
  const nodeEvents = events.filter((item) => item.nodeId === nodeId);
  if (nodeEvents.length === 0) {
    return undefined;
  }

  const latestModelEvent = findLatestRunEvent(nodeEvents, [
    'model-call-failed',
    'model-call-completed',
    'model-call-delta',
    'model-call-prompt',
    'model-call-started',
  ]);
  const latestNodeCompletedEvent = findLatestRunEvent(nodeEvents, ['node-completed']);
  const latestOutputEvent = pickLatestEvent(
    latestModelEvent,
    latestNodeCompletedEvent,
  );
  const modelStatus = resolveModelInvocationStatus(
    latestModelEvent,
    latestNodeCompletedEvent,
  );
  const outputPreview = extractStructuredOutputText(latestOutputEvent);

  return {
    roleName: readEventMetadata(latestOutputEvent, 'roleName'),
    modelLabel: buildModelLabelFromEvent(latestOutputEvent),
    executionLabel:
      latestModelEvent
        ? `模型调用：${mapModelInvocationLabel(modelStatus)}`
        : latestNodeCompletedEvent
          ? '节点已完成'
          : undefined,
    outputLabel: outputPreview ? truncateStructuredText(outputPreview, 260) : undefined,
    routeLabel:
      buildRouteReasonLabelFromEvent(latestOutputEvent)
      ?? buildRouteReasonLabelFromEvent(latestModelEvent),
  };
}

/**
 * 构造节点默认执行标签。
 *
 * Args:
 * nodeType: 节点类型。
 * status: 节点状态。
 *
 * Returns:
 * 返回默认执行标签。
 */
function buildDefaultNodeExecutionLabel(
  nodeType: WorkflowNode['type'],
  status: 'idle' | 'running' | 'waiting' | 'failed' | 'completed',
): string {
  if (status === 'waiting') {
    return '等待人工继续';
  }

  if (status === 'failed') {
    return '节点执行失败';
  }

  if (status === 'completed') {
    return '节点已完成';
  }

  if (status === 'running') {
    return nodeType === 'role' || nodeType === 'review' || nodeType === 'fix'
      ? '模型调用中'
      : '节点执行中';
  }

  return nodeType === 'role' || nodeType === 'review' || nodeType === 'fix'
    ? '尚未触发模型调用'
    : '尚未执行';
}

/**
 * 构造运行日志元标签。
 *
 * Args:
 * event: 日志事件。
 * showRunLabel: 是否展示运行标识。
 *
 * Returns:
 * 返回元标签数组。
 */
function buildRuntimeMetaLabels(
  event: RuntimeEvent,
  showRunLabel: boolean,
): string[] {
  const labels: string[] = [mapRuntimeScopeLabel(event.scope, event.type)];

  if (event.nodeName) {
    labels.push(`节点：${event.nodeName}`);
  }
  if (showRunLabel && event.runId) {
    labels.push(`运行：${shortRunId(event.runId)}`);
  }

  const toolLabel = readEventMetadata(event, 'toolLabel');
  if (toolLabel) {
    labels.push(`工具：${toolLabel}`);
  }

  const roleName = readEventMetadata(event, 'roleName');
  if (roleName) {
    labels.push(`角色：${roleName}`);
  }

  const modelLabel = buildModelLabelFromEvent(event);
  if (modelLabel) {
    labels.push(`模型：${modelLabel}`);
  }

  const added = readEventMetadata(event, 'added');
  const removed = readEventMetadata(event, 'removed');
  if (added || removed) {
    labels.push(`代码：+${added ?? '0'} / -${removed ?? '0'}`);
  }

  if (event.type.startsWith('model-call-')) {
    labels.push(`调用：${mapModelInvocationLabel(resolveModelInvocationStatus(event))}`);
  }

  return labels;
}

/**
 * 选择最新时间戳。
 *
 * Args:
 * candidates: 时间戳候选值数组。
 *
 * Returns:
 * 返回最新的时间戳字符串。
 */
function pickLatestTimestamp(...candidates: Array<string | undefined>): string {
  return candidates
    .filter((item): item is string => Boolean(item))
    .sort((left, right) => right.localeCompare(left))[0] ?? '';
}

/**
 * 截断长文本。
 *
 * Args:
 * value: 原始文本。
 * maxLength: 最大长度。
 *
 * Returns:
 * 返回截断后的文本。
 */
function truncateText(value: string, maxLength: number): string {
  const normalized = value.replace(/\s+/g, ' ').trim();
  if (normalized.length <= maxLength) {
    return normalized;
  }

  return `${normalized.slice(0, maxLength)}...`;
}

/**
 * 截断保留换行结构的文本。
 *
 * Args:
 * value: 原始文本。
 * maxLength: 最大长度。
 *
 * Returns:
 * 返回保留段落的截断文本。
 */
function truncateStructuredText(value: string, maxLength: number): string {
  const normalized = value.replace(/\r\n/g, '\n').trim();
  if (normalized.length <= maxLength) {
    return normalized;
  }

  return `${normalized.slice(0, maxLength)}...`;
}

/**
 * 读取事件元数据中的布尔值字段。
 *
 * Args:
 * event: 事件对象。
 * key: 元数据键名。
 *
 * Returns:
 * 返回布尔值；若不存在则返回 undefined。
 */
function readBooleanEventMetadata(
  event: RuntimeEvent | undefined,
  key: string,
): boolean | undefined {
  const value = readEventMetadata(event, key);
  if (value === 'true') {
    return true;
  }

  if (value === 'false') {
    return false;
  }

  return undefined;
}

/**
 * 读取事件元数据中的数值字段。
 *
 * Args:
 * event: 事件对象。
 * key: 元数据键名。
 *
 * Returns:
 * 返回数值；若不存在则返回 undefined。
 */
function readNumericEventMetadata(
  event: RuntimeEvent | undefined,
  key: string,
): number | undefined {
  const value = readEventMetadata(event, key);
  if (!value) {
    return undefined;
  }

  const numericValue = Number(value);
  return Number.isFinite(numericValue) ? numericValue : undefined;
}

/**
 * 选出时间上更晚的事件。
 *
 * Args:
 * left: 事件一。
 * right: 事件二。
 *
 * Returns:
 * 返回时间更晚的事件。
 */
function pickLatestEvent(
  left: RuntimeEvent | undefined,
  right: RuntimeEvent | undefined,
): RuntimeEvent | undefined {
  if (!left) {
    return right;
  }

  if (!right) {
    return left;
  }

  return left.timestamp >= right.timestamp ? left : right;
}

/**
 * 从单个事件中提取保留段落的输出文本。
 *
 * Args:
 * event: 事件对象。
 *
 * Returns:
 * 返回结构化输出文本；若不存在则返回 undefined。
 */
function extractStructuredOutputText(
  event: RuntimeEvent | undefined,
): string | undefined {
  if (!event) {
    return undefined;
  }

  if (event.type === 'model-call-delta' && event.detail.trim()) {
    return event.detail.trim();
  }

  if (event.type === 'node-completed' && event.detail.trim()) {
    return event.detail.trim();
  }

  const metadataPreview = readEventMetadata(event, 'outputPreview');
  if (metadataPreview) {
    return metadataPreview;
  }

  return undefined;
}

/**
 * 查找单个节点最近一条匹配类型的事件。
 *
 * Args:
 * events: 事件数组。
 * nodeId: 节点标识。
 * types: 目标事件类型数组。
 *
 * Returns:
 * 返回命中的最近事件；若不存在则返回 undefined。
 */
function findLatestNodeEvent(
  events: RuntimeEvent[],
  nodeId: string,
  types: string[],
): RuntimeEvent | undefined {
  for (let index = events.length - 1; index >= 0; index -= 1) {
    const event = events[index];
    if (event.nodeId === nodeId && types.includes(event.type)) {
      return event;
    }
  }

  return undefined;
}

/**
 * 压缩连续流式输出事件，避免日志区被高频增量刷屏。
 *
 * Args:
 * events: 事件数组。
 *
 * Returns:
 * 返回压缩后的事件数组。
 */
function compactRuntimeLogEvents(events: RuntimeEvent[]): RuntimeEvent[] {
  const compacted: RuntimeEvent[] = [];

  for (const event of events) {
    const previous = compacted.at(-1);
    if (
      previous
      && previous.type === 'model-call-delta'
      && event.type === 'model-call-delta'
      && previous.runId === event.runId
      && previous.nodeId === event.nodeId
      && readEventMetadata(previous, 'streamId') === readEventMetadata(event, 'streamId')
    ) {
      compacted[compacted.length - 1] = event;
      continue;
    }

    compacted.push(event);
  }

  return compacted;
}

/**
 * 判断事件是否属于文件变更动作。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 若属于文件动作则返回 true。
 */
function isFileChangeEvent(eventType: string): boolean {
  return [
    'file-read',
    'file-written',
    'patch-previewed',
    'patch-applied',
  ].includes(eventType);
}

/**
 * 映射文件动作标签。
 *
 * Args:
 * eventType: 事件类型。
 * created: 是否新建。
 * hasChanges: 是否存在差异。
 *
 * Returns:
 * 返回中文动作标签。
 */
function mapFileChangeActionLabel(
  eventType: string,
  created?: boolean,
  hasChanges?: boolean,
): string {
  switch (eventType) {
    case 'file-read':
      return '读取文件';
    case 'file-written':
      return created ? '新建文件' : '修改文件';
    case 'patch-previewed':
      if (hasChanges === false) {
        return '预览补丁（无差异）';
      }

      return created ? '预览新建文件补丁' : '预览文件补丁';
    case 'patch-applied':
      return created ? '新建并应用补丁' : '应用文件补丁';
    default:
      return '文件动作';
  }
}

/**
 * 映射文件动作状态标签。
 *
 * Args:
 * eventType: 事件类型。
 * hasChanges: 是否存在差异。
 *
 * Returns:
 * 返回中文状态标签。
 */
function mapFileChangeStatusLabel(
  eventType: string,
  hasChanges?: boolean,
): string {
  switch (eventType) {
    case 'file-read':
      return '已读取';
    case 'file-written':
    case 'patch-applied':
      return '已落地';
    case 'patch-previewed':
      return hasChanges === false ? '无差异' : '待确认';
    default:
      return '已记录';
  }
}

/**
 * 映射文件动作来源标签。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回来源说明。
 */
function mapFileChangeSourceLabel(eventType: string): string {
  switch (eventType) {
    case 'file-read':
      return '来源：工作区读取工具';
    case 'file-written':
      return '来源：工作区写入工具';
    case 'patch-previewed':
      return '来源：补丁预览工具';
    case 'patch-applied':
      return '来源：补丁应用工具';
    default:
      return '来源：桥接文件工具';
  }
}

/**
 * 补丁工件摘要定义。
 */
interface PatchArtifactSummary {
  filePaths: string[];
  fileSummary?: string;
  addedLineCount: number;
  removedLineCount: number;
}

/**
 * 汇总补丁工件中的文件与行变更。
 *
 * Args:
 * artifact: 工件对象。
 *
 * Returns:
 * 返回补丁摘要。
 */
function summarizeArtifactPatch(
  artifact: WorkflowArtifact,
): PatchArtifactSummary {
  if (!isPatchArtifact(artifact)) {
    return {
      filePaths: [],
      addedLineCount: 0,
      removedLineCount: 0,
    };
  }

  try {
    const parsedPatches = parsePatch(artifact.content);
    const filePaths = new Set<string>();
    let addedLineCount = 0;
    let removedLineCount = 0;

    for (const filePatch of parsedPatches) {
      const normalizedPath = normalizePatchFilePath(
        filePatch.newFileName,
      ) ?? normalizePatchFilePath(filePatch.oldFileName);

      if (normalizedPath) {
        filePaths.add(normalizedPath);
      }

      for (const hunk of filePatch.hunks) {
        for (const line of hunk.lines) {
          if (line.startsWith('+') && !line.startsWith('+++')) {
            addedLineCount += 1;
            continue;
          }

          if (line.startsWith('-') && !line.startsWith('---')) {
            removedLineCount += 1;
          }
        }
      }
    }

    const visiblePaths = Array.from(filePaths).slice(0, 3);
    const extraPathCount = filePaths.size - visiblePaths.length;

    return {
      filePaths: Array.from(filePaths),
      fileSummary: visiblePaths.length > 0
        ? `涉及文件：${visiblePaths.join('、')}${extraPathCount > 0 ? ` 等 ${filePaths.size} 个文件` : ''}`
        : undefined,
      addedLineCount,
      removedLineCount,
    };
  } catch {
    return {
      filePaths: [],
      addedLineCount: 0,
      removedLineCount: 0,
    };
  }
}

/**
 * 判断工件是否看起来像补丁。
 *
 * Args:
 * artifact: 工件对象。
 *
 * Returns:
 * 若属于补丁工件则返回 true。
 */
function isPatchArtifact(artifact: WorkflowArtifact): boolean {
  return artifact.type.toLowerCase().includes('patch')
    || /^diff --git/m.test(artifact.content)
    || /^--- /m.test(artifact.content);
}

/**
 * 标准化补丁中的文件路径。
 *
 * Args:
 * rawPath: 原始路径。
 *
 * Returns:
 * 返回标准化后的路径。
 */
function normalizePatchFilePath(rawPath?: string): string | undefined {
  if (!rawPath || rawPath === '/dev/null') {
    return undefined;
  }

  return rawPath.replace(/^a\//, '').replace(/^b\//, '');
}

/**
 * 映射工件色调。
 *
 * Args:
 * artifact: 工件对象。
 * patchSummary: 补丁摘要。
 *
 * Returns:
 * 返回界面色调。
 */
function mapArtifactTone(
  artifact: WorkflowArtifact,
  patchSummary: PatchArtifactSummary,
): UiTone {
  const decision = artifact.metadata?.decision;
  if (decision === 'approved') {
    return 'success';
  }

  if (decision === 'changes_requested') {
    return 'warning';
  }

  if (patchSummary.filePaths.length > 0) {
    return 'success';
  }

  if (artifact.type.includes('review') || artifact.type.includes('bug')) {
    return 'warning';
  }

  return 'muted';
}

/**
 * 格式化时间文本。
 *
 * Args:
 * value: 原始时间戳。
 *
 * Returns:
 * 返回格式化后的时间文本。
 */
function formatDateTimeText(value?: string): string {
  if (!value) {
    return '未记录';
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  const hours = String(date.getHours()).padStart(2, '0');
  const minutes = String(date.getMinutes()).padStart(2, '0');
  const seconds = String(date.getSeconds()).padStart(2, '0');
  return `${month}-${day} ${hours}:${minutes}:${seconds}`;
}

/**
 * 映射运行模式标签。
 *
 * Args:
 * mode: 运行模式。
 *
 * Returns:
 * 返回中文标签。
 */
function mapModeLabel(mode?: ExecutionMode): string {
  if (mode === 'autopilot') {
    return '全自动模式';
  }

  if (mode === 'auto') {
    return '自动模式';
  }

  return '审批模式';
}

/**
 * 映射运行状态标签。
 *
 * Args:
 * status: 运行状态。
 *
 * Returns:
 * 返回中文标签。
 */
function mapRunStatusLabel(status: DerivedRunState['status']): string {
  switch (status) {
    case 'planned':
      return '已规划';
    case 'running':
      return '执行中';
    case 'waiting':
      return '等待继续';
    case 'completed':
      return '已完成';
    case 'failed':
      return '异常';
    default:
      return '待触发';
  }
}

/**
 * 映射运行状态色调。
 *
 * Args:
 * status: 运行状态。
 *
 * Returns:
 * 返回界面色调值。
 */
function mapRunTone(status: DerivedRunState['status']): UiTone {
  switch (status) {
    case 'running':
    case 'completed':
      return 'success';
    case 'waiting':
      return 'danger';
    case 'failed':
      return 'danger';
    default:
      return 'muted';
  }
}

/**
 * 映射节点类型标签。
 *
 * Args:
 * type: 节点类型。
 *
 * Returns:
 * 返回中文标签。
 */
function mapNodeTypeLabel(type: WorkflowNode['type']): string {
  switch (type) {
    case 'role':
      return '角色节点';
    case 'review':
      return '审查节点';
    case 'fix':
      return '修复节点';
    case 'command':
      return '命令节点';
    case 'approval':
      return '人工确认';
    case 'decision':
      return '决策节点';
    case 'parallel':
      return '并行入口';
    case 'merge':
      return '并行汇聚';
    case 'start':
      return '开始';
    case 'end':
      return '结束';
    default:
      return '工作节点';
  }
}

/**
 * 映射节点状态标签。
 *
 * Args:
 * status: 节点状态。
 *
 * Returns:
 * 返回中文标签。
 */
function mapNodeStatusLabel(
  status: 'idle' | 'running' | 'waiting' | 'failed' | 'completed',
): string {
  switch (status) {
    case 'running':
      return '执行中';
    case 'waiting':
      return '等待继续';
    case 'failed':
      return '异常';
    case 'completed':
      return '已完成';
    default:
      return '未执行';
  }
}

/**
 * 映射节点状态色调。
 *
 * Args:
 * status: 节点状态。
 *
 * Returns:
 * 返回界面色调值。
 */
function mapNodeStatusTone(
  status: 'idle' | 'running' | 'waiting' | 'failed' | 'completed',
): UiTone {
  switch (status) {
    case 'running':
    case 'completed':
      return 'success';
    case 'waiting':
    case 'failed':
      return 'danger';
    default:
      return 'muted';
  }
}

/**
 * 映射运行日志级别色调。
 *
 * Args:
 * level: 日志级别。
 *
 * Returns:
 * 返回界面色调值。
 */
function mapRuntimeLevelTone(level: RuntimeEvent['level']): UiTone {
  switch (level) {
    case 'success':
      return 'success';
    case 'warning':
      return 'warning';
    case 'error':
      return 'danger';
    default:
      return 'muted';
  }
}

/**
 * 映射运行日志作用域标签。
 *
 * Args:
 * scope: 日志作用域。
 *
 * Returns:
 * 返回中文标签。
 */
function mapRuntimeScopeLabel(
  scope: RuntimeEvent['scope'],
  type?: string,
): string {
  if (type?.startsWith('mcp-tool-')) {
    return 'MCP 工具';
  }

  switch (scope) {
    case 'workflow':
      return '工作流';
    case 'bridge':
      return '桥接';
    default:
      return '宿主';
  }
}

/**
 * 映射任务板状态标签。
 *
 * Args:
 * status: 任务板状态。
 *
 * Returns:
 * 返回中文标签。
 */
function mapTaskBoardStatusLabel(status: string): string {
  switch (status) {
    case 'ready':
      return '待启动';
    case 'running':
      return '执行中';
    case 'review':
      return '待审查';
    case 'completed':
      return '已完成';
    case 'blocked':
      return '已阻塞';
    default:
      return '待规划';
  }
}

/**
 * 映射任务板状态色调。
 *
 * Args:
 * status: 任务板状态。
 *
 * Returns:
 * 返回界面色调值。
 */
function mapTaskBoardStatusTone(status: string): UiTone {
  switch (status) {
    case 'running':
    case 'completed':
      return 'success';
    case 'blocked':
      return 'danger';
    case 'review':
      return 'warning';
    default:
      return 'muted';
  }
}

/**
 * 选择任务板列对象。
 *
 * Args:
 * columns: 看板列数组。
 * status: 任务板状态。
 *
 * Returns:
 * 返回命中的看板列。
 */
function pickTaskBoardColumn(
  columns: TaskCenterBoardColumn[],
  status: string,
): TaskCenterBoardColumn {
  if (status === 'review' || status === 'completed') {
    return columns[2];
  }

  if (status === 'running' || status === 'blocked') {
    return columns[1];
  }

  return columns[0];
}

/**
 * 缩短运行标识展示。
 *
 * Args:
 * runId: 原始运行标识。
 *
 * Returns:
 * 返回短标识。
 */
function shortRunId(runId: string): string {
  return runId.slice(0, 8);
}

/**
 * 构造角色流式会话详情摘要。
 *
 * Args:
 * latestEvent: 当前最新事件。
 * latestDeltaEvent: 最近一条增量事件。
 * promptEvent: 最近一条提示词事件。
 *
 * Returns:
 * 返回适合侧栏展示的详情文本。
 */
function buildRoleStreamDetailPreview(
  latestEvent: RuntimeEvent,
  latestDeltaEvent: RuntimeEvent | undefined,
  promptEvent: RuntimeEvent | undefined,
): string {
  switch (latestEvent.type) {
    case 'model-call-started':
      return truncateRoleStreamText(
        latestEvent.detail || '会话已建立，等待提示词与模型输出。',
        latestEvent.type,
      );
    case 'model-call-prompt':
      return truncateRoleStreamText(
        readEventMetadata(promptEvent ?? latestEvent, 'promptPreview')
          ?? latestEvent.detail
          ?? '提示词已发出，等待模型开始响应。',
        latestEvent.type,
      );
    case 'model-call-delta': {
      const latestChunk = readEventMetadata(latestEvent, 'deltaText');
      const snapshot = extractStructuredOutputText(latestEvent) ?? latestEvent.detail;
      const combinedText = latestChunk && snapshot && !snapshot.includes(latestChunk)
        ? `最近片段：\n${latestChunk}\n\n累计快照：\n${snapshot}`
        : latestChunk ?? snapshot ?? '模型正在持续输出。';

      return truncateRoleStreamText(combinedText, latestEvent.type);
    }
    case 'model-call-completed':
      return truncateRoleStreamText(
        readEventMetadata(latestDeltaEvent, 'deltaText')
          ?? extractStructuredOutputText(latestDeltaEvent)
          ?? extractStructuredOutputText(latestEvent)
          ?? latestEvent.detail
          ?? '本角色输出已完成。',
        latestEvent.type,
      );
    case 'model-call-failed':
      return truncateRoleStreamText(
        latestEvent.detail || '模型调用失败，请查看上方状态与日志。',
        latestEvent.type,
      );
    default:
      return truncateRoleStreamText(
        latestEvent.detail || '当前还没有输出内容。',
        latestEvent.type,
      );
  }
}

/**
 * 构造角色流式会话完整上下文。
 *
 * Args:
 * orderedEvents: 当前会话的有序事件。
 * latestEvent: 当前最新事件。
 * latestDeltaEvent: 最近一条增量事件。
 * promptEvent: 最近一条提示词事件。
 *
 * Returns:
 * 返回适合展开查看的完整上下文。
 */
function buildRoleStreamFullContext(
  orderedEvents: RuntimeEvent[],
  latestEvent: RuntimeEvent,
  latestDeltaEvent: RuntimeEvent | undefined,
  promptEvent: RuntimeEvent | undefined,
  relatedArtifacts: WorkflowArtifact[],
): string {
  const sections: string[] = [];
  const promptPreview = readRawEventMetadata(promptEvent, 'promptPreview')
    ?? readEventMetadata(promptEvent, 'promptPreview');
  const deltaOutput = orderedEvents
    .filter((item) => item.type === 'model-call-delta')
    .map((item) => readRawEventMetadata(item, 'deltaText') ?? '')
    .join('');
  const latestOutput = deltaOutput.trim()
    ? deltaOutput
    : extractStructuredOutputText(latestDeltaEvent)
      ?? extractStructuredOutputText(latestEvent)
      ?? latestEvent.detail;

  if (promptPreview) {
    sections.push(
      `提示词预览：\n${truncateStructuredTextByAffinity(promptPreview, 1200, 'head', '后续提示词内容已折叠。')}`,
    );
  }

  if (latestOutput) {
    sections.push(
      `累计输出：\n${truncateStructuredTextByAffinity(latestOutput, 6000, 'tail', '前文输出已折叠，优先展示最近累计输出。')}`,
    );
  }

  if (relatedArtifacts.length > 0) {
    const artifactSections = relatedArtifacts
      .slice(-3)
      .map((artifact, index) => {
        const metadataText = formatInlineMetadata(artifact.metadata);
        return [
          `工件 ${index + 1}：${artifact.type}`,
          metadataText ? `元数据：${metadataText}` : '',
          truncateStructuredTextByAffinity(
            artifact.content || '当前工件没有内容。',
            4000,
            'tail',
            '更早的工件正文已折叠。',
          ),
        ].filter(Boolean).join('\n');
      });

    sections.push(`沉淀工件：\n${artifactSections.join('\n\n')}`);
  }

  if (latestEvent.type === 'model-call-failed') {
    sections.push(
      `失败信息：\n${truncateStructuredTextByAffinity(latestEvent.detail || '模型调用失败。', 1800, 'tail', '更早错误上下文已折叠。')}`,
    );
  }

  if (!sections.length) {
    return buildRoleStreamDetailPreview(latestEvent, latestDeltaEvent, promptEvent);
  }

  return sections.join('\n\n');
}

/**
 * 解析角色流式会话当前活跃度。
 *
 * Args:
 * eventType: 最新事件类型。
 * updatedAt: 最新更新时间。
 * nowMs: 当前时间戳。
 *
 * Returns:
 * 返回活跃度标签、色调与排序优先级。
 */
function resolveRoleStreamActivityState(
  eventType: string,
  updatedAt: string,
  nowMs: number,
): { label?: string; tone?: UiTone; priority: number } {
  if (!isRunningRoleStreamEvent(eventType)) {
    return {
      priority: mapRoleStreamTerminalPriority(eventType),
    };
  }

  const updatedAtMs = Date.parse(updatedAt);
  if (Number.isNaN(updatedAtMs)) {
    return {
      label: '活跃中',
      tone: 'success',
      priority: mapRoleStreamRunningPriority(eventType, false),
    };
  }

  const ageMs = Math.max(0, nowMs - updatedAtMs);
  const staleThreshold = resolveRoleStreamStaleThreshold(eventType);
  if (ageMs < staleThreshold) {
    return {
      label: '活跃中',
      tone: 'success',
      priority: mapRoleStreamRunningPriority(eventType, false),
    };
  }

  return {
    label: `长时间无更新 ${formatElapsedDurationText(ageMs)}`,
    tone: ageMs >= staleThreshold * 3 ? 'danger' : 'warning',
    priority: mapRoleStreamRunningPriority(eventType, true),
  };
}

/**
 * 判断角色流式会话是否仍处于执行中。
 *
 * Args:
 * eventType: 最新事件类型。
 *
 * Returns:
 * 返回是否仍为活动会话。
 */
function isRunningRoleStreamEvent(eventType: string): boolean {
  return eventType === 'model-call-started'
    || eventType === 'model-call-prompt'
    || eventType === 'model-call-delta';
}

/**
 * 解析角色流式会话滞留阈值。
 *
 * Args:
 * eventType: 最新事件类型。
 *
 * Returns:
 * 返回毫秒阈值。
 */
function resolveRoleStreamStaleThreshold(eventType: string): number {
  return eventType === 'model-call-delta' ? 75_000 : 45_000;
}

/**
 * 映射执行中角色流式会话排序优先级。
 *
 * Args:
 * eventType: 最新事件类型。
 * isStale: 是否滞留。
 *
 * Returns:
 * 返回排序优先级。
 */
function mapRoleStreamRunningPriority(eventType: string, isStale: boolean): number {
  if (eventType === 'model-call-delta') {
    return isStale ? 3 : 0;
  }

  if (eventType === 'model-call-prompt') {
    return isStale ? 4 : 1;
  }

  return isStale ? 5 : 2;
}

/**
 * 映射已结束角色流式会话排序优先级。
 *
 * Args:
 * eventType: 最新事件类型。
 *
 * Returns:
 * 返回排序优先级。
 */
function mapRoleStreamTerminalPriority(eventType: string): number {
  if (eventType === 'model-call-failed') {
    return 6;
  }

  if (eventType === 'model-call-completed') {
    return 7;
  }

  return 8;
}

/**
 * 格式化经过时长文本。
 *
 * Args:
 * durationMs: 经过毫秒数。
 *
 * Returns:
 * 返回中文时长文本。
 */
function formatElapsedDurationText(durationMs: number): string {
  const totalSeconds = Math.max(1, Math.floor(durationMs / 1000));
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;

  if (minutes <= 0) {
    return `${totalSeconds}秒`;
  }

  if (minutes >= 60) {
    const hours = Math.floor(minutes / 60);
    const remainMinutes = minutes % 60;
    return remainMinutes > 0 ? `${hours}小时${remainMinutes}分` : `${hours}小时`;
  }

  return seconds > 0 ? `${minutes}分${seconds}秒` : `${minutes}分`;
}

/**
 * 截断角色流式会话文本。
 *
 * Args:
 * value: 原始文本。
 * eventType: 最新事件类型。
 *
 * Returns:
 * 返回按场景截断后的文本。
 */
function truncateRoleStreamText(value: string, eventType: string): string {
  switch (eventType) {
    case 'model-call-prompt':
      return truncateStructuredTextByAffinity(value, 820, 'head', '后续提示词内容已折叠。');
    case 'model-call-delta':
      return truncateStructuredTextByAffinity(value, 980, 'tail', '前文已折叠，优先展示最近输出。');
    case 'model-call-completed':
      return truncateStructuredTextByAffinity(value, 920, 'tail', '前文已折叠，优先展示输出结尾。');
    case 'model-call-failed':
      return truncateStructuredTextByAffinity(value, 860, 'tail', '前文已折叠，优先展示最近错误上下文。');
    default:
      return truncateStructuredTextByAffinity(value, 720, 'head', '后续内容已折叠。');
  }
}

/**
 * 按展示重心截断保留换行结构的文本。
 *
 * Args:
 * value: 原始文本。
 * maxLength: 最大长度。
 * affinity: 保留前半段还是后半段。
 * foldedLabel: 截断提示文本。
 *
 * Returns:
 * 返回截断后的文本。
 */
function truncateStructuredTextByAffinity(
  value: string,
  maxLength: number,
  affinity: 'head' | 'tail',
  foldedLabel: string,
): string {
  const normalized = value.replace(/\r\n/g, '\n').trim();
  if (normalized.length <= maxLength) {
    return normalized;
  }

  const reservedLength = Math.max(maxLength - foldedLabel.length - 1, 120);
  if (affinity === 'tail') {
    const tailText = normalized.slice(-reservedLength).trimStart();
    return `${foldedLabel}\n${tailText}`;
  }

  const headText = normalized.slice(0, reservedLength).trimEnd();
  return `${headText}\n${foldedLabel}`;
}

/**
 * 映射角色流式会话详情标签。
 *
 * Args:
 * eventType: 最新事件类型。
 *
 * Returns:
 * 返回详情标签。
 */
function mapRoleStreamDetailLabel(eventType: string): string {
  switch (eventType) {
    case 'model-call-prompt':
      return '提示词预览';
    case 'model-call-delta':
      return '最近输出';
    case 'model-call-completed':
      return '最终输出';
    case 'model-call-failed':
      return '失败摘要';
    case 'model-call-started':
      return '会话状态';
    default:
      return '会话摘要';
  }
}

/**
 * 比较角色流式会话卡片顺序。
 *
 * Args:
 * left: 左侧卡片。
 * right: 右侧卡片。
 *
 * Returns:
 * 返回排序结果。
 */
function compareRoleStreamCards(
  left: TaskCenterRoleStreamCard,
  right: TaskCenterRoleStreamCard,
): number {
  const priorityDelta = left.activityPriority - right.activityPriority;
  if (priorityDelta !== 0) {
    return priorityDelta;
  }

  const timestampDelta = right.updatedAt.localeCompare(left.updatedAt);
  if (timestampDelta !== 0) {
    return timestampDelta;
  }

  const chunkDelta = right.chunkCount - left.chunkCount;
  if (chunkDelta !== 0) {
    return chunkDelta;
  }

  return left.title.localeCompare(right.title, 'zh-CN');
}

/**
 * 映射角色流式会话状态标签。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回中文状态标签。
 */
function mapRoleStreamStatusLabel(eventType: string): string {
  switch (eventType) {
    case 'model-call-started':
      return '会话已建立';
    case 'model-call-prompt':
      return '提示词已发出';
    case 'model-call-delta':
      return '持续输出中';
    case 'model-call-completed':
      return '输出已完成';
    case 'model-call-failed':
      return '输出失败';
    default:
      return '处理中';
  }
}

/**
 * 映射角色流式会话状态色调。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回界面色调。
 */
function mapRoleStreamStatusTone(eventType: string): UiTone {
  switch (eventType) {
    case 'model-call-completed':
      return 'success';
    case 'model-call-failed':
      return 'danger';
    case 'model-call-delta':
    case 'model-call-prompt':
      return 'warning';
    case 'model-call-started':
      return 'muted';
    default:
      return 'muted';
  }
}

/**
 * 缩短流式会话标识。
 *
 * Args:
 * streamId: 原始流式会话标识。
 *
 * Returns:
 * 返回短标识文本。
 */
function shortRoleStreamId(streamId: string): string {
  const segments = streamId.split(':').filter(Boolean);
  if (segments.length >= 2) {
    return segments.slice(-2).join(' / ');
  }

  return streamId;
}

/**
 * 判断某次运行是否仍应归为活动态。
 *
 * Args:
 * run: 当前运行状态。
 *
 * Returns:
 * 返回是否为活动运行。
 */
function isActiveRunState(run: DerivedRunState): boolean {
  return run.status === 'planned' || run.status === 'running' || run.status === 'waiting';
}

/**
 * 把元数据对象格式化为单行文本。
 *
 * Args:
 * metadata: 元数据对象。
 *
 * Returns:
 * 返回单行格式化文本。
 */
function formatInlineMetadata(
  metadata?: Record<string, string>,
): string | undefined {
  if (!metadata || Object.keys(metadata).length === 0) {
    return undefined;
  }

  return Object.entries(metadata)
    .map(([key, value]) => `${key}=${value}`)
    .join('；');
}