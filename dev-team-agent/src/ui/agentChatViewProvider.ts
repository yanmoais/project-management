import { randomUUID } from 'node:crypto';
import * as path from 'node:path';
import * as vscode from 'vscode';
import { applyPatch as applyUnifiedPatch, parsePatch } from 'diff';
import { ConfigManager } from '../config/configManager.js';
import { buildAgentChatHtml } from './agentChatViewHtml.js';
import {
  getExecutionModeLabel,
  normalizeExecutionMode,
  type DevTeamStoredConfig,
  type ExecutionMode,
  type WorkflowArtifact,
} from '../config/types.js';
import { DevTeamToolBridgeClient } from '../mcp/toolBridgeClient.js';
import {
  getChatSession,
  readChatSessions,
  deleteChatSession,
  setChatSessionArchived,
  upsertChatSession,
  type ChatSessionAttachment,
  type ChatSessionDelivery,
  type ChatSessionMessage,
  type ChatSessionRecord,
} from '../runtime/chatSessionStore.js';
import { RuntimeLogService } from '../runtime/runtimeLogService.js';
import type { RuntimeEvent } from '../runtime/runtimeEvents.js';
import {
  readWorkflowRunRecords,
  type WorkflowRunRecord,
} from '../runtime/workflowRunRecordStore.js';

/**
 * 界面色调定义。
 */
type UiTone = 'muted' | 'success' | 'warning' | 'danger';

/**
 * 会话视图消息定义。
 */
type AgentChatViewMessage =
  | { type: 'ready' | 'refresh' }
  | { type: 'create-session' }
  | { type: 'open-config' | 'open-runtime-logs' }
  | { type: 'open-artifact-diff'; deliveryId: string; artifactId: string }
  | { type: 'open-attachment'; sessionId: string; attachmentId: string }
  | { type: 'remove-attachment'; sessionId: string; attachmentId: string }
  | { type: 'select-session'; sessionId: string }
  | { type: 'archive-session'; sessionId: string; archived: boolean }
  | { type: 'delete-session'; sessionId: string }
  | { type: 'attach-file'; sessionId: string }
  | { type: 'clear-attachments'; sessionId: string }
  | {
      type: 'send-message';
      sessionId: string;
      text: string;
      workflowId?: string;
      mode?: string;
    };

/**
 * 会话列表项定义。
 */
interface AgentChatSessionListItem {
  sessionId: string;
  title: string;
  updatedLabel: string;
  statusLabel: string;
  statusTone: UiTone;
  metaLabel: string;
}

/**
 * 消息卡片定义。
 */
interface AgentChatMessageCard {
  id: string;
  role: 'user' | 'assistant' | 'system';
  roleLabel: string;
  title: string;
  text: string;
  createdLabel: string;
  tone: UiTone;
  metaLabels: string[];
  isLive?: boolean;
}

/**
 * 角色待办条目定义。
 */
interface AgentChatRoleTodoItem {
  id: string;
  title: string;
  statusLabel: string;
  statusTone: UiTone;
  detailPreview: string;
  detailFull: string;
  canExpand: boolean;
}

/**
 * 角色文件变更定义。
 */
interface AgentChatRoleFileChange {
  id: string;
  filePath: string;
  actionLabel: string;
  deliveryId: string;
  artifactId: string;
  canDiff: boolean;
}

/**
 * 角色待办分组定义。
 */
interface AgentChatRoleTodoGroup {
  id: string;
  title: string;
  updatedAt: string;
  updatedLabel: string;
  statusLabel: string;
  statusTone: UiTone;
  metaLabels: string[];
  items: AgentChatRoleTodoItem[];
  outputLabel?: string;
  outputPreview?: string;
  outputFull?: string;
  canExpandOutput: boolean;
  defaultOpen: boolean;
  fileChanges: AgentChatRoleFileChange[];
}

/**
 * 实时角色输出卡片定义。
 */
interface AgentChatRoleStreamCard {
  id: string;
  title: string;
  statusLabel: string;
  statusTone: UiTone;
  updatedAt: string;
  updatedLabel: string;
  metaLabels: string[];
  detailPreview: string;
  detailFull: string;
  canExpand: boolean;
}

/**
 * 交付列表行定义。
 */
interface AgentChatDeliveryListItem {
  id: string;
  deliveryId: string;
  artifactId: string;
  title: string;
  subtitle: string;
  updatedLabel: string;
  tone: UiTone;
  preview: string;
  fullPreview: string;
  canExpand: boolean;
  canDiff: boolean;
  previewMono: boolean;
}

/**
 * 按角色展示的交付分组定义。
 */
interface AgentChatRoleDeliveryGroup {
  id: string;
  title: string;
  updatedAt: string;
  updatedLabel: string;
  statusLabel: string;
  statusTone: UiTone;
  metaLabels: string[];
  items: AgentChatDeliveryListItem[];
  defaultOpen: boolean;
}

/**
 * 附件展示项定义。
 */
interface AgentChatAttachmentItem {
  id: string;
  name: string;
  filePath: string;
  sizeLabel: string;
  addedLabel: string;
  previewText: string;
  isImage: boolean;
  previewUri?: string;
}

/**
 * 工作流选项定义。
 */
interface AgentChatWorkflowOption {
  id: string;
  name: string;
}

/**
 * 视图快照定义。
 */
interface AgentChatSnapshot {
  title: string;
  subtitle: string;
  activeSessionId?: string;
  activeSessions: AgentChatSessionListItem[];
  archivedSessions: AgentChatSessionListItem[];
  sessionTitle: string;
  sessionStatusLabel: string;
  sessionStatusTone: UiTone;
  selectedWorkflowId: string;
  selectedMode: ExecutionMode;
  workflowOptions: AgentChatWorkflowOption[];
  attachments: ChatSessionAttachment[];
  attachmentItems: AgentChatAttachmentItem[];
  messages: AgentChatMessageCard[];
  roleTodoGroups: AgentChatRoleTodoGroup[];
  roleDeliveryGroups: AgentChatRoleDeliveryGroup[];
  archived: boolean;
}

/**
 * 补丁目标定义。
 */
interface PatchDiffTarget {
  filePath: string;
  patchText: string;
}

/**
 * Diff 目标选择项定义。
 */
interface PatchDiffQuickPickItem extends vscode.QuickPickItem {
  target: PatchDiffTarget;
}

/**
 * Agent 会话视图提供器。
 *
 * 负责管理规划会话、附件、实时运行状态与历史交付归档。
 */
