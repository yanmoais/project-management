<template>
  <div class="context-selector">
    <!-- 1. 项目选择（可选） -->
    <div class="context-field">
      <div class="context-field-label">
        <el-icon><OfficeBuilding /></el-icon> 项目（可选）
      </div>
      <el-select
        v-model="localConfig.project_id"
        placeholder="可不选，用于筛选关联数据"
        filterable
        clearable
        size="small"
        style="width: 100%;"
        @change="handleProjectChange"
      >
        <el-option
          v-for="p in projectList"
          :key="p.project_id"
          :label="p.project_name"
          :value="p.project_id"
        />
      </el-select>
    </div>

    <!-- 2. 知识库参考（按维度展示，层级树+多选） -->
    <div
      class="context-field"
      style="margin-top: 4px;"
    >
      <div
        class="context-field-label"
        style="margin-bottom: 6px;"
      >
        <el-icon><Collection /></el-icon> 知识库参考
        <el-tag
          v-if="totalKnowledgeCount > 0"
          size="small"
          type="info"
        >
          {{ totalKnowledgeCount }}
        </el-tag>
      </div>

      <!-- 各维度折叠展示 -->
      <el-collapse
        v-model="activeDimensions"
        class="knowledge-dimensions"
      >
        <el-collapse-item
          v-for="dim in knowledgeDimensions"
          :key="dim.key"
          :name="dim.key"
        >
          <template #title>
            <span class="dimension-title">
              <el-icon><component :is="dim.icon" /></el-icon>
              {{ dim.label }}
              <el-tag
                v-if="(localConfig.knowledge_doc_ids[dim.key] || []).length"
                size="small"
                :type="dim.tagType"
                style="margin-left: 6px;"
              >
                {{ localConfig.knowledge_doc_ids[dim.key].length }}
              </el-tag>
            </span>
          </template>

          <!-- 该维度下按项目分组的文档树 -->
          <div class="dimension-tree-wrapper">
            <template v-if="getTreeData(dim.key).length > 0">
              <el-tree
                :ref="el => setTreeRef(dim.key, el)"
                :data="getTreeData(dim.key)"
                :props="treeProps"
                show-checkbox
                node-key="id"
                :default-checked-keys="localConfig.knowledge_doc_ids[dim.key] || []"
                @check="(node, data) => handleTreeCheck(dim.key, data)"
              />
            </template>
            <div
              v-else
              class="dimension-empty"
            >
              暂无该类型文档
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </div>

    <!-- 搜索关联区域：两列网格布局 -->
    <div class="context-search-grid">
      <!-- 3. 关联需求 -->
      <div class="context-field">
        <div class="context-field-label">
          <el-icon><Document /></el-icon> 关联需求
          <el-tag
            v-if="localConfig.req_ids?.length"
            size="small"
            type="info"
          >
            {{ localConfig.req_ids.length }}
          </el-tag>
        </div>
        <el-select
          v-model="localConfig.req_ids"
          multiple
          filterable
          remote
          size="small"
          :remote-method="searchRequirements"
          :loading="reqSearchLoading"
          placeholder="搜索并选择需求"
          style="width: 100%;"
          collapse-tags
          collapse-tags-tooltip
          @change="handleReqChange"
        >
          <el-option
            v-for="req in requirementOptions"
            :key="req.req_id"
            :label="`${req.req_code} ${req.title}`"
            :value="req.req_id"
          />
        </el-select>
      </div>

      <!-- 5. 关联缺陷 -->
      <div class="context-field">
        <div class="context-field-label">
          <el-icon><WarningFilled /></el-icon> 关联缺陷
        </div>
        <el-select
          v-model="localConfig.defect_ids"
          multiple
          filterable
          remote
          size="small"
          :remote-method="searchDefects"
          :loading="defectSearchLoading"
          placeholder="搜索缺陷"
          style="width: 100%;"
          collapse-tags
          collapse-tags-tooltip
        >
          <el-option
            v-for="d in defectOptions"
            :key="d.defect_id"
            :label="`${d.defect_code} ${d.title}`"
            :value="d.defect_id"
          />
        </el-select>
      </div>
    </div>

    <!-- 4. 关联子需求（根据已选需求过滤） -->
    <div
      v-if="localConfig.req_ids?.length > 0"
      class="context-field"
    >
      <div class="context-field-label">
        <el-icon><DocumentCopy /></el-icon> 关联子需求
        <el-tag
          v-if="localConfig.sub_req_ids?.length"
          size="small"
          type="info"
        >
          {{ localConfig.sub_req_ids.length }}
        </el-tag>
      </div>
      <el-select
        v-model="localConfig.sub_req_ids"
        multiple
        filterable
        size="small"
        placeholder="选择子需求（可选）"
        style="width: 100%;"
        collapse-tags
        collapse-tags-tooltip
      >
        <el-option
          v-for="sub in subRequirementOptions"
          :key="sub.sub_req_id"
          :label="sub.title"
          :value="sub.sub_req_id"
        />
      </el-select>
    </div>

    <!-- 6. 参考历史用例 -->
    <div class="context-field">
      <div class="context-field-label">
        <el-icon><List /></el-icon> 参考历史用例
      </div>
      <el-select
        v-model="localConfig.case_ids"
        multiple
        filterable
        remote
        reserve-keyword
        remote-show-suffix
        size="small"
        :remote-method="searchCases"
        :loading="caseSearchLoading"
        :no-data-text="caseEmptyText"
        :no-match-text="caseEmptyText"
        placeholder="搜索历史用例"
        style="width: 100%;"
        collapse-tags
        collapse-tags-tooltip
        @visible-change="handleCaseDropdownVisibleChange"
      >
        <el-option
          v-for="c in caseOptions"
          :key="c.case_id"
          :label="c.case_name"
          :value="c.case_id"
        />
      </el-select>
      <div
        v-if="caseHelperText"
        class="context-field-tip"
      >
        {{ caseHelperText }}
      </div>
    </div>

    <!-- 上下文摘要统计 -->
    <div
      v-if="hasAnyContext"
      class="context-summary"
    >
      <el-divider
        content-position="left"
        style="margin: 0 0 14px;"
      >
        <span style="font-size: 12px; color: var(--el-text-color-secondary);">已配置上下文</span>
      </el-divider>
      <div class="context-summary-tags">
        <el-tag
          v-if="totalKnowledgeCount > 0"
          size="small"
          type="primary"
        >
          知识库 {{ totalKnowledgeCount }} 篇
        </el-tag>
        <el-tag
          v-if="localConfig.req_ids?.length"
          size="small"
        >
          需求 {{ localConfig.req_ids.length }} 项
        </el-tag>
        <el-tag
          v-if="localConfig.sub_req_ids?.length"
          size="small"
        >
          子需求 {{ localConfig.sub_req_ids.length }} 项
        </el-tag>
        <el-tag
          v-if="localConfig.defect_ids?.length"
          size="small"
          type="warning"
        >
          缺陷 {{ localConfig.defect_ids.length }} 项
        </el-tag>
        <el-tag
          v-if="localConfig.case_ids?.length"
          size="small"
          type="success"
        >
          用例 {{ localConfig.case_ids.length }} 项
        </el-tag>
      </div>
    </div>
  </div>
