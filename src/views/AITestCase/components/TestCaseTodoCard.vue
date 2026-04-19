<template>
  <el-card class="test-case-todo-card">
    <div
      v-for="(c, index) in cases"
      :key="c.id || index"
      class="todo-item"
    >
      <div class="todo-left">
        <el-checkbox
          v-model="c.selected"
          @change="emitUpdate"
        />
        <el-tag
          size="small"
          type="success"
          class="todo-cat"
        >
          {{ c.case_type || '功能' }}
        </el-tag>
        <span
          class="todo-name"
          @click="$emit('edit', index)"
        >
          {{ c.case_name }}
        </span>
        <el-tag
          v-if="c.priority"
          size="small"
          effect="plain"
          :type="c.priority === 'P0' ? 'danger' : 'info'"
        >
          {{ c.priority }}
        </el-tag>
      </div>

      <div
        v-if="c.pre_condition"
        class="todo-sub"
      >
        前置：{{ c.pre_condition }}
      </div>
    </div>

    <!-- 底部工具栏 -->
    <div class="todo-footer">
      <el-button
        link
        type="primary"
        size="small"
        @click="$emit('add')"
      >
        + 手动添加测试用例
      </el-button>
      <div class="todo-actions">
        <el-button
          link
          size="small"
          @click="handleSelectAll"
        >
          全选
        </el-button>
        <el-button
          size="small"
          type="primary"
          :loading="loading"
          @click="$emit('save')"
        >
          <el-icon style="margin-right: 4px;">
            <FolderAdd />
          </el-icon> 入库保存
        </el-button>
        <el-button
          size="small"
          @click="$emit('export')"
        >
          <el-icon style="margin-right: 4px;">
            <Download />
          </el-icon> 导出
        </el-button>
      </div>
    </div>
  </el-card>
</template>

<script setup>
/**
 * 测试用例 TODO 列表卡片组件
 * 功能描述：在对话区渲染测试用例并提供 CRUD，底部有入库和导出
 */
import { FolderAdd, Download } from '@element-plus/icons-vue'

const props = defineProps({
  cases: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:cases', 'edit', 'add', 'save', 'export'])

/**
 * 触发更新
 */
function emitUpdate() {
  emit('update:cases', props.cases)
}

/**
 * 处理全选/取消全选
 */
function handleSelectAll() {
  const allSelected = props.cases.every(c => c.selected)
  const newVal = !allSelected
  const newCases = props.cases.map(c => ({ ...c, selected: newVal }))
  emit('update:cases', newCases)
}
</script>

<style scoped>
.test-case-todo-card {
  --el-card-padding: 12px;
  background: var(--hermes-card-bg, #ffffff);
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-radius: 8px;
  margin-top: 12px;
}

.todo-item {
  display: flex;
  flex-direction: column;
  padding: 8px 0;
  border-bottom: 1px dashed var(--hermes-border, #eee);
  gap: 4px;
}

.todo-item:last-of-type {
  border-bottom: none;
}

.todo-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.todo-name {
  font-size: 14px;
  color: var(--hermes-text, #3d3929);
  cursor: pointer;
  flex: 1;
}

.todo-name:hover {
  color: var(--el-color-primary);
  text-decoration: underline;
}

.todo-sub {
  font-size: 12px;
  color: #909399;
  padding-left: 28px;
}

.todo-footer {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid var(--hermes-border, #e8e0d4);
}

.todo-actions {
  display: flex;
  gap: 12px;
}
</style>
