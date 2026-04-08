<template>
  <div class="dashboard-container">
    <!-- 顶部关键指标卡片 -->
    <el-row
      :gutter="20"
      class="mb-4"
    >
      <el-col
        v-for="(card, index) in kpiCards"
        :key="index"
        :span="6"
      >
        <el-card
          shadow="hover"
          class="kpi-card"
          :class="{ 'is-clickable': card.key !== 'avg_cycle_days' }"
          :body-style="{ padding: '20px' }"
          @click="handleKpiClick(card, false)"
        >
          <div class="kpi-content">
            <div
              class="kpi-icon"
              :class="card.type"
            >
              <el-icon><component :is="card.icon" /></el-icon>
            </div>
            <div class="kpi-info">
              <div class="kpi-label">
                {{ card.label }}
              </div>
              <div class="kpi-value">
                {{ card.value }}
              </div>
              <div
                class="kpi-trend"
                :class="card.trend >= 0 ? 'text-success' : 'text-danger'"
              >
                <el-icon class="mr-1">
                  <component :is="card.trend >= 0 ? 'ArrowUp' : 'ArrowDown'" />
                </el-icon>
                <span class="trend-text">{{ Math.abs(card.trend) }}%</span>
                <span class="trend-label">同比上周</span>
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 需求维度指标卡片 -->
    <el-row
      :gutter="20"
      class="mb-4"
    >
      <el-col
        v-for="(card, index) in reqKpiCards"
        :key="'req_'+index"
        :span="6"
      >
        <el-card
          shadow="hover"
          class="kpi-card is-clickable"
          :body-style="{ padding: '20px' }"
          @click="handleKpiClick(card, true)"
        >
          <div class="kpi-content">
            <div
              class="kpi-icon"
              :class="card.type"
            >
              <el-icon><component :is="card.icon" /></el-icon>
            </div>
            <div class="kpi-info">
              <div class="kpi-label">
                {{ card.label }}
              </div>
              <div class="kpi-value">
                {{ card.value }}
              </div>
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表第一行 -->
    <el-row
      :gutter="20"
      class="mb-4"
    >
      <el-col :span="12">
        <el-card
          shadow="hover"
          class="chart-card"
        >
          <template #header>
            <div class="card-header">
              <span>项目进度风险分布</span>
              <el-tag
                type="danger"
                size="small"
              >
                实时监控
              </el-tag>
            </div>
          </template>
          <div
            ref="riskChartRef"
            class="chart-container"
          />
        </el-card>
      </el-col>
      <el-col :span="12">
        <el-card
          shadow="hover"
          class="chart-card"
        >
          <template #header>
            <div class="card-header">
              <span>研发产能趋势 (需求吞吐量)</span>
              <el-select
                v-model="capacityPeriod"
                size="small"
                style="width: 100px"
              >
                <el-option
                  label="近半年"
                  value="6m"
                />
                <el-option
                  label="近一年"
                  value="1y"
                />
              </el-select>
            </div>
          </template>
          <div
            ref="capacityChartRef"
            class="chart-container"
          />
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表第二行 -->
    <el-row
      :gutter="20"
      class="mb-4"
    >
      <el-col :span="16">
        <el-card
          shadow="hover"
          class="chart-card"
        >
          <template #header>
            <div class="card-header">
              <span>重点项目需求进度</span>
            </div>
          </template>
          <div
            ref="progressChartRef"
            class="chart-container"
          />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card
          shadow="hover"
          class="chart-card"
        >
          <template #header>
            <div class="card-header">
              <span>需求平均响应速度</span>
            </div>
          </template>
          <div class="response-metrics">
            <div class="metric-item">
              <div class="metric-label">
                平均响应时长
              </div>
              <div class="metric-val">
                {{ responseMetrics.avg_response }} <span class="unit">小时</span>
              </div>
              <el-progress
                :percentage="85"
                status="success"
              />
            </div>
            <div class="metric-item mt-4">
              <div class="metric-label">
                平均交付周期
              </div>
              <div class="metric-val">
                {{ responseMetrics.avg_delivery }} <span class="unit">天</span>
              </div>
              <el-progress
                :percentage="60"
                status="warning"
              />
            </div>
            <div class="metric-item mt-4">
              <div class="metric-label">
                SLA达标率
              </div>
              <div class="metric-val">
                {{ responseMetrics.sla_rate }} <span class="unit">%</span>
              </div>
              <el-progress :percentage="responseMetrics.sla_rate" />
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <!-- 图表第三行 -->
    <el-row :gutter="20">
      <el-col :span="24">
        <el-card
          shadow="hover"
          class="chart-card"
        >
          <template #header>
            <div class="card-header">
              <span class="title">质量态势 (Bug趋势)</span>
              <div class="filter-wrapper">
                <el-date-picker
                  v-model="qualityDateRange"
                  type="daterange"
                  range-separator="至"
                  start-placeholder="开始日期"
                  end-placeholder="结束日期"
                  format="YYYY-MM-DD"
                  value-format="YYYY-MM-DD"
                  :clearable="false"
                  :shortcuts="dateShortcuts"
                  class="quality-date-picker"
                  @change="fetchQualityTrend"
                />
              </div>
            </div>
          </template>
          <div
            ref="qualityChartRef"
            class="chart-container"
          />
        </el-card>
      </el-col>
    </el-row>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, reactive, watch } from 'vue'
