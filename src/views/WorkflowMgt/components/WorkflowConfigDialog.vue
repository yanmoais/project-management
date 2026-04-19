<template>
  <div class="workflow-config-dialog-wrapper">
    <!-- 入口选项弹窗 -->
    <el-dialog
      v-model="visible"
      title="配置工作流"
      width="400px"
      append-to-body
      :close-on-click-modal="false"
      @close="handleClose"
    >
      <div class="config-options">
        <div
          class="option-card"
          @click="handleSelectTemplate"
        >
          <el-icon class="option-icon text-success">
            <DocumentCopy />
          </el-icon>
          <div class="option-title">
            从模板创建
          </div>
          <div class="option-desc">
            选择现有的工作流预设模板进行快速配置
          </div>
        </div>
        <div
          class="option-card"
          @click="handleCustomCreate"
        >
          <el-icon class="option-icon text-primary">
            <Edit />
          </el-icon>
          <div class="option-title">
            自定义工作流
          </div>
          <div class="option-desc">
            从零开始搭建符合业务需求的工作流
          </div>
        </div>
      </div>
    </el-dialog>

    <!-- 选择模板弹窗 -->
    <el-dialog
      v-model="templateVisible"
      title="选择工作流模板"
      width="720px"
      append-to-body
      :close-on-click-modal="false"
      class="template-dialog"
    >
      <div
        v-loading="loadingTemplates"
        class="template-list-container"
      >
        <el-row :gutter="20">
          <el-col
            v-for="tpl in templateList"
            :key="tpl.template_id"
            :span="12"
            class="mb-4"
          >
            <div
              class="template-card"
              @click="handleUseTemplate(tpl)"
              @mouseenter="tpl.hover = true"
              @mouseleave="tpl.hover = false"
            >
              <!-- 正常展示 -->
              <div
                v-show="!tpl.hover"
                class="template-card-normal"
              >
                <div class="template-header">
                  <span class="template-name">{{ tpl.template_name }}</span>
                  <el-button
                    type="primary"
                    link
                    @click.stop="handleUseTemplate(tpl)"
                  >
                    使用
                  </el-button>
                </div>
                <div class="template-desc">
                  {{ tpl.template_desc || '暂无描述' }}
                </div>
              </div>

              <!-- 悬停缩略图展示 -->
              <div
                v-if="tpl.hover"
                class="template-card-thumbnail"
              >
                <VueFlow
                  :id="`mini-flow-${tpl.template_id}`"
                  :nodes="getPreviewNodes(tpl)"
                  :edges="getPreviewEdges(tpl)"
                  :fit-view-on-init="true"
                  :nodes-draggable="false"
                  :nodes-connectable="false"
                  :elements-selectable="false"
                  :zoom-on-scroll="false"
                  :zoom-on-pinch="false"
                  :pan-on-drag="false"
                  class="mini-flow"
                  @pane-ready="handleMiniFlowReady"
                >
                  <template #node-startEnd="nodeProps">
                    <StartEndNode :data="nodeProps.data" />
                  </template>
                  <template #node-normal="nodeProps">
                    <NormalNode :data="nodeProps.data" />
                  </template>
                  <template #node-branchGroup="nodeProps">
                    <BranchGroupNode :data="nodeProps.data" />
                  </template>
                  <template #node-branch="nodeProps">
                    <BranchNode :data="nodeProps.data" />
                  </template>
                </VueFlow>
              </div>
            </div>
          </el-col>
        </el-row>
        <el-empty
          v-if="templateList.length === 0"
          description="暂无工作流模板"
        />
      </div>
    </el-dialog>

    <!-- 工作流设计器弹窗 (全屏) -->
    <el-dialog
      v-if="editorVisible"
      v-model="editorVisible"
      fullscreen
      append-to-body
      :close-on-click-modal="false"
      :show-close="false"
      destroy-on-close
      class="workflow-editor-dialog"
    >
      <div class="editor-container">
        <!-- 顶部 Header (类似 Coze) -->
        <div class="coze-header">
          <div class="header-left">
            <el-button
              text
              class="back-btn"
              @click="closeEditor"
            >
              <el-icon><ArrowLeft /></el-icon>
            </el-button>
            <div class="workflow-info">
              <span class="workflow-name">{{ workflowStore.workflowName || '未命名工作流' }}</span>
              <span class="auto-save-status">
                <el-icon><Select /></el-icon> 自动保存
              </span>
            </div>
          </div>
          <div class="header-right">
            <el-button
              type="primary"
              color="#5b5bce"
              class="publish-btn"
              @click="openSaveDialog"
            >
              发布
            </el-button>
            <el-button
              circle
              class="more-btn"
            >
              <el-icon><MoreFilled /></el-icon>
            </el-button>
          </div>
        </div>

        <div class="editor-layout">
          <!-- 中间画布区域 -->
          <div
            class="canvas-area"
          >
            <VueFlow
              v-model:nodes="workflowStore.nodes"
              v-model:edges="workflowStore.edges"
              :default-viewport="{ zoom: 1, x: 0, y: 0 }"
              :snap-to-grid="true"
              :snap-grid="[15, 15]"
              :min-zoom="0.2"
              :max-zoom="4"
              :elevate-edges-on-select="true"
              fit-view-on-init
              @node-click="onNodeClick"
              @edge-click="onEdgeClick"
              @pane-click="onPaneClick"
              @connect="onConnect"
            >
              <Background
                pattern-color="#ccc"
                :gap="20"
                variant="dots"
              />

              <template #node-startEnd="nodeProps">
                <StartEndNode :data="nodeProps.data" />
              </template>
              <template #node-normal="nodeProps">
                <NormalNode :data="nodeProps.data" />
              </template>
              <template #node-branchGroup="nodeProps">
                <BranchGroupNode
                  :data="nodeProps.data"
                  :node-id="nodeProps.id"
                  :all-nodes="workflowStore.nodes"
                />
              </template>
              <template #node-branch="nodeProps">
                <BranchNode :data="nodeProps.data" />
              </template>
            </VueFlow>

            <!-- 底部浮动工具栏 -->
            <div class="bottom-toolbar">
              <div class="toolbar-group">
                <el-button
                  text
                  @click="zoomOut"
                >
                  <el-icon><ZoomOut /></el-icon>
                </el-button>
                <span class="zoom-text">{{ Math.round(zoomLevel * 100) }}%</span>
                <el-button
                  text
                  @click="zoomIn"
                >
                  <el-icon><ZoomIn /></el-icon>
                </el-button>
              </div>
              <el-divider direction="vertical" />
              <div class="toolbar-group">
                <el-tooltip
                  content="撤销"
                  placement="top"
                >
                  <el-button
                    text
                    :disabled="!workflowStore.canUndo"
                    @click="workflowStore.undo()"
                  >
                    <el-icon><RefreshLeft /></el-icon>
                  </el-button>
                </el-tooltip>
                <el-tooltip
                  content="重做"
                  placement="top"
                >
                  <el-button
                    text
                    :disabled="!workflowStore.canRedo"
                    @click="workflowStore.redo()"
                  >
                    <el-icon><RefreshRight /></el-icon>
                  </el-button>
                </el-tooltip>
                <el-tooltip
                  content="自动布局"
                  placement="top"
                >
                  <el-button
                    text
                    @click="autoLayout"
                  >
                    <el-icon><Grid /></el-icon>
                  </el-button>
                </el-tooltip>
              </div>
              
              <el-dropdown
                trigger="click"
                @command="handleAddNode"
              >
                <el-button
                  class="add-node-btn"
                  type="primary"
                  plain
                >
                  <el-icon><Plus /></el-icon> 添加节点
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item command="normal">
                      <el-icon class="text-primary">
                        <Document />
                      </el-icon>普通节点
                    </el-dropdown-item>
                    <el-dropdown-item command="branch_group">
                      <el-icon class="text-warning">
                        <Share />
                      </el-icon>选择器 (分支)
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>

              <el-button
                class="test-run-btn"
                type="success"
                plain
              >
                <el-icon><VideoPlay /></el-icon> 试运行
              </el-button>
            </div>
          </div>

          <!-- 右侧属性面板 -->
          <div
            v-if="workflowStore.selectedNode || workflowStore.selectedEdge"
            class="property-panel coze-panel"
          >
            <div class="panel-header">
              <span class="panel-title">{{ workflowStore.selectedNode ? '节点配置' : '连线配置' }}</span>
              <el-button
                text
                circle
                @click="closePanel"
              >
                <el-icon><Close /></el-icon>
              </el-button>
            </div>

            <!-- 节点属性 -->
            <div
              v-if="workflowStore.selectedNode"
              class="panel-content"
            >
              <div class="node-basic-info">
                <div
                  class="node-icon-wrap"
                  :class="workflowStore.selectedNode.type"
                >
                  <el-icon><component :is="getNodeIcon(workflowStore.selectedNode.type)" /></el-icon>
                </div>
                <div class="node-name-input">
                  <el-input
                    v-model="workflowStore.selectedNode.data.label"
                    :disabled="isFixedNode(workflowStore.selectedNode)"
                    placeholder="节点名称"
                  />
                </div>
              </div>
              <div class="node-desc">
                工作流的节点配置，用于设定处理逻辑。
              </div>

              <el-divider />

              <div class="section-title">
                输入 <el-icon><InfoFilled /></el-icon>
              </div>
              <el-form
                label-position="top"
                size="small"
              >
                <el-form-item label="节点标识">
                  <el-input
                    v-model="workflowStore.selectedNode.data.node_key"
                    disabled
                  />
                </el-form-item>

                <template v-if="workflowStore.selectedNode.type === 'branchGroup'">
                  <div class="section-title mt-4">
                    分支子节点 <el-icon><InfoFilled /></el-icon>
                  </div>
                  <el-button
                    size="small"
                    class="add-branch-btn"
                    @click="addBranchChild"
                  >
                    <el-icon><Plus /></el-icon> 添加分支
                  </el-button>
                </template>

                <template v-if="workflowStore.selectedNode.type === 'normal' || workflowStore.selectedNode.type === 'branch'">
                  <div class="section-title mt-4">
                    角色配置 <el-icon><InfoFilled /></el-icon>
                  </div>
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
                      />
                      <el-input
                        v-model="role.role_key"
                        placeholder="标识"
                        size="small"
                        style="width: 100px"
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
                      class="add-role-btn"
                      @click="addRole"
                    >
                      <el-icon><Plus /></el-icon> 添加角色
                    </el-button>
                  </div>
                </template>
              </el-form>

              <!-- 触发条件配置（非起止节点可配置） -->
              <template v-if="workflowStore.selectedNode.type !== 'startEnd'">
                <el-divider />
                <TriggerConditionConfig
                  v-model="workflowStore.selectedNode.data.triggerConditions"
                  :node-type="workflowStore.selectedNode.type"
                  :all-nodes="workflowStore.nodes"
                  :all-edges="workflowStore.edges"
                  :current-node-id="workflowStore.selectedNode.id"
                  @target-change="onTriggerTargetChange"
                />
              </template>
              
              <div class="panel-footer-actions">
                <el-button
                  v-if="!isFixedNode(workflowStore.selectedNode)"
                  type="danger"
                  plain
                  class="full-width-btn"
                  @click="workflowStore.deleteNode(workflowStore.selectedNode.id)"
                >
                  <el-icon><Delete /></el-icon> 删除节点
                </el-button>
              </div>
            </div>

            <!-- 连线属性 -->
            <div
              v-if="workflowStore.selectedEdge && !workflowStore.selectedNode"
              class="panel-content"
            >
              <!-- 连线类型 + 流转示意 -->
              <div class="edge-info-block">
                <div class="edge-type-row">
                  <span class="edge-label-text">连线类型：</span>
                  <el-select
                    v-if="!['branch_in', 'branch_out'].includes(workflowStore.selectedEdge.data?.edge_type)"
                    :model-value="workflowStore.selectedEdge.data?.edge_type || 'normal'"
                    size="small"
                    style="width: 130px"
                    @change="onEdgeTypeChange"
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
                    :type="getEdgeTagType(workflowStore.selectedEdge.data?.edge_type)"
                    size="small"
                  >
                    {{ getEdgeTypeLabel(workflowStore.selectedEdge.data?.edge_type) }}
                  </el-tag>
                </div>
                <div class="edge-flow-indicator">
                  <span class="flow-node flow-source">{{ getNodeLabel(workflowStore.selectedEdge.source) }}</span>
                  <span class="flow-arrow">&#8594;</span>
                  <span class="flow-node flow-target">{{ getNodeLabel(workflowStore.selectedEdge.target) }}</span>
                </div>
              </div>
              <el-form
                label-position="top"
                size="small"
              >
                <el-form-item label="流转条件/名称">
                  <el-input
                    v-model="workflowStore.selectedEdge.label"
                    placeholder="输入连线文本"
                  />
                </el-form-item>
              </el-form>
              <div class="panel-footer-actions">
                <el-button
                  type="danger"
                  plain
                  class="full-width-btn"
                  @click="workflowStore.deleteEdge(workflowStore.selectedEdge.id)"
                >
                  <el-icon><Delete /></el-icon> 删除连线
                </el-button>
              </div>
            </div>
          </div>
        </div>
      </div>
    </el-dialog>

    <!-- 保存工作流名称弹窗 -->
    <el-dialog
      v-model="saveVisible"
      width="480px"
      append-to-body
      :close-on-click-modal="false"
      :show-close="false"
      class="publish-dialog"
    >
      <div class="publish-dialog-header">
        <div class="publish-dialog-icon">
          <el-icon><VideoPlay /></el-icon>
        </div>
        <div class="publish-dialog-title">
          发布工作流
        </div>
        <div class="publish-dialog-subtitle">
          发布后将在对应空间下生效，请确认工作流配置无误
        </div>
      </div>
      <div class="publish-dialog-stats">
        <div class="stat-item">
          <span class="stat-num">{{ workflowStore.nodes.filter(n => n.data?.node_type !== 'start' && n.data?.node_type !== 'end').length }}</span>
          <span class="stat-label">业务节点</span>
        </div>
        <div class="stat-divider" />
        <div class="stat-item">
          <span class="stat-num">{{ workflowStore.edges.length }}</span>
          <span class="stat-label">连线数</span>
        </div>
        <div class="stat-divider" />
        <div class="stat-item">
          <span class="stat-num">{{ workflowStore.nodes.filter(n => n.data?.roles?.length > 0).length }}</span>
          <span class="stat-label">含角色节点</span>
        </div>
      </div>
      <el-form
        ref="saveFormRef"
        :model="saveForm"
        :rules="saveRules"
        label-position="top"
        class="publish-dialog-form"
      >
        <el-form-item
          label="工作流名称"
          prop="workflow_name"
        >
          <el-input
            v-model="saveForm.workflow_name"
            placeholder="请输入工作流名称"
            size="large"
          />
        </el-form-item>
        <el-form-item
          label="描述（可选）"
          prop="workflow_desc"
        >
          <el-input
            v-model="saveForm.workflow_desc"
            type="textarea"
            :rows="3"
            placeholder="请输入工作流描述"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <div class="publish-dialog-footer">
          <el-button
            size="large"
            style="flex:1"
            @click="saveVisible = false"
          >
            取消
          </el-button>
          <el-button
            type="primary"
            size="large"
            color="#5b5bce"
            :loading="saving"
            style="flex:2"
            @click="handleSaveWorkflow"
          >
            <el-icon><Check /></el-icon> 确认发布
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive } from 'vue'
import { ElMessage } from 'element-plus'
import { VueFlow, useVueFlow } from '@vue-flow/core'
import { Background } from '@vue-flow/background'
import {
  DocumentCopy, Edit, Document, Share, Plus, Delete, RefreshLeft, RefreshRight, Grid,
  ArrowLeft, Select, MoreFilled, ZoomIn, ZoomOut, VideoPlay, Close, InfoFilled, Check
} from '@element-plus/icons-vue'

