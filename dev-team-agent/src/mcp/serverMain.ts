import { randomUUID } from 'node:crypto';
import { McpServer } from '@modelcontextprotocol/sdk/server/mcp.js';
import { StdioServerTransport } from '@modelcontextprotocol/sdk/server/stdio.js';
import { z } from 'zod';
import type {
  ExecutionMode,
  RuntimePayload,
  WorkflowArtifact,
  WorkflowDefinition,
  WorkflowExecutionState,
  WorkflowRunResult,
} from '../config/types.js';
import {
  getExecutionModeLabel,
  normalizeExecutionMode,
} from '../config/types.js';
import { RuntimeLlmClient, type RoleExecutionHooks } from './llmClient.js';
import { MockLlmClient } from './mockLlmClient.js';
import { DEVTEAM_MCP_TOOL_NAMES } from './toolNames.js';
import { WorkspaceFileService } from './workspaceFileService.js';
import { WorkflowEngine, type WorkflowNodeEvent } from './workflowEngine.js';
import { MCP_SERVER_VERSION } from '../version.js';
import {
  appendRuntimeEvent,
  createRuntimeEvent,
} from '../runtime/runtimeEvents.js';
import {
  getWorkflowRunRecord,
  upsertWorkflowRunRecord,
  type WorkflowRunRecord,
} from '../runtime/workflowRunRecordStore.js';

const runtimeLoadResult = loadRuntimePayload();
const runtimeLogFilePath = process.env.DEVTEAM_RUNTIME_LOG_FILE;
const runRecordFilePath = process.env.DEVTEAM_RUN_RECORD_FILE;
const useMockLlm = process.env.DEVTEAM_USE_MOCK_LLM === '1';
const runRecords = new Map<string, WorkflowRunRecord>();
const llmClient = runtimeLoadResult.success
  ? useMockLlm
    ? new MockLlmClient(runtimeLoadResult.payload)
    : new RuntimeLlmClient(runtimeLoadResult.payload)
  : undefined;
const workspaceFileService = runtimeLoadResult.success
  ? new WorkspaceFileService(runtimeLoadResult.payload)
  : undefined;
const workflowEngine = runtimeLoadResult.success && llmClient
  ? new WorkflowEngine(runtimeLoadResult.payload, llmClient)
  : undefined;

/**
 * MCP 工具回调扩展定义。
 */
interface WorkflowToolExtra {
  _meta?: {
    progressToken?: string | number;
  };
  sendNotification(notification: {
    method: 'notifications/progress';
    params: {
      progressToken: string | number;
      progress: number;
      total?: number;
      message?: string;
    };
  }): Promise<void>;
}

/**
 * 工作流进度回传器定义。
 */
interface WorkflowProgressReporter {
  reportMessage(message: string): Promise<void>;
  reportEvent(event: WorkflowNodeEvent): Promise<void>;
  reportResult(result: Pick<WorkflowRunResult, 'status' | 'waitingReason'>): Promise<void>;
  reportFailure(message: string): Promise<void>;
}

/**
 * 纯文本进度发送器定义。
 */
type ProgressMessageSender = (message: string) => Promise<void>;

/**
 * 工作流按角色流式进度快照定义。
 */
interface WorkflowRoleStreamProgress {
  streamId: string;
  roleLabel: string;
  nodeName: string;
  eventType: WorkflowNodeEvent['type'];
  modelLabel?: string;
  statusLabel: string;
  detailLabel: string;
  updatedAtMs: number;
  latestText: string;
  chunkCount: number;
  updateOrder: number;
}

const STREAM_DELTA_REPORT_INTERVAL_MS = 1000;
const STREAM_DELTA_REPORT_CHAR_STEP = 180;
const STREAM_DELTA_REPORT_CHUNK_STEP = 24;
const STREAM_DELTA_SNAPSHOT_MAX_LENGTH = 960;

const server = new McpServer({
  name: 'devteam-orchestrator',
  version: MCP_SERVER_VERSION,
});

server.tool(
  DEVTEAM_MCP_TOOL_NAMES.runWorkflow,
  '根据目标运行开发团队工作流，由插件内部统一调度角色、审查、修复与测试。当用户明确提到 DevTeam、MCP、插件内模型、多角色协作、接口自动化编排时，应优先调用此工具，而不是仅使用当前 Agent 自身模型直接回答。',
  {
    goal: z.string().describe('用户要完成的目标。'),
    workflowId: z.string().optional().describe('可选工作流标识。'),
    mode: z
      .enum(['approval', 'auto', 'autopilot', 'assist'])
      .optional()
      .describe('执行模式，兼容旧值 assist。'),
  },
  async ({ goal, workflowId, mode }, extra) => {
    try {
      const text = await runWorkflowRequest({ goal, workflowId, mode }, extra);
      return {
        content: [
          {
            type: 'text' as const,
            text,
          },
        ],
      };
    } catch (error) {
      return buildErrorResult(
        error instanceof Error ? error.message : '工作流执行失败。',
      );
    }
  },
);

server.tool(
  DEVTEAM_MCP_TOOL_NAMES.getWorkflowStatus,
  '获取当前工作流运行状态。',
  {
    runId: z.string().optional().describe('运行标识；为空时返回最近一次。'),
  },
  async ({ runId }) => {
    const record = await getRunRecord(runId);
    if (!record) {
      return buildErrorResult('未找到运行记录。');
    }

    return {
      content: [
        {
          type: 'text' as const,
          text: buildWorkflowRunText({
            heading: '# 运行状态',
            runId: record.runId,
            workflowName: record.workflowName,
            goal: record.goal,
            mode: record.mode,
            status: record.status,
            createdAt: record.createdAt,
            waitingReason: record.waitingReason,
            summary: record.summary,
            artifacts: record.artifacts,
          }),
        },
      ],
    };
  },
);

/**
 * 执行工作流请求。
 *
 * Args:
 * request: 工作流请求参数。
 * extra: 可选 MCP 扩展上下文。
 *
 * Returns:
 * 返回格式化后的工作流文本结果。
 */
async function runWorkflowRequest(
  request: {
    goal: string;
    workflowId?: string;
    mode?: string;
  },
  extra?: WorkflowToolExtra,
): Promise<string> {
  if (!runtimeLoadResult.success) {
    throw new Error(runtimeLoadResult.message);
  }

  const workflow = pickWorkflow(runtimeLoadResult.payload, request.workflowId);
  if (!workflow) {
    throw new Error('未找到可执行工作流，请先在插件中配置工作流。');
  }

  const runId = randomUUID();
  const createdAt = new Date().toISOString();
  const effectiveMode = normalizeExecutionMode(
    request.mode ?? workflow.runtimePolicy.executionMode,
  );
  const progressReporter = createWorkflowProgressReporter(extra, workflow);
  const workflowReporter = createWorkflowEventReporter(
    runId,
    request.goal,
    progressReporter,
  );
  let executionResult: WorkflowRunResult;

  await progressReporter?.reportMessage(
    `已接收工作流请求：${workflow.name}，执行模式为${getExecutionModeLabel(effectiveMode)}。`,
  );

  await logMcpToolEvent({
    stage: 'invoked',
    toolName: DEVTEAM_MCP_TOOL_NAMES.runWorkflow,
    runId,
    workflowId: workflow.id,
    workflowName: workflow.name,
    goal: request.goal,
    detail:
      `目标：${request.goal}\n` +
      `执行模式：${getExecutionModeLabel(effectiveMode)}（${effectiveMode}）\n` +
      `工作流：${workflow.name}`,
    metadata: {
      mode: effectiveMode,
    },
  });

  await logRuntimeEvent({
    scope: 'workflow',
    type: 'workflow-started',
    level: 'info',
    runId,
    workflowId: workflow.id,
    workflowName: workflow.name,
    goal: request.goal,
    title: `工作流开始执行（${getExecutionModeLabel(effectiveMode)}）`,
    detail:
      `执行模式：${getExecutionModeLabel(effectiveMode)}（${effectiveMode}）\n` +
      `${buildWorkflowModeStartDetail(effectiveMode)}\n` +
      (useMockLlm ? '\n当前使用本地模拟模型。' : ''),
  });

  try {
    executionResult = await executeWorkflow(
      workflow,
      request.goal,
      effectiveMode,
      undefined,
      workflowReporter,
    );
  } catch (error) {
    const message = error instanceof Error ? error.message : '工作流执行失败。';
    await progressReporter?.reportFailure(message);
    await logMcpToolEvent({
      stage: 'failed',
      toolName: DEVTEAM_MCP_TOOL_NAMES.runWorkflow,
      runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal: request.goal,
      detail: message,
      metadata: {
        mode: effectiveMode,
      },
    });
    await logRuntimeEvent({
      scope: 'workflow',
      type: 'workflow-failed',
      level: 'error',
      runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal: request.goal,
      title: '工作流执行失败',
      detail: message,
    });
    throw new Error(message);
  }

  await progressReporter?.reportResult(executionResult);
  await logWorkflowResult(runId, workflow, request.goal, executionResult);

  await saveRunRecord({
    runId,
    workflowId: workflow.id,
    workflowName: workflow.name,
    goal: request.goal,
    mode: effectiveMode,
    status: executionResult.status,
    createdAt,
    updatedAt: new Date().toISOString(),
    summary: executionResult.summary,
    artifacts: executionResult.artifacts,
    waitingReason: executionResult.waitingReason,
    executionState: executionResult.executionState,
  });

  await logMcpToolEvent({
    stage: 'completed',
    toolName: DEVTEAM_MCP_TOOL_NAMES.runWorkflow,
    runId,
    workflowId: workflow.id,
    workflowName: workflow.name,
    goal: request.goal,
    detail:
      `工具执行状态：${executionResult.status}` +
      (executionResult.waitingReason
        ? `\n等待原因：${executionResult.waitingReason}`
        : ''),
    metadata: {
      mode: effectiveMode,
      status: executionResult.status,
    },
  });

  return buildWorkflowRunText({
    heading: '# DevTeam 工作流已接收',
    runId,
    workflowName: workflow.name,
    goal: request.goal,
    mode: effectiveMode,
    status: executionResult.status,
    createdAt,
    waitingReason: executionResult.waitingReason,
    summary: executionResult.summary,
    artifacts: executionResult.artifacts,
  });
}