</template>

<script setup>
/**
 * 上下文多维选择器组件
 * 功能描述：提供项目（可选）、知识库多维度参考（层级树+多选）、需求、缺陷、历史用例的上下文配置
 * 参数：
 *   contextConfig (Object): 上下文配置对象（v-model）
 *   projectId (Number): 当前项目ID（可选）
 * 事件：
 *   change: 上下文配置变更时触发
 */
import { ref, reactive, computed, watch, onMounted, nextTick } from 'vue'
import {
  OfficeBuilding, Document, DocumentCopy, WarningFilled,
  List, Collection, Connection
} from '@element-plus/icons-vue'
import {
  getProjectList,
  getRequirementList,
  getRequirementDetail,
  getSubRequirementList
} from '@/api/RequirementMgt/RequirementMgtView'
import { getDefectDetail, getDefectList } from '@/api/QualityMgt/QualityMgt'
import { listTestCases } from '@/api/TestMgt/TestCase'
import { getKnowledgeTree } from '@/api/AITestCase/knowledge'

const props = defineProps({
  contextConfig: {
    type: Object,
    default: () => ({
      project_id: null,
      req_ids: [],
      sub_req_ids: [],
      defect_ids: [],
      case_ids: [],
      doc_ids: [],
      knowledge_doc_ids: {}
    })
  },
  projectId: {
    type: Number,
    default: null
  }
})

