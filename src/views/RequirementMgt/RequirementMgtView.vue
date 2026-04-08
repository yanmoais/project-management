<template>
  <div class="requirement-mgt-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>需求分类</span>
        </div>
        <el-menu
          :default-active="activeMenu"
          class="el-menu-vertical"
          :border="false"
        >
          <el-menu-item
            index="all"
            @click="handleMenuSelect('all')"
          >
            <el-icon><Menu /></el-icon>
            <span>所有需求</span>
            <span class="badge">{{ statistics.all }}</span>
          </el-menu-item>
          <el-menu-item
            index="unclassified"
            @click="handleMenuSelect('unclassified')"
          >
            <el-icon><Box /></el-icon>
            <span>未分类</span>
            <span class="badge">{{ statistics.unclassified }}</span>
          </el-menu-item>
          <el-menu-item
            index="product"
            @click="handleMenuSelect('product')"
          >
            <el-icon><Reading /></el-icon>
            <span>产品需求</span>
            <span class="badge">{{ statistics.product }}</span>
          </el-menu-item>
          <el-menu-item
            index="tech"
            @click="handleMenuSelect('tech')"
          >
            <el-icon><Monitor /></el-icon>
            <span>技术需求</span>
            <span class="badge">{{ statistics.tech }}</span>
          </el-menu-item>
          <el-menu-item
            index="bug"
            @click="handleMenuSelect('bug')"
          >
            <el-icon><CircleClose /></el-icon>
            <span>缺陷需求</span>
            <span class="badge">{{ statistics.bug }}</span>
          </el-menu-item>
          <el-menu-item
            index="follow"
            @click="handleMenuSelect('follow')"
          >
            <el-icon><Star /></el-icon>
            <span>我的关注</span>
            <span class="badge">{{ statistics.follow }}</span>
          </el-menu-item>
          <el-menu-item
            index="recent"
            @click="handleMenuSelect('recent')"
          >
            <el-icon><Clock /></el-icon>
            <span>最近查看</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>项目归属</span>
        </div>
        <el-menu 
          :default-active="activeMenu"
          class="el-menu-vertical"
        >
          <el-menu-item 
            v-for="proj in statistics.projects" 
            :key="proj.project_id" 
            :index="'project-' + proj.project_id"
            @click="handleMenuSelect('project-' + proj.project_id)"
          >
            <el-icon><Briefcase /></el-icon>
            <span>{{ proj.project_name }}</span>
            <span class="badge">{{ proj.count }}</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            v-hasPermi="['requirement:requirement:add']"
            text
            class="quick-action-btn"
            @click="handleCreate"
          >
            <el-icon class="mr-2 text-primary">
              <CirclePlus />
            </el-icon>
            新建需求
          </el-button>
          <el-button
            text
            class="quick-action-btn"
            @click="openFilterDrawer"
          >
            <el-icon class="mr-2 text-info">
              <Filter />
            </el-icon>
            高级筛选
          </el-button>
          <el-button
            v-hasPermi="['requirement:requirement:export']"
            text
            class="quick-action-btn"
            @click="handleExportLocal"
          >
            <el-icon class="mr-2 text-success">
              <Download />
            </el-icon>
            导出数据
          </el-button>
        </div>
      </el-aside>

      <!-- 右侧主内容 -->
      <el-main class="right-content">
        <div
          v-loading="store.loading || isStatusLoading"
          class="unified-content"
        >
          <div class="header-top">
            <div class="header-left">
              <el-tag
                type="primary"
                effect="plain"
                round
              >
                全部
              </el-tag>
              <span class="total-count">共 {{ store.total }} 个需求</span>
            </div>
            <div class="header-right">
              <el-button
                v-hasPermi="['requirement:requirement:add']"
                type="primary"
                @click="handleCreate"
              >
                <el-icon class="mr-1">
                  <Plus />
                </el-icon>创建需求
              </el-button>
              <el-dropdown
                v-hasPermi="['requirement:requirement:remove', 'requirement:requirement:edit', 'requirement:requirement:export']"
                trigger="click"
              >
                <el-button>
                  <el-icon class="mr-1">
                    <More />
                  </el-icon>更多操作
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item v-if="checkPermission(['requirement:requirement:remove'])">
                      批量删除
                    </el-dropdown-item>
                    <el-dropdown-item v-if="checkPermission(['requirement:requirement:edit'])">
                      批量编辑
                    </el-dropdown-item>
                    <el-dropdown-item
                      v-if="checkPermission(['requirement:requirement:export'])"
                      divided
                    >
                      导出Excel
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
              
              <ViewSwitcher
                v-model="store.viewMode"
              />

              <div class="icon-actions">
                <el-button
                  circle
                  text
                  @click="fetchDataAndStatus"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
                <el-button
                  circle
                  text
                  @click="openFieldSettings"
                >
                  <el-icon><Setting /></el-icon>
                </el-button>
              </div>
            </div>
          </div>

          <!-- 筛选区域 -->
          <div class="filter-bar-unified">
            <el-row :gutter="12">
              <el-col :span="3">
                <div class="filter-item">
                  <span class="label">需求类型</span>
                  <el-select
                    v-model="store.filters.type"
                    placeholder="全部类型"
                    clearable
                  >
                    <el-option
                      label="产品需求"
                      value="product"
                    />
                    <el-option
                      label="技术需求"
                      value="tech"
                    />
                    <el-option
                      label="缺陷需求"
                      value="bug"
                    />
                    <el-option
                      v-show="store.filters.type === 'unclassified'"
                      label="未分类"
                      value="unclassified"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">需求状态</span>
                  <el-select
                    v-model="store.filters.status"
                    placeholder="全部状态"
                    clearable
                    filterable
                  >
                    <el-option 
                      v-for="item in combinedStatusOptions" 
                      :key="item.value" 
                      :label="item.label" 
                      :value="item.value" 
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="3">
                <div class="filter-item">
                  <span class="label">优先级</span>
                  <el-select
                    v-model="store.filters.priority"
                    placeholder="全部优先级"
                    clearable
                  >
                    <el-option
                      label="高"
                      value="high"
                    />
                    <el-option
                      label="中"
                      value="medium"
                    />
                    <el-option
                      label="低"
                      value="low"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">负责人</span>
                  <el-select
                    v-model="store.filters.assignee"
                    placeholder="全部负责人"
                    clearable
                    filterable
                  >
                    <el-option
                      v-for="item in userOptions"
                      :key="item.user_id"
                      :label="item.nickname || item.username"
                      :value="item.user_id"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="6">
                <div class="filter-item">
                  <span class="label">时间范围</span>
                  <el-date-picker
                    v-model="dateRange"
                    type="daterange"
                    range-separator="-"
                    start-placeholder="开始日期"
                    end-placeholder="结束日期"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                    clearable
                    @change="handleDateRangeChange"
                  />
                </div>
              </el-col>
              <el-col class="filter-actions">
                <el-button @click="handleResetFilters">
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
          </div>

          <el-table
            v-if="store.viewMode === 'list'"
            :data="store.data"
            style="width: 100%"
            row-key="req_id"
            default-expand-all
            :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
            :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
            @selection-change="store.handleSelectionChange"
          >
            <el-table-column
              type="selection"
              width="55"
            />
            <template
              v-for="key in activeReqFields"
              :key="key"
            >
              <el-table-column
                v-if="key === 'req_id'"
                prop="req_id"
                :label="getReqFieldLabel(key)"
                width="150"
                sortable
              >
                <template #default="{ row }">
                  {{ row.req_code || row.req_id }}
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'title'"
                :label="getReqFieldLabel(key)"
                width="450"
              >
                <template #default="{ row }">
                  <div
                    class="title-cell"
                    style="cursor: pointer; display: flex; align-items: center;"
                    :style="{ paddingLeft: row.parent_id ? '30px' : '0' }"
                    @click="openDetail(row)"
                  >
                    <el-tag
                      :type="getRequirementTypeType(row.type) || 'info'"
                      size="small"
                      effect="light"
                      class="mr-2"
                    >
                      {{ getRequirementTypeLabel(row.type) }}
                    </el-tag>
                    <span class="title-text hover:text-primary">{{ row.title }}</span>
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
                v-else-if="key === 'project_id'"
                prop="project_id"
                :label="getReqFieldLabel(key)"
                width="150"
                show-overflow-tooltip
              >
                <template #default="{ row }">
                  {{ getProjectName(row.project_id) || '-' }}
                </template>
              </el-table-column>
              
              <el-table-column
                v-else-if="key === 'release_names'"
                :label="getReqFieldLabel(key)"
                min-width="380"
              >
                <template #default="{ row }">
                  {{ row.release_names || '-' }}
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'priority'"
                prop="priority"
                :label="getReqFieldLabel(key)"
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
                v-else-if="key === 'status'"
                prop="status"
                :label="getReqFieldLabel(key)"
                width="150"
              >
                <template #default="{ row }">
                  <el-tag
                    :type="getStatusType(row.status, row.is_sub) || 'info'"
                    effect="plain"
                  >
                    {{ getStatusLabel(row.status, row.is_sub) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'assignee_id'"
                prop="assignee_id"
                :label="getReqFieldLabel(key)"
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
                v-else-if="key === 'progress'"
                prop="progress"
                :label="getReqFieldLabel(key)"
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
                v-else-if="key === 'start_date'"
                prop="start_date"
                :label="getReqFieldLabel(key)"
                width="120"
                sortable
              />
              <el-table-column
                v-else-if="key === 'end_date'"
                prop="end_date"
                :label="getReqFieldLabel(key)"
                width="120"
                sortable
              />
              <el-table-column
                v-else-if="key === 'completed_at'"
                prop="completed_at"
                :label="getReqFieldLabel(key)"
                width="170"
                sortable
              >
                <template #default="{ row }">
                  {{ row.completed_at || '-' }}
                </template>
              </el-table-column>
              <!-- 实际开始时间列 -->
              <el-table-column
                v-else-if="key === 'started_at'"
                prop="started_at"
                :label="getReqFieldLabel(key)"
                width="170"
                sortable
              >
                <template #default="{ row }">
                  {{ row.started_at || '-' }}
                </template>
              </el-table-column>
              <!-- 动态角色字段列（key 格式: role__{role_key}） -->
              <el-table-column
                v-else-if="key.startsWith('role__')"
                :label="getReqFieldLabel(key)"
                width="160"
                show-overflow-tooltip
              >
                <template #default="{ row }">
                  {{ getDynamicRoleDisplay(row, key.replace('role__', '')) }}
                </template>
              </el-table-column>
            </template>
            <el-table-column
              label="操作"
              width="120"
              fixed="right"
            >
              <template #default="{ row }">
                <el-button
                  v-hasPermi="['requirement:requirement:edit']"
                  link
                  type="primary"
                  @click="openDetail(row)"
                >
                  <el-icon><Edit /></el-icon>
                </el-button>
                <el-button
                  v-hasPermi="['requirement:requirement:query']"
                  link
                  type="success"
                  @click="openDetail(row)"
                >
                  <el-icon><View /></el-icon>
                </el-button>
                <el-button
                  v-hasPermi="['requirement:requirement:remove']"
                  link
                  type="danger"
                  @click="handleDelete(row)"
                >
                  <el-icon><Delete /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <!-- 分组视图：按负责人分组，列字段跟随"设置显示字段"动态加载 -->
          <DataGroupView
            v-else-if="store.viewMode === 'group'"
            :data="store.data"
            group-by-key="assignee_id"
            group-label="负责人"
            :group-name-formatter="(val) => getUserName(val) || '未分配'"
            row-key="req_id"
          >
            <template #columns>
              <template
                v-for="key in activeReqFields"
                :key="key"
              >
                <!-- ID 列 -->
                <el-table-column
                  v-if="key === 'req_id'"
                  prop="req_id"
                  :label="getReqFieldLabel(key)"
                  width="150"
                  sortable
                >
                  <template #default="{ row }">
                    <span v-if="!row._is_group">{{ row.req_code || row.req_id }}</span>
                  </template>
                </el-table-column>
                <!-- 标题列 -->
                <el-table-column
                  v-else-if="key === 'title'"
                  :label="getReqFieldLabel(key)"
                  min-width="350"
                >
                  <template #default="{ row }">
                    <div
                      v-if="!row._is_group"
                      class="title-cell"
                      style="cursor: pointer; display: flex; align-items: center;"
                      @click="openDetail(row)"
                    >
                      <el-tag
                        :type="getRequirementTypeType(row.type) || 'info'"
                        size="small"
                        effect="light"
                        class="mr-2"
                      >
                        {{ getRequirementTypeLabel(row.type) }}
                      </el-tag>
                      <span class="title-text hover:text-primary">{{ row.title }}</span>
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
                <!-- 所属项目列 -->
                <el-table-column
                  v-else-if="key === 'project_id'"
                  prop="project_id"
                  :label="getReqFieldLabel(key)"
                  width="150"
                  show-overflow-tooltip
                >
                  <template #default="{ row }">
                    <span v-if="!row._is_group">{{ getProjectName(row.project_id) || '-' }}</span>
                  </template>
                </el-table-column>
                <!-- 发版计划列 -->
                <el-table-column
                  v-else-if="key === 'release_names'"
                  :label="getReqFieldLabel(key)"
                  min-width="280"
                >
                  <template #default="{ row }">
                    <span v-if="!row._is_group">{{ row.release_names || '-' }}</span>
                  </template>
                </el-table-column>
                <!-- 优先级列 -->
                <el-table-column
                  v-else-if="key === 'priority'"
                  prop="priority"
                  :label="getReqFieldLabel(key)"
                  width="120"
                >
                  <template #default="{ row }">
                    <el-tag
                      v-if="!row._is_group"
                      :type="getPriorityType(row.priority) || 'info'"
                      effect="dark"
                      size="small"
                    >
                      {{ PRIORITY_MAP[row.priority] || row.priority }}
                    </el-tag>
                  </template>
                </el-table-column>
                <!-- 状态列 -->
                <el-table-column
                  v-else-if="key === 'status'"
                  prop="status"
                  :label="getReqFieldLabel(key)"
                  width="120"
                >
                  <template #default="{ row }">
                    <el-tag
                      v-if="!row._is_group"
                      :type="getStatusType(row.status, row.is_sub) || 'info'"
                      effect="plain"
                    >
                      {{ getStatusLabel(row.status, row.is_sub) }}
                    </el-tag>
                  </template>
                </el-table-column>
                <!-- 负责人列 -->
                <el-table-column
                  v-else-if="key === 'assignee_id'"
                  prop="assignee_id"
                  :label="getReqFieldLabel(key)"
                  width="150"
                >
                  <template #default="{ row }">
                    <div
                      v-if="!row._is_group"
                      class="assignee-cell"
                    >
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
                <!-- 进度列 -->
                <el-table-column
                  v-else-if="key === 'progress'"
                  prop="progress"
                  :label="getReqFieldLabel(key)"
                  width="150"
                  align="center"
                >
                  <template #default="{ row }">
                    <div
                      v-if="!row._is_group"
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
                <!-- 预计开始列 -->
                <el-table-column
                  v-else-if="key === 'start_date'"
                  prop="start_date"
                  :label="getReqFieldLabel(key)"
                  width="120"
                  sortable
                >
                  <template #default="{ row }">
                    <span v-if="!row._is_group">{{ row.start_date || '-' }}</span>
                  </template>
                </el-table-column>
                <!-- 预计结束列 -->
                <el-table-column
                  v-else-if="key === 'end_date'"
                  prop="end_date"
                  :label="getReqFieldLabel(key)"
                  width="120"
                  sortable
                >
                  <template #default="{ row }">
                    <span v-if="!row._is_group">{{ row.end_date || '-' }}</span>
                  </template>
                </el-table-column>
                <!-- 实际完成时间列 -->
                <el-table-column
                  v-else-if="key === 'completed_at'"
                  prop="completed_at"
                  :label="getReqFieldLabel(key)"
                  width="170"
                  sortable
                >
                  <template #default="{ row }">
                    <span v-if="!row._is_group">{{ row.completed_at || '-' }}</span>
                  </template>
                </el-table-column>
                <!-- 实际开始时间列 -->
                <el-table-column
                  v-else-if="key === 'started_at'"
                  prop="started_at"
                  :label="getReqFieldLabel(key)"
                  width="170"
                  sortable
                >
                  <template #default="{ row }">
                    <span v-if="!row._is_group">{{ row.started_at || '-' }}</span>
                  </template>
                </el-table-column>
                <!-- 动态角色字段列 -->
                <el-table-column
                  v-else-if="key.startsWith('role__')"
                  :label="getReqFieldLabel(key)"
                  width="160"
                  show-overflow-tooltip
                >
                  <template #default="{ row }">
                    <span v-if="!row._is_group">{{ getDynamicRoleDisplay(row, key.replace('role__', '')) }}</span>
                  </template>
                </el-table-column>
              </template>
            </template>
            <template #actions>
              <el-table-column
                label="操作"
                width="120"
                fixed="right"
              >
                <template #default="{ row }">
                  <template v-if="!row._is_group">
                    <el-button
                      v-hasPermi="['requirement:requirement:edit']"
                      link
                      type="primary"
                      @click="openDetail(row)"
                    >
                      <el-icon><Edit /></el-icon>
                    </el-button>
                    <el-button
                      v-hasPermi="['requirement:requirement:query']"
                      link
                      type="success"
                      @click="openDetail(row)"
                    >
                      <el-icon><View /></el-icon>
                    </el-button>
                    <el-button
                      v-hasPermi="['requirement:requirement:remove']"
                      link
                      type="danger"
                      @click="handleDelete(row)"
                    >
                      <el-icon><Delete /></el-icon>
                    </el-button>
                  </template>
                </template>
              </el-table-column>
            </template>
          </DataGroupView>

          <!-- 卡片视图 -->
          <DataCardView
            v-else
            :data="store.data"
            title-field="title"
            id-field="req_id"
            :display-fields="cardDisplayFields"
            :field-formatters="cardFieldFormatters"
            :type-tag-map="REQUIREMENT_TYPE_COLOR_MAP"
            :priority-tag-map="{ high: 'danger', medium: 'warning', low: 'success' }"
            :status-tag-map="{}"
            :show-progress="true"
            row-key="req_id"
            @item-click="openDetail"
          />

          <CommonPagination
            v-model:current-page="store.currentPage"
            v-model:page-size="store.pageSize"
            :total="store.total"
            @change="handlePageChange"
          />
        </div>
      </el-main>
    </el-container>

    <!-- 新建需求抽屉 -->
    <el-drawer
      v-model="createDialogVisible"
      size="50%"
      :destroy-on-close="true"
      class="requirement-drawer"
    >
      <div class="drawer-content">
        <el-form
          :model="createForm"
          label-position="top"
          class="drawer-form"
        >
          <!-- 第一行：需求标题、需求类型 -->
          <el-row :gutter="20">
            <el-col :span="12">
              <el-form-item
                label="需求标题"
                required
              >
                <el-input 
                  v-model="createForm.title" 
                  placeholder="请输入需求标题" 
                />
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item
                label="需求类型"
                required
              >
                <el-select
                  v-model="createForm.type"
                  placeholder="请选择需求类型"
                  class="w-full"
                >
                  <el-option
                    label="产品需求 (Product)"
                    value="product"
                  />
                  <el-option
                    label="技术需求 (Tech)"
                    value="tech"
                  />
                  <el-option
                    label="缺陷需求 (Bug)"
                    value="bug"
                  />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>

          <!-- 第二行：需求描述 -->
          <el-row
            :gutter="20"
            style="margin-bottom: 75px;"
          >
            <el-col :span="24">
              <el-form-item label="需求描述">
                <div style="height: 300px; width: 100%;">
                  <QuillEditor 
                    v-model:content="createForm.description" 
                    content-type="html" 
                    theme="snow" 
                    toolbar="full" 
                  />
                </div>
              </el-form-item>
            </el-col>
          </el-row>
          <!-- 第三行：所属项目、所属模块 -->
          <el-row :gutter="20">
            <el-col :span="12">
              <el-form-item
                label="所属项目"
                required
              >
                <el-select
                  v-model="createForm.project_id"
                  placeholder="请选择所属项目"
                  class="w-full"
                >
                  <el-option 
                    v-for="item in projectOptions" 
                    :key="item.project_id" 
                    :label="item.project_name" 
                    :value="item.project_id" 
                  />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="所属模块">
                <el-select 
                  v-model="createForm.module_id" 
                  placeholder="请选择或输入模块" 
                  class="w-full" 
                  allow-create 
                  filterable
                >
                  <el-option 
                    v-for="item in moduleOptions" 
                    :key="item.module_id" 
                    :label="item.module_name" 
                    :value="item.module_id" 
                  />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>

          <!-- 第四行：优先级、需求状态 -->
          <el-row :gutter="20">
            <el-col :span="12">
              <el-form-item
                label="优先级"
                required
              >
                <el-select
                  v-model="createForm.priority"
                  placeholder="请选择"
                  class="w-full"
                >
                  <el-option
                    label="高"
                    value="high"
                  >
                    <span class="text-danger">高</span>
                  </el-option>
                  <el-option
                    label="中"
                    value="medium"
                  >
                    <span class="text-warning">中</span>
                  </el-option>
                  <el-option
                    label="低"
                    value="low"
                  >
                    <span class="text-success">低</span>
                  </el-option>
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item
                label="需求状态"
                required
              >
                <el-select
                  v-model="createForm.status"
                  placeholder="请选择（选择项目后加载工作流状态）"
                  class="w-full"
                >
                  <el-option
                    v-for="item in dynamicStatusOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>

          <!-- 第五行：负责人、预计开始、预计结束 -->
          <el-row :gutter="20">
            <el-col :span="8">
              <el-form-item
                label="负责人"
                required
              >
                <el-select
                  v-model="createForm.assignee_ids"
                  placeholder="请选择负责人"
                  multiple
                  collapse-tags
                  collapse-tags-tooltip
                  filterable
                  class="w-full"
                >
                  <el-option 
                    v-for="item in userOptions" 
                    :key="item.user_id" 
                    :label="item.nickname || item.username" 
                    :value="item.user_id" 
                  />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="8">
              <el-form-item label="预计开始日期">
                <el-date-picker
                  v-model="createForm.start_date"
                  type="date"
                  placeholder="年/月/日"
                  class="w-full"
                  style="width: 100%"
                />
              </el-form-item>
            </el-col>
            <el-col :span="8">
              <el-form-item label="预计结束日期">
                <el-date-picker
                  v-model="createForm.end_date"
                  type="date"
                  placeholder="年/月/日"
                  class="w-full"
                  style="width: 100%"
                />
              </el-form-item>
            </el-col>
          </el-row>

          <!-- 第六行：父需求、迭代版本 -->
          <el-row :gutter="20">
            <el-col :span="12">
              <el-form-item label="父需求">
                <el-select
                  v-model="createForm.parent_id"
                  filterable
                  remote
                  reserve-keyword
                  placeholder="输入ID或标题搜索"
                  :remote-method="fetchParentRequirements"
                  :loading="loadingParentReqs"
                  class="w-full"
                >
                  <el-option
                    v-for="item in parentRequirementOptions"
                    :key="item.req_id"
                    :label="`${item.req_id} - ${item.title}`"
                    :value="item.req_id"
                  />
                </el-select>
              </el-form-item>
            </el-col>
            <el-col :span="12">
              <el-form-item label="发版计划">
                <el-select
                  v-model="createForm.iteration_id"
                  placeholder="请选择发版计划"
                  class="w-full"
                  clearable
                >
                  <el-option
                    v-for="item in releasePlanOptions"
                    :key="item.release_id"
                    :label="item.release_name"
                    :value="item.release_id"
                  />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>

          <!-- 第七行：标签 -->
          <el-row :gutter="20">
            <el-col :span="24">
              <el-form-item label="标签">
                <el-select
                  v-model="createForm.tags"
                  multiple
                  filterable
                  allow-create
                  default-first-option
                  placeholder="请选择或输入标签"
                  class="w-full"
                >
                  <el-option
                    v-for="item in tagOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </el-select>
              </el-form-item>
            </el-col>
          </el-row>

          <!-- 第八行：附件 -->
          <el-row :gutter="20">
            <el-col :span="24">
              <el-form-item>
                <template #label>
                  <div class="flex items-center">
                    <span class="mr-2">附件</span>
                    <el-upload
                      v-model:file-list="fileList"
                      class="upload-demo-inline"
                      action="/api/system/file/upload"
                      multiple
                      :show-file-list="false"
                      :on-success="handleUploadSuccess"
                      :on-remove="handleRemoveFile"
                      accept=".xmind,.xls,.xlsx,.doc,.docx,.pdf,.png,.jpg,.jpeg,.txt"
                    >
                      <el-icon
                        class="upload-trigger-icon"
                        :size="25"
                      >
                        <Plus />
                      </el-icon>
                    </el-upload>
                  </div>
                </template>
                
                <div
                  v-if="fileList.length > 0"
                  class="attachment-list mt-2 w-full"
                >
                  <div 
                    v-for="(file, index) in fileList" 
                    :key="index" 
                    class="attachment-item" 
                    @click="previewFile(file)"
                  >
                    <div class="file-icon">
                      <el-icon
                        v-if="isImage(file.name)"
                        :size="20"
                        class="text-primary"
                      >
                        <Picture />
                      </el-icon>
                      <el-icon
                        v-else
                        :size="20"
                        class="text-info"
                      >
                        <Document />
                      </el-icon>
                    </div>
                    <div class="file-info flex-1">
                      <span
                        class="file-name"
                        :title="file.name"
                      >{{ file.name }}</span>
                    </div>
                    <el-icon
                      class="delete-btn"
                      @click.stop="handleRemoveFile(file)"
                    >
                      <Close />
                    </el-icon>
                  </div>
                </div>
              </el-form-item>
            </el-col>
          </el-row>
        </el-form>
      </div>
      <template #footer>
        <div class="drawer-footer">
          <el-button @click="createDialogVisible = false">
            取消
          </el-button>
          <el-button
            type="primary"
            @click="handleCreateSubmit"
          >
            创建需求
          </el-button>
        </div>
      </template>
    </el-drawer>

    <el-drawer
      v-model="detailDrawerVisible"
      :with-header="false"
      :size="drawerSize"
      class="requirement-drawer"
    >
      <div 
        class="drawer-resize-handle"
        @mousedown="startResize"
      />
      <div class="drawer-header-custom">
        <!-- Row 1: Status and ID -->
        <div class="header-row-1">
          <div class="header-status">
            <el-dropdown
              trigger="click"
              :disabled="!hasEditPermission"
              @command="handleStatusChange"
            >
              <el-button
                class="status-dropdown-btn"
                round
                :disabled="!hasEditPermission"
              >
                {{ getStatusLabel(currentDetail.status, currentDetail.is_sub) }}
                <el-icon class="el-icon--right">
                  <ArrowDown />
                </el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item 
                    v-for="(label, key) in currentStatusMap"
                    :key="key" 
                    :command="key"
                    :class="{ 'is-active-status': currentDetail.status === key }"
                  >
                    <div class="status-dropdown-item">
                      <span>{{ label }}</span>
                      <span
                        v-if="currentDetail.status === key"
                        class="current-tag"
                      >(当前)</span>
                    </div>
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
          <div class="header-id">
            ID: {{ currentDetail.req_code || currentDetail.sub_req_code || currentDetail.task_code }}
          </div>
        </div>

        <!-- 工作流流转操作按钮 -->
        <div
          v-if="availableTransitions.length > 0"
          class="workflow-actions"
          style="margin: 6px 0;"
        >
          <el-tooltip
            v-for="transition in availableTransitions"
            :key="transition.edge_id"
            :content="transition.hint"
            :disabled="!transition.hint"
            placement="top"
          >
            <el-button
              :type="getTransitionButtonType(transition.edge_type)"
              size="small"
              @click="onTransitionClick(transition)"
            >
              {{ transition.edge_label || transition.target_node_name }}
            </el-button>
          </el-tooltip>
          <!-- 软提示文案（显示在按钮下方） -->
          <div
            v-if="transitionHintText"
            class="transition-hint"
            style="color: #E6A23C; font-size: 12px; margin-top: 4px;"
          >
            <el-icon style="vertical-align: middle; margin-right: 2px;">
              <WarningFilled />
            </el-icon>
            {{ transitionHintText }}
          </div>
        </div>

        <el-divider style="margin: 8px 0;" />
        
        <!-- Row 2: Type, Title, Actions -->
        <div class="header-row-2 flex items-center">
          <el-tag
            :type="getRequirementTypeType(currentDetail.type) || 'info'"
            size="small"
            class="mr-2"
            effect="light"
          >
            {{ getRequirementTypeLabel(currentDetail.type) }}
          </el-tag>
          <h2 class="header-title mr-4">
            {{ currentDetail.title }}
          </h2>
          <div class="header-actions">
            <el-button
              link
              @click="toggleStar"
            >
              <el-icon
                :class="{'text-warning': currentDetail.is_followed}"
                size="15"
              >
                <Star />
              </el-icon>
            </el-button>
            <el-button
              link
              @click="copyLink"
            >
              <el-icon size="20">
                <Link />
              </el-icon>
            </el-button>
          </div>
        </div>
      </div>

      <div class="drawer-content mt-2">
        <div class="form-layout">
          <!-- 左侧：详细信息 -->
          <div class="form-left">
            <el-tabs
              v-model="activeTab"
              class="detail-tabs"
            >
              <el-tab-pane
                label="详细信息"
                name="detail"
              >
                <div class="detail-tab-scroll">
                  <div class="detail-section">
                    <h3 class="section-title">
                      描述
                    </h3>
                    <RichTextRenderer
                      class="detail-text"
                      :html="currentDetail.description || '暂无描述'"
                    />
                  </div>
                  
                  <div class="detail-section mt-6">
                    <div class="flex items-center mb-2">
                      <h3 class="section-title mb-0 mr-2">
                        附件
                      </h3>
                      <el-upload
                        v-if="hasEditPermission"
                        class="upload-demo-inline"
                        action="/api/system/file/upload"
                        multiple
                        :show-file-list="false"
                        :on-success="handleDetailAttachmentUpload"
                        accept=".xmind,.xls,.xlsx,.doc,.docx,.pdf,.png,.jpg,.jpeg,.txt"
                      >
                        <el-icon
                          class="upload-trigger-icon"
                          :size="25"
                        >
                          <Plus />
                        </el-icon>
                      </el-upload>
                    </div>
                    <div
                      v-if="parsedAttachments.length > 0"
                      class="attachment-list mt-2 w-full"
                    >
                      <div 
                        v-for="(file, index) in parsedAttachments" 
                        :key="index" 
                        class="attachment-item" 
                        @click="previewFile(file)"
                      >
                        <div class="file-icon">
                          <el-icon
                            v-if="isImage(file.name)"
                            :size="20"
                            class="text-primary"
                          >
                            <Picture />
                          </el-icon>
                          <el-icon
                            v-else
                            :size="20"
                            class="text-info"
                          >
                            <Document />
                          </el-icon>
                        </div>
                        <div class="file-info flex-1">
                          <span
                            class="file-name"
                            :title="file.name"
                          >{{ file.name }}</span>
                        </div>
                        <el-icon
                          v-if="hasEditPermission"
                          class="delete-btn"
                          @click.stop="handleRemoveDetailAttachment(file)"
                        >
                          <Close />
                        </el-icon>
                      </div>
                    </div>
                    <el-empty
                      v-else
                      description="暂无附件"
                      :image-size="60"
                    />
                  </div>

                  <div class="detail-section mt-6">
                    <h3 class="section-title">
                      评论
                    </h3>
                    <div
                      v-if="parsedComments.length > 0"
                      class="comment-list mb-4"
                    >
                      <div
                        v-for="(comment, index) in paginatedComments"
                        :key="index"
                        class="comment-item mb-4"
                      >
                        <div class="flex items-center mb-2">
                          <el-avatar
                            :size="24"
                            style="margin-right: 10px;"
                            :style="{ backgroundColor: getAvatarColor(comment.create_by) }"
                            class="mr-2"
                          >
                            {{ (comment.create_by || '-').charAt(0).toUpperCase() }}
                          </el-avatar>
                          <span class="font-medium mr-2">{{ comment.create_by }}</span>
                          <span class="text-xs text-gray-400">{{ comment.create_time }}</span>
                        </div>
                        <RichTextRenderer
                          class="comment-content ml-8"
                          style="margin-top: 10px;margin-left: 30px;"
                          :html="comment.content"
                        />
                      </div>
                      <CommonPagination
                        v-if="parsedComments.length > 0"
                        v-model:current-page="commentPage"
                        v-model:page-size="commentPageSize"
                        :total="parsedComments.length"
                        :page-sizes="[3, 5, 10, 20]"
                        layout="total, sizes, prev, pager, next"
                      />
                    </div>
                    <el-empty
                      v-else
                      description="暂无评论"
                      :image-size="60"
                      class="my-4"
                    />
                    <div
                      v-if="!isCommentExpanded"
                      class="comment-placeholder"
                      @click="expandComment"
                    >
                      <div class="placeholder-content">
                        <el-icon class="mr-2">
                          <Edit />
                        </el-icon>
                        <span class="text-gray-400">点击此处输入评论，Ctrl + Enter 提交...</span>
                      </div>
                    </div>
                    <div
                      v-else-if="isCommentExpanded"
                      id="req-comment-editor"
                      class="comment-editor"
                    >
                      <QuillEditor 
                        ref="commentEditorRef"
                        v-model:content="commentContent" 
                        content-type="html" 
                        theme="snow" 
                        toolbar="essential" 
                        style="height: 150px;"
                      />
                      <div class="comment-actions mt-2 flex justify-end">
                        <el-button
                          size="small"
                          @click="cancelComment"
                        >
                          取消
                        </el-button>
                        <el-button
                          type="primary"
                          size="small"
                          @click="submitComment"
                        >
                          确定
                        </el-button>
                      </div>
                    </div>
                  </div>
                </div>
              </el-tab-pane>
              <el-tab-pane
                label="子需求"
                name="subReq"
              >
                <div class="detail-tab-scroll">
                  <SubRequirementList 
                    v-if="currentDetail.req_id"
                    :parent-id="currentDetail.req_id" 
                    :project-id="currentDetail.project_id" 
                    :project-options="projectOptions"
                    @update-list="handleSubRequirementsUpdate" 
                  />
                </div>
              </el-tab-pane>
              <el-tab-pane
                label="子任务"
                name="subTask"
              >
                <div class="detail-tab-scroll">
                  <SubTaskList 
                    v-if="currentDetail.req_id"
                    :requirement-id="currentDetail.req_id" 
                    @update-task-list="handleSubTasksUpdate" 
                  />
                </div>
              </el-tab-pane>
            </el-tabs>
          </div>

          <!-- 右侧：基础信息 -->
          <div class="form-right">
            <div class="attributes-panel">
              <h3 class="panel-title">
                基础信息
              </h3>
              <div class="attr-list-container">
                <div
                  class="attr-item"
                  style="align-items: center;"
                >
                  <span class="attr-label">状态</span>
                  <span class="attr-value">
                    <el-dropdown
                      trigger="click"
                      :disabled="!hasEditPermission"
                      @command="handleStatusChange"
                    >
                      <el-button
                        class="status-dropdown-btn"
                        round
                        size="small"
                        style="height: 24px; padding: 0 10px; min-height: 24px;"
                        :disabled="!hasEditPermission"
                      >
                        {{ getStatusLabel(currentDetail.status, currentDetail.is_sub) }}
                        <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                      </el-button>
                      <template #dropdown>
                        <el-dropdown-menu>
                          <el-dropdown-item
                            v-for="(label, key) in currentStatusMap"
                            :key="key"
                            :command="key"
                          >
                            {{ label }}
                          </el-dropdown-item>
                        </el-dropdown-menu>
                      </template>
                    </el-dropdown>
                  </span>
                </div>

                <div class="attr-item">
                  <span class="attr-label">父需求</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': !currentDetail.is_sub && hasEditPermission }"
                    @click="!currentDetail.is_sub && startEdit('parent_id', currentDetail.parent_id)"
                  >
                    <template v-if="activeEditField === 'parent_id'">
                      <el-select
                        ref="parentReqSelectRef"
                        v-model="editingValue"
                        filterable
                        remote
                        reserve-keyword
                        size="small"
                        automatic-dropdown
                        placeholder="输入ID或标题搜索"
                        :remote-method="fetchParentRequirements"
                        :loading="loadingParentReqs"
                        style="width: 100%"
                        @change="saveEdit('parent_id')"
                        @visible-change="(val) => !val && cancelEdit()"
                      >
                        <el-option
                          v-for="item in parentRequirementOptions"
                          :key="item.req_id"
                          :label="`${item.req_id} - ${item.title}`"
                          :value="item.req_id"
                        />
                      </el-select>
                    </template>
                    <template v-else>
                      <span v-if="currentDetail.is_sub">
                        <span v-if="parentRequirementOptions.length > 0">{{ parentRequirementOptions[0].title }}</span>
                        <span v-else-if="currentDetail.parent_id || currentDetail.real_parent_id || currentDetail.requirement_id">#{{ currentDetail.parent_id || currentDetail.real_parent_id || currentDetail.requirement_id }} (加载中...)</span>
                        <span v-else>-</span>
                      </span>
                      <span v-else>
                        <span v-if="currentDetail.parent_id">#{{ currentDetail.parent_id }}</span>
                        <span
                          v-else
                          class="text-gray-400"
                        >-</span>
                      </span>
                    </template>
                  </span>
                </div>

                <div class="attr-item">
                  <span class="attr-label">需求分类</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('type', currentDetail.type)"
                  >
                    <template v-if="activeEditField === 'type'">
                      <el-select 
                        ref="typeSelectRef"
                        v-model="editingValue" 
                        filterable
                        size="small"
                        automatic-dropdown
                        style="width: 100%" 
                        @change="saveEdit('type')"
                        @visible-change="(val) => !val && cancelEdit()"
                      >
                        <el-option 
                          v-for="item in requirementTypeOptions" 
                          :key="item.value" 
                          :label="item.label" 
                          :value="item.value" 
                        />
                      </el-select>
                    </template>
                    <template v-else>
                      <el-tag
                        :type="getRequirementTypeType(currentDetail.type)"
                        effect="plain"
                      >
                        {{ getRequirementTypeLabel(currentDetail.type) }}
                      </el-tag>
                    </template>
                  </span>
                </div>

                <div class="attr-item">
                  <span class="attr-label">发版计划</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('iteration_id', currentDetail.iteration_id)"
                  >
                    <template v-if="activeEditField === 'iteration_id'">
                      <el-select 
                        ref="releasePlanSelectRef"
                        v-model="editingValue" 
                        filterable 
                        clearable
                        size="small"
                        automatic-dropdown
                        style="width: 100%"
                        @change="saveEdit('iteration_id')"
                        @visible-change="(val) => !val && cancelEdit()"
                      >
                        <el-option 
                          v-for="item in releasePlanOptions" 
                          :key="item.release_id" 
                          :label="item.release_name" 
                          :value="item.release_id" 
                        />
                      </el-select>
                    </template>
                    <template v-else>
                      {{ currentDetail.release_names || '-' }}
                    </template>
                  </span>
                </div>
                
                <div class="attr-item">
                  <span class="attr-label">优先级</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('priority', currentDetail.priority)"
                  >
                    <template v-if="activeEditField === 'priority'">
                      <el-select 
                        @change="saveEdit('priority')" 
                      >
                        <el-option 
                          v-for="item in priorityOptions" 
                          :key="item.value" 
                          :label="item.label" 
                          :value="item.value" 
                        >
                          <span :class="{'text-danger': item.value==='high', 'text-warning': item.value==='medium', 'text-success': item.value==='low'}">{{ item.label }}</span>
                        </el-option>
                      </el-select>
                    </template>
                    <template v-else>
                      <el-tag
                        :type="getPriorityType(currentDetail.priority)"
                        size="small"
                        effect="dark"
                      >
                        {{ PRIORITY_MAP[currentDetail.priority] || currentDetail.priority }}
                      </el-tag>
                    </template>
                  </span>
                </div>

                <div class="attr-item">
                  <span class="attr-label">所属项目</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('project_id', currentDetail.project_id)"
                  >
                    <template v-if="activeEditField === 'project_id'">
                      <el-select 
                        ref="projectSelectRef" 
                        v-model="editingValue" 
                        filterable 
                        size="small"
                        automatic-dropdown
                        style="width: 100%"
                        @change="saveEdit('project_id')"
                        @visible-change="(val) => !val && cancelEdit()"
                      >
                        <el-option 
                          v-for="item in projectOptions" 
                          :key="item.project_id" 
                          :label="item.project_name" 
                          :value="item.project_id" 
                        />
                      </el-select>
                    </template>
                    <template v-else>
                      {{ getProjectName(currentDetail.project_id) }}
                    </template>
                  </span>
                </div>

                <div class="attr-item">
                  <span class="attr-label">预计开始</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('start_date', currentDetail.start_date)"
                  >
                    <template v-if="activeEditField === 'start_date'">
                      <el-date-picker
                        ref="startDatePickerRef"
                        v-model="editingValue"
                        type="date"
                        size="small"
                        placeholder="选择日期"
                        style="width: 100%"
                        @change="saveEdit('start_date')"
                        @visible-change="(val) => !val && cancelEdit()"
                      />
                    </template>
                    <template v-else>
                      {{ currentDetail.start_date || '-' }}
                    </template>
                  </span>
                </div>

                <div class="attr-item">
                  <span class="attr-label">预计结束</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('end_date', currentDetail.end_date)"
                  >
                    <template v-if="activeEditField === 'end_date'">
                      <el-date-picker
                        ref="endDatePickerRef"
                        v-model="editingValue"
                        type="date"
                        placeholder="选择日期"
                        size="small"
                        style="width: 100%"
                        @change="saveEdit('end_date')"
                        @visible-change="(val) => !val && cancelEdit()"
                      />
                    </template>
                    <template v-else>
                      {{ currentDetail.end_date || '-' }}
                    </template>
                  </span>
                </div>

                <div class="attr-item">
                  <span class="attr-label">验收人</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('accepter_ids', currentDetail.accepter_ids || (currentDetail.accepter_id ? [currentDetail.accepter_id] : []))"
                  >
                    <template v-if="activeEditField === 'accepter_ids'">
                      <el-select 
                        ref="accepterSelectRef"
                        v-model="editingValue" 
                        multiple
                        collapse-tags
                        collapse-tags-tooltip
                        size="small"
                        automatic-dropdown
                        filterable 
                        style="width: 100%" 
                        @visible-change="(val) => !val && saveEdit('accepter_ids')"
                      >
                        <el-option 
                          v-for="item in userOptions" 
                          :key="item.user_id" 
                          :label="item.nickname || item.username" 
                          :value="item.user_id" 
                        />
                      </el-select>
                    </template>
                    <template v-else>
                      <div class="flex items-center flex-wrap gap-2">
                        <template v-if="currentDetail.accepter_ids && currentDetail.accepter_ids.length">
                          <div 
                            v-for="uid in currentDetail.accepter_ids" 
                            :key="uid"
                            class="flex items-center"
                          >
                            <el-avatar
                              :size="20"
                              :style="{ backgroundColor: getAvatarColor(getUserName(uid)) }"
                              class="mr-2"
                            >
                              {{ (getUserName(uid) || '-').charAt(0).toUpperCase() }}
                            </el-avatar>
                            <span>{{ getUserName(uid) || '-' }}</span>
                          </div>
                        </template>
                        <template v-else>
                          <div class="flex items-center">
                            <el-avatar
                              :size="20"
                              :style="{ backgroundColor: getAvatarColor(getUserName(currentDetail.accepter_id)) }"
                              class="mr-2"
                            >
                              {{ (getUserName(currentDetail.accepter_id) || '-').charAt(0).toUpperCase() }}
                            </el-avatar>
                            <span>{{ getUserName(currentDetail.accepter_id) || '-' }}</span>
                          </div>
                        </template>
                      </div>
                    </template>
                  </span>
                </div>

                <!-- 动态角色字段：由工作流分支节点定义，动态渲染编辑 -->
                <div
                  v-for="role in dynamicRoleFields"
                  :key="role.role_key"
                  class="attr-item"
                >
                  <span class="attr-label">{{ role.role_name }}</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit(`role__${role.role_key}`, getDynamicRoleUserIds(role.role_key))"
                  >
                    <template v-if="activeEditField === `role__${role.role_key}`">
                      <el-select
                        v-model="editingValue"
                        multiple
                        collapse-tags
                        collapse-tags-tooltip
                        filterable
                        size="small"
                        automatic-dropdown
                        style="width: 100%"
                        @visible-change="(val) => !val && saveDynamicRoleEdit(role.role_key)"
                      >
                        <el-option
                          v-for="item in userOptions"
                          :key="item.user_id"
                          :label="item.nickname || item.username"
                          :value="item.user_id"
                        />
                      </el-select>
                    </template>
                    <template v-else>
                      <div class="flex items-center flex-wrap gap-2">
                        <template v-if="getDynamicRoleUserIds(role.role_key).length">
                          <div 
                            v-for="uid in getDynamicRoleUserIds(role.role_key)" 
                            :key="uid"
                            class="flex items-center"
                          >
                            <el-avatar
                              :size="20"
                              :style="{ backgroundColor: getAvatarColor(getUserName(uid)) }"
                              class="mr-2"
                            >
                              {{ (getUserName(uid) || '-').charAt(0).toUpperCase() }}
                            </el-avatar>
                            <span>{{ getUserName(uid) || '-' }}</span>
                          </div>
                        </template>
                        <template v-else>
                          -
                        </template>
                      </div>
                    </template>
                  </span>
                </div>

                <div class="attr-item">
                  <span class="attr-label">负责人</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('assignee_ids', currentDetail.assignee_ids || (currentDetail.assignee_id ? [currentDetail.assignee_id] : []))"
                  >
                    <template v-if="activeEditField === 'assignee_ids'">
                      <el-select 
                        ref="assigneeSelectRef"
                        v-model="editingValue" 
                        multiple
                        collapse-tags
                        collapse-tags-tooltip
                        filterable 
                        size="small"
                        automatic-dropdown
                        style="width: 100%;" 
                        @visible-change="(val) => !val && saveEdit('assignee_ids')"
                      >
                        <el-option 
                          v-for="item in userOptions" 
                          :key="item.user_id" 
                          :label="item.nickname || item.username" 
                          :value="item.user_id" 
                        />
                      </el-select>
                    </template>
                    <template v-else>
                      <div class="flex items-center flex-wrap gap-2">
                        <template v-if="currentDetail.assignee_ids && currentDetail.assignee_ids.length">
                          <div 
                            v-for="uid in currentDetail.assignee_ids" 
                            :key="uid"
                            class="flex items-center"
                          >
                            <el-avatar
                              :size="20"
                              :style="{ backgroundColor: getAvatarColor(getUserName(uid)) }"
                              class="mr-2"
                            >
                              {{ (getUserName(uid) || '-').charAt(0).toUpperCase() }}
                            </el-avatar>
                            <span>{{ getUserName(uid) || '-' }}</span>
                          </div>
                        </template>
                        <template v-else>
                          <div class="flex items-center">
                            <el-avatar
                              :size="20"
                              :style="{ backgroundColor: getAvatarColor(getUserName(currentDetail.assignee_id)) }"
                              class="mr-2"
                            >
                              {{ (getUserName(currentDetail.assignee_id) || '-').charAt(0).toUpperCase() }}
                            </el-avatar>
                            <span>{{ getUserName(currentDetail.assignee_id) || '-' }}</span>
                          </div>
                        </template>
                      </div>
                    </template>
                  </span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">创建人</span>
                  <span class="attr-value">
                    <div class="flex items-center">
                      <el-avatar
                        :size="20"
                        :style="{ backgroundColor: getAvatarColor(currentDetail.create_by) }"
                        class="mr-2"
                      >
                        {{ (currentDetail.create_by || '-').charAt(0).toUpperCase() }}
                      </el-avatar>
                      {{ currentDetail.create_by || '-' }}
                    </div>
                  </span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">创建时间</span>
                  <span class="attr-value text-xs text-gray-400">{{ currentDetail.create_time || '-' }}</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">进度</span>
                  <div
                    class="attr-value"
                    style="flex: 1; display: flex; align-items: center;"
                  >
                    <el-progress 
                      :percentage="progressPercentage" 
                      :status="progressPercentage === 100 ? 'success' : ''"
                      :show-text="false"
                      :stroke-width="6"
                      style="width: 40%"
                    />
                    <span style="min-width: 40px; margin-right: 8px;">{{ progressPercentage }}%</span>
                  </div>
                </div>
              
                <div class="attr-item">
                  <span
                    class="attr-label"
                    style="margin-right: 8px;"
                  >实际开始时间</span>
                  <span class="attr-value">{{ currentDetail.started_at || '-' }}</span>
                </div>

                <div class="attr-item">
                  <span
                    class="attr-label"
                    style="margin-right: 8px;"
                  >实际完成时间</span>
                  <span class="attr-value">{{ currentDetail.completed_at || '-' }}</span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>

    <!-- 工作流流转确认对话框 -->
    <el-dialog
      v-model="transitionDialogVisible"
      title="确认流转操作"
      width="450px"
      :close-on-click-modal="false"
    >
      <div
        v-if="pendingTransition"
        style="margin-bottom: 16px;"
      >
        <p>
          <strong>当前状态：</strong>
          {{ getStatusLabel(currentDetail.status, currentDetail.is_sub) }}
        </p>
        <p>
          <strong>目标状态：</strong>
          {{ pendingTransition.edge_label || pendingTransition.target_node_name }}
        </p>
        <p>
          <strong>操作类型：</strong>
          {{ pendingTransition.edge_type === 'reject' ? '回退/驳回' : '正向推进' }}
        </p>
      </div>
      <el-form-item label="备注（可选）">
        <el-input
          v-model="transitionRemark"
          type="textarea"
          :rows="3"
          placeholder="请输入流转备注"
        />
      </el-form-item>
      <template #footer>
        <el-button @click="transitionDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          @click="confirmTransition"
        >
          确认流转
        </el-button>
      </template>
    </el-dialog>

    <AdvancedFilterDrawer
      v-model="filterDrawerVisible"
      :fields="filterFields"
      :initial-filters="{}"
      @search="handleFilterSearch"
      @reset="handleFilterReset"
    />

    <FilePreviewDialog
      v-model="previewDialogVisible"
      :file="previewFileObj"
    />

    <FieldSettingsDialog
      v-model="fieldSettingsVisible"
      :categories="reqFieldCategories"
      :default-selected="defaultReqFields"
      :field-labels="reqFieldLabels"
      storage-key="req_list"
      @save="onFieldSettingsSave"
    />
  </div>
</template>

<script setup>
import { ref, reactive, onMounted, watch, computed, nextTick } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useRequirementMgtViewStore } from '@/store/RequirementMgt/RequirementMgtView'
import { useUserStore } from '@/store/Auth/user'
import { useCommentScroll } from '@/composables/useCommentScroll'
import request from '@/utils/request'
import {
  Menu, Box, Reading, Monitor, CircleClose, Star, Clock, Briefcase, Headset, Iphone, Shop,
  CirclePlus, Filter, Download, Plus, More, List, Grid, Setting, Warning, Edit, View, Delete,
  UploadFilled, Search, Refresh, MoreFilled, ArrowDown, User, Calendar, Link, Document, Picture, Close,
  WarningFilled
} from '@element-plus/icons-vue'
import { ElMessageBox } from 'element-plus'
import Message from '@/utils/message'
import CommonPagination from '@/components/CommonPagination.vue'
import FilePreviewDialog from '@/components/FilePreviewDialog.vue'
import FieldSettingsDialog from '@/components/common/FieldSettingsDialog.vue'
import QuillEditor from '@/components/QuillEditor.vue'
import RichTextRenderer from '@/components/common/RichTextRenderer.vue'
import ViewSwitcher from '@/components/common/ViewSwitcher.vue'
import DataCardView from '@/components/common/DataCardView.vue'
import DataGroupView from '@/components/common/DataGroupView.vue'
import { 
  REQUIREMENT_STATUS_MAP, 
  REQUIREMENT_STATUS_TYPE_MAP, 
  REQUIREMENT_TYPE_COLOR_MAP, 
  REQUIREMENT_TYPE_MAP,
  SUB_REQUIREMENT_STATUS_MAP,
  SUB_REQUIREMENT_STATUS_TYPE_MAP,
  PRIORITY_MAP
} from '@/utils/constants'

import { useUserList } from '@/composables/useUserList'
import { useTransferConfirm } from '@/composables/useTransferConfirm'
import SubRequirementList from './components/SubRequirementList.vue'
import SubTaskList from './components/SubTaskList.vue'
import AdvancedFilterDrawer from '@/components/common/AdvancedFilterDrawer.vue'
import { exportData, exportLocalData } from '@/utils/export'
import { checkPermission } from '@/utils/permission'
import dayjs from 'dayjs'
import { resolveWorkflow, getWorkflowFullData } from '@/api/WorkflowMgt/workflowApi'
import { getDynamicRoleFields, updateRoleUsers } from '@/api/WorkflowMgt/workflowApi'
import { getEntityWorkflowState, manualTransition } from '@/api/WorkflowMgt/workflowTransitionApi'
import { useWorkflowStatus } from '@/composables/useWorkflowStatus'

const store = useRequirementMgtViewStore()
const userStore = useUserStore()
const route = useRoute()
const router = useRouter()

const hasEditPermission = computed(() => checkPermission(['requirement:requirement:edit']))

// 使用 composable 获取用户列表
const { userList: userOptions, fetchUsers, getUserName, getAvatarColor } = useUserList(false)
const { confirmTransfer } = useTransferConfirm()

// ------------------------------------------------------------------
// 动态角色字段（由工作流分支节点定义，如"前端开发"、"后端开发"、"测试人员"等）
// ------------------------------------------------------------------
const dynamicRoleFields = ref([])

/**
 * 加载所有动态角色字段定义
 */
const loadDynamicRoleFields = async () => {
  try {
    const res = await getDynamicRoleFields()
    if (res.code === 200 && Array.isArray(res.data)) {
      dynamicRoleFields.value = res.data
    }
  } catch (e) {
    console.warn('加载动态角色字段失败', e)
  }
}

/**
 * 获取当前需求详情中某个动态角色已分配的用户ID列表
 * @param {string} roleKey - 角色标识
 * @returns {number[]} 用户ID列表
 */
const getDynamicRoleUserIds = (roleKey) => {
  const assignments = currentDetail.value?.dynamic_role_assignments
  if (!assignments) return []
  // 详情接口返回列表格式
  if (Array.isArray(assignments)) {
    return assignments.filter(a => a.role_key === roleKey && a.user_id).map(a => a.user_id)
  }
  // 列表接口返回分组字典格式 {role_key: [{user_id, user_name}, ...]}
  const roleUsers = assignments[roleKey]
  if (Array.isArray(roleUsers)) {
    return roleUsers.map(u => u.user_id).filter(Boolean)
  }
  return []
}

/**
 * 获取列表行数据中某个动态角色的用户名显示文本
 * @param {object} row - 行数据
 * @param {string} roleKey - 角色标识
 * @returns {string} 逗号分隔的用户名
 */
const getDynamicRoleDisplay = (row, roleKey) => {
  const assignments = row?.dynamic_role_assignments
  if (!assignments) return '-'
  if (Array.isArray(assignments)) {
    const names = assignments.filter(a => a.role_key === roleKey && a.user_name).map(a => a.user_name)
    return names.length ? names.join('、') : '-'
  }
  const roleUsers = assignments[roleKey]
  if (Array.isArray(roleUsers)) {
    const names = roleUsers.map(u => u.user_name).filter(Boolean)
    return names.length ? names.join('、') : '-'
  }
  return '-'
}

/**
 * 保存动态角色人员变更
 * @param {string} roleKey - 角色标识
 */
const saveDynamicRoleEdit = async (roleKey) => {
  if (!currentDetail.value) return
  const newUserIds = editingValue.value || []
  const oldUserIds = getDynamicRoleUserIds(roleKey)

  // 判断是否有变更
  const isSame = oldUserIds.length === newUserIds.length &&
    oldUserIds.every(id => newUserIds.includes(id))
  if (isSame) {
    cancelEdit()
    return
  }

  // 构造 user_names 映射
  const userNameMap = {}
  for (const uid of newUserIds) {
    userNameMap[uid] = getUserName(uid) || ''
  }

  const entityType = currentDetail.value.is_sub ? 'sub_requirement' : 'requirement'
  const entityId = currentDetail.value.is_sub
    ? (currentDetail.value.original_req_id || currentDetail.value.sub_req_id)
    : currentDetail.value.req_id

  try {
    const res = await updateRoleUsers({
      entity_type: entityType,
      entity_id: entityId,
      role_key: roleKey,
      user_ids: newUserIds,
      user_names: userNameMap,
    })
    if (res.code === 200) {
      Message.success('更新成功')
      // 刷新当前详情的动态角色分配数据
      const assignments = currentDetail.value.dynamic_role_assignments
      if (Array.isArray(assignments)) {
        // 列表格式：过滤掉旧的，加入新的
        const filtered = assignments.filter(a => a.role_key !== roleKey)
        for (const uid of newUserIds) {
          filtered.push({ role_key: roleKey, user_id: uid, user_name: userNameMap[uid] })
        }
        currentDetail.value.dynamic_role_assignments = filtered
      } else if (assignments && typeof assignments === 'object') {
        // 字典格式
        assignments[roleKey] = newUserIds.map(uid => ({
          user_id: uid, user_name: userNameMap[uid]
        }))
      }
      cancelEdit()
    } else {
      Message.error(res.msg || '更新失败')
    }
  } catch (e) {
    Message.error('更新动态角色失败')
  }
}

// 状态选项
const combinedStatusOptions = computed(() => {
  const merged = { ...REQUIREMENT_STATUS_MAP, ...SUB_REQUIREMENT_STATUS_MAP }
  return Object.entries(merged).map(([value, label]) => ({ label, value }))
})

// 时间范围
const dateRange = ref([])
const handleDateRangeChange = (val) => {
  if (val) {
    store.setFilter('start_date', val[0])
    store.setFilter('end_date', val[1])
  } else {
    store.setFilter('start_date', '')
    store.setFilter('end_date', '')
  }
}

const handleResetFilters = () => {
  dateRange.value = []
  store.clearAdvancedFilters()
  store.resetFilters()
}

// 高级筛选抽屉状态
const filterDrawerVisible = ref(false)
/**
 * 高级筛选字段配置：动态加载所有可筛选字段
 * 所有 select 类型默认支持多选
 */
const filterFields = computed(() => {
  const fields = [
    {
      label: '需求类型', key: 'type', type: 'select', multiple: true,
      options: Object.entries(REQUIREMENT_TYPE_MAP).map(([value, label]) => ({ label, value }))
    },
    {
      label: '需求状态', key: 'status', type: 'select', multiple: true,
      options: combinedStatusOptions.value
    },
    {
      label: '优先级', key: 'priority', type: 'select', multiple: true,
      options: [
        { label: '高', value: 'high' },
        { label: '中', value: 'medium' },
        { label: '低', value: 'low' }
      ]
    },
    {
      label: '负责人', key: 'assignee', type: 'select', multiple: true,
      options: userOptions.value.map(u => ({ label: u.nickname || u.username, value: u.user_id }))
    },
    {
      label: '所属项目', key: 'project_id', type: 'select', multiple: false,
      options: (store.projectOptions || []).map(p => ({ label: p.project_name, value: p.project_id }))
    },
    { label: '预计开始日期', key: 'start_date_range', type: 'daterange' },
    { label: '预计结束日期', key: 'end_date_range', type: 'daterange' }
  ]
  return fields
})

const openFilterDrawer = () => {
  filterDrawerVisible.value = true
}

const handleFilterSearch = (filters) => {
  // 高级筛选不填充列表筛选栏，使用独立的 advancedFilters 存储
  store.clearFilters()
  dateRange.value = []
  const advFilters = {}
  Object.keys(filters).forEach(key => {
    const val = filters[key]
    if (key === 'start_date_range' && Array.isArray(val) && val.length === 2) {
      // 预计开始日期范围 → 拆分为 start_date / end_date
      advFilters.start_date = val[0]
      advFilters.end_date = val[1]
    } else if (key === 'end_date_range' && Array.isArray(val) && val.length === 2) {
      // 预计结束日期范围
      if (!filters.start_date_range) {
        advFilters.start_date = val[0]
        advFilters.end_date = val[1]
      }
    } else if (Array.isArray(val) && val.length > 0) {
      // 多选值：用逗号拼接传给后端，如 "product,tech"
      advFilters[key] = val.join(',')
    } else if (val !== null && val !== undefined && val !== '') {
      advFilters[key] = val
    }
  })
  store.setAdvancedFilters(advFilters)
  fetchDataAndStatus()
}

const handleFilterReset = () => {
  store.resetFilters()
}

// ───── 字段设置相关 ─────
const fieldSettingsVisible = ref(false)

// 基础字段标签（静态部分）
const baseReqFieldLabels = {
  req_id: 'ID',
  title: '标题',
  project_id: '所属项目',
  release_names: '发版计划',
  priority: '优先级',
  status: '状态',
  assignee_id: '负责人',
  progress: '进度',
  start_date: '预计开始',
  end_date: '预计结束',
  completed_at: '实际完成时间',
  started_at: '实际开始时间'
}

/**
 * 合并静态字段标签和动态角色字段标签
 * 动态角色字段的 key 格式为 `role__{role_key}`，如 `role__frontend_dev`
 */
const reqFieldLabels = computed(() => {
  const labels = { ...baseReqFieldLabels }
  for (const role of dynamicRoleFields.value) {
    labels[`role__${role.role_key}`] = role.role_name
  }
  return labels
})

/**
 * 字段分类列表（包含动态角色字段分类）
 */
const reqFieldCategories = computed(() => {
  const base = [
    {
      name: '基础字段',
      items: [
        { key: 'req_id', label: 'ID', disabled: true },
        { key: 'title', label: '标题', disabled: true },
        { key: 'project_id', label: '所属项目' },
        { key: 'release_names', label: '发版计划' },
        { key: 'priority', label: '优先级' },
        { key: 'status', label: '状态' },
        { key: 'progress', label: '进度' }
      ]
    },
    {
      name: '人员与时间',
      items: [
        { key: 'assignee_id', label: '负责人' },
        { key: 'start_date', label: '预计开始' },
        { key: 'end_date', label: '预计结束' },
        { key: 'started_at', label: '实际开始时间' },
        { key: 'completed_at', label: '实际完成时间' }
      ]
    }
  ]
  // 动态角色字段分类
  if (dynamicRoleFields.value.length > 0) {
    base.push({
      name: '动态角色',
      items: dynamicRoleFields.value.map(role => ({
        key: `role__${role.role_key}`,
        label: role.role_name
      }))
    })
  }
  return base
})

const defaultReqFields = ['req_id', 'title', 'project_id', 'release_names', 'priority', 'status', 'assignee_id', 'progress', 'start_date', 'end_date', 'started_at', 'completed_at']
const activeReqFields = ref([])

const buildReqStorageKey = () => {
  const base = 'FIELD_SETTINGS:req_list'
  try {
    const u = JSON.parse(localStorage.getItem('user') || '{}')
    const uid = u?.username || u?.name || 'anonymous'
    return `${base}:${uid}`
  } catch (e) {
    return `${base}:anonymous`
  }
}

const loadReqFields = () => {
  const key = buildReqStorageKey()
  const saved = localStorage.getItem(key)
  if (saved) {
    try {
      const arr = JSON.parse(saved)
      activeReqFields.value = Array.isArray(arr) ? arr : defaultReqFields
      return
    } catch (e) {}
  }
  activeReqFields.value = defaultReqFields
}

const openFieldSettings = () => {
  fieldSettingsVisible.value = true
}

const onFieldSettingsSave = (arr) => {
  activeReqFields.value = [...arr]
}

const getReqFieldLabel = (k) => reqFieldLabels.value[k] || k

const handleExport = () => {
  exportData('/api/requirement/list', store.filters, '需求列表.xlsx')
}

/**
 * 前端本地导出：基于当前列表数据和可见字段导出 CSV
 * 字段根据用户当前选定的列配置动态生成
 */
const handleExportLocal = () => {
  const columns = activeReqFields.value.map(key => ({
    key,
    label: getReqFieldLabel(key),
    formatter: getExportFormatter(key)
  }))
  exportLocalData(store.data, columns, '需求列表.csv')
}

/**
 * 获取导出时的字段格式化函数
 * 参数：key (String) - 字段标识
 * 返回：Function | undefined
 */
const getExportFormatter = (key) => {
  const formatters = {
    priority: (val) => PRIORITY_MAP[val] || val || '',
    status: (val, row) => getStatusLabel(val, row?.is_sub),
    type: (val) => REQUIREMENT_TYPE_MAP[val] || val || '',
    assignee_id: (val) => getUserName(val) || '',
    project_id: (val) => getProjectName(val) || '',
    progress: (val, row) => `${getProgressPercentage(row)}%`
  }
  if (key.startsWith('role__')) {
    return (val, row) => getDynamicRoleDisplay(row, key.replace('role__', ''))
  }
  return formatters[key]
}

/**
 * 卡片视图展示字段配置
 */
const cardDisplayFields = computed(() => [
  { key: 'assignee_id', label: '负责人', type: 'user', formatter: (val) => getUserName(val) || '未分配' },
  { key: 'priority', label: '优先级', type: 'priority', formatter: (val) => PRIORITY_MAP[val] || val || '-' },
  { key: 'status', label: '状态', type: 'status', formatter: (val, row) => getStatusLabel(val, row?.is_sub) },
  { key: 'start_date', label: '预计开始' },
  { key: 'end_date', label: '预计结束' }
])

/**
 * 卡片视图字段格式化函数映射
 */
const cardFieldFormatters = computed(() => ({
  type: (val) => REQUIREMENT_TYPE_MAP[val] || val || '',
  assignee_id: (val) => getUserName(val) || '未分配',
  priority: (val) => PRIORITY_MAP[val] || val || '-',
  status: (val, row) => getStatusLabel(val, row?.is_sub),
  progress: (val, row) => getProgressPercentage(row)
}))

const activeMenu = ref('all')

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
    return isItemDelayed(row) ? '有延期' : null;
  }

  // Parent requirement
  let delayedCount = 0;
  let delayedTypes = new Set();

  if (isItemDelayed(row)) {
    delayedCount++;
    delayedTypes.add('父需求');
  }

  if (row.children && row.children.length > 0) {
    row.children.forEach(child => {
      if (isItemDelayed(child)) {
        delayedCount++;
        delayedTypes.add(child.type_category === 'task' ? '子任务' : '子需求');
      }
    });
  }

  if (delayedCount >= 2) {
    return `有延期`;
  } else if (delayedCount === 1) {
    if (delayedTypes.has('父需求')) return '有延期';
    if (delayedTypes.has('子需求') || delayedTypes.has('子任务')) return '有延期子需求/子任务';
  }
  
  return null;
}

