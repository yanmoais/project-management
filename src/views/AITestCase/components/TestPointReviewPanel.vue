<template>
  <div class="test-point-review-panel">
    <!-- 面板头部 -->
    <div class="review-header">
      <div class="review-title">
        <el-icon><Checked /></el-icon>
        测试点审核
        <el-tag
          type="info"
          size="small"
          style="margin-left: 8px;"
        >
          共 {{ localTestPoints.length }} 个测试点
        </el-tag>
      </div>
      <div class="review-actions">
        <el-button
          text
          size="small"
          @click="handleSelectAll"
        >
          {{ isAllSelected ? '取消全选' : '全选' }}
        </el-button>
        <el-button
          text
          size="small"
          type="primary"
          :icon="Plus"
          @click="showAddDialog = true"
        >
          手动新增
        </el-button>
      </div>
    </div>

    <!-- 分类统计条 -->
    <div class="review-category-bar">
      <el-tag
        v-for="cat in categoryCounts"
        :key="cat.name"
        :type="getCategoryTagType(cat.name)"
        effect="plain"
        size="small"
      >
        {{ cat.name }} {{ cat.count }}
      </el-tag>
    </div>

    <!-- 测试点列表 -->
    <div class="review-list">
      <div
        v-for="(point, index) in localTestPoints"
        :key="point.id || index"
        class="test-point-card"
        :class="{
          'is-confirmed': point.is_confirmed === 1,
          'is-removed': point.is_confirmed === 2
        }"
      >
        <!-- 左侧勾选 -->
        <el-checkbox
          v-model="point.is_confirmed"
          :true-value="1"
          :false-value="0"
          :disabled="point.is_confirmed === 2"
          class="point-checkbox"
        />

        <!-- 内容区 -->
        <div
          class="point-content"
          @click="toggleExpand(index)"
        >
          <!-- 标题行 -->
          <div class="point-title-row">
            <el-tag
              :type="getCategoryTagType(point.category)"
              size="small"
              style="flex-shrink: 0;"
            >
              {{ point.category }}
            </el-tag>
            <span
              v-if="point.point_code"
              class="point-code"
            >{{ point.point_code }}</span>
            <span class="point-name">{{ point.name }}</span>
            <el-tag
              :type="getPriorityTagType(point.priority)"
              size="small"
              effect="dark"
              style="flex-shrink: 0;"
            >
              {{ point.priority }}
            </el-tag>
          </div>

          <!-- 来源标注 -->
          <div
            v-if="point.source"
            class="point-source"
          >
            <el-icon><Link /></el-icon>
            <span>来源：{{ point.source }}</span>
          </div>

          <!-- 展开的详细描述 -->
          <el-collapse-transition>
            <div
              v-show="expandedPoints.has(index)"
              class="point-detail"
            >
              <div
                v-if="point.description"
                class="point-description"
              >
                {{ point.description }}
              </div>
              <div
                v-if="point.scenarios?.length"
                class="point-scenarios"
              >
                <div class="scenarios-label">
                  测试场景：
                </div>
                <el-tag
                  v-for="(s, si) in point.scenarios"
                  :key="si"
                  size="small"
                  effect="plain"
                  style="margin: 2px 4px 2px 0;"
                >
                  {{ s }}
                </el-tag>
              </div>
            </div>
          </el-collapse-transition>
        </div>

        <!-- 操作按钮 -->
        <div class="point-actions">
          <el-button
            text
            :icon="Edit"
            size="small"
            @click.stop="handleEditPoint(point, index)"
          />
          <el-button
            text
            :icon="Delete"
            size="small"
            type="danger"
            @click.stop="handleRemovePoint(index)"
          />
        </div>
      </div>
    </div>

    <!-- 底部确认操作栏 -->
    <div class="review-footer">
      <div class="review-footer-info">
        已选中 <span class="count-highlight">{{ confirmedCount }}</span> 个测试点，
        删除 <span class="count-danger">{{ removedCount }}</span> 个
      </div>
      <div class="review-footer-actions">
        <el-button @click="handleReset">
          重置
        </el-button>
        <el-button
          type="primary"
          :icon="Check"
          :disabled="confirmedCount === 0"
          :loading="props.loading"
          @click="handleConfirm"
        >
          确认并生成用例（{{ confirmedCount }} 个测试点）
        </el-button>
      </div>
    </div>

    <!-- 手动新增测试点对话框 -->
    <el-dialog
      v-model="showAddDialog"
      title="手动添加测试点"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-form
        :model="addForm"
        label-width="80px"
      >
        <el-form-item
          label="分类"
          required
        >
          <el-select
            v-model="addForm.category"
            style="width: 100%;"
          >
            <el-option
              label="功能测试"
              value="功能测试"
            />
            <el-option
              label="接口测试"
              value="接口测试"
            />
            <el-option
              label="边界测试"
              value="边界测试"
            />
            <el-option
              label="异常测试"
              value="异常测试"
            />
            <el-option
              label="业务流程测试"
              value="业务流程测试"
            />
          </el-select>
        </el-form-item>
        <el-form-item
          label="名称"
          required
        >
          <el-input
            v-model="addForm.name"
            placeholder="测试点名称"
          />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="addForm.description"
            type="textarea"
            :rows="3"
            placeholder="测试点详细描述"
          />
        </el-form-item>
        <el-form-item label="优先级">
          <el-radio-group v-model="addForm.priority">
            <el-radio-button value="P0">
              P0
            </el-radio-button>
            <el-radio-button value="P1">
              P1
            </el-radio-button>
            <el-radio-button value="P2">
              P2
            </el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="来源">
          <el-input
            v-model="addForm.source"
            placeholder="如：手动补充 / 缺陷 BUG-123"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showAddDialog = false">
          取消
        </el-button>
        <el-button
          type="primary"
          @click="handleAddPoint"
        >
          确认添加
        </el-button>
      </template>
    </el-dialog>

    <!-- 编辑测试点对话框 -->
    <el-dialog
      v-model="showEditDialog"
      title="编辑测试点"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-form
        :model="editForm"
        label-width="80px"
      >
        <el-form-item label="分类">
          <el-select
            v-model="editForm.category"
            style="width: 100%;"
          >
            <el-option
              label="功能测试"
              value="功能测试"
            />
            <el-option
              label="接口测试"
              value="接口测试"
            />
            <el-option
              label="边界测试"
              value="边界测试"
            />
            <el-option
              label="异常测试"
              value="异常测试"
            />
            <el-option
              label="业务流程测试"
              value="业务流程测试"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="名称">
          <el-input v-model="editForm.name" />
        </el-form-item>
        <el-form-item label="描述">
          <el-input
            v-model="editForm.description"
            type="textarea"
            :rows="3"
          />
        </el-form-item>
        <el-form-item label="优先级">
          <el-radio-group v-model="editForm.priority">
            <el-radio-button value="P0">
              P0
            </el-radio-button>
            <el-radio-button value="P1">
              P1
            </el-radio-button>
            <el-radio-button value="P2">
              P2
            </el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="来源">
          <el-input v-model="editForm.source" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="showEditDialog = false">
          取消
        </el-button>
        <el-button
          type="primary"
          @click="handleSaveEdit"
        >
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
/**
 * 测试点审核面板组件
 * 功能描述：用户在此审核、编辑、增删 AI 提取的测试点，确认后进入用例生成阶段
 * 参数：
 *   testPoints (Array): 测试点数组
 *   loading (Boolean): 加载状态
 * 事件：
 *   confirm: 确认测试点
 *   update:testPoints: 测试点更新
 */
