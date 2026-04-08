<template>
  <div class="release-plan-list-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>版本状态</span>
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
            <span>全部版本</span>
            <span class="badge">{{ statusCounts.all }}</span>
          </el-menu-item>
          <el-menu-item
            index="draft"
            @click="handleMenuSelect('draft')"
          >
            <el-icon><Edit /></el-icon>
            <span>草稿</span>
            <span class="badge">{{ statusCounts.draft }}</span>
          </el-menu-item>
          <el-menu-item
            index="scheduled"
            @click="handleMenuSelect('scheduled')"
          >
            <el-icon><Calendar /></el-icon>
            <span>已排期</span>
            <span class="badge">{{ statusCounts.scheduled }}</span>
          </el-menu-item>
          <el-menu-item
            index="in_progress"
            @click="handleMenuSelect('in_progress')"
          >
            <el-icon><VideoPlay /></el-icon>
            <span>发版中</span>
            <span class="badge">{{ statusCounts.in_progress }}</span>
          </el-menu-item>
          <el-menu-item
            index="released"
            @click="handleMenuSelect('released')"
          >
            <el-icon><CircleCheck /></el-icon>
            <span>已上线</span>
            <span class="badge">{{ statusCounts.released }}</span>
          </el-menu-item>
          <el-menu-item
            index="rolled_back"
            @click="handleMenuSelect('rolled_back')"
          >
            <el-icon><Warning /></el-icon>
            <span>已回滚</span>
            <span class="badge">{{ statusCounts.rolled_back }}</span>
          </el-menu-item>
          <el-menu-item
            index="partially_rolled_back"
            @click="handleMenuSelect('partially_rolled_back')"
          >
            <el-icon><WarnTriangleFilled /></el-icon>
            <span>部分回滚</span>
            <span class="badge">{{ statusCounts.partially_rolled_back }}</span>
          </el-menu-item>
          <el-menu-item
            index="re_planning"
            @click="handleMenuSelect('re_planning')"
          >
            <el-icon><RefreshRight /></el-icon>
            <span>重新规划中</span>
            <span class="badge">{{ statusCounts.re_planning }}</span>
          </el-menu-item>
          <el-menu-item
            index="cancelled"
            @click="handleMenuSelect('cancelled')"
          >
            <el-icon><CircleClose /></el-icon>
            <span>已取消</span>
            <span class="badge">{{ statusCounts.cancelled }}</span>
          </el-menu-item>
          <el-menu-item
            index="archived"
            @click="handleMenuSelect('archived')"
          >
            <el-icon><FolderChecked /></el-icon>
            <span>已归档</span>
            <span class="badge">{{ statusCounts.archived }}</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            v-hasPermi="['quality:release:add']"
            text
            class="quick-action-btn"
            @click="handleCreate"
          >
            <el-icon class="mr-2 text-primary">
              <CirclePlus />
            </el-icon>
            新建发版计划
          </el-button>
          <el-button
            v-hasPermi="['quality:release:query']"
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

      <!-- 右侧主内容 -->
      <el-main class="right-content">
        <div class="unified-content">
          <div class="header-top">
            <div class="header-left">
              <el-tag
                type="primary"
                effect="plain"
                round
              >
                全部
              </el-tag>
              <span class="total-count">共 {{ total }} 个版本</span>
            </div>
            <div class="header-right">
              <el-button
                type="primary"
                @click="handleCreate"
              >
                <el-icon class="mr-1">
                  <Plus />
                </el-icon>创建版本
              </el-button>
              
              <el-radio-group v-model="viewMode">
                <el-radio-button value="list">
                  <el-icon><List /></el-icon> 列表视图
                </el-radio-button>
                <el-radio-button value="kanban">
                  <el-icon><Grid /></el-icon> 看板视图
                </el-radio-button>
              </el-radio-group>

              <div class="icon-actions">
                <el-button
                  circle
                  text
                  @click="fetchList"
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
              <el-col :span="5">
                <div class="filter-item">
                  <span class="label">所属项目</span>
                  <el-select
                    v-model="filters.project_id"
                    placeholder="全部项目"
                    clearable
                  >
                    <el-option
                      v-for="p in projectOptions"
                      :key="p.project_id"
                      :label="p.project_name"
                      :value="p.project_id"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="filter-item">
                  <span class="label">发版类型</span>
                  <el-select
                    v-model="filters.release_type"
                    placeholder="全部类型"
                    clearable
                  >
                    <el-option
                      label="大版本"
                      value="major"
                    />
                    <el-option
                      label="小版本"
                      value="minor"
                    />
                    <el-option
                      label="补丁"
                      value="patch"
                    />
                    <el-option
                      label="紧急修复"
                      value="hotfix"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="filter-item">
                  <span class="label">版本名称/版本号</span>
                  <el-input 
                    v-model="filters.search_term" 
                    placeholder="搜索版本名称或版本号" 
                    clearable 
                  >
                    <template #prefix>
                      <el-icon><Search /></el-icon>
                    </template>
                  </el-input>
                </div>
              </el-col>
              
              <el-col :span="4">
                <div class="filter-item">
                  <span class="label">负责人</span>
                  <el-select
                    v-model="filters.owner_id"
                    placeholder="全部负责人"
                    clearable
                    filterable
                    style="width: 100%"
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
                <div
                  class="filter-item"
                  style="margin-top: 8px;"
                >
                  <span class="label">计划发版日期</span>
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
              <el-col
                class="filter-actions"
                style="margin-top: 12px; display: flex; justify-content: flex-end;"
              >
                <el-button @click="handleReset">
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
            v-if="viewMode === 'list'"
            v-loading="listLoading"
            :data="tableData"
            style="width: 100%"
            :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
          >
            <template
              v-for="key in activeReleaseFields"
              :key="key"
            >
              <el-table-column
                v-if="key === 'release_no'"
                prop="release_no"
                :label="getReleaseFieldLabel(key)"
                width="150"
              >
                <template #default="{ row }">
                  <span
                    class="text-primary cursor-pointer hover:text-primary-dark"
                    @click="handleDetail(row)"
                  >{{ row.release_no }}</span>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'release_name'"
                prop="release_name"
                :label="getReleaseFieldLabel(key)"
                width="200"
                show-overflow-tooltip
              >
                <template #default="{ row }">
                  <span
                    class="title-text cursor-pointer hover:text-primary"
                    @click="handleDetail(row)"
                  >{{ row.release_name }}</span>
                  <el-tag
                    v-if="row.is_hotfix"
                    type="danger"
                    size="small"
                    effect="dark"
                    class="ml-2"
                  >
                    Hotfix
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'project_id'"
                :label="getReleaseFieldLabel(key)"
                width="200"
                show-overflow-tooltip
              >
                <template #default="{ row }">
                  {{ projectOptions.find(p => p.project_id === row.project_id)?.project_name || row.project_id || '-' }}
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'release_type'"
                prop="release_type"
                :label="getReleaseFieldLabel(key)"
              >
                <template #default="{ row }">
                  {{ getReleaseTypeName(row.release_type) }}
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'status'"
                prop="status"
                :label="getReleaseFieldLabel(key)"
              >
                <template #default="{ row }">
                  <el-tag :type="getStatusType(row.status)">
                    {{ getStatusName(row.status) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'planned_date'"
                prop="planned_date"
                :label="getReleaseFieldLabel(key)"
              />
              <el-table-column
                v-else-if="key === 'actual_release_date'"
                prop="actual_release_date"
                :label="getReleaseFieldLabel(key)"
                width="160"
              >
                <template #default="{ row }">
                  {{ row.actual_release_date || '-' }}
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'rollback_date'"
                prop="rollback_date"
                :label="getReleaseFieldLabel(key)"
                width="160"
              >
                <template #default="{ row }">
                  {{ row.rollback_date || '-' }}
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'owner_id'"
                :label="getReleaseFieldLabel(key)"
                width="150"
              >
                <template #default="{ row }">
                  <div class="assignee-cell">
                    <template v-if="row.owner_id">
                      <el-avatar
                        :size="24"
                        :style="{ backgroundColor: getAvatarColor(getUserName(row.owner_id)) }"
                        class="mr-2"
                      >
                        {{ (getUserName(row.owner_id) || '-').charAt(0).toUpperCase() }}
                      </el-avatar>
                      <span>{{ getUserName(row.owner_id) }}</span>
                    </template>
                    <span v-else>-</span>
                  </div>
                </template>
              </el-table-column>
            </template>
            <el-table-column
              label="操作"
              fixed="right"
            >
              <template #default="{ row }">
                <el-button
                  v-if="!['released', 'rolled_back', 'partially_rolled_back'].includes(row.status)"
                  v-hasPermi="['quality:release:edit']"
                  link
                  type="primary"
                  @click="handleEdit(row)"
                >
                  <el-icon><Edit /></el-icon>
                </el-button>
                <el-button
                  v-hasPermi="['quality:release:query']"
                  link
                  type="success"
                  @click="handleDetail(row)"
                >
                  <el-icon><View /></el-icon>
                </el-button>
                <el-button
                  v-if="['draft', 'cancelled'].includes(row.status)"
                  v-hasPermi="['quality:release:remove']"
                  link
                  type="danger"
                  @click="handleDelete(row)"
                >
                  <el-icon><Delete /></el-icon>
                </el-button>
                <el-button
                  v-if="row.status === 'released'"
                  v-hasPermi="['quality:release:edit']"
                  link
                  type="danger"
                  title="回滚"
                  @click="handleRollback(row)"
                >
                  <el-icon><RefreshLeft /></el-icon>
                </el-button>
              </template>
            </el-table-column>
          </el-table>

          <!-- 分页 -->
          <div class="pagination-container">
            <span class="pagination-info">显示 {{ total === 0 ? 0 : (currentPage - 1) * pageSize + 1 }} - {{ Math.min(currentPage * pageSize, total) }} 条，共 {{ total }} 条</span>
            <el-pagination
              v-model:current-page="currentPage"
              v-model:page-size="pageSize"
              :page-sizes="[20, 50, 100]"
              layout="sizes, prev, pager, next"
              :total="total"
            />
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- 创建/编辑发版计划抽屉 -->
    <el-drawer
      v-model="dialogVisible"
      :title="isEdit ? '编辑发版计划' : '新建发版计划'"
      size="800px"
      @close="handleDialogClose"
    >
      <div class="drawer-content">
        <el-form
          ref="formRef"
          :model="form"
          :rules="rules"
          label-position="top"
          class="drawer-form"
        >
          <el-form-item
            label="所属项目"
            prop="project_id"
          >
            <el-select
              v-model="form.project_id"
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
            label="关联需求"
            prop="requirements"
          >
            <RequirementSelect
              v-model="form.requirements"
              :initial-options="reqOptions"
              multiple
            />
          </el-form-item>
          <el-form-item
            label="发版号"
            prop="release_no"
          >
            <el-input
              v-model="form.release_no"
              placeholder="如: v1.0.0, v2.3.1-hotfix"
              clearable
            />
          </el-form-item>
          <el-form-item
            label="版本名称"
            prop="release_name"
          >
            <el-input
              v-model="form.release_name"
              placeholder="请输入版本名称"
            />
          </el-form-item>
          <el-form-item
            label="发版类型"
            prop="release_type"
          >
            <el-select
              v-model="form.release_type"
              placeholder="请选择类型"
              style="width: 100%"
            >
              <el-option
                label="大版本 (Major)"
                value="major"
              />
              <el-option
                label="小版本 (Minor)"
                value="minor"
              />
              <el-option
                label="补丁 (Patch)"
                value="patch"
              />
              <el-option
                label="紧急修复 (Hotfix)"
                value="hotfix"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="是否Hotfix">
            <el-switch
              v-model="form.is_hotfix"
              :active-value="1"
              :inactive-value="0"
            />
          </el-form-item>
          
          <el-form-item
            label="计划发版日期"
            prop="planned_date"
          >
            <el-date-picker
              v-model="form.planned_date"
              type="date"
              placeholder="选择计划发版日期"
              value-format="YYYY-MM-DD"
              style="width: 100%"
            />
          </el-form-item>
          <el-form-item
            label="发布环境"
            prop="environment"
          >
            <el-select
              v-model="form.environment"
              placeholder="请选择发布环境"
              style="width: 100%"
            >
              <el-option 
                v-for="item in RELEASE_ENVIRONMENT_OPTIONS" 
                :key="item.value" 
                :label="item.label" 
                :value="item.value" 
              />
            </el-select>
          </el-form-item>
          <el-form-item
            label="负责人"
            prop="owner_ids"
          >
            <el-select
              v-model="form.owner_ids"
              placeholder="请选择负责人"
              style="width: 100%"
              multiple
              collapse-tags
              collapse-tags-tooltip
              filterable
              clearable
            >
              <el-option
                v-for="item in userOptions"
                :key="item.user_id"
                :label="item.nickname || item.username"
                :value="item.user_id"
              />
            </el-select>
          </el-form-item>
          <el-form-item
            label="发版说明"
            prop="release_note"
          >
            <el-input
              v-model="form.release_note"
              type="textarea"
              :rows="4"
              placeholder="请输入发版说明 (支持 Markdown)"
            />
          </el-form-item>
        </el-form>
      </div>
      <template #footer>
        <div class="dialog-footer">
          <el-button @click="dialogVisible = false">
            取消
          </el-button>
          <el-button
            type="primary"
            :loading="submitLoading"
            @click="handleSubmit"
          >
            确定
          </el-button>
        </div>
      </template>
    </el-drawer>

    <!-- 发版计划详情抽屉 -->
    <DetailDrawer
      v-model="detailVisible"
      @close="handleDetailClose"
    >
      <template
        v-if="currentDetail"
        #header-status
      >
        <div class="header-status">
          <el-dropdown
            trigger="click"
            :disabled="!hasEditPermission || allowedNextStatuses.length === 0 || isReadonly"
            @command="(cmd) => { startEdit('status', cmd); saveEdit('status') }"
          >
            <el-button
              class="status-dropdown-btn"
              round
              :disabled="!hasEditPermission || allowedNextStatuses.length === 0 || isReadonly"
            >
              {{ getStatusName(currentDetail.status) }}
              <el-icon class="el-icon--right">
                <ArrowDown />
              </el-icon>
            </el-button>
            <template #dropdown>
              <el-dropdown-menu>
                <el-dropdown-item
                  v-if="allowedNextStatuses.length === 0"
                  disabled
                >
                  <span style="color: #909399;">当前为终态，无法变更</span>
                </el-dropdown-item>
                <el-dropdown-item
                  v-for="item in allowedNextStatuses"
                  :key="item.key"
                  :command="item.key"
                  :class="{ 'is-active-status': currentDetail.status === item.key }"
                >
                  <div class="status-dropdown-item">
                    <span>{{ item.label }}</span>
                  </div>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>
      </template>
      <template
        v-if="currentDetail"
        #header-id
      >
        ID: {{ currentDetail.release_id }}
      </template>
      <template
        v-if="currentDetail"
        #header-title
      >
        <el-tag
          effect="plain"
          class="mr-2"
        >
          {{ currentDetail.release_no || '-' }}
        </el-tag>
        <h2 
          class="header-title mr-4" 
          :class="{ 'editable-field': hasEditPermission && !isReadonly }"
          style="display:inline-flex" 
          @click="startEdit('release_name', currentDetail.release_name)"
        >
          <template v-if="activeEditField === 'release_name'">
            <el-input
              v-model="editingValue"
              size="small"
              style="width: 250px"
              @blur="saveEdit('release_name')"
              @keyup.enter="saveEdit('release_name')"
            />
          </template>
          <template v-else>
            {{ currentDetail.release_name }}
          </template>
        </h2>
        <el-tag
          v-if="currentDetail.is_hotfix"
          type="danger"
          size="small"
          effect="dark"
          class="ml-2"
        >
          Hotfix
        </el-tag>
      </template>

      <!-- 左侧：详细信息 tabs -->
      <el-tabs
        v-if="currentDetail"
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
                发版说明
              </h3>
              <div
                class="p-4 bg-gray-50 rounded min-h-[100px]" 
                :class="{ 'editable-field': hasEditPermission && !isReadonly }"
                @click="startEdit('release_note', currentDetail.release_note)"
              >
                <template v-if="activeEditField === 'release_note'">
                  <el-input
                    v-model="editingValue"
                    type="textarea"
                    :rows="4"
                    style="width: 100%"
                    @blur="saveEdit('release_note')"
                  />
                </template>
                <template v-else>
                  {{ currentDetail.release_note || '点击添加发版说明...' }}
                </template>
              </div>
            </div>
          </div>
        </el-tab-pane>

        <!-- 关联需求、缺陷等根据业务可以扩展 -->
        <el-tab-pane
          label="关联需求"
          name="requirement"
        >
          <div class="detail-tab-scroll p-4">
            <div class="flex justify-between items-center mb-4">
              <div class="flex items-center">
                <el-button
                  v-if="hasEditPermission && !isReadonly"
                  type="primary"
                  size="small"
                  @click="openPlanReqDialog"
                >
                  关联需求
                </el-button>
              </div>
            </div>
            <RequirementListTable
              :data="paginatedPlanReqs"
              :selection="false"
              :show-actions="hasEditPermission && !isReadonly"
              @title-click="openDetail"
              @delete="handleRemoveReq"
            />
          </div>
          <CommonPagination
            v-model:current-page="planReqPage"
            v-model:page-size="planReqPageSize"
            :total="filteredPlanReqs.length"
          />
        </el-tab-pane>
      </el-tabs>

      <!-- 右侧：基础信息 -->
      <template
        v-if="currentDetail"
        #right-content
      >
        <div class="attr-item">
          <span class="attr-label">版本号</span>
          <span
            class="attr-value"
            :class="{ 'editable-field': hasEditPermission && !isReadonly }"
            @click="startEdit('release_no', currentDetail.release_no)"
          >
            <template v-if="activeEditField === 'release_no'">
              <el-input
                v-model="editingValue"
                size="small"
                style="width: 100%"
                @blur="saveEdit('release_no')"
                @keyup.enter="saveEdit('release_no')"
              />
            </template>
            <template v-else>
              {{ currentDetail.release_no || '-' }}
            </template>
          </span>
        </div>
        <div class="attr-item">
          <span class="attr-label">所属项目</span>
          <span
            class="attr-value"
            :class="{ 'editable-field': hasEditPermission && !isReadonly }"
            @click="startEdit('project_id', currentDetail.project_id)"
          >
            <template v-if="activeEditField === 'project_id'">
              <el-select 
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
              {{ projectOptions.find(p => p.project_id === currentDetail.project_id)?.project_name || currentDetail.project_id || '-' }}
            </template>
          </span>
        </div>
        <div class="attr-item">
          <span class="attr-label">发版类型</span>
          <span
            class="attr-value"
            :class="{ 'editable-field': hasEditPermission && !isReadonly }"
            @click="startEdit('release_type', currentDetail.release_type)"
          >
            <template v-if="activeEditField === 'release_type'">
              <el-select 
                v-model="editingValue" 
                size="small"
                automatic-dropdown
                style="width: 100%"
                @change="saveEdit('release_type')"
                @visible-change="(val) => !val && cancelEdit()"
              >
                <el-option
                  label="大版本 (Major)"
                  value="major"
                />
                <el-option
                  label="小版本 (Minor)"
                  value="minor"
                />
                <el-option
                  label="补丁 (Patch)"
                  value="patch"
                />
                <el-option
                  label="紧急修复 (Hotfix)"
                  value="hotfix"
                />
              </el-select>
            </template>
            <template v-else>
              {{ getReleaseTypeName(currentDetail.release_type) }}
            </template>
          </span>
        </div>
        <div class="attr-item">
          <span class="attr-label">状态</span>
          <!-- 状态流转统一由顶部 Header 下拉按钮操作，此处仅展示当前状态，不可点击编辑 -->
          <span class="attr-value">
            <el-tag
              :type="getStatusType(currentDetail.status)"
              size="small"
              effect="plain"
            >{{ getStatusName(currentDetail.status) }}</el-tag>
          </span>
        </div>
        <div class="attr-item">
          <span class="attr-label">负责人</span>
          <span
            class="attr-value"
            :class="{ 'editable-field': hasEditPermission && !isReadonly }"
            @click="startEdit('owner_ids', currentDetail.owner_ids || (currentDetail.owner_id ? [currentDetail.owner_id] : []))"
          >
            <template v-if="activeEditField === 'owner_ids'">
              <el-select 
                v-model="editingValue" 
                multiple
                collapse-tags
                collapse-tags-tooltip
                filterable
                size="small"
                automatic-dropdown
                style="width: 100%"
                @visible-change="(val) => !val && saveEdit('owner_ids')"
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
              <div class="assignee-cell">
                <template v-if="currentDetail.owner_ids && currentDetail.owner_ids.length">
                  <el-avatar
                    v-for="uid in currentDetail.owner_ids"
                    :key="uid"
                    :size="24"
                    :style="{ backgroundColor: getAvatarColor(getUserName(uid)) }"
                    class="mr-1"
                  >
                    {{ (getUserName(uid) || '-').charAt(0).toUpperCase() }}
                  </el-avatar>
                  <span class="ml-1">{{ currentDetail.owner_ids.map(id => getUserName(id)).filter(Boolean).join('、') }}</span>
                </template>
                <template v-else-if="currentDetail.owner_id">
                  <el-avatar
                    :size="24"
                    :style="{ backgroundColor: getAvatarColor(getUserName(currentDetail.owner_id)) }"
                    class="mr-2"
                  >
                    {{ (getUserName(currentDetail.owner_id) || '-').charAt(0).toUpperCase() }}
                  </el-avatar>
                  <span>{{ getUserName(currentDetail.owner_id) }}</span>
                </template>
                <span v-else>-</span>
              </div>
            </template>
          </span>
        </div>
        <div class="attr-item">
          <span class="attr-label">版本日期</span>
          <span
            class="attr-value"
            :class="{ 'editable-field': hasEditPermission && !isReadonly }"
            @click="startEdit('planned_date', currentDetail.planned_date)"
          >
            <template v-if="activeEditField === 'planned_date'">
              <el-date-picker
                v-model="editingValue"
                type="date"
                size="small"
                value-format="YYYY-MM-DD"
                placeholder="选择日期"
                style="width: 100%"
                @change="saveEdit('planned_date')"
                @visible-change="(val) => !val && cancelEdit()"
              />
            </template>
            <template v-else>
              {{ currentDetail.planned_date || '-' }}
            </template>
          </span>
        </div>
        
        <div class="attr-item">
          <span
            class="attr-label"
            style="margin-right: 8px;"
          >实际发版日期</span>
          <span class="attr-value">
            {{ currentDetail.actual_release_date || '-' }}
          </span>
        </div>

        <div class="attr-item">
          <span
            class="attr-label"
            style="margin-right: 8px;"
          >回滚日期</span>
          <span class="attr-value">
            {{ currentDetail.rollback_date || '-' }}
          </span>
        </div>

        <div class="attr-item">
          <span class="attr-label">发布环境</span>
          <span
            class="attr-value"
            :class="{ 'editable-field': hasEditPermission && !isReadonly }"
            @click="startEdit('environment', currentDetail.environment)"
          >
            <template v-if="activeEditField === 'environment'">
              <el-select
                v-model="editingValue"
                size="small"
                automatic-dropdown
                style="width: 100%"
                @change="saveEdit('environment')"
                @visible-change="(val) => !val && cancelEdit()"
              >
                <el-option
                  v-for="item in RELEASE_ENVIRONMENT_OPTIONS"
                  :key="item.value"
                  :label="item.label"
                  :value="item.value"
                />
              </el-select>
            </template>
            <template v-else>
              {{ getEnvironmentName(currentDetail.environment) }}
            </template>
          </span>
        </div>
      </template>
    </DetailDrawer>

    <!-- 关联需求弹窗 -->
    <el-dialog
      v-model="planReqDialogVisible"
      title="关联需求"
      width="1200px"
    >
      <div class="filter-bar-unified mb-4">
        <el-row :gutter="12">
          <el-col :span="5">
            <el-input
              v-model="reqSearchQuery"
              placeholder="需求名称或ID"
              clearable
            />
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="reqFilterType"
              placeholder="类型"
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
            </el-select>
          </el-col>
          <el-col :span="4">
            <el-select
              v-model="reqFilterPriority"
              placeholder="优先级"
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
          </el-col>
          <el-col :span="3">
            <el-button @click="resetReqFilters">
              重置
            </el-button>
            <el-button
              type="primary"
              @click="fetchAvailableReqs"
            >
              搜索
            </el-button>
          </el-col>
        </el-row>
      </div>
      <RequirementListTable 
        ref="reqTableRef"
        :data="allReqs"
        :loading="reqLoading"
        :selection="true"
        :show-actions="false"
        height="450"
        @selection-change="handleReqSelectionChange"
      />
      <template #footer>
        <span class="dialog-footer">
          <div class="flex justify-between items-center w-full">
            <div>
              <el-button @click="planReqDialogVisible = false">取消</el-button>
              <el-button
                type="primary"
                @click="submitPlanReqs"
              >确定</el-button>
            </div>
          </div>
        </span>
      </template>
    </el-dialog>

    <!-- 字段设置弹窗 -->
    <FieldSettingsDialog
      v-model="fieldSettingsVisible"
      :categories="releaseFieldCategories"
      :default-selected="defaultReleaseFields"
      :field-labels="releaseFieldLabels"
      storage-key="release_list"
      @save="onFieldSettingsSave"
    />

    <!-- 回滚 Dialog：勾选需回滚的需求 -->
    <el-dialog
      v-model="rollbackDialogVisible"
      title="选择回滚需求"
      width="960px"
      destroy-on-close
    >
      <p style="font-size: 13px; color: #909399; margin-bottom: 12px;">
        请勾选本次需要回滚的需求。<b>勾选全部</b>为全量回滚（版本状态变为"已回滚"）；<b>勾选部分</b>为部分回滚（版本状态变为"已部分回滚"）。
        回滚完成后该版本将变为只读状态，并自动创建一个草稿状态的回滚版本供重新规划使用（版本号和计划日期需自行编辑）。
      </p>
      <RequirementListTable
        :data="rollbackReqs"
        :loading="rollbackReqsLoading"
        :selection="true"
        :show-actions="false"
        height="450"
        @selection-change="rollbackSelectedReqs = $event"
      />
      <template #footer>
        <el-button @click="rollbackDialogVisible = false">
          取消
        </el-button>
        <el-button
          type="danger"
          :loading="rollbackSubmitting"
          :disabled="rollbackSelectedReqs.length === 0"
          @click="confirmRollback"
        >
          确认回滚（已选 {{ rollbackSelectedReqs.length }} 项）
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, watch, computed, onMounted } from 'vue'
import { useRouter, useRoute } from 'vue-router'
import { ElMessage, ElMessageBox } from 'element-plus'
import DetailDrawer from '@/components/common/DetailDrawer.vue'
import FieldSettingsDialog from '@/components/common/FieldSettingsDialog.vue'
import RequirementListTable from '@/components/RequirementListTable.vue'
import CommonPagination from '@/components/CommonPagination.vue'
import { getProjectList, getRequirementList, getSubRequirementList } from '@/api/RequirementMgt/RequirementMgtView'
import RequirementSelect from '@/components/RequirementSelect.vue'
import { useUserList } from '@/composables/useUserList'
import { useTransferConfirm } from '@/composables/useTransferConfirm'
import {
  getReleaseList, createRelease, updateRelease, deleteRelease,
  getReleaseDetail, getReleaseRequirements, addRequirementsToRelease,
  removeReleaseRequirement, getAvailableRequirements, getReleaseStatusCounts,
  changeReleaseStatus, executeRollback
} from '@/api/QualityMgt/releaseApi'
import {
  Search, Plus, List, VideoPlay, CircleCheck, Download, User, Refresh, CirclePlus, Briefcase,
  ArrowDown, Star, Link, Edit, Picture, Document, Close, Warning, View, Delete, Grid, Setting, More, Menu, Calendar, RefreshLeft
} from '@element-plus/icons-vue'
import { RELEASE_ENVIRONMENT_MAP, RELEASE_ENVIRONMENT_OPTIONS } from '@/utils/constants'
import { getDynamicRoleFields } from '@/api/WorkflowMgt/workflowApi'
import { checkPermission } from '@/utils/permission'

// ================= 权限控制 =================
const hasEditPermission = computed(() => checkPermission(['quality:release:edit']))

/**
 * 判断当前详情是否为只读状态
 * 只读状态下即使是管理员也无法修改任何基础字段（状态流转除外，由 allowedNextStatuses 单独控制）
 * - released：已上线，版本已生效，禁止修改基础信息
 * - rolled_back / partially_rolled_back：已回滚，版本已关闭，禁止修改基础信息
 */
const isReadonly = computed(() => {
  return ['released', 'rolled_back', 'partially_rolled_back', 'archived'].includes(currentDetail.value?.status)
})

const router = useRouter()
const route = useRoute()

// ───── 项目/需求/用户选项数据 ─────
const projectOptions = ref([])
const reqOptions = ref([])
const reqSearchLoading = ref(false)

// ───── 字段设置相关 ─────
const fieldSettingsVisible = ref(false)

// ------------------------------------------------------------------
// 动态角色字段（由工作流分支节点定义，如"前端开发"、"后端开发"等）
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

const baseReleaseFieldLabels = {
  release_no: '版本号',
  release_name: '版本名称',
  project_id: '所属项目',
  release_type: '发版类型',
  status: '状态',
  planned_date: '版本日期',
  actual_release_date: '实际发版日期',
  rollback_date: '回滚日期',
  owner_id: '负责人'
}

/**
 * 合并静态字段标签和动态角色字段标签
 * 动态角色字段的 key 格式为 `role__{role_key}`
 */
const releaseFieldLabels = computed(() => {
  const labels = { ...baseReleaseFieldLabels }
  for (const role of dynamicRoleFields.value) {
    labels[`role__${role.role_key}`] = role.role_name
  }
  return labels
})

/**
 * 字段分类列表（包含动态角色字段分类）
 */
const releaseFieldCategories = computed(() => {
  const base = [
    {
      name: '基础字段',
      items: [
        { key: 'release_no', label: '版本号', disabled: true },
        { key: 'release_name', label: '版本名称', disabled: true },
        { key: 'project_id', label: '所属项目' },
        { key: 'release_type', label: '发版类型' },
        { key: 'status', label: '状态' },
        { key: 'planned_date', label: '版本日期' },
        { key: 'actual_release_date', label: '实际发版日期' },
        { key: 'rollback_date', label: '回滚日期' },
        { key: 'owner_id', label: '负责人' }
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

const defaultReleaseFields = ['release_no', 'release_name', 'project_id', 'release_type', 'status', 'planned_date', 'owner_id']
const activeReleaseFields = ref([])

const buildReleaseStorageKey = () => {
  const base = 'FIELD_SETTINGS:release_list'
  try {
    const u = JSON.parse(localStorage.getItem('user') || '{}')
    const uid = u?.username || u?.name || 'anonymous'
    return `${base}:${uid}`
  } catch (e) {
    return `${base}:anonymous`
  }
}

const loadReleaseFields = () => {
  const key = buildReleaseStorageKey()
  const saved = localStorage.getItem(key)
  if (saved) {
    try {
      const arr = JSON.parse(saved)
      activeReleaseFields.value = Array.isArray(arr) ? arr : defaultReleaseFields
      return
    } catch (e) {}
  }
  activeReleaseFields.value = defaultReleaseFields
}

const openFieldSettings = () => {
  fieldSettingsVisible.value = true
}

const onFieldSettingsSave = (arr) => {
  activeReleaseFields.value = [...arr]
}

const getReleaseFieldLabel = (k) => releaseFieldLabels.value[k] || k

/** 用户列表（用于负责人选择器） */
const { userList: userOptions, fetchUsers, getUserName, getAvatarColor } = useUserList(false)
const { confirmTransfer } = useTransferConfirm()

/**
 * 加载项目列表（用于表单/筛选栏项目选择器）
 */
const fetchProjects = async () => {
  try {
    const res = await getProjectList({ page: 1, page_size: 100 })
    if (res.rows) {
      projectOptions.value = res.rows
    } else if (res.code === 200) {
      projectOptions.value = res.data.items || res.data
    }
  } catch (error) {
    console.error('获取项目列表失败:', error)
  }
}

/**
 * 处理需求选择器展开事件，首次展开时预加载需求列表
 * @param {boolean} visible - 下拉框是否展开
 */
const handleReqSelectVisibleChange = (visible) => {
  if (visible && reqOptions.value.length === 0) {
    searchRequirements('')
  }
}

/**
 * 远程搜索需求列表（父需求+子需求合并展示）
 * @param {string} query - 搜索关键字
 */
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
        project_id: item.project_id
      })))
    }
    
    if (subReqRes.code === 200) {
      const subReqs = Array.isArray(subReqRes.data) ? subReqRes.data : (subReqRes.data.items || [])
      options = options.concat(subReqs.map(item => ({
        value: `sub_${item.sub_req_id}`,
        label: `【子需求】${item.sub_req_code || item.sub_req_id} - ${item.title}`,
        project_id: item.project_id
      })))
    }
    
    reqOptions.value = options
  } catch (e) {
    console.error('搜索需求失败:', e)
  } finally {
    reqSearchLoading.value = false
  }
}

