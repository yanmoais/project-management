<template>
  <el-select
    v-model="selectedValue"
    filterable
    remote
    :placeholder="placeholder"
    :remote-method="searchRequirements"
    :loading="loading"
    :multiple="multiple"
    style="width: 100%"
    clearable
    class="w-full requirement-select"
    @visible-change="handleVisibleChange"
    @change="handleChange"
  >
    <el-option
      v-for="item in options"
      :key="item.value"
      :value="item.value"
      :label="item.label"
    >
      <!-- 自定义选项内容，实现层级展示 -->
      <div
        class="option-content"
        :style="{ paddingLeft: item.is_sub ? '20px' : '0' }"
      >
        <el-tag
          :type="item.is_sub ? 'success' : 'primary'"
          size="small"
          effect="light"
          class="mr-2"
        >
          {{ item.is_sub ? '子需求' : '需求' }}
        </el-tag>
        <span class="font-bold mr-1">{{ item.code }}</span>
        <span class="text-gray-500 mr-2">- {{ item.title }}</span>
        <el-tag
          :type="getStatusType(item)"
          size="small"
          effect="plain"
          class="ml-auto"
        >
          {{ getStatusLabel(item) }}
        </el-tag>
      </div>
    </el-option>
  </el-select>
</template>

<script setup>
import { ref, watch, computed, onMounted } from 'vue'
import { getRequirementList, getSubRequirementList } from '@/api/RequirementMgt/RequirementMgtView'
import { useWorkflowStatus } from '@/composables/useWorkflowStatus'
import {
  REQUIREMENT_STATUS_MAP,
  REQUIREMENT_STATUS_TYPE_MAP,
  SUB_REQUIREMENT_STATUS_MAP,
  SUB_REQUIREMENT_STATUS_TYPE_MAP
} from '@/utils/constants'

