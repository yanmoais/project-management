<template>
  <teleport to="body">
    <div
      v-if="modelValue"
      class="file-preview-overlay"
      @click.self="handleClose"
    >
      <!-- Close Button -->
      <div
        class="close-btn"
        @click="handleClose"
      >
        <el-icon><Close /></el-icon>
      </div>

      <div
        v-loading="loading"
        class="preview-content"
      >
        <!-- Image Preview -->
        <div
          v-if="fileType === 'image'"
          class="image-preview"
        >
          <img
            :src="fileUrl"
            class="preview-image"
            alt="preview"
          >
        </div>

        <!-- PDF Preview -->
        <div
          v-else-if="fileType === 'pdf'"
          class="office-container"
        >
          <iframe 
            :src="fileUrl" 
            class="office-component"
            frameborder="0"
            @load="onRendered"
          />
        </div>

        <!-- Word Preview -->
        <div
          v-else-if="fileType === 'docx'"
          class="office-container"
        >
          <vue-office-docx 
            :src="fileUrl" 
            class="office-component"
            @rendered="onRendered" 
            @error="onError" 
          />
        </div>

        <!-- Excel Preview -->
        <div
          v-else-if="fileType === 'xlsx'"
          class="office-container"
        >
          <vue-office-excel 
            :src="fileUrl" 
            class="office-component"
            @rendered="onRendered" 
            @error="onError" 
          />
        </div>

        <!-- Text Preview -->
        <div
          v-else-if="fileType === 'txt'"
          class="txt-preview"
        >
          <pre>{{ txtContent }}</pre>
        </div>

        <!-- XMind Preview -->
        <div
          v-else-if="fileType === 'xmind'"
          class="xmind-preview"
        >
          <div id="xmind-container" />
        </div>

        <!-- Unsupported Format -->
        <div
          v-else-if="fileType"
          class="unsupported-preview flex-center flex-col"
        >
          <el-icon
            :size="50"
            color="#fff"
          >
            <Warning />
          </el-icon>
          <p class="mt-4 text-white">
            该文件格式暂不支持在线预览：{{ fileType }}
          </p>
          <el-button
            type="primary"
            class="mt-4"
            @click="downloadFile"
          >
            下载文件
          </el-button>
        </div>
      </div>
    </div>
  </teleport>
</template>

<script setup>
import { ref, watch, nextTick, onUnmounted } from 'vue'
import { ElMessage } from 'element-plus'
import request from '@/utils/request'
import VueOfficeDocx from '@vue-office/docx'
import '@vue-office/docx/lib/index.css'
import VueOfficeExcel from '@vue-office/excel'
import '@vue-office/excel/lib/index.css'
import VueOfficePdf from '@vue-office/pdf'
import { XMindEmbedViewer } from 'xmind-embed-viewer'
import { Warning, Close } from '@element-plus/icons-vue'
import JSZip from 'jszip'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  file: {
    type: Object,
    default: () => ({})
  }
})

const emit = defineEmits(['update:modelValue'])

const title = ref('')
const fileUrl = ref('')
const fileType = ref('')
const loading = ref(false)
const txtContent = ref('')
let xmindViewer = null

const isImage = (filename) => {
  if (!filename) return false
  const ext = filename.split('.').pop().toLowerCase()
  return ['png', 'jpg', 'jpeg', 'gif', 'bmp', 'webp'].includes(ext)
}

const getFileType = (filename) => {
  if (!filename) return 'unknown'
  if (isImage(filename)) return 'image'
  
  const ext = filename.split('.').pop().toLowerCase()
  if (['doc', 'docx'].includes(ext)) return 'docx'
  if (['xls', 'xlsx'].includes(ext)) return 'xlsx'
  if (ext === 'pdf') return 'pdf'
  if (ext === 'txt') return 'txt'
  if (ext === 'xmind') return 'xmind'
  
  return ext
}

const handleKeydown = (e) => {
  if (e.key === 'Escape' || e.keyCode === 27) {
    e.stopPropagation()
    e.stopImmediatePropagation() // 阻止其他监听器执行
    handleClose()
  }
}

