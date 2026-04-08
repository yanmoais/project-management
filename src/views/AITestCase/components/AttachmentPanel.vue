<template>
  <div class="attachment-panel">
    <!-- 附件列表（有附件时显示） -->
    <div v-if="attachments.length > 0" class="attachment-list">
      <div
        v-for="(att, index) in attachments"
        :key="att.attachment_id || index"
        class="attachment-item"
        :class="att.source_type"
      >
        <el-icon class="attachment-icon">
          <Link v-if="att.source_type === 'url'" />
          <Document v-else />
        </el-icon>
        <span class="attachment-name" :title="att.name">{{ att.name }}</span>
        <el-tag size="small" :type="att.source_type === 'url' ? 'warning' : 'info'" effect="plain">
          {{ att.source_type === 'url' ? '链接' : '文件' }}
        </el-tag>
        <el-tag v-if="att.is_primary" size="small" type="danger" effect="dark">
          主分析
        </el-tag>
        <el-button
          v-else
          text
          size="small"
          class="primary-btn"
          @click="handleSetPrimary(index)"
        >
          设为主分析
        </el-button>
        <el-icon class="attachment-remove" @click="handleRemove(index)">
          <Close />
        </el-icon>
      </div>
    </div>

    <!-- 操作按钮区 -->
    <div class="attachment-actions">
      <!-- 添加文件 -->
      <el-tooltip content="上传本地文件（支持 .txt .md .docx .xlsx .pdf .csv 等）" placement="top">
        <el-upload
          ref="uploadRef"
          :auto-upload="false"
          :show-file-list="false"
          multiple
          accept=".txt,.md,.csv,.docx,.xlsx,.pdf,.json,.yaml,.yml,.html"
          :on-change="handleUploadChange"
        >
          <el-button
            text
            size="small"
            class="action-btn"
            :loading="uploading"
          >
            <el-icon><UploadFilled /></el-icon>
            <span>上传文件</span>
          </el-button>
        </el-upload>
      </el-tooltip>

      <!-- 添加链接 -->
      <el-popover
        ref="urlPopoverRef"
        :visible="showUrlInput"
        placement="top"
        :width="380"
        trigger="click"
      >
        <template #reference>
          <el-button
            text
            size="small"
            class="action-btn"
            @click="showUrlInput = !showUrlInput"
          >
            <el-icon><Link /></el-icon>
            <span>添加链接</span>
          </el-button>
        </template>
        <div class="url-input-popover">
          <div class="url-input-title">添加文档链接</div>
          <div class="url-input-desc">支持普通网页、飞书文档等链接</div>
          <el-input
            v-model="urlInput"
            placeholder="请输入链接地址，如 https://..."
            clearable
            :disabled="parsingUrl"
            @keydown.enter="handleAddUrl"
          >
            <template #prefix>
              <el-icon><Link /></el-icon>
            </template>
          </el-input>
          <div class="url-input-footer">
            <el-button size="small" @click="showUrlInput = false">取消</el-button>
            <el-button
              type="primary"
              size="small"
              :loading="parsingUrl"
              :disabled="!urlInput.trim()"
              @click="handleAddUrl"
            >
              {{ parsingUrl ? '解析中...' : '解析并添加' }}
            </el-button>
          </div>
        </div>
      </el-popover>

      <!-- 附件数量统计 -->
      <el-tag
        v-if="attachments.length > 0"
        size="small"
        type="success"
        effect="plain"
        class="attachment-count"
      >
        {{ attachments.length }} 个参考材料
      </el-tag>
    </div>
  </div>
</template>

<script setup>
/**
 * 附件管理面板组件
 * 功能描述：支持用户上传本地文件和添加URL链接作为 AI 分析的参考材料
 * 参数：
 *   modelValue (Array): 附件列表，每项包含 { name, text, source_type, url? }
 * 事件：
 *   update:modelValue: 附件列表变更
 */
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Document, Link, Close, UploadFilled } from '@element-plus/icons-vue'
import { uploadAttachment, parseUrl } from '@/api/AITestCase/aiGeneration'

const props = defineProps({
  modelValue: {
    type: Array,
    default: () => []
  }
})

const emit = defineEmits(['update:modelValue'])

/**
 * 附件列表（双向绑定）
 */
const attachments = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

/* 上传组件引用 */
const uploadRef = ref(null)
/* 上传加载状态 */
const uploading = ref(false)
/* URL 输入弹窗控制 */
const showUrlInput = ref(false)
/* URL 输入值 */
const urlInput = ref('')
/* URL 解析中状态 */
const parsingUrl = ref(false)

/* 上传批次定时器 */
let uploadBatchTimer = null

/**
 * 归一化附件列表，保证主分析材料唯一
 * 参数：
 *   list (Array): 原始附件列表
 * 返回：
 *   Array: 归一化后的附件列表
 */