const emit = defineEmits(['update:contextConfig', 'change'])

/**
 * 知识库维度定义
 */
const knowledgeDimensions = [
  { key: 'requirement', label: '需求文档', icon: Document, tagType: 'primary' },
  { key: 'api_doc', label: '接口文档', icon: Connection, tagType: 'success' },
  { key: 'test_case', label: '测试用例', icon: List, tagType: 'warning' },
  { key: 'defect', label: '缺陷记录', icon: WarningFilled, tagType: 'danger' },
  { key: 'manual', label: '规范文档', icon: Collection, tagType: 'info' }
]

/* 本地配置副本 */
const localConfig = reactive({
  project_id: props.projectId || props.contextConfig.project_id || null,
  req_ids: [...(props.contextConfig.req_ids || [])],
  sub_req_ids: [...(props.contextConfig.sub_req_ids || [])],
  defect_ids: [...(props.contextConfig.defect_ids || [])],
  case_ids: [...(props.contextConfig.case_ids || [])],
  doc_ids: [...(props.contextConfig.doc_ids || [])],
  knowledge_doc_ids: { ...(props.contextConfig.knowledge_doc_ids || {}) }
})

/* 下拉选项数据 */
const projectList = ref([])
const requirementOptions = ref([])
const subRequirementOptions = ref([])
const defectOptions = ref([])
const caseOptions = ref([])

/* 知识库树形数据（后端返回的原始数据） */
const knowledgeTreeRaw = ref({})

/* 折叠面板激活的维度 */
const activeDimensions = ref([])
/* 是否正在根据外部 props 回填数据 */
const syncingFromProps = ref(false)

/* 树形组件引用映射 */
const treeRefs = {}

/* 加载状态 */
const reqSearchLoading = ref(false)
const defectSearchLoading = ref(false)
const caseSearchLoading = ref(false)
/* 历史用例下拉是否已完成首次加载 */
const caseOptionsInitialized = ref(false)
/* 当前历史用例是否已回退到全局可见范围 */
const caseFallbackToGlobal = ref(false)
/* 最近一次回填签名，避免重复请求 */
const lastHydrationSignature = ref('')

/**
 * el-tree 的 props 配置
 */
const treeProps = {
  children: 'children',
  label: 'label'
}

/**
 * 保存树组件引用
 * 参数：
 *   key (string): 维度标识
 *   el (Object): 组件实例
 */
function setTreeRef(key, el) {
  if (el) {
    treeRefs[key] = el
  }
}

/**
 * 根据维度 key 获取对应的树形数据
 * 参数：
 *   docType (string): 文档类型标识
 * 返回：
 *   Array: el-tree 所需的树形数据
 */
function getTreeData(docType) {
  const rawProjects = knowledgeTreeRaw.value[docType] || []
  return rawProjects.map(proj => ({
    id: `proj-${docType}-${proj.project_id}`,
    label: proj.project_name,
    children: (proj.docs || []).map(doc => ({
      id: doc.doc_id,
      label: doc.doc_name
    }))
  }))
}

/**
 * 知识库选中文档总数
 * 返回：number
 */
const totalKnowledgeCount = computed(() => {
  let count = 0
  for (const key of Object.keys(localConfig.knowledge_doc_ids)) {
    count += (localConfig.knowledge_doc_ids[key] || []).length
  }
  return count
})

/**
 * 是否有任何上下文配置
 * 返回：boolean
 */
const hasAnyContext = computed(() => {
  return totalKnowledgeCount.value
    + (localConfig.req_ids?.length || 0)
    + (localConfig.sub_req_ids?.length || 0)
    + (localConfig.defect_ids?.length || 0)
    + (localConfig.case_ids?.length || 0) > 0
})

