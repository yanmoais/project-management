
<template>
  <div class="page-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>角色状态</span>
        </div>
        <el-menu
          :default-active="activeStatus"
          class="el-menu-vertical"
          @select="handleStatusSelect"
        >
          <el-menu-item index="all">
            <el-icon><Menu /></el-icon>
            <span>全部角色</span>
            <span class="badge">{{ totalRoles }}</span>
          </el-menu-item>
          <el-menu-item index="1">
            <el-icon><Check /></el-icon>
            <span>启用</span>
            <span class="badge">{{ statusCounts.enabled }}</span>
          </el-menu-item>
          <el-menu-item index="0">
            <el-icon><Close /></el-icon>
            <span>禁用</span>
            <span class="badge">{{ statusCounts.disabled }}</span>
          </el-menu-item>
        </el-menu>
        
        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            v-hasPermi="['system:role:add']"
            text
            class="quick-action-btn"
            @click="handleAdd"
          >
            <el-icon class="mr-2 text-primary">
              <Plus />
            </el-icon>
            新建角色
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
                {{ getStatusName(activeStatus) }}
              </el-tag>
              <span class="total-count">共 {{ total }} 个角色</span>
            </div>
            <div class="header-right">
              <el-input
                v-model="queryParams.role_name"
                placeholder="请输入角色名称"
                clearable
                style="width: 180px"
                class="mr-2"
                @keyup.enter="handleQuery"
              >
                <template #prefix>
                  <el-icon><Search /></el-icon>
                </template>
              </el-input>
              <el-input
                v-model="queryParams.role_key"
                placeholder="请输入权限字符"
                clearable
                style="width: 180px"
                class="mr-2"
                @keyup.enter="handleQuery"
              >
                <template #prefix>
                  <el-icon><Search /></el-icon>
                </template>
              </el-input>
              <el-button
                v-hasPermi="['system:role:add']"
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

          <!-- 角色列表 -->
          <div class="content-wrapper">
            <el-table
              :data="roleList"
              style="width: 100%"
              height="calc(100vh - 180px)"
              @selection-change="handleSelectionChange"
            >
              <el-table-column
                type="selection"
                width="55"
                align="center"
              />
              <el-table-column
                label="角色编号"
                prop="role_id"
                width="120"
                align="center"
              />
              <el-table-column
                label="角色名称"
                prop="role_name"
                :show-overflow-tooltip="true"
                min-width="150"
              />
              <el-table-column
                label="权限字符"
                prop="role_key"
                :show-overflow-tooltip="true"
                width="150"
              />
              <el-table-column
                label="显示顺序"
                prop="role_sort"
                width="100"
                align="center"
              />
              <el-table-column
                label="状态"
                align="center"
                width="100"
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
                width="180"
              />
              <el-table-column
                label="操作"
                align="center"
                width="150"
                fixed="right"
              >
                <template #default="scope">
                  <el-button
                    v-hasPermi="['system:role:edit']"
                    link
                    type="primary"
                    @click="handleUpdate(scope.row)"
                  >
                    <el-icon><Edit /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['system:role:remove']"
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

    <!-- 添加或修改角色配置对话框 -->
    <el-dialog
      v-model="visible"
      :title="title"
      width="500px"
      append-to-body
    >
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-width="80px"
      >
        <el-form-item
          label="角色名称"
          prop="role_name"
        >
          <el-input
            v-model="form.role_name"
            placeholder="请输入角色名称"
          />
        </el-form-item>
        <el-form-item
          label="权限字符"
          prop="role_key"
        >
          <el-input
            v-model="form.role_key"
            placeholder="请输入权限字符"
          />
        </el-form-item>
        <el-form-item
          label="角色顺序"
          prop="role_sort"
        >
          <el-input-number
            v-model="form.role_sort"
            controls-position="right"
            :min="0"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-radio-group v-model="form.status">
            <el-radio :value="1">
              启用
            </el-radio>
            <el-radio :value="0">
              禁用
            </el-radio>
          </el-radio-group>
        </el-form-item>
        <el-form-item label="菜单权限">
          <div style="width: 90%;">
            <div class="tree-header">
              <el-checkbox
                v-model="menuExpand"
                @change="handleCheckedTreeExpand($event)"
              >
                展开/折叠
              </el-checkbox>
              <el-checkbox
                v-model="menuNodeAll"
                @change="handleCheckedTreeNodeAll($event)"
              >
                全选/全不选
              </el-checkbox>
              <el-checkbox
                v-model="form.checkStrictly"
                @change="handleCheckedTreeConnect($event)"
              >
                父子联动
              </el-checkbox>
            </div>
            <div class="tree-container">
              <el-tree
                ref="menuTreeRef"
                class="tree-border"
                :data="menuOptions"
                show-checkbox
                node-key="menu_id"
                :check-strictly="!form.checkStrictly"
                empty-text="加载中，请稍后"
                :props="{ label: 'menu_name', children: 'children' }"
                :default-expand-all="menuExpand"
              />
            </div>
          </div>
        </el-form-item>
        <el-form-item label="备注">
          <el-input
            v-model="form.remark"
            type="textarea"
            placeholder="请输入内容"
          />
        </el-form-item>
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
import { ref, reactive, toRefs, onMounted, nextTick } from 'vue'
import { getRoleList, getRole, createRole, updateRole, deleteRole } from "@/api/SystemManager/RoleView";
import { getMenuList } from "@/api/SystemManager/MenuView";
import { ElMessage, ElMessageBox } from 'element-plus';
import { Search, Plus, Edit, Delete, Refresh, Menu, Check, Close } from '@element-plus/icons-vue';
import CommonPagination from '@/components/CommonPagination.vue';
import { handleTree } from '@/utils/tree'