server.tool(
  DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow,
  '继续一个等待人工确认的工作流。',
  {
    runId: z.string().describe('运行标识。'),
    instruction: z.string().optional().describe('人工补充说明。'),
  },
  async ({ runId, instruction }, extra) => {
    try {
      const text = await resumeWorkflowRecord(runId, instruction, extra);
      return {
        content: [
          {
            type: 'text' as const,
            text,
          },
        ],
      };
    } catch (error) {
      return buildErrorResult(
        error instanceof Error ? error.message : '继续执行失败。',
      );
    }
  },
);

/**
 * 继续执行等待人工确认的工作流运行记录。
 *
 * Args:
 * runId: 运行标识。
 * instruction: 可选人工补充说明。
 *
 * Returns:
 * 返回继续执行后的摘要文本。
 */
async function resumeWorkflowRecord(
  runId: string,
  instruction?: string,
  extra?: WorkflowToolExtra,
): Promise<string> {
  const record = await getRunRecord(runId);
  if (!record) {
    throw new Error('未找到运行记录，无法继续。');
  }

  if (record.status !== 'waiting' || !record.executionState?.pendingApproval) {
    throw new Error('当前运行不在等待人工确认状态。');
  }

  if (!runtimeLoadResult.success) {
    throw new Error(runtimeLoadResult.message);
  }

  const workflow = pickWorkflow(runtimeLoadResult.payload, record.workflowId);
  if (!workflow) {
    throw new Error('未找到原始工作流定义，无法继续执行。');
  }

  const progressReporter = createWorkflowProgressReporter(extra, workflow);
  await progressReporter?.reportMessage(
    `已接收继续执行请求：${workflow.name}，当前模式为${getExecutionModeLabel(record.mode)}。`,
  );

  await logMcpToolEvent({
    stage: 'invoked',
    toolName: DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow,
    runId: record.runId,
    workflowId: workflow.id,
    workflowName: workflow.name,
    goal: record.goal,
    detail:
      '已接收继续执行请求。' +
      (instruction ? `\n补充说明：${instruction}` : '\n未追加补充说明。'),
    metadata: {
      previousStatus: record.status,
    },
  });

  try {
    await logRuntimeEvent({
      scope: 'workflow',
      type: 'workflow-resumed',
      level: 'info',
      runId: record.runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal: record.goal,
      title: '工作流继续执行',
      detail:
        '已根据人工确认继续执行。' +
        (instruction ? `\n补充说明：${instruction}` : ''),
    });

    const resumed = await executeWorkflow(workflow, record.goal, record.mode, {
      executionState: record.executionState,
      approvedNodeId: record.executionState.pendingApproval.nodeId,
      approvalInstruction: instruction,
    }, createWorkflowEventReporter(record.runId, record.goal, progressReporter));

    record.status = resumed.status;
    record.updatedAt = new Date().toISOString();
    record.summary = resumed.summary;
    record.artifacts = resumed.artifacts;
    record.waitingReason = resumed.waitingReason;
    record.executionState = resumed.executionState;
    await progressReporter?.reportResult(resumed);
    await logWorkflowResult(record.runId, workflow, record.goal, resumed);
    await saveRunRecord(record);
    await logMcpToolEvent({
      stage: 'completed',
      toolName: DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow,
      runId: record.runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal: record.goal,
      detail:
        `工具执行状态：${record.status}` +
        (record.waitingReason ? `\n等待原因：${record.waitingReason}` : ''),
      metadata: {
        status: record.status,
      },
    });
  } catch (error) {
    record.status = 'failed';
    record.updatedAt = new Date().toISOString();
    record.summary =
      `${record.summary}\n\n继续执行失败：` +
      (error instanceof Error ? error.message : '未知错误。');
    record.waitingReason = undefined;
    record.executionState = undefined;
    await progressReporter?.reportFailure(
      error instanceof Error ? error.message : '继续执行失败。',
    );
    await logRuntimeEvent({
      scope: 'workflow',
      type: 'workflow-failed',
      level: 'error',
      runId: record.runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal: record.goal,
      title: '工作流继续执行失败',
      detail: error instanceof Error ? error.message : '继续执行失败。',
    });
    await logMcpToolEvent({
      stage: 'failed',
      toolName: DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow,
      runId: record.runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal: record.goal,
      detail: error instanceof Error ? error.message : '继续执行失败。',
      metadata: {
        status: record.status,
      },
    });
    await saveRunRecord(record);
  }

  return buildWorkflowRunText({
    heading: '# 工作流已继续',
    runId: record.runId,
    workflowName: record.workflowName,
    goal: record.goal,
    mode: record.mode,
    status: record.status,
    createdAt: record.createdAt,
    waitingReason: record.waitingReason,
    summary: record.summary,
    artifacts: record.artifacts,
  });
}

