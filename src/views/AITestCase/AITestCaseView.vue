<template>
  <div class="ai-testcase-view">
    <el-container class="layout-container">
      <!-- 左侧面板：上下文配置 + 会话历史 -->
      <el-aside :width="sidebarWidth + 'px'" class="sidebar">

        <!-- 顶部操作区 -->
        <div class="sidebar-header">
          <div class="sidebar-title-row">
            <span class="sidebar-main-title">
              <el-icon><MagicStick /></el-icon>
              AI 用例生成
            </span>
            <el-button
              type="primary"
              size="small"
              round
              :icon="Plus"
              class="sidebar-create-btn"
              @click="handleNewSession"
            >
              新建会话
            </el-button>
          </div>
        </div>

        <!-- 上下文选择区（可折叠） -->
        <el-scrollbar class="sidebar-scrollbar">
          <el-collapse v-model="activeCollapse" class="sidebar-collapse">
            <el-collapse-item title="上下文配置" name="context">
              <template #title>
                <span class="sidebar-section-title">
                  <el-icon><Connection /></el-icon> 上下文配置
                  <el-badge :value="store.contextCount" :max="99" v-if="store.contextCount > 0" style="margin-left: 8px;" />
                </span>
              </template>
              <ContextSelector
                v-model:contextConfig="store.contextConfig"
                :projectId="currentProjectId"
                @change="handleContextChange"
                class="context-selector-panel"
              />
            </el-collapse-item>

            <el-collapse-item title="会话历史" name="history">
              <template #title>
                <span class="sidebar-section-title">
                  <el-icon><Clock /></el-icon> 会话历史
                </span>
              </template>
              <!-- 会话历史列表 -->
              <div class="session-list session-list-panel">
                <div
                  v-for="session in store.sessionList"
                  :key="session.session_id"
                  class="session-item"
                  :class="{ 'is-active': store.currentSessionId === session.session_id }"
                  @click="handleSwitchSession(session)"
                >
                  <div class="session-item-title">{{ session.session_code }}</div>
                  <div class="session-item-meta">
                    <el-tag size="small" :type="getStatusTagType(session.status)">
                      {{ getStatusLabel(session.status) }}
                    </el-tag>
                    <span class="session-item-time">{{ formatDateTime(session.create_time) }}</span>
                  </div>
                  <el-button
                    text
                    type="danger"
                    :icon="Delete"
                    size="small"
                    class="session-delete-btn"
                    @click.stop="handleDeleteSession(session.session_id)"
                  />
                </div>
                <el-empty v-if="store.sessionList.length === 0" description="暂无会话记录" :image-size="60" />
              </div>
            </el-collapse-item>
          </el-collapse>
        </el-scrollbar>

        <!-- 底部入口 -->
        <div class="sidebar-footer">
          <div class="sidebar-header sidebar-footer-header mt-4">
            <span>快捷操作</span>
          </div>
          <el-button class="sidebar-footer-btn" text :icon="Setting" @click="$router.push('/ai-testcase/knowledge')">
            知识库管理
          </el-button>
        </div>
      </el-aside>

      <!-- 右侧主内容区 -->
      <el-container class="right-content">
        <el-main class="unified-content">

          <!-- 顶部标题栏 -->
          <div class="header-top">
            <div class="header-left">
              <span v-if="store.currentSession" class="header-session-code">
                {{ store.currentSession.session_code }}
              </span>
              <span v-else class="header-placeholder">
                请新建或选择一个会话
              </span>
            </div>

            <div class="header-right">
              <el-button
                :icon="Download"
                plain
                :disabled="!store.hasGeneratedCases"
                @click="handleExport"
              >导出用例</el-button>
              <el-button
                type="primary"
                :icon="FolderAdd"
                :disabled="!store.hasGeneratedCases"
                @click="showSaveDialog = true"
              >入库保存</el-button>
            </div>
          </div>

          <!-- 主体内容：根据阶段切换视图 -->
          <div class="main-body" style="flex: 1; overflow: hidden; position: relative;">

            <!-- 空状态：无会话 -->
            <div v-if="!store.currentSession" class="empty-state">
              <div class="empty-state-icon">
                <el-icon :size="44" color="#165dff"><MagicStick /></el-icon>
              </div>
              <div class="empty-state-title">AI 测试用例助手</div>
              <div class="empty-state-desc">点击「新建会话」开始 AI 生成测试用例</div>
              <el-button type="primary" :icon="Plus" @click="handleNewSession" size="large" round>
                新建会话
              </el-button>
            </div>

            <!-- Agent 对话面板（始终存在） -->
            <AgentChatPanel
              v-if="store.currentSession"
              ref="chatPanelRef"
              :sessionId="store.currentSessionId"
              :conversationId="store.currentSession?.dify_conversation_id"
              :sessionContextConfig="store.currentSession?.context_config || store.contextConfig"
              :phase="store.currentPhase"
              @test-points-extracted="handleTestPointsExtracted"
              @cases-generated="handleCasesGenerated"
              @phase-change="handlePhaseChange"
              @sync-context-config="handleSyncSessionContext"
              style="height: 100%;"
            >
              <!-- 测试点审核面板（嵌入对话流中展示） -->
              <template #test-points-review>
                <TestPointReviewPanel
                  v-if="showTestPointReview"
                  :testPoints="store.testPoints"
                  :loading="reviewLoading"
                  @confirm="handleConfirmTestPoints"
                  @update:testPoints="handleUpdateTestPoints"
                />
              </template>

              <!-- 生成结果面板（嵌入对话流中展示） -->
              <template #generated-cases>
                <GeneratedCasesPanel
                  v-if="showGeneratedCases"
                  ref="casesPanelRef"
                  :cases="store.generatedCases"
                  :loading="generateLoading"
                  @delete="handleDeleteCase"
                />
              </template>
            </AgentChatPanel>

          </div>
        </el-main>
      </el-container>

      <!-- 入库对话框 -->
      <SaveToDatabaseDialog
        v-model="showSaveDialog"
        :cases="store.generatedCases"
        :projectId="currentProjectId"
        @saved="handleSaved"
      />

      <!-- 导出格式选择对话框 -->
      <el-dialog
        v-model="showExportDialog"
        title="选择导出格式"
        width="420px"
        :close-on-click-modal="false"
      >
        <div style="padding: 10px 0;">
          <el-radio-group v-model="exportFormat" style="display: flex; gap: 20px;">
            <el-radio value="excel" size="large" border>
              <div style="display: flex; align-items: center; gap: 8px;">
                <el-icon :size="20" color="#217346"><Document /></el-icon>
                <div>
                  <div style="font-weight: 600;">Excel (.xlsx)</div>
                  <div style="font-size: 12px; color: var(--el-text-color-secondary);">适用于表格查看和编辑</div>
                </div>
              </div>
            </el-radio>
            <el-radio value="xmind" size="large" border>
              <div style="display: flex; align-items: center; gap: 8px;">
                <el-icon :size="20" color="#F44336"><Share /></el-icon>
                <div>
                  <div style="font-weight: 600;">Xmind (.xmind)</div>
                  <div style="font-size: 12px; color: var(--el-text-color-secondary);">适用于思维导图查看</div>
                </div>
              </div>
            </el-radio>
          </el-radio-group>
        </div>
        <template #footer>
          <el-button @click="showExportDialog = false">取消</el-button>
          <el-button type="primary" :loading="exportLoading" @click="confirmExport">
            确认导出
          </el-button>
        </template>
      </el-dialog>

    </el-container>
  </div>
