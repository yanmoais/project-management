
<template>
  <div class="page-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>菜单类型</span>
        </div>
        <el-menu
          :default-active="activeType"
          class="el-menu-vertical"
          @select="handleTypeSelect"
        >
          <el-menu-item index="all">
            <el-icon><Menu /></el-icon>
            <span>全部菜单</span>
            <span class="badge">{{ totalMenus }}</span>
          </el-menu-item>
          <el-menu-item index="M">
            <el-icon><Folder /></el-icon>
            <span>目录</span>
            <span class="badge">{{ typeCounts.M }}</span>
          </el-menu-item>
          <el-menu-item index="C">
            <el-icon><Document /></el-icon>
            <span>菜单</span>
            <span class="badge">{{ typeCounts.C }}</span>
          </el-menu-item>
          <el-menu-item index="F">
            <el-icon><Operation /></el-icon>
            <span>按钮</span>
            <span class="badge">{{ typeCounts.F }}</span>
          </el-menu-item>
        </el-menu>
        
        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            v-hasPermi="['system:menu:add']"
            text
            class="quick-action-btn"
            @click="handleAdd"
          >
            <el-icon class="mr-2 text-primary">
              <Plus />
            </el-icon>
            新建菜单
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
                {{ getTypeName(activeType) }}
              </el-tag>
              <span class="total-count">共 {{ displayedMenus.length }} 个菜单</span>
            </div>
            <div class="header-right">
              <el-input
                v-model="queryParams.menu_name"
                placeholder="请输入菜单名称"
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
                v-hasPermi="['system:menu:add']"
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

          <!-- 菜单列表 -->
          <div class="content-wrapper">
            <el-table
              v-if="refreshTable"
              :data="menuList"
              row-key="menu_id"
              :default-expand-all="isExpandAll"
              :tree-props="{children: 'children', hasChildren: 'hasChildren'}"
              style="width: 100%;"
              height="100%"
            >
              <el-table-column
                prop="menu_name"
                label="菜单名称"
                :show-overflow-tooltip="true"
              />
              <el-table-column
                prop="icon"
                label="图标"
                align="center"
              >
                <template #default="scope">
                  <el-icon v-if="scope.row.menu_icon">
                    <component :is="scope.row.menu_icon" />
                  </el-icon>
                </template>
              </el-table-column>
              <el-table-column
                prop="menu_sort"
                label="排序"
                align="center"
              />
              <el-table-column
                prop="menu_key"
                label="权限标识"
                :show-overflow-tooltip="true"
              />
              <el-table-column
                prop="component"
                label="组件路径"
                :show-overflow-tooltip="true"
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
                    v-hasPermi="['system:menu:edit']"
                    link
                    type="primary"
                    @click="handleUpdate(scope.row)"
                  >
                    <el-icon><Edit /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['system:menu:add']"
                    link
                    type="primary"
                    @click="handleAdd(scope.row)"
                  >
                    <el-icon><Plus /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['system:menu:remove']"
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

    <!-- 添加或修改菜单对话框 -->
    <el-dialog
      v-model="open"
      :title="title"
      width="680px"
      append-to-body
    >
      <el-form
        ref="menuRef"
        :model="form"
        :rules="rules"
        label-width="100px"
      >
        <el-row>
          <el-col :span="24">
            <el-form-item label="上级菜单">
              <el-tree-select
                v-model="form.parent_id"
                :data="menuOptions"
                :props="{ value: 'menu_id', label: 'menu_name', children: 'children' }"
                value-key="menu_id"
                placeholder="选择上级菜单"
                check-strictly
                style="width: 100%"
              />
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item
              label="菜单类型"
              prop="menu_type"
            >
              <el-radio-group v-model="form.menu_type">
                <el-radio value="M">
                  目录
                </el-radio>
                <el-radio value="C">
                  菜单
                </el-radio>
                <el-radio value="F">
                  按钮
                </el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col
            v-if="form.menu_type != 'F'"
            :span="24"
          >
            <el-form-item
              label="菜单图标"
              prop="menu_icon"
            >
              <el-input
                v-model="form.menu_icon"
                placeholder="请输入图标名称 (如: User)"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="菜单名称"
              prop="menu_name"
            >
              <el-input
                v-model="form.menu_name"
                placeholder="请输入菜单名称"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="显示排序"
              prop="menu_sort"
            >
              <el-input-number
                v-model="form.menu_sort"
                controls-position="right"
                :min="0"
              />
            </el-form-item>
          </el-col>
          <el-col
            v-if="form.menu_type != 'F'"
            :span="12"
          >
            <el-form-item label="是否外链">
              <el-radio-group v-model="form.is_frame">
                <el-radio :value="0">
                  是
                </el-radio>
                <el-radio :value="1">
                  否
                </el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col
            v-if="form.menu_type != 'F'"
            :span="12"
          >
            <el-form-item
              label="路由地址"
              prop="path"
            >
              <el-input
                v-model="form.path"
                placeholder="请输入路由地址"
              />
            </el-form-item>
          </el-col>
          <el-col
            v-if="form.menu_type == 'C'"
            :span="12"
          >
            <el-form-item
              label="组件路径"
              prop="component"
            >
              <el-input
                v-model="form.component"
                placeholder="请输入组件路径"
              />
            </el-form-item>
          </el-col>
          <el-col
            v-if="form.menu_type != 'M'"
            :span="12"
          >
            <el-form-item label="权限字符">
              <el-input
                v-model="form.menu_key"
                placeholder="请输入权限标识"
                maxlength="100"
              />
            </el-form-item>
          </el-col>
          <el-col
            v-if="form.menu_type == 'C'"
            :span="12"
          >
            <el-form-item label="路由参数">
              <el-input
                v-model="form.query"
                placeholder="请输入路由参数"
                maxlength="255"
              />
            </el-form-item>
          </el-col>
          <el-col
            v-if="form.menu_type == 'C'"
            :span="12"
          >
            <el-form-item label="是否缓存">
              <el-radio-group v-model="form.is_cache">
                <el-radio :value="1">
                  缓存
                </el-radio>
                <el-radio :value="0">
                  不缓存
                </el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item label="菜单状态">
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
import { ref, reactive, toRefs, onMounted, computed } from 'vue'
import { getMenuList, getMenu, deleteMenu, createMenu, updateMenu } from '@/api/SystemManager/MenuView'
import { handleTree } from '@/utils/tree'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Menu, Folder, Document, Operation, Plus, Refresh, Edit, Delete, Search } from '@element-plus/icons-vue'