// ───── 发版计划列表核心状态 ─────
const activeMenu = ref('all')
const viewMode = ref('list')
const dateRange = ref([])
const filters = reactive({
  project_id: '',
  release_type: '',
  search_term: '',
  owner_id: ''
})

// ───── 回滚 Dialog 相关状态 ─────
/** 回滚需求选择弹窗是否可见 */
const rollbackDialogVisible = ref(false)
/** 当前发起回滚的版本行数据 */
const rollbackRow = ref(null)
/** 回滚弹窗中已加载的版本需求（树形） */
const rollbackReqs = ref([])
/** 回滚需求列表加载中 */
const rollbackReqsLoading = ref(false)
/** 已勾选的待回滚需求列表 */
const rollbackSelectedReqs = ref([])
/** 提交回滚请求中 */
const rollbackSubmitting = ref(false)

const tableData = ref([])
const currentPage = ref(1)
const pageSize = ref(20)
const total = ref(0)
const listLoading = ref(false)

/** 各状态数量，用于侧栏徽标显示 */
const statusCounts = reactive({
  all: 0,
  draft: 0,
  scheduled: 0,
  in_progress: 0,
  released: 0,
  rolled_back: 0,
  partially_rolled_back: 0,
  re_planning: 0,
  cancelled: 0,
  archived: 0
})

