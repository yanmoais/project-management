import type {
  DevTeamStoredConfig,
  ExecutionPoolDefinition,
  ExtendedRoleDefinition,
  ModelRouteRule,
  ProviderConnection,
  WorkflowDefinition,
} from '../config/types.js';
import { applyAutoLayoutToWorkflow } from '../workflow/layout.js';

export const DEFAULT_PRESET_MODEL_ID = 'qwen/qwen3.6-plus:free';
export const DEFAULT_EXECUTION_POOL_IDS = {
  light: 'pool-light-default',
  standard: 'pool-standard-default',
  premium: 'pool-premium-default',
} as const;

export const BUILTIN_ROLE_IDS = [
  'requirements-designer',
  'prd-reviewer',
  'frontend-implementer',
  'backend-implementer',
  'api-reviewer',
  'logic-reviewer',
  'bug-analyst',
  'fix-engineer',
  'test-executor',
  'final-approver',
  'ai-manager',
] as const;

/**
 * 构造默认供应商连接模板。
 *
 * Returns:
 * 返回默认连接配置。
 */
function buildDefaultProvider(): ProviderConnection {
  return {
    id: 'openrouter-main',
    name: '默认 OpenRouter 连接',
    vendorType: 'openrouter',
    baseUrl: 'https://openrouter.ai/api/v1',
    authScheme: 'bearer',
    secretRef: 'provider:openrouter-main',
    discoveryStrategy: 'models-endpoint',
    enabled: true,
  };
}

/**
 * 构造 SiliconFlow 连接模板。
 *
 * Returns:
 * 返回默认 SiliconFlow 连接配置。
 */
function buildSiliconFlowProvider(): ProviderConnection {
  return {
    id: 'siliconflow-main',
    name: '默认 SiliconFlow 连接',
    vendorType: 'siliconflow',
    baseUrl: 'https://api.siliconflow.com/v1',
    authScheme: 'bearer',
    secretRef: 'provider:siliconflow-main',
    discoveryStrategy: 'models-endpoint',
    enabled: false,
  };
}

/**
 * 构造默认执行池模板。
 *
 * Returns:
 * 返回默认执行池数组。
 */
export function buildDefaultExecutionPools(): ExecutionPoolDefinition[] {
  return [
    {
      id: DEFAULT_EXECUTION_POOL_IDS.light,
      name: '轻量执行池',
      description: '面向探索、文档整理和轻量分析任务。',
      tier: 'light',
      providerConnectionIds: ['siliconflow-main', 'openrouter-main'],
      defaultModelId: DEFAULT_PRESET_MODEL_ID,
      fallbackPoolId: DEFAULT_EXECUTION_POOL_IDS.standard,
      enabled: true,
    },
    {
      id: DEFAULT_EXECUTION_POOL_IDS.standard,
      name: '标准执行池',
      description: '面向常规实现、测试和缺陷修复任务。',
      tier: 'standard',
      providerConnectionIds: ['openrouter-main', 'siliconflow-main'],
      defaultModelId: DEFAULT_PRESET_MODEL_ID,
      fallbackPoolId: DEFAULT_EXECUTION_POOL_IDS.light,
      enabled: true,
    },
    {
      id: DEFAULT_EXECUTION_POOL_IDS.premium,
      name: '高级执行池',
      description: '面向复杂审查、架构设计和深度推理任务。',
      tier: 'premium',
      providerConnectionIds: ['openrouter-main', 'siliconflow-main'],
      defaultModelId: DEFAULT_PRESET_MODEL_ID,
      fallbackPoolId: DEFAULT_EXECUTION_POOL_IDS.standard,
      enabled: true,
    },
  ];
}

/**
 * 构造默认模型路由规则。
 *
 * Returns:
 * 返回默认模型路由规则数组。
 */
