<template>
  <el-drawer
    v-model="visible"
    :with-header="false"
    :size="drawerSize"
    class="requirement-drawer"
  >
    <div
      class="drawer-resize-handle"
      @mousedown="startResize"
    />
    <div class="drawer-header-custom">
      <!-- Row 1: Status and ID -->
      <div class="header-row-1">
        <div class="header-status">
          <el-dropdown
            trigger="click"
            :disabled="!hasEditPermission"
            @command="handleStatusChange"
          >
            <el-button
              class="status-dropdown-btn"
              round
              :disabled="!hasEditPermission"
            >
              {{ formatStatus(currentDetail.status) }}
              <el-icon class="el-icon--right">
                <ArrowDown />
              </el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item 
                  v-for="(label, key) in PROJECT_STATUS"
                  :key="key" 
                  :command="key"
                  :class="{ 'is-active-status': currentDetail.status === key }"
                >
                  <div class="status-dropdown-item">
                    <span>{{ label }}</span>
                    <span
                      v-if="currentDetail.status === key"
                      class="current-tag"
                    >(当前)</span>
                  </div>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
        <div class="header-id">
          ID: {{ currentDetail.project_code || currentDetail.project_id }}
        </div>
      </div>
      <el-divider style="margin: 8px 0;" />
      
      <!-- Row 2: Type, Title, Actions -->
      <div class="header-row-2 flex items-center">
        <el-tag
          :type="getProjectTypeTag(currentDetail.project_type)"
          effect="plain"
          size="small"
          class="mr-2"
        >
          {{ formatProjectType(currentDetail.project_type) }}
        </el-tag>
        <h2 class="header-title mr-4">
          {{ currentDetail.project_name }}
        </h2>
        <div class="header-actions">
          <el-button
            link
            @click="toggleStar"
          >
            <el-icon
              :class="{'text-warning': currentDetail.is_followed}"
              size="15"
            >
              <Star />
            </el-icon>
          </el-button>
          <el-button
            link
            @click="copyLink"
          >
            <el-icon size="20">
              <Link />
            </el-icon>
          </el-button>
        </div>
      </div>
    </div>

    <div class="drawer-content mt-2">
      <div class="form-layout">
        <!-- 左侧：详细信息 -->
        <div class="form-left">
          <el-tabs
            v-model="activeTab"
            class="detail-tabs"
          >
            <el-tab-pane
              label="详细信息"
              name="detail"
            >
              <div class="detail-tab-scroll">
                <div class="detail-section">
                  <h3 class="section-title">
                    描述
                  </h3>
                  <div
                    class="detail-text ql-editor"
                    v-html="currentDetail.description || '暂无描述'"
                  />
                </div>
                
                <div class="detail-section mt-6">
                  <div class="flex items-center mb-2">
                    <h3 class="section-title mb-0 mr-2">
                      附件
                    </h3>
                    <el-upload
                      v-if="hasEditPermission"
                      class="upload-demo-inline"
                      action="/api/system/file/upload"
                      multiple
                      :show-file-list="false"
                      :on-success="handleDetailAttachmentUpload"
                      accept=".xmind,.xls,.xlsx,.doc,.docx,.pdf,.png,.jpg,.jpeg,.txt"
                    >
                      <el-icon
                        class="upload-trigger-icon"
                        :size="25"
                      >
                        <Plus />
                      </el-icon>
                    </el-upload>
                  </div>
                  <div
                    v-if="parsedAttachments.length > 0"
                    class="attachment-list mt-2 w-full"
                  >
                    <div 
                      v-for="(file, index) in parsedAttachments" 
                      :key="index" 
                      class="attachment-item" 
                      @click="previewFile(file)"
                    >
                      <div class="file-icon">
                        <el-icon
                          v-if="isImage(file.name)"
                          :size="20"
                          class="text-primary"
                        >
                          <Picture />
                        </el-icon>
                        <el-icon
                          v-else
                          :size="20"
                          class="text-info"
                        >
                          <Document />
                        </el-icon>
                      </div>
                      <div class="file-info flex-1">
                        <span
                          class="file-name"
                          :title="file.name"
                        >{{ file.name }}</span>
                      </div>
                      <el-icon
                        v-if="hasEditPermission"
                        class="delete-btn"
                        @click.stop="handleRemoveDetailAttachment(file)"
                      >
                        <Close />
                      </el-icon>
                    </div>
                  </div>
                  <el-empty
                    v-else
                    description="暂无附件"
                    :image-size="60"
                  />
                </div>

                <div class="detail-section mt-6">
                  <h3 class="section-title">
                    评论
                  </h3>
                  <div
                    v-if="parsedComments.length > 0"
                    class="comment-list mb-4"
                  >
                    <div
                      v-for="(comment, index) in paginatedComments"
                      :key="index"
                      class="comment-item mb-4"
                    >
                      <div class="flex items-center mb-2">
                        <el-avatar
                          :size="24"
                          :style="{ backgroundColor: getAvatarColor(comment.create_by) }"
                          class="mr-2"
                        >
                          {{ (comment.create_by || '-').charAt(0).toUpperCase() }}
                        </el-avatar>
                        <span class="font-medium mr-2">{{ comment.create_by }}</span>
                        <span class="text-xs text-gray-400">{{ comment.create_time }}</span>
                      </div>
                      <div
                        class="comment-content ml-8"
                        style="margin-left: 28px;"
                        v-html="comment.content"
                      />
                    </div>
                    <CommonPagination
                      v-if="parsedComments.length > 0"
                      v-model:current-page="commentPage"
                      v-model:page-size="commentPageSize"
                      :total="parsedComments.length"
                      :page-sizes="[3, 5, 10, 20]"
                      layout="total, sizes, prev, pager, next"
                    />
                  </div>
                  <el-empty
                    v-else
                    description="暂无评论"
                    :image-size="60"
                    class="my-4"
                  />
                  <div
                    v-if="!isCommentExpanded"
                    class="comment-placeholder"
                    @click="expandComment"
                  >
                    <div class="placeholder-content">
                      <el-icon class="mr-2">
                        <Edit />
                      </el-icon>
                      <span class="text-gray-400">点击此处输入评论，Ctrl + Enter 提交...</span>
                    </div>
                  </div>
                  <div
                    v-else-if="isCommentExpanded"
                    id="project-comment-editor"
                    class="comment-editor"
                  >
                    <QuillEditor 
                      ref="commentEditorRef"
                      v-model:content="commentContent" 
                      content-type="html" 
                      theme="snow" 
                      toolbar="essential" 
                      style="height: 150px;"
                    />
                    <div class="comment-actions mt-2 flex justify-end">
                      <el-button
                        size="small"
                        @click="cancelComment"
                      >
                        取消
                      </el-button>
                      <el-button
                        type="primary"
                        size="small"
                        @click="submitComment"
                      >
                        确定
                      </el-button>
                    </div>
                  </div>
                </div>
              </div>
            </el-tab-pane>
            <el-tab-pane
              label="关联需求"
              name="requirement"
            >
              <div class="detail-tab-scroll p-4">
                <RequirementListTable
                  :data="requirementList"
                  :loading="requirementLoading"
                />
              </div>
            </el-tab-pane>
          </el-tabs>
        </div>

        <!-- 右侧：基础信息 -->
        <div class="form-right">
          <div class="attributes-panel">
            <h3 class="panel-title">
              基础信息
            </h3>
            <div class="attr-list-container">
              <div
                class="attr-item"
                style="align-items: center;"
              >
                <span class="attr-label">状态</span>
                <span class="attr-value">
                  <el-dropdown
                    trigger="click"
                    :disabled="!hasEditPermission"
                    @command="handleStatusChange"
                  >
                    <el-button
                      class="status-dropdown-btn"
                      round
                      size="small"
                      style="height: 24px; padding: 0 10px; min-height: 24px;"
                      :disabled="!hasEditPermission"
                    >
                      {{ formatStatus(currentDetail.status) }}
                      <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                    </el-button>
                    <template #dropdown>
                      <el-dropdown-menu>
                        <el-dropdown-item
                          v-for="(label, key) in PROJECT_STATUS"
                          :key="key"
                          :command="key"
                        >
                          {{ label }}
                        </el-dropdown-item>
                      </el-dropdown-menu>
                    </template>
                  </el-dropdown>
                </span>
              </div>
              
              <div class="attr-item">
                <span class="attr-label">项目分类</span>
                <span class="attr-value">
                  <el-tag
                    :type="getProjectTypeTag(currentDetail.project_type)"
                    effect="plain"
                  >
                    {{ formatProjectType(currentDetail.project_type) }}
                  </el-tag>
                </span>
              </div>
              <div class="attr-item">
                <span class="attr-label">优先级</span>
                <span class="attr-value">
                  <el-tag
                    :type="getPriorityType(currentDetail.priority)"
                    size="small"
                    effect="dark"
                  >
                    {{ PRIORITY_MAP[currentDetail.priority] || currentDetail.priority || '中' }}
                  </el-tag>
                </span>
              </div>

              <div class="attr-item">
                <span class="attr-label">周期</span>
                <span class="attr-value">
                  {{ currentDetail.start_date || 'N/A' }} ~ {{ currentDetail.end_date || '长期' }}
                </span>
              </div>

              <div class="attr-item">
                <span class="attr-label">负责人</span>
                <span class="attr-value">
                  <div class="flex items-center">
                    <el-avatar
                      :size="20"
                      :style="{ backgroundColor: getAvatarColor(currentDetail.owner_name) }"
                      class="mr-2"
                    >
                      {{ (currentDetail.owner_name || '-').charAt(0).toUpperCase() }}
                    </el-avatar>
                    {{ currentDetail.owner_name }}
                  </div>
                </span>
              </div>
              
              <div class="attr-item">
                <span class="attr-label">创建人</span>
                <span class="attr-value">
                  <div class="flex items-center">
                    <el-avatar
                      :size="20"
                      :style="{ backgroundColor: getAvatarColor(currentDetail.create_by) }"
                      class="mr-2"
                    >
                      {{ (currentDetail.create_by || '-').charAt(0).toUpperCase() }}
                    </el-avatar>
                    {{ currentDetail.create_by || '-' }}
                  </div>
                </span>
              </div>
              <div class="attr-item">
                <span class="attr-label">创建时间</span>
                <span class="attr-value text-xs text-gray-400">{{ currentDetail.create_time || '-' }}</span>
              </div>
              <div class="attr-item">
                <span class="attr-label">更新时间</span>
                <span class="attr-value text-xs text-gray-400">{{ currentDetail.update_time || '-' }}</span>
              </div>
              <!-- <div class="attr-item">
                <span class="attr-label">进度</span>
                <div class="attr-value" style="flex: 1; display: flex; align-items: center;">
                    <el-progress 
                      :percentage="currentDetail.progress || 0" 
                      :status="currentDetail.progress === 100 ? 'success' : ''"
                      :show-text="false"
                      :stroke-width="6"
                      style="width: 100%"
                    />
                    <span style="min-width: 40px; margin-left: 10px;">{{ currentDetail.progress || 0 }}%</span>
                </div>
              </div> -->
            </div>
          </div>
        </div>
      </div>
    </div>
    
    <FilePreviewDialog
      v-model="previewDialogVisible"
      :file="previewFileObj"
    />
  </el-drawer>
