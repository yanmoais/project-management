<template>
  <el-card class="test-point-todo-card">
    <div
      v-for="(point, index) in testPoints"
      :key="point.id || index"
      class="todo-item"
      :class="{
        'is-confirmed': point.is_confirmed === 1,
        'is-removed': point.is_confirmed === 2
      }"
    >
      <div class="todo-left">
        <el-checkbox
          v-model="point.is_confirmed"
          :true-value="1"
          :false-value="0"
          :disabled="point.is_confirmed === 2"
          @change="handleConfirmChange"
        />
        <el-tag
          size="small"
          type="info"
          class="todo-cat"
        >
          {{ point.category || '分类' }}
        </el-tag>
        <span
          class="todo-name"
          @click="$emit('edit', index)"
        >
          {{ point.name }}
        </span>
        <el-tag
          v-if="point.priority"
          size="small"
          effect="plain"
          :type="point.priority === 'P0' ? 'danger' : 'info'"
        >
          {{ point.priority }}
        </el-tag>
      </div>

      <div
        v-if="point.description"
        class="todo-sub"
      >
        来源：{{ point.source || '暂无来源' }}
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
        + 手动添加测试点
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
          @click="$emit('confirm')"
        >
          确认选中
        </el-button>
      </div>
    </div>
  </el-card>
</template>

<script setup>
/**
 * 测试点 TODO 列表卡片组件
 * 功能描述：在对话区作为 TODO 列表渲染测试点并支持快速管理
 */
// import { computed } from 'vue'

const props = defineProps({
  testPoints: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:test-points', 'confirm', 'edit', 'add'])

/**
 * 处理全选/取消全选
 */
function handleSelectAll() {
  const allSelected = props.testPoints.every(p => p.is_confirmed === 1)
  const newVal = allSelected ? 0 : 1
  const newPoints = props.testPoints.map(p => {
    if (p.is_confirmed !== 2) {
      return { ...p, is_confirmed: newVal }
    }
    return p
  })
  emit('update:test-points', newPoints)
}

/**
 * 监听勾选状态变化
 */
function handleConfirmChange() {
  emit('update:test-points', props.testPoints)
}
</script>

<style scoped>
.test-point-todo-card {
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

.is-removed .todo-name {
  text-decoration: line-through;
  color: #909399;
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