export class AgentChatViewProvider
  implements vscode.WebviewViewProvider, vscode.Disposable
{
  static readonly viewType = 'devTeam.agentChat';

  private readonly disposables: vscode.Disposable[] = [];
  private readonly textDecoder = new TextDecoder('utf-8');
  private readonly pendingLaunches = new Map<string, string>();
  private view: vscode.WebviewView | undefined;
  private selectedSessionId: string | undefined;

  /**
   * 初始化 Agent 会话视图。
   *
   * Args:
   * context: 扩展上下文。
   * configManager: 配置管理器。
   * runtimeLogService: 运行日志服务。
   * runRecordFilePath: 工作流记录文件路径。
   * chatSessionFilePath: 会话存储文件路径。
   * toolBridgeClient: MCP 工具桥接客户端。
   */
  constructor(
    private readonly context: vscode.ExtensionContext,
    private readonly configManager: ConfigManager,
    private readonly runtimeLogService: RuntimeLogService,
    private readonly runRecordFilePath: string,
    private readonly chatSessionFilePath: string,
    private readonly toolBridgeClient: DevTeamToolBridgeClient,
  ) {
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
  async resolveWebviewView(
    webviewView: vscode.WebviewView,
  ): Promise<void> {
    this.view = webviewView;
    webviewView.webview.options = {
      enableScripts: true,
      localResourceRoots: this.buildLocalResourceRoots([]),
    };
    webviewView.webview.html = this.buildHtml(webviewView.webview);

    this.disposables.push(
      webviewView.onDidDispose(() => {
        if (this.view === webviewView) {
          this.view = undefined;
        }
      }),
    );

    this.disposables.push(
      webviewView.webview.onDidReceiveMessage(async (message: AgentChatViewMessage) => {
        await this.handleMessage(message);
      }),
    );

    await this.ensureSessionExists();
    await this.postState();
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
   * 释放资源。
   *
   * Returns:
   * 无返回值。
   */
  dispose(): void {
    while (this.disposables.length > 0) {
      const disposable = this.disposables.pop();
      disposable?.dispose();
    }
  }

  /**
   * 处理前端消息。
   *
   * Args:
   * message: 前端消息对象。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async handleMessage(
    message: AgentChatViewMessage,
  ): Promise<void> {
    switch (message.type) {
      case 'ready':
      case 'refresh':
        await this.postState();
        return;
      case 'open-config':
        await vscode.commands.executeCommand('devTeam.openConfig');
        return;
      case 'open-runtime-logs':
        await vscode.commands.executeCommand('devTeam.openRuntimeLogs');
        return;
      case 'open-artifact-diff':
        await this.openArtifactDiff(message.deliveryId, message.artifactId);
        return;
      case 'open-attachment':
        await this.openAttachment(message.sessionId, message.attachmentId);
        return;
      case 'remove-attachment':
        await this.removeAttachment(message.sessionId, message.attachmentId);
        await this.postState();
        return;
      case 'create-session':
        await this.createSession(true);
        await this.postState();
        return;
      case 'select-session':
        this.selectedSessionId = message.sessionId;
        await this.postState();
        return;
      case 'archive-session':
        await setChatSessionArchived(
          this.chatSessionFilePath,
          message.sessionId,
          message.archived,
        );
        /* 归档当前选中会话时，清除选中以自动切换到非归档会话 */
        if (message.archived && this.selectedSessionId === message.sessionId) {
          this.selectedSessionId = undefined;
        }
        await this.ensureSessionExists();
        await this.postState();
        return;
      case 'delete-session':
        await deleteChatSession(
          this.chatSessionFilePath,
          message.sessionId,
        );
        if (this.selectedSessionId === message.sessionId) {
          this.selectedSessionId = undefined;
        }
        await this.ensureSessionExists();
        await this.postState();
        return;
      case 'attach-file':
        await this.attachFiles(message.sessionId);
        await this.postState();
        return;
      case 'clear-attachments':
        await this.clearAttachments(message.sessionId);
        await this.postState();
        return;
      case 'send-message':
        await this.sendMessage(message);
        return;
      default:
        return;
    }
  }

  /**
   * 保证至少存在一个可选会话。
   *
   * Returns:
   * 返回可用会话对象。
   */
  private async ensureSessionExists(): Promise<ChatSessionRecord> {
    const sessions = await readChatSessions(this.chatSessionFilePath);
    const selected = sessions.find((item) => item.sessionId === this.selectedSessionId);
    if (selected) {
      return selected;
    }

    const latest = [...sessions].reverse().find((item) => !item.archived);
    if (latest) {
      this.selectedSessionId = latest.sessionId;
      return latest;
    }

    return this.createSession(true);
  }

  /**
   * 创建新会话。
   *
   * Args:
   * shouldSelect: 是否自动选中新会话。
   *
   * Returns:
   * 返回新建后的会话对象。
   */
  private async createSession(
    shouldSelect: boolean,
  ): Promise<ChatSessionRecord> {
    const config = await this.configManager.loadConfig();
    const session = createDefaultSession(config.settings.defaultWorkflowId);
    await upsertChatSession(this.chatSessionFilePath, session);
    if (shouldSelect) {
      this.selectedSessionId = session.sessionId;
    }
    return session;
  }

  /**
   * 给当前会话添加附件。
   *
   * Args:
   * sessionId: 目标会话标识。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async attachFiles(sessionId: string): Promise<void> {
    const session = await this.getOrCreateSession(sessionId);
    const pickedUris = await vscode.window.showOpenDialog({
      canSelectFiles: true,
      canSelectFolders: false,
      canSelectMany: true,
      openLabel: '附加到当前规划',
    });

    if (!pickedUris?.length) {
      return;
    }

    const attachmentMap = new Map(
      session.attachments.map((item) => [item.filePath, item]),
    );

    for (const uri of pickedUris) {
      const attachment = await this.buildAttachment(uri);
      attachmentMap.set(attachment.filePath, attachment);
    }

    await upsertChatSession(this.chatSessionFilePath, {
      ...session,
      attachments: Array.from(attachmentMap.values()),
      updatedAt: new Date().toISOString(),
      archived: false,
    });
  }

  /**
   * 清空会话附件。
   *
   * Args:
   * sessionId: 会话标识。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async clearAttachments(sessionId: string): Promise<void> {
    const session = await this.getOrCreateSession(sessionId);
    await upsertChatSession(this.chatSessionFilePath, {
      ...session,
      attachments: [],
      updatedAt: new Date().toISOString(),
    });
  }

  /**
   * 删除单个会话附件。
   *
   * Args:
   * sessionId: 会话标识。
   * attachmentId: 附件标识。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async removeAttachment(
    sessionId: string,
    attachmentId: string,
  ): Promise<void> {
    const session = await this.getOrCreateSession(sessionId);
    await upsertChatSession(this.chatSessionFilePath, {
      ...session,
      attachments: session.attachments.filter((item) => item.id !== attachmentId),
      updatedAt: new Date().toISOString(),
    });
  }

  /**
   * 打开会话附件。
   *
   * Args:
   * sessionId: 会话标识。
   * attachmentId: 附件标识。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async openAttachment(
    sessionId: string,
    attachmentId: string,
  ): Promise<void> {
    const session = await this.getOrCreateSession(sessionId);
    const attachment = session.attachments.find((item) => item.id === attachmentId);
    if (!attachment) {
      void vscode.window.showWarningMessage('未找到对应附件。');
      return;
    }

    await vscode.commands.executeCommand('vscode.open', vscode.Uri.file(attachment.filePath));
  }

  /**
   * 打开交付工件的差异视图。
   *
   * Args:
   * deliveryId: 交付标识。
   * artifactId: 工件标识。
   *
   * Returns:
   * 返回处理完成后的 Promise。
   */
  private async openArtifactDiff(
    deliveryId: string,
    artifactId: string,
  ): Promise<void> {
    const session = await this.getOrCreateSession(this.selectedSessionId ?? '');
    const runRecords = await readWorkflowRunRecords(this.runRecordFilePath);
    const matchedRunRecord = runRecords.find((item) => item.runId === deliveryId);
    const delivery = session.deliveries.find((item) => item.id === deliveryId || item.runId === deliveryId)
      ?? (matchedRunRecord ? convertRunRecordToDelivery(matchedRunRecord) : undefined);

    const artifact = delivery?.artifacts.find((item) => item.id === artifactId);
    if (!artifact) {
      void vscode.window.showWarningMessage('未找到对应的交付工件，无法打开 diff。');
      return;
    }

    const target = await this.pickPatchDiffTarget(artifact);
    if (!target) {
      void vscode.window.showWarningMessage('当前交付不包含可预览的统一补丁内容。');
      return;
    }

    const originalUri = await this.resolveWorkspaceFileUri(target.filePath);
    const originalContent = await this.readTextContent(originalUri);
    const patchedContent = applyUnifiedPatch(originalContent, target.patchText);
    if (patchedContent === false) {
      void vscode.window.showWarningMessage('补丁无法直接应用到当前文件内容，已跳过 diff 打开。');
      return;
    }

    const leftDocument = originalUri
      ? await vscode.workspace.openTextDocument(originalUri)
      : await vscode.workspace.openTextDocument({ content: originalContent });
    const rightDocument = await vscode.workspace.openTextDocument({
      content: patchedContent,
      language: leftDocument.languageId !== 'plaintext' ? leftDocument.languageId : undefined,
    });

    await vscode.commands.executeCommand(
      'vscode.diff',
      leftDocument.uri,
      rightDocument.uri,
      `交付 Diff · ${target.filePath}`,
    );
  }

  /**
   * 让用户选择要打开的补丁文件。
   *
   * Args:
   * artifact: 工件对象。
   *
   * Returns:
   * 返回选中的补丁目标；若不存在则返回 undefined。
   */
  private async pickPatchDiffTarget(
    artifact: WorkflowArtifact,
  ): Promise<PatchDiffTarget | undefined> {
    const targets = extractPatchDiffTargets(artifact.content);
    if (!targets.length) {
      return undefined;
    }

    if (targets.length === 1) {
      return targets[0];
    }

    const quickPickItems: PatchDiffQuickPickItem[] = targets.map((item) => ({
        label: item.filePath,
        description: '打开该文件的补丁 diff',
        target: item,
      }));
    const picked = await vscode.window.showQuickPick<PatchDiffQuickPickItem>(
      quickPickItems,
      {
        title: '选择要查看的交付 Diff',
        placeHolder: '当前交付包含多个文件变更。',
        ignoreFocusOut: true,
      },
    );

    return picked?.target;
  }

  /**
   * 解析工作区文件 URI。
   *
   * Args:
   * filePath: 工件中的文件路径。
   *
   * Returns:
   * 返回文件 URI；若未命中则返回 undefined。
   */
  private async resolveWorkspaceFileUri(
    filePath: string,
  ): Promise<vscode.Uri | undefined> {
    if (path.isAbsolute(filePath)) {
      const absoluteUri = vscode.Uri.file(filePath);
      try {
        await vscode.workspace.fs.stat(absoluteUri);
        return absoluteUri;
      } catch {
        return undefined;
      }
    }

    for (const folder of vscode.workspace.workspaceFolders ?? []) {
      const fileUri = vscode.Uri.joinPath(folder.uri, filePath.replace(/\\/g, '/'));
      try {
        await vscode.workspace.fs.stat(fileUri);
        return fileUri;
      } catch {
        continue;
      }
    }

    return undefined;
  }

  /**
   * 读取文本内容。
   *
   * Args:
   * fileUri: 文件 URI。
   *
   * Returns:
   * 返回文本内容。
   */
  private async readTextContent(
    fileUri?: vscode.Uri,
  ): Promise<string> {
    if (!fileUri) {
      return '';
    }

    try {
      const raw = await vscode.workspace.fs.readFile(fileUri);
      return this.textDecoder.decode(raw);
    } catch {
      return '';
    }
  }

  /**
   * 发送会话消息并触发工作流。
   *
   * Args:
   * message: 前端发送消息。
   *
   * Returns:
   * 返回执行完成后的 Promise。
   */
  private async sendMessage(
    message: Extract<AgentChatViewMessage, { type: 'send-message' }>,
  ): Promise<void> {
    const text = message.text.trim();
    if (!text) {
      return;
    }

    const session = await this.getOrCreateSession(message.sessionId);
    if (this.pendingLaunches.has(session.sessionId)) {
      void vscode.window.showWarningMessage('当前会话仍有任务执行中，请等待本轮完成。');
      return;
    }

    const workflowId = message.workflowId?.trim() || session.workflowId || undefined;
    const mode = normalizeExecutionMode(message.mode ?? session.mode);
    const startedAt = new Date().toISOString();
    const nextSession: ChatSessionRecord = {
      ...session,
      title: resolveSessionTitle(session.title, text),
      workflowId,
      mode,
      status: 'running',
      archived: false,
      updatedAt: startedAt,
      messages: [
        ...session.messages,
        {
          id: randomUUID(),
          role: 'user',
          text,
          createdAt: startedAt,
        },
      ],
    };

    await upsertChatSession(this.chatSessionFilePath, nextSession);
    this.selectedSessionId = nextSession.sessionId;
    this.pendingLaunches.set(nextSession.sessionId, startedAt);
    await this.postState();

    try {
      const goal = buildWorkflowGoal(text, nextSession.attachments);
      const summary = await this.toolBridgeClient.runWorkflow(goal, workflowId, mode);
      const runRecords = await readWorkflowRunRecords(this.runRecordFilePath);
      const matchedRecord = pickMatchedRunRecord(runRecords, nextSession, startedAt);
      const completedAt = new Date().toISOString();
      const finalSession: ChatSessionRecord = {
        ...nextSession,
        updatedAt: completedAt,
        status: mapSessionStatus(matchedRecord?.status, summary),
        lastRunId: matchedRecord?.runId ?? resolvePendingRunId(runRecords, nextSession, startedAt),
        messages: [
          ...nextSession.messages,
          {
            id: randomUUID(),
            role: 'assistant',
            text: summary,
            createdAt: completedAt,
            runId: matchedRecord?.runId,
            status: matchedRecord?.status,
          },
        ],
        deliveries: upsertDeliverySnapshot(nextSession.deliveries, matchedRecord),
      };

      await upsertChatSession(this.chatSessionFilePath, finalSession);
    } catch (error) {
      const failedAt = new Date().toISOString();
      await upsertChatSession(this.chatSessionFilePath, {
        ...nextSession,
        updatedAt: failedAt,
        status: 'failed',
        messages: [
          ...nextSession.messages,
          {
            id: randomUUID(),
            role: 'system',
            text: error instanceof Error ? error.message : '会话执行失败。',
            createdAt: failedAt,
            status: 'failed',
          },
        ],
      });
      void vscode.window.showErrorMessage(
        error instanceof Error ? error.message : '会话执行失败。',
      );
    } finally {
      this.pendingLaunches.delete(nextSession.sessionId);
      await this.postState();
    }
  }

  /**
   * 构造附件记录。
   *
   * Args:
   * uri: 文件 URI。
   *
   * Returns:
   * 返回附件记录对象。
   */
  private async buildAttachment(
    uri: vscode.Uri,
  ): Promise<ChatSessionAttachment> {
    const stat = await vscode.workspace.fs.stat(uri);
    const raw = await vscode.workspace.fs.readFile(uri);
    return {
      id: randomUUID(),
      name: path.basename(uri.fsPath),
      filePath: uri.fsPath,
      size: stat.size,
      addedAt: new Date().toISOString(),
      preview: buildAttachmentPreview(this.textDecoder, raw),
    };
  }

  /**
   * 读取或创建目标会话。
   *
   * Args:
   * sessionId: 会话标识。
   *
   * Returns:
   * 返回会话对象。
   */
  private async getOrCreateSession(
    sessionId: string,
  ): Promise<ChatSessionRecord> {
    const session = await getChatSession(this.chatSessionFilePath, sessionId);
    if (session) {
      return session;
    }

    return this.createSession(true);
  }

  /**
   * 推送最新状态到 Webview。
   *
   * Returns:
   * 返回推送完成后的 Promise。
   */
  private async postState(): Promise<void> {
    if (!this.view) {
      return;
    }

    const snapshot = await this.buildSnapshot();
    this.view.webview.options = {
      enableScripts: true,
      localResourceRoots: this.buildLocalResourceRoots(snapshot.attachmentItems),
    };
    await this.view.webview.postMessage({
      type: 'state',
      state: snapshot,
    });
  }

  /**
   * 聚合视图状态。
   *
   * Returns:
   * 返回前端快照对象。
   */
  private async buildSnapshot(): Promise<AgentChatSnapshot> {
    const [config, sessions, events, runRecords] = await Promise.all([
      this.configManager.loadConfig(),
      readChatSessions(this.chatSessionFilePath),
      this.runtimeLogService.readEvents(400),
      readWorkflowRunRecords(this.runRecordFilePath),
    ]);

    const selectedSession = await this.ensureSelectedSession(sessions, config);
    const activeSessions = [...sessions]
      .filter((item) => !item.archived)
      .sort((left, right) => right.updatedAt.localeCompare(left.updatedAt));
    const archivedSessions = [...sessions]
      .filter((item) => item.archived)
      .sort((left, right) => right.updatedAt.localeCompare(left.updatedAt));
    const sessionRunId = resolveSessionRunId(
      selectedSession,
      runRecords,
      this.pendingLaunches.get(selectedSession.sessionId),
      events,
    );
    const currentRunRecord = sessionRunId
      ? runRecords.find((item) => item.runId === sessionRunId)
      : undefined;
    const currentEvents = sessionRunId
      ? events.filter((item) => item.runId === sessionRunId)
      : [];
    const selectedWorkflowId =
      selectedSession.workflowId || currentRunRecord?.workflowId || config.settings.defaultWorkflowId || '';
    const deliverySource = currentRunRecord
      ? [convertRunRecordToDelivery(currentRunRecord)]
      : selectedSession.deliveries;
    const workflowOptions = config.workflows
      .filter((item) => item.enabled !== false)
      .map((item) => ({
        id: item.id,
        name: item.name,
      }));
    const roleTodoGroups = buildRoleTodoGroups(
      currentEvents,
      deliverySource,
      config,
      selectedWorkflowId,
    );
    const roleDeliveryGroups = buildRoleDeliveryGroups(
      deliverySource,
      config,
      selectedWorkflowId,
      currentEvents,
    );
    const messages = buildThreadMessageCards(
      selectedSession.messages,
      selectedSession.status,
      currentEvents,
      currentRunRecord,
      roleTodoGroups,
      this.pendingLaunches.has(selectedSession.sessionId),
    );

    return {
      title: 'Agent 会话',
      subtitle: `${mapSessionStatusLabel(selectedSession.status)} · ${selectedSession.attachments.length} 个附件 · ${selectedSession.deliveries.length} 次交付`,
      activeSessionId: selectedSession.sessionId,
      activeSessions: activeSessions.map(buildSessionListItem),
      archivedSessions: archivedSessions.map(buildSessionListItem),
      sessionTitle: resolveSessionDisplayTitle(selectedSession),
      sessionStatusLabel: mapSessionStatusLabel(selectedSession.status),
      sessionStatusTone: mapSessionStatusTone(selectedSession.status),
      selectedWorkflowId,
      selectedMode: normalizeExecutionMode(selectedSession.mode),
      workflowOptions,
      attachments: selectedSession.attachments,
      attachmentItems: this.buildAttachmentItems(selectedSession.attachments),
      messages,
      roleTodoGroups,
      roleDeliveryGroups,
      archived: selectedSession.archived,
    };
  }

  /**
   * 构造 Webview 允许访问的本地资源目录。
   *
   * Args:
   * attachmentItems: 当前附件展示项数组。
   *
   * Returns:
   * 返回本地资源目录数组。
   */
  private buildLocalResourceRoots(
    attachmentItems: AgentChatAttachmentItem[],
  ): vscode.Uri[] {
    const rootMap = new Map<string, vscode.Uri>();
    rootMap.set(this.context.extensionUri.toString(), this.context.extensionUri);

    for (const folder of vscode.workspace.workspaceFolders ?? []) {
      rootMap.set(folder.uri.toString(), folder.uri);
    }

    for (const item of attachmentItems) {
      const folderUri = vscode.Uri.file(path.dirname(item.filePath));
      rootMap.set(folderUri.toString(), folderUri);
    }

    return Array.from(rootMap.values());
  }

  /**
   * 构造附件展示项。
   *
   * Args:
   * attachments: 会话附件数组。
   *
   * Returns:
   * 返回附件展示项数组。
   */
  private buildAttachmentItems(
    attachments: ChatSessionAttachment[],
  ): AgentChatAttachmentItem[] {
    return attachments.map((item) => {
      const isImage = isImageAttachmentPath(item.filePath);
      const previewUri = isImage && this.view
        ? this.view.webview.asWebviewUri(vscode.Uri.file(item.filePath)).toString()
        : undefined;

      return {
        id: item.id,
        name: item.name,
        filePath: item.filePath,
        sizeLabel: formatFileSize(item.size),
        addedLabel: formatDateTimeText(item.addedAt),
        previewText: item.preview || '当前附件没有可直接预览的文本内容。',
        isImage,
        previewUri,
      } satisfies AgentChatAttachmentItem;
    });
  }

  /**
   * 选中当前会话。
   *
   * Args:
   * sessions: 全部会话数组。
   * config: 当前配置对象。
   *
   * Returns:
   * 返回最终选中的会话对象。
   */
  private async ensureSelectedSession(
    sessions: ChatSessionRecord[],
    config: DevTeamStoredConfig,
  ): Promise<ChatSessionRecord> {
    const selected = sessions.find((item) => item.sessionId === this.selectedSessionId);
    if (selected) {
      return selected;
    }

    /* 回退选择：优先选最近的非归档会话 */
    const fallback = [...sessions]
      .sort((left, right) => right.updatedAt.localeCompare(left.updatedAt))
      .find((item) => !item.archived);
    if (fallback) {
      this.selectedSessionId = fallback.sessionId;
      return fallback;
    }

    /* 如果全部都是归档会话，创建一个新会话 */
    return this.createSession(true).then((session) => {
      this.selectedSessionId = session.sessionId;
      return session;
    });
  }

  /**
   * 构造 Webview HTML。
   *
   * Args:
   * webview: 当前 Webview 实例。
   *
   * Returns:
   * 返回完整 HTML 字符串。
   */
  private buildHtml(webview: vscode.Webview): string {
    return buildAgentChatHtml(webview.cspSource);
  }
}