</template>
<script setup>
/**
 * AI 测试用例生成主页面
 * 功能描述：Agent 对话 + 生成工作台，包含左侧上下文配置/会话历史，右侧对话面板
 */
import { ref, computed, onMounted } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  MagicStick, Plus, Connection, Clock, Setting,
  Document, Download, FolderAdd, Delete, Share
} from '@element-plus/icons-vue'
import { useAITestCaseStore } from '@/store/AITestCase/aiTestCase'
import { exportCases } from '@/api/AITestCase/aiGeneration'
import ContextSelector from './components/ContextSelector.vue'
import AgentChatPanel from './components/AgentChatPanel.vue'
import TestPointReviewPanel from './components/TestPointReviewPanel.vue'
import GeneratedCasesPanel from './components/GeneratedCasesPanel.vue'
import SaveToDatabaseDialog from './components/SaveToDatabaseDialog.vue'

const store = useAITestCaseStore()

/* 侧边栏宽度 */
const sidebarWidth = ref(336)
/* 折叠面板激活项 */
const activeCollapse = ref(['context', 'history'])
/* 组件引用 */
const chatPanelRef = ref(null)
const casesPanelRef = ref(null)
/* 对话框控制 */
const showSaveDialog = ref(false)
/* 加载状态 */
const reviewLoading = ref(false)
const generateLoading = ref(false)

