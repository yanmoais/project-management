<template>
  <div class="agent-chat-panel">
    <!-- 消息列表区域 -->
    <div
      ref="messageContainerRef"
      class="chat-messages"
    >
      <!-- 欢迎引导（无消息时显示） -->
      <div v-if="messages.length === 0" class="chat-welcome">
        <div class="welcome-icon">
          <el-icon :size="40" color="var(--el-color-primary)"><MagicStick /></el-icon>
        </div>
        <div class="welcome-title">AI 测试用例助手</div>
        <div class="welcome-desc">描述你的测试需求，我将帮你提取测试点并生成用例</div>
      </div>

      <div
        v-for="(msg, index) in messages"
        :key="index"
        class="chat-message-row"
        :class="[msg.role === 'user' ? 'is-user' : 'is-ai', msg.role === 'system' ? 'is-system' : '']"
      >
        <!-- 系统提示消息 -->
        <div v-if="msg.role === 'system'" class="system-divider">
          <span class="system-text">{{ msg.content }}</span>
        </div>

        <!-- AI 消息：头像在左，内容靠左 -->
        <template v-else-if="msg.role === 'assistant'">
          <div class="message-bubble-row ai-row">
            <div class="message-avatar">
              <el-icon :size="18" class="vscode-icon-ai"><MagicStick /></el-icon>
            </div>
            <div class="message-bubble-wrapper">
              <div class="message-author">AI 测试助手</div>
              <div class="message-bubble ai-bubble">
                <div
                  v-if="msg.type === 'text'"
                  class="vscode-markdown"
                  v-html="renderMarkdown(msg.content)"
                />
                <div v-if="msg.type === 'streaming'" class="vscode-markdown streaming">
                  <span v-html="renderMarkdown(msg.content)" />
                  <span class="streaming-cursor" />
                </div>
                <!-- 测试点区域 -->
                <div v-if="msg.type === 'test-points'" class="vscode-embedded-widget">
                  <slot name="test-points-review" />
                </div>
                <div v-if="msg.type === 'generated-cases'" class="vscode-embedded-widget">
                  <slot name="generated-cases" />
                </div>
              </div>
            </div>
          </div>
        </template>

        <!-- 用户消息：头像在右，内容靠右 -->
        <template v-else-if="msg.role === 'user'">
          <div class="message-bubble-row user-row">
            <div class="message-bubble-wrapper user-wrapper">
              <div class="message-author user-author">你</div>
              <div class="message-bubble user-bubble">
                <div class="message-text">{{ msg.content }}</div>
              </div>
            </div>
            <div class="message-avatar">
              <el-icon :size="18" class="vscode-icon-user"><User /></el-icon>
            </div>
          </div>
        </template>
      </div>

      <!-- 加载指示器 -->
      <div v-if="isStreaming && !hasStreamingMsg" class="chat-thinking">
        <div class="thinking-dots">
          <span /><span /><span />
        </div>
        <span class="thinking-label">正在思考...</span>
      </div>
    </div>

    <!-- 底部输入区域 -->
    <div class="chat-input-area">
      <!-- 快捷操作提示 -->
      <div v-if="quickActions.length > 0 && !isStreaming" class="quick-actions">
        <el-button
          v-for="action in quickActions"
          :key="action.key"
          text
          class="quick-action-btn"
          :disabled="action.disabled"
          @click="handleQuickAction(action)"
        >
          <el-icon><component :is="action.icon" /></el-icon>
          {{ action.label }}
        </el-button>
      </div>

      <!-- 附件管理面板（上传文件 + 添加链接） -->
      <AttachmentPanel v-model="parsedAttachments" />

      <!-- 输入框 -->
      <div class="input-wrapper">
        <el-input
          v-model="inputMessage"
          type="textarea"
          :autosize="{ minRows: 4, maxRows: 10 }"
          placeholder="向 AI 测试助手提问..."
          :disabled="isStreaming"
          resize="none"
          class="chat-textarea"
          @keydown.enter.exact.prevent="handleSend"
        />

        <div class="input-bottom-bar">
          <div class="input-bottom-left">
            <el-tag v-if="parsedAttachments.length > 0" size="small" type="success" effect="plain">
              已添加 {{ parsedAttachments.length }} 个参考材料
            </el-tag>
          </div>

          <el-button
            v-if="!isStreaming"
            class="send-btn"
            :disabled="!inputMessage.trim() && parsedAttachments.length === 0"
            @click="handleSend"
          >
            <el-icon><Top /></el-icon>
          </el-button>
          <el-button
            v-else
            class="send-btn stop-btn"
            @click="handleStopGeneration"
          >
            <div class="stop-square"></div>
          </el-button>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * Agent 对话面板组件
 * 功能描述：核心对话交互面板，支持 SSE 流式输出，并在对话流中内嵌测试点审核和用例展示
 * 参数：
 *   sessionId (Number): 当前会话ID
 *   conversationId (String): Dify 对话ID
 *   phase (String): 当前阶段
 * 事件：
 *   test-points-extracted: 测试点提取完成
 *   cases-generated: 用例生成完成
 *   phase-change: 阶段变更
 */