import '@vue-flow/core/dist/style.css'
import '@vue-flow/core/dist/theme-default.css'

import StartEndNode from './StartEndNode.vue'
import NormalNode from './NormalNode.vue'
import BranchGroupNode from './BranchGroupNode.vue'
import BranchNode from './BranchNode.vue'
import TriggerConditionConfig from './TriggerConditionConfig.vue'
import {
  isFixedNode,
  getEdgeStyle, getEdgeLabelProps,
  loadNodesFromTemplate, loadEdgesFromTemplate,
  loadNodesFromBackend, loadEdgesFromBackend, mapTriggerConditionsToNodes,
  buildBackendNodes, buildBackendEdges, buildBackendRoles, collectTriggerConditions,
  updateTriggerEdges, runDagreLayout
} from '@/composables/useWorkflowEditor'

import { useWorkflowEditorStore } from '@/store/WorkflowMgt/WorkflowEditor'
import { getTemplateList, createWorkflow, saveWorkflowFullData, getWorkflowFullData } from '@/api/WorkflowMgt/workflowApi'

const props = defineProps({
  scopeType: { type: String, required: true }, // 'space' 或 'project'
  scopeId: { type: Number, default: null }
})

const emit = defineEmits(['success'])

const visible = ref(false)
const templateVisible = ref(false)
const editorVisible = ref(false)
const saveVisible = ref(false)

