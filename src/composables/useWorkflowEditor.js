/**
 * 工作流编辑器公共工具函数
 * 功能：将 WorkflowEditorView.vue 与 WorkflowConfigDialog.vue 共用的纯逻辑提取为可复用函数
 * 所有函数均为纯函数（接受数据，返回结果），无响应式依赖
 * 参数说明详见各函数注释
 */

import dagre from 'dagre'

// ==================== 节点类型辅助 ====================

/**
 * 后端节点类型字符串 → Vue Flow 节点类型标识
 * @param {string} nodeType - 后端 node_type 字段值
 * @returns {string} Vue Flow 组件类型标识
 */
export function getFlowNodeType(nodeType) {
  if (nodeType === 'start' || nodeType === 'end') return 'startEnd'
  if (nodeType === 'branch_group') return 'branchGroup'
  if (nodeType === 'branch') return 'branch'
  return 'normal'
}

/**
 * Vue Flow 节点类型标识 → 中文名称
 * @param {string} type - Vue Flow 节点类型
 * @returns {string} 中文名称
 */
export function nodeTypeLabel(type) {
  const map = {
    startEnd: '起止节点',
    normal: '普通节点',
    branchGroup: '角色任务分支',
    branch: '角色分支节点'
  }
  return map[type] || type
}

/**
 * 判断是否为固定节点（起始/终止节点不可删除或改名）
 * @param {object} node - Vue Flow 节点对象
 * @returns {boolean}
 */
export function isFixedNode(node) {
  return node?.data?.node_type === 'start' || node?.data?.node_type === 'end'
}

// ==================== 连线样式辅助 ====================

/**
 * 根据连线类型返回对应的样式、动效及连接点配置
 * reject 类型使用底部隐藏连接点（source-bottom / target-bottom），使回退边从节点下方绕行，避免穿越中间节点
 * @param {string} edgeType - 连线类型：'normal'|'reject'|'trigger'|'branch_in'|'branch_out'
 * @returns {{ style: object, animated: boolean, markerEnd: object, sourceHandle: string|null, targetHandle: string|null }}
 */
export function getEdgeStyle(edgeType) {
  switch (edgeType) {
    case 'reject':
      return {
        style: { stroke: '#f56c6c', strokeWidth: 2, strokeDasharray: '6 3' },
        animated: false,
        markerEnd: { type: 'arrowclosed', color: '#f56c6c', width: 13, height: 13 },
        sourceHandle: 'source-bottom',
        targetHandle: 'target-bottom',
        pathOptions: { offset: 50 }
      }
    case 'trigger':
      return {
        style: { stroke: '#e6a23c', strokeWidth: 2, strokeDasharray: '5 5' },
        // trigger 边默认不启动动画，只在点击选中时才显示流转效果
        animated: false,
        markerEnd: { type: 'arrowclosed', color: '#e6a23c', width: 16, height: 16 },
        // 使用顶部隐藏连接点，让触发边从节点上方绕行，避免与正常边（右侧）和回退边（底部）重叠
        sourceHandle: 'source-top',
        targetHandle: 'target-top'
      }
    case 'branch_in':
    case 'branch_out':
      return {
        style: { stroke: '#67c23a', strokeWidth: 2 },
        // 分支边默认不启动动画，只在点击时才显示流转效果
        animated: false,
        markerEnd: { type: 'arrowclosed', color: '#67c23a', width: 16, height: 16 },
        sourceHandle: null,
        targetHandle: null
      }
    default:
      return {
        style: { stroke: '#5b5bce', strokeWidth: 2 },
        animated: false,
        markerEnd: { type: 'arrowclosed', color: '#5b5bce', width: 16, height: 16 },
        sourceHandle: null,
        targetHandle: null
      }
  }
}


/**
 * 返回连线标签的通用背景和字体样式
 * 确保标签文字不被连线路径覆盖（SVG 文字需显式设置白色背景矩形）
 * @returns {{ labelBgStyle: object, labelBgPadding: number[], labelStyle: object }}
 */
export function getEdgeLabelProps() {
  return {
    labelBgStyle: { fill: 'rgba(255, 255, 255, 0.95)', fillOpacity: 0.95 },
    labelBgPadding: [8, 4],
    labelStyle: { fontSize: 12, fill: '#606266' }
  }
}