/**
 * 创建默认会话对象。
 *
 * Args:
 * defaultWorkflowId: 默认工作流标识。
 *
 * Returns:
 * 返回默认会话对象。
 */
function createDefaultSession(
  defaultWorkflowId?: string,
): ChatSessionRecord {
  const now = new Date().toISOString();
  return {
    sessionId: randomUUID(),
    title: `新规划 ${formatClock(now)}`,
    workflowId: defaultWorkflowId,
    mode: 'approval',
    status: 'idle',
    archived: false,
    createdAt: now,
    updatedAt: now,
    attachments: [],
    messages: [],
    deliveries: [],
  };
}

/**
 * 推导会话标题。
 *
 * Args:
 * currentTitle: 当前标题。
 * inputText: 用户输入文本。
 *
 * Returns:
 * 返回新的会话标题。
 */
function resolveSessionTitle(
  currentTitle: string,
  inputText: string,
): string {
  if (currentTitle && !currentTitle.startsWith('新规划 ')) {
    return currentTitle;
  }

  return truncateStructuredText(inputText.trim(), 28).replace(/\s+/g, ' ');
}

/**
 * 构造工作流目标文本。
 *
 * Args:
 * text: 用户输入。
 * attachments: 会话附件数组。
 *
 * Returns:
 * 返回拼接后的目标文本。
 */
