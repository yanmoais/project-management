import * as vscode from 'vscode';
import { ConfigManager } from './config/configManager.js';
import { DevTeamMcpProvider, mapMcpProviderPhaseLabel } from './mcp/mcpProvider.js';
import { DevTeamToolBridgeClient } from './mcp/toolBridgeClient.js';
import { ModelCatalogService } from './services/modelCatalogService.js';
import { RuntimeLogService } from './runtime/runtimeLogService.js';
import { AgentChatViewProvider } from './ui/agentChatViewProvider.js';
import { ConfigPanel } from './ui/configPanel.js';
import { RuntimeLogViewProvider } from './ui/runtimeLogViewProvider.js';
import {
  getExecutionModeLabel,
  normalizeExecutionMode,
  type ExecutionMode,
} from './config/types.js';

/**
 * 构造环境诊断文本。
 *
 * Args:
 * configManager: 配置管理器。
 * runtimeLogService: 运行日志服务。
 * mcpProvider: MCP 提供器。
 *
 * Returns:
 * 返回格式化后的诊断文本。
 */
async function buildDiagnosticsText(
  configManager: ConfigManager,
  runtimeLogService: RuntimeLogService,
  mcpProvider: DevTeamMcpProvider,
  runRecordFilePath: string,
): Promise<string> {
  const config = await configManager.loadConfig();
  const mcpStatus = mcpProvider.getStatus();
  const defaultWorkflow = config.workflows.find(
    (item) => item.id === config.settings.defaultWorkflowId,
  );

  return [
    '开发团队智能体环境诊断',
    `VS Code 版本：${vscode.version}`,
    `工作区受信任：${vscode.workspace.isTrusted ? '是' : '否'}`,
    `配置文件：${configManager.getConfigFilePath()}`,
    `运行日志：${runtimeLogService.getLogFilePath()}`,
    `运行记录：${runRecordFilePath}`,
    `Agent 工具接入：${mcpStatus.enabled ? '已启用' : '已关闭'}`,
    `MCP 注册能力：${mcpStatus.available ? '可用' : '不可用'}`,
    `MCP 阶段：${mapMcpProviderPhaseLabel(mcpStatus.phase)}`,
    `MCP 说明：${mcpStatus.message}`,
    `连接数量：${config.providers.length}`,
    `角色数量：${config.roles.length}`,
    `工作流数量：${config.workflows.length}`,
    `默认工作流：${defaultWorkflow?.name ?? '未配置'}`,
    `默认执行模式：${getExecutionModeLabel(config.settings.executionMode)}（${config.settings.executionMode}）`,
  ].join('\n');
}

/**
 * 询问用户本次工作流运行目标。
 *
 * Args:
 * workflowName: 默认工作流名称。
 *
 * Returns:
 * 返回输入后的目标文本；若取消则返回 undefined。
 */
async function promptWorkflowGoal(
  workflowName: string,
): Promise<string | undefined> {
  const value = await vscode.window.showInputBox({
    title: '运行默认工作流',
    prompt: `当前默认工作流：${workflowName}`,
    placeHolder: '例如：验证当前扩展的运行日志面板与执行可视化链路。',
    ignoreFocusOut: true,
    validateInput: (input) =>
      input.trim() ? undefined : '请输入本次运行的目标。',
  });

  return value?.trim() || undefined;
}

/**
 * 询问用户本次工作流执行模式。
 *
 * Args:
 * initialMode: 当前默认执行模式。
 *
 * Returns:
 * 返回选中的执行模式；若取消则返回 undefined。
 */
