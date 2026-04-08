import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import type { WorkflowArtifact } from '../config/types.js';

/**
 * 笔记本条目定义。
 */
interface NotepadEntry {
  /** 条目键 */
  key: string;
  /** 条目内容 */
  content: string;
  /** 写入时间 */
  writtenAt: string;
}

/**
 * 上下文管理器。
 *
 * 在上下文窗口接近限制时，自动压缩并保存关键信息。
 * 借鉴 OMC 的 notepad + project-memory 机制。
 */
export class ContextManager {
  /** 笔记本缓存 */
  private notepadEntries: NotepadEntry[] = [];
  /** 笔记本文件路径 */
  private readonly notepadPath: string;
  /** 项目记忆文件路径 */
  private readonly projectMemoryPath: string;

  /**
   * 初始化上下文管理器。
   *
   * 参数：
   *   workspaceRoot (string): 工作区根目录
   */
  constructor(workspaceRoot: string) {
    const devTeamDir = path.join(workspaceRoot, '.dev-team');
    this.notepadPath = path.join(devTeamDir, 'notepad.md');
    this.projectMemoryPath = path.join(devTeamDir, 'project-memory.json');
  }

  /**
   * 在角色执行前，构建最优上下文。
   * 策略：必要工件全文 + 非必要工件摘要 + 笔记本恢复内容。
   *
   * 参数：
   *   requiredArtifactTypes (string[]): 必需的工件类型
   *   allArtifacts (WorkflowArtifact[]): 所有可用工件
   *   tokenBudget (number): Token 预算上限
   * 返回：
   *   string[]: 上下文块列表
   */
  buildContext(
    requiredArtifactTypes: string[],
    allArtifacts: WorkflowArtifact[],
    tokenBudget: number,
  ): string[] {
    const blocks: string[] = [];
    let estimatedTokens = 0;

    /* 1. 必需工件：全文注入 */
    const requiredSet = new Set(requiredArtifactTypes);
    for (const artifact of allArtifacts) {
      if (requiredSet.has(artifact.type)) {
        const block = `【${artifact.type}（节点 ${artifact.producerNodeId}）】\n${artifact.content}`;
        const tokenEstimate = this.estimateTokens(block);

        if (estimatedTokens + tokenEstimate <= tokenBudget) {
          blocks.push(block);
          estimatedTokens += tokenEstimate;
        } else {
          /* 超出预算时注入摘要 */
          const summary = this.summarizeArtifactContent(artifact);
          blocks.push(`【${artifact.type}（摘要）】\n${summary}`);
          estimatedTokens += this.estimateTokens(summary);
        }
      }
    }

    /* 2. 非必需工件：仅注入摘要 */
    for (const artifact of allArtifacts) {
      if (!requiredSet.has(artifact.type)) {
        const summary = this.summarizeArtifactContent(artifact);
        const block = `【${artifact.type}（摘要）】\n${summary}`;
        const tokenEstimate = this.estimateTokens(block);

        if (estimatedTokens + tokenEstimate <= tokenBudget * 0.9) {
          blocks.push(block);
          estimatedTokens += tokenEstimate;
        }
      }
    }

    /* 3. 笔记本恢复内容 */
    if (this.notepadEntries.length > 0) {
      const notepadContent = this.notepadEntries
        .map((e) => `- ${e.key}：${e.content}`)
        .join('\n');
      const notepadBlock = `【笔记本恢复】\n${notepadContent}`;
      const tokenEstimate = this.estimateTokens(notepadBlock);

      if (estimatedTokens + tokenEstimate <= tokenBudget) {
        blocks.push(notepadBlock);
      }
    }

    return blocks;
  }

  /**
   * 保存关键决策到笔记本。
   *
   * 参数：
   *   key (string): 决策类型
   *   content (string): 决策内容
   * 返回：
   *   Promise<void>
   */
  async saveDecision(key: string, content: string): Promise<void> {
    const entry: NotepadEntry = {
      key,
      content,
      writtenAt: new Date().toISOString(),
    };

    /* 更新内存缓存 */
    const existingIndex = this.notepadEntries.findIndex((e) => e.key === key);
    if (existingIndex >= 0) {
      this.notepadEntries[existingIndex] = entry;
    } else {
      this.notepadEntries.push(entry);
    }

    /* 持久化到文件 */
    await this.persistNotepad();
  }

  /**
   * 保存信息到项目记忆（跨会话持久化）。
   *
   * 参数：
   *   key (string): 记忆键
   *   value (unknown): 记忆值
   * 返回：
   *   Promise<void>
   */
  async saveToProjectMemory(key: string, value: unknown): Promise<void> {
    const memory = await this.loadProjectMemory();
    memory[key] = {
      value,
      updatedAt: new Date().toISOString(),
    };

    const dir = path.dirname(this.projectMemoryPath);
    await fs.mkdir(dir, { recursive: true });
    await fs.writeFile(
      this.projectMemoryPath,
      JSON.stringify(memory, null, 2),
      'utf-8',
    );
  }

