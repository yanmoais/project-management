<template>
  <div class="attachment-panel w-full">
    <!-- 拖拽上传区域 -->
    <el-upload
      ref="uploadRef"
      class="upload-drag-area"
      drag
      multiple
      :auto-upload="false"
      :show-file-list="false"
      accept=".txt,.md,.csv,.docx,.xlsx,.pdf,.json,.yaml,.yml,.html,.png,.jpg,.jpeg"
      :on-change="handleUploadChange"
    >
      <div class="el-upload__text flex flex-col items-center justify-center py-6">
        <div class="w-10 h-10 rounded-full mb-3 flex items-center justify-center bg-white border border-slate-200 text-slate-400 shadow-sm transition-colors group-hover:bg-blue-50 group-hover:text-blue-500 group-hover:border-blue-100">
          <el-icon :size="20">
            <UploadFilled />
          </el-icon>
        </div>
        <h4 class="text-[14px] font-medium text-slate-700 mb-1">
          拖拽 PRD、原型图或设计规范至此处
        </h4>
        <p class="text-[12px] text-slate-400">
          支持 PDF, Word, Markdown, PNG, JPG (最大 50MB)
        </p>
      </div>
    </el-upload>

    <!-- 附件列表（有附件时显示） -->
    <div
      v-if="attachments.length > 0"
      class="grid grid-cols-2 gap-3 mt-4"
    >
      <div
        v-for="(att, index) in attachments"
        :key="att.attachment_id || index"
        class="flex items-center gap-3 p-2.5 rounded-xl bg-white border border-slate-200 shadow-sm group hover:border-blue-300 transition-colors relative"
      >
        <div class="w-8 h-8 rounded-lg bg-slate-50 flex items-center justify-center text-slate-500 shrink-0 border border-slate-100">
          <el-icon :class="att.source_type === 'image' ? 'text-emerald-500' : 'text-blue-500'">
            <Document />
          </el-icon>
        </div>
        <div class="flex-1 min-w-0 flex flex-col justify-center">
          <p
            class="text-[13px] font-medium text-slate-700 truncate"
            :title="att.name"
          >
            {{ att.name }}
          </p>
          <div class="flex items-center gap-2 mt-0.5">
            <span
              v-if="att.is_primary"
              class="text-[10px] bg-rose-50 text-rose-500 px-1.5 rounded font-medium border border-rose-100"
            >主分析</span>
            <span
              v-else
              class="text-[10px] text-slate-400 hover:text-blue-500 cursor-pointer transition-colors"
              @click="handleSetPrimary(index)"
            >设为主分析</span>
          </div>
        </div>
        <button
          class="w-6 h-6 rounded-full flex items-center justify-center text-slate-400 hover:bg-slate-100 hover:text-red-500 transition-all opacity-0 group-hover:opacity-100 absolute right-2"
          @click="handleRemove(index)"
        >
          <el-icon><Close /></el-icon>
        </button>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 附件管理面板组件
 * 功能描述：支持用户上传本地文件作为 AI 分析的参考材料
 * 参数：
 *   modelValue (Array): 附件列表，每项包含 { name, text, source_type, url? }
 * 事件：
 *   update:modelValue: 附件列表变更
 */
import { ref, computed } from 'vue'
import { ElMessage } from 'element-plus'
import { Document, Close, UploadFilled } from '@element-plus/icons-vue'
import { uploadAttachment } from '@/api/AITestCase/aiGeneration'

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
.upload-drag-area :deep(.el-upload-dragger) {
  padding: 0;
  background-color: rgb(248 250 252 / 0.5); /* bg-slate-50/50 */
  border: 2px dashed #e2e8f0; /* border-slate-200 */
  border-radius: 0.75rem; /* rounded-xl */
  transition: all 0.2s;
}
.upload-drag-area :deep(.el-upload-dragger:hover) {
  border-color: #60a5fa; /* border-blue-400 */
  background-color: rgb(239 246 255 / 0.3); /* bg-blue-50/30 */
}
.upload-drag-area :deep(.el-upload-dragger.is-dragover) {
  border-color: #3b82f6; /* border-blue-500 */
  background-color: rgb(239 246 255 / 0.5); /* bg-blue-50/50 */
  transform: scale(1.01);
  box-shadow: 0 1px 2px 0 rgb(0 0 0 / 0.05); /* shadow-sm */
}
</style>
