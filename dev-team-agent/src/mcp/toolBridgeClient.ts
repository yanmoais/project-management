import { execFile } from 'node:child_process';
import { promisify } from 'node:util';
import * as vscode from 'vscode';
import { ConfigManager } from '../config/configManager.js';
import type { ExecutionMode } from '../config/types.js';
import { RuntimeLogService } from '../runtime/runtimeLogService.js';
import { DEVTEAM_MCP_TOOL_NAMES } from './toolNames.js';

const execFileAsync = promisify(execFile);

/**
 * MCP 工具桥接客户端。
 *
 * 负责在宿主侧按需启动内置 MCP 服务，并直接调用指定工具。
 */
export class DevTeamToolBridgeClient {
  /**
   * 初始化桥接客户端。
   *
   * Args:
   * context: 扩展上下文。
   * configManager: 配置管理器。
   * runtimeLogService: 运行日志服务。
   * runRecordFilePath: 运行记录文件路径。
   */
  constructor(
    private readonly context: vscode.ExtensionContext,
    private readonly configManager: ConfigManager,
    private readonly runtimeLogService: RuntimeLogService,
    private readonly runRecordFilePath: string,
  ) {}

  /**
   * 运行默认工作流。
   *
   * Args:
   * goal: 本次运行目标。
   * workflowId: 可选工作流标识。
   * mode: 可选执行模式。
   *
   * Returns:
   * 返回工具文本结果。
   */
  async runWorkflow(
    goal: string,
    workflowId?: string,
    mode?: ExecutionMode,
  ): Promise<string> {
    return this.callTool(DEVTEAM_MCP_TOOL_NAMES.runWorkflow, {
      goal: goal.trim(),
      workflowId,
      mode,
    });
  }

  /**
   * 继续执行等待人工确认的工作流。
   *
   * Args:
   * runId: 运行标识。
   * instruction: 可选人工补充说明。
   *
   * Returns:
   * 返回工具文本结果。
   */
  async resumeWorkflow(runId: string, instruction?: string): Promise<string> {
    return this.callTool(DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow, {
      runId,
      instruction: instruction?.trim() || undefined,
    });
  }

  /**
   * 调用单个 MCP 工具。
   *
   * Args:
   * name: 工具名称。
   * args: 工具参数。
   *
   * Returns:
   * 返回工具文本结果。
   */
  async callTool(
    name: string,
    args: Record<string, unknown>,
  ): Promise<string> {
    if (name === DEVTEAM_MCP_TOOL_NAMES.runWorkflow) {
      const goal = typeof args.goal === 'string' ? args.goal.trim() : '';
      if (!goal) {
        throw new Error('缺少运行目标，无法执行工作流。');
      }

      const workflowId =
        typeof args.workflowId === 'string' && args.workflowId.trim()
          ? args.workflowId.trim()
          : undefined;
      const mode =
        typeof args.mode === 'string' && args.mode.trim()
          ? args.mode.trim()
          : undefined;
      const encodedRequest = Buffer.from(
        JSON.stringify({
          goal,
          workflowId,
          mode,
        }),
        'utf8',
      ).toString('base64');

      return this.executeServerCommand(
        ['--run-workflow', encodedRequest],
        '工作流已开始执行。',
      );
    }

    if (name === DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow) {
      const runId = typeof args.runId === 'string' ? args.runId.trim() : '';
      if (!runId) {
        throw new Error('缺少运行 ID，无法继续执行工作流。');
      }

      const instruction =
        typeof args.instruction === 'string' && args.instruction.trim()
          ? args.instruction.trim()
          : undefined;
      const commandArgs = ['--resume-workflow', runId];

      if (instruction) {
        commandArgs.push(Buffer.from(instruction, 'utf8').toString('base64'));
      }

      return this.executeServerCommand(commandArgs, '工作流已继续执行。');
    }

    throw new Error(
      `当前桥接仅支持 ${DEVTEAM_MCP_TOOL_NAMES.runWorkflow} 和 ${DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow}。`,
    );
  }

  /**
   * 启动内置 MCP 服务脚本并执行指定动作。
   *
   * Args:
   * commandArgs: 传给服务入口的参数数组。
   * fallbackMessage: 当标准输出为空时返回的兜底文本。
   *
   * Returns:
   * 返回工具文本结果。
   */
  private async executeServerCommand(
    commandArgs: string[],
    fallbackMessage: string,
  ): Promise<string> {
    const encodedPayload = await this.buildEncodedRuntimePayload();
    const serverScript = vscode.Uri.joinPath(
      this.context.extensionUri,
      'dist',
      'mcp',
      'serverMain.js',
    );
    const executableArgs = [serverScript.fsPath, ...commandArgs];

    try {
      const result = await execFileAsync(process.execPath, executableArgs, {
        cwd: this.context.extensionUri.fsPath,
        env: {
          ...process.env,
          DEVTEAM_RUNTIME_CONFIG_B64: encodedPayload,
          DEVTEAM_RUNTIME_LOG_FILE: this.runtimeLogService.getLogFilePath(),
          DEVTEAM_RUN_RECORD_FILE: this.runRecordFilePath,
        },
        windowsHide: true,
        maxBuffer: 1024 * 1024 * 10,
      });

      return result.stdout.trim() || result.stderr.trim() || fallbackMessage;
    } catch (error) {
      const detail = error as {
        stdout?: string;
        stderr?: string;
        message?: string;
      };
      const message =
        detail.stderr?.trim() ||
        detail.stdout?.trim() ||
        detail.message ||
        '工具调用失败。';
      throw new Error(message);
    }
  }

  /**
   * 构造编码后的运行时配置。
   *
   * Returns:
   * 返回 Base64 编码字符串。
   */
  private async buildEncodedRuntimePayload(): Promise<string> {
    const payload = await this.configManager.buildRuntimePayload();
    const workspaceFolders = vscode.workspace.workspaceFolders?.map(
      (item) => item.uri.fsPath,
    ) ?? [];

    return Buffer.from(
      JSON.stringify({
        ...payload,
        workspaceFolders,
        isWorkspaceTrusted: vscode.workspace.isTrusted,
      }),
      'utf8',
    ).toString('base64');
  }

}