server.tool(
  DEVTEAM_MCP_TOOL_NAMES.runSingleRole,
  '调试用途：单独执行一个角色，不经过完整工作流。当用户要求直接查看插件内角色所调用的模型提示词、流式输出或最终结果时，应优先调用此工具。',
  {
    roleId: z.string().describe('角色标识。'),
    task: z.string().describe('角色任务内容。'),
  },
  async ({ roleId, task }, extra) => {
    if (!runtimeLoadResult.success) {
      return buildErrorResult(runtimeLoadResult.message);
    }

    if (!llmClient) {
      return buildErrorResult('模型客户端未初始化。');
    }

    try {
      const sendProgress = createProgressMessageSender(extra);
      await logMcpToolEvent({
        stage: 'invoked',
        toolName: DEVTEAM_MCP_TOOL_NAMES.runSingleRole,
        detail: `角色：${roleId}\n任务：${truncateText(task, 1200)}`,
        metadata: {
          roleId,
        },
      });
      await logRuntimeEvent({
        scope: 'workflow',
        type: 'single-role-started',
        level: 'info',
        title: `单角色开始：${roleId}`,
        detail: truncateText(task, 1200),
        metadata: {
          roleId,
        },
      });
      await sendProgress?.(`【单角色调试】已接收角色 ${roleId} 的执行请求。`);
      const result = await llmClient.executeRole(
        roleId,
        task,
        [],
        createSingleRoleExecutionHooks(sendProgress),
      );

      await logRuntimeEvent({
        scope: 'workflow',
        type: 'single-role-completed',
        level: 'success',
        title: `单角色完成：${result.role.name}`,
        detail: truncateText(result.content, 1600),
        metadata: {
          roleId,
          routingMode: result.routingMode,
          routeReason: result.routeReason,
          ...(result.executionPoolId
            ? { executionPoolId: result.executionPoolId }
            : {}),
          ...(result.executionPoolName
            ? { executionPoolName: result.executionPoolName }
            : {}),
          providerId: result.provider.id,
          providerName: result.provider.name,
          roleName: result.role.name,
          modelId: result.modelId,
        },
      });

      await logMcpToolEvent({
        stage: 'completed',
        toolName: DEVTEAM_MCP_TOOL_NAMES.runSingleRole,
        detail:
          `角色：${result.role.name}\n` +
          `${result.executionPoolName ? `执行池：${result.executionPoolName}\n` : ''}` +
          `连接：${result.provider.name}\n模型：${result.modelId}\n路由：${result.routeReason}`,
        metadata: {
          roleId: result.role.id,
          roleName: result.role.name,
          routingMode: result.routingMode,
          routeReason: result.routeReason,
          ...(result.executionPoolId
            ? { executionPoolId: result.executionPoolId }
            : {}),
          ...(result.executionPoolName
            ? { executionPoolName: result.executionPoolName }
            : {}),
          providerId: result.provider.id,
          providerName: result.provider.name,
          modelId: result.modelId,
        },
      });

      return {
        content: [
          {
            type: 'text' as const,
            text: `# 单角色调试\n\n角色：${result.role.name}\n连接：${result.provider.name}\n模型：${result.modelId}\n任务：${task}\n\n## 输出\n${result.content}`,
          },
        ],
      };
    } catch (error) {
      await logMcpToolEvent({
        stage: 'failed',
        toolName: DEVTEAM_MCP_TOOL_NAMES.runSingleRole,
        detail: error instanceof Error ? error.message : '角色执行失败。',
        metadata: {
          roleId,
        },
      });
      return buildErrorResult(
        error instanceof Error ? error.message : '角色执行失败。',
      );
    }
  },
);

server.tool(
  DEVTEAM_MCP_TOOL_NAMES.readWorkspaceFile,
  '读取当前工作区内的文本文件，供角色编排或调试分析使用。',
  {
    path: z.string().describe('相对工作区根目录的文件路径。'),
    maxChars: z.number().int().positive().optional().describe('最多返回的字符数。'),
  },
  async ({ path, maxChars }) => {
    if (!workspaceFileService) {
      return buildErrorResult('工作区文件服务未初始化。');
    }

    try {
      const result = await workspaceFileService.readTextFile(path, maxChars);
      await logRuntimeEvent({
        scope: 'bridge',
        type: 'file-read',
        level: 'info',
        title: '读取工作区文件',
        detail: result.path,
        metadata: {
          maxChars: String(maxChars ?? 200000),
          returnedChars: String(result.content.length),
        },
      });
      return {
        content: [
          {
            type: 'text' as const,
            text: `# 工作区文件内容\n\n路径：${result.path}\n\n${result.content}`,
          },
        ],
      };
    } catch (error) {
      return buildErrorResult(
        error instanceof Error ? error.message : '文件读取失败。',
      );
    }
  },
);

server.tool(
  DEVTEAM_MCP_TOOL_NAMES.writeWorkspaceFile,
  '写入当前工作区内的文本文件，默认受写入确认开关控制。',
  {
    path: z.string().describe('相对工作区根目录的目标文件路径。'),
    content: z.string().describe('需要写入的完整文本内容。'),
    overwrite: z.boolean().optional().describe('是否允许覆盖已存在文件。'),
    confirmed: z.boolean().optional().describe('当开启写入确认时，需显式传 true。'),
  },
  async ({ path, content, overwrite, confirmed }) => {
    if (!runtimeLoadResult.success) {
      return buildErrorResult(runtimeLoadResult.message);
    }

    if (!workspaceFileService) {
      return buildErrorResult('工作区文件服务未初始化。');
    }

    if (
      runtimeLoadResult.payload.settings.requireApprovalBeforeWrite &&
      !confirmed
    ) {
      return buildErrorResult(
        '当前配置要求写入前确认，请在确认后以 confirmed=true 再次调用。',
      );
    }

    try {
      const result = await workspaceFileService.writeTextFile(
        path,
        content,
        overwrite ?? false,
      );
      await logRuntimeEvent({
        scope: 'bridge',
        type: 'file-written',
        level: 'success',
        title: '写入工作区文件',
        detail: result.path,
        metadata: {
          created: String(result.created),
          overwrite: String(overwrite ?? false),
          confirmed: String(Boolean(confirmed)),
          bytesWritten: String(result.bytesWritten),
        },
      });
      return {
        content: [
          {
            type: 'text' as const,
            text:
              `# 工作区文件已写入\n\n路径：${result.path}\n` +
              `是否新建文件：${result.created ? '是' : '否'}\n` +
              `写入字节数：${result.bytesWritten}`,
          },
        ],
      };
    } catch (error) {
      return buildErrorResult(
        error instanceof Error ? error.message : '文件写入失败。',
      );
    }
  },
);

server.tool(
  DEVTEAM_MCP_TOOL_NAMES.previewWorkspacePatch,
  '预览把工作区文件更新为目标文本后的统一补丁，适合在真正落地前先查看差异。',
  {
    path: z.string().describe('相对工作区根目录的目标文件路径。'),
    content: z.string().describe('预期写入的完整文本内容。'),
    contextLines: z
      .number()
      .int()
      .min(0)
      .max(12)
      .optional()
      .describe('补丁上下文行数。'),
  },
  async ({ path, content, contextLines }) => {
    if (!workspaceFileService) {
      return buildErrorResult('工作区文件服务未初始化。');
    }

    try {
      const result = await workspaceFileService.previewTextPatch(
        path,
        content,
        contextLines ?? 3,
      );
      await logRuntimeEvent({
        scope: 'bridge',
        type: 'patch-previewed',
        level: result.hasChanges ? 'info' : 'warning',
        title: '预览工作区补丁',
        detail: result.path,
        metadata: {
          created: String(result.created),
          hasChanges: String(result.hasChanges),
          added: String(result.addedLineCount),
          removed: String(result.removedLineCount),
        },
      });

      return {
        content: [
          {
            type: 'text' as const,
            text:
              `# 工作区补丁预览\n\n路径：${result.path}\n` +
              `是否创建新文件：${result.created ? '是' : '否'}\n` +
              `是否有差异：${result.hasChanges ? '是' : '否'}\n` +
              `新增行数：${result.addedLineCount}\n` +
              `删除行数：${result.removedLineCount}` +
              (result.patch
                ? `\n\n补丁内容：\n${result.patch}`
                : '\n\n当前内容与目标内容一致，无需生成补丁。'),
          },
        ],
      };
    } catch (error) {
      return buildErrorResult(
        error instanceof Error ? error.message : '补丁预览失败。',
      );
    }
  },
);

server.tool(
  DEVTEAM_MCP_TOOL_NAMES.applyWorkspacePatch,
  '把统一补丁应用到工作区文件，实现补丁级落地。',
  {
    path: z.string().describe('相对工作区根目录的目标文件路径。'),
    patch: z.string().describe('需要应用的统一补丁文本。'),
    createIfMissing: z
      .boolean()
      .optional()
      .describe('当目标文件不存在时是否允许创建。'),
    confirmed: z.boolean().optional().describe('当开启写入确认时，需显式传 true。'),
  },
  async ({ path, patch, createIfMissing, confirmed }) => {
    if (!runtimeLoadResult.success) {
      return buildErrorResult(runtimeLoadResult.message);
    }

    if (!workspaceFileService) {
      return buildErrorResult('工作区文件服务未初始化。');
    }

    if (
      runtimeLoadResult.payload.settings.requireApprovalBeforeWrite &&
      !confirmed
    ) {
      return buildErrorResult(
        '当前配置要求写入前确认，请在确认后以 confirmed=true 再次调用。',
      );
    }

    try {
      const result = await workspaceFileService.applyTextPatch(
        path,
        patch,
        createIfMissing ?? false,
      );
      await logRuntimeEvent({
        scope: 'bridge',
        type: 'patch-applied',
        level: 'success',
        title: '应用工作区补丁',
        detail: result.path,
        metadata: {
          created: String(result.created),
          confirmed: String(Boolean(confirmed)),
          added: String(result.addedLineCount),
          removed: String(result.removedLineCount),
          bytesWritten: String(result.bytesWritten),
        },
      });
      return {
        content: [
          {
            type: 'text' as const,
            text:
              `# 工作区补丁已应用\n\n路径：${result.path}\n` +
              `是否新建文件：${result.created ? '是' : '否'}\n` +
              `新增行数：${result.addedLineCount}\n` +
              `删除行数：${result.removedLineCount}\n` +
              `写入字节数：${result.bytesWritten}`,
          },
        ],
      };
    } catch (error) {
      return buildErrorResult(
        error instanceof Error ? error.message : '补丁应用失败。',
      );
    }
  },
);