</template>

<script setup>
import { ref, computed, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Star, Link, ArrowDown, Plus, Picture, Document, Close, Edit } from '@element-plus/icons-vue'
import QuillEditor from '@/components/QuillEditor.vue'
import request from '@/utils/request'
import { useUserStore } from '@/store/Auth/user'
import { useCommentScroll } from '@/composables/useCommentScroll'
import FilePreviewDialog from '@/components/FilePreviewDialog.vue'
import RequirementListTable from '@/components/RequirementListTable.vue'
import { getRequirementList } from '@/api/RequirementMgt/RequirementMgtView'
import { useWorkflowStatus } from '@/composables/useWorkflowStatus'
import { checkPermission } from '@/utils/permission'
import CommonPagination from '@/components/CommonPagination.vue'
import { 
  PROJECT_TYPES, 
  PROJECT_TYPE_TAGS, 
  PROJECT_STATUS,
  PRIORITY_MAP
} from '@/utils/constants'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  projectData: {
    type: Object,
    default: () => ({})
  }
})

const userStore = useUserStore()
const emit = defineEmits(['update:modelValue'])

const visible = ref(false)
const currentDetail = ref({})
const activeTab = ref('detail')
const drawerSize = ref('70%')
const isResizing = ref(false)

const requirementList = ref([])
const requirementLoading = ref(false)

