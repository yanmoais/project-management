<template>
  <el-dialog
    v-model="visible"
    :title="isEdit ? '编辑测试点' : '新增测试点'"
    width="640px"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="formData"
      label-width="80px"
    >
      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item
            label="名称"
            prop="name"
            :rules="{ required: true, message: '请输入名称' }"
          >
            <el-input
              v-model="formData.name"
              placeholder="测试点名称"
            />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item
            label="分类"
            prop="category"
          >
            <el-select
              v-model="formData.category"
              placeholder="请选择分类"
              style="width: 100%;"
            >
              <el-option
                label="功能测试"
                value="功能测试"
              />
              <el-option
                label="性能测试"
                value="性能测试"
              />
              <el-option
                label="兼容性测试"
                value="兼容性测试"
              />
              <el-option
                label="安全测试"
                value="安全测试"
              />
              <el-option
                label="接口测试"
                value="接口测试"
              />
              <el-option
                label="回归测试"
                value="回归测试"
              />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>
      
      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item
            label="来源"
            prop="source"
          >
            <el-input
              v-model="formData.source"
              placeholder="如: REQ-1001"
            />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item
            label="优先级"
            prop="priority"
          >
            <el-select
              v-model="formData.priority"
              placeholder="选择优先级"
            >
              <el-option
                label="P0"
                value="P0"
              />
              <el-option
                label="P1"
                value="P1"
              />
              <el-option
                label="P2"
                value="P2"
              />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>

      <el-form-item
        label="描述"
        prop="description"
      >
        <el-input
          v-model="formData.description"
          type="textarea"
          :rows="3"
          placeholder="测试点详细描述"
        />
      </el-form-item>

      <el-form-item label="测试场景">
        <div
          v-for="(scene, index) in formData.scenarios"
          :key="index"
          style="display: flex; gap: 8px; margin-bottom: 8px; width: 100%;"
        >
          <el-input
            v-model="formData.scenarios[index]"
            placeholder="测试场景描述"
          />
          <el-button
            type="danger"
            plain
            icon="Delete"
            circle
            @click="removeScenario(index)"
          />
        </div>
        <el-button
          type="primary"
          plain
          size="small"
          @click="addScenario"
        >
          添加场景
        </el-button>
      </el-form-item>
    </el-form>
    
    <template #footer>
      <el-button @click="visible = false">
        取消
      </el-button>
      <el-button
        type="primary"
        @click="handleConfirm"
      >
        确认
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
/**
 * 测试点编辑与新增弹窗
 * 功能描述：CRUD 测试点详情
 */
import { ref, watch } from 'vue'

const props = defineProps({
  modelValue: Boolean,
  pointData: {
    type: Object,
    default: () => null
  }
})

const emit = defineEmits(['update:modelValue', 'save'])

const visible = ref(props.modelValue)
const formRef = ref(null)
const isEdit = ref(false)

const formData = ref({
  name: '',
  category: '',
  source: '',
  priority: 'P1',
  description: '',
  scenarios: [],
  is_confirmed: 1
})

watch(() => props.modelValue, (val) => {
  visible.value = val
  if (val) {
    if (props.pointData) {
      isEdit.value = true
      formData.value = JSON.parse(JSON.stringify(props.pointData))
      if (!Array.isArray(formData.value.scenarios)) {
        formData.value.scenarios = []
      }
    } else {
      isEdit.value = false
      formData.value = {
        name: '',
        category: '',
        source: '',
        priority: 'P1',
        description: '',
        scenarios: [],
        is_confirmed: 1
      }
    }
  }
})

watch(visible, (val) => {
  emit('update:modelValue', val)
})

/**
 * 增加测试场景
 */
function addScenario() {
  formData.value.scenarios.push('')
}

/**
 * 移除测试场景
 * 参数: index (Number)
 */
function removeScenario(index) {
  formData.value.scenarios.splice(index, 1)
}

/**
 * 关闭处理
 */
function handleClose() {
  formRef.value?.clearValidate()
}

/**
 * 确认保存
 */
function handleConfirm() {
  formRef.value?.validate((valid) => {
    if (valid) {
      emit('save', JSON.parse(JSON.stringify(formData.value)))
      visible.value = false
    }
  })
}
</script>
