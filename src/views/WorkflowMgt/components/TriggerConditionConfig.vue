<template>
  <!-- 触发条件配置组件：用于在节点属性面板中配置自动流转条件 -->
  <div class="trigger-condition-config">
    <div class="section-header">
      <span class="section-label">触发条件 <el-icon class="info-icon"><InfoFilled /></el-icon></span>
    </div>
    <div class="section-desc">
      当条件满足时，系统可自动将工作项流转到下一个节点。
    </div>

    <!-- 条件列表 -->
    <div
      v-for="(cond, idx) in conditions"
      :key="idx"
      class="condition-card"
    >
      <div class="condition-header">
        <span class="condition-index">条件 {{ idx + 1 }}</span>
        <el-button
          text
          type="danger"
          size="small"
          @click="removeCondition(idx)"
        >
          <el-icon><Delete /></el-icon>
        </el-button>
      </div>

      <!-- 条件类型选择 -->
      <el-form
        label-position="top"
        size="small"
      >
        <el-form-item label="条件类型">
          <el-select
            v-model="cond.condition_type"
            placeholder="选择条件类型"
            @change="onConditionTypeChange(idx)"
          >
            <el-option
              v-for="opt in availableConditionTypes"
              :key="opt.value"
              :label="opt.label"
              :value="opt.value"
            />
          </el-select>
        </el-form-item>

        <!-- all_branches_done 类型配置 -->
        <template v-if="cond.condition_type === 'all_branches_done'">
          <div class="condition-desc">
            当此分支组下的所有分支子节点（如“前端开发”、“后端开发”等）均已完成时，触发流转。
            分支是否完成的判断依据：分支节点关联的子任务状态全部达到要求状态。
          </div>
          <el-form-item label="要求状态">
            <el-select v-model="cond.condition_config.required_status">
              <el-option
                label="已完成"
                value="completed"
              />
              <el-option
                label="已完成或已跳过"
                value="completed_or_skipped"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="排除的分支">
            <el-select
              v-model="cond.condition_config.exclude_branches"
              multiple
              clearable
              placeholder="选择要排除的分支（可选）"
            >
              <el-option
                v-for="branch in branchOptions"
                :key="branch.value"
                :label="branch.label"
                :value="branch.value"
              />
            </el-select>
          </el-form-item>
        </template>

        <!-- upstream_nodes_done 类型配置：指定前置节点达到某一状态才触发 -->
        <template v-if="cond.condition_type === 'upstream_nodes_done'">
          <div class="condition-desc">
            当指定的前置节点达到要求状态时，触发流转。
          </div>
          <el-form-item label="匹配模式">
            <el-select v-model="cond.condition_config.match_mode">
              <el-option
                label="全部满足"
                value="all"
              />
              <el-option
                label="任一满足"
                value="any"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="指定前置节点">
            <el-select
              v-model="cond.condition_config.required_node_keys"
              multiple
              clearable
              placeholder="选择需要完成的前置节点"
              :disabled="upstreamNodeOptions.length === 0"
            >
              <el-option
                v-for="node in upstreamNodeOptions"
                :key="node.id"
                :label="node.label"
                :value="node.node_key"
              />
            </el-select>
            <div
              v-if="upstreamNodeOptions.length === 0"
              class="no-upstream-hint"
            >
              当前节点暂无上游连线，请先连线后再配置
            </div>
          </el-form-item>
          <el-form-item label="要求状态">
            <el-select v-model="cond.condition_config.required_status">
              <el-option
                label="已完成"
                value="completed"
              />
              <el-option
                label="已完成或已跳过"
                value="completed_or_skipped"
              />
            </el-select>
          </el-form-item>
        </template>

        <!-- all_children_status 类型配置 -->
        <template v-if="cond.condition_type === 'all_children_status'">
          <div class="condition-desc">
            当当前节点关联的子项（子任务、子需求、测试用例等）状态全部达到要求时，触发流转。
          </div>
          <el-form-item label="匹配模式">
            <el-select v-model="cond.condition_config.match_mode">
              <el-option
                label="全部匹配"
                value="all"
              />
              <el-option
                label="任一匹配"
                value="any"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="子类型">
            <el-select
              v-model="cond.condition_config.child_types"
              multiple
              clearable
              placeholder="选择子类型"
            >
              <el-option
                label="子需求"
                value="sub_requirement"
              />
              <el-option
                label="测试用例"
                value="test_case"
              />
              <el-option
                label="任务"
                value="task"
              />
            </el-select>
          </el-form-item>
          <el-form-item label="要求状态">
            <el-select v-model="cond.condition_config.required_status">
              <el-option
                label="已完成"
                value="completed"
              />
              <el-option
                label="已通过"
                value="passed"
              />
            </el-select>
          </el-form-item>
        </template>

        <!-- 是否自动流转 -->
        <el-form-item label="自动流转">
          <div>
            <el-switch
              v-model="cond.auto_transition"
              :active-value="1"
              :inactive-value="0"
              active-text="是"
              inactive-text="否"
            />
            <div class="field-hint">
              {{ cond.auto_transition === 1 ? '条件满足后系统自动流转到下一个节点' : '条件满足后仅高亮提示，需手动点击流转按钮' }}
            </div>
          </div>
        </el-form-item>

        <!-- 目标节点选择 -->
        <el-form-item label="目标节点（可选）">
          <el-select
            v-model="cond.target_node_key"
            clearable
            placeholder="留空则沿连线自动流转到下一个节点"
            @change="(val) => onTargetNodeChange(idx, val, cond._prevTargetKey)"
          >
            <el-option
              v-for="node in targetNodeOptions"
              :key="node.value"
              :label="node.label"
              :value="node.value"
            />
          </el-select>
          <div class="field-hint">
            {{ cond.target_node_key ? `将流转到“${getTargetNodeLabel(cond.target_node_key)}”节点` : '留空表示沿当前节点的普通连线流转到下一个节点' }}
          </div>
        </el-form-item>
      </el-form>
    </div>

    <!-- 添加条件按钮 -->
    <el-button
      size="small"
      type="primary"
      text
      @click="addCondition"
    >
      <el-icon><Plus /></el-icon> 添加触发条件
    </el-button>
  </div>
