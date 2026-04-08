<template>
  <div
    ref="containerRef"
    class="rich-text-container"
    v-html="html"
  />
</template>

<script setup>
import { ref, watch, onMounted, nextTick } from 'vue'
import request from '@/utils/request'

const props = defineProps({
  html: {
    type: String,
    default: ''
  }
})

const containerRef = ref(null)

// 缓存已请求的飞书标题，避免重复请求
const titleCache = new Map()

const processFeishuLinks = async () => {
  if (!containerRef.value) return

  // 1. 将文本节点中的飞书纯文本链接转换为 <a> 标签
  wrapTextNodes(containerRef.value)

  // 2. 查找所有的 <a> 标签，识别飞书链接并获取标题
  const links = containerRef.value.querySelectorAll('a')
  for (const a of links) {
    const href = a.href || ''
    if (href.includes('.feishu.cn')) {
      // 样式优化
      a.style.color = '#176cff'
      a.style.textDecoration = 'none'
      a.style.fontWeight = 'bold'
      a.target = '_blank'
      
      // 检查是否已经处理过
      if (a.dataset.feishuProcessed === 'true') {
        continue
      }
      
      // 标记为已处理
      a.dataset.feishuProcessed = 'true'

      // 提取链接的显示类型作为默认兜底
      let docType = '飞书文档'
      if (href.includes('/wiki/')) docType = '飞书知识库'
      else if (href.includes('/sheets/')) docType = '飞书表格'
      else if (href.includes('/mindnotes/')) docType = '飞书思维导图'
      else if (href.includes('/docx/')) docType = '飞书文档'
      
      const text = a.textContent.trim()
      
      // 生成优雅降级的基础HTML结构，先展示一个加载状态
      const createCapsuleHTML = (titleText, isLoading = false) => {
        return `<span style="display:inline-flex;align-items:center;background:#f0f5ff;padding:2px 8px;border-radius:4px;margin:0 4px;opacity:${isLoading ? 0.7 : 1};"><svg style="width:14px;height:14px;margin-right:4px;" viewBox="0 0 1024 1024" xmlns="http://www.w3.org/2000/svg"><path d="M405.333333 341.333333h213.333334A42.666667 42.666667 0 0 0 618.666667 256H405.333333a42.666667 42.666667 0 0 0 0 85.333333z m213.333334 170.666667H405.333333a42.666667 42.666667 0 0 0 0 85.333333h213.333334a42.666667 42.666667 0 0 0 0-85.333333z" fill="#176cff"/><path d="M725.333333 85.333333H298.666667C228.266667 85.333333 170.666667 142.933333 170.666667 213.333333v597.333334C170.666667 881.066667 228.266667 938.666667 298.666667 938.666667h426.666666c70.4 0 128-57.6 128-128V213.333333c0-70.4-57.6-128-128-128z m42.666667 725.333334c0 23.466667-19.2 42.666667-42.666667 42.666667H298.666667c-23.466667 0-42.666667-19.2-42.666667-42.666667V213.333333c0-23.466667 19.2-42.666667 42.666667-42.666667h426.666666c23.466667 0 42.666667 19.2 42.666667 42.666667v597.333334z" fill="#176cff"/></svg>${titleText}</span>`
      }

      // 如果文本已经是自定义的（非原始URL且非空），可以选择保留，或者强制覆盖
      // 默认如果文本和URL一致，才去获取并替换标题
      if (text === href || text === '') {
        a.innerHTML = createCapsuleHTML('获取标题中...', true)
        
        try {
          let title = ''
          if (titleCache.has(href)) {
            title = titleCache.get(href)
          } else {
            const res = await request.get('/api/system/file/get-feishu-title', {
              params: { url: href }
            })
            if (res.code === 200 && res.data && res.data.title) {
              title = res.data.title
              titleCache.set(href, title)
            }
          }
          
          if (title) {
            // 成功获取到真实标题
            a.innerHTML = createCapsuleHTML(title)
          } else {
            // 获取失败（如无权限），优雅降级显示
            const match = href.match(/\/(?:wiki|sheets|mindnotes|docx|doc)\/([a-zA-Z0-9]+)/)
            const shortToken = match ? ` (${match[1].slice(0, 4)}...)` : ''
            a.innerHTML = createCapsuleHTML(`${docType}${shortToken}`)
          }
        } catch (e) {
          // 跨主体权限不足属于可预期的情况，使用 warn 而非 error 避免控制台噪音
          console.warn('飞书文档标题获取失败（可能为跨主体权限限制）:', e?.message || e)
          const match = href.match(/\/(?:wiki|sheets|mindnotes|docx|doc)\/([a-zA-Z0-9]+)/)
          const shortToken = match ? ` (${match[1].slice(0, 4)}...)` : ''
          a.innerHTML = createCapsuleHTML(`${docType}${shortToken}`)
        }
      }
    }
  }
}

// 遍历文本节点，将独立的飞书链接包裹成 <a> 标签
const wrapTextNodes = (el) => {
  const walker = document.createTreeWalker(el, NodeFilter.SHOW_TEXT, null, false)
  const nodes = []
  let node
  while ((node = walker.nextNode())) {
    nodes.push(node)
  }

  const feishuRegex = /(https?:\/\/[a-zA-Z0-9-]+\.feishu\.cn\S+)/g

  nodes.forEach(n => {
    // 如果父节点已经是 <a>，则跳过
    if (n.parentNode && n.parentNode.nodeName === 'A') return

    const text = n.nodeValue
    if (feishuRegex.test(text)) {
      const fragment = document.createDocumentFragment()
      let lastIndex = 0
      
      // 重置正则的 lastIndex
      feishuRegex.lastIndex = 0
      
      text.replace(feishuRegex, (match, url, index) => {
        // 插入链接前的普通文本
        if (index > lastIndex) {
          fragment.appendChild(document.createTextNode(text.slice(lastIndex, index)))
        }
        
        // 创建 <a> 标签
        const a = document.createElement('a')
        a.href = url
        a.textContent = url
        a.target = '_blank'
        fragment.appendChild(a)
        
        lastIndex = index + match.length
      })
      
      // 插入剩余的文本
      if (lastIndex < text.length) {
        fragment.appendChild(document.createTextNode(text.slice(lastIndex)))
      }
      
      // 替换原来的文本节点
      if (n.parentNode) {
        n.parentNode.replaceChild(fragment, n)
      }
    }
  })
}

watch(
  () => props.html,
  () => {
    nextTick(() => {
      processFeishuLinks()
    })
  }
)

onMounted(() => {
  nextTick(() => {
    processFeishuLinks()
  })
})
</script>

<style scoped>
.rich-text-container {
  /* 可以添加一些富文本的通用样式 */
  word-wrap: break-word;
  word-break: break-all;
}

.rich-text-container :deep(a) {
  cursor: pointer;
}

.rich-text-container :deep(a:hover) {
  text-decoration: underline !important;
}
</style>