const menuTreeRef = ref(null);
const formRef = ref(null);

/** 状态修改 */
function handleStatusChange(row) {
  let text = row.status === 1 ? "启用" : "停用";
  ElMessageBox.confirm('确认要"' + text + '""' + row.role_name + '"角色吗?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return updateRole(row);
    }).then(() => {
      ElMessage.success(text + "成功");
    }).catch(function() {
      row.status = row.status === 1 ? 0 : 1;
    });
}

const state = reactive({
  loading: true,
  ids: [],
  single: true,
  multiple: true,
  total: 0,
  roleList: [],
  menuOptions: [],
  menuExpand: true,
  menuNodeAll: false,
  title: "",
  visible: false,
  activeStatus: 'all',
  totalRoles: 0,
  statusCounts: {
    enabled: 0,
    disabled: 0
  },
  queryParams: {
    page: 1,
    page_size: 10,
    role_name: undefined,
    role_key: undefined,
    status: undefined
  },
  form: {
    role_id: undefined,
    role_name: undefined,
    role_key: undefined,
    role_sort: 0,
    status: 1,
    menu_ids: [],
    remark: undefined,
    checkStrictly: true
  }
});

const rules = {
  role_name: [{ required: true, message: "角色名称不能为空", trigger: "blur" }],
  role_key: [{ required: true, message: "权限字符不能为空", trigger: "blur" }],
  role_sort: [{ required: true, message: "角色顺序不能为空", trigger: "blur" }]
};

const { loading, ids, single, multiple, total, roleList, menuOptions, menuExpand, menuNodeAll, title, visible, queryParams, form, activeStatus, totalRoles, statusCounts } = toRefs(state);

function getList() {
  state.loading = true;
  // Handle status filter from sidebar
  const params = { ...state.queryParams };
  if (state.activeStatus !== 'all') {
    params.status = parseInt(state.activeStatus);
  } else {
    // If filtering by name/key but activeStatus is all, don't force status undefined unless user wants to
    // But here sidebar overrides form status filter if we want consistency.
    // Let's assume sidebar is the main filter for status.
    params.status = undefined; 
  }

  getRoleList(params).then(response => {
    state.roleList = response.data.list;
    state.total = response.data.total;
    state.loading = false;
    
    // Simple count logic if viewing all
    if (state.activeStatus === 'all' && !params.role_name && !params.role_key) {
        state.totalRoles = state.total;
    }
  });
}

function getMenuTree() {
  return getMenuList().then(response => {
    state.menuOptions = handleTree(response.data, "menu_id", "parent_id");
  });
}

function handleStatusSelect(status) {
  state.activeStatus = status;
  state.queryParams.page = 1;
  getList();
}

function getStatusName(status) {
  const map = {
    'all': '全部角色',
    '1': '启用',
    '0': '禁用'
  }
  return map[status] || '全部角色'
}

function handleQuery() {
  state.queryParams.page = 1;
  getList();
}

