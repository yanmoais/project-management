<template>
  <div class="test-plan-view">
    <el-container class="layout-container">
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>计划分类</span>
        </div>
        <el-menu
          :default-active="activeMenu"
          class="el-menu-vertical"
          @select="handleMenuSelect"
        >
          <el-menu-item index="all">
            <el-icon><List /></el-icon>
            <span>所有计划</span>
            <span class="badge">{{ statistics.all }}</span>
          </el-menu-item>
          <el-menu-item index="my">
            <el-icon><User /></el-icon>
            <span>我的计划</span>
            <span class="badge">{{ statistics.my }}</span>
          </el-menu-item>
          <el-menu-item index="1">
            <el-icon><VideoPlay /></el-icon>
            <span>进行中</span>
            <span class="badge">{{ statistics.running }}</span>
          </el-menu-item>
          <el-menu-item index="0">
            <el-icon><CircleCheck /></el-icon>
            <span>已完成</span>
            <span class="badge">{{ statistics.closed }}</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>项目归属</span>
        </div>
        <el-menu 
          :default-active="activeMenu"
          class="el-menu-vertical"
          @select="handleMenuSelect"
        >
          <el-menu-item 
            v-for="proj in statistics.projects" 
            :key="proj.project_id" 
            :index="'project-' + proj.project_id"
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
            v-hasPermi="['quality:plan:add']"
            text
            class="quick-action-btn"
            @click="handleCreate"
          >
            <el-icon class="mr-2 text-primary">
              <CirclePlus />
            </el-icon>
            新建计划
          </el-button>
          <el-button
            v-hasPermi="['quality:plan:export']"
            text
            class="quick-action-btn"
          >
            <el-icon class="mr-2 text-success">
              <Download />
            </el-icon>
            导出数据
          </el-button>
        </div>
      </el-aside>
      
      <el-main class="right-content">
        <div
          v-loading="loading"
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
              <span class="total-count">共 {{ tableData.length }} 个计划</span>
            </div>
            <div class="header-right">
              <el-button
                v-hasPermi="['quality:plan:add']"
                type="primary"
                @click="handleCreate"
              >
                <el-icon class="mr-1">
                  <Plus />
                </el-icon>新建计划
              </el-button>
              <el-dropdown
                v-hasPermi="['quality:plan:remove', 'quality:plan:export']"
                trigger="click"
              >
                <el-button>
                  <el-icon class="mr-1">
                    <More />
                  </el-icon>更多操作
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item v-if="checkPermission(['quality:plan:remove'])">
                      批量删除
                    </el-dropdown-item>
                    <el-dropdown-item
                      v-if="checkPermission(['quality:plan:export'])"
                      divided
                    >
                      导出Excel
                    </el-dropdown-item>
                  </el-dropdown-menu>
                </template>
              </el-dropdown>
              
              <el-radio-group
                v-model="viewMode"
                @change="changeViewMode"
              >
                <el-radio-button value="list">
                  <el-icon><List /></el-icon> 列表视图
                </el-radio-button>
                <el-radio-button value="card">
                  <el-icon><Grid /></el-icon> 卡片视图
                </el-radio-button>
              </el-radio-group>

              <div class="icon-actions">
                <el-button
                  circle
                  text
                  @click="fetchData"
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
              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">状态</span>
                  <el-select
                    v-model="filterStatus"
                    placeholder="全部状态"
                    clearable
                  >
                    <el-option
                      label="开启"
                      :value="1"
                    />
                    <el-option
                      label="关闭"
                      :value="0"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">版本</span>
                  <el-select
                    v-model="filterVersion"
                    placeholder="全部版本"
                    clearable
                    filterable
                    allow-create
                  >
                    <el-option
                      v-for="item in versionOptions"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </div>
              </el-col>
              
              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">测试负责人</span>
                  <el-select
                    v-model="filterOwnerId"
                    placeholder="全部测试负责人"
                    clearable
                    filterable
                  >
                    <el-option
                      v-for="item in userList"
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
                  />
                </div>
              </el-col>
              <el-col :span="6">
                <div class="filter-item">
                  <span class="label">计划名称</span>
                  <el-input
                    v-model="searchQuery"
                    placeholder="请输入计划名称"
                    clearable
                    @keyup.enter="fetchData"
                  />
                </div>
              </el-col>
              <el-col
                class="filter-actions"
                style="margin-top: 15px;"
              >
                <el-button @click="resetFilters">
                  重置
                </el-button>
                <el-button
                  type="primary"
                  @click="fetchData"
                >
                  搜索
                </el-button>
              </el-col>
            </el-row>
          </div>

          <el-table 
            :data="paginatedTableData" 
            style="width: 100%" 
            :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
          >
            <el-table-column
              type="index"
              label="ID"
              width="80"
              align="center"
              sortable
            />
            <template
              v-for="key in activePlanFields"
              :key="key"
            >
              <el-table-column
                v-if="key === 'plan_name'"
                prop="plan_name"
                :label="getPlanFieldLabel(key)"
                show-overflow-tooltip
                min-width="250"
              >
                <template #default="{ row }">
                  <span
                    class="title-text hover:text-primary cursor-pointer"
                    @click="handlePlanDetail(row)"
                  >{{ row.plan_name }}</span>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'project_name'"
                prop="project_name"
                :label="getPlanFieldLabel(key)"
                width="170"
                show-overflow-tooltip
              />
              
              <el-table-column
                v-else-if="key === 'release_name'"
                prop="release_name"
                :label="getPlanFieldLabel(key)"
                min-width="300"
              >
                <template #default="{ row }">
                  <template v-if="row.release_name">
                    <!-- 将逗号分隔的字符串解析为数组 -->
                    <template
                      v-for="(names, _) in [row.release_name.split(',').map(n => n.trim()).filter(Boolean)]"
                      :key="_"
                    >
                      <div style="display: flex; align-items: center; gap: 4px; flex-wrap: nowrap;">
                        <!-- 第一个版本名称 -->
                        <el-tag
                          size="small"
                          effect="plain"
                          type="info"
                          style="max-width: 180px; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; flex-shrink: 1;"
                        >
                          {{ names[0] }}
                        </el-tag>
                        <!-- 是否包含回滚版本 -->
                        <el-tooltip
                          v-if="names.some(n => n.includes('回滚'))"
                          content="该计划内含已回滚版本需求"
                          placement="top"
                        >
                          <el-icon style="color: #e6a23c; flex-shrink: 0;">
                            <Warning />
                          </el-icon>
                        </el-tooltip>
                        <!-- 超出1个时显示 +N 徽标，悬浮展示全部 -->
                        <el-tooltip
                          v-if="names.length > 1"
                          placement="top"
                        >
                          <template #content>
                            <div style="max-width: 320px;">
                              <div
                                v-for="(name, idx) in names"
                                :key="idx"
                                style="padding: 3px 0; display: flex; align-items: center; gap: 6px;"
                              >
                                <el-icon
                                  v-if="name.includes('回滚')"
                                  style="color: #e6a23c;"
                                >
                                  <Warning />
                                </el-icon>
                                <span>{{ name }}</span>
                              </div>
                            </div>
                          </template>
                          <el-tag
                            size="small"
                            type="warning"
                            effect="dark"
                            style="cursor: pointer; flex-shrink: 0;"
                          >
                            +{{ names.length - 1 }}
                          </el-tag>
                        </el-tooltip>
                      </div>
                    </template>
                  </template>
                  <span v-else>-</span>
                </template>
              </el-table-column>

              <el-table-column
                v-else-if="key === 'version'"
                prop="version"
                :label="getPlanFieldLabel(key)"
                width="120"
                align="center"
              >
                <template #default="{ row }">
                  <el-tag effect="plain">
                    {{ row.version || '-' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'status'"
                prop="status"
                :label="getPlanFieldLabel(key)"
                width="100"
                align="center"
              >
                <template #default="{ row }">
                  <el-tag
                    :type="getStatusType(row.status)"
                    effect="dark"
                  >
                    {{ getStatusLabel(row.status) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'progress'"
                prop="progress"
                :label="getPlanFieldLabel(key)"
                width="180"
                align="center"
              >
                <template #default="{ row }">
                  <div
                    class="attr-value"
                    style="flex: 1; display: flex; align-items: center;"
                  >
                    <el-progress 
                      :percentage="row.progress || 0" 
                      :status="(row.progress || 0) === 100 ? 'success' : ''"
                      style="width: 100px; margin-right: 8px;"
                      :stroke-width="6"
                      :show-text="false"
                    />
                    <span>{{ row.progress || 0 }}%</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'owner_name'"
                prop="owner_name"
                :label="getPlanFieldLabel(key)"
                width="150"
              >
                <template #default="{ row }">
                  <div class="assignee-cell">
                    <el-avatar
                      :size="24"
                      :style="{ backgroundColor: getAvatarColor(row.owner_name) }"
                      class="mr-2"
                    >
                      {{ row.owner_name ? row.owner_name.charAt(0) : '-' }}
                    </el-avatar>
                    <span>{{ row.owner_name || '-' }}</span>
                  </div>
                </template>
              </el-table-column>

              <el-table-column
                v-else-if="key === 'start_time'"
                prop="start_time"
                :label="getPlanFieldLabel(key)"
                width="120"
                align="center"
                sortable
              />
              <el-table-column
                v-else-if="key === 'end_time'"
                prop="end_time"
                :label="getPlanFieldLabel(key)"
                width="120"
                align="center"
                sortable
              />
              <el-table-column
                v-else-if="key === 'create_by'"
                prop="create_by"
                :label="getPlanFieldLabel(key)"
                width="120"
                align="center"
              />
              <el-table-column
                v-else-if="key === 'create_time'"
                prop="create_time"
                :label="getPlanFieldLabel(key)"
                width="170"
                align="center"
                sortable
              >
                <template #default="{ row }">
                  {{ formatDateTime(row.create_time) }}
                </template>
              </el-table-column>
            </template>
            <el-table-column
              label="操作"
              width="150"
              fixed="right"
              align="center"
            >
              <template #default="{ row }">
                <el-button
                  v-hasPermi="['quality:plan:edit']"
                  link
                  type="primary"
                  @click="handleEdit(row)"
                >
                  <el-icon><Edit /></el-icon>
                </el-button>
                <el-button
                  v-hasPermi="['quality:plan:query']"
                  link
                  type="success"
                  @click="handlePlanDetail(row)"
                >
                  <el-icon><View /></el-icon>
                </el-button>
                <el-button
                  v-hasPermi="['quality:plan:remove']"
                  link
                  type="danger"
                  @click="handleDelete(row)"
                >
                  <el-icon><Delete /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>
          <CommonPagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :total="tableData.length"
            :page-sizes="[10, 20, 30, 50]"
            @change="handlePageChange"
          />
        </div>
      </el-main>
    </el-container>
    
    <el-drawer
      v-model="drawerVisible"
      :title="isEdit ? '编辑测试计划' : '新建测试计划'"
      size="800px"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="100px"
      >
        <el-form-item
          label="计划名称"
          prop="plan_name"
        >
          <el-input
            v-model="form.plan_name"
            placeholder="请输入计划名称"
          />
        </el-form-item>
        <el-form-item
          label="版本"
          prop="version"
        >
          <el-select
            v-model="form.version"
            filterable
            allow-create
            default-first-option
            placeholder="选择或输入版本"
            style="width: 100%"
          >
            <el-option
              v-for="item in versionOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item
          label="状态"
          prop="status"
        >
          <el-radio-group v-model="form.status">
            <el-radio :value="1">
              进行中
            </el-radio>
            <el-radio :value="2">
              已结束
            </el-radio>
          </el-radio-group>
        </el-form-item>

        <el-form-item
          label="所属项目"
          prop="project_id"
        >
          <el-select 
            v-model="form.project_id" 
            filterable 
            placeholder="请选择所属项目" 
            style="width: 100%"
          >
            <el-option 
              v-for="item in projectOptions" 
              :key="item.project_id" 
              :label="item.project_name" 
              :value="item.project_id" 
            />
          </el-select>
        </el-form-item>

        <el-form-item
          label="测试负责人"
          prop="owner_ids"
        >
          <el-select
            v-model="form.owner_ids"
            multiple
            collapse-tags
            collapse-tags-tooltip
            filterable
            placeholder="请选择测试负责人"
            style="width: 100%"
          >
            <el-option
              v-for="user in userList"
              :key="user.user_id"
              :label="user.nickname || user.username"
              :value="user.user_id"
            />
          </el-select>
        </el-form-item>
        <el-form-item
          label="开始时间"
          prop="start_time"
        >
          <el-date-picker
            v-model="form.start_time"
            type="date"
            placeholder="选择开始时间"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item
          label="结束时间"
          prop="end_time"
        >
          <el-date-picker
            v-model="form.end_time"
            type="date"
            placeholder="选择结束时间"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item
          label="备注"
          prop="remark"
        >
          <el-input
            v-model="form.remark"
            type="textarea"
            :rows="3"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <div style="flex: auto">
          <el-button @click="drawerVisible = false">
            取消
          </el-button>
          <el-button
            type="primary"
            @click="handleSubmit"
          >
            确定
          </el-button>
        </div>
      </template>
    </el-drawer>

    <!-- 详情抽屉 -->
    <DetailDrawer
      v-model="detailDrawerVisible"
      default-size="70%"
    >
      <template #header-status>
        <el-dropdown
          trigger="click"
          @command="handlePlanStatusChange"
        >
          <el-button
            class="status-dropdown-btn"
            round
          >
            {{ getStatusLabel(currentPlan.status) }}
            <el-icon class="el-icon--right">
              <ArrowDown />
            </el-icon>
          </el-button>
          <template #dropdown>
            <el-dropdown-menu>
              <el-dropdown-item
                v-for="opt in TEST_PLAN_STATUS_OPTIONS"
                :key="opt.value"
                :command="opt.value"
                :class="{ 'is-active-status': currentPlan.status === opt.value }"
              >
                <div class="status-dropdown-item">
                  <span>{{ opt.label }}</span>
                  <span
                    v-if="currentPlan.status === opt.value"
                    class="current-tag"
                  >(当前)</span>
                </div>
              </el-dropdown-item>
            </el-dropdown-menu>
          </template>
        </el-dropdown>
      </template>
      <template #header-id>
        ID: {{ currentPlan.plan_id }}
      </template>
      <template #header-title>
        <el-tag
          effect="plain"
          class="mr-2"
        >
          {{ currentPlan.version || '-' }}
        </el-tag>
        <h2 class="header-title mr-4">
          {{ currentPlan.plan_name }}
        </h2>
      </template>

      <!-- 左侧：详细信息 tabs -->
      <el-tabs
        v-model="activeDetailTab"
        class="detail-tabs"
      >
        <el-tab-pane
          label="详细信息"
          name="detail"
        >
          <div class="detail-tab-scroll">
            <div class="detail-section">
              <h3 class="section-title">
                执行统计
              </h3>
              <div
                v-if="planStats.total === 0"
                class="empty-case-placeholder"
              >
                <el-empty description="该测试计划没有测试内容" />
              </div>
              <div
                v-else
                class="execution-stats"
              >
                <el-row :gutter="20">
                  <el-col :span="6">
                    <div class="stat-card">
                      <div class="stat-value">
                        {{ planStats.total }}
                      </div>
                      <div class="stat-label">
                        总用例数
                      </div>
                    </div>
                  </el-col>
                  <el-col :span="6">
                    <div class="stat-card">
                      <div class="stat-value text-primary">
                        {{ planStats.progress }}%
                      </div>
                      <div class="stat-label">
                        测试执行进度
                      </div>
                    </div>
                  </el-col>
                  <el-col :span="6">
                    <div class="stat-card">
                      <div class="stat-value text-success">
                        {{ planStats.passRate }}%
                      </div>
                      <div class="stat-label">
                        通过率
                      </div>
                    </div>
                  </el-col>
                  <el-col :span="6">
                    <div class="stat-card">
                      <div class="stat-value text-danger">
                        {{ planStats.bugCount }}
                      </div>
                      <div class="stat-label">
                        缺陷数
                      </div>
                    </div>
                  </el-col>
                </el-row>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane
          label="关联用例"
          name="case"
        >
          <div class="detail-tab-scroll p-4">
            <div class="flex justify-between items-center mb-4">
              <div class="flex items-center">
                <el-button
                  v-if="checkPermission(['quality:plan:edit'])"
                  type="primary"
                  size="small"
                  @click="openPlanCaseDialog"
                >
                  关联测试用例
                </el-button>
              </div>
            </div>
            <TestCaseListTable
              :data="paginatedPlanCases"
              :selection="false"
              :show-actions="true"
              @title-click="openDetail"
              @delete="handleRemoveCase"
            />
          </div>
          <CommonPagination
            v-model:current-page="planCasePage"
            v-model:page-size="planCasePageSize"
            :total="filteredPlanCases.length"
          />
        </el-tab-pane>
            
        <el-tab-pane
          label="关联缺陷"
          name="bug"
        >
          <div class="detail-tab-scroll p-4">
            <DefectListTable 
              :data="defectList" 
              :loading="defectLoading" 
              @title-click="openDefectDetail" 
            />
            <CommonPagination
              v-model:current-page="defectPage"
              v-model:page-size="defectPageSize"
              :total="defectTotal"
              @change="fetchDefects"
            />
          </div>
        </el-tab-pane>
      </el-tabs>

      <!-- 右侧：基础信息 -->
      <template #right-content>
        <div class="attr-item">
          <span class="attr-label">版本</span>
          <span class="attr-value">{{ currentPlan.version || '-' }}</span>
        </div>
        <div class="attr-item">
          <span class="attr-label">所属项目</span>
          <span class="attr-value">{{ getProjectName(currentPlan.project_id) }}</span>
        </div>
        <div class="attr-item">
          <span class="attr-label">状态</span>
          <span class="attr-value">
            <el-dropdown
              trigger="click"
              @command="handlePlanStatusChange"
            >
              <el-button
                class="status-dropdown-btn"
                round
                size="small"
                style="height: 24px; padding: 0 10px; min-height: 24px;"
              >
                {{ getStatusLabel(currentPlan.status) }}
                <el-icon class="el-icon--right"><ArrowDown /></el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item
                    v-for="opt in TEST_PLAN_STATUS_OPTIONS"
                    :key="opt.value"
                    :command="opt.value"
                  >
                    {{ opt.label }}
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </span>
        </div>
        <div class="attr-item">
          <span class="attr-label">测试负责人</span>
          <span class="attr-value">
            <div class="flex items-center">
              <el-avatar
                :size="20"
                :style="{ backgroundColor: getAvatarColor(currentPlan.owner_name) }"
                class="mr-2"
              >
                {{ (currentPlan.owner_name || '-').charAt(0) }}
              </el-avatar>
              {{ currentPlan.owner_name || '-' }}
            </div>
          </span>
        </div>
        <div class="attr-item">
          <span class="attr-label">开始时间</span>
          <span class="attr-value">{{ currentPlan.start_time || '-' }}</span>
        </div>
        <div class="attr-item">
          <span class="attr-label">结束时间</span>
          <span class="attr-value">{{ currentPlan.end_time || '-' }}</span>
        </div>
        <div class="attr-item">
          <span class="attr-label">创建人</span>
          <span class="attr-value">{{ currentPlan.create_by || '-' }}</span>
        </div>
        <div class="attr-item">
          <span class="attr-label">创建时间</span>
          <span class="attr-value text-gray-400">{{ formatDateTime(currentPlan.create_time) }}</span>
        </div>
        <div class="attr-item">
          <span class="attr-label">更新人</span>
          <span class="attr-value">{{ currentPlan.update_by || '-' }}</span>
        </div>
        <div class="attr-item">
          <span class="attr-label">更新时间</span>
          <span class="attr-value text-gray-400">{{ formatDateTime(currentPlan.update_time) }}</span>
        </div>
      </template>
    </DetailDrawer>

    <!-- 规划测试内容弹窗 -->
    <el-dialog
      v-model="planCaseDialogVisible"
      title="关联测试用例"
      width="1200px"
    >
      <div class="filter-bar-unified mb-4">
        <el-row :gutter="12">
          <el-col :span="5">
            <el-input
              v-model="caseSearchQuery"
              placeholder="用例名称"
              clearable
            />
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="caseFilterStatus"
              placeholder="状态"
              clearable
            >
              <el-option
                v-for="(label, value) in TEST_CASE_STATUS_MAP"
                :key="value"
                :label="label"
                :value="value"
              />
            </el-select>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="caseFilterCreator"
              placeholder="创建人"
              clearable
              filterable
            >
              <el-option
                v-for="user in userList"
                :key="user.user_id"
                :label="user.nickname || user.username"
                :value="user.nickname || user.username"
              />
            </el-select>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="caseFilterLevel"
              placeholder="等级"
              clearable
            >
              <el-option
                v-for="item in TEST_CASE_LEVEL_OPTIONS"
                :key="item.value"
                :label="item.label"
                :value="item.value"
              />
            </el-select>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="caseFilterType"
              placeholder="类型"
              clearable
            >
              <el-option
                v-for="(label, value) in TEST_CASE_TYPE_MAP"
                :key="value"
                :label="label"
                :value="value"
              />
            </el-select>
          </el-col>
          <el-col :span="3">
            <el-button @click="resetCaseFilters">
              重置
            </el-button>
            <el-button
              type="primary"
              @click="fetchAvailableCases"
            >
              搜索
            </el-button>
          </el-col>
        </el-row>
      </div>
      <el-table 
        ref="caseTableRef" 
        v-loading="caseLoading" 
        :data="allCases"
        height="450"
        @selection-change="handleCaseSelectionChange"
      >
        <el-table-column
          type="selection"
          width="55"
        />
        <el-table-column
          prop="case_code"
          label="ID"
          width="100"
        />
        <el-table-column
          prop="case_name"
          label="用例名称"
          show-overflow-tooltip
        />
        <el-table-column
          prop="case_level"
          label="等级"
          width="80"
          align="center"
        >
          <template #default="{ row }">
            <el-tag size="small">
              {{ row.case_level }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="case_status"
          label="状态"
          width="100"
          align="center"
        >
          <template #default="{ row }">
            <el-tag
              size="small"
              :type="TEST_CASE_STATUS_TYPE_MAP[row.case_status]"
            >
              {{ TEST_CASE_STATUS_MAP[row.case_status] }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="create_by"
          label="创建人"
          width="120"
        />
        <el-table-column
          prop="plan_id"
          label="版本"
          width="150"
        >
          <template #default="{ row }">
            <span
              v-if="row.plan_id === currentPlan.plan_id"
              class="text-success"
            >当前版本</span>
            <span v-else-if="row.plan_id">{{ row.plan_name || row.plan_id }}</span>
            <span
              v-else
              class="text-info"
            >未规划</span>
          </template>
        </el-table-column>
      </el-table>
      <template #footer>
        <span class="dialog-footer">
          <div class="flex justify-between items-center w-full">
            <div>
              <el-button @click="planCaseDialogVisible = false">取消</el-button>
              <el-button
                type="primary"
                @click="submitPlanCases"
              >确定</el-button>
            </div>
          </div>
        </span>
      </template>
    </el-dialog>
    
    <!-- 字段设置弹窗 -->
    <FieldSettingsDialog
      v-model="fieldSettingsVisible"
      :categories="planFieldCategories"
      :default-selected="defaultPlanFields"
      :field-labels="planFieldLabels"
      storage-key="test_plan_list"
      @save="onFieldSettingsSave"
    />
  </div>
</template>

<script setup>
import { ref, reactive, shallowRef, onMounted, computed, watch } from 'vue'
import { useRouter } from 'vue-router'
import { listTestPlans, createTestPlan, updateTestPlan, deleteTestPlan, getTestPlanStatistics, getTestPlanVersions } from '@/api/TestMgt/TestPlan'
import { listTestCases, updateTestCase, deleteTestCase, batchCloneTestCase, associateTestCase } from '@/api/TestMgt/TestCase'
import { getProjectList } from '@/api/RequirementMgt/RequirementMgtView'
import { getDefectList } from '@/api/QualityMgt/QualityMgt'
import { useUserList } from '@/composables/useUserList'
import { useTransferConfirm } from '@/composables/useTransferConfirm'
import { getDynamicRoleFields } from '@/api/WorkflowMgt/workflowApi'
import { useUserStore } from '@/store/Auth/user'
import { ElMessage, ElMessageBox } from 'element-plus'
import { formatDateTime } from '@/utils/format'
import { checkPermission } from '@/utils/permission'
import CommonPagination from '@/components/CommonPagination.vue'
import TestCaseListTable from '@/components/TestMgt/TestCaseListTable.vue'
import DefectListTable from '@/components/DefectListTable.vue'
import DetailDrawer from '@/components/common/DetailDrawer.vue'
import FieldSettingsDialog from '@/components/common/FieldSettingsDialog.vue'
import { 
  Search, Plus, List, VideoPlay, CircleCheck, Download, User, Refresh, CirclePlus, Briefcase,
  ArrowDown, Star, Link, Edit, Picture, Document, Close, Warning, View, Delete, Grid, Setting, More
} from '@element-plus/icons-vue'
import { 
  TEST_PLAN_STATUS_MAP, 
  TEST_PLAN_STATUS_TYPE_MAP,
  TEST_PLAN_STATUS_OPTIONS,
  TEST_CASE_LEVEL_OPTIONS,
  TEST_CASE_TYPE_MAP,
  TEST_CASE_STATUS_MAP,
  TEST_CASE_STATUS_TYPE_MAP,
  DEFECT_PRIORITY_MAP,
  DEFECT_SEVERITY_MAP,
  DEFECT_STATUS_MAP,
  DEFECT_SEVERITY_TYPE_MAP,
  DEFECT_STATUS_TYPE_MAP,
  DEFECT_PRIORITY_TYPE_MAP,
  PRIORITY_MAP
} from '@/utils/constants'

const { userList, getAvatarColor, getUserName } = useUserList(true)
const userStore = useUserStore()
const tableData = shallowRef([])
const loading = ref(false)
const searchQuery = ref('')
const filterStatus = ref(null)
const filterVersion = ref(null)
const filterProjectId = ref(null)
const filterOwnerId = ref(null)
const dateRange = ref([])
const drawerVisible = ref(false)
const isEdit = ref(false)
const formRef = ref(null)
const activeMenu = ref('all')
const viewMode = ref('list')
const changeViewMode = (mode) => {
  viewMode.value = mode
}
const filterCreateBy = ref(null)
const projectOptions = ref([])

// Pagination
const currentPage = ref(1)
const pageSize = ref(20)

const paginatedTableData = computed(() => {
    const start = (currentPage.value - 1) * pageSize.value
    const end = start + pageSize.value
    return tableData.value.slice(start, end)
})

const handlePageChange = () => {
    // Client-side pagination, no fetch needed
}

// 详情抽屉相关
const detailDrawerVisible = ref(false)
const currentPlan = ref({})
const activeDetailTab = ref('case') // Default to case tab as per new design
const planStats = reactive({
    total: 0,
    progress: 0,
    passRate: 0,
    bugCount: 0,
    cases: []
})

// 缺陷关联相关
const defectList = shallowRef([])
const defectLoading = ref(false)
const defectPage = ref(1)
const defectPageSize = ref(20)
const defectTotal = ref(0)

const fetchDefects = async () => {
    if (!currentPlan.value.plan_id) return
    defectLoading.value = true
    try {
        const params = {
            plan_id: currentPlan.value.plan_id,
            page: defectPage.value,
            page_size: defectPageSize.value
        }
        const res = await getDefectList(params)
        if (res && res.code === 200) {
             defectList.value = Array.isArray(res.data) ? res.data : (res.data.items || [])
             defectTotal.value = res.data.total || defectList.value.length
        } else if (Array.isArray(res)) {
             defectList.value = res
             defectTotal.value = res.length
        } else {
             defectList.value = []
             defectTotal.value = 0
        }
        planStats.bugCount = defectTotal.value
    } catch (e) {
        console.error(e)
        defectList.value = []
        defectTotal.value = 0
        planStats.bugCount = 0
    } finally {
        defectLoading.value = false
    }
}

// 规划测试内容相关
const planCaseDialogVisible = ref(false)
const allCases = ref([])
const selectedCases = ref([])
const caseSearchQuery = ref('')
const caseFilterLevel = ref(null)
const caseFilterType = ref(null)
const caseFilterStatus = ref(null)
const caseFilterCreator = ref(null)
const caseLoading = ref(false)

const statistics = reactive({
  all: 0,
  running: 0,
  closed: 0,
  my: 0,
  projects: []
})

const form = reactive({
  plan_id: null,
  plan_name: '',
  version: '',
  status: 1,
  project_id: null,
  owner_ids: [],
  start_time: '',
  end_time: '',
  remark: ''
})

const rules = {
  plan_name: [{ required: true, message: '请输入计划名称', trigger: 'blur' }],
  owner_ids: [{ required: true, message: '请选择测试负责人', trigger: 'change', type: 'array' }]
}

const versionOptions = ref([])

const fetchVersions = async () => {
  try {
    const res = await getTestPlanVersions()
    if (res.code === 200) {
      versionOptions.value = (res.data || []).map(v => ({ value: v, label: v }))
    }
  } catch (e) {
    console.error(e)
  }
}

// ───── 字段设置相关 ─────
const fieldSettingsVisible = ref(false)

// ------------------------------------------------------------------
// 动态角色字段（由工作流分支节点定义）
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

const basePlanFieldLabels = {
  plan_name: '计划名称',
  project_name: '所属项目',
  release_name: '发版计划',
  version: '版本',
  status: '状态',
  progress: '测试进度',
  owner_name: '测试负责人',
  start_time: '开始时间',
  end_time: '结束时间',
  create_by: '创建人',
  create_time: '创建时间'
}

/**
 * 合并静态字段标签和动态角色字段标签
 */
const planFieldLabels = computed(() => {
  const labels = { ...basePlanFieldLabels }
  for (const role of dynamicRoleFields.value) {
    labels[`role__${role.role_key}`] = role.role_name
  }
  return labels
})

/**
 * 字段分类列表（包含动态角色字段分类）
 */
const planFieldCategories = computed(() => {
  const base = [
    {
      name: '基础字段',
      items: [
        { key: 'plan_name', label: '计划名称', disabled: true },
        { key: 'project_name', label: '所属项目' },
        { key: 'release_name', label: '发版计划' },
        { key: 'version', label: '版本' },
        { key: 'status', label: '状态' },
        { key: 'progress', label: '测试进度' }
      ]
    },
    {
      name: '人员与时间',
      items: [
        { key: 'owner_name', label: '测试负责人' },
        { key: 'start_time', label: '开始时间' },
        { key: 'end_time', label: '结束时间' },
        { key: 'create_by', label: '创建人' },
        { key: 'create_time', label: '创建时间' }
      ]
    }
  ]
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

const defaultPlanFields = ['plan_name', 'project_name', 'release_name', 'version', 'status', 'progress', 'owner_name', 'start_time', 'end_time', 'create_by', 'create_time']
const activePlanFields = ref([])

const buildPlanStorageKey = () => {
  const base = 'FIELD_SETTINGS:test_plan_list'
  try {
    const u = JSON.parse(localStorage.getItem('user') || '{}')
    const uid = u?.username || u?.name || 'anonymous'
    return `${base}:${uid}`
  } catch (e) {
    return `${base}:anonymous`
  }
}

const loadPlanFields = () => {
  const key = buildPlanStorageKey()
  const saved = localStorage.getItem(key)
  if (saved) {
    try {
      const arr = JSON.parse(saved)
      activePlanFields.value = Array.isArray(arr) ? arr : defaultPlanFields
      return
    } catch (e) {}
  }
  activePlanFields.value = defaultPlanFields
}
loadPlanFields()

const openFieldSettings = () => {
  fieldSettingsVisible.value = true
}

const onFieldSettingsSave = (arr) => {
  activePlanFields.value = [...arr]
}

const getPlanFieldLabel = (k) => planFieldLabels.value[k] || k

const fetchProjects = async () => {
    try {
        const res = await getProjectList({ page: 1, page_size: 100 })
        if (res.rows) {
            projectOptions.value = res.rows
        } else if (res.code === 200) {
            projectOptions.value = res.data.items || res.data
        }
    } catch (e) {
        console.error(e)
    }
}

const getProjectName = (id) => {
    const p = projectOptions.value.find(item => item.project_id === id)
    return p ? p.project_name : '-'
}

const getStatusLabel = (status) => TEST_PLAN_STATUS_MAP[status] || status
const getStatusType = (status) => TEST_PLAN_STATUS_TYPE_MAP[status] || 'info'

/**
 * 测试计划状态变更处理
 * 参数：
 *     status (Number): 目标状态值
 */
const handlePlanStatusChange = async (status) => {
    if (status === currentPlan.value.status) return
    try {
        const res = await updateTestPlan({
            plan_id: currentPlan.value.plan_id,
            status: status
        })
        if (res.code === 200 || res.plan_id) {
            ElMessage.success('状态更新成功')
            currentPlan.value.status = status
            await fetchData()
            await fetchStatistics()
        } else {
            ElMessage.error(res.msg || '更新失败')
        }
    } catch (error) {
        console.error(error)
        ElMessage.error('更新失败')
    }
}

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

const fetchStatistics = async () => {
  try {
    const res = await getTestPlanStatistics()
    if (res.code === 200) {
      Object.assign(statistics, res.data)
    }
  } catch (e) {
    console.error(e)
  }
}

// 存储实际应用到表格的筛选条件
const appliedPlanFilters = reactive({
    type: null,
    level: null,
    status: null
})

const filteredPlanCases = computed(() => {
    let cases = planStats.cases || []
    
    if (appliedPlanFilters.type !== null) {
        cases = cases.filter(c => c.case_type === appliedPlanFilters.type)
    }
    
    if (appliedPlanFilters.level !== null) {
        cases = cases.filter(c => c.case_level === appliedPlanFilters.level)
    }
    
    if (appliedPlanFilters.status !== null) {
        cases = cases.filter(c => c.case_status === appliedPlanFilters.status)
    }
    
    return cases
})

const planCasePage = ref(1)
const planCasePageSize = ref(20)

const paginatedPlanCases = computed(() => {
    const start = (planCasePage.value - 1) * planCasePageSize.value
    const end = start + planCasePageSize.value
    return filteredPlanCases.value.slice(start, end)
})

const router = useRouter()

const openDetail = (row) => {
    const routeData = router.resolve({
        path: `/quality/case/detail/${row.case_id}`
    })
    window.open(routeData.href, '_blank')
}

const openDefectDetail = (row) => {
    const routeData = router.resolve({
        path: `/quality/defect/detail/${row.defect_id}`
    })
    window.open(routeData.href, '_blank')
}




const fetchData = async () => {
  loading.value = true
  const params = {
    plan_name: searchQuery.value
  }
  if (filterStatus.value !== null && filterStatus.value !== '') {
    params.status = filterStatus.value
  }
  if (filterProjectId.value) {
    params.project_id = filterProjectId.value
  }
  if (filterOwnerId.value) {
    params.owner_id = filterOwnerId.value
  }
  if (filterVersion.value) {
    params.version = filterVersion.value
  }
  if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
  }
  
  try {
        const res = await listTestPlans(params)
        let data = []
        if (res && res.code === 200) {
            data = res.data || []
        } else if (Array.isArray(res)) {
            data = res
        }
        
        tableData.value = data
  } catch (e) {
    console.error(e)
    tableData.value = []
  } finally {
    loading.value = false
  }
}

const handleMenuSelect = (index) => {
  activeMenu.value = index
  // Reset filters
  filterStatus.value = null
  filterProjectId.value = null
  filterOwnerId.value = null
  
  if (index === 'all') {
    // do nothing
  } else if (index === 'my') {
    filterOwnerId.value = userStore.userInfo?.id || userStore.userInfo?.user_id
  } else if (index === '1') {
    filterStatus.value = 1
  } else if (index === '0') {
    filterStatus.value = 0
  } else if (index.startsWith('project-')) {
    filterProjectId.value = parseInt(index.replace('project-', ''))
  }
  
  fetchData()
}

const resetFilters = () => {
  searchQuery.value = ''
  filterStatus.value = null
  filterVersion.value = null
  filterProjectId.value = null
  filterOwnerId.value = null
  dateRange.value = []
  // activeMenu.value = 'all'
  fetchData()
}

const handleCreate = () => {
  isEdit.value = false
  form.plan_id = null
  form.plan_name = ''
  form.version = ''
  form.status = 1
  form.project_id = null
  form.owner_id = null
  form.start_time = ''
  form.end_time = ''
  form.remark = ''
  drawerVisible.value = true
}

const handleEdit = (row) => {
  isEdit.value = true
  // 手动复制属性以避免响应式问题
  form.plan_id = row.plan_id
  form.plan_name = row.plan_name
  form.version = row.version
  form.status = row.status
  form.project_id = row.project_id
  form.owner_ids = row.owner_ids || (row.owner_id ? [row.owner_id] : [])
  form.start_time = row.start_time
  form.end_time = row.end_time
  form.remark = row.remark
  // 记录原始负责人数组，用于提交时检测转单
  form._originalOwnerIds = [...(form.owner_ids || [])]
  
  drawerVisible.value = true
}

const handleDelete = (row) => {
  ElMessageBox.confirm('确认删除该测试计划吗？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(async () => {
    try {
        await deleteTestPlan(row.plan_id)
        ElMessage.success('删除成功')
        fetchData()
    } catch (e) {
        console.error(e)
    }
  })
}

const { confirmTransfer } = useTransferConfirm()

const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (valid) {
      try {
        if (isEdit.value) {
          // 编辑模式下检测负责人是否变更（多选数组比较）
          const oldIds = form._originalOwnerIds || []
          const newIds = form.owner_ids || []
          const ownerChanged = JSON.stringify(oldIds) !== JSON.stringify(newIds)
          let transferRemark = ''
          if (ownerChanged) {
            const oldName = oldIds.map(id => getUserName(id)).filter(Boolean).join('、') || '未分配'
            const newName = newIds.map(id => getUserName(id)).filter(Boolean).join('、') || '未分配'
            const { confirmed, remark } = await confirmTransfer({ fieldLabel: '测试负责人', oldName, newName })
            if (!confirmed) return
            transferRemark = remark
          }
          const payload = { ...form }
          delete payload._originalOwnerIds
          delete payload._originalOwnerId
          if (transferRemark) payload.transfer_remark = transferRemark
          await updateTestPlan(payload)
          ElMessage.success(ownerChanged ? '转交成功' : '更新成功')
        } else {
          await createTestPlan(form)
          ElMessage.success('创建成功')
        }
        drawerVisible.value = false
        fetchData()
        fetchVersions()
      } catch (e) {
        console.error(e)
      }
    }
  })
}

// 详情 Drawer 逻辑
const handlePlanDetail = async (row) => {
    currentPlan.value = row
    activeDetailTab.value = 'detail'
    defectPage.value = 1
    await Promise.all([
        fetchPlanCases(row.plan_id),
        fetchDefects()
    ])
    detailDrawerVisible.value = true
}

const fetchPlanCases = async (planId) => {
    try {
        // 获取该计划下的所有用例
        const res = await listTestCases({ plan_id: planId })
        const cases = Array.isArray(res) ? res : (res.data || [])
        planStats.cases = cases
        
        // 计算统计信息
        const total = cases.length
        if (total === 0) {
            planStats.total = 0
            planStats.progress = 0
            planStats.passRate = 0
            return
        }
        
        // 已执行用例：case_status 不等于 0（0=未执行）
        const executed = cases.filter(c => c.case_status !== 0 && c.case_status !== undefined && c.case_status !== null).length
        const passed = cases.filter(c => c.case_status === 1).length // 1: 通过
        
        planStats.total = total
        // 测试进度 = 已执行用例数 / 总用例数 × 100%
        planStats.progress = Math.round((executed / total) * 100)
        // 通过率 = 通过用例数 / 已执行用例数 × 100%
        planStats.passRate = executed > 0 ? Math.round((passed / executed) * 100) : 0
    } catch (e) {
        console.error(e)
    }
}

// 规划测试内容
const caseTableRef = ref(null)

const fetchAvailableCases = async () => {
    caseLoading.value = true
    try {
        const params = {
            case_name: caseSearchQuery.value
        }
        if (caseFilterStatus.value !== null && caseFilterStatus.value !== '') params.case_status = caseFilterStatus.value
        if (caseFilterLevel.value) params.case_level = caseFilterLevel.value
        if (caseFilterType.value) params.case_type = caseFilterType.value
        if (caseFilterCreator.value) params.create_by = caseFilterCreator.value
        
        const res = await listTestCases(params)
        const cases = Array.isArray(res) ? res : (res.data || [])
        
        // Custom Sort: Current Plan -> Other Plans (A-Z) -> No Plan -> Case ID (A-Z)
        cases.sort((a, b) => {
            const planA = a.plan_name || ''
            const planB = b.plan_name || ''
            const hasPlanA = !!a.plan_id
            const hasPlanB = !!b.plan_id
            const isCurrentA = a.plan_id === currentPlan.value.plan_id
            const isCurrentB = b.plan_id === currentPlan.value.plan_id
            
            // 0. Prioritize Current Plan
            if (isCurrentA && !isCurrentB) return -1
            if (!isCurrentA && isCurrentB) return 1
            
            // 1. Sort by Plan existence (Has Plan first)
            if (hasPlanA && !hasPlanB) return -1
            if (!hasPlanA && hasPlanB) return 1
            
            // 2. If both have plans (and not current plan, or both current plan), sort by plan name
            if (hasPlanA && hasPlanB) {
                if (planA !== planB) {
                    return planA.localeCompare(planB, 'zh-CN')
                }
            }
            
            // 3. Sort by Case ID (case_code)
            const idA = String(a.case_code || a.case_id)
            const idB = String(b.case_code || b.case_id)
            return idA.localeCompare(idB, undefined, { numeric: true })
        })
        
        allCases.value = cases
    } catch (e) {
        console.error(e)
    } finally {
        caseLoading.value = false
        // 移除自动勾选逻辑，确保默认不选中任何数据
        if (caseTableRef.value) {
            caseTableRef.value.clearSelection()
        }
    }
}

const resetCaseFilters = () => {
  caseSearchQuery.value = ''
  caseFilterStatus.value = null
  caseFilterLevel.value = null
  caseFilterType.value = null
  caseFilterCreator.value = null
  fetchAvailableCases()
}

const openPlanCaseDialog = async () => {
    planCaseDialogVisible.value = true
    // 重置选择，不默认勾选任何数据
    selectedCases.value = []
    
    // Fetch initial list
    await fetchAvailableCases()
}

const handleCaseSelectionChange = (selection) => {
    // This event fires whenever selection changes.
    // BUT it only returns selection for CURRENT page/data.
    // If we filter, we might lose selection of hidden items?
    // Element Plus table selection behavior: 
    // If we don't use reserve-selection, it clears.
    // We should use reserve-selection.
    selectedCases.value = selection
}

const submitPlanCases = async () => {
    if (selectedCases.value.length === 0) {
        ElMessage.warning('请选择要关联的测试用例')
        return
    }

    try {
        // 调用后端关联接口 (智能判断绑定或克隆)
        const res = await associateTestCase({
            plan_id: currentPlan.value.plan_id,
            case_ids: selectedCases.value.map(c => c.case_id)
        })
        
        if (res.code === 200) {
            ElMessage.success(res.msg || '关联测试用例成功')
            planCaseDialogVisible.value = false
            // 刷新详情页的统计数据
            fetchPlanCases(currentPlan.value.plan_id)
            // 刷新主列表（因为进度可能变化）
            fetchData()
        }
    } catch (e) {
        console.error(e)
        ElMessage.error('操作失败')
    }
}

const handleRemoveCase = (row) => {
    ElMessageBox.confirm('确认将该测试用例从当前计划中移除吗？（仅解除关联）', '提示', {
        confirmButtonText: '确定',
        cancelButtonText: '取消',
        type: 'warning'
    }).then(async () => {
        try {
            // Update plan_id to null instead of deleting
            await updateTestCase({
                case_id: row.case_id,
                plan_id: null
            })
            ElMessage.success('移除成功')
            // Refresh
            fetchPlanCases(currentPlan.value.plan_id)
            fetchData() // Refresh main list stats
        } catch (e) {
            console.error(e)
        }
    })
}

watch(activeDetailTab, (val) => {
    if (val === 'bug') {
        fetchDefects()
    }
})

onMounted(() => {
  loadDynamicRoleFields()
  fetchStatistics()
  fetchData()
  fetchProjects()
  fetchVersions()
})
</script>

<style scoped>
@import '@/assets/css/TestMgt/TestPlanView.css';
</style>
