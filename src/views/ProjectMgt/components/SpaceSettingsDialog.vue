<template>
  <el-dialog
    v-model="visible"
    :title="title"
    width="1000px"
    class="space-settings-dialog"
    @close="handleClose"
  >
    <el-tabs
      v-model="activeTab"
      @tab-click="handleTabClick"
    >
      <!-- ============================================================ -->
      <!-- Tab1: 基本信息 -->
      <!-- ============================================================ -->
      <el-tab-pane
        label="基本信息"
        name="general"
      >
        <el-form
          ref="formRef"
          :model="formData"
          :rules="rules"
          label-width="100px"
          class="mt-4"
        >
          <el-form-item
            label="空间名称"
            prop="name"
          >
            <el-input
              v-model="formData.name"
              placeholder="请输入空间名称"
            />
          </el-form-item>
          <el-form-item
            label="描述"
            prop="description"
          >
            <el-input
              v-model="formData.description"
              type="textarea"
              :rows="3"
              placeholder="请输入空间描述"
            />
          </el-form-item>
          <el-form-item>
            <el-button
              type="primary"
              @click="handleSubmit"
            >
              保存
            </el-button>
          </el-form-item>
        </el-form>
      </el-tab-pane>

      <!-- ============================================================ -->
      <!-- Tab2: 成员配置（个人用户 + 部门授权合并管理，仅编辑模式显示） -->
      <!-- ============================================================ -->
      <el-tab-pane
        v-if="spaceId"
        label="成员配置"
        name="members"
      >
        <!-- 权限说明 -->
        <el-alert
          type="info"
          :closable="false"
          show-icon
          class="mb-4"
        >
          <template #default>
            <div>
              <strong>权限规则说明：</strong>空间创建者拥有全部管理权限。<br>
              配置的个人成员或部门成员，均只能查看该空间下的所有项目数据，<b>无法管理空间</b>。<br>
              未被配置的用户将无法看到该空间及其项目数据。
            </div>
          </template>
        </el-alert>

        <!-- ---- 个人成员区域 ---- -->
        <div class="config-section">
          <div class="section-header">
            <div class="section-title">
              <el-icon class="mr-1">
                <User />
              </el-icon>
              个人成员
              <el-tag
                type="primary"
                size="small"
                effect="plain"
                class="ml-2"
              >
                {{ memberList.length }} 人
              </el-tag>
            </div>
            <el-button
              type="primary"
              size="small"
              @click="openAddDialog('user')"
            >
              <el-icon><Plus /></el-icon>添加用户
            </el-button>
          </div>
          <el-table
            v-loading="loadingMembers"
            :data="memberList"
            :max-height="220"
            class="mb-2"
          >
            <el-table-column
              prop="user_name"
              label="姓名"
              width="150"
            />
            <el-table-column
              prop="username"
              label="用户名"
              width="150"
            />
            <el-table-column
              prop="role"
              label="角色"
              width="150"
            >
              <template #default="{ row }">
                <el-tag
                  :type="row.role === 'admin' ? 'danger' : 'info'"
                  size="small"
                >
                  {{ row.role === 'admin' ? '管理员' : '成员' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              prop="join_time"
              label="加入时间"
            />
            <el-table-column
              label="操作"
              width="80"
              fixed="right"
            >
              <template #default="{ row }">
                <el-popconfirm
                  title="确定要移除该成员吗?"
                  @confirm="handleRemoveMember(row)"
                >
                  <template #reference>
                    <el-button
                      link
                      type="danger"
                      size="small"
                      :disabled="row.role === 'admin'"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>
          <el-empty
            v-if="!loadingMembers && memberList.length === 0"
            description="暂无个人成员"
            :image-size="60"
          />
        </div>

        <!-- ---- 部门授权区域 ---- -->
        <div class="config-section mt-4">
          <div class="section-header">
            <div class="section-title">
              <el-icon class="mr-1">
                <OfficeBuilding />
              </el-icon>
              部门授权
              <el-tag
                type="warning"
                size="small"
                effect="plain"
                class="ml-2"
              >
                {{ deptList.length }} 个部门
              </el-tag>
            </div>
            <el-button
              type="warning"
              size="small"
              @click="openAddDialog('dept')"
            >
              <el-icon><Plus /></el-icon>添加部门
            </el-button>
          </div>
          <el-table
            v-loading="loadingDepts"
            :data="deptList"
            :max-height="220"
            class="mb-2"
          >
            <el-table-column
              prop="dept_name"
              label="部门名称"
            />
            <el-table-column
              prop="create_time"
              label="授权时间"
              width="180"
            />
            <el-table-column
              label="操作"
              width="80"
              fixed="right"
            >
              <template #default="{ row }">
                <el-popconfirm
                  title="确定要移除该部门授权吗?"
                  @confirm="handleRemoveDept(row)"
                >
                  <template #reference>
                    <el-button
                      link
                      type="danger"
                      size="small"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </template>
                </el-popconfirm>
              </template>
            </el-table-column>
          </el-table>
          <el-empty
            v-if="!loadingDepts && deptList.length === 0"
            description="暂无部门授权"
            :image-size="60"
          />
        </div>
      </el-tab-pane>
      <!-- ============================================================ -->
      <!-- Tab3: 工作流配置 -->
      <!-- ============================================================ -->
      <el-tab-pane
        v-if="spaceId"
        label="工作流配置"
        name="workflow"
      >
        <div class="config-section">
          <div class="section-header">
            <div class="section-title">
              <el-icon class="mr-1">
                <Setting />
              </el-icon> 空间级工作流
            </div>
            <div>
              <el-button
                type="primary"
                plain
                size="small"
                @click="() => router.push('/system/workflow')"
              >
                <el-icon><Setting /></el-icon> 前往系统配置
              </el-button>
              <el-button
                type="primary"
                size="small"
                @click="handleManageWorkflow"
              >
                <el-icon><Plus /></el-icon> 快速创建工作流
              </el-button>
            </div>
          </div>
          <el-alert
            type="info"
            :closable="false"
            show-icon
            class="mb-4"
          >
            <template #default>
              你可以在此快速配置归属于当前空间的工作流。如需管理全系统工作流，请前往系统管理页面。
            </template>
          </el-alert>

          <!-- 工作流卡片列表 -->
          <div
            v-loading="loadingWorkflows"
            class="wf-card-list"
          >
            <el-row
              v-if="spaceWorkflows.length > 0"
              :gutter="16"
            >
              <el-col
                v-for="wf in spaceWorkflows"
                :key="wf.workflow_id"
                :span="8"
                class="mb-4"
              >
                <div class="wf-card">
                  <!-- 上半区：mouseenter/leave 控制缩略图 -->
                  <div
                    class="wf-card-preview-zone"
                    @mouseenter="handleWfCardHover(wf, true)"
                    @mouseleave="handleWfCardHover(wf, false)"
                  >
                    <!-- 正常展示区域 -->
                    <div
                      v-show="!wf._hover"
                      class="wf-card-info"
                    >
                      <div class="wf-card-header">
                        <span class="wf-card-name">— {{ wf.workflow_name }}</span>
                        <el-tag
                          size="small"
                          type="success"
                          effect="plain"
                        >
                          v{{ wf.version }}
                        </el-tag>
                      </div>
                      <div class="wf-card-meta">
                        <el-tag
                          size="small"
                          type="info"
                        >
                          {{ wf.entity_type === 'requirement' ? '需求' : wf.entity_type }}
                        </el-tag>
                        <span class="wf-card-count">
                          {{ wf.node_count }} 个节点 &middot; {{ wf.edge_count }} 条连线
                        </span>
                      </div>
                      <div class="wf-card-time">
                        创建于 {{ wf.create_time ? wf.create_time.substring(0, 10) : '' }}
                      </div>
                    </div>

                    <!-- 悬停缩略图区域 -->
                    <div
                      v-if="wf._hover"
                      class="wf-card-thumbnail"
                    >
                      <div
                        v-if="wf._loadingPreview"
                        class="wf-card-loading"
                      >
                        <el-icon class="is-loading">
                          <Loading />
                        </el-icon>
                        <span>加载预览中...</span>
                      </div>
                      <VueFlow
                        v-else-if="wf._previewNodes && wf._previewNodes.length > 0"
                        :id="`space-wf-mini-${wf.workflow_id}`"
                        :nodes="wf._previewNodes"
                        :edges="wf._previewEdges || []"
                        :fit-view-on-init="true"
                        :nodes-draggable="false"
                        :nodes-connectable="false"
                        :elements-selectable="false"
                        :zoom-on-scroll="false"
                        :zoom-on-pinch="false"
                        :pan-on-drag="false"
                        class="wf-mini-flow"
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
                      <el-empty
                        v-else
                        :image-size="60"
                        description="暂无节点数据"
                      />
                    </div>
                  </div>

                  <!-- 下半区：操作按钮，不触发缩略图 -->
                  <div class="wf-card-actions">
                    <el-button
                      link
                      type="primary"
                      size="small"
                      @click="handleEditWorkflow(wf)"
                    >
                      <el-icon><Edit /></el-icon> 重新配置
                    </el-button>
                    <el-button
                      link
                      type="danger"
                      size="small"
                      @click="handleDeleteWorkflow(wf)"
                    >
                      <el-icon><Delete /></el-icon> 删除
                    </el-button>
                  </div>
                </div>
              </el-col>
            </el-row>
            <el-empty
              v-if="!loadingWorkflows && spaceWorkflows.length === 0"
              description="当前空间暂无自定义工作流"
            />
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <!-- ============================================================ -->
    <!-- 配置成员弹窗：支持按用户 / 按部门两种方式切换 -->
    <!-- ============================================================ -->
    <el-dialog
      v-model="showAddDialog"
      title="配置空间成员"
      width="520px"
      append-to-body
      :close-on-click-modal="false"
    >
      <!-- 添加方式切换 -->
      <div class="add-mode-switch mb-4">
        <el-radio-group
          v-model="addMode"
          size="default"
          @change="handleAddModeChange"
        >
          <el-radio-button value="user">
            <el-icon><User /></el-icon>&nbsp;按用户添加
          </el-radio-button>
          <el-radio-button value="dept">
            <el-icon><OfficeBuilding /></el-icon>&nbsp;按部门添加
          </el-radio-button>
        </el-radio-group>
      </div>

      <!-- 按用户添加 -->
      <el-form
        v-if="addMode === 'user'"
        label-width="80px"
      >
        <el-form-item label="选择用户">
          <el-select
            v-model="selectedUsers"
            multiple
            filterable
            placeholder="请选择用户（支持搜索）"
            style="width: 100%"
          >
            <el-option
              v-for="user in allUsers"
              :key="user.user_id"
              :label="user.nickname ? `${user.nickname}（${user.username}）` : user.username"
              :value="user.user_id"
            />
          </el-select>
        </el-form-item>
        <el-alert
          type="info"
          :closable="false"
          show-icon
        >
          <template #default>
            选中的用户将获得该空间及其下所有项目的查看权限，但不具备空间管理权限。
          </template>
        </el-alert>
      </el-form>

      <!-- 按部门添加 -->
      <div v-if="addMode === 'dept'">
        <div
          v-loading="loadingDeptTree"
          class="dept-tree-wrapper"
        >
          <el-table
            v-if="deptTree.length > 0"
            ref="addDeptTableRef"
            :data="deptTree"
            row-key="dept_id"
            default-expand-all
            :tree-props="{children: 'children', hasChildren: 'hasChildren'}"
            style="width: 100%;"
            height="300"
          >
            <el-table-column
              type="selection"
              width="55"
              align="center"
            />
            <el-table-column
              prop="dept_name"
              label="部门名称"
              :show-overflow-tooltip="true"
            />
          </el-table>
          <el-empty
            v-if="!loadingDeptTree && deptTree.length === 0"
            description="暂无部门数据"
          />
        </div>
        <el-alert
          type="warning"
          :closable="false"
          show-icon
          class="mt-3"
        >
          <template #default>
            勾选的部门及其所有成员，均将获得该空间下所有项目的查看权限，但不具备空间管理权限。
          </template>
        </el-alert>
      </div>

      <template #footer>
        <el-button @click="showAddDialog = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="addingMember"
          @click="confirmAdd"
        >
          确定添加
        </el-button>
      </template>
    </el-dialog>

    <WorkflowConfigDialog
      ref="workflowConfigRef"
      scope-type="space"
      :scope-id="spaceId"
      @success="onWorkflowConfigSuccess"
    />
  </el-dialog>
</template>

<script setup>
import { ref, reactive, computed, nextTick } from 'vue'
import {
  createSpace, updateSpace,
  getSpaceMembers, addSpaceMember, removeSpaceMember,
  getSpaceDeptPermissions, addSpaceDept, removeSpaceDept,
  getDeptTreeForSpace
} from '@/api/ProjectMgt/ProjectSpace'
import { getUserList } from '@/api/SystemManager/UserView'
import { ElMessage, ElMessageBox } from 'element-plus'
import { handleTree } from '@/utils/tree'
import { OfficeBuilding, Connection, UserFilled, User, Plus, Delete, Setting, Edit, Loading } from '@element-plus/icons-vue'
import { useRouter } from 'vue-router'
import { getWorkflowList, deleteWorkflow, getWorkflowFullData } from '@/api/WorkflowMgt/workflowApi'

/**
 * 根据层级数字动态返回图标组件名称和图标样式类
 * Args:
 *   level - 层级数字（从 1 开始，由 markTreeLevel 赋值）
 * Returns:
 *   { icon: 组件名字符串, iconClass: 样式类字符串 }
 */
function getLevelConfig(level) {
  const configs = [
    { icon: 'OfficeBuilding', iconClass: 'level-1' },
    { icon: 'Connection',     iconClass: 'level-2' },
    { icon: 'UserFilled',     iconClass: 'level-3' },
  ]
  if (!level || level <= 0) return configs[0]
  const idx = Math.min(level - 1, configs.length - 1)
  return configs[idx]
}

import WorkflowConfigDialog from '@/views/WorkflowMgt/components/WorkflowConfigDialog.vue'
import { VueFlow } from '@vue-flow/core'
import StartEndNode from '@/views/WorkflowMgt/components/StartEndNode.vue'
import NormalNode from '@/views/WorkflowMgt/components/NormalNode.vue'
import BranchGroupNode from '@/views/WorkflowMgt/components/BranchGroupNode.vue'
import BranchNode from '@/views/WorkflowMgt/components/BranchNode.vue'
import { loadNodesFromTemplate, loadEdgesFromTemplate } from '@/composables/useWorkflowEditor'

const props = defineProps({
  userList: {
    type: Array,
    default: () => []
  }
})

const workflowConfigRef = ref(null)
const spaceWorkflows = ref([])
const loadingWorkflows = ref(false)

const emit = defineEmits(['success', 'close'])
const router = useRouter()

/** 弹窗状态 */
const visible = ref(false)
const activeTab = ref('general')
const spaceId = ref(null)

const handleTabClick = (tab) => {
  if (tab.props.name === 'members') {
    fetchMembers()
  } else if (tab.props.name === 'workflow') {
    loadSpaceWorkflows()
  }
}

/** 表单 */
const formData = reactive({ name: '', description: '' })
const rules = { name: [{ required: true, message: '请输入空间名称', trigger: 'blur' }] }
const formRef = ref(null)

/** 部门树（用于选择部门添加授权） */
const addDeptTableRef = ref(null)
const deptTree = ref([])
const loadingDeptTree = ref(false)

/** 个人成员列表 */
const loadingMembers = ref(false)
const memberList = ref([])

/** 已授权部门列表 */
const loadingDepts = ref(false)
const deptList = ref([])

/** 添加成员弹窗状态 */
const showAddDialog = ref(false)
const addMode = ref('user')       // 'user' 或 'dept'
const selectedUsers = ref([])
const allUsers = ref([])
const addingMember = ref(false)

const title = computed(() => spaceId.value ? '空间设置' : '创建项目空间')

/**
 * 为树节点递归添加层级属性（level）
 * Args:
 *   nodes - 树节点列表
 *   level - 当前层级，从 1 开始
 */
function markTreeLevel(nodes, level = 1) {
  if (!nodes) return
  nodes.forEach(node => {
    node.level = level
    if (node.children?.length) markTreeLevel(node.children, level + 1)
  })
}

/**
 * 加载部门树形数据（用于添加部门授权弹窗）
 */
const loadDeptTree = async () => {
  if (deptTree.value.length > 0) return
  loadingDeptTree.value = true
  try {
    const res = await getDeptTreeForSpace()
    if (res.code === 200) {
      const tree = handleTree(res.data, 'dept_id', 'parent_id')
      markTreeLevel(tree, 1)
      deptTree.value = tree
    }
  } catch (e) {
    console.error('加载部门树失败', e)
  } finally {
    loadingDeptTree.value = false
  }
}

/**
 * 加载全量用户列表（用于按用户添加成员）
 */
const loadAllUsers = async () => {
  if (allUsers.value.length > 0) return
  if (props.userList.length > 0) {
    allUsers.value = props.userList
    return
  }
  try {
    const res = await getUserList({ page: 1, page_size: 1000 })
    allUsers.value = res.data?.list || res.rows || []
  } catch (e) {
    console.error('加载用户失败', e)
  }
}

/**
 * 加载空间个人成员列表
 */
const fetchMembers = async () => {
  if (!spaceId.value) return
  loadingMembers.value = true
  try {
    const res = await getSpaceMembers(spaceId.value)
    if (res.code === 200) memberList.value = res.data
  } catch (e) {
    console.error('加载成员失败', e)
  } finally {
    loadingMembers.value = false
  }
}

/**
 * 加载空间已授权部门列表
 */
const fetchDeptList = async () => {
  if (!spaceId.value) return
  loadingDepts.value = true
  try {
    const res = await getSpaceDeptPermissions(spaceId.value)
    if (res.code === 200) deptList.value = res.data
  } catch (e) {
    console.error('加载部门授权失败', e)
  } finally {
    loadingDepts.value = false
  }
}

/**
 * 打开添加弹窗
 * Args:
 *   mode - 添加模式：'user'（按用户）或 'dept'（按部门）
 */
const openAddDialog = async (mode) => {
  addMode.value = mode
  selectedUsers.value = []
  showAddDialog.value = true
  if (mode === 'user') {
    await loadAllUsers()
  } else {
    await loadDeptTree()
    // 每次打开重置勾选状态
    await nextTick()
    addDeptTableRef.value?.clearSelection()
  }
}

/**
 * 切换添加模式
 * Args:
 *   mode - 添加模式：'user'（按用户）或 'dept'（按部门）
 */
const handleAddModeChange = async (mode) => {
  if (mode === 'user') {
    await loadAllUsers()
  } else {
    await loadDeptTree()
    await nextTick()
    addDeptTableRef.value?.clearSelection()
  }
}

/**
 * 确认添加（按用户或按部门均通过此函数提交）
 */
const confirmAdd = async () => {
  if (addMode.value === 'user') {
    if (!selectedUsers.value.length) {
      ElMessage.warning('请至少选择一名用户')
      return
    }
    addingMember.value = true
    try {
      const res = await addSpaceMember({
        space_id: spaceId.value,
        user_ids: selectedUsers.value,
        role: 'member'
      })
      if (res.code === 200) {
        ElMessage.success(res.msg || '添加成功')
        showAddDialog.value = false
        selectedUsers.value = []
        await fetchMembers()
        emit('success')
      }
    } catch (e) {
      console.error('添加成员失败', e)
    } finally {
      addingMember.value = false
    }
  } else {
    // 按部门添加
    const selectedRows = addDeptTableRef.value?.getSelectionRows() || []
    const checkedDeptIds = selectedRows.map(row => row.dept_id)
    
    if (!checkedDeptIds.length) {
      ElMessage.warning('请至少勾选一个部门')
      return
    }
    addingMember.value = true
    try {
      const res = await addSpaceDept({
        space_id: spaceId.value,
        dept_ids: checkedDeptIds
      })
      if (res.code === 200) {
        ElMessage.success(res.msg || '部门授权添加成功')
        showAddDialog.value = false
        await fetchDeptList()
        emit('success')
      }
    } catch (e) {
      console.error('添加部门授权失败', e)
    } finally {
      addingMember.value = false
    }
  }
}

/**
 * 移除个人成员
 * Args:
 *   row - 成员行数据（含 user_id）
 */
const handleRemoveMember = async (row) => {
  try {
    const res = await removeSpaceMember({ space_id: spaceId.value, user_id: row.user_id })
    if (res.code === 200) {
      ElMessage.success('移除成功')
      await fetchMembers()
      emit('success')
    }
  } catch (e) {
    console.error('移除成员失败', e)
  }
}

/**
 * 移除部门授权
 * Args:
 *   row - 部门行数据（含 dept_id）
 */
const handleRemoveDept = async (row) => {
  try {
    const res = await removeSpaceDept({ space_id: spaceId.value, dept_id: row.dept_id })
    if (res.code === 200) {
      ElMessage.success('移除部门授权成功')
      await fetchDeptList()
      emit('success')
    }
  } catch (e) {
    console.error('移除部门授权失败', e)
  }
}

/**
 * 提交基本信息
 */
const handleSubmit = async () => {
  await formRef.value?.validate()
  try {
    if (spaceId.value) {
      const res = await updateSpace({ space_id: spaceId.value, ...formData })
      if (res.code === 200) {
        ElMessage.success('更新成功')
        emit('success')
      }
    } else {
      const res = await createSpace(formData)
      if (res.code === 200) {
        spaceId.value = res.data.id
        ElMessage.success('创建成功')
        visible.value = false
        emit('success')
      }
    }
  } catch (e) {
    console.error('保存失败', e)
  }
}

/**
 * 打开弹窗
 * Args:
 *   space - 空间数据对象（null 为新建，有值为编辑）
 */
const open = async (space = null) => {
  visible.value = true
  activeTab.value = 'general'
  if (space) {
    spaceId.value = space.id
    formData.name = space.name
    formData.description = space.description || ''
    fetchMembers()
    fetchDeptList()
  } else {
    spaceId.value = null
    formData.name = ''
    formData.description = ''
    memberList.value = []
    deptList.value = []
    deptTree.value = []
    allUsers.value = []
  }
}

const handleClose = () => {
  visible.value = false
  emit('close')
}

/**
 * 前往配置工作流（新建模式）
 */
const handleManageWorkflow = () => {
  if (workflowConfigRef.value) {
    workflowConfigRef.value.open()
  }
}

/**
 * 重新配置已有工作流（编辑模式）
 * Args:
 *   wf (对象) : 工作流列表项，包含 workflow_id
 */
const handleEditWorkflow = (wf) => {
  if (workflowConfigRef.value) {
    workflowConfigRef.value.openEdit(wf.workflow_id, wf.workflow_name)
  }
}

const loadSpaceWorkflows = async () => {
  if (!spaceId.value) return
  loadingWorkflows.value = true
  try {
    const res = await getWorkflowList({ scope_type: 'space', space_id: spaceId.value, page: 1, page_size: 100 })
    if (res.code === 200) {
      const data = res.data
      let list = []
      if (Array.isArray(data)) {
        list = data
      } else if (data && Array.isArray(data.list)) {
        list = data.list
      } else if (data && Array.isArray(data.items)) {
        list = data.items
      }
      // 添加卡片所需的响应式属性
      spaceWorkflows.value = list.map(wf => ({ ...wf, _hover: false, _previewNodes: null, _previewEdges: null, _loadingPreview: false }))
    } else {
      spaceWorkflows.value = []
    }
  } catch (error) {
    console.error('加载空间工作流失败:', error)
    spaceWorkflows.value = []
  } finally {
    loadingWorkflows.value = false
  }
}

const handleDeleteWorkflow = async (workflow) => {
  try {
    await ElMessageBox.confirm(`确定要删除工作流 [${workflow.workflow_name}] 吗？`, '提示', { type: 'warning' })
    const res = await deleteWorkflow(workflow.workflow_id)
    if (res.code === 200) {
      ElMessage.success('删除成功')
      loadSpaceWorkflows()
    } else {
      ElMessage.error(res.msg || '删除失败')
    }
  } catch (err) {
    if (err !== 'cancel') {
      console.error(err)
      ElMessage.error('删除失败')
    }
  }
}

/**
 * 处理工作流卡片悬停事件：悬停时懒加载预览数据
 * Args:
 *   wf    (对象) : 工作流列表项
 *   isHover (bool) : 是否进入悬停状态
 */
const handleWfCardHover = async (wf, isHover) => {
  wf._hover = isHover
  if (!isHover || wf._previewNodes !== null) return
  // 首次悬停时懒加载完整数据
  wf._loadingPreview = true
  try {
    const res = await getWorkflowFullData(wf.workflow_id)
    if (res.code === 200 && res.data) {
      const nodes = res.data.nodes || []
      const edges = res.data.edges || []
      // 将后端节点/连线转为 Vue Flow 格式（利用 loadNodesFromTemplate 兼容同样字段格式）
      wf._previewNodes = loadNodesFromTemplate(nodes)
      // 连线需要将 source_node_id/target_node_id 映射到 node_key 后再转换
      const nodeIdToKey = {}
      nodes.forEach(n => { nodeIdToKey[n.node_id] = n.node_key })
      const edgesWithKey = edges.map(e => ({
        ...e,
        source_node_key: nodeIdToKey[e.source_node_id] || '',
        target_node_key: nodeIdToKey[e.target_node_id] || ''
      }))
      wf._previewEdges = loadEdgesFromTemplate(edgesWithKey, nodes)
    } else {
      wf._previewNodes = []
      wf._previewEdges = []
    }
  } catch (e) {
    console.error('加载工作流预览失败', e)
    wf._previewNodes = []
    wf._previewEdges = []
  } finally {
    wf._loadingPreview = false
  }
}

/**
 * 缩略图画布准备完毕，自动适应大小
 * Args:
 *   instance : Vue Flow 实例
 */
const handleMiniFlowReady = (instance) => {
  if (!instance) return
  setTimeout(() => {
    try {
      if (instance.viewport) instance.fitView({ padding: 0.1 })
    } catch (err) {
      console.warn('MiniFlow fitView 失败:', err)
    }
  }, 200)
}

const handleReconfigWorkflow = (workflow) => {
  // 目前可直接调起新建（或扩展为加载已有工作流的逻辑）
  if (workflowConfigRef.value) {
    workflowConfigRef.value.open() // 这里如果需要加载已有，可以在组件中增加对应方法
  }
}

const onWorkflowConfigSuccess = () => {
  loadSpaceWorkflows()
}

defineExpose({ open })
</script>

<style scoped>
/* 成员配置分区块样式 */
.config-section {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 12px 16px;
  background: #fafafa;
}

.section-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 12px;
}

.section-title {
  display: flex;
  align-items: center;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
}

.mr-1 { margin-right: 4px; }
.ml-2 { margin-left: 8px; }
.mt-3 { margin-top: 12px; }
.mt-4 { margin-top: 16px; }
.mb-2 { margin-bottom: 8px; }
.mb-4 { margin-bottom: 16px; }

/* 添加方式切换组 */
.add-mode-switch {
  display: flex;
  justify-content: center;
}

/* 部门树选择区 */
.dept-tree-wrapper {
  max-height: 320px;
  overflow-y: auto;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  padding: 8px 0;
  background: #fff;
}

.dept-select-tree {
  padding: 4px 8px;
}

.tree-node-item {
  display: flex;
  align-items: center;
  width: 100%;
  padding: 2px 0;
}

.node-icon {
  margin-right: 6px;
  flex-shrink: 0;
}

.level-1 { color: #f56c6c; font-size: 16px; }
.level-2 { color: #e6a23c; font-size: 14px; }
.level-3 { color: #67c23a; font-size: 13px; }

.level-1-label { font-weight: 700; font-size: 14px; color: #303133; }
.level-2-label { font-weight: 600; font-size: 13px; color: #606266; }
.level-3-label { font-weight: 400; font-size: 13px; color: #909399; }

:deep(.el-dialog__body) {
  min-height: 500px;
}

/* 工作流卡片列表 */
.wf-card-list {
  min-height: 120px;
}

.wf-card {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  cursor: default;
  overflow: hidden;
  background: #fff;
  transition: all 0.3s ease;
  display: flex;
  flex-direction: column;
}

.wf-card:hover {
  border-color: #409eff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.12);
}

/* 上半区：悬停触发缩略图区域 */
.wf-card-preview-zone {
  height: 120px;
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
}

.wf-card-info {
  padding: 14px 16px 10px;
  height: 100%;
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
}

.wf-card-normal {
  padding: 14px 16px;
  height: 100%;
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
}

.wf-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.wf-card-name {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 160px;
}

.wf-card-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.wf-card-count {
  font-size: 12px;
  color: #909399;
}

.wf-card-time {
  font-size: 12px;
  color: #c0c4cc;
  flex: 1;
}

/* 下半区：操作按钮，始终可见，不受悬停影响 */
.wf-card-actions {
  display: flex;
  gap: 4px;
  padding: 6px 16px 8px;
  border-top: 1px solid #f0f0f0;
  background: #fff;
  flex-shrink: 0;
}

/* 悬停缩略图区域 */
.wf-card-thumbnail {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: #f8f9fa;
  animation: wfFadeIn 0.3s ease;
}

.wf-card-loading {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #909399;
  font-size: 13px;
}

.wf-mini-flow {
  width: 100%;
  height: 100%;
}

.wf-mini-flow :deep(.vue-flow__node) {
  transform: scale(0.6);
  transform-origin: center center;
}

@keyframes wfFadeIn {
  from { opacity: 0; }
  to   { opacity: 1; }
}
</style>
