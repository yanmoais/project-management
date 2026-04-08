<template>
  <el-table
    v-loading="loading"
    :data="data"
    style="width: 100%"
    :height="height || undefined"
    row-key="req_id"
    default-expand-all
    :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
    :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
    @selection-change="handleSelectionChange"
  >
    <el-table-column
      v-if="selection"
      type="selection"
      width="55"
    />
    <el-table-column
      prop="req_id"
      label="ID"
      width="150"
      sortable
    >
      <template #default="{ row }">
        {{ row.sub_req_code || row.req_code || row.req_id || row.id }}
      </template>
    </el-table-column>
    <el-table-column
      label="标题"
      width="450"
    >
      <template #default="{ row }">
        <div
          class="title-cell"
          style="cursor: pointer; display: flex; align-items: center;"
          :style="{ paddingLeft: row.parent_id ? '30px' : '0' }"
          @click.stop="openReqInNewTab(row.req_id || row.id)"
        >
          <el-tag
            :type="getRequirementTypeType(row.type) || 'info'"
            size="small"
            effect="light"
            class="mr-2"
            style="margin-right: 5px;"
          >
            {{ getRequirementTypeLabel(row.type) }}
          </el-tag>
          <span class="title-text hover:text-primary">{{ row.title || row.req_title || '加载中...' }}</span>
          <el-tag
            v-if="getDelayedStatus(row)"
            type="danger"
            size="small"
            effect="dark"
            class="ml-2"
            style="border-radius: 4px; margin-left: 8px;"
          >
            {{ getDelayedStatus(row) }}
          </el-tag>
        </div>
      </template>
    </el-table-column>
    <el-table-column
      label="发版计划"
      width="220"
    >
      <template #default="{ row }">
        {{ row.release_names || '-' }}
      </template>
    </el-table-column>
    <el-table-column
      prop="priority"
      label="优先级"
      width="150"
    >
      <template #default="{ row }">
        <el-tag
          :type="getPriorityType(row.priority) || 'info'"
          effect="dark"
          size="small"
        >
          {{ PRIORITY_MAP[row.priority] || row.priority }}
        </el-tag>
      </template>
    </el-table-column>
    <el-table-column
      prop="status"
      label="状态"
      width="150"
    >
      <template #default="{ row }">
        <el-tag
          :type="getStatusType(row) || 'info'"
          effect="plain"
        >
          {{ getStatusLabel(row) }}
        </el-tag>
      </template>
    </el-table-column>
    <el-table-column
      prop="assignee_id"
      label="负责人"
      width="150"
    >
      <template #default="{ row }">
        <div class="assignee-cell">
          <el-avatar
            :size="24"
            :style="{ backgroundColor: getAvatarColor(getUserName(row.assignee_id)) }"
            class="mr-2"
          >
            {{ (getUserName(row.assignee_id) || '-').charAt(0).toUpperCase() }}
          </el-avatar>
          <span>{{ getUserName(row.assignee_id) }}</span>
        </div>
      </template>
    </el-table-column>
    <el-table-column
      prop="progress"
      label="进度"
      width="150"
      align="center"
    >
      <template #default="{ row }">
        <div
          class="attr-value"
          style="flex: 1; display: flex; align-items: center;"
        >
          <el-progress
            :percentage="getProgressPercentage(row)"
            :status="getProgressPercentage(row) === 100 ? 'success' : ''"
            :show-text="false"
            :stroke-width="6"
            style="width: 100%"
          />
          <span style="min-width: 40px; margin-right: 8px;">{{ getProgressPercentage(row) }}%</span>
        </div>
      </template>
    </el-table-column>
    <el-table-column
      prop="start_date"
      label="预计开始"
      width="120"
      sortable
    />
    <el-table-column
      prop="end_date"
      label="预计结束"
      width="120"
      sortable
    />
    <el-table-column
      prop="completed_at"
      label="实际完成时间"
      width="170"
      sortable
    >
      <template #default="{ row }">
        {{ row.completed_at || '-' }}
      </template>
    </el-table-column>
    <el-table-column
      v-if="showActions"
      label="操作"
      width="100"
      align="center"
      fixed="right"
    >
      <template #default="{ row }">
        <el-button
          link
          type="danger"
          @click.stop="handleDelete(row)"
        >
          <el-icon><Delete /></el-icon>
        </el-button>
      </template>
    </el-table-column>
  </el-table>
</template>

<script setup>
import { watch } from 'vue'
import { useRouter } from 'vue-router'
import { useUserList } from '@/composables/useUserList'
import { useWorkflowStatus } from '@/composables/useWorkflowStatus'
import { Warning, Delete } from '@element-plus/icons-vue'
import dayjs from 'dayjs'
import {
  PRIORITY_MAP,
  REQUIREMENT_STATUS_MAP,
  REQUIREMENT_STATUS_TYPE_MAP,
  REQUIREMENT_STATUS_PROGRESS_MAP,
  REQUIREMENT_TYPE_MAP,
  REQUIREMENT_TYPE_COLOR_MAP,
  SUB_REQUIREMENT_STATUS_MAP,
  SUB_REQUIREMENT_STATUS_TYPE_MAP
} from '@/utils/constants'
const props = defineProps({
  data: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  },
  selection: {
    type: Boolean,
    default: false
  },
  showActions: {
    type: Boolean,
    default: false
  },
  /** 表格固定高度，如 '450'，不传则自适应 */
  height: {
    type: [String, Number],
    default: null
  }
})

const emit = defineEmits(['selection-change', 'title-click', 'delete'])

// 工作流状态 composable（共享模块级缓存，跨组件实例复用）
const { loadStatusOptions, lookupStatusLabel } = useWorkflowStatus()

