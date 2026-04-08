import { exec } from 'node:child_process';
import { promisify } from 'node:util';
import type { RuntimePayload, RuntimePolicy } from '../config/types.js';

const execAsync = promisify(exec);

/**
 * 命令执行结果定义。
 */
export interface CommandExecutionResult {
  command: string;
  cwd: string;
  success: boolean;
  stdout: string;
  stderr: string;
}

/**
 * 工作区命令执行器。
 *
 * 负责校验允许列表并在工作区根目录执行命令。
 */
export class CommandExecutor {
  /**
   * 初始化命令执行器。
   *
   * Args:
   * payload: 运行时配置载荷。
   */
  constructor(private readonly payload: RuntimePayload) {}

  /**
   * 执行允许列表内的命令。
   *
   * Args:
   * command: 需要执行的命令。
   * policy: 工作流运行策略。
   *
   * Returns:
   * 返回命令执行结果。
   */
  async runAllowedCommand(
    command: string,
    policy: RuntimePolicy,
  ): Promise<CommandExecutionResult> {
    const cwd = this.getWorkspaceRoot();
    this.ensureCommandAllowed(command, policy.commandAllowList);

    try {
      const { stdout, stderr } = await execAsync(command, {
        cwd,
        windowsHide: true,
        maxBuffer: 1024 * 1024 * 10,
        shell: process.env.ComSpec ?? 'cmd.exe',
      });

      return {
        command,
        cwd,
        success: true,
        stdout,
        stderr,
      };
    } catch (error) {
      const casted = error as {
        stdout?: string;
        stderr?: string;
        message?: string;
      };

      return {
        command,
        cwd,
        success: false,
        stdout: casted.stdout ?? '',
        stderr: casted.stderr ?? casted.message ?? '命令执行失败。',
      };
    }
  }

  /**
   * 获取工作区根目录。
   *
   * Returns:
   * 返回首个工作区目录。
   */
  private getWorkspaceRoot(): string {
    const workspaceRoot = this.payload.workspaceFolders[0];
    if (!workspaceRoot) {
      throw new Error('当前未检测到工作区目录，无法执行命令。');
    }

    return workspaceRoot;
  }

  /**
   * 校验命令是否命中允许列表。
   *
   * Args:
   * command: 需要执行的命令。
   * allowList: 允许列表。
   *
   * Returns:
   * 无返回值。
   */
  private ensureCommandAllowed(command: string, allowList: string[]): void {
    const segments = command
      .split(/&&|\|\||;/)
      .map((item) => item.trim())
      .filter(Boolean);

    const disallowed = segments.filter(
      (item) => !allowList.some((allowed) => allowed.trim() === item),
    );

    if (disallowed.length > 0) {
      throw new Error(
        `命令未命中允许列表：${disallowed.join('、')}`,
      );
    }
  }
}