/**
 * 当前项目ID
 * 返回：Number
 */
const currentProjectId = computed(() => {
  return store.contextConfig.project_id
})

/**
 * 是否显示测试点审核面板
 * 返回：boolean
 */
const showTestPointReview = computed(() => {
  return store.testPoints.length > 0 &&
    (store.currentPhase === 'reviewing' || store.currentPhase === 'generating')
})

/**
 * 是否显示生成用例面板
 * 返回：boolean
 */
const showGeneratedCases = computed(() => {
  return store.generatedCases.length > 0 &&
    (store.currentPhase === 'completed' || store.currentPhase === 'generating')
})

/**
 * 新建会话
 */
async function handleNewSession() {
  try {
    const res = await store.createSession({
      project_id: currentProjectId.value || null,
      context_config: { ...store.contextConfig }
    })
    if (res.code === 200) {
      ElMessage.success('会话创建成功')
      /* 添加系统提示 */
      chatPanelRef.value?.addSystemMessage('新会话已创建，请描述需要生成的测试用例范围')
    } else {
      ElMessage.error(res.message || '创建会话失败')
    }
  } catch (error) {
    ElMessage.error('创建会话失败：' + (error.message || '未知错误'))
  }
}

/**
 * 切换会话
 * 参数：
 *   session (Object): 会话对象
 */
async function handleSwitchSession(session) {
  if (store.currentSessionId === session.session_id) return
  try {
    await store.fetchSessionDetail(session.session_id)
  } catch (error) {
    ElMessage.error('加载会话详情失败')
  }
}

/**
 * 删除会话
 * 参数：
 *   sessionId (number): 会话ID
 */
async function handleDeleteSession(sessionId) {
  try {
    await ElMessageBox.confirm('确定删除该会话及其所有数据？', '确认删除', {
      type: 'warning'
    })
    const res = await store.removeSession(sessionId)
    if (res.code === 200) {
      ElMessage.success('会话已删除')
    }
  } catch {
    /* 用户取消操作 */
  }
}

/**
 * 同步当前会话上下文
 * 参数：
 *   config (Object): 最新上下文配置
 */
async function syncCurrentSessionContext(config) {
  store.contextConfig = { ...config }
  if (!store.currentSessionId) {
    return
  }
  await store.updateSessionContext(store.currentSessionId, config)
}

/**
 * 上下文配置变更
 * 参数：
 *   config (Object): 新的上下文配置
 */
async function handleContextChange(config) {
  try {
    const mergedConfig = {
      ...store.contextConfig,
      ...config
    }
    await syncCurrentSessionContext(mergedConfig)
  } catch (error) {
    ElMessage.error('同步上下文配置失败：' + (error.message || '未知错误'))
  }
}

/**
 * 同步聊天面板中的附件上下文
 * 参数：
 *   patch (Object): 需要合并到上下文中的附件配置
 */
async function handleSyncSessionContext(patch) {
  try {
    const mergedConfig = {
      ...store.contextConfig,
      ...patch
    }
    await syncCurrentSessionContext(mergedConfig)
  } catch (error) {
    ElMessage.error('同步附件上下文失败：' + (error.message || '未知错误'))
  }
}

/**
 * 测试点提取完成回调
 * 参数：
 *   testPoints (Array): 提取的测试点
 */
function handleTestPointsExtracted(testPoints) {
  store.setTestPoints(testPoints)
  store.setPhase('reviewing')
}

/**
 * 更新测试点
 * 参数：
 *   points (Array): 更新后的测试点
 */
function handleUpdateTestPoints(points) {
  store.setTestPoints(points)
}

/**
 * 确认测试点并生成用例
 * 参数：
 *   confirmedPoints (Array): 已确认的完整测试点对象列表
 */
