<template>
  <div class="page-view automation-management-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>自动化分类</span>
        </div>
        <el-menu
          :default-active="activeMenu"
          class="el-menu-vertical"
          @select="handleMenuSelect"
        >
          <el-menu-item index="all">
            <el-icon><Menu /></el-icon>
            <span>所有项目</span>
            <span class="badge">{{ statistics.all }}</span>
          </el-menu-item>
          <el-menu-item index="status-pending">
            <el-icon><Clock /></el-icon>
            <span>待执行</span>
            <span class="badge">{{ statistics.pending }}</span>
          </el-menu-item>
          <el-menu-item index="status-running">
            <el-icon><Loading /></el-icon>
            <span>进行中</span>
            <span class="badge">{{ statistics.running }}</span>
          </el-menu-item>
          <el-menu-item index="status-passed">
            <el-icon><CircleCheck /></el-icon>
            <span>成功</span>
            <span class="badge">{{ statistics.passed }}</span>
          </el-menu-item>
          <el-menu-item index="status-failed">
            <el-icon><CircleClose /></el-icon>
            <span>失败</span>
            <span class="badge">{{ statistics.failed }}</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>产品分类</span>
        </div>
        <el-menu
          :default-active="activeMenu"
          class="el-menu-vertical"
          @select="handleMenuSelect"
        >
          <el-menu-item 
            v-for="prod in statistics.products" 
            :key="prod.product_name" 
            :index="'product-' + prod.product_name"
          >
            <el-icon><Briefcase /></el-icon>
            <span
              class="product-name-truncate"
              :title="prod.product_name"
            >{{ prod.product_name }}</span>
            <span class="badge">{{ prod.count }}</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            v-hasPermi="['automation:web:manage:add']"
            text
            class="quick-action-btn"
            @click="openCreateModal"
          >
            <el-icon class="mr-2 text-primary">
              <CirclePlus />
            </el-icon>
            新建项目
          </el-button>
          <el-button
            text
            class="quick-action-btn"
          >
            <el-icon class="mr-2 text-info">
              <Filter />
            </el-icon>
            筛选项目
          </el-button>
        </div>
      </el-aside>

      <!-- 右侧主内容 -->
      <el-main class="right-content">
        <div
          v-loading="loading"
          class="unified-content"
        >
          <!-- 顶部操作栏 -->
          <div class="header-top">
            <div class="header-left">
              <span class="header-title">{{ currentTitle }}</span>
              <el-tag
                type="info"
                round
                effect="plain"
              >
                共 {{ total }} 个项目
              </el-tag>
            </div>
            <div class="header-right">
              <el-button
                v-hasPermi="['automation:web:manage:add']"
                type="primary"
                :icon="Plus"
                @click="openCreateModal"
              >
                新增项目
              </el-button>
              <el-button
                :icon="Refresh"
                circle
                @click="handleRefresh"
              />
            </div>
          </div>

          <!-- 筛选区域 -->
          <div class="filter-bar-unified">
            <el-form
              :inline="true"
              :model="queryParams"
              class="demo-form-inline"
            >
              <el-row :gutter="12">
                <el-col :span="5">
                  <el-form-item
                    label="产品分类"
                    style="width: 100%; margin-bottom: 0;"
                  >
                    <el-select 
                      v-model="queryParams.product_names" 
                      multiple 
                      collapse-tags 
                      placeholder="请选择产品分类" 
                      style="width: 100%" 
                      clearable 
                      filterable
                      @change="handleSearch"
                    >
                      <el-option 
                        v-for="prod in statistics.products" 
                        :key="prod.product_name" 
                        :label="prod.product_name" 
                        :value="prod.product_name" 
                      />
                    </el-select>
                  </el-form-item>
                </el-col>
                <el-col :span="5">
                  <el-form-item
                    label="流程名称"
                    style="width: 100%; margin-bottom: 0;"
                  >
                    <el-select 
                      v-model="queryParams.process_name" 
                      multiple 
                      collapse-tags 
                      placeholder="请选择流程名称" 
                      style="width: 100%" 
                      clearable 
                      filterable
                      @change="handleSearch"
                    >
                      <el-option
                        v-for="item in processOptions"
                        :key="item.id"
                        :label="item.process_name"
                        :value="item.process_name"
                      />
                    </el-select>
                  </el-form-item>
                </el-col>
                <el-col :span="4">
                  <el-form-item
                    label="环境"
                    style="width: 100%; margin-bottom: 0;"
                  >
                    <el-select
                      v-model="queryParams.environment"
                      placeholder="请选择环境"
                      style="width: 100%"
                      clearable
                      @change="handleSearch"
                    >
                      <el-option
                        v-for="item in envOptions"
                        :key="item"
                        :label="item"
                        :value="item"
                      />
                    </el-select>
                  </el-form-item>
                </el-col>
                <el-col :span="4">
                  <el-form-item
                    label="优先级"
                    style="width: 100%; margin-bottom: 0;"
                  >
                    <el-select 
                      v-model="queryParams.level" 
                      multiple 
                      collapse-tags 
                      placeholder="请选择优先级" 
                      style="width: 100%" 
                      clearable
                      @change="handleSearch"
                    >
                      <el-option
                        label="P0"
                        value="P0"
                      />
                      <el-option
                        label="P1"
                        value="P1"
                      />
                      <el-option
                        label="P2"
                        value="P2"
                      />
                      <el-option
                        label="P3"
                        value="P3"
                      />
                    </el-select>
                  </el-form-item>
                </el-col>
                <el-col
                  :span="6"
                  class="filter-actions"
                >
                  <el-button @click="resetQuery">
                    重置
                  </el-button>
                  <el-button
                    type="primary"
                    @click="handleSearch"
                  >
                    搜索
                  </el-button>
                </el-col>
              </el-row>
            </el-form>
          </div>

          <div class="project-groups">
            <el-empty
              v-if="!groupedProjects || Object.keys(groupedProjects).length === 0"
              description="暂无自动化项目"
            />
            
            <div
              v-else
              class="group-section-collapse"
            >
              <el-collapse v-model="activeNames">
                <el-collapse-item
                  v-for="(group, groupName) in groupedProjects"
                  :key="groupName"
                  :name="groupName"
                >
                  <template #title>
                    <div class="group-header custom-collapse-header">
                      <div class="group-header-left">
                        <el-icon
                          class="collapse-icon"
                          style="margin-right: 8px"
                        >
                          <ArrowRight v-if="!activeNames.includes(groupName)" />
                          <ArrowDown v-else />
                        </el-icon>
                        <span class="group-title">{{ group.title || groupName }}</span>
                        <el-tag
                          type="info"
                          size="small"
                          style="margin-left: 10px"
                        >
                          {{ group.items.length }} 个测试用例
                        </el-tag>
                        
                        <!-- Project Info Fields -->
                        <div
                          v-if="group.info && Object.keys(group.info).length > 0"
                          class="project-info-tags"
                        >
                          <el-tag
                            v-if="group.info.product_type"
                            size="small"
                            effect="light"
                            type="primary"
                            class="info-tag"
                            round
                          >
                            <el-icon><Monitor /></el-icon> {{ group.info.product_type }}
                          </el-tag>
                          <el-tag
                            v-if="group.info.system_type"
                            size="small"
                            effect="light"
                            type="warning"
                            class="info-tag"
                            round
                          >
                            <el-icon><Platform /></el-icon> {{ group.info.system_type }}
                          </el-tag>
                          <el-tag
                            v-if="group.info.environment"
                            size="small"
                            effect="light"
                            type="success"
                            class="info-tag"
                            round
                          >
                            <el-icon><Connection /></el-icon> {{ group.info.environment }}
                          </el-tag>
                          <el-tag
                            v-if="group.info.product_id"
                            size="small"
                            effect="plain"
                            type="info"
                            class="info-tag"
                            round
                          >
                            <el-icon><CollectionTag /></el-icon> {{ group.info.product_id }}
                          </el-tag>
                          <el-tag
                            v-if="group.info.version_number"
                            size="small"
                            effect="plain"
                            type="info"
                            class="info-tag"
                            round
                          >
                            <el-icon><InfoFilled /></el-icon> {{ group.info.version_number }}
                          </el-tag>
                        </div>
                      </div>
                      
                      <div
                        class="group-header-right"
                        @click.stop
                      >
                        <el-button
                          v-hasPermi="['automation:web:manage:execute']"
                          type="success"
                          size="small"
                          :icon="VideoPlay"
                          @click="handleBatchExecute(group.items)"
                        >
                          批量执行
                        </el-button>
                        <el-button
                          v-hasPermi="['automation:web:manage:add']"
                          type="primary"
                          size="small"
                          :icon="Plus"
                          @click="openCreateModal(group.info)"
                        >
                          添加项目
                        </el-button>
                      </div>
                    </div>
                  </template>
                  
                  <el-table
                    :data="group.items"
                    style="width: 100%"
                    :row-class-name="tableRowClassName"
                    border
                    stripe
                  >
                    <el-table-column
                      label="ID"
                      width="80"
                    >
                      <template #default="scope">
                        {{ scope.$index + 1 }}
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="level"
                      label="优先级"
                      width="80"
                    >
                      <template #default="scope">
                        <el-tag
                          size="small"
                          :type="getLevelType(scope.row.level)"
                        >
                          {{ scope.row.level || 'P0' }}
                        </el-tag>
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="process_name"
                      label="流程名称"
                      width="250"
                    />
                    <el-table-column
                      prop="environment"
                      label="环境"
                      width="90"
                    >
                      <template #default="scope">
                        <el-tag size="small">
                          {{ scope.row.environment }}
                        </el-tag>
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="des_status"
                      label="状态"
                      width="80"
                    >
                      <template #default="scope">
                        <el-tag
                          size="small"
                          :type="scope.row.des_status === '完成' ? 'success' : 'primary'"
                        >
                          {{ scope.row.des_status || '进行中' }}
                        </el-tag>
                      </template>
                    </el-table-column>
                    
                    <el-table-column
                      prop="created_by"
                      label="创建人"
                      width="80"
                    />
                    <el-table-column
                      prop="start_time"
                      label="预计开始"
                      width="120"
                    >
                      <template #default="scope">
                        {{ scope.row.start_time ? scope.row.start_time.substring(0, 10) : '-' }}
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="end_time"
                      label="预计结束"
                      width="120"
                    >
                      <template #default="scope">
                        {{ scope.row.end_time ? scope.row.end_time.substring(0, 10) : '-' }}
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="status"
                      label="最近状态"
                      width="100"
                    >
                      <template #default="scope">
                        <div style="display: flex; align-items: center">
                          <el-icon
                            v-if="scope.row.status === 'Running'"
                            class="is-loading"
                            style="margin-right: 5px"
                          >
                            <Loading />
                          </el-icon>
                          <el-tag :type="getStatusType(scope.row.status)">
                            {{ scope.row.status || '待执行' }}
                          </el-tag>
                        </div>
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="updated_at"
                      label="更新时间"
                      width="160"
                    />
                    
                    <el-table-column
                      label="操作"
                      fixed="right"
                      width="380"
                    >
                      <template #default="scope">
                        <el-button
                          v-hasPermi="['automation:web:manage:execute']"
                          link
                          type="primary"
                          size="small"
                          @click="handleExecute(scope.row)"
                        >
                          执行测试
                        </el-button>
                        <el-button
                          v-hasPermi="['automation:web:manage:edit']"
                          link
                          type="primary"
                          size="small"
                          @click="handleTestConnection(scope.row)"
                        >
                          测试连接
                        </el-button>
                        <el-button
                          v-hasPermi="['automation:web:manage:code']"
                          link
                          type="primary"
                          size="small"
                          @click="handleCodeManage(scope.row)"
                        >
                          代码管理
                        </el-button>
                        <el-button
                          v-hasPermi="['automation:web:manage:edit']"
                          link
                          type="primary"
                          size="small"
                          @click="handleEdit(scope.row)"
                        >
                          编辑
                        </el-button>
                        <el-button
                          v-hasPermi="['automation:web:manage:query']"
                          link
                          type="primary"
                          size="small"
                          @click="handleHistory(scope.row)"
                        >
                          执行记录
                        </el-button>
                        <el-button
                          v-hasPermi="['automation:web:manage:remove']"
                          link
                          type="danger"
                          size="small"
                          @click="handleDelete(scope.row)"
                        >
                          删除
                        </el-button>
                      </template>
                    </el-table-column>
                  </el-table>
                </el-collapse-item>
              </el-collapse>
            </div>
          </div>

          <CommonPagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :total="total"
            @change="fetchProjects"
          />
        </div>
      </el-main>
    </el-container>

    <!-- Modals -->
    <AutomationProjectModal 
      v-model:visible="modalVisible" 
      :project-data="currentProject"
      @submit-success="fetchProjects"
    />

    <TestConnectionModal
      v-model="testConnectionVisible"
      :urls="testUrls"
    />

    <CodeEditorModal
      v-model="codeEditorVisible"
      :project-id="currentCodeProjectId"
      @saved="handleCodeSaved"
    />

    <ExecutionHistoryDrawer
      v-model:visible="historyVisible"
      :project-id="currentHistoryProjectId"
      :process-name="currentHistoryProcessName"
    />
  </div>
