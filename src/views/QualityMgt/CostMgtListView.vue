<template>
  <div class="cost-mgt-list-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏：5个聚合维度 -->
      <el-aside
        width="220px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>数据视图</span>
        </div>
        <el-menu
          :default-active="activeMenu"
          class="el-menu-vertical"
          :border="false"
          @select="handleMenuSelect"
        >
          <!-- 工时总览：合并原「空间总览」+「项目总览」，通过项目下拉切换层级 -->
          <el-menu-item index="space_overview">
            <el-icon><DataLine /></el-icon>
            <span>工时总览</span>
          </el-menu-item>
          <!-- 需求与工期：合并原「需求层级」+「工期偏差」，Tab切换两视角 -->
          <el-menu-item index="requirement_effort">
            <el-icon><Tickets /></el-icon>
            <span>需求与工期</span>
          </el-menu-item>
          <!-- 版本分析：保留原「版本维度」，增加完成率和汇总卡片 -->
          <el-menu-item index="release_effort">
            <el-icon><Collection /></el-icon>
            <span>版本分析</span>
          </el-menu-item>
          <!-- 成员与分工：合并原「成员维度」+「工作类型」，Tab切换 -->
          <el-menu-item index="member_worktype">
            <el-icon><User /></el-icon>
            <span>成员与分工</span>
          </el-menu-item>
          <!-- 质量专项：合并原「缺陷专项」+「测试专项」，共享质量指标卡+Tab切换 -->
          <el-menu-item index="quality_effort">
            <el-icon><CircleCheck /></el-icon>
            <span>质量专项</span>
          </el-menu-item>
        </el-menu>

        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            text
            class="quick-action-btn"
            @click="handleExport"
          >
            <el-icon class="mr-2 text-success">
              <Download />
            </el-icon>
            导出报告
          </el-button>
        </div>
      </el-aside>

      <!-- 右侧主内容 -->
      <el-main class="right-content">
        <div class="unified-content">
          <div class="header-top">
            <div class="header-left">
              <span class="total-count">{{ menuTitleMap[activeMenu] }}</span>
            </div>
            <div class="header-right">
              <div class="icon-actions">
                <el-button
                  circle
                  text
                  @click="fetchData"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
              </div>
            </div>
          </div>

          <!-- 筛选区域：全局项目选择和时间范围 -->
          <div class="filter-bar-unified">
            <el-row :gutter="12">
              <el-col :span="6">
                <div class="filter-item">
                  <span class="label">所属项目</span>
                  <el-select 
                    v-model="filters.project_id" 
                    placeholder="全部项目 / 空间汇总" 
                    clearable 
                    style="width: 100%;" 
                    @change="handleProjectChange"
                  >
                    <el-option
                      v-for="item in projectOptions"
                      :key="item.project_id"
                      :label="item.project_name"
                      :value="item.project_id"
                    />
                  </el-select>
                </div>
              </el-col>
              <el-col :span="8">
                <div class="filter-item">
                  <span class="label">时间范围</span>
                  <el-date-picker
                    v-model="filters.dateRange"
                    type="daterange"
                    range-separator="-"
                    start-placeholder="开始日期"
                    end-placeholder="结束日期"
                    value-format="YYYY-MM-DD"
                    style="width: 100%"
                    clearable
                    @change="fetchData"
                  />
                </div>
              </el-col>
            </el-row>
          </div>

          <!-- 数据内容区域 -->
          <div
            class="data-content"
            style="margin-top: 16px;"
          >
            <!-- ===== 视图一：工时总览（空间总览 + 项目总览合并） ===== -->
            <div v-if="activeMenu === 'space_overview'">
              <!-- 空间级/项目级抬头与返回按钮 -->
              <div class="view-header">
                <h3 class="view-title">
                  {{ filters.project_id ? (projectOptions.find(p=>p.project_id === filters.project_id)?.project_name || '项目详情') + ' - 成本总览' : '全空间汇总' }}
                </h3>
                <el-button
                  v-if="filters.project_id"
                  type="primary"
                  plain
                  size="small"
                  @click="handleBackToSpace"
                >
                  返回空间总览
                </el-button>
              </div>

              <!-- 汇总指标卡片（空间级 / 项目级自动切换） -->
              <el-row
                :gutter="20"
                style="margin-bottom: 20px;"
              >
                <el-col :span="6">
                  <el-card shadow="hover">
                    <div class="card-title">
                      总工时（小时）
                    </div>
                    <div class="card-value">
                      {{ currentSummary.total_hours }}
                    </div>
                    <div class="card-sub">
                      {{ filters.project_id ? '项目累计' : '全空间累计' }}
                    </div>
                  </el-card>
                </el-col>
                <el-col :span="6">
                  <el-card shadow="hover">
                    <div class="card-title">
                      总人天
                    </div>
                    <div class="card-value">
                      {{ currentSummary.total_man_days }}
                    </div>
                  </el-card>
                </el-col>
                <el-col :span="6">
                  <el-card shadow="hover">
                    <div class="card-title">
                      参与人数
                    </div>
                    <div class="card-value">
                      {{ currentSummary.participant_count }}
                    </div>
                  </el-card>
                </el-col>
                <el-col :span="6">
                  <el-card shadow="hover">
                    <div class="card-title">
                      缺陷修复工时占比
                    </div>
                    <div
                      class="card-value"
                      :class="{'text-danger': currentSummary.defect_effort_ratio > 30}"
                    >
                      {{ currentSummary.defect_effort_ratio }}%
                      <el-tag
                        v-if="currentSummary.defect_effort_ratio > 30"
                        type="danger"
                        size="small"
                        style="margin-left:6px;"
                      >
                        偏高
                      </el-tag>
                    </div>
                    <div class="card-sub">
                      建议控制在30%以内
                    </div>
                  </el-card>
                </el-col>
              </el-row>

              <!-- 未选项目时：各项目工时对比（可点击行下钻到项目详情） -->
              <template v-if="!filters.project_id">
                <div class="section-title">
                  各项目工时分布
                </div>
                <el-table
                  :data="spaceData.projects"
                  style="width: 100%"
                  :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
                >
                  <el-table-column
                    prop="project_name"
                    label="项目名称"
                  />
                  <el-table-column
                    prop="total_hours"
                    label="总工时（小时）"
                    sortable
                  />
                  <el-table-column
                    prop="man_days"
                    label="总人天"
                    sortable
                  />
                  <el-table-column
                    prop="participant_count"
                    label="参与人数"
                  />
                  <el-table-column
                    prop="defect_effort_ratio"
                    label="缺陷工时占比"
                    min-width="160"
                  >
                    <template #default="{ row }">
                      <el-progress
                        :percentage="row.defect_effort_ratio"
                        :status="row.defect_effort_ratio > 30 ? 'exception' : 'success'"
                        :stroke-width="8"
                      />
                    </template>
                  </el-table-column>
                  <el-table-column
                    label="操作"
                    width="90"
                  >
                    <template #default="{ row }">
                      <el-button
                        type="primary"
                        text
                        size="small"
                        @click="drillDownProject(row)"
                      >
                        查看详情
                      </el-button>
                    </template>
                  </el-table-column>
                </el-table>
              </template>

              <!-- 已选项目时：成员Top5排行 + 工作类型分布（两列布局，信息密度更高） -->
              <template v-else>
                <el-row
                  :gutter="24"
                  style="margin-top: 8px;"
                >
                  <!-- 左侧：成员工时Top5 -->
                  <el-col :span="14">
                    <div class="section-title">
                      成员工时排行 Top 5
                    </div>
                    <el-table
                      :data="projectData.top5_members"
                      :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
                    >
                      <el-table-column
                        type="index"
                        label="排名"
                        width="55"
                      />
                      <el-table-column
                        prop="nickname"
                        label="成员"
                        width="80"
                      />
                      <el-table-column
                        prop="role"
                        label="角色"
                        width="70"
                      />
                      <el-table-column
                        prop="total_hours"
                        label="工时（小时）"
                        sortable
                      />
                      <el-table-column
                        prop="man_days"
                        label="人天"
                        width="70"
                      />
                      <el-table-column
                        label="占比"
                        min-width="120"
                      >
                        <template #default="{ row }">
                          <el-progress
                            :percentage="row.ratio || 0"
                            :stroke-width="7"
                          />
                        </template>
                      </el-table-column>
                    </el-table>
                  </el-col>
                  <!-- 右侧：工作类型分布条形图 -->
                  <el-col :span="10">
                    <div class="section-title">
                      工作类型分布
                    </div>
                    <div class="work-type-list">
                      <div
                        v-for="item in workTypeData"
                        :key="item.label"
                        class="work-type-row"
                      >
                        <div class="work-type-label">
                          <span
                            class="dot"
                            :style="{background: item.color}"
                          />
                          <span>{{ item.label }}</span>
                        </div>
                        <div class="work-type-progress">
                          <el-progress
                            :percentage="item.percentage"
                            :color="item.color"
                            :stroke-width="10"
                            :show-text="false"
                          />
                        </div>
                        <div class="work-type-val">
                          {{ item.hours }}h &nbsp;<span class="text-muted">{{ item.percentage }}%</span>
                        </div>
                      </div>
                    </div>
                  </el-col>
                </el-row>
              </template>
            </div>

            <!-- ===== 视图二：需求与工期（需求层级 + 工期偏差合并） ===== -->
            <!-- Tab1：树形层级工时概览（含延期快速筛选） -->
            <!-- Tab2：工期偏差明细（含对象类型切换和统计卡片） -->
            <div v-else-if="activeMenu === 'requirement_effort'">
              <div
                v-if="!filters.project_id"
                class="empty-state-wrapper"
              >
                <el-empty description="当前维度需要选择一个具体项目后查看" />
              </div>
              <template v-else>
                <el-tabs
                  v-model="requirementTab"
                  type="border-card"
                >
                  <!-- Tab1：需求树形层级工时 -->
                  <el-tab-pane
                    label="需求层级工时"
                    name="tree"
                  >
                    <div style="margin-bottom: 12px; display: flex; align-items: center; gap: 12px;">
                      <span style="color: #606266; font-size: 13px;">快速筛选：</span>
                      <el-checkbox v-model="showOnlyDelayed">
                        仅查看延期项
                      </el-checkbox>
                    </div>
                    <el-table
                      :data="filteredRequirementTreeData"
                      row-key="id"
                      :tree-props="{children: 'children', hasChildren: 'hasChildren'}"
                      :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
                    >
                      <el-table-column
                        prop="title"
                        label="标题"
                        width="550"
                      />
                      <el-table-column
                        prop="type"
                        label="类型"
                      >
                        <template #default="{ row }">
                          <el-tag
                            size="small"
                            :type="getTypeTagType(row.type)"
                          >
                            {{ getTypeName(row.type) }}
                          </el-tag>
                        </template>
                      </el-table-column>
                      <el-table-column
                        prop="status"
                        label="状态"
                      />
                      <el-table-column
                        prop="developer"
                        label="开发"
                      />
                      <el-table-column
                        prop="tester"
                        label="测试"
                      />
                      <el-table-column
                        prop="plan_days"
                        label="计划工期（天）"
                        width="130"
                      />
                      <el-table-column
                        prop="actual_days"
                        label="实际工期（天）"
                        width="130"
                      />
                      <el-table-column
                        prop="delay_days"
                        label="偏差（天）"
                      >
                        <template #default="{ row }">
                          <span
                            v-if="row.delay_days !== undefined"
                            :class="row.delay_days > 0 ? 'text-danger' : (row.delay_days < 0 ? 'text-success' : '')"
                          >
                            {{ row.delay_days > 0 ? '+' : '' }}{{ row.delay_days }}
                          </span>
                        </template>
                      </el-table-column>
                      <el-table-column
                        prop="total_hours"
                        label="总工时（小时）"
                        width="130"
                      />
                    </el-table>
                  </el-tab-pane>

                  <!-- Tab2：工期偏差明细（原独立维度，合并至此） -->
                  <el-tab-pane
                    label="工期偏差明细"
                    name="deviation"
                  >
                    <div style="display: flex; align-items: center; gap: 16px; margin-bottom: 16px; flex-wrap: wrap;">
                      <el-radio-group
                        v-model="deviationObjType"
                        @change="fetchData"
                      >
                        <el-radio-button value="requirement">
                          父需求
                        </el-radio-button>
                        <el-radio-button value="sub_requirement">
                          子需求
                        </el-radio-button>
                        <el-radio-button value="task">
                          子任务
                        </el-radio-button>
                      </el-radio-group>
                      <el-radio-group v-model="deviationStatusFilter">
                        <el-radio-button value="all">
                          全部
                        </el-radio-button>
                        <el-radio-button value="delayed">
                          仅延期
                        </el-radio-button>
                        <el-radio-button value="ahead">
                          仅提前
                        </el-radio-button>
                      </el-radio-group>
                    </div>
                    <!-- 工期偏差汇总卡片 -->
                    <el-row
                      :gutter="16"
                      style="margin-bottom: 16px;"
                    >
                      <el-col :span="6">
                        <el-card
                          shadow="never"
                          class="mini-card"
                        >
                          <div class="card-title">
                            延期项数
                          </div>
                          <div class="card-value text-danger">
                            {{ deviationData.delayed_count || 0 }}
                          </div>
                        </el-card>
                      </el-col>
                      <el-col :span="6">
                        <el-card
                          shadow="never"
                          class="mini-card"
                        >
                          <div class="card-title">
                            按时完成
                          </div>
                          <div class="card-value">
                            {{ deviationData.ontime_count || 0 }}
                          </div>
                        </el-card>
                      </el-col>
                      <el-col :span="6">
                        <el-card
                          shadow="never"
                          class="mini-card"
                        >
                          <div class="card-title">
                            提前完成
                          </div>
                          <div class="card-value text-success">
                            {{ deviationData.ahead_count || 0 }}
                          </div>
                        </el-card>
                      </el-col>
                      <el-col :span="6">
                        <el-card
                          shadow="never"
                          class="mini-card"
                        >
                          <div class="card-title">
                            平均偏差（天）
                          </div>
                          <div
                            class="card-value"
                            :class="(deviationData.avg_delay || 0) > 0 ? 'text-danger' : 'text-success'"
                          >
                            {{ deviationData.avg_delay || 0 }}
                          </div>
                        </el-card>
                      </el-col>
                    </el-row>
                    <el-table
                      :data="filteredDeviationItems"
                      :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
                    >
                      <el-table-column
                        prop="title"
                        label="标题"
                        width="550"
                      />
                      <el-table-column
                        prop="assignee"
                        label="负责人"
                      />
                      <el-table-column
                        prop="plan_start"
                        label="计划开始"
                      />
                      <el-table-column
                        prop="plan_end"
                        label="计划结束"
                      />
                      <el-table-column
                        prop="actual_end"
                        label="实际完成"
                      />
                      <el-table-column
                        prop="plan_days"
                        label="计划工期（天）"
                      />
                      <el-table-column
                        prop="actual_days"
                        label="实际工期（天）"
                      />
                      <el-table-column
                        prop="delay_days"
                        label="偏差（天）"
                      >
                        <template #default="{ row }">
                          <span :class="row.delay_days > 0 ? 'text-danger' : (row.delay_days < 0 ? 'text-success' : '')">
                            {{ row.delay_days > 0 ? '+' : '' }}{{ row.delay_days }}
                          </span>
                        </template>
                      </el-table-column>
                      <el-table-column
                        prop="status"
                        label="状态"
                        width="100"
                      >
                        <template #default="{ row }">
                          <el-tag
                            :type="row.delay_days > 3 ? 'danger' : (row.delay_days < 0 ? 'success' : 'info')"
                            size="small"
                          >
                            {{ row.status }}
                          </el-tag>
                        </template>
                      </el-table-column>
                    </el-table>
                  </el-tab-pane>
                </el-tabs>
              </template>
            </div>

            <!-- ===== 视图三：版本分析（增加汇总卡片 + 完成率进度条） ===== -->
            <div v-else-if="activeMenu === 'release_effort'">
              <div
                v-if="!filters.project_id"
                class="empty-state-wrapper"
              >
                <el-empty description="当前维度需要选择一个具体项目后查看" />
              </div>
              <template v-else>
                <!-- 版本汇总卡片 -->
                <el-row
                  :gutter="16"
                  style="margin-bottom: 20px;"
                >
                  <el-col :span="6">
                    <el-card
                      shadow="never"
                      class="mini-card"
                    >
                      <div class="card-title">
                        版本总数
                      </div>
                      <div class="card-value">
                        {{ releaseEffortData.length }}
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card
                      shadow="never"
                      class="mini-card"
                    >
                      <div class="card-title">
                        延期版本数
                      </div>
                      <div class="card-value text-danger">
                        {{ releaseEffortData.filter(r => r.delay_days > 0).length }}
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card
                      shadow="never"
                      class="mini-card"
                    >
                      <div class="card-title">
                        版本累计工时（小时）
                      </div>
                      <div class="card-value">
                        {{ releaseEffortData.reduce((s, r) => s + (r.total_hours || 0), 0) }}
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card
                      shadow="never"
                      class="mini-card"
                    >
                      <div class="card-title">
                        已上线版本
                      </div>
                      <div class="card-value text-success">
                        {{ releaseEffortData.filter(r => r.status === '已上线').length }}
                      </div>
                    </el-card>
                  </el-col>
                </el-row>
                <!-- 版本明细表格 -->
                <el-table
                  :data="releaseEffortData"
                  :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
                >
                  <el-table-column
                    prop="release_no"
                    label="版本号"
                    width="110"
                  />
                  <el-table-column
                    prop="status"
                    label="状态"
                    width="90"
                  >
                    <template #default="{ row }">
                      <el-tag
                        :type="getStatusTagType(row.status)"
                        size="small"
                      >
                        {{ row.status }}
                      </el-tag>
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="req_count"
                    label="关联需求数"
                    width="110"
                  />
                  <el-table-column
                    prop="completed_req"
                    label="已完成需求"
                    width="110"
                  />
                  <el-table-column
                    label="需求完成率"
                    min-width="140"
                  >
                    <template #default="{ row }">
                      <el-progress
                        :percentage="row.req_count > 0 ? Math.round(row.completed_req / row.req_count * 100) : 0"
                        :stroke-width="8"
                      />
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="plan_days"
                    label="计划工期（天）"
                    width="120"
                  />
                  <el-table-column
                    prop="actual_days"
                    label="实际工期（天）"
                    width="120"
                  />
                  <el-table-column
                    prop="delay_days"
                    label="偏差（天）"
                    width="100"
                  >
                    <template #default="{ row }">
                      <span :class="row.delay_days > 0 ? 'text-danger' : (row.delay_days < 0 ? 'text-success' : '')">
                        {{ row.delay_days > 0 ? '+' : '' }}{{ row.delay_days }}
                      </span>
                    </template>
                  </el-table-column>
                  <el-table-column
                    prop="total_hours"
                    label="总工时（小时）"
                    sortable
                  />
                </el-table>
              </template>
            </div>

            <!-- ===== 视图四：成员与分工（成员维度 + 工作类型合并，Tab切换） ===== -->
            <div v-else-if="activeMenu === 'member_worktype'">
              <div
                v-if="!filters.project_id"
                class="empty-state-wrapper"
              >
                <el-empty description="当前维度需要选择一个具体项目后查看" />
              </div>
              <template v-else>
                <el-tabs
                  v-model="memberTab"
                  type="border-card"
                >
                  <!-- Tab1：成员工时排行（增加角色、主要工作类型、占比进度条） -->
                  <el-tab-pane
                    label="成员工时排行"
                    name="member"
                  >
                    <el-table
                      :data="memberEffortData"
                      :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
                    >
                      <el-table-column
                        type="index"
                        label="排名"
                        width="55"
                      />
                      <el-table-column
                        prop="nickname"
                        label="成员"
                        width="90"
                      />
                      <el-table-column
                        prop="role"
                        label="角色"
                        width="80"
                      />
                      <el-table-column
                        prop="main_work_type"
                        label="主要工作类型"
                        width="130"
                      >
                        <template #default="{ row }">
                          <el-tag
                            size="small"
                            type="info"
                          >
                            {{ row.main_work_type || '开发' }}
                          </el-tag>
                        </template>
                      </el-table-column>
                      <el-table-column
                        prop="total_hours"
                        label="总工时（小时）"
                        sortable
                      />
                      <el-table-column
                        prop="man_days"
                        label="总人天"
                        width="90"
                      />
                      <el-table-column
                        label="工时占比"
                        min-width="140"
                      >
                        <template #default="{ row }">
                          <el-progress
                            :percentage="row.ratio || 0"
                            :stroke-width="8"
                          />
                        </template>
                      </el-table-column>
                    </el-table>
                  </el-tab-pane>

                  <!-- Tab2：工作类型分布（条形图 + 右侧占比汇总卡片+告警） -->
                  <el-tab-pane
                    label="工作类型分布"
                    name="worktype"
                  >
                    <el-row
                      :gutter="24"
                      style="margin-top: 8px;"
                    >
                      <!-- 左：条形进度图 -->
                      <el-col :span="15">
                        <div class="work-type-list">
                          <div
                            v-for="item in workTypeData"
                            :key="item.label"
                            class="work-type-row-full"
                          >
                            <div class="work-type-label-full">
                              <span
                                class="dot"
                                :style="{background: item.color}"
                              />
                              <span>{{ item.label }}</span>
                            </div>
                            <div class="work-type-progress-full">
                              <el-progress
                                :percentage="item.percentage"
                                :color="item.color"
                                :stroke-width="14"
                                :show-text="false"
                              />
                            </div>
                            <div class="work-type-stats">
                              <span class="work-type-hours">{{ item.hours }}h</span>
                              <span class="work-type-pct">{{ item.percentage }}%</span>
                            </div>
                          </div>
                        </div>
                      </el-col>
                      <!-- 右：占比摘要卡片 -->
                      <el-col :span="9">
                        <div class="work-type-summary-card">
                          <div
                            class="section-title"
                            style="margin-top: 0;"
                          >
                            占比摘要
                          </div>
                          <div
                            v-for="item in workTypeData"
                            :key="item.label + '_s'"
                            class="summary-row"
                          >
                            <span
                              class="dot"
                              :style="{background: item.color}"
                            />
                            <span class="summary-label">{{ item.label }}</span>
                            <span
                              class="summary-pct"
                              :class="item.label === '缺陷修复' && item.percentage > 30 ? 'text-danger' : ''"
                            >{{ item.percentage }}%</span>
                          </div>
                          <div
                            v-if="workTypeData.find(i => i.label === '缺陷修复' && i.percentage > 30)"
                            style="margin-top: 12px;"
                          >
                            <el-alert
                              type="warning"
                              :closable="false"
                              show-icon
                              title="缺陷修复工时占比偏高，建议关注团队代码质量"
                            />
                          </div>
                        </div>
                      </el-col>
                    </el-row>
                  </el-tab-pane>
                </el-tabs>
              </template>
            </div>

            <!-- ===== 视图五：质量专项（缺陷专项 + 测试专项合并） ===== -->
            <!-- 顶部共享质量综合指标卡（跨缺陷+测试两个维度），Tab切换详细分析 -->
            <div v-else-if="activeMenu === 'quality_effort'">
              <div
                v-if="!filters.project_id"
                class="empty-state-wrapper"
              >
                <el-empty description="请先在上方选择所属项目查看详细数据" />
              </div>
              <template v-else>
                <!-- 质量综合指标卡（跨缺陷+测试两个专项共享） -->
                <el-row
                  :gutter="20"
                  style="margin-bottom: 20px;"
                >
                  <el-col :span="6">
                    <el-card shadow="hover">
                      <div class="card-title">
                        总缺陷数
                      </div>
                      <div class="card-value text-danger">
                        {{ defectData.summary.total_defects || 0 }}
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card shadow="hover">
                      <div class="card-title">
                        缺陷修复工时（小时）
                      </div>
                      <div class="card-value">
                        {{ defectData.summary.total_repair_hours || 0 }}
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card shadow="hover">
                      <div class="card-title">
                        测试投入工时（小时）
                      </div>
                      <div class="card-value">
                        {{ testData.summary.total_test_hours || 0 }}
                      </div>
                    </el-card>
                  </el-col>
                  <el-col :span="6">
                    <el-card shadow="hover">
                      <div class="card-title">
                        用例综合通过率
                      </div>
                      <div class="card-value text-success">
                        {{ testData.summary.overall_pass_rate || '--' }}
                      </div>
                    </el-card>
                  </el-col>
                </el-row>

                <!-- Tab切换缺陷详析 / 测试详析 -->
                <el-tabs
                  v-model="qualityTab"
                  type="border-card"
                >
                  <!-- Tab1：缺陷工时专项 -->
                  <el-tab-pane
                    label="缺陷工时专项"
                    name="defect"
                  >
                    <el-row
                      :gutter="16"
                      style="margin-bottom: 14px;"
                    >
                      <el-col :span="6">
                        <el-card
                          shadow="never"
                          class="mini-card"
                        >
                          <div class="card-title">
                            平均修复时长（小时）
                          </div>
                          <div class="card-value">
                            {{ defectData.summary.avg_repair_hours || 0 }}
                          </div>
                        </el-card>
                      </el-col>
                      <el-col :span="6">
                        <el-card
                          shadow="never"
                          class="mini-card"
                        >
                          <div class="card-title">
                            高危缺陷数
                          </div>
                          <div class="card-value text-danger">
                            {{ defectData.summary.critical_defects || 0 }}
                          </div>
                        </el-card>
                      </el-col>
                    </el-row>
                    <div class="section-title">
                      按严重程度分布
                    </div>
                    <el-table
                      :data="defectData.by_severity"
                      :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
                    >
                      <el-table-column
                        prop="severity"
                        label="严重程度"
                      >
                        <template #default="{ row }">
                          <el-tag
                            :type="getSeverityTagType(row.severity)"
                            size="small"
                          >
                            {{ row.severity }}
                          </el-tag>
                        </template>
                      </el-table-column>
                      <el-table-column
                        prop="count"
                        label="缺陷数量"
                      />
                      <el-table-column
                        prop="hours"
                        label="修复工时（小时）"
                      />
                      <el-table-column
                        prop="avg_hours"
                        label="平均修复时长（小时）"
                      />
                      <el-table-column
                        label="风险提示"
                        width="100"
                      >
                        <template #default="{ row }">
                          <el-tag
                            v-if="row.severity === '严重' && row.count > 5"
                            type="danger"
                            size="small"
                          >
                            高风险
                          </el-tag>
                        </template>
                      </el-table-column>
                    </el-table>
                  </el-tab-pane>

                  <!-- Tab2：测试工时专项 -->
                  <el-tab-pane
                    label="测试工时专项"
                    name="test"
                  >
                    <el-row
                      :gutter="16"
                      style="margin-bottom: 14px;"
                    >
                      <el-col :span="6">
                        <el-card
                          shadow="never"
                          class="mini-card"
                        >
                          <div class="card-title">
                            测试计划数
                          </div>
                          <div class="card-value">
                            {{ testData.by_plan.length }}
                          </div>
                        </el-card>
                      </el-col>
                      <el-col :span="6">
                        <el-card
                          shadow="never"
                          class="mini-card"
                        >
                          <div class="card-title">
                            测试总人天
                          </div>
                          <div class="card-value">
                            {{ testData.summary.total_test_man_days || 0 }}
                          </div>
                        </el-card>
                      </el-col>
                    </el-row>
                    <div class="section-title">
                      测试计划列表
                    </div>
                    <el-table
                      :data="testData.by_plan"
                      :header-cell-style="{ background: '#f5f7fa', color: '#606266' }"
                    >
                      <el-table-column
                        prop="plan_name"
                        label="测试计划"
                        min-width="200"
                      />
                      <el-table-column
                        prop="hours"
                        label="测试工时（小时）"
                        sortable
                      />
                      <el-table-column
                        prop="man_days"
                        label="测试人天"
                      />
                      <el-table-column
                        label="用例通过率"
                        min-width="160"
                      >
                        <template #default="{ row }">
                          <el-progress
                            :percentage="parseInt(row.case_pass_rate) || 0"
                            :status="parseInt(row.case_pass_rate) >= 95 ? 'success' : ''"
                            :stroke-width="8"
                          />
                        </template>
                      </el-table-column>
                    </el-table>
                  </el-tab-pane>
                </el-tabs>
              </template>
            </div>
          </div>
        </div>
      </el-main>
    </el-container>
  </div>
