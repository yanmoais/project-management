<template>
  <div class="workflow-template-view">
    <el-container class="layout-container">
      <el-main class="main-content">
        <div class="unified-content">
          <!-- 头部 -->
          <div class="header-top">
            <div class="header-left">
              <el-icon
                :size="20"
                color="#409eff"
              >
                <Files />
              </el-icon>
              <span class="page-title">工作流模板库</span>
              <span class="total-count">共 {{ templateList.length }} 个模板</span>
            </div>
            <div class="header-right">
              <el-radio-group
                v-model="filterType"
                @change="handleFilterChange"
              >
                <el-radio-button value="all">
                  全部
                </el-radio-button>
                <el-radio-button value="requirement">
                  需求
                </el-radio-button>
                <el-radio-button value="defect">
                  缺陷
                </el-radio-button>
              </el-radio-group>
              <el-button
                circle
                text
                @click="fetchTemplateList"
              >
                <el-icon><Refresh /></el-icon>
              </el-button>
            </div>
          </div>

          <!-- 模板卡片列表 -->
          <div
            v-loading="loading"
            class="template-grid"
          >
            <div
              v-for="tpl in filteredList"
              :key="tpl.template_id"
              class="template-card"
              @click="handlePreview(tpl)"
            >
              <div class="card-header">
                <div
                  class="card-icon"
                  :class="tpl.entity_type"
                >
                  <el-icon :size="24">
                    <Promotion v-if="tpl.entity_type === 'requirement'" />
                    <Warning v-else />
                  </el-icon>
                </div>
                <div class="card-meta">
                  <div class="card-title">
                    {{ tpl.template_name }}
                  </div>
                  <div class="card-desc">
                    {{ tpl.template_desc || '暂无描述' }}
                  </div>
                </div>
              </div>
              <div class="card-footer">
                <div class="card-tags">
                  <el-tag
                    size="small"
                    type="info"
                  >
                    {{ entityTypeMap[tpl.entity_type] || tpl.entity_type }}
                  </el-tag>
                  <el-tag
                    v-if="tpl.is_system === 1"
                    size="small"
                    type="warning"
                    effect="plain"
                  >
                    系统预设
                  </el-tag>
                </div>
                <el-button
                  size="small"
                  type="primary"
                  @click.stop="handleUseTemplate(tpl)"
                >
                  使用模板
                </el-button>
              </div>
            </div>

            <!-- 空状态 -->
            <el-empty
              v-if="!loading && filteredList.length === 0"
              description="暂无模板"
            />
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- 模板预览弹窗 -->
    <el-dialog
      v-model="previewVisible"
      :title="previewTemplate?.template_name || '模板预览'"
      width="700px"
      destroy-on-close
    >
      <div
        v-if="previewTemplate"
        class="preview-content"
      >
        <el-descriptions
          :column="2"
          border
          size="small"
          class="mb-4"
        >
          <el-descriptions-item label="模板名称">
            {{ previewTemplate.template_name }}
          </el-descriptions-item>
          <el-descriptions-item label="实体类型">
            {{ entityTypeMap[previewTemplate.entity_type] || previewTemplate.entity_type }}
          </el-descriptions-item>
          <el-descriptions-item label="是否系统预设">
            {{ previewTemplate.is_system === 1 ? '是' : '否' }}
          </el-descriptions-item>
          <el-descriptions-item label="创建时间">
            {{ formatTime(previewTemplate.create_time) }}
          </el-descriptions-item>
          <el-descriptions-item
            label="描述"
            :span="2"
          >
            {{ previewTemplate.template_desc || '暂无描述' }}
          </el-descriptions-item>
        </el-descriptions>

        <!-- 模板内含节点预览 -->
        <div class="preview-section">
          <div class="section-title">
            流程节点
          </div>
          <div class="node-preview-list">
            <div
              v-for="(node, idx) in templateNodes"
              :key="idx"
              class="node-preview-item"
            >
              <div class="node-index">
                {{ idx + 1 }}
              </div>
              <div class="node-info">
                <span class="node-name">{{ node.node_name }}</span>
                <el-tag
                  size="small"
                  :type="getNodeTypeTag(node.node_type)"
                >
                  {{ nodeTypeMap[node.node_type] || node.node_type }}
                </el-tag>
              </div>
              <el-icon
                v-if="idx < templateNodes.length - 1"
                class="arrow-icon"
              >
                <ArrowDown />
              </el-icon>
            </div>
          </div>
        </div>

        <!-- 模板内含角色预览 -->
        <div
          v-if="templateRoles.length > 0"
          class="preview-section"
        >
          <div class="section-title">
            动态角色
          </div>
          <div class="role-preview-list">
            <el-tag
              v-for="(role, idx) in templateRoles"
              :key="idx"
              type="warning"
              effect="plain"
            >
              {{ role.role_name }} ({{ role.role_key }})
            </el-tag>
          </div>
        </div>
      </div>
      <template #footer>
        <el-button @click="previewVisible = false">
          关闭
        </el-button>
        <el-button
          type="primary"
          @click="handleUseTemplate(previewTemplate)"
        >
          使用此模板
        </el-button>
      </template>
    </el-dialog>

    <!-- 使用模板创建弹窗 -->
    <el-dialog
      v-model="createDialogVisible"
      title="从模板创建工作流"
      width="500px"
    >
      <el-form
        ref="createFormRef"
        :model="createForm"
        :rules="createFormRules"
        label-position="top"
      >
        <el-form-item label="基于模板">
          <el-input
            :model-value="useTemplateName"
            disabled
          />
        </el-form-item>
        <el-form-item
          label="工作流名称"
          prop="workflow_name"
        >
          <el-input
            v-model="createForm.workflow_name"
            placeholder="请输入工作流名称"
          />
        </el-form-item>
        <el-form-item
          label="工作流描述"
          prop="workflow_desc"
        >
          <el-input
            v-model="createForm.workflow_desc"
            type="textarea"
            :rows="2"
            placeholder="请输入工作流描述"
          />
        </el-form-item>
        <el-row :gutter="16">
          <el-col :span="12">
            <el-form-item
              label="作用域"
              prop="scope_type"
            >
              <el-select
                v-model="createForm.scope_type"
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
                v-model="createForm.entity_type"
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
        <el-button @click="createDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="creating"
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
 * 工作流模板库页面
 * 功能：浏览系统/自定义工作流模板，预览模板详情，基于模板创建新工作流
 */