// 编辑模式：存储正在编辑的工作流 ID（null 表示新建模式）
const editingWorkflowId = ref(null)
const editingWorkflowName = ref('')

const templateList = ref([])
const loadingTemplates = ref(false)
const saving = ref(false)

const workflowStore = useWorkflowEditorStore()
const { zoomIn: flowZoomIn, zoomOut: flowZoomOut, viewport, onPaneReady, fitView: _fitView, addEdges: _addEdges, addNodes: _addNodes } = useVueFlow()

const zoomLevel = ref(1)

onPaneReady((flowInstance) => {
  zoomLevel.value = viewport.value.zoom
  // 等节点渲染完成后自适应画布
  setTimeout(() => {
    flowInstance.fitView({ padding: 0.2 })
  }, 100)
})

/**
 * 放大画布
 */
const zoomIn = () => {
  flowZoomIn()
  zoomLevel.value = viewport.value.zoom
}

/**
 * 缩小画布
 */
const zoomOut = () => {
  flowZoomOut()
  zoomLevel.value = viewport.value.zoom
}

const handleAddNode = (command) => {
  const { id, key } = workflowStore.getNextNodeId()
  // Add to center of viewport roughly
  const position = { x: 300 + Math.random() * 50, y: 200 + Math.random() * 50 }
  
  let newNode = null
  if (command === 'normal') {
    newNode = {
      id, type: 'normal', position,
      data: { label: `新节点`, node_key: key, node_type: 'normal', node_category: 'active', roles: [] }
    }
  } else if (command === 'branch_group') {
    newNode = {
      id, type: 'branchGroup', position,
      data: { label: `分支组`, node_key: key, node_type: 'branch_group', node_category: 'passive', roles: [] }
    }
  }
  
  if (newNode) {
    workflowStore.addNode(newNode)
  }
}

