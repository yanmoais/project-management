import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import type {
  ExecutionMode,
  WorkflowArtifact,
  WorkflowExecutionState,
} from '../config/types.js';
import { normalizeExecutionMode } from '../config/types.js';

/**
 * 工作流运行记录定义。
 */
export interface WorkflowRunRecord {
  runId: string;
  workflowId: string;
  workflowName: string;
  goal: string;
  mode: ExecutionMode;
  status: 'planned' | 'waiting' | 'completed' | 'failed';
  createdAt: string;
  updatedAt: string;
  summary: string;
  artifacts: WorkflowArtifact[];
  waitingReason?: string;
  executionState?: WorkflowExecutionState;
}

/**
 * 运行记录存储结构定义。
 */
interface WorkflowRunRecordState {
  version: string;
  records: WorkflowRunRecord[];
}

const RUN_RECORD_VERSION = '0.2.0';

/**
 * 读取全部工作流运行记录。
 *
 * Args:
 * filePath: 运行记录文件路径。
 *
 * Returns:
 * 返回按更新时间升序排列的运行记录数组。
 */
export async function readWorkflowRunRecords(
  filePath?: string,
): Promise<WorkflowRunRecord[]> {
  const state = await readWorkflowRunRecordState(filePath);
  return state.records
    .map((item) => cloneRunRecord(item))
    .sort((left, right) => left.updatedAt.localeCompare(right.updatedAt));
}

/**
 * 读取单条工作流运行记录。
 *
 * Args:
 * filePath: 运行记录文件路径。
 * runId: 运行标识；为空时返回最近一条。
 *
 * Returns:
 * 返回命中的运行记录；若不存在则返回 undefined。
 */
export async function getWorkflowRunRecord(
  filePath?: string,
  runId?: string,
): Promise<WorkflowRunRecord | undefined> {
  const records = await readWorkflowRunRecords(filePath);
  if (!records.length) {
    return undefined;
  }

  if (runId) {
    return records.find((item) => item.runId === runId);
  }

  return records.at(-1);
}

/**
 * 新增或更新工作流运行记录。
 *
 * Args:
 * filePath: 运行记录文件路径。
 * record: 需要保存的运行记录。
 *
 * Returns:
 * 返回保存完成后的 Promise。
 */
export async function upsertWorkflowRunRecord(
  filePath: string | undefined,
  record: WorkflowRunRecord,
): Promise<void> {
  if (!filePath) {
    return;
  }

  const state = await readWorkflowRunRecordState(filePath);
  const nextRecord = cloneRunRecord(record);
  const currentIndex = state.records.findIndex(
    (item) => item.runId === nextRecord.runId,
  );

  if (currentIndex >= 0) {
    state.records.splice(currentIndex, 1, nextRecord);
  } else {
    state.records.push(nextRecord);
  }

  state.records.sort((left, right) => left.updatedAt.localeCompare(right.updatedAt));
  await fs.mkdir(path.dirname(filePath), { recursive: true });
  await fs.writeFile(filePath, JSON.stringify(state, null, 2), 'utf8');
}

/**
 * 读取运行记录存储结构。
 *
 * Args:
 * filePath: 运行记录文件路径。
 *
 * Returns:
 * 返回标准化后的存储结构。
 */
async function readWorkflowRunRecordState(
  filePath?: string,
): Promise<WorkflowRunRecordState> {
  if (!filePath) {
    return {
      version: RUN_RECORD_VERSION,
      records: [],
    };
  }

  try {
    const raw = await fs.readFile(filePath, 'utf8');
    const parsed = JSON.parse(raw) as WorkflowRunRecordState;
    return normalizeRunRecordState(parsed);
  } catch {
    return {
      version: RUN_RECORD_VERSION,
      records: [],
    };
  }
}

/**
 * 标准化运行记录存储结构。
 *
 * Args:
 * state: 原始存储结构。
 *
 * Returns:
 * 返回标准化后的存储结构。
 */
function normalizeRunRecordState(
  state: WorkflowRunRecordState,
): WorkflowRunRecordState {
  return {
    version: RUN_RECORD_VERSION,
    records: Array.isArray(state.records)
      ? state.records.map((item) => cloneRunRecord(item))
      : [],
  };
}

/**
 * 深拷贝单条运行记录。
 *
 * Args:
 * record: 原始运行记录。
 *
 * Returns:
 * 返回可安全复用的深拷贝对象。
 */
function cloneRunRecord(record: WorkflowRunRecord): WorkflowRunRecord {
  return {
    ...record,
    mode: normalizeExecutionMode(record.mode),
    artifacts: Array.isArray(record.artifacts)
      ? record.artifacts.map((item) => ({
          ...item,
          metadata: item.metadata ? { ...item.metadata } : undefined,
        }))
      : [],
    executionState: record.executionState
      ? (JSON.parse(JSON.stringify(record.executionState)) as WorkflowExecutionState)
      : undefined,
  };
}