<template>
  <div class="project-mgt-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <!-- Project Space Selector -->
        <div class="space-selector-wrapper">
          <el-dropdown
            trigger="click"
            class="w-full"
            @command="handleSpaceChange"
          >
            <div class="space-selector-card">
              <div class="space-info">
                <el-avatar
                  shape="square"
                  :size="36"
                  class="space-avatar"
                  :style="{ backgroundColor: getAvatarColor(currentSpaceName) }"
                >
                  {{ currentSpaceName ? currentSpaceName.charAt(0).toUpperCase() : 'S' }}
                </el-avatar>
                <div class="space-text">
                  <span class="space-name text-truncate">{{ currentSpaceName || '选择空间' }}</span>
                  <span class="space-hint">点击切换空间</span>
                </div>
              </div>
              <el-icon class="dropdown-icon">
                <CaretBottom />
              </el-icon>
            </div>
            <template #dropdown>
              <el-dropdown-menu class="space-dropdown">
                <el-dropdown-item
                  v-for="space in spaceList"
                  :key="space.id"
                  :command="space.id"
                  :class="{'is-active': currentSpaceId === space.id}"
                >
                  <div style="display: flex; align-items: center; justify-content: space-between; width: 100%; min-width: 150px;">
                    <span style="margin-right: 16px;">{{ space.name }}</span>
                    <div style="display: flex; align-items: center;">
                      <el-icon
                        v-if="currentSpaceId === space.id"
                        class="text-primary"
                        style="margin-right: 8px;"
                      >
                        <Check />
                      </el-icon>
                      <el-tooltip
                        :content="space.is_owner ? '删除空间' : '退出空间'"
                        placement="top"
                      >
                        <el-icon 
                          class="text-danger hover-action-icon" 
                          @click.stop="handleSpaceAction(space)"
                        >
                          <Delete v-if="space.is_owner" />
                          <SwitchButton v-else />
                        </el-icon>
                      </el-tooltip>
                    </div>
                  </div>
                </el-dropdown-item>
                <el-dropdown-item
                  divided
                  command="manage"
                >
                  <!-- 空间设置按钮：始终展示，点击时由 JS 层检查 project:space:list 权限 -->
                  <div class="w-full">
                    <span class="text-primary flex items-center"><el-icon class="mr-1"><Setting /></el-icon> 空间设置</span>
                  </div>
                </el-dropdown-item>
                <el-dropdown-item command="create">
                  <!-- 创建新空间按钮：始终展示，点击时由 JS 层检查 project:space:add 权限 -->
                  <div class="w-full">
                    <span class="text-success flex items-center"><el-icon class="mr-1"><Plus /></el-icon> 创建新空间</span>
                  </div>
                </el-dropdown-item>
              </el-dropdown-menu>
            </template>
          </el-dropdown>
        </div>

        <div class="sidebar-menu-wrapper">
          <div class="menu-group-title">
            视图模式
          </div>
          <el-menu
            :default-active="activeMenu"
            class="el-menu-vertical"
            :border="false"
          >
            <el-menu-item
              index="overview"
              @click="handleMenuSelect('overview')"
            >
              <el-icon><DataBoard /></el-icon>
              <span>项目概览</span>
            </el-menu-item>
            <el-menu-item
              index="all"
              @click="handleMenuSelect('all')"
            >
              <el-icon><List /></el-icon>
              <span>所有项目</span>
              <span
                v-if="projectCounts.total > 0"
                class="badge"
              >{{ projectCounts.total }}</span>
            </el-menu-item>
            <el-menu-item
              index="my"
              @click="handleMenuSelect('my')"
            >
              <el-icon><User /></el-icon>
              <span>我的项目</span>
              <span
                v-if="projectCounts.my > 0"
                class="badge"
              >{{ projectCounts.my }}</span>
            </el-menu-item>
          </el-menu>

          <div class="menu-group-title mt-4">
            项目类型
          </div>
          <el-menu
            :default-active="activeMenu"
            class="el-menu-vertical"
          >
            <el-menu-item
              index="type-Development"
              @click="handleMenuSelect('type-Development')"
            >
              <el-icon><Monitor /></el-icon>
              <span>研发项目</span>
              <span
                v-if="projectCounts.development > 0"
                class="badge"
              >{{ projectCounts.development }}</span>
            </el-menu-item>
            <el-menu-item
              index="type-Optimization"
              @click="handleMenuSelect('type-Optimization')"
            >
              <el-icon><Operation /></el-icon>
              <span>优化项目</span>
              <span
                v-if="projectCounts.optimization > 0"
                class="badge"
              >{{ projectCounts.optimization }}</span>
            </el-menu-item>
            <el-menu-item
              index="type-Temp"
              @click="handleMenuSelect('type-Temp')"
            >
              <el-icon><Clock /></el-icon>
              <span>临时项目</span>
              <span
                v-if="projectCounts.temp > 0"
                class="badge"
              >{{ projectCounts.temp }}</span>
            </el-menu-item>
          </el-menu>

          <div class="menu-group-title mt-4">
            快捷操作
          </div>
          <div class="quick-actions">
            <el-button
              v-hasPermi="['project:project:add']"
              text
              class="quick-action-btn"
              @click="handleCreate"
            >
              <el-icon class="mr-2 text-primary">
                <CirclePlus />
              </el-icon>
              新建项目
            </el-button>
            <el-button
              text
              class="quick-action-btn"
              @click="openFilterDrawer"
            >
              <el-icon class="mr-2 text-info">
                <Filter />
              </el-icon>
              筛选项目
            </el-button>
            <el-button
              v-hasPermi="['project:project:export']"
              text
              class="quick-action-btn"
              @click="handleExport"
            >
              <el-icon class="mr-2 text-success">
                <Download />
              </el-icon>
              导出数据
            </el-button>
          </div>
        </div>
      </el-aside>

      <!-- 右侧主内容 -->
      <el-main class="right-content">
        <!-- 概览视图 -->
        <div
          v-if="currentView === 'overview'"
          class="overview-container"
        >
          <ProjectDashboard
            :space-id="currentSpaceId"
            @kpi-click="handleKpiClickFromDashboard"
          />
        </div>

        <!-- 列表视图 -->
        <div
          v-else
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
              <span class="total-count">共 {{ total }} 个项目</span>
            </div>
            <div class="header-right">
              <el-button
                v-hasPermi="['project:project:add']"
                type="primary"
                @click="handleCreate"
              >
                <el-icon class="mr-1">
                  <Plus />
                </el-icon>新建项目
              </el-button>
              
              <el-radio-group v-model="viewMode">
                <el-radio-button value="list">
                  <el-icon><List /></el-icon>列表视图
                </el-radio-button>
                <el-radio-button value="card">
                  <el-icon><Grid /></el-icon>卡片视图
                </el-radio-button>
              </el-radio-group>

              <div class="icon-actions">
                <el-button
                  circle
                  text
                  @click="openFilterDrawer"
                >
                  <el-icon><Filter /></el-icon>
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
                  <span class="label">项目类型</span>
                  <el-select
                    v-model="queryParams.project_type"
                    placeholder="全部类型"
                    clearable
                    @change="handleQuery"
                  >
                    <el-option
                      label="全部类型"
                      value=""
                    />
                    <el-option
                      v-for="(label, key) in PROJECT_TYPES"
                      :key="key"
                      :label="label"
                      :value="key"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="filter-item">
                  <span class="label">项目状态</span>
                  <el-select
                    v-model="queryParams.status"
                    placeholder="全部状态"
                    clearable
                    @change="handleQuery"
                  >
                    <el-option
                      label="全部状态"
                      value=""
                    />
                    <el-option
                      v-for="(label, key) in PROJECT_STATUS"
                      :key="key"
                      :label="label"
                      :value="key"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="5">
                <div class="filter-item">
                  <span class="label">负责人</span>
                  <el-select
                    v-model="queryParams.owner_id"
                    placeholder="全部负责人"
                    clearable
                    @change="handleQuery"
                  >
                    <el-option
                      label="全部负责人"
                      value=""
                    />
                    <el-option
                      v-for="user in userList"
                      :key="user.user_id"
                      :label="user.nickname || user.username"
                      :value="user.user_id"
                    >
                      <div style="display: flex; align-items: center">
                        <span 
                          class="color-dot" 
                          :style="{ backgroundColor: getAvatarColor(user.nickname || user.username) }"
                        />
                        <span>{{ user.nickname || user.username }}</span>
                      </div>
                    </el-option>
                  </el-select>
                </div>
              </el-col>
              <el-col class="filter-actions">
                <el-button @click="resetQuery">
                  重置
                </el-button>
                <el-button
                  type="primary"
                  @click="handleQuery"
                >
                  搜索
                </el-button>
              </el-col>
            </el-row>
          </div>

          <!-- 列表展示 -->
          <el-table
            v-if="viewMode === 'list'"
            :data="projectList"
            style="width: 100%"
            :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
            @selection-change="handleSelectionChange"
          >
            <el-table-column
              type="selection"
              width="55"
            />
            <el-table-column
              type="index"
              prop="project_id"
              label="ID"
              width="80"
              sortable
            />
            <template
              v-for="key in activeProjectFields"
              :key="key"
            >
              <el-table-column
                v-if="key === 'title'"
                :label="getProjectFieldLabel(key)"
                min-width="250"
              >
                <template #default="{ row }">
                  <div
                    class="title-cell"
                    style="cursor: pointer; display: flex; align-items: center;"
                    @click="handleView(row)"
                  >
                    <span class="title-text hover:text-primary">{{ row.project_name }}</span>
                    <el-tag
                      v-if="row.delayed_req_count > 0"
                      type="danger"
                      size="small"
                      effect="dark"
                      class="ml-2"
                      style="border-radius: 4px;"
                    >
                      有延期【{{ row.delayed_req_count }}】
                    </el-tag>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'project_type'"
                prop="project_type"
                :label="getProjectFieldLabel(key)"
                width="120"
              >
                <template #default="{ row }">
                  <el-tag
                    :type="getProjectTypeTag(row.project_type)"
                    effect="plain"
                    size="small"
                  >
                    {{ formatProjectType(row.project_type) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'status'"
                prop="status"
                :label="getProjectFieldLabel(key)"
                width="120"
              >
                <template #default="{ row }">
                  <el-tag
                    :type="getStatusTag(row.status)"
                    effect="light"
                    size="small"
                  >
                    {{ formatStatus(row.status) }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'priority'"
                :label="getProjectFieldLabel(key)"
                width="100"
              >
                <template #default="{ row }">
                  <el-tag
                    :type="getPriorityType(row.priority)"
                    size="small"
                    effect="dark"
                  >
                    {{ PRIORITY_MAP[row.priority] || row.priority || '中' }}
                  </el-tag>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'period'"
                :label="getProjectFieldLabel(key)"
                width="220"
              >
                <template #default="{ row }">
                  <span class="text-xs text-gray-500">{{ row.start_date || 'N/A' }} ~ {{ row.end_date || '长期' }}</span>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'owner_name'"
                :label="getProjectFieldLabel(key)"
                width="150"
              >
                <template #default="{ row }">
                  <div class="assignee-cell">
                    <el-avatar
                      :size="24"
                      :style="{ backgroundColor: getAvatarColor(row.owner_name) }"
                      class="mr-2"
                    >
                      {{ (row.owner_name || '-').charAt(0) }}
                    </el-avatar>
                    <span>{{ row.owner_name }}</span>
                  </div>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'project_code'"
                prop="project_code"
                :label="getProjectFieldLabel(key)"
                width="140"
                show-overflow-tooltip
              />
              <el-table-column
                v-else-if="key === 'delayed_req_count'"
                :label="getProjectFieldLabel(key)"
                width="120"
              >
                <template #default="{ row }">
                  <el-tag
                    v-if="row.delayed_req_count > 0"
                    type="danger"
                    size="small"
                    effect="dark"
                  >
                    {{ row.delayed_req_count }}
                  </el-tag>
                  <span v-else>0</span>
                </template>
              </el-table-column>
              <el-table-column
                v-else-if="key === 'create_by'"
                prop="create_by"
                :label="getProjectFieldLabel(key)"
                width="120"
                show-overflow-tooltip
              />
              <el-table-column
                v-else-if="key === 'create_time'"
                prop="create_time"
                :label="getProjectFieldLabel(key)"
                width="170"
                sortable
                show-overflow-tooltip
              />
              <el-table-column
                v-else-if="key === 'update_by'"
                prop="update_by"
                :label="getProjectFieldLabel(key)"
                width="120"
                show-overflow-tooltip
              />
              <el-table-column
                v-else-if="key === 'update_time'"
                prop="update_time"
                :label="getProjectFieldLabel(key)"
                width="170"
                sortable
                show-overflow-tooltip
              />
            </template>
            <el-table-column
              label="操作"
              width="200"
              fixed="right"
            >
              <template #default="{ row }">
                <el-button
                  v-hasPermi="['project:project:edit']"
                  link
                  type="primary"
                  size="small"
                  @click="handleEdit(row)"
                >
                  <el-icon><Edit /></el-icon>
                </el-button>
                <el-button
                  v-hasPermi="['project:project:query']"
                  link
                  type="success"
                  size="small"
                  @click="handleView(row)"
                >
                  <el-icon><View /></el-icon>
                </el-button>
                <el-button
                  v-hasPermi="['project:project:remove']"
                  link
                  type="danger"
                  size="small"
                  @click="handleDelete(row)"
                >
                  <el-icon><Delete /></el-icon>
                </el-button>
                <el-tooltip
                  content="配置项目级工作流"
                  placement="top"
                  effect="dark"
                >
                  <el-button
                    link
                    type="warning"
                    size="small"
                    @click="handleManageWorkflow(row)"
                  >
                    <el-icon><Setting /></el-icon> 工作流
                  </el-button>
                </el-tooltip>
              </template>
            </el-table-column>
          </el-table>

          <!-- 卡片视图 -->
          <div
            v-else
            class="card-view-container mt-4"
          >
            <el-row :gutter="20">
              <el-col
                v-for="project in projectList"
                :key="project.project_id"
                :span="8"
                class="mb-4"
              >
                <el-card
                  shadow="hover"
                  class="project-card-simple"
                  :body-style="{ padding: '16px' }"
                >
                  <div class="flex justify-between items-start mb-3">
                    <div class="flex items-center">
                      <div
                        class="icon-box mr-3"
                        :class="getProjectTypeClass(project.project_type)"
                      >
                        <i :class="getProjectTypeIcon(project.project_type)" />
                      </div>
                      <div class="overflow-hidden">
                        <div
                          class="font-bold text-base truncate w-40"
                          :title="project.project_name"
                          style="display: flex; align-items: center;"
                        >
                          {{ project.project_name }}
                          <el-tag
                            v-if="project.delayed_req_count > 0"
                            type="danger"
                            size="small"
                            effect="dark"
                            class="ml-2"
                            style="border-radius: 4px;"
                          >
                            有延期【{{ project.delayed_req_count }}】
                          </el-tag>
                        </div>
                        <div class="text-xs text-gray-400 mt-1">
                          {{ formatProjectType(project.project_type) }}
                        </div>
                      </div>
                    </div>
                    <el-tag
                      :type="getStatusTag(project.status)"
                      size="small"
                    >
                      {{ formatStatus(project.status) }}
                    </el-tag>
                  </div>
                  <div class="flex justify-between items-center text-sm text-gray-500 mt-4">
                    <div class="flex items-center">
                      <el-avatar
                        :size="20"
                        class="mr-2"
                        :style="{ backgroundColor: getAvatarColor(project.owner_name) }"
                      >
                        {{ project.owner_name?.charAt(0) }}
                      </el-avatar>
                      <span>{{ project.owner_name }}</span>
                    </div>
                    <div class="flex items-center">
                      <el-button
                        v-hasPermi="['project:project:edit']"
                        link
                        type="primary"
                        size="small"
                        @click="handleEdit(project)"
                      >
                        编辑
                      </el-button>
                      <el-button
                        link
                        type="warning"
                        size="small"
                        title="配置项目级工作流"
                        @click="handleManageWorkflow(project)"
                      >
                        <el-icon><Setting /></el-icon>
                      </el-button>
                    </div>
                  </div>
                </el-card>
              </el-col>
            </el-row>
            <!-- 空状态 -->
            <el-empty
              v-if="!loading && projectList.length === 0"
              description="暂无项目数据"
            />
          </div>

          <CommonPagination
            v-model:current-page="queryParams.page"
            v-model:page-size="queryParams.page_size"
            :total="total"
            @change="getList"
          />
        </div>
      </el-main>
    </el-container>
    
    <!-- 弹窗组件 -->
    <ProjectFormDialog
      ref="projectFormRef"
      :user-list="userList"
      :space-id="currentSpaceId"
      @success="handleSuccess"
    />
    <el-dialog
      v-model="projectWorkflowVisible"
      title="项目级工作流配置"
      width="860px"
      append-to-body
      @open="loadProjectWorkflows"
    >
      <!-- 顶部操作栏 -->
      <div class="mb-4 flex justify-between align-items-center">
        <div style="flex: 1; margin-right: 16px;">
          <!-- 继承提示：项目无独立工作流时显示 -->
          <el-alert
            v-if="!loadingProjectWorkflows && projectWorkflows.length === 0"
            type="warning"
            :closable="false"
            show-icon
            style="margin-bottom: 8px;"
          >
            <template #default>
              当前项目未配置独立工作流，将继承所属项目空间的工作流配置。你可以点击"快速创建"为该项目配置独立工作流。
            </template>
          </el-alert>
          <el-alert
            v-else
            type="info"
            :closable="false"
            show-icon
          >
            <template #default>
              以下为当前项目配置的独立工作流，优先级高于所属项目空间的工作流配置。
            </template>
          </el-alert>
        </div>
        <div class="flex-shrink-0">
          <el-button
            type="primary"
            plain
            @click="() => router.push('/system/workflow')"
          >
            前往系统配置
          </el-button>
          <el-button
            type="primary"
            @click="handleOpenWorkflowEditor"
          >
            <el-icon><Plus /></el-icon> 快速创建
          </el-button>
        </div>
      </div>

      <!-- 工作流卡片列表 -->
      <div
        v-loading="loadingProjectWorkflows"
        class="proj-wf-card-list"
      >
        <el-row
          v-if="projectWorkflows.length > 0"
          :gutter="16"
        >
          <el-col
            v-for="wf in projectWorkflows"
            :key="wf.workflow_id"
            :span="8"
            class="mb-4"
          >
            <div class="wf-card">
              <!-- 上半区：鼠标悬停触发工作流缩略图 -->
              <div
                class="wf-card-preview-zone"
                @mouseenter="handleProjectWfCardHover(wf, true)"
                @mouseleave="handleProjectWfCardHover(wf, false)"
              >
                <!-- 正常信息展示区 -->
                <div
                  v-show="!wf._hover"
                  class="wf-card-info"
                >
                  <div class="wf-card-header">
                    <span class="wf-card-name">{{ wf.workflow_name }}</span>
                    <el-tag
                      size="small"
                      type="success"
                      effect="plain"
                    >
                      v{{ wf.version }}
                    </el-tag>
                  </div>
                  <div class="wf-card-meta">
                    <el-tag
                      size="small"
                      type="info"
                    >
                      {{ wf.entity_type === 'requirement' ? '需求' : wf.entity_type }}
                    </el-tag>
                    <span class="wf-card-count">
                      {{ wf.node_count }} 个节点 &middot; {{ wf.edge_count }} 条连线
                    </span>
                  </div>
                  <div class="wf-card-time">
                    创建于 {{ wf.create_time ? wf.create_time.substring(0, 10) : '' }}
                  </div>
                </div>

                <!-- 悬停缩略图区域 -->
                <div
                  v-if="wf._hover"
                  class="wf-card-thumbnail"
                >
                  <div
                    v-if="wf._loadingPreview"
                    class="wf-card-loading"
                  >
                    <el-icon class="is-loading">
                      <Loading />
                    </el-icon>
                    <span>加载预览中...</span>
                  </div>
                  <VueFlow
                    v-else-if="wf._previewNodes && wf._previewNodes.length > 0"
                    :id="`proj-wf-mini-${wf.workflow_id}`"
                    :nodes="wf._previewNodes"
                    :edges="wf._previewEdges || []"
                    :fit-view-on-init="true"
                    :nodes-draggable="false"
                    :nodes-connectable="false"
                    :elements-selectable="false"
                    :zoom-on-scroll="false"
                    :zoom-on-pinch="false"
                    :pan-on-drag="false"
                    class="wf-mini-flow"
                    @pane-ready="handleProjMiniFlowReady"
                  >
                    <template #node-startEnd="nodeProps">
                      <StartEndNode :data="nodeProps.data" />
                    </template>
                    <template #node-normal="nodeProps">
                      <NormalNode :data="nodeProps.data" />
                    </template>
                    <template #node-branchGroup="nodeProps">
                      <BranchGroupNode :data="nodeProps.data" />
                    </template>
                    <template #node-branch="nodeProps">
                      <BranchNode :data="nodeProps.data" />
                    </template>
                  </VueFlow>
                  <el-empty
                    v-else
                    :image-size="60"
                    description="暂无节点数据"
                  />
                </div>
              </div>

              <!-- 下半区：操作按钮，不触发缩略图 -->
              <div class="wf-card-actions">
                <el-button
                  link
                  type="primary"
                  size="small"
                  @click="handleEditProjectWorkflow(wf)"
                >
                  <el-icon><Edit /></el-icon> 重新配置
                </el-button>
                <el-button
                  link
                  type="danger"
                  size="small"
                  @click="handleDeleteProjectWorkflow(wf)"
                >
                  <el-icon><Delete /></el-icon> 删除
                </el-button>
              </div>
            </div>
          </el-col>
        </el-row>
        <el-empty
          v-if="!loadingProjectWorkflows && projectWorkflows.length === 0"
          description="当前项目暂无自定义工作流，点击快速创建新建独立工作流"
        />
      </div>
    </el-dialog>

    <ProjectDetailDrawer
      ref="projectDetailRef"
      v-model="detailDrawerVisible"
      :project-data="currentDetail"
      @refresh="handleQuery"
    />
    <SpaceSettingsDialog
      ref="spaceSettingsRef"
      :user-list="userList"
      @success="fetchSpaces"
      @close="() => {}"
    />
    <AdvancedFilterDrawer
      v-model="filterDrawerVisible"
      :fields="filterFields"
      :initial-filters="{}"
      @search="handleFilterSearch"
      @reset="handleFilterReset"
    />
    <FieldSettingsDialog
      v-model="fieldSettingsVisible"
      :categories="projectFieldCategories"
      :default-selected="defaultProjectFields"
      :field-labels="projectFieldLabels"
      storage-key="project_list"
      @save="onFieldSettingsSave"
    />
    <WorkflowConfigDialog
      ref="workflowConfigRef"
      scope-type="project"
      :scope-id="currentWorkflowProjectId"
      @success="onWorkflowConfigSuccess"
    />
  </div>
</template>

<script setup>
import { ref, reactive, shallowRef, onMounted, toRefs, computed, watch } from 'vue'
import { useUserStore } from '@/store/Auth/user'
import { useProjectMgtViewStore } from '@/store/ProjectMgt/ProjectMgtView'
import { getUserList } from '@/api/SystemManager/UserView'
import { getProjectCounts } from '@/api/ProjectMgt/ProjectMgtView'
import { ElMessage, ElMessageBox } from 'element-plus'
import ProjectDashboard from './components/ProjectDashboard.vue'
import ProjectFormDialog from './components/ProjectFormDialog.vue'
import ProjectDetailDrawer from './components/ProjectDetailDrawer.vue'
import SpaceSettingsDialog from './components/SpaceSettingsDialog.vue' // Corrected path
import WorkflowConfigDialog from '@/views/WorkflowMgt/components/WorkflowConfigDialog.vue'
import AdvancedFilterDrawer from '@/components/common/AdvancedFilterDrawer.vue'
import FieldSettingsDialog from '@/components/common/FieldSettingsDialog.vue'
import CommonPagination from '@/components/CommonPagination.vue'
import { exportData } from '@/utils/export'
import { getMySpaces, deleteSpace, removeSpaceMember } from '@/api/ProjectMgt/ProjectSpace'
import { checkPermission } from '@/utils/permission'
import { getWorkflowList, deleteWorkflow, getWorkflowFullData } from '@/api/WorkflowMgt/workflowApi'
import { VueFlow } from '@vue-flow/core'
import StartEndNode from '@/views/WorkflowMgt/components/StartEndNode.vue'
import NormalNode from '@/views/WorkflowMgt/components/NormalNode.vue'
import BranchGroupNode from '@/views/WorkflowMgt/components/BranchGroupNode.vue'
import BranchNode from '@/views/WorkflowMgt/components/BranchNode.vue'
import { loadNodesFromTemplate, loadEdgesFromTemplate } from '@/composables/useWorkflowEditor'
import {
  Filter, Sort, View as ViewIcon, Refresh, Search, Plus, List, Grid, 
  Setting, Edit, View, Delete, DataBoard, User, Monitor, Operation, 
  Clock, CirclePlus, Download, ArrowDown, Check, CaretBottom, SwitchButton, Loading
} from '@element-plus/icons-vue'
import { 
  PROJECT_TYPES, 
  PROJECT_TYPE_TAGS, 
  PROJECT_TYPE_CLASSES, 
  PROJECT_TYPE_ICONS,
  PROJECT_STATUS,
  PROJECT_STATUS_TAGS,
  PRIORITY_MAP
} from '@/utils/constants'

import { useRouter } from 'vue-router'

const store = useProjectMgtViewStore()
const userStore = useUserStore()
const router = useRouter()
const { loading } = toRefs(store)
const activeMenu = ref('overview') // Added
const currentView = ref('overview') // Added
const viewMode = ref('list') // Added
const detailDrawerVisible = ref(false) // Added
const currentDetail = ref({}) // Added
const projectFormRef = ref(null) // Added
const projectDetailRef = ref(null)
const spaceSettingsRef = ref(null) // Added
const workflowConfigRef = ref(null)
const currentWorkflowProjectId = ref(null)
const projectWorkflowVisible = ref(false)
const projectWorkflows = ref([])
const loadingProjectWorkflows = ref(false)
const projectList = shallowRef([])
const total = ref(0)
const userList = ref([])
const spaceList = ref([]) // Added
const fieldSettingsVisible = ref(false)

const projectFieldLabels = {
  title: '项目名称',
  project_type: '类型',
  status: '状态',
  priority: '优先级',
  period: '周期',
  owner_name: '负责人',
  create_by: '创建人',
  create_time: '创建时间',
  update_by: '更新人',
  update_time: '更新时间',
  delayed_req_count: '延期需求数',
  project_code: '项目编号'
}

const projectFieldCategories = [
  {
    name: '基础字段',
    items: [
      { key: 'title', label: '项目名称', disabled: true },
      { key: 'project_type', label: '类型' },
      { key: 'status', label: '状态' },
      { key: 'priority', label: '优先级' },
      { key: 'project_code', label: '项目编号' },
      { key: 'delayed_req_count', label: '延期需求数' }
    ]
  },
  {
    name: '人员与时间',
    items: [
      { key: 'period', label: '周期' },
      { key: 'owner_name', label: '负责人' },
      { key: 'create_by', label: '创建人' },
      { key: 'create_time', label: '创建时间' },
      { key: 'update_by', label: '更新人' },
      { key: 'update_time', label: '更新时间' }
    ]
  }
]

const defaultProjectFields = ['title', 'project_type', 'status', 'priority', 'period', 'owner_name']
const activeProjectFields = ref([])

const buildProjectStorageKey = () => {
  const base = 'FIELD_SETTINGS:project_list'
  try {
    const u = JSON.parse(localStorage.getItem('user') || '{}')
    const uid = u?.username || u?.name || 'anonymous'
    return `${base}:${uid}`
  } catch (e) {
    return `${base}:anonymous`
  }
}

const loadProjectFields = () => {
  const key = buildProjectStorageKey()
  const saved = localStorage.getItem(key)
  if (saved) {
    try {
      const arr = JSON.parse(saved)
      activeProjectFields.value = Array.isArray(arr) ? arr : defaultProjectFields
      return
    } catch (e) {}
  }
  activeProjectFields.value = defaultProjectFields
}

const openFieldSettings = () => {
  fieldSettingsVisible.value = true
}

const onFieldSettingsSave = (arr) => {
  activeProjectFields.value = [...arr]
}

const getProjectFieldLabel = (k) => projectFieldLabels[k] || k

const savedSpaceId = localStorage.getItem('last_selected_space_id')
const parsedSavedSpaceId = savedSpaceId ? parseInt(savedSpaceId) : null

const currentSpaceId = ref(parsedSavedSpaceId) // Added

const queryParams = reactive({
  page: 1,
  page_size: 10,
  project_name: '',
  status: '',
  project_type: '',
  owner_id: '',
  created_by: '',
  start_date: '',
  end_date: '',
  space_id: parsedSavedSpaceId, // Added
  has_delay: null // Added for KPI click filter
})

const projectCounts = reactive({
  total: 0,
  my: 0,
  development: 0,
  optimization: 0,
  temp: 0
})

const fetchProjectCounts = async () => {
  try {
    const res = await getProjectCounts({ space_id: currentSpaceId.value }) // Updated
    if (res && res.code === 200) {
      projectCounts.total = res.data.total
      projectCounts.my = res.data.my
      projectCounts.development = res.data.development
      projectCounts.optimization = res.data.optimization
      projectCounts.temp = res.data.temp
    }
  } catch (error) {
    console.error('获取项目统计失败', error)
  }
}

const getList = async () => {
  try {
    // 合并列表筛选栏参数和高级筛选参数
    const mergedParams = { ...queryParams, ...advancedFilterParams.value }
    const res = await store.fetchData(mergedParams)
    if (res && res.rows) {
        projectList.value = res.rows
        total.value = res.total
    }
  } catch (error) {
    console.error(error)
  }
}

const handleSuccess = () => {
  getList()
  fetchProjectCounts()
}

const handleKpiClickFromDashboard = ({ type, filter }) => {
  if (type === 'project') {
    // Switch to All Projects
    activeMenu.value = 'all'
    currentView.value = 'list'
    
    // Apply filters
    resetQuery(false) // Reset without triggering fetch
    if (filter.status) queryParams.status = filter.status
    if (filter.has_delay) queryParams.has_delay = filter.has_delay
    
    handleQuery()
  }
}

// Filter Drawer
const filterDrawerVisible = ref(false)
const filterFields = computed(() => [
  { label: '项目类型', key: 'project_type', type: 'select', options: Object.entries(PROJECT_TYPES).map(([k, v]) => ({ label: v, value: k })) },
  { label: '项目状态', key: 'status', type: 'select', options: Object.entries(PROJECT_STATUS).map(([k, v]) => ({ label: v, value: k })) },
  { label: '负责人', key: 'owner_id', type: 'select', options: userList.value.map(u => ({ label: u.nickname || u.username, value: u.user_id })) },
  { label: '时间范围', key: 'timeRange', type: 'daterange' }
])

// 高级筛选参数（独立于列表筛选栏，不映射到 UI 上）
const advancedFilterParams = ref({})

const openFilterDrawer = () => {
  filterDrawerVisible.value = true
}

const handleFilterSearch = (filters) => {
  // 高级筛选不填充列表筛选栏，使用独立参数存储
  resetQuery(false)
  const advFilters = {}
  if (filters.timeRange && Array.isArray(filters.timeRange) && filters.timeRange.length === 2) {
    advFilters.start_date = filters.timeRange[0]
    advFilters.end_date = filters.timeRange[1]
  }
  Object.keys(filters).forEach(key => {
    if (key === 'timeRange') return
    const val = filters[key]
    if (Array.isArray(val) && val.length > 0) {
      advFilters[key] = val.join(',')
    } else if (val !== null && val !== undefined && val !== '') {
      advFilters[key] = val
    }
  })
  advancedFilterParams.value = advFilters
  handleQuery()
}

const handleFilterReset = () => {
  advancedFilterParams.value = {}
  resetQuery()
}

const handleExport = () => {
  exportData('/api/project/list', queryParams, '项目列表.xlsx')
}

const handleMenuSelect = (index) => {
  activeMenu.value = index
  
  // Logic to switch view or filter
  if (index === 'overview') {
    currentView.value = 'overview'
    return
  }
  
  currentView.value = 'list'
  
  // Clear previous filters without triggering query immediately
  resetQuery(false)
  
  if (index === 'my') {
    const username = userStore.userInfo?.username
    if (username) {
        queryParams.created_by = username
    }
    handleQuery()
  } else if (index.startsWith('type-')) {
    const type = index.replace('type-', '')
    queryParams.project_type = type
    handleQuery()
  } else if (index === 'all') {
    handleQuery()
  }
}

const handleSelectionChange = (val) => {
  // selection logic
}

const getUsers = async () => {
  try {
    const res = await getUserList({ page: 1, page_size: 100 })
    if (res && res.data && res.data.list) {
      userList.value = res.data.list
    } else if (res && res.rows) {
      userList.value = res.rows
    } else if (res && res.list) {
      userList.value = res.list
    }
  } catch (error) {
    console.error('获取用户列表失败', error)
  }
}

const fetchSpaces = async () => {
    try {
        const res = await getMySpaces()
        if (res.code === 200) {
            spaceList.value = res.data
            const oldSpaceId = currentSpaceId.value
            
            if (spaceList.value.length > 0) {
                // 优先读取本地存储的最后选择的空间
                const savedSpaceId = localStorage.getItem('last_selected_space_id')
                const parsedSavedSpaceId = savedSpaceId ? parseInt(savedSpaceId) : null
                
                // 检查保存的空间是否在当前列表中
                const isValidSavedSpace = parsedSavedSpaceId && spaceList.value.some(s => s.id === parsedSavedSpaceId)
                
                if (isValidSavedSpace) {
                    currentSpaceId.value = parsedSavedSpaceId
                    queryParams.space_id = parsedSavedSpaceId
                    // 更新名字到 local storage 防止过时
                    const space = spaceList.value.find(s => s.id === parsedSavedSpaceId)
                    if (space) {
                        localStorage.setItem('last_selected_space_name', space.name)
                    }
                } else if (!currentSpaceId.value || !spaceList.value.find(s => s.id === currentSpaceId.value)) {
                    // 如果当前没有选中空间，或者选中的空间不在列表中，则默认选中第一个
                    currentSpaceId.value = spaceList.value[0].id
                    queryParams.space_id = currentSpaceId.value
                    localStorage.setItem('last_selected_space_id', currentSpaceId.value)
                    localStorage.setItem('last_selected_space_name', spaceList.value[0].name)
                }
            } else {
                currentSpaceId.value = null
                queryParams.space_id = null
            }
            
            // 如果由于删除或退出导致空间变更，刷新列表和统计
            if (oldSpaceId !== null && oldSpaceId !== currentSpaceId.value) {
                handleQuery()
                fetchProjectCounts()
            }
        }
    } catch (error) {
        console.error('Fetch spaces failed', error)
    }
}

const handleSpaceChange = (val) => {
    if (val === 'manage') {
        handleManageSpace()
        return
    }
    if (val === 'create') {
        handleCreateSpace()
        return
    }
    currentSpaceId.value = val
    queryParams.space_id = val
    // 记录用户选择的空间ID到本地存储
    localStorage.setItem('last_selected_space_id', val)
    const space = spaceList.value.find(s => s.id === val)
    if (space) {
        localStorage.setItem('last_selected_space_name', space.name)
    }
    handleQuery()
    fetchProjectCounts()
}

const handleCreateSpace = () => {
    // 使用公共 checkPermission 工具校验 project:space:add 权限
    if (!checkPermission(['project:space:add'])) {
        ElMessage.warning('暂无创建空间的权限，请联系管理员分配')
        return
    }
    spaceSettingsRef.value?.open()
}

const handleManageSpace = () => {
    // 优先判断是否已选择空间
    if (!currentSpaceId.value) {
        ElMessage.warning('请先选择空间或者创建新的空间')
        return
    }
    // 使用公共 checkPermission 工具校验 project:space:list 权限
    if (!checkPermission(['project:space:list'])) {
        ElMessage.warning('暂无空间管理权限，请联系管理员分配')
        return
    }
    const space = spaceList.value.find(s => s.id === currentSpaceId.value)
    if (space) spaceSettingsRef.value?.open(space)
}

const currentSpaceName = computed(() => {
    const space = spaceList.value.find(s => s.id === currentSpaceId.value)
    if (space) return space.name
    return localStorage.getItem('last_selected_space_name') || ''
})

const handleSpaceAction = (space) => {
    if (space.is_owner) {
        ElMessageBox.confirm(`确定要删除空间 "${space.name}" 吗？此操作不可恢复！`, '删除确认', {
            confirmButtonText: '确定',
            cancelButtonText: '取消',
            type: 'warning'
        }).then(async () => {
            try {
                const res = await deleteSpace({ space_id: space.id })
                if (res.code === 200) {
                    ElMessage.success('删除成功')
                    await fetchSpaces()
                }
            } catch (e) {
                console.error('删除空间失败', e)
            }
        }).catch(() => {})
    } else {
        ElMessageBox.confirm(`确定要退出空间 "${space.name}" 吗？退出后将无法查看该空间数据！`, '退出确认', {
            confirmButtonText: '确定',
            cancelButtonText: '取消',
            type: 'warning'
        }).then(async () => {
            try {
                const res = await removeSpaceMember({ space_id: space.id, user_id: userStore.userInfo?.user_id })
                if (res.code === 200) {
                    ElMessage.success('退出成功')
                    await fetchSpaces()
                }
            } catch (e) {
                console.error('退出空间失败', e)
            }
        }).catch(() => {})
    }
}

onMounted(async () => {
  await fetchSpaces()
  await getUsers()
  getList()
  fetchProjectCounts()
  loadProjectFields()
})
const handleQuery = () => {
  // 列表筛选栏手动搜索时，清除高级筛选参数
  advancedFilterParams.value = {}
  queryParams.page = 1
  getList()
}

const getAvatarColor = (name) => {
  if (!name) return '#409EFF'
  const colors = ['#409EFF', '#67C23A', '#E6A23C', '#F56C6C', '#909399', '#303133']
  let hash = 0
  for (let i = 0; i < name.length; i++) {
    hash = name.charCodeAt(i) + ((hash << 5) - hash)
  }
  const index = Math.abs(hash) % colors.length
  return colors[index]
}

const resetQuery = (shouldFetch = true) => {
  queryParams.project_name = ''
  queryParams.status = ''
  queryParams.project_type = ''
  queryParams.owner_id = ''
  queryParams.created_by = ''
  queryParams.start_date = ''
  queryParams.end_date = ''
  queryParams.has_delay = null
  if (shouldFetch !== false) {
    handleQuery()
  }
}

const handleCurrentChange = (val) => {
  queryParams.page = val
  getList()
}

const handleCreate = () => {
  projectFormRef.value?.open()
}

const handleEdit = (row) => {
  projectFormRef.value?.open(row)
}

const handleView = (row) => {
  // 深拷贝数据
  currentDetail.value = JSON.parse(JSON.stringify(row))
  // 调用子组件暴露的重置方法（如果子组件还没完全挂载，可以用 nextTick）
  if (projectDetailRef.value && typeof projectDetailRef.value.resetState === 'function') {
      projectDetailRef.value.resetState()
  }
  detailDrawerVisible.value = true
}

// 前往配置工作流
const handleManageWorkflow = (row) => {
  currentWorkflowProjectId.value = row.id
  projectWorkflowVisible.value = true
}

const handleOpenWorkflowEditor = () => {
  if (workflowConfigRef.value) {
    workflowConfigRef.value.open()
  }
}

const loadProjectWorkflows = async () => {
  if (!currentWorkflowProjectId.value) return
  loadingProjectWorkflows.value = true
  try {
    const res = await getWorkflowList({ scope_type: 'project', project_id: currentWorkflowProjectId.value, page: 1, page_size: 100 })
    if (res.code === 200) {
      const data = res.data
      let list = []
      if (Array.isArray(data)) {
        list = data
      } else if (data && Array.isArray(data.list)) {
        list = data.list
      } else if (data && Array.isArray(data.items)) {
        list = data.items
      }
      // 附加悬停预览状态字段
      projectWorkflows.value = list.map(wf => ({
        ...wf,
        _hover: false,
        _previewNodes: null,
        _previewEdges: null,
        _loadingPreview: false
      }))
    } else {
      projectWorkflows.value = []
    }
  } catch (error) {
    console.error('加载项目工作流失败:', error)
    projectWorkflows.value = []
  } finally {
    loadingProjectWorkflows.value = false
  }
}

/**
 * 点击"重新配置"，以编辑模式打开工作流配置器
 * Args:
 *   wf (对象) : 工作流列表项
 */
const handleEditProjectWorkflow = (wf) => {
  if (workflowConfigRef.value) {
    workflowConfigRef.value.openEdit(wf.workflow_id, wf.workflow_name)
  }
}

/**
 * 项目工作流卡片悬停事件处理：懒加载工作流缩略图
 * Args:
 *   wf      (对象) : 工作流列表项
 *   isHover (bool) : 是否进入悬停状态
 */
const handleProjectWfCardHover = async (wf, isHover) => {
  wf._hover = isHover
  // 已加载过或不是进入悬停则跳过
  if (!isHover || wf._previewNodes !== null) return
  wf._loadingPreview = true
  try {
    const res = await getWorkflowFullData(wf.workflow_id)
    if (res.code === 200 && res.data) {
      const nodes = res.data.nodes || []
      const edges = res.data.edges || []
      wf._previewNodes = loadNodesFromTemplate(nodes)
      // 将后端 source_node_id/target_node_id 映射为 node_key 再转换连线
      const nodeIdToKey = {}
      nodes.forEach(n => { nodeIdToKey[n.node_id] = n.node_key })
      const edgesWithKey = edges.map(e => ({
        ...e,
        source_node_key: nodeIdToKey[e.source_node_id] || '',
        target_node_key: nodeIdToKey[e.target_node_id] || ''
      }))
      wf._previewEdges = loadEdgesFromTemplate(edgesWithKey, nodes)
    } else {
      wf._previewNodes = []
      wf._previewEdges = []
    }
  } catch (e) {
    console.error('加载工作流预览失败', e)
    wf._previewNodes = []
    wf._previewEdges = []
  } finally {
    wf._loadingPreview = false
  }
}

const handleDeleteProjectWorkflow = async (workflow) => {
  try {
    await ElMessageBox.confirm(`确定要删除工作流 [${workflow.workflow_name}] 吗？`, '提示', { type: 'warning' })
    const res = await deleteWorkflow(workflow.workflow_id)
    if (res.code === 200) {
      ElMessage.success('删除成功')
      loadProjectWorkflows()
    }
  } catch (err) {
    if (err !== 'cancel') {
      console.error(err)
      ElMessage.error('删除失败')
    }
  }
}

const onWorkflowConfigSuccess = () => {
  loadProjectWorkflows()
}

/**
 * 项目工作流缩略图画布就绪，自动适应显示区域
 * Args:
 *   instance : Vue Flow 实例
 */
const handleProjMiniFlowReady = (instance) => {
  if (!instance) return
  setTimeout(() => {
    try {
      if (instance.viewport) instance.fitView({ padding: 0.1 })
    } catch (err) {
      console.warn('项目工作流 MiniFlow fitView 失败:', err)
    }
  }, 200)
}

const handleDelete = (row) => {
  ElMessageBox.confirm('确认删除该项目吗?', '提示', {
    confirmButtonText: '确定',
    cancelButtonText: '取消',
    type: 'warning'
  }).then(() => {
    ElMessage.info('删除功能开发中')
  }).catch(() => {})
}

const formatStatus = (status) => PROJECT_STATUS[status] || status
const getStatusTag = (status) => PROJECT_STATUS_TAGS[status] || 'info'
const getPriorityType = (priority) => {
  const map = { high: 'danger', medium: 'warning', low: 'success', High: 'danger', Medium: 'warning', Low: 'success', Normal: 'warning' }
  return map[priority] || 'info'
}
const formatProjectType = (type) => PROJECT_TYPES[type] || type
const getProjectTypeTag = (type) => PROJECT_TYPE_TAGS[type] || 'info'
const getProjectTypeClass = (type) => PROJECT_TYPE_CLASSES[type] || 'bg-blue-100 text-blue-600'
const getProjectTypeIcon = (type) => PROJECT_TYPE_ICONS[type] || 'fa fa-folder'



</script>

<style scoped>
@import '@/assets/css/common/layout.css';
@import '@/assets/css/ProjectMgt/ProjectMgtView.css';

.hover-action-icon {
  opacity: 0.6;
  transition: opacity 0.2s, transform 0.2s;
  cursor: pointer;
}
.hover-action-icon:hover {
  opacity: 1;
  transform: scale(1.1);
}

/* Sidebar Enhancements */
.sidebar {
    border-right: 1px solid #e4e7ed;
    display: flex;
    flex-direction: column;
}

.space-selector-wrapper {
    padding: 16px;
    background-color: #fff;
    border-bottom: 1px solid #ebeef5;
}

.space-selector-card {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-radius: 8px;
    background-color: #fff;
    cursor: pointer;
    transition: all 0.3s;
}

.space-selector-card:hover {
    border-color: #409eff;
    box-shadow: 0 2px 12px 0 rgba(0, 0, 0, 0.1);
}

.space-info {
    display: flex;
    align-items: center;
    overflow: hidden;
}

.space-avatar {
    flex-shrink: 0;
    margin-right: 10px;
    color: #fff;
    font-weight: bold;
    font-size: 16px;
}

.space-text {
    display: flex;
    flex-direction: column;
    overflow: hidden;
}

.space-name {
    font-weight: 600;
    font-size: 14px;
    color: #303133;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
}

.space-hint {
    font-size: 12px;
    color: #909399;
    margin-top: 2px;
}

.dropdown-icon {
    color: #909399;
    margin-left: 8px;
}

.sidebar-menu-wrapper {
    flex: 1;
    overflow-y: auto;
    padding: 16px 0;
}

.menu-group-title {
    padding: 0 16px;
    margin-bottom: 8px;
    font-size: 12px;
    color: #909399;
    font-weight: 600;
}

.el-menu-vertical {
    border-right: none !important;
    background-color: transparent;
}

:deep(.el-menu-vertical .el-menu-item) {
    height: 48px;
    line-height: 48px;
    margin: 4px 12px;
    border-radius: 6px;
    color: #606266;
}

:deep(.el-menu-vertical .el-menu-item.is-active) {
    background-color: #e6f7ff;
    color: #409eff;
    font-weight: 600;
}

:deep(.el-menu-vertical .el-menu-item:hover) {
    background-color: #f0f2f5;
}

.badge {
    margin-left: auto;
    background-color: #f0f2f5;
    padding: 2px 8px;
    border-radius: 10px;
    font-size: 12px;
    color: #909399;
}

:deep(.el-menu-item.is-active .badge) {
    background-color: #fff;
    color: #409eff;
}

.quick-actions {
    padding: 0 12px;
}

.quick-action-btn {
    display: flex;
    justify-content: flex-start;
    width: 100%;
    padding: 8px 12px;
    margin-left: 0 !important;
    color: #606266;
}

.quick-action-btn:hover {
    background-color: #f0f2f5;
    color: #303133;
    border-radius: 6px;
}

/* ===== 项目级工作流卡片样式 ===== */
.proj-wf-card-list {
  min-height: 120px;
}

.wf-card {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  cursor: default;
  overflow: hidden;
  background: #fff;
  transition: all 0.3s ease;
  display: flex;
  flex-direction: column;
}

.wf-card:hover {
  border-color: #409eff;
  box-shadow: 0 4px 12px rgba(64, 158, 255, 0.12);
}

/* 上半区：鼠标悬停触发缩略图 */
.wf-card-preview-zone {
  height: 120px;
  position: relative;
  overflow: hidden;
  flex-shrink: 0;
}

.wf-card-info {
  padding: 14px 16px 10px;
  height: 100%;
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
}

.wf-card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.wf-card-name {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  max-width: 160px;
}

.wf-card-meta {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 8px;
}

.wf-card-count {
  font-size: 12px;
  color: #909399;
}

.wf-card-time {
  font-size: 12px;
  color: #c0c4cc;
  flex: 1;
}

/* 下半区：操作按钮，始终可见，不受悬停影响 */
.wf-card-actions {
  display: flex;
  gap: 4px;
  padding: 6px 16px 8px;
  border-top: 1px solid #f0f0f0;
  background: #fff;
  flex-shrink: 0;
}

/* 悬停缩略图区域 */
.wf-card-thumbnail {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background: #f8f9fa;
  animation: wfFadeIn 0.3s ease;
}

.wf-card-loading {
  width: 100%;
  height: 100%;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 8px;
  color: #909399;
  font-size: 13px;
}

.wf-mini-flow {
  width: 100%;
  height: 100%;
}

.wf-mini-flow :deep(.vue-flow__node) {
  transform: scale(0.6);
  transform-origin: center center;
}

@keyframes wfFadeIn {
  from { opacity: 0; }
  to   { opacity: 1; }
}
</style>