</template>

<script setup>
import { ref, onMounted, computed, onBeforeUnmount } from 'vue'
import { Plus, VideoPlay, ArrowRight, ArrowDown, Monitor, Platform, Connection, CollectionTag, InfoFilled, Loading, Search, Refresh, Menu, Clock, CircleCheck, CircleClose, Briefcase, Filter, CirclePlus } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import axios from 'axios'
import { getProjectOptions, getEnumValues } from '@/api/AutomationPlatform/WebAutomation/ProductManagement'
import '@/assets/css/AutomationPlatform/WebAutomation/AutomationManagementView.css'

const processOptions = ref([])

const fetchProcessOptions = async () => {
  try {
    const res = await axios.get('/api/automation/management/test_projects/options')
    if (res.data.code === 200) {
      processOptions.value = res.data.data
    }
  } catch (e) {
    console.error(e)
  }
}

import AutomationProjectModal from './components/AutomationProjectModal.vue'
import ExecutionHistoryDrawer from './components/ExecutionHistoryDrawer.vue'
import TestConnectionModal from './components/TestConnectionModal.vue'
import CodeEditorModal from './components/CodeEditorModal.vue'
import CommonPagination from '@/components/CommonPagination.vue'

import { getStatusType } from '@/utils/format'

import { useUserStore } from '@/store/Auth/user'