  /**
   * 从项目记忆读取信息。
   *
   * 参数：
   *   key (string): 记忆键
   * 返回：
   *   Promise<unknown | undefined>: 记忆值
   */
  async readFromProjectMemory(key: string): Promise<unknown | undefined> {
    const memory = await this.loadProjectMemory();
    const entry = memory[key];
    return entry ? entry.value : undefined;
  }

  /**
   * 从文件恢复笔记本内容。
   *
   * 返回：
   *   Promise<void>
   */
  async restoreNotepad(): Promise<void> {
    try {
      const raw = await fs.readFile(this.notepadPath, 'utf-8');
      /* 解析 Markdown 列表格式的笔记本 */
      const lines = raw.split('\n').filter((l) => l.startsWith('- '));
      this.notepadEntries = lines.map((line) => {
        const content = line.slice(2);
        const colonIndex = content.indexOf('：');
        return {
          key: colonIndex > 0 ? content.slice(0, colonIndex) : 'unknown',
          content: colonIndex > 0 ? content.slice(colonIndex + 1) : content,
          writtenAt: new Date().toISOString(),
        };
      });
    } catch {
      this.notepadEntries = [];
    }
  }

  /**
   * 清空笔记本。
   *
   * 返回：
   *   Promise<void>
   */
  async clearNotepad(): Promise<void> {
    this.notepadEntries = [];
    try {
      await fs.unlink(this.notepadPath);
    } catch {
      /* 文件不存在时忽略 */
    }
  }

  /**
   * 生成工件内容摘要（前 200 字符 + 行数统计）。
   *
   * 参数：
   *   artifact (WorkflowArtifact): 工件
   * 返回：
   *   string: 摘要文本
   */
  private summarizeArtifactContent(artifact: WorkflowArtifact): string {
    const lines = artifact.content.split('\n');
    const preview = artifact.content.slice(0, 200);
    return `${preview}${artifact.content.length > 200 ? '...' : ''}\n（共 ${lines.length} 行）`;
  }

  /**
   * 估算文本 Token 数（粗略算法：中文约 1 字 = 2 Token，英文约 4 字符 = 1 Token）。
   *
   * 参数：
   *   text (string): 文本
   * 返回：
   *   number: Token 估算值
   */
  private estimateTokens(text: string): number {
    const chineseChars = (text.match(/[\u4e00-\u9fa5]/g) ?? []).length;
    const otherChars = text.length - chineseChars;
    return chineseChars * 2 + Math.ceil(otherChars / 4);
  }

  /**
   * 持久化笔记本到文件。
   *
   * 返回：
   *   Promise<void>
   */
  private async persistNotepad(): Promise<void> {
    const dir = path.dirname(this.notepadPath);
    await fs.mkdir(dir, { recursive: true });

    const content = this.notepadEntries
      .map((e) => `- ${e.key}：${e.content}`)
      .join('\n');
    await fs.writeFile(this.notepadPath, content, 'utf-8');
  }

  /**
   * 加载项目记忆。
   *
   * 返回：
   *   Promise<Record<string, { value: unknown; updatedAt: string }>>
   */
  private async loadProjectMemory(): Promise<
    Record<string, { value: unknown; updatedAt: string }>
  > {
    try {
      const raw = await fs.readFile(this.projectMemoryPath, 'utf-8');
      return JSON.parse(raw) as Record<
        string,
        { value: unknown; updatedAt: string }
      >;
    } catch {
      return {};
    }
  }
}

/* ================================================================== */
/*  工件注入工具函数                                                     */
/* ================================================================== */

/**
 * 将前序工件注入到角色提示词模板中。
 *
 * 使用 {{artifact:xxx}} 占位符机制，自动查找最新匹配工件，
 * 优先注入摘要以节约 Token，复杂任务可注入全文。
 *
 * 对应设计文档 4.7 节「工件注入机制」。
 *
 * 参数：
 *   template (string): 角色提示词模板（含 {{artifact:xxx}} 占位符）
 *   artifacts (WorkflowArtifact[]): 已产出的工件列表
 *   useSummary (boolean): 是否优先使用摘要而非全文，默认 true
 * 返回：
 *   string: 注入工件后的完整提示词
 */
export function injectArtifacts(
  template: string,
  artifacts: WorkflowArtifact[],
  useSummary: boolean = true,
): string {
  return template.replace(
    /\{\{artifact:([a-zA-Z][a-zA-Z0-9\-]*)\}\}/g,
    (_match, type: string) => {
      /* 查找最后一个匹配类型的工件（最新产出） */
      const artifact = artifacts.filter((a) => a.type === type).pop();
      if (!artifact) {
        return `（暂无 ${type} 工件）`;
      }

      if (useSummary) {
        /* 优先返回摘要，若无摘要则截取前 500 字符 */
        const preview = artifact.content.slice(0, 500);
        return preview + (artifact.content.length > 500 ? '\n...（内容已截断）' : '');
      }

      return artifact.content;
    },
  );
}
