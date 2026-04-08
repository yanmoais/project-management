/**
 * 上下文压缩器。
 *
 * 实现 M7 设计文档中的「上下文恢复协议」：
 * 当 Token 使用率超过阈值时，自动将关键信息写入 notepad，
 * 压缩上下文后恢复执行。
 *
 * 依赖：ContextManager（M3），HooksManager（M4）。
 */

import type { WorkflowArtifact } from '../config/types.js';
import type { ContextManager } from './contextManager.js';

/* ------------------------------------------------------------------ */
/*  类型定义                                                            */
/* ------------------------------------------------------------------ */

/**
 * 压缩上下文参数。
 */
export interface CompactContext {
  /** 当前执行到的节点 ID */
  currentNodeId: string;
  /** 当前节点名称 */
  currentNodeName: string;
  /** 已完成节点列表 */
  completedNodes: Array<{ nodeId: string; nodeName: string; summary: string }>;
  /** 未完成节点列表 */
  pendingNodes: Array<{ nodeId: string; nodeName: string }>;
  /** 已发现的问题 */
  issues: string[];
  /** 已做出的决策 */
  decisions: string[];
  /** 当前工件列表 */
  artifacts: WorkflowArtifact[];
  /** 用户目标 */
  goal: string;
}

/**
 * 压缩结果。
 */
export interface CompactResult {
  /** 是否执行了压缩 */
  compacted: boolean;
  /** 压缩前估算 Token 数 */
  tokensBefore: number;
  /** 压缩后估算 Token 数 */
  tokensAfter: number;
  /** 恢复上下文（供后续节点使用） */
  resumeContext: string[];
}

/* ------------------------------------------------------------------ */
/*  ContextCompactor                                                  */
/* ------------------------------------------------------------------ */

/**
 * 上下文压缩器。
 *
 * 功能：
 * - checkAndCompact：检查 Token 使用率，必要时执行压缩
 * - buildResumeContext：从 notepad 构建恢复上下文
 * - estimateUsage：估算当前上下文 Token 使用量
 */
export class ContextCompactor {
  /** 上下文管理器 */
  private readonly contextManager: ContextManager;

  /** 压缩阈值（百分比，默认 80%） */
  private readonly compactThreshold: number;

  /** 最大上下文窗口 Token 数 */
  private readonly maxContextTokens: number;

  /**
   * 构造器。
   *
   * 参数：
   *   contextManager (ContextManager): 上下文管理器实例。
   *   maxContextTokens (number): 最大上下文窗口 Token 数，默认 128000。
   *   compactThreshold (number): 压缩阈值百分比（0-100），默认 80。
   */
  constructor(
    contextManager: ContextManager,
    maxContextTokens: number = 128_000,
    compactThreshold: number = 80,
  ) {
    this.contextManager = contextManager;
    this.maxContextTokens = maxContextTokens;
    this.compactThreshold = compactThreshold;
  }

  /**
   * 检查 Token 使用率并在必要时执行压缩。
   *
   * 流程：
   * 1. 估算当前 Token 使用量
   * 2. 若使用率 > 阈值，将关键信息写入 notepad
   * 3. 返回压缩后的恢复上下文
   *
   * 参数：
   *   currentContext (CompactContext): 当前执行上下文。
   *   currentTokenUsage (number): 当前已使用的 Token 数。
   *
   * 返回：
   *   CompactResult: 压缩结果。
   */
  async checkAndCompact(
    currentContext: CompactContext,
    currentTokenUsage: number,
  ): Promise<CompactResult> {
    const usagePercent = (currentTokenUsage / this.maxContextTokens) * 100;

    if (usagePercent < this.compactThreshold) {
      return {
        compacted: false,
        tokensBefore: currentTokenUsage,
        tokensAfter: currentTokenUsage,
        resumeContext: [],
      };
    }

    // 执行压缩：将关键信息写入 notepad
    await this.writeCompactNotepad(currentContext);

    // 构建精简恢复上下文
    const resumeContext = this.buildResumeContext(currentContext);
    const tokensAfter = this.estimateTokens(resumeContext.join('\n'));

    return {
      compacted: true,
      tokensBefore: currentTokenUsage,
      tokensAfter,
      resumeContext,
    };
  }

