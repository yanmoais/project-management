<template>
  <div class="test-case-view">
    <el-container class="layout-container">
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>用例分类</span>
        </div>
        <el-menu
          :default-active="activeMenu"
          class="el-menu-vertical"
          @select="handleMenuSelect"
        >
          <el-menu-item index="all">
            <el-icon><List /></el-icon>
            <span>所有用例</span>
            <span class="badge">{{ statistics.all }}</span>
          </el-menu-item>
          <el-menu-item index="my">
            <el-icon><User /></el-icon>
            <span>我的用例</span>
            <span class="badge">{{ statistics.my }}</span>
          </el-menu-item>
          <el-menu-item index="1">
            <el-icon><Monitor /></el-icon>
            <span>功能测试</span>
            <span class="badge">{{ statistics.type_1 }}</span>
          </el-menu-item>
          <el-menu-item index="2">
            <el-icon><Timer /></el-icon>
            <span>性能测试</span>
            <span class="badge">{{ statistics.type_2 }}</span>
          </el-menu-item>
          <el-menu-item index="3">
            <el-icon><Lock /></el-icon>
            <span>安全性测试</span>
            <span class="badge">{{ statistics.type_3 }}</span>
          </el-menu-item>
          <el-menu-item index="4">
            <el-icon><Refresh /></el-icon>
            <span>回归测试</span>
            <span class="badge">{{ statistics.type_4 }}</span>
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
            v-hasPermi="['quality:case:add']"
            text
            class="quick-action-btn"
            @click="handleCreate"
          >
            <el-icon class="mr-2 text-primary">
              <CirclePlus />
            </el-icon>
            新建用例
          </el-button>
          <el-button
            v-hasPermi="['quality:case:export']"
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
              <span class="total-count">共 {{ tableData.length }} 个用例</span>
            </div>
            <div class="header-right">
              <el-button
                v-hasPermi="['quality:case:add']"
                type="primary"
                @click="handleCreate"
              >
                <el-icon class="mr-1">
                  <Plus />
                </el-icon>新建用例
              </el-button>
              <el-dropdown
                v-hasPermi="['quality:case:remove', 'quality:case:export']"
                trigger="click"
              >
                <el-button>
                  <el-icon class="mr-1">
                    <More />
                  </el-icon>更多操作
                </el-button>
                <template #dropdown>
                  <el-dropdown-menu>
                    <el-dropdown-item v-if="checkPermission(['quality:case:remove'])">
                      批量删除
                    </el-dropdown-item>
                    <el-dropdown-item
                      v-if="checkPermission(['quality:case:export'])"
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
                  <span class="label">所属计划</span>
                  <el-select
                    v-model="filterPlanId"
                    placeholder="全部计划"
                    clearable
                    filterable
                  >
                    <el-option
                      v-for="plan in planList"
                      :key="plan.plan_id"
                      :label="plan.plan_name"
                      :value="plan.plan_id"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">等级</span>
                  <el-select
                    v-model="filterLevel"
                    placeholder="全部等级"
                    clearable
                  >
                    <el-option
                      v-for="item in TEST_CASE_LEVEL_OPTIONS"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">状态</span>
                  <el-select
                    v-model="filterStatus"
                    placeholder="全部状态"
                    clearable
                  >
                    <el-option
                      label="未执行"
                      :value="0"
                    />
                    <el-option
                      label="通过"
                      :value="1"
                    />
                    <el-option
                      label="阻塞"
                      :value="2"
                    />
                    <el-option
                      label="失败"
                      :value="3"
                    />
                    <el-option
                      label="遗留"
                      :value="4"
                    />
                  </el-select>
                </div>
              </el-col>

              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">创建人</span>
                  <el-select
                    v-model="filterCreateBy"
                    placeholder="全部创建人"
                    clearable
                    filterable
                  >
                    <el-option
                      v-for="item in userList"
                      :key="item.user_id"
                      :label="item.nickname || item.username"
                      :value="item.nickname || item.username"
                    />
                  </el-select>
                </div>
              </el-col>

              <el-col :span="6">
                <div class="filter-item">
                  <span class="label">用例名称</span>
                  <el-input
                    v-model="searchQuery"
                    placeholder="请输入用例名称"
                    clearable
                    @keyup.enter="fetchData"
                  />
                </div>
              </el-col>
              <el-col :span="6">
                <div
                  class="filter-item"
                  style="margin-top: 15px;"
                >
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
              <el-col class="filter-actions">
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
            v-loading="loading"
            :data="paginatedTableData"
            style="width: 100%"
            :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
            row-key="case_id"
            default-expand-all
            :tree-props="{ children: 'children', hasChildren: 'hasChildren' }"
            :span-method="objectSpanMethod"
          >
            <template
              v-for="key in activeCaseFields"
              :key="key"
            >
              <el-table-column
                v-if="key === 'plan_name'"
                :label="getCaseFieldLabel(key)"
                min-width="230"
                show-overflow-tooltip
              >
                <template #default="{ row }">
                  <div
                    v-if="row.is_group"
                    class="directory-row"
                    @click="openPlanDetail(row)"
                  >
                    <el-icon
                      class="mr-1 text-primary"
                      style="margin-bottom: 5px;"
                    >
                      <Briefcase />
                    </el-icon>
                    <span
                      class="font-bold cursor-pointer hover:text-primary"
                      style="white-space: nowrap;"
                    >{{ row.case_name }}</span>
                    <el-tag
                      size="small"
                      type="info"
                      class="ml-2"
                      style="flex-shrink: 0;"
                    >
                      {{ row.children ? row.children.length : 0 }} 个用例
                    </el-tag>
                  </div>
                  <div v-else />
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'case_code'"
                prop="case_code"
                :label="getCaseFieldLabel(key)"
                width="150"
                align="center"
                sortable
              />
              
              <el-table-column
                v-else-if="key === 'case_name'"
                prop="case_name"
                :label="getCaseFieldLabel(key)"
                show-overflow-tooltip
                min-width="420"
              >
                <template #default="{ row }">
                  <div v-if="row.is_group" />
                  <div
                    v-else-if="row.is_directory"
                    class="directory-row"
                    @click="openDirectory(row)"
                  >
                    <span class="title-text cursor-pointer">{{ row.case_name }}</span>
                  </div>
                  <div v-else>
                    <span
                      class="title-text hover:text-primary cursor-pointer"
                      @click="openDetail(row)"
                    >{{ row.case_name }}</span>
                  </div>
                </template>
              </el-table-column>

              <el-table-column
                v-else-if="key === 'release_name'"
                prop="release_name"
                :label="getCaseFieldLabel(key)"
                min-width="220"
                show-overflow-tooltip
              >
                <template #default="{ row }">
                  <span v-if="!row.is_group">{{ row.release_name || '-' }}</span>
                </template>
              </el-table-column>
              
              <el-table-column
                v-else-if="key === 'case_type'"
                prop="case_type"
                :label="getCaseFieldLabel(key)"
                width="100"
                align="center"
              >
                <template #default="{ row }">
                  <span v-if="!row.is_group">{{ getTypeName(row.case_type) }}</span>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'case_level'"
                prop="case_level"
                :label="getCaseFieldLabel(key)"
                width="80"
                align="center"
              >
                <template #default="{ row }">
                  <el-tag
                    v-if="!row.is_group"
                    :type="getLevelTag(row.case_level)"
                    effect="dark"
                  >
                    {{ getLevelName(row.case_level) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'case_status'"
                prop="case_status"
                :label="getCaseFieldLabel(key)"
                width="100"
                align="center"
              >
                <template #default="{ row }">
                  <el-tag
                    v-if="!row.is_group"
                    :type="getStatusTag(row.case_status)"
                    effect="plain"
                  >
                    {{ getStatusName(row.case_status) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'create_by'"
                prop="create_by"
                :label="getCaseFieldLabel(key)"
                width="100"
                align="center"
              />
              <el-table-column
                v-else-if="key === 'create_time'"
                prop="create_time"
                :label="getCaseFieldLabel(key)"
                width="170"
                align="center"
                sortable
              >
                <template #default="{ row }">
                  <span v-if="!row.is_group">{{ formatDateTime(row.create_time) }}</span>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'executed_at'"
                prop="executed_at"
                :label="getCaseFieldLabel(key)"
                width="170"
                align="center"
                sortable
              >
                <template #default="{ row }">
                  <span v-if="!row.is_group">{{ row.executed_at ? formatDateTime(row.executed_at) : '-' }}</span>
                </template>
              </el-table-column>
            </template>
            <el-table-column
              label="操作"
              width="200"
              fixed="right"
              align="center"
            >
              <template #default="{ row }">
                <div v-if="!row.is_group">
                  <el-button
                    v-hasPermi="['quality:case:edit']"
                    link
                    type="primary"
                    @click="handleEdit(row)"
                  >
                    <el-icon><Edit /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['quality:case:query']"
                    link
                    type="success"
                    @click="openDetail(row)"
                  >
                    <el-icon><View /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['quality:case:edit']"
                    link
                    type="success"
                    @click="handleExecute(row)"
                  >
                    <el-icon><Check /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['quality:case:remove']"
                    link
                    type="danger"
                    @click="handleDelete(row)"
                  >
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </div>
              </template>
            </el-table-column>
          </el-table>

          <CommonPagination
            v-model:current-page="currentPage"
            v-model:page-size="pageSize"
            :total="tableData.length"
            @change="handlePageChange"
          />
        </div>
      </el-main>
    </el-container>

    <!-- Create/Edit Drawer -->
    <el-drawer
      v-model="drawerVisible"
      :title="isEdit ? '编辑测试用例' : '新建测试用例'"
      size="70%"
      class="test-case-drawer"
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="80px"
        class="drawer-form"
      >
        <div class="form-layout">
          <!-- 左侧内容 -->
          <div class="form-left">
            <el-form-item
              label="用例名称"
              prop="case_name"
              class="mb-4"
            />
            <div style="margin-bottom: 10px;">
              <el-input
                v-model="form.case_name"
                placeholder="请输入用例名称"
              />
            </div>
            <div class="rich-text-section">
              <div class="section-label">
                前置条件
              </div>
              <div class="editor-container">
                <QuillEditor
                  v-model:content="form.pre_condition"
                  content-type="html"
                  theme="snow"
                  toolbar="essential"
                />
              </div>
            </div>

            <div class="rich-text-section">
              <div class="section-label">
                执行步骤
              </div>
              <div class="editor-container">
                <QuillEditor
                  v-model:content="form.steps"
                  content-type="html"
                  theme="snow"
                  toolbar="essential"
                />
              </div>
            </div>

            <div class="rich-text-section">
              <div class="section-label">
                预期结果
              </div>
              <div class="editor-container">
                <QuillEditor
                  v-model:content="form.expected_result"
                  content-type="html"
                  theme="snow"
                  toolbar="essential"
                />
              </div>
            </div>
          </div>

          <!-- 右侧属性面板 -->
          <div class="form-right">
            <div class="attributes-panel">
              <h3 class="panel-title">
                基础信息
              </h3>
              <el-form-item
                label="关联需求"
                prop="req_id"
              >
                <RequirementSelect
                  v-model="form.req_id"
                  :initial-options="reqOptions"
                  @change="handleRequirementChange"
                />
              </el-form-item>

              <el-form-item
                label="所属计划"
                prop="plan_id"
              >
                <el-select
                  v-model="form.plan_id"
                  filterable
                  placeholder="选择所属计划"
                  style="width: 100%"
                >
                  <el-option
                    v-for="plan in planList"
                    :key="plan.plan_id"
                    :label="plan.plan_name"
                    :value="plan.plan_id"
                  />
                </el-select>
              </el-form-item>

              <el-form-item
                label="所属目录"
                prop="module_id"
              >
                <el-select
                  v-model="form.module_id"
                  filterable
                  allow-create
                  default-first-option
                  placeholder="选择或输入目录"
                  style="width: 100%"
                  @change="handleDirectoryChange"
                >
                  <el-option
                    v-for="item in directoryOptions"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </el-select>
              </el-form-item>

              <el-form-item
                label="用例类型"
                prop="case_type"
              >
                <el-select
                  v-model="form.case_type"
                  placeholder="选择用例类型"
                  style="width: 100%"
                >
                  <el-option
                    label="功能测试"
                    :value="1"
                  />
                  <el-option
                    label="性能测试"
                    :value="2"
                  />
                  <el-option
                    label="安全性测试"
                    :value="3"
                  />
                  <el-option
                    label="回归测试"
                    :value="4"
                  />
                  <el-option
                    label="其他"
                    :value="5"
                  />
                </el-select>
              </el-form-item>

              <el-form-item
                label="用例等级"
                prop="case_level"
              >
                <el-select
                  v-model="form.case_level"
                  placeholder="选择用例等级"
                  style="width: 100%"
                >
                  <el-option
                    v-for="item in TEST_CASE_LEVEL_OPTIONS"
                    :key="item.value"
                    :label="item.label"
                    :value="item.value"
                  />
                </el-select>
              </el-form-item>
            </div>
          </div>
        </div>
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

    <!-- Plan Detail Drawer -->
    <el-drawer
      v-model="planDrawerVisible"
      :with-header="false"
      size="70%"
      class="requirement-drawer"
    >
      <div class="drawer-header-custom">
        <div class="header-row-1">
          <div class="header-status">
            <el-tag effect="dark">
              用例执行详情
            </el-tag>
          </div>
        </div>
        <el-divider style="margin: 8px 0;" />
        <div class="header-row-2 flex items-center">
          <el-icon
            class="mr-2 text-primary"
            :size="20"
          >
            <Briefcase />
          </el-icon>
          <h2 class="header-title mr-4">
            {{ currentPlanDetail.plan_name || currentPlanDetail.case_name }}
          </h2>
          <el-tag
            style="margin-left: 5px;"
            size="small"
            type="info"
          >
            {{ currentPlanDetail.children ? currentPlanDetail.children.length : 0 }} 个用例
          </el-tag>
        </div>
      </div>

      <div class="drawer-content mt-2">
        <div class="form-layout">
          <!-- 左侧：Tabs (列表 & 评论) -->
          <div class="form-left">
            <el-tabs
              v-model="activePlanTab"
              class="detail-tabs"
            >
              <el-tab-pane
                label="用例列表"
                name="list"
              >
                <div class="detail-tab-scroll p-4">
                  <!-- 筛选区域 -->
                  <div class="filter-bar mb-4">
                    <el-row :gutter="12">
                      <el-col :span="6">
                        <el-select
                          v-model="planDetailFilterType"
                          placeholder="类型"
                          clearable
                          size="small"
                        >
                          <el-option
                            label="功能测试"
                            :value="1"
                          />
                          <el-option
                            label="性能测试"
                            :value="2"
                          />
                          <el-option
                            label="安全性测试"
                            :value="3"
                          />
                          <el-option
                            label="回归测试"
                            :value="4"
                          />
                          <el-option
                            label="其他"
                            :value="5"
                          />
                        </el-select>
                      </el-col>
                      <el-col :span="6">
                        <el-select
                          v-model="planDetailFilterLevel"
                          placeholder="等级"
                          clearable
                          size="small"
                        >
                          <el-option
                            v-for="item in TEST_CASE_LEVEL_OPTIONS"
                            :key="item.value"
                            :label="item.label"
                            :value="item.value"
                          />
                        </el-select>
                      </el-col>
                      <el-col :span="6">
                        <el-select
                          v-model="planDetailFilterStatus"
                          placeholder="状态"
                          clearable
                          size="small"
                        >
                          <el-option
                            label="未执行"
                            :value="0"
                          />
                          <el-option
                            label="通过"
                            :value="1"
                          />
                          <el-option
                            label="阻塞"
                            :value="2"
                          />
                          <el-option
                            label="失败"
                            :value="3"
                          />
                          <el-option
                            label="遗留"
                            :value="4"
                          />
                        </el-select>
                      </el-col>
                      <el-col
                        :span="6"
                        class="flex justify-end"
                      >
                        <el-button
                          size="small"
                          @click="resetPlanDetailFilters"
                        >
                          重置
                        </el-button>
                        <el-button
                          type="primary"
                          size="small"
                          @click="applyPlanDetailFilters"
                        >
                          搜索
                        </el-button>
                      </el-col>
                    </el-row>
                  </div>

                  <TestCaseListTable
                    :data="paginatedPlanCases"
                    @selection-change="handlePlanCaseSelectionChange"
                    @title-click="openDetail"
                  />
                  <CommonPagination
                    v-model:current-page="planCasePage"
                    v-model:page-size="planCasePageSize"
                    :total="filteredPlanCases.length"
                  />
                </div>
              </el-tab-pane>

              <el-tab-pane
                label="评论"
                name="comment"
              >
                <div class="detail-tab-scroll p-4">
                  <!-- Comments List -->
                  <div
                    v-if="currentPlanDetail.comments && currentPlanDetail.comments.length > 0"
                    class="comments-list mb-4"
                  >
                    <div
                      v-for="(comment, index) in paginatedPlanComments"
                      :key="index"
                      class="comment-item mb-4 p-3 bg-gray-50 rounded"
                    >
                      <div class="comment-header flex items-center mb-2">
                        <el-avatar
                          :size="24"
                          :style="{ backgroundColor: getAvatarColor(comment.name) }"
                          class="mr-2"
                        >
                          {{ (comment.name || '-').charAt(0).toUpperCase() }}
                        </el-avatar>
                        <span
                          class="font-bold text-gray-700 mr-4"
                          style="margin-right: 20px;"
                        >{{ comment.name }}</span>
                        <span class="text-xs text-gray-400">{{ comment.time }}</span>
                      </div>
                      <div
                        class="comment-content text-sm text-gray-600 pl-8"
                        style="margin-top: 10px;margin-left: 30px;"
                        v-html="comment.content"
                      />
                    </div>
                    <CommonPagination
                      v-if="currentPlanDetail.comments && currentPlanDetail.comments.length > 0"
                      v-model:current-page="planCommentPage"
                      v-model:page-size="planCommentPageSize"
                      :total="currentPlanDetail.comments.length"
                      :page-sizes="[5, 10, 20, 50]"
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
                    v-if="!isPlanCommentExpanded"
                    class="comment-placeholder"
                    @click="expandPlanComment"
                  >
                    <div class="placeholder-content">
                      <el-icon class="mr-2">
                        <Edit />
                      </el-icon>
                      <span class="text-gray-400">点击此处输入评论...</span>
                    </div>
                  </div>
                  <div
                    v-else
                    id="plan-comment-editor"
                    class="comment-editor"
                  >
                    <QuillEditor
                      ref="planCommentEditorRef"
                      v-model:content="planCommentContent"
                      content-type="html"
                      theme="snow"
                      toolbar="essential"
                      style="height: 150px;"
                    />
                    <div class="comment-actions mt-2 flex justify-end">
                      <el-button
                        size="small"
                        @click="cancelPlanComment"
                      >
                        取消
                      </el-button>
                      <el-button
                        type="primary"
                        size="small"
                        @click="submitPlanComment"
                      >
                        确定
                      </el-button>
                    </div>
                  </div>
                </div>
              </el-tab-pane>
            </el-tabs>
          </div>

          <!-- 右侧：基础信息及批量操作 -->
          <div class="form-right">
            <div class="attributes-panel">
              <h3 class="panel-title">
                基础信息
              </h3>
              <div class="attr-list-container">
                <div class="attr-item">
                  <span class="attr-label">计划名称</span>
                  <span class="attr-value">{{ currentPlanDetail.plan_name || currentPlanDetail.case_name }}</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">版本</span>
                  <span class="attr-value">{{ currentPlanDetail.version || '-' }}</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">状态</span>
                  <span class="attr-value">
                    <el-tag
                      :type="currentPlanDetail.status === 1 ? 'success' : 'info'"
                      size="small"
                      effect="plain"
                    >
                      {{ currentPlanDetail.status === 1 ? '开启' : '关闭' }}
                    </el-tag>
                  </span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">负责人</span>
                  <span class="attr-value">
                    <div
                      v-if="currentPlanDetail.owner_name"
                      class="flex items-center"
                    >
                      <el-avatar
                        :size="20"
                        :style="{ backgroundColor: getAvatarColor(currentPlanDetail.owner_name) }"
                        class="mr-2"
                      >
                        {{ (currentPlanDetail.owner_name || '-').charAt(0) }}
                      </el-avatar>
                      {{ currentPlanDetail.owner_name }}
                    </div>
                    <span v-else>-</span>
                  </span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">开始时间</span>
                  <span class="attr-value">{{ currentPlanDetail.start_time || '-' }}</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">结束时间</span>
                  <span class="attr-value">{{ currentPlanDetail.end_time || '-' }}</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">包含用例</span>
                  <span class="attr-value">{{ currentPlanDetail.children ? currentPlanDetail.children.length : 0 }} 个</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">创建人</span>
                  <span class="attr-value">{{ currentPlanDetail.create_by || '-' }}</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">创建时间</span>
                  <span class="attr-value text-gray-400">{{ formatDateTime(currentPlanDetail.create_time) }}</span>
                </div>
                <div class="execution-area mt-4 pt-4 border-t border-gray-200">
                  <div class="batch-actions flex flex-wrap gap-2">
                    <el-button
                      :type="batchStatus === 1 ? 'success' : ''"
                      :plain="batchStatus !== 1"
                      :disabled="selectedPlanCases.length === 0 || !hasEditPermission"
                      size="small"
                      @click="handleBatchStatusChange(1)"
                    >
                      通过
                    </el-button>
                    <el-button
                      :type="batchStatus === 2 ? 'warning' : ''"
                      :plain="batchStatus !== 2"
                      :disabled="selectedPlanCases.length === 0 || !hasEditPermission"
                      size="small"
                      @click="handleBatchStatusChange(2)"
                    >
                      阻塞
                    </el-button>
                    <el-button
                      :type="batchStatus === 3 ? 'danger' : ''"
                      :plain="batchStatus !== 3"
                      :disabled="selectedPlanCases.length === 0 || !hasEditPermission"
                      size="small"
                      @click="handleBatchStatusChange(3)"
                    >
                      失败
                    </el-button>
                    <el-button
                      :type="batchStatus === 4 ? 'info' : ''"
                      :plain="batchStatus !== 4"
                      :disabled="selectedPlanCases.length === 0 || !hasEditPermission"
                      size="small"
                      @click="handleBatchStatusChange(4)"
                    >
                      遗留
                    </el-button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>

    <!-- Detail Drawer -->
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
                {{ getStatusName(currentDetail.case_status) }}
                <el-icon class="el-icon--right">
                  <ArrowDown />
                </el-icon>
              </el-button>
              <template #dropdown>
                <el-dropdown-menu>
                  <el-dropdown-item :command="0">
                    未执行
                  </el-dropdown-item>
                  <el-dropdown-item :command="1">
                    通过
                  </el-dropdown-item>
                  <el-dropdown-item :command="2">
                    阻塞
                  </el-dropdown-item>
                  <el-dropdown-item :command="3">
                    失败
                  </el-dropdown-item>
                  <el-dropdown-item :command="4">
                    遗留
                  </el-dropdown-item>
                </el-dropdown-menu>
              </template>
            </el-dropdown>
          </div>
          <div class="header-id">
            ID: {{ currentDetail.case_code }}
          </div>
        </div>
        <el-divider style="margin: 8px 0;" />
        <div class="header-row-2 flex items-center">
          <el-tag
            effect="plain"
            type="info"
            class="mr-2"
          >
            {{ getTypeName(currentDetail.case_type) }}
          </el-tag>
          <h2 class="header-title mr-4">
            {{ currentDetail.case_name }}
          </h2>
          <div class="header-actions">
            <el-button link>
              <el-icon size="15">
                <Star />
              </el-icon>
            </el-button>
            <el-button link>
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
                      前置条件
                    </h3>
                    <div
                      class="detail-text"
                      v-html="currentDetail.pre_condition || '无'"
                    />
                  </div>
                  <div class="detail-section">
                    <h3 class="section-title">
                      执行步骤
                    </h3>
                    <div
                      class="detail-text"
                      v-html="currentDetail.steps || '无'"
                    />
                  </div>
                  <div class="detail-section">
                    <h3 class="section-title">
                      预期结果
                    </h3>
                    <div
                      class="detail-text"
                      v-html="currentDetail.expected_result || '无'"
                    />
                  </div>

                  <div class="detail-section mt-6">
                    <h3 class="section-title">
                      评论
                    </h3>
                    <!-- Comments List -->
                    <div
                      v-if="currentDetail.comments && currentDetail.comments.length > 0"
                      class="comments-list mb-4"
                    >
                      <div
                        v-for="(comment, index) in paginatedComments"
                        :key="index"
                        class="comment-item mb-4 p-3 bg-gray-50 rounded"
                      >
                        <div class="comment-header flex items-center mb-2">
                          <el-avatar
                            :size="24"
                            :style="{ backgroundColor: getAvatarColor(comment.name) }"
                            class="mr-2"
                          >
                            {{ (comment.name || '-').charAt(0).toUpperCase() }}
                          </el-avatar>
                          <span
                            class="font-bold text-gray-700 mr-4"
                            style="margin-right: 20px;"
                          >{{ comment.name }}</span>
                          <span class="text-xs text-gray-400">{{ comment.time }}</span>
                        </div>
                        <div
                          class="comment-content text-sm text-gray-600 pl-8"
                          style="margin-top: 10px;margin-left: 30px;"
                          v-html="comment.content"
                        />
                      </div>
                      <CommonPagination
                        v-if="currentDetail.comments && currentDetail.comments.length > 0"
                        v-model:current-page="commentPage"
                        v-model:page-size="commentPageSize"
                        :total="currentDetail.comments.length"
                        :page-sizes="[5, 10, 20, 50]"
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
                        <span class="text-gray-400">点击此处输入评论...</span>
                      </div>
                    </div>
                    <div
                      v-else-if="isCommentExpanded"
                      id="case-comment-editor"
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
                label="需求"
                name="requirement"
              >
                <div class="detail-tab-scroll">
                  <div
                    v-if="currentDetail.req_id || currentDetail.sub_req_id"
                    class="p-4"
                  >
                    <!-- Requirement Detail Table View -->
                    <RequirementListTable :data="[reqDetail]" />
                  </div>
                  <el-empty
                    v-else
                    description="暂无关联需求"
                  />
                </div>
              </el-tab-pane>
              <el-tab-pane
                label="缺陷"
                name="defect"
              >
                <div class="detail-tab-scroll">
                  <DefectListTable
                    :data="defectList"
                    :loading="defectLoading"
                    @title-click="openDefectDetail"
                  />
                </div>
              </el-tab-pane>
              <el-tab-pane
                label="变更历史"
                name="history"
              >
                <div class="detail-tab-scroll">
                  <el-table
                    v-loading="logLoading"
                    :data="caseLogs"
                    style="width: 100%"
                  >
                    <el-table-column
                      type="index"
                      label="序号"
                      width="60"
                      align="center"
                    />
                    <el-table-column
                      prop="operator"
                      label="操作人"
                      width="100"
                    />
                    <el-table-column
                      prop="operation_type"
                      label="操作类型"
                      width="120"
                    >
                      <template #default="{ row }">
                        <el-tag
                          size="small"
                          effect="plain"
                        >
                          {{ row.operation_type }}
                        </el-tag>
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="old_value"
                      label="变更前值"
                      min-width="150"
                      show-overflow-tooltip
                    >
                      <template #default="{ row }">
                        {{ formatLogValue(row, row.old_value) }}
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="new_value"
                      label="变更后值"
                      min-width="150"
                      show-overflow-tooltip
                    >
                      <template #default="{ row }">
                        {{ formatLogValue(row, row.new_value) }}
                      </template>
                    </el-table-column>
                    <el-table-column
                      prop="operate_time"
                      label="操作时间"
                      width="170"
                    >
                      <template #default="{ row }">
                        {{ formatDateTime(row.operate_time) }}
                      </template>
                    </el-table-column>
                  </el-table>
                  <div class="mt-4 flex justify-end">
                    <CommonPagination
                      v-model:current-page="logPage"
                      v-model:page-size="logPageSize"
                      :total="logTotal"
                      @change="handleLogPageChange"
                    />
                  </div>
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
                <div class="attr-item">
                  <span class="attr-label">所属计划</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('plan_id', currentDetail.plan_id)"
                  >
                    <template v-if="activeEditField === 'plan_id'">
                      <el-select
                        v-model="editingValue"
                        size="small"
                        @change="saveEdit('plan_id')"
                        @visible-change="(val) => !val && cancelEdit()"
                      >
                        <el-option
                          v-for="plan in planList"
                          :key="plan.plan_id"
                          :label="plan.plan_name"
                          :value="plan.plan_id"
                        />
                      </el-select>
                    </template>
                    <template v-else>{{ currentDetail.plan_name || '-' }}</template>
                  </span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">所属目录</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('module_id', currentDetail.module_id)"
                  >
                    <template v-if="activeEditField === 'module_id'">
                      <el-select
                        v-model="editingValue"
                        size="small"
                        filterable
                        allow-create
                        @change="saveEdit('module_id')"
                        @visible-change="(val) => !val && cancelEdit()"
                      >
                        <el-option
                          v-for="item in directoryOptions"
                          :key="item.value"
                          :label="item.label"
                          :value="item.value"
                        />
                      </el-select>
                    </template>
                    <template v-else>{{ currentDetail.module_name || '-' }}</template>
                  </span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">用例类型</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('case_type', currentDetail.case_type)"
                  >
                    <template v-if="activeEditField === 'case_type'">
                      <el-select
                        v-model="editingValue"
                        size="small"
                        @change="saveEdit('case_type')"
                        @visible-change="(val) => !val && cancelEdit()"
                      >
                        <el-option
                          label="功能测试"
                          :value="1"
                        />
                        <el-option
                          label="性能测试"
                          :value="2"
                        />
                        <el-option
                          label="安全性测试"
                          :value="3"
                        />
                        <el-option
                          label="回归测试"
                          :value="4"
                        />
                        <el-option
                          label="其他"
                          :value="5"
                        />
                      </el-select>
                    </template>
                    <template v-else>{{ getTypeName(currentDetail.case_type) }}</template>
                  </span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">用例等级</span>
                  <span
                    class="attr-value"
                    :class="{ 'editable-field': hasEditPermission }"
                    @click="startEdit('case_level', currentDetail.case_level)"
                  >
                    <template v-if="activeEditField === 'case_level'">
                      <el-select
                        v-model="editingValue"
                        size="small"
                        @change="saveEdit('case_level')"
                        @visible-change="(val) => !val && cancelEdit()"
                      >
                        <el-option
                          v-for="item in TEST_CASE_LEVEL_OPTIONS"
                          :key="item.value"
                          :label="item.label"
                          :value="item.value"
                        />
                      </el-select>
                    </template>
                    <template v-else>
                      <el-tag
                        :type="getLevelTag(currentDetail.case_level)"
                        size="small"
                        effect="dark"
                      >{{ getLevelName(currentDetail.case_level) }}</el-tag>
                    </template>
                  </span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">创建人</span>
                  <span class="attr-value">{{ currentDetail.create_by }}</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">创建时间</span>
                  <span class="attr-value text-gray-400">{{ formatDateTime(currentDetail.create_time) }}</span>
                </div>
                <div class="attr-item">
                  <span class="attr-label">执行时间</span>
                  <span class="attr-value text-gray-400">{{ currentDetail.executed_at ? formatDateTime(currentDetail.executed_at) : '-' }}</span>
                </div>
                <div class="execution-area mt-4 pt-4 border-t border-gray-200">
                  <div
                    class="batch-actions flex flex-wrap gap-2"
                    style="margin-top: 8px;"
                  >
                    <el-button
                      :type="currentDetail.case_status === 1 ? 'success' : ''"
                      :plain="currentDetail.case_status !== 1"
                      size="small"
                      :disabled="!hasEditPermission"
                      @click="handleStatusChange(1)"
                    >
                      通过
                    </el-button>
                    <el-button
                      :type="currentDetail.case_status === 2 ? 'warning' : ''"
                      :plain="currentDetail.case_status !== 2"
                      size="small"
                      :disabled="!hasEditPermission"
                      @click="handleStatusChange(2)"
                    >
                      阻塞
                    </el-button>
                    <el-button
                      :type="currentDetail.case_status === 3 ? 'danger' : ''"
                      :plain="currentDetail.case_status !== 3"
                      size="small"
                      :disabled="!hasEditPermission"
                      @click="handleStatusChange(3)"
                    >
                      失败
                    </el-button>
                    <el-button
                      :type="currentDetail.case_status === 4 ? 'info' : ''"
                      :plain="currentDetail.case_status !== 4"
                      size="small"
                      :disabled="!hasEditPermission"
                      @click="handleStatusChange(4)"
                    >
                      遗留
                    </el-button>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </el-drawer>

    <!-- Execute Dialog -->
    <el-dialog
      v-model="executeDialogVisible"
      title="执行测试用例"
      width="400px"
    >
      <el-form>
        <el-form-item label="执行结果">
          <el-radio-group v-model="executeStatus">
            <el-radio :value="1">
              通过
            </el-radio>
            <el-radio :value="2">
              阻塞
            </el-radio>
            <el-radio :value="3">
              失败
            </el-radio>
            <el-radio :value="4">
              遗留
            </el-radio>
          </el-radio-group>
        </el-form-item>
      </el-form>
      <template #footer>
        <span class="dialog-footer">
          <el-button @click="executeDialogVisible = false">取消</el-button>
          <el-button
            type="primary"
            @click="submitExecution"
          >确定</el-button>
        </span>
      </template>
    </el-dialog>
    <!-- Field Settings Dialog -->
    <FieldSettingsDialog
      v-model="fieldSettingsVisible"
      :categories="caseFieldCategories"
      :default-selected="defaultCaseFields"
      :field-labels="caseFieldLabels"
      storage-key="test_case_list"
      @save="onFieldSettingsSave"
    />
  </div>
</template>

<script setup>
import { ref, reactive, shallowRef, onMounted, computed, watch, nextTick } from 'vue'
import { useRouter,useRoute } from 'vue-router'
import { listTestCases, createTestCase, updateTestCase, deleteTestCase, getTestCaseStatistics, getDirectoryList, getTestCaseLogs } from '@/api/TestMgt/TestCase'
import { listTestPlans } from '@/api/TestMgt/TestPlan'
import { getRequirementList, getRequirementDetail, getSubRequirementList } from '@/api/RequirementMgt/RequirementMgtView'
import { getDefectList } from '@/api/QualityMgt/QualityMgt'
import { useUserStore } from '@/store/Auth/user'
import { useUserList } from '@/composables/useUserList'
import { useCommentScroll } from '@/composables/useCommentScroll'
import { checkPermission } from '@/utils/permission'
import { ElMessage, ElMessageBox } from 'element-plus'
import DefectListTable from '@/components/DefectListTable.vue'
import { formatDateTime } from '@/utils/format'
import {
  Plus, List, Monitor, Timer, Lock, Download, User, Refresh, CirclePlus, Briefcase,
  ArrowDown, Star, Link, Check, Edit, Warning, View, Delete, Grid, Setting, More
} from '@element-plus/icons-vue'
import QuillEditor from '@/components/QuillEditor.vue'
import RequirementListTable from '@/components/RequirementListTable.vue'
import TestCaseListTable from '@/components/TestMgt/TestCaseListTable.vue'
import CommonPagination from '@/components/CommonPagination.vue'
import FieldSettingsDialog from '@/components/common/FieldSettingsDialog.vue'
import RequirementSelect from '@/components/RequirementSelect.vue'
import { getDynamicRoleFields } from '@/api/WorkflowMgt/workflowApi'
import { 
  TEST_CASE_LEVEL_OPTIONS, 
  TEST_CASE_LEVEL_MAP,
  PRIORITY_MAP,
  REQUIREMENT_STATUS_MAP,
  REQUIREMENT_STATUS_TYPE_MAP,
  REQUIREMENT_STATUS_PROGRESS_MAP,
  REQUIREMENT_TYPE_MAP,
  REQUIREMENT_TYPE_COLOR_MAP,
  SUB_REQUIREMENT_STATUS_MAP,
  SUB_REQUIREMENT_STATUS_TYPE_MAP
} from '@/utils/constants'

const userStore = useUserStore()
const { userList, getUserName, getAvatarColor } = useUserList(true) // 获取用户列表
const router = useRouter()

const route = useRoute()

// Permission check
const hasEditPermission = computed(() => checkPermission(['quality:case:edit']))

const viewMode = ref('list')
const changeViewMode = (mode) => {
  viewMode.value = mode
}

const tableData = shallowRef([])
const planList = ref([])
const loading = ref(false)
const activeMenu = ref('all')
const searchQuery = ref('')
const filterPlanId = ref(null)
const filterLevel = ref(null)
const filterStatus = ref(null)
const filterProjectId = ref(null)
const filterCreateBy = ref(null)
const dateRange = ref([])
const drawerVisible = ref(false)
const isEdit = ref(false)
const formRef = ref(null)
const executeDialogVisible = ref(false)
const executeStatus = ref(1)
const currentExecuteRow = ref(null)

// Main Table Pagination
const currentPage = ref(1)
const pageSize = ref(20)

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

const baseCaseFieldLabels = {
  plan_name: '计划名称',
  case_code: '用例编号',
  case_name: '用例名称',
  release_name: '发版计划',
  case_type: '用例类型',
  case_level: '等级',
  case_status: '状态',
  create_by: '创建人',
  create_time: '创建时间',
  executed_at: '执行时间'
}

/**
 * 合并静态字段标签和动态角色字段标签
 */
const caseFieldLabels = computed(() => {
  const labels = { ...baseCaseFieldLabels }
  for (const role of dynamicRoleFields.value) {
    labels[`role__${role.role_key}`] = role.role_name
  }
  return labels
})

/**
 * 字段分类列表（包含动态角色字段分类）
 */
const caseFieldCategories = computed(() => {
  const base = [
    {
      name: '基础字段',
      items: [
        { key: 'plan_name', label: '计划名称', disabled: true },
        { key: 'case_code', label: '用例编号', disabled: true },
        { key: 'case_name', label: '用例名称', disabled: true },
        { key: 'release_name', label: '发版计划' },
        { key: 'case_type', label: '用例类型' },
        { key: 'case_level', label: '等级' },
        { key: 'case_status', label: '状态' }
      ]
    },
    {
      name: '人员与时间',
      items: [
        { key: 'create_by', label: '创建人' },
        { key: 'create_time', label: '创建时间' },
        { key: 'executed_at', label: '执行时间' }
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

const defaultCaseFields = ['plan_name', 'case_code', 'case_name', 'release_name', 'case_type', 'case_level', 'case_status', 'create_by', 'create_time', 'executed_at']
const activeCaseFields = ref([])

const buildCaseStorageKey = () => {
  const base = 'FIELD_SETTINGS:test_case_list'
  try {
    const u = JSON.parse(localStorage.getItem('user') || '{}')
    const uid = u?.username || u?.name || 'anonymous'
    return `${base}:${uid}`
  } catch (e) {
    return `${base}:anonymous`
  }
}

const loadCaseFields = () => {
  const key = buildCaseStorageKey()
  const saved = localStorage.getItem(key)
  if (saved) {
    try {
      const arr = JSON.parse(saved)
      activeCaseFields.value = Array.isArray(arr) ? arr : defaultCaseFields
      return
    } catch (e) {}
  }
  activeCaseFields.value = defaultCaseFields
}

const openFieldSettings = () => {
  fieldSettingsVisible.value = true
}

const onFieldSettingsSave = (arr) => {
  activeCaseFields.value = [...arr]
}

const getCaseFieldLabel = (k) => caseFieldLabels.value[k] || k

const paginatedTableData = computed(() => {
    const start = (currentPage.value - 1) * pageSize.value
    const end = start + pageSize.value
    return tableData.value.slice(start, end)
})

const handlePageChange = () => {
    // Scroll to top or just refresh?
    // Since it's client side, just changing currentPage is enough.
}

const openDefectDetail = (row) => {
    // Open in new tab and open drawer logic
    const routeData = router.resolve({
        path: `/quality/defect/detail/${row.defect_id}`
    })
    window.open(routeData.href, '_blank')
}

// Plan Detail Drawer State
 const planDrawerVisible = ref(false)
 const currentPlanDetail = ref({})
 const selectedPlanCases = ref([])
const batchStatus = ref(null)
const activePlanTab = ref('list')
const planCommentContent = ref('')
const isPlanCommentExpanded = ref(false)
const planDetailFilterType = ref(null)
const planDetailFilterLevel = ref(null)
const planDetailFilterStatus = ref(null)
const planCommentPage = ref(1)
const planCommentPageSize = ref(5)

const paginatedPlanComments = computed(() => {
    const comments = currentPlanDetail.value.comments || []
    const start = (planCommentPage.value - 1) * planCommentPageSize.value
    const end = start + planCommentPageSize.value
    return comments.slice(start, end)
})

// 存储实际应用到表格的筛选条件
const appliedPlanFilters = reactive({
    type: null,
    level: null,
    status: null
})

const filteredPlanCases = computed(() => {
    let cases = currentPlanDetail.value.children || []
    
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

const applyPlanDetailFilters = () => {
    appliedPlanFilters.type = planDetailFilterType.value
    appliedPlanFilters.level = planDetailFilterLevel.value
    appliedPlanFilters.status = planDetailFilterStatus.value
    planCasePage.value = 1
}

const resetPlanDetailFilters = () => {
    planDetailFilterType.value = null
    planDetailFilterLevel.value = null
    planDetailFilterStatus.value = null
    applyPlanDetailFilters()
}

// Detail Drawer State
const detailDrawerVisible = ref(false)
const drawerSize = ref('60%')
const isResizing = ref(false)
const currentDetail = ref({})
const activeDetailTab = ref('detail')
const activeEditField = ref(null)
const editingValue = ref(null)
const commentContent = ref('')
const isCommentExpanded = ref(false)
const commentEditorRef = ref(null)
const planCommentEditorRef = ref(null)
const commentPage = ref(1)
const commentPageSize = ref(5)
const paginatedComments = computed(() => {
    const comments = currentDetail.value.comments || []
    const start = (commentPage.value - 1) * commentPageSize.value
    const end = start + commentPageSize.value
    return comments.slice(start, end)
})

// 需求关联相关
const reqOptions = ref([])
const reqSearchLoading = ref(false)
const reqDetail = ref({}) // Store full requirement detail

// 缺陷关联相关
const defectList = ref([])
const defectLoading = ref(false)
const fetchDefects = async () => {
    if (!currentDetail.value.case_id) return
    defectLoading.value = true
    try {
        const res = await getDefectList({ case_id: currentDetail.value.case_id })
        if (res.code === 200) {
            defectList.value = Array.isArray(res.data) ? res.data : (res.data.items || [])
        } else {
            defectList.value = []
        }
    } catch (e) {
        console.error(e)
        defectList.value = []
    } finally {
        defectLoading.value = false
    }
}

// 变更历史
const caseLogs = ref([])
const logLoading = ref(false)
const logPage = ref(1)
const logPageSize = ref(10)
const logTotal = ref(0)

const fetchLogs = async () => {
    if (!currentDetail.value.case_id) return
    logLoading.value = true
    try {
        const params = {
            page: logPage.value,
            page_size: logPageSize.value
        }
        const res = await getTestCaseLogs(currentDetail.value.case_id, params)
        if (res.code === 200) {
            if (res.data && Array.isArray(res.data.items)) {
                caseLogs.value = res.data.items
                logTotal.value = res.data.total
            } else if (Array.isArray(res.data)) {
                 // Fallback for old format just in case
                 caseLogs.value = res.data
                 logTotal.value = res.data.length
            } else {
                caseLogs.value = []
                logTotal.value = 0
            }
        }
    } catch (e) {
        console.error(e)
    } finally {
        logLoading.value = false
    }
}

const handleLogPageChange = () => {
    fetchLogs()
}
 
 watch(activeDetailTab, (newVal) => {
    if (newVal === 'defect') {
        fetchDefects()
    } else if (newVal === 'history') {
        fetchLogs()
    }
})

// 目录相关
const directoryOptions = ref([])

const statistics = reactive({
  all: 0,
  type_1: 0,
  type_2: 0,
  type_3: 0,
  type_4: 0,
  my: 0,
  projects: []
})

const form = reactive({
  case_id: null,
  case_name: '',
  plan_id: null,
  project_id: null,
  req_id: null,
  module_id: null, // 存储目录ID或新目录名称（后端处理）
  case_type: 1,
  case_level: 'P1',
  pre_condition: '',
  steps: '',
  expected_result: '',
  remark: ''
})

const rules = {
  case_name: [{ required: true, message: '请输入用例名称', trigger: 'blur' }],
  case_level: [{ required: true, message: '请选择用例等级', trigger: 'change' }],
  case_type: [{ required: true, message: '请选择用例类型', trigger: 'change' }]
}

const fetchStatistics = async () => {
  try {
    const res = await getTestCaseStatistics()
    if (res.code === 200) {
      Object.assign(statistics, res.data)
    }
  } catch (e) {
    console.error(e)
  }
}

const fetchData = async () => {
  loading.value = true
  const params = {
    case_name: searchQuery.value,
    plan_id: filterPlanId.value
  }
  
  if (filterProjectId.value) {
    params.project_id = filterProjectId.value
  }
  if (filterCreateBy.value) {
    params.create_by = filterCreateBy.value
  }
  if (dateRange.value && dateRange.value.length === 2) {
      params.start_date = dateRange.value[0]
      params.end_date = dateRange.value[1]
  }
  if (filterLevel.value) {
      params.case_level = filterLevel.value
  }
  if (filterStatus.value !== null) {
      params.case_status = filterStatus.value
  }
  
  try {
    const res = await listTestCases(params)
    let data = []
    if (res && res.code === 200) {
        data = res.data || []
    } else if (Array.isArray(res)) {
        data = res
    }
    
    // 前端过滤 (type/level/status 也可以后端支持，但这里保持原逻辑)
    if (activeMenu.value !== 'all' && !['my'].includes(activeMenu.value) && !activeMenu.value.startsWith('project-')) {
        const type = parseInt(activeMenu.value)
        if (!isNaN(type)) {
            data = data.filter(item => item.case_type === type)
        }
    }
    
    if (filterLevel.value) {
        data = data.filter(item => item.case_level === filterLevel.value)
    }
    
    if (filterStatus.value !== null && filterStatus.value !== undefined) {
        data = data.filter(item => item.case_status === filterStatus.value)
    }
    
    // 数据分组
    // 逻辑：
    // 1. 根据 plan_id 分组
    // 2. 将分组作为一级节点，测试用例作为子节点
    
    const groupedData = {}
    const noPlanCases = []
    
    data.forEach(item => {
        if (item.plan_id) {
            if (!groupedData[item.plan_id]) {
                groupedData[item.plan_id] = {
                    case_id: `plan_${item.plan_id}`,
                    case_name: item.plan_name || `计划 ${item.plan_id}`,
                    plan_id: item.plan_id, // Ensure plan_id is available
                    is_group: true, // 标记为分组节点
                    children: [],
                    // 填充其他必要字段以避免表格渲染报错
                    case_code: '',
                    case_type: null,
                    case_level: null,
                    case_status: null,
                    create_by: '',
                    create_time: null
                }
            }
            groupedData[item.plan_id].children.push(item)
        } else {
            noPlanCases.push(item)
        }
    })
    
    const result = []
    
    // 排序逻辑：
    // 1. 各个计划分组本身按照 plan_id 倒序排列
    const sortedGroups = Object.values(groupedData).sort((a, b) => {
        return (b.plan_id || 0) - (a.plan_id || 0)
    })
    
    // 2. 添加有计划的分组，并对其 children 按照 case_code 升序排列
    sortedGroups.forEach(group => {
        group.children.sort((a, b) => {
            if (!a.case_code) return 1;
            if (!b.case_code) return -1;
            return String(a.case_code).localeCompare(String(b.case_code), undefined, { numeric: true });
        })
        result.push(group)
    })
    
    // 添加未规划的分组 (如果存在)，并对其 children 按照 case_code 升序排列
    if (noPlanCases.length > 0) {
        noPlanCases.sort((a, b) => {
            if (!a.case_code) return 1;
            if (!b.case_code) return -1;
            return String(a.case_code).localeCompare(String(b.case_code), undefined, { numeric: true });
        })
        result.push({
            case_id: 'plan_null',
            case_name: '未规划',
            is_group: true,
            children: noPlanCases,
            case_code: '',
            case_type: null,
            case_level: null,
            case_status: null,
            create_by: '',
            create_time: null
        })
    }
    
    tableData.value = result
  } catch (e) {
    console.error(e)
    tableData.value = []
  } finally {
    loading.value = false
  }
}

const resetFilters = () => {
  searchQuery.value = ''
  filterPlanId.value = null
  filterLevel.value = null
  filterStatus.value = null
  filterProjectId.value = null
  filterCreateBy.value = null
  dateRange.value = []
  // activeMenu.value = 'all' // 保持当前视图，不重置分类
  fetchData()
}

const fetchPlans = async () => {
    try {
        const res = await listTestPlans()
        if (Array.isArray(res)) {
            planList.value = res
        } else if (res.data) {
            planList.value = res.data
        }
    } catch (e) {
        console.error(e)
    }
}

const handleMenuSelect = (index) => {
  activeMenu.value = index
  // Reset filters that conflict with menu
  filterProjectId.value = null
  filterCreateBy.value = null
  
  if (index === 'all') {
    // do nothing
  } else if (index === 'my') {
    filterCreateBy.value = 'me' // Backend handles "me"
  } else if (index.startsWith('project-')) {
    filterProjectId.value = parseInt(index.replace('project-', ''))
  }
  // Type filtering is handled in fetchData
  
  fetchData()
}

const handleCreate = () => {
  isEdit.value = false
  form.case_id = null
  form.case_name = ''
  form.plan_id = filterPlanId.value || null
  form.project_id = null
  form.req_id = null
  form.module_id = null
  form.case_type = 1
  form.case_level = 'P1'
  form.pre_condition = ''
  form.steps = ''
  form.expected_result = ''
  form.remark = ''
  reqOptions.value = []
  drawerVisible.value = true
}

const handleEdit = (row) => {
  if (row.is_directory) return // 目录不能编辑（暂时）

  isEdit.value = true
  form.case_id = row.case_id
  form.case_name = row.case_name
  form.plan_id = row.plan_id
  form.project_id = row.project_id ?? null
  form.req_id = row.req_id
  form.module_id = row.module_id
  form.case_type = row.case_type
  form.case_level = row.case_level
  form.pre_condition = row.pre_condition || ''
  form.steps = row.steps || ''
  form.expected_result = row.expected_result || ''
  form.remark = row.remark
  
  // 回显目录
  if (row.module_id && row.module_name) {
      // 检查 directoryOptions 是否已有该目录，如果没有则添加
      const exists = directoryOptions.value.some(d => d.value === row.module_id)
      if (!exists) {
          directoryOptions.value.push({
              label: row.module_name,
              value: row.module_id
          })
      }
  }

  if (row.req_id) {
      form.req_id = `req_${row.req_id}`
      // 回显关联需求（如果需要显示标题，可能需要调用一次查询或从列表带过来）
      // 这里暂时只回显ID，如果列表数据有 req_code 可以带过来
      if (row.req_code) {
          reqOptions.value = [{ 
              value: `req_${row.req_id}`, 
              label: `【需求】${row.req_code} - ${row.req_code}`,
              project_id: row.project_id ?? null
          }]
          // 触发搜索以获取正确标题
          searchRequirements(row.req_code)
      } else {
           // 触发一次搜索以获取标题
           searchRequirements(row.req_id.toString())
      }
  } else if (row.sub_req_id) {
      form.req_id = `sub_${row.sub_req_id}`
      if (row.req_code) {
          reqOptions.value = [{ 
              value: `sub_${row.sub_req_id}`, 
              label: `【子需求】${row.req_code} - ${row.req_code}`,
              project_id: row.project_id ?? null
          }]
          searchRequirements(row.req_code)
      } else {
           searchRequirements(row.sub_req_id.toString())
      }
  } else {
      reqOptions.value = []
  }
  
  drawerVisible.value = true
}

const handleRequirementChange = (value, selectedItem) => {
    if (!value) {
        form.project_id = null
        return
    }
    form.project_id = selectedItem?.project_id ?? null
}

const openDirectory = (row) => {
    // 打开新标签页管理用例的所有执行状态以及测试结果comment等
    // 这里暂时只是打印，后续需实现路由跳转
    console.log('Open directory:', row.directory_id, row.case_name)
    // 示例：跳转到目录详情页
    // router.push({ path: `/test/directory/${row.directory_id}` })
}

const handleReqSelectVisibleChange = (visible) => {
    if (visible && reqOptions.value.length === 0) {
        searchRequirements('')
    }
}

const searchRequirements = async (query) => {
    reqSearchLoading.value = true
    try {
        const params = { page_size: 20 }
        if (query) {
            params.search_term = query
        }

        const [reqRes, subReqRes] = await Promise.all([
            getRequirementList(params),
            getSubRequirementList(params)
        ])
        
        let options = []
        
        if (reqRes.code === 200) {
            const reqs = reqRes.data.items || []
            options = options.concat(reqs.map(item => ({
                value: `req_${item.req_id}`,
                label: `【需求】${item.req_code || item.req_id} - ${item.title}`,
                project_id: item.project_id ?? null
            })))
        }
        
        if (subReqRes.code === 200) {
            const subReqs = Array.isArray(subReqRes.data) ? subReqRes.data : (subReqRes.data.items || [])
            options = options.concat(subReqs.map(item => ({
                value: `sub_${item.sub_req_id}`,
                label: `【子需求】${item.sub_req_code || item.sub_req_id} - ${item.title}`,
                project_id: item.project_id ?? null
            })))
        }
        
        reqOptions.value = options
    } catch (e) {
        console.error(e)
    } finally {
        reqSearchLoading.value = false
    }
}

const resolveRequirementProjectId = async (value) => {
    if (!value) {
        return null
    }
    let matchedOption = reqOptions.value.find(item => item.value === value)
    if (!matchedOption && typeof value === 'string') {
        const searchValue = value.replace(/^req_/, '').replace(/^sub_/, '')
        await searchRequirements(searchValue)
        matchedOption = reqOptions.value.find(item => item.value === value)
    }
    return matchedOption?.project_id ?? null
}

const fetchDirectories = async () => {
    try {
        const res = await getDirectoryList()
        // 假设后端返回的是 { module_id: 1, module_name: '分组1' }
        // 注意：后端接口可能需要更新以返回 module_id
        if (res && (res.code === 200 || Array.isArray(res))) {
             const data = res.data || res
             directoryOptions.value = data.map(d => ({
                 label: d.module_name || d.name || d.label,
                 value: d.module_id || d.id || d.value
             }))
        }
    } catch (e) {
        console.error(e)
    }
}

const handleDirectoryChange = (val) => {
    // 如果是新建的目录（用户输入的文本），val 会是输入的字符串
    // 如果是选择的，val 是 ID
    form.module_id = val
}

// Helpers
const getPriorityType = (priority) => {
  const map = { high: 'danger', medium: 'warning', low: 'success', Urgent: 'danger', High: 'warning', Medium: 'warning', Low: 'success', P0: 'danger', P1: 'warning', P2: 'warning', P3: 'success' }
  return map[priority] || 'info'
}

const getStatusType = (row) => {
  if (row.is_sub || row.type_category === 'sub_requirement') {
      return SUB_REQUIREMENT_STATUS_TYPE_MAP[row.status] || 'info'
  }
  return REQUIREMENT_STATUS_TYPE_MAP[row.status] || 'info'
}

const getStatusLabel = (row) => {
  if (row.is_sub || row.type_category === 'sub_requirement') {
      return SUB_REQUIREMENT_STATUS_MAP[row.status] || row.status
  }
  return REQUIREMENT_STATUS_MAP[row.status] || row.status
}

const getRequirementTypeType = (type) => {
  return REQUIREMENT_TYPE_COLOR_MAP[type] || 'info'
}

const getRequirementTypeLabel = (type) => {
  return REQUIREMENT_TYPE_MAP[type] || type
}

const getProgressPercentage = (row) => {
  if (row.progress !== undefined && row.progress !== null) {
      return row.progress
  }
  if (row.status) {
      return REQUIREMENT_STATUS_PROGRESS_MAP[row.status] || 0
  }
  return 0
}

const openReqInNewTab = (reqId) => {
    if (!reqId) return
    const routeData = router.resolve({
        name: 'RequirementDetail',
        params: { id: reqId }
    })
    window.open(routeData.href, '_blank')
}

const fetchReqDetail = async (reqId) => {
    if (!reqId) {
        reqDetail.value = {}
        return
    }
    try {
        const res = await getRequirementDetail(reqId)
        if (res && res.code === 200) {
            reqDetail.value = { 
                req_code: currentDetail.value.req_code,
                req_title: currentDetail.value.req_title,
                ...res.data 
            }
        }
    } catch (e) {
        console.error(e)
    }
}

const { expandAndScroll } = useCommentScroll()

const expandComment = () => {
    expandAndScroll(isCommentExpanded, commentEditorRef, 'case-comment-editor')
}

const cancelComment = () => {
    isCommentExpanded.value = false
    commentContent.value = ''
}

const submitComment = async () => {
    if (!commentContent.value || commentContent.value === '<p><br></p>') {
        ElMessage.warning('请输入评论内容')
        return
    }
    
    const newComment = {
        name: userStore.nickname || userStore.name || userStore.username || 'Unknown',
        time: formatDateTime(new Date()),
        content: commentContent.value
    }
    
    // Ensure comments is initialized
    if (!currentDetail.value.comments) {
        currentDetail.value.comments = []
    }
    
    // Add to beginning (reverse order)
    const newComments = [newComment, ...currentDetail.value.comments]
    
    try {
        const res = await updateTestCase({
            case_id: currentDetail.value.case_id,
            comments: newComments
        })
        
        if (res && res.code === 200) {
            ElMessage.success('评论提交成功')
            currentDetail.value.comments = newComments
            commentContent.value = ''
            isCommentExpanded.value = false
            
            // Update table data locally
            // Find the item in tableData (handling grouped structure)
            for (const group of tableData.value) {
                if (group.is_group && group.children) {
                    const found = group.children.find(c => c.case_id === currentDetail.value.case_id)
                    if (found) {
                        found.comments = newComments
                        break
                    }
                } else if (!group.is_group && group.case_id === currentDetail.value.case_id) {
                    group.comments = newComments
                    break
                }
            }
        } else {
            ElMessage.error(res.msg || '提交失败')
        }
    } catch (e) {
        console.error(e)
        ElMessage.error('提交失败')
    }
}

const openDetail = (row) => {
    // 🌟 换成深拷贝，彻底隔离内外数据
    currentDetail.value = JSON.parse(JSON.stringify(row)) 
    // Ensure comments is an array
    if (!currentDetail.value.comments) {
        currentDetail.value.comments = []
    }
    activeDetailTab.value = 'detail'
    activeEditField.value = null
    commentContent.value = '' 
    isCommentExpanded.value = false
    
    // 获取关联需求详情（优先子需求）
    if (row.sub_req_id) {
        fetchReqDetail(`sub_${row.sub_req_id}`)
    } else if (row.req_id) {
        fetchReqDetail(row.req_id)
    } else {
        reqDetail.value = {}
    }
    
    detailDrawerVisible.value = true
    
    if (route.name !== 'TestCaseDetail' || route.params.id !== row.case_id) {
        router.push({ name: 'TestCaseDetail', params: { id: row.case_id } })
    }
}

// const openReqDetail = (reqId) => {
//     const route = router.resolve({ path: '/requirement', query: { req_id: reqId } })
//     window.open(route.href, '_blank')
// }

// Drawer Resize Logic
const startResize = (e) => {
  e.preventDefault()
  isResizing.value = true
  document.addEventListener('mousemove', handleResize)
  document.addEventListener('mouseup', stopResize)
  document.body.style.cursor = 'ew-resize'
  document.body.style.userSelect = 'none'
}

const handleResize = (e) => {
  if (!isResizing.value) return
  const windowWidth = window.innerWidth
  let newWidth = windowWidth - e.clientX
  const minWidth = 600
  const maxWidth = windowWidth - 100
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

// Inline Edit Logic
const startEdit = (field, value) => {
    if (!hasEditPermission.value) return
    activeEditField.value = field
    editingValue.value = value
}

const cancelEdit = () => {
    activeEditField.value = null
    editingValue.value = null
}

const saveEdit = async (field) => {
    if (editingValue.value === currentDetail.value[field]) {
        cancelEdit()
        return
    }
    
    try {
        const updateData = {
            case_id: currentDetail.value.case_id,
            [field]: editingValue.value
        }
        
        const res = await updateTestCase(updateData)
        if (res) {
            // Update local data with response data if available, otherwise use editingValue
            // Using response data ensures we have what backend stored (e.g. formatted)
            if (res.data && res.data[field] !== undefined) {
                currentDetail.value[field] = res.data[field]
            } else {
                currentDetail.value[field] = editingValue.value
            }
            
            // Sync to Plan Detail List if open
            if (planDrawerVisible.value && currentPlanDetail.value.children) {
                const child = currentPlanDetail.value.children.find(c => c.case_id === currentDetail.value.case_id)
                if (child) {
                    child[field] = editingValue.value
                    // Special handling for updated names/labels if needed
                    if (field === 'plan_id') { /* empty */ }
                }
            }

            // Also update table data if needed
            const index = tableData.value.findIndex(item => item.case_id === currentDetail.value.case_id)
            if (index !== -1) {
                await fetchData()
            }
            
            if (field === 'plan_id') {
                const plan = planList.value.find(p => p.plan_id === editingValue.value)
                if (plan) currentDetail.value.plan_name = plan.plan_name
            }
            if (field === 'module_id') {
                const mod = directoryOptions.value.find(d => d.value === editingValue.value)
                if (mod) currentDetail.value.module_name = mod.label
            }
            
            ElMessage.success('更新成功')
        }
    } catch (e) {
        console.error(e)
    } finally {
        cancelEdit()
    }
}

const handleStatusChange = async (val) => {
    
    let newStatus = val
    if (typeof val === 'number') {
        newStatus = val
    } else {
        // If radio group, currentDetail.case_status is already updated
        newStatus = currentDetail.value.case_status
    }
    
    if (newStatus === undefined) return

    try {
        await updateTestCase({
            case_id: currentDetail.value.case_id,
            case_status: newStatus
        })
        currentDetail.value.case_status = newStatus
        
        // Sync to Plan Detail List if open
        if (planDrawerVisible.value && currentPlanDetail.value.children) {
            const child = currentPlanDetail.value.children.find(c => c.case_id === currentDetail.value.case_id)
            if (child) {
                child.case_status = newStatus
            }
        }
        
        ElMessage.success('状态更新成功')
        await fetchData() // Refresh list to reflect status change
    } catch (e) {
        console.error(e)
    }
}

// Plan Detail Logic
const openPlanDetail = (row) => {
    if (!row.is_group) return
    
    // 🌟 1. 深拷贝数据，切断引用，防止污染
    currentPlanDetail.value = JSON.parse(JSON.stringify(row))
    
    // 🌟 2. 确保 comments 字段始终是一个数组
    if (!currentPlanDetail.value.comments) {
        currentPlanDetail.value.comments = []
    }
    
    // Enrich with plan list data
    if (planList.value.length > 0 && currentPlanDetail.value.plan_id) {
        const foundPlan = planList.value.find(p => p.plan_id === currentPlanDetail.value.plan_id)
        if (foundPlan) {
            currentPlanDetail.value = { ...currentPlanDetail.value, ...foundPlan }
        }
    }
    // 🌟 3. 彻底重置计划详情抽屉的所有交互状态
    selectedPlanCases.value = []         // 清空复选框选中的用例
    batchStatus.value = null             // 清空批量操作状态
    activePlanTab.value = 'list'         // 强制回到“用例列表”Tab
    isPlanCommentExpanded.value = false  // 收起评论输入框
    planCommentContent.value = ''        // 清空输入一半的评论
    planCommentPage.value = 1            // 评论分页切回第一页
    planCasePage.value = 1               // 用例列表分页切回第一页
    
    // 🌟 4. 彻底重置筛选条件
    planDetailFilterType.value = null
    planDetailFilterLevel.value = null
    planDetailFilterStatus.value = null
    
    appliedPlanFilters.type = null
    appliedPlanFilters.level = null
    appliedPlanFilters.status = null
    
    // 🌟 5. 最后打开抽屉
    planDrawerVisible.value = true
}

const handlePlanCaseSelectionChange = (selection) => {
     selectedPlanCases.value = selection
 }

 const handleBatchStatusChange = async (val) => {
    if (val === null || val === undefined) return
    
    if (selectedPlanCases.value.length === 0) {
        ElMessage.warning('请先选择要执行的用例')
        // Reset immediately
        batchStatus.value = null
        return
    }
    
    await handleBatchStatus(val)
    
    // Reset after operation so user can select again
    batchStatus.value = null
 }
 
 const handleBatchStatus = async (status) => {
    if (selectedPlanCases.value.length === 0) return
    
    try {
        ElMessage.info('正在批量执行...')
        const promises = selectedPlanCases.value.map(c => 
            updateTestCase({
                case_id: c.case_id,
                case_status: status
            })
        )
        
        await Promise.all(promises)
        ElMessage.success(`成功执行 ${selectedPlanCases.value.length} 个用例`)
        
        // Update local data in drawer to reflect changes immediately
        selectedPlanCases.value.forEach(c => {
            const item = currentPlanDetail.value.children.find(child => child.case_id === c.case_id)
            if (item) {
                item.case_status = status
                item.update_time = new Date().toISOString() // Approximate update time
            }
        })
        
        // Refresh main list
        fetchData()
        
    } catch (e) {
        console.error(e)
        ElMessage.error('批量更新部分失败，请重试')
    }
}

const expandPlanComment = () => {
    expandAndScroll(isPlanCommentExpanded, planCommentEditorRef, 'plan-comment-editor')
}

const cancelPlanComment = () => {
    isPlanCommentExpanded.value = false
    planCommentContent.value = ''
}

const submitPlanComment = async () => {
    if (!planCommentContent.value || planCommentContent.value === '<p><br></p>') {
        ElMessage.warning('请输入评论内容')
        return
    }
    
    
    const newComment = {
        name: userStore.nickname || userStore.name || userStore.username || 'Unknown',
        time: formatDateTime(new Date()),
        content: planCommentContent.value
    }
    
    if (!currentPlanDetail.value.comments) {
        currentPlanDetail.value.comments = []
    }
    
    currentPlanDetail.value.comments.unshift(newComment)
    
    ElMessage.success('评论提交成功 (仅前端展示，后端需适配)')
    planCommentContent.value = ''
    isPlanCommentExpanded.value = false
}

const handleDelete = (row) => {
  ElMessageBox.confirm('确认删除该测试用例吗？', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(async () => {
    try {
        await deleteTestCase(row.case_id)
        ElMessage.success('删除成功')
        fetchData()
    } catch (e) {
        console.error(e)
    }
  })
}

const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (valid) {
      try {
        const payload = { ...form }
        payload.project_id = await resolveRequirementProjectId(payload.req_id) ?? payload.project_id ?? null
        // 处理 req_id 分类
        if (payload.req_id && typeof payload.req_id === 'string') {
            if (payload.req_id.startsWith('sub_')) {
                payload.sub_req_id = parseInt(payload.req_id.replace('sub_', ''))
                payload.req_id = null
            } else if (payload.req_id.startsWith('req_')) {
                payload.req_id = parseInt(payload.req_id.replace('req_', ''))
                payload.sub_req_id = null
            }
        } else if (payload.req_id && typeof payload.req_id === 'number') {
            // 兼容旧数据，如果是数字就当作父需求
            payload.sub_req_id = null
        } else {
            payload.req_id = null
            payload.sub_req_id = null
        }

        if (isEdit.value) {
          await updateTestCase(payload)
          ElMessage.success('更新成功')
        } else {
          await createTestCase(payload)
          ElMessage.success('创建成功')
        }
        drawerVisible.value = false
        fetchData()
        fetchDirectories() // 刷新目录列表
      } catch (e) {
        console.error(e)
      }
    }
  })
}

const handleExecute = (row) => {
    currentExecuteRow.value = row
    executeStatus.value = row.case_status || 1
    executeDialogVisible.value = true
}

const submitExecution = async () => {
    if (!currentExecuteRow.value) return
    try {
        await updateTestCase({
            case_id: currentExecuteRow.value.case_id,
            case_status: executeStatus.value
        })
        ElMessage.success('执行状态更新成功')
        executeDialogVisible.value = false
        fetchData()
    } catch (e) {
        console.error(e)
    }
}

// Helpers
const getTypeName = (type) => {
    const map = { 1: '功能测试', 2: '性能测试', 3: '安全性测试', 4: '回归测试', 5: '其他' }
    return map[type] || '未知'
}

const getLevelName = (level) => {
    if (!level) return '-'
    const strLevel = String(level).trim()
    
    // 兼容数字 '1', '2'
    if (/^\d+$/.test(strLevel)) {
         const val = parseInt(strLevel)
         const oldMap = { 1: 'P1', 2: 'P2', 3: 'P3' }
         if (oldMap[val]) return oldMap[val]
    }
    
    // 兼容 P0, p0
    const upperLevel = strLevel.toUpperCase()
    return TEST_CASE_LEVEL_MAP[upperLevel] || strLevel
}

const getLevelTag = (level) => {
    if (!level) return 'info'
    const strLevel = String(level).trim()
    
    // 兼容数字
    if (/^\d+$/.test(strLevel)) {
         const val = parseInt(strLevel)
         const oldMap = { 1: 'danger', 2: 'warning', 3: 'info' }
         if (oldMap[val]) return oldMap[val]
    }
    
    const upperLevel = strLevel.toUpperCase()
    const map = { P0: 'danger', P1: 'warning', P2: 'primary', P3: 'info' }
    return map[upperLevel] || 'info'
}

const getStatusName = (status) => {
    const map = { 0: '未执行', 1: '通过', 2: '阻塞', 3: '失败', 4: '遗留' }
    return map[status] || '未执行'
}

const formatLogValue = (row, value) => {
    if (!value) return '-'
    // 如果后端已经转换了名称（operation_type是修改XXX），则直接显示
    // 我们的后端逻辑现在已经处理了 case_type, case_status 的中文转换
    // 所以这里不需要再次转换，除非是旧数据或者后端未处理的情况
    
    // 尝试解析 int，如果成功且匹配枚举，则转换（兼容旧数据）
    const intVal = parseInt(value)
    if (!isNaN(intVal)) {
        if (row.operation_type === '状态变更' || row.operation_type.includes('状态')) {
            return getStatusName(intVal) || value
        }
        if (row.operation_type.includes('用例等级')) {
             return getLevelName(value) || value // Level 可能是字符串 P1
        }
        if (row.operation_type.includes('用例类型')) {
             return getTypeName(intVal) || value
        }
    }
    
    return value
}

const getStatusTag = (status) => {
    const map = { 0: 'info', 1: 'success', 2: 'warning', 3: 'danger', 4: 'info' }
    return map[status] || 'info'
}

const objectSpanMethod = ({ row, columnIndex }) => {
  if (row.is_group) {
    if (columnIndex === 0) {
      return [1, 100];
    } else {
      return [0, 0];
    }
  }
}

const fetchCaseDetail = async (id) => {
    try {
        const res = await listTestCases({ case_id: id })
        let cases = []
        if (res && res.code === 200) {
            cases = res.data || []
        } else if (Array.isArray(res)) {
            cases = res
        }
        
        if (cases && cases.length > 0) {
            const caseDetail = cases[0]
            currentDetail.value = caseDetail
            
            // 获取关联需求详情
            if (caseDetail.sub_req_id) {
                fetchReqDetail(`sub_${caseDetail.sub_req_id}`)
            } else if (caseDetail.req_id) {
                fetchReqDetail(caseDetail.req_id)
            } else {
                reqDetail.value = {}
            }
            
            detailDrawerVisible.value = true
        }
    } catch (e) {
        console.error(e)
    }
}

// 监听抽屉关闭，同步更新路由
watch(detailDrawerVisible, (val) => {
  if (!val && route.name === 'TestCaseDetail') {
    router.push({ name: 'TestCase' })
  }
})

// 监听路由参数变化，处理浏览器前进后退
watch(() => route.params.id, (newId) => {
  if (newId) {
    // 如果ID变化且当前显示的不是该ID，则重新获取
    if (!detailDrawerVisible.value || currentDetail.value.case_id !== newId) {
        fetchCaseDetail(newId)
    }
  } else {
    // 如果没有ID（回到列表页），关闭抽屉
    detailDrawerVisible.value = false
  }
})

onMounted(() => {
  loadCaseFields()
  loadDynamicRoleFields()
  fetchPlans()
  fetchStatistics()
  fetchData()
  fetchDirectories()
  
  if (route.params.id) {
      fetchCaseDetail(route.params.id)
  }
})
</script>

<style scoped>
@import '@/assets/css/TestMgt/TestCaseView.css';

/* 根元素填满可用高度，禁止外层滚动 */
.test-case-view {
  height: 100%;
  overflow: hidden;
}
</style>