/**
 * 获取发版计划列表（支持状态/项目/类型/关键字/日期范围筛选）
 */
const fetchList = async () => {
  listLoading.value = true
  try {
    const params = {
      page: currentPage.value,
      page_size: pageSize.value,
      status: activeMenu.value !== 'all' ? activeMenu.value : undefined,
      project_id: filters.project_id || undefined,
      release_type: filters.release_type || undefined,
      keyword: filters.search_term || undefined,
      owner_id: filters.owner_id || undefined,
      planned_date_start: dateRange.value?.[0] || undefined,
      planned_date_end: dateRange.value?.[1] || undefined
    }
    const res = await getReleaseList(params)
    tableData.value = res.list || []
    total.value = res.total || 0
    refreshStatusCounts()
  } catch (error) {
    ElMessage.error('获取发版计划列表失败')
    console.error('获取发版计划列表失败:', error)
  } finally {
    listLoading.value = false
  }
}

/**
 * 刷新左侧导航栏各状态计数（单次聚合请求）
 */
const refreshStatusCounts = async () => {
  try {
    const params = { project_id: filters.project_id || undefined }
    const res = await getReleaseStatusCounts(params)
    statusCounts.all                  = res.all                  || 0
    statusCounts.draft                = res.draft                || 0
    statusCounts.scheduled            = res.scheduled            || 0
    statusCounts.in_progress          = res.in_progress          || 0
    statusCounts.released             = res.released             || 0
    statusCounts.rolled_back          = res.rolled_back          || 0
    statusCounts.partially_rolled_back = res.partially_rolled_back || 0
    statusCounts.re_planning          = res.re_planning          || 0
    statusCounts.cancelled            = res.cancelled            || 0
    statusCounts.archived             = res.archived             || 0
  } catch (e) {
    console.error('获取状态计数失败:', e)
  }
}