/**
 * 启动 MCP 标准输入输出服务。
 *
 * Returns:
 * 返回启动完成后的 Promise。
 */
async function main(): Promise<void> {
  if (process.argv[2] === '--run-workflow') {
    const encodedRequest = process.argv[3]?.trim();
    if (!encodedRequest) {
      throw new Error('缺少工作流请求参数，无法执行工作流。');
    }

    const request = JSON.parse(
      Buffer.from(encodedRequest, 'base64').toString('utf8'),
    ) as {
      goal?: string;
      workflowId?: string;
      mode?: string;
    };

    if (!request.goal?.trim()) {
      throw new Error('工作流目标为空，无法执行工作流。');
    }

    const result = await runWorkflowRequest({
      goal: request.goal.trim(),
      workflowId: request.workflowId?.trim() || undefined,
      mode: request.mode?.trim() || undefined,
    });
    process.stdout.write(result);
    return;
  }

  if (process.argv[2] === '--resume-workflow') {
    const runId = process.argv[3]?.trim();
    if (!runId) {
      throw new Error('缺少运行 ID，无法继续执行工作流。');
    }

    const encodedInstruction = process.argv[4];
    const instruction = encodedInstruction
      ? Buffer.from(encodedInstruction, 'base64').toString('utf8')
      : undefined;
    const result = await resumeWorkflowRecord(runId, instruction);
    process.stdout.write(result);
    return;
  }

  const transport = new StdioServerTransport();
  await server.connect(transport);
}

void main().catch((error) => {
  console.error('DevTeam MCP 服务启动失败:', error);
  process.exit(1);
});

/**
 * 读取运行时配置。
 *
 * Returns:
 * 返回运行时配置读取结果。
 */
function loadRuntimePayload():
  | { success: true; payload: RuntimePayload }
  | { success: false; message: string } {
  const raw = process.env.DEVTEAM_RUNTIME_CONFIG_B64;
  if (!raw) {
    return {
      success: false,
      message: '未注入运行时配置，请先通过插件配置连接、角色和工作流。',
    };
  }

  try {
    const decoded = Buffer.from(raw, 'base64').toString('utf8');
    return {
      success: true,
      payload: JSON.parse(decoded) as RuntimePayload,
    };
  } catch {
    return {
      success: false,
      message: '运行时配置解析失败。',
    };
  }
}

/**
 * 选择工作流。
 *
 * Args:
 * payload: 运行时配置。
 * workflowId: 可选工作流标识。
 *
 * Returns:
 * 返回命中的工作流；若不存在则返回 undefined。
 */
function pickWorkflow(
  payload: RuntimePayload,
  workflowId?: string,
): WorkflowDefinition | undefined {
  if (workflowId) {
    return payload.workflows.find((item) => item.id === workflowId);
  }

  return payload.workflows.find(
    (item) => item.id === payload.settings.defaultWorkflowId,
  );
}

/**
 * 执行工作流。
 *
 * Args:
 * workflow: 工作流定义。
 * goal: 用户目标。
 * mode: 执行模式。
 *
 * Returns:
 * 返回运行结果。
 */
async function executeWorkflow(
  workflow: WorkflowDefinition,
  goal: string,
  mode: ExecutionMode,
  resumeOptions?: {
    executionState?: WorkflowExecutionState;
    approvedNodeId?: string;
    approvalInstruction?: string;
  },
  reporter?: Parameters<WorkflowEngine['execute']>[4],
): Promise<WorkflowRunResult> {
  if (!workflowEngine) {
    throw new Error('工作流引擎未初始化。');
  }

  return workflowEngine.execute(workflow, goal, mode, resumeOptions, reporter);
}

/**
 * 记录运行态事件。
 *
 * Args:
 * options: 事件参数。
 *
 * Returns:
 * 返回写入完成后的 Promise。
 */
async function logRuntimeEvent(options: {
  scope: 'extension' | 'workflow' | 'bridge';
  type: string;
  level: 'info' | 'success' | 'warning' | 'error';
  title: string;
  detail: string;
  runId?: string;
  workflowId?: string;
  workflowName?: string;
  goal?: string;
  nodeId?: string;
  nodeName?: string;
  metadata?: Record<string, string>;
}): Promise<void> {
  if (!runtimeLogFilePath) {
    return;
  }

  await appendRuntimeEvent(
    runtimeLogFilePath,
    createRuntimeEvent({
      scope: options.scope,
      type: options.type,
      level: options.level,
      title: options.title,
      detail: truncateStructuredText(options.detail, 4000),
      runId: options.runId,
      workflowId: options.workflowId,
      workflowName: options.workflowName,
      goal: options.goal,
      nodeId: options.nodeId,
      nodeName: options.nodeName,
      metadata: options.metadata,
    }),
  );
}

/**
 * 记录工作流最终状态事件。
 *
 * Args:
 * runId: 运行标识。
 * workflow: 工作流定义。
 * goal: 用户目标。
 * result: 运行结果。
 *
 * Returns:
 * 返回写入完成后的 Promise。
 */
async function logWorkflowResult(
  runId: string,
  workflow: WorkflowDefinition,
  goal: string,
  result: WorkflowRunResult,
): Promise<void> {
  if (result.status === 'waiting') {
    await logRuntimeEvent({
      scope: 'workflow',
      type: 'workflow-waiting',
      level: 'warning',
      runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal,
      title: '工作流等待人工确认',
      detail: result.waitingReason ?? '当前运行进入等待状态。',
    });
    return;
  }

  if (result.status === 'failed') {
    await logRuntimeEvent({
      scope: 'workflow',
      type: 'workflow-failed',
      level: 'error',
      runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal,
      title: '工作流执行失败',
      detail: result.summary,
    });
    return;
  }

  if (result.status === 'completed') {
    await logRuntimeEvent({
      scope: 'workflow',
      type: 'workflow-completed',
      level: 'success',
      runId,
      workflowId: workflow.id,
      workflowName: workflow.name,
      goal,
      title: '工作流执行完成',
      detail: result.summary,
    });
  }
}

/**
 * 创建工作流事件记录器。
 *
 * Args:
 * runId: 运行标识。
 * goal: 用户目标。
 *
 * Returns:
 * 返回可直接传给执行引擎的事件记录函数。
 */
function createWorkflowEventReporter(
  runId: string,
  goal: string,
  progressReporter?: WorkflowProgressReporter,
): (event: WorkflowNodeEvent) => Promise<void> {
  return async (event) => {
    await logRuntimeEvent({
      scope: 'workflow',
      type: event.type,
      level: mapWorkflowEventLevel(event),
      runId,
      workflowId: event.workflowId,
      workflowName: event.workflowName,
      goal,
      nodeId: event.nodeId,
      nodeName: event.nodeName,
      title: buildWorkflowEventTitle(event),
      detail: buildWorkflowEventDetail(event),
      metadata: buildWorkflowEventMetadata(event),
    });

    await progressReporter?.reportEvent(event);
  };
}

/**
 * 映射工作流事件日志级别。
 *
 * Args:
 * event: 工作流节点事件。
 *
 * Returns:
 * 返回日志级别。
 */
function mapWorkflowEventLevel(
  event: WorkflowNodeEvent,
): 'info' | 'success' | 'warning' | 'error' {
  switch (event.type) {
    case 'node-completed':
    case 'model-call-completed':
      return 'success';
    case 'model-call-failed':
      return 'error';
    default:
      return 'info';
  }
}

/**
 * 构造工作流事件标题。
 *
 * Args:
 * event: 工作流节点事件。
 *
 * Returns:
 * 返回事件标题。
 */
function buildWorkflowEventTitle(event: WorkflowNodeEvent): string {
  switch (event.type) {
    case 'node-started':
      return `节点开始：${event.nodeName}`;
    case 'node-completed':
      return `节点完成：${event.nodeName}`;
    case 'model-call-started':
      return `模型调用开始：${event.roleName ?? event.nodeName}`;
    case 'model-call-prompt':
      return `模型提示词：${event.roleName ?? event.nodeName}`;
    case 'model-call-delta':
      return `模型流式输出：${event.roleName ?? event.nodeName}`;
    case 'model-call-completed':
      return `模型调用完成：${event.roleName ?? event.nodeName}`;
    case 'model-call-failed':
      return `模型调用失败：${event.roleName ?? event.nodeName}`;
    default:
      return event.nodeName;
  }
}