// 工作流状态 composable（共享模块级缓存）
const { loadStatusOptions, registerProjectSpaces } = useWorkflowStatus()

/**
 * 获取项目关联需求列表
 * 并行加载工作流状态缓存与需求列表，确保渲染前缓存已就绪，避免状态标签闪烁
 * Args:
 *   projectId (number): 项目ID
 */
const fetchRequirements = async (projectId) => {
  if (!projectId) return
  requirementLoading.value = true
  try {
    // 并行请求：工作流状态缓存 + 需求列表；全部就绪后再写入响应式数据，首次渲染即可命中缓存
    const spaceId = currentDetail.value?.space_id || null
    const [, res] = await Promise.all([
      loadStatusOptions(projectId, spaceId),
      getRequirementList({ project_id: projectId, page: 1, page_size: 100 })
    ])
    if (res && res.code === 200) {
      let rawReqs = []
      if (Array.isArray(res.data)) {
        rawReqs = res.data
      } else if (res.data && res.data.items) {
        rawReqs = res.data.items
      }
      
      // 处理孤儿子需求（只返回子需求，没返回父需求的情况）
      // 由于 RequirementListTable 依靠 parent_id 决定缩进，我们把孤儿子需求的 parent_id 置空
      const reqIdSet = new Set(rawReqs.filter(r => !r.is_sub).map(r => r.req_id))
      
      rawReqs.forEach(req => {
        if (req.is_sub && !reqIdSet.has(req.parent_id || req.requirement_id)) {
           req.real_parent_id = req.parent_id || req.requirement_id
           req.parent_id = null
        }
        
        if (req.children && req.children.length > 0) {
           req.children.forEach(child => {
             // 保证 children 里的子需求也有 req_id 字段
             child.sub_req_id = child.sub_req_id || child.id
             if (!child.req_id) {
               child.req_id = `sub_${child.sub_req_id}`
             }
           })
        }
      })
      
      requirementList.value = rawReqs
    }
  } catch (e) {
    console.error('Failed to fetch requirements:', e)
  } finally {
    requirementLoading.value = false
  }
}

