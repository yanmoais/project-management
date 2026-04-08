<template>
  <div class="coze-node">
    <div class="coze-node-header group-header">
      <div class="header-left">
        <div class="role-badge">
          角色
        </div>
        <span class="node-title">{{ data.label }}</span>
      </div>
      <div class="header-right">
        <el-icon class="more-icon">
          <MoreFilled />
        </el-icon>
      </div>
    </div>
    <div class="coze-node-body">
      <!-- 动态渲染实际分支子节点 -->
      <template v-if="branchChildren.length > 0">
        <div
          v-for="(child, idx) in branchChildren"
          :key="child.id"
          class="condition-row"
        >
          <span class="label">角色{{ idx + 1 }}</span>
          <div class="condition-box">
            {{ child.data?.label || child.data?.node_key || '分支' }}
          </div>
          <Handle
            :id="`branch-source-${idx}`"
            type="source"
            :position="Position.Right"
            class="inline-handle"
            style="top: auto; right: -21px;"
          />
        </div>
      </template>
      <!-- 无分支子节点时显示提示 -->
      <div
        v-else
        class="empty-hint"
      >
        <span class="hint-text">请在右侧面板点击"添加角色分支"</span>
      </div>
    </div>

    <!-- 左侧目标连接点 -->
    <Handle
      type="target"
      :position="Position.Left"
      style="top: 50%;"
    />
    <!-- 回退边专用底部连接点 -->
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
    <!-- 触发边专用顶部连接点 -->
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
import { computed } from 'vue'
import { Handle, Position } from '@vue-flow/core'
import { MoreFilled } from '@element-plus/icons-vue'

const props = defineProps({
  /** 节点数据 */
  data: {
    type: Object,
    required: true
  },
  /** 当前节点 Vue Flow ID */
  nodeId: {
    type: String,
    default: ''
  },
  /** 所有节点列表（用于查找子分支） */
  allNodes: {
    type: Array,
    default: () => []
  }
})

/**
 * 获取当前分支组的子分支节点列表
 * 参数：无
 * 返回：Array - 子分支节点数组
 */
/**
 * 计算当前分支组的子分支列表（按 sort_order 排序，与 useWorkflowEditor 中 _buildBranchChildIndex 保持一致）
 * 返回：Array - 排序后的子分支节点列表
 */
const branchChildren = computed(() => {
  if (!props.nodeId || !props.allNodes.length) return []
  return props.allNodes
    .filter(n => n.data?.parent_group_id === props.nodeId)
    .sort((a, b) => (a.data?.sort_order || 0) - (b.data?.sort_order || 0))
})
</script>

<style scoped>
.coze-node {
  width: 210px;
  background: #fff;
  border-radius: 8px;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.06);
  border: 1px solid #e4e7ed;
  overflow: visible;
  transition: box-shadow 0.2s, border-color 0.2s;
  position: relative;
}
.coze-node:hover {
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.1);
}
.vue-flow__node.selected .coze-node {
  border-color: #00b365;
  box-shadow: 0 0 0 1px #00b365, 0 4px 12px rgba(0, 0, 0, 0.08);
}

.coze-node-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 12px;
  background: #f8f9fa;
  border-bottom: 1px solid #eef0f4;
  border-radius: 8px 8px 0 0;
}
.group-header {
  background: #e6f7ef; /* Light green tint */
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
.role-badge {
  background: #00b365;
  color: #fff;
  font-size: 12px;
  font-weight: bold;
  padding: 2px 6px;
  border-radius: 4px;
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
.condition-row {
  display: flex;
  align-items: center;
  gap: 8px;
  position: relative;
}
.label {
  font-size: 12px;
  color: #8f959e;
  min-width: 24px;
}
.condition-box {
  flex: 1;
  font-size: 11px;
  color: #1f2329;
  background: #fff;
  border: 1px solid #eef0f4;
  padding: 4px 8px;
  border-radius: 4px;
}

:deep(.vue-flow__handle) {
  width: 10px;
  height: 10px;
  background: #fff;
  border: 2px solid #00b365;
  border-radius: 50%;
}
:deep(.vue-flow__handle:hover) {
  background: #00b365;
}
/* 回退边/触发边绕行用隐藏连接点 */
:deep(.bypass-handle) {
  opacity: 0 !important;
  width: 6px !important;
  height: 6px !important;
  pointer-events: none !important;
}
:deep(.inline-handle) {
  position: absolute;
  transform: translateY(-50%);
}
.empty-hint {
  text-align: center;
  padding: 8px 0;
}
.hint-text {
  font-size: 12px;
  color: #c0c4cc;
}
</style>