const closePanel = () => {
  workflowStore.selectedNode = null
  workflowStore.selectedEdge = null
  clearEdgeAnimation()
}

/**
 * 连线类型 → Element Plus tag 颜色
 * @param {string} edgeType - 连线类型
 * @returns {string}
 */
const getEdgeTagType = (edgeType) => {
  const map = { reject: 'danger', trigger: 'warning', branch_in: 'success', branch_out: 'success' }
  return map[edgeType] || 'primary'
}

/**
 * 连线类型 → 中文名称
 * @param {string} edgeType - 连线类型
 * @returns {string}
 */
const getEdgeTypeLabel = (edgeType) => {
  const map = { normal: '普通流转', reject: '回退边', trigger: '自动触发', branch_in: '分支入', branch_out: '分支出' }
  return map[edgeType] || '普通流转'
}

/**
 * 通过节点 id 查找节点显示名称
 * @param {string} nodeId - Vue Flow 节点 id
 * @returns {string}
 */
const getNodeLabel = (nodeId) => {
  return workflowStore.nodes.find(n => n.id === nodeId)?.data?.label || nodeId
}

const getNodeIcon = (type) => {
  switch (type) {
    case 'startEnd': return 'CaretRight'
    case 'normal': return 'Document'
    case 'branchGroup': return 'Share'
    case 'branch': return 'Connection'
    default: return 'Document'
  }
}

const saveFormRef = ref(null)
const saveForm = reactive({
  workflow_name: '',
  workflow_desc: ''
})
const saveRules = {
  workflow_name: [{ required: true, message: '请输入工作流名称', trigger: 'blur' }]
}

const open = () => {
  editingWorkflowId.value = null
  editingWorkflowName.value = ''
  visible.value = true
}

const handleClose = () => {
  visible.value = false
}

const handleSelectTemplate = async () => {
  visible.value = false
  templateVisible.value = true
  loadingTemplates.value = true
  try {
    const res = await getTemplateList({})
    if (res.code === 200) {
      const data = res.data || []
      templateList.value = data.map(t => {
        const nodes = t.template_data?.nodes || []
        const edges = t.template_data?.edges || []
        return {
          ...t,
          hover: false,
          _previewNodes: loadNodesFromTemplate(nodes),
          _previewEdges: loadEdgesFromTemplate(edges, nodes)
        }
      })
    }
  } catch (err) {
    console.error(err)
  } finally {
    loadingTemplates.value = false
  }
}

/**
 * 获取模板预览的节点
 */
const getPreviewNodes = (tpl) => {
  return tpl._previewNodes || []
}

/**
 * 获取模板预览的连线
 */