const handleMenuSelect = (index) => {
  if (activeMenu.value === index) return
  
  store.clearFilters()
  activeMenu.value = index
  
  if (index === 'all') {
    // clearFilters already clears filters
  } else if (index === 'unclassified') {
     store.setFilter('type', 'unclassified')
     store.setFilter('only_parents', true)
  } else if (['product', 'tech', 'bug'].includes(index)) {
    store.setFilter('type', index)
    store.setFilter('only_parents', true)
  } else if (index === 'follow') {
    store.setFilter('is_followed', true)
  } else if (index === 'recent') {
    store.setFilter('is_recent', true)
  } else if (index.startsWith('project-')) {
    const pid = index.split('-')[1]
    store.setFilter('project_id', parseInt(pid))
  }
  fetchDataAndStatus()
}

// 统计数据从 store 映射，避免修改模板
const statistics = computed(() => store.statistics)

const createDialogVisible = ref(false)
const detailDrawerVisible = ref(false)
const drawerSize = ref('70%')
const isResizing = ref(false)

// 工作流流转操作相关
const availableTransitions = ref([])  // 当前需求可用的流转操作列表
const transitionDialogVisible = ref(false)  // 流转确认弹窗
const pendingTransition = ref(null)  // 待确认的流转操作
const transitionRemark = ref('')  // 流转备注

