<template>
  <div class="ai-knowledge-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>全部项目</span>
        </div>
        <el-menu
          :default-active="activeProjectIndex"
          class="el-menu-vertical"
          :border="false"
        >
          <el-menu-item
            index="all"
            @click="handleProjectSelect(null)"
          >
            <el-icon><Menu /></el-icon>
            <span>所有文档</span>
          </el-menu-item>
          <el-menu-item
            v-for="p in projectList"
            :key="p.project_id"
            :index="'proj-' + p.project_id"
            @click="handleProjectSelect(p.project_id)"
          >
            <el-icon><CopyDocument /></el-icon>
            <span
              class="truncate-text"
              :title="p.project_name"
            >{{ p.project_name }}</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            text
            class="quick-action-btn action-upload"
            @click="openUploadDialog"
          >
            <el-icon class="mr-2">
              <Upload />
            </el-icon>
            上传文档
          </el-button>
          <el-button
            text
            class="quick-action-btn action-sync"
            :loading="syncLoading"
            @click="handleSync"
          >
            <el-icon class="mr-2">
              <Refresh />
            </el-icon>
            同步到 Dify
          </el-button>
        </div>
      </el-aside>

      <!-- 右侧主内容 -->
      <el-main class="right-content">
        <div
          v-loading="loading"
          class="unified-content"
        >
          <!-- 顶部操作区 -->
          <div class="header-top">
            <div class="header-left">
              <div class="title-with-icon">
                <el-icon class="title-icon">
                  <Collection />
                </el-icon>
                <span>{{ currentProjectName }}</span>
              </div>
              <span class="total-count">共 {{ docList.length }} 个文档</span>
            </div>
            
            <div class="header-right">
              <!-- 文档类型筛选 -->
              <el-radio-group
                v-model="filterDocType"
                size="small"
                class="custom-radio-group"
                @change="loadDocs"
              >
                <el-radio-button value="">
                  全部
                </el-radio-button>
                <el-radio-button value="requirement">
                  需求
                </el-radio-button>
                <el-radio-button value="api_doc">
                  接口
                </el-radio-button>
                <el-radio-button value="test_case">
                  用例
                </el-radio-button>
                <el-radio-button value="defect">
                  缺陷
                </el-radio-button>
                <el-radio-button value="manual">
                  规范
                </el-radio-button>
              </el-radio-group>
              
              <el-button
                type="primary"
                class="ai-btn-primary ml-3"
                @click="openUploadDialog"
              >
                <el-icon class="mr-1">
                  <Upload />
                </el-icon> 上传文档
              </el-button>
            </div>
          </div>

          <!-- 列表区域 -->
          <div class="table-container p-4">
            <template v-if="docList.length > 0">
              <el-table
                :data="docList"
                style="width: 100%; border-radius: 8px; overflow: hidden;"
                :header-cell-style="{ background: '#f5f7fa', color: '#606266', fontWeight: 600 }"
              >
                <el-table-column
                  label="文档"
                  min-width="280"
                >
                  <template #default="{ row }">
                    <div class="doc-name-cell">
                      <el-icon
                        class="doc-icon"
                        :class="getDocIconClass(row.doc_type)"
                      >
                        <component :is="getDocIcon(row.doc_type)" />
                      </el-icon>
                      <div class="doc-info">
                        <span
                          class="name text-truncate"
                          :title="row.doc_name"
                        >{{ row.doc_name }}</span>
                        <span class="size">{{ formatFileSize(row.file_size) }}</span>
                      </div>
                    </div>
                  </template>
                </el-table-column>
                
                <el-table-column
                  prop="doc_type"
                  label="类型"
                  width="100"
                >
                  <template #default="{ row }">
                    <el-tag
                      size="small"
                      effect="light"
                      :type="getDocTypeTag(row.doc_type)"
                      class="custom-tag"
                    >
                      {{ getDocTypeLabel(row.doc_type) }}
                    </el-tag>
                  </template>
                </el-table-column>

                <el-table-column
                  label="同步状态"
                  width="120"
                >
                  <template #default="{ row }">
                    <div class="status-cell">
                      <span
                        class="status-dot"
                        :class="'dot-' + row.sync_status"
                      />
                      <span :class="'text-' + row.sync_status">{{ getSyncStatusLabel(row.sync_status) }}</span>
                    </div>
                  </template>
                </el-table-column>

                <el-table-column
                  prop="create_by"
                  label="上传人"
                  width="120"
                >
                  <template #default="{ row }">
                    <div class="user-cell">
                      <el-avatar
                        :size="24"
                        class="mr-2"
                      >
                        {{ (row.create_by || 'A').charAt(0).toUpperCase() }}
                      </el-avatar>
                      <span>{{ row.create_by || '-' }}</span>
                    </div>
                  </template>
                </el-table-column>

                <el-table-column
                  label="修改时间"
                  width="160"
                >
                  <template #default="{ row }">
                    <span class="time-text"><el-icon class="mr-1"><Clock /></el-icon>{{ formatDateTime(row.create_time) }}</span>
                  </template>
                </el-table-column>

                <el-table-column
                  label="操作"
                  width="100"
                  fixed="right"
                >
                  <template #default="{ row }">
                    <el-button
                      text
                      type="danger"
                      class="delete-btn"
                      @click="handleDelete(row)"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </template>
                </el-table-column>
              </el-table>
            </template>
            <!-- 空状态 -->
            <div
              v-else
              class="empty-state-wrapper"
            >
              <el-empty
                description="暂无符合条件的文档"
                :image-size="120"
              >
                <template #image>
                  <el-icon class="empty-icon">
                    <Document />
                  </el-icon>
                </template>
                <el-button
                  type="primary"
                  plain
                  class="ai-btn-ghost mt-4"
                  @click="openUploadDialog"
                >
                  立即上传
                </el-button>
              </el-empty>
            </div>
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- 上传对话框 -->
    <el-dialog
      v-model="showUploadDialog"
      title="上传知识文档"
      width="480px"
      custom-class="ai-dialog"
      :close-on-click-modal="false"
      destroy-on-close
    >
      <div class="dialog-content">
        <el-form label-position="top">
          <el-form-item label="归属项目 (必选)">
            <el-select 
              v-model="uploadProjectId" 
              placeholder="选择项目" 
              filterable 
              class="full-width"
            >
              <el-option
                v-for="p in projectList"
                :key="p.project_id"
                :label="p.project_name"
                :value="p.project_id"
              />
            </el-select>
          </el-form-item>
          
          <el-form-item label="文档类型">
            <el-select
              v-model="uploadDocType"
              placeholder="选择文档类型"
              class="full-width"
            >
              <el-option
                label="需求文档"
                value="requirement"
              />
              <el-option
                label="接口文档"
                value="api_doc"
              />
              <el-option
                label="测试用例"
                value="test_case"
              />
              <el-option
                label="缺陷记录"
                value="defect"
              />
              <el-option
                label="通用规范"
                value="manual"
              />
            </el-select>
          </el-form-item>

          <el-form-item label="选择文件">
            <el-upload
              ref="uploadRef"
              :action="uploadUrl"
              :headers="currentUploadHeaders"
              :data="uploadExtraData"
              :on-success="handleUploadSuccess"
              :on-error="handleUploadError"
              :before-upload="beforeUpload"
              :limit="10"
              accept=".pdf,.docx,.doc,.md,.txt,.xlsx"
              drag
              multiple
              class="ai-upload"
            >
              <el-icon class="el-icon--upload">
                <UploadFilled />
              </el-icon>
              <div class="el-upload__text">
                将文件拖到此处，或 <em>点击上传</em>
              </div>
              <template #tip>
                <div class="el-upload__tip">
                  支持 PDF、Word、Markdown、TXT、Excel 格式，单文件 ≤ 20MB
                </div>
              </template>
            </el-upload>
          </el-form-item>
        </el-form>
      </div>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  Menu, CopyDocument, Upload, Refresh, Collection,
  Document, CircleCheck, WarnTriangleFilled, List, Clock, Delete, UploadFilled, Connection
} from '@element-plus/icons-vue'
import { getKnowledgeDocs, deleteKnowledgeDoc, syncKnowledge } from '@/api/AITestCase/knowledge'
import { getProjectList } from '@/api/RequirementMgt/RequirementMgtView'

