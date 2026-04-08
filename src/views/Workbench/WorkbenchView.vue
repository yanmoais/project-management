<template>
  <div
    v-loading="workbenchViewStore.loading"
    class="content-wrapper"
  >
    <el-row :gutter="20">
      <!-- My Todos -->
      <el-col :span="12">
        <el-card
          shadow="hover"
          class="content-card"
        >
          <template #header>
            <div class="card-header">
              <span>我的待办 <el-tag
                size="small"
                type="info"
                effect="plain"
                style="margin-left: 6px;"
              >{{ todoTotal }}</el-tag></span>
              <div class="header-controls">
                <el-button
                  link
                  @click="refreshCard('todos')"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
                <!-- 视图切换下拉 -->
                <el-dropdown
                  trigger="click"
                  @command="switchTodoView"
                >
                  <el-button link>
                    <el-icon>
                      <component :is="todoViewMode === 'table' ? List : todoViewMode === 'gantt' ? TrendCharts : Folder" />
                    </el-icon>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item
                        command="table"
                        :disabled="todoViewMode === 'table'"
                      >
                        扁平列表
                      </el-dropdown-item>
                      <el-dropdown-item
                        command="grouped"
                        :disabled="todoViewMode === 'grouped'"
                      >
                        按版本聚合
                      </el-dropdown-item>
                      <el-dropdown-item
                        command="gantt"
                        :disabled="todoViewMode === 'gantt'"
                      >
                        甘特图
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
                <el-button link>
                  <el-icon><Filter /></el-icon>
                </el-button>
                <el-dropdown
                  trigger="click"
                  @command="handleTodoCommand"
                >
                  <el-button link>
                    <el-icon><MoreFilled /></el-icon>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="settings">
                        设置字段
                      </el-dropdown-item>
                      <el-dropdown-item command="details">
                        查看详情
                      </el-dropdown-item>
                      <el-dropdown-item command="delete">
                        删除卡片
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </div>
          </template>
          
          <!-- 甘特图视图 -->
          <div
            v-if="todoViewMode === 'gantt'"
            class="view-container"
          >
            <el-empty 
              v-if="!workbenchViewStore.data?.todos?.length" 
              description="你完成了所有的待办项，太有效率了" 
              :image-size="100" 
            />
            <div
              v-else
              ref="ganttChartRef"
              class="gantt-chart-container"
            />
          </div>

          <!-- 按版本聚合视图 -->
          <div
            v-else-if="todoViewMode === 'grouped'"
            class="grouped-view"
          >
            <el-empty
              v-if="!groupedData?.groups?.length"
              description="暂无待办数据"
              :image-size="100"
            />
            <div
              v-else
              class="grouped-list"
            >
              <div
                v-for="group in groupedData.groups"
                :key="group.group_id || 'ungrouped'"
                class="grouped-section"
              >
                <!-- 分组头 -->
                <div
                  class="group-header"
                  :class="{ 'ungrouped': group.group_type === 'ungrouped' }"
                  @click="toggleGroup(group.group_id || 'ungrouped')"
                >
                  <el-icon
                    class="expand-icon"
                    :class="{ 'is-expanded': !collapsedGroups[group.group_id || 'ungrouped'] }"
                  >
                    <ArrowRight />
                  </el-icon>
                  <span class="group-icon">{{ group.group_type === 'release' ? '📦' : '📁' }}</span>
                  <span class="group-title">{{ group.group_title }}</span>
                  <el-tag
                    v-if="group.group_status_label"
                    :type="getReleaseStatusType(group.group_status)"
                    size="small"
                    style="margin-left: 8px;"
                  >
                    {{ group.group_status_label }}
                  </el-tag>
                  <span class="group-count">({{ group.count }})</span>
                  <span
                    v-if="group.project_name"
                    class="group-project"
                  >{{ group.project_name }}</span>
                </div>
                <!-- 分组内容 -->
                <div
                  v-show="!collapsedGroups[group.group_id || 'ungrouped']"
                  class="group-body"
                >
                  <!-- 发版计划自身 -->
                  <div
                    v-if="group.release_item"
                    class="tree-item level-0"
                    @click="handleRowClick(group.release_item)"
                  >
                    <el-tag
                      type="warning"
                      size="small"
                      effect="light"
                      class="tree-type-tag"
                    >
                      发版计划
                    </el-tag>
                    <span class="tree-title text-primary">{{ group.release_item.title }}</span>
                    <el-tag
                      v-if="group.release_item.status"
                      :type="getReleaseStatusType(group.release_item.status)"
                      size="small"
                    >
                      {{ formatStatus(group.release_item.status, 'release') }}
                    </el-tag>
                  </div>
                  <!-- 子节点 -->
                  <template
                    v-for="child in group.children"
                    :key="`${child.type}-${child.id}`"
                  >
                    <div
                      class="tree-item level-1"
                      @click="handleRowClick(child)"
                    >
                      <el-tag
                        :type="getTypeTagType(child.type_label || formatType(child.type))"
                        size="small"
                        effect="light"
                        class="tree-type-tag"
                      >
                        {{ child.type_label || formatType(child.type) }}
                      </el-tag>
                      <span class="tree-title text-primary">{{ child.title }}</span>
                      <el-tag
                        :type="getStatusTagType(child.status, child.type)"
                        size="small"
                      >
                        {{ formatStatus(child.status, child.type) }}
                      </el-tag>
                      <el-tag
                        v-if="child.priority"
                        :type="getLevelType(child.priority)"
                        size="small"
                        effect="plain"
                        style="margin-left: 4px;"
                      >
                        {{ formatPriority(child.priority) }}
                      </el-tag>
                      <el-tag
                        v-if="isDelayed(child)"
                        type="danger"
                        size="small"
                        effect="dark"
                        style="margin-left: 4px;"
                      >
                        有延期
                      </el-tag>
                    </div>
                    <!-- 三级子节点 -->
                    <template v-if="child.children?.length">
                      <div
                        v-for="leaf in child.children"
                        :key="`${leaf.type}-${leaf.id}`"
                        class="tree-item level-2"
                        @click="handleRowClick(leaf)"
                      >
                        <el-tag
                          :type="getTypeTagType(leaf.type_label || formatType(leaf.type))"
                          size="small"
                          effect="light"
                          class="tree-type-tag"
                        >
                          {{ leaf.type_label || formatType(leaf.type) }}
                        </el-tag>
                        <span class="tree-title text-primary">{{ leaf.title }}</span>
                        <el-tag
                          :type="getStatusTagType(leaf.status, leaf.type)"
                          size="small"
                        >
                          {{ formatStatus(leaf.status, leaf.type) }}
                        </el-tag>
                        <el-tag
                          v-if="leaf.priority"
                          :type="getLevelType(leaf.priority)"
                          size="small"
                          effect="plain"
                          style="margin-left: 4px;"
                        >
                          {{ formatPriority(leaf.priority) }}
                        </el-tag>
                      </div>
                    </template>
                  </template>
                </div>
              </div>
            </div>
          </div>

          <!-- 扁平表格视图 -->
          <el-table 
            v-else
            :data="workbenchViewStore.data?.todos || []" 
            style="width: 100%"
            empty-text="暂无内容"
            :show-header="true"
          >
            <el-table-column
              type="index"
              label="ID"
              width="60"
            />
            <el-table-column 
              v-for="field in activeFields" 
              :key="field"
              :prop="field"
              :label="getFieldLabel(field)"
              :min-width="getFieldMinWidth(field)"
              :show-overflow-tooltip="field !== 'title'"
            >
              <template #default="scope">
                <div
                  v-if="field === 'title'"
                  class="cursor-pointer"
                  style="display: flex; align-items: center;"
                  @click="handleRowClick(scope.row)"
                >
                  <el-tooltip 
                    :content="scope.row.title" 
                    placement="top" 
                    :disabled="!scope.row.title || scope.row.title.length <= 30"
                  >
                    <span class="hover:text-primary transition-colors text-primary">{{ truncateTitle(scope.row.title) }}</span>
                  </el-tooltip>
                  <el-tag
                    v-if="isDelayed(scope.row)"
                    type="danger"
                    size="small"
                    effect="dark"
                    class="ml-2"
                    style="border-radius: 4px; margin-left: 8px;"
                  >
                    有延期
                  </el-tag>
                </div>
                <el-tag
                  v-else-if="field === 'status'"
                  :type="getStatusTagType(scope.row.status, scope.row.type)"
                  size="small"
                >
                  {{ formatStatus(scope.row.status, scope.row.type) }}
                </el-tag>
                <el-tag
                  v-else-if="field === 'priority'"
                  :type="getLevelType(scope.row.priority)"
                  size="small"
                  effect="plain"
                >
                  {{ formatPriority(scope.row.priority) }}
                </el-tag>
                <el-tag
                  v-else-if="field === 'type'"
                  :type="getTypeTagType(scope.row.type_label || formatType(scope.row.type))"
                  size="small"
                  effect="light"
                >
                  {{ scope.row.type_label || formatType(scope.row.type) }}
                </el-tag>
                <span v-else-if="['start_time', 'end_time', 'end_date', 'created_at', 'deadline', 'completed_at'].includes(field)">{{ scope.row[field] ? scope.row[field].substring(0, 10) : '-' }}</span>
                <span v-else-if="['created_by', 'owner', 'space_name'].includes(field)">{{ scope.row[field] || '-' }}</span>
                <span v-else-if="field.startsWith('role__')">{{ getDynamicRoleDisplay(scope.row, field.replace('role__', '')) }}</span>
                <span v-else>{{ scope.row[field] || '-' }}</span>
              </template>
            </el-table-column>
          </el-table>
          <!-- Pagination -->
          <CommonPagination
            v-model:current-page="todoPage"
            v-model:page-size="todoPageSize"
            :total="todoTotal"
            :page-sizes="[5, 10, 20]"
            @change="handleTodoPageChange"
          />
        </el-card>
      </el-col>

      <!-- My Activities -->
      <el-col :span="12">
        <el-card
          shadow="hover"
          class="content-card activity-card"
        >
          <template #header>
            <div class="card-header">
              <div class="title-with-icon">
                <span>我的动态</span>
                <el-tooltip
                  content="查看我的历史操作动态"
                  placement="top"
                >
                  <el-icon class="question-icon">
                    <QuestionFilled />
                  </el-icon>
                </el-tooltip>
              </div>
              <div class="header-controls">
                <el-button
                  link
                  @click="refreshCard('activities')"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
                <el-dropdown
                  trigger="click"
                  @command="handleActivityCommand"
                >
                  <el-button link>
                    <el-icon><MoreFilled /></el-icon>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="delete">
                        删除卡片
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </div>
          </template>
          <div class="activity-list">
            <el-empty
              v-if="!workbenchViewStore.data?.activities?.length"
              description="过去一周内，暂无相关操作"
              :image-size="100"
            />
            <div
              v-else
              class="activity-items"
            >
              <div
                v-for="(activity, index) in workbenchViewStore.data.activities"
                :key="index"
                class="activity-item"
              >
                <!-- First Row -->
                <div class="activity-header">
                  <div class="header-left">
                    <span class="action-text">{{ activity.action }}</span>
                    <span class="type-text">【{{ formatType(activity.target_type) }}】</span>
                    <span class="time-text">{{ activity.time }}</span>
                  </div>
                  <div class="header-right">
                    <span class="project-name">{{ activity.project_name || '未知项目' }}</span>
                  </div>
                </div>
                
                <!-- Second Row -->
                <div class="activity-body">
                  <el-tag 
                    size="small" 
                    effect="dark" 
                    :color="getTagColor(activity.target_type)"
                    class="type-tag"
                    style="border: none;"
                  >
                    {{ getActivityTypeLabel(activity.target_type) }}
                  </el-tag>
                  <span 
                    class="activity-link" 
                    @click="handleActivityClick(activity)"
                  >
                    <span v-if="activity.project_name && activity.project_name !== '未知项目' && activity.project_name !== '自动化平台'">【{{ activity.project_name }}】</span>
                    {{ activity.target_name }}
                  </span>
                </div>
              </div>
            </div>
          </div>
          
          <!-- Pagination -->
          <CommonPagination
            v-model:current-page="activityPage"
            v-model:page-size="activityPageSize"
            :total="activityTotal"
            :page-sizes="[5, 10, 20]"
            @change="handleActivityPageChange"
          />
        </el-card>
      </el-col>

      <!-- My Followed -->
      <el-col
        :span="12"
        style="margin-top: 20px;"
      >
        <el-card
          shadow="hover"
          class="content-card"
        >
          <template #header>
            <div class="card-header">
              <span>我关注的</span>
              <div class="header-controls">
                <span class="filter-label">已选:</span>
                <el-select
                  v-model="watchlistFilter"
                  size="small"
                  style="width: 100px; margin-right: 10px;"
                  @change="handleWatchlistFilterChange"
                >
                  <el-option
                    label="全部"
                    value=""
                  />
                  <el-option
                    label="需求"
                    value="requirement"
                  />
                  <el-option
                    label="缺陷"
                    value="defect"
                  />
                  <el-option
                    label="任务"
                    value="task"
                  />
                  <el-option
                    label="自动化项目"
                    value="automation_project"
                  />
                </el-select>
                <el-button
                  link
                  @click="refreshCard('followed')"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
                <el-dropdown
                  trigger="click"
                  @command="handleFollowedCommand"
                >
                  <el-button link>
                    <el-icon><MoreFilled /></el-icon>
                  </el-button>
                  <template #dropdown>
                    <el-dropdown-menu>
                      <el-dropdown-item command="delete">
                        删除卡片
                      </el-dropdown-item>
                    </el-dropdown-menu>
                  </template>
                </el-dropdown>
              </div>
            </div>
          </template>
          <el-table 
            :data="workbenchViewStore.data?.followed || []" 
            style="width: 100%"
            empty-text="暂无关注内容，可在查看页面点击星标关注"
            row-class-name="cursor-pointer"
            @row-click="handleFollowedClick"
          >
            <el-table-column
              type="index"
              label="ID"
              width="60"
            />
            <el-table-column
              prop="title"
              label="标题"
              min-width="200"
            >
              <template #default="scope">
                <div
                  class="cursor-pointer"
                  @click="handleFollowedClick(scope.row)"
                >
                  <span class="hover:text-primary transition-colors">{{ scope.row.title }}</span>
                </div>
              </template>
            </el-table-column>
            <el-table-column
              prop="follow_time"
              label="关注时间"
              width="100"
            >
              <template #default="scope">
                {{ scope.row.follow_time ? scope.row.follow_time.split(' ')[0] : '' }}
              </template>
            </el-table-column>
            <el-table-column
              prop="status"
              label="状态"
              width="80"
            >
              <template #default="scope">
                <el-tag
                  :type="getStatusTagType(scope.row.status, scope.row.target_type)"
                  size="small"
                >
                  {{ formatStatus(scope.row.status, scope.row.target_type) }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column
              prop="priority"
              label="优先级"
              width="80"
            >
              <template #default="scope">
                <el-tag
                  :type="getLevelType(scope.row.priority)"
                  size="small"
                  effect="plain"
                >
                  {{ formatPriority(scope.row.priority) }}
                </el-tag>
              </template>
            </el-table-column>
          </el-table>
          
          <!-- Pagination -->
          <CommonPagination
            v-model:current-page="followedPage"
            v-model:page-size="followedPageSize"
            :total="followedTotal"
            :page-sizes="[5, 10, 20]"
            @change="handleFollowedPageChange"
          />
        </el-card>
      </el-col>

      <!-- Placeholder Card for Layout Balance -->
      <el-col
        :span="12"
        style="margin-top: 20px;"
      >
        <el-card
          shadow="hover"
          class="content-card"
        >
          <template #header>
            <div class="card-header">
              <span>快捷入口</span>
              <el-button
                link
                type="primary"
              >
                配置
              </el-button>
            </div>
          </template>
          <el-empty
            description="敬请期待"
            :image-size="100"
          />
        </el-card>
      </el-col>
    </el-row>

    <!-- 设置显示字段（公共组件） -->
    <FieldSettingsDialog
      v-model="settingsDialogVisible"
      :categories="allFields"
      :default-selected="defaultFields"
      :field-labels="fieldLabelsMap"
      storage-key="workbench_todo"
      @save="onFieldSettingsSave"
    />
  </div>
</template>

<script setup>
import { onMounted, ref, nextTick, computed } from 'vue'
import { useRouter } from 'vue-router'
import { 
  Refresh, 
  MoreFilled, 
  Filter, 
  List, 
  TrendCharts, 
  QuestionFilled,
  Folder,
  ArrowRight
} from '@element-plus/icons-vue'
import { useWorkbenchViewStore } from '@/store/Workbench/WorkbenchView'
import { getStatusType } from '@/utils/format'
import dayjs from 'dayjs'
import { 
  FIELD_LABELS, 
  FIELD_WIDTHS, 
  ALL_FIELDS_CONFIG,
  PRIORITY_MAP,
  WORKBENCH_TYPE_MAP,
  REQUIREMENT_STATUS_MAP,
  SUB_REQUIREMENT_STATUS_MAP,
  SUB_TASK_STATUS_MAP,
  REQUIREMENT_STATUS_TYPE_MAP,
  SUB_REQUIREMENT_STATUS_TYPE_MAP,
  SUB_TASK_STATUS_TYPE_MAP,
  AUTOMATION_STATUS_MAP,
  AUTOMATION_STATUS_TYPE_MAP,
  DEFECT_STATUS_MAP,
  DEFECT_STATUS_TYPE_MAP,
  TEST_PLAN_STATUS_MAP,
  TEST_PLAN_STATUS_TYPE_MAP,
  RELEASE_STATUS_MAP,
  RELEASE_STATUS_TYPE_MAP
} from '@/utils/constants'
import * as echarts from 'echarts'
import CommonPagination from '@/components/CommonPagination.vue'
import FieldSettingsDialog from '@/components/common/FieldSettingsDialog.vue'
import { getDynamicRoleFields } from '@/api/WorkflowMgt/workflowApi'

const workbenchViewStore = useWorkbenchViewStore()
const router = useRouter()
const todoViewMode = ref('table') // 'table', 'gantt', 'grouped'
const watchlistFilter = ref('')
const ganttChartRef = ref(null)
let ganttChart = null
const collapsedGroups = ref({})  // 聚合视图组折叠状态

// 聚合数据
const groupedData = computed(() => workbenchViewStore.groupedTodos)

// Pagination State
const todoPage = ref(1)
const todoPageSize = ref(5)
const todoTotal = computed(() => workbenchViewStore.data?.todos_total || 0)

const activityPage = ref(1)
const activityPageSize = ref(5)
const activityTotal = computed(() => workbenchViewStore.data?.activities_total || 0)

const followedPage = ref(1)
const followedPageSize = ref(5)
const followedTotal = computed(() => workbenchViewStore.data?.followed_total || 0)
  
// 动态角色字段
const dynamicRoleFields = ref([])

/**
 * 加载动态角色字段定义
 * 参数：无
 * 返回：无（更新 dynamicRoleFields）
 */
const loadDynamicRoleFields = async () => {
  try {
    const res = await getDynamicRoleFields()
    if (res.code === 200 && Array.isArray(res.data)) {
      dynamicRoleFields.value = res.data
    }
  } catch (e) {
    console.error('加载动态角色字段失败', e)
  }
}

/**
 * 获取动态角色的显示文本
 * 参数：
 *   row  (Object) : 行数据
 *   roleKey (string) : 角色标识
 * 返回：
 *   string : 逗号分隔的用户名，或 '-'
 */
const getDynamicRoleDisplay = (row, roleKey) => {
  const assignments = row.dynamic_role_assignments
  if (!assignments) return '-'
  const users = assignments[roleKey]
  if (!users || !users.length) return '-'
  return users.map(u => u.user_name).join(', ')
}

// 字段设置
const settingsDialogVisible = ref(false)
const defaultFields = ['title', 'type', 'status', 'priority', 'end_date', 'project_name']
const activeFields = ref([...defaultFields])

/**
 * 从 localStorage 加载已保存的字段设置
 * 存储键格式与 FieldSettingsDialog 保持一致：FIELD_SETTINGS:{storageKey}:{username}
 * 参数：无
 * 返回：无（直接更新 activeFields）
 */
const loadActiveFieldsFromStorage = () => {
  try {
    const u = JSON.parse(localStorage.getItem('user') || '{}')
    const uid = u?.username || u?.name || 'anonymous'
    const key = `FIELD_SETTINGS:workbench_todo:${uid}`
    const saved = localStorage.getItem(key)
    if (saved) {
      const arr = JSON.parse(saved)
      if (Array.isArray(arr) && arr.length > 0) {
        activeFields.value = arr
      }
    }
  } catch (e) {
    // 解析失败时使用默认字段
  }
}

/**
 * 构造字段分类数据（含动态角色字段）
 * 参数：无
 * 返回：Array - 分类字段数组
 */
const allFields = computed(() => {
  const base = ALL_FIELDS_CONFIG.map(category => ({
    ...category,
    items: category.items.map(item => ({
      ...item,
      label: FIELD_LABELS[item.key] || item.key
    }))
  }))
  if (dynamicRoleFields.value.length > 0) {
    base.push({
      name: '动态角色',
      items: dynamicRoleFields.value.map(r => ({
        key: `role__${r.role_key}`,
        label: r.role_name
      }))
    })
  }
  return base
})

/**
 * 字段标签映射（含动态角色）
 * 参数：无
 * 返回：Object - { key: label }
 */
const fieldLabelsMap = computed(() => {
  const map = { ...FIELD_LABELS }
  dynamicRoleFields.value.forEach(r => {
    map[`role__${r.role_key}`] = r.role_name
  })
  return map
})

/**
 * 获取字段中文标签
 * 参数：
 *   key (string) : 字段标识
 * 返回：
 *   string : 中文标签
 */
const getFieldLabel = (key) => {
  return fieldLabelsMap.value[key] || key
}
const getFieldMinWidth = (key) => {
  if (key === 'title') return '250'
  return FIELD_WIDTHS[key] || '120'
}

const truncateTitle = (title) => {
  if (!title) return ''
  return title.length > 30 ? title.substring(0, 30) + '...' : title
}

const getTypeTagType = (type) => {
  switch (type) {
    case '需求': return 'primary'
    case '子需求': return 'primary'
    case '缺陷': return 'danger'
    case '任务': return 'success'
    case '测试计划': return 'success'
    case '发版计划': return 'warning'
    case '自动化项目': return 'warning'
    case 'Web自动化': return 'warning'
    case '接口自动化': return 'info'
    default: return 'info'
  }
}

const handleSettingsOpen = () => {
  settingsDialogVisible.value = true
}

/**
 * 字段设置保存回调
 * 参数：
 *   fields (Array) : 用户选择的字段列表
 * 返回：无
 */
const onFieldSettingsSave = (fields) => {
  activeFields.value = fields
}

onMounted(() => {
  loadActiveFieldsFromStorage()
  workbenchViewStore.fetchData()
  loadDynamicRoleFields()
})

const getStatusTagType = (status, type) => {
  if (!status) return 'info'
  
  if (type === 'requirement') {
    return REQUIREMENT_STATUS_TYPE_MAP[status] || getStatusType(status)
  }
  if (type === 'sub_requirement') {
    return SUB_REQUIREMENT_STATUS_TYPE_MAP[status] || getStatusType(status)
  }
  if (type === 'task') {
    return SUB_TASK_STATUS_TYPE_MAP[status] || getStatusType(status)
  }
  if (type === 'automation') {
    return AUTOMATION_STATUS_TYPE_MAP[status] || getStatusType(status)
  }
  if (type === 'defect') {
    return DEFECT_STATUS_TYPE_MAP[status] || getStatusType(status)
  }
  if (type === 'test_plan') {
    return TEST_PLAN_STATUS_TYPE_MAP[status] || 'info'
  }
  if (type === 'release') {
    return RELEASE_STATUS_TYPE_MAP[status] || 'info'
  }
  return getStatusType(status)
}

const isDelayed = (row) => {
  if (!row.end_date) return false;
  const today = dayjs().format('YYYY-MM-DD');
  const end = dayjs(row.end_date).format('YYYY-MM-DD');
  const isNotCompleted = !['completed', 'closed', 'online', 'Completed', 'Closed'].includes(row.status);
  
  if (row.completed_at) {
    const completed = dayjs(row.completed_at).format('YYYY-MM-DD');
    return completed > end;
  }
  
  return end < today && isNotCompleted;
}

const formatStatus = (status, type) => {
  if (!status) return '-'
  if (type === 'requirement') {
    return REQUIREMENT_STATUS_MAP[status] || status
  }
  if (type === 'sub_requirement') {
    return SUB_REQUIREMENT_STATUS_MAP[status] || status
  }
  if (type === 'task') {
    return SUB_TASK_STATUS_MAP[status] || status
  }
  if (type === 'automation') {
    return AUTOMATION_STATUS_MAP[status] || status
  }
  if (type === 'defect') {
    return DEFECT_STATUS_MAP[status] || status
  }
  if (type === 'test_plan') {
    return TEST_PLAN_STATUS_MAP[status] || status
  }
  if (type === 'release') {
    return RELEASE_STATUS_MAP[status] || status
  }
  return status
}

const formatPriority = (priority) => {
  return PRIORITY_MAP[priority] || priority || '中'
}

const formatType = (type) => {
  return WORKBENCH_TYPE_MAP[type] || type
}

const getLevelType = (level) => {
  switch (level) {
    case 'P0': return 'danger'
    case 'P1': return 'warning'
    case 'P2': return 'primary'
    case 'P3': return 'info'
    case 'Urgent': return 'danger'
    case 'High': return 'warning'
    case 'Medium': return 'primary'
    case 'Low': return 'info'
    case 'urgent': return 'danger'
    case 'high': return 'warning'
    case 'medium': return 'primary'
    case 'low': return 'info'
    default: return 'info'
  }
}

const switchTodoView = (mode) => {
  todoViewMode.value = mode
  if (mode === 'gantt') {
    nextTick(() => {
      initGanttChart()
    })
  } else if (mode === 'grouped') {
    workbenchViewStore.fetchTodosGrouped()
  }
}

/** 切换聚合分组折叠状态 */
const toggleGroup = (groupKey) => {
  collapsedGroups.value[groupKey] = !collapsedGroups.value[groupKey]
}

/** 获取发版计划状态标签类型 */
const getReleaseStatusType = (status) => {
  return RELEASE_STATUS_TYPE_MAP[status] || 'info'
}

const initGanttChart = () => {
  if (!ganttChartRef.value) return
  if (ganttChart) ganttChart.dispose()
  
  ganttChart = echarts.init(ganttChartRef.value)
  const todos = workbenchViewStore.data?.todos || []
  
  // 过滤出有起止时间的待办项
  const validTodos = todos.filter(t => t.start_time && t.end_date).slice(0, 20)
  if (!validTodos.length) {
    ganttChart.setOption({
      title: { text: '暂无可展示的甘特图数据（需要设置起止时间）', left: 'center', top: 'center', textStyle: { color: '#999', fontSize: 14 } }
    })
    return
  }

  // 颜色映射
  const typeColorMap = {
    requirement: '#409EFF',
    sub_requirement: '#66b1ff',
    task: '#67C23A',
    defect: '#F56C6C',
    test_plan: '#E6A23C',
    release: '#909399'
  }
  const delayColor = '#F56C6C'

  // 计算时间范围
  const allDates = validTodos.flatMap(t => [dayjs(t.start_time), dayjs(t.end_date)])
  const minDate = dayjs.min ? dayjs.min(...allDates) : allDates.reduce((a, b) => a.isBefore(b) ? a : b)
  const maxDate = dayjs.max ? dayjs.max(...allDates) : allDates.reduce((a, b) => a.isAfter(b) ? a : b)

  // Y 轴类目
  const categories = validTodos.map(t => {
    const label = t.title.length > 15 ? t.title.substring(0, 15) + '...' : t.title
    return label
  }).reverse()

  // 构建柱状数据（自定义渲染甘特条）
  const seriesData = validTodos.map((t, idx) => {
    const start = dayjs(t.start_time).valueOf()
    const end = dayjs(t.end_date).valueOf()
    const today = dayjs().valueOf()
    const isLate = isDelayed(t)
    return {
      value: [start, end, validTodos.length - 1 - idx],
      itemStyle: {
        color: isLate ? delayColor : (typeColorMap[t.type] || '#409EFF')
      },
      todoItem: t
    }
  })

  // 今日线
  const todayTimestamp = dayjs().startOf('day').valueOf()

  const option = {
    tooltip: {
      formatter: (params) => {
        const item = params.data?.todoItem
        if (!item) return ''
        const typeLabel = WORKBENCH_TYPE_MAP[item.type] || item.type
        return `<strong>${item.title}</strong><br/>
                类型: ${typeLabel}<br/>
                起始: ${item.start_time}<br/>
                截止: ${item.end_date}<br/>
                状态: ${formatStatus(item.status, item.type)}<br/>
                负责人: ${item.owner || '-'}`
      }
    },
    grid: {
      left: 160,
      right: 40,
      top: 20,
      bottom: 40
    },
    xAxis: {
      type: 'time',
      min: minDate.subtract(1, 'day').valueOf(),
      max: maxDate.add(2, 'day').valueOf(),
      axisLabel: { 
        formatter: (val) => dayjs(val).format('MM-DD')
      },
      splitLine: { show: true, lineStyle: { type: 'dashed', color: '#eee' } }
    },
    yAxis: {
      type: 'category',
      data: categories,
      axisLabel: {
        width: 140,
        overflow: 'truncate',
        fontSize: 12
      }
    },
    series: [{
      type: 'custom',
      renderItem: (params, api) => {
        const startVal = api.value(0)
        const endVal = api.value(1)
        const catIdx = api.value(2)
        const start = api.coord([startVal, catIdx])
        const end = api.coord([endVal, catIdx])
        const height = api.size([0, 1])[1] * 0.6
        return {
          type: 'rect',
          shape: {
            x: start[0],
            y: start[1] - height / 2,
            width: Math.max(end[0] - start[0], 4),
            height: height,
            r: 3
          },
          style: api.style()
        }
      },
      encode: { x: [0, 1], y: 2 },
      data: seriesData
    }],
    // 今日标线
    ...(todayTimestamp >= minDate.valueOf() && todayTimestamp <= maxDate.add(2, 'day').valueOf() ? {
      graphic: [{
        type: 'line',
        shape: { x1: 0, y1: 0, x2: 0, y2: 1 },
        position: [0, 0],
        invisible: true
      }]
    } : {})
  }

  // 添加今日标记线
  option.series.push({
    type: 'line',
    markLine: {
      silent: true,
      symbol: 'none',
      lineStyle: { color: '#F56C6C', type: 'dashed', width: 1 },
      data: [{ xAxis: todayTimestamp, label: { formatter: '今天', position: 'start', fontSize: 10 } }]
    },
    data: []
  })

  ganttChart.setOption(option)
  
  // 点击事件：点击甘特条跳转详情
  ganttChart.on('click', (params) => {
    if (params.data?.todoItem) {
      handleRowClick(params.data.todoItem)
    }
  })
  
  // 窗口缩放自适应
  window.addEventListener('resize', () => ganttChart?.resize())
}

const handleTodoPageChange = () => {
  workbenchViewStore.fetchTodos({
    page: todoPage.value,
    page_size: todoPageSize.value
  })
}

const handleActivityPageChange = () => {
  workbenchViewStore.fetchActivities({
    page: activityPage.value,
    page_size: activityPageSize.value
  })
}

const handleFollowedPageChange = () => {
  workbenchViewStore.fetchFollowed({
    page: followedPage.value,
    page_size: followedPageSize.value,
    type: watchlistFilter.value || undefined
  })
}

const refreshCard = (card) => {
  if (card === 'todos') {
    handleTodoPageChange()
  } else if (card === 'activities') {
    handleActivityPageChange()
  } else if (card === 'followed') {
    handleFollowedPageChange()
  } else {
    workbenchViewStore.fetchData()
  }
}

const handleRowClick = (row) => {
    if (!row) return
    let id = row.id || row.req_id || row.sub_req_id || row.task_id
    
    if (row.type === 'task') {
         if (row.requirement_id) {
            router.push({ name: 'RequirementDetail', params: { id: row.requirement_id } })
         } else if (row.sub_requirement_id) {
            // 子需求ID需要加 sub_ 前缀以区分
            router.push({ name: 'RequirementDetail', params: { id: `sub_${row.sub_requirement_id}` } })
         }
    } else if (row.type === 'sub_requirement') {
      // 明确是子需求，确保ID有 sub_ 前缀
      if (id && !String(id).startsWith('sub_')) {
          id = `sub_${id}`
      }
      router.push({ name: 'RequirementDetail', params: { id } })
    } else if (id && row.type === 'requirement') {
      router.push({ name: 'RequirementDetail', params: { id } })
    } else if (['automation', 'automation_project'].includes(row.type)) {
      router.push({ name: 'AutomationManagement' })
    } else if (row.type === 'defect') {
      router.push({ name: 'DefectDetail', params: { id } })
    } else if (row.type === 'test_plan') {
      router.push({ name: 'TestPlan' })
    } else if (row.type === 'release') {
      router.push({ name: 'ReleasePlanDetail', params: { id } })
    }
}

const getTagColor = (type) => {
  switch (type) {
    case 'requirement': return '#409EFF'
    case 'sub_requirement': return '#409EFF'
    case 'task': return '#303133'
    case 'defect': return '#F56C6C'
    case 'automation': return '#E6A23C'
    case 'automation_project': return '#E6A23C'
    case 'test_plan': return '#67C23A'
    case 'release': return '#909399'
    default: return '#909399'
  }
}

const getActivityTypeLabel = (type) => {
  switch (type) {
    case 'requirement': return '需求'
    case 'sub_requirement': return '子需求'
    case 'task': return '任务'
    case 'defect': return '缺陷'
    case 'automation': return '自动化项目'
    case 'automation_project': return '自动化项目'
    case 'test_plan': return '测试计划'
    case 'release': return '发版计划'
    default: return '其他'
  }
}

const handleFollowedClick = (row) => {
    if (!row) return
    let id = row.target_id
    const type = row.target_type
    
    if (type === 'task') {
         if (row.requirement_id) {
            router.push({ name: 'RequirementDetail', params: { id: row.requirement_id } })
         } else if (row.sub_requirement_id) {
            router.push({ name: 'RequirementDetail', params: { id: `sub_${row.sub_requirement_id}` } })
         } else {
             console.warn('Task has no parent requirement ID')
         }
    } else if (type === 'sub_requirement') {
        if (id && !String(id).startsWith('sub_')) {
            id = `sub_${id}`
        }
        router.push({ name: 'RequirementDetail', params: { id } })
    } else if (type === 'requirement') {
        router.push({ name: 'RequirementDetail', params: { id } })
    } else if (['automation', 'automation_project'].includes(type)) {
      router.push({ name: 'AutomationManagement' })
    } else if (type === 'defect') {
      router.push({ name: 'DefectDetail', params: { id } })
    } else if (type === 'test_plan') {
      router.push({ name: 'TestPlan' })
    } else if (type === 'release') {
      router.push({ name: 'ReleasePlanDetail', params: { id } })
    }
}

const handleActivityClick = (activity) => {
  if (!activity) return
  let id = activity.id
  
  if (activity.target_type === 'task') {
      // 任务跳转逻辑：优先跳转 requirement_id，其次 sub_requirement_id
      if (activity.requirement_id) {
          router.push({ name: 'RequirementDetail', params: { id: activity.requirement_id } })
      } else if (activity.sub_requirement_id) {
          router.push({ name: 'RequirementDetail', params: { id: `sub_${activity.sub_requirement_id}` } })
      } else {
          // 如果都没有，尝试直接跳转任务ID（虽然可能不支持）或者提示
          console.warn('Task has no parent requirement ID')
      }
  } else if (activity.target_type === 'defect') {
    router.push({ name: 'DefectDetail', params: { id } })
  } else if (activity.target_type === 'sub_requirement') {
      if (id && !String(id).startsWith('sub_')) {
          id = `sub_${id}`
      }
      router.push({ name: 'RequirementDetail', params: { id } })
  } else if (activity.target_type === 'requirement') {
      router.push({ name: 'RequirementDetail', params: { id } })
  } else if (activity.target_type === 'automation' || activity.target_type === 'automation_project') {
    router.push({ name: 'AutomationManagement' })
  } else if (activity.target_type === 'test_plan') {
    router.push({ name: 'TestPlan' })
  } else if (activity.target_type === 'release') {
    router.push({ name: 'ReleasePlanDetail', params: { id } })
  }
}

const handleTodoCommand = (command) => {
  if (command === 'settings') {
    handleSettingsOpen()
  } else {
    console.log('Todo command:', command)
  }
}

const handleActivityCommand = (command) => {
  console.log('Activity command:', command)
}

const handleFollowedCommand = (command) => {
  console.log('Followed command:', command)
}

const handleWatchlistFilterChange = () => {
  followedPage.value = 1
  handleFollowedPageChange()
}
</script>

<style scoped>
.todo-title:hover {
  text-decoration: underline;
}

.content-wrapper {
  background-color: transparent;
  border: none;
  box-shadow: none;
}

.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  }