import { ref, reactive, computed, watch } from 'vue'
import { Plus, Edit, Delete, Check, Link, Checked } from '@element-plus/icons-vue'

const props = defineProps({
  testPoints: {
    type: Array,
    default: () => []
  },
  loading: {
    type: Boolean,
    default: false
  }
})

const emit = defineEmits(['confirm', 'update:testPoints'])

/* 本地测试点副本 */
const localTestPoints = ref([])
/* 展开状态集合 */
const expandedPoints = ref(new Set())
/* 对话框控制 */
const showAddDialog = ref(false)
const showEditDialog = ref(false)
const editingIndex = ref(-1)

/* 新增表单 */
const addForm = reactive({
  category: '功能测试',
  name: '',
  description: '',
  priority: 'P1',
  source: '手动补充'
})

/* 编辑表单 */
const editForm = reactive({
  category: '',
  name: '',
  description: '',
  priority: '',
  source: ''
})

/**
 * 监听外部测试点数据变化
 */
watch(() => props.testPoints, (val) => {
  localTestPoints.value = (val || []).map((p, i) => ({
    ...p,
    is_confirmed: p.is_confirmed ?? 1,
    id: p.id || i
  }))
}, { immediate: true, deep: true })

/**
 * 已确认测试点数量
 * 返回：number
 */
const confirmedCount = computed(() => {
  return localTestPoints.value.filter(p => p.is_confirmed === 1).length
})