function buildWorkflowGoal(
  text: string,
  attachments: ChatSessionAttachment[],
): string {
  if (!attachments.length) {
    return text;
  }

  const sections = [text.trim(), '## 附件上下文'];
  attachments.forEach((item, index) => {
    sections.push(`### 附件 ${index + 1}：${item.name}`);
    sections.push(`路径：${item.filePath}`);
    if (item.preview) {
      sections.push(`内容预览：\n${item.preview}`);
    }
  });

  return sections.join('\n\n');
}

/**
 * 构造会话列表项。
 *
 * Args:
 * session: 会话对象。
 *
 * Returns:
 * 返回会话列表项。
 */
function buildSessionListItem(
  session: ChatSessionRecord,
): AgentChatSessionListItem {
  return {
    sessionId: session.sessionId,
    title: resolveSessionDisplayTitle(session),
    updatedLabel: formatRelativeTimeText(session.updatedAt),
    statusLabel: mapSessionStatusLabel(session.status),
    statusTone: mapSessionStatusTone(session.status),
    metaLabel: `${mapSessionStatusLabel(session.status)} · ${session.deliveries.length} 次交付`,
  };
}

/**
 * 推导用于界面显示的会话标题。
 *
 * Args:
 * session: 会话对象。
 *
 * Returns:
 * 返回最终展示标题。
 */
function resolveSessionDisplayTitle(
  session: ChatSessionRecord,
): string {
  const latestUserMessage = [...session.messages]
    .reverse()
    .find((item) => item.role === 'user' && item.text.trim());

  if (latestUserMessage) {
    return truncateStructuredText(
      latestUserMessage.text.replace(/\s+/g, ' ').trim(),
      28,
    );
  }

  return session.title || `新规划 ${formatClock(session.createdAt)}`;
}

/**
 * 构造消息卡片。
 *
 * Args:
 * messages: 会话消息数组。
 *
 * Returns:
 * 返回消息卡片数组。
 */
function buildMessageCards(
  messages: ChatSessionMessage[],
): AgentChatMessageCard[] {
  return messages.map((item) => ({
    id: item.id,
    role: item.role,
    roleLabel: mapMessageRoleLabel(item.role),
    title: mapMessageRoleTitle(item.role),
    text: item.text,
    createdLabel: formatDateTimeText(item.createdAt),
    tone: mapMessageTone(item.role, item.status),
    metaLabels: [
      item.runId ? `运行：${item.runId}` : '',
      item.status ? `状态：${item.status}` : '',
    ].filter(Boolean),
  }));
}

/**
 * 构造对话线程消息列表。
 *
 * Args:
 * messages: 持久化消息数组。
 * sessionStatus: 当前会话状态。
 * currentEvents: 当前运行事件。
 * currentRunRecord: 当前运行记录。
 * roleGroups: 角色进度分组。
 * hasPendingLaunch: 当前会话是否仍在执行中。
 *
 * Returns:
 * 返回包含实时消息的线程消息数组。
 */
function buildThreadMessageCards(
  messages: ChatSessionMessage[],
  sessionStatus: ChatSessionRecord['status'],
  currentEvents: RuntimeEvent[],
  currentRunRecord: WorkflowRunRecord | undefined,
  roleGroups: AgentChatRoleTodoGroup[],
  hasPendingLaunch: boolean,
): AgentChatMessageCard[] {
  const cards = buildMessageCards(messages);
  const liveCard = buildLiveAssistantMessageCard(
    sessionStatus,
    currentEvents,
    currentRunRecord,
    roleGroups,
    hasPendingLaunch,
  );

  return liveCard ? [...cards, liveCard] : cards;
}

/**
 * 为运行中的工作流合成实时 assistant 消息。
 *
 * Args:
 * sessionStatus: 当前会话状态。
 * currentEvents: 当前运行事件。
 * currentRunRecord: 当前运行记录。
 * roleGroups: 角色进度分组。
 * hasPendingLaunch: 当前会话是否仍在执行中。
 *
 * Returns:
 * 返回实时消息卡片；若当前不在执行中则返回 undefined。
 */
function buildLiveAssistantMessageCard(
  sessionStatus: ChatSessionRecord['status'],
  currentEvents: RuntimeEvent[],
  currentRunRecord: WorkflowRunRecord | undefined,
  roleGroups: AgentChatRoleTodoGroup[],
  hasPendingLaunch: boolean,
): AgentChatMessageCard | undefined {
  if (!hasPendingLaunch && sessionStatus !== 'running') {
    return undefined;
  }

  const latestEvent = [...currentEvents]
    .reverse()
    .find((item) =>
      item.type.startsWith('model-call-') || item.type.startsWith('node-'),
    );
  const updatedAt = latestEvent?.timestamp
    ?? currentRunRecord?.updatedAt
    ?? new Date().toISOString();
  const runId = currentRunRecord?.runId ?? latestEvent?.runId;

  return {
    id: `live-${runId ?? updatedAt}`,
    role: 'assistant',
    roleLabel: '协作进行中',
    title: 'DevTeam',
    text: buildLiveAssistantText(currentEvents, roleGroups),
    createdLabel: formatDateTimeText(updatedAt),
    tone: 'warning',
    metaLabels: [
      '实时更新',
      runId ? `运行：${shortId(runId)}` : '',
      roleGroups.length > 0 ? `角色：${roleGroups.length}` : '',
      latestEvent?.nodeName ? `最新节点：${latestEvent.nodeName}` : '',
    ].filter(Boolean),
    isLive: true,
  };
}

/**
 * 生成实时 assistant 消息正文。
 *
 * Args:
 * currentEvents: 当前运行事件。
 * roleGroups: 角色进度分组。
 *
 * Returns:
 * 返回实时消息正文。
 */
function buildLiveAssistantText(
  currentEvents: RuntimeEvent[],
  roleGroups: AgentChatRoleTodoGroup[],
): string {
  if (roleGroups.length === 0) {
    const latestEvent = currentEvents.at(-1);
    if (!latestEvent) {
      return [
        'DevTeam 正在协作处理中，本条消息会随运行事件实时更新。',
        '',
        '工作流已启动，正在等待首批角色进度。',
      ].join('\n');
    }

    return [
      'DevTeam 正在协作处理中，本条消息会随运行事件实时更新。',
      '',
      `最近事件：${latestEvent.title}`,
      truncateStructuredText(
        latestEvent.detail || '当前还没有可展示的角色输出。',
        560,
      ),
    ].join('\n');
  }

  const sortedGroups = [...roleGroups].sort((left, right) => {
    const priorityDelta = rankRoleGroupTone(left.statusTone) - rankRoleGroupTone(right.statusTone);
    if (priorityDelta !== 0) {
      return priorityDelta;
    }

    return right.updatedAt.localeCompare(left.updatedAt);
  });
  const activeGroups = sortedGroups.filter((item) => item.statusTone === 'warning');
  const completedGroups = sortedGroups.filter((item) => item.statusTone === 'success');
  const failedGroups = sortedGroups.filter((item) => item.statusTone === 'danger');
  const lines = [
    'DevTeam 正在协作处理中，本条消息会随运行事件实时更新。',
    '',
    `活跃角色：${activeGroups.length > 0 ? activeGroups.map((item) => item.title).join('、') : '当前没有活跃角色，等待下一步推进'}`,
  ];

  if (completedGroups.length > 0) {
    lines.push(`已完成角色：${completedGroups.map((item) => item.title).join('、')}`);
  }

  if (failedGroups.length > 0) {
    lines.push(`异常角色：${failedGroups.map((item) => item.title).join('、')}`);
  }

  for (const group of sortedGroups.slice(0, 3)) {
    lines.push('');
    lines.push(`### ${group.title}`);
    lines.push(`状态：${group.statusLabel}`);
    if (group.metaLabels.length > 0) {
      lines.push(`上下文：${group.metaLabels.join('；')}`);
    }

    const detail = group.outputPreview
      || group.outputFull
      || group.items.map((item) => item.title).join('；');
    if (detail) {
      lines.push(truncateStructuredText(detail, 560));
    }
  }

  if (sortedGroups.length > 3) {
    lines.push('');
    lines.push(`其余角色：${sortedGroups.slice(3).map((item) => item.title).join('、')}`);
  }

  return lines.join('\n');
}