/**
 * 从可用流转操作中提取软提示文案（合并去重）
 */
const transitionHintText = computed(() => {
  const hints = availableTransitions.value
    .filter(t => t.hint)
    .map(t => t.hint)
  // 去重后拼接
  return [...new Set(hints)].join('；')
})

const startResize = (e) => {
  e.preventDefault()
  isResizing.value = true
  document.addEventListener('mousemove', handleResize)
  document.addEventListener('mouseup', stopResize)
  // 添加 body cursor 样式
  document.body.style.cursor = 'ew-resize'
  // 防止选中文字
  document.body.style.userSelect = 'none'
}

const handleResize = (e) => {
  if (!isResizing.value) return
  const windowWidth = window.innerWidth
  // Drawer 从右侧出来，宽度 = windowWidth - e.clientX
  let newWidth = windowWidth - e.clientX
  
  // 限制最小最大宽度
  const minWidth = 400
  const maxWidth = windowWidth - 100 // 留出左侧一点空间
  
  if (newWidth < minWidth) newWidth = minWidth
  if (newWidth > maxWidth) newWidth = maxWidth
  
  drawerSize.value = `${newWidth}px`
}

const stopResize = () => {
  isResizing.value = false
  document.removeEventListener('mousemove', handleResize)
  document.removeEventListener('mouseup', stopResize)
  document.body.style.cursor = ''
  document.body.style.userSelect = ''
}