</template>

<script setup>
import { ref, reactive, computed, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import {
  DataLine, Tickets, Collection, User, CircleCheck, Download, Refresh
} from '@element-plus/icons-vue'
import {
  getSpaceOverview,
  getProjectDashboard,
  getRequirementTreeEffort,
  getReleaseEffortList,
  getMemberEffortList,
  getDefectEffortAnalysis,
  getTestEffortAnalysis,
  getDurationAnalysis
} from '@/api/QualityMgt/costApi'
import { getProjectList } from '@/api/RequirementMgt/RequirementMgtView'

/**
 * 当前激活的左侧菜单键
 * space_overview    工时总览（原空间总览+项目总览合并）
 * requirement_effort 需求与工期（原需求层级+工期偏差合并）
 * release_effort     版本分析
 * member_worktype    成员与分工（原成员维度+工作类型合并）
 * quality_effort     质量专项（原缺陷专项+测试专项合并）
 */
const activeMenu = ref('space_overview')

/** 菜单对应标题映射 */
const menuTitleMap = {
  space_overview: '工时总览',
  requirement_effort: '需求与工期',
  release_effort: '版本分析',
  member_worktype: '成员与分工',
  quality_effort: '质量专项'
}

/** 各视图内部Tab状态 */
const requirementTab = ref('tree')
const memberTab = ref('member')
const qualityTab = ref('defect')

/** 全局筛选条件 */
const filters = reactive({
  project_id: '',
  dateRange: []
})

/** 工期偏差对象类型切换：父需求/子需求/子任务 */
const deviationObjType = ref('requirement')
/** 工期偏差状态筛选：全部/仅延期/仅提前 */
const deviationStatusFilter = ref('all')
/** 需求树仅显示延期项开关 */
const showOnlyDelayed = ref(false)

/** 项目下拉列表 */
const projectOptions = ref([])

/** 各维度加载状态 */
const loading = reactive({
  space: false,
  project: false,
  requirement: false,
  deviation: false,
  release: false,
  member: false,
  defect: false,
  test: false,
})

/** 空间总览数据 */
const spaceData = reactive({
  summary: { total_hours: 0, total_man_days: 0, participant_count: 0, defect_effort_ratio: 0 },
  projects: []
})

/** 项目详情数据（选中项目后展示） */
const projectData = reactive({
  summary: { total_hours: 0, total_man_days: 0, participant_count: 0, defect_effort_ratio: 0 },
  top5_members: []
})

/**
 * 当前汇总卡片数据——已选项目则取项目汇总，否则取空间汇总
 * 参数：无
 * 返回值：汇总对象 { total_hours, total_man_days, participant_count, defect_effort_ratio }
 */
const currentSummary = computed(() => {
  return filters.project_id ? projectData.summary : spaceData.summary
})

/** 需求层级树数据 */
const requirementTreeData = ref([])

/** 工期偏差数据 */
const deviationData = reactive({
  delayed_count: 0,
  ontime_count: 0,
  ahead_count: 0,
  avg_delay: 0,
  items: []
})

/** 版本工时数据 */
const releaseEffortData = ref([])

/** 成员工时数据 */
const memberEffortData = ref([])

/** 工作类型分布数据 */
const workTypeData = ref([])

/** 缺陷工时数据 */
const defectData = reactive({
  summary: { total_defects: 0, total_repair_hours: 0, avg_repair_hours: 0, critical_defects: 0 },
  by_severity: []
})

/** 测试工时数据 */
const testData = reactive({
  summary: { total_test_hours: 0, total_test_man_days: 0, overall_pass_rate: '--' },
  by_plan: []
})

/**
 * 根据"仅延期"开关过滤需求树数据
 * 返回值：过滤后的树形数组
 */
const filteredRequirementTreeData = computed(() => {
  if (!showOnlyDelayed.value) return requirementTreeData.value
  const filterDelay = (list) => {
    return list
      .map(item => ({ ...item, children: item.children ? filterDelay(item.children) : [] }))
      .filter(item => item.delay_days > 0 || item.children.length > 0)
  }
  return filterDelay(requirementTreeData.value)
})

/**
 * 根据偏差状态筛选过滤工期偏差明细
 * 返回值：过滤后的偏差数组
 */
const filteredDeviationItems = computed(() => {
  const items = deviationData.items
  if (deviationStatusFilter.value === 'delayed') return items.filter(i => i.delay_days > 0)
  if (deviationStatusFilter.value === 'ahead') return items.filter(i => i.delay_days < 0)
  return items
})

/**
 * 处理左侧菜单切换
 * 参数：index - 菜单键
 */
const handleMenuSelect = (index) => {
  activeMenu.value = index
  fetchData()
}

/**
 * 点击"查看详情"按钮下钻到指定项目
 * 参数：row - 项目行数据
 */
const drillDownProject = (row) => {
  filters.project_id = row.project_id
  fetchData()
}

/**
 * 下拉框选择项目时触发
 */
const handleProjectChange = () => {
  if (!filters.project_id) {
    // 切换到空间汇总时重置相关状态
    activeMenu.value = 'space_overview'
  }
  fetchData()
}

/**
 * 点击返回空间总览
 */
const handleBackToSpace = () => {
  filters.project_id = ''
  activeMenu.value = 'space_overview'
  fetchData()
}

/**
 * 统一数据加载入口，根据当前激活视图决定调用哪些接口
 */
const fetchData = () => {
  const pid = filters.project_id
  const [date_start, date_end] = filters.dateRange || []
  const dateParams = { date_start: date_start || undefined, date_end: date_end || undefined }

  if (activeMenu.value === 'space_overview') {
    if (pid) {
      // 下钻到项目维度：加载项目仪表盘
      loading.project = true
      getProjectDashboard(pid, dateParams)
        .then(res => {
          const data = (res && typeof res === 'object' && !Array.isArray(res)) ? res : {}
          Object.assign(projectData.summary, data.summary || {})
          projectData.top5_members = Array.isArray(data.top5_members) ? data.top5_members : []
          workTypeData.value = Array.isArray(data.work_type_distribution) ? data.work_type_distribution : []
        })
        .catch(() => ElMessage.error('项目仪表盘加载失败'))
        .finally(() => { loading.project = false })
    } else {
      // 空间总览
      loading.space = true
      getSpaceOverview(dateParams)
        .then(res => {
          const data = (res && typeof res === 'object' && !Array.isArray(res)) ? res : {}
          Object.assign(spaceData.summary, data.summary || {})
          spaceData.projects = Array.isArray(data.projects) ? data.projects : []
        })
        .catch(() => ElMessage.error('工时总览数据加载失败'))
        .finally(() => { loading.space = false })
    }
  } else if (activeMenu.value === 'requirement_effort') {
    if (!pid) { ElMessage.warning('请先选择项目'); return }
    // 需求树
    loading.requirement = true
    getRequirementTreeEffort(pid, dateParams)
      .then(res => { requirementTreeData.value = Array.isArray(res) ? res : [] })
      .catch(() => ElMessage.error('需求工时树加载失败'))
      .finally(() => { loading.requirement = false })
    // 工期偏差
    loading.deviation = true
    getDurationAnalysis({ project_id: pid, ...dateParams })
      .then(res => {
        // 后端返回列表，前端统计延期/准时/提前并汇总
        const items = Array.isArray(res) ? res : (res.items || [])
        const delayed = items.filter(i => (i.delay_days || 0) > 0)
        const ahead = items.filter(i => (i.delay_days || 0) < 0)
        const ontime = items.filter(i => (i.delay_days || 0) === 0)
        const avgDelay = delayed.length
          ? (delayed.reduce((s, i) => s + (i.delay_days || 0), 0) / delayed.length).toFixed(1)
          : 0
        Object.assign(deviationData, {
          delayed_count: delayed.length,
          ontime_count: ontime.length,
          ahead_count: ahead.length,
          avg_delay: Number(avgDelay),
          items,
        })
      })
      .catch(() => ElMessage.error('工期偏差数据加载失败'))
      .finally(() => { loading.deviation = false })
  } else if (activeMenu.value === 'release_effort') {
    if (!pid) { ElMessage.warning('请先选择项目'); return }
    loading.release = true
    getReleaseEffortList(pid, dateParams)
      .then(res => { releaseEffortData.value = Array.isArray(res) ? res : [] })
      .catch(() => ElMessage.error('版本工时数据加载失败'))
      .finally(() => { loading.release = false })
  } else if (activeMenu.value === 'member_worktype') {
    if (!pid) { ElMessage.warning('请先选择项目'); return }
    loading.member = true
    getMemberEffortList(pid, dateParams)
      .then(res => { memberEffortData.value = Array.isArray(res) ? res : [] })
      .catch(() => ElMessage.error('成员工时数据加载失败'))
      .finally(() => { loading.member = false })
    // 同时刷新项目工时类型分布（工作类型饼图）
    getProjectDashboard(pid, dateParams)
      .then(res => {
        const data = (res && typeof res === 'object' && !Array.isArray(res)) ? res : {}
        workTypeData.value = Array.isArray(data.work_type_distribution) ? data.work_type_distribution : []
      })
      .catch(() => {})
  } else if (activeMenu.value === 'quality_effort') {
    if (!pid) { ElMessage.warning('请先选择项目'); return }
    loading.defect = true
    getDefectEffortAnalysis(pid, dateParams)
      .then(res => {
        const data = (res && typeof res === 'object' && !Array.isArray(res)) ? res : {}
        Object.assign(defectData.summary, data.summary || {})
        defectData.by_severity = Array.isArray(data.by_severity) ? data.by_severity : []
      })
      .catch(() => ElMessage.error('缺陷工时数据加载失败'))
      .finally(() => { loading.defect = false })
    loading.test = true
    getTestEffortAnalysis(pid, dateParams)
      .then(res => {
        const data = (res && typeof res === 'object' && !Array.isArray(res)) ? res : {}
        Object.assign(testData.summary, data.summary || {})
        testData.by_plan = Array.isArray(data.by_plan) ? data.by_plan : []
      })
      .catch(() => ElMessage.error('测试工时数据加载失败'))
      .finally(() => { loading.test = false })
  }
}

/**
 * 加载项目下拉列表（接入 /api/project/list）
 * 后端返回格式：{ total, rows: [...] }
 */
const loadProjectOptions = () => {
  getProjectList({ page: 1, page_size: 200 })
    .then(res => {
      if (res.rows) {
        projectOptions.value = res.rows
      } else if (res.code === 200) {
        projectOptions.value = res.data?.items || res.data || []
      } else {
        projectOptions.value = []
      }
    })
    .catch(() => ElMessage.error('项目列表加载失败'))
}


/**
 * 获取需求类型的中文名称
 * 参数：type - 类型键（requirement/sub_requirement/task）
 * 返回值：中文字符串
 */
const getTypeName = (type) => {
  const map = { requirement: '父需求', sub_requirement: '子需求', task: '子任务' }
  return map[type] || type
}

/**
 * 获取需求类型对应的 el-tag 类型
 * 参数：type - 类型键
 * 返回值：el-tag type 字符串
 */
const getTypeTagType = (type) => {
  const map = { requirement: 'primary', sub_requirement: 'success', task: 'warning' }
  return map[type] || 'info'
}

/**
 * 获取版本状态对应的 el-tag 类型
 * 参数：status - 版本状态中文
 * 返回值：el-tag type 字符串
 */
const getStatusTagType = (status) => {
  const map = { '已上线': 'success', '发版中': 'primary', '已取消': 'info', '草稿': 'info', '已回滚': 'danger' }
  return map[status] || 'info'
}

/**
 * 获取缺陷严重程度对应的 el-tag 类型
 * 参数：severity - 严重程度中文
 * 返回值：el-tag type 字符串
 */
const getSeverityTagType = (severity) => {
  const map = { '严重': 'danger', '主要': 'warning', '次要': 'info' }
  return map[severity] || 'info'
}

/** 导出报告（预留按钮逻辑） */
const handleExport = () => {
  ElMessage.success('报告导出请求已提交')
}

onMounted(() => {
  loadProjectOptions()
  fetchData()
})
</script>

<style scoped>
@import '@/assets/css/common/layout.css';

/* ===== 容器 ===== */
.cost-mgt-list-view { height: 100%; overflow: hidden; }

/* ===== 视图头部交互 ===== */
.view-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 20px;
  padding-bottom: 12px;
  border-bottom: 1px solid #ebeef5;
}
.view-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}
.empty-state-wrapper {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 300px;
  background-color: #fafafa;
  border-radius: 8px;
  border: 1px dashed #dcdfe6;
  margin-top: 20px;
}