import { ref, computed, onMounted } from 'vue'
import { useRouter } from 'vue-router'
import { ElMessage } from 'element-plus'
import {
  Files, Refresh, Promotion, Warning, ArrowDown, Plus
} from '@element-plus/icons-vue'
import { getTemplateList, createFromTemplate } from '@/api/WorkflowMgt/workflowApi'

const router = useRouter()

// ======================== 数据状态 ========================

const loading = ref(false)
const templateList = ref([])
const filterType = ref('all')

/** 预览弹窗 */
const previewVisible = ref(false)
const previewTemplate = ref(null)

/** 创建弹窗 */
const createDialogVisible = ref(false)
const creating = ref(false)
const useTemplateName = ref('')
const useTemplateId = ref(null)
const createFormRef = ref(null)
const createForm = ref({
  workflow_name: '',
  workflow_desc: '',
  scope_type: 'project',
  entity_type: 'requirement'
})
const createFormRules = {
  workflow_name: [{ required: true, message: '请输入工作流名称', trigger: 'blur' }]
}

// ======================== 映射常量 ========================

const entityTypeMap = { requirement: '需求', defect: '缺陷' }
const nodeTypeMap = {
  start: '起始节点',
  end: '终止节点',
  normal: '普通节点',
  branch_group: '分支组',
  branch: '分支节点'
}

// ======================== 计算属性 ========================

/** 筛选后的模板列表 */
const filteredList = computed(() => {
  if (filterType.value === 'all') return templateList.value
  return templateList.value.filter(t => t.entity_type === filterType.value)
})

/** 预览模板的节点列表 */
const templateNodes = computed(() => {
  if (!previewTemplate.value?.template_data) return []
  return previewTemplate.value.template_data.nodes || []
})

/** 预览模板的角色列表 */
const templateRoles = computed(() => {
  if (!previewTemplate.value?.template_data) return []
  return previewTemplate.value.template_data.dynamic_roles || []
})

// ======================== 方法 ========================

/**
 * 获取模板列表
 */
const fetchTemplateList = async () => {
  loading.value = true
  try {
    const res = await getTemplateList({})
    if (res.code === 200) {
      templateList.value = Array.isArray(res.data) ? res.data : []
    }
  } catch (err) {
    console.error('获取模板列表失败:', err)
  } finally {
    loading.value = false
  }
}

/**
 * 筛选变化
 */
const handleFilterChange = () => {
  // 纯前端筛选，无需重新请求
}

/**
 * 预览模板
 * @param {object} tpl - 模板对象
 */