const getPreviewEdges = (tpl) => {
  return tpl._previewEdges || []
}

/**
 * 缩略图画布准备完毕后，自动适应大小
 */
const handleMiniFlowReady = (instance) => {
  // 确保 instance 存在并且内部的 viewport 已初始化
  if (!instance) return
  
  // 使用 nextTick 和更长的延时确保 DOM 完全挂载和初始化
  setTimeout(() => {
    try {
      if (instance.viewport) {
         instance.fitView({ padding: 0.1 })
      }
    } catch (err) {
      console.warn('MiniFlow fitView 失败:', err)
    }
  }, 200)
}

const handleCustomCreate = () => {
  visible.value = false
  workflowStore.resetCanvas()
  initDefaultNodes()
  editorVisible.value = true
}

/**
 * 使用模板创建工作流，将模板节点/连线数据加载到画布
 * @param {object} row - 模板列表行数据，包含 template_data
 */
const handleUseTemplate = (row) => {
  templateVisible.value = false
  workflowStore.resetCanvas()

  const templateData = row.template_data || {}
  const templateNodes = templateData.nodes || []
  const templateEdges = templateData.edges || []

  if (templateNodes.length > 0) {
    // 将模板节点转为 Vue Flow 格式并加载到画布
    const flowNodes = loadNodesFromTemplate(templateNodes)
    const flowEdges = loadEdgesFromTemplate(templateEdges, templateNodes)
    flowNodes.forEach(n => workflowStore.nodes.push(n))
    flowEdges.forEach(e => workflowStore.edges.push(e))
    // 模板节点位置可能无效或太密集，自动执行 dagre 布局确保间距合理
    applyDagreLayout()
  } else {
    // 模板无节点数据时退回默认起止节点
    initDefaultNodes()
  }

  workflowStore.workflowName = row.template_name + ' (从模板)'
  saveForm.workflow_name = workflowStore.workflowName

  // 将模板的触发条件映射到对应节点
  const templateConditions = templateData.trigger_conditions || []
  templateConditions.forEach(c => {
    const nodeKey = c.node_key
    const targetNode = workflowStore.nodes.find(n => n.data.node_key === nodeKey)
    if (targetNode) {
      if (!targetNode.data.triggerConditions) {
        targetNode.data.triggerConditions = []
      }
      targetNode.data.triggerConditions.push({
        condition_type: c.condition_type,
        // 兼容旧模板字段名 config 和新标准字段名 condition_config
        condition_config: c.condition_config || c.config || {},
        auto_transition: c.auto_transition ?? 1,
        target_node_key: c.target_node_key || null
      })
    }
  })

  editorVisible.value = true
}

const initDefaultNodes = () => {
  workflowStore.addNode({
    id: 'start-node',
    type: 'startEnd',
    position: { x: 100, y: 250 },
    data: { label: '开始', node_key: 'start', node_type: 'start', node_category: 'start', roles: [] }
  })
  workflowStore.addNode({
    id: 'end-node',
    type: 'startEnd',
    position: { x: 800, y: 250 },
    data: { label: '结束', node_key: 'end', node_type: 'end', node_category: 'end', roles: [] }
  })
}

const closeEditor = () => {
  editorVisible.value = false
}

const onNodeClick = ({ node }) => {
  workflowStore.selectedNode = node
  workflowStore.selectedEdge = null
  clearEdgeAnimation()
}

/** 当前选中并激活动画的连线 id（取消选中时恢复原样式） */
const activeEdgeId = ref(null)

/**
 * 连线颜色映射——根据 edge_type 返回对应主色
 * @param {string} edgeType - 连线类型
 * @returns {string} hex 颜色值
 */
const getEdgeColor = (edgeType) => {
  const map = { reject: '#f56c6c', trigger: '#e6a23c', branch_in: '#67c23a', branch_out: '#67c23a' }
  return map[edgeType] || '#5b5bce'
}

/**
 * 切换连线类型时同步样式、连接点和路径选项
 * @param {string} val - 新的连线类型值
 */
const onEdgeTypeChange = (val) => {
  if (!workflowStore.selectedEdge) return
  workflowStore.selectedEdge.data = { ...workflowStore.selectedEdge.data, edge_type: val }
  const edge = workflowStore.edges.find(e => e.id === workflowStore.selectedEdge.id)
  if (edge) {
    const { style, animated, markerEnd, sourceHandle, targetHandle, pathOptions } = getEdgeStyle(val)
    edge.data = { ...edge.data, edge_type: val }
    edge.style = { ...style }
    edge.animated = animated
    edge.markerEnd = markerEnd
    edge.sourceHandle = sourceHandle || null
    edge.targetHandle = targetHandle || null
    edge.pathOptions = pathOptions || undefined
  }
}

/**
 * 清除选中连线的动画增强效果，还原为原始样式
 * 通过 getEdgeStyle 推导原始状态，无需额外存储
 */
const clearEdgeAnimation = () => {
  if (activeEdgeId.value) {
    const prevEdge = workflowStore.edges.find(e => e.id === activeEdgeId.value)
    if (prevEdge) {
      const { animated, style, markerEnd, sourceHandle, targetHandle, pathOptions } = getEdgeStyle(prevEdge.data?.edge_type || 'normal')
      prevEdge.animated = animated
      prevEdge.style = { ...style }
      prevEdge.markerEnd = markerEnd
      prevEdge.sourceHandle = sourceHandle || null
      prevEdge.targetHandle = targetHandle || null
      prevEdge.pathOptions = pathOptions || undefined
    }
    activeEdgeId.value = null
  }
}

