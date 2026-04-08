<template>
  <el-dialog
    :model-value="modelValue"
    title="保存测试用例到数据库"
    width="640px"
    :close-on-click-modal="false"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <el-form
      :model="saveForm"
      label-width="100px"
    >
      <!-- 目标项目 -->
      <el-form-item
        label="目标项目"
        required
      >
        <el-select
          v-model="saveForm.project_id"
          style="width: 100%;"
          disabled
        >
          <el-option
            v-for="p in projectList"
            :key="p.project_id"
            :label="p.project_name"
            :value="p.project_id"
          />
        </el-select>
      </el-form-item>

      <!-- 目标模块 -->
      <el-form-item
        label="用例模块"
        required
      >
        <el-tree-select
          v-model="saveForm.module_id"
          :data="moduleTree"
          :render-after-expand="false"
          placeholder="选择用例所属模块"
          style="width: 100%;"
          check-strictly
          node-key="id"
          :props="{ label: 'label', children: 'children' }"
        />
      </el-form-item>

      <!-- 关联测试计划 -->
      <el-form-item label="关联计划">
        <el-select
          v-model="saveForm.plan_id"
          placeholder="选择测试计划（可选）"
          style="width: 100%;"
          clearable
          filterable
        >
          <el-option
            v-for="plan in planList"
            :key="plan.plan_id"
            :label="plan.plan_name"
            :value="plan.plan_id"
          />
        </el-select>
      </el-form-item>

      <!-- 关联需求 -->
      <el-form-item label="关联需求">
        <el-select
          v-model="saveForm.req_id"
          placeholder="选择关联需求（可选）"
          style="width: 100%;"
          clearable
          filterable
        >
          <el-option
            v-for="req in requirementList"
            :key="req.req_id"
            :label="`${req.req_code} ${req.title}`"
            :value="req.req_id"
          />
        </el-select>
      </el-form-item>

      <!-- 待保存用例预览 -->
      <el-form-item label="待保存用例">
        <el-table
          :data="selectedCases"
          border
          size="small"
          max-height="300"
        >
          <el-table-column
            prop="case_name"
            label="用例名称"
            min-width="200"
            show-overflow-tooltip
          />
          <el-table-column
            prop="case_level"
            label="级别"
            width="70"
            align="center"
          >
            <template #default="{ row }">
              <el-tag
                :type="getCaseLevelType(row.case_level)"
                size="small"
                effect="dark"
              >
                {{ row.case_level }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column
            prop="case_type"
            label="类型"
            width="80"
          />
          <el-table-column
            label="步骤数"
            width="70"
            align="center"
          >
            <template #default="{ row }">
              {{ row.steps?.length || 0 }}
            </template>
          </el-table-column>
        </el-table>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">
        取消
      </el-button>
      <el-button
        type="primary"
        :loading="saving"
        @click="handleSave"
      >
        确认入库（{{ selectedCases.length }} 条）
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * 入库保存对话框组件
 * 功能描述：选择目标项目、模块、计划后，将 AI 生成的用例批量入库
 * 参数：
 *   modelValue (Boolean): 对话框显隐（v-model）
 *   cases (Array): 待保存用例数组
 *   projectId (Number): 当前项目ID
 * 事件：
 *   saved: 保存成功
 */
import { ref, reactive, computed, watch, onMounted } from 'vue'
import { ElMessage } from 'element-plus'
import { getProjectList, getRequirementList } from '@/api/RequirementMgt/RequirementMgtView'
import { listTestPlans } from '@/api/TestMgt/TestPlan'
import { getDirectoryList } from '@/api/TestMgt/TestCase'
import { useAITestCaseStore } from '@/store/AITestCase/aiTestCase'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  },
  cases: {
    type: Array,
    default: () => []
  },
  projectId: {
    type: Number,
    default: null
  }
})

const emit = defineEmits(['update:modelValue', 'saved'])

const store = useAITestCaseStore()

/* 保存表单 */
const saveForm = reactive({
  project_id: null,
  module_id: null,
  plan_id: null,
  req_id: null
})

/* 下拉数据 */
const projectList = ref([])
const moduleTree = ref([])
const planList = ref([])
const requirementList = ref([])
const saving = ref(false)

/**
 * 获取已选用例
 * 返回：Array
 */
const selectedCases = computed(() => {
  return (props.cases || []).filter(c => c._selected !== false)
})

/**
 * 加载下拉数据
 */
async function loadOptions() {
  try {
    /* 加载项目列表 */
    const projRes = await getProjectList({ page: 1, page_size: 200 })
    if (projRes.rows) {
      projectList.value = projRes.rows
    } else if (projRes.code === 200) {
      projectList.value = projRes.data?.items || projRes.data || []
    }

    if (!saveForm.project_id) return

    /* 加载用例目录 */
    const dirRes = await getDirectoryList({ project_id: saveForm.project_id })
    if (dirRes.code === 200) {
      moduleTree.value = buildTree(dirRes.data || [])
    }

    /* 加载测试计划 */
    const planRes = await listTestPlans({ project_id: saveForm.project_id })
    if (planRes.code === 200) {
      planList.value = planRes.data?.list || planRes.data || []
    }

    /* 加载需求列表 */
    const reqRes = await getRequirementList({ project_id: saveForm.project_id, page_size: 200 })
    if (reqRes.code === 200) {
      requirementList.value = reqRes.data?.list || reqRes.data || []
    }
  } catch (error) {
    console.error('加载选项数据失败:', error)
  }
}

/**
 * 构建树形结构
 * 参数：
 *   data (Array): 平铺数据
 * 返回：Array
 */
function buildTree(data) {
  return (data || []).map(item => ({
    id: item.directory_id || item.id,
    label: item.directory_name || item.name || item.label,
    children: item.children ? buildTree(item.children) : []
  }))
}

/**
 * 保存用例到数据库
 */
async function handleSave() {
  if (!saveForm.module_id) {
    ElMessage.warning('请选择用例所属模块')
    return
  }
  if (selectedCases.value.length === 0) {
    ElMessage.warning('没有待保存的用例')
    return
  }

  saving.value = true
  try {
    const res = await store.saveCases({
      session_id: store.currentSessionId,
      project_id: saveForm.project_id,
      module_id: saveForm.module_id,
      plan_id: saveForm.plan_id,
      req_id: saveForm.req_id,
      cases: selectedCases.value
    })
    if (res.code === 200) {
      ElMessage.success(`成功入库 ${res.data?.saved_count || selectedCases.value.length} 条用例`)
      emit('saved', res.data)
      emit('update:modelValue', false)
    } else {
      ElMessage.error(res.message || '保存失败')
    }
  } catch (error) {
    ElMessage.error('保存用例失败：' + (error.message || '未知错误'))
  } finally {
    saving.value = false
  }
}

/**
 * 获取用例级别标签类型
 * 参数：
 *   level (string): 用例级别
 * 返回：string
 */
function getCaseLevelType(level) {
  const map = {
    'P0': 'danger',
    'P1': 'warning',
    'P2': 'info',
    'P3': 'info'
  }
  return map[level] || 'info'
}

/* 监听对话框打开 */
watch(() => props.modelValue, (val) => {
  if (val) {
    saveForm.project_id = props.projectId || store.contextConfig.project_id
    loadOptions()
  }
})

/* 监听项目变化重新加载 */
watch(() => saveForm.project_id, () => {
  if (props.modelValue) {
    loadOptions()
  }
})
</script>
