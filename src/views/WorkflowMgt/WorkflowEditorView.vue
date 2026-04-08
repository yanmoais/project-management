<template>
  <div class="workflow-editor-view">
    <!-- 顶部工具栏 -->
    <div class="editor-toolbar">
      <div class="toolbar-left">
        <el-button
          text
          @click="goBack"
        >
          <el-icon><ArrowLeft /></el-icon> 返回
        </el-button>
        <el-divider direction="vertical" />
        <span
          v-if="!editingName"
          class="workflow-title"
          @dblclick="editingName = true"
        >
          {{ workflowStore.workflowName || '未命名工作流' }}
          <el-icon class="edit-icon"><Edit /></el-icon>
        </span>
        <el-input
          v-else
          v-model="workflowStore.workflowName"
          size="small"
          style="width: 240px"
          @blur="editingName = false"
          @keyup.enter="editingName = false"
        />
        <el-tag
          type="info"
          size="small"
          class="ml-2"
        >
          v{{ workflowStore.workflowVersion }}
        </el-tag>
      </div>
      <div class="toolbar-center">
        <el-button-group>
          <el-button
            size="small"
            :disabled="!workflowStore.canUndo"
            @click="workflowStore.undo()"
          >
            <el-icon><RefreshLeft /></el-icon> 撤销
          </el-button>
          <el-button
            size="small"
            :disabled="!workflowStore.canRedo"
            @click="workflowStore.redo()"
          >
            <el-icon><RefreshRight /></el-icon> 重做
          </el-button>
        </el-button-group>
        <el-button
          size="small"
          @click="autoLayout"
        >
          <el-icon><Grid /></el-icon> 自动布局
        </el-button>
        <el-button
          size="small"
          @click="fitView"
        >
          <el-icon><FullScreen /></el-icon> 适应画布
        </el-button>
      </div>
      <div class="toolbar-right">
        <el-button
          type="primary"
          :loading="saving"
          @click="handleSave"
        >
          <el-icon><Check /></el-icon> 保存
        </el-button>
      </div>
    </div>

    <!-- 编辑器主体 -->
    <div class="editor-body">
      <!-- 左侧节点面板 -->
      <div class="node-palette">
        <div class="palette-title">
          节点类型
        </div>
        <div
          class="palette-item"
          draggable="true"
          @dragstart="(e) => onDragStart(e, 'normal')"
        >
          <div class="palette-node normal">
            <el-icon><Document /></el-icon>
          </div>
          <span>普通节点</span>
        </div>
        <div
          class="palette-item"
          draggable="true"
          @dragstart="(e) => onDragStart(e, 'branch_group')"
        >
          <div class="palette-node branch-group">
            <el-icon><Share /></el-icon>
          </div>
          <span>角色任务分支</span>
        </div>
      </div>

      <!-- 中间画布 -->
      <div
        class="canvas-area"
        @drop="onDrop"
        @dragover.prevent
      >
        <VueFlow
          ref="vueFlowRef"
          v-model:nodes="workflowStore.nodes"
          v-model:edges="workflowStore.edges"
          :node-types="nodeTypes"
          :default-viewport="{ zoom: 1, x: 0, y: 0 }"
          :snap-to-grid="true"
          :snap-grid="[15, 15]"
          fit-view-on-init
          @node-click="onNodeClick"
          @edge-click="onEdgeClick"
          @pane-click="onPaneClick"
          @connect="onConnect"
        >
          <Background
            pattern-color="#aaa"
            :gap="20"
          />
          <Controls />
          <MiniMap />

          <!-- 自定义节点：起止节点 -->
          <template #node-startEnd="nodeProps">
            <StartEndNode :data="nodeProps.data" />
          </template>
          <!-- 自定义节点：普通节点 -->
          <template #node-normal="nodeProps">
            <NormalNode :data="nodeProps.data" />
          </template>
          <!-- 自定义节点：分支组 -->
          <template #node-branchGroup="nodeProps">
            <BranchGroupNode
              :data="nodeProps.data"
              :node-id="nodeProps.id"
              :all-nodes="workflowStore.nodes"
            />
          </template>
          <!-- 自定义节点：分支节点 -->
          <template #node-branch="nodeProps">
            <BranchNode :data="nodeProps.data" />
          </template>
        </VueFlow>
      </div>

      <!-- 右侧属性面板 -->
      <div
        v-if="workflowStore.selectedNode || workflowStore.selectedEdge"
        class="property-panel"
      >
        <!-- 节点属性 -->
        <div
          v-if="workflowStore.selectedNode"
          class="panel-content"
        >
          <div class="panel-header">
            <span>节点属性</span>
            <el-button
              v-if="!isFixedNode(workflowStore.selectedNode)"
              text
              type="danger"
              size="small"
              @click="deleteSelectedNode"
            >
              <el-icon><Delete /></el-icon> 删除
            </el-button>
          </div>

          <el-form
            label-position="top"
            size="small"
          >
            <el-form-item label="节点名称">
              <el-input
                v-model="workflowStore.selectedNode.data.label"
                :disabled="isFixedNode(workflowStore.selectedNode)"
                @change="onNodeDataChange"
              />
            </el-form-item>
            <el-form-item label="节点标识">
              <el-input
                v-model="workflowStore.selectedNode.data.node_key"
                disabled
              />
            </el-form-item>
            <el-form-item label="节点类型">
              <el-tag size="small">
                {{ nodeTypeLabel(workflowStore.selectedNode.type) }}
              </el-tag>
            </el-form-item>

            <!-- 角色任务分支：显示角色分支子节点列表 -->
            <template v-if="workflowStore.selectedNode.type === 'branchGroup'">
              <el-divider content-position="left">
                角色任务配置 <el-icon style="margin-left: 4px; vertical-align: middle;">
                  <InfoFilled />
                </el-icon>
              </el-divider>
              <div class="branch-group-hint">
                角色任务分支用于配置多个用户角色（如"前端开发"、"后端开发"），
                配置的角色将在前端动态展示人员字段。各角色子任务全部完成后可自动流转至下一节点。
                注意：角色任务分支不会作为需求的流程状态展示。
              </div>
              <div class="branch-list">
                <div
                  v-for="child in getBranchChildren(workflowStore.selectedNode.id)"
                  :key="child.id"
                  class="branch-child-item"
                >
                  <el-icon><Connection /></el-icon>
                  <span>{{ child.data.label }}</span>
                </div>
                <div
                  v-if="getBranchChildren(workflowStore.selectedNode.id).length === 0"
                  class="empty-branch-hint"
                >
                  暂无角色分支，请点击下方按钮添加
                </div>
              </div>
              <el-button
                size="small"
                type="primary"
                text
                @click="addBranchChild"
              >
                <el-icon><Plus /></el-icon> 添加角色分支
              </el-button>
            </template>

            <!-- 角色任务分支配置：普通节点、分支节点均可配置角色 -->
            <template v-if="workflowStore.selectedNode.type === 'normal' || workflowStore.selectedNode.type === 'branch'">
              <el-divider content-position="left">
                角色任务配置
              </el-divider>
              <div class="role-config">
                <div
                  v-for="(role, idx) in workflowStore.selectedNode.data.roles || []"
                  :key="idx"
                  class="role-item"
                >
                  <el-input
                    v-model="role.role_name"
                    placeholder="角色名称"
                    size="small"
                    style="flex: 1"
                    @change="onNodeDataChange"
                  />
                  <el-input
                    v-model="role.role_key"
                    placeholder="标识"
                    size="small"
                    style="width: 100px"
                    @change="onNodeDataChange"
                  />
                  <el-button
                    text
                    type="danger"
                    size="small"
                    @click="removeRole(idx)"
                  >
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
                <el-button
                  size="small"
                  type="primary"
                  text
                  @click="addRole"
                >
                  <el-icon><Plus /></el-icon> 添加角色
                </el-button>
              </div>
            </template>

            <!-- 配置（分支组、普通、分支节点可配置） -->
            <template v-if="workflowStore.selectedNode.type !== 'startEnd'">
              <el-divider content-position="left">
                触发条件
              </el-divider>
              <TriggerConditionConfig
                v-model="workflowStore.selectedNode.data.triggerConditions"
                :node-type="workflowStore.selectedNode.type"
                :all-nodes="workflowStore.nodes"
                :all-edges="workflowStore.edges"
                :current-node-id="workflowStore.selectedNode.id"
                @target-change="onTriggerTargetChange"
              />
            </template>
          </el-form>
        </div>

        <!-- 连线属性 -->
        <div
          v-if="workflowStore.selectedEdge && !workflowStore.selectedNode"
          class="panel-content"
        >
          <div class="panel-header">
            <span>连线属性</span>
            <el-button
              text
              type="danger"
              size="small"
              @click="deleteSelectedEdge"
            >
              <el-icon><Delete /></el-icon> 删除
            </el-button>
          </div>
          <el-form
            label-position="top"
            size="small"
          >
            <el-form-item label="连线标签">
              <el-input
                v-model="workflowStore.selectedEdge.label"
                @change="onEdgeDataChange"
              />
            </el-form-item>
            <el-form-item label="连线类型">
              <el-select
                v-if="!['branch_in', 'branch_out'].includes(workflowStore.selectedEdge.data?.edge_type)"
                :model-value="workflowStore.selectedEdge.data?.edge_type || 'normal'"
                @change="(val) => { workflowStore.selectedEdge.data = { ...workflowStore.selectedEdge.data, edge_type: val }; onEdgeDataChange() }"
              >
                <el-option
                  label="普通流转"
                  value="normal"
                />
                <el-option
                  label="回退边"
                  value="reject"
                />
                <el-option
                  label="自动触发"
                  value="trigger"
                />
              </el-select>
              <el-tag
                v-else
                :type="workflowStore.selectedEdge.data?.edge_type === 'branch_in' ? 'success' : 'success'"
                size="small"
              >
                {{ workflowStore.selectedEdge.data?.edge_type === 'branch_in' ? '分支入' : '分支出' }}
              </el-tag>
            </el-form-item>
          </el-form>
        </div>
      </div>

      <!-- 无选中时的提示 -->
      <div
        v-else
        class="property-panel empty-panel"
      >
        <div class="empty-tip">
          <el-icon
            :size="40"
            color="#c0c4cc"
          >
            <InfoFilled />
          </el-icon>
          <p>点击节点或连线查看属性</p>
          <p class="sub-tip">
            从左侧拖拽节点到画布创建新节点
          </p>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 工作流编辑器页面（全页面路由模式）
 * 功能：可视化拖拽编辑工作流节点、连线、角色配置
 * 状态管理：统一使用 Pinia store（useWorkflowEditorStore），与弹窗编辑器保持完全一致的渲染方式
 * 依赖：@vue-flow/core, @vue-flow/background, @vue-flow/controls, @vue-flow/minimap, dagre
 */
