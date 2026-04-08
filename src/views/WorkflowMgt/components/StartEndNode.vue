<template>
  <div class="coze-node">
    <div class="coze-node-header start-end-header">
      <div class="header-left">
        <el-icon class="node-icon">
          <CaretRight />
        </el-icon>
        <span class="node-title">{{ data.label }}</span>
      </div>
    </div>
    <div class="coze-node-body">
      <div
        v-if="data.node_type === 'start'"
        class="body-row"
      >
        <span class="label">节点标识</span>
        <span class="value">start</span>
      </div>
      <div
        v-if="data.node_type === 'end'"
        class="body-row"
      >
        <span class="label">节点标识</span>
        <span class="value">end</span>
      </div>
    </div>

    <!-- 标准连接点 -->
    <Handle
      v-if="data.node_type === 'start'"
      type="source"
      :position="Position.Right"
    />
    <!-- 起始节点可接受回退边的底部连接点（隐藏） -->
    <Handle
      v-if="data.node_type === 'start'"
      id="target-bottom"
      type="target"
      :position="Position.Bottom"
      class="bypass-handle"
    />
    <Handle
      v-if="data.node_type === 'end'"
      type="target"
      :position="Position.Left"
    />
  </div>
</template>

<script setup>
import { Handle, Position } from '@vue-flow/core'
import { CaretRight } from '@element-plus/icons-vue'

defineProps({
  data: {
    type: Object,
    required: true
  }
})
</script>

<style scoped>
.coze-node {
  width: 160px;
  background: #fff;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  border: 1px solid #e4e7ed;
  overflow: hidden;
  transition: box-shadow 0.2s, border-color 0.2s;
}
.coze-node:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}

/* 回退边绕行用隐藏连接点 */
:deep(.bypass-handle) {
  opacity: 0 !important;
  width: 6px !important;
  height: 6px !important;
  pointer-events: none !important;
}
.vue-flow__node.selected .coze-node {
  border-color: #5b5bce;
  box-shadow: 0 0 0 1px #5b5bce, 0 4px 12px rgba(0, 0, 0, 0.08);
}

.coze-node-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: #f8f9fa;
  border-bottom: 1px solid #eef0f4;
}
.start-end-header {
  background: #eef0fa; /* Light purple tint */
}
.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}
.node-icon {
  color: #5b5bce;
  font-size: 16px;
}
.node-title {
  font-size: 14px;
  font-weight: 600;
  color: #1f2329;
}

.coze-node-body {
  padding: 8px 12px;
}
.body-row {
  display: flex;
  align-items: center;
  gap: 12px;
}
.label {
  font-size: 12px;
  color: #8f959e;
}
.value {
  font-size: 12px;
  color: #1f2329;
  background: #f4f5f7;
  padding: 2px 8px;
  border-radius: 4px;
}

:deep(.vue-flow__handle) {
  width: 10px;
  height: 10px;
  background: #fff;
  border: 2px solid #5b5bce;
  border-radius: 50%;
}
:deep(.vue-flow__handle:hover) {
  background: #5b5bce;
}
</style>