/**
 * 点击连线：选中连线并持续展示流转动画 + 增大箭头，直到点击其他处才恢复
 * 通过大尺寸 markerEnd + animated 让方向（源 → 目标）清晰可辨
 */
const onEdgeClick = ({ edge }) => {
  workflowStore.selectedEdge = edge
  workflowStore.selectedNode = null

  // 恢复上一条连线样式
  clearEdgeAnimation()

  const targetEdge = workflowStore.edges.find(e => e.id === edge.id)
  if (targetEdge) {
    const color = getEdgeColor(targetEdge.data?.edge_type)
    // 激活流转动画 + 加粗线宽 + 放大箭头，持续到取消选中
    targetEdge.animated = true
    targetEdge.style = { ...targetEdge.style, strokeWidth: 3 }
    targetEdge.markerEnd = { type: 'arrowclosed', color, width: 13, height: 13 }
    activeEdgeId.value = edge.id
  }
}

const onPaneClick = () => {
  workflowStore.selectedNode = null
  workflowStore.selectedEdge = null
  clearEdgeAnimation()
}

const onConnect = (params) => {
  const { style, animated, markerEnd } = getEdgeStyle('normal')
  const labelProps = getEdgeLabelProps()
  const edge = {
    id: `edge-${params.source}-${params.target}-${Date.now()}`,
    source: params.source,
    target: params.target,
    type: 'smoothstep',
    animated,
    markerEnd,
    data: { edge_type: 'normal' },
    style,
    ...labelProps
  }
  workflowStore.addEdge(edge)
}

/**
 * 为当前选中的分支组添加分支子节点
 * 同步创建从分支组到新子节点的 branch_out 连线，避免用户手动连接
 */