/**
 * 历史用例辅助提示文案
 * 返回：
 *   string: 提示内容
 */
const caseHelperText = computed(() => {
  if (caseFallbackToGlobal.value) {
    return '当前项目暂无历史用例，已自动展示你可访问范围内的历史用例。'
  }

  if (
    localConfig.project_id
    && caseOptionsInitialized.value
    && !caseSearchLoading.value
    && caseOptions.value.length === 0
  ) {
    return '当前项目暂无历史用例，可切换项目或直接使用其它上下文材料。'
  }

  return ''
})

/**
 * 历史用例空数据文案
 * 返回：
 *   string: 空状态文案
 */
const caseEmptyText = computed(() => {
  if (localConfig.project_id && !caseFallbackToGlobal.value) {
    return '当前项目暂无历史用例'
  }
  return '暂无历史用例'
})

/**
 * 统一解析列表接口返回项
 * 参数：
 *   res (Object): 接口响应
 * 返回：
 *   Array: 列表项数组
 */
function normalizeListItems(res) {
  if (!res || res.code !== 200) {
    return []
  }
  return res.data?.items || res.data || []
}

/**
 * 按主键合并选项列表，保留已选项标签
 * 参数：
 *   currentOptions (Array): 当前选项
 *   incomingOptions (Array): 新选项
 *   keyField (string): 主键字段名
 * 返回：
 *   Array: 合并后的选项
 */
function mergeOptionsByKey(currentOptions, incomingOptions, keyField) {
  const optionMap = new Map()
  ;[...(currentOptions || []), ...(incomingOptions || [])].forEach(option => {
    const key = option?.[keyField]
    if (key !== undefined && key !== null) {
      optionMap.set(key, option)
    }
  })
  return Array.from(optionMap.values())
}

/**
 * 获取当前已选项对应的选项对象
 * 参数：
 *   currentOptions (Array): 当前选项
 *   selectedIds (Array): 已选 ID 列表
 *   keyField (string): 主键字段名
 * 返回：
 *   Array: 已选项对象列表
 */
function pickSelectedOptions(currentOptions, selectedIds, keyField) {
  const selectedSet = new Set(selectedIds || [])
  return (currentOptions || []).filter(option => selectedSet.has(option?.[keyField]))
}

/**
 * 构造当前回填签名
 * 返回：
 *   string: 回填签名
 */
function buildHydrationSignature() {
  const sortIds = ids => [...(ids || [])].sort((first, second) => Number(first) - Number(second))
  return JSON.stringify({
    project_id: localConfig.project_id || null,
    req_ids: sortIds(localConfig.req_ids),
    sub_req_ids: sortIds(localConfig.sub_req_ids),
    defect_ids: sortIds(localConfig.defect_ids),
    case_ids: sortIds(localConfig.case_ids)
  })
}

/**
 * 查询历史用例列表，支持项目范围和全局可见范围
 * 参数：
 *   keyword (string): 搜索关键字
 *   withProjectScope (boolean): 是否附带当前项目过滤
 * 返回：
 *   Array: 历史用例列表
 */
async function fetchCaseOptions(keyword, withProjectScope = true) {
  const params = { case_name: keyword || '' }
  if (withProjectScope && localConfig.project_id) {
    params.project_id = localConfig.project_id
  }
  const res = await listTestCases(params)
  return normalizeListItems(res)
}

/**
 * 根据已选需求加载子需求选项
 * 参数：
 *   requirementIds (Array): 需求 ID 列表
 * 返回：
 *   Array: 子需求选项
 */
async function loadSubRequirementOptions(requirementIds) {
  const uniqueRequirementIds = [...new Set(requirementIds || [])].filter(Boolean)
  if (uniqueRequirementIds.length === 0) {
    subRequirementOptions.value = []
    return []
  }

  const responses = await Promise.all(
    uniqueRequirementIds.map(requirementId => getSubRequirementList({ requirement_id: requirementId }))
  )
  const mergedOptions = responses.flatMap(res => normalizeListItems(res))
  subRequirementOptions.value = mergeOptionsByKey(subRequirementOptions.value, mergedOptions, 'sub_req_id')
  return subRequirementOptions.value
}

