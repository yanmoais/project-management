import type {
  CapabilityRequirement,
  ExtendedRoleDefinition,
  RoleCapabilityTags,
} from '../config/types.js';

/**
 * 角色匹配结果定义。
 */
export interface RoleMatchResult {
  /** 匹配到的角色 */
  role: ExtendedRoleDefinition;
  /** 匹配分数（0-100） */
  score: number;
  /** 匹配原因说明 */
  reason: string;
}

/**
 * 角色匹配器。
 *
 * 根据 AI Manager 的能力需求，从角色注册表中按 capabilityTags 查找最佳匹配角色。
 * 匹配算法基于多维度加权打分：
 * - 功能标签匹配（权重最高）
 * - 泳道匹配
 * - 专长匹配
 * - 工件类型匹配
 */
export class RoleMatcher {
  /** 功能标签匹配权重 */
  private static readonly FUNCTION_WEIGHT = 40;
  /** 泳道匹配权重 */
  private static readonly LANE_WEIGHT = 20;
  /** 专长匹配权重 */
  private static readonly EXPERTISE_WEIGHT = 25;
  /** 启用状态权重 */
  private static readonly ENABLED_WEIGHT = 15;

  /**
   * 按能力需求查找最佳匹配角色。
   *
   * 参数：
   *   requirement (CapabilityRequirement): 单条能力需求
   *   availableRoles (ExtendedRoleDefinition[]): 可用角色列表
   * 返回：
   *   ExtendedRoleDefinition | undefined: 最佳匹配角色，无匹配时返回 undefined
   */
  findBestMatch(
    requirement: CapabilityRequirement,
    availableRoles: ExtendedRoleDefinition[],
  ): ExtendedRoleDefinition | undefined {
    const results = this.findAllMatches(requirement, availableRoles);
    return results.length > 0 ? results[0].role : undefined;
  }

  /**
   * 按能力需求查找所有匹配角色并排序。
   *
   * 参数：
   *   requirement (CapabilityRequirement): 单条能力需求
   *   availableRoles (ExtendedRoleDefinition[]): 可用角色列表
   * 返回：
   *   RoleMatchResult[]: 按分数降序排列的匹配结果列表
   */
  findAllMatches(
    requirement: CapabilityRequirement,
    availableRoles: ExtendedRoleDefinition[],
  ): RoleMatchResult[] {
    const results: RoleMatchResult[] = [];

    for (const role of availableRoles) {
      const tags = role.capabilityTags;
      if (!tags) {
        continue;
      }

      const score = this.calculateMatchScore(requirement, tags, role.enabled);
      if (score > 0) {
        results.push({
          role,
          score,
          reason: this.buildMatchReason(requirement, tags, score),
        });
      }
    }

    /* 按分数降序排列 */
    results.sort((a, b) => b.score - a.score);
    return results;
  }

  /**
   * 批量匹配多条能力需求。
   * 返回每条需求对应的最佳匹配，同一角色可被多条需求复用。
   *
   * 参数：
   *   requirements (CapabilityRequirement[]): 能力需求列表
   *   availableRoles (ExtendedRoleDefinition[]): 可用角色列表
   * 返回：
   *   Map<number, RoleMatchResult | undefined>: 步骤序号 → 匹配结果
   */
  matchAll(
    requirements: CapabilityRequirement[],
    availableRoles: ExtendedRoleDefinition[],
  ): Map<number, RoleMatchResult | undefined> {
    const resultMap = new Map<number, RoleMatchResult | undefined>();

    for (let i = 0; i < requirements.length; i++) {
      const matches = this.findAllMatches(requirements[i], availableRoles);
      resultMap.set(i, matches.length > 0 ? matches[0] : undefined);
    }

    return resultMap;
  }

  /**
   * 计算角色与需求的匹配分数。
   *
   * 参数：
   *   requirement (CapabilityRequirement): 能力需求
   *   tags (RoleCapabilityTags): 角色能力标签
   *   enabled (boolean): 角色是否启用
   * 返回：
   *   number: 0-100 的匹配分数
   */
  private calculateMatchScore(
    requirement: CapabilityRequirement,
    tags: RoleCapabilityTags,
    enabled: boolean,
  ): number {
    let score = 0;

    /* 功能标签匹配（核心维度） */
    if (tags.functions.includes(requirement.function)) {
      score += RoleMatcher.FUNCTION_WEIGHT;
    } else {
      /* 功能不匹配直接返回 0 */
      return 0;
    }

    /* 泳道匹配 */
    if (requirement.lane && tags.lanes.includes(requirement.lane)) {
      score += RoleMatcher.LANE_WEIGHT;
    } else if (!requirement.lane) {
      /* 需求未指定泳道，给部分分 */
      score += RoleMatcher.LANE_WEIGHT * 0.5;
    }

    /* 专长匹配 */
    if (requirement.expertise && requirement.expertise.length > 0) {
      const matchedCount = requirement.expertise.filter((exp) =>
        tags.expertise.includes(exp),
      ).length;
      const ratio = matchedCount / requirement.expertise.length;
      score += RoleMatcher.EXPERTISE_WEIGHT * ratio;
    } else {
      /* 需求未指定专长，给部分分 */
      score += RoleMatcher.EXPERTISE_WEIGHT * 0.5;
    }

    /* 启用状态加分 */
    if (enabled) {
      score += RoleMatcher.ENABLED_WEIGHT;
    }

    return Math.round(score);
  }

  /**
   * 构建匹配原因说明。
   *
   * 参数：
   *   requirement (CapabilityRequirement): 能力需求
   *   tags (RoleCapabilityTags): 角色能力标签
   *   score (number): 匹配分数
   * 返回：
   *   string: 匹配原因说明
   */
  private buildMatchReason(
    requirement: CapabilityRequirement,
    tags: RoleCapabilityTags,
    score: number,
  ): string {
    const parts: string[] = [`分数 ${score}`];

    if (tags.functions.includes(requirement.function)) {
      parts.push(`功能匹配：${requirement.function}`);
    }

    if (requirement.lane && tags.lanes.includes(requirement.lane)) {
      parts.push(`泳道匹配：${requirement.lane}`);
    }

    if (requirement.expertise && requirement.expertise.length > 0) {
      const matched = requirement.expertise.filter((exp) =>
        tags.expertise.includes(exp),
      );
      if (matched.length > 0) {
        parts.push(`专长匹配：${matched.join('、')}`);
      }
    }

    return parts.join('，');
  }
}
