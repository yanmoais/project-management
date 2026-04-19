/**
 * 供应商类型定义。
 */
export type VendorType =
  | 'openrouter'
  | 'openai'
  | 'anthropic'
  | 'deepseek'
  | 'siliconflow'
  | 'azure-openai'
  | 'custom-openai'
  | 'custom-http';

/**
 * 认证方式定义。
 */
export type AuthScheme = 'bearer' | 'x-api-key' | 'header-map';

/**
 * 模型发现策略定义。
 */
export type DiscoveryStrategy =
  | 'models-endpoint'
  | 'provider-adapter'
  | 'static-catalog'
  | 'manual';

/**
 * 执行模式定义。
 */
export type ExecutionMode = 'approval' | 'auto' | 'autopilot';

/**
 * 归一化执行模式值。
 *
 * Args:
 * value: 原始模式值，兼容旧版 assist。
 *
 * Returns:
 * 返回标准化后的执行模式。
 */
export function normalizeExecutionMode(value?: string): ExecutionMode {
  if (value === 'auto') {
    return 'auto';
  }

  if (value === 'autopilot') {
    return 'autopilot';
  }

  return 'approval';
}

/**
 * 获取执行模式中文标签。
 *
 * Args:
 * value: 原始模式值。
 *
 * Returns:
 * 返回模式中文标签。
 */
export function getExecutionModeLabel(value?: string): string {
  switch (normalizeExecutionMode(value)) {
    case 'auto':
      return '自动模式';
    case 'autopilot':
      return '全自动模式';
    case 'approval':
    default:
      return '审批模式';
  }
}

/**
 * 工作流条件定义。
 */
export type WorkflowCondition =
  | 'success'
  | 'failed'
  | 'issues-found'
  | 'tests-passed'
  | 'tests-failed'
  | 'approved'
  | 'always';

/**
 * 供应商连接定义。
 */
export interface ProviderConnection {
  id: string;
  name: string;
  vendorType: VendorType;
  baseUrl: string;
  authScheme: AuthScheme;
  secretRef: string;
  extraHeaders?: Record<string, string>;
  discoveryStrategy: DiscoveryStrategy;
  enabled: boolean;
}

/**
 * 模型目录条目定义。
 */
export interface ModelCatalogEntry {
  id: string;
  providerConnectionId: string;
  displayName: string;
  family?: string;
  owner?: string;
  contextWindow?: number;
  supportsChat: boolean;
  supportsVision?: boolean;
  supportsReasoning?: boolean;
  supportsToolCalling?: boolean;
  supportsStreaming?: boolean;
  tags?: string[];
  discoverySource: 'api' | 'adapter' | 'static' | 'manual';
}

/**
 * 角色定义。
 */
export interface RoleDefinition {
  id: string;
  name: string;
  description: string;
  promptTemplate: string;
  providerConnectionId: string;
  modelId: string;
  temperature: number;
  maxTokens: number;
  inputSchema?: string;
  outputSchema?: string;
  reviewTargets?: string[];
  enabled: boolean;
}

/**
 * 工作流节点坐标定义。
 */
export interface WorkflowNodePosition {
  x: number;
  y: number;
}

/**
 * 工作流节点定义。
 */
export interface WorkflowNode {
  id: string;
  type:
    | 'start'
    | 'role'
    | 'review'
    | 'decision'
    | 'parallel'
    | 'merge'
    | 'command'
    | 'fix'
    | 'approval'
    | 'end';
  name: string;
  roleId?: string;
  command?: string;
  inputMapping?: string[];
  outputArtifactType?: string;
  maxRetries?: number;
  maxLoopCount?: number;
  position?: WorkflowNodePosition;
}

/**
 * 工作流边定义。
 */
export interface WorkflowEdge {
  from: string;
  to: string;
  condition: WorkflowCondition;
}

/**
 * 运行策略定义。
 */
export interface RuntimePolicy {
  executionMode: ExecutionMode;
  requireApprovalBeforeWrite: boolean;
  requireApprovalBeforeRunCommand: boolean;
  commandAllowList: string[];
  maxWorkflowIterations: number;
}

/**
 * 工作流来源定义。
 */