/**
 * 将后端节点数组转换为 Vue Flow 节点数组
 * @param {Array} backendNodes - 后端节点列表
 * @param {Array} backendRoles - 后端动态角色列表
 * @returns {{ nodes: Array, nodeIdMap: object }} Vue Flow 节点数组及 node_id → flowId 映射
 */
export function loadNodesFromBackend(backendNodes, backendRoles = []) {
  const nodeIdMap = {}
  const nodes = backendNodes.map(n => {
    const flowId = `node-${n.node_id}`
    nodeIdMap[n.node_id] = flowId

    // 绑定到此节点的角色列表
    const nodeRoles = backendRoles
      .filter(r => r.node_id === n.node_id)
      .map(r => ({
        role_key: r.role_key,
        role_name: r.role_name,
        is_required: r.is_required,
        role_id: r.role_id
      }))

    return {
      id: flowId,
      type: getFlowNodeType(n.node_type),
      position: { x: n.position_x || 0, y: n.position_y || 0 },
      data: {
        label: n.node_name,
        node_key: n.node_key,
        node_type: n.node_type,
        node_category: n.node_category,
        node_id: n.node_id,
        parent_group_id: n.parent_group_id ? `node-${n.parent_group_id}` : null,
        roles: nodeRoles,
        sort_order: n.sort_order,
        triggerConditions: []
      }
    }
  })
  return { nodes, nodeIdMap }
}

/**
 * 将后端连线数组转换为 Vue Flow 连线数组
 * 参数：
 *   backendEdges (Array)  - 后端连线列表
 *   nodeIdMap    (object) - node_id → flowId 映射
 *   nodes        (Array)  - 已转换的 Vue Flow 节点数组（用于 branch_in 连接点索引计算）
 * 返回：Array - Vue Flow 连线数组
 */
export function loadEdgesFromBackend(backendEdges, nodeIdMap, nodes = []) {
  // 预计算每个分支组的子分支排序索引：parentGroupId → [子分支 flowId 按 sort_order 排序]
  const branchGroupChildIndex = _buildBranchChildIndex(nodes)

  return backendEdges.map(e => {
    const { style, animated, markerEnd, sourceHandle, targetHandle, pathOptions } = getEdgeStyle(e.edge_type)
    const labelProps = getEdgeLabelProps()

    // branch_in 边需要连接到分支组 BranchGroupNode 中对应角色行的独立 Handle
    let resolvedSourceHandle = sourceHandle
    if (e.edge_type === 'branch_in') {
      const sourceFlowId = nodeIdMap[e.source_node_id] || `node-${e.source_node_id}`
      const targetFlowId = nodeIdMap[e.target_node_id] || `node-${e.target_node_id}`
      const childList = branchGroupChildIndex[sourceFlowId]
      if (childList) {
        const idx = childList.indexOf(targetFlowId)
        if (idx >= 0) {
          resolvedSourceHandle = `branch-source-${idx}`
        }
      }
    }

    const edgeObj = {
      id: `edge-${e.edge_id}`,
      source: nodeIdMap[e.source_node_id] || `node-${e.source_node_id}`,
      target: nodeIdMap[e.target_node_id] || `node-${e.target_node_id}`,
      label: e.edge_label || '',
      type: 'smoothstep',
      animated,
      markerEnd,
      sourceHandle: resolvedSourceHandle,
      targetHandle,
      data: { edge_id: e.edge_id, edge_type: e.edge_type },
      style,
      ...labelProps
    }
    if (pathOptions) {
      edgeObj.pathOptions = pathOptions
    }
    return edgeObj
  })
}

/**
 * 预计算分支组的子分支索引映射
 * 参数：nodes (Array) - Vue Flow 节点数组
 * 返回：object - { parentGroupFlowId: [子分支flowId按sort_order排序] }
 */
function _buildBranchChildIndex(nodes) {
  const map = {}
  if (!nodes || !nodes.length) return map
  const branchNodes = nodes.filter(n => n.data?.node_type === 'branch' && n.data?.parent_group_id)
  branchNodes.forEach(n => {
    const parentId = n.data.parent_group_id
    if (!map[parentId]) map[parentId] = []
    map[parentId].push(n)
  })
  // 按 sort_order 排序并只保留 id
  Object.keys(map).forEach(k => {
    map[k].sort((a, b) => (a.data?.sort_order || 0) - (b.data?.sort_order || 0))
    map[k] = map[k].map(n => n.id)
  })
  return map
}