async function handleConfirmTestPoints(confirmedPoints) {
  reviewLoading.value = true
  try {
    await store.confirmPoints(store.currentSessionId, confirmedPoints)
    store.setPhase('generating')
    /* 触发对话面板发送生成请求 */
    chatPanelRef.value?.addSystemMessage(
      `已确认 ${confirmedPoints.length} 个测试点，开始生成测试用例...`
    )
  } catch (error) {
    ElMessage.error('确认测试点失败：' + (error.message || '未知错误'))
  } finally {
    reviewLoading.value = false
  }
}

/**
 * 用例生成完成回调
 * 参数：
 *   cases (Array): 生成的用例
 */
function handleCasesGenerated(cases) {
  store.setGeneratedCases(cases)
  store.setPhase('completed')
}

/**
 * 阶段变更
 * 参数：
 *   phase (string): 新阶段
 */
function handlePhaseChange(phase) {
  store.setPhase(phase)
}

/**
 * 删除用例
 * 参数：
 *   index (number): 用例索引
 */
function handleDeleteCase(index) {
  const cases = [...store.generatedCases]
  cases.splice(index, 1)
  store.setGeneratedCases(cases)
}

/* 导出格式选择对话框 */
const showExportDialog = ref(false)
/* 选择的导出格式 */
const exportFormat = ref('excel')
/* 导出中状态 */
const exportLoading = ref(false)

/**
 * 打开导出格式选择对话框
 */
function handleExport() {
  const cases = store.generatedCases
  if (!cases || cases.length === 0) {
    ElMessage.warning('没有可导出的用例')
    return
  }
  showExportDialog.value = true
}

/**
 * 确认导出用例
 * 根据选择的格式调用后端接口下载文件
 */
async function confirmExport() {
  const cases = store.generatedCases
  if (!cases || cases.length === 0) return

  exportLoading.value = true
  try {
    const res = await exportCases({
      cases: cases,
      format: exportFormat.value,
      session_code: store.currentSession?.session_code || 'export'
    })

    /* 处理 Blob 响应，触发下载 */
    const ext = exportFormat.value === 'excel' ? 'xlsx' : 'xmind'
    const filename = `AI测试用例_${store.currentSession?.session_code || 'export'}.${ext}`
    const blob = new Blob([res], {
      type: exportFormat.value === 'excel'
        ? 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
        : 'application/octet-stream'
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    link.click()
    URL.revokeObjectURL(url)
    ElMessage.success(`成功导出 ${cases.length} 条用例（${ext.toUpperCase()} 格式）`)
    showExportDialog.value = false
  } catch (error) {
    ElMessage.error('导出失败：' + (error.message || '未知错误'))
  } finally {
    exportLoading.value = false
  }
}

/**
 * 保存完成回调
 * 参数：
 *   data (Object): 保存结果
 */
function handleSaved(data) {
  ElMessage.success('用例入库成功')
}

/**
 * 获取会话状态标签类型
 * 参数：
 *   status (string): 会话状态
 * 返回：string
 */
function getStatusTagType(status) {
  const map = {
    'init': 'info',
    'extracting': '',
    'reviewing': 'warning',
    'confirmed': 'warning',
    'generating': '',
    'completed': 'success'
  }
  return map[status] || 'info'
}

/**
 * 获取会话状态标签文本
 * 参数：
 *   status (string): 会话状态
 * 返回：string
 */
function getStatusLabel(status) {
  const map = {
    'init': '初始化',
    'extracting': '提取中',
    'reviewing': '审核中',
    'confirmed': '已确认',
    'generating': '生成中',
    'completed': '已完成'
  }
  return map[status] || status
}

/**
 * 格式化日期时间
 * 参数：
 *   dateStr (string): 日期字符串
 * 返回：string
 */
function formatDateTime(dateStr) {
  if (!dateStr) return ''
  const d = new Date(dateStr)
  const month = String(d.getMonth() + 1).padStart(2, '0')
  const day = String(d.getDate()).padStart(2, '0')
  const hours = String(d.getHours()).padStart(2, '0')
  const mins = String(d.getMinutes()).padStart(2, '0')
  return `${month}-${day} ${hours}:${mins}`
}

onMounted(() => {
  /* 始终加载当前用户的会话列表（后端按用户筛选，无需前端传 project_id 即可查询） */
  const params = {}
  if (currentProjectId.value) {
    params.project_id = currentProjectId.value
  }
  store.fetchSessionList(params)
})
</script>
<style>
@import '@/assets/css/AITestCase/AITestCaseView.css';
</style>