/**
 * 按角色构造待办分组。
 *
 * Args:
 * events: 当前运行事件数组。
 * deliveries: 当前交付数组。
 * config: 当前配置对象。
 * workflowId: 当前工作流标识。
 *
 * Returns:
 * 返回按角色分组后的待办清单。
 */
function buildRoleTodoGroups(
  events: RuntimeEvent[],
  deliveries: ChatSessionDelivery[],
  config: DevTeamStoredConfig,
  workflowId: string,
): AgentChatRoleTodoGroup[] {
  const workflow = config.workflows.find((item) => item.id === workflowId);
  const roleBuckets = new Map<string, {
    descriptor: { key: string; title: string; nodeLabel?: string };
    events: RuntimeEvent[];
    artifacts: Array<{ artifact: WorkflowArtifact; updatedAt: string; deliveryId: string }>;
  }>();

  for (const event of events) {
    if (!isRoleRelatedEvent(event)) {
      continue;
    }

    const descriptor = resolveRoleDescriptor(
      config,
      workflow,
      event.nodeId,
      readEventMetadata(event, 'roleId'),
      readEventMetadata(event, 'roleName') ?? event.nodeName,
    );
    const bucket = roleBuckets.get(descriptor.key) ?? {
      descriptor,
      events: [],
      artifacts: [],
    };
    bucket.events.push(event);
    roleBuckets.set(descriptor.key, bucket);
  }

  for (const delivery of deliveries) {
    for (const artifact of delivery.artifacts) {
      const descriptor = resolveRoleDescriptor(
        config,
        workflow,
        artifact.producerNodeId,
      );
      const bucket = roleBuckets.get(descriptor.key) ?? {
        descriptor,
        events: [],
        artifacts: [],
      };
      bucket.artifacts.push({ artifact, updatedAt: delivery.updatedAt, deliveryId: delivery.id });
      roleBuckets.set(descriptor.key, bucket);
    }
  }

  return Array.from(roleBuckets.values())
    .map((bucket) => {
      const orderedEvents = [...bucket.events].sort((left, right) =>
        left.timestamp.localeCompare(right.timestamp),
      );
      const latestEvent = orderedEvents.at(-1);
      const promptText = [...orderedEvents]
        .reverse()
        .map((event) => readEventMetadata(event, 'promptPreview') ?? '')
        .find(Boolean) ?? '';
      const outputFull = buildRoleOutputText(
        orderedEvents,
        bucket.artifacts.map((item) => item.artifact),
      );
      const todoLines = extractRoleTodoLines(
        promptText || outputFull || latestEvent?.detail || '',
        bucket.descriptor.title,
        bucket.artifacts.length,
      );
      const items = buildRoleTodoItems(
        todoLines,
        latestEvent?.type,
        outputFull || latestEvent?.detail || bucket.descriptor.title,
        bucket.artifacts.length > 0,
      );
      const latestUpdatedAt = [
        latestEvent?.timestamp,
        ...bucket.artifacts.map((item) => item.updatedAt),
      ].filter(Boolean).sort().at(-1) ?? new Date(0).toISOString();
      const statusLabel = latestEvent
        ? mapRoleStreamStatusLabel(latestEvent.type)
        : bucket.artifacts.length > 0
          ? '交付已完成'
          : '待处理';
      const statusTone = latestEvent
        ? mapRoleStreamTone(latestEvent.type)
        : bucket.artifacts.length > 0
          ? 'success'
          : 'muted';

      const fileChanges = extractRoleFileChanges(bucket.artifacts);

      return {
        id: bucket.descriptor.key,
        title: bucket.descriptor.title,
        updatedAt: latestUpdatedAt,
        updatedLabel: formatDateTimeText(latestUpdatedAt),
        statusLabel,
        statusTone,
        metaLabels: [
          bucket.descriptor.nodeLabel ? `节点：${bucket.descriptor.nodeLabel}` : '',
          bucket.events.length > 0 ? `事件：${bucket.events.length}` : '',
          bucket.artifacts.length > 0 ? `交付：${bucket.artifacts.length}` : '',
        ].filter(Boolean),
        items,
        outputLabel: latestEvent ? mapRoleStreamDetailLabel(latestEvent.type) : undefined,
        outputPreview: outputFull ? truncateStructuredText(outputFull, 2000) : undefined,
        outputFull,
        canExpandOutput: Boolean(outputFull && truncateStructuredText(outputFull, 2000) !== outputFull),
        defaultOpen: statusTone !== 'success',
        fileChanges,
      } satisfies AgentChatRoleTodoGroup;
    })
    .sort((left, right) => {
      const priorityDelta = rankRoleGroupTone(left.statusTone) - rankRoleGroupTone(right.statusTone);
      if (priorityDelta !== 0) {
        return priorityDelta;
      }

      return right.updatedAt.localeCompare(left.updatedAt);
    });
}

/**
 * 按角色构造交付物分组。
 *
 * Args:
 * deliveries: 当前交付数组。
 * config: 当前配置对象。
 * workflowId: 当前工作流标识。
 * events: 当前运行事件数组。
 *
 * Returns:
 * 返回按角色分组后的交付清单。
 */
function buildRoleDeliveryGroups(
  deliveries: ChatSessionDelivery[],
  config: DevTeamStoredConfig,
  workflowId: string,
  events: RuntimeEvent[],
): AgentChatRoleDeliveryGroup[] {
  const workflow = config.workflows.find((item) => item.id === workflowId);
  const groupMap = new Map<string, {
    id: string;
    title: string;
    updatedAt: string;
    statusLabel: string;
    statusTone: UiTone;
    metaLabels: string[];
    items: AgentChatDeliveryListItem[];
  }>();

  const eventRoleNameByNodeId = new Map<string, string>();
  for (const event of events) {
    const roleName = readEventMetadata(event, 'roleName');
    if (event.nodeId && roleName) {
      eventRoleNameByNodeId.set(event.nodeId, roleName);
    }
  }

  for (const delivery of [...deliveries].slice().reverse()) {
    for (const artifact of [...delivery.artifacts].slice().reverse()) {
      const descriptor = resolveRoleDescriptor(
        config,
        workflow,
        artifact.producerNodeId,
        undefined,
        eventRoleNameByNodeId.get(artifact.producerNodeId),
      );
      const patchTargets = extractPatchDiffTargets(artifact.content);
      const patchSummary = summarizePatchTargets(patchTargets, artifact.content);
      const fullPreview = truncateStructuredText(
        patchSummary
          ? `${patchSummary}\n\n${artifact.content || delivery.summary || '当前交付没有详细内容。'}`
          : artifact.content || delivery.summary || '当前交付没有详细内容。',
        4000,
      );
      const preview = truncateStructuredText(
        patchSummary || artifact.content || delivery.summary || '当前交付没有详细内容。',
        patchSummary ? 220 : 180,
      );
      const item: AgentChatDeliveryListItem = {
        id: `${delivery.id}-${artifact.id}`,
        deliveryId: delivery.id,
        artifactId: artifact.id,
        title: patchTargets.length > 0 ? `${artifact.type} · 补丁交付` : `${artifact.type} · ${delivery.workflowName}`,
        subtitle: artifact.producerNodeId ? `节点：${artifact.producerNodeId}` : `运行：${delivery.runId}`,
        updatedLabel: formatDateTimeText(delivery.updatedAt),
        tone: patchTargets.length > 0 ? 'warning' : mapRunTone(delivery.status),
        preview,
        fullPreview,
        canExpand: fullPreview !== preview,
        canDiff: patchTargets.length > 0,
        previewMono: looksLikePatch(artifact.content),
      };

      const group = groupMap.get(descriptor.key) ?? {
        id: descriptor.key,
        title: descriptor.title,
        updatedAt: delivery.updatedAt,
        statusLabel: mapRunStatusLabel(delivery.status),
        statusTone: mapRunTone(delivery.status),
        metaLabels: [descriptor.nodeLabel ? `节点：${descriptor.nodeLabel}` : ''].filter(Boolean),
        items: [],
      };
      group.items.push(item);
      if (delivery.updatedAt > group.updatedAt) {
        group.updatedAt = delivery.updatedAt;
      }
      group.statusLabel = mapRunStatusLabel(delivery.status);
      group.statusTone = mapRunTone(delivery.status);
      groupMap.set(descriptor.key, group);
    }
  }

  return Array.from(groupMap.values())
    .map((group) => ({
      id: group.id,
      title: group.title,
      updatedAt: group.updatedAt,
      updatedLabel: formatDateTimeText(group.updatedAt),
      statusLabel: group.statusLabel,
      statusTone: group.statusTone,
      metaLabels: [...group.metaLabels, `交付：${group.items.length} 项`],
      items: group.items,
      defaultOpen: group.statusTone !== 'success' || group.items.some((item) => item.canDiff),
    }))
    .sort((left, right) => right.updatedAt.localeCompare(left.updatedAt));
}