const props = defineProps({
  modelValue: {
    type: [String, Number, Array],
    default: ''
  },
  placeholder: {
    type: String,
    default: '输入ID或标题搜索'
  },
  // 额外传入的选项（用于回显等）
  initialOptions: {
    type: Array,
    default: () => []
  },
  multiple: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:modelValue', 'change'])

// 工作流状态 composable（共享模块级缓存）
const { loadStatusOptions, lookupStatusLabel } = useWorkflowStatus()

const selectedValue = ref(props.modelValue)
const loading = ref(false)
const rawOptions = ref([])

// 监听 v-model 变化
watch(() => props.modelValue, (newVal) => {
  selectedValue.value = newVal
})

// 初始化回显选项
watch(() => props.initialOptions, (newVal) => {
  if (newVal && newVal.length > 0) {
    rawOptions.value = [...newVal]
  }
}, { immediate: true })

// 监听内部选中值变化，向上抛出
const handleChange = (val) => {
  emit('update:modelValue', val)
  // 可以抛出完整对象供外部使用
  const selectedItem = options.value.find(item => item.value === val)
  emit('change', val, selectedItem)
}

const handleVisibleChange = (visible) => {
  if (visible && rawOptions.value.length === 0) {
    searchRequirements('')
  }
}

const getStatusType = (item) => {
  if (item.is_sub) {
    return SUB_REQUIREMENT_STATUS_TYPE_MAP[item.status] || 'info'
  }
  return REQUIREMENT_STATUS_TYPE_MAP[item.status] || 'info'
}

/**
 * 获取需求状态中文标签
 * 子需求优先查静态常量；父需求优先从工作流缓存取用户自定义节点名称
 * 缓存未命中展示原始值；reactive 写入后自动触发重渲染
 * Args:
 *   item (Object): 选项对象，含 is_sub, status, project_id
 * Returns:
 *   string: 中文标签
 */
const getStatusLabel = (item) => {
  if (item.is_sub) {
    return SUB_REQUIREMENT_STATUS_MAP[item.status] || lookupStatusLabel(item.status) || item.status || '未知'
  }
  // 工作流缓存（用户自定义节点名）→ 静态常量回退 → 原始值
  return lookupStatusLabel(item.status, item.project_id) || REQUIREMENT_STATUS_MAP[item.status] || item.status || '未知'
}

// 核心：处理并组装层级数据
const options = computed(() => {
  const result = []
  
  // 1. 将数据分组为父需求和子需求
  const parents = rawOptions.value.filter(item => !item.is_sub)
  const children = rawOptions.value.filter(item => item.is_sub)
  
  // 2. 将子需求按 parent_id 分组
  const childrenMap = {}
  children.forEach(child => {
    const pId = child.parent_id
    if (!childrenMap[pId]) {
      childrenMap[pId] = []
    }
    childrenMap[pId].push(child)
  })
  
  // 3. 遍历父需求，挂载其子需求
  const addedChildIds = new Set()
  parents.forEach(parent => {
    result.push(parent)
    const myChildren = childrenMap[parent.req_id]
    if (myChildren && myChildren.length > 0) {
      myChildren.forEach(child => {
        result.push(child)
        addedChildIds.add(child.sub_req_id)
      })
    }
  })
  
  // 4. 处理没有父需求被搜索出来的“孤儿子需求”
  children.forEach(child => {
    if (!addedChildIds.has(child.sub_req_id)) {
      result.push(child)
    }
  })
  
  return result
})

const searchRequirements = async (query) => {
  loading.value = true
  try {
    const params = { page_size: 50 }
    if (query) {
      params.search_term = query
    }

    const [reqRes, subReqRes] = await Promise.all([
      getRequirementList(params),
      getSubRequirementList(params)
    ])
    
    let tempOptions = []
    
    // 组装父需求
    if (reqRes.code === 200) {
      const reqs = reqRes.data.items || []
      tempOptions = tempOptions.concat(reqs.map(item => ({
        value: `req_${item.req_id}`,
        label: `【需求】${item.req_code || item.req_id} - ${item.title}`, // 用于回显的文本
        req_id: item.req_id,
        code: item.req_code || item.req_id,
        title: item.title,
        status: item.status,
        is_sub: false,
        project_id: item.project_id
      })))
    }
    
    // 组装子需求
    if (subReqRes.code === 200) {
      const subReqs = Array.isArray(subReqRes.data) ? subReqRes.data : (subReqRes.data.items || [])
      tempOptions = tempOptions.concat(subReqs.map(item => ({
        value: `sub_${item.sub_req_id}`,
        label: `【子需求】${item.sub_req_code || item.sub_req_id} - ${item.title}`, // 用于回显的文本
        sub_req_id: item.sub_req_id,
        code: item.sub_req_code || item.sub_req_id,
        title: item.title,
        status: item.status,
        is_sub: true,
        parent_id: item.requirement_id, // 核心关联字段
        project_id: item.project_id
      })))
    }
    
    rawOptions.value = tempOptions

    // 加载各项目工作流状态（composable 自动去重/命中缓存）
    // 缓存写入后 reactive 自动触发 getStatusLabel 重渲染
    const uniqueProjectIds = [...new Set(
      tempOptions.filter(o => !o.is_sub && o.project_id).map(o => o.project_id)
    )]
    uniqueProjectIds.forEach(pid => loadStatusOptions(pid))
  } catch (e) {
    console.error('搜索需求失败:', e)
  } finally {
    loading.value = false
  }
}
</script>

<style scoped>
.option-content {
  display: flex;
  align-items: center;
  line-height: 1.5;
  white-space: normal;
  word-break: break-all;
  width: 100%;
}

.font-bold {
  font-weight: 600;
}

.text-gray-500 {
  color: #6b7280;
}

.mr-1 {
  margin-right: 4px;
}

.mr-2 {
  margin-right: 8px;
}

.ml-auto {
  margin-left: auto;
}
</style>