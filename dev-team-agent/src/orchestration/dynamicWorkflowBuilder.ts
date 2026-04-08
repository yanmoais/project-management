import type {
  ExecutionPlan,
  ExecutionPlanStep,
  WorkflowDefinition,
  WorkflowEdge,
  WorkflowNode,
} from '../config/types.js';
import type { RoleMatchResult } from '../providers/roleMatcher.js';

/**
 * 动态工作流生成器。
 *
 * 将 AI Manager 的执行计划 JSON 转换为标准 WorkflowDefinition，
 * 使其可被现有 WorkflowEngine 执行。
 */
export class DynamicWorkflowBuilder {
  /**
   * 将 AI Manager 输出的执行计划转换为标准工作流定义。
   *
   * 参数：
   *   plan (ExecutionPlan): AI Manager 生成的执行计划
   *   matchedRoles (Map<number, RoleMatchResult | undefined>): 每个步骤序号对应的角色匹配结果
   *   userGoal (string): 用户目标描述
   * 返回：
   *   WorkflowDefinition: 标准工作流定义（可直接提交给 WorkflowEngine 执行）
   */
  buildWorkflow(
    plan: ExecutionPlan,
    matchedRoles: Map<number, RoleMatchResult | undefined>,
    userGoal: string,
  ): WorkflowDefinition {
    const nodes: WorkflowNode[] = [];
    const edges: WorkflowEdge[] = [];

    /* 1. 添加 start 节点 */
    nodes.push({ id: 'start', type: 'start', name: '开始' });

    /* 2. 构建并行组索引 */
    const parallelGroupMap = this.buildParallelGroupMap(plan.parallelGroups);

    /* 3. 按 order 排序步骤 */
    const sortedSteps = [...plan.steps].sort((a, b) => a.order - b.order);

    /* 4. 逐步骤生成节点和边 */
    let prevNodeId = 'start';
    let i = 0;

    while (i < sortedSteps.length) {
      const step = sortedSteps[i];
      const parallelGroup = parallelGroupMap.get(step.order);

      if (parallelGroup && parallelGroup.length > 1) {
        /* 并行组处理 */
        const { parallelEnd, addedCount } = this.buildParallelGroup(
          sortedSteps,
          i,
          parallelGroup,
          matchedRoles,
          plan,
          nodes,
          edges,
          prevNodeId,
        );
        prevNodeId = parallelEnd;
        i += addedCount;
      } else {
        /* 串行步骤处理 */
        const nodeId = this.buildStepNode(step, matchedRoles, plan, nodes);
        if (nodeId) {
          edges.push({ from: prevNodeId, to: nodeId, condition: 'success' });
          prevNodeId = nodeId;
        }
        i += 1;
      }
    }

    /* 5. 添加审查和修复循环（如果质量门禁配置了） */
    if (plan.qualityGate?.requireTest) {
      const testNodeId = `step-test-auto`;
      nodes.push({
        id: testNodeId,
        type: 'command',
        name: '自动测试验证',
        command: 'npm run lint && npm run typecheck && npm run build',
        outputArtifactType: 'test-report',
        maxRetries: 3,
      });
      edges.push({ from: prevNodeId, to: testNodeId, condition: 'success' });
      prevNodeId = testNodeId;
    }

    /* 6. 添加 end 节点 */
    nodes.push({ id: 'end', type: 'end', name: '结束' });
    edges.push({ from: prevNodeId, to: 'end', condition: 'success' });

    /* 如果有测试节点，添加测试失败→结束的边 */
    if (plan.qualityGate?.requireTest) {
      edges.push({
        from: 'step-test-auto',
        to: 'end',
        condition: 'tests-failed',
      });
    }

    return {
      id: `dynamic-${Date.now()}`,
      name: `动态工作流：${plan.intent}`,
      description: `AI Manager 根据目标「${userGoal}」动态生成的工作流`,
      origin: 'composer',
      enabled: true,
      triggerHints: [],
      entryToolDescription: `动态生成的工作流，目标：${userGoal}`,
      nodes,
      edges,
      runtimePolicy: {
        executionMode: 'auto',
        requireApprovalBeforeWrite: true,
        requireApprovalBeforeRunCommand: true,
        commandAllowList: [
          'npm run lint',
          'npm run typecheck',
          'npm run build',
          'pytest',
          'python -m pytest',
        ],
        maxWorkflowIterations: Math.max(
          plan.steps.length * 3,
          plan.qualityGate?.maxFixCycles
            ? plan.qualityGate.maxFixCycles * plan.steps.length
            : 12,
        ),
      },
    };
  }