.title-with-icon {
  display: flex;
  align-items: center;
  gap: 5px;
}

.question-icon {
  color: #909399;
  cursor: pointer;
  font-size: 14px;
}

.header-controls {
  display: flex;
  align-items: center;
  gap: 5px;
}

.filter-label {
  font-size: 12px;
  color: #606266;
  margin-right: 5px;
}

.content-card {
  margin-bottom: 0;
  border-radius: 5px;
  border: none;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.05);
  height: 400px;
  display: flex;
  flex-direction: column;
}

:deep(.el-card__body) {
  flex: 1;
  overflow: auto;
  padding: 0;
  border-radius: 0;
}

:deep(.el-card__header) {
  padding: 5px 15px;
  border-radius: 0;
}

:deep(.el-table th.el-table__cell) {
  border-radius: 0;
  border-bottom: none;
}

:deep(.el-table) {
  border-radius: 0;
}

.view-container {
  height: 100%;
  display: flex;
  justify-content: center;
  align-items: center;
}

.gantt-chart-container {
  width: 100%;
  height: 100%;
}

/* 按版本聚合视图样式 */
.grouped-view {
  padding: 10px 15px;
  overflow-y: auto;
  height: 100%;
}

.grouped-section {
  margin-bottom: 8px;
  border: 1px solid #ebeef5;
  border-radius: 4px;
  overflow: hidden;
}