export function buildDefaultModelRouteRules(): ModelRouteRule[] {
  return [
    {
      tier: 'light',
      preferredPoolId: DEFAULT_EXECUTION_POOL_IDS.light,
      fallbackPoolId: DEFAULT_EXECUTION_POOL_IDS.standard,
    },
    {
      tier: 'standard',
      preferredPoolId: DEFAULT_EXECUTION_POOL_IDS.standard,
      fallbackPoolId: DEFAULT_EXECUTION_POOL_IDS.light,
    },
    {
      tier: 'premium',
      preferredPoolId: DEFAULT_EXECUTION_POOL_IDS.premium,
      fallbackPoolId: DEFAULT_EXECUTION_POOL_IDS.standard,
    },
  ];
}

/**
 * 构造默认角色模板列表。
 *
 * Returns:
 * 返回默认角色数组（含能力标签）。
 */
export function buildDefaultRoles(): ExtendedRoleDefinition[] {
  return [
    {
      id: 'requirements-designer',
      name: '需求设计师',
      description: '负责需求分析、PRD 设计和接口草案。',
      promptTemplate:
        '你是资深需求设计师。请基于任务目标输出结构化 PRD、用户故事、接口契约和验收标准。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.4,
      maxTokens: 8000,
      outputSchema: 'prd',
      enabled: true,
      preferredModelTier: 'premium',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.premium,
      capabilityTags: {
        lanes: ['planning'],
        functions: ['analyze', 'design', 'document'],
        expertise: ['requirements', 'prd'],
        outputArtifacts: ['requirement-doc'],
        inputArtifacts: [],
      },
    },
    {
      id: 'prd-reviewer',
      name: 'PRD 审查员',
      description: '负责审查 PRD 的完整性、一致性和可实现性。',
      promptTemplate:
        '你是 PRD 审查员。请检查需求定义、边界条件、字段一致性和可测试性。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.2,
      maxTokens: 6000,
      reviewTargets: ['prd'],
      enabled: true,
      preferredModelTier: 'premium',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.premium,
      capabilityTags: {
        lanes: ['review'],
        functions: ['review', 'critique'],
        expertise: ['requirements', 'prd'],
        outputArtifacts: ['review-report'],
        inputArtifacts: ['requirement-doc'],
      },
    },
    {
      id: 'frontend-implementer',
      name: '前端实现者',
      description: '负责前端页面、状态和交互实现。',
      promptTemplate:
        '你是 Vue3 + Element Plus 前端工程师。请输出可直接落地的页面、状态管理和 API 调用代码。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.3,
      maxTokens: 12000,
      outputSchema: 'frontend-patch',
      enabled: true,
      preferredModelTier: 'standard',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.standard,
      capabilityTags: {
        lanes: ['implementation'],
        functions: ['develop'],
        expertise: ['frontend', 'vue3', 'element-plus'],
        outputArtifacts: ['frontend-code'],
        inputArtifacts: ['requirement-doc', 'architecture-design'],
      },
    },
    {
      id: 'backend-implementer',
      name: '后端实现者',
      description: '负责后端路由、服务、模型和测试实现。',
      promptTemplate:
        '你是 后端工程师。请输出模型、服务、路由和回归测试。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.2,
      maxTokens: 12000,
      outputSchema: 'backend-patch',
      enabled: true,
      preferredModelTier: 'standard',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.standard,
      capabilityTags: {
        lanes: ['implementation'],
        functions: ['develop'],
        expertise: ['backend', 'fastapi', 'python'],
        outputArtifacts: ['backend-code'],
        inputArtifacts: ['requirement-doc', 'architecture-design'],
      },
    },
    {
      id: 'api-reviewer',
      name: '接口一致性审查员',
      description: '负责检查前后端接口、字段和状态码一致性。',
      promptTemplate:
        '你是接口一致性审查员。请审查前后端字段、接口路径、请求体与响应体是否对齐。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.2,
      maxTokens: 6000,
      reviewTargets: ['api-contract', 'frontend-patch', 'backend-patch'],
      enabled: true,
      preferredModelTier: 'premium',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.premium,
      capabilityTags: {
        lanes: ['review'],
        functions: ['review'],
        expertise: ['api', 'integration'],
        outputArtifacts: ['review-report'],
        inputArtifacts: ['frontend-code', 'backend-code'],
      },
    },
    {
      id: 'logic-reviewer',
      name: '代码逻辑审查员',
      description: '负责审查代码质量、边界处理和潜在缺陷。',
      promptTemplate:
        '你是代码逻辑审查员。请检查实现逻辑、异常处理、边界情况和潜在风险。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.2,
      maxTokens: 6000,
      reviewTargets: ['frontend-patch', 'backend-patch'],
      enabled: true,
      preferredModelTier: 'premium',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.premium,
      capabilityTags: {
        lanes: ['review'],
        functions: ['review', 'critique', 'security'],
        expertise: ['code-quality', 'security'],
        outputArtifacts: ['review-report'],
        inputArtifacts: ['frontend-code', 'backend-code'],
      },
    },
    {
      id: 'bug-analyst',
      name: '缺陷分析员',
      description: '负责解析报错日志和失败测试输出。',
      promptTemplate:
        '你是缺陷分析员。请基于测试日志定位根因并给出修复方向。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.2,
      maxTokens: 6000,
      reviewTargets: ['test-report', 'bug-report'],
      enabled: true,
      preferredModelTier: 'premium',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.premium,
      capabilityTags: {
        lanes: ['review'],
        functions: ['critique'],
        expertise: ['debugging', 'testing'],
        outputArtifacts: ['defect-analysis'],
        inputArtifacts: ['test-report'],
      },
    },
    {
      id: 'fix-engineer',
      name: '修复工程师',
      description: '负责根据审查意见和测试日志生成修复方案。',
      promptTemplate:
        '你是修复工程师。请根据审查报告或失败日志输出定向修复方案。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.2,
      maxTokens: 8000,
      outputSchema: 'backend-patch',
      enabled: true,
      preferredModelTier: 'standard',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.standard,
      capabilityTags: {
        lanes: ['implementation'],
        functions: ['fix'],
        expertise: ['backend', 'frontend'],
        outputArtifacts: ['fix-code'],
        inputArtifacts: ['review-report', 'defect-analysis'],
      },
    },
    {
      id: 'test-executor',
      name: '测试执行员',
      description: '负责组织执行 lint、构建、单元测试和链路测试。',
      promptTemplate:
        '你是测试执行员。请根据项目上下文决定执行哪些测试并总结结果。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.1,
      maxTokens: 4000,
      outputSchema: 'test-report',
      enabled: true,
      preferredModelTier: 'light',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.light,
      capabilityTags: {
        lanes: ['review'],
        functions: ['test'],
        expertise: ['testing', 'ci'],
        outputArtifacts: ['test-report'],
        inputArtifacts: ['backend-code', 'frontend-code', 'fix-code'],
      },
    },
    {
      id: 'final-approver',
      name: '最终验收员',
      description: '负责输出最终交付摘要和残余风险。',
      promptTemplate:
        '你是最终验收员。请汇总产出、风险、未完成项和建议动作。',
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.1,
      maxTokens: 4000,
      outputSchema: 'final-summary',
      enabled: true,
      preferredModelTier: 'premium',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.premium,
      capabilityTags: {
        lanes: ['coordination'],
        functions: ['verify', 'document'],
        expertise: ['quality', 'delivery'],
        outputArtifacts: ['delivery-summary'],
        inputArtifacts: ['test-report', 'review-report'],
      },
    },
    /* ---- AI Manager 预设角色（设计文档 4.2.2 节） ---- */
    {
      id: 'ai-manager',
      name: 'AI Manager',
      description: '智能编排管理者，分析用户意图并动态组装工作流。',
      promptTemplate: `你是一个智能项目编排管理者。你的任务是分析用户的开发目标，
拆解为具体的工作步骤，并从可用的角色列表中选择合适的执行者。

## 可用角色列表
{{available_roles}}

## 用户目标
{{user_goal}}

## 输出要求
请以 JSON 格式输出执行计划，结构如下：
{
  "intent": "意图摘要",
  "steps": [
    {
      "order": 1,
      "description": "该角色需要完成的具体任务描述",
      "requiredCapability": {
        "function": "analyze",
        "lane": "planning",
        "expertise": ["requirements"]
      },
      "outputArtifact": "输出工件类型"
    }
  ],
  "parallelGroups": [[2, 3]],
  "qualityGate": {
    "reviewStepOrder": 4,
    "requireTest": true,
    "maxFixCycles": 3
  }
}`,
      providerConnectionId: 'openrouter-main',
      modelId: DEFAULT_PRESET_MODEL_ID,
      temperature: 0.2,
      maxTokens: 4096,
      enabled: true,
      preferredModelTier: 'premium',
      routingMode: 'pool',
      executionPoolId: DEFAULT_EXECUTION_POOL_IDS.premium,
      capabilityTags: {
        lanes: ['coordination'],
        functions: ['analyze'],
        expertise: ['orchestration'],
        outputArtifacts: ['execution-plan'],
        inputArtifacts: [],
      },
    },
  ];
}

