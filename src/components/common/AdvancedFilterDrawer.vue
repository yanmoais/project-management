<template>
  <!-- 高级筛选抽屉组件：支持动态异步加载字段选项、多选筛选 -->
  <el-drawer
    :model-value="modelValue"
    :title="title || '高级筛选'"
    direction="rtl"
    size="460px"
    :before-close="handleClose"
    destroy-on-close
  >
    <div class="filter-content">
      <!-- 已选筛选条件标签展示区 -->
      <div
        v-if="activeTagCount > 0"
        class="active-filter-tags"
      >
        <span class="tags-label">当前筛选：</span>
        <template
          v-for="field in fields"
          :key="field.key"
        >
          <template v-if="hasValue(filterForm[field.key])">
            <el-tag
              v-for="tagItem in getTagItems(field)"
              :key="field.key + '-' + tagItem.value"
              closable
              size="small"
              class="filter-tag"
              @close="removeTagItem(field, tagItem.value)"
            >
              {{ field.label }}：{{ tagItem.label }}
            </el-tag>
          </template>
        </template>
        <el-button
          link
          type="primary"
          size="small"
          @click="handleReset"
        >
          清除全部
        </el-button>
      </div>

      <el-form
        :model="filterForm"
        label-position="top"
      >
        <el-form-item
          v-for="(field, index) in fields"
          :key="index"
          :label="field.label"
        >
          <!-- 下拉选择（默认支持多选） -->
          <el-select
            v-if="field.type === 'select'"
            v-model="filterForm[field.key]"
            :placeholder="field.placeholder || '请选择（支持多选）'"
            :multiple="field.multiple !== false"
            :collapse-tags="true"
            :collapse-tags-tooltip="true"
            :clearable="true"
            :filterable="true"
            :loading="field.loading"
            style="width: 100%"
          >
            <el-option
              v-for="opt in (field.options || [])"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>

          <!-- 文本输入 -->
          <el-input
            v-else-if="field.type === 'input'"
            v-model="filterForm[field.key]"
            :placeholder="field.placeholder || '请输入'"
            :clearable="true"
          />

          <!-- 日期范围选择 -->
          <el-date-picker
            v-else-if="field.type === 'daterange'"
            v-model="filterForm[field.key]"
            type="daterange"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
          
          <!-- 单日期选择 -->
          <el-date-picker
            v-else-if="field.type === 'date'"
            v-model="filterForm[field.key]"
            type="date"
            placeholder="选择日期"
            value-format="YYYY-MM-DD"
            style="width: 100%"
          />
        </el-form-item>
      </el-form>
    </div>
    <template #footer>
      <div class="drawer-footer">
        <el-button @click="handleReset">
          重置
        </el-button>
        <el-button
          type="primary"
          @click="handleSearch"
        >
          搜索
        </el-button>
      </div>
    </template>
  </el-drawer>
</template>

<script setup>
/**
 * 高级筛选抽屉公共组件
 * 功能：动态异步加载筛选字段，支持多选、文本输入、日期范围等筛选类型
 * 参数：
 *   modelValue (Boolean): 抽屉显示状态
 *   title (String): 抽屉标题，默认"高级筛选"
 *   fields (Array): 筛选字段配置数组
 *   initialFilters (Object): 初始筛选值
 * 事件：
 *   search: 点击搜索时触发，参数为筛选表单数据
 *   reset: 点击重置时触发
 */
import { ref, watch, computed } from 'vue'

const props = defineProps({
  /** 抽屉显隐状态 */
  modelValue: {
    type: Boolean,
    required: true
  },
  /** 抽屉标题 */
  title: {
    type: String,
    default: '高级筛选'
  },
  /**
   * 筛选字段配置列表
   * 结构示例：
   * {
   *   label: '状态',        // 字段中文名
   *   key: 'status',        // 字段标识
   *   type: 'select',       // 类型：select | input | daterange | date
   *   options: [{label, value}], // select 选项（可异步动态更新）
   *   placeholder: '请选择', // 占位文本
   *   multiple: true,       // 是否多选（select 默认 true）
   *   loading: false         // 选项异步加载中标记
   * }
   */
  fields: {
    type: Array,
    default: () => []
  },
  /** 初始筛选值对象 */
  initialFilters: {
    type: Object,
    default: () => ({})
  }
})

