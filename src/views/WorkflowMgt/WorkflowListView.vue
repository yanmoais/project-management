<template>
  <div class="workflow-list-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>作用域筛选</span>
        </div>
        <el-menu
          :default-active="activeScope"
          class="el-menu-vertical"
          :border="false"
        >
          <el-menu-item
            index="all"
            @click="handleScopeSelect('all')"
          >
            <el-icon><Menu /></el-icon>
            <span>全部工作流</span>
            <span class="badge">{{ scopeCounts.all }}</span>
          </el-menu-item>
          <el-menu-item
            index="system"
            @click="handleScopeSelect('system')"
          >
            <el-icon><Setting /></el-icon>
            <span>系统级</span>
            <span class="badge">{{ scopeCounts.system }}</span>
          </el-menu-item>
          <el-menu-item
            index="space"
            @click="handleScopeSelect('space')"
          >
            <el-icon><FolderOpened /></el-icon>
            <span>空间级</span>
            <span class="badge">{{ scopeCounts.space }}</span>
          </el-menu-item>
          <el-menu-item
            index="project"
            @click="handleScopeSelect('project')"
          >
            <el-icon><Briefcase /></el-icon>
            <span>项目级</span>
            <span class="badge">{{ scopeCounts.project }}</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            text
            class="quick-action-btn"
            @click="handleCreate"
          >
            <el-icon class="mr-2 text-primary">
              <CirclePlus />
            </el-icon>
            新建工作流
          </el-button>
          <el-button
            text
            class="quick-action-btn"
            @click="showTemplateDialog = true"
          >
            <el-icon class="mr-2 text-success">
              <DocumentCopy />
            </el-icon>
            从模板创建
          </el-button>
        </div>
      </el-aside>

      <!-- 右侧主内容 -->
      <el-main class="right-content">
        <div class="unified-content">
          <!-- 头部 -->
          <div class="header-top">
            <div class="header-left">
              <el-tag
                type="primary"
                effect="plain"
                round
              >
                {{ scopeLabel }}
              </el-tag>
              <span class="total-count">共 {{ total }} 个工作流</span>
            </div>
            <div class="header-right">
              <el-button
                type="primary"
                @click="handleCreate"
              >
                <el-icon class="mr-1">
                  <Plus />
                </el-icon>新建工作流
              </el-button>
              <div class="icon-actions">
                <el-button
                  circle
                  text
                  @click="fetchList"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
              </div>
            </div>
          </div>

          <!-- 筛选区域 -->
          <div class="filter-bar-unified">
            <el-row :gutter="12">
              <el-col :span="5">
                <div class="filter-item">
                  <span class="label">实体类型</span>
                  <el-select
                    v-model="filters.entity_type"
                    placeholder="全部类型"
                    clearable
                  >
                    <el-option
                      label="需求"
                      value="requirement"
                    />
                    <el-option
                      label="缺陷"
                      value="defect"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="filter-item">
                  <span class="label">启用状态</span>
                  <el-select
                    v-model="filters.is_active"
                    placeholder="全部状态"
                    clearable
                  >
                    <el-option
                      label="已启用"
                      :value="1"
                    />
                    <el-option
                      label="已禁用"
                      :value="0"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="filter-item">
                  <span class="label">工作流名称</span>
                  <el-input
                    v-model="filters.keyword"
                    placeholder="搜索名称"
                    clearable
                  >
                    <template #prefix>
                      <el-icon><Search /></el-icon>
                    </template>
                  </el-input>
                </div>
              </el-col>
              <el-col
                class="filter-actions"
                style="margin-top: 12px; display: flex; justify-content: flex-end;"
              >
                <el-button @click="handleReset">
                  重置
                </el-button>
                <el-button
                  type="primary"
                  @click="handleSearch"
                >
                  搜索
                </el-button>
              </el-col>
            </el-row>
          </div>

          <!-- 表格 -->
          <el-table
            v-loading="listLoading"
            :data="tableData"
            style="width: 100%"
            :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
          >
            <el-table-column
              prop="workflow_id"
              label="ID"
              width="80"
            />
            <el-table-column
              prop="workflow_name"
              label="工作流名称"
              min-width="200"
              show-overflow-tooltip
            >
              <template #default="{ row }">
                <span
                  class="text-primary cursor-pointer hover:text-primary-dark"
                  @click="handleEdit(row)"
                >{{ row.workflow_name }}</span>
              </template>
            </el-table-column>
            <el-table-column
              prop="entity_type"
              label="实体类型"
              width="120"
            >
              <template #default="{ row }">
                <el-tag size="small">
                  {{ entityTypeMap[row.entity_type] || row.entity_type }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              prop="scope_type"
              label="作用域"
              width="120"
            >
              <template #default="{ row }">
                <el-tag
                  :type="scopeTypeTagMap[row.scope_type] || 'info'"
                  size="small"
                >
                  {{ scopeTypeMap[row.scope_type] || row.scope_type }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              prop="version"
              label="版本"
              width="80"
              align="center"
            >
              <template #default="{ row }">
                v{{ row.version || 1 }}
              </template>
            </el-table-column>
            <el-table-column
              prop="node_count"
              label="节点数"
              width="80"
              align="center"
            />
            <el-table-column
              prop="is_active"
              label="状态"
              width="100"
              align="center"
            >
              <template #default="{ row }">
                <el-switch
                  :model-value="row.is_active === 1"
                  inline-prompt
                  active-text="启用"
                  inactive-text="禁用"
                  @change="(val) => handleToggleActive(row, val)"
                />
              </template>
            </el-table-column>
            <el-table-column
              prop="create_by"
              label="创建人"
              width="120"
            />
            <el-table-column
              prop="create_time"
              label="创建时间"
              width="170"
            >
              <template #default="{ row }">
                {{ formatTime(row.create_time) }}
              </template>
            </el-table-column>
            <el-table-column
              label="操作"
              fixed="right"
              width="200"
            >
              <template #default="{ row }">
                <el-button
                  link
                  type="primary"
                  @click="handleEdit(row)"
                >
                  <el-icon><Edit /></el-icon> 编辑
                </el-button>
                <el-button
                  link
                  type="info"
                  @click="handleCopy(row)"
                >
                  <el-icon><CopyDocument /></el-icon> 复制
                </el-button>
                <el-button
                  link
                  type="danger"
                  @click="handleDelete(row)"
                >
                  <el-icon><Delete /></el-icon> 删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <!-- 分页 -->
          <div class="pagination-container">
            <span class="pagination-info">
              显示 {{ total === 0 ? 0 : (currentPage - 1) * pageSize + 1 }} -
              {{ Math.min(currentPage * pageSize, total) }} 条，共 {{ total }} 条
            </span>
            <el-pagination
              v-model:current-page="currentPage"
              v-model:page-size="pageSize"
              :page-sizes="[20, 50, 100]"
              layout="sizes, prev, pager, next"
              :total="total"
            />
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- 新建/编辑工作流弹窗 -->
    <el-dialog
      v-model="dialogVisible"
      :title="isEditMode ? '编辑工作流' : '新建工作流'"
      width="600px"
      @close="handleDialogClose"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="formRules"
        label-position="top"
      >
        <el-form-item
          label="工作流名称"
          prop="workflow_name"
        >
          <el-input
            v-model="form.workflow_name"
            placeholder="请输入工作流名称"
          />
        </el-form-item>
        <el-form-item
          label="工作流描述"
          prop="workflow_desc"
        >
          <el-input
            v-model="form.workflow_desc"
            type="textarea"
            :rows="3"
            placeholder="请输入工作流描述"
          />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item
              label="实体类型"
              prop="entity_type"
            >
              <el-select
                v-model="form.entity_type"
                placeholder="选择实体类型"
                style="width: 100%"
              >
                <el-option
                  label="需求"
                  value="requirement"
                />
                <el-option
                  label="缺陷"
                  value="defect"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="作用域"
              prop="scope_type"
            >
              <el-select
                v-model="form.scope_type"
                placeholder="选择作用域"
                style="width: 100%"
              >
                <el-option
                  label="系统级"
                  value="system"
                />
                <el-option
                  label="空间级"
                  value="space"
                />
                <el-option
                  label="项目级"
                  value="project"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
        <el-form-item
          v-if="form.scope_type === 'space'"
          label="项目空间ID"
          prop="space_id"
        >
          <el-input-number
            v-model="form.space_id"
            :min="1"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item
          v-if="form.scope_type === 'project'"
          label="项目ID"
          prop="project_id"
        >
          <el-input-number
            v-model="form.project_id"
            :min="1"
            style="width: 100%"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="dialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitLoading"
          @click="handleSubmit"
        >
          {{ isEditMode ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>

    <!-- 从模板创建弹窗 -->
    <el-dialog
      v-model="showTemplateDialog"
      title="从模板创建工作流"
      width="700px"
    >
      <el-form
        ref="templateFormRef"
        :model="templateForm"
        :rules="templateFormRules"
        label-position="top"
      >
        <el-form-item
          label="选择模板"
          prop="template_id"
        >
          <el-select
            v-model="templateForm.template_id"
            placeholder="请选择工作流模板"
            style="width: 100%"
            @change="handleTemplateSelect"
          >
            <el-option
              v-for="tpl in templateList"
              :key="tpl.template_id"
              :label="tpl.template_name"
              :value="tpl.template_id"
            />
          </el-select>
        </el-form-item>
        <el-alert
          v-if="selectedTemplate"
          :title="selectedTemplate.template_desc || '暂无描述'"
          type="info"
          :closable="false"
          show-icon
          class="mb-4"
        />
        <el-form-item
          label="工作流名称"
          prop="workflow_name"
        >
          <el-input
            v-model="templateForm.workflow_name"
            placeholder="请输入工作流名称"
          />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item
              label="作用域"
              prop="scope_type"
            >
              <el-select
                v-model="templateForm.scope_type"
                style="width: 100%"
              >
                <el-option
                  label="系统级"
                  value="system"
                />
                <el-option
                  label="空间级"
                  value="space"
                />
                <el-option
                  label="项目级"
                  value="project"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="实体类型"
              prop="entity_type"
            >
              <el-select
                v-model="templateForm.entity_type"
                style="width: 100%"
              >
                <el-option
                  label="需求"
                  value="requirement"
                />
                <el-option
                  label="缺陷"
                  value="defect"
                />
              </el-select>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <el-button @click="showTemplateDialog = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="submitLoading"
          @click="handleCreateFromTemplate"
        >
          创建
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 工作流管理列表页
 * 功能：展示所有工作流定义，支持按作用域/实体类型筛选，新建/编辑/删除/复制/从模板创建
 */
import { ref, reactive, computed, onMounted, watch } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Menu, Setting, FolderOpened, Briefcase, CirclePlus, DocumentCopy,
  Plus, Refresh, Search, Edit, CopyDocument, Delete
} from '@element-plus/icons-vue'
import {
  getWorkflowList,
  createWorkflow,
  updateWorkflow,
  deleteWorkflow,
  getTemplateList,
  createFromTemplate
} from '@/api/WorkflowMgt/workflowApi'

const router = useRouter()

// ======================== 数据状态 ========================

/** 作用域选中项 */
const activeScope = ref('all')
/** 各作用域计数 */
const scopeCounts = reactive({ all: 0, system: 0, space: 0, project: 0 })
/** 筛选条件 */
const filters = reactive({
  entity_type: null,
  is_active: null,
  keyword: null
})
/** 表格数据 */
const tableData = ref([])
const total = ref(0)
const currentPage = ref(1)
const pageSize = ref(20)
const listLoading = ref(false)

/** 新建/编辑弹窗 */
const dialogVisible = ref(false)
const isEditMode = ref(false)
const submitLoading = ref(false)
const formRef = ref(null)
const form = reactive({
  workflow_id: null,
  workflow_name: '',
  workflow_desc: '',
  entity_type: 'requirement',
  scope_type: 'project',
  space_id: null,
  project_id: null
})
const formRules = {
  workflow_name: [{ required: true, message: '请输入工作流名称', trigger: 'blur' }],
  entity_type: [{ required: true, message: '请选择实体类型', trigger: 'change' }],
  scope_type: [{ required: true, message: '请选择作用域', trigger: 'change' }]
}

/** 从模板创建 */
const showTemplateDialog = ref(false)
const templateFormRef = ref(null)
const templateList = ref([])
const selectedTemplate = ref(null)
const templateForm = reactive({
  template_id: null,
  workflow_name: '',
  scope_type: 'project',
  entity_type: 'requirement',
  space_id: null,
  project_id: null
})
const templateFormRules = {
  template_id: [{ required: true, message: '请选择模板', trigger: 'change' }],
  workflow_name: [{ required: true, message: '请输入工作流名称', trigger: 'blur' }]
}

// ======================== 映射常量 ========================

/** 实体类型名称映射 */
const entityTypeMap = { requirement: '需求', defect: '缺陷' }
/** 作用域类型名称映射 */
const scopeTypeMap = { system: '系统级', space: '空间级', project: '项目级' }
/** 作用域标签类型映射 */
const scopeTypeTagMap = { system: 'danger', space: 'warning', project: '' }

/** 当前作用域标签文字 */
const scopeLabel = computed(() => {
  return activeScope.value === 'all' ? '全部' : (scopeTypeMap[activeScope.value] || '全部')
})

// ======================== 方法 ========================

/**
 * 获取工作流列表
 */
const fetchList = async () => {
  listLoading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value,
      ...(activeScope.value !== 'all' ? { scope_type: activeScope.value } : {}),
      ...(filters.entity_type ? { entity_type: filters.entity_type } : {}),
      ...(filters.is_active !== null && filters.is_active !== undefined ? { is_active: filters.is_active } : {}),
      ...(filters.keyword ? { keyword: filters.keyword } : {})
    }
    const res = await getWorkflowList(params)
    if (res.code === 200 && res.data) {
      tableData.value = res.data.list || []
      total.value = res.data.total || 0
      // 更新计数
      scopeCounts.all = total.value
    }
  } catch (err) {
    console.error('获取工作流列表失败:', err)
  } finally {
    listLoading.value = false
  }
}

/**
 * 获取各作用域计数（通过分别请求列表获得total数）
 */
const fetchScopeCounts = async () => {
  try {
    const scopes = ['system', 'space', 'project']
    const promises = scopes.map(scope =>
      getWorkflowList({ page: 1, page_size: 1, scope_type: scope })
    )
    const results = await Promise.all(promises)
    results.forEach((res, i) => {
      if (res.code === 200 && res.data) {
        scopeCounts[scopes[i]] = res.data.total || 0
      }
    })
    // 全部 = 各作用域之和
    scopeCounts.all = scopeCounts.system + scopeCounts.space + scopeCounts.project
  } catch (err) {
    console.error('获取作用域计数失败:', err)
  }
}

/**
 * 获取模板列表
 */
const fetchTemplateList = async () => {
  try {
    const res = await getTemplateList({})
    if (res.code === 200) {
      templateList.value = res.data || []
    }
  } catch (err) {
    console.error('获取模板列表失败:', err)
  }
}

/**
 * 切换作用域筛选
 * @param {string} scope - 作用域类型
 */
const handleScopeSelect = (scope) => {
  activeScope.value = scope
  currentPage.value = 1
  fetchList()
}

/**
 * 搜索
 */
const handleSearch = () => {
  currentPage.value = 1
  fetchList()
}

/**
 * 重置筛选条件
 */
const handleReset = () => {
  filters.entity_type = null
  filters.is_active = null
  filters.keyword = null
  currentPage.value = 1
  fetchList()
}

/**
 * 新建工作流
 */
const handleCreate = () => {
  isEditMode.value = false
  form.workflow_id = null
  form.workflow_name = ''
  form.workflow_desc = ''
  form.entity_type = 'requirement'
  form.scope_type = 'project'
  form.space_id = null
  form.project_id = null
  dialogVisible.value = true
}

/**
 * 编辑工作流 — 跳转到编辑器页面
 * @param {object} row - 列表行数据
 */
const handleEdit = (row) => {
  router.push({ name: 'WorkflowEditor', params: { id: row.workflow_id } })
}

/**
 * 复制工作流
 * @param {object} row - 列表行数据
 */
const handleCopy = async (row) => {
  try {
    await ElMessageBox.confirm(
      `确认复制工作流「${row.workflow_name}」？`,
      '复制确认',
      { type: 'info' }
    )
    const res = await createWorkflow({
      workflow_name: `${row.workflow_name} - 副本`,
      workflow_desc: row.workflow_desc,
      entity_type: row.entity_type,
      scope_type: row.scope_type,
      space_id: row.space_id,
      project_id: row.project_id
    })
    if (res.code === 200) {
      ElMessage.success('复制成功')
      fetchList()
      fetchScopeCounts()
    }
  } catch (err) {
    if (err !== 'cancel') {
      console.error('复制工作流失败:', err)
    }
  }
}

/**
 * 删除工作流
 * @param {object} row - 列表行数据
 */
const handleDelete = async (row) => {
  try {
    await ElMessageBox.confirm(
      `确认删除工作流「${row.workflow_name}」？删除后不可恢复。`,
      '删除确认',
      { type: 'warning' }
    )
    const res = await deleteWorkflow(row.workflow_id)
    if (res.code === 200) {
      ElMessage.success('删除成功')
      fetchList()
      fetchScopeCounts()
    }
  } catch (err) {
    if (err !== 'cancel') {
      console.error('删除工作流失败:', err)
    }
  }
}

/**
 * 切换工作流启用状态
 * @param {object} row - 列表行数据
 * @param {boolean} val - 目标状态
 */
const handleToggleActive = async (row, val) => {
  try {
    const res = await updateWorkflow({
      workflow_id: row.workflow_id,
      is_active: val ? 1 : 0
    })
    if (res.code === 200) {
      ElMessage.success(val ? '已启用' : '已禁用')
      fetchList()
    }
  } catch (err) {
    console.error('切换启用状态失败:', err)
  }
}

/**
 * 提交新建/编辑表单
 */
const handleSubmit = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) return
  submitLoading.value = true
  try {
    let res
    if (isEditMode.value) {
      res = await updateWorkflow({
        workflow_id: form.workflow_id,
        workflow_name: form.workflow_name,
        workflow_desc: form.workflow_desc,
        is_active: form.is_active
      })
    } else {
      res = await createWorkflow({ ...form })
    }
    if (res.code === 200) {
      ElMessage.success(isEditMode.value ? '保存成功' : '创建成功')
      dialogVisible.value = false
      fetchList()
      fetchScopeCounts()
      // 如果是新建，直接跳转到编辑器
      if (!isEditMode.value && res.data?.workflow_id) {
        router.push({ name: 'WorkflowEditor', params: { id: res.data.workflow_id } })
      }
    }
  } catch (err) {
    console.error('提交失败:', err)
  } finally {
    submitLoading.value = false
  }
}

