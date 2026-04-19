<template>
  <div class="hermes-layout">
    <!-- 左侧边栏：历史会话列表 -->
    <aside
      class="hermes-sidebar"
      :class="{ 'sidebar-collapsed': isSidebarCollapsed }"
    >
      <!-- 新建对话按钮 -->
      <div class="sidebar-header">
        <el-button
          class="new-chat-btn"
          @click="handleStartNewSession"
        >
          <el-icon><Plus /></el-icon>
          <span>新建对话</span>
        </el-button>
      </div>

      <!-- 搜索框 -->
      <div class="sidebar-search">
        <el-input
          v-model="searchKeyword"
          placeholder="筛选对话..."
          prefix-icon="Search"
          clearable
          size="small"
        />
      </div>

      <!-- 分组会话列表 -->
      <div class="sidebar-sessions">
        <!-- 今天 -->
        <template v-if="filteredGroups.today.length > 0">
          <div class="session-group-label">
            <el-icon><CaretBottom /></el-icon>
            今天
          </div>
          <div
            v-for="session in filteredGroups.today"
            :key="session.session_id"
            class="session-item"
            :class="{ 'is-active': store.currentSessionId === session.session_id }"
            @click="handleSwitchSession(session)"
          >
            <div class="session-item-content">
              <span
                v-if="editingSessionId !== session.session_id"
                class="session-title"
                style="cursor: text;"
                @dblclick.stop="handleEditTitle(session)"
              >
                {{ getSessionTitle(session) }}
              </span>
              <el-input
                v-else
                v-model="editTitleValue"
                size="small"
                style="margin-bottom: 4px;"
                @blur="handleSaveTitle(session)"
                @keyup.enter="handleSaveTitle(session)"
                @click.stop
              />
              <span class="session-meta">{{ session.model_name || '未知模型' }} · {{ session.total_tokens || 0 }} tokens</span>
            </div>
            <el-icon
              class="session-delete"
              @click.stop="handleDeleteSession(session.session_id)"
            >
              <Delete />
            </el-icon>
          </div>
        </template>

        <!-- 昨天 -->
        <template v-if="filteredGroups.yesterday.length > 0">
          <div class="session-group-label">
            <el-icon><CaretBottom /></el-icon>
            昨天
          </div>
          <div
            v-for="session in filteredGroups.yesterday"
            :key="session.session_id"
            class="session-item"
            :class="{ 'is-active': store.currentSessionId === session.session_id }"
            @click="handleSwitchSession(session)"
          >
            <div class="session-item-content">
              <span
                v-if="editingSessionId !== session.session_id"
                class="session-title"
                style="cursor: text;"
                @dblclick.stop="handleEditTitle(session)"
              >
                {{ getSessionTitle(session) }}
              </span>
              <el-input
                v-else
                v-model="editTitleValue"
                size="small"
                style="margin-bottom: 4px;"
                @blur="handleSaveTitle(session)"
                @keyup.enter="handleSaveTitle(session)"
                @click.stop
              />
              <span class="session-meta">{{ session.model_name || '未知模型' }} · {{ session.total_tokens || 0 }} tokens</span>
            </div>
            <el-icon
              class="session-delete"
              @click.stop="handleDeleteSession(session.session_id)"
            >
              <Delete />
            </el-icon>
          </div>
        </template>

        <!-- 本周 -->
        <template v-if="filteredGroups.this_week.length > 0">
          <div class="session-group-label">
            <el-icon><CaretBottom /></el-icon>
            本周
          </div>
          <div
            v-for="session in filteredGroups.this_week"
            :key="session.session_id"
            class="session-item"
            :class="{ 'is-active': store.currentSessionId === session.session_id }"
            @click="handleSwitchSession(session)"
          >
            <div class="session-item-content">
              <span
                v-if="editingSessionId !== session.session_id"
                class="session-title"
                style="cursor: text;"
                @dblclick.stop="handleEditTitle(session)"
              >
                {{ getSessionTitle(session) }}
              </span>
              <el-input
                v-else
                v-model="editTitleValue"
                size="small"
                style="margin-bottom: 4px;"
                @blur="handleSaveTitle(session)"
                @keyup.enter="handleSaveTitle(session)"
                @click.stop
              />
              <span class="session-meta">{{ session.model_name || '未知模型' }} · {{ session.total_tokens || 0 }} tokens</span>
            </div>
            <el-icon
              class="session-delete"
              @click.stop="handleDeleteSession(session.session_id)"
            >
              <Delete />
            </el-icon>
          </div>
        </template>

        <!-- 更早 -->
        <template v-if="filteredGroups.earlier.length > 0">
          <div class="session-group-label">
            <el-icon><CaretBottom /></el-icon>
            更早
          </div>
          <div
            v-for="session in filteredGroups.earlier"
            :key="session.session_id"
            class="session-item"
            :class="{ 'is-active': store.currentSessionId === session.session_id }"
            @click="handleSwitchSession(session)"
          >
            <div class="session-item-content">
              <span
                v-if="editingSessionId !== session.session_id"
                class="session-title"
                style="cursor: text;"
                @dblclick.stop="handleEditTitle(session)"
              >
                {{ getSessionTitle(session) }}
              </span>
              <el-input
                v-else
                v-model="editTitleValue"
                size="small"
                style="margin-bottom: 4px;"
                @blur="handleSaveTitle(session)"
                @keyup.enter="handleSaveTitle(session)"
                @click.stop
              />
              <span class="session-meta">{{ session.model_name || '未知模型' }} · {{ session.total_tokens || 0 }} tokens</span>
            </div>
            <el-icon
              class="session-delete"
              @click.stop="handleDeleteSession(session.session_id)"
            >
              <Delete />
            </el-icon>
          </div>
        </template>

        <el-empty
          v-if="totalSessionCount === 0"
          description="暂无会话记录"
          :image-size="48"
        />
      </div>
    </aside>

    <!-- 中间主区域：对话 + 右侧面板 -->
    <div class="hermes-main">
      <!-- 对话区域 -->
      <div
        class="hermes-chat-area"
        :class="{ 'has-right-panel': showRightPanel }"
      >
        <!-- 对话消息列表 -->
        <div
          ref="messageContainerRef"
          class="chat-messages"
        >
          <!-- 欢迎界面（无会话或新建会话时） -->
          <div
            v-if="!store.currentSession || messages.length === 0"
            class="welcome-container"
          >
            <div class="welcome-icon">
              <el-icon
                :size="48"
                color="#c8956c"
              >
                <MagicStick />
              </el-icon>
            </div>
            <h2 class="welcome-title">
              有什么可以帮您?
            </h2>
            <p class="welcome-desc">
              随时提问、运行命令、浏览文件或管理定制任务。
            </p>

            <!-- 快捷提示卡片 -->
            <div class="welcome-prompts">
              <div
                class="prompt-card"
                @click="handleQuickPrompt('请帮我分析这个需求文档并提取测试点')"
              >
                <el-icon><Document /></el-icon>
                <span>分析需求并提取测试点?</span>
              </div>
              <div
                class="prompt-card"
                @click="handleQuickPrompt('请帮我生成边界值测试用例')"
              >
                <el-icon><Calendar /></el-icon>
                <span>生成边界值测试用例?</span>
              </div>
              <div
                class="prompt-card"
                @click="handleQuickPrompt('帮我规划一个完整的测试方案。')"
              >
                <el-icon><Cpu /></el-icon>
                <span>帮我规划一个测试方案。</span>
              </div>
            </div>
          </div>

          <!-- 消息列表 -->
          <template v-if="messages.length > 0">
            <div
              v-for="(msg, index) in messages"
              :key="index"
              class="msg-row"
              :class="{ 'is-user': msg.role === 'user', 'is-system': msg.role === 'system' }"
            >
              <!-- 系统消息 -->
              <div
                v-if="msg.role === 'system'"
                class="system-msg"
              >
                <span>{{ msg.content }}</span>
              </div>

              <!-- AI 消息 -->
              <template v-else-if="msg.role === 'assistant'">
                <div class="ai-msg">
                  <div class="msg-header">
                    <div class="ai-avatar">
                      <span class="ai-avatar-letter">H</span>
                    </div>
                    <span class="msg-name">Hermes</span>
                    <span
                      v-if="msg.timestamp"
                      class="msg-time"
                    >{{ formatTime(msg.timestamp) }}</span>
                  </div>
                  <div class="msg-body">
                    <!-- 思考过程折叠 -->
                    <div
                      v-if="msg.thinking"
                      class="thinking-block"
                    >
                      <el-collapse>
                        <el-collapse-item>
                          <template #title>
                            <span class="thinking-title">
                              <el-icon><Search /></el-icon>
                              思考过程
                            </span>
                          </template>
                          <div class="thinking-content">
                            {{ msg.thinking }}
                          </div>
                        </el-collapse-item>
                      </el-collapse>
                    </div>
                    <!-- 正文 -->
                    <RichTextRenderer
                      v-if="msg.type === 'text'"
                      class="hermes-markdown"
                      :html="renderMarkdown(msg.content)"
                    />
                    <div
                      v-if="msg.type === 'streaming'"
                      class="hermes-markdown"
                    >
                      <RichTextRenderer :html="renderMarkdown(msg.content)" />
                      <span class="streaming-cursor" />
                    </div>
                    <!-- 工具调用展示 -->
                    <div
                      v-if="msg.toolCalls && msg.toolCalls.length > 0"
                      class="tool-calls"
                    >
                      <div
                        v-for="(call, ci) in msg.toolCalls"
                        :key="ci"
                        class="tool-call-item"
                      >
                        <el-icon><Search /></el-icon>
                        <span>{{ call.name }}</span>
                        <span class="tool-call-arg">{{ call.args }}</span>
                      </div>
                    </div>
                    <!-- 嵌入面板 (M-07) -->
                    <div
                      v-if="msg.type === 'test-points'"
                      class="embedded-widget"
                    >
                      <TestPointTodoCard
                        :test-points="store.testPoints"
                        :loading="reviewLoading"
                        @update:test-points="store.setTestPoints"
                        @confirm="handleConfirmTestPoints"
                        @edit="handleEditTestPoint"
                        @add="handleAddTestPoint"
                      />
                    </div>
                    <div
                      v-if="msg.type === 'generated-cases'"
                      class="embedded-widget"
                    >
                      <TestCaseTodoCard
                        :cases="store.generatedCases"
                        :loading="generateLoading"
                        @update:cases="store.setGeneratedCases"
                        @save="showSaveDialog = true"
                        @export="handleExport"
                        @edit="handleEditTestCase"
                        @add="handleAddTestCase"
                      />
                    </div>
                    <!-- Token 消耗信息 -->
                    <div
                      v-if="msg.tokenInfo"
                      class="token-info"
                    >
                      {{ formatTokens(msg.tokenInfo.input_tokens) }} in · {{ formatTokens(msg.tokenInfo.output_tokens) }} out · ~${{ msg.tokenInfo.estimated_cost?.toFixed(4) || '0.0000' }}
                    </div>
                  </div>
                </div>
              </template>

              <!-- 用户消息 -->
              <template v-else-if="msg.role === 'user'">
                <div class="user-msg">
                  <div class="user-msg-header">
                    <span
                      v-if="msg.timestamp"
                      class="msg-time"
                    >{{ formatTime(msg.timestamp) }}</span>
                    <span class="msg-name">你</span>
                    <div class="user-avatar">
                      Y
                    </div>
                  </div>
                  <div class="user-bubble">
                    <span class="user-text">{{ msg.content }}</span>
                  </div>
                </div>
              </template>
            </div>

            <!-- 加载指示器 -->
            <div
              v-if="isStreaming && !hasStreamingMsg"
              class="thinking-indicator"
            >
              <div class="thinking-dots">
                <span /><span /><span />
              </div>
              <span>正在思考...</span>
            </div>
          </template>
        </div>

        <!-- 底部输入区域 -->
        <div class="chat-input-area">
          <!-- 已上传文件标签（图三样式） -->
          <div
            v-if="uploadedFiles.length > 0"
            class="file-tags"
          >
            <div
              v-for="(file, index) in uploadedFiles"
              :key="index"
              class="file-tag"
              :class="{ 'is-primary': file.is_primary }"
              @mouseenter="hoveredFileIndex = index"
              @mouseleave="hoveredFileIndex = -1"
            >
              <el-icon><Paperclip /></el-icon>
              <span class="file-tag-name">{{ file.name }}</span>
              <el-icon
                class="file-tag-close"
                @click="removeFile(index)"
              >
                <Close />
              </el-icon>
              <!-- 悬停设置主文件 -->
              <el-tooltip
                v-if="hoveredFileIndex === index && !file.is_primary"
                content="设为主分析文件"
                placement="top"
              >
                <el-icon
                  class="file-tag-primary"
                  @click.stop="setPrimaryFile(index)"
                >
                  <Star />
                </el-icon>
              </el-tooltip>
              <el-tag
                v-if="file.is_primary"
                size="small"
                type="danger"
                effect="dark"
                class="primary-badge"
              >
                主分析
              </el-tag>
            </div>
          </div>

          <!-- 输入框 -->
          <div class="input-wrapper">
            <el-input
              v-model="inputMessage"
              type="textarea"
              :autosize="{ minRows: 1, maxRows: 6 }"
              placeholder="Message Hermes..."
              :disabled="isStreaming"
              resize="none"
              class="hermes-textarea"
              @keydown.enter.exact.prevent="handleSend"
            />
          </div>

          <!-- 底部工具栏 -->
          <div class="input-toolbar">
            <div class="toolbar-left">
              <!-- 附件上传 -->
              <el-upload
                ref="fileUploadRef"
                :auto-upload="false"
                :show-file-list="false"
                multiple
                accept=".txt,.md,.csv,.docx,.xlsx,.pdf,.json,.yaml,.yml,.html,.png,.jpg,.jpeg"
                :on-change="handleFileUpload"
              >
                <el-icon
                  class="toolbar-icon"
                  title="上传附件"
                >
                  <Paperclip />
                </el-icon>
              </el-upload>

              <div class="toolbar-divider" />

              <!-- 知识库选择器 -->
              <el-popover
                placement="top-start"
                :width="320"
                trigger="click"
              >
                <template #reference>
                  <div
                    class="toolbar-selector"
                    title="知识库"
                  >
                    <el-icon><FolderOpened /></el-icon>
                    <span>知识库</span>
                    <el-icon><CaretBottom /></el-icon>
                  </div>
                </template>
                <div class="knowledge-popover">
                  <div class="knowledge-popover-header">
                    选择知识库
                  </div>
                  <div class="knowledge-list">
                    <template v-if="store.userKnowledgeList.length > 0">
                      <div
                        v-for="kb in store.userKnowledgeList"
                        :key="kb.doc_id"
                        class="knowledge-item"
                        :class="{ 'is-selected': store.selectedKnowledgeIds.includes(kb.doc_id) }"
                        @click="toggleKnowledge(kb.doc_id)"
                      >
                        <el-icon><Document /></el-icon>
                        <div class="knowledge-item-info">
                          <span class="knowledge-item-name">{{ kb.doc_name }}</span>
                          <span class="knowledge-item-meta">{{ kb.doc_type }} · {{ kb.create_by }}</span>
                        </div>
                        <el-icon
                          v-if="store.selectedKnowledgeIds.includes(kb.doc_id)"
                          class="knowledge-check"
                        >
                          <Check />
                        </el-icon>
                      </div>
                    </template>
                    <el-empty
                      v-else
                      description="暂无知识库"
                      :image-size="40"
                    />
                  </div>
                </div>
              </el-popover>

              <!-- 模型选择器 (M-01) -->
              <el-popover
                placement="top-start"
                :width="320"
                trigger="click"
              >
                <template #reference>
                  <div
                    class="toolbar-selector"
                    title="选择模型"
                  >
                    <el-icon><Cpu /></el-icon>
                    <span>{{ currentModelDisplay }}</span>
                    <el-icon><CaretBottom /></el-icon>
                  </div>
                </template>
                <div class="model-popover">
                  <div class="model-popover-header">
                    选择模型
                  </div>
                  <template
                    v-for="(modelsGroup, providerName) in groupedModels"
                    :key="providerName"
                  >
                    <div class="model-provider-title">
                      {{ providerName }}
                    </div>
                    <div
                      v-for="model in modelsGroup"
                      :key="model.model_id"
                      class="model-item"
                      :class="{ 'is-selected': store.selectedModelId === model.model_id }"
                      @click="store.setSelectedModel(model.model_id)"
                    >
                      <el-icon><Cpu /></el-icon>
                      <span class="model-name-text">{{ model.model_name }}</span>
                      <el-tag
                        v-if="model.is_default"
                        size="small"
                        type="info"
                        effect="plain"
                      >
                        默认
                      </el-tag>
                      <el-tag
                        v-if="model.is_custom"
                        size="small"
                        type="warning"
                        effect="plain"
                      >
                        自定义
                      </el-tag>
                      <el-icon
                        v-if="store.selectedModelId === model.model_id"
                        class="model-check"
                      >
                        <Check />
                      </el-icon>
                    </div>
                  </template>
                  <div
                    class="model-popover-footer"
                    style="padding: 8px 12px; border-top: 1px solid #e8e0d4; margin-top: 8px;"
                  >
                    <el-button
                      link
                      type="primary"
                      size="small"
                      @click="handleManageModels"
                    >
                      管理模型
                    </el-button>
                  </div>
                </div>
              </el-popover>
            </div>

            <div class="toolbar-right">
              <!-- Context 详情按钮 -->
              <el-popover
                placement="top-end"
                :width="280"
                trigger="click"
              >
                <template #reference>
                  <div
                    class="context-detail-btn"
                    title="Context 详情"
                  >
                    <el-icon><Histogram /></el-icon>
                  </div>
                </template>
                <div class="context-popover">
                  <div class="context-popover-title">
                    Context window
                  </div>
                  <div class="context-popover-row">
                    {{ store.tokenStats?.context_window?.usage_percent || 0 }}% used ({{ 100 - (store.tokenStats?.context_window?.usage_percent || 0) }}% left)
                  </div>
                  <div class="context-popover-row">
                    {{ formatTokens(store.tokenStats?.context_window?.used_tokens || 0) }} / {{ formatTokens(store.tokenStats?.context_window?.max_tokens || 0) }} tokens used
                  </div>
                  <div class="context-popover-row">
                    Auto-compress at {{ formatTokens(store.tokenStats?.context_window?.auto_compress_at || 0) }} ({{ store.tokenStats?.context_window?.compress_threshold_pct || 50 }}%)
                  </div>
                  <div class="context-popover-row">
                    Estimated cost: ${{ store.tokenStats?.estimated_cost?.toFixed(4) || '0.0000' }}
                  </div>
                </div>
              </el-popover>

              <!-- 发送按钮 -->
              <el-button
                v-if="!isStreaming"
                class="send-btn"
                circle
                :disabled="!inputMessage.trim() && uploadedFiles.length === 0"
                @click="handleSend"
              >
                <el-icon><Top /></el-icon>
              </el-button>
              <el-button
                v-else
                class="send-btn stop-btn"
                circle
                @click="handleStopGeneration"
              >
                <div class="stop-icon" />
              </el-button>
            </div>
          </div>
        </div>
      </div>

      <!-- 右侧面板：AI 认知背景增强 -->
      <div
        v-if="showRightPanel"
        class="hermes-right-panel"
      >
        <div class="right-panel-header">
          <span class="right-panel-title">
            <el-icon><Setting /></el-icon>
            AI 认知背景增强
          </span>
          <el-tag
            size="small"
            type="info"
            effect="plain"
          >
            选填
          </el-tag>
        </div>

        <div class="right-panel-body">
          <!-- 上下文选择器 -->
          <ContextSelector
            v-model:context-config="store.contextConfig"
            :project-id="currentProjectId"
            @change="handleContextChange"
          />
        </div>

        <!-- 右侧面板切换按钮 (M-06 位置调整，挂靠左外侧) -->
        <div
          class="right-toggle"
          @click="showRightPanel = false"
        >
          <el-icon><ArrowRight /></el-icon>
        </div>
      </div>

      <!-- 右侧面板切换按钮（收起时，吸靠页面最右侧边缘） -->
      <div
        v-else
        class="right-toggle right-toggle-collapsed"
        @click="showRightPanel = true"
      >
        <el-icon><ArrowLeft /></el-icon>
      </div>
    </div>

    <!-- 弹窗 -->
    <SaveToDatabaseDialog
      v-model="showSaveDialog"
      :cases="store.generatedCases"
      :project-id="currentProjectId"
      @saved="handleSaved"
    />
    <el-dialog
      v-model="showExportDialog"
      title="选择导出格式"
      width="420px"
      :close-on-click-modal="false"
    >
      <div style="padding: 10px 0;">
        <el-radio-group
          v-model="exportFormat"
          style="display: flex; gap: 20px;"
        >
          <el-radio
            value="excel"
            size="large"
            border
          >
            <div style="display: flex; align-items: center; gap: 8px;">
              <el-icon
                :size="20"
                color="#217346"
              >
                <Document />
              </el-icon>
              <div>
                <div style="font-weight: 600;">
                  Excel (.xlsx)
                </div>
                <div style="font-size: 12px; color: var(--el-text-color-secondary);">
                  适用于表格查看和编辑
                </div>
              </div>
            </div>
          </el-radio>
          <el-radio
            value="xmind"
            size="large"
            border
          >
            <div style="display: flex; align-items: center; gap: 8px;">
              <el-icon
                :size="20"
                color="#F44336"
              >
                <Share />
              </el-icon>
              <div>
                <div style="font-weight: 600;">
                  Xmind (.xmind)
                </div>
                <div style="font-size: 12px; color: var(--el-text-color-secondary);">
                  适用于思维导图查看
                </div>
              </div>
            </div>
          </el-radio>
        </el-radio-group>
      </div>
      <template #footer>
        <el-button @click="showExportDialog = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="exportLoading"
          @click="confirmExport"
        >
          确认导出
        </el-button>
      </template>
    </el-dialog>

    <TestPointEditDialog
      v-model="testPointDialogVisible"
      :point-data="editingTestPoint"
      @save="handleSaveTestPoint"
    />
    
    <TestCaseEditDialog
      v-model="testCaseDialogVisible"
      :case-data="editingTestCase"
      @save="handleSaveTestCase"
    />
    
    <ModelManageDialog
      v-model="modelManageDialogVisible"
      @changed="handleModelConfigChanged"
    />
  </div>