import { ref, onMounted, markRaw } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  ArrowLeft, Edit, RefreshLeft, RefreshRight, Grid, FullScreen,
  Check, Document, Share, Connection, Delete, Plus, InfoFilled
} from '@element-plus/icons-vue'
import { VueFlow, useVueFlow } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import { Controls } from '@vue-flow/controls'
import { MiniMap } from '@vue-flow/minimap'
import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'
import '@vue-flow/controls/dist/style.css'
import '@vue-flow/minimap/dist/style.css'

import {
  getWorkflowFullData,
  saveWorkflowFullData
} from '@/api/WorkflowMgt/workflowApi'

// 自定义节点组件
import StartEndNode from './components/StartEndNode.vue'
import NormalNode from './components/NormalNode.vue'
import BranchGroupNode from './components/BranchGroupNode.vue'
import BranchNode from './components/BranchNode.vue'
import TriggerConditionConfig from './components/TriggerConditionConfig.vue'
import {
  nodeTypeLabel, isFixedNode, getEdgeStyle, getEdgeLabelProps,
  loadNodesFromBackend, loadEdgesFromBackend, mapTriggerConditionsToNodes,
  buildBackendNodes, buildBackendEdges, buildBackendRoles, collectTriggerConditions,
  updateTriggerEdges, runDagreLayout
} from '@/composables/useWorkflowEditor'
import { useWorkflowEditorStore } from '@/store/WorkflowMgt/WorkflowEditor'