watch(() => props.modelValue, async (val) => {
  if (val) {
    window.addEventListener('keydown', handleKeydown, true)
    
    if (props.file) {
      loading.value = true
      title.value = props.file.name || '文件预览'
      
      // 💥 修复 1：给原始 URL 添加时间戳，强制破坏浏览器缓存
      let rawUrl = props.file.url
      if (rawUrl && rawUrl.startsWith('http')) {
        rawUrl += (rawUrl.includes('?') ? '&' : '?') + '_t=' + Date.now()
      }
      fileUrl.value = rawUrl
      
      // Check if conversion is needed
      const ext = (props.file.name || '').split('.').pop().toLowerCase()
      if (ext === 'xls') {
          try {
              const res = await request.post('/api/system/file/convert_preview', { file_url: props.file.url })
              if (res.code === 200 && res.data && res.data.url) {
                  // 💥 如果走了转换接口，也要给转换后的新 URL 加上时间戳
                  let convertedUrl = res.data.url
                  if (convertedUrl && convertedUrl.startsWith('http')) {
                    convertedUrl += (convertedUrl.includes('?') ? '&' : '?') + '_t=' + Date.now()
                  }
                  fileUrl.value = convertedUrl
              }
          } catch (e) {
              console.error('Convert failed', e)
          }
      }
      fileType.value = getFileType(props.file.name)
      if (fileType.value === 'txt') {
      try {
        const response = await fetch(fileUrl.value)
        txtContent.value = await response.text()
      } catch (e) {
        ElMessage.error('读取文本文件失败')
      } finally {
        loading.value = false
      }
    } else if (fileType.value === 'xmind') {
      nextTick(async () => {
        try {
          if (!xmindViewer) {
            xmindViewer = new XMindEmbedViewer({
              el: '#xmind-container',
              region: 'cn',
              styles: {
                height: '100%',
                width: '100%'
              }
            })
            // 自动适配视图
            const autoFit = () => {
              setTimeout(() => {
                xmindViewer.setFitMap()
              }, 300)
            }
            xmindViewer.addEventListener('map-ready', autoFit)
            xmindViewer.addEventListener('sheets-load', autoFit)
          }
          // const response = await fetch(fileUrl.value)
          // const arrayBuffer = await response.arrayBuffer()
          // xmindViewer.load(arrayBuffer)
          const response = await fetch(fileUrl.value)
          const arrayBuffer = await response.arrayBuffer()
          try {
            // 1. 在内存中解压 Xmind 文件
            const zip = new JSZip()
            const loadedZip = await zip.loadAsync(arrayBuffer)
            const contentFile = loadedZip.file("content.json")
            if (contentFile) {
              const jsonString = await contentFile.async("string")
              const data = JSON.parse(jsonString)

              // 2. 递归清理函数 (剔除富文本和自定义宽度)
              const cleanNode = (node) => {
                if (!node) return
                delete node.attributedTitle
                delete node.customWidth
                if (node.children) {
                  Object.values(node.children).forEach(group => {
                    if (Array.isArray(group)) {
                      group.forEach(child => cleanNode(child))
                    }
                  })
                }
              }
              // 3. 遍历清洗核心数据 - 【核弹级强制注入样式】
              if (Array.isArray(data)) {
                data.forEach(sheet => {
                  if (sheet.rootTopic) {
                    cleanNode(sheet.rootTopic)
                    // 💥 杀招 1：无视所有规则，强行给根节点注入内联样式！
                    sheet.rootTopic.style = {
                      properties: {
                        "fo:color": "#000000",      // 强制字体绝对为纯黑色
                        "svg:fill": "#e6f7ff",      // 强制背景为浅蓝色
                        "line-color": "#1890ff",    // 强制边框为蓝色
                        "border-line-color": "#1890ff",
                        "border-line-width": "2pt"
                      }
                    }
                  }
                  // 💥 杀招 2：把全局主题里的中心节点样式也强行覆写，不留死角！
                  if (sheet.theme && sheet.theme.centralTopic && sheet.theme.centralTopic.properties) {
                    sheet.theme.centralTopic.properties['fo:color'] = '#000000'
                    sheet.theme.centralTopic.properties['svg:fill'] = '#e6f7ff'
                  }
                })
              }
              // 4. 将改好的 JSON 重新塞回压缩包
              loadedZip.file("content.json", JSON.stringify(data))
              
              // 5. 生成干净的 ArrayBuffer 喂给渲染器
              const safeArrayBuffer = await loadedZip.generateAsync({ type: "arraybuffer" })
              xmindViewer.load(safeArrayBuffer)
              
            } else {
              // 如果没有找到 content.json (可能是老版本)，直接加载原文件
              xmindViewer.load(arrayBuffer)
            }
          } catch (error) {
            xmindViewer.load(arrayBuffer)
          }
        } catch (e) {
          ElMessage.error('加载 XMind 文件失败')
        } finally {
          loading.value = false
        }
      })
    } else if (['image', 'unknown'].includes(fileType.value)) {
        loading.value = false
      }
    }
  } else {
    // 移除 ESC 键监听
    window.removeEventListener('keydown', handleKeydown, true)
    // 💥 修复 2：弹窗关闭时，彻底清空所有渲染依赖的变量，防止残影和状态错乱
    fileUrl.value = ''
    fileType.value = ''
    txtContent.value = ''
    if (xmindViewer) {
      xmindViewer = null
    }
  }
})