export type WorkflowOrigin = 'template' | 'composer';

/**
 * 工作流定义。
 */
export interface WorkflowDefinition {
  id: string;
  name: string;
  description: string;
  origin?: WorkflowOrigin;
  enabled?: boolean;
  triggerHints: string[];
  entryToolDescription: string;
  nodes: WorkflowNode[];
  edges: WorkflowEdge[];
  runtimePolicy: RuntimePolicy;
}

/**
 * 工作流工件定义。
 */
export interface WorkflowArtifact {
  id: string;
  type: string;
  producerNodeId: string;
  content: string;
  metadata?: Record<string, string>;
}

/**
 * 等待人工确认的上下文定义。
 */
export interface WorkflowPendingApproval {
  nodeId: string;
  nodeName: string;
  approvalType: 'approval-node' | 'command';
  reason: string;
  command?: string;
}

/**
 * 工作流恢复执行状态定义。
 */
export interface WorkflowExecutionState {
  queue: string[];
  logs: string[];
  artifacts: WorkflowArtifact[];
  totalStepCount: number;
  visitCounts: Record<string, number>;
  mergeArrivals: Record<string, string[]>;
  pendingApproval?: WorkflowPendingApproval;
}

/**
 * 工作流运行结果定义。
 */
export interface WorkflowRunResult {
  status: 'planned' | 'waiting' | 'completed' | 'failed';
  summary: string;
  artifacts: WorkflowArtifact[];
  waitingReason?: string;
  executionState?: WorkflowExecutionState;
}

/**
 * 插件设置定义。
 */
export interface DevTeamSettings {
  defaultWorkflowId: string;
  executionMode: ExecutionMode;
  requireApprovalBeforeWrite: boolean;
  requireApprovalBeforeRunCommand: boolean;
  commandAllowList: string[];
  defaultSelectionStrategy: ProviderSelectionStrategy;
  executionPools: ExecutionPoolDefinition[];
  modelRouteRules: ModelRouteRule[];
}

/**
 * 存储配置定义。
 */
export interface DevTeamStoredConfig {
  version: string;
  providers: ProviderConnection[];
  roles: ExtendedRoleDefinition[];
  workflows: WorkflowDefinition[];
  modelCatalog: Record<string, ModelCatalogEntry[]>;
  settings: DevTeamSettings;
}

/**
 * 运行时连接定义。
 */
export interface ResolvedProviderConnection extends ProviderConnection {
  apiKey?: string;
}

/**
 * 运行时配置定义。
 */
export interface RuntimePayload
  extends Omit<DevTeamStoredConfig, 'providers'> {
  providers: ResolvedProviderConnection[];
  generatedAt: string;
  workspaceFolders: string[];
  isWorkspaceTrusted: boolean;
}

/**
 * 连接测试结果定义。
 */
export interface ConnectionCheckResult {
  connectionId: string;
  success: boolean;
  message: string;
}

/* ========================================================================
 * M0 - 供应商管理层扩展类型
 * ======================================================================== */

/**
 * 模型层级定义。
 * light: 轻量级任务（日志摘要、格式化等），优先低成本模型。
 * standard: 标准任务（代码生成、审查等），平衡质量与成本。
 * premium: 高级任务（架构设计、复杂分析等），使用最强模型。
 */
export type ModelTier = 'light' | 'standard' | 'premium';

/**
 * 供应商配额快照定义。
 */
export interface ProviderQuota {
  /** 供应商连接 ID */
  connectionId: string;
  /** 当前已使用请求数 */
  usedRequests: number;
  /** 配额上限（0 表示无限制） */
  maxRequests: number;
  /** 已使用 Token 数 */
  usedTokens: number;
  /** Token 上限（0 表示无限制） */
  maxTokens: number;
  /** 配额重置时间（ISO 字符串） */
  resetAt?: string;
  /** 最后更新时间戳 */
  lastUpdatedAt: number;
}

/**
 * 供应商选择策略定义。
 * round-robin: 轮询分配。
 * least-used: 最少使用优先。
 * primary-fallback: 主连接优先，配额不足时回退。
 */
export type ProviderSelectionStrategy =
  | 'round-robin'
  | 'least-used'
  | 'primary-fallback';