/**
 * 回填已选需求名称
 * 参数：
 *   requirementIds (Array): 需求 ID 列表
 */
async function hydrateSelectedRequirements(requirementIds) {
  const missingIds = [...new Set(requirementIds || [])].filter(
    reqId => !requirementOptions.value.some(option => option.req_id === reqId)
  )
  if (missingIds.length === 0) {
    return
  }

  const responses = await Promise.all(missingIds.map(reqId => getRequirementDetail(reqId)))
  const options = responses
    .filter(res => res?.code === 200 && res.data?.req_id)
    .map(res => res.data)
  requirementOptions.value = mergeOptionsByKey(requirementOptions.value, options, 'req_id')
}

/**
 * 回填已选缺陷名称
 * 参数：
 *   defectIds (Array): 缺陷 ID 列表
 */
async function hydrateSelectedDefects(defectIds) {
  const missingIds = [...new Set(defectIds || [])].filter(
    defectId => !defectOptions.value.some(option => option.defect_id === defectId)
  )
  if (missingIds.length === 0) {
    return
  }

  const responses = await Promise.all(missingIds.map(defectId => getDefectDetail(defectId)))
  const options = responses
    .filter(res => res?.code === 200 && res.data?.defect_id)
    .map(res => res.data)
  defectOptions.value = mergeOptionsByKey(defectOptions.value, options, 'defect_id')
}

/**
 * 回填已选历史用例名称
 * 参数：
 *   caseIds (Array): 用例 ID 列表
 */
async function hydrateSelectedCases(caseIds) {
  const missingIds = [...new Set(caseIds || [])].filter(
    caseId => !caseOptions.value.some(option => option.case_id === caseId)
  )
  if (missingIds.length === 0) {
    return
  }

  const responses = await Promise.all(missingIds.map(caseId => listTestCases({ case_id: caseId })))
  const options = responses
    .map(res => normalizeListItems(res)[0])
    .filter(Boolean)
  caseOptions.value = mergeOptionsByKey(caseOptions.value, options, 'case_id')
}

/**
 * 回填当前会话已选项的显示名称
 * 参数：
 *   force (boolean): 是否强制回填
 */
async function hydrateSelectedContextOptions(force = false) {
  const signature = buildHydrationSignature()
  if (!force && signature === lastHydrationSignature.value) {
    return
  }
  lastHydrationSignature.value = signature

  try {
    await Promise.all([
      hydrateSelectedRequirements(localConfig.req_ids),
      hydrateSelectedDefects(localConfig.defect_ids),
      hydrateSelectedCases(localConfig.case_ids)
    ])

    if (localConfig.req_ids?.length > 0) {
      await loadSubRequirementOptions(localConfig.req_ids)
    } else {
      subRequirementOptions.value = []
    }
  } catch (error) {
    console.error('回填上下文选项失败:', error)
  }
}

/**
 * 加载项目列表
 */
async function loadProjects() {
  try {
    const res = await getProjectList({ page: 1, page_size: 200 })
    if (res.rows) {
      projectList.value = res.rows
    } else if (res.code === 200) {
      projectList.value = res.data?.items || res.data || []
    }
  } catch (error) {
    console.error('加载项目列表失败:', error)
  }
}

/**
 * 加载知识库树形数据
 */
async function loadKnowledgeTree() {
  try {
    const res = await getKnowledgeTree()
    if (res.code === 200) {
      knowledgeTreeRaw.value = res.data || {}
    }
  } catch (error) {
    console.error('加载知识库树形数据失败:', error)
  }
}

/**
 * 树形组件勾选变更处理
 * 参数：
 *   docType (string): 文档类型
 *   checkData (Object): el-tree check 事件返回的 { checkedNodes, checkedKeys, ... }
 */
function handleTreeCheck(docType, checkData) {
  /* 只取叶子节点（实际文档），过滤掉项目分组节点 */
  const docIds = (checkData.checkedKeys || []).filter(key => typeof key === 'number')
  localConfig.knowledge_doc_ids[docType] = docIds
  /* 同步更新 doc_ids（所有维度的文档 ID 合并） */
  syncDocIds()
  emitChange()
}