const tableRowClassName = ({ row }) => {
  if (row.end_time) {
    const today = new Date()
    today.setHours(0, 0, 0, 0)
    
    const endTime = new Date(row.end_time)
    endTime.setHours(0, 0, 0, 0)
    
    if (today > endTime) {
      return 'expired-row'
    }
  }
  return ''
}

const getLevelType = (level) => {
  switch (level) {
    case 'P0': return 'danger'
    case 'P1': return 'warning'
    case 'P2': return 'primary'
    case 'P3': return 'info'
    default: return 'info'
  }
}

const loading = ref(false)
const projectList = ref([])
const groupedProjects = ref({})
const activeNames = ref([])
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)
const activeMenu = ref('all')
const currentTitle = ref('所有项目')
const statistics = ref({
  all: 0,
  pending: 0,
  running: 0,
  passed: 0,
  failed: 0,
  products: []
})

// Modal States
const modalVisible = ref(false)
const currentProject = ref(null)

// Search Filters
const queryParams = ref({
  product_names: [],
  process_name: [], // Changed to array for multiple selection
  status: [],
  environment: '',
  level: [],
  des_status: [],
  created_by: [],
  start_time: '',
  end_time: ''
})
const productOptions = ref([])
const envOptions = ref([])
const creatorOptions = ref([])

