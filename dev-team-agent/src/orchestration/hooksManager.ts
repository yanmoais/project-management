import type {
  HookAction,
  HookContext,
  HookDefinition,
  HookEvent,
  WorkflowArtifact,
} from '../config/types.js';

/**
 * 钩子处理器函数签名。
 */
export type HookHandler = (context: HookContext) => Promise<HookAction>;

/**
 * 注册的钩子（定义 + 处理器）。
 */
interface RegisteredHook extends HookDefinition {
  /** 钩子处理器 */
  handler: HookHandler;
}

/**
 * 钩子执行结果。
 */
export interface HookExecutionResult {
  /** 最终动作 */
  action: HookAction;
  /** 执行的钩子名称列表 */
  executedHooks: string[];
  /** 执行日志 */
  logs: string[];
}

/**
 * Hooks 质量门禁系统。
 *
 * 管理生命周期钩子的注册、执行和内置钩子。
 * 借鉴 Claude Code Teams 的 Hooks + OMC 的生命周期事件机制。
 */
export class HooksManager {
  /** 已注册的钩子列表 */
  private readonly hooks: RegisteredHook[] = [];

  /**
   * 注册钩子。
   *
   * 参数：
   *   definition (HookDefinition): 钩子定义
   *   handler (HookHandler): 钩子处理器
   * 返回：
   *   void
   */
  register(definition: HookDefinition, handler: HookHandler): void {
    this.hooks.push({ ...definition, handler });
    /* 按优先级排序（数值越小越先执行） */
    this.hooks.sort((a, b) => a.priority - b.priority);
  }

  /**
   * 注册全部内置钩子。
   *
   * 返回：
   *   void
   */
  registerBuiltinHooks(): void {
    this.register(
      {
        name: 'enforce-pipeline-order',
        event: 'node:pre-execute',
        enabled: true,
        priority: 10,
      },
      enforcePipelineOrderHandler,
    );

    this.register(
      {
        name: 'no-self-approval',
        event: 'node:completion-check',
        enabled: true,
        priority: 20,
      },
      noSelfApprovalHandler,
    );

    this.register(
      {
        name: 'max-fix-cycles',
        event: 'loop:iteration',
        enabled: true,
        priority: 30,
      },
      maxFixCyclesHandler,
    );

    this.register(
      {
        name: 'test-must-run',
        event: 'node:completion-check',
        enabled: true,
        priority: 40,
      },
      testMustRunHandler,
    );

    this.register(
      {
        name: 'artifact-required',
        event: 'node:post-execute',
        enabled: true,
        priority: 50,
      },
      artifactRequiredHandler,
    );

    this.register(
      {
        name: 'quota-watchdog',
        event: 'provider:quota-low',
        enabled: true,
        priority: 60,
      },
      quotaWatchdogHandler,
    );
  }

  /**
   * 触发指定事件的所有已启用钩子。
   *
   * 参数：
   *   event (HookEvent): 事件类型
   *   context (HookContext): 钩子上下文
   * 返回：
   *   Promise<HookExecutionResult>: 执行结果
   */
  async trigger(
    event: HookEvent,
    context: HookContext,
  ): Promise<HookExecutionResult> {
    const matchingHooks = this.hooks.filter(
      (h) => h.event === event && h.enabled,
    );

    const executedHooks: string[] = [];
    const logs: string[] = [];
    let finalAction: HookAction = 'continue';

    for (const hook of matchingHooks) {
      executedHooks.push(hook.name);
      try {
        const action = await hook.handler(context);
        logs.push(`钩子 [${hook.name}]：${action}`);

        /* abort 优先级最高，任何一个钩子返回 abort 就中止 */
        if (action === 'abort') {
          finalAction = 'abort';
          break;
        }

        /* retry 优先级高于 continue */
        if (action === 'retry' && finalAction !== 'abort') {
          finalAction = 'retry';
        }
      } catch (error) {
        const message =
          error instanceof Error ? error.message : '未知错误';
        logs.push(`钩子 [${hook.name}] 执行异常：${message}`);
      }
    }

    return {
      action: finalAction,
      executedHooks,
      logs,
    };
  }

  /**
   * 获取所有已注册钩子列表。
   *
   * 返回：
   *   HookDefinition[]: 钩子定义列表
   */
  getRegisteredHooks(): HookDefinition[] {
    return this.hooks.map(({ handler: _handler, ...def }) => def);
  }

  /**
   * 启用或禁用指定钩子。
   *
   * 参数：
   *   hookName (string): 钩子名称
   *   enabled (boolean): 是否启用
   * 返回：
   *   void
   */
  setHookEnabled(hookName: string, enabled: boolean): void {
    const hook = this.hooks.find((h) => h.name === hookName);
    if (hook) {
      hook.enabled = enabled;
    }
  }
}

/* ========================================================================
 * 内置钩子处理器
 * ======================================================================== */