function resetQuery() {
  state.queryParams = {
    page: 1,
    page_size: 10,
    role_name: undefined,
    role_key: undefined,
    status: undefined
  };
  handleQuery();
}

function handleSelectionChange(selection) {
  state.ids = selection.map(item => item.role_id);
  state.single = selection.length !== 1;
  state.multiple = !selection.length;
}

function handleCheckedTreeExpand(value) {
  let treeList = state.menuOptions;
  for (let i = 0; i < treeList.length; i++) {
    menuTreeRef.value.store.nodesMap[treeList[i].menu_id].expanded = value;
  }
}

function handleCheckedTreeNodeAll(value) {
  menuTreeRef.value.setCheckedNodes(value ? state.menuOptions : []);
}

function handleCheckedTreeConnect(value) {
  state.form.checkStrictly = value ? true : false;
}

function reset() {
  if (menuTreeRef.value) menuTreeRef.value.setCheckedKeys([]);
  state.menuExpand = true;
  state.menuNodeAll = false;
  state.form = {
    role_id: undefined,
    role_name: undefined,
    role_key: undefined,
    role_sort: 0,
    status: 1,
    menu_ids: [],
    remark: undefined,
    checkStrictly: true
  };
  if (formRef.value) formRef.value.resetFields();
}

function handleAdd() {
  reset();
  getMenuTree();
  state.visible = true;
  state.title = "添加角色";
}

function handleUpdate(row) {
  reset();
  const roleId = row.role_id || state.ids[0];
  getRole(roleId).then(response => {
    state.form = response.data;
    state.form.checkStrictly = true; // Default
    state.visible = true;
    state.title = "修改角色";
    
    const setKeys = () => {
      nextTick(() => {
        if (menuTreeRef.value) {
          if (state.form.checkStrictly) {
            // 父子联动开启 (!check-strictly) 时，只设置叶子节点，父节点状态会自动计算
            const leafKeys = (response.data.menu_ids || []).filter(id => {
              const node = menuTreeRef.value.getNode(id);
              return node && node.isLeaf;
            });
            menuTreeRef.value.setCheckedKeys(leafKeys);
          } else {
            // 父子联动关闭 (check-strictly) 时，必须设置所有选中节点
            menuTreeRef.value.setCheckedKeys(response.data.menu_ids || []);
          }
        }
      });
    };

    // Need to fetch menu tree first or ensure it exists
    if (state.menuOptions.length === 0) {
        getMenuTree().then(() => {
            setKeys();
        });
    } else {
        setKeys();
    }
  });
}

function submitForm() {
  formRef.value.validate(valid => {
    if (valid) {
      state.form.menu_ids = getMenuAllCheckedKeys();
      if (state.form.role_id !== undefined) {
        updateRole(state.form).then(response => {
          ElMessage.success("修改成功");
          state.visible = false;
          getList();
        });
      } else {
        createRole(state.form).then(response => {
          ElMessage.success("新增成功");
          state.visible = false;
          getList();
        });
      }
    }
  });
}

function getMenuAllCheckedKeys() {
  // Currently checked keys
  let checkedKeys = menuTreeRef.value.getCheckedKeys();
  // Half checked keys (parents)
  let halfCheckedKeys = menuTreeRef.value.getHalfCheckedKeys();
  checkedKeys.unshift.apply(checkedKeys, halfCheckedKeys);
  return checkedKeys;
}

function handleDelete(row) {
  const roleIds = row.role_id || state.ids;
  ElMessageBox.confirm('是否确认删除角色数据项?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return deleteRole(roleIds);
    }).then(() => {
      getList();
      ElMessage.success("删除成功");
    }).catch(() => {});
}

function cancel() {
  state.visible = false;
  reset();
}

onMounted(() => {
  getList();
  // Pre-fetch menu tree for dialog
  getMenuTree();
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

/* Sidebar overrides */
.sidebar {
  border-right: 1px solid #e6e6e6;
  background-color: #fff;
}

.tree-header {
  margin-bottom: 8px;
  display: flex;
  gap: 16px;
}

.tree-container {
  border: 1px solid #e5e6e7;
  border-radius: 4px;
  padding: 5px;
  max-height: 300px;
  overflow-y: auto;
  width: 100%;
}

:deep(.el-table__inner-wrapper) {
    height: 100% !important;
}
</style>