/**
 * 供应商管理器配置定义。
 */
export interface ProviderManagerConfig {
  /** 主连接 ID */
  primaryConnectionId: string;
  /** 备连接 ID（可选） */
  secondaryConnectionId?: string;
  /** 选择策略 */
  selectionStrategy: ProviderSelectionStrategy;
  /** 配额低水位警告阈值（百分比，如 20 表示剩余 20% 时告警） */
  quotaWarningThreshold: number;
  /** 配额耗尽时是否自动切换 */
  autoSwitchOnQuotaExhausted: boolean;
}

/**
 * 模型路由规则定义。
 */
export interface ModelRouteRule {
  /** 模型层级 */
  tier: ModelTier;
  /** 首选执行池 ID */
  preferredPoolId?: string;
  /** 首选连接 ID */
  preferredConnectionId?: string;
  /** 首选模型 ID */
  preferredModelId?: string;
  /** 回退执行池 ID */
  fallbackPoolId?: string;
  /** 回退连接 ID */
  fallbackConnectionId?: string;
  /** 回退模型 ID */
  fallbackModelId?: string;
}

/**
 * 执行池定义。
 *
 * 用于把多个连接组织为轻量 / 标准 / 高级执行层，
 * 供运行时路由和并行调度统一复用。
 */
export interface ExecutionPoolDefinition {
  /** 执行池 ID */
  id: string;
  /** 执行池名称 */
  name: string;
  /** 执行池说明 */
  description: string;
  /** 对应模型层级 */
  tier: ModelTier;
  /** 池内连接 ID 列表，按优先级排序 */
  providerConnectionIds: string[];
  /** 默认模型 ID */
  defaultModelId: string;
  /** 回退池 ID（可选） */
  fallbackPoolId?: string;
  /** 是否启用 */
  enabled: boolean;
}

/**
 * 角色路由模式定义。
 */
export type RoleRoutingMode = 'fixed' | 'pool';

/**
 * 供应商选择结果定义。
 */
export interface ProviderSelection {
  /** 选中的连接 */
  connection: ResolvedProviderConnection;
  /** 选中的模型 ID */
  modelId: string;
  /** 实际路由模式 */
  routingMode?: RoleRoutingMode;
  /** 实际命中的执行池 ID */
  executionPoolId?: string;
  /** 实际命中的执行池名称 */
  executionPoolName?: string;
  /** 选择原因 */
  reason: string;
}

/* ========================================================================
 * M1 - 角色能力标签扩展类型
 * ======================================================================== */

/**
 * 角色能力标签。
 * 用于 AI Manager 按能力匹配角色，而非硬编码角色 ID。
 */
export interface RoleCapabilityTags {
  /** 所属泳道 */
  lanes: Array<'planning' | 'implementation' | 'review' | 'coordination'>;
  /** 功能标签 */
  functions: Array<'analyze' | 'design' | 'develop' | 'review' | 'test' | 'fix' | 'critique' | 'verify' | 'document' | 'security'>;
  /** 专长领域 */
  expertise: string[];
  /** 输出工件类型 */
  outputArtifacts: string[];
  /** 输入工件类型 */
  inputArtifacts: string[];
}

/**
 * 扩展角色定义（含能力标签和模型层级）。
 * 继承现有 RoleDefinition，向后兼容。
 */
export interface ExtendedRoleDefinition extends RoleDefinition {
  /** 能力标签（AI Manager 用于动态匹配） */
  capabilityTags?: RoleCapabilityTags;
  /** 推荐模型层级 */
  preferredModelTier?: ModelTier;
  /** 路由模式：固定连接或执行池 */
  routingMode?: RoleRoutingMode;
  /** 执行池 ID（routingMode=pool 时使用） */
  executionPoolId?: string;
}

/**
 * AI Manager 能力需求定义。
 * AI Manager 意图分析后输出的单条能力需求。
 */
export interface CapabilityRequirement {
  /** 功能需求 */
  function: RoleCapabilityTags['functions'][number];
  /** 泳道偏好（可选） */
  lane?: RoleCapabilityTags['lanes'][number];
  /** 专长需求（可选） */
  expertise?: string[];
}

