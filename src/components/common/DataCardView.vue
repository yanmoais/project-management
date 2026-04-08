<template>
  <!-- 数据卡片视图公共组件 -->
  <div class="data-card-view">
    <div
      v-if="data.length === 0"
      class="empty-state"
    >
      <el-empty description="暂无数据" />
    </div>
    <div
      v-else
      class="card-grid"
    >
      <div
        v-for="item in data"
        :key="getItemKey(item)"
        class="card-item"
        @click="$emit('item-click', item)"
      >
        <!-- 卡片头部：标题 + 类型标签 -->
        <div class="card-header">
          <div class="card-title-row">
            <el-tag
              v-if="getFieldValue(item, 'type')"
              :type="getTypeTagType(getFieldValue(item, 'type'))"
              size="small"
              effect="light"
              class="type-tag"
            >
              {{ getFieldDisplay(item, 'type') }}
            </el-tag>
            <span
              class="card-title"
              :title="getFieldDisplay(item, titleField)"
            >
              {{ getFieldDisplay(item, titleField) }}
            </span>
          </div>
          <span class="card-id">{{ getFieldDisplay(item, idField) }}</span>
        </div>

        <!-- 卡片主体：重点展示字段 -->
        <div class="card-body">
          <div
            v-for="field in displayFields"
            :key="field.key"
            class="card-field"
          >
            <span class="field-label">{{ field.label }}</span>
            <span class="field-value">
              <!-- 优先级特殊渲染 -->
              <el-tag
                v-if="field.key === 'priority' || field.type === 'priority'"
                :type="getPriorityTagType(getFieldValue(item, field.key))"
                size="small"
                effect="dark"
              >
                {{ getFieldDisplay(item, field.key) }}
              </el-tag>
              <!-- 状态特殊渲染 -->
              <el-tag
                v-else-if="field.key === 'status' || field.type === 'status'"
                :type="getStatusTagType(getFieldValue(item, field.key))"
                size="small"
                effect="plain"
              >
                {{ getFieldDisplay(item, field.key) }}
              </el-tag>
              <!-- 头像人员渲染 -->
              <div
                v-else-if="field.type === 'user'"
                class="user-cell"
              >
                <el-avatar
                  :size="22"
                  :style="{ backgroundColor: getAvatarBg(getFieldDisplay(item, field.key)) }"
                >
                  {{ (getFieldDisplay(item, field.key) || '-').charAt(0).toUpperCase() }}
                </el-avatar>
                <span>{{ getFieldDisplay(item, field.key) }}</span>
              </div>
              <!-- 默认文本渲染 -->
              <span v-else>{{ getFieldDisplay(item, field.key) || '-' }}</span>
            </span>
          </div>
        </div>

        <!-- 卡片底部：进度条（如有） -->
        <div
          v-if="showProgress && getFieldValue(item, 'progress') !== undefined"
          class="card-footer"
        >
          <el-progress
            :percentage="Number(getFieldValue(item, 'progress')) || 0"
            :stroke-width="4"
            :show-text="true"
            :status="Number(getFieldValue(item, 'progress')) >= 100 ? 'success' : ''"
          />
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 数据卡片视图公共组件
 * 功能：以卡片形式展示列表数据，支持自定义展示字段和格式化
 * 参数：
 *   data (Array): 数据列表
 *   titleField (String): 标题字段 key
 *   idField (String): ID 字段 key
 *   displayFields (Array): 卡片中展示的字段配置列表
 *   fieldFormatters (Object): 字段值格式化函数映射
 *   typeTagMap (Object): type 字段 → ElTag type 映射
 *   priorityTagMap (Object): priority 字段 → ElTag type 映射
 *   statusTagMap (Object): status 字段 → ElTag type 映射
 *   showProgress (Boolean): 是否展示进度条
 * 事件：
 *   item-click: 点击卡片时触发
 */