/**
 * 强制流水线顺序钩子。
 * 在节点执行前检查前置节点是否已完成。
 *
 * 参数：
 *   _context (HookContext): 钩子上下文
 * 返回：
 *   Promise<HookAction>: 处理结果
 */
async function enforcePipelineOrderHandler(
  context: HookContext,
): Promise<HookAction> {
  /*
   * 检查前置节点是否已全部完成。
   * metadata.predecessorStatuses 由引擎在触发前注入：
   *   Record<string, 'completed' | 'failed' | 'pending' | 'running'>
   * 任何前置节点未完成则阻止执行。
   */
  const predecessors = context.metadata?.predecessorStatuses as
    | Record<string, string>
    | undefined;
  if (!predecessors) {
    /* 无前置节点信息说明由引擎队列保证顺序，放行 */
    return 'continue';
  }

  const incomplete = Object.entries(predecessors).filter(
    ([, status]) => status !== 'completed',
  );
  if (incomplete.length > 0) {
    return 'abort';
  }

  return 'continue';
}

/**
 * 禁止自我批准钩子。
 * 拒绝角色审查自己产出的工件。
 *
 * 参数：
 *   context (HookContext): 钩子上下文
 * 返回：
 *   Promise<HookAction>: 处理结果
 */
async function noSelfApprovalHandler(
  context: HookContext,
): Promise<HookAction> {
  if (!context.roleId || !context.nodeId) {
    return 'continue';
  }

  /*
   * 核心纪律（设计原则 P2）：写代码的人不能决定自己的代码正确。
   * 检查逻辑：
   *   1. metadata.producerRoleId — 产出原始工件的角色 ID
   *   2. 如果当前 roleId 与 producerRoleId 相同，说明同一角色既产出又审查，阻断。
   */
  const producerRoleId = context.metadata?.producerRoleId as string | undefined;
  if (producerRoleId && producerRoleId === context.roleId) {
    return 'abort';
  }

  /*
   * 二次检查：同一节点 ID 不能同时是工件的产出者和审查者。
   * 如果工件数组中有当前节点产出的工件，并且该节点正在做 completion-check 事件，
   * 说明该节点试图自我验收——仅当 metadata.isReviewNode 为 true 时才阻断。
   */
  if (context.metadata?.isReviewNode === true) {
    const selfProduced = context.artifacts.some(
      (a) => a.producerNodeId === context.nodeId,
    );
    if (selfProduced) {
      return 'abort';
    }
  }

  return 'continue';
}

/**
 * 最大修复循环钩子。
 * 修复循环超过 3 轮时强制升级为人工干预。
 *
 * 参数：
 *   context (HookContext): 钩子上下文
 * 返回：
 *   Promise<HookAction>: 处理结果
 */
async function maxFixCyclesHandler(
  context: HookContext,
): Promise<HookAction> {
  const maxCycles =
    typeof context.metadata?.maxFixCycles === 'number'
      ? context.metadata.maxFixCycles
      : 3;
  const currentCycle =
    typeof context.metadata?.currentCycle === 'number'
      ? context.metadata.currentCycle
      : 0;

  if (currentCycle >= maxCycles) {
    return 'abort';
  }
  return 'continue';
}

/**
 * 测试必须执行钩子。
 * 测试角色必须实际运行测试命令。
 *
 * 参数：
 *   context (HookContext): 钩子上下文
 * 返回：
 *   Promise<HookAction>: 处理结果
 */
async function testMustRunHandler(
  context: HookContext,
): Promise<HookAction> {
  /* 检查是否是测试节点 */
  if (context.metadata?.nodeType !== 'command') {
    return 'continue';
  }

  /* 检查是否产出了测试报告工件 */
  const hasTestReport = context.artifacts.some(
    (a) => a.type === 'test-report' && a.producerNodeId === context.nodeId,
  );
  if (!hasTestReport) {
    return 'retry';
  }

  return 'continue';
}

/**
 * 工件必须产出钩子。
 * 节点声明了输出工件类型但未实际产出时阻止标记为完成。
 *
 * 参数：
 *   context (HookContext): 钩子上下文
 * 返回：
 *   Promise<HookAction>: 处理结果
 */
async function artifactRequiredHandler(
  context: HookContext,
): Promise<HookAction> {
  const expectedType = context.metadata?.expectedArtifactType as
    | string
    | undefined;
  if (!expectedType || !context.nodeId) {
    return 'continue';
  }

  const produced = context.artifacts.some(
    (a) =>
      a.producerNodeId === context.nodeId && a.type === expectedType,
  );
  if (!produced) {
    return 'retry';
  }

  return 'continue';
}

/**
 * 配额监控钩子。
 * 配额低于 20% 时记录警告，不阻断执行。
 *
 * 参数：
 *   _context (HookContext): 钩子上下文
 * 返回：
 *   Promise<HookAction>: 处理结果
 */
async function quotaWatchdogHandler(
  _context: HookContext,
): Promise<HookAction> {
  /* 配额切换由 ProviderManager 自动处理，此钩子仅记录事件 */
  return 'continue';
}