import { ref, computed, nextTick, watch } from 'vue'
import { User, MagicStick, Plus, Top, Close, Document, Promotion, EditPen } from '@element-plus/icons-vue'
import { fetchSSE } from '@/utils/sse'
import { marked } from 'marked'
import hljs from 'highlight.js'
import 'highlight.js/styles/github.css'
import AttachmentPanel from './AttachmentPanel.vue'

/**
 * 配置 marked 渲染器
 * 使用 highlight.js 进行代码高亮
 */
marked.setOptions({
  breaks: true,
  gfm: true,
  highlight: function (code, lang) {
    const language = hljs.getLanguage(lang) ? lang : 'plaintext'
    return hljs.highlight(code, { language }).value
  }
})

const props = defineProps({
  sessionId: {
    type: Number,
    default: null
  },
  conversationId: {
    type: String,
    default: ''
  },
  sessionContextConfig: {
    type: Object,
    default: () => ({})
  },
  phase: {
    type: String,
    default: 'init'
  }
})

const emit = defineEmits(['test-points-extracted', 'cases-generated', 'phase-change', 'sync-context-config'])

/* 消息列表 */
const messages = ref([])
/* 输入消息 */
const inputMessage = ref('')
/* 是否正在流式输出 */
const isStreaming = ref(false)
/* 消息容器引用 */
const messageContainerRef = ref(null)
/* 已解析的附件列表（文件+链接解析后的文本结果） */
const parsedAttachments = ref([])
/* 是否正在根据会话上下文回填附件 */
const hydratingAttachments = ref(false)
/* SSE 控制器 */
let sseController = null

/**
 * 归一化附件列表
 * 参数：
 *   attachments (Array): 原始附件列表
 * 返回：
 *   Array: 归一化后的附件列表
 */
function normalizeAttachments(attachments) {
  const normalized = (attachments || []).map(item => ({
    attachment_id: item.attachment_id,
    name: item.name || '',
    text: item.text || '',
    source_type: item.source_type || 'file',
    url: item.url || null,
    is_primary: !!item.is_primary
  }))
  if (normalized.length > 0 && !normalized.some(item => item.is_primary)) {
    normalized[0].is_primary = true
  }
  let primaryLocked = false
  normalized.forEach(item => {
    if (item.is_primary && !primaryLocked) {
      primaryLocked = true
      return
    }
    if (item.is_primary && primaryLocked) {
      item.is_primary = false
    }
  })
  return normalized
}

/**
 * 是否允许直接触发生成测试用例
 * 返回：boolean
 */
const canGenerateCases = computed(() => {
  return ['reviewing', 'generating', 'completed'].includes(props.phase)
})

/**
 * 构建附件上下文文本
 * 将已解析的附件合并为一段结构化文本
 * 返回：string
 */