const loading = ref(true)
const showSearch = ref(true)
const title = ref("")
const open = ref(false)
const isExpandAll = ref(false)
const refreshTable = ref(true)
const menuList = ref([])
const menuOptions = ref([])
const activeType = ref('all')
const totalMenus = ref(0)
const typeCounts = reactive({
  M: 0,
  C: 0,
  F: 0
})

const data = reactive({
  form: {},
  queryParams: {
    menu_name: undefined,
    status: undefined
  },
  rules: {
    menu_name: [{ required: true, message: "菜单名称不能为空", trigger: "blur" }],
    menu_sort: [{ required: true, message: "菜单顺序不能为空", trigger: "blur" }],
    path: [{ required: true, message: "路由地址不能为空", trigger: "blur" }]
  }
})

const { queryParams, form, rules } = toRefs(data)

/** 状态修改 */
function handleStatusChange(row) {
  let text = row.status === 1 ? "启用" : "停用";
  ElMessageBox.confirm('确认要"' + text + '""' + row.menu_name + '"菜单吗?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return updateMenu(row);
    }).then(() => {
      ElMessage.success(text + "成功");
    }).catch(function() {
      row.status = row.status === 1 ? 0 : 1;
    });
}

/** 查询菜单列表 */
async function getList() {
  loading.value = true
  try {
    const response = await getMenuList(queryParams.value)
    if (response.code === 200) {
      const allMenus = response.data
      totalMenus.value = allMenus.length
      
      // Calculate counts
      typeCounts.M = allMenus.filter(m => m.menu_type === 'M').length
      typeCounts.C = allMenus.filter(m => m.menu_type === 'C').length
      typeCounts.F = allMenus.filter(m => m.menu_type === 'F').length
      
      
      let displayData = allMenus
      if (activeType.value !== 'all') {
         displayData = allMenus.filter(m => m.menu_type === activeType.value)
      }
      
      if (activeType.value === 'all' && !queryParams.value.menu_name) {
          menuList.value = handleTree(allMenus, "menu_id", "parent_id")
      } else {
          menuList.value = displayData
          if (activeType.value === 'all') {
              menuList.value = handleTree(displayData, "menu_id", "parent_id")
          }
      }
    }
  } finally {
    loading.value = false
  }
}

