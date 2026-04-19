import type {
  ExecutionPlan,
  ExecutionPlanStep,
  ExtendedRoleDefinition,
} from '../config/types.js';
import type { RoleExecutionHooks, RoleExecutionResult } from '../mcp/llmClient.js';
import { RoleMatcher, type RoleMatchResult } from '../providers/roleMatcher.js';

/**
 * AI Manager 意图分析结果。
 */
export interface IntentAnalysisResult {
  /** 执行计划 */
  plan: ExecutionPlan;
  /** 每个步骤匹配到的角色 */
  matchedRoles: Map<number, RoleMatchResult | undefined>;
  /** 缺失角色的步骤及降级建议 */
  missingCapabilities: MissingCapabilityInfo[];
}

/**
 * 缺失能力信息。
 */
export interface MissingCapabilityInfo {
  /** 步骤序号 */
  stepOrder: number;
  /** 步骤描述 */
  stepDescription: string;
  /** 降级策略 */
  fallbackStrategy: 'skip' | 'self-handle' | 'prompt-user';
  /** 降级说明 */
  fallbackMessage: string;
}

/**
 * AI Manager LLM 执行器接口。
 * 用于调用大模型进行意图分析。
 */
interface AIManagerLlmExecutor {
  /**
   * 执行角色任务。
   *
   * 参数：
   *   roleId (string): 角色 ID
   *   task (string): 任务说明
   *   contextBlocks (string[]): 上下文块
   *   hooks (RoleExecutionHooks): 可选钩子
   * 返回：
   *   Promise<RoleExecutionResult>: 执行结果
   */
  executeRole(
    roleId: string,
    task: string,
    contextBlocks?: string[],
    hooks?: RoleExecutionHooks,
  ): Promise<RoleExecutionResult>;
}

/**
 * AI Manager 智能编排服务。
 *
 * 职责：
 * 1. 接收用户自然语言目标
 * 2. 调用 LLM 分析意图 → 拆解为能力需求列表
 * 3. 查询角色注册表 → 按能力标签匹配可用角色
 * 4. 输出 ExecutionPlan → 交给 DynamicWorkflowBuilder 生成 WorkflowDefinition
 */
export class AIManagerService {
  private readonly roleMatcher: RoleMatcher;

  /**
   * 初始化 AI Manager 服务。
   *
   * 参数：
   *   llmExecutor (AIManagerLlmExecutor): LLM 执行器
   */
  constructor(private readonly llmExecutor: AIManagerLlmExecutor) {
    this.roleMatcher = new RoleMatcher();
  }

  /**
   * 分析用户意图并生成执行计划。
   *
   * 参数：
   *   userGoal (string): 用户自然语言目标
   *   availableRoles (ExtendedRoleDefinition[]): 可用角色列表
   *   managerRoleId (string): AI Manager 自身角色 ID（用于调用 LLM）
   * 返回：
   *   Promise<IntentAnalysisResult>: 意图分析结果
   */
  async analyzeIntent(
    userGoal: string,
    availableRoles: ExtendedRoleDefinition[],
    managerRoleId: string,
  ): Promise<IntentAnalysisResult> {
    /* 第 1 步：构造提示词，调用 LLM 分析意图 */
    const rolesDescription = this.buildRolesDescription(availableRoles);
    const analysisPrompt = this.buildAnalysisPrompt(userGoal, rolesDescription);

    const result = await this.llmExecutor.executeRole(
      managerRoleId,
      analysisPrompt,
    );

    /* 第 2 步：解析 LLM 输出为 ExecutionPlan */
    const plan = this.parseExecutionPlan(result.content);

    /* 第 3 步：按能力标签匹配角色 */
    const requirements = plan.steps.map((step) => step.requiredCapability);
    const matchedRoles = this.roleMatcher.matchAll(requirements, availableRoles);

    /* 第 4 步：检测缺失能力并生成降级策略 */
    const missingCapabilities = this.detectMissingCapabilities(
      plan.steps,
      matchedRoles,
    );

    return {
      plan,
      matchedRoles,
      missingCapabilities,
    };
  }