/* ===== 汇总卡片 ===== */
.card-title { font-size: 13px; color: #909399; margin-bottom: 8px; }
.card-value { font-size: 26px; font-weight: bold; color: #303133; }
.card-sub { font-size: 11px; color: #c0c4cc; margin-top: 4px; }

/* 迷你卡片：用于视图内部二级指标 */
.mini-card .card-value { font-size: 20px; }

/* ===== 文字颜色 ===== */
.text-danger { color: #f56c6c; }
.text-success { color: #67c23a; }
.text-muted { color: #c0c4cc; font-size: 12px; }

/* ===== 章节标题 ===== */
.section-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  margin: 16px 0 10px;
  padding-left: 8px;
  border-left: 3px solid #409eff;
}

/* ===== 工作类型条形图（工时总览右侧迷你版） ===== */
.work-type-list { display: flex; flex-direction: column; gap: 14px; }
.work-type-row { display: flex; align-items: center; gap: 10px; }
.work-type-label { display: flex; align-items: center; gap: 6px; width: 130px; font-size: 13px; color: #606266; flex-shrink: 0; }
.work-type-progress { flex: 1; }
.work-type-val { width: 90px; text-align: right; font-size: 13px; color: #303133; flex-shrink: 0; }

/* ===== 工作类型条形图（成员与分工Tab大版） ===== */
.work-type-row-full { display: flex; align-items: center; gap: 12px; margin-bottom: 18px; }
.work-type-label-full { display: flex; align-items: center; gap: 6px; width: 150px; font-size: 13px; color: #606266; flex-shrink: 0; }
.work-type-progress-full { flex: 1; }
.work-type-stats { width: 110px; display: flex; gap: 8px; justify-content: flex-end; align-items: center; flex-shrink: 0; }
.work-type-hours { font-size: 14px; font-weight: 600; color: #303133; }
.work-type-pct { font-size: 13px; color: #909399; min-width: 40px; }

/* ===== 圆点色块 ===== */
.dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }

/* ===== 工作类型占比摘要卡片 ===== */
.work-type-summary-card { background: #f5f7fa; border-radius: 8px; padding: 16px; height: 100%; }
.summary-row { display: flex; align-items: center; gap: 8px; padding: 8px 0; border-bottom: 1px solid #e4e7ed; }
.summary-row:last-child { border-bottom: none; }
.summary-label { flex: 1; font-size: 13px; color: #606266; }
.summary-pct { font-size: 15px; font-weight: bold; color: #303133; }
</style>