/** 菜单类型切换 */
function handleTypeSelect(type) {
  if (activeType.value === type) return
  activeType.value = type
  getList()
}

function getTypeName(type) {
  const map = {
    'all': '全部菜单',
    'M': '目录',
    'C': '菜单',
    'F': '按钮'
  }
  return map[type] || '全部菜单'
}

/** 搜索按钮操作 */
function handleQuery() {
  getList()
}

/** 重置按钮操作 */
function resetQuery() {
  queryParams.value = {
    menu_name: undefined,
    status: undefined
  }
  handleQuery()
}

/** 新增按钮操作 */
async function handleAdd(row) {
  reset()
  await getTreeselect()
  if (row != null && row.menu_id) {
    form.value.parent_id = row.menu_id
  } else {
    form.value.parent_id = 0
  }
  open.value = true
  title.value = "添加菜单"
}

/** 修改按钮操作 */
async function handleUpdate(row) {
  reset()
  await getTreeselect()
  getMenu(row.menu_id).then(response => {
    form.value = response.data
    open.value = true
    title.value = "修改菜单"
  })
}

/** 提交按钮 */
function submitForm() {
  menuRef.value.validate(valid => {
    if (valid) {
      if (form.value.menu_id != undefined) {
        updateMenu(form.value).then(response => {
          ElMessage.success("修改成功")
          open.value = false
          getList()
        })
      } else {
        createMenu(form.value).then(response => {
          ElMessage.success("新增成功")
          open.value = false
          getList()
        })
      }
    }
  })
}

/** 删除按钮操作 */
function handleDelete(row) {
  ElMessageBox.confirm('是否确认删除名称为"' + row.menu_name + '"的数据项?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return deleteMenu(row.menu_id)
    }).then(() => {
      getList()
      ElMessage.success("删除成功")
    }).catch(() => {})
}

/** 查询菜单下拉树结构 */
async function getTreeselect() {
  menuOptions.value = []
  const response = await getMenuList()
  const menu = { menu_id: 0, menu_name: '主类目', children: [] }
  menu.children = handleTree(response.data, "menu_id", "parent_id")
  menuOptions.value.push(menu)
}

/** 取消按钮 */
function cancel() {
  open.value = false
  reset()
}

/** 表单重置 */
function reset() {
  form.value = {
    menu_id: undefined,
    parent_id: 0,
    menu_name: undefined,
    menu_icon: undefined,
    menu_type: "M",
    menu_sort: 0,
    is_frame: 1,
    is_cache: 0,
    path: undefined,
    component: undefined,
    query: undefined,
    status: 1
  }
}

// Computed property for displayed menus count
const displayedMenus = computed(() => {
    return menuList.value
})

onMounted(() => {
  getList()
})

const menuRef = ref(null)
</script>

<style scoped>
@import "@/assets/css/common/layout.css";

.right-content {
  padding: 0;
  background-color: #f5f7fa;
  display: flex;
  flex-direction: column;
  /* 假设你的顶部页签+导航栏大约是 84px，具体数值视你的框架而定 */
  height: calc(100vh - 84px); 
  overflow: hidden !important; /* 强制干掉 el-main 的默认滚动条 */
}

/* 2. 让统一内容区占满高度 */
.unified-content {
  flex: 1;
  display: flex;
  flex-direction: column;
  height: 100%;
  overflow: hidden;
}

/* 3. 限制表格的直接父容器 */
.content-wrapper {
  flex: 1;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  min-height: 0; /* 🌟 魔法属性：这是打破 Flex 无限撑开的唯一解！让内容超出时乖乖收缩 */
  padding: 16px; /* 如果你需要周围有边距的话可以加上 */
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


/* Sidebar overrides */
.sidebar {
  border-right: 1px solid #e6e6e6;
  background-color: #fff;
}

:deep(.el-table__inner-wrapper) {
    height: 100% !important;
}
</style>