</template>

<script setup>
/**
 * AI 测试用例生成主页面（Hermes WebUI 风格）
 * 功能描述：左侧历史会话分组列表 + 中间 Agent 对话区 + 右侧认知增强面板
 */
import { ref, computed, onMounted, nextTick, watch, onBeforeUnmount } from 'vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import {
  MagicStick, Plus, Setting, Document,
  Delete, Share, ArrowLeft, ArrowRight, Search, CaretBottom,
  Close, Star, Paperclip, Top, FolderOpened, Cpu, Check, Calendar, Histogram
} from '@element-plus/icons-vue'
import { useAITestCaseStore } from '@/store/AITestCase/aiTestCase'
import { exportCases, uploadAttachment, updateSessionTitle } from '@/api/AITestCase/aiGeneration'
import { fetchSSE } from '@/utils/sse'
import { marked } from 'marked'
import hljs from 'highlight.js'
import RichTextRenderer from '@/components/common/RichTextRenderer.vue'
import ContextSelector from './components/ContextSelector.vue'
  import SaveToDatabaseDialog from './components/SaveToDatabaseDialog.vue'
  import TestPointTodoCard from './components/TestPointTodoCard.vue'
  import TestCaseTodoCard from './components/TestCaseTodoCard.vue'
  import TestPointEditDialog from './components/TestPointEditDialog.vue'
  import TestCaseEditDialog from './components/TestCaseEditDialog.vue'
  import ModelManageDialog from './components/ModelManageDialog.vue'

  /**
   * 配置 marked 渲染器
   * 功能描述：设置 Markdown 解析选项和代码高亮
   */