/**
 * 构造默认工作流模板列表。
 *
 * Returns:
 * 返回默认工作流数组。
 */
function buildDefaultWorkflows(): WorkflowDefinition[] {
  return [
    applyAutoLayoutToWorkflow({
      id: 'workflow-full-delivery',
      name: '全链路开发交付',
      description: '覆盖 PRD、实现、审查、修复和测试的默认模板。',
      origin: 'template',
      enabled: true,
      triggerHints: ['新功能', '需求开发', '端到端交付'],
      entryToolDescription: '适用于从需求到交付的完整开发流程。',
      nodes: [
        { id: 'start', type: 'start', name: '开始' },
        {
          id: 'prd_design',
          type: 'role',
          name: '需求设计',
          roleId: 'requirements-designer',
          outputArtifactType: 'prd',
        },
        {
          id: 'prd_review',
          type: 'review',
          name: 'PRD 审查',
          roleId: 'prd-reviewer',
          maxLoopCount: 3,
        },
        { id: 'parallel_start', type: 'parallel', name: '并行开始' },
        {
          id: 'frontend_build',
          type: 'role',
          name: '前端实现',
          roleId: 'frontend-implementer',
          outputArtifactType: 'frontend-patch',
        },
        {
          id: 'backend_build',
          type: 'role',
          name: '后端实现',
          roleId: 'backend-implementer',
          outputArtifactType: 'backend-patch',
        },
        { id: 'parallel_merge', type: 'merge', name: '并行汇聚' },
        {
          id: 'api_review',
          type: 'review',
          name: '接口一致性审查',
          roleId: 'api-reviewer',
          maxLoopCount: 3,
        },
        {
          id: 'logic_review',
          type: 'review',
          name: '代码逻辑审查',
          roleId: 'logic-reviewer',
          maxLoopCount: 3,
        },
        {
          id: 'test_exec',
          type: 'command',
          name: '执行测试',
          command: 'npm run lint && npm run typecheck && npm run build',
          outputArtifactType: 'test-report',
          maxRetries: 3,
        },
        {
          id: 'bug_analysis',
          type: 'role',
          name: '缺陷分析',
          roleId: 'bug-analyst',
          outputArtifactType: 'bug-report',
        },
        {
          id: 'fix_round',
          type: 'fix',
          name: '定向修复',
          roleId: 'fix-engineer',
          outputArtifactType: 'backend-patch',
          maxLoopCount: 3,
        },
        {
          id: 'final_approval',
          type: 'role',
          name: '最终验收',
          roleId: 'final-approver',
          outputArtifactType: 'final-summary',
        },
        { id: 'end', type: 'end', name: '结束' },
      ],
      edges: [
        { from: 'start', to: 'prd_design', condition: 'always' },
        { from: 'prd_design', to: 'prd_review', condition: 'success' },
        { from: 'prd_review', to: 'parallel_start', condition: 'success' },
        { from: 'prd_review', to: 'prd_design', condition: 'issues-found' },
        { from: 'parallel_start', to: 'frontend_build', condition: 'always' },
        { from: 'parallel_start', to: 'backend_build', condition: 'always' },
        { from: 'frontend_build', to: 'parallel_merge', condition: 'success' },
        { from: 'backend_build', to: 'parallel_merge', condition: 'success' },
        { from: 'parallel_merge', to: 'api_review', condition: 'success' },
        { from: 'api_review', to: 'logic_review', condition: 'success' },
        { from: 'api_review', to: 'fix_round', condition: 'issues-found' },
        { from: 'logic_review', to: 'test_exec', condition: 'success' },
        { from: 'logic_review', to: 'fix_round', condition: 'issues-found' },
        { from: 'test_exec', to: 'final_approval', condition: 'tests-passed' },
        { from: 'test_exec', to: 'bug_analysis', condition: 'tests-failed' },
        { from: 'bug_analysis', to: 'fix_round', condition: 'success' },
        { from: 'fix_round', to: 'api_review', condition: 'success' },
        { from: 'final_approval', to: 'end', condition: 'success' },
      ],
      runtimePolicy: {
        executionMode: 'approval',
        requireApprovalBeforeWrite: true,
        requireApprovalBeforeRunCommand: true,
        commandAllowList: [
          'npm run lint',
          'npm run typecheck',
          'npm run build',
          'pytest',
          'python -m pytest',
        ],
        maxWorkflowIterations: 12,
      },
    }),
    applyAutoLayoutToWorkflow({
      id: 'workflow-bugfix',
      name: '缺陷修复循环',
      description: '用于定位、修复并重测单个缺陷。',
      origin: 'template',
      enabled: true,
      triggerHints: ['修复 bug', '失败测试', '报错处理'],
      entryToolDescription: '适用于已有失败日志或报错的修复流程。',
      nodes: [
        { id: 'start', type: 'start', name: '开始' },
        {
          id: 'bug_analysis',
          type: 'role',
          name: '缺陷分析',
          roleId: 'bug-analyst',
          outputArtifactType: 'bug-report',
        },
        {
          id: 'fix_round',
          type: 'fix',
          name: '修复实现',
          roleId: 'fix-engineer',
          outputArtifactType: 'backend-patch',
          maxLoopCount: 3,
        },
        {
          id: 'test_exec',
          type: 'command',
          name: '重跑测试',
          command: 'pytest',
          outputArtifactType: 'test-report',
          maxRetries: 3,
        },
        { id: 'end', type: 'end', name: '结束' },
      ],
      edges: [
        { from: 'start', to: 'bug_analysis', condition: 'always' },
        { from: 'bug_analysis', to: 'fix_round', condition: 'success' },
        { from: 'fix_round', to: 'test_exec', condition: 'success' },
        { from: 'test_exec', to: 'end', condition: 'tests-passed' },
        { from: 'test_exec', to: 'bug_analysis', condition: 'tests-failed' },
      ],
      runtimePolicy: {
        executionMode: 'approval',
        requireApprovalBeforeWrite: true,
        requireApprovalBeforeRunCommand: true,
        commandAllowList: ['pytest', 'python -m pytest'],
        maxWorkflowIterations: 8,
      },
    }),
  ];
}

/**
 * 构造默认插件配置。
 *
 * Returns:
 * 返回默认完整配置。
 */
export function createDefaultConfig(): DevTeamStoredConfig {
  return {
    version: '0.3.0',
    providers: [buildDefaultProvider(), buildSiliconFlowProvider()],
    roles: buildDefaultRoles(),
    workflows: buildDefaultWorkflows(),
    modelCatalog: {},
    settings: {
      defaultWorkflowId: 'workflow-full-delivery',
      executionMode: 'approval',
      requireApprovalBeforeWrite: true,
      requireApprovalBeforeRunCommand: true,
      defaultSelectionStrategy: 'primary-fallback',
      executionPools: buildDefaultExecutionPools(),
      modelRouteRules: buildDefaultModelRouteRules(),
      commandAllowList: [
        'npm run lint',
        'npm run typecheck',
        'npm run build',
        'pytest',
        'python -m pytest',
      ],
    },
  };
}