  /**
   * 构建并行组索引映射。
   *
   * 参数：
   *   parallelGroups (number[][]): 并行组配置
   * 返回：
   *   Map<number, number[]>: stepOrder → 所属并行组的所有 order
   */
  private buildParallelGroupMap(
    parallelGroups: number[][],
  ): Map<number, number[]> {
    const map = new Map<number, number[]>();
    for (const group of parallelGroups) {
      for (const order of group) {
        map.set(order, group);
      }
    }
    return map;
  }

  /**
   * 构建单个步骤对应的工作流节点。
   *
   * 参数：
   *   step (ExecutionPlanStep): 执行计划步骤
   *   matchedRoles (Map<number, RoleMatchResult | undefined>): 匹配结果
   *   plan (ExecutionPlan): 完整执行计划
   *   nodes (WorkflowNode[]): 节点列表（会被修改）
   * 返回：
   *   string | undefined: 生成的节点 ID，跳过步骤时返回 undefined
   */
  private buildStepNode(
    step: ExecutionPlanStep,
    matchedRoles: Map<number, RoleMatchResult | undefined>,
    plan: ExecutionPlan,
    nodes: WorkflowNode[],
  ): string | undefined {
    const stepIndex = plan.steps.indexOf(step);
    const match = matchedRoles.get(stepIndex);

    /* 无匹配角色则跳过 */
    if (!match) {
      return undefined;
    }

    const nodeId = `step-${step.order}`;
    const nodeType = this.resolveNodeType(step);

    nodes.push({
      id: nodeId,
      type: nodeType,
      name: step.description,
      roleId: match.role.id,
      outputArtifactType: step.outputArtifact,
      maxLoopCount: nodeType === 'review' ? (plan.qualityGate?.maxFixCycles ?? 3) : undefined,
    });

    return nodeId;
  }

  /**
   * 构建并行分支组。
   *
   * 参数：
   *   sortedSteps (ExecutionPlanStep[]): 排序后的步骤列表
   *   startIndex (number): 并行组起始索引
   *   group (number[]): 并行组 order 列表
   *   matchedRoles (Map<number, RoleMatchResult | undefined>): 匹配结果
   *   plan (ExecutionPlan): 执行计划
   *   nodes (WorkflowNode[]): 节点列表（会被修改）
   *   edges (WorkflowEdge[]): 边列表（会被修改）
   *   prevNodeId (string): 前序节点 ID
   * 返回：
   *   { parallelEnd: string; addedCount: number }: 并行汇聚节点 ID 及处理的步骤数
   */
  private buildParallelGroup(
    sortedSteps: ExecutionPlanStep[],
    startIndex: number,
    group: number[],
    matchedRoles: Map<number, RoleMatchResult | undefined>,
    plan: ExecutionPlan,
    nodes: WorkflowNode[],
    edges: WorkflowEdge[],
    prevNodeId: string,
  ): { parallelEnd: string; addedCount: number } {
    const parallelStartId = `parallel-start-${group[0]}`;
    const parallelMergeId = `parallel-merge-${group[0]}`;

    /* 并行开始节点 */
    nodes.push({
      id: parallelStartId,
      type: 'parallel',
      name: '并行开始',
    });
    edges.push({
      from: prevNodeId,
      to: parallelStartId,
      condition: 'success',
    });

    /* 并行分支节点 */
    let addedCount = 0;
    const groupSet = new Set(group);

    for (let j = startIndex; j < sortedSteps.length; j++) {
      const branchStep = sortedSteps[j];
      if (!groupSet.has(branchStep.order)) {
        break;
      }

      const branchNodeId = this.buildStepNode(
        branchStep,
        matchedRoles,
        plan,
        nodes,
      );
      if (branchNodeId) {
        edges.push({
          from: parallelStartId,
          to: branchNodeId,
          condition: 'always',
        });
        edges.push({
          from: branchNodeId,
          to: parallelMergeId,
          condition: 'success',
        });
      }
      addedCount += 1;
    }

    /* 并行汇聚节点 */
    nodes.push({
      id: parallelMergeId,
      type: 'merge',
      name: '并行汇聚',
    });

    return { parallelEnd: parallelMergeId, addedCount };
  }

  /**
   * 根据步骤能力需求推断节点类型。
   *
   * 参数：
   *   step (ExecutionPlanStep): 执行计划步骤
   * 返回：
   *   WorkflowNode['type']: 推断出的节点类型
   */
  private resolveNodeType(
    step: ExecutionPlanStep,
  ): WorkflowNode['type'] {
    switch (step.requiredCapability.function) {
      case 'review':
      case 'critique':
        return 'review';
      case 'fix':
        return 'fix';
      case 'test':
        return 'command';
      case 'verify':
        return 'role';
      default:
        return 'role';
    }
  }
}