// Test Connection & Code Editor States
const testConnectionVisible = ref(false)
const testUrls = ref([])
const codeEditorVisible = ref(false)
const currentCodeProjectId = ref(null)

// History Drawer States
const historyVisible = ref(false)
const currentHistoryProjectId = ref(null)
const currentHistoryProcessName = ref('')

// Polling interval
const POLLING_INTERVAL = 3000
let pollingTimer = null
const pollingProjects = ref(new Set())

onMounted(() => {
  fetchFilterOptions()
  fetchProcessOptions()
  fetchProjects()
  fetchStatistics()
  // Start global polling checker
  pollingTimer = setInterval(checkPollingProjects, POLLING_INTERVAL)
})

const fetchStatistics = async () => {
  try {
    const res = await axios.get('/api/automation/management/statistics')
    if (res.data.code === 200) {
      statistics.value = res.data.data
    }
  } catch (e) {
    console.error('Fetch statistics error', e)
  }
}

const handleMenuSelect = (index) => {
  if (activeMenu.value === index) return
  activeMenu.value = index
  currentPage.value = 1
  
  // Reset specific filters
  queryParams.value.status = []
  queryParams.value.product_names = []
  
  if (index === 'all') {
    currentTitle.value = '所有项目'
  } else if (index.startsWith('status-')) {
    const statusMap = {
      'status-pending': '待执行',
      'status-running': 'Running',
      'status-passed': 'passed', // Need to confirm if DB uses 'passed' or 'Success'
      'status-failed': 'failed'
    }
    const status = statusMap[index]
    if (status) {
      queryParams.value.status = [status]
      // Update title based on selection
      if (status === '待执行') currentTitle.value = '待执行项目'
      else if (status === 'Running') currentTitle.value = '进行中项目'
      else if (status === 'passed') currentTitle.value = '成功项目'
      else if (status === 'failed') currentTitle.value = '失败项目'
    }
  } else if (index.startsWith('product-')) {
    const productName = index.replace('product-', '')
    queryParams.value.product_names = [productName]
    currentTitle.value = productName
  }
  
  fetchProjects()
}

