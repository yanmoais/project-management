import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import type { ExecutionMode, WorkflowArtifact } from '../config/types.js';
import { normalizeExecutionMode } from '../config/types.js';

/**
 * 会话消息角色定义。
 */
export type ChatSessionMessageRole = 'user' | 'assistant' | 'system';

/**
 * 会话附件定义。
 */
export interface ChatSessionAttachment {
  id: string;
  name: string;
  filePath: string;
  size: number;
  addedAt: string;
  preview?: string;
}

/**
 * 会话消息定义。
 */
export interface ChatSessionMessage {
  id: string;
  role: ChatSessionMessageRole;
  text: string;
  createdAt: string;
  runId?: string;
  status?: string;
}

/**
 * 会话交付快照定义。
 */
export interface ChatSessionDelivery {
  id: string;
  runId: string;
  workflowId: string;
  workflowName: string;
  goal: string;
  mode: ExecutionMode;
  status: 'planned' | 'waiting' | 'completed' | 'failed';
  createdAt: string;
  updatedAt: string;
  summary: string;
  waitingReason?: string;
  artifacts: WorkflowArtifact[];
}

/**
 * Agent 会话定义。
 */
export interface ChatSessionRecord {
  sessionId: string;
  title: string;
  workflowId?: string;
  mode: ExecutionMode;
  status: 'idle' | 'running' | 'waiting' | 'completed' | 'failed';
  archived: boolean;
  createdAt: string;
  updatedAt: string;
  lastRunId?: string;
  attachments: ChatSessionAttachment[];
  messages: ChatSessionMessage[];
  deliveries: ChatSessionDelivery[];
}

/**
 * 会话存储结构定义。
 */
interface ChatSessionStoreState {
  version: string;
  sessions: ChatSessionRecord[];
}

const CHAT_SESSION_STORE_VERSION = '0.1.0';

/**
 * 读取全部会话记录。
 *
 * Args:
 * filePath: 会话存储文件路径。
 *
 * Returns:
 * 返回按更新时间升序排列的会话数组。
 */
export async function readChatSessions(
  filePath?: string,
): Promise<ChatSessionRecord[]> {
  const state = await readChatSessionState(filePath);
  return state.sessions
    .map((item) => cloneChatSession(item))
    .sort((left, right) => left.updatedAt.localeCompare(right.updatedAt));
}

/**
 * 读取单个会话记录。
 *
 * Args:
 * filePath: 会话存储文件路径。
 * sessionId: 会话标识。
 *
 * Returns:
 * 返回命中的会话；若不存在则返回 undefined。
 */
export async function getChatSession(
  filePath: string | undefined,
  sessionId: string,
): Promise<ChatSessionRecord | undefined> {
  const sessions = await readChatSessions(filePath);
  return sessions.find((item) => item.sessionId === sessionId);
}

/**
 * 新增或更新会话记录。
 *
 * Args:
 * filePath: 会话存储文件路径。
 * session: 需要写入的会话对象。
 *
 * Returns:
 * 返回写入完成后的 Promise。
 */
export async function upsertChatSession(
  filePath: string | undefined,
  session: ChatSessionRecord,
): Promise<void> {
  if (!filePath) {
    return;
  }

  const state = await readChatSessionState(filePath);
  const nextSession = cloneChatSession(session);
  const currentIndex = state.sessions.findIndex(
    (item) => item.sessionId === nextSession.sessionId,
  );

  if (currentIndex >= 0) {
    state.sessions.splice(currentIndex, 1, nextSession);
  } else {
    state.sessions.push(nextSession);
  }

  state.sessions.sort((left, right) => left.updatedAt.localeCompare(right.updatedAt));
  await fs.mkdir(path.dirname(filePath), { recursive: true });
  await fs.writeFile(filePath, JSON.stringify(state, null, 2), 'utf8');
}