const currentDetail = ref({})
const activeTab = ref('detail')
const isCommentExpanded = ref(false)
const commentContent = ref('')
const commentEditorRef = ref(null)
const commentPage = ref(1)
const commentPageSize = ref(3)

const parsedComments = computed(() => {
  if (!currentDetail.value.comments) return []
  try {
    const comms = JSON.parse(currentDetail.value.comments)
    return Array.isArray(comms) ? comms : []
  } catch (e) {
    return []
  }
})

const paginatedComments = computed(() => {
  const start = (commentPage.value - 1) * commentPageSize.value
  const end = start + commentPageSize.value
  return parsedComments.value.slice(start, end)
})

const { expandAndScroll } = useCommentScroll()

const expandComment = () => {
    expandAndScroll(isCommentExpanded, commentEditorRef, 'req-comment-editor')
}

const cancelComment = () => {
    isCommentExpanded.value = false
    commentContent.value = ''
}

// 提交评论 - 业务逻辑委托给 store
const submitComment = async () => {
    if (!commentContent.value || commentContent.value === '<p><br></p>') {
        Message.warning('请输入评论内容')
        return
    }
    const result = await store.submitComment(
        currentDetail.value,
        parsedComments.value,
        commentContent.value,
        userStore.name || '当前用户'
    )
    if (result.success) {
        Message.success('评论提交成功')
        currentDetail.value.comments = result.newCommentsJson
        commentContent.value = ''
        isCommentExpanded.value = false
    } else {
        Message.error(result.msg || '提交评论失败')
    }
}

