<template>
  <el-dialog
    v-model="dialogVisible"
    title="模型管理"
    width="720px"
    append-to-body
    @closed="handleClosed"
  >
    <div class="model-manage-container">
      <div class="actions-bar">
        <el-button
          type="primary"
          @click="handleCreateConfig"
        >
          <el-icon><Plus /></el-icon>
          新增模型配置
        </el-button>
      </div>

      <div class="table-section-title">
        自定义模型
      </div>
      <el-table
        v-loading="loading"
        :data="customModels"
        stripe
        class="model-table"
      >
        <el-table-column
          prop="provider_name"
          label="提供商"
          width="120"
        />
        <el-table-column
          prop="model_identifier"
          label="模型标识"
        />
        <el-table-column
          prop="model_display_name"
          label="显示名"
        />
        <el-table-column
          prop="api_protocol"
          label="协议"
          width="100"
        >
          <template #default="{ row }">
            <el-tag size="small">
              {{ row.api_protocol }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          prop="is_default"
          label="状态"
          width="80"
        >
          <template #default="{ row }">
            <el-tag
              v-if="row.is_default"
              type="success"
              size="small"
            >
              默认
            </el-tag>
            <el-tag
              v-else
              type="info"
              size="small"
            >
              普通
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="120"
          fixed="right"
        >
          <template #default="{ row }">
            <el-button
              link
              type="primary"
              size="small"
              @click="handleEditConfig(row)"
            >
              编辑
            </el-button>
            <el-popconfirm
              title="确定要删除这个模型配置吗？"
              @confirm="handleDeleteConfig(row.config_id)"
            >
              <template #reference>
                <el-button
                  link
                  type="danger"
                  size="small"
                >
                  删除
                </el-button>
              </template>
            </el-popconfirm>
          </template>
        </el-table-column>
      </el-table>

      <div class="table-section-title mt-4">
        系统预置模型
      </div>
      <el-table
        :data="systemModels"
        stripe
        class="model-table system-table"
      >
        <el-table-column
          prop="provider_name"
          label="提供商"
          width="120"
        />
        <el-table-column
          prop="model_id"
          label="模型标识"
        />
        <el-table-column
          prop="model_name"
          label="显示名"
        />
        <el-table-column
          prop="max_tokens"
          label="最大上下文"
        >
          <template #default="{ row }">
            {{ row.max_tokens }}
          </template>
        </el-table-column>
      </el-table>
    </div>

    <!-- 新增/编辑子表单 -->
    <CustomModelFormDialog
      v-model:visible="drawerVisible"
      :mode="formMode"
      :form-data="currentFormData"
      :saving="submitLoading"
      @submit="submitForm"
      @cancel="drawerVisible = false"
    />
  </el-dialog>
</template>

<script setup>
import { ref, computed, reactive, watch } from 'vue'
import { ElMessage } from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { useAITestCaseStore } from '@/store/AITestCase/aiTestCase'
import { getCustomModelList, createCustomModel, updateCustomModel, deleteCustomModel } from '@/api/AITestCase/aiGeneration'
import CustomModelFormDialog from './CustomModelFormDialog.vue'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:modelValue', 'changed'])

const store = useAITestCaseStore()

const dialogVisible = computed({
  get: () => props.modelValue,
  set: (val) => emit('update:modelValue', val)
})

const loading = ref(false)
const customModels = ref([])

// 系统模型就是 store.availableModels 里 is_custom 为假或未定义的
const systemModels = computed(() => {
  return store.availableModels.filter(m => !m.is_custom)
})

// 获取自定义模型列表
const fetchCustomModels = async () => {
  try {
    loading.value = true
    const res = await getCustomModelList()
    customModels.value = res.data || []
  } catch (error) {
    ElMessage.error('获取自定义模型列表失败')
  } finally {
    loading.value = false
  }
}

watch(() => props.modelValue, (val) => {
  if (val) {
    fetchCustomModels()
  }
})

const handleClosed = () => {
  // 弹窗关闭时触发事件，如果有变更让外部刷新 store.availableModels
}

// 子表单相关
const drawerVisible = ref(false)
const formMode = ref('create')
const submitLoading = ref(false)
const editingId = ref(null)
const currentFormData = ref({})

const handleCreateConfig = () => {
  formMode.value = 'create'
  editingId.value = null
  currentFormData.value = {}
  drawerVisible.value = true
}

const handleEditConfig = (row) => {
  formMode.value = 'edit'
  editingId.value = row.config_id
  currentFormData.value = { ...row }
  drawerVisible.value = true
}

const submitForm = async (payload) => {
  try {
    submitLoading.value = true
    if (formMode.value === 'edit') {
      await updateCustomModel(editingId.value, payload)
      ElMessage.success('模型配置已更新')
    } else {
      await createCustomModel(payload)
      ElMessage.success('模型配置已添加')
    }
    
    drawerVisible.value = false
    await fetchCustomModels()
    // 通知外部更新选择器数据
    emit('changed')
    store.fetchAvailableModels()
  } catch (error) {
    // 错误由请求拦截器处理，或这里统一提示
  } finally {
    submitLoading.value = false
  }
}

const handleDeleteConfig = async (id) => {
  try {
    await deleteCustomModel(id)
    ElMessage.success('已删除自定义模型')
    await fetchCustomModels()
    emit('changed')
    store.fetchAvailableModels()
  } catch (error) {
    ElMessage.error('删除失败')
  }
}
</script>

<style scoped>
.model-manage-container {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.actions-bar {
  display: flex;
  justify-content: flex-end;
}
.table-section-title {
  font-size: 14px;
  font-weight: 600;
  color: var(--el-text-color-primary);
  margin-bottom: 8px;
}
.mt-4 {
  margin-top: 16px;
}
.w-full {
  width: 100%;
}
.model-table {
  border: 1px solid var(--el-border-color-lighter);
  border-radius: 4px;
}
.system-table {
  opacity: 0.8;
}
.config-form {
  padding-right: 20px;
}
</style>