const route = useRoute()
const router = useRouter()

// ======================== Pinia Store（唯一状态来源，与弹窗编辑器保持一致） ========================
const workflowStore = useWorkflowEditorStore()

// Vue Flow 自定义节点类型注册（markRaw 防止 Vue 响应式深层代理干扰 Vue Flow 内部钩子）
const nodeTypes = markRaw({
  startEnd: StartEndNode,
  normal: NormalNode,
  branchGroup: BranchGroupNode,
  branch: BranchNode
})

// ======================== 页面级本地状态（纯 UI 交互，无需持久化到 store） ========================
const editingName = ref(false)
const saving = ref(false)

// ======================== Vue Flow 实例 ========================
const vueFlowRef = ref(null)
const { fitView: doFitView, project } = useVueFlow()

// ======================== 画布事件处理 ========================

/**
 * 点击节点 — 选中该节点，清除连线选中及动画
 */
const onNodeClick = ({ node }) => {
  workflowStore.selectedNode = node
  workflowStore.selectedEdge = null
  clearEdgeAnim()
}

/** 当前激活流转动画的连线 id */
let activeEdgeId = null

/**
 * 根据 edge_type 返回对应主色
 * @param {string} edgeType - 连线类型
 * @returns {string} 颜色 hex 值
 */