const hasEditPermission = computed(() => checkPermission(['project:project:edit']))

watch(() => props.modelValue, (val) => {
  visible.value = val
})

watch(() => visible.value, (val) => {
  emit('update:modelValue', val)
})

watch(() => props.projectData, (val) => {
  if (val) {
    currentDetail.value = { ...val }
    // 注册项目→空间映射，供后续 loadStatusOptions 自动传入 space_id
    if (val.project_id && val.space_id) {
      registerProjectSpaces([val])
    }
    fetchRequirements(val.project_id)
  }
}, { deep: true, immediate: true })

const startResize = (e) => {
  e.preventDefault()
  isResizing.value = true
  document.addEventListener('mousemove', handleResize)
  document.addEventListener('mouseup', stopResize)
  document.body.style.cursor = 'ew-resize'
  document.body.style.userSelect = 'none'
}

const handleResize = (e) => {
  if (!isResizing.value) return
  const windowWidth = window.innerWidth
  let newWidth = windowWidth - e.clientX
  
  const minWidth = 400
  const maxWidth = windowWidth - 100
  
  if (newWidth < minWidth) newWidth = minWidth
  if (newWidth > maxWidth) newWidth = maxWidth
  
  drawerSize.value = `${newWidth}px`
}

const resetState = () => {
  activeTab.value = 'detail'
  isCommentExpanded.value = false
  commentContent.value = ''
  commentPage.value = 1 
  // 顺手把评论页码也重置回第一页
  // 注意：不需要重置 parsedAttachments，因为它是 computed 计算出来的，
  // 只要父组件传进来的 row 数据变了，它就会自动更新，非常安全！
}
// 暴露给父组件
defineExpose({
  resetState
})