const handleRefresh = () => {
  fetchProjects()
  fetchStatistics()
}

const fetchFilterOptions = async () => {
  try {
    const res = await getProjectOptions()
    if (res.code === 200) {
      productOptions.value = res.data.product_names
    }
    const envRes = await getEnumValues('environment')
    if (envRes.code === 200) {
      envOptions.value = envRes.data
    }
    // Fetch creator options
    const creatorRes = await axios.get('/api/automation/management/test_projects/creators')
    if (creatorRes.data.code === 200) {
      creatorOptions.value = creatorRes.data.data
    }
  } catch (e) {
    console.error(e)
  }
}

const handleSearch = () => {
  currentPage.value = 1
  fetchProjects()
}

const resetQuery = () => {
  queryParams.value = {
    product_names: [],
    process_name: [],
    status: [],
    environment: '',
    level: [],
    des_status: [],
    created_by: [],
    start_time: '',
    end_time: ''
  }
  activeMenu.value = 'all'
  currentTitle.value = '所有项目'
  handleSearch()
}

onBeforeUnmount(() => {
  if (pollingTimer) clearInterval(pollingTimer)
})

const checkPollingProjects = async () => {
  if (pollingProjects.value.size === 0) return
  
  // 我们可以通过批量查询ID来优化这一点，但现在让我们安静地重新获取列表
  // 或者获取特定项目的状态。
  // 鉴于API结构，再次获取列表最简单，但可能会很 heavy。
  // 更好的方法：调用 fetchProjects 但添加一个标志来不显示全局加载
  // 然而，由于我们需要在不刷新整个表格UI（闪烁）的情况下更新特定行，
  // 让我们尝试在原地更新数据。
  
  try {
    const params = {
      page: currentPage.value, 
      page_size: pageSize.value,
      ...queryParams.value
    }
    // Handle array params for comma-separated values
    if (params.product_names && params.product_names.length > 0) {
      params.product_names = params.product_names.join(',')
    }
    if (params.process_name && params.process_name.length > 0) {
      params.process_name = params.process_name.join(',')
    }
    if (params.status && params.status.length > 0) {
      params.status = params.status.join(',')
    }
    if (params.level && params.level.length > 0) {
      params.level = params.level.join(',')
    }
    if (params.des_status && params.des_status.length > 0) {
      params.des_status = params.des_status.join(',')
    }
    if (params.created_by && params.created_by.length > 0) {
      params.created_by = params.created_by.join(',')
    }
    
    const res = await axios.get('/api/automation/management/test_projects', { params })
    
    if (res.data.code === 200) {
      const newList = res.data.data.list
      
      // 更新本地数据
      // 我们需要将新状态映射到 groupedProjects 中的现有行
      
      // 遍历所有组
      for (const groupKey in groupedProjects.value) {
        const group = groupedProjects.value[groupKey]
        
        group.items.forEach(item => {
           // 查找新列表中对应的项
           const newItem = newList.find(n => n.id === item.id)
           if (newItem) {
             // 如果状态从Running更改为其他状态，从轮询中移除 并更新状态和时间
             if (item.status === 'Running' && newItem.status !== 'Running') {
               pollingProjects.value.delete(item.id)
               item.status = newItem.status
               item.updated_at = newItem.updated_at
               // 可选：显示通知
               ElMessage.success(`${item.process_name} 测试完成: ${newItem.status}`)
             } else if (newItem.status === 'Running') {
               // 如果状态仍为Running，继续轮询
               pollingProjects.value.add(item.id)
               item.status = newItem.status
             }
           }
        })
      }
      
      // 清除轮询集中不再在当前页面的项目
      // （简化逻辑：只保留我们跟踪的项目，其他项目将在下一周期被忽略）
    }
  } catch (e) {
    console.error("Polling error", e)
  }
}