// 附件上传成功回调 - 业务逻辑委托给 store
const handleDetailAttachmentUpload = async (response) => {
    if (response.code === 200) {
        const file = { name: response.data.name, url: response.data.url }
        const newAttachments = [...parsedAttachments.value, file]
        const result = await store.updateAttachment(currentDetail.value, newAttachments)
        if (result.success) {
            Message.success('附件上传成功')
            currentDetail.value.attachments = JSON.stringify(newAttachments)
        } else {
            Message.error(result.msg || '更新附件失败')
        }
    } else {
        Message.error(response.msg || '上传失败')
    }
}

// 删除附件 - 确认弹窗留在组件层，业务逻辑委托给 store
const handleRemoveDetailAttachment = async (file) => {
    ElMessageBox.confirm('确定要删除该附件吗？', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
    }).then(async () => {
        const newAttachments = parsedAttachments.value.filter(item => item.url !== file.url)
        const result = await store.updateAttachment(currentDetail.value, newAttachments)
        if (result.success) {
            Message.success('附件删除成功')
            currentDetail.value.attachments = JSON.stringify(newAttachments)
        } else {
            Message.error(result.msg || '删除附件失败')
        }
    }).catch(() => {})
}

const parsedAttachments = computed(() => {
  if (!currentDetail.value.attachments) return []
  try {
    const att = JSON.parse(currentDetail.value.attachments)
    return Array.isArray(att) ? att : []
  } catch (e) {
    return []
  }
})