/**
 * 点击左侧菜单切换状态筛选并重新加载列表
 * @param {string} index - 状态键值
 */
const handleMenuSelect = (index) => {
  activeMenu.value = index
  currentPage.value = 1
  fetchList()
}

/**
 * 触发搜索（重置分页到第一页）
 */
const handleSearch = () => {
  currentPage.value = 1
  fetchList()
}

/**
 * 重置所有筛选条件并重新加载列表
 */
const handleReset = () => {
  filters.project_id = ''
  filters.release_type = ''
  filters.search_term = ''
  filters.owner_id = ''
  dateRange.value = []
  currentPage.value = 1
  fetchList()
}

/** 分页参数变化时自动重新加载列表 */
watch([currentPage, pageSize], () => {
  fetchList()
})

// ───── 关联需求弹窗状态 ─────
const planReqDialogVisible = ref(false)
const reqSearchQuery = ref('')
const reqFilterType = ref('')
const reqFilterPriority = ref('')
const allReqs = ref([])
const reqLoading = ref(false)
const selectedReqs = ref([])

const planReqPage = ref(1)
const planReqPageSize = ref(20)
const filteredPlanReqs = ref([])

/**
 * 对关联需求列表进行前端分页切片
 * @returns {array} 当前页的需求数据
 */
