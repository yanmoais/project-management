import * as vscode from 'vscode';
import { ConfigManager } from '../config/configManager.js';
import { RuntimeLogService } from '../runtime/runtimeLogService.js';
import { EXTENSION_VERSION, MCP_SERVER_VERSION } from '../version.js';

type McpStdioServerDefinitionConstructor = new (...args: unknown[]) => unknown;

/**
 * MCP 生命周期阶段定义。
 */
export type McpProviderPhase =
  | 'disabled'
  | 'api-unavailable'
  | 'registered'
  | 'definitions-refresh-requested'
  | 'definitions-provided'
  | 'definition-resolved';

/**
 * MCP 提供器状态定义。
 */
export interface McpProviderStatus {
  enabled: boolean;
  available: boolean;
  phase: McpProviderPhase;
  message: string;
}

/**
 * 将 MCP 生命周期阶段映射为中文标签。
 *
 * Args:
 * phase: 生命周期阶段。
 *
 * Returns:
 * 返回对应的中文说明。
 */
export function mapMcpProviderPhaseLabel(phase: McpProviderPhase): string {
  switch (phase) {
    case 'disabled':
      return '未开启';
    case 'api-unavailable':
      return '动态注册不可用';
    case 'registered':
      return '已注册，等待发现';
    case 'definitions-refresh-requested':
      return '已请求刷新，等待发现';
    case 'definitions-provided':
      return '已被发现，等待解析';
    case 'definition-resolved':
      return '已解析，可调用';
    default:
      return '状态未知';
  }
}

/**
 * MCP 动态注册提供器。
 *
 * 负责把插件内置的 MCP Server 动态提供给 Copilot Agent。
 */
export class DevTeamMcpProvider {
  private readonly definitionsChangedEmitter = new vscode.EventEmitter<void>();
  private providerDisposable: vscode.Disposable | undefined;
  private status: McpProviderStatus = {
    enabled: false,
    available: false,
    phase: 'disabled',
    message: 'Agent 工具接入默认关闭，启用后才会向 Copilot 暴露工作流工具。',
  };

  /**
   * 初始化 MCP 提供器。
   *
   * Args:
   * context: 扩展上下文。
   * configManager: 配置管理器。
   */
  constructor(
    private readonly context: vscode.ExtensionContext,
    private readonly configManager: ConfigManager,
    private readonly runtimeLogService: RuntimeLogService,
    private readonly outputChannel: vscode.OutputChannel,
    private readonly runRecordFilePath: string,
  ) {}

  /**
   * 获取当前 MCP 提供器状态。
   *
   * Returns:
   * 返回状态快照。
   */
  getStatus(): McpProviderStatus {
    return { ...this.status };
  }

  /**
   * 判断当前是否启用了 Agent 工具接入。
   *
   * Returns:
   * 返回是否启用。
   */
  isEnabled(): boolean {
    return vscode.workspace
      .getConfiguration('devTeam')
      .get<boolean>('enableAgentTools', false);
  }