const isImage = (filename) => {
  if (!filename) return false
  const ext = filename.split('.').pop().toLowerCase()
  return ['jpg', 'jpeg', 'png', 'gif', 'bmp', 'webp'].includes(ext)
}

const previewFileObj = ref(null)
const previewDialogVisible = ref(false)

const previewFile = (file) => {
  const url = file.url || (file.response?.data?.url)
  if (url) {
    previewFileObj.value = { name: file.name, url }
    previewDialogVisible.value = true
  }
}

// 行内编辑状态
const activeEditField = ref('')
const editingValue = ref(null)
const typeSelectRef = ref(null)
const parentReqSelectRef = ref(null)
const prioritySelectRef = ref(null)
const projectSelectRef = ref(null)
const startDatePickerRef = ref(null)
const endDatePickerRef = ref(null)
const accepterSelectRef = ref(null)
const developerSelectRef = ref(null)
const testerSelectRef = ref(null)
const assigneeSelectRef = ref(null)
const releasePlanSelectRef = ref(null)

const startEdit = (field, value) => {
  if (!hasEditPermission.value) return
  activeEditField.value = field
  editingValue.value = value
  // 特殊处理：如果编辑的是父需求，且当前有值，可以尝试搜索一下以显示当前值（可选）
  if (field === 'parent_id') {
      parentRequirementOptions.value = []
      if (value) {
          // fetchParentRequirements(value) // 如果需要回显详细信息可调用，但这里只需要ID和Title用于显示
      }
  }
  
  if (field === 'iteration_id' && currentDetail.value.project_id) {
    store.fetchReleasePlans(currentDetail.value.project_id)
  }
  
  nextTick(() => {
    switch (field) {
      case 'type':
        typeSelectRef.value?.focus()
        break
      case 'parent_id':
        parentReqSelectRef.value?.focus()
        break
      case 'priority':
        prioritySelectRef.value?.focus()
        break
      case 'project_id':
        projectSelectRef.value?.focus()
        break
      case 'start_date':
        startDatePickerRef.value?.focus()
        break
      case 'end_date':
        endDatePickerRef.value?.focus()
        break
      case 'accepter_ids':
        accepterSelectRef.value?.focus()
        break
      case 'developer_ids':
        developerSelectRef.value?.focus()
        break
      case 'tester_ids':
        testerSelectRef.value?.focus()
        break
      case 'assignee_ids':
        assigneeSelectRef.value?.focus()
        break
      case 'iteration_id':
        releasePlanSelectRef.value?.focus()
        break
    }
  })
}