const emit = defineEmits(['update:modelValue', 'search', 'reset'])

const filterForm = ref({})

/**
 * 判断值是否为有效非空值
 * 参数：val (any) - 待检测值
 * 返回：Boolean - 是否非空
 */
const hasValue = (val) => {
  if (val === null || val === undefined || val === '') return false
  if (Array.isArray(val)) return val.length > 0
  return true
}

/**
 * 计算当前激活的筛选条件总数
 * 返回：Number
 */
const activeTagCount = computed(() => {
  let count = 0
  for (const field of props.fields) {
    if (hasValue(filterForm.value[field.key])) count++
  }
  return count
})

/**
 * 获取某个字段当前选中值对应的标签列表
 * 参数：field (Object) - 字段配置
 * 返回：Array<{label, value}> - 标签项数组
 */
const getTagItems = (field) => {
  const val = filterForm.value[field.key]
  if (!hasValue(val)) return []
  if (field.type === 'select') {
    const values = Array.isArray(val) ? val : [val]
    return values.map(v => {
      const opt = (field.options || []).find(o => o.value === v)
      return { label: opt ? opt.label : v, value: v }
    })
  }
  if (field.type === 'daterange' && Array.isArray(val)) {
    return [{ label: `${val[0]} ~ ${val[1]}`, value: 'range' }]
  }
  return [{ label: String(val), value: val }]
}

/**
 * 移除某个字段中的指定选项值
 * 参数：
 *   field (Object) - 字段配置
 *   tagValue (any) - 要移除的值
 */
const removeTagItem = (field, tagValue) => {
  const val = filterForm.value[field.key]
  if (Array.isArray(val)) {
    filterForm.value[field.key] = val.filter(v => v !== tagValue)
  } else {
    filterForm.value[field.key] = field.type === 'select' && field.multiple !== false ? [] : null
  }
}

/**
 * 抽屉打开时用初始筛选值初始化表单
 */
watch(() => props.modelValue, (val) => {
  if (val) {
    const form = {}
    props.fields.forEach(field => {
      const initial = props.initialFilters[field.key]
      if (field.type === 'select' && field.multiple !== false) {
        // 多选字段：确保值为数组
        if (Array.isArray(initial)) {
          form[field.key] = [...initial]
        } else if (initial) {
          form[field.key] = [initial]
        } else {
          form[field.key] = []
        }
      } else {
        form[field.key] = initial !== undefined ? initial : null
      }
    })
    filterForm.value = form
  }
})

/** 关闭抽屉 */
const handleClose = () => {
  emit('update:modelValue', false)
}

/** 重置所有筛选条件 */
const handleReset = () => {
  const emptyForm = {}
  props.fields.forEach(field => {
    emptyForm[field.key] = (field.type === 'select' && field.multiple !== false) ? [] : null
  })
  filterForm.value = emptyForm
  emit('reset', emptyForm)
  emit('update:modelValue', false)
}

/** 搜索：将筛选值传递给父组件 */
const handleSearch = () => {
  emit('search', { ...filterForm.value })
  emit('update:modelValue', false)
}
</script>

<style scoped>
.filter-content {
  padding: 0 20px;
}

.active-filter-tags {
  padding: 12px 0 16px;
  border-bottom: 1px solid #ebeef5;
  margin-bottom: 16px;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.tags-label {
  font-size: 13px;
  color: #909399;
  margin-right: 4px;
}

.filter-tag {
  margin: 2px;
}

.drawer-footer {
  padding: 20px;
  text-align: right;
  border-top: 1px solid #dcdfe6;
}
</style>
