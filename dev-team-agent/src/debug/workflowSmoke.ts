import { createDefaultConfig } from '../templates/defaults.js';
import type { RuntimePayload } from '../config/types.js';
import { RuntimeLlmClient } from '../mcp/llmClient.js';
import { MockLlmClient } from '../mcp/mockLlmClient.js';
import { WorkflowEngine } from '../mcp/workflowEngine.js';

/**
 * 工作流烟雾调试脚本。
 *
 * 使用 SiliconFlow 模型执行一个最小化工作流，验证角色调用与工作流引擎联动。
 */
async function main(): Promise<void> {
  const apiKey = process.env.SILICONFLOW_API_KEY;
  const useMockMode = !apiKey;

  const modelId = process.env.SILICONFLOW_MODEL ?? 'Qwen/Qwen2.5-7B-Instruct';
  const config = createDefaultConfig();
  const providers = config.providers.map((item) => {
    if (item.id === 'siliconflow-main') {
      return {
        ...item,
        enabled: true,
        apiKey,
      };
    }

    return {
      ...item,
      apiKey: undefined,
    };
  });

  const roles = config.roles.map((item) => ({
    ...item,
    providerConnectionId: useMockMode ? 'openrouter-main' : 'siliconflow-main',
    modelId: useMockMode ? 'mock-model' : modelId,
  }));

  const workflow = {
    id: 'workflow-smoke-mini',
    name: '最小工作流调试',
    description: '用于验证角色执行、命令审批和审查节点。',
    triggerHints: ['调试'],
    entryToolDescription: '最小链路测试。',
    nodes: [
      { id: 'start', type: 'start' as const, name: '开始' },
      {
        id: 'prd_design',
        type: 'role' as const,
        name: '需求设计',
        roleId: 'requirements-designer',
        outputArtifactType: 'prd',
      },
      {
        id: 'command_build',
        type: 'command' as const,
        name: '执行构建',
        command: 'npm run build',
        outputArtifactType: 'test-report',
      },
      {
        id: 'prd_review',
        type: 'review' as const,
        name: 'PRD 审查',
        roleId: 'prd-reviewer',
        outputArtifactType: 'review-report',
      },
      { id: 'end', type: 'end' as const, name: '结束' },
    ],
    edges: [
      { from: 'start', to: 'prd_design', condition: 'always' as const },
      { from: 'prd_design', to: 'command_build', condition: 'success' as const },
      { from: 'command_build', to: 'prd_review', condition: 'tests-passed' as const },
      { from: 'prd_review', to: 'end', condition: 'approved' as const },
      { from: 'prd_review', to: 'end', condition: 'issues-found' as const },
    ],
    runtimePolicy: {
      executionMode: 'auto' as const,
      requireApprovalBeforeWrite: false,
      requireApprovalBeforeRunCommand: true,
      commandAllowList: ['npm run build'],
      maxWorkflowIterations: 6,
    },
  };

  const payload: RuntimePayload = {
    ...config,
    providers,
    roles,
    workflows: [workflow],
    generatedAt: new Date().toISOString(),
    workspaceFolders: [process.cwd()],
    isWorkspaceTrusted: true,
  };

  const llmClient = useMockMode
    ? new MockLlmClient(payload)
    : new RuntimeLlmClient(payload);
  const engine = new WorkflowEngine(payload, llmClient);
  const waitingResult = await engine.execute(
    workflow,
    '请为一个简单的待办事项管理页面输出极简需求说明。',
    'auto',
  );

  if (
    waitingResult.status !== 'waiting' ||
    !waitingResult.executionState?.pendingApproval
  ) {
    throw new Error('工作流未按预期进入等待审批状态。');
  }

  const result = await engine.execute(
    workflow,
    '请为一个简单的待办事项管理页面输出极简需求说明。',
    'auto',
    {
      executionState: waitingResult.executionState,
      approvedNodeId: waitingResult.executionState.pendingApproval.nodeId,
      approvalInstruction: '允许执行构建命令。',
    },
  );

  if (useMockMode) {
    console.log('未检测到 SILICONFLOW_API_KEY，已切换到本地模拟模式。');
  }

  console.log(`首次状态：${waitingResult.status}`);
  console.log(waitingResult.waitingReason ?? '无等待原因');
  console.log(`状态：${result.status}`);
  console.log(result.summary);
}

void main().catch((error) => {
  console.error(error instanceof Error ? error.message : String(error));
  process.exit(1);
});