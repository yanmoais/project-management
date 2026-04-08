<template>
  <el-drawer
    :model-value="modelValue"
    :with-header="false"
    :size="currentSize"
    class="common-detail-drawer"
    @update:model-value="$emit('update:modelValue', $event)"
    @close="$emit('close')"
  >
    <div
      class="drawer-resize-handle"
      @mousedown="startResize"
    />
    <div class="drawer-header-custom">
      <div class="header-row-1">
        <div class="header-status">
          <slot name="header-status" />
        </div>
        <div class="header-id">
          <slot name="header-id" />
        </div>
      </div>
      <el-divider style="margin: 8px 0;" />
      <div class="header-row-2 flex items-center">
        <slot name="header-title" />
      </div>
    </div>

    <div class="drawer-content mt-2">
      <div class="form-layout">
        <!-- 左侧：详细信息 -->
        <div class="form-left">
          <slot />
        </div>

        <!-- 右侧：基础信息 -->
        <div
          v-if="$slots['right-content']"
          class="form-right"
        >
          <div class="attributes-panel">
            <h3 class="panel-title">
              <slot name="right-title">
                基础信息
              </slot>
            </h3>
            <div class="attr-list-container">
              <slot name="right-content" />
            </div>
          </div>
        </div>
      </div>
    </div>
  </el-drawer>
</template>

<script setup>
import { ref, watch } from 'vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  defaultSize: {
    type: String,
    default: '70%'
  }
})

const emit = defineEmits(['update:modelValue', 'close'])

const currentSize = ref(props.defaultSize)
const isResizing = ref(false)

// Resize Logic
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
  currentSize.value = `${newWidth}px`
}

const stopResize = () => {
  isResizing.value = false
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
}

watch(() => props.defaultSize, (val) => {
  currentSize.value = val
})
</script>

<style scoped>
.drawer-header-custom {
  padding: 12px 24px;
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

:deep(.header-title) {
  margin: 0;
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}

:deep(.common-detail-drawer .el-drawer__body) {
  padding: 0;
  overflow: hidden;
  display: flex;
  flex-direction: column;
  height: 100%;
}

.drawer-content {
  flex: 1;
  padding: 16px 24px;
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

:deep(.attr-item) {
  display: flex;
  margin-bottom: 16px;
  font-size: 13px;
  line-height: 20px;
  align-items: center;
}

:deep(.attr-label) {
  width: 80px;
  color: #909399;
  flex-shrink: 0;
}

:deep(.attr-value) {
  flex: 2;
  font-weight: 500;
  color: #303133;
  display: flex;
  align-items: center;
  min-height: 24px;
}

:deep(.detail-tabs) {
  height: 100%;
  display: flex;
  flex-direction: column;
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
}

:deep(.detail-tab-scroll) {
  height: 100%;
  overflow-y: auto;
  padding-right: 10px;
}

:deep(.section-title) {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 12px;
  padding-left: 8px;
  border-left: 3px solid #409eff;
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
</style>
