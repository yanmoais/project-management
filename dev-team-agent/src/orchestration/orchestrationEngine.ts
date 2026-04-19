import type {
  ExecutionMode,
  ExtendedRoleDefinition,
  WorkflowDefinition,
  WorkflowRunResult,
} from '../config/types.js';
import type { WorkflowNodeEventReporter } from '../mcp/workflowEngine.js';
import type { RoleMatchResult } from '../providers/roleMatcher.js';
import { WorkflowEngine } from '../mcp/workflowEngine.js';
import { AIManagerService, type IntentAnalysisResult } from './aiManagerService.js';
import { DynamicWorkflowBuilder } from './dynamicWorkflowBuilder.js';

/**
 * 编排模式定义。
 */
export type OrchestrationMode = 'manual' | 'ai-manager';

/**
 * 编排引擎执行上下文。
 */
export interface OrchestrationContext {
  /** 用户目标 */
  goal: string;
  /** 执行模式 */
  executionMode: ExecutionMode;
  /** 事件回调（可选） */
  reporter?: WorkflowNodeEventReporter;
  /** 是否在执行前展示计划供用户确认（仅 ai-manager 模式） */
  showPlanForApproval?: boolean;
  /** 确认回调（返回 true 表示用户确认） */
  onPlanReady?: (plan: IntentAnalysisResult, workflow: WorkflowDefinition) => Promise<boolean>;
}

/**
 * 编排引擎。
 *
 * 统一入口，根据模式决定执行路径：
 * - manual 模式：直接使用已有工作流定义交给 WorkflowEngine 执行
 * - ai-manager 模式：用户输入自然语言 → AI Manager 意图分析 → 角色匹配 → 动态生成工作流 → 执行
 *
 * 无论哪种模式，最终都生成标准 WorkflowDefinition，由 WorkflowEngine 统一执行。
 */
export class OrchestrationEngine {
  private readonly dynamicBuilder: DynamicWorkflowBuilder;

  /**
   * 初始化编排引擎。
   *
   * 参数：
   *   workflowEngine (WorkflowEngine): 现有工作流执行引擎
   *   aiManager (AIManagerService): AI Manager 服务
   *   availableRoles (ExtendedRoleDefinition[]): 可用角色列表
   *   managerRoleId (string): AI Manager 使用的角色 ID
   */
  constructor(
    private readonly workflowEngine: WorkflowEngine,
    private readonly aiManager: AIManagerService,
    private availableRoles: ExtendedRoleDefinition[],
    private managerRoleId: string,
  ) {
    this.dynamicBuilder = new DynamicWorkflowBuilder();
  }

  /**
   * 更新可用角色列表。
   *
   * 参数：
   *   roles (ExtendedRoleDefinition[]): 最新角色列表
   * 返回：
   *   void
   */
  updateRoles(roles: ExtendedRoleDefinition[]): void {
    this.availableRoles = roles;
  }

  /**
   * 更新 AI Manager 角色 ID。
   *
   * 参数：
   *   roleId (string): 新的 AI Manager 角色 ID
   * 返回：
   *   void
   */
  updateManagerRoleId(roleId: string): void {
    this.managerRoleId = roleId;
  }

  /**
   * 统一执行入口。
   *
   * 参数：
   *   mode (OrchestrationMode): 编排模式
   *   input (string | WorkflowDefinition): 用户目标（ai-manager）或已有工作流（manual）
   *   context (OrchestrationContext): 执行上下文
   * 返回：
   *   Promise<WorkflowRunResult>: 执行结果
   */
  async execute(
    mode: OrchestrationMode,
    input: string | WorkflowDefinition,
    context: OrchestrationContext,
  ): Promise<WorkflowRunResult> {
    let workflow: WorkflowDefinition;

    if (mode === 'ai-manager' && typeof input === 'string') {
      /* AI Manager 模式：动态生成工作流 */
      const analysisResult = await this.aiManager.analyzeIntent(
        input,
        this.availableRoles,
        this.managerRoleId,
      );

      /* 检查是否存在致命的缺失能力（需要用户干预的） */
      const criticalMissing = analysisResult.missingCapabilities.filter(
        (m) => m.fallbackStrategy === 'prompt-user',
      );
      if (criticalMissing.length > 0) {
        const missingMessages = criticalMissing
          .map((m) => `步骤 ${m.stepOrder}：${m.fallbackMessage}`)
          .join('\n');
        return {
          status: 'failed',
          summary: `AI Manager 检测到以下关键能力缺失，无法继续：\n${missingMessages}`,
          artifacts: [],
        };
      }

      /* 动态生成工作流 */
      const resolvedMatches = this.resolveExecutableMatches(analysisResult);
      workflow = this.dynamicBuilder.buildWorkflow(
        analysisResult.plan,
        resolvedMatches,
        context.goal,
      );

      /* 可选：展示计划供用户确认 */
      if (context.showPlanForApproval && context.onPlanReady) {
        const approved = await context.onPlanReady(analysisResult, workflow);
        if (!approved) {
          return {
            status: 'planned',
            summary: '用户取消了 AI Manager 生成的执行计划。',
            artifacts: [],
          };
        }
      }
    } else if (typeof input !== 'string') {
      /* 手动模式：直接使用已有工作流 */
      workflow = input;
    } else {
      return {
        status: 'failed',
        summary: '手动模式下必须提供 WorkflowDefinition 对象。',
        artifacts: [],
      };
    }

    /* 统一交给现有 WorkflowEngine 执行 */
    return this.workflowEngine.execute(
      workflow,
      context.goal,
      context.executionMode,
      undefined,
      context.reporter,
    );
  }

  /**
   * 仅生成执行计划（不执行），用于预览。
   *
   * 参数：
   *   userGoal (string): 用户目标
   * 返回：
   *   Promise<{ plan: IntentAnalysisResult; workflow: WorkflowDefinition }>: 计划与工作流
   */
  async preview(
    userGoal: string,
  ): Promise<{
    plan: IntentAnalysisResult;
    workflow: WorkflowDefinition;
  }> {
    const plan = await this.aiManager.analyzeIntent(
      userGoal,
      this.availableRoles,
      this.managerRoleId,
    );

    const resolvedMatches = this.resolveExecutableMatches(plan);
    const workflow = this.dynamicBuilder.buildWorkflow(
      plan.plan,
      resolvedMatches,
      userGoal,
    );

    return { plan, workflow };
  }

  /**
   * 把 AI Manager 的降级策略真正映射为可执行角色分配。
   *
   * Args:
   * analysisResult: AI Manager 分析结果。
   *
   * Returns:
   * 返回可直接用于构建工作流的角色匹配结果。
   */
  private resolveExecutableMatches(
    analysisResult: IntentAnalysisResult,
  ): Map<number, RoleMatchResult | undefined> {
    const resolved = new Map<number, RoleMatchResult | undefined>(
      analysisResult.matchedRoles,
    );
    const managerRole = this.availableRoles.find(
      (item) => item.id === this.managerRoleId,
    );

    if (!managerRole) {
      return resolved;
    }

    for (const missing of analysisResult.missingCapabilities) {
      if (missing.fallbackStrategy !== 'self-handle') {
        continue;
      }

      const stepIndex = analysisResult.plan.steps.findIndex(
        (step) => step.order === missing.stepOrder,
      );
      if (stepIndex < 0 || resolved.get(stepIndex)) {
        continue;
      }

      resolved.set(stepIndex, {
        role: managerRole,
        score: 0,
        reason: `AI Manager 接管缺失能力：${missing.fallbackMessage}`,
      });
    }

    return resolved;
  }
}
