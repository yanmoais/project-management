import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import {
  applyPatch as applyUnifiedPatch,
  createTwoFilesPatch,
  parsePatch,
} from 'diff';
import type { RuntimePayload } from '../config/types.js';

/**
 * 工作区文件读取结果。
 */
export interface WorkspaceFileReadResult {
  path: string;
  content: string;
}

/**
 * 工作区文件写入结果。
 */
export interface WorkspaceFileWriteResult {
  path: string;
  bytesWritten: number;
  created: boolean;
}

/**
 * 工作区文件补丁预览结果。
 */
export interface WorkspaceFilePatchPreviewResult {
  path: string;
  patch: string;
  hasChanges: boolean;
  created: boolean;
  addedLineCount: number;
  removedLineCount: number;
}

/**
 * 工作区文件补丁应用结果。
 */
export interface WorkspaceFilePatchApplyResult {
  path: string;
  bytesWritten: number;
  created: boolean;
  addedLineCount: number;
  removedLineCount: number;
}

/**
 * 工作区文件桥接服务。
 *
 * 负责在工作区范围内执行安全的文件读写操作。
 */
export class WorkspaceFileService {
  /**
   * 初始化工作区文件服务。
   *
   * Args:
   * payload: 运行时配置载荷。
   */
  constructor(private readonly payload: RuntimePayload) {}

  /**
   * 读取工作区内的文本文件。
   *
   * Args:
   * relativePath: 相对工作区根目录的文件路径。
   * maxChars: 最多返回的字符数。
   *
   * Returns:
   * 返回读取结果。
   */
  async readTextFile(
    relativePath: string,
    maxChars = 200000,
  ): Promise<WorkspaceFileReadResult> {
    const resolvedPath = this.resolveWorkspacePath(relativePath);
    const content = await fs.readFile(resolvedPath, 'utf8');

    return {
      path: resolvedPath,
      content: content.slice(0, maxChars),
    };
  }

  /**
   * 写入工作区内的文本文件。
   *
   * Args:
   * relativePath: 相对工作区根目录的文件路径。
   * content: 需要写入的文件内容。
   * overwrite: 是否允许覆盖已存在文件。
   *
   * Returns:
   * 返回写入结果。
   */
  async writeTextFile(
    relativePath: string,
    content: string,
    overwrite: boolean,
  ): Promise<WorkspaceFileWriteResult> {
    if (!this.payload.isWorkspaceTrusted) {
      throw new Error('工作区未受信任，已阻止文件写入。');
    }

    const resolvedPath = this.resolveWorkspacePath(relativePath);
    const existed = await this.exists(resolvedPath);
    if (!overwrite && existed) {
      throw new Error('目标文件已存在，若需要覆盖请显式开启 overwrite。');
    }

    await fs.mkdir(path.dirname(resolvedPath), { recursive: true });
    await fs.writeFile(resolvedPath, content, 'utf8');

    return {
      path: resolvedPath,
      bytesWritten: Buffer.byteLength(content, 'utf8'),
      created: !existed,
    };
  }

  /**
   * 预览把目标文件更新为新文本后的统一补丁。
   *
   * Args:
   * relativePath: 相对工作区根目录的文件路径。
   * nextContent: 预期写入的新文本。
   * contextLines: 补丁上下文行数。
   *
   * Returns:
   * 返回补丁文本与统计信息。
   */
  async previewTextPatch(
    relativePath: string,
    nextContent: string,
    contextLines = 3,
  ): Promise<WorkspaceFilePatchPreviewResult> {
    const resolvedPath = this.resolveWorkspacePath(relativePath);
    const existing = await this.readExistingFile(resolvedPath);

    if (existing.content === nextContent) {
      return {
        path: resolvedPath,
        patch: '',
        hasChanges: false,
        created: !existing.exists,
        addedLineCount: 0,
        removedLineCount: 0,
      };
    }

    const patch = createTwoFilesPatch(
      relativePath,
      relativePath,
      existing.content,
      nextContent,
      existing.exists ? 'current' : 'missing',
      'proposed',
      {
        context: contextLines,
      },
    );
    const summary = this.countPatchLines(patch);

    return {
      path: resolvedPath,
      patch,
      hasChanges: true,
      created: !existing.exists,
      addedLineCount: summary.addedLineCount,
      removedLineCount: summary.removedLineCount,
    };
  }