const addBranchChild = () => {
  if (!workflowStore.selectedNode) return
  const parentNode = workflowStore.selectedNode
  workflowStore.pushUndo()
  const { id, key } = workflowStore.getNextNodeId()
  const childNode = {
    id,
    type: 'branch',
    position: {
      x: parentNode.position.x + Math.random() * 100,
      y: parentNode.position.y + 120
    },
    data: {
      label: `分支`,
      node_key: key,
      node_type: 'branch',
      node_category: 'active',
      parent_group_id: parentNode.id,
      roles: []
    }
  }
  // 直接 push 避免 addNode 内部重复调用 pushUndo
  workflowStore.nodes.push(childNode)
  // 自动创建从 IF 分支组 → 新分支子节点的连线，保持流程拓扑完整
  const { style, animated, markerEnd, sourceHandle, targetHandle } = getEdgeStyle('branch_out')
  const newEdge = {
    id: `branch-${parentNode.id}-${id}-${Date.now()}`,
    source: parentNode.id,
    target: id,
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

const addRole = () => {
  if (!workflowStore.selectedNode) return
  workflowStore.pushUndo()
  if (!workflowStore.selectedNode.data.roles) {
    workflowStore.selectedNode.data.roles = []
  }
  workflowStore.selectedNode.data.roles.push({ role_key: '', role_name: '', is_required: 0 })
}

const removeRole = (idx) => {
  workflowStore.pushUndo()
  workflowStore.selectedNode.data.roles.splice(idx, 1)
}

/**
 * 触发条件目标节点变更时，动态增删触发连线
 * 注意：必须通过 setEdges 替换引用而非 splice 原地修改，
 * 否则 Vue Flow v-model 浅层 watch 无法检测到变更，边不会重渲染
 * @param {object} param - { oldKey: 旧目标 node_key, newKey: 新目标 node_key }
 */
const onTriggerTargetChange = ({ oldKey, newKey }) => {
  const currentNode = workflowStore.selectedNode
  if (!currentNode) return
  workflowStore.pushUndo()
  const updatedEdges = updateTriggerEdges(
    workflowStore.edges,
    workflowStore.nodes,
    currentNode.id,
    oldKey,
    newKey
  )
  workflowStore.setEdges(updatedEdges)
}

/**
 * 使用 dagre 对节点进行自动布局（水平 LR 模式，不记录 undo）
 * reject 边和 trigger 边已在 runDagreLayout 内部跳过，节点只按正向流排列
 */
const applyDagreLayout = () => {
  runDagreLayout(workflowStore.nodes, workflowStore.edges, {
    rankdir: 'LR', nodesep: 80, ranksep: 180, nodeWidth: 220, nodeHeight: 100
  })
}

/**
 * 自动布局按钮回调（记录 undo）
 */
const autoLayout = () => {
  workflowStore.pushUndo()
  applyDagreLayout()
}

const openSaveDialog = () => {
  // 打开发布对话框时，将编辑器中的工作流名称同步到表单
  saveForm.workflow_name = workflowStore.workflowName || ''
  saveForm.workflow_desc = ''
  saveVisible.value = true
}

const handleSaveWorkflow = async () => {
  const valid = await saveFormRef.value?.validate()
  if (!valid) return

  saving.value = true
  try {
    let targetWorkflowId = editingWorkflowId.value

    if (!targetWorkflowId) {
      // ===== 新建模式：先创建工作流定义 =====
      const createRes = await createWorkflow({
        workflow_name: saveForm.workflow_name,
        workflow_desc: saveForm.workflow_desc,
        entity_type: 'requirement',
        scope_type: props.scopeType,
        space_id: props.scopeType === 'space' ? props.scopeId : null,
        project_id: props.scopeType === 'project' ? props.scopeId : null
      })
      if (createRes.code !== 200) throw new Error(createRes.msg || '创建失败')
      targetWorkflowId = createRes.data.workflow_id
    }

    // 保存节点/连线/角色/触发条件
    const saveRes = await saveWorkflowFullData({
      workflow_id: targetWorkflowId,
      nodes: buildBackendNodes(workflowStore.nodes),
      edges: buildBackendEdges(workflowStore.nodes, workflowStore.edges),
      dynamic_roles: buildBackendRoles(workflowStore.nodes),
      trigger_conditions: collectTriggerConditions(workflowStore.nodes)
    })

    if (saveRes.code === 200) {
      ElMessage.success(editingWorkflowId.value ? '工作流更新成功' : '工作流配置成功并已生效')
      saveVisible.value = false
      editorVisible.value = false
      editingWorkflowId.value = null
      emit('success')
    } else {
      throw new Error(saveRes.msg || '保存数据失败')
    }
  } catch (err) {
    console.error(err)
    ElMessage.error(err.message || '操作失败')
  } finally {
    saving.value = false
  }
}

/**
 * 编辑已有工作流：加载已有完整数据并直接进入编辑器
 * Args:
 *   workflowId   (number) : 要编辑的工作流 ID
 *   workflowName (string) : 工作流名称（预填导航栏）
 */
const openEdit = async (workflowId, workflowName) => {
  editingWorkflowId.value = workflowId
  editingWorkflowName.value = workflowName || ''
  workflowStore.resetCanvas()
  try {
    const res = await getWorkflowFullData(workflowId)
    if (res.code !== 200 || !res.data) {
      ElMessage.error('加载工作流数据失败')
      return
    }
    const { workflow, nodes, edges, dynamic_roles, trigger_conditions } = res.data
    workflowStore.workflowName = workflow.workflow_name
    saveForm.workflow_name = workflow.workflow_name

    if (nodes.length > 0) {
      // 使用 loadNodesFromBackend 加载节点（含动态角色绑定），保持与全页编辑器一致
      const { nodes: flowNodes, nodeIdMap } = loadNodesFromBackend(nodes, dynamic_roles || [])
      const flowEdges = loadEdgesFromBackend(edges || [], nodeIdMap, flowNodes)
      flowNodes.forEach(n => workflowStore.nodes.push(n))
      flowEdges.forEach(e => workflowStore.edges.push(e))
      // 将后端触发条件映射到对应节点的 data.triggerConditions
      mapTriggerConditionsToNodes(workflowStore.nodes, trigger_conditions || [], nodeIdMap)
      // 同步节点计数器，避免新增节点 key 冲突
      workflowStore.setNodeCounterMin(nodes.length + 10)
      applyDagreLayout()
    } else {
      initDefaultNodes()
    }

    editorVisible.value = true
  } catch (err) {
    console.error(err)
    ElMessage.error('加载工作流失败')
    editingWorkflowId.value = null
  }
}

defineExpose({ open, openEdit })
</script>

<style scoped>
.config-options {
  display: flex;
  gap: 16px;
  justify-content: center;
  padding: 20px 0;
}
.option-card {
  width: 150px;
  padding: 24px 16px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s;
}
.option-card:hover {
  border-color: #409eff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.1);
  transform: translateY(-2px);
}
.option-icon {
  font-size: 32px;
  margin-bottom: 12px;
}
.option-title {
  font-size: 16px;
  font-weight: bold;
  margin-bottom: 8px;
  color: #303133;
}
.option-desc {
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
}
.text-success { color: #67c23a; }
.text-primary { color: #409eff; }

.editor-container {
  display: flex;
  flex-direction: column;
  height: 100vh;
  background: #f8f9fa;
}

.coze-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  height: 56px;
  padding: 0 20px;
  background: #fff;
  border-bottom: 1px solid #eef0f4;
  z-index: 10;
}
.header-left { display: flex; align-items: center; gap: 16px; }
.back-btn { font-size: 18px; color: #646a73; padding: 8px; margin-left: -8px; }
.workflow-info { display: flex; align-items: center; gap: 12px; }
.workflow-name { font-size: 14px; font-weight: 600; color: #1f2329; }
.auto-save-status { font-size: 12px; color: #8f959e; display: flex; align-items: center; gap: 4px; }
.header-right { display: flex; align-items: center; gap: 12px; }
.publish-btn { border-radius: 6px; }
.more-btn { color: #646a73; border-color: transparent; }

.editor-layout {
  display: flex;
  flex: 1;
  position: relative;
  overflow: hidden;
}

.canvas-area { flex: 1; position: relative; }

/* 底部工具栏 */
.bottom-toolbar {
  position: absolute;
  bottom: 24px;
  left: 50%;
  transform: translateX(-50%);
  display: flex;
  align-items: center;
  background: #fff;
  padding: 8px 16px;
  border-radius: 8px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.08);
  gap: 16px;
  z-index: 5;
}
.toolbar-group { display: flex; align-items: center; gap: 4px; }
.zoom-text { font-size: 13px; color: #646a73; min-width: 40px; text-align: center; }
.add-node-btn { border-radius: 6px; }
.test-run-btn { border-radius: 6px; }

/* 右侧属性面板 */
.property-panel.coze-panel {
  position: absolute;
  top: 16px;
  right: 16px;
  bottom: 16px;
  width: 320px;
  background: #fff;
  border-radius: 12px;
  box-shadow: 0 4px 24px rgba(0, 0, 0, 0.08);
  display: flex;
  flex-direction: column;
  z-index: 10;
  overflow: hidden;
}
.panel-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 20px;
  border-bottom: 1px solid #eef0f4;
}
.panel-title { font-size: 16px; font-weight: 600; color: #1f2329; }
.panel-content { padding: 20px; flex: 1; overflow-y: auto; }

.node-basic-info { display: flex; align-items: center; gap: 12px; margin-bottom: 8px; }
.node-icon-wrap {
  width: 32px; height: 32px; border-radius: 8px; display: flex; align-items: center; justify-content: center; color: #fff; font-size: 16px;
}
.node-icon-wrap.startEnd { background: #5b5bce; }
.node-icon-wrap.normal { background: #245bda; }
.node-icon-wrap.branchGroup { background: #00b365; }
.node-icon-wrap.branch { background: #f56c6c; }

.node-name-input :deep(.el-input__wrapper) { box-shadow: none !important; padding: 0; background: transparent; }
.node-name-input :deep(.el-input__inner) { font-size: 16px; font-weight: 600; color: #1f2329; }
.node-desc { font-size: 12px; color: #8f959e; margin-bottom: 16px; line-height: 1.5; }

.section-title { font-size: 13px; font-weight: 600; color: #1f2329; margin-bottom: 12px; display: flex; align-items: center; gap: 4px; }
.section-title .el-icon { color: #8f959e; font-weight: normal; cursor: pointer; }

.role-item { display: flex; gap: 8px; margin-bottom: 12px; }
.add-role-btn, .add-branch-btn { width: 100%; border-style: dashed; color: #245bda; }

.panel-footer-actions { margin-top: 24px; }
.full-width-btn { width: 100%; }

/* 连线信息展示块 */
.edge-info-block { margin-bottom: 16px; }
.edge-type-row { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; font-size: 13px; }
.edge-label-text { color: #606266; }
.edge-flow-indicator {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 10px 14px;
  background: #f5f7fa;
  border-radius: 6px;
  font-size: 13px;
}
.flow-node {
  font-weight: 600;
  max-width: 100px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.flow-source { color: #5b5bce; }
.flow-target { color: #409eff; }
.flow-arrow { color: #909399; font-size: 16px; flex-shrink: 0; }

/* 模板选择弹窗样式 */
.template-dialog :deep(.el-dialog__body) {
  padding: 20px;
}
.template-list-container {
  max-height: 500px;
  overflow-y: auto;
  overflow-x: hidden;
}
.template-card {
  height: 140px;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  cursor: pointer;
  position: relative;
  overflow: hidden;
  background: #fff;
  transition: all 0.3s ease;
}
.template-card:hover {
  border-color: #409eff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.1);
}
.template-card-normal {
  padding: 16px;
  height: 100%;
  display: flex;
  flex-direction: column;
}
.template-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}
.template-name {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.template-desc {
  font-size: 13px;
  color: #909399;
  line-height: 1.5;
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  line-clamp: 3;
  -webkit-box-orient: vertical;
}
.template-card-thumbnail {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: #f8f9fa;
  animation: fadeIn 0.3s ease;
}
.mini-flow {
  width: 100%;
  height: 100%;
}
.mini-flow :deep(.vue-flow__node) {
  transform: scale(0.6);
  transform-origin: center center;
}

@keyframes fadeIn {
  from { opacity: 0; }
  to { opacity: 1; }
}

:deep(.el-dialog__header) {
  display: none;
}
.template-dialog :deep(.el-dialog__header) {
  display: block;
}
:deep(.el-dialog__body) {
  padding: 0;
  height: 100%;
}
.template-dialog :deep(.el-dialog__body) {
  padding: 20px;
  height: auto;
}

/* 发布弹窗样式 */
.publish-dialog :deep(.el-dialog) {
  border-radius: 16px;
  overflow: hidden;
}
.publish-dialog :deep(.el-dialog__header) {
  display: none;
}
.publish-dialog :deep(.el-dialog__body) {
  padding: 0;
  height: auto;
}
.publish-dialog :deep(.el-dialog__footer) {
  padding: 0 28px 24px;
}
.publish-dialog-header {
  text-align: center;
  padding: 32px 28px 20px;
  background: linear-gradient(135deg, #f0f0ff 0%, #e8f4ff 100%);
  border-bottom: 1px solid #eef0f4;
}
.publish-dialog-icon {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  background: linear-gradient(135deg, #5b5bce 0%, #409eff 100%);
  display: flex;
  align-items: center;
  justify-content: center;
  margin: 0 auto 14px;
  box-shadow: 0 8px 20px rgba(91, 91, 206, 0.3);
  font-size: 26px;
  color: #fff;
}
.publish-dialog-title {
  font-size: 18px;
  font-weight: 700;
  color: #1f2329;
  margin-bottom: 6px;
}
.publish-dialog-subtitle {
  font-size: 13px;
  color: #8f959e;
  line-height: 1.6;
}
.publish-dialog-stats {
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 0;
  padding: 18px 28px;
  border-bottom: 1px solid #f0f2f5;
  background: #fafafa;
}
.stat-item {
  flex: 1;
  text-align: center;
}
.stat-num {
  display: block;
  font-size: 22px;
  font-weight: 700;
  color: #5b5bce;
  line-height: 1.2;
}
.stat-label {
  display: block;
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
}
.stat-divider {
  width: 1px;
  height: 32px;
  background: #e4e7ed;
  flex-shrink: 0;
}
.publish-dialog-form {
  padding: 20px 28px 8px;
}
.publish-dialog-footer {
  display: flex;
  gap: 12px;
}
</style>