/**
 * 构造工作流事件详情。
 *
 * Args:
 * event: 工作流节点事件。
 *
 * Returns:
 * 返回日志详情。
 */
function buildWorkflowEventDetail(event: WorkflowNodeEvent): string {
  if (event.summary?.trim()) {
    if (event.type === 'model-call-prompt' || event.type === 'model-call-delta') {
      return truncateStructuredText(event.summary, 3200);
    }

    return truncateText(event.summary, 1600);
  }

  switch (event.type) {
    case 'model-call-started':
      return '模型调用已发起，等待返回结果。';
    case 'model-call-prompt':
      return '已记录当前模型请求内容。';
    case 'model-call-delta':
      return '已记录当前模型流式输出片段。';
    case 'model-call-completed':
      return '模型调用已完成。';
    case 'model-call-failed':
      return '模型调用失败。';
    default:
      return '';
  }
}

/**
 * 构造工作流事件元数据。
 *
 * Args:
 * event: 工作流节点事件。
 *
 * Returns:
 * 返回元数据对象；若无内容则返回 undefined。
 */
function buildWorkflowEventMetadata(
  event: WorkflowNodeEvent,
): Record<string, string> | undefined {
  const metadata: Record<string, string> = {};

  if (event.conditions?.length) {
    metadata.conditions = event.conditions.join('、');
  }
  if (event.roleId) {
    metadata.roleId = event.roleId;
  }
  if (event.roleName) {
    metadata.roleName = event.roleName;
  }
  if (event.routingMode) {
    metadata.routingMode = event.routingMode;
  }
  if (event.executionPoolId) {
    metadata.executionPoolId = event.executionPoolId;
  }
  if (event.executionPoolName) {
    metadata.executionPoolName = event.executionPoolName;
  }
  if (event.routeReason) {
    metadata.routeReason = event.routeReason;
  }
  if (event.providerId) {
    metadata.providerId = event.providerId;
  }
  if (event.providerName) {
    metadata.providerName = event.providerName;
  }
  if (event.modelId) {
    metadata.modelId = event.modelId;
  }
  if (event.outputPreview) {
    metadata.outputPreview = event.outputPreview;
  }
  if (event.promptPreview) {
    metadata.promptPreview = event.promptPreview;
  }
  if (event.deltaText) {
    metadata.deltaText = event.deltaText;
  }
  if (event.streamId) {
    metadata.streamId = event.streamId;
  }
  if (event.chunkIndex !== undefined) {
    metadata.chunkIndex = String(event.chunkIndex);
  }

  return Object.keys(metadata).length > 0 ? metadata : undefined;
}

/**
 * 创建进度消息发送器。
 *
 * Args:
 * extra: MCP 工具附加上下文。
 *
 * Returns:
 * 返回可复用的发送函数；若当前调用不支持进度通知则返回 undefined。
 */
function createProgressMessageSender(
  extra: WorkflowToolExtra | undefined,
): ProgressMessageSender | undefined {
  const progressToken = extra?._meta?.progressToken;
  if (!extra || progressToken === undefined) {
    return undefined;
  }

  let progress = 0;

  return async (message: string) => {
    progress += 1;
    await extra.sendNotification({
      method: 'notifications/progress',
      params: {
        progressToken,
        progress,
        message: truncateStructuredText(message, 1500),
      },
    });
  };
}

/**
 * 创建单角色调试的流式钩子。
 *
 * Args:
 * sendProgress: 可选进度发送器。
 *
 * Returns:
 * 返回角色执行钩子。
 */
function createSingleRoleExecutionHooks(
  sendProgress?: ProgressMessageSender,
): RoleExecutionHooks {
  let lastDeltaReportAt = 0;
  let lastDeltaReportLength = 0;
  let lastDeltaReportChunkIndex = 0;
  let resolvedMetadata: Record<string, string> | undefined;

  return {
    onRequest: async ({
      role,
      provider,
      modelId,
      routingMode,
      executionPoolId,
      executionPoolName,
      routeReason,
      systemPrompt,
      userPrompt,
      supportsStreaming,
    }) => {
      const promptDetail = buildModelRequestDetail(
        systemPrompt,
        userPrompt,
        supportsStreaming,
      );
      resolvedMetadata = {
        roleId: role.id,
        roleName: role.name,
        providerId: provider.id,
        providerName: provider.name,
        modelId,
        routingMode,
        routeReason,
      };
      if (executionPoolId) {
        resolvedMetadata.executionPoolId = executionPoolId;
      }
      if (executionPoolName) {
        resolvedMetadata.executionPoolName = executionPoolName;
      }

      await logRuntimeEvent({
        scope: 'workflow',
        type: 'model-call-started',
        level: 'info',
        title: `单角色模型启动：${role.name}`,
        detail: `已解析执行目标：${provider.name} / ${modelId}\n路由：${routeReason}`,
        metadata: resolvedMetadata,
      });
      await logRuntimeEvent({
        scope: 'workflow',
        type: 'model-call-prompt',
        level: 'info',
        title: `单角色提示词：${role.name}`,
        detail: promptDetail,
        metadata: {
          ...(resolvedMetadata ?? {}),
          promptPreview: buildModelPromptPreview(systemPrompt, userPrompt),
        },
      });
      await sendProgress?.(
        `【单角色调试】${role.name} 已命中 ${provider.name} / ${modelId}\n` +
        `路由：${routeReason}\n${buildModelPromptPreview(systemPrompt, userPrompt)}`,
      );
    },
    onDelta: async ({ role, provider, modelId, text, accumulatedText, chunkIndex }) => {
      if (
        !shouldReportStreamDelta({
          deltaText: text,
          accumulatedText,
          chunkIndex,
          lastReportedAt: lastDeltaReportAt,
          lastReportedLength: lastDeltaReportLength,
          lastReportedChunkIndex: lastDeltaReportChunkIndex,
        })
      ) {
        return;
      }

      const snapshot = buildStreamDeltaSnapshot(accumulatedText);
      await logRuntimeEvent({
        scope: 'workflow',
        type: 'model-call-delta',
        level: 'info',
        title: `单角色流式输出：${role.name}`,
        detail: snapshot,
        metadata: {
          ...(resolvedMetadata ?? {
            roleId: role.id,
            roleName: role.name,
            providerId: provider.id,
            providerName: provider.name,
            modelId,
          }),
          outputPreview: truncateText(accumulatedText, 220),
          chunkIndex: String(chunkIndex),
        },
      });
      await sendProgress?.(`【单角色调试】${role.name} 正在输出\n${snapshot}`);

      lastDeltaReportAt = Date.now();
      lastDeltaReportLength = accumulatedText.length;
      lastDeltaReportChunkIndex = chunkIndex;
    },
  };
}

/**
 * 判断当前流式增量是否值得写入日志或回传进度。
 *
 * Args:
 * options: 增量上报判断所需字段。
 *
 * Returns:
 * 返回是否需要上报。
 */
function shouldReportStreamDelta(options: {
  deltaText: string;
  accumulatedText: string;
  chunkIndex: number;
  lastReportedAt: number;
  lastReportedLength: number;
  lastReportedChunkIndex: number;
}): boolean {
  if (options.chunkIndex <= 1) {
    return true;
  }

  const trimmedDelta = options.deltaText.trim();
  if (!trimmedDelta) {
    return false;
  }

  if (trimmedDelta.includes('\n')) {
    return true;
  }

  if (/[。！？.!?；;]$/.test(trimmedDelta)) {
    return true;
  }

  if (
    options.accumulatedText.length - options.lastReportedLength
    >= STREAM_DELTA_REPORT_CHAR_STEP
  ) {
    return true;
  }

  if (
    options.chunkIndex - options.lastReportedChunkIndex
    >= STREAM_DELTA_REPORT_CHUNK_STEP
  ) {
    return true;
  }

  return Date.now() - options.lastReportedAt >= STREAM_DELTA_REPORT_INTERVAL_MS;
}

/**
 * 构造流式增量展示快照。
 *
 * Args:
 * value: 当前累计输出。
 *
 * Returns:
 * 返回适合日志和进度展示的截断文本。
 */