const cancelEdit = () => {
  activeEditField.value = ''
  editingValue.value = null
}

// 成员字段列表（编辑时触发转单弹窗）- 仅保留非动态角色的硬编码人员字段
const MEMBER_FIELDS = ['assignee_ids']
// 成员字段中文映射
const MEMBER_FIELD_LABELS = {
  assignee_ids: '负责人',
}

// 行内编辑保存 - 业务逻辑委托给 store
const saveEdit = async (field) => {
  // 日期顺序校验（UI 层校验留在组件）
  if (field === 'start_date' && editingValue.value) {
      const start = new Date(editingValue.value)
      const end = currentDetail.value.end_date ? new Date(currentDetail.value.end_date) : null
      if (end && start > end) {
          Message.warning('预计开始时间不能晚于预计结束时间')
          return
      }
  }
  if (field === 'end_date' && editingValue.value) {
      const end = new Date(editingValue.value)
      const start = currentDetail.value.start_date ? new Date(currentDetail.value.start_date) : null
      if (start && end < start) {
          Message.warning('预计结束时间不能早于预计开始时间')
          return
      }
  }

  let val = editingValue.value
  // 日期格式处理
  if (['start_date', 'end_date'].includes(field) && val) {
      val = new Date(val).toISOString().split('T')[0]
  }

  // 成员字段变更时弹出转单说明对话框（多选数组比较）
  if (MEMBER_FIELDS.includes(field)) {
      const oldIds = currentDetail.value[field] || []
      const newIds = val || []
      const arraysEqual = Array.isArray(oldIds) && Array.isArray(newIds) && oldIds.length === newIds.length && oldIds.every((v, i) => v === newIds[i])
      if (!arraysEqual) {
          const oldNames = Array.isArray(oldIds) ? oldIds.map(id => getUserName(id)).filter(Boolean).join('、') : '未分配'
          const newNames = Array.isArray(newIds) ? newIds.map(id => getUserName(id)).filter(Boolean).join('、') : '未分配'
          const fieldLabel = MEMBER_FIELD_LABELS[field] || field
          const { confirmed, remark } = await confirmTransfer({ fieldLabel, oldName: oldNames || '未分配', newName: newNames || '未分配' })
          if (!confirmed) {
              cancelEdit()
              return
          }
          const result = await store.updateField(currentDetail.value, field, val, remark)
          if (result.success) {
              Message.success('转交成功')
              currentDetail.value[field] = val
              cancelEdit()
          } else {
              Message.error(result.msg || '更新失败')
          }
          return
      }
      // 数组未变更，直接取消编辑
      cancelEdit()
      return
  }

  const result = await store.updateField(currentDetail.value, field, val)
  if (result.success) {
      Message.success('更新成功')
      currentDetail.value[field] = val
      if (field === 'iteration_id') {
          const plan = releasePlanOptions.value.find(p => p.release_id === val)
          currentDetail.value.release_names = plan ? plan.release_name : null
      }
      cancelEdit()
  } else {
      Message.error(result.msg || '更新失败')
  }
}

const createForm = reactive({
  title: '',
  type: '',
  priority: 'medium',
  status: '',
  // 状态初始值留空，待选择项目后由工作流节点动态填充选项
  project_id: null,
  module_id: null,
  assignee_ids: [],
  parent_id: null,
  start_date: '',
  end_date: '',
  description: '',
  iteration_id: null,
  tags: [],
  risk_level: 'low',
})

const fileList = ref([])

const handleUploadSuccess = (response, uploadFile, uploadFiles) => {
  if (response.code !== 200) {
    Message.error(response.msg || '上传失败')
  }
}

const handleRemoveFile = (file) => {
  const index = fileList.value.indexOf(file)
  if (index !== -1) {
    fileList.value.splice(index, 1)
  }
}

// 下拉选项数据从 store 映射，避免修改模板
const projectOptions = computed(() => store.projectOptions)
const moduleOptions = computed(() => store.moduleOptions)
const releasePlanOptions = computed(() => store.releasePlanOptions)
const parentRequirementOptions = computed(() => store.parentRequirementOptions)
const loadingParentReqs = computed(() => store.loadingParentReqs)

/**
 * 代理 store.fetchParentRequirements，供模板 :remote-method 绑定
 * Args:
 *   query (string) : 搜索关键词
 */
const fetchParentRequirements = (query) => store.fetchParentRequirements(query)

// 工作流状态 Composable（模块级单例缓存，跨组件共享）
const {
  statusCache: workflowStatusCache,
  loadStatusOptions,
  getStatusOptions,
  toStatusMap,
  lookupStatusLabel,
  registerProjectSpaces
} = useWorkflowStatus()

/**
 * 创建表单状态下拉：随所选项目变化实时更新（computed 自动响应缓存写入）
 */
const dynamicStatusOptions = computed(() => getStatusOptions(createForm.project_id))

/** 状态缓存预热中标志：与 store.loading 联合控制 v-loading，防止列表首次渲染时显示原始英文 key */
const isStatusLoading = ref(false)

/**
 * 加载需求列表，并在数据就绪后同步预热工作流状态缓存
 * isStatusLoading 持续保持 loading 遮罩，直到状态缓存也准备好
 * 列表首次渲染时即可直接显示正确的中文标签，不会出现英文 key 闪烁
 * Returns: Promise<void>
 */
const fetchDataAndStatus = async () => {
  isStatusLoading.value = true
  try {
    await store.fetchData()
    const projectIds = [...new Set(
      store.data
        .filter(item => !item.is_sub && item.project_id)
        .map(item => item.project_id)
    )]
    if (projectIds.length > 0) {
      await Promise.all(projectIds.map(pid => loadStatusOptions(pid)))
    }
  } finally {
    isStatusLoading.value = false
  }
}

const tagOptions = ref([
  { label: '前端', value: '前端' },
  { label: '后端', value: '后端' },
  { label: 'UI', value: 'UI' },
  { label: 'Bug', value: 'Bug' },
  { label: '优化', value: '优化' },
  { label: '急需', value: '急需' }
])

// 监听创建表单项目 ID 变化，联动加载模块、发版计划和工作流状态
watch(() => createForm.project_id, async (newVal) => {
  createForm.module_id = null
  createForm.iteration_id = null
  store.fetchModules(newVal)
  store.fetchReleasePlans(newVal)
  if (newVal) {
    const projectInfo = store.projectOptions.find(p => p.project_id === newVal)
    await loadStatusOptions(newVal, projectInfo?.space_id || null)
  }
})

// 初始化数据
onMounted(async () => {
  loadReqFields()
  if (route.query.filter_status) {
    store.setFilter('filter_status', route.query.filter_status)
  }
  if (route.query.has_delay) {
    store.setFilter('filter_status', 'delayed')
  }
  // 拉取项目列表并注册项目→空间映射，后续 loadStatusOptions 即可自动传入 space_id
  await store.fetchProjects()
  registerProjectSpaces(store.projectOptions)
  fetchUsers()
  // 加载动态角色字段定义
  loadDynamicRoleFields()
  // 并行拉取统计，串行等待列表+状态缓存全部就绪
  store.fetchStatistics()
  await fetchDataAndStatus()
})

const requirementTypeOptions = computed(() => {
  return Object.entries(REQUIREMENT_TYPE_MAP).map(([key, value]) => ({
    label: value,
    value: key
  }))
})

const priorityOptions = [
  { label: '高', value: 'high' },
  { label: '中', value: 'medium' },
  { label: '低', value: 'low' }
]

const handleCreateSubmit = async () => {
  try {
    const attachments = fileList.value.map(file => {
      if (file.response && file.response.code === 200) {
        return { name: file.name, url: file.response.data.url }
      }
      return null
    }).filter(item => item !== null)

    const payload = {
      ...createForm,
      create_by: userStore.name || 'Unknown',
      tags: JSON.stringify(createForm.tags),
      attachments: JSON.stringify(attachments),
      start_date: createForm.start_date ? new Date(createForm.start_date).toISOString().split('T')[0] : null,
      end_date: createForm.end_date ? new Date(createForm.end_date).toISOString().split('T')[0] : null,
      iteration_id: createForm.iteration_id || null,
      assignee_ids: createForm.assignee_ids || [],
      project_id: createForm.project_id || null,
      module_id: createForm.module_id || null,
      parent_id: createForm.parent_id || null,
    }
    const result = await store.createItem(payload)
    if (result.success) {
      Message.success('创建成功')
      createDialogVisible.value = false
      fileList.value = []
      Object.assign(createForm, {
        title: '', type: '', priority: 'medium', status: '',
        project_id: null, module_id: null, assignee_ids: [], parent_id: null,
        start_date: '', end_date: '', description: '', iteration_id: null,
        tags: [], risk_level: 'low',
      })
    } else {
      Message.error(result.msg)
    }
  } catch (error) {
    console.error('创建需求失败:', error)
    Message.error('创建失败')
  }
}

const openDetail = async (row) => {
  // 重置 UI 状态，避免上次操作残留影响当前展示
  activeEditField.value = ''
  editingValue.value = null
  isCommentExpanded.value = false
  commentContent.value = ''

  // 深拷贝数据，防止响应式绑定污染列表数据
  currentDetail.value = JSON.parse(JSON.stringify(row))
  activeTab.value = 'detail'
  detailDrawerVisible.value = true

  // 预加载该项目的工作流状态选项（利用缓存，首次才发请求）
  if (row.project_id && !row.is_sub) {
    const projectInfo = store.projectOptions.find(p => p.project_id === row.project_id)
    loadStatusOptions(row.project_id, projectInfo?.space_id || null)
  }

  // 加载工作流可用流转操作（非子需求时）
  if (!row.is_sub) {
    loadAvailableTransitions(row)
  } else {
    availableTransitions.value = []
  }

  // 并发加载子需求和子任务（store action 已内含列表进度同步逻辑）
  const subResult = await store.loadSubItemsForDetail(row)
  if (subResult.success) {
    currentDetail.value.children = subResult.children
    currentDetail.value.tasks = subResult.tasks
  }

  // 子需求需要回显父需求名称 - 委托给 store
  if (row.is_sub && (row.parent_id || row.real_parent_id || row.requirement_id)) {
    await store.loadParentInfo(row)
  }
}

// 在 store 数据树中查找需求行，委托给 store
const findRequirementInStore = (reqId) => store.findItemInStore(reqId)

const progressPercentage = computed(() => {
  return getProgressPercentage(currentDetail.value)
})

const handleSubRequirementsUpdate = (list) => {
  currentDetail.value.children = list
}

const handleSubTasksUpdate = (list) => {
  currentDetail.value.tasks = list
}