function buildAttachmentContext() {
  if (parsedAttachments.value.length === 0) return ''
  const parts = ['## 用户上传的参考材料\n']
  const attachments = normalizeAttachments(parsedAttachments.value)
  const primaryAttachment = attachments.find(item => item.is_primary)
  const otherAttachments = attachments.filter(item => !item.is_primary)

  if (primaryAttachment) {
    const label = primaryAttachment.source_type === 'url' ? '链接' : '文件'
    const urlInfo = primaryAttachment.url ? `（${primaryAttachment.url}）` : ''
    parts.push(`### 主分析材料：${label} - ${primaryAttachment.name}${urlInfo}`)
    parts.push('以下内容是本轮分析时优先参考的核心材料：')
    parts.push(primaryAttachment.text || '')
    parts.push('')
  }

  if (otherAttachments.length > 0) {
    parts.push('### 辅助参考材料')
    otherAttachments.forEach((att, i) => {
      const label = att.source_type === 'url' ? '链接' : '文件'
      const urlInfo = att.url ? `（${att.url}）` : ''
      parts.push(`#### 辅助材料 ${i + 1}：${label} - ${att.name}${urlInfo}`)
      parts.push(att.text || '')
      parts.push('')
    })
  }
  return parts.join('\n')
}

/**
 * 从当前会话上下文回填附件列表
 */
function hydrateAttachmentsFromSession() {
  hydratingAttachments.value = true
  parsedAttachments.value = normalizeAttachments(props.sessionContextConfig?.attachments || [])
  nextTick(() => {
    hydratingAttachments.value = false
  })
}

/**
 * 快捷操作列表 — 根据当前阶段动态切换
 * 返回：Array
 */
const quickActions = computed(() => {
  switch (props.phase) {
    case 'init':
      return [
        { key: 'extract', label: '提取测试点', icon: MagicStick, disabled: false },
        { key: 'generate_cases', label: '生成测试用例', icon: Promotion, disabled: false },
        { key: 'custom', label: '自定义描述', icon: EditPen, disabled: false }
      ]
    case 'reviewing':
      return [
        { key: 'generate_cases', label: '生成测试用例', icon: Promotion, disabled: false },
        { key: 'add_boundary', label: '补充边界测试点', icon: MagicStick, disabled: false },
        { key: 'add_exception', label: '补充异常测试点', icon: MagicStick, disabled: false }
      ]
    case 'completed':
      return [
        { key: 'generate_cases', label: '再次生成用例', icon: Promotion, disabled: false },
        { key: 'more_scenarios', label: '补充更多场景', icon: MagicStick, disabled: false },
        { key: 'refine', label: '优化已有用例', icon: EditPen, disabled: false }
      ]
    default:
      return []
  }
})

/**
 * 快捷操作处理
 * 参数：
 *   action (Object): 快捷操作对象
 */
function handleQuickAction(action) {
  switch (action.key) {
    case 'extract':
      inputMessage.value = '请根据已配置的上下文，提取测试点'
      handleSend()
      break
    case 'generate_cases':
      handleGenerateCases()
      break
    case 'add_boundary':
      inputMessage.value = '请补充边界值测试点'
      handleSend()
      break
    case 'add_exception':
      inputMessage.value = '请补充异常场景测试点'
      handleSend()
      break
    case 'more_scenarios':
      inputMessage.value = '请补充更多测试场景'
      handleSend()
      break
    case 'refine':
      inputMessage.value = '请优化已有用例的测试步骤和预期结果'
      handleSend()
      break
    case 'custom':
      inputMessage.value = '请根据以下自定义描述生成测试用例：'
      break
    default:
      break
  }
}

/**
 * 直接触发生成测试用例
 */
