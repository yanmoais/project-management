import { nextTick } from 'vue'

/**
 * 展开评论并自动滚动到底部
 * @param {Ref<boolean>} isCommentExpandedRef - 控制评论组件是否展开的响应式变量
 * @param {Ref<any>} commentEditorRef - QuillEditor 组件的引用
 * @param {string} editorElementId - 评论编辑器容器的 DOM ID
 */
export function useCommentScroll() {
  const expandAndScroll = (isCommentExpandedRef, commentEditorRef, editorElementId) => {
    isCommentExpandedRef.value = true
    
    nextTick(() => {
      setTimeout(() => {
        // 聚焦编辑器
        if (commentEditorRef.value && commentEditorRef.value.$el) {
          try {
            const editorElement = commentEditorRef.value.$el.querySelector('.ql-editor')
            if (editorElement) {
              editorElement.focus()
            }
          } catch (e) {
            console.warn('Failed to focus QuillEditor via DOM:', e)
          }
        }
        
        // 滚动到底部
        const editorEl = document.getElementById(editorElementId)
        if (editorEl) {
          // 尝试寻找最近的滚动容器
          const scrollContainer = editorEl.closest('.detail-tab-scroll') || 
                                 editorEl.closest('.el-drawer__body') || 
                                 editorEl.closest('.el-dialog__body')
          
          if (scrollContainer) {
            scrollContainer.scrollTo({
              top: scrollContainer.scrollHeight,
              behavior: 'smooth'
            })
          } else {
            editorEl.scrollIntoView({ behavior: 'smooth', block: 'end' })
          }
        }
      }, 150)
    })
  }

  return {
    expandAndScroll
  }
}