/**
 * 解析角色描述信息。
 *
 * Args:
 * config: 当前配置对象。
 * workflow: 当前工作流定义。
 * nodeId: 节点标识。
 * roleId: 角色标识。
 * roleName: 角色名称。
 *
 * Returns:
 * 返回角色描述对象。
 */
function resolveRoleDescriptor(
  config: DevTeamStoredConfig,
  workflow: DevTeamStoredConfig['workflows'][number] | undefined,
  nodeId?: string,
  roleId?: string,
  roleName?: string,
): { key: string; title: string; nodeLabel?: string } {
  const node = workflow?.nodes.find((item) => item.id === nodeId);
  const resolvedRoleId = roleId || node?.roleId;
  const resolvedRoleName = roleName
    || (resolvedRoleId ? config.roles.find((item) => item.id === resolvedRoleId)?.name : undefined)
    || node?.name
    || nodeId
    || '未命名角色';

  return {
    key: resolvedRoleId || nodeId || resolvedRoleName,
    title: resolvedRoleName,
    nodeLabel: node?.name,
  };
}

/**
 * 从交付工件中提取文件级变更信息。
 *
 * Args:
 * artifacts: 角色工件与交付关联数组。
 *
 * Returns:
 * 返回文件变更数组。
 */
function extractRoleFileChanges(
  artifacts: Array<{ artifact: WorkflowArtifact; updatedAt: string; deliveryId: string }>,
): AgentChatRoleFileChange[] {
  const changes: AgentChatRoleFileChange[] = [];

  for (const entry of artifacts) {
    const patchTargets = extractPatchDiffTargets(entry.artifact.content);
    if (patchTargets.length > 0) {
      for (let i = 0; i < patchTargets.length; i++) {
        changes.push({
          id: `${entry.artifact.id}-f${i}`,
          filePath: patchTargets[i].filePath,
          actionLabel: inferFileActionFromPatch(patchTargets[i].patchText),
          deliveryId: entry.deliveryId,
          artifactId: entry.artifact.id,
          canDiff: true,
        });
      }
    } else if (entry.artifact.content) {
      changes.push({
        id: entry.artifact.id,
        filePath: entry.artifact.type || '未命名交付',
        actionLabel: '交付',
        deliveryId: entry.deliveryId,
        artifactId: entry.artifact.id,
        canDiff: false,
      });
    }
  }

  return changes;
}

/**
 * 从补丁文本推断文件操作类型。
 *
 * Args:
 * patchText: 统一补丁文本。
 *
 * Returns:
 * 返回操作标签（'新增' / '修改' / '删除'）。
 */
function inferFileActionFromPatch(patchText: string): string {
  if (patchText.includes('--- /dev/null') || patchText.includes('--- a/dev/null')) {
    return '新增';
  }
  if (patchText.includes('+++ /dev/null') || patchText.includes('+++ b/dev/null')) {
    return '删除';
  }
  return '修改';
}

/**
 * 判断事件是否属于角色相关流程。
 *
 * Args:
 * event: 运行事件。
 *
 * Returns:
 * 返回是否应纳入角色分组。
 */
function isRoleRelatedEvent(event: RuntimeEvent): boolean {
  return event.type.startsWith('model-call-') || Boolean(readEventMetadata(event, 'roleName'));
}

/**
 * 从提示词或输出中提取角色待办条目。
 *
 * Args:
 * sourceText: 原始文本。
 * roleTitle: 角色标题。
 * artifactCount: 当前交付数量。
 *
 * Returns:
 * 返回待办条目数组。
 */
function extractRoleTodoLines(
  sourceText: string,
  roleTitle: string,
  artifactCount: number,
): string[] {
  const normalized = String(sourceText || '')
    .replace(/\r\n/g, '\n')
    .replace(/系统：/g, '\n系统：')
    .replace(/用户：/g, '\n用户：')
    .trim();

  const candidates = normalized
    .split(/\n+/)
    .map((item) => item.trim())
    .map((item) => item.replace(/^([0-9]+[.、)]|[-*•]|[一二三四五六七八九十]+[、.])\s*/, '').trim())
    .map((item) => item.replace(/^(系统|用户)：/, '').trim())
    .filter((item) => item.length >= 6)
    .filter((item) => /任务|输出|交付|分析|设计|修复|检查|整理|生成|编排|执行/.test(item))
    .slice(0, 4);

  if (candidates.length >= 2) {
    return Array.from(new Set(candidates));
  }

  const sentenceCandidates = normalized
    .replace(/^(系统|用户)：/gm, '')
    .split(/[。；\n]/)
    .map((item) => item.trim())
    .filter((item) => item.length >= 6 && item.length <= 64)
    .slice(0, 3);

  if (sentenceCandidates.length > 0) {
    return Array.from(new Set(sentenceCandidates));
  }

  return [
    `理解并拆解${roleTitle}的目标`,
    `执行${roleTitle}职责并生成输出`,
    artifactCount > 0 ? `沉淀 ${artifactCount} 个交付物` : '整理本角色最终结果',
  ];
}

/**
 * 构造角色待办条目。
 *
 * Args:
 * lines: 待办文本数组。
 * latestEventType: 最近事件类型。
 * activeDetail: 当前活动详情。
 * hasArtifacts: 是否已有交付物。
 *
 * Returns:
 * 返回待办条目数组。
 */
function buildRoleTodoItems(
  lines: string[],
  latestEventType: string | undefined,
  activeDetail: string,
  hasArtifacts: boolean,
): AgentChatRoleTodoItem[] {
  const normalizedLines = lines.length > 0 ? lines : ['等待角色开始执行。'];
  const activeIndex = resolveRoleTodoActiveIndex(
    latestEventType,
    normalizedLines.length,
    hasArtifacts,
  );

  return normalizedLines.map((line, index) => {
    const state = resolveRoleTodoItemState(index, activeIndex, latestEventType, hasArtifacts);
    const detailFull = index === activeIndex ? activeDetail : line;
    const detailPreview = truncateStructuredText(detailFull, index === activeIndex ? 180 : 72);
    return {
      id: `${index}-${line}`,
      title: line,
      statusLabel: state.label,
      statusTone: state.tone,
      detailPreview,
      detailFull,
      canExpand: detailFull !== detailPreview,
    } satisfies AgentChatRoleTodoItem;
  });
}

/**
 * 计算当前活动待办索引。
 *
 * Args:
 * latestEventType: 最近事件类型。
 * lineCount: 待办数量。
 * hasArtifacts: 是否已有交付物。
 *
 * Returns:
 * 返回活动索引。
 */
function resolveRoleTodoActiveIndex(
  latestEventType: string | undefined,
  lineCount: number,
  hasArtifacts: boolean,
): number {
  if (!latestEventType) {
    return hasArtifacts ? Math.max(0, lineCount - 1) : 0;
  }

  if (latestEventType === 'model-call-completed') {
    return Math.max(0, lineCount - 1);
  }

  if (latestEventType === 'model-call-failed' || latestEventType === 'model-call-delta') {
    return Math.min(1, Math.max(0, lineCount - 1));
  }

  return 0;
}

/**
 * 解析待办条目状态。
 *
 * Args:
 * index: 当前索引。
 * activeIndex: 活动索引。
 * latestEventType: 最近事件类型。
 * hasArtifacts: 是否已有交付物。
 *
 * Returns:
 * 返回状态标签与色调。
 */
function resolveRoleTodoItemState(
  index: number,
  activeIndex: number,
  latestEventType: string | undefined,
  hasArtifacts: boolean,
): { label: string; tone: UiTone } {
  if (!latestEventType && hasArtifacts) {
    return { label: '已完成', tone: 'success' };
  }

  switch (latestEventType) {
    case 'model-call-completed':
      return { label: '已完成', tone: 'success' };
    case 'model-call-failed':
      if (index < activeIndex) {
        return { label: '已完成', tone: 'success' };
      }
      if (index === activeIndex) {
        return { label: '失败', tone: 'danger' };
      }
      return { label: '待处理', tone: 'muted' };
    case 'model-call-delta':
      if (index < activeIndex) {
        return { label: '已完成', tone: 'success' };
      }
      if (index === activeIndex) {
        return { label: '执行中', tone: 'warning' };
      }
      return { label: '待处理', tone: 'muted' };
    case 'model-call-prompt':
    case 'model-call-started':
      return index === activeIndex
        ? { label: '执行中', tone: 'warning' }
        : { label: '待处理', tone: 'muted' };
    default:
      return index === activeIndex
        ? { label: '执行中', tone: 'warning' }
        : { label: '待处理', tone: 'muted' };
  }
}

