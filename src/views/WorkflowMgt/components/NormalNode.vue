<template>
  <div class="coze-node">
    <div class="coze-node-header normal-header">
      <div class="header-left">
        <el-icon class="node-icon">
          <Document />
        </el-icon>
        <span class="node-title">{{ data.label }}</span>
      </div>
      <div class="header-right">
        <el-icon class="more-icon">
          <MoreFilled />
        </el-icon>
      </div>
    </div>
    <div class="coze-node-body">
      <div class="body-row">
        <span class="label">节点标识</span>
        <span class="value">{{ data.node_key || '无' }}</span>
      </div>
      
      <div
        v-if="data.roles && data.roles.length > 0"
        class="roles-section"
      >
        <span class="label">绑定角色:</span>
        <div class="role-tags">
          <span
            v-for="(role, idx) in data.roles.slice(0, 2)"
            :key="idx"
            class="role-tag"
          >
            {{ role.role_name || role.role_key }}
          </span>
          <span
            v-if="data.roles.length > 2"
            class="role-tag more"
          >
            +{{ data.roles.length - 2 }}
          </span>
        </div>
      </div>
    </div>

    <!-- 标准连接点 -->
    <Handle
      type="target"
      :position="Position.Left"
    />
    <Handle
      type="source"
      :position="Position.Right"
    />
    <!-- 回退边专用底部连接点（隐藏，回退边从节点下方绕行避免穿越中间节点） -->
    <Handle
      id="source-bottom"
      type="source"
      :position="Position.Bottom"
      class="bypass-handle"
    />
    <Handle
      id="target-bottom"
      type="target"
      :position="Position.Bottom"
      class="bypass-handle"
    />
    <!-- 触发边专用顶部连接点（隐藏，触发边从节点上方绕行，避免与正常边和回退边重叠） -->
    <Handle
      id="source-top"
      type="source"
      :position="Position.Top"
      class="bypass-handle"
    />
    <Handle
      id="target-top"
      type="target"
      :position="Position.Top"
      class="bypass-handle"
    />
  </div>
</template>

<script setup>
import { Handle, Position } from '@vue-flow/core'
import { Document, MoreFilled } from '@element-plus/icons-vue'

defineProps({
  data: {
    type: Object,
    required: true
  }
})
</script>

<style scoped>
.coze-node {
  width: 200px;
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
  border-color: #245bda;
  box-shadow: 0 0 0 1px #245bda, 0 4px 12px rgba(0, 0, 0, 0.08);
}

.coze-node-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: #f8f9fa;
  border-bottom: 1px solid #eef0f4;
}
.normal-header {
  background: #eef3fc; /* Light blue tint */
}
.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}
.header-right {
  display: flex;
  align-items: center;
}
.node-icon {
  color: #245bda;
  font-size: 16px;
}
.more-icon {
  color: #8f959e;
  cursor: pointer;
}
.node-title {
  font-size: 14px;
  font-weight: 600;
  color: #1f2329;
}

.coze-node-body {
  padding: 8px 12px;
  display: flex;
  flex-direction: column;
  gap: 6px;
}
.body-row {
  display: flex;
  align-items: center;
  gap: 12px;
}
.roles-section {
  display: flex;
  flex-direction: column;
  gap: 8px;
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

.role-tags {
  display: flex;
  gap: 6px;
  flex-wrap: wrap;
}
.role-tag {
  font-size: 11px;
  color: #245bda;
  background: #eef3fc;
  padding: 2px 6px;
  border-radius: 4px;
  border: 1px solid rgba(36, 91, 218, 0.2);
}
.role-tag.more {
  color: #8f959e;
  background: #f4f5f7;
  border-color: #eef0f4;
}

:deep(.vue-flow__handle) {
  width: 10px;
  height: 10px;
  background: #fff;
  border: 2px solid #245bda;
  border-radius: 50%;
}
:deep(.vue-flow__handle:hover) {
  background: #245bda;
}
</style>