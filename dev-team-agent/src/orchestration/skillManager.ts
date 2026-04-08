/**
 * 技能管理器。
 *
 * 实现 M9 设计文档中的 3 层技能叠加系统：
 * - 执行层（主技能）：full-chain、backend-only、fix-bug、review-only 等
 * - 增强层（叠加）：parallel、git-ops、i18n 等
 * - 保障层（循环保障）：persistent 模式
 *
 * 组合公式：[执行技能] + [0-N 增强] + [可选保障]
 */

import type {
  SkillDefinition,
  SkillTier,
  SkillStack,
  SkillCondition,
} from '../config/types.js';

/* ------------------------------------------------------------------ */
/*  内置技能定义                                                        */
/* ------------------------------------------------------------------ */

/**
 * 构建内置技能列表。
 *
 * 返回：
 *   SkillDefinition[]: 内置技能定义列表。
 */
export function buildBuiltinSkills(): SkillDefinition[] {
  return [
    // ======== 执行层 ========
    {
      id: 'full-chain',
      name: '全链路开发',
      description: '需求分析 → 架构设计 → 前后端开发 → 代码审查 → 测试',
      tier: 'execution',
      triggerKeywords: ['开发', '实现', '做一个', '创建功能'],
      workflowTemplateId: 'standard',
      enabled: true,
    },
    {
      id: 'backend-only',
      name: '纯后端开发',
      description: '后端接口设计与实现',
      tier: 'execution',
      triggerKeywords: ['写接口', '后端接口', 'API实现', '后端开发'],
      workflowTemplateId: 'backend-only',
      enabled: true,
    },
    {
      id: 'frontend-only',
      name: '纯前端开发',
      description: '前端页面设计与实现',
      tier: 'execution',
      triggerKeywords: ['写页面', '前端页面', 'UI实现', '前端开发'],
      workflowTemplateId: 'frontend-only',
      enabled: true,
    },
    {
      id: 'fix-bug',
      name: '缺陷修复',
      description: '分析问题 → 修复 → 回归测试',
      tier: 'execution',
      triggerKeywords: ['修复', '修bug', '修复缺陷', '修复问题'],
      workflowTemplateId: 'fix-bug',
      enabled: true,
    },
    {
      id: 'analysis-only',
      name: '分析评估',
      description: '需求分析、可行性评估',
      tier: 'execution',
      triggerKeywords: ['分析', '评估', '可行性'],
      workflowTemplateId: 'analysis-only',
      enabled: true,
    },
    {
      id: 'review-only',
      name: '代码审查',
      description: '代码质量审查与问题发现',
      tier: 'execution',
      triggerKeywords: ['审查', 'review', '代码检查'],
      workflowTemplateId: 'review-only',
      enabled: true,
    },
    {
      id: 'prd-only',
      name: '需求文档',
      description: '编写产品需求文档',
      tier: 'execution',
      triggerKeywords: ['写需求', 'PRD', '需求文档'],
      workflowTemplateId: 'prd-only',
      enabled: true,
    },

    // ======== 增强层 ========
    {
      id: 'parallel',
      name: '最大并行',
      description: '尽可能并行执行独立任务，提升效率',
      tier: 'enhancement',
      triggerKeywords: ['并行', '同时', '最大效率'],
      promptFragment: '请尽量将独立的任务安排为并行执行，以提升整体效率。',
      enabled: true,
    },
    {
      id: 'git-ops',
      name: '原子提交',
      description: '每个步骤完成后自动进行 Git 原子提交',
      tier: 'enhancement',
      triggerKeywords: ['原子提交', 'git', '自动提交'],
      promptFragment: '每个步骤完成后，请生成对应的 Git 提交（atomic commit），提交信息使用中文。',
      hookNames: ['auto-git-commit'],
      enabled: true,
    },
    {
      id: 'i18n',
      name: '国际化',
      description: '代码产出支持国际化',
      tier: 'enhancement',
      triggerKeywords: ['国际化', 'i18n', '多语言'],
      promptFragment: '生成的代码必须支持国际化（i18n），所有用户可见文本使用 i18n key。',
      enabled: true,
    },
    {
      id: 'security',
      name: '安全审查',
      description: '增加安全审查维度',
      tier: 'enhancement',
      triggerKeywords: ['安全', '安全审查', 'security'],
      promptFragment: '请同时从安全角度审查代码，关注 OWASP Top 10 常见漏洞。',
      enabled: true,
    },

    // ======== 保障层 ========
    {
      id: 'persistent',
      name: '持久循环',
      description: '循环执行直到验证者确认通过',
      tier: 'assurance',
      triggerKeywords: ['循环', '直到通过', '持续验证', 'persistent'],
      promptFragment: '请持续迭代直到所有验证条件通过，不要中途放弃。',
      hookNames: ['persistent-loop-guard'],
      enabled: true,
    },
  ];
}