/**
 * 组装角色输出文本。
 *
 * 按时间顺序累积所有 deltaText 增量片段，而非只取最后一条。
 * 若存在最终完成输出（outputPreview / detail），优先使用完成文本。
 *
 * Args:
 * events: 角色事件数组（已按时间正序排列）。
 * artifacts: 角色工件数组。
 *
 * Returns:
 * 返回拼接后的角色输出文本。
 */
function buildRoleOutputText(
  events: RuntimeEvent[],
  artifacts: WorkflowArtifact[],
): string | undefined {
  const deltaSegments: string[] = [];
  let completedOutput = '';

  for (const event of events) {
    if (event.type === 'model-call-completed' || event.type === 'model-call-failed') {
      const output = readEventMetadata(event, 'outputPreview') || event.detail || '';
      if (output) {
        completedOutput = output;
      }
      continue;
    }

    const delta = readEventMetadata(event, 'deltaText');
    if (delta) {
      deltaSegments.push(delta);
      continue;
    }

    const preview = readEventMetadata(event, 'outputPreview');
    if (preview) {
      completedOutput = preview;
    }
  }

  /* 优先使用完成输出；否则使用累积的增量片段 */
  const mainOutput = completedOutput || deltaSegments.join('');

  const sections = [
    mainOutput || undefined,
    ...artifacts.slice(-2).map((artifact) =>
      [`工件：${artifact.type}`, truncateStructuredText(artifact.content || '当前工件没有内容。', 1200)].join('\n'),
    ),
  ].filter(Boolean);

  return sections.length > 0 ? sections.join('\n\n') : undefined;
}

/**
 * 合并交付快照。
 *
 * Args:
 * deliveries: 当前交付数组。
 * record: 最新运行记录。
 *
 * Returns:
 * 返回合并后的交付数组。
 */
function upsertDeliverySnapshot(
  deliveries: ChatSessionDelivery[],
  record: WorkflowRunRecord | undefined,
): ChatSessionDelivery[] {
  if (!record) {
    return deliveries;
  }

  const nextDelivery = convertRunRecordToDelivery(record);
  const deliveryMap = new Map(deliveries.map((item) => [item.runId, item]));
  deliveryMap.set(nextDelivery.runId, nextDelivery);
  return Array.from(deliveryMap.values()).sort((left, right) =>
    left.updatedAt.localeCompare(right.updatedAt),
  );
}

/**
 * 把运行记录转成交付快照。
 *
 * Args:
 * record: 运行记录对象。
 *
 * Returns:
 * 返回交付快照。
 */
function convertRunRecordToDelivery(
  record: WorkflowRunRecord,
): ChatSessionDelivery {
  return {
    id: record.runId,
    runId: record.runId,
    workflowId: record.workflowId,
    workflowName: record.workflowName,
    goal: record.goal,
    mode: record.mode,
    status: record.status,
    createdAt: record.createdAt,
    updatedAt: record.updatedAt,
    summary: record.summary,
    waitingReason: record.waitingReason,
    artifacts: record.artifacts,
  };
}

/**
 * 从运行记录中挑选本轮会话对应的记录。
 *
 * Args:
 * runRecords: 全部运行记录数组。
 * session: 当前会话。
 * startedAt: 启动时间。
 *
 * Returns:
 * 返回命中的运行记录；若不存在则返回 undefined。
 */
function pickMatchedRunRecord(
  runRecords: WorkflowRunRecord[],
  session: ChatSessionRecord,
  startedAt: string,
): WorkflowRunRecord | undefined {
  const startMs = Date.parse(startedAt) - 60_000;
  return [...runRecords]
    .reverse()
    .find((item) => {
      const updatedAtMs = Date.parse(item.updatedAt);
      if (Number.isNaN(updatedAtMs) || updatedAtMs < startMs) {
        return false;
      }

      if (session.workflowId && item.workflowId !== session.workflowId) {
        return false;
      }

      return true;
    });
}

/**
 * 解析会话对应的运行标识。
 *
 * 优先使用已知的 lastRunId；其次从运行记录中按时间匹配；
 * 最终回退至从事件流中提取最近事件的 runId。
 *
 * Args:
 * session: 当前会话。
 * runRecords: 全部运行记录。
 * pendingStartedAt: 待完成运行的启动时间。
 * events: 当前事件流（用于回退匹配）。
 *
 * Returns:
 * 返回运行标识；若不存在则返回 undefined。
 */
function resolveSessionRunId(
  session: ChatSessionRecord,
  runRecords: WorkflowRunRecord[],
  pendingStartedAt: string | undefined,
  events: RuntimeEvent[],
): string | undefined {
  if (session.lastRunId) {
    return session.lastRunId;
  }

  if (!pendingStartedAt) {
    return undefined;
  }

  /* 优先从运行记录中匹配 */
  const fromRecord = resolvePendingRunId(runRecords, session, pendingStartedAt);
  if (fromRecord) {
    return fromRecord;
  }

  /* 运行记录尚未写入时，从事件流中回退提取最近的 runId */
  const startMs = Date.parse(pendingStartedAt) - 60_000;
  const recentEvent = [...events]
    .reverse()
    .find((item) => {
      if (!item.runId) {
        return false;
      }
      const ts = Date.parse(item.timestamp);
      return !Number.isNaN(ts) && ts >= startMs;
    });

  return recentEvent?.runId;
}

/**
 * 根据待执行时间解析最近运行标识。
 *
 * Args:
 * runRecords: 全部运行记录。
 * session: 当前会话。
 * pendingStartedAt: 启动时间。
 *
 * Returns:
 * 返回运行标识；若不存在则返回 undefined。
 */
function resolvePendingRunId(
  runRecords: WorkflowRunRecord[],
  session: ChatSessionRecord,
  pendingStartedAt: string,
): string | undefined {
  return pickMatchedRunRecord(runRecords, session, pendingStartedAt)?.runId;
}

/**
 * 构造附件预览文本。
 *
 * Args:
 * decoder: 文本解码器。
 * raw: 文件二进制内容。
 *
 * Returns:
 * 返回附件预览文本。
 */
function buildAttachmentPreview(
  decoder: TextDecoder,
  raw: Uint8Array,
): string | undefined {
  if (!raw.length) {
    return '空文件。';
  }

  if (isLikelyBinary(raw)) {
    return '检测到二进制内容，已记录文件路径但不直接展开正文。';
  }

  return truncateStructuredText(decoder.decode(raw.slice(0, 12_000)), 4000);
}

/**
 * 判断文件是否更像二进制内容。
 *
 * Args:
 * raw: 文件二进制内容。
 *
 * Returns:
 * 返回是否为二进制内容。
 */
function isLikelyBinary(raw: Uint8Array): boolean {
  const sample = raw.slice(0, 1024);
  let controlCount = 0;

  for (const value of sample) {
    if (value === 0) {
      return true;
    }

    if (value < 9 || (value > 13 && value < 32)) {
      controlCount += 1;
    }
  }

  return controlCount > Math.max(16, Math.floor(sample.length * 0.12));
}

/**
 * 格式化文件大小文本。
 *
 * Args:
 * size: 文件大小字节数。
 *
 * Returns:
 * 返回可读文件大小文本。
 */
function formatFileSize(size: number): string {
  if (size < 1024) {
    return `${size} B`;
  }

  if (size < 1024 * 1024) {
    return `${(size / 1024).toFixed(1)} KB`;
  }

  return `${(size / (1024 * 1024)).toFixed(1)} MB`;
}

/**
 * 判断附件是否为图片。
 *
 * Args:
 * filePath: 文件路径。
 *
 * Returns:
 * 返回是否属于图片附件。
 */
function isImageAttachmentPath(filePath: string): boolean {
  return /\.(png|jpe?g|gif|webp|bmp|svg)$/i.test(filePath);
}

/**
 * 映射会话状态标签。
 *
 * Args:
 * status: 会话状态。
 *
 * Returns:
 * 返回中文状态标签。
 */
function mapSessionStatusLabel(status: ChatSessionRecord['status']): string {
  switch (status) {
    case 'running':
      return '执行中';
    case 'waiting':
      return '等待继续';
    case 'completed':
      return '已完成';
    case 'failed':
      return '已失败';
    case 'idle':
    default:
      return '空闲';
  }
}

/**
 * 映射会话状态色调。
 *
 * Args:
 * status: 会话状态。
 *
 * Returns:
 * 返回色调值。
 */
function mapSessionStatusTone(status: ChatSessionRecord['status']): UiTone {
  switch (status) {
    case 'running':
      return 'success';
    case 'waiting':
      return 'warning';
    case 'failed':
      return 'danger';
    case 'completed':
      return 'muted';
    case 'idle':
    default:
      return 'muted';
  }
}

/**
 * 根据运行状态和摘要映射会话状态。
 *
 * Args:
 * status: 运行状态。
 * summary: 返回摘要文本。
 *
 * Returns:
 * 返回会话状态。
 */
function mapSessionStatus(
  status: WorkflowRunRecord['status'] | undefined,
  summary: string,
): ChatSessionRecord['status'] {
  if (status === 'waiting') {
    return 'waiting';
  }

  if (status === 'failed') {
    return 'failed';
  }

  if (status === 'completed') {
    return 'completed';
  }

  return summary.includes('等待原因：') ? 'waiting' : 'completed';
}

/**
 * 映射消息角色标题。
 *
 * Args:
 * role: 消息角色。
 *
 * Returns:
 * 返回消息标题。
 */