function handleGenerateCases() {
  if (isStreaming.value || !props.sessionId) return
  if (!canGenerateCases.value) {
    addSystemMessage('请先提取并确认测试点，再生成测试用例')
    return
  }

  const userMsg = '请开始生成测试用例'
  messages.value.push({
    role: 'user',
    type: 'text',
    content: userMsg,
    timestamp: new Date()
  })

  const aiMsgIndex = messages.value.length
  messages.value.push({
    role: 'assistant',
    type: 'streaming',
    content: '',
    renderedContent: '',
    timestamp: new Date()
  })

  isStreaming.value = true
  scrollToBottom()

  sseController = fetchSSE(`/api/ai-testcase/generate/cases/${props.sessionId}`, {}, {
    onMessage: (chunk) => {
      messages.value[aiMsgIndex].content += chunk
      scrollToBottom()
    },
    onTestPoints: (testPoints) => {
      messages.value[aiMsgIndex].type = 'text'
      messages.value.push({
        role: 'assistant',
        type: 'test-points',
        content: '',
        timestamp: new Date()
      })
      emit('test-points-extracted', testPoints)
      emit('phase-change', 'reviewing')
    },
    onCases: (cases) => {
      messages.value[aiMsgIndex].type = 'text'
      messages.value.push({
        role: 'assistant',
        type: 'generated-cases',
        content: '',
        timestamp: new Date()
      })
      emit('cases-generated', cases)
      emit('phase-change', 'completed')
    },
    onSessionUpdate: (data) => {
      if (data?.status) {
        emit('phase-change', data.status)
      }
    },
    onDone: () => {
      if (messages.value[aiMsgIndex]?.type === 'streaming') {
        messages.value[aiMsgIndex].type = 'text'
      }
      isStreaming.value = false
    },
    onError: (errMsg) => {
      messages.value[aiMsgIndex].content += `\n\n⚠️ 生成出错：${errMsg}`
      messages.value[aiMsgIndex].type = 'text'
      isStreaming.value = false
    }
  })
}

/**
 * 发送消息并处理 SSE 流式响应
 */
async function handleSend() {
  const hasMessage = inputMessage.value.trim().length > 0
  const hasAttachments = parsedAttachments.value.length > 0
  if ((!hasMessage && !hasAttachments) || isStreaming.value) return
  if (!props.sessionId) return

  /* 若只有附件没有消息，自动补充一个默认提示 */
  const userMsg = inputMessage.value.trim() || (hasAttachments ? '请根据上传的参考材料进行分析' : '')
  inputMessage.value = ''

  /* 添加用户消息气泡 */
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
    renderedContent: '',
    timestamp: new Date()
  })

  isStreaming.value = true
  scrollToBottom()

  /* 根据当前阶段构建请求参数 */
  let url = ''
  let body = {}
  const attContext = buildAttachmentContext()

  if (props.phase === 'init' || props.phase === 'extracting') {
    /* 阶段1：提取测试点 */
    url = `/api/ai-testcase/generate/test-points`
    body = { session_id: props.sessionId, message: userMsg, conversation_id: props.conversationId || undefined, attachment_context: attContext || undefined }
  } else if (props.phase === 'reviewing') {
    /* 审核阶段：用户补充或调整测试点，仍走测试点提取接口 */
    url = `/api/ai-testcase/generate/test-points`
    body = { session_id: props.sessionId, message: userMsg, conversation_id: props.conversationId || undefined, attachment_context: attContext || undefined }
  } else if (props.phase === 'generating') {
    /* 阶段2：生成用例，后端仅需 session_id 路径参数，无需请求体 */
    url = `/api/ai-testcase/generate/cases/${props.sessionId}`
    body = {}
  } else {
    /* 已完成或其他：通用对话 */
    url = `/api/ai-testcase/chat`
    body = { session_id: props.sessionId, message: userMsg, conversation_id: props.conversationId || undefined, attachment_context: attContext || undefined }
  }

  /* SSE 流式请求 */
  sseController = fetchSSE(url, body, {
    onMessage: (chunk) => {
      messages.value[aiMsgIndex].content += chunk
      scrollToBottom()
    },
    onTestPoints: (testPoints) => {
      /* 阶段1完成，切入测试点审核 */
      messages.value[aiMsgIndex].type = 'text'
      messages.value.push({
        role: 'assistant',
        type: 'test-points',
        content: '',
        timestamp: new Date()
      })
      emit('test-points-extracted', testPoints)
      emit('phase-change', 'reviewing')
    },
    onCases: (cases) => {
      /* 阶段2完成，展示生成结果 */
      messages.value[aiMsgIndex].type = 'text'
      messages.value.push({
        role: 'assistant',
        type: 'generated-cases',
        content: '',
        timestamp: new Date()
      })
      emit('cases-generated', cases)
      emit('phase-change', 'completed')
    },
    onSessionUpdate: (data) => {
      /* 会话信息更新 */
      if (data?.status) {
        emit('phase-change', data.status)
      }
    },
    onDone: () => {
      if (messages.value[aiMsgIndex]?.type === 'streaming') {
        messages.value[aiMsgIndex].type = 'text'
      }
      isStreaming.value = false
    },
    onError: (errMsg) => {
      messages.value[aiMsgIndex].content += `\n\n⚠️ 生成出错：${errMsg}`
      messages.value[aiMsgIndex].type = 'text'
      isStreaming.value = false
    }
  })
}

