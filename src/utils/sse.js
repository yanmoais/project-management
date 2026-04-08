/**
 * SSE 流式请求封装
 * 用于 AI 测试用例生成平台的流式通信
 */

/**
 * 发起 SSE 流式请求
 * 参数：
 *   url (string): 请求地址
 *   body (object): 请求体
 *   callbacks (object): 回调函数集合
 *     onMessage(content, conversationId): 文本流式内容回调
 *     onTestPoints(testPoints): 测试点提取完成回调
 *     onCases(cases): 用例生成完成回调
 *     onSessionUpdate(data): 会话信息更新回调
 *     onDone(): 流结束回调
 *     onError(message): 错误回调
 * 返回：
 *   AbortController: 用于取消请求
 */
export function fetchSSE(url, body, callbacks) {
  const { onMessage, onTestPoints, onCases, onSessionUpdate, onDone, onError } = callbacks
  const controller = new AbortController()

  const token = localStorage.getItem('token')
  const headers = {
    'Content-Type': 'application/json'
  }

  if (token && token !== 'undefined' && token !== 'null') {
    headers.Authorization = `Bearer ${token}`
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

    const reader = response.body.getReader()
    const decoder = new TextDecoder('utf-8')
    let buffer = ''

    while (true) {
      const { done, value } = await reader.read()
      if (done) break

      buffer += decoder.decode(value, { stream: true })
      const lines = buffer.split('\n')
      buffer = lines.pop() || ''

      for (const line of lines) {
        if (!line.startsWith('data: ')) continue
        const dataStr = line.slice(6).trim()

        if (dataStr === '[DONE]') {
          onDone?.()
          return
        }

        try {
          const data = JSON.parse(dataStr)
          switch (data.event) {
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

    onDone?.()
  }).catch((err) => {
    if (err.name !== 'AbortError') {
      onError?.(err.message || '网络连接异常')
    }
  })

  return controller
}
