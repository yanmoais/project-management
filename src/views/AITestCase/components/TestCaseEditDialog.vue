<template>
  <el-dialog
    v-model="visible"
    :title="isEdit ? '编辑测试用例' : '新增测试用例'"
    width="800px"
    @close="handleClose"
  >
    <el-form
      ref="formRef"
      :model="formData"
      label-width="80px"
    >
      <el-row :gutter="20">
        <el-col :span="16">
          <el-form-item
            label="名称"
            prop="case_name"
            :rules="{ required: true, message: '请输入用例名称' }"
          >
            <el-input
              v-model="formData.case_name"
              placeholder="测试用例名称"
            />
          </el-form-item>
        </el-col>
        <el-col :span="8">
          <el-form-item
            label="类型"
            prop="case_type"
          >
            <el-select
              v-model="formData.case_type"
              placeholder="请选择用例类型"
              style="width: 100%;"
            >
              <el-option
                label="功能用例"
                value="功能用例"
              />
              <el-option
                label="冒烟用例"
                value="冒烟用例"
              />
              <el-option
                label="回归用例"
                value="回归用例"
              />
              <el-option
                label="边界用例"
                value="边界用例"
              />
              <el-option
                label="异常用例"
                value="异常用例"
              />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>
      
      <el-row :gutter="20">
        <el-col :span="12">
          <el-form-item
            label="前置条件"
            prop="pre_condition"
          >
            <el-input
              v-model="formData.pre_condition"
              type="textarea"
              :rows="2"
              placeholder="执行前说明"
            />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item
            label="验证数据"
            prop="test_data"
          >
            <el-input
              v-model="formData.test_data"
              type="textarea"
              :rows="2"
              placeholder="相关测试数据"
            />
          </el-form-item>
        </el-col>
      </el-row>

      <el-row :gutter="20">
        <el-col :span="8">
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

      <!-- 测试步骤 -->
      <div style="margin-top: 12px; font-weight: 600; margin-bottom: 8px;">
        测试步骤
      </div>
      <el-table
        :data="formData.steps"
        border
        size="small"
        style="width: 100%;"
      >
        <el-table-column
          label="步骤"
          width="60"
          align="center"
        >
          <template #default="{ $index }">
            {{ $index + 1 }}
          </template>
        </el-table-column>
        <el-table-column
          label="操作步骤"
          min-width="200"
        >
          <template #default="{ row }">
            <el-input
              v-model="row.action"
              type="textarea"
              autosize
            />
          </template>
        </el-table-column>
        <el-table-column
          label="预期结果"
          min-width="200"
        >
          <template #default="{ row }">
            <el-input
              v-model="row.expected"
              type="textarea"
              autosize
            />
          </template>
        </el-table-column>
        <el-table-column
          label="操作"
          width="60"
          align="center"
        >
          <template #default="{ $index }">
            <el-button
              type="danger"
              plain
              icon="Delete"
              circle
              size="small"
              @click="removeStep($index)"
            />
          </template>
        </el-table-column>
      </el-table>
      <div style="margin-top: 10px;">
        <el-button
          type="primary"
          plain
          size="small"
          @click="addStep"
        >
          增加步骤
        </el-button>
      </div>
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
 * 测试用例编辑与新增弹窗
 * 功能描述：CRUD 测试用例包含执行步骤等
 */
import { ref, watch } from 'vue'

const props = defineProps({
  modelValue: Boolean,
  caseData: {
    type: Object,
    default: () => null
  }
})

const emit = defineEmits(['update:modelValue', 'save'])

const visible = ref(props.modelValue)
const formRef = ref(null)
const isEdit = ref(false)

const formData = ref({
  case_name: '',
  case_type: '',
  pre_condition: '',
  test_data: '',
  priority: 'P1',
  steps: [],
  selected: true
})

watch(() => props.modelValue, (val) => {
  visible.value = val
  if (val) {
    if (props.caseData) {
      isEdit.value = true
      formData.value = JSON.parse(JSON.stringify(props.caseData))
      if (!Array.isArray(formData.value.steps)) {
        formData.value.steps = []
      }
    } else {
      isEdit.value = false
      formData.value = {
        case_name: '',
        case_type: '',
        pre_condition: '',
        test_data: '',
        priority: 'P1',
        steps: [{ action: '', expected: '' }],
        selected: true
      }
    }
  }
})

watch(visible, (val) => {
  emit('update:modelValue', val)
})

/**
 * 增加执行步骤
 */
function addStep() {
  formData.value.steps.push({ action: '', expected: '' })
}

/**
 * 移除执行步骤
 * 参数: index (Number)
 */
function removeStep(index) {
  formData.value.steps.splice(index, 1)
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
      // 过滤空步骤并补充序号
      formData.value.steps = formData.value.steps.filter(s => s.action || s.expected).map((s, i) => ({
        ...s,
        step_no: i + 1
      }))
      emit('save', JSON.parse(JSON.stringify(formData.value)))
      visible.value = false
    }
  })
}
</script>