function buildStreamDeltaSnapshot(value: string): string {
  return truncateStructuredText(value, STREAM_DELTA_SNAPSHOT_MAX_LENGTH);
}

/**
 * 创建 MCP 进度回传器。
 *
 * Args:
 * extra: MCP 工具附加上下文。
 * workflow: 当前工作流定义。
 *
 * Returns:
 * 返回进度回传器；若当前请求未提供 progressToken，则返回 undefined。
 */
function createWorkflowProgressReporter(
  extra: WorkflowToolExtra | undefined,
  workflow: WorkflowDefinition,
): WorkflowProgressReporter | undefined {
  const sendProgress = createProgressMessageSender(extra);
  if (!sendProgress) {
    return undefined;
  }

  const streamProgressMap = new Map<string, WorkflowRoleStreamProgress>();
  let updateOrder = 0;

  return {
    reportMessage: async (message) => {
      await sendProgress(message);
    },
    reportEvent: async (event) => {
      const message = buildWorkflowGroupedProgressMessage(
        event,
        workflow.name,
        streamProgressMap,
        () => {
          updateOrder += 1;
          return updateOrder;
        },
      );
      if (!message) {
        return;
      }

      await sendProgress(message);
    },
    reportResult: async (result) => {
      if (result.status === 'waiting') {
        await sendProgress(
          `工作流进入等待状态：${result.waitingReason ?? '等待人工继续。'}`,
        );
        return;
      }

      if (result.status === 'failed') {
        await sendProgress('工作流执行失败。');
        return;
      }

      await sendProgress('工作流执行完成。');
    },
    reportFailure: async (message) => {
      await sendProgress(`工作流执行失败：${message}`);
    },
  };
}

/**
 * 构造工作流进度文本。
 *
 * Args:
 * event: 工作流节点事件。
 * workflowName: 工作流名称。
 *
 * Returns:
 * 返回适合 progress notification 的简要文本。
 */
function buildWorkflowProgressMessage(
  event: WorkflowNodeEvent,
  workflowName: string,
): string | undefined {
  switch (event.type) {
    case 'node-started':
      return `【${workflowName}】开始执行节点：${event.nodeName}`;
    case 'node-completed':
      return `【${workflowName}】节点完成：${event.nodeName}。${truncateText(event.outputPreview ?? event.summary ?? '已完成。', 260)}`;
    case 'model-call-started':
      return `【${workflowName}】开始调用模型：${event.roleName ?? event.nodeName}`;
    case 'model-call-prompt':
      return `【${workflowName}】${event.roleName ?? event.nodeName} 已发送提示词。`;
    case 'model-call-delta':
      return `【${workflowName}】${event.roleName ?? event.nodeName} 正在流式输出。`;
    case 'model-call-completed':
      return `【${workflowName}】模型返回：${event.roleName ?? event.nodeName}。${truncateText(event.outputPreview ?? event.summary ?? '已完成。', 260)}`;
    case 'model-call-failed':
      return `【${workflowName}】模型调用失败：${event.roleName ?? event.nodeName}。${truncateText(event.summary ?? '调用失败。', 260)}`;
    default:
      return undefined;
  }
}

/**
 * 构造按角色聚合后的工作流进度文本。
 *
 * Args:
 * event: 工作流节点事件。
 * workflowName: 工作流名称。
 * streamProgressMap: 角色流式会话映射表。
 * nextOrder: 获取最新顺序号的函数。
 *
 * Returns:
 * 返回适合 progress notification 的聚合文本。
 */
function buildWorkflowGroupedProgressMessage(
  event: WorkflowNodeEvent,
  workflowName: string,
  streamProgressMap: Map<string, WorkflowRoleStreamProgress>,
  nextOrder: () => number,
): string | undefined {
  const streamMessage = updateWorkflowRoleStreamProgress(
    event,
    workflowName,
    streamProgressMap,
    nextOrder,
  );

  if (streamMessage) {
    return streamMessage;
  }

  return buildWorkflowProgressMessage(event, workflowName);
}

/**
 * 更新角色流式会话并生成聚合进度文本。
 *
 * Args:
 * event: 工作流节点事件。
 * workflowName: 工作流名称。
 * streamProgressMap: 角色流式会话映射表。
 * nextOrder: 获取最新顺序号的函数。
 *
 * Returns:
 * 返回聚合进度文本；若当前事件不属于角色流式会话，则返回 undefined。
 */
function updateWorkflowRoleStreamProgress(
  event: WorkflowNodeEvent,
  workflowName: string,
  streamProgressMap: Map<string, WorkflowRoleStreamProgress>,
  nextOrder: () => number,
): string | undefined {
  if (!event.type.startsWith('model-call-')) {
    return undefined;
  }

  const streamId = event.streamId;
  if (!streamId) {
    return undefined;
  }

  const previous = streamProgressMap.get(streamId);
  const roleLabel = event.roleName ?? event.nodeName;
  const nowMs = Date.now();
  const nextSnapshot: WorkflowRoleStreamProgress = {
    streamId,
    roleLabel,
    nodeName: event.nodeName,
    eventType: event.type,
    modelLabel: buildWorkflowEventModelLabel(event),
    statusLabel: mapWorkflowStreamStatusLabel(event.type),
    detailLabel: mapWorkflowStreamDetailLabel(event.type),
    updatedAtMs: nowMs,
    latestText: resolveWorkflowRoleStreamText(event, previous?.latestText),
    chunkCount: (previous?.chunkCount ?? 0) + (event.type === 'model-call-delta' ? 1 : 0),
    updateOrder: nextOrder(),
  };

  streamProgressMap.set(streamId, nextSnapshot);

  const visibleStreams = Array.from(streamProgressMap.values())
    .sort((left, right) => compareWorkflowRoleStreams(left, right, nowMs))
    .slice(0, 4);

  const lines = [
    `【${workflowName}】角色执行进度`,
    `最新角色：${roleLabel} · ${nextSnapshot.statusLabel}`,
  ];

  visibleStreams.forEach((item, index) => {
    const activityState = resolveWorkflowRoleStreamActivityState(
      item.eventType,
      item.updatedAtMs,
      nowMs,
    );
    const summaryParts = [
      `${index + 1}. ${item.roleLabel}`,
      item.statusLabel,
      item.nodeName,
      item.modelLabel,
      activityState.label,
      item.chunkCount > 0 ? `片段 ${item.chunkCount}` : undefined,
    ].filter(Boolean);

    lines.push(summaryParts.join(' · '));
    lines.push(`会话：${shortWorkflowStreamId(item.streamId)}`);
    lines.push(
      `摘要：${truncateText(item.latestText || item.detailLabel || '当前还没有收到新的输出。', 90)}`,
    );
  });

  if (streamProgressMap.size > visibleStreams.length) {
    lines.push(`其余 ${streamProgressMap.size - visibleStreams.length} 路角色会话已折叠显示。`);
  }

  return truncateStructuredText(lines.join('\n'), 2600);
}

/**
 * 构造工作流事件中的模型标签。
 *
 * Args:
 * event: 工作流节点事件。
 *
 * Returns:
 * 返回“连接 / 模型”格式标签。
 */