async function promptExecutionMode(
  initialMode?: string,
): Promise<ExecutionMode | undefined> {
  const defaultMode = normalizeExecutionMode(initialMode);
  const options: Array<{
    label: string;
    description: string;
    detail: string;
    value: ExecutionMode;
  }> = [
    {
      label: '审批模式',
      description: '命令节点前暂停，适合人工确认。',
      detail: '默认更稳妥，命令前会等待继续。',
      value: 'approval',
    },
    {
      label: '自动模式',
      description: '持续推进流程，命令节点遵循审批开关。',
      detail: '适合常规自动化验证。',
      value: 'auto',
    },
    {
      label: '全自动模式',
      description: '尽量连续执行，优先跑通全链路。',
      detail: '适合快速自检，不再保留命令审批停顿。',
      value: 'autopilot',
    },
  ];

  const picked = await vscode.window.showQuickPick(
    options.map((item) => ({
      label: item.label,
      description: item.description,
      detail: item.detail,
      value: item.value,
      picked: item.value === defaultMode,
    })),
    {
      title: '选择本次执行模式',
      placeHolder: `当前默认模式：${getExecutionModeLabel(defaultMode)}。`,
      ignoreFocusOut: true,
    },
  );

  return picked?.value;
}

/**
 * 扩展激活入口。
 *
 * Args:
 * context: 扩展上下文。
 *
 * Returns:
 * 返回激活完成后的 Promise。
 */
