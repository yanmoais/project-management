<template>
  <el-dialog
    v-model="innerVisible"
    :title="title"
    width="800px"
    :close-on-click-modal="false"
  >
    <div class="settings-container">
      <div class="fields-selection">
        <div
          v-for="category in categoriesWithLabels"
          :key="category.name"
          class="field-category"
        >
          <h4 class="category-title">
            {{ category.name }}
          </h4>
          <el-checkbox-group v-model="tempSelected">
            <el-row>
              <el-col
                v-for="field in category.items"
                :key="field.key"
                :span="8"
                class="field-item"
              >
                <el-checkbox
                  :label="field.key"
                  :value="field.key"
                  :disabled="field.disabled"
                >
                  {{ field.label || field.key }}
                </el-checkbox>
              </el-col>
            </el-row>
          </el-checkbox-group>
        </div>
      </div>
      <div class="selected-preview">
        <div class="preview-header">
          当前选定的字段
        </div>
        <div class="selected-list">
          <div
            v-for="(fieldKey, index) in tempSelected"
            :key="fieldKey"
            class="selected-item"
            draggable="true"
            @dragstart="dragStart(index)"
            @dragover.prevent
            @drop="drop(index)"
          >
            <el-icon
              class="drag-handle"
              style="cursor: grab;"
            >
              <Grid />
            </el-icon>
            <span>{{ getFieldLabel(fieldKey) }}</span>
            <el-icon
              v-if="!isDisabled(fieldKey)"
              class="remove-icon"
              @click="removeField(fieldKey)"
            >
              <Close />
            </el-icon>
          </div>
        </div>
      </div>
    </div>
    <template #footer>
      <span class="dialog-footer">
        <el-button @click="handleCancel">取消</el-button>
        <el-button
          type="primary"
          @click="handleSave"
        >保存</el-button>
      </span>
    </template>
  </el-dialog>
</template>

<script setup>
import { ref, watch, computed } from 'vue'
import { Grid, Close } from '@element-plus/icons-vue'
import { useRoute } from 'vue-router'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  categories: { type: Array, default: () => [] },
  defaultSelected: { type: Array, default: () => [] },
  fieldLabels: { type: Object, default: () => ({}) },
  storageKey: { type: String, default: '' },
  title: { type: String, default: '设置显示字段' }
})

const emits = defineEmits(['update:modelValue', 'save'])

const innerVisible = computed({
  get: () => props.modelValue,
  set: (val) => emits('update:modelValue', val)
})
const tempSelected = ref([])
const dragStartIndex = ref(null)

const categoriesWithLabels = computed(() => {
  return (props.categories || []).map(c => ({
    ...c,
    items: (c.items || []).map(it => ({
      ...it,
      label: it.label || props.fieldLabels[it.key] || it.key
    }))
  }))
})

const disabledSet = computed(() => {
  const s = new Set()
  ;(props.categories || []).forEach(c => {
    ;(c.items || []).forEach(it => {
      if (it.disabled) s.add(it.key)
    })
  })
  return s
})

const buildStorageKey = () => {
  let base = props.storageKey
  if (!base || base.length === 0) {
    const route = useRoute()
    base = `FIELD_SETTINGS:${route.path}`
  } else {
    base = `FIELD_SETTINGS:${props.storageKey}`
  }
  try {
    const u = JSON.parse(localStorage.getItem('user') || '{}')
    const uid = u?.username || u?.name || 'anonymous'
    return `${base}:${uid}`
  } catch (e) {
    return `${base}:anonymous`
  }
}

const loadFromStorage = () => {
  const key = buildStorageKey()
  const saved = localStorage.getItem(key)
  if (saved) {
    try {
      const arr = JSON.parse(saved)
      return Array.isArray(arr) ? arr : props.defaultSelected
    } catch (e) {
      return props.defaultSelected
    }
  }
  return props.defaultSelected
}

const saveToStorage = (arr) => {
  const key = buildStorageKey()
  localStorage.setItem(key, JSON.stringify(arr))
}

const isDisabled = (k) => disabledSet.value.has(k)
const getFieldLabel = (k) => {
  const all = categoriesWithLabels.value.flatMap(c => c.items || [])
  const f = all.find(i => i.key === k)
  return f?.label || props.fieldLabels[k] || k
}

const dragStart = (i) => {
  dragStartIndex.value = i
}
const drop = (i) => {
  if (dragStartIndex.value !== null && dragStartIndex.value !== i) {
    const item = tempSelected.value[dragStartIndex.value]
    tempSelected.value.splice(dragStartIndex.value, 1)
    tempSelected.value.splice(i, 0, item)
  }
  dragStartIndex.value = null
}

const removeField = (k) => {
  if (isDisabled(k)) return
  tempSelected.value = tempSelected.value.filter(x => x !== k)
}

const handleSave = () => {
  const arr = [...tempSelected.value]
  saveToStorage(arr)
  emits('save', arr)
  innerVisible.value = false
}

const handleCancel = () => {
  innerVisible.value = false
}

watch(() => props.modelValue, (v) => {
  if (v) {
    tempSelected.value = loadFromStorage()
  }
})
</script>

<style scoped>
.settings-container {
  display: flex;
  gap: 16px;
}
.fields-selection {
  flex: 1;
  max-height: 420px;
  overflow: auto;
  padding-right: 8px;
  border-right: 1px solid #ebeef5;
}
.field-category {
  margin-bottom: 16px;
}
.category-title {
  font-size: 14px;
  font-weight: 600;
  color: #606266;
  margin-bottom: 8px;
}
.field-item {
  padding: 6px 0;
}
.selected-preview {
  width: 280px;
  display: flex;
  flex-direction: column;
}
.preview-header {
  font-size: 13px;
  color: #909399;
  margin-bottom: 8px;
}
.selected-list {
  border: 1px dashed #dcdfe6;
  border-radius: 6px;
  padding: 8px;
  min-height: 320px;
}
.selected-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 8px;
  margin-bottom: 8px;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  background: #fff;
}
.drag-handle {
  color: #909399;
}
.remove-icon {
  cursor: pointer;
  color: #f56c6c;
}
</style>