/**
 * 已删除测试点数量
 * 返回：number
 */
const removedCount = computed(() => {
  return localTestPoints.value.filter(p => p.is_confirmed === 2).length
})

/**
 * 是否全选
 * 返回：boolean
 */
const isAllSelected = computed(() => {
  const active = localTestPoints.value.filter(p => p.is_confirmed !== 2)
  return active.length > 0 && active.every(p => p.is_confirmed === 1)
})

/**
 * 分类统计
 * 返回：Array
 */
const categoryCounts = computed(() => {
  const map = {}
  localTestPoints.value.forEach(p => {
    if (p.is_confirmed !== 2) {
      const cat = p.category || '未分类'
      map[cat] = (map[cat] || 0) + 1
    }
  })
  return Object.entries(map).map(([name, count]) => ({ name, count }))
})

/**
 * 全选/取消全选
 */
function handleSelectAll() {
  const newVal = isAllSelected.value ? 0 : 1
  localTestPoints.value.forEach(p => {
    if (p.is_confirmed !== 2) {
      p.is_confirmed = newVal
    }
  })
}

/**
 * 展开/折叠测试点详情
 * 参数：
 *   index (number): 测试点索引
 */
function toggleExpand(index) {
  if (expandedPoints.value.has(index)) {
    expandedPoints.value.delete(index)
  } else {
    expandedPoints.value.add(index)
  }
}

/**
 * 编辑测试点
 * 参数：
 *   point (Object): 测试点对象
 *   index (number): 索引
 */
function handleEditPoint(point, index) {
  editingIndex.value = index
  editForm.category = point.category
  editForm.name = point.name
  editForm.description = point.description || ''
  editForm.priority = point.priority || 'P1'
  editForm.source = point.source || ''
  showEditDialog.value = true
}

/**
 * 保存编辑
 */
function handleSaveEdit() {
  if (editingIndex.value >= 0) {
    const point = localTestPoints.value[editingIndex.value]
    point.category = editForm.category
    point.name = editForm.name
    point.description = editForm.description
    point.priority = editForm.priority
    point.source = editForm.source
  }
  showEditDialog.value = false
  emit('update:testPoints', localTestPoints.value)
}

/**
 * 删除测试点（标记为已移除）
 * 参数：
 *   index (number): 索引
 */
function handleRemovePoint(index) {
  localTestPoints.value[index].is_confirmed = 2
  emit('update:testPoints', localTestPoints.value)
}

/**
 * 添加测试点
 */
function handleAddPoint() {
  if (!addForm.name.trim()) return
  localTestPoints.value.push({
    id: Date.now(),
    category: addForm.category,
    name: addForm.name,
    description: addForm.description,
    priority: addForm.priority,
    source: addForm.source,
    is_confirmed: 1,
    is_manual: 1,
    scenarios: []
  })
  /* 重置表单 */
  addForm.category = '功能测试'
  addForm.name = ''
  addForm.description = ''
  addForm.priority = 'P1'
  addForm.source = '手动补充'
  showAddDialog.value = false
  emit('update:testPoints', localTestPoints.value)
}

/**
 * 重置所有测试点状态
 */
function handleReset() {
  localTestPoints.value.forEach(p => {
    p.is_confirmed = 1
  })
  emit('update:testPoints', localTestPoints.value)
}

/**
 * 确认并生成用例
 * 发送完整的已确认测试点对象列表给父组件
 */
function handleConfirm() {
  const confirmed = localTestPoints.value
    .filter(p => p.is_confirmed === 1)
    .map(p => ({
      point_code: p.point_code || '',
      category: p.category || '功能测试',
      name: p.name || '',
      description: p.description || '',
      source: p.source || '',
      priority: p.priority || 'P1',
      scenarios: p.scenarios || [],
      is_manual: p.is_manual || 0
    }))
  emit('confirm', confirmed)
}

/**
 * 获取分类标签类型
 * 参数：
 *   category (string): 分类名称
 * 返回：string
 */
function getCategoryTagType(category) {
  const map = {
    '功能测试': '',
    '接口测试': 'success',
    '边界测试': 'warning',
    '异常测试': 'danger',
    '业务流程测试': 'info'
  }
  return map[category] || 'info'
}

/**
 * 获取优先级标签类型
 * 参数：
 *   priority (string): 优先级
 * 返回：string
 */
function getPriorityTagType(priority) {
  const map = {
    'P0': 'danger',
    'P1': 'warning',
    'P2': 'info'
  }
  return map[priority] || 'info'
}
</script>
