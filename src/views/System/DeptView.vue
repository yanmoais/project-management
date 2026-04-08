
<template>
  <div class="page-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>部门状态</span>
        </div>
        <el-menu
          :default-active="activeStatus"
          class="el-menu-vertical"
          @select="handleStatusSelect"
        >
          <el-menu-item index="all">
            <el-icon><Menu /></el-icon>
            <span>全部部门</span>
            <span class="badge">{{ totalDepts }}</span>
          </el-menu-item>
          <el-menu-item index="1">
            <el-icon><Check /></el-icon>
            <span>正常</span>
            <span class="badge">{{ statusCounts.enabled }}</span>
          </el-menu-item>
          <el-menu-item index="0">
            <el-icon><Close /></el-icon>
            <span>停用</span>
            <span class="badge">{{ statusCounts.disabled }}</span>
          </el-menu-item>
        </el-menu>
        
        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            v-hasPermi="['system:dept:add']"
            text
            class="quick-action-btn"
            @click="handleAdd"
          >
            <el-icon class="mr-2 text-primary">
              <Plus />
            </el-icon>
            新建部门
          </el-button>
          <el-button
            text
            class="quick-action-btn"
            @click="getList"
          >
            <el-icon class="mr-2 text-success">
              <Refresh />
            </el-icon>
            刷新数据
          </el-button>
          <el-button
            text
            class="quick-action-btn"
            @click="toggleExpandAll"
          >
            <el-icon class="mr-2 text-info">
              <Sort />
            </el-icon>
            展开/折叠
          </el-button>
        </div>
      </el-aside>

      <!-- 右侧主内容 -->
      <el-main class="right-content">
        <div
          v-loading="loading"
          class="unified-content"
        >
          <!-- 顶部标题栏 -->
          <div class="header-top">
            <div class="header-left">
              <el-tag
                type="primary"
                effect="plain"
                round
              >
                {{ getStatusName(activeStatus) }}
              </el-tag>
              <span class="total-count">共 {{ displayedDeptsCount }} 个部门</span>
            </div>
            <div class="header-right">
              <el-input
                v-model="queryParams.dept_name"
                placeholder="请输入部门名称"
                clearable
                style="width: 200px"
                class="mr-2"
                @keyup.enter="handleQuery"
              >
                <template #prefix>
                  <el-icon><Search /></el-icon>
                </template>
              </el-input>
              <el-button
                v-hasPermi="['system:dept:add']"
                type="primary"
                @click="handleAdd"
              >
                <el-icon class="mr-1">
                  <Plus />
                </el-icon>新建
              </el-button>
              <el-button @click="getList">
                <el-icon class="mr-1">
                  <Refresh />
                </el-icon>刷新
              </el-button>
            </div>
          </div>

          <!-- 部门列表 -->
          <div class="content-wrapper">
            <el-table
              v-if="refreshTable"
              :data="deptList"
              row-key="dept_id"
              :default-expand-all="isExpandAll"
              :tree-props="{children: 'children', hasChildren: 'hasChildren'}"
              style="width: 100%;"
              height="100%"
            >
              <el-table-column
                prop="dept_name"
                label="部门名称"
                :show-overflow-tooltip="true"
              />
              <el-table-column
                prop="dept_code"
                label="部门编码"
                :show-overflow-tooltip="true"
              />
              <el-table-column
                prop="leader"
                label="负责人"
                :show-overflow-tooltip="true"
              />
              <el-table-column
                prop="phone"
                label="联系电话"
                :show-overflow-tooltip="true"
              />
              <el-table-column
                prop="dept_sort"
                label="排序"
                align="center"
              />
              <el-table-column
                prop="status"
                label="状态"
                width="100"
                align="center"
              >
                <template #default="scope">
                  <el-switch
                    v-model="scope.row.status"
                    :active-value="1"
                    :inactive-value="0"
                    @change="handleStatusChange(scope.row)"
                  />
                </template>
              </el-table-column>
              <el-table-column
                label="创建时间"
                align="center"
                prop="create_time"
              >
                <template #default="scope">
                  <span>{{ scope.row.create_time }}</span>
                </template>
              </el-table-column>
              <el-table-column
                label="操作"
                align="center"
                fixed="right"
              >
                <template #default="scope">
                  <el-button
                    v-hasPermi="['system:dept:edit']"
                    link
                    type="primary"
                    @click="handleUpdate(scope.row)"
                  >
                    <el-icon><Edit /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['system:dept:add']"
                    link
                    type="primary"
                    @click="handleAdd(scope.row)"
                  >
                    <el-icon><Plus /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['system:dept:remove']"
                    link
                    type="danger"
                    @click="handleDelete(scope.row)"
                  >
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- 添加或修改部门对话框 -->
    <el-dialog
      v-model="visible"
      :title="title"
      width="600px"
      append-to-body
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="80px"
      >
        <el-row>
          <el-col
            v-if="form.parent_id !== 0"
            :span="24"
          >
            <el-form-item
              label="上级部门"
              prop="parent_id"
            >
              <el-tree-select
                v-model="form.parent_id"
                :data="deptOptions"
                :props="{ value: 'dept_id', label: 'dept_name', children: 'children' }"
                value-key="dept_id"
                placeholder="选择上级部门"
                check-strictly
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row>
          <el-col :span="12">
            <el-form-item
              label="部门名称"
              prop="dept_name"
            >
              <el-input
                v-model="form.dept_name"
                placeholder="请输入部门名称"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="显示排序"
              prop="dept_sort"
            >
              <el-input-number
                v-model="form.dept_sort"
                controls-position="right"
                :min="0"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row>
          <el-col :span="12">
            <el-form-item
              label="负责人"
              prop="leader"
            >
              <el-input
                v-model="form.leader"
                placeholder="请输入负责人"
                maxlength="20"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="联系电话"
              prop="phone"
            >
              <el-input
                v-model="form.phone"
                placeholder="请输入联系电话"
                maxlength="11"
              />
            </el-form-item>
          </el-col>
        </el-row>
        <el-row>
          <el-col :span="12">
            <el-form-item
              label="邮箱"
              prop="email"
            >
              <el-input
                v-model="form.email"
                placeholder="请输入邮箱"
                maxlength="50"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="部门状态">
              <el-radio-group v-model="form.status">
                <el-radio :value="1">
                  正常
                </el-radio>
                <el-radio :value="0">
                  停用
                </el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
        </el-row>
      </el-form>
      <template #footer>
        <div class="dialog-footer">
          <el-button
            type="primary"
            @click="submitForm"
          >
            确 定
          </el-button>
          <el-button @click="cancel">
            取 消
          </el-button>
        </div>
      </template>
    </el-dialog>
  </div>
