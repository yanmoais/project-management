
<template>
  <div class="page-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>部门分类</span>
        </div>
        <div class="sidebar-tree-container">
          <el-tree
            ref="deptTreeRef"
            :data="deptOptions"
            :props="{ label: 'dept_name', children: 'children' }"
            :expand-on-click-node="false"
            :filter-node-method="filterNode"
            node-key="dept_id"
            highlight-current
            default-expand-all
            class="custom-tree"
            @node-click="handleNodeClick"
          >
            <template #default="{ node, data }">
              <span
                class="custom-tree-node"
                style="display: flex; align-items: center;"
              >
                <el-icon class="mr-1">
                  <component :is="getDeptIcon(data.dept_name)" />
                </el-icon>
                <span>{{ node.label }}</span>
              </span>
            </template>
          </el-tree>
        </div>
        
        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            v-hasPermi="['system:user:add']"
            text
            class="quick-action-btn"
            @click="handleAdd"
          >
            <el-icon class="mr-2 text-primary">
              <Plus />
            </el-icon>
            新建用户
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
                {{ currentDeptName || '全部部门' }}
              </el-tag>
              <span class="total-count">共 {{ total }} 名用户</span>
            </div>
            <div class="header-right">
              <el-input
                v-model="queryParams.username"
                placeholder="请输入用户名称"
                clearable
                style="width: 180px"
                class="mr-2"
                @keyup.enter="handleQuery"
              >
                <template #prefix>
                  <el-icon><Search /></el-icon>
                </template>
              </el-input>
              <el-select
                v-model="queryParams.status"
                placeholder="状态"
                clearable
                style="width: 120px"
                class="mr-2"
                @change="handleQuery"
              >
                <el-option
                  label="启用"
                  :value="0"
                />
                <el-option
                  label="禁用"
                  :value="1"
                />
              </el-select>
              <el-button
                v-hasPermi="['system:user:add']"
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

          <!-- 用户列表 -->
          <div class="content-wrapper">
            <el-table
              :data="userList"
              style="width: 100%"
              height="calc(100vh - 180px)"
              @selection-change="handleSelectionChange"
            >
              <el-table-column
                type="selection"
                width="50"
                align="center"
                :selectable="row => row.username !== 'admin'"
              />
              <el-table-column
                label="ID"
                align="center"
                prop="user_id"
                width="80"
              />
              <el-table-column
                label="用户名称"
                align="center"
                prop="username"
                :show-overflow-tooltip="true"
              />
              <el-table-column
                label="用户昵称"
                align="center"
                prop="nickname"
                :show-overflow-tooltip="true"
              />
              <el-table-column
                label="部门"
                align="center"
                :show-overflow-tooltip="true"
              >
                <template #default="scope">
                  <span v-if="scope.row.depts && scope.row.depts.length > 0">
                    {{ scope.row.depts.map(d => d.dept_name).join(', ') }}
                  </span>
                  <span v-else-if="scope.row.dept">{{ scope.row.dept.dept_name }}</span>
                  <span v-else>-</span>
                </template>
              </el-table-column>
              <el-table-column
                label="手机号码"
                align="center"
                prop="mobile"
                width="120"
              />
              <el-table-column
                label="状态"
                align="center"
              >
                <template #default="scope">
                  <el-switch
                    v-model="scope.row.status"
                    :active-value="0"
                    :inactive-value="1"
                    :disabled="scope.row.username === 'admin'"
                    @change="handleStatusChange(scope.row)"
                  />
                </template>
              </el-table-column>
              <el-table-column
                label="创建时间"
                align="center"
                prop="create_time"
                width="160"
              />
              <el-table-column
                label="操作"
                align="center"
                width="150"
                fixed="right"
              >
                <template #default="scope">
                  <el-button
                    v-if="scope.row.username !== 'admin'"
                    v-hasPermi="['system:user:edit']"
                    link
                    type="primary"
                    @click="handleUpdate(scope.row)"
                  >
                    <el-icon><Edit /></el-icon>
                  </el-button>
                  <el-button
                    v-if="scope.row.username !== 'admin'"
                    v-hasPermi="['system:user:remove']"
                    link
                    type="danger"
                    @click="handleDelete(scope.row)"
                  >
                    <el-icon><Delete /></el-icon>
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
            
            <CommonPagination
              v-model:current-page="queryParams.page"
              v-model:page-size="queryParams.page_size"
              :total="total"
              @change="getList"
            />
          </div>
        </div>
      </el-main>
    </el-container>

    <!-- 添加或修改用户配置对话框 -->
    <UserFormDialog
      ref="userFormRef"
      @success="getList"
    />
  </div>
</template>

<script setup>
import { ref, reactive, toRefs, watch, onMounted, nextTick } from 'vue'
import { getUserList, deleteUser, updateUser } from "@/api/SystemManager/UserView";
import { getDeptList } from "@/api/SystemManager/DeptView";
import { ElMessage, ElMessageBox } from 'element-plus';
import UserFormDialog from './components/UserFormDialog.vue';
import CommonPagination from '@/components/CommonPagination.vue';
import { handleTree } from '@/utils/tree'
import { 
  Search, Plus, Edit, Delete, Refresh, OfficeBuilding,
  Monitor, Compass, Cpu, Connection, Aim, Goods, Grid 
} from '@element-plus/icons-vue';