</template>

<script setup>
/**
 * 触发条件配置组件
 * 功能：为工作流节点配置自动流转的触发条件
 * 参数：
 *   modelValue    - 触发条件数组
 *   nodeType      - 当前节点类型（用于过滤可选条件类型）
 *   allNodes      - 所有节点列表（用于目标节点选择和分支列表）
 *   allEdges      - 所有连线列表（用于识别上游分支组及前置节点）
 *   currentNodeId - 当前节点 ID（用于过滤自身）
 * 事件：
 *   update:modelValue - 条件数据变更
 *   target-change     - 触发边目标节点变更，携带 { oldKey, newKey }
 */
import { computed } from 'vue'
import { InfoFilled, Delete, Plus } from '@element-plus/icons-vue'

const props = defineProps({
  /** 触发条件数组 */
  modelValue: {
    type: Array,
    default: () => []
  },
  /** 当前节点类型 */
  nodeType: {
    type: String,
    default: 'normal'
  },
  /** 所有节点列表 */
  allNodes: {
    type: Array,
    default: () => []
  },
  /** 所有连线列表（用于识别上游连接关系） */
  allEdges: {
    type: Array,
    default: () => []
  },
  /** 当前节点 ID */
  currentNodeId: {
    type: String,
    default: ''
  }
})

const emit = defineEmits(['update:modelValue', 'target-change'])

/**
 * 条件列表的响应式计算属性
 * getter 中会对旧版存储数据进行规范化处理：
 *   - all_branches_done / all_children_status / upstream_nodes_done 类型
 *     若缺少 required_status，自动补全为 'completed'（已完成）
 */
const conditions = computed({
  get: () => {
    const raw = props.modelValue || []
    return raw.map(c => {
      const statusTypes = ['all_branches_done', 'all_children_status', 'upstream_nodes_done']
      if (statusTypes.includes(c.condition_type) && !c.condition_config?.required_status) {
        return {
          ...c,
          condition_config: { ...c.condition_config, required_status: 'completed' }
        }
      }
      return c
    })
  },
  set: (val) => emit('update:modelValue', val)
})