</template>

<script setup>
import { ref, reactive, toRefs, onMounted, nextTick, computed } from 'vue'
import { getDeptList, getDept, deleteDept, createDept, updateDept } from "@/api/SystemManager/DeptView";
import { ElMessage, ElMessageBox } from 'element-plus';
import { Search, Plus, Edit, Delete, Refresh, Sort, Menu, Check, Close } from '@element-plus/icons-vue';
import { handleTree } from '@/utils/tree'

const formRef = ref(null);

/** 状态修改 */
function handleStatusChange(row) {
  let text = row.status === 1 ? "启用" : "停用";
  ElMessageBox.confirm('确认要"' + text + '""' + row.dept_name + '"部门吗?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return updateDept(row);
    }).then(() => {
      ElMessage.success(text + "成功");
    }).catch(function() {
      row.status = row.status === 1 ? 0 : 1;
    });
}



const state = reactive({
  loading: true,
  deptList: [],
  deptOptions: [],
  title: "",
  visible: false,
  isExpandAll: true,
  refreshTable: true,
  activeStatus: 'all',
  totalDepts: 0,
  statusCounts: {
    enabled: 0,
    disabled: 0
  },
  queryParams: {
    dept_name: undefined,
    status: undefined
  },
  form: {
    dept_id: undefined,
    parent_id: undefined,
    dept_name: undefined,
    dept_sort: 0,
    leader: undefined,
    phone: undefined,
    email: undefined,
    status: 1
  }
});

