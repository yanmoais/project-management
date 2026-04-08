/**
 * 全局偏好持久化管理器。
 *
 * 管理用户级跨工作区的永久偏好设置，存储在用户主目录下 `~/.dev-team/preferences.json`。
 *
 * 对应 M7 设计文档中的「全局偏好」持久化层级。
 */

import { mkdir, readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { homedir } from 'node:os';

/* ------------------------------------------------------------------ */
/*  类型定义                                                            */
/* ------------------------------------------------------------------ */

/**
 * 全局用户偏好。
 */
export interface GlobalPreferences {
  /** 默认编排模式 */
  defaultMode?: 'manual' | 'ai-manager';
  /** 默认工作流模板 ID */
  defaultWorkflowId?: string;
  /** 默认供应商选择策略 */
  defaultSelectionStrategy?: 'round-robin' | 'least-used' | 'primary-fallback';
  /** 默认审批模式 */
  defaultExecutionMode?: 'approval' | 'auto' | 'autopilot';
  /** 上下文压缩阈值（Token 使用率百分比） */
  contextCompactThreshold?: number;
  /** 最大修复循环次数 */
  maxFixCycles?: number;
  /** 是否启用流水线状态面板 */
  enablePipelinePanel?: boolean;
  /** 是否启用供应商状态栏 */
  enableProviderStatusBar?: boolean;
  /** 历史流水线保留天数 */
  pipelineRetentionDays?: number;
  /** 自定义扩展字段 */
  custom?: Record<string, unknown>;
  /** 最后更新时间 */
  updatedAt?: string;
}

/** 默认偏好值 */
const DEFAULT_PREFERENCES: Required<Omit<GlobalPreferences, 'custom' | 'updatedAt' | 'defaultWorkflowId'>> = {
  defaultMode: 'manual',
  defaultSelectionStrategy: 'primary-fallback',
  defaultExecutionMode: 'approval',
  contextCompactThreshold: 80,
  maxFixCycles: 3,
  enablePipelinePanel: true,
  enableProviderStatusBar: true,
  pipelineRetentionDays: 7,
};

/* ------------------------------------------------------------------ */
/*  GlobalPreferencesManager                                          */
/* ------------------------------------------------------------------ */

/**
 * 全局偏好管理器。
 *
 * 功能：
 * - load：加载偏好（自动填充默认值）
 * - save：保存偏好
 * - get：获取单个偏好值
 * - set：设置单个偏好值
 * - reset：重置为默认偏好
 */
export class GlobalPreferencesManager {
  /** 偏好文件路径 */
  private readonly filePath: string;

  /** 内存缓存 */
  private cache: GlobalPreferences | undefined;

  /**
   * 构造器。
   *
   * 参数：
   *   customDir (string): 可选自定义存储目录，默认使用用户主目录 `~/.dev-team/`。
   */
  constructor(customDir?: string) {
    const dir = customDir ?? join(homedir(), '.dev-team');
    this.filePath = join(dir, 'preferences.json');
  }

  /**
   * 加载全局偏好。
   *
   * 自动合并默认值，确保所有字段都有有效值。
   *
   * 返回：
   *   GlobalPreferences: 完整偏好对象。
   */
  async load(): Promise<GlobalPreferences> {
    if (this.cache) {
      return this.cache;
    }

    try {
      const raw = await readFile(this.filePath, 'utf-8');
      const parsed = JSON.parse(raw) as GlobalPreferences;
      this.cache = { ...DEFAULT_PREFERENCES, ...parsed };
    } catch {
      this.cache = { ...DEFAULT_PREFERENCES };
    }

    return this.cache;
  }

  /**
   * 保存全局偏好。
   *
   * 参数：
   *   preferences (GlobalPreferences): 要保存的偏好对象。
   */
  async save(preferences: GlobalPreferences): Promise<void> {
    const dir = join(this.filePath, '..');
    await mkdir(dir, { recursive: true });

    const data: GlobalPreferences = {
      ...preferences,
      updatedAt: new Date().toISOString(),
    };

    await writeFile(this.filePath, JSON.stringify(data, null, 2), 'utf-8');
    this.cache = data;
  }

  /**
   * 获取单个偏好值。
   *
   * 参数：
   *   key (K): 偏好键名。
   *
   * 返回：
   *   GlobalPreferences[K]: 偏好值。
   */
  async get<K extends keyof GlobalPreferences>(key: K): Promise<GlobalPreferences[K]> {
    const prefs = await this.load();
    return prefs[key];
  }

  /**
   * 设置单个偏好值并持久化。
   *
   * 参数：
   *   key (K): 偏好键名。
   *   value (GlobalPreferences[K]): 偏好值。
   */
  async set<K extends keyof GlobalPreferences>(
    key: K,
    value: GlobalPreferences[K],
  ): Promise<void> {
    const prefs = await this.load();
    prefs[key] = value;
    await this.save(prefs);
  }

  /**
   * 重置为默认偏好。
   */
  async reset(): Promise<void> {
    await this.save({ ...DEFAULT_PREFERENCES });
  }

  /**
   * 清除内存缓存，下次 load 将重新从文件读取。
   */
  clearCache(): void {
    this.cache = undefined;
  }
}