/**
 * 更新会话归档状态。
 *
 * Args:
 * filePath: 会话存储文件路径。
 * sessionId: 会话标识。
 * archived: 目标归档状态。
 *
 * Returns:
 * 返回更新后的会话对象；若未命中则返回 undefined。
 */
export async function setChatSessionArchived(
  filePath: string | undefined,
  sessionId: string,
  archived: boolean,
): Promise<ChatSessionRecord | undefined> {
  const session = await getChatSession(filePath, sessionId);
  if (!session) {
    return undefined;
  }

  const nextSession: ChatSessionRecord = {
    ...session,
    archived,
    updatedAt: new Date().toISOString(),
  };
  await upsertChatSession(filePath, nextSession);
  return nextSession;
}

/**
 * 删除指定会话。
 *
 * Args:
 * filePath: 会话存储文件路径。
 * sessionId: 需要删除的会话标识。
 *
 * Returns:
 * 返回删除完成后的 Promise。
 */
export async function deleteChatSession(
  filePath: string | undefined,
  sessionId: string,
): Promise<void> {
  if (!filePath) {
    return;
  }

  const state = await readChatSessionState(filePath);
  state.sessions = state.sessions.filter(
    (item) => item.sessionId !== sessionId,
  );
  await fs.mkdir(path.dirname(filePath), { recursive: true });
  await fs.writeFile(filePath, JSON.stringify(state, null, 2), 'utf8');
}

/**
 * 构造新的空白会话对象。
 *
 * Args:
 * session: 原始会话字段。
 *
 * Returns:
 * 返回标准化后的会话对象。
 */
export function normalizeChatSession(
  session: ChatSessionRecord,
): ChatSessionRecord {
  return cloneChatSession(session);
}

/**
 * 读取会话存储结构。
 *
 * Args:
 * filePath: 存储文件路径。
 *
 * Returns:
 * 返回标准化后的存储对象。
 */
async function readChatSessionState(
  filePath?: string,
): Promise<ChatSessionStoreState> {
  if (!filePath) {
    return {
      version: CHAT_SESSION_STORE_VERSION,
      sessions: [],
    };
  }

  try {
    const raw = await fs.readFile(filePath, 'utf8');
    const parsed = JSON.parse(raw) as ChatSessionStoreState;
    return normalizeChatSessionState(parsed);
  } catch {
    return {
      version: CHAT_SESSION_STORE_VERSION,
      sessions: [],
    };
  }
}

/**
 * 标准化会话存储结构。
 *
 * Args:
 * state: 原始存储结构。
 *
 * Returns:
 * 返回标准化后的存储对象。
 */
function normalizeChatSessionState(
  state: ChatSessionStoreState,
): ChatSessionStoreState {
  return {
    version: CHAT_SESSION_STORE_VERSION,
    sessions: Array.isArray(state.sessions)
      ? state.sessions.map((item) => cloneChatSession(item))
      : [],
  };
}

/**
 * 深拷贝会话对象。
 *
 * Args:
 * session: 原始会话对象。
 *
 * Returns:
 * 返回可安全复用的深拷贝会话。
 */
function cloneChatSession(session: ChatSessionRecord): ChatSessionRecord {
  return {
    ...session,
    mode: normalizeExecutionMode(session.mode),
    attachments: Array.isArray(session.attachments)
      ? session.attachments.map((item) => ({ ...item }))
      : [],
    messages: Array.isArray(session.messages)
      ? session.messages.map((item) => ({ ...item }))
      : [],
    deliveries: Array.isArray(session.deliveries)
      ? session.deliveries.map((item) => ({
          ...item,
          mode: normalizeExecutionMode(item.mode),
          artifacts: Array.isArray(item.artifacts)
            ? item.artifacts.map((artifact) => ({
                ...artifact,
                metadata: artifact.metadata ? { ...artifact.metadata } : undefined,
              }))
            : [],
        }))
      : [],
  };
}