const getEdgeColor = (edgeType) => {
  const map = { reject: '#f56c6c', trigger: '#e6a23c', branch_in: '#67c23a', branch_out: '#67c23a' }
  return map[edgeType] || '#5b5bce'
}

/**
 * 清除当前激活动画连线的增强效果，恢复原始样式
 * Pinia store 是深层 reactive，直接属性突变即可被 Vue Flow 感知（无需 immutable 替换）
 */
const clearEdgeAnim = () => {
  if (activeEdgeId) {
    const prevEdge = workflowStore.edges.find(e => e.id === activeEdgeId)
    if (prevEdge) {
      const { animated, style, markerEnd } = getEdgeStyle(prevEdge.data?.edge_type || 'normal')
      prevEdge.animated = animated
      prevEdge.style = { ...style }
      prevEdge.markerEnd = markerEnd
    }
    activeEdgeId = null
  }
}

/**
 * 点击连线 — 选中并开启流转动画，直到取消选中才恢复
 */
const onEdgeClick = ({ edge }) => {
  workflowStore.selectedEdge = edge
  workflowStore.selectedNode = null
  clearEdgeAnim()
  const targetEdge = workflowStore.edges.find(e => e.id === edge.id)
  if (targetEdge) {
    const color = getEdgeColor(targetEdge.data?.edge_type)
    targetEdge.animated = true
    targetEdge.style = { ...targetEdge.style, strokeWidth: 3 }
    targetEdge.markerEnd = { type: 'arrowclosed', color, width: 13, height: 13 }
    activeEdgeId = edge.id
  }
}

/**
 * 点击画布空白处 — 取消所有选中及动画
 */
const onPaneClick = () => {
  workflowStore.selectedNode = null
  workflowStore.selectedEdge = null
  clearEdgeAnim()
}

/**
 * 拖拽新建连线时创建连线对象
 * @param {object} params - Vue Flow connect 事件参数
 */
const onConnect = (params) => {
  workflowStore.pushUndo()
  const { style, animated, markerEnd } = getEdgeStyle('normal')
  const labelProps = getEdgeLabelProps()
  const newEdge = {
    id: `e-${params.source}-${params.target}`,
    source: params.source,
    target: params.target,
    label: '',
    type: 'smoothstep',
    animated,
    markerEnd,
    data: { edge_type: 'normal' },
    style,
    ...labelProps
  }
  workflowStore.edges.push(newEdge)
}

// ======================== 拖拽新增节点 ========================

/** 当前拖拽的节点类型 */
let dragType = ''

/**
 * 从左侧面板开始拖拽节点
 * @param {DragEvent} e - 拖拽事件
 * @param {string} type - 节点类型
 */
const onDragStart = (e, type) => {
  dragType = type
  e.dataTransfer.effectAllowed = 'move'
}

/**
 * 在画布上释放拖拽 — 创建并添加新节点
 * @param {DragEvent} e - 拖拽释放事件
 */