// 附件相关
const parsedAttachments = computed(() => {
  if (!currentDetail.value.attachments) return []
  try {
    const att = JSON.parse(currentDetail.value.attachments)
    return Array.isArray(att) ? att : []
    // eslint-disable-next-line no-unused-vars
  } catch (e) {
    return []
  }
})

const handleDetailAttachmentUpload = async (response, file) => {
  if (response.code === 200) {
    const newFile = {
      name: file.name,
      url: response.data.url
    }
    const currentAttachments = [...parsedAttachments.value, newFile]
    
    try {
        const res = await request({
            url: `/api/project/${currentDetail.value.project_id}`,
            method: 'put',
            data: {
                project_name: currentDetail.value.project_name,
                attachments: JSON.stringify(currentAttachments)
            }
        })
        if (res && res.project_id) {
            ElMessage.success('附件上传成功')
            currentDetail.value.attachments = JSON.stringify(currentAttachments)
        } else {
            ElMessage.error(res?.msg || '更新附件失败')
        }
    } catch (e) {
        console.error(e)
        ElMessage.error('更新附件失败')
    }
  } else {
    ElMessage.error(response.msg || '上传失败')
  }
}

const isImage = (filename) => {
  if (!filename) return false
  const ext = filename.split('.').pop().toLowerCase()
  return ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'].includes(ext)
}

const previewFileObj = ref(null)
const previewDialogVisible = ref(false)

const previewFile = (file) => {
  const url = file.url || (file.response?.data?.url)
  if (url) {
    previewFileObj.value = { name: file.name, url }
    previewDialogVisible.value = true
  }
}

const handleRemoveDetailAttachment = async (file) => {
  const newAttachments = parsedAttachments.value.filter(f => f !== file)
  try {
      const res = await request({
          url: `/api/project/${currentDetail.value.project_id}`,
          method: 'put',
          data: {
              project_name: currentDetail.value.project_name,
              attachments: JSON.stringify(newAttachments)
          }
      })
      if (res && res.project_id) {
          ElMessage.success('附件已移除')
          currentDetail.value.attachments = JSON.stringify(newAttachments)
      } else {
          ElMessage.error(res?.msg || '删除附件失败')
      }
  } catch (e) {
      console.error(e)
      ElMessage.error('删除附件失败')
  }
}

// 评论相关
const isCommentExpanded = ref(false)
const commentContent = ref('')
const commentEditorRef = ref(null)
const commentPage = ref(1)
const commentPageSize = ref(3)

const parsedComments = computed(() => {
  if (!currentDetail.value.comments) return []
  try {
    const comms = JSON.parse(currentDetail.value.comments)
    return Array.isArray(comms) ? comms : []
    // eslint-disable-next-line no-unused-vars
  } catch (e) {
    return []
  }
})

const paginatedComments = computed(() => {
  const start = (commentPage.value - 1) * commentPageSize.value
  const end = start + commentPageSize.value
  return parsedComments.value.slice(start, end)
})

const { expandAndScroll } = useCommentScroll()

const expandComment = () => {
  expandAndScroll(isCommentExpanded, commentEditorRef, 'project-comment-editor')
}

const cancelComment = () => {
  isCommentExpanded.value = false
  commentContent.value = ''
}