.grouped-section.ungrouped {
  border-color: #e6e8eb;
}

.group-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 12px;
  background: #f5f7fa;
  cursor: pointer;
  user-select: none;
  transition: background 0.2s;
}

.group-header:hover {
  background: #ebeef5;
}

.expand-icon {
  transition: transform 0.2s;
  font-size: 12px;
  color: #909399;
}

.expand-icon.is-expanded {
  transform: rotate(90deg);
}

.group-icon {
  font-size: 16px;
  color: #409EFF;
}

.group-title {
  font-weight: 600;
  font-size: 13px;
  color: #303133;
}

.group-count {
  margin-left: auto;
  font-size: 12px;
  color: #909399;
}

.group-project {
  font-size: 12px;
  color: #909399;
}

.group-body {
  padding: 4px 0;
}

.tree-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 6px 12px;
  cursor: pointer;
  transition: background 0.15s;
  font-size: 13px;
}

.tree-item:hover {
  background: #f0f5ff;
}

.tree-item.level-0 {
  padding-left: 16px;
}

.tree-item.level-1 {
  padding-left: 32px;
}

.tree-item.level-2 {
  padding-left: 48px;
}

.tree-type-tag {
  flex-shrink: 0;
}

.tree-title {
  flex: 1;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  color: #303133;
}