const paginatedPlanReqs = computed(() => {
  const start = (planReqPage.value - 1) * planReqPageSize.value
  const end = start + planReqPageSize.value
  return filteredPlanReqs.value.slice(start, end)
})

/**
 * 打开关联需求弹窗并加载可选需求列表
 */
const openPlanReqDialog = () => {
  planReqDialogVisible.value = true
  selectedReqs.value = []
  fetchAvailableReqs()
}

/**
 * 重置弹窗内筛选条件并重新加载需求列表
 */
const resetReqFilters = () => {
  reqSearchQuery.value = ''
  reqFilterType.value = ''
  reqFilterPriority.value = ''
  fetchAvailableReqs()
}

/**
 * 从后端专用接口获取可被纳入版本的需求列表
 */
const fetchAvailableReqs = async () => {
  reqLoading.value = true
  try {
    const res = await getAvailableRequirements({
      project_id: currentDetail.value?.project_id || undefined
    })
    // 后端直接返回列表，无 code 包装
    allReqs.value = Array.isArray(res) ? res : (res.data || [])
  } catch (error) {
    ElMessage.error('获取可关联需求列表失败')
    console.error('获取可关联需求列表失败:', error)
  } finally {
    reqLoading.value = false
  }
}

/**
 * 处理关联需求弹窗表格多选变化
 * @param {array} selection - 已勾选的需求行数组
 */
