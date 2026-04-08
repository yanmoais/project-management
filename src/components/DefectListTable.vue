<template>
  <el-table 
    v-loading="loading" 
    :data="data" 
    style="width: 100%" 
    :header-cell-style="headerCellStyle"
  >
    <el-table-column
      prop="defect_code"
      label="ID"
      width="120"
      sortable
    />
    <el-table-column
      prop="title"
      label="标题"
      min-width="220"
      show-overflow-tooltip
    >
      <template #default="{ row }">
        <span
          class="title-text hover:text-primary cursor-pointer"
          @click="handleTitleClick(row)"
        >{{ row.title }}</span>
      </template>
    </el-table-column>
    <el-table-column
      prop="priority"
      label="优先级"
      width="100"
    >
      <template #default="{ row }">
        <el-tag
          :type="getPriorityType(row.priority)"
          effect="dark"
          size="small"
        >
          {{ DEFECT_PRIORITY_MAP[row.priority] || row.priority }}
        </el-tag>
      </template>
    </el-table-column>
    <el-table-column
      prop="severity"
      label="严重程度"
      width="100"
    >
      <template #default="{ row }">
        <el-tag
          :type="getSeverityType(row.severity)"
          effect="plain"
          size="small"
        >
          {{ DEFECT_SEVERITY_MAP[row.severity] || row.severity }}
        </el-tag>
      </template>
    </el-table-column>
    <el-table-column
      prop="status"
      label="状态"
      width="100"
    >
      <template #default="{ row }">
        <el-tag
          :type="getDefectStatusType(row.status)"
          effect="plain"
          size="small"
        >
          {{ DEFECT_STATUS_MAP[row.status] || row.status }}
        </el-tag>
      </template>
    </el-table-column>
    <el-table-column
      prop="reporter_id"
      label="测试负责人"
      width="120"
    >
      <template #default="{ row }">
        <div class="flex items-center">
          <el-avatar
            :size="20"
            :style="{ backgroundColor: getAvatarColor(getUserName(row.reporter_id)) }"
            class="mr-2"
          >
            {{ (getUserName(row.reporter_id) || '-').charAt(0).toUpperCase() }}
          </el-avatar>
          {{ getUserName(row.reporter_id) }}
        </div>
      </template>
    </el-table-column>
    <el-table-column
      prop="assignee_id"
      label="开发人员"
      width="120"
    >
      <template #default="{ row }">
        <div class="flex items-center">
          <el-avatar
            :size="20"
            :style="{ backgroundColor: getAvatarColor(getUserName(row.assignee_id)) }"
            class="mr-2"
          >
            {{ (getUserName(row.assignee_id) || '-').charAt(0).toUpperCase() }}
          </el-avatar>
          {{ getUserName(row.assignee_id) }}
        </div>
      </template>
    </el-table-column>
    <el-table-column
      prop="progress"
      label="进度"
      width="160"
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
          <span style="min-width: 40px; margin-left: 8px;">{{ getProgressPercentage(row) }}%</span>
        </div>
      </template>
    </el-table-column>
    <el-table-column
      prop="due_date"
      label="期望解决"
      width="120"
    />
    <el-table-column
      prop="completed_at"
      label="实际完成时间"
      width="160"
    />
    <el-table-column
      prop="create_time"
      label="创建时间"
      width="160"
    />
  </el-table>
</template>

<script setup>
import { useUserList } from '@/composables/useUserList'
import { 
  DEFECT_PRIORITY_MAP,
  DEFECT_SEVERITY_MAP,
  DEFECT_STATUS_MAP,
  DEFECT_PRIORITY_TYPE_MAP,
  DEFECT_SEVERITY_TYPE_MAP,
  DEFECT_STATUS_TYPE_MAP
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
  headerCellStyle: {
    type: Object,
    default: () => ({})
  }
})

const emit = defineEmits(['title-click'])

const { getUserName, getAvatarColor } = useUserList(true) // Ensure user list is loaded

const getPriorityType = (priority) => {
  return DEFECT_PRIORITY_TYPE_MAP[priority] || 'info'
}

const getSeverityType = (severity) => {
  return DEFECT_SEVERITY_TYPE_MAP[severity] || 'info'
}

const getDefectStatusType = (status) => {
  return DEFECT_STATUS_TYPE_MAP[status] || 'info'
}

const getProgressPercentage = (row) => {
  return row.progress || 0
}

const handleTitleClick = (row) => {
  emit('title-click', row)
}
</script>

<style scoped>
.title-text {
  font-weight: 500;
}
.cursor-pointer {
  cursor: pointer;
}
.hover\:text-primary:hover {
  color: var(--el-color-primary);
}
.flex {
  display: flex;
}
.items-center {
  align-items: center;
}
.mr-2 {
  margin-right: 0.5rem;
}
</style>