/**
 * 将后端触发条件列表映射到对应的 Vue Flow 节点 data.triggerConditions（原地修改）
 * @param {Array} nodes - Vue Flow 节点数组（会被直接修改）
 * @param {Array} backendConditions - 后端触发条件列表
 * @param {object} nodeIdMap - node_id → flowId 映射
 */
export function mapTriggerConditionsToNodes(nodes, backendConditions, nodeIdMap) {
  backendConditions.forEach(c => {
    const flowId = nodeIdMap[c.node_id]
    const targetNode = nodes.find(n => n.id === flowId)
    if (!targetNode) return
    if (!targetNode.data.triggerConditions) targetNode.data.triggerConditions = []

    // 反查目标节点 node_key
    let targetNodeKey = null
    if (c.target_node_id) {
      const tFlowId = nodeIdMap[c.target_node_id]
      const tNode = nodes.find(n => n.id === tFlowId)
      targetNodeKey = tNode?.data?.node_key || null
    }

    targetNode.data.triggerConditions.push({
      condition_type: c.condition_type,
      condition_config: c.condition_config || {},
      auto_transition: c.auto_transition ?? 1,
      target_node_key: targetNodeKey,
      // 初始化旧值追踪字段，使后端加载的条件在变更目标节点时也能正确删除旧连线
      _prevTargetKey: targetNodeKey
    })
  })
}

// ==================== 模板数据 → Vue Flow 格式 ====================

/**
 * 将模板节点数组转换为 Vue Flow 节点数组
 * @param {Array} templateNodes - 模板节点列表
 * @returns {Array} Vue Flow 节点数组
 */
export function loadNodesFromTemplate(templateNodes) {
  return templateNodes.map(n => ({
    id: `tpl-${n.node_key}`,
    type: getFlowNodeType(n.node_type),
    position: { x: n.position_x || 0, y: n.position_y || 0 },
    data: {
      label: n.node_name,
      node_key: n.node_key,
      node_type: n.node_type,
      node_category: n.node_category || 'active',
      parent_group_id: n.parent_group_key ? `tpl-${n.parent_group_key}` : null,
      // 读取模板节点中内嵌的角色配置（若有），使前端模板加载后角色直接可用
      roles: Array.isArray(n.roles) ? n.roles.map(r => ({
        role_key: r.role_key || '',
        role_name: r.role_name || '',
        is_required: r.is_required ?? 0
      })) : [],
      sort_order: n.sort_order,
      triggerConditions: []
    }
  }))
}

/**
 * 将模板连线数组转换为 Vue Flow 连线数组
 * 兼容两种字段名风格：
 *   - 数据库模板格式：source_node_key / target_node_key / edge_name
 *   - 旧版前端格式：source / target / label
 * @param {Array} templateEdges - 模板连线列表
 * @param {Array} templateNodes - 模板节点列表（用于校验节点存在性）
 * @returns {Array} Vue Flow 连线数组
 */