  /**
   * 同步动态 MCP 服务注册状态。
   *
   * Returns:
   * 无返回值。
   */
  syncRegistration(): void {
    const lmApi = (vscode as unknown as {
      lm?: {
        registerMcpServerDefinitionProvider?: (
          id: string,
          provider: {
            onDidChangeMcpServerDefinitions?: vscode.Event<void>;
            provideMcpServerDefinitions: () => Promise<unknown[]>;
            resolveMcpServerDefinition?: (server: unknown) => Promise<unknown>;
          },
        ) => vscode.Disposable;
      };
    }).lm;

    const McpStdioServerDefinition = (vscode as unknown as {
      McpStdioServerDefinition?: McpStdioServerDefinitionConstructor;
    }).McpStdioServerDefinition;

    if (!this.isEnabled()) {
      this.providerDisposable?.dispose();
      this.providerDisposable = undefined;
      this.status = {
        enabled: false,
        available: false,
        phase: 'disabled',
        message: 'Agent 工具接入已关闭，Copilot 对话不会自动发现本插件的 MCP 工具。',
      };
      this.outputChannel.appendLine(`[MCP] ${this.status.message}`);
      void this.runtimeLogService.appendHostEvent({
        scope: 'extension',
        type: 'mcp-disabled',
        level: 'info',
        title: 'Agent 工具接入已关闭',
        detail: this.status.message,
      });
      return;
    }

    if (!lmApi?.registerMcpServerDefinitionProvider || !McpStdioServerDefinition) {
      this.providerDisposable?.dispose();
      this.providerDisposable = undefined;
      this.status = {
        enabled: true,
        available: false,
        phase: 'api-unavailable',
        message:
          '当前 VS Code 或 Copilot Chat 未暴露动态 MCP 注册 API，MCP 编排功能不可用。',
      };
      this.outputChannel.appendLine(`[MCP] ${this.status.message}`);
      void this.runtimeLogService.appendHostEvent({
        scope: 'extension',
        type: 'mcp-unavailable',
        level: 'warning',
        title: '动态 MCP 注册不可用',
        detail: this.status.message,
      });
      void vscode.window.showWarningMessage(
        '当前 VS Code 版本未暴露动态 MCP 注册 API，插件已加载，但 Copilot 编排工具暂不可用。',
      );
      return;
    }

    if (this.providerDisposable) {
      if (['disabled', 'api-unavailable'].includes(this.status.phase)) {
        this.status = {
          enabled: true,
          available: true,
          phase: 'registered',
          message: '动态 MCP 定义提供器已注册，等待 Copilot 发现该服务。',
        };
      }
      return;
    }

    this.status = {
      enabled: true,
      available: true,
      phase: 'registered',
      message: '动态 MCP 定义提供器已注册，等待 Copilot 发现该服务。',
    };
    this.outputChannel.appendLine(`[MCP] ${this.status.message}`);
    void this.runtimeLogService.appendHostEvent({
      scope: 'extension',
      type: 'mcp-ready',
      level: 'info',
      title: '动态 MCP 注册已完成',
      detail: this.status.message,
    });

    this.providerDisposable = lmApi.registerMcpServerDefinitionProvider(
      'devteam.agent.servers',
      {
        onDidChangeMcpServerDefinitions: this.definitionsChangedEmitter.event,
        provideMcpServerDefinitions: async () => {
          const serverScript = vscode.Uri.joinPath(
            this.context.extensionUri,
            'dist',
            'mcp',
            'serverMain.js',
          );

          this.status = {
            enabled: true,
            available: true,
            phase: 'definitions-provided',
            message: 'Copilot 已拉取 MCP 服务定义，等待解析运行时配置。',
          };
          this.outputChannel.appendLine('[MCP] Copilot 已调用 provideMcpServerDefinitions。');
          void this.runtimeLogService.appendHostEvent({
            scope: 'extension',
            type: 'mcp-definitions-requested',
            level: 'info',
            title: 'Copilot 已拉取 MCP 定义',
            detail: this.status.message,
          });

          return [
            this.createStdioServerDefinition(
              serverScript,
              McpStdioServerDefinition,
            ),
          ];
        },
        resolveMcpServerDefinition: async (server: unknown) => {
          const payload = await this.configManager.buildRuntimePayload();
          const workspaceFolders = vscode.workspace.workspaceFolders?.map(
            (item) => item.uri.fsPath,
          ) ?? [];
          const encoded = Buffer.from(
            JSON.stringify({
              ...payload,
              workspaceFolders,
              isWorkspaceTrusted: vscode.workspace.isTrusted,
            }),
            'utf8',
          ).toString('base64');

          const mutableServer = server as { env?: Record<string, string> };
          mutableServer.env = {
            ...(mutableServer.env ?? {}),
            DEVTEAM_RUNTIME_CONFIG_B64: encoded,
          };

          this.status = {
            enabled: true,
            available: true,
            phase: 'definition-resolved',
            message: 'Copilot 已解析 MCP 服务定义，运行时配置已注入，可开始调用工具。',
          };
          this.outputChannel.appendLine('[MCP] Copilot 已调用 resolveMcpServerDefinition。');
          void this.runtimeLogService.appendHostEvent({
            scope: 'extension',
            type: 'mcp-definition-resolved',
            level: 'success',
            title: 'Copilot 已解析 MCP 定义',
            detail: this.status.message,
          });
          return mutableServer;
        },
      },
    );
  }

  /**
   * 通知 VS Code 重新拉取 MCP 定义。
   *
   * Returns:
   * 无返回值。
   */
  notifyDefinitionsChanged(): void {
    if (!this.isEnabled()) {
      this.status = {
        enabled: false,
        available: false,
        phase: 'disabled',
        message: 'Agent 工具接入已关闭，跳过 MCP 定义刷新。',
      };
      return;
    }

    if (!this.providerDisposable) {
      this.syncRegistration();
    }

    if (!this.providerDisposable || !this.status.available) {
      return;
    }

    this.status = {
      enabled: true,
      available: true,
      phase: 'definitions-refresh-requested',
      message: '已通知 VS Code 刷新动态 MCP 定义，等待 Copilot 重新发现服务。',
    };
    this.outputChannel.appendLine('[MCP] 已通知 VS Code 刷新动态 MCP 定义。');
    void this.runtimeLogService.appendHostEvent({
      scope: 'extension',
      type: 'mcp-refresh-requested',
      level: 'info',
      title: '已请求刷新 MCP 定义',
      detail: this.status.message,
    });
    this.definitionsChangedEmitter.fire();
  }

  /**
   * 构造标准输入输出模式的 MCP 服务定义。
   *
   * Args:
   * serverScript: MCP 服务入口脚本。
   * McpStdioServerDefinition: VS Code 暴露的标准输入输出服务定义构造器。
   *
   * Returns:
   * 返回构造完成后的服务定义对象。
   */
  private createStdioServerDefinition(
    serverScript: vscode.Uri,
    McpStdioServerDefinition: McpStdioServerDefinitionConstructor,
  ): unknown {
    const env = {
      DEVTEAM_EXTENSION_VERSION: EXTENSION_VERSION,
      DEVTEAM_RUNTIME_LOG_FILE: this.runtimeLogService.getLogFilePath(),
      DEVTEAM_RUN_RECORD_FILE: this.runRecordFilePath,
    };

    try {
      return new McpStdioServerDefinition(
        'DevTeam Orchestrator',
        process.execPath,
        [serverScript.fsPath],
        env,
        MCP_SERVER_VERSION,
      );
    } catch (error) {
      const message = error instanceof Error ? error.message : '未知错误';
      this.outputChannel.appendLine(
        `[MCP] 位置参数构造服务定义失败，已回退对象参数形式：${message}`,
      );
      return new McpStdioServerDefinition({
        label: 'DevTeam Orchestrator',
        command: process.execPath,
        args: [serverScript.fsPath],
        cwd: this.context.extensionUri.fsPath,
        env,
        version: MCP_SERVER_VERSION,
      });
    }
  }

  /**
   * 释放 MCP 提供器资源。
   *
   * Returns:
   * 无返回值。
   */
  dispose(): void {
    this.providerDisposable?.dispose();
    this.providerDisposable = undefined;
    this.definitionsChangedEmitter.dispose();
  }
}