const deptTreeRef = ref(null);
const userFormRef = ref(null);
const currentDeptName = ref('');
// 2. 添加一个获取图标的方法
const getDeptIcon = (deptName) => {
  if (!deptName) return Grid; // 默认图标
  
  if (deptName.includes('总公司') || deptName.includes('全部部门')) return OfficeBuilding;
  if (deptName.includes('前端')) return Monitor;
  if (deptName.includes('产品')) return Compass; // 也可以用 Goods
  if (deptName.includes('后端')) return Cpu;
  if (deptName.includes('研发')) return Connection;
  if (deptName.includes('测试')) return Aim;
  
  return Grid; // 匹配不到的默认给一个网格图标
};
const state = reactive({
  loading: true,
  ids: [],
  single: true,
  multiple: true,
  total: 0,
  userList: [],
  deptOptions: [],
  deptName: undefined,
  queryParams: {
    page: 1,
    page_size: 10,
    username: undefined,
    mobile: undefined,
    status: undefined,
    dept_id: undefined
  }
});

const { loading, ids, single, multiple, total, userList, deptOptions, deptName, queryParams } = toRefs(state);

/** 状态修改 */
function handleStatusChange(row) {
  let text = row.status === 0 ? "启用" : "禁用";
  ElMessageBox.confirm('确认要' + text + '"' + row.username + '"用户吗?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return updateUser(row);
    }).then(() => {
      ElMessage.success(text + "成功");
    }).catch(function() {
      row.status = row.status === 0 ? 1 : 0;
    });
}

watch(deptName, (val) => {
  deptTreeRef.value.filter(val);
});

function getList() {
  state.loading = true;
  getUserList(state.queryParams).then(response => {
    state.userList = response.data.list;
    state.total = response.data.total;
    state.loading = false;
  });
}

function getDeptTree() {
  getDeptList().then(response => {
    const treeData = handleTree(response.data, "dept_id");
    const allDeptNode = { dept_id: 'ALL', dept_name: '全部部门', children: [] };
    state.deptOptions = [allDeptNode, ...treeData];
    nextTick(() => {
      if (deptTreeRef.value) {
        deptTreeRef.value.setCurrentKey('ALL');
        currentDeptName.value = '全部部门';
      }
    });
  });
}

function filterNode(value, data) {
  if (!value) return true;
  return data.dept_name.indexOf(value) !== -1;
}

function handleNodeClick(data) {
  if (data.dept_id === 'ALL') {
    state.queryParams.dept_id = undefined;
  } else {
    state.queryParams.dept_id = data.dept_id;
  }
  currentDeptName.value = data.dept_name;
  handleQuery();
}

function handleQuery() {
  state.queryParams.page = 1;
  getList();
}

function resetQuery() {
  state.queryParams = {
    page: 1,
    page_size: 10,
    username: undefined,
    mobile: undefined,
    status: undefined,
    dept_id: undefined
  };
  currentDeptName.value = '';
  getList();
}

function handleSelectionChange(selection) {
  state.ids = selection.map(item => item.user_id);
  state.single = selection.length !== 1;
  state.multiple = !selection.length;
}

function handleAdd() {
  userFormRef.value.open();
}

function handleUpdate(row) {
  const userId = row.user_id || state.ids[0];
  userFormRef.value.open(userId);
}

function handleDelete(row) {
  const userIds = row.user_id || state.ids;
  ElMessageBox.confirm('是否确认删除用户数据项?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return deleteUser(userIds);
    }).then(() => {
      getList();
      ElMessage.success("删除成功");
    }).catch(() => {});
}

onMounted(() => {
  getList();
  getDeptTree();
});
</script>

<style scoped>
@import "@/assets/css/common/layout.css";

/* 局部样式微调 - 保持与 AutomationAssistant 一致 */
.right-content {
  padding: 0;
  background-color: #f5f7fa;
  overflow: hidden;
  display: flex;
  flex-direction: column;
}

.header-top {
  padding: 16px 24px;
  border-bottom: 1px solid #ebeef5;
  display: flex;
  justify-content: space-between;
  align-items: center;
  background-color: #fff;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.total-count {
  font-size: 13px;
  color: #909399;
}

.header-right {
  display: flex;
  align-items: center;
  gap: 12px;
}

.content-wrapper {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}


.custom-tree {
  background: transparent;
  padding: 0 12px;
}

:deep(.el-tree-node__content) {
  height: 40px;
  border-radius: 4px;
  margin-bottom: 4px;
  color: #606266;
}

:deep(.el-tree-node__content:hover) {
  background-color: #f5f7fa;
  color: #409eff;
}

:deep(.el-tree-node.is-current > .el-tree-node__content) {
  background-color: #ecf5ff;
  color: #409eff;
  font-weight: 500;
}

:deep(.el-table__inner-wrapper) {
    height: 100% !important;
}
</style>