const handleReqSelectionChange = (selection) => {
  selectedReqs.value = selection
}

/**
 * 确认提交批量关联需求操作
 */
const submitPlanReqs = async () => {
  if (selectedReqs.value.length === 0) {
    ElMessage.warning('请选择要关联的需求')
    return
  }
  try {
    const requirements = selectedReqs.value.map(r => ({
      req_id: r.is_sub ? null : (r.req_id || r.id || null),
      sub_req_id: r.is_sub ? (r.sub_req_id || r.id || null) : null,
      req_type: r.is_sub ? 'sub_requirement' : 'requirement'
    }))
    const result = await addRequirementsToRelease(currentDetail.value.release_id, { requirements })
    // 后端直接返回新增的关联记录数组，无 code 包装
    ElMessage.success(`成功关联 ${Array.isArray(result) ? result.length : 0} 个需求`)
    planReqDialogVisible.value = false
    await loadDetailReqs(currentDetail.value.release_id)
  } catch (error) {
    ElMessage.error('关联需求失败')
    console.error('关联需求失败:', error)
  }
}

/**
 * 从版本中移除指定需求的关联关系
 * @param {object} row - 需求行数据，包含关联记录 id 字段
 */
const handleRemoveReq = (row) => {
  ElMessageBox.confirm('确认移除该关联需求吗？', '提示', { type: 'warning' }).then(async () => {
    try {
      await removeReleaseRequirement(currentDetail.value.release_id, row.id)
      // 后端返回 {message: '删除成功'}，无 code 包装，无异常即视为成功
      ElMessage.success('移除成功')
      await loadDetailReqs(currentDetail.value.release_id)
    } catch (error) {
      ElMessage.error('移除失败')
      console.error('移除关联需求失败:', error)
    }
  }).catch(() => {})
}

/** 当前详情对应的已关联需求列表 */
const detailReqs = ref([])

/**
 * 加载指定版本的关联需求列表，并同步到 filteredPlanReqs
 * @param {number} releaseId - 发版计划ID
 */
const loadDetailReqs = async (releaseId) => {
  try {
    const res = await getReleaseRequirements(releaseId)
    if (res.code === 200 || Array.isArray(res)) {
      const rawReqs = res.data || res || []
      
      // 构造树形结构：将子需求挂载到对应的父需求下
      const parents = []
      const subReqsMap = {}
      
      rawReqs.forEach(req => {
        if (!req.is_sub) {
          req.children = []
          parents.push(req)
        } else {
          // 子需求根据 requirement_id 或 parent_id 归类
          // 为了兼容 RequirementListTable 的唯一 key
          req.sub_req_id = req.sub_req_id || req.id
          req.req_id = `sub_${req.sub_req_id}`
          
          const parentId = req.requirement_id || req.parent_id
          if (!subReqsMap[parentId]) {
            subReqsMap[parentId] = []
          }
          subReqsMap[parentId].push(req)
        }
      })
      
      // 遍历父需求，挂载子需求
      parents.forEach(parent => {
        if (subReqsMap[parent.req_id]) {
          parent.children = subReqsMap[parent.req_id]
          delete subReqsMap[parent.req_id] // 已挂载的删除
        }
      })
      
      // 处理孤儿子需求（只关联了子需求，未关联其父需求）
      const orphans = Object.values(subReqsMap).flat()
      // 对于孤儿子需求，为了在表格中不缩进（RequirementListTable 根据 parent_id 判断缩进），将其 parent_id 临时置空
      orphans.forEach(o => {
        o.real_parent_id = o.parent_id || o.requirement_id
        o.parent_id = null 
      })
      
      const finalReqs = [...parents, ...orphans]
      
      detailReqs.value = finalReqs
      filteredPlanReqs.value = finalReqs
    }
  } catch (e) {
    console.error('获取版本关联需求失败:', e)
  }
}

/**
 * 在新标签页打开需求详情
 * @param {object} row - 需求行数据
 */
const openDetail = (row) => {
  const routeData = router.resolve({
    name: 'RequirementDetail',
    params: { id: row.req_id }
  })
  window.open(routeData.href, '_blank')
}

onMounted(() => {
  loadReleaseFields()
  loadDynamicRoleFields()
  fetchProjects()
  fetchUsers()
  fetchList()
})

// ───── 创建/编辑弹窗状态 ─────
const dialogVisible = ref(false)
const isEdit = ref(false)
const submitLoading = ref(false)
const formRef = ref(null)

const form = reactive({
  release_id: null,
  project_id: '',
  release_no: '',
  release_name: '',
  release_type: 'minor',
  is_hotfix: 0,
  planned_date: '',
  environment: '',
  owner_ids: [],
  release_note: '',
  requirements: []
})

const rules = {
  project_id: [{ required: true, message: '请选择所属项目', trigger: 'change' }],
  release_no: [{ required: true, message: '请输入发版号', trigger: 'blur' }],
  release_name: [{ required: true, message: '请输入版本名称', trigger: 'blur' }]
}

/** 监听关联需求变化，自动填充所属项目 */
watch(() => form.requirements, (newVal) => {
  if (newVal && newVal.length > 0) {
    const firstReq = reqOptions.value.find(item => item.value === newVal[0])
    if (firstReq && firstReq.project_id) {
      form.project_id = firstReq.project_id
    }
  }
})

/**
 * 打开创建发版计划弹窗
 */
const handleCreate = () => {
  isEdit.value = false
  resetForm()
  dialogVisible.value = true
}

/**
 * 打开编辑弹窗，将行数据回填到 form
 * @param {object} row - 列表行数据
 */
const handleEdit = (row) => {
  isEdit.value = true
  Object.assign(form, {
    release_id: row.release_id,
    project_id: row.project_id || '',
    release_no: row.release_no || '',
    release_name: row.release_name || '',
    release_type: row.release_type || 'minor',
    is_hotfix: row.is_hotfix || 0,
    planned_date: row.planned_date || '',
    environment: row.environment || '',
    owner_ids: row.owner_ids || (row.owner_id ? [row.owner_id] : []),
    release_note: row.release_note || '',
    requirements: [],
    _originalOwnerIds: row.owner_ids || (row.owner_id ? [row.owner_id] : [])
  })
  dialogVisible.value = true
}

/**
 * 跳转至发版计划详情路由
 * @param {object} row - 列表行数据
 */
const handleDetail = (row) => {
  if (!row || !row.release_id) {
    console.error('Invalid row data for handleDetail:', row)
    return
  }
  router.push(`/quality/release/detail/${row.release_id}`)
}

/**
 * 关闭详情抽屉，返回列表路由
 */
const handleDetailClose = () => {
  router.push('/quality/release')
}

const detailVisible = ref(false)
const currentDetail = ref(null)
const activeDetailTab = ref('detail')

// ───── 详情内联编辑相关 ─────
const activeEditField = ref(null)
const editingValue = ref(null)

const startEdit = (field, value) => {
  if (!hasEditPermission.value) return
  // 状态字段由 allowedNextStatuses 控制可用性，不受 isReadonly 限制
  // 其他字段在只读状态下（已回滚/部分回滚）不可编辑
  if (field !== 'status' && isReadonly.value) return
  activeEditField.value = field
  editingValue.value = value
}

const cancelEdit = () => {
  activeEditField.value = null
  editingValue.value = null
}