marked.setOptions({
  breaks: true,
  gfm: true,
  highlight: function (code, lang) {
    const language = hljs.getLanguage(lang) ? lang : 'plaintext'
    return hljs.highlight(code, { language }).value
  }
})

const store = useAITestCaseStore()

/* ===== 状态 ===== */
const searchKeyword = ref('')
const isSidebarCollapsed = ref(false)
const showRightPanel = ref(true)
const inputMessage = ref('')
const isStreaming = ref(false)
const messages = ref([])
const uploadedFiles = ref([])
const hoveredFileIndex = ref(-1)
const messageContainerRef = ref(null)
const fileUploadRef = ref(null)
const showSaveDialog = ref(false)
const showExportDialog = ref(false)
const reviewLoading = ref(false)
const generateLoading = ref(false)
const exportLoading = ref(false)
const exportFormat = ref('excel')
let sseController = null

/* ===== 当前项目ID ===== */
const currentProjectId = computed(() => store.contextConfig.project_id)

/* ===== 会话标题内联编辑 ===== */
const editingSessionId = ref(null)
const editTitleValue = ref('')

  // 模型管理弹窗控制
  const modelManageDialogVisible = ref(false)
  const handleManageModels = () => {
    modelManageDialogVisible.value = true
  }
  const handleModelConfigChanged = () => {
    store.fetchAvailableModels()
  }

  // CRUD Diaglog 控制
  const testPointDialogVisible = ref(false)
  const editingTestPoint = ref(null)
  const editingTestPointIndex = ref(-1)

  const testCaseDialogVisible = ref(false)
  const editingTestCase = ref(null)
  const editingTestCaseIndex = ref(-1)

  /**
   * 打开新增测试点弹窗
   */
  const handleAddTestPoint = () => {
    editingTestPointIndex.value = -1
    editingTestPoint.value = null
    testPointDialogVisible.value = true
  }

  /**
   * 打开编辑测试点弹窗
   * 参数：
   *   index (number): 测试点在列表中的索引
   */
  const handleEditTestPoint = (index) => {
    editingTestPointIndex.value = index
    editingTestPoint.value = JSON.parse(JSON.stringify(store.testPoints[index]))
    testPointDialogVisible.value = true
  }

  /**
   * 保存测试点（仅更新会话态 store）
   * 参数：
   *   point (Object): 编辑后的测试点数据
   */
  const handleSaveTestPoint = (point) => {
    const newPoints = JSON.parse(JSON.stringify(store.testPoints))
    if (editingTestPointIndex.value > -1 && editingTestPointIndex.value < newPoints.length) {
      newPoints[editingTestPointIndex.value] = { ...newPoints[editingTestPointIndex.value], ...point }
    } else {
      newPoints.push(point)
    }
    store.setTestPoints(newPoints)
    ElMessage.success('测试点已保存至会话态')
    testPointDialogVisible.value = false
    editingTestPointIndex.value = -1
  }

  /**
   * 打开新增测试用例弹窗
   */
  const handleAddTestCase = () => {
    editingTestCaseIndex.value = -1
    editingTestCase.value = null
    testCaseDialogVisible.value = true
  }

  /**
   * 打开编辑测试用例弹窗
   * 参数：
   *   index (number): 用例在列表中的索引
   */
  const handleEditTestCase = (index) => {
    editingTestCaseIndex.value = index
    editingTestCase.value = JSON.parse(JSON.stringify(store.generatedCases[index]))
    testCaseDialogVisible.value = true
  }

  /**
   * 保存测试用例（仅更新会话态 store）
   * 参数：
   *   testCase (Object): 编辑后的用例数据
   */
  const handleSaveTestCase = (testCase) => {
    const newCases = JSON.parse(JSON.stringify(store.generatedCases))
    if (editingTestCaseIndex.value > -1 && editingTestCaseIndex.value < newCases.length) {
      newCases[editingTestCaseIndex.value] = { ...newCases[editingTestCaseIndex.value], ...testCase }
    } else {
      newCases.push(testCase)
    }
    store.setGeneratedCases(newCases)
    ElMessage.success('测试用例已保存至会话态')
    testCaseDialogVisible.value = false
    editingTestCaseIndex.value = -1
  }