function mapMessageRoleTitle(role: ChatSessionMessage['role']): string {
  switch (role) {
    case 'assistant':
      return 'DevTeam';
    case 'system':
      return '系统';
    case 'user':
    default:
      return '我';
  }
}

/**
 * 映射消息角色标签。
 *
 * Args:
 * role: 消息角色。
 *
 * Returns:
 * 返回角色标签。
 */
function mapMessageRoleLabel(role: ChatSessionMessage['role']): string {
  switch (role) {
    case 'assistant':
      return '执行结果';
    case 'system':
      return '系统事件';
    case 'user':
    default:
      return '目标输入';
  }
}

/**
 * 映射消息色调。
 *
 * Args:
 * role: 消息角色。
 * status: 消息状态。
 *
 * Returns:
 * 返回消息色调。
 */
function mapMessageTone(
  role: ChatSessionMessage['role'],
  status?: string,
): UiTone {
  if (status === 'failed') {
    return 'danger';
  }

  if (status === 'waiting') {
    return 'warning';
  }

  if (role === 'assistant') {
    return 'success';
  }

  if (role === 'system') {
    return 'warning';
  }

  return 'muted';
}

/**
 * 映射运行状态标签。
 *
 * Args:
 * status: 运行状态。
 *
 * Returns:
 * 返回中文状态标签。
 */
function mapRunStatusLabel(status?: string): string {
  switch (status) {
    case 'running':
      return '执行中';
    case 'waiting':
      return '等待继续';
    case 'failed':
      return '已失败';
    case 'completed':
      return '已完成';
    case 'planned':
      return '已规划';
    case 'idle':
      return '空闲';
    default:
      return '未知状态';
  }
}

/**
 * 映射运行状态色调。
 *
 * Args:
 * status: 运行状态。
 *
 * Returns:
 * 返回色调值。
 */
function mapRunTone(status?: string): UiTone {
  switch (status) {
    case 'running':
      return 'success';
    case 'waiting':
      return 'warning';
    case 'failed':
      return 'danger';
    case 'completed':
      return 'muted';
    default:
      return 'muted';
  }
}

/**
 * 映射角色流状态标签。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回状态标签。
 */
function mapRoleStreamStatusLabel(eventType: string): string {
  switch (eventType) {
    case 'model-call-completed':
      return '输出完成';
    case 'model-call-failed':
      return '输出失败';
    case 'model-call-prompt':
      return '提示词已发送';
    case 'model-call-delta':
      return '流式输出中';
    case 'model-call-started':
    default:
      return '模型已启动';
  }
}

/**
 * 映射角色输出详情标签。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回详情标签。
 */
function mapRoleStreamDetailLabel(eventType: string): string {
  switch (eventType) {
    case 'model-call-prompt':
      return '提示词拆解';
    case 'model-call-delta':
      return '最近输出';
    case 'model-call-completed':
      return '最终输出';
    case 'model-call-failed':
      return '失败上下文';
    case 'model-call-started':
    default:
      return '当前状态';
  }
}

/**
 * 映射角色流色调。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回色调值。
 */
function mapRoleStreamTone(eventType: string): UiTone {
  switch (eventType) {
    case 'model-call-failed':
      return 'danger';
    case 'model-call-completed':
      return 'success';
    case 'model-call-delta':
    case 'model-call-started':
    case 'model-call-prompt':
    default:
      return 'warning';
  }
}

/**
 * 计算角色分组的展示优先级。
 *
 * Args:
 * tone: 分组色调。
 *
 * Returns:
 * 返回用于排序的优先级，越小越靠前。
 */
function rankRoleGroupTone(tone: UiTone): number {
  switch (tone) {
    case 'danger':
      return 0;
    case 'warning':
      return 1;
    case 'muted':
      return 2;
    case 'success':
    default:
      return 3;
  }
}

/**
 * 读取事件元数据。
 *
 * Args:
 * event: 事件对象。
 * key: 元数据键名。
 *
 * Returns:
 * 返回元数据字符串；若不存在则返回 undefined。
 */
function readEventMetadata(
  event: RuntimeEvent | undefined,
  key: string,
): string | undefined {
  const value = event?.metadata?.[key];
  return typeof value === 'string' && value.trim() ? value.trim() : undefined;
}

/**
 * 格式化日期时间文本。
 *
 * Args:
 * value: ISO 时间字符串。
 *
 * Returns:
 * 返回可读文本。
 */
function formatDateTimeText(value?: string): string {
  if (!value) {
    return '未知时间';
  }

  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value;
  }

  return `${date.getMonth() + 1}-${String(date.getDate()).padStart(2, '0')} ${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`;
}

/**
 * 格式化相对时间文本。
 *
 * Args:
 * value: ISO 时间字符串。
 *
 * Returns:
 * 返回相对时间文本。
 */
function formatRelativeTimeText(value?: string): string {
  if (!value) {
    return '未知时间';
  }

  const date = new Date(value);
  const timestamp = date.getTime();
  if (Number.isNaN(timestamp)) {
    return value;
  }

  const deltaMs = Date.now() - timestamp;
  if (deltaMs < 60_000) {
    return '刚刚';
  }

  if (deltaMs < 3_600_000) {
    return `${Math.floor(deltaMs / 60_000)} 分钟前`;
  }

  if (deltaMs < 86_400_000) {
    return `${Math.floor(deltaMs / 3_600_000)} 小时前`;
  }

  if (deltaMs < 604_800_000) {
    return `${Math.floor(deltaMs / 86_400_000)} 天前`;
  }

  return formatDateTimeText(value);
}

/**
 * 格式化简短时钟文本。
 *
 * Args:
 * value: ISO 时间字符串。
 *
 * Returns:
 * 返回时钟文本。
 */
function formatClock(value: string): string {
  const date = new Date(value);
  return `${String(date.getHours()).padStart(2, '0')}:${String(date.getMinutes()).padStart(2, '0')}`;
}

/**
 * 截断结构化文本。
 *
 * Args:
 * value: 原始文本。
 * limit: 最大长度。
 *
 * Returns:
 * 返回截断后的文本。
 */
function truncateStructuredText(value: string, limit: number): string {
  const normalized = String(value || '').trim();
  if (normalized.length <= limit) {
    return normalized;
  }

  return `${normalized.slice(0, Math.max(0, limit - 24))}\n\n……已折叠后续内容`; 
}

/**
 * 缩短标识文本。
 *
 * Args:
 * value: 原始标识。
 *
 * Returns:
 * 返回缩短后的文本。
 */
function shortId(value: string): string {
  return value.length <= 12 ? value : `${value.slice(0, 6)}…${value.slice(-4)}`;
}

/**
 * 判断文本是否更像补丁内容。
 *
 * Args:
 * value: 原始文本。
 *
 * Returns:
 * 返回是否像补丁文本。
 */
function looksLikePatch(value?: string): boolean {
  const text = value || '';
  return text.includes('*** Begin Patch') || text.includes('@@') || text.includes('diff --git');
}

/**
 * 从统一补丁内容中提取可打开 diff 的文件目标。
 *
 * Args:
 * content: 工件正文。
 *
 * Returns:
 * 返回补丁目标数组。
 */
function extractPatchDiffTargets(
  content: string,
): PatchDiffTarget[] {
  if (!looksLikePatch(content)) {
    return [];
  }

  try {
    return parsePatch(content)
      .map((filePatch) => {
        const filePath = normalizePatchFilePath(filePatch.newFileName)
          ?? normalizePatchFilePath(filePatch.oldFileName);
        if (!filePath) {
          return undefined;
        }

        const hunkText = filePatch.hunks.map((hunk) => [
          `@@ -${hunk.oldStart},${hunk.oldLines} +${hunk.newStart},${hunk.newLines} @@`,
          ...hunk.lines,
        ].join('\n')).join('\n');

        return {
          filePath,
          patchText: [
            `--- ${filePatch.oldFileName ?? `/dev/null`}`,
            `+++ ${filePatch.newFileName ?? `/dev/null`}`,
            hunkText,
          ].filter(Boolean).join('\n'),
        } satisfies PatchDiffTarget;
      })
      .filter((item): item is PatchDiffTarget => Boolean(item));
  } catch {
    return [];
  }
}

/**
 * 汇总补丁目标信息。
 *
 * Args:
 * targets: 补丁目标数组。
 * rawPatch: 原始补丁文本。
 *
 * Returns:
 * 返回用于列表展示的摘要文本。
 */
function summarizePatchTargets(
  targets: PatchDiffTarget[],
  rawPatch: string,
): string | undefined {
  if (!targets.length) {
    return undefined;
  }

  let addedLineCount = 0;
  let removedLineCount = 0;
  try {
    for (const filePatch of parsePatch(rawPatch)) {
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
  } catch {
    return `涉及文件：${targets.map((item) => item.filePath).join('、')}`;
  }

  const visiblePaths = targets.slice(0, 3).map((item) => item.filePath);
  const extraCount = targets.length - visiblePaths.length;
  const fileSummary = `涉及文件：${visiblePaths.join('、')}${extraCount > 0 ? ` 等 ${targets.length} 个文件` : ''}`;
  return `${fileSummary}\n新增 ${addedLineCount} 行，删除 ${removedLineCount} 行。`;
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
function normalizePatchFilePath(
  rawPath?: string,
): string | undefined {
  if (!rawPath || rawPath === '/dev/null') {
    return undefined;
  }

  return rawPath.replace(/^a\//, '').replace(/^b\//, '');
}