/**
 * AI Manager 执行计划定义。
 * AI Manager 分析用户意图后输出的结构化执行计划。
 */
export interface ExecutionPlan {
  /** 意图摘要 */
  intent: string;
  /** 步骤列表 */
  steps: ExecutionPlanStep[];
  /** 可并行的步骤组（每组内可并行） */
  parallelGroups: number[][];
  /** 质量门禁配置 */
  qualityGate?: {
    /** 审查步骤序号 */
    reviewStepOrder?: number;
    /** 是否强制测试 */
    requireTest?: boolean;
    /** 最大修复轮次 */
    maxFixCycles: number;
  };
}

/**
 * 执行计划步骤定义。
 */
export interface ExecutionPlanStep {
  /** 步骤序号 */
  order: number;
  /** 步骤描述 */
  description: string;
  /** 所需能力 */
  requiredCapability: CapabilityRequirement;
  /** 输入工件类型 */
  inputArtifacts?: string[];
  /** 输出工件类型 */
  outputArtifact?: string;
}

/* ========================================================================
 * M4 - Hooks 质量门禁扩展类型
 * ======================================================================== */

/**
 * 钩子事件类型定义。
 */
export type HookEvent =
  | 'pipeline:started'
  | 'pipeline:completed'
  | 'pipeline:failed'
  | 'node:pre-execute'
  | 'node:post-execute'
  | 'node:completion-check'
  | 'artifact:produced'
  | 'artifact:consumed'
  | 'loop:iteration'
  | 'loop:max-reached'
  | 'provider:switched'
  | 'provider:quota-low';

/**
 * 钩子处理动作定义。
 */
export type HookAction = 'continue' | 'abort' | 'retry';

/**
 * 钩子上下文定义。
 */
export interface HookContext {
  /** 事件类型 */
  event: HookEvent;
  /** 工作流 ID */
  workflowId: string;
  /** 当前节点 ID（如适用） */
  nodeId?: string;
  /** 当前角色 ID（如适用） */
  roleId?: string;
  /** 当前工件列表 */
  artifacts: WorkflowArtifact[];
  /** 额外元数据 */
  metadata?: Record<string, unknown>;
}

/**
 * 钩子定义。
 */
export interface HookDefinition {
  /** 钩子名称 */
  name: string;
  /** 监听的事件 */
  event: HookEvent;
  /** 是否启用 */
  enabled: boolean;
  /** 优先级（数值越小越先执行） */
  priority: number;
}

/* ================================================================ */
/*  M6: UI 集成 — 流水线状态与 Webview 消息协议                       */
/* ================================================================ */

/**
 * 节点执行状态定义。
 */
export type NodeStatus =
  | 'pending'     // 等待执行
  | 'running'     // 执行中
  | 'completed'   // 已完成
  | 'failed'      // 失败
  | 'skipped'     // 已跳过
  | 'waiting';    // 等待人工审批

/**
 * 流水线节点状态快照。
 */
export interface PipelineNodeSnapshot {
  /** 节点 ID */
  nodeId: string;
  /** 节点名称 */
  nodeName: string;
  /** 节点类型 */
  nodeType: WorkflowNode['type'];
  /** 当前状态 */
  status: NodeStatus;
  /** 绑定角色名称 */
  roleName?: string;
  /** 使用的供应商名称 */
  providerName?: string;
  /** 使用的模型 ID */
  modelId?: string;
  /** 输出摘要 */
  outputPreview?: string;
  /** 开始时间（ISO 字符串） */
  startedAt?: string;
  /** 完成时间（ISO 字符串） */
  completedAt?: string;
}

/**
 * 流水线整体状态快照。
 */
export interface PipelineStatusSnapshot {
  /** 流水线 ID（即 workflowRunId） */
  pipelineId: string;
  /** 工作流名称 */
  workflowName: string;
  /** 用户目标 */
  goal: string;
  /** 编排模式（手动/AI 管理） */
  mode: 'manual' | 'ai-manager';
  /** 整体状态 */
  status: 'planned' | 'running' | 'waiting' | 'completed' | 'failed';
  /** 各节点状态 */
  nodes: PipelineNodeSnapshot[];
  /** 总步数 */
  totalSteps: number;
  /** 已完成步数 */
  completedSteps: number;
  /** 开始时间 */
  startedAt: string;
  /** 最后更新时间 */
  updatedAt: string;
}