/**
 * 当前选中模型显示名
 * 返回值 (Returns): string
 */
const currentModelDisplay = computed(() => {
  if (!store.selectedModelId) return '选择模型'
  const model = store.availableModels.find(m => m.model_id === store.selectedModelId)
  /* 截断过长的模型名 */
  const name = model?.model_name || store.selectedModelId
  return name.length > 24 ? name.slice(0, 24) + '…' : name
})

/**
 * 过滤后的分组会话列表
 * 返回值 (Returns): Object - 包含 today/yesterday/this_week/earlier 四个分组
 */
const filteredGroups = computed(() => {
  const groups = store.groupedSessionList
  if (!searchKeyword.value.trim()) return groups
  const kw = searchKeyword.value.trim().toLowerCase()
  const filterList = (list) => (list || []).filter(s =>
    (s.session_code || '').toLowerCase().includes(kw) ||
    (s.session_title || '').toLowerCase().includes(kw) ||
    (s.create_by || '').toLowerCase().includes(kw) ||
    (s.model_name || '').toLowerCase().includes(kw)
  )
  return {
    today: filterList(groups.today),
    yesterday: filterList(groups.yesterday),
    this_week: filterList(groups.this_week),
    earlier: filterList(groups.earlier)
  }
})

/**
 * 会话总数
 * 返回值 (Returns): number
 */
const totalSessionCount = computed(() => {
  const g = filteredGroups.value
  return (g.today?.length || 0) + (g.yesterday?.length || 0) +
    (g.this_week?.length || 0) + (g.earlier?.length || 0)
})

/**
 * 是否有流式消息正在输出
 * 返回值 (Returns): boolean
 */
const hasStreamingMsg = computed(() => messages.value.some(m => m.type === 'streaming'))

/* ===== 方法 ===== */

/**
 * 按提供商分组的模型列表
 * 返回值 (Returns): Object
 */
const groupedModels = computed(() => {
  const groups = {}
  store.availableModels.forEach(model => {
    const provider = model.provider_name || '其他'
    if (!groups[provider]) {
      groups[provider] = []
    }
    groups[provider].push(model)
  })
  return groups
})

/**
 * 获取会话标题
 * 参数 (Args):
 *   session (Object): 会话对象
 * 返回值 (Returns): string - 会话显示标题
 */
function getSessionTitle(session) {
  return session.session_title || session.session_code || `会话 #${session.session_id}`
}

/**
 * 双击进入会话标题编辑模式
 * 参数 (Args):
 *   session (Object): 会话对象
 */
function handleEditTitle(session) {
  editingSessionId.value = session.session_id
  editTitleValue.value = getSessionTitle(session)
}

/**
 * 保存会话标题编辑
 * 参数 (Args):
 *   session (Object): 会话对象
 */
async function handleSaveTitle(session) {
  const newTitle = editTitleValue.value.trim()
  editingSessionId.value = null
  if (!newTitle || newTitle === getSessionTitle(session)) return
  try {
    await updateSessionTitle(session.session_id, newTitle)
    session.session_title = newTitle
  } catch (err) {
    ElMessage.error('更新标题失败：' + (err.message || '未知错误'))
  }
}

/**
 * 格式化时间（仅时:分）
 * 参数 (Args):
 *   ts (Date|string): 时间戳
 * 返回值 (Returns): string - HH:mm 格式字符串
 */