function normalizeAttachmentList(list) {
  const normalized = (list || []).map(item => ({
    attachment_id: item.attachment_id,
    name: item.name || '',
    text: item.text || '',
    source_type: item.source_type || 'file',
    url: item.url || null,
    is_primary: !!item.is_primary
  }))

  if (normalized.length > 0 && !normalized.some(item => item.is_primary)) {
    normalized[0].is_primary = true
  }

  let primaryLocked = false
  normalized.forEach(item => {
    if (item.is_primary && !primaryLocked) {
      primaryLocked = true
      return
    }
    if (item.is_primary && primaryLocked) {
      item.is_primary = false
    }
  })

  return normalized
}

/**
 * 合并新附件到当前附件列表
 * 参数：
 *   newItems (Array): 新增附件
 */
function mergeAttachments(newItems) {
  const merged = normalizeAttachmentList([...(attachments.value || []), ...newItems])
  emit('update:modelValue', merged)
}

/**
 * 处理上传组件选择变更
 * 参数：
 *   uploadFile (Object): 当前选择文件
 *   uploadFiles (Array): 当前批次所有文件
 */
function handleUploadChange(uploadFile, uploadFiles) {
  clearTimeout(uploadBatchTimer)
  uploadBatchTimer = setTimeout(async () => {
    const files = (uploadFiles || []).map(item => item.raw).filter(Boolean)
    if (files.length === 0) {
      return
    }

    uploading.value = true
    try {
      const res = await uploadAttachment(files)
      if (res.code === 200 && res.data) {
        mergeAttachments(res.data)
        ElMessage.success(`成功解析 ${res.data.length} 个文件`)
      } else {
        ElMessage.error(res.msg || '文件解析失败')
      }
    } catch (error) {
      ElMessage.error('文件上传失败：' + (error.response?.data?.detail || error.message || '未知错误'))
    } finally {
      uploading.value = false
      uploadRef.value?.clearFiles()
    }
  }, 50)
}

/**
 * 处理添加 URL 链接
 */
async function handleAddUrl() {
  const url = urlInput.value.trim()
  if (!url) return

  if (!url.startsWith('http://') && !url.startsWith('https://')) {
    ElMessage.warning('请输入以 http:// 或 https:// 开头的有效链接')
    return
  }

  parsingUrl.value = true
  try {
    const res = await parseUrl(url)
    if (res.code === 200 && res.data) {
      mergeAttachments([res.data])
      ElMessage.success(`链接解析成功：${res.data.name}`)
      urlInput.value = ''
      showUrlInput.value = false
    } else {
      ElMessage.error(res.msg || '链接解析失败')
    }
  } catch (error) {
    ElMessage.error('链接解析失败：' + (error.response?.data?.detail || error.message || '未知错误'))
  } finally {
    parsingUrl.value = false
  }
}

/**
 * 移除指定附件
 * 参数：
 *   index (number): 附件索引
 */
function handleRemove(index) {
  const newAttachments = [...attachments.value]
  newAttachments.splice(index, 1)
  emit('update:modelValue', normalizeAttachmentList(newAttachments))
}

/**
 * 设置主分析材料
 * 参数：
 *   index (number): 附件索引
 */
function handleSetPrimary(index) {
  const newAttachments = normalizeAttachmentList(attachments.value).map((item, itemIndex) => ({
    ...item,
    is_primary: itemIndex === index
  }))
  emit('update:modelValue', newAttachments)
}
</script>

<style scoped>
.attachment-panel {
  width: 100%;
}

.attachment-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 8px 0;
  max-height: 120px;
  overflow-y: auto;
}

.attachment-item {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: 6px;
  background: var(--el-fill-color-light);
  border: 1px solid var(--el-border-color-lighter);
  font-size: 12px;
  max-width: 420px;
  transition: all 0.2s;
}

.attachment-item:hover {
  border-color: var(--el-color-primary-light-5);
  background: var(--el-color-primary-light-9);
}

.attachment-item.url {
  border-left: 3px solid var(--el-color-warning);
}

.attachment-item.file {
  border-left: 3px solid var(--el-color-primary);
}

.attachment-icon {
  flex-shrink: 0;
  color: var(--el-text-color-secondary);
  font-size: 14px;
}

.attachment-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 180px;
  color: var(--el-text-color-regular);
}

.primary-btn {
  padding: 0 4px !important;
  font-size: 12px;
}

.attachment-remove {
  flex-shrink: 0;
  cursor: pointer;
  color: var(--el-text-color-placeholder);
  font-size: 12px;
  transition: color 0.2s;
}

.attachment-remove:hover {
  color: var(--el-color-danger);
}

.attachment-actions {
  display: flex;
  align-items: center;
  gap: 4px;
}

.action-btn {
  font-size: 12px;
  color: var(--el-text-color-secondary) !important;
  padding: 4px 8px !important;
}

.action-btn:hover {
  color: var(--el-color-primary) !important;
}

.attachment-count {
  margin-left: auto;
}

.url-input-popover {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.url-input-title {
  font-weight: 600;
  font-size: 14px;
  color: var(--el-text-color-primary);
}

.url-input-desc {
  font-size: 12px;
  color: var(--el-text-color-secondary);
}

.url-input-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 4px;
}
</style>