export async function activate(
  context: vscode.ExtensionContext,
): Promise<void> {
  const outputChannel = vscode.window.createOutputChannel('开发团队智能体');
  context.subscriptions.push(outputChannel);
  outputChannel.appendLine('[扩展] 开始激活开发团队智能体。');

  try {
  const configManager = new ConfigManager(context);
  const runtimeLogService = new RuntimeLogService(context);
  outputChannel.appendLine('[扩展] 正在初始化配置与运行日志。');
  const [createdDefaultConfig] = await Promise.all([
    configManager.initialize(),
    runtimeLogService.initialize(),
  ]);
  const runRecordFilePath = vscode.Uri.joinPath(
    context.globalStorageUri,
    'workflow-runs.json',
  ).fsPath;
  const chatSessionFilePath = vscode.Uri.joinPath(
    context.globalStorageUri,
    'chat-sessions.json',
  ).fsPath;

  context.subscriptions.push(runtimeLogService);
  await runtimeLogService.appendHostEvent({
    scope: 'extension',
    type: 'extension-activated',
    level: 'info',
    title: '扩展已激活',
    detail: '开发团队智能体已完成宿主侧初始化。',
  });
  outputChannel.appendLine('[扩展] 开发团队智能体已激活。');

  const modelCatalogService = new ModelCatalogService();
  const mcpProvider = new DevTeamMcpProvider(
    context,
    configManager,
    runtimeLogService,
    outputChannel,
    runRecordFilePath,
  );
  const toolBridgeClient = new DevTeamToolBridgeClient(
    context,
    configManager,
    runtimeLogService,
    runRecordFilePath,
  );
  const requestDefaultWorkflowRun = async (): Promise<string> => {
    const config = await configManager.loadConfig();
    const defaultWorkflow = config.workflows.find(
      (item) => item.id === config.settings.defaultWorkflowId,
    ) ?? config.workflows.find((item) => item.enabled !== false);

    if (!defaultWorkflow) {
      throw new Error('未找到可执行的默认工作流，请先在配置中心配置并启用工作流。');
    }

    const goal = await promptWorkflowGoal(defaultWorkflow.name);
    if (!goal) {
      return '已取消运行默认工作流。';
    }

    const mode = await promptExecutionMode(config.settings.executionMode);
    if (!mode) {
      return '已取消运行默认工作流。';
    }

    const summary = await toolBridgeClient.runWorkflow(
      goal,
      defaultWorkflow.id,
      mode,
    );
    outputChannel.appendLine(
      `[工作流] 已从宿主侧触发默认工作流：${defaultWorkflow.id}`,
    );
    await runtimeLogService.appendHostEvent({
      scope: 'extension',
      type: 'workflow-run-requested',
      level: 'info',
      title: '已触发默认工作流',
      detail:
        `工作流：${defaultWorkflow.name}\n` +
        `目标：${goal}\n` +
        `执行模式：${getExecutionModeLabel(mode)}（${mode}）`,
      metadata: {
        workflowId: defaultWorkflow.id,
        mode,
      },
    });
    return summary;
  };
  const runtimeLogViewProvider = new RuntimeLogViewProvider(
    runtimeLogService,
    () => mcpProvider.getStatus(),
  );
  const agentChatViewProvider = new AgentChatViewProvider(
    context,
    configManager,
    runtimeLogService,
    runRecordFilePath,
    chatSessionFilePath,
    toolBridgeClient,
  );
  const panel = new ConfigPanel(
    context,
    configManager,
    modelCatalogService,
    () => {
      mcpProvider.notifyDefinitionsChanged();
      void agentChatViewProvider.refresh();
      void runtimeLogViewProvider.refresh();
    },
  );

  context.subscriptions.push(
    mcpProvider,
    runtimeLogViewProvider,
    agentChatViewProvider,
    vscode.window.registerWebviewViewProvider(
      AgentChatViewProvider.viewType,
      agentChatViewProvider,
      {
        webviewOptions: {
          retainContextWhenHidden: true,
        },
      },
    ),
    vscode.window.registerWebviewViewProvider(
      RuntimeLogViewProvider.viewType,
      runtimeLogViewProvider,
      {
        webviewOptions: {
          retainContextWhenHidden: true,
        },
      },
    ),
    vscode.workspace.onDidChangeConfiguration((event) => {
      if (!event.affectsConfiguration('devTeam.enableAgentTools')) {
        return;
      }

      mcpProvider.syncRegistration();
      if (mcpProvider.isEnabled() && mcpProvider.getStatus().available) {
        mcpProvider.notifyDefinitionsChanged();
      }
      void agentChatViewProvider.refresh();
      void runtimeLogViewProvider.refresh();
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.toggleAgentTools', async () => {
      const currentEnabled = mcpProvider.isEnabled();
      await vscode.workspace
        .getConfiguration('devTeam')
        .update(
          'enableAgentTools',
          !currentEnabled,
          vscode.ConfigurationTarget.Global,
        );

      const nextMessage = !currentEnabled
        ? '已启用 Agent 工具接入，扩展会主动请求 Copilot 刷新 MCP 定义；后续是否实际调用，取决于 Copilot 是否完成发现与解析。'
        : '已关闭 Agent 工具接入，Copilot Agent 不会再自动发现本插件工具。';
      outputChannel.appendLine(`[MCP] ${nextMessage}`);
      await runtimeLogService.appendHostEvent({
        scope: 'extension',
        type: !currentEnabled ? 'mcp-enabled' : 'mcp-disabled',
        level: 'info',
        title: !currentEnabled ? 'Agent 工具接入已启用' : 'Agent 工具接入已关闭',
        detail: nextMessage,
      });
      void vscode.window.showInformationMessage(nextMessage);
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.openConfig', async () => {
      outputChannel.appendLine('[命令] 打开配置中心。');
      await panel.open();
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.runDefaultWorkflow', async () => {
      outputChannel.appendLine('[命令] 运行默认工作流。');
      const summary = await requestDefaultWorkflowRun();
      if (summary === '已取消运行默认工作流。') {
        return;
      }

      await vscode.commands.executeCommand('workbench.view.extension.devTeamSidebar');
      void runtimeLogViewProvider.refresh();
      void vscode.window.showInformationMessage(
        summary.replace(/\s+/g, ' ').slice(0, 120),
      );
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.openRuntimeLogs', async () => {
      outputChannel.appendLine('[命令] 打开运行日志视图。');
      await vscode.commands.executeCommand('workbench.view.extension.devTeamSidebar');
      try {
        await vscode.commands.executeCommand(
          `${RuntimeLogViewProvider.viewType}.focus`,
        );
      } catch {
        outputChannel.appendLine('[命令] 运行日志视图焦点命令不可用，已退回侧栏打开方式。');
      }
      await runtimeLogViewProvider.refresh();
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.openAgentChat', async () => {
      outputChannel.appendLine('[命令] 打开 Agent 会话视图。');
      await vscode.commands.executeCommand('workbench.view.extension.devTeamSidebar');
      try {
        await vscode.commands.executeCommand(`${AgentChatViewProvider.viewType}.focus`);
      } catch {
        outputChannel.appendLine('[命令] Agent 会话视图焦点命令不可用，已退回侧栏打开方式。');
      }
      await agentChatViewProvider.refresh();
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.testConnections', async () => {
      outputChannel.appendLine('[命令] 测试全部连接。');
      const summary = await panel.testAllConnections();
      await runtimeLogService.appendHostEvent({
        scope: 'extension',
        type: 'connection-test-finished',
        level: 'info',
        title: '连接测试已完成',
        detail: summary,
      });
      void vscode.window.showInformationMessage('连接测试已完成，请查看配置面板输出。');
      await panel.open();
      void vscode.window.showInformationMessage(summary);
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.discoverModels', async () => {
      outputChannel.appendLine('[命令] 刷新模型目录。');
      const summary = await panel.discoverAllModels();
      await runtimeLogService.appendHostEvent({
        scope: 'extension',
        type: 'model-discovery-finished',
        level: 'info',
        title: '模型目录刷新已完成',
        detail: summary,
      });
      void vscode.window.showInformationMessage('模型目录刷新已完成，请查看配置面板输出。');
      await panel.open();
      void vscode.window.showInformationMessage(summary);
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.showDiagnostics', async () => {
      const diagnostics = await buildDiagnosticsText(
        configManager,
        runtimeLogService,
        mcpProvider,
        runRecordFilePath,
      );
      outputChannel.clear();
      outputChannel.appendLine(diagnostics);
      outputChannel.show(true);
      await runtimeLogService.appendHostEvent({
        scope: 'extension',
        type: 'diagnostics-opened',
        level: 'info',
        title: '环境诊断已打开',
        detail: diagnostics,
      });
    }),
  );

  context.subscriptions.push(
    vscode.commands.registerCommand('devTeam.clearRuntimeLogs', async () => {
      await runtimeLogService.clear();
      outputChannel.appendLine('[日志] 已清空运行日志。');
      void vscode.window.showInformationMessage('运行日志已清空，历史会话与归档交付已保留。');
      void agentChatViewProvider.refresh();
      void runtimeLogViewProvider.refresh();
    }),
  );

  const statusBar = vscode.window.createStatusBarItem(
    vscode.StatusBarAlignment.Right,
    100,
  );
  statusBar.text = '$(hubot) 开发团队';
  statusBar.tooltip = '打开开发团队智能体配置中心';
  statusBar.command = 'devTeam.openConfig';
  statusBar.show();
  context.subscriptions.push(statusBar);

  mcpProvider.syncRegistration();
  if (mcpProvider.isEnabled() && mcpProvider.getStatus().available) {
    mcpProvider.notifyDefinitionsChanged();
  }
  void agentChatViewProvider.refresh();
  void runtimeLogViewProvider.refresh();

  if (createdDefaultConfig || !context.globalState.get('devTeam.firstRunGuided')) {
    void (async () => {
      const choice = await vscode.window.showInformationMessage(
        '开发团队智能体已初始化，是否现在打开配置中心完成模型连接和角色编排？',
        '打开配置中心',
        '稍后处理',
      );
      await context.globalState.update('devTeam.firstRunGuided', true);

      if (choice === '打开配置中心') {
        await panel.open();
      }
    })();
  }
  } catch (error) {
    const message = error instanceof Error ? error.message : '未知错误。';
    outputChannel.appendLine(`[扩展] 激活失败：${message}`);
    if (error instanceof Error && error.stack) {
      outputChannel.appendLine(error.stack);
    }
    outputChannel.show(true);
    void vscode.window.showErrorMessage(`开发团队智能体激活失败：${message}`);
    throw error;
  }
}

/**
 * 扩展停用入口。
 *
 * Returns:
 * 无返回值。
 */
export function deactivate(): void {}