const fetchProjects = async () => {
  loading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value,
      ...queryParams.value
    }
    // Handle array params for comma-separated values
    if (params.product_names && params.product_names.length > 0) {
      params.product_names = params.product_names.join(',')
    }
    if (params.process_name && params.process_name.length > 0) {
      params.process_name = params.process_name.join(',')
    }
    if (params.status && params.status.length > 0) {
      params.status = params.status.join(',')
    }
    if (params.level && params.level.length > 0) {
      params.level = params.level.join(',')
    }
    if (params.des_status && params.des_status.length > 0) {
      params.des_status = params.des_status.join(',')
    }
    if (params.created_by && params.created_by.length > 0) {
      params.created_by = params.created_by.join(',')
    }
    
    // Remove empty date params
    if (!params.start_time) delete params.start_time
    if (!params.end_time) delete params.end_time

    const res = await axios.get('/api/automation/management/test_projects', { params })
    if (res.data.code === 200) {
      projectList.value = res.data.data.list
      total.value = res.data.data.total
      groupProjects(projectList.value)
    }
  } catch (error) {
    console.error('Fetch projects error', error)
    // 如果返回404，意味着后端路由未就绪
    if (error.response && error.response.status === 404) {
       ElMessage.warning('后端接口尚未就绪，无法获取项目列表')
    } else {
       ElMessage.error('获取项目列表失败')
    }
  } finally {
    loading.value = false
  }
}



const groupProjects = (list) => {
  const groups = {}
  list.forEach(item => {
    // 基本分组逻辑，支持 project_info 中的 product_package_name
    let groupKey = '未分类'
    let groupTitle = '未分类'
    
    const projectInfo = item.project_info || {}
    
    if (projectInfo.product_package_name) {
       groupTitle = projectInfo.product_package_name
       // 使用包名+产品ID作为唯一key，解决同包名不同ID分组问题
       groupKey = projectInfo.product_id ? `${groupTitle}_${projectInfo.product_id}` : groupTitle
    } else if (item.product_package_names) {
      let names = item.product_package_names
      // Handle both string (JSON or comma-separated) and array formats
      if (Array.isArray(names)) {
        if (names.length > 0) {
          groupTitle = names[0]
          groupKey = groupTitle
        }
      } else if (typeof names === 'string') {
        if (names.startsWith('[') && names.endsWith(']')) {
           try {
             const parsed = JSON.parse(names)
             if (Array.isArray(parsed) && parsed.length > 0) {
               groupTitle = parsed[0]
               groupKey = groupTitle
             }
           } catch(e) {}
        } else {
          groupTitle = names.split(',')[0]
          groupKey = groupTitle
        }
      }
    } else if (item.product_ids) {
       groupTitle = `Product ${item.product_ids}`
       groupKey = groupTitle
    }

    if (!groups[groupKey]) {
      groups[groupKey] = { 
        items: [],
        info: projectInfo,
        title: groupTitle,
        isExpanded: false
      }
    }
    groups[groupKey].items.push(item)
    
    if (Object.keys(groups[groupKey].info).length === 0 && Object.keys(projectInfo).length > 0) {
        groups[groupKey].info = projectInfo
    }
  })
  groupedProjects.value = groups
}