/**
 * 停止当前生成
 */
function handleStopGeneration() {
  if (sseController) {
    sseController.abort()
    sseController = null
  }
  isStreaming.value = false

  /* 将最后一条流式消息改为文本 */
  const lastMsg = messages.value[messages.value.length - 1]
  if (lastMsg && lastMsg.type === 'streaming') {
    lastMsg.type = 'text'
    lastMsg.content += '\n\n[已手动停止生成]'
  }
}

/**
 * 判断当前是否存在流式消息（防止重复显示加载指示器）
 * 返回：boolean
 */
const hasStreamingMsg = computed(() => {
  return messages.value.some(m => m.type === 'streaming')
})

/**
 * 渲染 Markdown 内容为 HTML
 * 参数：
 *   content (string): Markdown 文本
 * 返回：string — 渲染后的 HTML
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
 * 滚动到底部
 */
function scrollToBottom() {
  nextTick(() => {
    if (messageContainerRef.value) {
      messageContainerRef.value.scrollTop = messageContainerRef.value.scrollHeight
    }
  })
}

/**
 * 格式化时间
 * 参数：
 *   time (Date): 时间对象
 * 返回：string
 */
function formatTime(time) {
  if (!time) return ''
  const d = new Date(time)
  const hours = String(d.getHours()).padStart(2, '0')
  const mins = String(d.getMinutes()).padStart(2, '0')
  return `${hours}:${mins}`
}

/**
 * 添加系统消息
 * 参数：
 *   content (string): 消息内容
 */
function addSystemMessage(content) {
  messages.value.push({
    role: 'system',
    type: 'text',
    content,
    timestamp: new Date()
  })
  scrollToBottom()
}

/* 监听会话切换，重置消息 */
watch(() => props.sessionId, (newId, oldId) => {
  if (newId !== oldId) {
    messages.value = []
    inputMessage.value = ''
    isStreaming.value = false
    if (sseController) {
      sseController.abort()
      sseController = null
    }
    hydrateAttachmentsFromSession()
  }
})

watch(() => props.sessionContextConfig, () => {
  hydrateAttachmentsFromSession()
}, { deep: true, immediate: true })

watch(parsedAttachments, (newAttachments) => {
  if (hydratingAttachments.value || !props.sessionId) {
    return
  }

  const normalizedAttachments = normalizeAttachments(newAttachments)
  const attachmentContext = buildAttachmentContext()
  emit('sync-context-config', {
    attachments: normalizedAttachments,
    attachment_context: attachmentContext
  })
}, { deep: true })

/* 暴露方法给父组件 */
defineExpose({
  addSystemMessage,
  messages
})
</script>
