/**
 * 并行执行增强器。
 *
 * 在现有 WorkflowEngine.executeParallelBranches 基础上提供两项增强能力：
 * 1. 文件级锁定 —— 防止多角色同时修改同一文件
 * 2. 多供应商连接交替分配 —— 最大化并行利用率
 *
 * 本模块不侵入 WorkflowEngine 内部，而是作为外挂增强层，
 * 通过组合（而非继承）方式与 WorkflowEngine 协作。
 */

import type { ProviderConnection } from '../config/types.js';

/* ------------------------------------------------------------------ */
/*  文件锁类型定义                                                      */
/* ------------------------------------------------------------------ */

/** 文件锁条目 */
interface FileLockEntry {
  /** 持有锁的节点 ID */
  holderId: string;
  /** 加锁时间戳 */
  acquiredAt: number;
  /** 可选：锁定超时毫秒数，0 表示不超时 */
  timeoutMs: number;
}

/** 文件锁冲突信息 */
export interface FileLockConflict {
  /** 冲突文件路径 */
  filePath: string;
  /** 当前持有者节点 ID */
  currentHolder: string;
  /** 请求者节点 ID */
  requester: string;
}

/** 供应商分配结果 */
export interface ProviderAssignment {
  /** 节点 ID → 供应商连接 ID 映射 */
  nodeToProvider: Map<string, string>;
  /** 使用的供应商连接 ID 列表 */
  usedProviders: string[];
}

/* ------------------------------------------------------------------ */
/*  ParallelExecutionEnhancer                                         */
/* ------------------------------------------------------------------ */

/**
 * 并行执行增强器。
 *
 * 功能：
 * - acquireFileLock / releaseFileLock：文件级互斥锁
 * - assignProviders：多连接分支分配
 * - resolveConflicts：锁冲突检测
 */
export class ParallelExecutionEnhancer {
  /** 文件路径 → 锁条目 */
  private fileLocks: Map<string, FileLockEntry> = new Map();

  /** 默认锁超时（5 分钟） */
  private readonly defaultLockTimeoutMs: number;

  /** 可用供应商连接列表 */
  private providerConnections: ProviderConnection[];

  /**
   * 构造器。
   *
   * 参数：
   *   providers (ProviderConnection[]): 可用供应商连接列表。
   *   defaultLockTimeoutMs (number): 默认锁超时毫秒数，默认 300000（5 分钟）。
   */
  constructor(
    providers: ProviderConnection[] = [],
    defaultLockTimeoutMs: number = 300_000,
  ) {
    this.providerConnections = providers;
    this.defaultLockTimeoutMs = defaultLockTimeoutMs;
  }

  /* ================================================================ */
  /*  文件锁操作                                                       */
  /* ================================================================ */

  /**
   * 为指定节点获取文件锁。
   *
   * 参数：
   *   filePath (string): 文件路径（标准化后作为键）。
   *   nodeId (string): 请求加锁的节点 ID。
   *   timeoutMs (number): 可选超时，默认使用构造器配置。
   *
   * 返回：
   *   boolean: 获取成功返回 true，已被其他节点持有返回 false。
   */
  acquireFileLock(filePath: string, nodeId: string, timeoutMs?: number): boolean {
    const normalizedPath = this.normalizePath(filePath);
    const existing = this.fileLocks.get(normalizedPath);

    // 如果已有锁，检查是否过期
    if (existing) {
      if (existing.holderId === nodeId) {
        // 同一节点重入，刷新时间
        existing.acquiredAt = Date.now();
        return true;
      }

      if (this.isLockExpired(existing)) {
        // 锁已过期，自动释放
        this.fileLocks.delete(normalizedPath);
      } else {
        // 被其他节点持有，且未过期
        return false;
      }
    }

    // 获取锁
    this.fileLocks.set(normalizedPath, {
      holderId: nodeId,
      acquiredAt: Date.now(),
      timeoutMs: timeoutMs ?? this.defaultLockTimeoutMs,
    });
    return true;
  }

  /**
   * 释放指定节点持有的文件锁。
   *
   * 参数：
   *   filePath (string): 文件路径。
   *   nodeId (string): 请求释放锁的节点 ID。
   *
   * 返回：
   *   boolean: 释放成功返回 true，锁不存在或非该节点持有返回 false。
   */
  releaseFileLock(filePath: string, nodeId: string): boolean {
    const normalizedPath = this.normalizePath(filePath);
    const existing = this.fileLocks.get(normalizedPath);

    if (!existing || existing.holderId !== nodeId) {
      return false;
    }

    this.fileLocks.delete(normalizedPath);
    return true;
  }

  /**
   * 释放指定节点持有的所有文件锁。
   *
   * 通常在节点执行完成（成功或失败）后调用。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   *
   * 返回：
   *   number: 释放的锁数量。
   */
  releaseAllLocksForNode(nodeId: string): number {
    let released = 0;
    for (const [path, entry] of this.fileLocks) {
      if (entry.holderId === nodeId) {
        this.fileLocks.delete(path);
        released++;
      }
    }
    return released;
  }

  /**
   * 检测一组文件是否会与现有锁冲突。
   *
   * 参数：
   *   filePaths (string[]): 待检测的文件路径列表。
   *   requesterId (string): 请求者节点 ID。
   *
   * 返回：
   *   FileLockConflict[]: 冲突列表（空数组表示无冲突）。
   */
  detectConflicts(filePaths: string[], requesterId: string): FileLockConflict[] {
    const conflicts: FileLockConflict[] = [];

    for (const filePath of filePaths) {
      const normalizedPath = this.normalizePath(filePath);
      const existing = this.fileLocks.get(normalizedPath);

      if (existing && existing.holderId !== requesterId && !this.isLockExpired(existing)) {
        conflicts.push({
          filePath: normalizedPath,
          currentHolder: existing.holderId,
          requester: requesterId,
        });
      }
    }

    return conflicts;
  }