const handlePreview = (tpl) => {
  previewTemplate.value = tpl
  previewVisible.value = true
}

/**
 * 使用模板创建工作流
 * @param {object} tpl - 模板对象
 */
const handleUseTemplate = (tpl) => {
  useTemplateId.value = tpl.template_id
  useTemplateName.value = tpl.template_name
  createForm.value = {
    workflow_name: `${tpl.template_name} - 副本`,
    workflow_desc: tpl.template_desc || '',
    scope_type: 'project',
    entity_type: tpl.entity_type || 'requirement'
  }
  previewVisible.value = false
  createDialogVisible.value = true
}

/**
 * 确认从模板创建
 */
const handleCreateFromTemplate = async () => {
  const valid = await createFormRef.value?.validate().catch(() => false)
  if (!valid) return
  creating.value = true
  try {
    const res = await createFromTemplate({
      template_id: useTemplateId.value,
      ...createForm.value
    })
    if (res.code === 200) {
      ElMessage.success('从模板创建成功')
      createDialogVisible.value = false
      // 跳转到编辑器（后端返回完整数据，workflow_id 在 workflow 对象中）
      const newWorkflowId = res.data?.workflow?.workflow_id || res.data?.workflow_id
      if (newWorkflowId) {
        router.push({ name: 'WorkflowEditor', params: { id: newWorkflowId } })
      }
    } else {
      ElMessage.error(res.msg || '创建失败')
    }
  } catch (err) {
    console.error('从模板创建失败:', err)
    ElMessage.error('创建失败')
  } finally {
    creating.value = false
  }
}

/**
 * 获取节点类型对应的标签颜色
 * @param {string} type - 节点类型
 * @returns {string} 标签样式类型
 */
const getNodeTypeTag = (type) => {
  const map = { start: 'success', end: 'danger', normal: '', branch_group: 'warning', branch: 'danger' }
  return map[type] || 'info'
}

/**
 * 格式化时间
 * @param {string} time - 时间字符串
 * @returns {string}
 */
const formatTime = (time) => {
  if (!time) return '-'
  return time.replace('T', ' ').substring(0, 19)
}

// ======================== 初始化 ========================

onMounted(() => {
  fetchTemplateList()
})
</script>

<style scoped>
.workflow-template-view {
  height: 100%;
  background: #f0f2f5;
  overflow: hidden;
}
.layout-container {
  height: 100%;
}
.main-content {
  padding: 16px;
}
.unified-content {
  background: #fff;
  border-radius: 6px;
  padding: 20px;
  min-height: calc(100vh - 140px);
}

/* 头部 */
.header-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 20px;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}
.page-title {
  font-size: 16px;
  font-weight: 600;
  color: #303133;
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

/* 卡片网格 */
.template-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 16px;
}
.template-card {
  background: #fff;
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 18px;
  cursor: pointer;
  transition: all 0.2s;
}
.template-card:hover {
  border-color: #409eff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.15);
}

/* 卡片头部 */
.card-header {
  display: flex;
  gap: 12px;
  margin-bottom: 12px;
}
.card-icon {
  width: 44px;
  height: 44px;
  border-radius: 8px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #fff;
  flex-shrink: 0;
}
.card-icon.requirement {
  background: linear-gradient(135deg, #409eff, #66b1ff);
}
.card-icon.defect {
  background: linear-gradient(135deg, #f56c6c, #f78989);
}
.card-meta {
  flex: 1;
  overflow: hidden;
}
.card-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 4px;
  white-space: nowrap;
  overflow: hidden;
  text-overflow: ellipsis;
}
.card-desc {
  font-size: 12px;
  color: #909399;
  display: -webkit-box;
  -webkit-line-clamp: 2;
  line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

/* 卡片底部 */
.card-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  padding-top: 12px;
  border-top: 1px solid #f0f0f0;
}
.card-tags {
  display: flex;
  gap: 6px;
}

/* 预览 */
.mb-4 {
  margin-bottom: 16px;
}
.preview-section {
  margin-top: 16px;
}
.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 10px;
  padding-left: 8px;
  border-left: 3px solid #409eff;
}
.node-preview-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
}
.node-preview-item {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  background: #fafafa;
  border-radius: 4px;
  position: relative;
}
.node-index {
  width: 24px;
  height: 24px;
  border-radius: 50%;
  background: #409eff;
  color: #fff;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 600;
  flex-shrink: 0;
}
.node-info {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
}
.node-name {
  font-size: 13px;
  color: #303133;
}
.arrow-icon {
  color: #c0c4cc;
}
.role-preview-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
</style>