/**
 * 详情弹窗状态下拉映射：子需求用静态子需求常量，父需求从工作流缓存动态取
 * Returns: { value: label } 对象格式，兼容 v-for="(label, key)" 语法
 */
const currentStatusMap = computed(() => {
  if (currentDetail.value.is_sub) return SUB_REQUIREMENT_STATUS_MAP
  return toStatusMap(getStatusOptions(currentDetail.value.project_id))
})

/**
 * 获取需求状态中文标签
 * 子需求优先查静态常量；父需求优先从工作流缓存取用户自定义节点名称
 * 缓存未命中时直接展示原始值（可能为英文 key，比硬编码错误映射更诚实）
 * Args:
 *   status (string): 状态值
 *   isSub (boolean): 是否为子需求
 * Returns:
 *   string: 中文标签
 */
const getStatusLabel = (status, isSub = false) => {
  if (!status) return ''
  if (isSub) return SUB_REQUIREMENT_STATUS_MAP[status] || lookupStatusLabel(status) || status
  // 工作流缓存（用户自定义节点名）→ 静态常量兜底 → 原始值
  return lookupStatusLabel(status) || REQUIREMENT_STATUS_MAP[status] || status
}


// 状态变更 - 业务逻辑委托给 store
const handleStatusChange = async (newStatus) => {
  const result = await store.updateStatus(currentDetail.value, newStatus)
  if (result.success) {
      Message.success('状态更新成功')
      currentDetail.value.status = newStatus
      // 完成/关闭时记录完成时间
      if (['completed', 'closed'].includes(newStatus)) {
          currentDetail.value.completed_at = new Date().toISOString().replace('T', ' ').substring(0, 19)
      }
      // 更新进度（仅在无子项时由状态映射决定）
      if (result.newProgress !== undefined) {
          const hasChildren = (currentDetail.value.children && currentDetail.value.children.length > 0) ||
                              (currentDetail.value.tasks && currentDetail.value.tasks.length > 0)
          if (currentDetail.value.is_sub || !hasChildren) {
              currentDetail.value.progress = result.newProgress
          }
      }
  } else {
      Message.error(result.msg || '状态更新失败')
  }
}

// 删除需求 - 确认弹窗留在组件层，业务逻辑委托给 store
const handleDelete = (row) => {
  const isSub = row.is_sub
  ElMessageBox.confirm(
    `确定要删除${isSub ? '子' : ''}需求 "${row.title}" 吗？删除后不可恢复。`,
    '警告',
    { confirmButtonText: '确定', cancelButtonText: '取消', type: 'warning' }
  ).then(async () => {
      const id = isSub ? String(row.req_id).replace('sub_', '') : row.req_id
      const result = await store.deleteItem(id, isSub)
      if (result.success) {
          Message.success('删除成功')
          if (detailDrawerVisible.value && currentDetail.value.req_id === row.req_id) {
              detailDrawerVisible.value = false
          }
      } else {
          Message.error(result.msg || '删除失败')
      }
  }).catch(() => {})
}

// 进度更新 - 业务逻辑委托给 store
const handleProgressChange = async (val) => {
  const result = await store.updateProgress(currentDetail.value.req_id, val)
  if (result.success) {
      Message.success('进度更新成功')
  } else {
      Message.error(result.msg || '进度更新失败')
  }
}

const copyLink = () => {
  const url = window.location.href // 实际场景可能是带ID的特定URL
  navigator.clipboard.writeText(url).then(() => {
    Message.success('链接已复制')
  })
}

const toggleStar = async () => {
  if (!currentDetail.value) return
  const result = await store.toggleFollowItem(currentDetail.value)
  if (result.success) {
    currentDetail.value.is_followed = result.is_followed
    Message.success(currentDetail.value.is_followed ? '已关注' : '已取消关注')
  } else {
    Message.error(result.msg)
  }
}

const getProjectName = (id) => {
  const project = projectOptions.value.find(p => p.project_id === id)
  return project ? project.project_name : id
}



const handleRefresh = () => {
  fetchDataAndStatus()
}

const handleSearch = () => {
  // 列表筛选栏手动搜索时，清除高级筛选参数
  store.clearAdvancedFilters()
  fetchDataAndStatus()
}

// =====================================================================
// 工作流流转操作
// =====================================================================

/**
 * 加载当前需求可用的工作流流转操作
 * @param {Object} row - 需求数据对象
 */
const loadAvailableTransitions = async (row) => {
  try {
    const res = await getEntityWorkflowState({
      entity_type: 'requirement',
      entity_id: row.req_id
    })
    if (res.data?.code === 200 && res.data?.data?.available_transitions) {
      availableTransitions.value = res.data.data.available_transitions
    } else {
      availableTransitions.value = []
    }
  } catch (e) {
    availableTransitions.value = []
  }
}

/**
 * 获取流转按钮类型（根据边类型映射颜色）
 * @param {string} edgeType - 连线类型
 * @returns {string} Element Plus 按钮类型
 */
const getTransitionButtonType = (edgeType) => {
  if (edgeType === 'reject') return 'warning'
  return 'primary'
}

/**
 * 点击流转操作按钮，弹出确认对话框
 * @param {Object} transition - 流转操作对象（含 edge_id, target_node_id, edge_label 等）
 */
const onTransitionClick = (transition) => {
  pendingTransition.value = transition
  transitionRemark.value = ''
  transitionDialogVisible.value = true
}

/**
 * 确认执行工作流流转
 */
const confirmTransition = async () => {
  if (!pendingTransition.value) return
  try {
    const res = await manualTransition({
      entity_type: 'requirement',
      entity_id: currentDetail.value.req_id,
      target_node_id: pendingTransition.value.target_node_id,
      remark: transitionRemark.value || undefined
    })
    if (res.data?.code === 200) {
      Message.success('流转操作成功')
      transitionDialogVisible.value = false
      // 更新当前详情的状态
      if (res.data.data?.current_status) {
        currentDetail.value.status = res.data.data.current_status
      }
      // 刷新可用操作列表
      availableTransitions.value = res.data.data?.available_transitions || []
      // 刷新列表数据
      fetchDataAndStatus()
    } else {
      Message.error(res.data?.msg || '流转操作失败')
    }
  } catch (e) {
    Message.error(e.response?.data?.detail || '流转操作失败')
  }
}

const handleCreate = () => {
  createDialogVisible.value = true
}

const handlePageChange = (page) => {
  store.currentPage = page
  fetchDataAndStatus()
}

// 辅助函数
const getPriorityType = (priority) => {
  const map = { high: 'danger', medium: 'warning', low: 'success' }
  return map[priority] || 'info'
}

const getStatusType = (status, isSub = false) => {
  if (!status) return 'info'
  
  const map = isSub ? SUB_REQUIREMENT_STATUS_TYPE_MAP : REQUIREMENT_STATUS_TYPE_MAP
  if (map[status]) return map[status]
  
  // 回退查找
  const otherMap = isSub ? REQUIREMENT_STATUS_TYPE_MAP : SUB_REQUIREMENT_STATUS_TYPE_MAP
  if (otherMap[status]) return otherMap[status]
  
  return 'info'
}

const getRequirementTypeType = (type) => {
  return REQUIREMENT_TYPE_COLOR_MAP[type] || 'info'
}

const getRequirementTypeLabel = (type) => {
  return REQUIREMENT_TYPE_MAP[type] || (type ? type.toUpperCase() : '产品需求')
}

// 进度计算委托给 store（内含递归子项计算逻辑）
const getProgressPercentage = (row) => store.getProgressPercentage(row)
const handleDetailRoute = async (id) => {
    // If current detail is already this ID, skip
    let currentId = currentDetail.value.req_id
    if (currentDetail.value.original_req_id) currentId = currentDetail.value.original_req_id
    else if (typeof currentId === 'string' && currentId.startsWith('sub_')) currentId = currentId.replace('sub_', '')
    
    if (detailDrawerVisible.value && String(currentId) === String(id)) return

    try {
        // Use get_item_detail to handle both parent and sub-requirements
        // Pass ID as is (e.g. "sub_123" or "123")
        const res = await request({
            url: `/api/requirement/detail/${id}`,
            method: 'get'
        })
        if (res.code === 200 && res.data) {
            const data = res.data
            openDetail(data)
        }
    } catch (e) {
        console.error('Failed to fetch detail from route:', e)
    }
}

watch(
  () => route.params.id,
  (newId) => {
    if (newId) {
      handleDetailRoute(newId)
    } else {
        if (detailDrawerVisible.value) {
            detailDrawerVisible.value = false
        }
    }
  },
  { immediate: true }
)

watch(detailDrawerVisible, (val) => {
    if (!val) {
        if (route.params.id) {
            router.push({ name: 'RequirementMgt' })
        }
        currentDetail.value = {}
    } else {
        let id = currentDetail.value.req_id
        // Keep the ID format consistent with URL (e.g. sub_123)
        // If it's a sub-requirement and has original_req_id, we prefer the formatted ID (sub_...)
        // But the router param might be just the number if entered manually.
        // However, with our new logic, we should encourage using sub_ prefix for sub-requirements in URL.
        
        // Logic:
        // 1. If we have req_id like "sub_123", use it.
        // 2. If we have req_id like 123 and is_sub=true, format it to "sub_123".
        
        let targetId = id
        if (currentDetail.value.is_sub && !String(id).startsWith('sub_')) {
             targetId = `sub_${id}`
        }
        
        // 只有当当前URL中没有ID或者ID不匹配时才跳转
        if (targetId && String(route.params.id) !== String(targetId)) {
             router.push({ name: 'RequirementDetail', params: { id: targetId } })
        }
    }
})
</script>
<style scoped>
@import '@/assets/css/common/layout.css';
@import '@/assets/css/RequirementMgt/RequirementMgtView.css';

/* 根元素填满可用高度，禁止外层滚动 */
.requirement-mgt-view {
  height: 100%;
  overflow: hidden;
}

/* 修复新建需求弹窗header下方留白过多的问题 */
:deep(.requirement-drawer .el-drawer__header) {
  margin-bottom: -10px;
  padding-bottom: 5px;
}

/* 强制穿透 el-tabs 内部样式，确保滚动生效 */
:deep(.detail-tabs) {
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

:deep(.detail-tabs .el-tabs__header) {
  margin-bottom: 12px;
  flex-shrink: 0;
}

:deep(.detail-tabs .el-tabs__content) {
  flex: 1;
  overflow: hidden;
  min-height: 0;
  height: 0;
}

:deep(.detail-tabs .el-tab-pane) {
  height: 100%;
}

.attachment-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-top: 12px;
}
.attachment-item {
  display: flex;
  align-items: center;
  padding: 8px 12px;
  background-color: #f5f7fa;
  border-radius: 4px;
  cursor: pointer;
  transition: all 0.3s;
  border: 1px solid transparent;
  max-width: 100%;
}
.attachment-item:hover {
  background-color: #eef1f6;
  border-color: #dcdfe6;
  transform: translateY(-1px);
  box-shadow: 0 2px 8px rgba(0,0,0,0.05);
}
.file-icon {
  display: flex;
  align-items: center;
  margin-right: 8px;
}
.file-info {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.file-name {
  font-size: 13px;
  color: #606266;
}
.text-primary {
  color: #409EFF;
}
.text-info {
  color: #909399;
}

.comment-placeholder {
   padding: 12px 16px;
   background-color: #f8fafc;
   border: 1px dashed #dcdfe6;
   border-radius: 6px;
   cursor: pointer;
   min-height: 48px;
   display: flex;
   align-items: center;
   transition: all 0.3s;
 }
 .comment-placeholder:hover {
   background-color: #f0f2f5;
   border-color: #409eff;
 }
 .placeholder-content {
   display: flex;
   align-items: center;
   color: #94a3b8;
   font-size: 14px;
 }
.comment-editor {
  margin-top: 10px;
}
.comment-actions {
  display: flex;
  justify-content: flex-end;
  gap: 10px;
  margin-top: 10px;
}

.upload-trigger-icon {
  cursor: pointer;
  color: #409EFF;
  transition: all 0.3s;
  padding: 4px;
  border-radius: 50%;
}
.upload-trigger-icon:hover {
  background-color: #ecf5ff;
}

.attachment-item .delete-btn {
  display: none;
  cursor: pointer;
  color: #909399;
  font-size: 14px;
  margin-left: 8px;
}

.attachment-item:hover .delete-btn {
  display: block;
}

.attachment-item .delete-btn:hover {
  color: #f56c6c;
}
</style>
