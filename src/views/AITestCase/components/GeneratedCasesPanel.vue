<template>
  <div class="generated-cases-panel">
    <!-- 面板头部 -->
    <div class="cases-header">
      <div class="cases-title">
        <el-icon><Document /></el-icon>
        生成的测试用例
        <el-tag
          type="success"
          size="small"
          style="margin-left: 8px;"
        >
          共 {{ localCases.length }} 条
        </el-tag>
      </div>
      <div class="cases-header-actions">
        <el-button
          text
          size="small"
          :icon="Select"
          @click="handleSelectAll"
        >
          {{ isAllSelected ? '取消全选' : '全选' }}
        </el-button>
      </div>
    </div>

    <!-- 用例列表（折叠面板） -->
    <div class="cases-list">
      <el-collapse v-model="expandedCases">
        <el-collapse-item
          v-for="(c, index) in localCases"
          :key="index"
          :name="index"
        >
          <template #title>
            <div class="case-collapse-title">
              <el-checkbox
                v-model="c._selected"
                style="margin-right: 8px;"
                @click.stop
              />
              <el-tag
                :type="getCaseLevelType(c.case_level)"
                size="small"
                effect="dark"
                style="margin-right: 8px;"
              >
                {{ c.case_level }}
              </el-tag>
              <el-tag
                size="small"
                effect="plain"
                style="margin-right: 8px;"
              >
                {{ c.case_type }}
              </el-tag>
              <span class="case-title-text">{{ c.case_name }}</span>
            </div>
          </template>

          <!-- 展开内容：用例详情 -->
          <div class="case-detail-content">
            <!-- 前置条件 -->
            <div class="case-detail-section">
              <div class="case-detail-label">
                前置条件
              </div>
              <div class="case-detail-value">
                <el-input
                  v-if="editingCaseIndex === index"
                  v-model="c.pre_condition"
                  type="textarea"
                  :autosize="{ minRows: 1, maxRows: 3 }"
                />
                <span v-else>{{ c.pre_condition || '无' }}</span>
              </div>
            </div>

            <!-- 测试步骤表格 -->
            <div class="case-detail-section">
              <div class="case-detail-label">
                测试步骤
              </div>
              <el-table
                :data="c.steps || []"
                border
                size="small"
                style="width: 100%;"
              >
                <el-table-column
                  prop="step_no"
                  label="步骤"
                  width="60"
                  align="center"
                />
                <el-table-column
                  prop="action"
                  label="操作步骤"
                  min-width="200"
                >
                  <template #default="{ row }">
                    <el-input
                      v-if="editingCaseIndex === index"
                      v-model="row.action"
                      type="textarea"
                      :autosize="{ minRows: 1, maxRows: 3 }"
                    />
                    <span v-else>{{ row.action }}</span>
                  </template>
                </el-table-column>
                <el-table-column
                  prop="expected"
                  label="预期结果"
                  min-width="200"
                >
                  <template #default="{ row }">
                    <el-input
                      v-if="editingCaseIndex === index"
                      v-model="row.expected"
                      type="textarea"
                      :autosize="{ minRows: 1, maxRows: 3 }"
                    />
                    <span v-else>{{ row.expected }}</span>
                  </template>
                </el-table-column>
              </el-table>
            </div>

            <!-- 测试数据 -->
            <div
              v-if="c.test_data"
              class="case-detail-section"
            >
              <div class="case-detail-label">
                测试数据
              </div>
              <div class="case-detail-value">
                <el-input
                  v-if="editingCaseIndex === index"
                  v-model="c.test_data"
                  type="textarea"
                  :autosize="{ minRows: 1, maxRows: 3 }"
                />
                <span v-else>{{ c.test_data }}</span>
              </div>
            </div>

            <!-- 备注 -->
            <div
              v-if="c.notes"
              class="case-detail-section"
            >
              <div class="case-detail-label">
                备注
              </div>
              <div class="case-detail-value">
                {{ c.notes }}
              </div>
            </div>

            <!-- 操作按钮 -->
            <div class="case-detail-actions">
              <el-button
                v-if="editingCaseIndex !== index"
                text
                type="primary"
                :icon="Edit"
                size="small"
                @click="editingCaseIndex = index"
              >
                编辑
              </el-button>
              <el-button
                v-else
                type="primary"
                size="small"
                @click="handleSaveEdit(index)"
              >
                保存编辑
              </el-button>
              <el-button
                text
                type="danger"
                :icon="Delete"
                size="small"
                @click="handleDeleteCase(index)"
              >
                删除
              </el-button>
            </div>
          </div>
        </el-collapse-item>
      </el-collapse>
    </div>
  </div>
</template>

<script setup>
/**
 * 生成用例预览面板组件
 * 功能描述：展示 AI 生成的测试用例列表，支持编辑、删除和全选操作
 * 参数：
 *   cases (Array): 用例数组
 *   loading (Boolean): 加载状态
 * 事件：
 *   edit: 编辑用例
 *   delete: 删除用例
 */
import { ref, computed, watch } from 'vue'
import { Document, Edit, Delete, Select } from '@element-plus/icons-vue'

const props = defineProps({
  cases: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['edit', 'delete'])

/* 本地用例副本 */
const localCases = ref([])
/* 当前编辑中的用例索引 */
const editingCaseIndex = ref(-1)
/* 展开的用例索引 */
const expandedCases = ref([])

/**
 * 监听外部用例数据变化
 */
watch(() => props.cases, (val) => {
  localCases.value = (val || []).map(c => ({
    ...c,
    _selected: true
  }))
}, { immediate: true, deep: true })

/**
 * 是否全选
 * 返回：boolean
 */
const isAllSelected = computed(() => {
  return localCases.value.length > 0 && localCases.value.every(c => c._selected)
})

/**
 * 全选/取消全选
 */
function handleSelectAll() {
  const newVal = !isAllSelected.value
  localCases.value.forEach(c => {
    c._selected = newVal
  })
}

/**
 * 保存编辑并通知父组件
 * 参数：
 *   index (number): 编辑的用例索引
 */
function handleSaveEdit(index) {
  editingCaseIndex.value = -1
  emit('edit', { index, case: localCases.value[index] })
}

/**
 * 删除用例
 * 参数：
 *   index (number): 用例索引
 */
function handleDeleteCase(index) {
  localCases.value.splice(index, 1)
  emit('delete', index)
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

/**
 * 获取已选用例列表（供父组件调用）
 * 返回：Array
 */
function getSelectedCases() {
  return localCases.value.filter(c => c._selected)
}

defineExpose({
  getSelectedCases,
  localCases
})
</script>