  /**
   * 构建角色描述文本（供 LLM 参考）。
   *
   * 参数：
   *   roles (ExtendedRoleDefinition[]): 可用角色列表
   * 返回：
   *   string: 角色描述文本
   */
  private buildRolesDescription(roles: ExtendedRoleDefinition[]): string {
    return roles
      .filter((r) => r.enabled)
      .map((r) => {
        const tags = r.capabilityTags;
        const tagInfo = tags
          ? [
              `  功能：${tags.functions.join('、') || '未标注'}`,
              `  泳道：${tags.lanes.join('、') || '未标注'}`,
              `  专长：${tags.expertise.join('、') || '未标注'}`,
              `  输入工件：${tags.inputArtifacts.join('、') || '无'}`,
              `  输出工件：${tags.outputArtifacts.join('、') || '无'}`,
              `  模型层级：${r.preferredModelTier ?? 'standard'}`,
              `  路由模式：${r.routingMode ?? 'fixed'}`,
            ].join('；')
          : '  （无能力标签）';
        return `- ${r.name}（${r.id}）\n  ${r.description}\n${tagInfo}`;
      })
      .join('\n\n');
  }

  /**
   * 构建意图分析提示词。
   *
   * 参数：
   *   userGoal (string): 用户目标
   *   rolesDescription (string): 角色描述
   * 返回：
   *   string: 完整提示词
   */
  private buildAnalysisPrompt(
    userGoal: string,
    rolesDescription: string,
  ): string {
    return `你是一个智能项目编排管理者。你的任务是分析用户的开发目标，
拆解为具体的工作步骤，并从可用的角色列表中选择合适的执行者。

## 可用角色列表
${rolesDescription}

## 用户目标
${userGoal}

## 输出要求
请严格以 JSON 格式输出执行计划，结构如下：
{
  "intent": "意图摘要",
  "steps": [
    {
      "order": 1,
      "description": "步骤描述",
      "requiredCapability": {
        "function": "analyze|design|develop|review|test|fix|critique|verify|document|security",
        "lane": "planning|implementation|review|coordination",
        "expertise": ["领域1", "领域2"]
      },
      "inputArtifacts": ["输入工件类型"],
      "outputArtifact": "输出工件类型"
    }
  ],
  "parallelGroups": [[2, 3]],
  "qualityGate": {
    "reviewStepOrder": 4,
    "requireTest": true,
    "maxFixCycles": 3
  }
}

注意：
1. function 字段只能是以下之一：analyze、design、develop、review、test、fix、critique、verify、document、security
2. lane 字段只能是以下之一：planning、implementation、review、coordination
3. parallelGroups 中的数字代表 step 的 order，同一组内的步骤可以并行执行
4. 若步骤依赖前序角色的结果，必须在 inputArtifacts 中显式声明所需工件
5. 若存在审查步骤且后面紧跟修复步骤，应让审查通过走 approved，发现问题走 issues-found 进入修复
6. 并行步骤只能用于彼此独立、不会争抢同一份核心输出的任务
7. 请务必只输出 JSON，不要包含其他文字`;
  }

  /**
   * 解析 LLM 输出为 ExecutionPlan 对象。
   *
   * 参数：
   *   content (string): LLM 原始输出
   * 返回：
   *   ExecutionPlan: 解析后的执行计划
   */
  private parseExecutionPlan(content: string): ExecutionPlan {
    /* 提取 JSON 内容（LLM 可能在 JSON 前后添加额外文字） */
    const jsonMatch = content.match(/\{[\s\S]*\}/);
    if (!jsonMatch) {
      throw new Error('AI Manager 未返回有效的 JSON 执行计划。');
    }

    try {
      const parsed = JSON.parse(jsonMatch[0]) as Record<string, unknown>;
      return this.validateAndNormalizePlan(parsed);
    } catch (error) {
      throw new Error(
        `AI Manager 返回的 JSON 解析失败：${error instanceof Error ? error.message : '未知错误'}`,
      );
    }
  }

