<template>
  <el-drawer
    v-model="drawerVisible"
    :title="isEdit ? '编辑模型配置' : '新增模型配置'"
    size="480px"
    append-to-body
    @closed="handleClosed"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="120px"
      class="config-form"
    >
      <el-form-item
        label="提供商名称"
        prop="provider_name"
      >
        <el-input
          v-model="form.provider_name"
          placeholder="如 OpenAI、Azure、Anthropic"
        />
      </el-form-item>
      <el-form-item
        label="API 协议"
        prop="api_protocol"
      >
        <el-select
          v-model="form.api_protocol"
          placeholder="请选择"
          style="width: 100%;"
        >
          <el-option
            label="OpenAI Compatible"
            value="openai_compatible"
          />
          <el-option
            label="Azure"
            value="azure"
          />
          <el-option
            label="Anthropic"
            value="anthropic"
          />
          <el-option
            label="Custom"
            value="custom"
          />
        </el-select>
      </el-form-item>
      <el-form-item
        label="API Base URL"
        prop="api_base_url"
      >
        <el-input
          v-model="form.api_base_url"
          placeholder="例如 https://api.openai.com/v1"
        />
      </el-form-item>
      <el-form-item
        label="API Key"
        prop="api_key"
      >
        <el-input
          v-model="form.api_key"
          type="password"
          show-password
          placeholder="请输入 API Key"
        />
      </el-form-item>
      <el-form-item
        label="模型标识"
        prop="model_identifier"
      >
        <el-input
          v-model="form.model_identifier"
          placeholder="如 gpt-4o、claude-3.5-sonnet"
        />
      </el-form-item>
      <el-form-item
        label="模型显示名"
        prop="model_display_name"
      >
        <el-input
          v-model="form.model_display_name"
          placeholder="缺省等于模型标识"
        />
      </el-form-item>
      <el-form-item
        label="最大上下文"
        prop="max_context_length"
      >
        <el-input-number
          v-model="form.max_context_length"
          :min="1"
          :step="1000"
          placeholder="默认 128000"
          style="width: 100%;"
        />
      </el-form-item>
      <el-form-item
        label="是否默认"
        prop="is_default"
      >
        <el-switch v-model="form.is_default" />
      </el-form-item>
    </el-form>
    <template #footer>
      <div style="flex: auto">
        <el-button @click="drawerVisible = false">
          取消
        </el-button>
        <el-button
          type="primary"
          :loading="saving"
          @click="handleSubmit"
        >
          确认
        </el-button>
      </div>
    </template>
  </el-drawer>
</template>

<script setup>
import { ref, computed, reactive, watch, nextTick } from 'vue'

const props = defineProps({
  visible: {
    type: Boolean,
    default: false
  },
  mode: {
    type: String,
    default: 'create' // 'create' or 'edit'
  },
  formData: {
    type: Object,
    default: () => ({})
  },
  saving: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['update:visible', 'submit', 'cancel'])

const drawerVisible = computed({
  get: () => props.visible,
  set: (val) => emit('update:visible', val)
})

const isEdit = computed(() => props.mode === 'edit')
const formRef = ref(null)

const defaultForm = {
  provider_name: '',
  api_protocol: 'openai_compatible',
  api_base_url: '',
  api_key: '',
  model_identifier: '',
  model_display_name: '',
  max_context_length: 128000,
  is_default: false
}

const form = reactive({ ...defaultForm })

const rules = reactive({
  provider_name: [{ required: true, message: '请输入提供商名称', trigger: 'blur' }],
  api_protocol: [{ required: true, message: '请选择协议', trigger: 'change' }],
  api_base_url: [{ required: true, message: '请输入 API Base URL', trigger: 'blur' }],
  model_identifier: [{ required: true, message: '请输入模型标识', trigger: 'blur' }],
  api_key: [{ required: true, message: '请输入 API Key', trigger: 'blur' }]
})

watch(
  () => props.visible,
  (val) => {
    if (val) {
      if (isEdit.value && props.formData) {
        Object.assign(form, {
          provider_name: props.formData.provider_name,
          api_protocol: props.formData.api_protocol,
          api_base_url: props.formData.api_base_url,
          api_key: '',
          model_identifier: props.formData.model_identifier,
          model_display_name: props.formData.model_display_name,
          max_context_length: props.formData.max_context_length || 128000,
          is_default: props.formData.is_default
        })
        rules.api_key = [] // 编辑时非必填
      } else {
        Object.assign(form, defaultForm)
        rules.api_key = [{ required: true, message: '请输入 API Key', trigger: 'blur' }]
      }
      nextTick(() => {
        if (formRef.value) formRef.value.clearValidate()
      })
    }
  }
)

const handleClosed = () => {
  emit('cancel')
}

const handleSubmit = async () => {
  if (!formRef.value) return
  await formRef.value.validate((valid) => {
    if (valid) {
      const payload = {
        provider_name: form.provider_name,
        api_protocol: form.api_protocol,
        api_base_url: form.api_base_url,
        model_identifier: form.model_identifier,
        model_display_name: form.model_display_name || form.model_identifier,
        max_context_length: form.max_context_length,
        is_default: form.is_default
      }
      if (form.api_key) {
        payload.api_key = form.api_key
      }
      emit('submit', payload)
    }
  })
}
</script>

<style scoped>
.config-form {
  padding-right: 20px;
}
</style>