import * as echarts from 'echarts'
import { getProjectStatistics, getQualityTrend } from '@/api/ProjectMgt/ProjectMgtView'
import { CHART_COLORS, DASHBOARD_KPI_CONFIG, DASHBOARD_REQ_KPI_CONFIG, RISK_DISTRIBUTION_CONFIG } from '@/utils/constants'
import { useRouter } from 'vue-router'
import dayjs from 'dayjs'

// -----------------------------------------------------------------------
// Props：接收父组件传入的当前项目空间 ID
// -----------------------------------------------------------------------
const props = defineProps({
  spaceId: {
    type: Number,
    default: null
  }
})

const emit = defineEmits(['kpi-click'])
const router = useRouter()

// KPI 数据
const kpiCards = reactive(JSON.parse(JSON.stringify(DASHBOARD_KPI_CONFIG)))
const reqKpiCards = reactive(JSON.parse(JSON.stringify(DASHBOARD_REQ_KPI_CONFIG)))

const handleKpiClick = (card, isReq = false) => {
  if (card.key === 'avg_cycle_days') return

  if (!isReq) {
    if (card.key === 'active_projects') {
      emit('kpi-click', { type: 'project', filter: { status: 'InProgress' } })
    } else if (card.key === 'completed_reqs_month') {
      router.push({ path: '/requirement', query: { filter_status: 'completed' } })
    } else if (card.key === 'risk_projects') {
      emit('kpi-click', { type: 'project', filter: { has_delay: true } })
    }
  } else {
    router.push({ path: '/requirement', query: { filter_status: card.filterStatus } })
  }
}

const responseMetrics = reactive({
  avg_response: 0,
  avg_delivery: 0,
  sla_rate: 0
})

const capacityPeriod = ref('6m')

// 质量态势时间筛选
const currentDay = dayjs().day() || 7 // 1-7, 1 is Monday, 7 is Sunday
const startOfWeek = dayjs().subtract(currentDay - 1, 'day')
const endOfWeek = startOfWeek.add(6, 'day')

const qualityDateRange = ref([
  startOfWeek.format('YYYY-MM-DD'),
  endOfWeek.format('YYYY-MM-DD')
])

const dateShortcuts = [
  {
    text: '本周',
    value: () => {
      const curDay = dayjs().day() || 7
      const start = dayjs().subtract(curDay - 1, 'day')
      const end = start.add(6, 'day')
      return [start.toDate(), end.toDate()]
    },
  },
  {
    text: '上周',
    value: () => {
      const curDay = dayjs().day() || 7
      const start = dayjs().subtract(curDay - 1 + 7, 'day')
      const end = start.add(6, 'day')
      return [start.toDate(), end.toDate()]
    },
  },
  {
    text: '近7天',
    value: () => {
      const end = new Date()
      const start = new Date()
      start.setTime(start.getTime() - 3600 * 1000 * 24 * 6)
      return [start, end]
    },
  },
  {
    text: '近30天',
    value: () => {
      const end = new Date()
      const start = new Date()
      start.setTime(start.getTime() - 3600 * 1000 * 24 * 29)
      return [start, end]
    },
  }
]

// 图表 Refs
const riskChartRef = ref(null)
const capacityChartRef = ref(null)
const progressChartRef = ref(null)
const qualityChartRef = ref(null)

let riskChart = null
let capacityChart = null
let progressChart = null
let qualityChart = null

// 初始化图表实例
const initCharts = () => {
  if (riskChartRef.value) riskChart = echarts.init(riskChartRef.value)
  if (capacityChartRef.value) capacityChart = echarts.init(capacityChartRef.value)
  if (progressChartRef.value) progressChart = echarts.init(progressChartRef.value)
  if (qualityChartRef.value) qualityChart = echarts.init(qualityChartRef.value)
}

