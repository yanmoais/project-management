/**
 * 关键词检测器。
 *
 * 从用户输入中检测意图关键词并自动激活对应技能/流水线。
 *
 * 对应 M9 设计文档中的 8.2「关键词触发」机制。
 */

import type { SkillDefinition, SkillStack } from '../config/types.js';
import type { SkillManager } from './skillManager.js';

/* ------------------------------------------------------------------ */
/*  类型定义                                                            */
/* ------------------------------------------------------------------ */

/**
 * 关键词检测结果。
 */
export interface KeywordDetectionResult {
  /** 匹配到的执行层技能（优先级最高的） */
  executionSkill?: SkillDefinition;
  /** 匹配到的增强层技能列表 */
  enhancementSkills: SkillDefinition[];
  /** 匹配到的保障层技能 */
  assuranceSkill?: SkillDefinition;
  /** 所有匹配到的关键词 */
  matchedKeywords: string[];
  /** 置信度百分比（0-100） */
  confidence: number;
}

/* ------------------------------------------------------------------ */
/*  KeywordDetector                                                   */
/* ------------------------------------------------------------------ */

/**
 * 关键词检测器。
 *
 * 功能：
 * - detect：从用户输入中检测意图关键词
 * - autoCompose：自动组合检测到的技能栈
 */
export class KeywordDetector {
  /** 技能管理器 */
  private readonly skillManager: SkillManager;

  /** 编译后的关键词模式缓存：技能 ID → 正则列表 */
  private patternCache: Map<string, RegExp[]> = new Map();

  /**
   * 构造器。
   *
   * 参数：
   *   skillManager (SkillManager): 技能管理器实例。
   */
  constructor(skillManager: SkillManager) {
    this.skillManager = skillManager;
    this.buildPatternCache();
  }

  /**
   * 从用户输入中检测意图关键词。
   *
   * 参数：
   *   input (string): 用户输入文本。
   *
   * 返回：
   *   KeywordDetectionResult: 检测结果。
   */
  detect(input: string): KeywordDetectionResult {
    const normalizedInput = input.toLowerCase().trim();
    const matchedKeywords: string[] = [];

    let bestExecutionSkill: SkillDefinition | undefined;
    let bestExecutionScore = 0;

    const matchedEnhancements: SkillDefinition[] = [];
    let matchedAssurance: SkillDefinition | undefined;

    const allSkills = this.skillManager.getAllSkills().filter((s) => s.enabled);

    for (const skill of allSkills) {
      const patterns = this.patternCache.get(skill.id) ?? [];
      let matched = false;

      for (const pattern of patterns) {
        const match = normalizedInput.match(pattern);
        if (match) {
          matched = true;
          matchedKeywords.push(match[0]);
        }
      }

      if (!matched) {
        continue;
      }

      switch (skill.tier) {
        case 'execution': {
          // 选择关键词匹配最具体的执行层技能（匹配字数越多越优先）
          const score = this.calculateMatchScore(normalizedInput, patterns);
          if (score > bestExecutionScore) {
            bestExecutionScore = score;
            bestExecutionSkill = skill;
          }
          break;
        }
        case 'enhancement':
          matchedEnhancements.push(skill);
          break;
        case 'assurance':
          matchedAssurance = skill;
          break;
      }
    }

    // 计算整体置信度
    const confidence = this.calculateConfidence(
      normalizedInput,
      bestExecutionSkill,
      matchedKeywords,
    );

    return {
      executionSkill: bestExecutionSkill,
      enhancementSkills: matchedEnhancements,
      assuranceSkill: matchedAssurance,
      matchedKeywords: [...new Set(matchedKeywords)],
      confidence,
    };
  }

  /**
   * 自动组合检测到的技能栈。
   *
   * 先 detect 用户输入，然后自动调用 SkillManager.compose。
   * 若未检测到执行层技能，默认使用 'full-chain'。
   *
   * 参数：
   *   input (string): 用户输入文本。
   *   defaultExecutionId (string): 默认执行层技能 ID，默认 'full-chain'。
   *
   * 返回：
   *   { stack: SkillStack; detection: KeywordDetectionResult }: 技能栈和检测结果。
   */
  autoCompose(
    input: string,
    defaultExecutionId: string = 'full-chain',
  ): { stack: SkillStack; detection: KeywordDetectionResult } {
    const detection = this.detect(input);

    const executionId = detection.executionSkill?.id ?? defaultExecutionId;
    const enhancementIds = detection.enhancementSkills.map((s) => s.id);
    const assuranceId = detection.assuranceSkill?.id;

    const stack = this.skillManager.compose(executionId, enhancementIds, assuranceId);

    return { stack, detection };
  }

  /**
   * 刷新关键词模式缓存。
   *
   * 当技能注册表发生变更后应调用此方法。
   */
  refreshCache(): void {
    this.buildPatternCache();
  }

  /* ================================================================ */
  /*  私有方法                                                         */
  /* ================================================================ */

  /**
   * 构建关键词正则模式缓存。
   */
  private buildPatternCache(): void {
    this.patternCache.clear();
    const allSkills = this.skillManager.getAllSkills();

    for (const skill of allSkills) {
      const patterns: RegExp[] = [];
      for (const keyword of skill.triggerKeywords) {
        try {
          patterns.push(new RegExp(keyword, 'i'));
        } catch {
          // 无效正则，作为普通字符串匹配
          patterns.push(new RegExp(this.escapeRegExp(keyword), 'i'));
        }
      }
      this.patternCache.set(skill.id, patterns);
    }
  }

  /**
   * 计算关键词匹配得分。
   *
   * 参数：
   *   input (string): 用户输入。
   *   patterns (RegExp[]): 关键词模式。
   *
   * 返回：
   *   number: 匹配得分。
   */
  private calculateMatchScore(input: string, patterns: RegExp[]): number {
    let score = 0;
    for (const pattern of patterns) {
      const match = input.match(pattern);
      if (match) {
        score += match[0].length; // 匹配长度越长，权重越高
      }
    }
    return score;
  }

  /**
   * 计算整体检测置信度。
   *
   * 参数：
   *   input (string): 用户输入。
   *   executionSkill (SkillDefinition): 匹配的执行层技能。
   *   matchedKeywords (string[]): 匹配到的关键词。
   *
   * 返回：
   *   number: 置信度（0-100）。
   */
  private calculateConfidence(
    input: string,
    executionSkill: SkillDefinition | undefined,
    matchedKeywords: string[],
  ): number {
    if (!executionSkill) {
      return 0;
    }

    // 基础分：有执行层匹配 = 50 分
    let confidence = 50;

    // 关键词覆盖率加分（最多 30 分）
    const keywordChars = matchedKeywords.reduce((sum, k) => sum + k.length, 0);
    const coverageRatio = Math.min(keywordChars / Math.max(input.length, 1), 1);
    confidence += Math.round(coverageRatio * 30);

    // 多关键词匹配加分（最多 20 分）
    confidence += Math.min(matchedKeywords.length * 5, 20);

    return Math.min(confidence, 100);
  }

  /**
   * 转义正则特殊字符。
   *
   * 参数：
   *   str (string): 原始字符串。
   *
   * 返回：
   *   string: 转义后的字符串。
   */
  private escapeRegExp(str: string): string {
    return str.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  }
}