const rules = {
  parent_id: [{ required: true, message: "上级部门不能为空", trigger: "blur" }],
  dept_name: [{ required: true, message: "部门名称不能为空", trigger: "blur" }],
  dept_sort: [{ required: true, message: "显示排序不能为空", trigger: "blur" }],
  email: [{ type: "email", message: "请输入正确的邮箱地址", trigger: ["blur", "change"] }],
  phone: [{ pattern: /^1[3|4|5|6|7|8|9][0-9]\d{8}$/, message: "请输入正确的手机号码", trigger: "blur" }]
};

const { loading, deptList, deptOptions, title, visible, isExpandAll, refreshTable, queryParams, form, activeStatus, totalDepts, statusCounts } = toRefs(state);

function markLevel(tree, parentLevel = 1) {
  tree.forEach(node => {
    node._level = parentLevel;
    if (node.children && node.children.length) {
      markLevel(node.children, parentLevel + 1);
    }
  });
}

function getList() {
  state.loading = true;
  // Handle status filter from sidebar
  const params = { ...state.queryParams };
  if (state.activeStatus !== 'all') {
    params.status = parseInt(state.activeStatus);
  } else {
    // If filtering by name but activeStatus is all
    params.status = undefined;
  }

  getDeptList(params).then(response => {
    // Backend returns flat list
    const flatList = response.data;

    if (state.activeStatus === 'all' && !params.dept_name) {
        state.totalDepts = flatList.length;
        state.statusCounts.enabled = flatList.filter(d => d.status === 1).length;
        state.statusCounts.disabled = flatList.filter(d => d.status === 0).length;
    }

    const tree = handleTree(flatList, "dept_id", "parent_id");
    markLevel(tree);
    state.deptList = tree;
    state.loading = false;
  });
}

function handleStatusSelect(status) {
  state.activeStatus = status;
  getList();
}

function getStatusName(status) {
  const map = {
    'all': '全部部门',
    '1': '正常',
    '0': '停用'
  }
  return map[status] || '全部部门'
}

function handleQuery() {
  getList();
}

function resetQuery() {
  state.queryParams = {
    dept_name: undefined,
    status: undefined
  };
  handleQuery();
}

function handleAdd(row) {
  reset();
  getDeptList().then(response => {
    state.deptOptions = handleTree(response.data, "dept_id", "parent_id");
  });
  if (row != undefined) {
    state.form.parent_id = row.dept_id;
  }
  state.visible = true;
  state.title = "添加部门";
}

function handleUpdate(row) {
  reset();
  getDeptList().then(response => {
    state.deptOptions = handleTree(response.data, "dept_id", "parent_id");
  });
  getDept(row.dept_id).then(response => {
    state.form = response.data;
    state.visible = true;
    state.title = "修改部门";
  });
}

function submitForm() {
  formRef.value.validate(valid => {
    if (valid) {
      if (state.form.dept_id !== undefined) {
        updateDept(state.form).then(response => {
          ElMessage.success("修改成功");
          state.visible = false;
          getList();
        });
      } else {
        createDept(state.form).then(response => {
          ElMessage.success("新增成功");
          state.visible = false;
          getList();
        });
      }
    }
  });
}

function cancel() {
  state.visible = false;
  reset();
}

function handleDelete(row) {
  ElMessageBox.confirm('是否确认删除名称为"' + row.dept_name + '"的数据项?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return deleteDept(row.dept_id);
    }).then(() => {
      getList();
      ElMessage.success("删除成功");
    }).catch(() => {});
}

function reset() {
  state.form = {
    dept_id: undefined,
    parent_id: undefined,
    dept_name: undefined,
    dept_sort: 0,
    leader: undefined,
    phone: undefined,
    email: undefined,
    status: 1
  };
  if (formRef.value) formRef.value.resetFields();
}

function toggleExpandAll() {
  state.refreshTable = false;
  state.isExpandAll = !state.isExpandAll;
  nextTick(() => {
    state.refreshTable = true;
  });
}

// Helper to count flattened items in tree
const displayedDeptsCount = computed(() => {
    return state.totalDepts; // Simplified
})


onMounted(() => {
  getList();
});
</script>

<style>
@import "@/assets/css/common/layout.css";
@import "@/assets/css/System/DeptView.css";
</style>
