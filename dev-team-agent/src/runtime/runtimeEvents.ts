import { randomUUID } from 'node:crypto';
import * as fs from 'node:fs/promises';
import * as path from 'node:path';

/**
 * 运行态日志级别定义。
 */
export type RuntimeEventLevel = 'info' | 'success' | 'warning' | 'error';

/**
 * 运行态日志作用域定义。
 */
export type RuntimeEventScope = 'extension' | 'workflow' | 'bridge';

/**
 * 运行态日志事件定义。
 */
export interface RuntimeEvent {
  id: string;
  scope: RuntimeEventScope;
  type: string;
  level: RuntimeEventLevel;
  timestamp: string;
  title: string;
  detail: string;
  runId?: string;
  workflowId?: string;
  workflowName?: string;
  goal?: string;
  nodeId?: string;
  nodeName?: string;
  metadata?: Record<string, string>;
}

/**
 * 构造标准化运行态事件。
 *
 * Args:
 * input: 事件输入对象。
 *
 * Returns:
 * 返回补齐标识与时间戳后的事件对象。
 */
export function createRuntimeEvent(
  input: Omit<RuntimeEvent, 'id' | 'timestamp'> &
    Partial<Pick<RuntimeEvent, 'id' | 'timestamp'>>,
): RuntimeEvent {
  return {
    id: input.id ?? randomUUID(),
    timestamp: input.timestamp ?? new Date().toISOString(),
    scope: input.scope,
    type: input.type,
    level: input.level,
    title: input.title,
    detail: input.detail,
    runId: input.runId,
    workflowId: input.workflowId,
    workflowName: input.workflowName,
    goal: input.goal,
    nodeId: input.nodeId,
    nodeName: input.nodeName,
    metadata: input.metadata ? { ...input.metadata } : undefined,
  };
}

/**
 * 追加写入单条运行态事件。
 *
 * Args:
 * logFilePath: 日志文件绝对路径。
 * event: 事件对象。
 *
 * Returns:
 * 返回写入完成后的 Promise。
 */
export async function appendRuntimeEvent(
  logFilePath: string,
  event: RuntimeEvent,
): Promise<void> {
  await fs.mkdir(path.dirname(logFilePath), { recursive: true });
  await fs.appendFile(logFilePath, `${JSON.stringify(event)}\n`, 'utf8');
}

/**
 * 读取运行态事件列表。
 *
 * Args:
 * logFilePath: 日志文件绝对路径。
 * limit: 最多返回的事件数量。
 *
 * Returns:
 * 返回按时间顺序排列的事件数组。
 */
export async function readRuntimeEvents(
  logFilePath: string,
  limit = 400,
): Promise<RuntimeEvent[]> {
  try {
    const raw = await readRuntimeEventsTail(logFilePath, limit);
    const lines = raw
      .split(/\r?\n/)
      .map((item) => item.trim())
      .filter(Boolean);
    const selectedLines = lines.slice(Math.max(0, lines.length - limit));
    const events = selectedLines
      .map((line) => {
        try {
          return JSON.parse(line) as RuntimeEvent;
        } catch {
          return undefined;
        }
      })
      .filter((item): item is RuntimeEvent => Boolean(item));

    return events.sort((left, right) =>
      left.timestamp.localeCompare(right.timestamp),
    );
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === 'ENOENT') {
      return [];
    }

    throw error;
  }
}

/**
 * 读取运行态日志文件尾部内容。
 *
 * Args:
 * logFilePath: 日志文件绝对路径。
 * limit: 需要保留的事件数量。
 *
 * Returns:
 * 返回适合解析最近事件的尾部文本。
 */
async function readRuntimeEventsTail(
  logFilePath: string,
  limit: number,
): Promise<string> {
  const fileHandle = await fs.open(logFilePath, 'r');

  try {
    const stats = await fileHandle.stat();
    if (stats.size <= 0) {
      return '';
    }

    const bytesToRead = Math.min(
      stats.size,
      Math.max(256 * 1024, limit * 4096),
    );
    const startPosition = Math.max(0, stats.size - bytesToRead);
    const buffer = Buffer.alloc(bytesToRead);

    await fileHandle.read(buffer, 0, bytesToRead, startPosition);

    let raw = buffer.toString('utf8');

    if (startPosition > 0) {
      const firstBreakIndex = raw.indexOf('\n');
      raw = firstBreakIndex >= 0 ? raw.slice(firstBreakIndex + 1) : '';
    }

    return raw;
  } finally {
    await fileHandle.close();
  }
}

/**
 * 清空运行态事件日志文件。
 *
 * Args:
 * logFilePath: 日志文件绝对路径。
 *
 * Returns:
 * 返回清空完成后的 Promise。
 */
export async function clearRuntimeEvents(logFilePath: string): Promise<void> {
  await fs.mkdir(path.dirname(logFilePath), { recursive: true });
  await fs.writeFile(logFilePath, '', 'utf8');
}