/* 响应式数据 */
const projectList = ref([])
const currentProjectId = ref(null)
const filterDocType = ref('')
const docList = ref([])
const loading = ref(false)
const syncLoading = ref(false)
const activeProjectIndex = ref('all')

/* 上传相关 */
const showUploadDialog = ref(false)
const uploadRef = ref(null)
const uploadProjectId = ref(null)
const uploadDocType = ref('requirement')
const uploadUrl = '/api/ai-testcase/knowledge/upload'

/* 计算属性 */
const currentProjectName = computed(() => {
  if (!currentProjectId.value) return '所有文档知识库'
  const target = projectList.value.find(p => p.project_id === currentProjectId.value)
  return target ? `${target.project_name} 知识库` : '未知项目知识库'
})

const currentUploadHeaders = computed(() => {
  const token = localStorage.getItem('token')
  if (token && token !== 'undefined' && token !== 'null') {
    return {
      Authorization: `Bearer ${token}`
    }
  }
  return {}
})

const uploadExtraData = computed(() => ({
  project_id: uploadProjectId.value,
  doc_type: uploadDocType.value
}))

/* 生命周期 */
onMounted(async () => {
  await loadProjects()
  loadDocs()
})

/* 方法 */
async function loadProjects() {
  try {
    const res = await getProjectList({ page: 1, page_size: 200 })
    if (res.rows) {
      projectList.value = res.rows
    } else if (res.code === 200) {
      projectList.value = res.data?.items || res.data || []
    }
  } catch (error) {
    console.error('获取项目列表失败', error)
  }
}