/**
 * 监听 data prop，补充加载列表中所有项目的工作流状态缓存（兜底保障）
 * 父组件若已通过 Promise.all 预热缓存，此处 loadStatusOptions 会直接命中缓存返回，无重复请求
 * composable 内部自动去重，安全幂等
 */
watch(() => props.data, async (newData) => {
  if (!newData || newData.length === 0) return
  const projectIds = [...new Set(
    newData
      .filter(item => !item.is_sub && item.project_id)
      .map(item => item.project_id)
  )]
  await Promise.all(projectIds.map(pid => loadStatusOptions(pid)))
}, { immediate: true, deep: false })

const handleSelectionChange = (val) => {
  emit('selection-change', val)
}

const handleDelete = (row) => {
  emit('delete', row)
}

const router = useRouter()
const { getUserName, getAvatarColor } = useUserList(true)

const openReqInNewTab = (reqId) => {
  if (!reqId) return
  const routeData = router.resolve({
    name: 'RequirementDetail',
    params: { id: reqId }
  })
  window.open(routeData.href, '_blank')
}


const getPriorityType = (priority) => {
  switch (priority) {
    case 'high':
    case 'P0':
    case 'P1':
      return 'danger'
    case 'medium':
    case 'P2':
      return 'warning'
    case 'low':
    case 'P3':
      return 'info'
    default:
      return 'info'
  }
}

const getStatusType = (row) => {
  if (row.is_sub || row.type_category === 'sub_requirement') {
    return SUB_REQUIREMENT_STATUS_TYPE_MAP[row.status] || 'info'
  }
  return REQUIREMENT_STATUS_TYPE_MAP[row.status] || 'info'
}

/**
 * 获取需求状态中文标签
 * 优先从工作流缓存取用户自定义节点名称（含中文节点名），其次静态常量兜底，最后保留原始值
 * 父组件应在设置数据前预热缓存（如 ProjectDetailDrawer 的 Promise.all 模式），保证首次渲染即显示正确中文
 * Args:
 *   row (Object): 需求行数据
 * Returns:
 *   string: 中文标签；若工作流节点本身为英文，则展示英文原始值
 */
const getStatusLabel = (row) => {
  if (row.is_sub || row.type_category === 'sub_requirement') {
    // 子需求：静态常量优先（子需求状态不走工作流），其次全局缓存查找，最后原始值
    return SUB_REQUIREMENT_STATUS_MAP[row.status] || lookupStatusLabel(row.status) || row.status
  }
  // 父需求：工作流缓存（用户自定义节点名）→ 静态常量兜底 → 原始值
  return lookupStatusLabel(row.status, row.project_id) || REQUIREMENT_STATUS_MAP[row.status] || row.status
}

const getRequirementTypeType = (type) => {
  return REQUIREMENT_TYPE_COLOR_MAP[type] || 'info'
}

const getRequirementTypeLabel = (type) => {
  return REQUIREMENT_TYPE_MAP[type] || type
}

const getProgressPercentage = (row) => {
  if (row.progress !== undefined && row.progress !== null && row.progress > 0) {
    return row.progress
  }
  if (row.status) {
    return REQUIREMENT_STATUS_PROGRESS_MAP[row.status] || 0
  }
  return 0
}

const getDelayedStatus = (row) => {
  const today = dayjs().format('YYYY-MM-DD');
  
  const isItemDelayed = (item) => {
    if (!item.end_date) return false;
    const end = dayjs(item.end_date).format('YYYY-MM-DD');
    let isNotCompleted = false;
    if (item.type_category === 'task') {
       isNotCompleted = !['completed'].includes(item.status);
    } else if (item.is_sub) {
       // 已上线、已回滚均为终态，不参与延期计算
       isNotCompleted = !['online', 'rolled_back'].includes(item.status);
    } else {
       // 已完成、已关闭、已回滚均为终态
       isNotCompleted = !['completed', 'closed', 'Completed', 'rolled_back'].includes(item.status);
    }
    
    if (item.completed_at) {
        const completed = dayjs(item.completed_at).format('YYYY-MM-DD');
        return completed > end;
    }
    
    return end < today && isNotCompleted;
  };

  if (row.is_sub || row.type_category === 'task') {
    return isItemDelayed(row) ? '已延期' : null;
  }

  // Parent requirement
  let delayedCount = 0;
  let delayedTypes = new Set();
  let isParentDelayed = false;

  if (isItemDelayed(row)) {
    isParentDelayed = true;
    delayedCount++;
    delayedTypes.add('父需求');
  }

  // 计算所有的子项（可能 children 本身就在里面，如果没有，也可能是没有完全加载，但有数据就计算）
  if (row.children && row.children.length > 0) {
    row.children.forEach(child => {
      if (isItemDelayed(child)) {
        delayedCount++;
        delayedTypes.add(child.type_category === 'task' ? '子任务' : '子需求');
      }
    });
  }

  // 关键修改：如果只有父需求自身延期（没有子项延期），或者只有1个子项延期（且父需求不延期），都显示"已延期"
  // 如果父需求自身也延期，且只有1个子项延期，即总数为2，按照用户要求，也只显示"已延期"
  // 只有当不包含父需求时子项延期大于1，或者父需求延期且子项延期大于1时，才显示【Total】
  if (delayedCount > 2 || (delayedCount === 2 && !isParentDelayed)) {
    return `已延期【${delayedCount}】`;
  } else if (delayedCount > 0) {
    return '已延期';
  }
  
  return null;
}
</script>

<style scoped>
.title-cell {
  display: flex;
  align-items: center;
}
.title-text {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.assignee-cell {
  display: flex;
  align-items: center;
}
</style>