// 更新图表数据
const updateRiskChart = (data) => {
  if (!riskChart) return
  // Map backend data to config styles
  const chartData = data.map(item => {
      const config = RISK_DISTRIBUTION_CONFIG.find(c => c.name === item.name)
      return {
          ...item,
          itemStyle: config ? config.itemStyle : {}
      }
  })
  
  const option = {
    tooltip: { trigger: 'item' },
    legend: { bottom: '5%', left: 'center' },
    series: [
      {
        name: '风险分布',
        type: 'pie',
        radius: ['35%', '60%'],
        center: ['50%', '45%'],
        avoidLabelOverlap: false,
        itemStyle: {
          borderRadius: 10,
          borderColor: '#fff',
          borderWidth: 2
        },
        label: { show: false, position: 'center' },
        emphasis: {
          label: { show: true, fontSize: 20, fontWeight: 'bold' }
        },
        data: chartData
      }
    ]
  }
  riskChart.setOption(option)
}

const updateCapacityChart = (data) => {
  if (!capacityChart) return
  const option = {
    tooltip: { trigger: 'axis' },
    grid: { left: '3%', right: '4%', bottom: '10%', top: '15%', containLabel: true },
    xAxis: {
      type: 'category',
      data: data.xAxis,
      axisLine: { lineStyle: { color: CHART_COLORS.info } }
    },
    yAxis: {
      type: 'value',
      splitLine: { lineStyle: { type: 'dashed' } }
    },
    series: [
      {
        name: '交付需求数',
        type: 'bar',
        barWidth: '40%',
        data: data.series,
        itemStyle: {
          color: new echarts.graphic.LinearGradient(0, 0, 0, 1, [
            { offset: 0, color: CHART_COLORS.primary },
            { offset: 1, color: CHART_COLORS.lightBlue }
          ])
        }
      }
    ]
  }
  capacityChart.setOption(option)
}

const updateProgressChart = (data) => {
  if (!progressChart) return
  const option = {
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { top: '0%' },
    grid: { left: '3%', right: '4%', bottom: '5%', top: '10%', containLabel: true },
    xAxis: { type: 'value' },
    yAxis: {
      type: 'category',
      data: data.projects
    },
    series: [
      { name: '已完成', type: 'bar', stack: 'total', color: CHART_COLORS.success, data: data.completed },
      { name: '进行中', type: 'bar', stack: 'total', color: CHART_COLORS.primary, data: data.ongoing },
      { name: '待开始', type: 'bar', stack: 'total', color: CHART_COLORS.info, data: data.pending }
    ]
  }
  progressChart.setOption(option)
}

const updateQualityChart = (data) => {
  if (!qualityChart) return
  const option = {
    tooltip: { trigger: 'axis' },
    legend: { 
      data: ['新增Bug', '解决Bug'],
      bottom: '5%' 
    },
    grid: { left: '3%', right: '4%', bottom: '15%', top: '10%', containLabel: true },
    xAxis: {
      type: 'category',
      boundaryGap: false,
      data: data.xAxis
    },
    yAxis: { type: 'value' },
    series: [
      {
        name: '新增Bug',
        type: 'line',
        smooth: true,
        data: data.new_bugs,
        itemStyle: { color: CHART_COLORS.danger },
        areaStyle: { opacity: 0.1, color: CHART_COLORS.danger }
      },
      {
        name: '解决Bug',
        type: 'line',
        smooth: true,
        data: data.solved_bugs,
        itemStyle: { color: CHART_COLORS.success },
        areaStyle: { opacity: 0.1, color: CHART_COLORS.success }
      }
    ]
  }
  qualityChart.setOption(option)
}

const fetchData = async () => {
  try {
    // 构造请求参数：若已选定空间则按空间过滤，否则拉取全量
    const params = props.spaceId ? { space_id: props.spaceId } : {}
    const res = await getProjectStatistics(params)
    if (res.code === 200) {
      const data = res.data
      
      // Update KPI Cards
      kpiCards[0].value = data.kpi.active_projects
      kpiCards[0].trend = data.kpi.trends.active
      
      kpiCards[1].value = data.kpi.completed_reqs_month
      kpiCards[1].trend = data.kpi.trends.completed
      
      kpiCards[2].value = data.kpi.risk_projects
      kpiCards[2].trend = data.kpi.trends.risk
      
      kpiCards[3].value = data.kpi.avg_cycle_days + '天'
      kpiCards[3].trend = data.kpi.trends.cycle

      // Update Req KPI Cards
      if (data.req_kpi) {
        reqKpiCards[0].value = data.req_kpi.active_requirements
        reqKpiCards[1].value = data.req_kpi.pending_requirements
        reqKpiCards[2].value = data.req_kpi.delayed_requirements
        reqKpiCards[3].value = data.req_kpi.completed_requirements
      }

      // Update Charts
      updateRiskChart(data.risk_distribution)
      updateCapacityChart(data.capacity_trend)
      updateProgressChart(data.project_progress)
      
      // Update Response Metrics
      responseMetrics.avg_response = data.response_metrics.avg_response_hours
      responseMetrics.avg_delivery = data.response_metrics.avg_delivery_days
      responseMetrics.sla_rate = data.response_metrics.sla_rate
    }
  } catch (error) {
    console.error('Failed to fetch dashboard statistics:', error)
  }
}