const submitComment = async () => {
  if (!commentContent.value || commentContent.value === '<p><br></p>') {
    ElMessage.warning('请输入评论内容')
    return
  }
  
  const now = new Date()
  const year = now.getFullYear()
  const month = String(now.getMonth() + 1).padStart(2, '0')
  const date = String(now.getDate()).padStart(2, '0')
  const hours = String(now.getHours()).padStart(2, '0')
  const minutes = String(now.getMinutes()).padStart(2, '0')
  const seconds = String(now.getSeconds()).padStart(2, '0')
  const localTime = `${year}-${month}-${date} ${hours}:${minutes}:${seconds}`
  
  const newComment = {
      content: commentContent.value,
      create_time: localTime,
      create_by: userStore.name || '当前用户'
  }
  
  const currentComments = [...parsedComments.value, newComment]
  
  try {
      const res = await request({
          url: `/api/project/${currentDetail.value.project_id}`,
          method: 'put',
          data: {
              project_name: currentDetail.value.project_name,
              comments: JSON.stringify(currentComments)
          }
      })
      if (res && res.project_id) {
          ElMessage.success('评论提交成功')
          currentDetail.value.comments = JSON.stringify(currentComments)
          cancelComment()
      } else {
          ElMessage.error(res?.msg || '提交评论失败')
      }
  } catch (e) {
      console.error(e)
      ElMessage.error('提交评论失败')
  }
}

const stopResize = () => {
  isResizing.value = false
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
}

const getAvatarColor = (name) => {
  if (!name) return '#409EFF'
  const colors = ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C', '#909399', '#303133']
  let hash = 0
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash)
  }
  const index = Math.abs(hash) % colors.length
  return colors[index]
}

const formatStatus = (status) => PROJECT_STATUS[status] || status
const formatProjectType = (type) => PROJECT_TYPES[type] || type
const getProjectTypeTag = (type) => PROJECT_TYPE_TAGS[type] || 'info'

const getPriorityType = (priority) => {
  const map = { high: 'danger', medium: 'warning', low: 'success', High: 'danger', Medium: 'warning', Low: 'success', Normal: 'warning' }
  return map[priority] || 'info'
}

const handleStatusChange = (status) => {
  currentDetail.value.status = status
  // 可以在这里触发更新接口，例如：emit('update', { status })
}

const toggleStar = () => {
  currentDetail.value.is_followed = !currentDetail.value.is_followed
  ElMessage.success(currentDetail.value.is_followed ? '已关注' : '已取消关注')
}

const copyLink = () => {
  const url = `${window.location.origin}/project?id=${currentDetail.value.project_id}`
  navigator.clipboard.writeText(url).then(() => {
    ElMessage.success('链接已复制到剪贴板')
  }).catch(() => {
    ElMessage.error('复制失败，请手动复制')
  })
}

</script>

<style scoped>
/* 强制穿透 el-tabs 内部样式，确保滚动生效 */
:deep(.detail-tabs) {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

:deep(.detail-tabs .el-tabs__header) {
  margin-bottom: 12px;
  flex-shrink: 0;
}

:deep(.detail-tabs .el-tabs__content) {
  flex: 1;
  overflow: hidden;
  min-height: 0;
  height: 0;
}

:deep(.detail-tabs .el-tab-pane) {
  height: 100%;
}

:deep(.requirement-drawer .el-drawer__body) {
  padding: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  height: 100%;
}

.drawer-header-custom {
  padding: 12px 40px;
  border-bottom: 1px solid #e4e7ed;
  background-color: #fff;
  overflow-y: hidden;
  min-height: 0;
  flex-shrink: 0;
  z-index: 10;
  position: sticky;
  top: 0;
}

.header-row-1 {
  display: flex;
  align-items: center;
  gap: 16px;
}

.status-dropdown-btn {
  color: #409eff;
  border-color: #409eff;
  padding: 8px 16px;
  height: 32px;
  border-radius: 16px;
}

.status-dropdown-btn:hover,
.status-dropdown-btn:focus {
  background-color: #ecf5ff;
  border-color: #66b1ff;
  color: #409eff;
}

.status-dropdown-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  min-width: 120px;
}

.current-tag {
  color: #409eff;
  font-size: 12px;
  margin-left: 12px;
}

.is-active-status {
  background-color: #ecf5ff;
  color: #409eff;
}

.header-id {
  font-size: 14px;
  color: #303133;
  font-weight: 600;
  font-family: monospace;
}