/**
 * 合并所有维度已选文档 ID 到 doc_ids
 */
function syncDocIds() {
  const allIds = []
  for (const key of Object.keys(localConfig.knowledge_doc_ids)) {
    allIds.push(...(localConfig.knowledge_doc_ids[key] || []))
  }
  localConfig.doc_ids = allIds
}

/**
 * 项目变更处理
 * 参数：
 *   _projectId (number|null): 选中的项目ID
 */
function handleProjectChange(_projectId) {
  localConfig.req_ids = []
  localConfig.sub_req_ids = []
  localConfig.defect_ids = []
  localConfig.case_ids = []
  requirementOptions.value = []
  subRequirementOptions.value = []
  defectOptions.value = []
  caseOptions.value = []
  caseFallbackToGlobal.value = false
  emitChange()
}

/**
 * 搜索需求（远程搜索）
 * 参数：
 *   keyword (string): 搜索关键字
 */
async function searchRequirements(keyword) {
  reqSearchLoading.value = true
  try {
    const params = { search_term: keyword || '', page: 1, page_size: 50 }
    if (localConfig.project_id) {
      params.project_id = localConfig.project_id
    }
    const res = await getRequirementList(params)
    const items = normalizeListItems(res)
    requirementOptions.value = mergeOptionsByKey(
      pickSelectedOptions(requirementOptions.value, localConfig.req_ids, 'req_id'),
      items,
      'req_id'
    )
  } catch (error) {
    console.error('搜索需求失败:', error)
  } finally {
    reqSearchLoading.value = false
  }
}

/**
 * 需求变更处理 — 联动加载子需求
 */
async function handleReqChange() {
  localConfig.sub_req_ids = []
  subRequirementOptions.value = []

  if (localConfig.req_ids?.length > 0) {
    try {
      await loadSubRequirementOptions(localConfig.req_ids)
    } catch (error) {
      console.error('加载子需求失败:', error)
    }
  }
}

/**
 * 搜索缺陷（远程搜索）
 * 参数：
 *   keyword (string): 搜索关键字
 */
async function searchDefects(keyword) {
  defectSearchLoading.value = true
  try {
    const params = { search_term: keyword || '', page: 1, page_size: 50 }
    if (localConfig.project_id) {
      params.project_id = localConfig.project_id
    }
    const res = await getDefectList(params)
    const items = normalizeListItems(res)
    defectOptions.value = mergeOptionsByKey(
      pickSelectedOptions(defectOptions.value, localConfig.defect_ids, 'defect_id'),
      items,
      'defect_id'
    )
  } catch (error) {
    console.error('搜索缺陷失败:', error)
  } finally {
    defectSearchLoading.value = false
  }
}

/**
 * 搜索历史用例（远程搜索）
 * 参数：
 *   keyword (string): 搜索关键字
 */
async function searchCases(keyword) {
  caseSearchLoading.value = true
  try {
    let items = await fetchCaseOptions(keyword, true)
    caseFallbackToGlobal.value = false

    if (localConfig.project_id && items.length === 0) {
      items = await fetchCaseOptions(keyword, false)
      caseFallbackToGlobal.value = items.length > 0
    }

    caseOptions.value = mergeOptionsByKey(
      pickSelectedOptions(caseOptions.value, localConfig.case_ids, 'case_id'),
      items,
      'case_id'
    )
    caseOptionsInitialized.value = true
  } catch (error) {
    console.error('搜索用例失败:', error)
  } finally {
    caseSearchLoading.value = false
  }
}

/**
 * 历史用例下拉框显隐处理
 * 参数：
 *   visible (boolean): 下拉框是否展开
 */
async function handleCaseDropdownVisibleChange(visible) {
  if (!visible) {
    return
  }
  if (!caseOptionsInitialized.value || caseOptions.value.length === 0) {
    await searchCases('')
  }
}

/**
 * 触发变更事件
 */