  /**
   * 获取指定节点当前持有的所有文件锁。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   *
   * 返回：
   *   string[]: 该节点持有锁的文件路径列表。
   */
  getLocksForNode(nodeId: string): string[] {
    const locks: string[] = [];
    for (const [path, entry] of this.fileLocks) {
      if (entry.holderId === nodeId) {
        locks.push(path);
      }
    }
    return locks;
  }

  /**
   * 清理所有已过期的锁。
   *
   * 返回：
   *   number: 清理的过期锁数量。
   */
  cleanupExpiredLocks(): number {
    let cleaned = 0;
    for (const [path, entry] of this.fileLocks) {
      if (this.isLockExpired(entry)) {
        this.fileLocks.delete(path);
        cleaned++;
      }
    }
    return cleaned;
  }

  /* ================================================================ */
  /*  多连接供应商分配                                                   */
  /* ================================================================ */

  /**
   * 更新可用供应商连接列表。
   *
   * 参数：
   *   providers (ProviderConnection[]): 最新的供应商连接列表。
   */
  updateProviders(providers: ProviderConnection[]): void {
    this.providerConnections = providers;
  }

  /**
  * 为并行分支分配不同的供应商连接。
   *
  * 策略：偶数索引分支使用主连接，奇数索引分支使用备连接。
   * 若仅有一个供应商，则所有分支使用同一供应商。
   *
   * 参数：
   *   branches (string[][]): 并行分支节点 ID 列表，每个子数组代表一个分支。
   *   primaryConnectionId (string): 可选主连接 ID，默认取第一个可用连接。
   *   secondaryConnectionId (string): 可选副连接 ID，默认取第二个可用连接。
   *
   * 返回：
   *   ProviderAssignment: 分配结果，包含节点到供应商的映射。
   */
  assignProviders(
    branches: string[][],
    primaryConnectionId?: string,
    secondaryConnectionId?: string,
  ): ProviderAssignment {
    const nodeToProvider = new Map<string, string>();
    const usedProvidersSet = new Set<string>();

    // 确定主备连接
    const primaryId = primaryConnectionId
      ?? this.providerConnections[0]?.id
      ?? 'default';
    const secondaryId = secondaryConnectionId
      ?? this.providerConnections[1]?.id
      ?? primaryId; // 若无备连接则回退为主连接

    branches.forEach((branch, idx) => {
      const providerId = idx % 2 === 0 ? primaryId : secondaryId;
      usedProvidersSet.add(providerId);
      branch.forEach((nodeId) => {
        nodeToProvider.set(nodeId, providerId);
      });
    });

    return {
      nodeToProvider,
      usedProviders: [...usedProvidersSet],
    };
  }

  /**
   * 获取指定节点分配的供应商连接 ID。
   *
   * 参数：
   *   nodeId (string): 节点 ID。
   *   assignment (ProviderAssignment): 分配结果。
   *
   * 返回：
   *   string | undefined: 分配的供应商连接 ID，若无则返回 undefined。
   */
  getAssignedProvider(
    nodeId: string,
    assignment: ProviderAssignment,
  ): string | undefined {
    return assignment.nodeToProvider.get(nodeId);
  }

  /* ================================================================ */
  /*  状态查询                                                         */
  /* ================================================================ */

  /**
   * 获取当前所有活跃文件锁数量。
   *
   * 返回：
   *   number: 活跃锁数量。
   */
  getActiveLockCount(): number {
    return this.fileLocks.size;
  }

  /**
   * 获取当前所有文件锁的快照（用于调试/日志）。
   *
   * 返回：
   *   Record<string, { holderId: string; acquiredAt: number }>: 锁快照。
   */
  getLockSnapshot(): Record<string, { holderId: string; acquiredAt: number }> {
    const snapshot: Record<string, { holderId: string; acquiredAt: number }> = {};
    for (const [path, entry] of this.fileLocks) {
      snapshot[path] = {
        holderId: entry.holderId,
        acquiredAt: entry.acquiredAt,
      };
    }
    return snapshot;
  }

  /**
   * 重置所有状态（清空全部文件锁）。
   */
  reset(): void {
    this.fileLocks.clear();
  }

  /* ================================================================ */
  /*  私有辅助方法                                                      */
  /* ================================================================ */

  /**
   * 标准化文件路径。
   * 统一使用正斜杠，移除末尾斜杠，转为小写（Windows 兼容）。
   *
   * 参数：
   *   filePath (string): 原始路径。
   *
   * 返回：
   *   string: 标准化后的路径。
   */
  private normalizePath(filePath: string): string {
    return filePath
      .replace(/\\/g, '/')
      .replace(/\/+$/, '')
      .toLowerCase();
  }

  /**
   * 检查锁是否已过期。
   *
   * 参数：
   *   entry (FileLockEntry): 锁条目。
   *
   * 返回：
   *   boolean: 已过期返回 true。
   */
  private isLockExpired(entry: FileLockEntry): boolean {
    if (entry.timeoutMs <= 0) {
      return false; // 不超时
    }
    return Date.now() - entry.acquiredAt > entry.timeoutMs;
  }
}