export function loadEdgesFromTemplate(templateEdges, templateNodes) {
  const nodeKeySet = new Set(templateNodes.map(n => n.node_key))
  // 预计算分支组→子分支索引（模板用 node_key 作为 ID 前缀 tpl-）
  const branchChildMap = {}
  templateNodes.filter(n => n.node_type === 'branch' && n.parent_group_key).forEach(n => {
    const parentId = `tpl-${n.parent_group_key}`
    if (!branchChildMap[parentId]) branchChildMap[parentId] = []
    branchChildMap[parentId].push(n)
  })
  Object.keys(branchChildMap).forEach(k => {
    branchChildMap[k].sort((a, b) => (a.sort_order || 0) - (b.sort_order || 0))
    branchChildMap[k] = branchChildMap[k].map(n => `tpl-${n.node_key}`)
  })

  return templateEdges
    .map(e => {
      // 兼容数据库模板格式（source_node_key）与旧版格式（source）
      const srcKey = e.source_node_key || e.source || ''
      const tgtKey = e.target_node_key || e.target || ''
      return { ...e, _srcKey: srcKey, _tgtKey: tgtKey }
    })
    .filter(e => nodeKeySet.has(e._srcKey) && nodeKeySet.has(e._tgtKey))
    .map(e => {
      const { style, animated, markerEnd, sourceHandle, targetHandle } = getEdgeStyle(e.edge_type || 'normal')
      const labelProps = getEdgeLabelProps()

      // branch_in 边：解析到对应角色行的独立 Handle
      let resolvedSourceHandle = sourceHandle
      if ((e.edge_type || 'normal') === 'branch_in') {
        const srcFlowId = `tpl-${e._srcKey}`
        const tgtFlowId = `tpl-${e._tgtKey}`
        const childList = branchChildMap[srcFlowId]
        if (childList) {
          const idx = childList.indexOf(tgtFlowId)
          if (idx >= 0) {
            resolvedSourceHandle = `branch-source-${idx}`
          }
        }
      }

      return {
        id: `tpl-edge-${e._srcKey}-${e._tgtKey}-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
        source: `tpl-${e._srcKey}`,
        target: `tpl-${e._tgtKey}`,
        label: e.edge_label || e.edge_name || e.label || '',
        type: 'smoothstep',
        animated,
        markerEnd,
        sourceHandle: resolvedSourceHandle,
        targetHandle,
        data: { edge_type: e.edge_type || 'normal' },
        style,
        ...labelProps
      }
    })
}

// ==================== Vue Flow 格式 → 后端格式 ====================

/**
 * 将 Vue Flow 节点数组转换为后端保存格式
 * @param {Array} nodes - Vue Flow 节点数组
 * @returns {Array} 后端节点数组
 */
export function buildBackendNodes(nodes) {
  return nodes.map((n, idx) => ({
    node_key: n.data.node_key,
    node_name: n.data.label,
    node_type: n.data.node_type,
    node_category: n.data.node_category || 'active',
    parent_group_key: n.data.parent_group_id
      ? nodes.find(pn => pn.id === n.data.parent_group_id)?.data?.node_key || null
      : null,
    sort_order: idx,
    position_x: Math.round(n.position.x),
    position_y: Math.round(n.position.y)
  }))
}

/**
 * 将 Vue Flow 连线数组转换为后端保存格式
 * @param {Array} nodes - Vue Flow 节点数组（用于 id → node_key 映射）
 * @param {Array} edges - Vue Flow 连线数组
 * @returns {Array} 后端连线数组
 */
export function buildBackendEdges(nodes, edges) {
  const nodeIdToKeyMap = {}
  nodes.forEach(n => { nodeIdToKeyMap[n.id] = n.data.node_key })
  return edges.map(e => ({
    source_node_key: nodeIdToKeyMap[e.source] || e.source,
    target_node_key: nodeIdToKeyMap[e.target] || e.target,
    edge_label: e.label || '',
    edge_type: e.data?.edge_type || 'normal'
  }))
}

/**
 * 从节点数据归集动态角色为扁平列表
 * @param {Array} nodes - Vue Flow 节点数组
 * @returns {Array} 后端动态角色数组
 */
export function buildBackendRoles(nodes) {
  const roles = []
  nodes.forEach(n => {
    if (n.data.roles && n.data.roles.length > 0) {
      n.data.roles.forEach(r => {
        roles.push({
          node_key: n.data.node_key,
          role_key: r.role_key,
          role_name: r.role_name,
          is_required: r.is_required || 0,
          role_type: n.data.node_type === 'branch' ? 'branch' : 'node'
        })
      })
    }
  })
  return roles
}

/**
 * 从节点 data.triggerConditions 归集触发条件为扁平列表
 * @param {Array} nodes - Vue Flow 节点数组
 * @returns {Array} 后端触发条件数组
 */
export function collectTriggerConditions(nodes) {
  const conditions = []
  nodes.forEach(n => {
    const conds = n.data.triggerConditions || []
    conds.forEach(c => {
      if (!c.condition_type) return
      conditions.push({
        node_key: n.data.node_key,
        condition_type: c.condition_type,
        condition_config: c.condition_config || {},
        auto_transition: c.auto_transition ?? 1,
        target_node_key: c.target_node_key || null
      })
    })
  })
  return conditions
}

// ==================== 触发条件连线管理 ====================

/**
 * 根据触发条件目标节点变更，计算更新后的连线数组（不直接修改原数组）
 * @param {Array} edges - 当前连线数组
 * @param {Array} nodes - 当前节点数组
 * @param {string} sourceId - 触发源节点的 Vue Flow id
 * @param {string|null} oldKey - 旧目标节点 node_key（变更前）
 * @param {string|null} newKey - 新目标节点 node_key（变更后）
 * @returns {Array} 更新后的新连线数组
 */
export function updateTriggerEdges(edges, nodes, sourceId, oldKey, newKey) {
  // 先移除旧的触发连线
  let result = edges.filter(e => {
    if (e.data?.edge_type !== 'trigger' || e.source !== sourceId) return true
    if (!oldKey) return true
    const oldTarget = nodes.find(n => n.data?.node_key === oldKey)
    return !(oldTarget && e.target === oldTarget.id)
  })

  // 再追加新的触发连线
  if (newKey) {
    const newTarget = nodes.find(n => n.data?.node_key === newKey)
    if (newTarget) {
      const exists = result.some(
        e => e.source === sourceId && e.target === newTarget.id && e.data?.edge_type === 'trigger'
      )
      if (!exists) {
        const { style: triggerStyle, animated: triggerAnimated, markerEnd: triggerMarker, sourceHandle: triggerSrcHandle, targetHandle: triggerTgtHandle } = getEdgeStyle('trigger')
        const labelProps = getEdgeLabelProps()
        result = [...result, {
          id: `trigger-${sourceId}-${newTarget.id}-${Date.now()}`,
          source: sourceId,
          target: newTarget.id,
          label: '触发',
          type: 'smoothstep',
          animated: triggerAnimated,
          markerEnd: triggerMarker,
          sourceHandle: triggerSrcHandle,
          targetHandle: triggerTgtHandle,
          style: triggerStyle,
          data: { edge_type: 'trigger' },
          ...labelProps
        }]
      }
    }
  }
  return result
}

// ==================== 自动布局（dagre） ====================

/**
 * 使用 dagre 对节点进行自动布局（原地修改节点 position 属性）
 *
 * 布局策略：
 *   1. 主流程节点（start/normal/branch_group/end）参与 dagre 拓扑计算
 *   2. branch（角色分支子节点）不参与 dagre，而是在主流程布局完成后
 *      根据父分支组位置进行手动垂直偏移排列
 *   3. trigger 边视为正向流转参与拓扑（解决子图断连问题）
 *   4. reject 边不参与拓扑（避免引入反向依赖干扰排列）
 *   5. branch_in 边跳过（分支子节点不在 dagre 图中）
 *   6. branch_out 边转换为「分支组 → 汇聚节点」的虚拟边（保持主流连通性）
 *
 * 参数：
 *   nodes      (Array)  - Vue Flow 节点数组（会被原地修改 position）
 *   edges      (Array)  - Vue Flow 连线数组（只读）
 *   options    (object) - dagre 配置项
 *     rankdir    (string) - 布局方向，'TB' 或 'LR'，默认 'TB'
 *     nodesep    (number) - 同层节点间距，默认 60
 *     ranksep    (number) - 层级间距，默认 80
 *     nodeWidth  (number) - 节点宽度（居中计算），默认 180
 *     nodeHeight (number) - 节点高度（居中计算），默认 50
 * 返回：无（原地修改）
 */
export function runDagreLayout(nodes, edges, options = {}) {
  const {
    rankdir = 'TB',
    nodesep = 60,
    ranksep = 80,
    nodeWidth = 180,
    nodeHeight = 50
  } = options

  // 区分分支子节点与主流程节点
  const branchNodeIds = new Set(
    nodes.filter(n => n.data?.node_type === 'branch').map(n => n.id)
  )

  const g = new dagre.graphlib.Graph()
  g.setDefaultEdgeLabel(() => ({}))
  g.setGraph({ rankdir, nodesep, ranksep })

  // 只将主流程节点（非 branch）加入 dagre 图
  nodes.forEach(node => {
    if (branchNodeIds.has(node.id)) return
    g.setNode(node.id, { width: nodeWidth, height: nodeHeight })
  })

  // 收集 branch_out 边，用于为分支组创建「分支组 → 汇聚目标」虚拟边
  const branchGroupOutTargets = {}
  edges.forEach(edge => {
    const edgeType = edge.data?.edge_type || ''
    // 回退边不参与拓扑
    if (edgeType === 'reject') return
    // branch_in 边跳过（分支子节点不在图中）
    if (edgeType === 'branch_in') return
    // branch_out 边：记录汇聚目标，稍后为分支组添加虚拟边
    if (edgeType === 'branch_out') {
      const branchNode = nodes.find(n => n.id === edge.source)
      const parentGroupId = branchNode?.data?.parent_group_id
      if (parentGroupId && g.hasNode(edge.target)) {
        if (!branchGroupOutTargets[parentGroupId]) {
          branchGroupOutTargets[parentGroupId] = new Set()
        }
        branchGroupOutTargets[parentGroupId].add(edge.target)
      }
      return
    }
    // normal / trigger 边正常加入拓扑
    if (g.hasNode(edge.source) && g.hasNode(edge.target)) {
      g.setEdge(edge.source, edge.target)
    }
  })

  // 为分支组添加到汇聚节点的虚拟边，保持主流程连通
  // minlen=3 确保分支组与汇聚节点之间预留充足空间容纳分支子节点和连线标签
  Object.entries(branchGroupOutTargets).forEach(([groupId, targets]) => {
    targets.forEach(targetId => {
      if (g.hasNode(groupId) && g.hasNode(targetId)) {
        g.setEdge(groupId, targetId, { minlen: 4 })
      }
    })
  })

  dagre.layout(g)

  // 更新主流程节点位置
  nodes.forEach(node => {
    if (branchNodeIds.has(node.id)) return
    const pos = g.node(node.id)
    if (pos) {
      node.position = { x: pos.x - nodeWidth / 3, y: pos.y - nodeHeight / 3 }
    }
  })

  // 手动定位分支子节点
  // 规则：
  //   - 1 个分支：与父分支组同一水平线，形成直线连接
  //   - 多个分支：在父分支组右侧、向上展开排列（第一个分支在最上方）
  //     父分支组保持在主流程线上，分支子节点整体向上偏移避免遮挡主流程
  nodes.forEach(node => {
    if (!branchNodeIds.has(node.id)) return
    const parentGroupId = node.data?.parent_group_id
    if (!parentGroupId) return
    const parentNode = nodes.find(n => n.id === parentGroupId)
    if (!parentNode) return

    // 获取同组所有分支，按 sort_order 排序保证顺序稳定
    const siblings = nodes
      .filter(n => n.data?.parent_group_id === parentGroupId && branchNodeIds.has(n.id))
      .sort((a, b) => (a.data?.sort_order || 0) - (b.data?.sort_order || 0))
    const siblingIndex = siblings.indexOf(node)
    const totalSiblings = siblings.length

    // 水平位置：父分支组与汇聚目标的中间偏右
    const parentX = parentNode.position.x
    // 查找汇聚目标节点用于居中计算
    const outEdge = edges.find(
      e => e.source === node.id && e.data?.edge_type === 'branch_out'
    )
    const targetNode = outEdge ? nodes.find(n => n.id === outEdge.target) : null
    const targetX = targetNode ? targetNode.position.x : parentX + ranksep * 2
    const branchX = parentX + (targetX - parentX) * 0.45

    const parentY = parentNode.position.y
    // 分支间垂直间距：节点高度 + 充裕空间确保连线标签不被遮挡
    const verticalSpacing = nodeHeight + 80

    if (totalSiblings === 1) {
      // 单个分支：与父分支组同行，一条直线连过去
      node.position = { x: branchX, y: parentY }
    } else {
      // 多个分支：全部向上展开排列
      // 最下方的分支与父分支组顶部对齐，其余依次向上
      // 额外上移 nodeHeight 确保不遮挡下方回退线
      const bottomY = parentY - nodeHeight
      node.position = {
        x: branchX,
        y: bottomY - (totalSiblings - 1 - siblingIndex) * verticalSpacing
      }
    }
  })
}