const props = defineProps({
  /** 数据列表 */
  data: {
    type: Array,
    default: () => []
  },
  /** 标题字段标识 */
  titleField: {
    type: String,
    default: 'title'
  },
  /** ID 字段标识 */
  idField: {
    type: String,
    default: 'id'
  },
  /**
   * 展示字段配置列表
   * 结构：[{ key: 'assignee_id', label: '负责人', type: 'user', formatter: fn }]
   * type 可选：'user' | 'priority' | 'status' | 'text'（默认）
   */
  displayFields: {
    type: Array,
    default: () => []
  },
  /**
   * 字段格式化函数映射：{ fieldKey: (value, row) => displayString }
   */
  fieldFormatters: {
    type: Object,
    default: () => ({})
  },
  /** type 字段值 → el-tag type 映射 */
  typeTagMap: {
    type: Object,
    default: () => ({})
  },
  /** priority 字段值 → el-tag type 映射 */
  priorityTagMap: {
    type: Object,
    default: () => ({ high: 'danger', medium: 'warning', low: 'success' })
  },
  /** status 字段值 → el-tag type 映射 */
  statusTagMap: {
    type: Object,
    default: () => ({})
  },
  /** 是否展示进度条 */
  showProgress: {
    type: Boolean,
    default: false
  },
  /** 主键字段，默认取 idField */
  rowKey: {
    type: String,
    default: ''
  }
})

defineEmits(['item-click'])

/**
 * 获取卡片唯一键
 * 参数：item (Object) - 数据项
 * 返回：string | number
 */
const getItemKey = (item) => {
  const key = props.rowKey || props.idField
  return item[key] || Math.random()
}

/**
 * 获取字段原始值
 * 参数：
 *   item (Object) - 数据项
 *   fieldKey (String) - 字段标识
 * 返回：any
 */
const getFieldValue = (item, fieldKey) => {
  return item[fieldKey]
}

/**
 * 获取字段展示值（经过格式化处理）
 * 参数：
 *   item (Object) - 数据项
 *   fieldKey (String) - 字段标识
 * 返回：String
 */
const getFieldDisplay = (item, fieldKey) => {
  const val = item[fieldKey]
  // 优先使用 displayFields 中该字段自带的 formatter
  const fieldConfig = props.displayFields.find(f => f.key === fieldKey)
  if (fieldConfig && typeof fieldConfig.formatter === 'function') {
    return fieldConfig.formatter(val, item)
  }
  // 其次使用全局 fieldFormatters
  if (props.fieldFormatters[fieldKey]) {
    return props.fieldFormatters[fieldKey](val, item)
  }
  return val !== null && val !== undefined ? String(val) : '-'
}

/**
 * 获取类型标签颜色
 * 参数：type (String) - 类型值
 * 返回：String - el-tag type
 */
const getTypeTagType = (type) => props.typeTagMap[type] || 'info'

/**
 * 获取优先级标签颜色
 * 参数：priority (String) - 优先级值
 * 返回：String - el-tag type
 */
const getPriorityTagType = (priority) => props.priorityTagMap[priority] || 'info'

/**
 * 获取状态标签颜色
 * 参数：status (String) - 状态值
 * 返回：String - el-tag type
 */
const getStatusTagType = (status) => props.statusTagMap[status] || 'info'

/**
 * 生成用户头像背景色（简易哈希算法）
 * 参数：name (String) - 用户名
 * 返回：String - 十六进制颜色
 */
const getAvatarBg = (name) => {
  if (!name || name === '-') return '#c0c4cc'
  const colors = ['#409eff', '#67c23a', '#e6a23c', '#f56c6c', '#909399', '#9b59b6', '#3498db', '#1abc9c']
  let hash = 0
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash)
  }
  return colors[Math.abs(hash) % colors.length]
}
</script>

<style scoped>
.data-card-view {
  width: 100%;
}

.card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 16px;
  padding: 4px 0;
}

.card-item {
  background: #fff;
  border: 1px solid #e4e7ed;
  border-radius: 8px;
  padding: 16px;
  cursor: pointer;
  transition: all 0.25s ease;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.card-item:hover {
  border-color: #409eff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.15);
  transform: translateY(-2px);
}

.card-header {
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.card-title-row {
  display: flex;
  align-items: center;
  gap: 8px;
}

.type-tag {
  flex-shrink: 0;
}

.card-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-id {
  font-size: 12px;
  color: #909399;
  font-family: monospace;
}

.card-body {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.card-field {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
}

.field-label {
  color: #909399;
  white-space: nowrap;
  margin-right: 12px;
}

.field-value {
  color: #303133;
  text-align: right;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.user-cell {
  display: flex;
  align-items: center;
  gap: 6px;
}

.card-footer {
  padding-top: 8px;
  border-top: 1px solid #f0f2f5;
}

.empty-state {
  padding: 60px 0;
}
</style>
