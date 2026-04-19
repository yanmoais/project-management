/**
 * SSE 流式请求封装
 * 用于 AI 测试用例生成平台的流式通信
 * 支持心跳检测、事件 ID 跟踪和断线自动重连
 */

/** 默认重连配置 */
const DEFAULT_RECONNECT_OPTIONS = {
  /** 最大重连次数 */
  maxRetries: 3,
  /** 初始重连延迟（毫秒） */
  baseDelay: 2000,
  /** 最大重连延迟（毫秒） */
  maxDelay: 15000,
  /** 心跳超时判定阈值（毫秒），超过该时间未收到任何事件视为连接断开 */
  heartbeatTimeout: 45000,
}

/**
 * 发起 SSE 流式请求（支持心跳检测与断线重连）
 * 参数：
 *   url (string): 请求地址
 *   body (object): 请求体
 *   callbacks (object): 回调函数集合
 *     onMessage(content, conversationId): 文本流式内容回调
 *     onTestPoints(testPoints): 测试点提取完成回调
 *     onCases(cases): 用例生成完成回调
 *     onSessionUpdate(data): 会话信息更新回调
 *     onHeartbeat(timestamp): 心跳事件回调（可选）
 *     onDone(): 流结束回调
 *     onError(message): 错误回调
 *     onReconnect(attempt, maxRetries): 重连尝试回调（可选）
 *   reconnectOptions (object): 重连配置（可选）
 * 返回：
 *   AbortController: 用于取消请求
 */
export function fetchSSE(url, body, callbacks, reconnectOptions = {}) {
  const { onMessage, onTestPoints, onCases, onSessionUpdate, onHeartbeat, onDone, onError, onReconnect } = callbacks
  const controller = new AbortController()
  const opts = { ...DEFAULT_RECONNECT_OPTIONS, ...reconnectOptions }

  /** 记录最后收到的事件 ID，用于断线恢复 */
  let lastEventId = null
  /** 重连次数 */
  let retryCount = 0
  /** 心跳超时计时器 */
  let heartbeatTimer = null
  /** 是否已被手动中止 */
  let aborted = false

  controller.signal.addEventListener('abort', () => {
    aborted = true
    clearHeartbeatTimer()
  })

  /** 清理心跳计时器 */
  function clearHeartbeatTimer() {
    if (heartbeatTimer) {
      clearTimeout(heartbeatTimer)
      heartbeatTimer = null
    }
  }

  /** 重置心跳计时器 */
  function resetHeartbeatTimer() {
    clearHeartbeatTimer()
    heartbeatTimer = setTimeout(() => {
      if (!aborted) {
        /* 心跳超时，尝试重连 */
        attemptReconnect()
      }
    }, opts.heartbeatTimeout)
  }

  /** 指数退避延迟计算 */
  function getReconnectDelay() {
    const delay = Math.min(opts.baseDelay * Math.pow(2, retryCount), opts.maxDelay)
    /* 添加随机抖动 */
    return delay + Math.random() * 1000
  }

  /** 尝试重连 */
  function attemptReconnect() {
    if (aborted || retryCount >= opts.maxRetries) {
      onError?.(`连接中断，已重试 ${retryCount} 次仍失败`)
      onDone?.()
      return
    }
    retryCount++
    onReconnect?.(retryCount, opts.maxRetries)
    const delay = getReconnectDelay()
    setTimeout(() => {
      if (!aborted) {
        doFetch()
      }
    }, delay)
  }

  /** 执行实际请求 */
  function doFetch() {
    const token = localStorage.getItem('token')
    const headers = {
      'Content-Type': 'application/json'
    }
    if (token && token !== 'undefined' && token !== 'null') {
      headers.Authorization = `Bearer ${token}`
    }
    /* 如果有 lastEventId，通过请求头传递给后端 */
    if (lastEventId) {
      headers['Last-Event-ID'] = String(lastEventId)
    }

    fetch(url, {
      method: 'POST',
      headers,
      body: JSON.stringify(body),
      signal: controller.signal
    }).then(async (response) => {
      if (!response.ok) {
        const errorText = await response.text()
        onError?.(`请求失败: ${response.status} - ${errorText}`)
        return
      }

      /* 连接成功，重置重连计数 */
      retryCount = 0
      resetHeartbeatTimer()

      const reader = response.body.getReader()
      const decoder = new TextDecoder('utf-8')
      let buffer = ''

      while (true) {
        const { done, value } = await reader.read()
        if (done) break

        /* 每次收到数据都重置心跳计时 */
        resetHeartbeatTimer()

        buffer += decoder.decode(value, { stream: true })
        const lines = buffer.split('\n')
        buffer = lines.pop() || ''

        /** 当前帧的事件 ID */
        let currentId = null

        for (const line of lines) {
          /* 解析事件 ID */
          if (line.startsWith('id: ')) {
            currentId = line.slice(4).trim()
            lastEventId = currentId
            continue
          }

          if (!line.startsWith('data: ')) continue
          const dataStr = line.slice(6).trim()

          if (dataStr === '[DONE]') {
            clearHeartbeatTimer()
            onDone?.()
            return
          }

          try {
            const data = JSON.parse(dataStr)
            switch (data.event) {
              case 'heartbeat':
                /* 心跳事件：仅重置计时器，不传递给业务层 */
                onHeartbeat?.(data.timestamp)
                break
              case 'message':
                onMessage?.(data.content || '', data.conversation_id)
                break
              case 'message_end':
                /* 消息结束事件，不需要额外处理 */
                break
              case 'test_points':
                onTestPoints?.(data.data)
                break
              case 'generated_cases':
                onCases?.(data.data)
                break
              case 'session_update':
                onSessionUpdate?.(data.data)
                break
              case 'error':
                onError?.(data.message)
                break
              default:
                break
            }
          } catch {
            /* 忽略非 JSON 行 */
          }
        }
      }

      clearHeartbeatTimer()
      onDone?.()
    }).catch((err) => {
      clearHeartbeatTimer()
      if (err.name === 'AbortError') {
        return
      }
      /* 网络错误，尝试重连 */
      attemptReconnect()
    })
  }

  /* 启动首次请求 */
  doFetch()

  return controller
}