const onDrop = (e) => {
  if (!dragType) return
  workflowStore.pushUndo()

  const canvasEl = e.currentTarget.querySelector('.vue-flow__viewport')
  if (!canvasEl) return
  const bounds = canvasEl.getBoundingClientRect()

  // 将屏幕坐标转为画布坐标
  const position = project({
    x: e.clientX - bounds.left,
    y: e.clientY - bounds.top
  })

  const { id: nodeId, key: nodeKey } = workflowStore.getNextNodeId()
  let newNode = null

  if (dragType === 'normal') {
    newNode = {
      id: nodeId,
      type: 'normal',
      position,
      data: {
        label: `新节点`,
        node_key: nodeKey,
        node_type: 'normal',
        node_category: 'active',
        roles: []
      }
    }
  } else if (dragType === 'branch_group') {
    newNode = {
      id: nodeId,
      type: 'branchGroup',
      position,
      data: {
        label: `分支组`,
        node_key: nodeKey,
        node_type: 'branch_group',
        node_category: 'passive',
        roles: []
      }
    }
  } else if (dragType === 'branch') {
    newNode = {
      id: nodeId,
      type: 'branch',
      position,
      data: {
        label: `分支`,
        node_key: nodeKey,
        node_type: 'branch',
        node_category: 'active',
        parent_group_id: null,
        roles: []
      }
    }
  }

  if (newNode) {
    workflowStore.nodes.push(newNode)
  }
  dragType = ''
}

// ======================== 节点/连线操作 ========================

/**
 * 删除选中的节点（连带删除关联连线，由 store.deleteNode 处理）
 */
const deleteSelectedNode = () => {
  if (!workflowStore.selectedNode || isFixedNode(workflowStore.selectedNode)) return
  workflowStore.deleteNode(workflowStore.selectedNode.id)
}

/**
 * 删除选中的连线
 */
const deleteSelectedEdge = () => {
  if (!workflowStore.selectedEdge) return
  workflowStore.deleteEdge(workflowStore.selectedEdge.id)
}

/**
 * 节点数据变更回调（Pinia store 深层响应式，自动同步到 Vue Flow）
 */
const onNodeDataChange = () => {}

/**
 * 连线标签变更回调 — 同步更新 store 中对应连线的 label
 */
const onEdgeDataChange = () => {
  if (workflowStore.selectedEdge) {
    const edge = workflowStore.edges.find(e => e.id === workflowStore.selectedEdge.id)
    if (edge) {
      edge.label = workflowStore.selectedEdge.label
      // 切换边类型时同步样式、连接点和路径选项
      const edgeType = edge.data?.edge_type || 'normal'
      const { style, animated, markerEnd, sourceHandle, targetHandle, pathOptions } = getEdgeStyle(edgeType)
      edge.style = { ...style }
      edge.animated = animated
      edge.markerEnd = markerEnd
      edge.sourceHandle = sourceHandle || null
      edge.targetHandle = targetHandle || null
      edge.pathOptions = pathOptions || undefined
    }
  }
}

/**
 * 获取分支组下的分支子节点列表
 * @param {string} groupId - 分支组节点 Vue Flow id
 * @returns {Array} 子节点列表
 */
const getBranchChildren = (groupId) => {
  return workflowStore.nodes.filter(n => n.data?.parent_group_id === groupId)
}

/**
 * 为当前选中的分支组添加分支子节点
 * 同步创建从分支组到新子节点的 branch_out 连线，避免用户手动连接
 */
const addBranchChild = () => {
  if (!workflowStore.selectedNode) return
  const parentNode = workflowStore.selectedNode
  workflowStore.pushUndo()
  const { id: nodeId, key: nodeKey } = workflowStore.getNextNodeId()
  const childNode = {
    id: nodeId,
    type: 'branch',
    position: {
      x: parentNode.position.x + Math.random() * 100,
      y: parentNode.position.y + 120
    },
    data: {
      label: `分支`,
      node_key: nodeKey,
      node_type: 'branch',
      node_category: 'active',
      parent_group_id: parentNode.id,
      roles: []
    }
  }
  workflowStore.nodes.push(childNode)
  // 自动创建从 IF 分支组 → 新分支子节点的连线，保持流程拓扑完整
  const { style, animated, markerEnd, sourceHandle, targetHandle } = getEdgeStyle('branch_out')
  const newEdge = {
    id: `branch-${parentNode.id}-${nodeId}-${Date.now()}`,
    source: parentNode.id,
    target: nodeId,
    label: '',
    type: 'smoothstep',
    animated,
    markerEnd,
    sourceHandle,
    targetHandle,
    style,
    data: { edge_type: 'branch_out' },
    ...getEdgeLabelProps()
  }
  workflowStore.setEdges([...workflowStore.edges, newEdge])
}

