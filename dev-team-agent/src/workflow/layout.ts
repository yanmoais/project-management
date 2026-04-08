import type { WorkflowDefinition, WorkflowNode } from '../config/types.js';

const NODE_HORIZONTAL_GAP = 240;
const NODE_VERTICAL_GAP = 150;
const CANVAS_PADDING_X = 40;
const CANVAS_PADDING_Y = 40;

/**
 * 判断节点是否已经包含有效坐标。
 *
 * Args:
 * node: 工作流节点。
 *
 * Returns:
 * 返回是否存在有效坐标。
 */
function hasValidPosition(node: WorkflowNode): boolean {
  return Boolean(
    node.position &&
      Number.isFinite(node.position.x) &&
      Number.isFinite(node.position.y),
  );
}

/**
 * 为工作流节点生成稳定的自动布局坐标。
 *
 * 该布局以节点数组顺序为主，忽略回环边对层级的影响，避免审查/修复类闭环导致层级无限增长。
 *
 * Args:
 * workflow: 原始工作流定义。
 * force: 是否强制重排所有节点。
 *
 * Returns:
 * 返回带有坐标的新工作流定义。
 */
export function applyAutoLayoutToWorkflow(
  workflow: WorkflowDefinition,
  force = false,
): WorkflowDefinition {
  if (!force && workflow.nodes.every(hasValidPosition)) {
    return {
      ...workflow,
      nodes: workflow.nodes.map((node) => ({
        ...node,
        position: node.position
          ? { x: node.position.x, y: node.position.y }
          : undefined,
      })),
      edges: workflow.edges.map((edge) => ({ ...edge })),
    };
  }

  const nodeIndexMap = new Map(
    workflow.nodes.map((node, index) => [node.id, index]),
  );
  const levels = new Map<string, number>();
  const levelCounters = new Map<number, number>();

  const nodes = workflow.nodes.map((node, index) => {
    const incomingLevels = workflow.edges
      .filter((edge) => edge.to === node.id)
      .map((edge) => {
        const fromIndex = nodeIndexMap.get(edge.from);
        if (fromIndex === undefined || fromIndex >= index) {
          return undefined;
        }

        return (levels.get(edge.from) ?? 0) + 1;
      })
      .filter((value): value is number => value !== undefined);

    const level = incomingLevels.length > 0 ? Math.max(...incomingLevels) : 0;
    levels.set(node.id, level);

    const row = levelCounters.get(level) ?? 0;
    levelCounters.set(level, row + 1);

    return {
      ...node,
      position: {
        x: CANVAS_PADDING_X + level * NODE_HORIZONTAL_GAP,
        y: CANVAS_PADDING_Y + row * NODE_VERTICAL_GAP,
      },
    };
  });

  return {
    ...workflow,
    nodes,
    edges: workflow.edges.map((edge) => ({ ...edge })),
  };
}