/**
 * 根据节点类型和上游拓扑，返回可配置的条件类型列表
 * - 分支组节点：优先「所有分支完成」——子分支全部达到要求状态后自动向后流转
 * - 普通/分支节点：推荐「子任务状态满足」——子需求/测试用例等子项满足状态要求
 * - 有上游连线的节点：可配置「前置节点全部完成」——多个前驱节点全部完成才流转
 */
const availableConditionTypes = computed(() => {
  const types = []
  if (props.nodeType === 'branchGroup') {
    types.push({ label: '所有分支完成', value: 'all_branches_done' })
  }
  if (props.nodeType === 'normal' || props.nodeType === 'branch') {
    types.push({ label: '子任务状态满足', value: 'all_children_status' })
  }
  // 有上游连线的节点可配置「前置节点全部完成」
  const hasUpstream = props.allEdges.some(e => e.target === props.currentNodeId)
  if (hasUpstream) {
    types.push({ label: '前置节点全部完成', value: 'upstream_nodes_done' })
  }
  // 补充所有通用条件（去重）
  types.push({ label: '所有分支完成', value: 'all_branches_done' })
  types.push({ label: '子任务状态满足', value: 'all_children_status' })
  types.push({ label: '前置节点全部完成', value: 'upstream_nodes_done' })
  const seen = new Set()
  return types.filter(t => {
    if (seen.has(t.value)) return false
    seen.add(t.value)
    return true
  })
})

/**
 * 获取用于「所有分支完成」条件的分支选项列表（可供排除）
 * 规则：
 *  - 若当前节点是分支组（branchGroup），返回其直接子分支
 *  - 若当前节点是普通/分支节点（位于分支组下游），通过 allEdges 向上追溯
 *    找到指向当前节点的上游分支组，返回该分支组的所有子分支
 *  两种情况合并去重，覆盖「在分支组上配」和「在下游节点上配」两种场景
 */
const branchOptions = computed(() => {
  const result = new Map()
  // 情况1：当前节点本身是分支组 → 返回自己的直接子分支
  props.allNodes
    .filter(n => n.data?.node_type === 'branch' && n.data?.parent_group_id === props.currentNodeId)
    .forEach(n => result.set(n.data.node_key, { label: n.data.label, value: n.data.node_key }))
  // 情况2：向上游追溯，找到类型为 branchGroup 且指向当前节点的上游节点
  const upstreamBranchGroupIds = props.allEdges
    .filter(e => e.target === props.currentNodeId)
    .map(e => e.source)
    .filter(srcId => {
      const srcNode = props.allNodes.find(n => n.id === srcId)
      return srcNode?.type === 'branchGroup'
    })
  props.allNodes
    .filter(n => n.data?.node_type === 'branch' && upstreamBranchGroupIds.includes(n.data?.parent_group_id))
    .forEach(n => result.set(n.data.node_key, { label: n.data.label, value: n.data.node_key }))
  return [...result.values()]
})

/**
 * 通过 allEdges 反向查找所有直接上游节点
 * 用于「前置节点全部完成」条件类型，动态识别可配置的前驱节点
 */
const upstreamNodeOptions = computed(() => {
  const upstreamIds = props.allEdges
    .filter(e => e.target === props.currentNodeId)
    .map(e => e.source)
  return props.allNodes
    .filter(n => upstreamIds.includes(n.id) && n.data?.node_type !== 'start')
    .map(n => ({
      id: n.id,
      label: n.data?.label || n.id,
      node_key: n.data?.node_key || n.id
    }))
})

/**
 * 可选的目标节点列表（排除当前节点和起止节点）
 */
const targetNodeOptions = computed(() => {
  return props.allNodes
    .filter(n => n.id !== props.currentNodeId && n.data?.node_type !== 'start')
    .map(n => ({
      label: n.data?.label || n.id,
      value: n.data?.node_key || n.id
    }))
})

/**
 * 根据 node_key 获取目标节点的中文名称
 * 参数：
 *   nodeKey (string) : 目标节点标识
 * 返回：
 *   string : 节点名称
 */
const getTargetNodeLabel = (nodeKey) => {
  const node = props.allNodes.find(n => (n.data?.node_key || n.id) === nodeKey)
  return node?.data?.label || nodeKey
}