const fetchQualityTrend = async () => {
  if (!qualityDateRange.value || qualityDateRange.value.length !== 2) return
  try {
    // 构造请求参数：时间范围 + 当前空间 ID
    const params = {
      start_date: qualityDateRange.value[0],
      end_date: qualityDateRange.value[1]
    }
    if (props.spaceId) params.space_id = props.spaceId
    const res = await getQualityTrend(params)
    if (res.code === 200) {
      updateQualityChart(res.data)
    }
  } catch (error) {
    console.error('Failed to fetch quality trend:', error)
  }
}

// 监听窗口大小变化
const handleResize = () => {
  riskChart?.resize()
  capacityChart?.resize()
  progressChart?.resize()
  qualityChart?.resize()
}

onMounted(() => {
  initCharts()
  fetchData()
  fetchQualityTrend()
  window.addEventListener('resize', handleResize)
})

// 监听项目空间切换：空间变更时重新拉取所有概览数据
watch(
  () => props.spaceId,
  (newVal, oldVal) => {
    if (newVal !== oldVal) {
      fetchData()
      fetchQualityTrend()
    }
  }
)

onUnmounted(() => {
  window.removeEventListener('resize', handleResize)
  riskChart?.dispose()
  capacityChart?.dispose()
  progressChart?.dispose()
  qualityChart?.dispose()
})
</script>

<style scoped>
.dashboard-container {
  padding: 0 20px 20px 20px;
}

.mb-4 { margin-bottom: 20px; }
.mt-4 { margin-top: 20px; }

/* KPI Card */
.kpi-card {
  border: none;
  border-radius: 12px;
  transition: all 0.3s;
  overflow: hidden;
  position: relative;
}

.kpi-card.is-clickable {
  cursor: pointer;
}

.kpi-card:hover {
  transform: translateY(-4px);
  box-shadow: 0 12px 24px rgba(0, 0, 0, 0.08);
}

.kpi-content {
  display: flex;
  align-items: center;
  padding: 5px 0;
}

.kpi-icon {
  width: 56px;
  height: 56px;
  border-radius: 16px;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 28px;
  margin-right: 20px;
  transition: all 0.3s;
}

.kpi-icon.primary { background: linear-gradient(135deg, #ecf5ff 0%, #d9ecff 100%); color: #409eff; }
.kpi-icon.success { background: linear-gradient(135deg, #f0f9eb 0%, #e1f3d8 100%); color: #67c23a; }
.kpi-icon.danger { background: linear-gradient(135deg, #fef0f0 0%, #fde2e2 100%); color: #f56c6c; }
.kpi-icon.warning { background: linear-gradient(135deg, #fdf6ec 0%, #faecd8 100%); color: #e6a23c; }

.kpi-info { flex: 1; }

.kpi-label { 
  font-size: 14px; 
  color: #606266; 
  margin-bottom: 8px; 
}

.kpi-value { 
  font-size: 28px; 
  font-weight: bold; 
  color: #303133; 
  margin-bottom: 8px; 
  line-height: 1;
  font-family: 'DIN Alternate', 'Helvetica Neue', sans-serif;
}

.kpi-trend { 
  font-size: 13px; 
  display: flex; 
  align-items: center; 
}

.trend-text { 
  margin-right: 4px; 
  font-weight: 600; 
}

.trend-label { 
  color: #909399; 
  margin-left: 8px; 
  font-size: 12px;
}

.mr-1 { margin-right: 4px; }
.text-success { color: #67c23a; }
.text-danger { color: #f56c6c; }

/* Chart Card */
.chart-card {
  height: 420px;
  display: flex;
  flex-direction: column;
}
.card-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-weight: 600;
}

.chart-container {
  height: 340px;
  width: 100%;
}

/* Metrics */
.response-metrics {
  padding: 10px;
}
.metric-item {
  margin-bottom: 20px;
}
.metric-label { font-size: 14px; color: #606266; margin-bottom: 4px; }
.metric-val { font-size: 24px; font-weight: bold; color: #303133; margin-bottom: 8px; }
.unit { font-size: 12px; color: #909399; font-weight: normal; margin-left: 4px; }
</style>