const saveEdit = async (field) => {
  if (!currentDetail.value) return

  // 多选负责人字段使用数组比较
  if (field === 'owner_ids') {
    const oldIds = currentDetail.value.owner_ids || []
    const newIds = editingValue.value || []
    const arraysEqual = Array.isArray(oldIds) && Array.isArray(newIds) && oldIds.length === newIds.length && oldIds.every((v, i) => v === newIds[i])
    if (arraysEqual) {
      cancelEdit()
      return
    }
    const valueToSave = editingValue.value
    const releaseId = currentDetail.value.release_id
    const oldNames = Array.isArray(oldIds) ? oldIds.map(id => getUserName(id)).filter(Boolean).join('、') : '未分配'
    const newNames = Array.isArray(newIds) ? newIds.map(id => getUserName(id)).filter(Boolean).join('、') : '未分配'
    const { confirmed, remark } = await confirmTransfer({ fieldLabel: '版本负责人', oldName: oldNames || '未分配', newName: newNames || '未分配' })
    if (!confirmed) {
      cancelEdit()
      return
    }
    try {
      const res = await updateRelease(releaseId, { owner_ids: valueToSave, transfer_remark: remark })
      if (res && res.code === 200) {
        ElMessage.success('转交成功')
        if (currentDetail.value) {
          currentDetail.value.owner_ids = valueToSave
          const index = tableData.value.findIndex(r => r.release_id === releaseId)
          if (index > -1) tableData.value[index].owner_ids = valueToSave
        }
      } else {
        ElMessage.error(res?.msg || '转交失败')
      }
    } catch (error) {
      ElMessage.error('转交失败')
    } finally {
      cancelEdit()
    }
    return
  }

  if (editingValue.value === currentDetail.value[field]) {
    cancelEdit()
    return
  }

  // 在 await 之前将当前编辑值固化到本地变量
  const valueToSave = editingValue.value
  const releaseId = currentDetail.value.release_id

  try {
    let res
    if (field === 'status') {
      // 状态变更走专用状态机接口
      res = await changeReleaseStatus(releaseId, { to_status: valueToSave })
    } else {
      const updateData = { [field]: valueToSave }
      res = await updateRelease(releaseId, updateData)
    }
    if (res && res.code === 200) {
      ElMessage.success('更新成功')
      if (currentDetail.value) {
        currentDetail.value[field] = valueToSave
        const index = tableData.value.findIndex(r => r.release_id === releaseId)
        if (index > -1) {
          tableData.value[index][field] = valueToSave
        }
      }
    } else {
      ElMessage.error(res?.msg || '更新失败')
    }
  } catch (error) {
    console.error('更新失败:', error)
    ElMessage.error('更新失败')
  } finally {
    cancelEdit()
  }
}

/** 监听路由 ID 参数，有值时调用接口加载详情数据 */
watch(
  () => route.params.id,
  async (newId) => {
    // 切换详情前先清除正在进行的编辑状态，避免上一个详情的编辑框残留到新详情
    cancelEdit()
    if (newId) {
      try {
        const res = await getReleaseDetail(newId)
        // 兼容后端返回对象或者标准的 {code, data} 格式
        if (res && (res.code === 200 || res.release_id)) {
          currentDetail.value = res.data || res
          detailVisible.value = true
          await loadDetailReqs(newId)
        } else {
          ElMessage.error(res.msg || '获取发版计划详情失败')
          detailVisible.value = false
        }
      } catch (e) {
        ElMessage.error('获取发版计划详情失败')
        console.error('获取发版计划详情失败:', e)
        detailVisible.value = false
      }
    } else {
      detailVisible.value = false
      currentDetail.value = null
    }
  },
  { immediate: true }
)

/**
 * 删除发版计划（仅 draft/cancelled 状态可删）
 * @param {object} row - 列表行数据
 */
const handleDelete = (row) => {
  ElMessageBox.confirm('确认删除该发版计划吗？', '提示', {
    type: 'warning'
  }).then(async () => {
    try {
      // 后端返回 {message: '删除成功'}，无 code 包装，无异常即视为成功
      await deleteRelease(row.release_id)
      ElMessage.success('删除成功')
      fetchList()
    } catch (error) {
      ElMessage.error('删除失败')
      console.error('删除发版计划失败:', error)
    }
  }).catch(() => {})
}

/**
 * 将树形需求列表扁平化（含子需求）
 * @param {Array} reqs - 树形需求列表
 * @returns {Array} 扁平化后的所有需求
 */
const flattenReqs = (reqs) => {
  const result = []
  reqs.forEach(req => {
    result.push(req)
    if (req.children && req.children.length) {
      result.push(...req.children)
    }
  })
  return result
}

/**
 * 点击回滚按钮：二次确认后打开需求选择 Dialog
 * @param {object} row - 列表行数据（status 必须为 released）
 */
const handleRollback = async (row) => {
  try {
    await ElMessageBox.confirm(
      '回滚操作将把版本状态流转为"已回滚"或"已部分回滚"，并自动创建一个新的回滚版本供重新规划使用。\n请选择本次需要回滚的需求范围。',
      '是否回滚全部或者部分需求？',
      {
        type: 'warning',
        confirmButtonText: '选择需求',
        cancelButtonText: '取消',
      }
    )
  } catch {
    return
  }

  rollbackRow.value = row
  rollbackSelectedReqs.value = []
  rollbackReqs.value = []
  rollbackDialogVisible.value = true
  rollbackReqsLoading.value = true

  try {
    const res = await getReleaseRequirements(row.release_id)
    const rawReqs = (Array.isArray(res) ? res : (res.data || [])) || []

    // 构建树形结构（与 loadDetailReqs 逻辑一致）
    const parents = []
    const subReqsMap = {}
    rawReqs.forEach(req => {
      if (!req.is_sub) {
        req.children = []
        parents.push(req)
      } else {
        req.sub_req_id = req.sub_req_id || req.id
        req.req_id = `sub_${req.sub_req_id}`
        const parentId = req.requirement_id || req.parent_id
        if (!subReqsMap[parentId]) subReqsMap[parentId] = []
        subReqsMap[parentId].push(req)
      }
    })
    parents.forEach(parent => {
      if (subReqsMap[parent.req_id]) {
        parent.children = subReqsMap[parent.req_id]
        delete subReqsMap[parent.req_id]
      }
    })
    const orphans = Object.values(subReqsMap).flat()
    orphans.forEach(o => {
      o.real_parent_id = o.parent_id || o.requirement_id
      o.parent_id = null
    })
    rollbackReqs.value = [...parents, ...orphans]
  } catch (e) {
    console.error('获取版本需求失败:', e)
    ElMessage.error('获取版本需求失败')
    rollbackDialogVisible.value = false
  } finally {
    rollbackReqsLoading.value = false
  }
}

/**
 * 二次确认后提交回滚请求
 * 全部勾选 → full_rollback → rolled_back；部分勾选 → partial_rollback → partially_rolled_back
 */
const confirmRollback = async () => {
  if (rollbackSelectedReqs.value.length === 0) {
    ElMessage.warning('请至少勾选一个需求进行回滚')
    return
  }

  try {
    await ElMessageBox.confirm(
      `确认回滚选中的 ${rollbackSelectedReqs.value.length} 个需求？此操作不可撤销，版本将变为只读状态。`,
      '是否回滚选中需求？',
      {
        type: 'warning',
        confirmButtonText: '确认回滚',
        cancelButtonText: '取消',
      }
    )
  } catch {
    return
  }

  const allFlat = flattenReqs(rollbackReqs.value)
  const isFullRollback = rollbackSelectedReqs.value.length >= allFlat.length

  // 构造回滚范围（排除前端拼接的 'sub_xxx' 字符串 req_id，使用真实数字 ID）
  const rollbackScope = rollbackSelectedReqs.value.map(req => {
    if (req.is_sub) {
      return { type: 'sub_requirement', id: req.sub_req_id }
    }
    return { type: 'requirement', id: req.req_id }
  })

  rollbackSubmitting.value = true
  try {
    const res = await executeRollback(rollbackRow.value.release_id, {
      rollback_type: isFullRollback ? 'full_rollback' : 'partial_rollback',
      rollback_reason: '用户发起回滚',
      rollback_scope: rollbackScope,
    })
    if (res && res.code === 200) {
      ElMessage.success('回滚成功，已自动创建回滚版本，请前往编辑版本号和计划日期')
      rollbackDialogVisible.value = false
      await fetchList()
    } else {
      ElMessage.error(res?.msg || '回滚失败')
    }
  } catch (e) {
    console.error('回滚失败:', e)
    ElMessage.error('回滚失败')
  } finally {
    rollbackSubmitting.value = false
  }
}

