<template>
  <div
    ref="editorRef"
    class="quill-editor-container"
  />
</template>

<script setup>
import { ref, onMounted, onBeforeUnmount, watch } from 'vue'
import Quill from 'quill'
import 'quill/dist/quill.snow.css'

const props = defineProps({
  content: {
    type: String,
    default: ''
  },
  contentType: {
    type: String,
    default: 'html'
  },
  theme: {
    type: String,
    default: 'snow'
  },
  toolbar: {
    type: [String, Object, Array],
    default: 'essential'
  },
  placeholder: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:content'])

const editorRef = ref(null)
let quill = null
let isUpdating = false

onMounted(() => {
  let toolbarConfig = []
  
  if (props.toolbar === 'essential') {
    toolbarConfig = [
      ['bold', 'italic', 'underline', 'strike'],
      [{ 'list': 'ordered'}, { 'list': 'bullet' }],
      [{ 'header': [1, 2, 3, false] }],
      ['clean']
    ]
  } else if (props.toolbar === 'full') {
    toolbarConfig = [
      ['bold', 'italic', 'underline', 'strike'],
      ['blockquote', 'code-block'],
      [{ 'header': 1 }, { 'header': 2 }],
      [{ 'list': 'ordered'}, { 'list': 'bullet' }],
      [{ 'script': 'sub'}, { 'script': 'super' }],
      [{ 'indent': '-1'}, { 'indent': '+1' }],
      [{ 'direction': 'rtl' }],
      [{ 'size': ['small', false, 'large', 'huge'] }],
      [{ 'header': [1, 2, 3, 4, 5, 6, false] }],
      [{ 'color': [] }, { 'background': [] }],
      [{ 'font': [] }],
      [{ 'align': [] }],
      ['clean'],
      ['link', 'image', 'video']
    ]
  } else if (Array.isArray(props.toolbar)) {
    toolbarConfig = props.toolbar
  } else {
    toolbarConfig = props.toolbar
  }

  quill = new Quill(editorRef.value, {
    theme: props.theme,
    placeholder: props.placeholder,
    modules: {
      toolbar: toolbarConfig
    }
  })

  // Set initial content
  if (props.content) {
    if (props.contentType === 'html') {
      const delta = quill.clipboard.convert({ html: props.content })
      quill.setContents(delta, 'silent')
    } else {
      quill.setText(props.content, 'silent')
    }
  }

  // Listen for changes
  quill.on('text-change', () => {
    isUpdating = true
    let html = quill.root.innerHTML
    if (html === '<p><br></p>') html = ''
    emit('update:content', html)
    setTimeout(() => {
      isUpdating = false
    }, 0)
  })
})

// Watch for external content changes
watch(() => props.content, (newVal) => {
  if (isUpdating || !quill) return
  
  const currentHtml = quill.root.innerHTML === '<p><br></p>' ? '' : quill.root.innerHTML
  if (newVal === currentHtml) return
  
  if (newVal) {
    if (props.contentType === 'html') {
      const delta = quill.clipboard.convert({ html: newVal })
      quill.setContents(delta, 'silent')
    } else {
      quill.setText(newVal, 'silent')
    }
  } else {
    quill.setText('', 'silent')
  }
})

onBeforeUnmount(() => {
  quill = null
})
</script>

<style>
.quill-editor-container {
  min-height: 100px;
}
.ql-editor {
  min-height: 100px;
}
</style>