const handleTestConnection = (row) => {
  let addresses = []
  
  // 优先使用测试案例的地址
  let rawAddress = row.product_address
  
  // 如果为空，尝试使用产品信息的地址
  if (!rawAddress && row.project_info && row.project_info.product_address) {
    rawAddress = row.project_info.product_address
  }
  
  if (rawAddress) {
    try {
      // 尝试解析 JSON 数组
      if (rawAddress.trim().startsWith('[') && rawAddress.trim().endsWith(']')) {
         addresses = JSON.parse(rawAddress)
      } else {
         // 逗号分隔
         addresses = rawAddress.split(',').map(s => s.trim()).filter(s => s)
      }
    } catch (e) {
      // 失败则作为单个地址
      addresses = [rawAddress]
    }
  }
  
  if (addresses.length === 0) {
    ElMessage.warning('未找到有效的产品地址')
    return
  }
  
  testUrls.value = addresses
  testConnectionVisible.value = true
}

const handleCodeManage = (row) => {
  currentCodeProjectId.value = row.id
  codeEditorVisible.value = true
}

const handleCodeSaved = () => {
  fetchProjects() // 强制刷新
}

const openCreateModal = (info) => {
  if (info && info.product_package_name) {
     // 预填充产品信息（如果有）
     // 提取产品地址
     let addresses = info.product_address;
     
     currentProject.value = {
        product_ids: [info.id], // UI 预选择产品
        system: info.system_type,
        product_type: info.product_type,
        environment: info.environment,
        product_address: addresses, // 直接传递地址
        product_package_names: info.product_package_name
     }
  } else {
    currentProject.value = null
  }
  modalVisible.value = true
}

const handleEdit = (row) => {
  // 使用 JSON 序列化进行深拷贝，断开与表格数据的引用关联，防止编辑未保存时污染表格数据
  currentProject.value = JSON.parse(JSON.stringify(row))
  modalVisible.value = true
}

const handleDelete = (row) => {
  ElMessageBox.confirm(`确定要删除自动化项目 "${row.process_name}" 吗？`, '警告', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(async () => {
    try {
      const res = await axios.delete(`/api/automation/management/test_projects/${row.id}`)
      if (res.data.code === 200) {
        ElMessage.success('删除成功')
        fetchProjects()
      } else {
        ElMessage.error(res.data.message || '删除失败')
      }
    } catch (error) {
      ElMessage.error('删除失败')
    }
  }).catch(() => {})
}

const handleExecute = async (row) => {
  try {
    // 更新状态为 Running
    row.status = 'Running'
    pollingProjects.value.add(row.id)
    
    // 获取当前用户信息 (优先从Pinia Store获取，其次localStorage，最后默认)
    const userStore = useUserStore()
    let username = userStore.name
    console.log("当前用户信息:", userStore)
    console.log("当前用户名:", username)
    
    if (!username) {
        const localUser = JSON.parse(localStorage.getItem('user') || '{}')
        username = localUser.username || 'admin'
    }
    
    // ElMessage.info(`开始执行: ${row.process_name}`)
    // Trigger execution API
    const res = await axios.post(`/api/automation/management/test_projects/${row.id}/execute`, {
      executed_by: username
    })
    if (res.data.code === 200) {
      ElMessage.success(`开始执行: ${row.process_name}`)
      // 不刷新整个列表，仅保持轮询状态
    } else {
      ElMessage.error(res.data.message || '执行失败')
      row.status = 'Failed' // 失败状态
      pollingProjects.value.delete(row.id)
    }
  } catch (error) {
    ElMessage.error('触发执行失败')
    row.status = 'Failed'
    pollingProjects.value.delete(row.id)
  }
}

const handleBatchExecute = (items) => {
  if (!items || items.length === 0) return
  ElMessageBox.confirm(`确定要批量执行这 ${items.length} 个项目吗？`, '批量执行', {
     confirmButtonText: '执行',
     cancelButtonText: '取消'
  }).then(async () => {
     let successCount = 0
     // 获取当前用户信息 (优先从Pinia Store获取，其次localStorage，最后默认)
     const userStore = useUserStore()
     let username = userStore.name
     
     if (!username) {
         const localUser = JSON.parse(localStorage.getItem('user') || '{}')
         username = localUser.username || 'admin'
     }
     
     for (const item of items) {
       try {
         await axios.post(`/api/automation/management/test_projects/${item.id}/execute`, {
           executed_by: username
         })
         successCount++
       } catch (e) {
         console.error(e)
       }
     }
     ElMessage.success(`已触发 ${successCount} 个项目的执行`)
     fetchProjects()
  }).catch(() => {})
}

const handleHistory = (row) => {
  currentHistoryProjectId.value = row.id
  currentHistoryProcessName.value = row.process_name
  historyVisible.value = true
}

</script>

<style scoped>
.automation-management-container {
  padding: 20px;
  background-color: #f5f7fa;
  min-height: 100vh;
}

.header-actions {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 24px;
  padding: 0 4px;
}

.group-section-collapse {
  padding: 0 4px;
}

.group-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  cursor: pointer;
  padding: 14px 20px 14px 16px;
  transition: background-color 0.2s ease;
  border-radius: 0;
  background-color: transparent;
}