/* ------------------------------------------------------------------ */
/*  SkillManager                                                      */
/* ------------------------------------------------------------------ */

/**
 * 技能管理器。
 *
 * 功能：
 * - register/unregister：注册/注销技能
 * - compose：组合技能栈
 * - getPromptFragments：获取技能栈附加的提示词片段
 * - getHookNames：获取技能栈关联的钩子名称
 */
export class SkillManager {
  /** 技能注册表 */
  private skills: Map<string, SkillDefinition> = new Map();

  /**
   * 构造器。
   *
   * 参数：
   *   loadBuiltins (boolean): 是否加载内置技能，默认 true。
   */
  constructor(loadBuiltins: boolean = true) {
    if (loadBuiltins) {
      for (const skill of buildBuiltinSkills()) {
        this.skills.set(skill.id, skill);
      }
    }
  }

  /**
   * 注册自定义技能。
   *
   * 参数：
   *   skill (SkillDefinition): 技能定义。
   */
  register(skill: SkillDefinition): void {
    this.skills.set(skill.id, skill);
  }

  /**
   * 注销技能。
   *
   * 参数：
   *   skillId (string): 技能 ID。
   *
   * 返回：
   *   boolean: 是否注销成功。
   */
  unregister(skillId: string): boolean {
    return this.skills.delete(skillId);
  }

  /**
   * 获取指定技能。
   *
   * 参数：
   *   skillId (string): 技能 ID。
   *
   * 返回：
   *   SkillDefinition | undefined: 技能定义。
   */
  getSkill(skillId: string): SkillDefinition | undefined {
    return this.skills.get(skillId);
  }

  /**
   * 获取指定层级的所有启用技能。
   *
   * 参数：
   *   tier (SkillTier): 层级。
   *
   * 返回：
   *   SkillDefinition[]: 技能列表。
   */
  getSkillsByTier(tier: SkillTier): SkillDefinition[] {
    return [...this.skills.values()].filter(
      (s) => s.tier === tier && s.enabled,
    );
  }

  /**
   * 获取所有已注册技能。
   *
   * 返回：
   *   SkillDefinition[]: 全部技能列表。
   */
  getAllSkills(): SkillDefinition[] {
    return [...this.skills.values()];
  }

