import * as fs from 'node:fs/promises';
import * as path from 'node:path';
import type { WorkflowArtifact } from '../config/types.js';

/**
 * 工件元数据索引条目。
 */
interface ArtifactIndexEntry {
  /** 工件 ID */
  id: string;
  /** 工件类型 */
  type: string;
  /** 产出节点 ID */
  producerNodeId: string;
  /** 存储文件名 */
  fileName: string;
  /** 创建时间 */
  createdAt: string;
  /** 内容摘要（前 200 字符） */
  summary: string;
}

/**
 * 工件仓库。
 *
 * 统一存储、索引、检索所有角色产出的工件。
 * 持久化到文件系统：.dev-team/artifacts/{pipelineId}/
 */
export class ArtifactRepository {
  /** 仓库根目录 */
  private readonly rootDir: string;

  /**
   * 初始化工件仓库。
   *
   * 参数：
   *   workspaceRoot (string): 工作区根目录
   */
  constructor(workspaceRoot: string) {
    this.rootDir = path.join(workspaceRoot, '.dev-team', 'artifacts');
  }

  /**
   * 存储工件。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID
   *   artifact (WorkflowArtifact): 工件对象
   * 返回：
   *   Promise<void>
   */
  async store(pipelineId: string, artifact: WorkflowArtifact): Promise<void> {
    const dir = path.join(this.rootDir, pipelineId);
    await fs.mkdir(dir, { recursive: true });

    const timestamp = new Date().toISOString().replace(/[:.]/g, '-');
    const fileName = `${artifact.type}-${timestamp}.md`;
    const filePath = path.join(dir, fileName);

    /* 写入工件内容 */
    const content = this.serializeArtifact(artifact);
    await fs.writeFile(filePath, content, 'utf-8');

    /* 更新索引 */
    await this.updateIndex(pipelineId, {
      id: artifact.id,
      type: artifact.type,
      producerNodeId: artifact.producerNodeId,
      fileName,
      createdAt: new Date().toISOString(),
      summary: artifact.content.slice(0, 200),
    });
  }

  /**
   * 获取指定类型的最新工件。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID
   *   type (string): 工件类型
   * 返回：
   *   Promise<WorkflowArtifact | undefined>: 最新的匹配工件
   */
  async getLatest(
    pipelineId: string,
    type: string,
  ): Promise<WorkflowArtifact | undefined> {
    const index = await this.loadIndex(pipelineId);
    const entries = index.filter((e) => e.type === type);
    if (entries.length === 0) {
      return undefined;
    }

    /* 按创建时间降序取最新 */
    entries.sort(
      (a, b) =>
        new Date(b.createdAt).getTime() - new Date(a.createdAt).getTime(),
    );

    return this.loadArtifact(pipelineId, entries[0]);
  }

  /**
   * 获取流水线的所有工件。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID
   * 返回：
   *   Promise<WorkflowArtifact[]>: 所有工件列表
   */
  async getAll(pipelineId: string): Promise<WorkflowArtifact[]> {
    const index = await this.loadIndex(pipelineId);
    const artifacts: WorkflowArtifact[] = [];

    for (const entry of index) {
      const artifact = await this.loadArtifact(pipelineId, entry);
      if (artifact) {
        artifacts.push(artifact);
      }
    }

    return artifacts;
  }

  /**
   * 清空指定流水线的所有工件。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID
   * 返回：
   *   Promise<void>
   */
  async clear(pipelineId: string): Promise<void> {
    const dir = path.join(this.rootDir, pipelineId);
    try {
      await fs.rm(dir, { recursive: true, force: true });
    } catch {
      /* 目录不存在时忽略 */
    }
  }

  /**
   * 序列化工件为 Markdown 格式。
   *
   * 参数：
   *   artifact (WorkflowArtifact): 工件对象
   * 返回：
   *   string: 序列化后的 Markdown 内容
   */
  private serializeArtifact(artifact: WorkflowArtifact): string {
    const meta = artifact.metadata
      ? Object.entries(artifact.metadata)
          .map(([k, v]) => `${k}: ${v}`)
          .join('\n')
      : '';

    return [
      `---`,
      `id: ${artifact.id}`,
      `type: ${artifact.type}`,
      `producerNodeId: ${artifact.producerNodeId}`,
      meta ? meta : '',
      `---`,
      '',
      artifact.content,
    ]
      .filter(Boolean)
      .join('\n');
  }

  /**
   * 从文件加载工件。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID
   *   entry (ArtifactIndexEntry): 索引条目
   * 返回：
   *   Promise<WorkflowArtifact | undefined>: 工件对象
   */
  private async loadArtifact(
    pipelineId: string,
    entry: ArtifactIndexEntry,
  ): Promise<WorkflowArtifact | undefined> {
    const filePath = path.join(this.rootDir, pipelineId, entry.fileName);
    try {
      const raw = await fs.readFile(filePath, 'utf-8');
      /* 提取 frontmatter 之后的内容 */
      const contentMatch = raw.match(/---[\s\S]*?---\s*([\s\S]*)/);
      const content = contentMatch ? contentMatch[1].trim() : raw;

      return {
        id: entry.id,
        type: entry.type,
        producerNodeId: entry.producerNodeId,
        content,
      };
    } catch {
      return undefined;
    }
  }

  /**
   * 更新索引文件。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID
   *   entry (ArtifactIndexEntry): 新索引条目
   * 返回：
   *   Promise<void>
   */
  private async updateIndex(
    pipelineId: string,
    entry: ArtifactIndexEntry,
  ): Promise<void> {
    const index = await this.loadIndex(pipelineId);
    index.push(entry);

    const indexPath = path.join(this.rootDir, pipelineId, 'index.json');
    await fs.writeFile(indexPath, JSON.stringify(index, null, 2), 'utf-8');
  }

  /**
   * 加载索引文件。
   *
   * 参数：
   *   pipelineId (string): 流水线 ID
   * 返回：
   *   Promise<ArtifactIndexEntry[]>: 索引条目列表
   */
  private async loadIndex(pipelineId: string): Promise<ArtifactIndexEntry[]> {
    const indexPath = path.join(this.rootDir, pipelineId, 'index.json');
    try {
      const raw = await fs.readFile(indexPath, 'utf-8');
      return JSON.parse(raw) as ArtifactIndexEntry[];
    } catch {
      return [];
    }
  }
}