  /**
   * 估算文本的 Token 数量。
   *
   * 参数：
   *   text (string): 待估算的文本。
   *
   * 返回：
   *   number: 估算 Token 数。
   */
  estimateTokens(text: string): number {
    let tokens = 0;
    for (const char of text) {
      // 中文字符约 2 Token，英文约 0.25 Token
      if (/[\u4e00-\u9fff]/.test(char)) {
        tokens += 2;
      } else {
        tokens += 0.25;
      }
    }
    return Math.ceil(tokens);
  }

  /**
   * 从 notepad 构建恢复上下文。
   *
   * 参数：
   *   context (CompactContext): 执行上下文。
   *
   * 返回：
   *   string[]: 恢复上下文块列表。
   */
  buildResumeContext(context: CompactContext): string[] {
    const blocks: string[] = [];

    // 目标
    blocks.push(`# 执行目标\n${context.goal}`);

    // 当前进度
    blocks.push(`# 当前进度\n正在执行：${context.currentNodeName}（${context.currentNodeId}）`);

    // 已完成节点摘要
    if (context.completedNodes.length > 0) {
      const completed = context.completedNodes
        .map((n) => `- **${n.nodeName}**：${this.truncate(n.summary, 100)}`)
        .join('\n');
      blocks.push(`# 已完成节点\n${completed}`);
    }

    // 未完成节点
    if (context.pendingNodes.length > 0) {
      const pending = context.pendingNodes
        .map((n) => `- ${n.nodeName}（${n.nodeId}）`)
        .join('\n');
      blocks.push(`# 待执行节点\n${pending}`);
    }

    // 关键决策
    if (context.decisions.length > 0) {
      blocks.push(`# 已做出的决策\n${context.decisions.map((d) => `- ${d}`).join('\n')}`);
    }

    // 已发现的问题
    if (context.issues.length > 0) {
      blocks.push(`# 已发现的问题\n${context.issues.map((i) => `- ${i}`).join('\n')}`);
    }

    // 最近工件摘要（只保留最近 3 个）
    const recentArtifacts = context.artifacts.slice(-3);
    if (recentArtifacts.length > 0) {
      const artifactSummary = recentArtifacts
        .map((a) => `- [${a.type}] 来自 ${a.producerNodeId}：${this.truncate(a.content, 200)}`)
        .join('\n');
      blocks.push(`# 最近工件\n${artifactSummary}`);
    }

    return blocks;
  }

  /* ================================================================ */
  /*  私有方法                                                         */
  /* ================================================================ */

  /**
   * 将关键信息写入 notepad。
   *
   * 参数：
   *   context (CompactContext): 执行上下文。
   */
  private async writeCompactNotepad(context: CompactContext): Promise<void> {
    // 保存当前执行进度
    await this.contextManager.saveDecision(
      'compact-progress',
      `当前执行到：${context.currentNodeName}（${context.currentNodeId}）`,
    );

    // 保存已完成节点摘要
    if (context.completedNodes.length > 0) {
      const completedSummary = context.completedNodes
        .map((n) => `${n.nodeName}: ${this.truncate(n.summary, 80)}`)
        .join('\n');
      await this.contextManager.saveDecision('compact-completed', completedSummary);
    }

    // 保存关键决策
    if (context.decisions.length > 0) {
      await this.contextManager.saveDecision(
        'compact-decisions',
        context.decisions.join('\n'),
      );
    }

    // 保存问题
    if (context.issues.length > 0) {
      await this.contextManager.saveDecision(
        'compact-issues',
        context.issues.join('\n'),
      );
    }
  }

  /**
   * 截断文本到指定长度。
   *
   * 参数：
   *   text (string): 原始文本。
   *   maxLength (number): 最大长度。
   *
   * 返回：
   *   string: 截断后的文本。
   */
  private truncate(text: string, maxLength: number): string {
    const singleLine = text.replace(/\s+/g, ' ').trim();
    if (singleLine.length <= maxLength) {
      return singleLine;
    }
    return singleLine.slice(0, maxLength) + '...';
  }
}