onUnmounted(() => {
  window.removeEventListener('keydown', handleKeydown, true)
})

const handleClose = () => {
  emit('update:modelValue', false)
}

const onRendered = () => {
  loading.value = false
}

const onError = (e) => {
  loading.value = false
  ElMessage.error('文件预览失败')
  console.error('preview error:', e)
}

const downloadFile = () => {
  window.open(fileUrl.value, '_blank')
}
</script>

<style scoped>
.file-preview-overlay {
  position: fixed;
  top: 0;
  left: 0;
  width: 100vw;
  height: 100vh;
  background-color: rgba(0, 0, 0, 0.85);
  z-index: 3000;
  display: flex;
  justify-content: center;
  align-items: center;
}

.close-btn {
  position: absolute;
  top: 30px;
  right: 30px;
  cursor: pointer;
  color: #fff;
  font-size: 24px;
  z-index: 3001;
  background: rgba(255, 255, 255, 0.1);
  border-radius: 50%;
  width: 48px;
  height: 48px;
  display: flex;
  align-items: center;
  justify-content: center;
  transition: all 0.3s;
}

.close-btn:hover {
  background: rgba(255, 255, 255, 0.2);
  transform: rotate(90deg);
}

.preview-content {
  width: 90%;
  height: 90%;
  display: flex;
  justify-content: center;
  align-items: center;
  position: relative;
}

.image-preview {
  width: 100%;
  height: 100%;
  display: flex;
  justify-content: center;
  align-items: center;
}

.preview-image {
  max-width: 100%;
  max-height: 100%;
  object-fit: contain;
}

.office-container, .txt-preview, .xmind-preview {
    width: 100%;
    height: 100%;
    background: #fff;
    border-radius: 4px;
    overflow: hidden;
    box-shadow: 0 4px 12px rgba(0, 0, 0, 0.3);
}

.xmind-preview {
    display: flex;
    flex-direction: column;
}

#xmind-container {
    flex: 1;
    width: 100%;
    height: 100%;
}

:deep(#xmind-container iframe) {
    width: 100% !important;
    height: 100% !important;
    border: none !important;
    display: block !important;
}

.office-component {
    height: 100% !important;
    width: 100% !important;
}

.txt-preview {
  padding: 20px;
  overflow: auto;
}

.txt-preview pre {
  white-space: pre-wrap;
  word-wrap: break-word;
  font-family: inherit;
  margin: 0;
}

.unsupported-preview {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
}

.text-white {
    color: #fff;
}

.mt-4 {
    margin-top: 1rem;
}

</style>