function buildWorkflowEventModelLabel(
  event: WorkflowNodeEvent,
): string | undefined {
  if (event.executionPoolName && event.providerName && event.modelId) {
    return `${event.executionPoolName} · ${event.providerName} / ${event.modelId}`;
  }

  if (event.providerName && event.modelId) {
    return `${event.providerName} / ${event.modelId}`;
  }

  if (event.executionPoolName && event.modelId) {
    return `${event.executionPoolName} · ${event.modelId}`;
  }

  return event.modelId ?? event.providerName ?? event.executionPoolName;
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
function mapWorkflowStreamStatusLabel(eventType: WorkflowNodeEvent['type']): string {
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
 * 映射角色流式会话详情标签。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回详情标签。
 */
function mapWorkflowStreamDetailLabel(eventType: WorkflowNodeEvent['type']): string {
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
 * 比较角色流式会话顺序。
 *
 * Args:
 * left: 左侧会话。
 * right: 右侧会话。
 *
 * Returns:
 * 返回排序结果。
 */
function compareWorkflowRoleStreams(
  left: WorkflowRoleStreamProgress,
  right: WorkflowRoleStreamProgress,
  nowMs: number,
): number {
  const priorityDelta = resolveWorkflowRoleStreamActivityState(left.eventType, left.updatedAtMs, nowMs).priority
    - resolveWorkflowRoleStreamActivityState(right.eventType, right.updatedAtMs, nowMs).priority;
  if (priorityDelta !== 0) {
    return priorityDelta;
  }

  const updateDelta = right.updateOrder - left.updateOrder;
  if (updateDelta !== 0) {
    return updateDelta;
  }

  const chunkDelta = right.chunkCount - left.chunkCount;
  if (chunkDelta !== 0) {
    return chunkDelta;
  }

  return left.roleLabel.localeCompare(right.roleLabel, 'zh-CN');
}

/**
 * 解析角色流式会话当前活跃度。
 *
 * Args:
 * eventType: 事件类型。
 * updatedAtMs: 最近更新时间。
 * nowMs: 当前时间戳。
 *
 * Returns:
 * 返回活跃度标签与排序优先级。
 */
function resolveWorkflowRoleStreamActivityState(
  eventType: WorkflowNodeEvent['type'],
  updatedAtMs: number,
  nowMs: number,
): { label?: string; priority: number } {
  if (!isWorkflowRoleStreamRunning(eventType)) {
    return {
      priority: mapWorkflowRoleStreamTerminalPriority(eventType),
    };
  }

  const ageMs = Math.max(0, nowMs - updatedAtMs);
  const staleThreshold = resolveWorkflowRoleStreamStaleThreshold(eventType);
  if (ageMs < staleThreshold) {
    return {
      label: '活跃中',
      priority: mapWorkflowRoleStreamRunningPriority(eventType, false),
    };
  }

  return {
    label: `长时间无更新 ${formatWorkflowElapsedDurationText(ageMs)}`,
    priority: mapWorkflowRoleStreamRunningPriority(eventType, true),
  };
}

/**
 * 判断工作流角色流式会话是否仍在执行。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回是否仍在执行。
 */
function isWorkflowRoleStreamRunning(eventType: WorkflowNodeEvent['type']): boolean {
  return eventType === 'model-call-started'
    || eventType === 'model-call-prompt'
    || eventType === 'model-call-delta';
}

/**
 * 解析工作流角色流式会话滞留阈值。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回毫秒阈值。
 */
function resolveWorkflowRoleStreamStaleThreshold(eventType: WorkflowNodeEvent['type']): number {
  return eventType === 'model-call-delta' ? 75_000 : 45_000;
}

/**
 * 映射执行中工作流角色流式会话排序优先级。
 *
 * Args:
 * eventType: 事件类型。
 * isStale: 是否滞留。
 *
 * Returns:
 * 返回排序优先级。
 */
function mapWorkflowRoleStreamRunningPriority(
  eventType: WorkflowNodeEvent['type'],
  isStale: boolean,
): number {
  if (eventType === 'model-call-delta') {
    return isStale ? 3 : 0;
  }

  if (eventType === 'model-call-prompt') {
    return isStale ? 4 : 1;
  }

  return isStale ? 5 : 2;
}

/**
 * 映射已结束工作流角色流式会话排序优先级。
 *
 * Args:
 * eventType: 事件类型。
 *
 * Returns:
 * 返回排序优先级。
 */
function mapWorkflowRoleStreamTerminalPriority(eventType: WorkflowNodeEvent['type']): number {
  if (eventType === 'model-call-failed') {
    return 6;
  }

  if (eventType === 'model-call-completed') {
    return 7;
  }

  return 8;
}

/**
 * 格式化工作流角色流式会话经过时长。
 *
 * Args:
 * durationMs: 经过毫秒数。
 *
 * Returns:
 * 返回中文时长文本。
 */
function formatWorkflowElapsedDurationText(durationMs: number): string {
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
 * 解析角色流式会话应展示的最新文本。
 *
 * Args:
 * event: 工作流节点事件。
 * previousText: 先前文本。
 *
 * Returns:
 * 返回适合界面展示的文本。
 */
function resolveWorkflowRoleStreamText(
  event: WorkflowNodeEvent,
  previousText?: string,
): string {
  switch (event.type) {
    case 'model-call-started':
      return truncateWorkflowRoleStreamText(
        event.summary ?? previousText ?? '会话已建立，等待提示词与模型输出。',
        event.type,
      );
    case 'model-call-prompt':
      return truncateWorkflowRoleStreamText(
        event.promptPreview ?? event.summary ?? previousText ?? '提示词已发出，等待模型开始响应。',
        event.type,
      );
    case 'model-call-delta': {
      const combinedText = event.deltaText && event.summary && !event.summary.includes(event.deltaText)
        ? `最近片段：\n${event.deltaText}\n\n累计快照：\n${event.summary}`
        : event.deltaText ?? event.summary ?? event.outputPreview ?? previousText ?? '模型正在持续输出。';

      return truncateWorkflowRoleStreamText(
        combinedText,
        event.type,
      );
    }
    case 'model-call-completed':
      return truncateWorkflowRoleStreamText(
        event.outputPreview ?? previousText ?? event.summary ?? '本角色输出已完成。',
        event.type,
      );
    case 'model-call-failed':
      return truncateWorkflowRoleStreamText(
        event.summary ?? previousText ?? '模型调用失败。',
        event.type,
      );
    default:
      return truncateWorkflowRoleStreamText(previousText ?? '当前没有新的输出。', event.type);
  }
}

/**
 * 截断工作流角色流式文本。
 *
 * Args:
 * value: 原始文本。
 * eventType: 事件类型。
 *
 * Returns:
 * 返回按场景截断后的文本。
 */
function truncateWorkflowRoleStreamText(
  value: string,
  eventType: WorkflowNodeEvent['type'],
): string {
  switch (eventType) {
    case 'model-call-prompt':
      return truncateStructuredTextByAffinity(value, 760, 'head', '后续提示词内容已折叠。');
    case 'model-call-delta':
      return truncateStructuredTextByAffinity(value, 960, 'tail', '前文已折叠，优先展示最近输出。');
    case 'model-call-completed':
      return truncateStructuredTextByAffinity(value, 820, 'tail', '前文已折叠，优先展示输出结尾。');
    case 'model-call-failed':
      return truncateStructuredTextByAffinity(value, 760, 'tail', '前文已折叠，优先展示最近错误上下文。');
    default:
      return truncateStructuredTextByAffinity(value, 620, 'head', '后续内容已折叠。');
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
 * 缩短工作流流式会话标识。
 *
 * Args:
 * streamId: 原始会话标识。
 *
 * Returns:
 * 返回便于阅读的短标识。
 */
function shortWorkflowStreamId(streamId: string): string {
  const segments = streamId.split(':').filter(Boolean);
  if (segments.length >= 2) {
    return segments.slice(-2).join(' / ');
  }

  return streamId;
}

/**
 * 构造工作流启动说明文本。
 *
 * Args:
 * mode: 执行模式。
 *
 * Returns:
 * 返回启动说明。
 */
function buildWorkflowModeStartDetail(mode: ExecutionMode): string {
  switch (mode) {
    case 'autopilot':
      return '全自动模式会持续推进角色、审查、修复与命令节点，并临时绕过命令审批开关。';
    case 'auto':
      return '自动模式会持续推进工作流；若命令审批已开启，会在命令节点进入等待态。';
    case 'approval':
    default:
      return '审批模式会持续推进角色、审查与修复节点；遇到命令节点时会暂停，等待人工确认后再执行。';
  }
}

/**
 * 映射工作流状态标签。
 *
 * Args:
 * status: 工作流状态。
 *
 * Returns:
 * 返回中文状态标签。
 */
function buildWorkflowStatusLabel(
  status: WorkflowRunResult['status'] | WorkflowRunRecord['status'],
): string {
  switch (status) {
    case 'planned':
      return '已规划';
    case 'waiting':
      return '等待继续';
    case 'completed':
      return '已完成';
    case 'failed':
      return '异常';
    default:
      return status;
  }
}

/**
 * 构造工作流文本输出。
 *
 * Args:
 * options: 输出所需字段。
 *
 * Returns:
 * 返回格式化后的工作流文本。
 */
function buildWorkflowRunText(options: {
  heading: string;
  runId: string;
  workflowName: string;
  goal: string;
  mode: ExecutionMode;
  status: WorkflowRunResult['status'] | WorkflowRunRecord['status'];
  createdAt: string;
  waitingReason?: string;
  summary: string;
  artifacts: WorkflowArtifact[];
}): string {
  const recentArtifacts = options.artifacts.slice(-5);
  const lines = [
    options.heading,
    '',
    `运行 ID：${options.runId}`,
    `工作流：${options.workflowName}`,
    `目标：${options.goal}`,
    `执行模式：${getExecutionModeLabel(options.mode)}（${options.mode}）`,
    `状态：${buildWorkflowStatusLabel(options.status)}`,
    `创建时间：${options.createdAt}`,
  ];

  if (options.waitingReason) {
    lines.push(`等待原因：${options.waitingReason}`);
  }

  lines.push('', '## 结果摘要', truncateStructuredText(options.summary || '暂无节点输出。', 1600));

  lines.push('', '## 交付概览', `工件数量：${options.artifacts.length}`);

  if (recentArtifacts.length > 0) {
    recentArtifacts.forEach((artifact, index) => {
      const metadataText = formatArtifactMetadata(artifact.metadata);
      lines.push(
        `${index + 1}. ${artifact.type} · ${artifact.producerNodeId}${metadataText ? ` · ${metadataText}` : ''}`,
      );
    });
  } else {
    lines.push('当前没有沉淀工件。');
  }

  lines.push('', '详细正文已沉淀到侧栏交付清单与归档面板，对话区不再展开长正文。');

  return lines.join('\n');
}

/**
 * 格式化工件元数据。
 *
 * Args:
 * metadata: 工件元数据。
 *
 * Returns:
 * 返回格式化后的元数据文本。
 */
function formatArtifactMetadata(
  metadata?: Record<string, string>,
): string | undefined {
  if (!metadata || Object.keys(metadata).length === 0) {
    return undefined;
  }

  return Object.entries(metadata)
    .map(([key, value]) => `${key}=${value}`)
    .join('；');
}

/**
 * 记录 MCP 工具生命周期事件。
 *
 * Args:
 * options: 工具事件参数。
 *
 * Returns:
 * 返回写入完成后的 Promise。
 */
async function logMcpToolEvent(options: {
  stage: 'invoked' | 'completed' | 'failed';
  toolName: string;
  detail: string;
  runId?: string;
  workflowId?: string;
  workflowName?: string;
  goal?: string;
  metadata?: Record<string, string>;
}): Promise<void> {
  const titlePrefix =
    options.stage === 'invoked'
      ? 'MCP 工具已调用'
      : options.stage === 'completed'
        ? 'MCP 工具已完成'
        : 'MCP 工具调用失败';

  await logRuntimeEvent({
    scope: 'bridge',
    type: `mcp-tool-${options.stage}`,
    level:
      options.stage === 'failed'
        ? 'error'
        : options.stage === 'completed'
          ? 'success'
          : 'info',
    runId: options.runId,
    workflowId: options.workflowId,
    workflowName: options.workflowName,
    goal: options.goal,
    title: `${titlePrefix}：${mapMcpToolLabel(options.toolName)}`,
    detail: options.detail,
    metadata: {
      toolName: options.toolName,
      toolLabel: mapMcpToolLabel(options.toolName),
      stage: options.stage,
      ...(options.metadata ?? {}),
    },
  });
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
function mapMcpToolLabel(toolName: string): string {
  switch (toolName) {
    case DEVTEAM_MCP_TOOL_NAMES.runWorkflow:
      return '运行工作流';
    case DEVTEAM_MCP_TOOL_NAMES.getWorkflowStatus:
      return '获取运行状态';
    case DEVTEAM_MCP_TOOL_NAMES.resumeWorkflow:
      return '继续工作流';
    case DEVTEAM_MCP_TOOL_NAMES.runSingleRole:
      return '单角色调试';
    case DEVTEAM_MCP_TOOL_NAMES.readWorkspaceFile:
      return '读取工作区文件';
    case DEVTEAM_MCP_TOOL_NAMES.writeWorkspaceFile:
      return '写入工作区文件';
    case DEVTEAM_MCP_TOOL_NAMES.previewWorkspacePatch:
      return '预览工作区补丁';
    case DEVTEAM_MCP_TOOL_NAMES.applyWorkspacePatch:
      return '应用工作区补丁';
    default:
      return toolName;
  }
}

/**
 * 截断日志文本，避免单条事件过长。
 *
 * Args:
 * value: 原始文本。
 * maxLength: 最大保留长度。
 *
 * Returns:
 * 返回截断后的文本。
 */
function truncateText(value: string, maxLength: number): string {
  if (value.length <= maxLength) {
    return value;
  }

  return `${value.slice(0, maxLength)}\n...（已截断）`;
}

/**
 * 在保留换行结构的前提下截断文本。
 *
 * Args:
 * value: 原始文本。
 * maxLength: 最大保留长度。
 *
 * Returns:
 * 返回截断后的文本。
 */
function truncateStructuredText(value: string, maxLength: number): string {
  const normalized = value.replace(/\r\n/g, '\n').trim();
  if (normalized.length <= maxLength) {
    return normalized;
  }

  return `${normalized.slice(0, maxLength)}\n...（已截断）`;
}

/**
 * 构造模型请求详情。
 *
 * Args:
 * systemPrompt: 系统提示词。
 * userPrompt: 用户提示词。
 * supportsStreaming: 是否启用流式。
 *
 * Returns:
 * 返回多行详情。
 */
function buildModelRequestDetail(
  systemPrompt: string,
  userPrompt: string,
  supportsStreaming: boolean,
): string {
  return truncateStructuredText(
    `流式输出：${supportsStreaming ? '已启用' : '当前连接返回非流式响应'}\n\n` +
      `系统提示词：\n${systemPrompt}\n\n` +
      `用户提示词：\n${userPrompt}`,
    3200,
  );
}

/**
 * 构造提示词预览文本。
 *
 * Args:
 * systemPrompt: 系统提示词。
 * userPrompt: 用户提示词。
 *
 * Returns:
 * 返回压缩后的预览文本。
 */
function buildModelPromptPreview(
  systemPrompt: string,
  userPrompt: string,
): string {
  return truncateStructuredText(`系统：${systemPrompt}\n用户：${userPrompt}`, 700);
}

/**
 * 构造单个节点摘要。
 *
 * Args:
 * payload: 运行时配置。
 * nodeName: 节点名称。
 * nodeType: 节点类型。
 * roleId: 角色标识。
 *
 * Returns:
 * 返回节点摘要字符串。
 */
function buildNodeSummary(
  payload: RuntimePayload,
  nodeName: string,
  nodeType: string,
  roleId?: string,
): string {
  if (!roleId) {
    return `${nodeName}（类型：${nodeType}）`;
  }

  const role = payload.roles.find((item) => item.id === roleId);
  if (!role) {
    return `${nodeName}（类型：${nodeType}，角色未找到：${roleId}）`;
  }

  if ((role.routingMode ?? 'fixed') === 'pool') {
    return `${nodeName} → 角色：${role.name} → 执行池：${role.executionPoolId || '未绑定'} → 模型：${role.modelId || '按执行池默认模型路由'}`;
  }

  return `${nodeName} → 角色：${role.name} → 连接：${role.providerConnectionId} → 模型：${role.modelId || '未绑定'}`;
}

/**
 * 获取运行记录。
 *
 * Args:
 * runId: 运行标识。
 *
 * Returns:
 * 返回命中的运行记录；若不存在则返回 undefined。
 */
async function getRunRecord(
  runId?: string,
): Promise<WorkflowRunRecord | undefined> {
  if (runRecordFilePath) {
    return getWorkflowRunRecord(runRecordFilePath, runId);
  }

  if (runId) {
    return runRecords.get(runId);
  }

  return Array.from(runRecords.values()).at(-1);
}

/**
 * 保存运行记录。
 *
 * Args:
 * record: 需要保存的运行记录。
 *
 * Returns:
 * 返回保存完成后的 Promise。
 */
async function saveRunRecord(record: WorkflowRunRecord): Promise<void> {
  runRecords.set(record.runId, record);
  if (!runRecordFilePath) {
    return;
  }

  await upsertWorkflowRunRecord(runRecordFilePath, record);
}

/**
 * 构造错误结果。
 *
 * Args:
 * message: 错误消息。
 *
 * Returns:
 * 返回 MCP 错误文本结果。
 */
function buildErrorResult(message: string): {
  content: Array<{ type: 'text'; text: string }>;
  isError: true;
} {
  return {
    content: [
      {
        type: 'text',
        text: `错误：${message}`,
      },
    ],
    isError: true,
  };
}