/**
 * 新增一个触发条件，默认类型按节点类型和上游拓扑推断
 * - 分支组节点 → all_branches_done（所有分支完成）
 * - 有上游连线的节点 → upstream_nodes_done（前置节点全部完成）
 * - 其他 → all_children_status（子任务满足）
 */
const addCondition = () => {
  let defaultType = 'all_children_status'
  if (props.nodeType === 'branchGroup') {
    defaultType = 'all_branches_done'
  } else if (props.allEdges.some(e => e.target === props.currentNodeId)) {
    defaultType = 'upstream_nodes_done'
  }
  const newCond = {
    condition_type: defaultType,
    condition_config: getDefaultConfig(defaultType),
    auto_transition: 1,
    target_node_key: null,
    _prevTargetKey: null
  }
  emit('update:modelValue', [...conditions.value, newCond])
}

/**
 * 删除指定索引的触发条件
 * @param {number} idx - 条件索引
 */
const removeCondition = (idx) => {
  const removed = conditions.value[idx]
  // 如果被删除的条件有目标节点，通知父组件删除对应连线
  if (removed?.target_node_key) {
    emit('target-change', { oldKey: removed.target_node_key, newKey: null })
  }
  const newList = [...conditions.value]
  newList.splice(idx, 1)
  emit('update:modelValue', newList)
}

/**
 * 目标节点选择变更时通知父组件动态增删连线
 * @param {number} idx - 条件索引
 * @param {string|null} newKey - 新选择的目标节点 node_key
 * @param {string|null} oldKey - 之前的目标节点 node_key
 */
const onTargetNodeChange = (idx, newKey, oldKey) => {
  // 记录当前值以供下次变更时对比
  const newList = [...conditions.value]
  newList[idx]._prevTargetKey = newKey || null
  emit('update:modelValue', newList)
  emit('target-change', { oldKey: oldKey || null, newKey: newKey || null })
}

/**
 * 条件类型变更时重置配置
 * @param {number} idx - 条件索引
 */
const onConditionTypeChange = (idx) => {
  const newList = [...conditions.value]
  newList[idx].condition_config = getDefaultConfig(newList[idx].condition_type)
  emit('update:modelValue', newList)
}

/**
 * 根据条件类型返回默认配置
 * @param {string} type - 条件类型
 * @returns {object} 默认配置对象
 */
const getDefaultConfig = (type) => {
  if (type === 'all_branches_done') {
    return {
      required_status: 'completed',
      exclude_branches: []
    }
  }
  if (type === 'all_children_status') {
    return {
      match_mode: 'all',
      child_types: ['sub_requirement'],
      required_status: 'completed'
    }
  }
  if (type === 'upstream_nodes_done') {
    return {
      match_mode: 'all',
      required_node_keys: upstreamNodeOptions.value.map(n => n.node_key),
      required_status: 'completed'
    }
  }
  return {}
}
</script>

<style scoped>
.trigger-condition-config {
  margin-top: 8px;
}

.section-header {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 13px;
  font-weight: 600;
  color: #303133;
  margin-bottom: 8px;
}

.info-icon {
  color: #909399;
  font-size: 14px;
  cursor: help;
}

.condition-card {
  background: #f8f9fa;
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 12px;
  margin-bottom: 8px;
}

.condition-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}

.no-upstream-hint {
  font-size: 12px;
  color: #909399;
  margin-top: 4px;
  padding: 4px 8px;
  background: #f8f9fa;
  border-radius: 4px;
}

.condition-index {
  font-size: 12px;
  font-weight: 600;
  color: #606266;
}

.condition-card :deep(.el-form-item) {
  margin-bottom: 8px;
}

.condition-card :deep(.el-form-item__label) {
  font-size: 12px;
  padding-bottom: 2px;
}

.section-desc {
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
  margin-bottom: 12px;
  padding: 6px 8px;
  background: #f4f4f5;
  border-radius: 4px;
}

.condition-desc {
  font-size: 11px;
  color: #909399;
  line-height: 1.5;
  margin-bottom: 8px;
  padding: 4px 8px;
  background: #fdf6ec;
  border-radius: 4px;
  border-left: 3px solid #e6a23c;
}

.field-hint {
  font-size: 11px;
  color: #909399;
  margin-top: 4px;
  line-height: 1.4;
}
</style>
