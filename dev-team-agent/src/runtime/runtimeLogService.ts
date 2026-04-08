import { watch, type FSWatcher } from 'node:fs';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import * as vscode from 'vscode';
import {
  appendRuntimeEvent,
  clearRuntimeEvents,
  createRuntimeEvent,
  readRuntimeEvents,
  type RuntimeEvent,
  type RuntimeEventLevel,
  type RuntimeEventScope,
} from './runtimeEvents.js';

/**
 * 运行态日志服务。
 *
 * 负责维护日志文件、监听文件变化并向视图层广播刷新事件。
 */
export class RuntimeLogService implements vscode.Disposable {
  private readonly changeEmitter = new vscode.EventEmitter<void>();
  private readonly logFilePath: string;
  private readonly changeDebounceMs = 80;
  private fileWatcher: FSWatcher | undefined;
  private changeDebounceHandle: NodeJS.Timeout | undefined;

  /**
   * 初始化运行态日志服务。
   *
   * Args:
   * context: 扩展上下文。
   */
  constructor(private readonly context: vscode.ExtensionContext) {
    this.logFilePath = path.join(
      this.context.globalStorageUri.fsPath,
      'runtime-events.ndjson',
    );
  }

  /**
   * 监听日志变化事件。
   *
   * Returns:
   * 返回事件对象。
   */
  get onDidChange(): vscode.Event<void> {
    return this.changeEmitter.event;
  }

  /**
   * 初始化日志目录与监听器。
   *
   * Returns:
   * 返回初始化完成后的 Promise。
   */
  async initialize(): Promise<void> {
    await fs.mkdir(this.context.globalStorageUri.fsPath, { recursive: true });
    await fs.writeFile(this.logFilePath, '', { encoding: 'utf8', flag: 'a' });
    this.startWatcher();
  }

  /**
   * 获取日志文件绝对路径。
   *
   * Returns:
   * 返回日志文件路径。
   */
  getLogFilePath(): string {
    return this.logFilePath;
  }

  /**
   * 读取最近的运行态事件。
   *
   * Args:
   * limit: 最多返回的事件数量。
   *
   * Returns:
   * 返回事件数组。
   */
  async readEvents(limit = 400): Promise<RuntimeEvent[]> {
    return readRuntimeEvents(this.logFilePath, limit);
  }

  /**
   * 清空运行态日志。
   *
   * Returns:
   * 返回清空完成后的 Promise。
   */
  async clear(): Promise<void> {
    await clearRuntimeEvents(this.logFilePath);
    this.scheduleChangeNotification();
  }

  /**
   * 记录扩展宿主侧事件。
   *
   * Args:
   * scope: 事件作用域。
   * type: 事件类型。
   * level: 日志级别。
   * title: 事件标题。
   * detail: 事件详情。
   * metadata: 可选元数据。
   *
   * Returns:
   * 返回写入完成后的 Promise。
   */
  async appendHostEvent(options: {
    scope: RuntimeEventScope;
    type: string;
    level: RuntimeEventLevel;
    title: string;
    detail: string;
    metadata?: Record<string, string>;
  }): Promise<void> {
    await appendRuntimeEvent(
      this.logFilePath,
      createRuntimeEvent({
        scope: options.scope,
        type: options.type,
        level: options.level,
        title: options.title,
        detail: options.detail,
        metadata: options.metadata,
      }),
    );
    this.scheduleChangeNotification();
  }

  /**
   * 释放日志监听资源。
   *
   * Returns:
   * 无返回值。
   */
  dispose(): void {
    this.fileWatcher?.close();
    this.fileWatcher = undefined;
    if (this.changeDebounceHandle) {
      clearTimeout(this.changeDebounceHandle);
      this.changeDebounceHandle = undefined;
    }
    this.changeEmitter.dispose();
  }

  /**
   * 启动文件监听器。
   *
   * Returns:
   * 无返回值。
   */
  private startWatcher(): void {
    if (this.fileWatcher) {
      return;
    }

    this.fileWatcher = watch(this.logFilePath, () => {
      this.scheduleChangeNotification();
    });
  }

  /**
   * 合并短时间内的多次日志刷新请求。
   *
   * Returns:
   * 无返回值。
   */
  private scheduleChangeNotification(): void {
    if (this.changeDebounceHandle) {
      clearTimeout(this.changeDebounceHandle);
    }

    this.changeDebounceHandle = setTimeout(() => {
      this.changeDebounceHandle = undefined;
      this.changeEmitter.fire();
    }, this.changeDebounceMs);
  }
}