/**
 * 关闭创建/编辑弹窗时重置表单校验状态
 */
const handleDialogClose = () => {
  formRef.value?.resetFields()
}

/**
 * 重置 form 数据为初始空值
 */
const resetForm = () => {
  Object.assign(form, {
    release_id: null,
    project_id: '',
    release_no: '',
    release_name: '',
    release_type: 'minor',
    is_hotfix: 0,
    planned_date: '',
    environment: '',
    owner_ids: [],
    release_note: '',
    requirements: []
  })
}

/**
 * 提交创建或编辑表单，分别调用创建/更新接口
 */
const handleSubmit = () => {
  formRef.value?.validate(async (valid) => {
    if (!valid) return
    submitLoading.value = true
    try {
      const payload = {
        project_id: form.project_id,
        release_no: form.release_no,
        release_name: form.release_name,
        release_type: form.release_type,
        is_hotfix: form.is_hotfix,
        planned_date: form.planned_date || null,
        environment: form.environment || null,
        owner_ids: form.owner_ids || [],
        release_note: form.release_note || null
      }
      if (isEdit.value) {
        // 编辑模式下检测负责人是否变更
        const oldIds = form._originalOwnerIds || []
        const newIds = form.owner_ids || []
        const ownerChanged = JSON.stringify(oldIds) !== JSON.stringify(newIds)
        if (ownerChanged) {
          const oldName = oldIds.length ? oldIds.map(id => getUserName(id)).filter(Boolean).join('、') : '未分配'
          const newName = newIds.length ? newIds.map(id => getUserName(id)).filter(Boolean).join('、') : '未分配'
          const { confirmed, remark } = await confirmTransfer({ fieldLabel: '版本负责人', oldName, newName })
          if (!confirmed) {
            submitLoading.value = false
            return
          }
          if (remark) payload.transfer_remark = remark
        }
        await updateRelease(form.release_id, payload)
        // 若勾选了关联需求，编辑后批量写入 pm_release_requirement
        if (form.requirements && form.requirements.length > 0) {
          const reqsPayload = form.requirements.map(val => {
            if (val.startsWith('req_')) {
              return { req_id: parseInt(val.replace('req_', '')), req_type: 'requirement' }
            } else {
              return { sub_req_id: parseInt(val.replace('sub_', '')), req_type: 'sub_requirement' }
            }
          })
          await addRequirementsToRelease(form.release_id, { requirements: reqsPayload })
        }
      } else {
        // 创建发版计划主记录
        const created = await createRelease(payload)
        // 若勾选了关联需求，创建后批量写入 pm_release_requirement
        if (form.requirements && form.requirements.length > 0) {
          const reqsPayload = form.requirements.map(val => {
            if (val.startsWith('req_')) {
              return { req_id: parseInt(val.replace('req_', '')), req_type: 'requirement' }
            } else {
              return { sub_req_id: parseInt(val.replace('sub_', '')), req_type: 'sub_requirement' }
            }
          })
          await addRequirementsToRelease(created.release_id, { requirements: reqsPayload })
        }
      }
      ElMessage.success(isEdit.value ? '修改成功' : '创建成功')
      dialogVisible.value = false
      fetchList()
    } catch (error) {
      ElMessage.error(isEdit.value ? '修改失败' : '创建失败')
      console.error('提交发版计划失败:', error)
    } finally {
      submitLoading.value = false
    }
  })
}

/**
 * 前端版本状态流转矩阵（与后端 STATUS_TRANSITION_MATRIX 保持 1:1 同步）
 * 键为当前状态，值为允许流转的目标状态数组
 */
const STATUS_TRANSITION_MATRIX = {
  draft:                 ['scheduled', 'cancelled'],
  scheduled:             ['in_progress', 'draft', 'cancelled'],
  in_progress:           ['released', 'scheduled'],
  released:              ['rolled_back', 'partially_rolled_back', 'archived'],
  rolled_back:           ['re_planning', 'archived'],
  partially_rolled_back: ['re_planning', 'archived'],
  're_planning':         ['archived'],
  cancelled:             [],
  archived:              [],
}

/**
 * 根据当前状态计算可流转到的目标状态选项列表
 * @returns {Array<{key: string, label: string}>} 可选状态列表
 */
const allowedNextStatuses = computed(() => {
  const currentStatus = currentDetail.value?.status
  if (!currentStatus) return []
  const targets = STATUS_TRANSITION_MATRIX[currentStatus] || []
  return targets.map(key => ({ key, label: getStatusName(key) }))
})

/**
 * 获取发版类型的中文显示名称
 * @param {string} type - 类型键值
 * @returns {string} 中文名称
 */
const getReleaseTypeName = (type) => {
  const map = {
    major: '大版本',
    minor: '小版本',
    patch: '补丁',
    hotfix: '紧急修复'
  }
  return map[type] || type
}

/**
 * 获取状态对应的 Element Plus Tag 类型
 * @param {string} status - 状态键值
 * @returns {string} Tag type
 */
const getStatusType = (status) => {
  const map = {
    draft:                 'info',
    scheduled:             'primary',
    in_progress:           'warning',
    released:              'success',
    rolled_back:           'danger',
    partially_rolled_back: 'danger',
    re_planning:           'warning',
    cancelled:             'info',
    archived:              'info'
  }
  return map[status] || 'info'
}

/**
 * 获取状态的中文显示名称（与后端 STATUS_LABEL_MAP 保持 1:1 映射）
 * @param {string} status - 状态键值
 * @returns {string} 中文名称
 */
const getStatusName = (status) => {
  const map = {
    draft:                 '草稿',
    scheduled:             '已排期',
    in_progress:           '发版中',
    released:              '已上线',
    rolled_back:           '已回滚',
    partially_rolled_back: '部分回滚',
    re_planning:           '重新规划中',
    cancelled:             '已取消',
    archived:              '已归档'
  }
  return map[status] || status
}

const getEnvironmentName = (env) => {
  return RELEASE_ENVIRONMENT_MAP[env] || env || '-'
}
</script>

<style scoped>
@import '@/assets/css/common/layout.css';

/* ================= 状态下拉组件样式 ================= */
.status-dropdown-btn {
  color: #409eff;
  border-color: #409eff;
  padding: 8px 16px;
  height: 32px;
  border-radius: 16px;
}

.status-dropdown-btn:hover,
.status-dropdown-btn:focus {
  background-color: #ecf5ff;
  border-color: #66b1ff;
  color: #409eff;
}

.status-dropdown-item {
  display: flex;
  justify-content: space-between;
  align-items: center;
  min-width: 120px;
}

.current-tag {
  color: #409eff;
  font-size: 12px;
  margin-left: 12px;
}

.is-active-status {
  background-color: #ecf5ff;
  color: #409eff;
  font-weight: bold;
}

.release-plan-list-view {
  height: 100%;
  overflow: hidden;
}
</style>

<style scoped>
.assignee-cell {
  display: flex;
  align-items: center;
}

.el-avatar {
  display: flex;
  justify-content: center;
  align-items: center;
  color: #fff;
  font-size: 12px;
}

.editable-field {
  cursor: pointer;
  border-radius: 4px;
  padding: 0 4px;
  margin: 0 -4px;
  display: flex;
  align-items: center;
}

.editable-field:hover {
  box-shadow: 0 0 0 1px var(--el-color-primary-light-8);
}
</style>