/**
 * 为当前选中节点添加角色配置项
 */
const addRole = () => {
  if (!workflowStore.selectedNode) return
  workflowStore.pushUndo()
  if (!workflowStore.selectedNode.data.roles) {
    workflowStore.selectedNode.data.roles = []
  }
  workflowStore.selectedNode.data.roles.push({ role_key: '', role_name: '', is_required: 0 })
}

/**
 * 删除当前选中节点的指定角色
 * @param {number} idx - 角色索引
 */
const removeRole = (idx) => {
  if (!workflowStore.selectedNode?.data?.roles) return
  workflowStore.pushUndo()
  workflowStore.selectedNode.data.roles.splice(idx, 1)
}

/**
 * 触发条件目标节点变更时，动态增删触发连线
 * 注意：必须通过 setEdges 替换引用而非 splice 原地修改，
 * 否则 Vue Flow v-model 浅层 watch 无法检测到变更，边不会重渲染
 * @param {{ oldKey: string|null, newKey: string|null }} param - 旧/新目标节点 key
 */
const onTriggerTargetChange = ({ oldKey, newKey }) => {
  if (!workflowStore.selectedNode) return
  workflowStore.pushUndo()
  const updatedEdges = updateTriggerEdges(
    workflowStore.edges,
    workflowStore.nodes,
    workflowStore.selectedNode.id,
    oldKey,
    newKey
  )
  workflowStore.setEdges(updatedEdges)
}

// ======================== 自动布局（dagre） ========================

/**
 * 使用 dagre 对节点自动分层布局（LR 水平模式，与弹窗编辑器保持一致）
 */
const autoLayout = () => {
  workflowStore.pushUndo()
  runDagreLayout(workflowStore.nodes, workflowStore.edges, {
    rankdir: 'LR', nodesep: 80, ranksep: 180, nodeWidth: 220, nodeHeight: 100
  })
}

/**
 * 适应画布视图
 */
const fitView = () => {
  doFitView({ padding: 0.2 })
}

// ======================== 返回 ========================

/**
 * 返回工作流列表页
 */
const goBack = () => {
  router.push({ name: 'WorkflowManagement' })
}

// ======================== 数据加载 / 保存 ========================

/**
 * 从后端加载工作流完整数据并填充到 store
 */
const loadWorkflowData = async () => {
  workflowStore.resetCanvas()
  if (!workflowStore.workflowId) {
    initDefaultNodes()
    return
  }
  try {
    const res = await getWorkflowFullData(workflowStore.workflowId)
    if (res.code === 200 && res.data) {
      const data = res.data
      workflowStore.workflowName = data.workflow?.workflow_name || ''
      workflowStore.workflowVersion = data.workflow?.version || 1

      const { nodes: flowNodes, nodeIdMap } = loadNodesFromBackend(
        data.nodes || [],
        data.dynamic_roles || []
      )
      workflowStore.nodes.push(...flowNodes)
      const flowEdges = loadEdgesFromBackend(data.edges || [], nodeIdMap, flowNodes)
      workflowStore.edges.push(...flowEdges)
      mapTriggerConditionsToNodes(workflowStore.nodes, data.trigger_conditions || [], nodeIdMap)

      // 同步 store 节点计数器，避免新增节点时 key 与已有节点冲突
      workflowStore.setNodeCounterMin((data.nodes || []).length + 10)
    }
  } catch (err) {
    console.error('加载工作流数据失败:', err)
    ElMessage.error('加载工作流数据失败')
  }
}

/**
 * 初始化默认的起止节点（新建工作流时使用）
 */
const initDefaultNodes = () => {
  workflowStore.nodes.push(
    {
      id: 'start-node',
      type: 'startEnd',
      position: { x: 100, y: 250 },
      data: { label: '开始', node_key: 'start', node_type: 'start', node_category: 'start', roles: [] }
    },
    {
      id: 'end-node',
      type: 'startEnd',
      position: { x: 800, y: 250 },
      data: { label: '结束', node_key: 'end', node_type: 'end', node_category: 'end', roles: [] }
    }
  )
}

/**
 * 保存工作流完整数据到后端
 */