.header-row-2 {
  display: flex;
  align-items: center;
}

.header-title {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

.header-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-left: 8px;
}

.drawer-content {
  flex: 1;
  padding: 16px 40px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}

.drawer-content.mt-2 {
  min-height: 0;
}

.form-layout {
  display: flex;
  gap: 24px;
  height: 100%;
  overflow: hidden;
  min-height: 0;
}

.form-left {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-height: 0;
}

.form-right {
  width: 320px;
  min-height: 0;
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

.attributes-panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

.panel-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 16px;
  flex-shrink: 0;
}

.attr-list-container {
  flex: 1;
  overflow-y: auto;
  padding-right: 4px;
}

.attr-item {
  display: flex;
  margin-bottom: 16px;
  font-size: 13px;
  line-height: 20px;
  align-items: center;
}

.attr-label {
  width: 80px;
  color: #909399;
  flex-shrink: 0;
}

.attr-value {
  flex: 2;
  font-weight: 500;
  color: var(--el-text-color-primary);
  display: flex;
  align-items: center;
  min-height: 24px;
}

.detail-tab-scroll {
  height: 100%;
  overflow-y: auto;
  padding-right: 10px;
}

.detail-section {
  margin-bottom: 24px;
}

.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 12px;
  padding-left: 8px;
  border-left: 3px solid #409eff;
}

.detail-text {
  font-size: 14px;
  line-height: 1.6;
  color: #606266;
  padding: 0 12px;
}

.drawer-resize-handle {
  position: absolute;
  left: 0;
  top: 0;
  bottom: 0;
  width: 6px;
  cursor: ew-resize;
  z-index: 9999;
  background-color: transparent;
  transition: background-color 0.2s;
}

.drawer-resize-handle:hover,
.drawer-resize-handle:active {
  background-color: var(--el-color-primary);
  opacity: 0.5;
}

/* 附件与评论样式 */
.w-full {
  width: 100%;
}

.mb-2 { margin-bottom: 8px; }
.mb-0 { margin-bottom: 0; }
.mr-2 { margin-right: 8px; }
.mt-2 { margin-top: 8px; }
.mt-6 { margin-top: 24px; }
.flex-1 { flex: 1; }
.justify-end { justify-content: flex-end; }

.attachment-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 12px;
}
.attachment-item {
  display: flex;
  align-items: center;
  padding: 8px 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.3s;
  border: 1px solid transparent;
  max-width: 100%;
}
.attachment-item:hover {
  background-color: #eef1f6;
  border-color: #dcdfe6;
  transform: translateY(-1px);
  box-shadow: 0 2px 8px rgba(0,0,0,0.05);
}
.file-icon {
  display: flex;
  align-items: center;
  margin-right: 8px;
}
.file-info {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.file-name {
  font-size: 13px;
  color: #606266;
}
.text-primary {
  color: #409EFF;
}
.text-info {
  color: #909399;
}

.comment-placeholder {
   padding: 12px 16px;
   background-color: #f8fafc;
   border: 1px dashed #dcdfe6;
   border-radius: 6px;
   cursor: pointer;
   min-height: 48px;
   display: flex;
   align-items: center;
   transition: all 0.3s;
 }
 .comment-placeholder:hover {
   background-color: #f0f2f5;
   border-color: #409eff;
 }
 .placeholder-content {
   display: flex;
   align-items: center;
   color: #94a3b8;
   font-size: 14px;
 }
.comment-editor {
  margin-top: 10px;
}
.comment-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 10px;
}

.upload-trigger-icon {
  cursor: pointer;
  color: #409EFF;
  transition: all 0.3s;
  padding: 4px;
  border-radius: 50%;
}
.upload-trigger-icon:hover {
  background-color: #ecf5ff;
}

.attachment-item .delete-btn {
  display: none;
  cursor: pointer;
  color: #909399;
  font-size: 14px;
  margin-left: 8px;
}

.attachment-item:hover .delete-btn {
  display: block;
}

.attachment-item .delete-btn:hover {
  color: #f56c6c;
}
</style>