.group-header-left {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.group-title {
  font-weight: 700;
  font-size: 15px;
  color: #303133;
  letter-spacing: 0.3px;
}

.project-info-tags {
  display: flex;
  align-items: center;
  margin-left: 12px;
  flex-wrap: wrap;
  gap: 6px;
}

/* 属性标签 - 半透明风格，不喧宾夺主 */
.info-tag {
  border: none;
  height: auto;
  padding: 3px 10px;
  line-height: 1.5;
  font-size: 12px;
  border-radius: 4px;
}

/* 给不同类型标签设置区分度高的底色 */
.info-tag.el-tag--primary {
  background-color: #ecf5ff;
  color: #409eff;
}
.info-tag.el-tag--warning {
  background-color: #fdf6ec;
  color: #e6a23c;
}
.info-tag.el-tag--success {
  background-color: #f0f9eb;
  color: #67c23a;
}
.info-tag.el-tag--info {
  background-color: #f4f4f5;
  color: #909399;
}

.info-tag :deep(.el-tag__content) {
  display: flex;
  align-items: center;
}

.info-tag .el-icon {
  margin-right: 4px;
  font-size: 13px;
}

.collapse-icon {
  color: #909399;
  font-size: 13px;
  transition: transform 0.3s;
  flex-shrink: 0;
}

.content-wrapper {
  background-color: transparent;
  box-shadow: none;
  padding-top: 0;
}

/* ====== Element Plus 折叠面板深度覆写 ====== */
:deep(.el-collapse) {
  border: none;
  background-color: transparent;
}

:deep(.el-collapse-item) {
  margin-bottom: 20px;
  border: 1px solid #e8ecf1;
  border-radius: 10px;
  background-color: #fff;
  box-shadow: 0 2px 8px rgba(0, 0, 0, 0.04);
  overflow: hidden;
  transition: box-shadow 0.3s ease, border-color 0.3s ease;
}

:deep(.el-collapse-item:hover) {
  box-shadow: 0 4px 16px rgba(64, 158, 255, 0.1);
  border-color: #c6defe;
}

:deep(.el-collapse-item__header) {
  background-color: #fff;
  padding: 0;
  height: auto;
  line-height: normal;
  border-bottom: 1px solid #ebeef5;
}

:deep(.el-collapse-item__wrap) {
  border-bottom: none;
}

:deep(.el-collapse-item__arrow) {
  display: none;
}

:deep(.el-collapse-item__content) {
  padding-bottom: 0;
  background-color: #fafbfc;
}

.custom-collapse-header {
  width: 100%;
  border-left: 4px solid #409eff;
}

/* ====== 表格深度覆写 ====== */
:deep(.el-table) {
  border-radius: 0;
  --el-table-border-radius-base: 0px;
}

:deep(.el-table th.el-table__cell) {
  background-color: #f2f6fc !important;
  color: #4a5568 !important;
  font-weight: 600;
  font-size: 13px;
  border-bottom: 2px solid #e2e8f0;
}

:deep(.el-table th.el-table__cell:first-child) {
  border-top-left-radius: 0;
}

:deep(.el-table th.el-table__cell:last-child) {
  border-top-right-radius: 0;
}

:deep(.expired-row) {
  --el-table-tr-bg-color: var(--el-color-danger-light-9);
}
</style>