/**
 * 弹窗关闭时重置表单
 */
const handleDialogClose = () => {
  formRef.value?.resetFields()
}

/**
 * 选择模板时更新预览信息
 * @param {number} tplId - 模板ID
 */
const handleTemplateSelect = (tplId) => {
  selectedTemplate.value = templateList.value.find(t => t.template_id === tplId) || null
  if (selectedTemplate.value) {
    templateForm.entity_type = selectedTemplate.value.entity_type || 'requirement'
  }
}

/**
 * 从模板创建工作流
 */
const handleCreateFromTemplate = async () => {
  const valid = await templateFormRef.value?.validate().catch(() => false)
  if (!valid) return
  submitLoading.value = true
  try {
    const res = await createFromTemplate({ ...templateForm })
    if (res.code === 200) {
      ElMessage.success('从模板创建成功')
      showTemplateDialog.value = false
      fetchList()
      fetchScopeCounts()
      // 跳转到编辑器
      if (res.data?.workflow_id) {
        router.push({ name: 'WorkflowEditor', params: { id: res.data.workflow_id } })
      }
    }
  } catch (err) {
    console.error('从模板创建失败:', err)
  } finally {
    submitLoading.value = false
  }
}

/**
 * 格式化时间显示
 * @param {string} time - 时间字符串
 * @returns {string} 格式化后的时间
 */