function emitChange() {
  if (syncingFromProps.value) {
    return
  }
  const config = { ...localConfig }
  emit('update:contextConfig', config)
  emit('change', config)
}

/**
 * 将外部上下文配置同步到本地表单状态
 * 参数：
 *   config (Object): 外部上下文配置
 */
function syncLocalConfigFromProps(config) {
  syncingFromProps.value = true
  localConfig.project_id = config?.project_id || null
  localConfig.req_ids = [...(config?.req_ids || [])]
  localConfig.sub_req_ids = [...(config?.sub_req_ids || [])]
  localConfig.defect_ids = [...(config?.defect_ids || [])]
  localConfig.case_ids = [...(config?.case_ids || [])]
  localConfig.doc_ids = [...(config?.doc_ids || [])]
  localConfig.knowledge_doc_ids = { ...(config?.knowledge_doc_ids || {}) }

  nextTick(() => {
    Object.keys(treeRefs).forEach(key => {
      treeRefs[key]?.setCheckedKeys(localConfig.knowledge_doc_ids[key] || [])
    })
    syncingFromProps.value = false
  })
}

/* 监听本地配置变化（排除 knowledge_doc_ids 的深度监听已由 handleTreeCheck 处理） */
watch(() => [
  localConfig.project_id,
  localConfig.req_ids,
  localConfig.sub_req_ids,
  localConfig.defect_ids,
  localConfig.case_ids
], () => {
  emitChange()
}, { deep: true })

/* 监听外部 projectId 变化 */
watch(() => props.projectId, (val) => {
  if (val !== undefined && val !== localConfig.project_id) {
    localConfig.project_id = val
  }
})

watch(() => localConfig.project_id, () => {
  caseOptionsInitialized.value = false
  caseFallbackToGlobal.value = false
  caseOptions.value = []
})

watch(() => localConfig.case_ids, async (val) => {
  if ((val || []).length > 0 && caseOptions.value.length === 0) {
    await hydrateSelectedCases(val)
    if (caseOptions.value.length === 0) {
      await searchCases('')
    }
  }
}, { deep: true })

watch(() => props.contextConfig, (val) => {
  syncLocalConfigFromProps(val || {})
  void hydrateSelectedContextOptions()
}, { deep: true, immediate: true })

onMounted(() => {
  loadProjects()
  loadKnowledgeTree()
  /* 如果已有项目ID，加载需求列表 */
  if (localConfig.project_id) {
    void searchRequirements('')
  }
  void hydrateSelectedContextOptions()
})
</script>

<style scoped>
/* 搜索关联区域两列网格 */
.context-search-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 10px;
  margin-top: 4px;
}

/* 知识库维度折叠面板 */
.knowledge-dimensions {
  border: none;
}

.knowledge-dimensions :deep(.el-collapse-item) {
  margin-bottom: 0;
  border: none;
  border-radius: 0;
  background: transparent;
}

.knowledge-dimensions :deep(.el-collapse-item__header) {
  height: 34px;
  line-height: 34px;
  padding: 0 4px;
  border-bottom: none;
  background: transparent;
  font-size: 13px;
}

.knowledge-dimensions :deep(.el-collapse-item__wrap) {
  border-bottom: none;
}

.knowledge-dimensions :deep(.el-collapse-item__content) {
  padding: 0 0 8px;
}

.dimension-title {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  font-weight: 500;
  color: #606266;
}

.dimension-tree-wrapper {
  padding: 0 4px;
  max-height: 200px;
  overflow-y: auto;
}

.dimension-tree-wrapper :deep(.el-tree) {
  padding: 0;
  border-radius: 0;
  background: transparent;
  border: none;
}

.dimension-tree-wrapper :deep(.el-tree-node__content) {
  height: 30px;
  font-size: 13px;
  border-radius: 4px;
}

.dimension-tree-wrapper :deep(.el-tree-node__content:hover) {
  background: #f5f7fa;
}

.dimension-empty {
  font-size: 12px;
  color: #909399;
  padding: 12px 0;
  text-align: center;
}

.context-field-tip {
  margin-top: 6px;
  font-size: 12px;
  line-height: 1.5;
  color: #909399;
}
</style>