function formatTime(ts) {
  if (!ts) return ''
  const d = ts instanceof Date ? ts : new Date(ts)
  return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`
}

/**
 * 格式化 Token 数量（千/百万缩写）
 * 参数 (Args):
 *   n (number): token 数量
 * 返回值 (Returns): string - 格式化后的字符串
 */
function formatTokens(n) {
  if (!n || n === 0) return '0'
  if (n >= 1000000) return (n / 1000000).toFixed(1) + 'M'
  if (n >= 1000) return (n / 1000).toFixed(1) + 'k'
  return String(n)
}

/**
 * 渲染 Markdown 内容为 HTML
 * 参数 (Args):
 *   content (string): Markdown 文本
 * 返回值 (Returns): string - 渲染后的 HTML
 */
function renderMarkdown(content) {
  if (!content) return ''
  try {
    return marked.parse(content)
  } catch {
    return content
  }
}

/**
 * 滚动消息容器到底部
 */
function scrollToBottom() {
  nextTick(() => {
    if (messageContainerRef.value) {
      messageContainerRef.value.scrollTop = messageContainerRef.value.scrollHeight
    }
  })
}

/**
 * 新建会话
 * 功能描述：重置当前会话状态，创建新会话，刷新分组列表
 */
async function handleStartNewSession() {
  store.resetSession()
  inputMessage.value = ''
  uploadedFiles.value = []
  messages.value = []

  try {
    await store.createSession({
      project_id: currentProjectId.value || null,
      context_config: { ...store.contextConfig }
    })
    /* 刷新分组列表 */
    await store.fetchGroupedSessionList({ project_id: currentProjectId.value })
  } catch (error) {
    ElMessage.error('创建会话失败：' + (error.message || '未知错误'))
  }
}

/**
   * 加载并映射会话文本消息
   * 参数 (Args):
   *   sessionId (number): 会话ID
   */
  async function loadSessionMessages(sessionId) {
    const res = await store.fetchSessionMessages(sessionId, { page_size: 100 })
    if (res && res.items) {
      messages.value = res.items.map(msg => {
        let type = 'text'
        if (msg.message_type === 'test-points') type = 'test-points'
        if (msg.message_type === 'generated-cases') type = 'generated-cases'
        return {
          role: msg.sender_role,
          type: type,
          content: msg.message_content,
          timestamp: msg.create_time || new Date()
        }
      })
      scrollToBottom()
    }
  }

  /**
   * 切换会话
   * 参数 (Args):
   *   session (Object): 目标会话对象
   */
  async function handleSwitchSession(session) {
    if (store.currentSessionId === session.session_id) return
    /* 中止当前 SSE */
    if (sseController) {
      sseController.abort()
      sseController = null
    }
    isStreaming.value = false
    messages.value = []
    uploadedFiles.value = []

    try {
      await store.fetchSessionDetail(session.session_id)
      /* 恢复附件 */
      uploadedFiles.value = normalizeAttachments(store.currentSession?.context_config?.attachments || [])
      /* 恢复历史文本消息 */
      await loadSessionMessages(session.session_id)
    hydrateMessagesFromSessionState()
    /* 刷新 token 统计 */
    store.fetchTokenStats(session.session_id)
  } catch {
    ElMessage.error('加载会话详情失败')
  }
}

/**
 * 删除会话
 * 参数 (Args):
 *   sessionId (number): 会话ID
 */
async function handleDeleteSession(sessionId) {
  try {
    await ElMessageBox.confirm('确定删除该会话及其所有数据？', '确认删除', { type: 'warning' })
    const res = await store.removeSession(sessionId)
    if (res.code === 200) {
      ElMessage.success('会话已删除')
      await store.fetchGroupedSessionList({ project_id: currentProjectId.value })
    }
  } catch {
    /* 用户取消 */
  }
}

/**
 * 归一化附件列表
 * 参数 (Args):
 *   attachments (Array): 原始附件列表
 * 返回值 (Returns): Array - 归一化后的附件对象数组
 */
function normalizeAttachments(attachments) {
  const normalized = (attachments || []).map(item => ({
    name: item.name || '',
    text: item.text || '',
    source_type: item.source_type || 'file',
    url: item.url || null,
    is_primary: !!item.is_primary
  }))
  if (normalized.length > 0 && !normalized.some(item => item.is_primary)) {
    normalized[0].is_primary = true
  }
  return normalized
}

/**
 * 构建附件上下文文本
 * 返回值 (Returns): string - 拼接后的附件上下文
 */
function buildAttachmentContext() {
  if (uploadedFiles.value.length === 0) return ''
  const parts = ['## 用户上传的参考材料\n']
  const primary = uploadedFiles.value.find(f => f.is_primary)
  const others = uploadedFiles.value.filter(f => !f.is_primary)
  if (primary) {
    parts.push(`### 主分析材料：${primary.name}`)
    parts.push(primary.text || '')
    parts.push('')
  }
  if (others.length > 0) {
    parts.push('### 辅助参考材料')
    others.forEach((att, i) => {
      parts.push(`#### 辅助材料 ${i + 1}：${att.name}`)
      parts.push(att.text || '')
      parts.push('')
    })
  }
  return parts.join('\n')
}

/**
 * 处理文件上传
 * 参数 (Args):
 *   file (Object): el-upload 的 file 对象
 */
async function handleFileUpload(file) {
  try {
    const res = await uploadAttachment([file.raw])
    if (res.code === 200 && res.data?.length > 0) {
      const parsed = res.data[0]
      uploadedFiles.value.push({
        name: parsed.name || file.name,
        text: parsed.text || '',
        source_type: 'file',
        url: null,
        is_primary: uploadedFiles.value.length === 0
      })
      syncAttachmentsToContext()
    }
  } catch (error) {
    ElMessage.error('文件上传失败：' + (error.message || '未知错误'))
  }
}

/**
 * 移除已上传文件
 * 参数 (Args):
 *   index (number): 文件索引
 */
function removeFile(index) {
  const wasPrimary = uploadedFiles.value[index]?.is_primary
  uploadedFiles.value.splice(index, 1)
  if (wasPrimary && uploadedFiles.value.length > 0) {
    uploadedFiles.value[0].is_primary = true
  }
  syncAttachmentsToContext()
}

/**
 * 设置主分析文件
 * 参数 (Args):
 *   index (number): 文件索引
 */
function setPrimaryFile(index) {
  uploadedFiles.value.forEach((f, i) => { f.is_primary = i === index })
  syncAttachmentsToContext()
}

/**
 * 同步附件到会话上下文配置
 */
async function syncAttachmentsToContext() {
  const attachments = normalizeAttachments(uploadedFiles.value)
  const attachmentContext = buildAttachmentContext()
  const mergedConfig = {
    ...store.contextConfig,
    attachments,
    attachment_context: attachmentContext
  }
  store.contextConfig = mergedConfig
  if (store.currentSessionId) {
    await store.updateSessionContext(store.currentSessionId, mergedConfig)
  }
}

/**
 * 切换知识库选中状态
 * 参数 (Args):
 *   docId (number): 知识库文档ID
 */
function toggleKnowledge(docId) {
  const ids = [...store.selectedKnowledgeIds]
  const idx = ids.indexOf(docId)
  if (idx >= 0) {
    ids.splice(idx, 1)
  } else {
    ids.push(docId)
  }
  store.setSelectedKnowledgeIds(ids)
}

/**
 * 快捷提示点击处理
 * 参数 (Args):
 *   prompt (string): 提示文本
 */
async function handleQuickPrompt(prompt) {
  /* 确保会话存在 */
  if (!store.currentSession) {
    await handleStartNewSession()
  }
  inputMessage.value = prompt
  await nextTick()
  handleSend()
}

/**
 * 发送消息并处理 SSE 流式响应
 * 功能描述：构建请求、添加用户消息、建立 SSE 连接、处理流式回复
 */