const formatTime = (time) => {
  if (!time) return '-'
  return time.replace('T', ' ').substring(0, 19)
}

// ======================== 监听分页变化 ========================

watch([currentPage, pageSize], () => {
  fetchList()
})

// ======================== 初始化 ========================

onMounted(() => {
  fetchList()
  fetchScopeCounts()
  fetchTemplateList()
})
</script>

<style scoped>
.workflow-list-view {
  height: 100%;
  background: #f0f2f5;
  overflow: hidden;
}
.layout-container {
  height: 100%;
}

/* 侧边栏 */
.sidebar {
  background: #fff;
  border-right: 1px solid #e8e8e8;
  overflow-y: auto;
}
.sidebar-header {
  padding: 16px;
  font-weight: 600;
  font-size: 14px;
  color: #303133;
  border-bottom: 1px solid #f0f0f0;
}
.sidebar .el-menu {
  border-right: none;
}
.sidebar .el-menu-item {
  height: 44px;
  line-height: 44px;
  font-size: 13px;
}
.sidebar .el-menu-item .badge {
  margin-left: auto;
  background: #f0f2f5;
  color: #909399;
  border-radius: 10px;
  padding: 2px 8px;
  font-size: 12px;
}
.sidebar .el-menu-item.is-active .badge {
  background: #ecf5ff;
  color: #409eff;
}
.mt-4 {
  margin-top: 16px;
}
.quick-actions {
  padding: 8px 12px;
}
.quick-action-btn {
  width: 100%;
  justify-content: flex-start;
  margin-left: 0;
  margin-bottom: 4px;
}

/* 右侧主内容 */
.right-content {
  background: #f0f2f5;
  padding: 16px;
}
.unified-content {
  background: #fff;
  border-radius: 6px;
  padding: 20px;
  min-height: calc(100vh - 140px);
}
.header-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 16px;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}
.total-count {
  font-size: 13px;
  color: #909399;
}
.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}
.icon-actions {
  display: flex;
  gap: 4px;
}

/* 筛选栏 */
.filter-bar-unified {
  background: #fafafa;
  border-radius: 4px;
  padding: 16px;
  margin-bottom: 16px;
}
.filter-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.filter-item .label {
  font-size: 12px;
  color: #909399;
}
.filter-item .el-select,
.filter-item .el-input {
  width: 100%;
}

/* 表格 */
.text-primary {
  color: #409eff;
}
.cursor-pointer {
  cursor: pointer;
}
.mr-1 {
  margin-right: 4px;
}
.mr-2 {
  margin-right: 8px;
}

/* 分页 */
.pagination-container {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding: 16px 0;
}
.pagination-info {
  font-size: 13px;
  color: #909399;
}

/* 弹窗 */
.mb-4 {
  margin-bottom: 16px;
}
</style>
