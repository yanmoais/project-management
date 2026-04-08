<template>
  <!-- 视图切换公共组件：列表视图、分组视图、卡片视图 -->
  <div class="view-switcher">
    <!-- 列表视图按钮（含分组视图悬停下拉） -->
    <el-dropdown
      trigger="hover"
      @command="handleDropdownCommand"
    >
      <el-radio-button
        :value="isListOrGroup ? modelValue : 'list'"
        :class="{ 'is-active-radio': isListOrGroup }"
        @click="handleListClick"
      >
        <el-icon><List /></el-icon>
        {{ modelValue === 'group' ? '分组视图' : '列表视图' }}
        <el-icon
          class="dropdown-arrow"
          :size="12"
        >
          <ArrowDown />
        </el-icon>
      </el-radio-button>
      <template #dropdown>
        <el-dropdown-menu>
          <el-dropdown-item
            command="list"
            :class="{ 'is-active-item': modelValue === 'list' }"
          >
            <el-icon><List /></el-icon>
            列表视图
          </el-dropdown-item>
          <el-dropdown-item
            command="group"
            :class="{ 'is-active-item': modelValue === 'group' }"
          >
            <el-icon><Grid /></el-icon>
            分组视图
          </el-dropdown-item>
        </el-dropdown-menu>
      </template>
    </el-dropdown>

    <!-- 卡片视图按钮 -->
    <el-radio-button
      value="card"
      :class="{ 'is-active-radio': modelValue === 'card' }"
      @click="handleCardClick"
    >
      <el-icon><Postcard /></el-icon>
      卡片视图
    </el-radio-button>
  </div>
</template>

<script setup>
/**
 * 视图切换公共组件
 * 功能：在列表视图、分组视图、卡片视图之间切换
 * 参数：
 *   modelValue (String): 当前视图模式，'list' | 'group' | 'card'
 * 事件：
 *   update:modelValue: 视图模式变更时触发
 */
import { computed } from 'vue'
import { List, Grid, Postcard, ArrowDown } from '@element-plus/icons-vue'

const props = defineProps({
  /** 当前视图模式 */
  modelValue: {
    type: String,
    default: 'list',
    validator: (val) => ['list', 'group', 'card'].includes(val)
  }
})

const emit = defineEmits(['update:modelValue'])

/**
 * 判断当前是否为列表类视图（列表 / 分组）
 * 返回：Boolean
 */
const isListOrGroup = computed(() => ['list', 'group'].includes(props.modelValue))

/**
 * 处理下拉菜单命令：切换到对应视图
 * 参数：command (String) - 目标视图模式
 */
const handleDropdownCommand = (command) => {
  emit('update:modelValue', command)
}

/**
 * 点击列表按钮：如果当前不是列表类视图，切换到列表
 */
const handleListClick = () => {
  if (!isListOrGroup.value) {
    emit('update:modelValue', 'list')
  }
}

/**
 * 点击卡片按钮：切换到卡片视图
 */
const handleCardClick = () => {
  emit('update:modelValue', 'card')
}
</script>

<style scoped>
.view-switcher {
  display: inline-flex;
  align-items: center;
  border: 1px solid #dcdfe6;
  border-radius: 4px;
  overflow: hidden;
}

.view-switcher :deep(.el-radio-button) {
  --el-border-color: transparent;
}

.view-switcher :deep(.el-radio-button__inner) {
  border: none;
  border-radius: 0;
  padding: 8px 14px;
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  color: #606266;
  background-color: #fff;
  cursor: pointer;
  transition: all 0.2s;
}

.view-switcher :deep(.el-radio-button__inner:hover) {
  color: #409eff;
  background-color: #ecf5ff;
}

.view-switcher :deep(.is-active-radio .el-radio-button__inner),
.view-switcher :deep(.is-active-radio .el-radio-button__original-radio:checked + .el-radio-button__inner) {
  color: #409eff;
  background-color: #ecf5ff;
  font-weight: 500;
}

.dropdown-arrow {
  margin-left: 2px;
}

/* 分隔线 */
.view-switcher :deep(.el-radio-button + .el-radio-button) {
  border-left: 1px solid #dcdfe6;
}

/* 下拉菜单激活项样式 */
:deep(.is-active-item) {
  color: #409eff;
  background-color: #ecf5ff;
}
</style>