function handleProjectSelect(projectId) {
  currentProjectId.value = projectId
  activeProjectIndex.value = projectId ? `proj-${projectId}` : 'all'
  loadDocs()
}

async function loadDocs() {
  loading.value = true
  try {
    const params = {}
    if (currentProjectId.value) params.project_id = currentProjectId.value
    if (filterDocType.value) params.doc_type = filterDocType.value
    
    const res = await getKnowledgeDocs(params)
    if (res.code === 200) {
      docList.value = res.data?.items || res.data?.list || res.data || []
    } else {
      ElMessage.error(res.msg || '加载失败')
    }
  } catch (error) {
    console.error('加载文档列表失败:', error)
  } finally {
    loading.value = false
  }
}

function openUploadDialog() {
  uploadProjectId.value = currentProjectId.value || (projectList.value.length > 0 ? projectList.value[0].project_id : null)
  uploadDocType.value = 'requirement'
  showUploadDialog.value = true
}

function beforeUpload(file) {
  if (!uploadProjectId.value) {
    ElMessage.warning('请选择归属项目')
    return false
  }
  const maxSize = 20 * 1024 * 1024
  if (file.size > maxSize) {
    ElMessage.warning('文件不能超过20MB')
    return false
  }
  return true
}

function handleUploadSuccess(res) {
  if (res.code === 200) {
    ElMessage.success('上传成功')
    showUploadDialog.value = false
    loadDocs()
  } else {
    ElMessage.error(res.message || '上传失败')
  }
  if (uploadRef.value) uploadRef.value.clearFiles()
}

function handleUploadError() {
  ElMessage.error('上传异常')
}

async function handleDelete(row) {
  try {
    await ElMessageBox.confirm(`确定要删除文档 "${row.doc_name}" 吗？`, '删除确认', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      confirmButtonClass: 'el-button--danger',
      type: 'warning'
    })
    const res = await deleteKnowledgeDoc(row.doc_id)
    if (res.code === 200) {
      ElMessage.success('已删除')
      loadDocs()
    } else {
      ElMessage.error(res.msg || '删除失败')
    }
  } catch {
    // cancelled
  }
}

async function handleSync() {
  syncLoading.value = true
  try {
    const param = { project_id: currentProjectId.value }
    if(!param.project_id) {
        ElMessage.warning('请先在左侧选择一个项目后进行同步')
        syncLoading.value = false
        return
    }
    const res = await syncKnowledge(param)
    if (res.code === 200) {
      ElMessage.success('同步指令已下发')
      setTimeout(() => loadDocs(), 1500)
    } else {
      ElMessage.error(res.msg || '同步失败')
    }
  } catch (error) {
    console.error('同步异常', error)
    ElMessage.error('同步异常')
  } finally {
    syncLoading.value = false
  }
}

/* UI Helpers */
function formatFileSize(bytes) {
  if (!bytes) return '0 B'
  const k = 1024
  const sizes = ['B', 'KB', 'MB', 'GB']
  const i = Math.floor(Math.log(bytes) / Math.log(k))
  return parseFloat((bytes / Math.pow(k, i)).toFixed(1)) + ' ' + sizes[i]
}

function formatDateTime(str) {
  if (!str) return '-'
  const d = new Date(str)
  return `${d.getFullYear()}-${String(d.getMonth()+1).padStart(2,'0')}-${String(d.getDate()).padStart(2,'0')} ${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`
}

function getDocTypeLabel(type) {
  const map = { requirement: '需求', api_doc: '接口', test_case: '用例', defect: '缺陷', manual: '规范' }
  return map[type] || type
}

function getDocTypeTag(type) {
  const map = { requirement: 'primary', api_doc: 'success', test_case: 'warning', defect: 'danger', manual: 'info' }
  return map[type] || 'info'
}

function getSyncStatusLabel(s) {
  if (s === 'synced') return '已同步'
  if (s === 'failed') return '失败'
  return '待同步'
}

function getDocIcon(type) {
  switch (type) {
    case 'requirement': return 'Document'
    case 'api_doc': return 'Connection'
    case 'test_case': return 'List'
    case 'defect': return 'WarnTriangleFilled'
    default: return 'Document'
  }
}

function getDocIconClass(type) {
  const map = { requirement: 'icon-primary', api_doc: 'icon-success', test_case: 'icon-warning', defect: 'icon-danger', manual: 'icon-info' }
  return map[type] || 'icon-info'
}
</script>

<style scoped>
@import '@/assets/css/AITestCase/AIKnowledgeView.css';
</style>