/**
 * 供应商状态快照（用于 UI 展示）。
 */
export interface ProviderStatusSnapshot {
  /** 连接 ID */
  connectionId: string;
  /** 连接名称 */
  connectionName: string;
  /** 已用请求数 */
  usedRequests: number;
  /** 最大请求数 */
  maxRequests: number;
  /** 已用 Token 数 */
  usedTokens: number;
  /** 最大 Token 数 */
  maxTokens: number;
  /** 使用率百分比（0-100） */
  usagePercent: number;
  /** 是否可用 */
  available: boolean;
}

/**
 * 工件摘要信息（用于 UI 展示）。
 */
export interface ArtifactSummary {
  /** 工件 ID */
  id: string;
  /** 工件类型 */
  type: string;
  /** 生产者节点 ID */
  producerNodeId: string;
  /** 生产者节点名称 */
  producerNodeName: string;
  /** 内容预览 */
  contentPreview: string;
  /** 产出时间 */
  producedAt: string;
}

/**
 * Webview 扩展通信消息类型（扩展 → Webview 方向）。
 *
 * 用于从扩展向 Webview 推送实时状态更新。
 */
export type WebviewPushMessage =
  | { type: 'pipeline:status-update'; pipeline: PipelineStatusSnapshot }
  | { type: 'node:output-delta'; nodeId: string; roleName: string; delta: string }
  | { type: 'node:status-change'; nodeId: string; status: NodeStatus }
  | { type: 'artifact:produced'; artifact: ArtifactSummary }
  | { type: 'provider:status'; providers: ProviderStatusSnapshot[] };

/**
 * Webview 用户交互消息类型（Webview → 扩展方向）。
 *
 * 用于从 Webview 向扩展发送用户操作。
 */
export type WebviewUserMessage =
  | { type: 'user:send-message'; content: string; workflowId?: string; mode?: 'manual' | 'ai-manager' }
  | { type: 'user:intervene'; nodeId: string; action: 'approve' | 'reject' | 'retry' | 'skip'; message?: string }
  | { type: 'user:switch-mode'; mode: 'manual' | 'ai-manager' }
  | { type: 'user:cancel-pipeline'; pipelineId: string };

/* ================================================================ */
/*  M9: 技能系统类型定义                                              */
/* ================================================================ */

/**
 * 技能层级定义。
 */
export type SkillTier =
  | 'execution'   // 执行层（主技能，每次只能有一个）
  | 'enhancement' // 增强层（可叠加 0-N 个）
  | 'assurance';  // 保障层（可选，最多一个）

/**
 * 技能定义。
 */
export interface SkillDefinition {
  /** 技能 ID */
  id: string;
  /** 技能显示名 */
  name: string;
  /** 技能描述 */
  description: string;
  /** 所属层级 */
  tier: SkillTier;
  /** 触发关键词（正则表达式字符串数组） */
  triggerKeywords: string[];
  /** 启用条件（可选） */
  enabledWhen?: SkillCondition;
  /** 关联的工作流模板 ID（执行层技能） */
  workflowTemplateId?: string;
  /** 技能附加的提示词片段（增强/保障层） */
  promptFragment?: string;
  /** 技能附加的钩子名称列表 */
  hookNames?: string[];
  /** 是否默认启用 */
  enabled: boolean;
}

/**
 * 技能启用条件。
 */
export interface SkillCondition {
  /** 要求存在的角色能力标签 */
  requiredFunctions?: string[];
  /** 要求的编排模式 */
  requiredMode?: 'manual' | 'ai-manager';
  /** 最小角色数 */
  minRoles?: number;
}

/**
 * 技能组合结果。
 *
 * 公式：[执行技能] + [0-N 增强] + [可选保障]
 */
export interface SkillStack {
  /** 执行层技能（必需） */
  execution: SkillDefinition;
  /** 增强层技能（0-N 个） */
  enhancements: SkillDefinition[];
  /** 保障层技能（可选） */
  assurance?: SkillDefinition;
}