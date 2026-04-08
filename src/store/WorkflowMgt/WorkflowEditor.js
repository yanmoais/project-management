import { defineStore } from 'pinia'
import { ref, computed } from 'vue'

export const useWorkflowEditorStore = defineStore('workflowEditor', () => {
  // 核心状态
  const nodes = ref([])
  const edges = ref([])
  
  // 工作流元数据
  const workflowName = ref('')
  const workflowVersion = ref(1)
  const workflowDesc = ref('')
  const workflowId = ref(null)

  // 历史记录栈（撤销/重做）
  const undoStack = ref([])
  const redoStack = ref([])

  // 选中状态
  const selectedNode = ref(null)
  const selectedEdge = ref(null)

  // 节点计数器
  let nodeCounter = 0

  const canUndo = computed(() => undoStack.value.length > 0)
  const canRedo = computed(() => redoStack.value.length > 0)

  // 保存状态到撤销栈
  const pushUndo = () => {
    undoStack.value.push({
      nodes: JSON.parse(JSON.stringify(nodes.value)),
      edges: JSON.parse(JSON.stringify(edges.value))
    })
    redoStack.value = []
    if (undoStack.value.length > 50) {
      undoStack.value.shift()
    }
  }

  // 撤销
  const undo = () => {
    if (undoStack.value.length === 0) return
    redoStack.value.push({
      nodes: JSON.parse(JSON.stringify(nodes.value)),
      edges: JSON.parse(JSON.stringify(edges.value))
    })
    const prev = undoStack.value.pop()
    nodes.value = prev.nodes
    edges.value = prev.edges
    selectedNode.value = null
    selectedEdge.value = null
  }

  // 重做
  const redo = () => {
    if (redoStack.value.length === 0) return
    undoStack.value.push({
      nodes: JSON.parse(JSON.stringify(nodes.value)),
      edges: JSON.parse(JSON.stringify(edges.value))
    })
    const next = redoStack.value.pop()
    nodes.value = next.nodes
    edges.value = next.edges
    selectedNode.value = null
    selectedEdge.value = null
  }

  // 重置画布
  const resetCanvas = () => {
    nodes.value = []
    edges.value = []
    undoStack.value = []
    redoStack.value = []
    selectedNode.value = null
    selectedEdge.value = null
    nodeCounter = 0
  }

  // 添加节点
  const addNode = (node) => {
    pushUndo()
    nodes.value.push(node)
  }

  // 添加连线
  const addEdge = (edge) => {
    pushUndo()
    const edgeData = {
      ...edge,
      style: { stroke: '#5b5bce', strokeWidth: 3 }
    }
    edges.value.push(edgeData)
  }

  // 更新节点
  const updateNode = (id, data) => {
    pushUndo()
    const index = nodes.value.findIndex(n => n.id === id)
    if (index !== -1) {
      nodes.value[index] = { ...nodes.value[index], ...data }
    }
  }

  // 删除节点
  const deleteNode = (id) => {
    pushUndo()
    nodes.value = nodes.value.filter(n => n.id !== id)
    edges.value = edges.value.filter(e => e.source !== id && e.target !== id)
    if (selectedNode.value?.id === id) selectedNode.value = null
  }

  // 删除连线
  const deleteEdge = (id) => {
    pushUndo()
    edges.value = edges.value.filter(e => e.id !== id)
    if (selectedEdge.value?.id === id) selectedEdge.value = null
  }

  // 获取下一个节点ID
  const getNextNodeId = () => {
    nodeCounter++
    return {
      id: `new-${Date.now()}-${nodeCounter}`,
      key: `node_${nodeCounter}`
    }
  }

  /**
   * 替换连线数组（创建新引用，确保 Vue Flow v-model 触发重渲染）
   * 与 undo/redo 使用相同的赋值方式，避免 splice 原地修改引起 Vue Flow 不响应
   * @param {Array} newEdges - 新的连线数组
   */
  const setEdges = (newEdges) => {
    edges.value = [...newEdges]
  }

  /**
   * 将节点计数器提升到指定最小值，避免加载历史数据后新建节点 key 冲突
   * @param {number} min - 计数器最小值
   */
  const setNodeCounterMin = (min) => {
    if (nodeCounter < min) nodeCounter = min
  }

  return {
    nodes,
    edges,
    workflowName,
    workflowVersion,
    workflowDesc,
    workflowId,
    undoStack,
    redoStack,
    selectedNode,
    selectedEdge,
    canUndo,
    canRedo,
    pushUndo,
    undo,
    redo,
    resetCanvas,
    addNode,
    addEdge,
    updateNode,
    deleteNode,
    deleteEdge,
    getNextNodeId,
    setNodeCounterMin,
    setEdges
  }
})