async function handleSend() {
  const hasMessage = inputMessage.value.trim().length > 0
  const hasAttachments = uploadedFiles.value.length > 0
  if ((!hasMessage && !hasAttachments) || isStreaming.value) return

  /* 确保会话存在 */
  if (!store.currentSession) {
    try {
      await store.createSession({
        project_id: currentProjectId.value || null,
        context_config: { ...store.contextConfig }
      })
      await store.fetchGroupedSessionList({ project_id: currentProjectId.value })
    } catch (error) {
      ElMessage.error('创建会话失败：' + (error.message || '未知错误'))
      return
    }
  }

  const userMsg = inputMessage.value.trim() || (hasAttachments ? '请根据上传的参考材料进行分析' : '')
  inputMessage.value = ''

  /* 添加用户消息 */
  messages.value.push({
    role: 'user',
    type: 'text',
    content: userMsg,
    timestamp: new Date()
  })

  /* 添加 AI 流式消息占位 */
  const aiMsgIndex = messages.value.length
  messages.value.push({
    role: 'assistant',
    type: 'streaming',
    content: '',
    timestamp: new Date(),
    tokenInfo: null
  })

  isStreaming.value = true
  scrollToBottom()

  /* 构建请求 */
  let url = ''
  let body = {}
  const attContext = buildAttachmentContext()
  const sessionId = store.currentSessionId
  const conversationId = store.currentSession?.langgraph_thread_id

  if (['init', 'extracting', 'reviewing'].includes(store.currentPhase)) {
    url = '/api/ai-testcase/generate/test-points'
    body = { session_id: sessionId, message: userMsg, conversation_id: conversationId || undefined, attachment_context: attContext || undefined }
  } else if (['confirmed', 'generating'].includes(store.currentPhase)) {
    url = `/api/ai-testcase/generate/cases/${sessionId}`
    body = {}
  } else {
    url = '/api/ai-testcase/chat'
    body = { session_id: sessionId, message: userMsg, conversation_id: conversationId || undefined, attachment_context: attContext || undefined }
  }

  sseController = fetchSSE(url, body, {
    onMessage: (chunk) => {
      messages.value[aiMsgIndex].content += chunk
      scrollToBottom()
    },
    onTestPoints: (testPoints) => {
      messages.value[aiMsgIndex].type = 'text'
      isStreaming.value = false
      messages.value.push({
        role: 'assistant',
        type: 'test-points',
        content: '',
        timestamp: new Date()
      })
      store.setTestPoints(testPoints)
      store.setPhase('reviewing')
    },
    onCases: (cases) => {
      messages.value[aiMsgIndex].type = 'text'
      isStreaming.value = false
      messages.value.push({
        role: 'assistant',
        type: 'generated-cases',
        content: '',
        timestamp: new Date()
      })
      store.setGeneratedCases(cases)
      store.setPhase('completed')
    },
    onSessionUpdate: (data) => {
      if (data?.langgraph_thread_id) {
        store.setLanggraphThreadId(data.langgraph_thread_id)
      }
      const newPhase = data?.current_phase || data?.status
      if (newPhase) store.setPhase(newPhase)
    },
    onDone: (endData) => {
      if (messages.value[aiMsgIndex]?.type === 'streaming') {
        messages.value[aiMsgIndex].type = 'text'
      }
      /* 填充 token 信息（来自 message_end 帧） */
      if (endData?.input_tokens || endData?.output_tokens) {
        messages.value[aiMsgIndex].tokenInfo = {
          input_tokens: endData.input_tokens || 0,
          output_tokens: endData.output_tokens || 0,
          estimated_cost: endData.estimated_cost || 0
        }
      }
      isStreaming.value = false
      /* 刷新 token 统计 */
      if (sessionId) store.fetchTokenStats(sessionId)
    },
    onError: (errMsg) => {
      messages.value[aiMsgIndex].content += `\n\n⚠️ 生成出错：${errMsg}`
      messages.value[aiMsgIndex].type = 'text'
      isStreaming.value = false
    }
  })
}

/**
 * 停止生成
 * 功能描述：中止 SSE 连接，标记最后一条消息为已完成
 */
function handleStopGeneration() {
  if (sseController) {
    sseController.abort()
    sseController = null
  }
  isStreaming.value = false
  const lastMsg = messages.value[messages.value.length - 1]
  if (lastMsg && lastMsg.type === 'streaming') {
    lastMsg.type = 'text'
    lastMsg.content += '\n\n[已手动停止生成]'
  }
}

/**
 * 根据会话状态恢复历史消息卡片
 * 功能描述：检查当前 store 中的测试点和用例数据，补充对应的嵌入面板消息
 */
function hydrateMessagesFromSessionState() {
  if (!store.currentSessionId || isStreaming.value) return
  const hasTestPointCard = messages.value.some(item => item.type === 'test-points')
  const hasGeneratedCasesCard = messages.value.some(item => item.type === 'generated-cases')
  const hasTestPoints = Array.isArray(store.testPoints) && store.testPoints.length > 0
  const hasGeneratedCases = Array.isArray(store.generatedCases) && store.generatedCases.length > 0

  if (hasTestPoints && ['reviewing', 'confirmed', 'generating'].includes(store.currentPhase) && !hasTestPointCard) {
    messages.value.push({ role: 'assistant', type: 'test-points', content: '', timestamp: new Date() })
  }
  if (hasGeneratedCases && ['generating', 'completed'].includes(store.currentPhase) && !hasGeneratedCasesCard) {
    messages.value.push({ role: 'assistant', type: 'generated-cases', content: '', timestamp: new Date() })
  }
  if (hasTestPoints || hasGeneratedCases) scrollToBottom()
}

/**
 * 上下文配置变更处理
 * 参数 (Args):
 *   config (Object): 新配置对象
 */
async function handleContextChange(config) {
  try {
    const mergedConfig = { ...store.contextConfig, ...config }
    store.contextConfig = mergedConfig
    if (store.currentSessionId) {
      await store.updateSessionContext(store.currentSessionId, mergedConfig)
    }
  } catch (error) {
    ElMessage.error('同步上下文配置失败：' + (error.message || '未知错误'))
  }
}

/**
 * 确认测试点
 * 参数 (Args):
 *   confirmedPoints (Array): 确认后的测试点列表
 */
async function handleConfirmTestPoints(confirmedPoints) {
  reviewLoading.value = true
  try {
    await store.confirmPoints(store.currentSessionId, confirmedPoints)
    store.setPhase('generating')
    await nextTick()
    /* 自动发送生成请求 */
    messages.value.push({ role: 'system', type: 'text', content: `已确认 ${confirmedPoints.length} 个测试点，开始生成测试用例...`, timestamp: new Date() })
    /* 触发生成用例 */
    inputMessage.value = '请开始生成测试用例'
    handleSend()
  } catch (error) {
    ElMessage.error('确认测试点失败：' + (error.message || '未知错误'))
  } finally {
    reviewLoading.value = false
  }
}

/**
 * 打开导出对话框
 */
function handleExport() {
  if (!store.generatedCases?.length) {
    ElMessage.warning('没有可导出的用例')
    return
  }
  showExportDialog.value = true
}

/**
 * 确认导出
 * 功能描述：调用导出接口，生成文件下载
 */
async function confirmExport() {
  const cases = store.generatedCases
  if (!cases?.length) return
  exportLoading.value = true
  try {
    const res = await exportCases({
      cases: cases,
      format: exportFormat.value,
      session_code: store.currentSession?.session_code || 'export'
    })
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
    ElMessage.success(`成功导出 ${cases.length} 条用例`)
    showExportDialog.value = false
  } catch (error) {
    ElMessage.error('导出失败：' + (error.message || '未知错误'))
  } finally {
    exportLoading.value = false
  }
}

/**
 * 保存完成回调
 */
function handleSaved() {
  ElMessage.success('用例入库成功')
}

/**
 * 初始化页面数据
 * 功能描述：并行加载分组列表、模型列表、知识库列表，恢复最近一次会话
 */
async function initializeSessionView() {
  /* 并行加载：分组列表、模型列表、知识库列表 */
  await Promise.all([
    store.fetchGroupedSessionList({ project_id: currentProjectId.value }),
    store.fetchAvailableModels(),
    store.fetchUserKnowledgeList()
  ])

  /* 恢复最近一次打开的会话 */
  const lastSessionId = store.getLastSessionId()
  if (!lastSessionId) return
  const allSessions = [
    ...(store.groupedSessionList.today || []),
    ...(store.groupedSessionList.yesterday || []),
    ...(store.groupedSessionList.this_week || []),
    ...(store.groupedSessionList.earlier || [])
  ]
  const matchedSession = allSessions.find(item => item.session_id === lastSessionId)
  if (!matchedSession) {
    store.clearLastSessionId(lastSessionId)
    return
  }
  try {
    await store.fetchSessionDetail(lastSessionId)
    uploadedFiles.value = normalizeAttachments(store.currentSession?.context_config?.attachments || [])
    /* 恢复历史文本消息 */
    await loadSessionMessages(lastSessionId)
    store.clearLastSessionId(lastSessionId)
  } catch (err) {
    console.error('恢复会话失败:', err)
    store.clearLastSessionId(lastSessionId)
  }
}

/* 监听阶段变化恢复卡片 */
watch(
  () => [store.currentPhase, store.testPoints.length, store.generatedCases.length, store.currentSessionId],
  () => hydrateMessagesFromSessionState(),
  { immediate: true }
)

onMounted(() => {
  initializeSessionView()
})

onBeforeUnmount(() => {
  if (sseController) {
    sseController.abort()
    sseController = null
  }
})
</script>

<style scoped>
/* ===== 全局布局 ===== */
.hermes-layout {
  display: flex;
  height: 100vh;
  width: 100%;
  background: #ffffff;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'PingFang SC', 'Microsoft YaHei', sans-serif;
  color: #3d3929;
  overflow: hidden;
}