  /**
   * 验证并标准化执行计划。
   *
   * 参数：
   *   raw (Record<string, unknown>): 原始解析结果
   * 返回：
   *   ExecutionPlan: 标准化的执行计划
   */
  private validateAndNormalizePlan(
    raw: Record<string, unknown>,
  ): ExecutionPlan {
    const intent = typeof raw.intent === 'string' ? raw.intent : '未知意图';
    const rawSteps = Array.isArray(raw.steps) ? raw.steps : [];

    const validFunctions = new Set([
      'analyze', 'design', 'develop', 'review', 'test', 'fix', 'critique', 'verify', 'document', 'security',
    ]);
    const validLanes = new Set([
      'planning', 'implementation', 'review', 'coordination',
    ]);

    const steps: ExecutionPlanStep[] = rawSteps
      .filter((s): s is Record<string, unknown> => typeof s === 'object' && s !== null)
      .map((s, index) => {
        const cap = (s.requiredCapability ?? {}) as Record<string, unknown>;
        const funcVal = typeof cap.function === 'string' && validFunctions.has(cap.function)
          ? (cap.function as ExecutionPlanStep['requiredCapability']['function'])
          : 'develop';
        const laneVal = typeof cap.lane === 'string' && validLanes.has(cap.lane)
          ? (cap.lane as NonNullable<ExecutionPlanStep['requiredCapability']['lane']>)
          : undefined;
        const expertiseVal = Array.isArray(cap.expertise)
          ? cap.expertise.filter((e): e is string => typeof e === 'string')
          : undefined;

        return {
          order: typeof s.order === 'number' ? s.order : index + 1,
          description: typeof s.description === 'string' ? s.description : `步骤 ${index + 1}`,
          requiredCapability: {
            function: funcVal,
            lane: laneVal,
            expertise: expertiseVal,
          },
          inputArtifacts: Array.isArray(s.inputArtifacts)
            ? s.inputArtifacts.filter((a): a is string => typeof a === 'string')
            : undefined,
          outputArtifact: typeof s.outputArtifact === 'string'
            ? s.outputArtifact
            : undefined,
        };
      });

    if (steps.length === 0) {
      throw new Error('AI Manager 生成的执行计划中没有有效步骤。');
    }

    const rawParallel = Array.isArray(raw.parallelGroups) ? raw.parallelGroups : [];
    const parallelGroups: number[][] = rawParallel
      .filter((g): g is unknown[] => Array.isArray(g))
      .map((g) => g.filter((n): n is number => typeof n === 'number'));

    const rawGate = (raw.qualityGate ?? {}) as Record<string, unknown>;
    const qualityGate = {
      reviewStepOrder: typeof rawGate.reviewStepOrder === 'number'
        ? rawGate.reviewStepOrder
        : undefined,
      requireTest: typeof rawGate.requireTest === 'boolean'
        ? rawGate.requireTest
        : true,
      maxFixCycles: typeof rawGate.maxFixCycles === 'number'
        ? rawGate.maxFixCycles
        : 3,
    };

    return {
      intent,
      steps,
      parallelGroups,
      qualityGate,
    };
  }

  /**
   * 检测缺失能力并生成降级策略。
   *
   * 参数：
   *   steps (ExecutionPlanStep[]): 执行计划步骤
   *   matchedRoles (Map<number, RoleMatchResult | undefined>): 匹配结果
   * 返回：
   *   MissingCapabilityInfo[]: 缺失能力列表
   */
  private detectMissingCapabilities(
    steps: ExecutionPlanStep[],
    matchedRoles: Map<number, RoleMatchResult | undefined>,
  ): MissingCapabilityInfo[] {
    const missing: MissingCapabilityInfo[] = [];

    for (let i = 0; i < steps.length; i++) {
      const match = matchedRoles.get(i);
      if (match) {
        continue;
      }

      const step = steps[i];
      const func = step.requiredCapability.function;

      /* 根据功能类型确定降级策略 */
      let fallbackStrategy: MissingCapabilityInfo['fallbackStrategy'];
      let fallbackMessage: string;

      switch (func) {
        case 'analyze':
          fallbackStrategy = 'self-handle';
          fallbackMessage = '未找到分析角色，AI Manager 将自行输出简要需求描述。';
          break;
        case 'review':
        case 'critique':
          fallbackStrategy = 'skip';
          fallbackMessage = '未找到审查角色，将由开发角色自检（标记为"未审查"）。';
          break;
        case 'test':
          fallbackStrategy = 'skip';
          fallbackMessage = '未找到测试角色，产出将标记为"未测试"，请注意风险。';
          break;
        case 'document':
          fallbackStrategy = 'self-handle';
          fallbackMessage = '未找到文档角色，AI Manager 将先接管文档整理步骤，确保交付摘要不断档。';
          break;
        default:
          fallbackStrategy = 'prompt-user';
          fallbackMessage = `未找到 ${func} 能力的角色，请先在配置面板创建。`;
          break;
      }

      missing.push({
        stepOrder: step.order,
        stepDescription: step.description,
        fallbackStrategy,
        fallbackMessage,
      });
    }

    return missing;
  }
}