const handleSave = async () => {
  if (!workflowStore.workflowId) {
    ElMessage.warning('请先创建工作流定义')
    return
  }
  saving.value = true
  try {
    const payload = {
      workflow_id: workflowStore.workflowId,
      nodes: buildBackendNodes(workflowStore.nodes),
      edges: buildBackendEdges(workflowStore.nodes, workflowStore.edges),
      dynamic_roles: buildBackendRoles(workflowStore.nodes),
      trigger_conditions: collectTriggerConditions(workflowStore.nodes)
    }
    const res = await saveWorkflowFullData(payload)
    if (res.code === 200) {
      ElMessage.success('保存成功')
      workflowStore.workflowVersion = (workflowStore.workflowVersion || 1) + 1
      await loadWorkflowData()
    } else {
      ElMessage.error(res.msg || '保存失败')
    }
  } catch (err) {
    console.error('保存工作流失败:', err)
    ElMessage.error('保存失败')
  } finally {
    saving.value = false
  }
}

// ======================== 初始化 ========================

onMounted(async () => {
  const id = route.params.id
  if (id) {
    workflowStore.workflowId = Number(id)
  }
  await loadWorkflowData()
})
</script>

<style scoped>
.workflow-editor-view {
  height: 100vh;
  display: flex;
  flex-direction: column;
  background: #f5f7fa;
}

/* 顶部工具栏 */
.editor-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 16px;
  background: #fff;
  border-bottom: 1px solid #e4e7ed;
  z-index: 10;
}
.toolbar-left {
  display: flex;
  align-items: center;
  gap: 8px;
}
.toolbar-center {
  display: flex;
  align-items: center;
  gap: 8px;
}
.toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}
.workflow-title {
  font-size: 15px;
  font-weight: 600;
  cursor: pointer;
  display: flex;
  align-items: center;
  gap: 4px;
}
.workflow-title .edit-icon {
  font-size: 12px;
  color: #c0c4cc;
}
.ml-2 {
  margin-left: 8px;
}

/* 编辑器主体 */
.editor-body {
  display: flex;
  flex: 1;
  overflow: hidden;
}

/* 左侧节点面板 */
.node-palette {
  width: 160px;
  background: #fff;
  border-right: 1px solid #e4e7ed;
  padding: 12px;
  overflow-y: auto;
}
.palette-title {
  font-size: 13px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 12px;
}
.palette-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px;
  border-radius: 6px;
  cursor: grab;
  margin-bottom: 8px;
  transition: background 0.2s;
  font-size: 13px;
  color: #606266;
}
.palette-item:hover {
  background: #f0f2f5;
}
.palette-item:active {
  cursor: grabbing;
}
.palette-node {
  width: 32px;
  height: 32px;
  border-radius: 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  font-size: 16px;
}
.palette-node.normal {
  background: #409eff;
}
.palette-node.branch-group {
  background: #e6a23c;
}
.palette-node.branch {
  background: #f56c6c;
}

/* 中间画布 */
.canvas-area {
  flex: 1;
  position: relative;
}

/* 右侧属性面板 */
.property-panel {
  width: 280px;
  background: #fff;
  border-left: 1px solid #e4e7ed;
  overflow-y: auto;
}
.panel-content {
  padding: 16px;
}
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 14px;
  font-weight: 600;
  margin-bottom: 16px;
  color: #303133;
}
.empty-panel {
  display: flex;
  align-items: center;
  justify-content: center;
}
.empty-tip {
  text-align: center;
  color: #c0c4cc;
}
.empty-tip p {
  margin: 8px 0 0;
  font-size: 13px;
}
.empty-tip .sub-tip {
  font-size: 12px;
}

/* 分支列表 */
.branch-list {
  margin-bottom: 8px;
}
.branch-child-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  background: #fdf6ec;
  border-radius: 4px;
  margin-bottom: 4px;
  font-size: 13px;
  color: #e6a23c;
}
.branch-group-hint {
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
  margin-bottom: 8px;
  padding: 6px 8px;
  background: #f4f4f5;
  border-radius: 4px;
}
.empty-branch-hint {
  font-size: 12px;
  color: #c0c4cc;
  text-align: center;
  padding: 8px 0;
}

/* 角色配置 */
.role-config {
  margin-bottom: 8px;
}
.role-item {
  display: flex;
  align-items: center;
  gap: 6px;
  margin-bottom: 6px;
}
</style>
