<template>
  <!-- 数据分组视图公共组件：按指定字段分组展示，参考测试用例分组样式 -->
  <div class="data-group-view">
    <div
      v-if="groupedData.length === 0"
      class="empty-state"
    >
      <el-empty description="暂无数据" />
    </div>

    <el-table
      v-else
      :data="flatTableData"
      style="width: 100%"
      row-key="_row_key"
      default-expand-all
      :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
      :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
      :span-method="objectSpanMethod"
      @selection-change="$emit('selection-change', $event)"
    >
      <!-- 分组名称列 -->
      <el-table-column
        :label="groupLabel"
        min-width="260"
      >
        <template #default="{ row }">
          <!-- 分组头部行 -->
          <div
            v-if="row._is_group"
            class="group-row"
          >
            <el-icon
              class="mr-1 text-primary"
              style="margin-bottom: 3px;"
            >
              <Briefcase />
            </el-icon>
            <span class="font-bold">
              {{ row._group_name }}
            </span>
            <el-tag
              size="small"
              type="info"
              class="ml-2"
              style="flex-shrink: 0;"
            >
              {{ row.children ? row.children.length : 0 }} 条记录
            </el-tag>
          </div>
          <!-- 数据行不渲染该列内容 -->
          <span v-else />
        </template>
      </el-table-column>

      <!-- 使用插槽让父组件自定义数据列 -->
      <slot name="columns" />

      <!-- 操作列插槽 -->
      <slot name="actions" />
    </el-table>
  </div>
</template>

<script setup>
/**
 * 数据分组视图公共组件
 * 功能：将列表数据按指定字段分组展示，分组行样式参考测试用例页面
 * 参数：
 *   data (Array): 原始数据列表
 *   groupByKey (String): 分组字段标识（数据中的 key）
 *   groupLabel (String): 分组列的表头标签
 *   groupNameFormatter (Function): 分组名称格式化函数
 *   rowKey (String): 行唯一标识字段
 * 事件：
 *   selection-change: 多选变更
 */
import { computed } from 'vue'
import { Briefcase } from '@element-plus/icons-vue'

const props = defineProps({
  /** 原始数据列表 */
  data: {
    type: Array,
    default: () => []
  },
  /** 分组字段标识 */
  groupByKey: {
    type: String,
    required: true
  },
  /** 分组列表头标签 */
  groupLabel: {
    type: String,
    default: '分组'
  },
  /**
   * 分组名格式化函数
   * 参数：(groupValue) => string
   * 未提供时直接显示字段值
   */
  groupNameFormatter: {
    type: Function,
    default: null
  },
  /** 行唯一标识字段 */
  rowKey: {
    type: String,
    default: 'id'
  }
})

defineEmits(['selection-change'])

/**
 * 将数据按 groupByKey 分组
 * 返回：Array<{ groupValue, groupName, items }> - 分组列表
 */
const groupedData = computed(() => {
  const groups = {}
  const order = []

  for (const item of props.data) {
    const key = item[props.groupByKey]
    const groupKey = key !== null && key !== undefined ? String(key) : '__ungrouped__'
    if (!groups[groupKey]) {
      groups[groupKey] = {
        groupValue: key,
        groupName: props.groupNameFormatter ? props.groupNameFormatter(key) : (key || '未分配'),
        items: []
      }
      order.push(groupKey)
    }
    groups[groupKey].items.push(item)
  }
  return order.map(k => groups[k])
})

/**
 * 构建 el-table 所需的扁平化树形数据
 * 每个分组生成一个伪根行（_is_group = true），其 children 为实际数据行
 * 返回：Array
 */
const flatTableData = computed(() => {
  return groupedData.value.map((group, gIdx) => {
    const children = group.items.map((item, iIdx) => ({
      ...item,
      _is_group: false,
      _row_key: `item_${gIdx}_${iIdx}_${item[props.rowKey] || iIdx}`
    }))
    return {
      _is_group: true,
      _group_name: group.groupName,
      _group_value: group.groupValue,
      _row_key: `group_${gIdx}`,
      children
    }
  })
})

/**
 * 合并单元格方法：分组行跨所有列
 * 参数：
 *   row (Object) - 行数据
 *   column (Object) - 列数据
 *   rowIndex (Number) - 行索引
 *   columnIndex (Number) - 列索引
 * 返回：Array<Number> - [rowspan, colspan]
 */
const objectSpanMethod = ({ row, columnIndex }) => {
  if (row._is_group) {
    if (columnIndex === 0) {
      return [1, 999]
    }
    return [0, 0]
  }
  return [1, 1]
}
</script>

<style scoped>
.data-group-view {
  width: 100%;
}

.group-row {
  display: inline-flex;
  align-items: center;
  vertical-align: middle;
}

.group-row .font-bold {
  font-weight: 600;
  font-size: 14px;
  color: #303133;
  white-space: nowrap;
}

.mr-1 {
  margin-right: 4px;
}

.ml-2 {
  margin-left: 8px;
}

.text-primary {
  color: #409eff;
}

.empty-state {
  padding: 60px 0;
}
</style>