  /**
   * 组合技能栈。
   *
   * 验证组合规则：
   * 1. 必须有且仅有一个执行层技能
   * 2. 增强层技能可以 0-N 个
   * 3. 保障层技能最多一个
   *
   * 参数：
   *   executionId (string): 执行层技能 ID。
   *   enhancementIds (string[]): 增强层技能 ID 列表。
   *   assuranceId (string): 可选保障层技能 ID。
   *
   * 返回：
   *   SkillStack: 技能组合结果。
   *
   * 异常：
   *   Error: 若组合违反规则。
   */
  compose(
    executionId: string,
    enhancementIds: string[] = [],
    assuranceId?: string,
  ): SkillStack {
    // 查找并验证执行层
    const execution = this.skills.get(executionId);
    if (!execution) {
      throw new Error(`未找到执行层技能：${executionId}`);
    }
    if (execution.tier !== 'execution') {
      throw new Error(`技能"${execution.name}"不属于执行层，无法作为主技能。`);
    }
    if (!execution.enabled) {
      throw new Error(`技能"${execution.name}"已禁用。`);
    }

    // 查找并验证增强层
    const enhancements: SkillDefinition[] = [];
    for (const id of enhancementIds) {
      const skill = this.skills.get(id);
      if (!skill) {
        throw new Error(`未找到增强层技能：${id}`);
      }
      if (skill.tier !== 'enhancement') {
        throw new Error(`技能"${skill.name}"不属于增强层。`);
      }
      if (!skill.enabled) {
        continue; // 禁用的增强层静默跳过
      }
      enhancements.push(skill);
    }

    // 查找并验证保障层
    let assurance: SkillDefinition | undefined;
    if (assuranceId) {
      const skill = this.skills.get(assuranceId);
      if (!skill) {
        throw new Error(`未找到保障层技能：${assuranceId}`);
      }
      if (skill.tier !== 'assurance') {
        throw new Error(`技能"${skill.name}"不属于保障层。`);
      }
      if (skill.enabled) {
        assurance = skill;
      }
    }

    return { execution, enhancements, assurance };
  }

  /**
   * 检查技能启用条件。
   *
   * 参数：
   *   condition (SkillCondition): 条件定义。
   *   context (object): 当前环境上下文。
   *
   * 返回：
   *   boolean: 是否满足条件。
   */
  checkCondition(
    condition: SkillCondition | undefined,
    context: {
      availableFunctions?: string[];
      currentMode?: 'manual' | 'ai-manager';
      roleCount?: number;
    },
  ): boolean {
    if (!condition) {
      return true;
    }

    if (condition.requiredFunctions) {
      const available = context.availableFunctions ?? [];
      const allPresent = condition.requiredFunctions.every((f) =>
        available.includes(f),
      );
      if (!allPresent) {
        return false;
      }
    }

    if (condition.requiredMode && context.currentMode !== condition.requiredMode) {
      return false;
    }

    if (condition.minRoles && (context.roleCount ?? 0) < condition.minRoles) {
      return false;
    }

    return true;
  }

  /**
   * 获取技能栈中所有提示词片段。
   *
   * 参数：
   *   stack (SkillStack): 技能栈。
   *
   * 返回：
   *   string[]: 提示词片段列表。
   */
  getPromptFragments(stack: SkillStack): string[] {
    const fragments: string[] = [];

    if (stack.execution.promptFragment) {
      fragments.push(stack.execution.promptFragment);
    }

    for (const enhancement of stack.enhancements) {
      if (enhancement.promptFragment) {
        fragments.push(enhancement.promptFragment);
      }
    }

    if (stack.assurance?.promptFragment) {
      fragments.push(stack.assurance.promptFragment);
    }

    return fragments;
  }

  /**
   * 获取技能栈关联的所有钩子名称。
   *
   * 参数：
   *   stack (SkillStack): 技能栈。
   *
   * 返回：
   *   string[]: 钩子名称列表（去重）。
   */
  getHookNames(stack: SkillStack): string[] {
    const hooks = new Set<string>();

    for (const name of stack.execution.hookNames ?? []) {
      hooks.add(name);
    }
    for (const enhancement of stack.enhancements) {
      for (const name of enhancement.hookNames ?? []) {
        hooks.add(name);
      }
    }
    for (const name of stack.assurance?.hookNames ?? []) {
      hooks.add(name);
    }

    return [...hooks];
  }

  /**
   * 启用/禁用指定技能。
   *
   * 参数：
   *   skillId (string): 技能 ID。
   *   enabled (boolean): 是否启用。
   *
   * 返回：
   *   boolean: 操作是否成功。
   */
  setEnabled(skillId: string, enabled: boolean): boolean {
    const skill = this.skills.get(skillId);
    if (!skill) {
      return false;
    }
    skill.enabled = enabled;
    return true;
  }
}