.activity-list {
  padding: 10px 20px;
  flex: 1;
  overflow-y: auto;
}

.activity-card :deep(.el-card__body) {
  display: flex;
  flex-direction: column;
  overflow: hidden !important;
}

.activity-content {
  display: flex;
  flex-direction: column;
}

.activity-title {
  font-weight: bold;
  margin-bottom: 4px;
}

.activity-desc {
  font-size: 12px;
  color: #666;
}

.activity-items {
  padding: 10px 0;
}

.activity-item {
  margin-bottom: 20px;
  border-bottom: 1px solid #f0f2f5;
  padding-bottom: 15px;
}
.activity-item:last-child {
  border-bottom: none;
  margin-bottom: 0;
}

.activity-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
  font-size: 14px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 8px;
}

.action-text {
  color: #303133;
}

.type-text {
  font-weight: bold;
  color: #303133;
}

.time-text {
  color: #909399;
  font-size: 12px;
}

.header-right {
  color: #909399;
  font-size: 12px;
}

.activity-body {
  display: flex;
  align-items: center;
  gap: 10px;
  padding-left: 20px;
}

.type-tag {
  color: #fff;
  border-radius: 2px;
  padding: 0 4px;
  font-size: 10px;
  height: 18px;
  line-height: 18px;
  font-weight: bold;
}

.activity-link {
  color: #409EFF;
  cursor: pointer;
  font-weight: 500;
  font-size: 14px;
}

.activity-link:hover {
  text-decoration: underline;
}


</style>