  /**
   * 对目标文件应用统一补丁。
   *
   * Args:
   * relativePath: 相对工作区根目录的文件路径。
   * patch: 统一补丁文本。
   * createIfMissing: 当文件不存在时是否允许创建。
   *
   * Returns:
   * 返回补丁应用结果。
   */
  async applyTextPatch(
    relativePath: string,
    patch: string,
    createIfMissing: boolean,
  ): Promise<WorkspaceFilePatchApplyResult> {
    if (!this.payload.isWorkspaceTrusted) {
      throw new Error('工作区未受信任，已阻止补丁写入。');
    }

    const resolvedPath = this.resolveWorkspacePath(relativePath);
    const existing = await this.readExistingFile(resolvedPath);

    if (!existing.exists && !createIfMissing) {
      throw new Error('目标文件不存在，若允许创建请显式开启 createIfMissing。');
    }

    const parsedPatches = parsePatch(patch);
    if (parsedPatches.length !== 1) {
      throw new Error('当前仅支持单文件统一补丁。');
    }

    const nextContent = applyUnifiedPatch(existing.content, patch, {
      fuzzFactor: 0,
    });
    if (nextContent === false) {
      throw new Error('补丁应用失败，请先重新获取最新文件内容或补丁预览。');
    }

    await fs.mkdir(path.dirname(resolvedPath), { recursive: true });
    await fs.writeFile(resolvedPath, nextContent, 'utf8');
    const summary = this.countPatchLines(patch);

    return {
      path: resolvedPath,
      bytesWritten: Buffer.byteLength(nextContent, 'utf8'),
      created: !existing.exists,
      addedLineCount: summary.addedLineCount,
      removedLineCount: summary.removedLineCount,
    };
  }

  /**
   * 将相对路径解析为工作区内的绝对路径。
   *
   * Args:
   * relativePath: 相对路径。
   *
   * Returns:
   * 返回绝对路径。
   */
  private resolveWorkspacePath(relativePath: string): string {
    const workspaceRoot = this.getWorkspaceRoot();
    const resolvedRoot = path.resolve(workspaceRoot);
    const resolvedPath = path.resolve(resolvedRoot, relativePath);
    const rootWithSeparator = `${resolvedRoot}${path.sep}`.toLowerCase();
    const normalizedResolvedPath = resolvedPath.toLowerCase();

    if (
      normalizedResolvedPath !== resolvedRoot.toLowerCase() &&
      !normalizedResolvedPath.startsWith(rootWithSeparator)
    ) {
      throw new Error('文件路径超出当前工作区范围。');
    }

    return resolvedPath;
  }

  /**
   * 获取首个工作区根目录。
   *
   * Returns:
   * 返回工作区根目录绝对路径。
   */
  private getWorkspaceRoot(): string {
    const workspaceRoot = this.payload.workspaceFolders[0];
    if (!workspaceRoot) {
      throw new Error('当前未检测到工作区目录，无法执行文件操作。');
    }

    return workspaceRoot;
  }

  /**
   * 判断文件是否存在。
   *
   * Args:
   * filePath: 绝对路径。
   *
   * Returns:
   * 若存在则返回 true。
   */
  private async exists(filePath: string): Promise<boolean> {
    try {
      await fs.access(filePath);
      return true;
    } catch {
      return false;
    }
  }

  /**
   * 读取现有文件内容；若文件不存在则返回空字符串。
   *
   * Args:
   * filePath: 文件绝对路径。
   *
   * Returns:
   * 返回文件存在状态与内容。
   */
  private async readExistingFile(
    filePath: string,
  ): Promise<{ exists: boolean; content: string }> {
    try {
      const content = await fs.readFile(filePath, 'utf8');
      return {
        exists: true,
        content,
      };
    } catch (error) {
      if ((error as NodeJS.ErrnoException).code === 'ENOENT') {
        return {
          exists: false,
          content: '',
        };
      }

      throw error;
    }
  }

  /**
   * 统计统一补丁中的新增与删除行数。
   *
   * Args:
   * patch: 统一补丁文本。
   *
   * Returns:
   * 返回新增与删除行数。
   */
  private countPatchLines(
    patch: string,
  ): { addedLineCount: number; removedLineCount: number } {
    const parsed = parsePatch(patch);
    let addedLineCount = 0;
    let removedLineCount = 0;

    for (const filePatch of parsed) {
      for (const hunk of filePatch.hunks) {
        for (const line of hunk.lines) {
          if (line.startsWith('+')) {
            addedLineCount += 1;
            continue;
          }

          if (line.startsWith('-')) {
            removedLineCount += 1;
          }
        }
      }
    }

    return {
      addedLineCount,
      removedLineCount,
    };
  }
}