/* ===== 左侧边栏 ===== */
.hermes-sidebar {
  width: 280px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  background: var(--hermes-bg, #f5f5f5);
  border-right: 1px solid #e8e0d4;
  overflow: hidden;
}

.sidebar-header {
  padding: 12px 14px;
}

.new-chat-btn {
  width: 100%;
  height: 36px !important;
  border-radius: 8px !important;
  border: 1px solid #d4cec4 !important;
  background: #f5f5f5 !important;
  color: #6b5e4b !important;
  font-size: 13px !important;
  font-weight: 500 !important;
  display: flex !important;
  align-items: center !important;
  justify-content: center !important;
  gap: 6px !important;
  transition: all 0.15s !important;
}
.new-chat-btn:hover {
  background: #f0ebe3 !important;
  border-color: #c4b9a8 !important;
}

.sidebar-search {
  padding: 0 14px 8px;
}
.sidebar-search :deep(.el-input__wrapper) {
  border-radius: 6px;
  background: #f0ebe3;
  box-shadow: none !important;
  border: 1px solid transparent;
}
.sidebar-search :deep(.el-input__wrapper:hover) {
  border-color: #d4cec4;
}

.sidebar-sessions {
  flex: 1;
  overflow-y: auto;
  padding: 0 8px 12px;
}
.sidebar-sessions::-webkit-scrollbar { width: 4px; }
.sidebar-sessions::-webkit-scrollbar-thumb { background: #d4cec4; border-radius: 2px; }

.session-group-label {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 12px 8px 4px;
  font-size: 12px;
  color: #9a8e7c;
  font-weight: 500;
  user-select: none;
}

.session-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 10px;
  margin: 1px 0;
  border-radius: 8px;
  cursor: pointer;
  transition: background 0.15s;
}
.session-item:hover {
  background: #f0ebe3;
}
.session-item.is-active {
  background: #e8e0d4;
}

.session-item-content {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.session-title {
  font-size: 13px;
  font-weight: 500;
  color: #3d3929;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.session-meta {
  font-size: 11px;
  color: #9a8e7c;
}

.session-delete {
  color: #c4b9a8;
  opacity: 0;
  transition: all 0.15s;
  flex-shrink: 0;
}
.session-item:hover .session-delete { opacity: 1; }
.session-delete:hover { color: #d45050; }

/* ===== 中间主区域 ===== */
.hermes-main {
  flex: 1;
  display: flex;
  min-width: 0;
  position: relative;
}

.hermes-chat-area {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-width: 0;
  background: #ffffff;
}

/* ===== 消息区域 ===== */
.chat-messages {
  flex: 1;
  overflow-y: auto;
  padding: 20px 40px;
  scroll-behavior: smooth;
}
.chat-messages::-webkit-scrollbar { width: 6px; }
.chat-messages::-webkit-scrollbar-thumb { background: #d4cec4; border-radius: 3px; }

/* 欢迎界面 */
.welcome-container {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 120px 24px 40px;
  text-align: center;
}
.welcome-icon {
  width: 72px;
  height: 72px;
  display: flex;
  align-items: center;
  justify-content: center;
  margin-bottom: 16px;
}
.welcome-title {
  font-size: 22px;
  font-weight: 700;
  color: #3d3929;
  margin-bottom: 8px;
}
.welcome-desc {
  font-size: 14px;
  color: #9a8e7c;
  margin-bottom: 40px;
}
.welcome-prompts {
  display: flex;
  flex-direction: column;
  gap: 8px;
  width: 100%;
  max-width: 480px;
}
.prompt-card {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 14px 18px;
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-radius: 10px;
  background: var(--hermes-bg, #f5f5f5);
  cursor: pointer;
  font-size: 14px;
  color: #6b5e4b;
  transition: all 0.15s;
}
.prompt-card:hover {
  background: #f0ebe3;
  border-color: #d4cec4;
}

/* 消息行 */
.msg-row { padding: 4px 0; }
.msg-row.is-system { padding: 6px 0; }

/* 系统消息 */
.system-msg {
  text-align: center;
  padding: 6px 0;
}
.system-msg span {
  font-size: 11px;
  color: #9a8e7c;
  background: #ede8e0;
  padding: 3px 12px;
  border-radius: 4px;
}

/* AI 消息 */
.ai-msg { padding: 6px 0 12px; }
.msg-header {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 6px;
}
.ai-avatar {
  width: 28px;
  height: 28px;
  border-radius: 6px;
  background: #e8e0d4;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.ai-avatar-letter {
  font-size: 14px;
  font-weight: 700;
  color: #6b5e4b;
}
.msg-name {
  font-size: 13px;
  font-weight: 600;
  color: #3d3929;
}
.msg-time {
  font-size: 11px;
  color: #b5a998;
}
.msg-body {
  padding-left: 36px;
}

/* 思考块 */
.thinking-block {
  margin-bottom: 8px;
}
.thinking-block :deep(.el-collapse) {
  border: none;
}
.thinking-block :deep(.el-collapse-item__header) {
  height: 32px;
  line-height: 32px;
  background: #ede8e0;
  border: none;
  border-radius: 6px;
  padding: 0 12px;
  font-size: 12px;
}
.thinking-block :deep(.el-collapse-item__wrap) {
  border: none;
  background: transparent;
}
.thinking-title {
  display: flex;
  align-items: center;
  gap: 6px;
  color: #c8956c;
  font-size: 12px;
  font-weight: 500;
}
.thinking-content {
  font-size: 12px;
  color: #9a8e7c;
  line-height: 1.6;
  padding: 8px 12px;
}

/* Markdown 渲染 */
.hermes-markdown {
  font-size: 14px;
  line-height: 1.7;
  color: #3d3929;
  word-break: break-word;
}
.hermes-markdown :deep(p) { margin: 0 0 10px; }
.hermes-markdown :deep(p:last-child) { margin-bottom: 0; }
.hermes-markdown :deep(h1),
.hermes-markdown :deep(h2),
.hermes-markdown :deep(h3),
.hermes-markdown :deep(h4) { margin: 14px 0 8px; font-weight: 700; color: #3d3929; }
.hermes-markdown :deep(h2) { font-size: 1.15em; border-bottom: 1px solid #e8e0d4; padding-bottom: 6px; }
.hermes-markdown :deep(ul),
.hermes-markdown :deep(ol) { margin: 6px 0 10px; padding-left: 20px; }
.hermes-markdown :deep(li) { margin: 3px 0; }
.hermes-markdown :deep(code) {
  font-family: 'Cascadia Code', 'Fira Code', Consolas, monospace;
  font-size: 12.5px;
  background: #ede8e0;
  padding: 2px 5px;
  border-radius: 3px;
  color: #c8956c;
}
.hermes-markdown :deep(pre) {
  margin: 8px 0;
  padding: 12px;
  background: var(--hermes-bg, #f5f5f5);
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-radius: 8px;
  overflow-x: auto;
}
.hermes-markdown :deep(pre code) {
  background: none;
  padding: 0;
  color: #3d3929;
}
.hermes-markdown :deep(blockquote) {
  margin: 8px 0;
  padding: 6px 12px;
  border-left: 3px solid #c8956c;
  background: var(--hermes-bg, #f5f5f5);
  color: #6b5e4b;
  border-radius: 0 6px 6px 0;
}
.hermes-markdown :deep(table) { border-collapse: collapse; margin: 10px 0; }
.hermes-markdown :deep(th),
.hermes-markdown :deep(td) { padding: 6px 12px; border: 1px solid var(--hermes-border, #e8e0d4); }
.hermes-markdown :deep(th) { background: var(--hermes-bg, #f5f5f5); font-weight: 600; }
.hermes-markdown :deep(strong) { font-weight: 700; color: #3d3929; }
.hermes-markdown :deep(a) { color: #c8956c; text-decoration: none; }
.hermes-markdown :deep(a:hover) { text-decoration: underline; }

/* 流式光标 */
.streaming-cursor {
  display: inline-block;
  width: 2px;
  height: 16px;
  background: #c8956c;
  margin-left: 2px;
  vertical-align: middle;
  animation: hermes-blink 1s step-start infinite;
}
@keyframes hermes-blink { 0%,100%{opacity:1} 50%{opacity:0} }

/* Token 信息 */
.token-info {
  font-size: 11px;
  color: #b5a998;
  margin-top: 6px;
  padding-top: 4px;
}

/* 工具调用 */
.tool-calls {
  margin: 8px 0;
}
.tool-call-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 10px;
  background: var(--hermes-bg, #f5f5f5);
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-radius: 6px;
  font-size: 12px;
  color: #6b5e4b;
  margin-bottom: 4px;
}
.tool-call-arg {
  color: #9a8e7c;
  font-style: italic;
}

/* 嵌入面板 */
.embedded-widget {
  margin: 8px 0 4px;
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-radius: 8px;
  overflow: hidden;
}

/* 用户消息 */
.user-msg {
  padding: 6px 0 12px;
}
.user-msg-header {
  display: flex;
  align-items: center;
  justify-content: flex-end;
  gap: 8px;
  margin-bottom: 6px;
}
.user-avatar {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  background: #c8956c;
  color: white;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  flex-shrink: 0;
}
.user-bubble {
  background: #ede8e0;
  border-radius: 10px;
  padding: 10px 16px;
  margin-left: auto;
  max-width: 80%;
  width: fit-content;
}
.user-text {
  font-size: 14px;
  line-height: 1.6;
  color: #3d3929;
  white-space: pre-wrap;
  word-break: break-word;
}

/* 思考指示器 */
.thinking-indicator {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 40px;
  color: #9a8e7c;
  font-size: 12px;
}
.thinking-dots { display: flex; gap: 3px; }
.thinking-dots span {
  width: 5px; height: 5px; border-radius: 50%; background: #c8956c;
  animation: hermes-bounce 1.4s infinite ease-in-out both;
}
.thinking-dots span:nth-child(1) { animation-delay: -0.32s; }
.thinking-dots span:nth-child(2) { animation-delay: -0.16s; }
@keyframes hermes-bounce { 0%,80%,100%{transform:scale(0)} 40%{transform:scale(1)} }

/* ===== 底部输入区域 ===== */
.chat-input-area {
  padding: 8px 40px 20px;
  flex-shrink: 0;
  background: #ffffff;
}

/* 文件标签 */
.file-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-bottom: 8px;
  padding: 8px 12px;
  background: var(--hermes-bg, #f5f5f5);
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-bottom: none;
  border-radius: 10px 10px 0 0;
}
.file-tag {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  background: #ede8e0;
  border-radius: 6px;
  font-size: 12px;
  color: #6b5e4b;
  position: relative;
  transition: all 0.15s;
}
.file-tag.is-primary {
  background: #e0d5c4;
  border: 1px solid #c8956c;
}
.file-tag-name {
  max-width: 120px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.file-tag-close {
  cursor: pointer;
  color: #9a8e7c;
  font-size: 12px;
}
.file-tag-close:hover { color: #d45050; }
.file-tag-primary {
  cursor: pointer;
  color: #c8956c;
  font-size: 12px;
}
.primary-badge {
  margin-left: 4px;
  font-size: 10px !important;
}

/* 输入框 */
.input-wrapper {
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-radius: 10px 10px 0 0;
  border-bottom: none;
  background: var(--hermes-bg, #f5f5f5);
  overflow: hidden;
}
.file-tags + .input-wrapper {
  border-radius: 0;
  border-top: none;
  border-bottom: none;
}
.hermes-textarea :deep(.el-textarea__inner) {
  border: none !important;
  box-shadow: none !important;
  background: transparent;
  padding: 12px 16px;
  font-size: 14px;
  color: #3d3929;
  resize: none;
  line-height: 1.5;
}
.hermes-textarea :deep(.el-textarea__inner::placeholder) {
  color: #b5a998;
}

/* 底部工具栏 */
.input-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 8px 16px;
  background: var(--hermes-bg, #f5f5f5);
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-top: none;
  border-radius: 0 0 10px 10px;
}

.toolbar-left {
  display: flex;
  align-items: center;
  gap: 4px;
}

.toolbar-icon {
  font-size: 18px;
  color: #9a8e7c;
  cursor: pointer;
  padding: 4px;
  border-radius: 4px;
  transition: color 0.15s;
}
.toolbar-icon:hover { color: #6b5e4b; }

.toolbar-divider {
  width: 1px;
  height: 16px;
  background: #d4cec4;
  margin: 0 6px;
}

.toolbar-selector {
  display: flex;
  align-items: center;
  gap: 4px;
  padding: 4px 8px;
  border-radius: 6px;
  font-size: 12px;
  color: #6b5e4b;
  cursor: pointer;
  transition: background 0.15s;
  user-select: none;
}
.toolbar-selector:hover {
  background: #ede8e0;
}

.toolbar-right {
  display: flex;
  align-items: center;
  gap: 8px;
}

.context-detail-btn {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 28px;
  height: 28px;
  border-radius: 50%;
  cursor: pointer;
  color: #9a8e7c;
  transition: all 0.15s;
}
.context-detail-btn:hover {
  background: #ede8e0;
  color: #6b5e4b;
}

.send-btn {
  width: 32px !important;
  height: 32px !important;
  background: #c8b8a0 !important;
  border: none !important;
  color: white !important;
  transition: all 0.15s !important;
}
.send-btn:hover:not(:disabled) {
  background: #b5a28a !important;
}
.send-btn:disabled {
  opacity: 0.4 !important;
}
.send-btn.stop-btn {
  background: #d45050 !important;
}
.stop-icon {
  width: 10px;
  height: 10px;
  background: white;
  border-radius: 2px;
}

/* ===== 知识库弹窗 ===== */
.knowledge-popover-header,
.model-popover-header {
  font-size: 13px;
  font-weight: 600;
  color: #3d3929;
  padding-bottom: 8px;
  border-bottom: 1px solid #e8e0d4;
  margin-bottom: 8px;
}
.knowledge-list {
  max-height: 280px;
  overflow-y: auto;
}
.knowledge-item,
.model-item {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 8px 10px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 13px;
  color: #3d3929;
  transition: background 0.15s;
}
.knowledge-item:hover,
.model-item:hover {
  background: #ffffff;
}
.knowledge-item.is-selected,
.model-item.is-selected {
  background: #ede8e0;
}
.knowledge-item-info {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
}
.knowledge-item-name {
  font-size: 13px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.knowledge-item-meta {
  font-size: 11px;
  color: #9a8e7c;
}
.knowledge-check,
.model-check {
  color: #c8956c;
  flex-shrink: 0;
}

/* ===== Context 弹窗 ===== */
.context-popover-title {
  font-size: 13px;
  font-weight: 700;
  color: #3d3929;
  margin-bottom: 8px;
}
.context-popover-row {
  font-size: 12px;
  color: #6b5e4b;
  line-height: 1.8;
}

/* ===== 右侧面板 ===== */
.hermes-right-panel {
  width: 380px;
  flex-shrink: 0;
  display: flex;
  flex-direction: column;
  border-left: 1px solid #e8e0d4;
  background: var(--hermes-bg, #f5f5f5);
  overflow-y: auto;
}
.hermes-right-panel::-webkit-scrollbar { width: 4px; }
.hermes-right-panel::-webkit-scrollbar-thumb { background: #d4cec4; border-radius: 2px; }

.right-panel-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 16px 20px;
  border-bottom: 1px solid #e8e0d4;
  position: sticky;
  top: 0;
  background: var(--hermes-bg, #f5f5f5);
  z-index: 10;
}
.right-panel-title {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  font-weight: 600;
  color: #3d3929;
}

.right-panel-body {
  padding: 16px 20px;
  flex: 1;
}

.right-panel-section {
  padding: 0 20px 16px;
}

.right-panel-actions {
  padding: 12px 20px;
  border-top: 1px solid #e8e0d4;
  display: flex;
  gap: 8px;
}

/* 右侧面板切换按钮 */
.right-toggle {
  position: absolute;
  left: -16px;
  top: 50%;
  transform: translateY(-50%);
  width: 20px;
  height: 40px;
  background: var(--hermes-bg, #f5f5f5);
  border: 1px solid var(--hermes-border, #e8e0d4);
  border-right: none;
  border-radius: 6px 0 0 6px;
  display: flex;
  align-items: center;
  justify-content: center;
  cursor: pointer;
  color: #9a8e7c;
  z-index: 20;
  transition: all 0.15s;
}
.right-toggle-collapsed { position: fixed; right: 0; left: auto; top: 50%; border-right: 1px solid var(--hermes-border, #e8e0d4); border-left: 1px solid var(--hermes-border, #e8e0d4); border-radius: 6px 0 0 6px; }
  .right-toggle:hover {
  background: #ede8e0;
  color: #6b5e4b;
}
</style>


