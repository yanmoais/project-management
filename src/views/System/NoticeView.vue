
<template>
  <div class="page-view">
    <el-container class="layout-container">
      <!-- 左侧侧边栏 -->
      <el-aside
        width="240px"
        class="sidebar"
      >
        <div class="sidebar-header">
          <span>公告类型</span>
        </div>
        <el-menu
          :default-active="activeType"
          class="el-menu-vertical"
          @select="handleTypeSelect"
        >
          <el-menu-item index="all">
            <el-icon><Menu /></el-icon>
            <span>全部公告</span>
            <span class="badge">{{ totalNotices }}</span>
          </el-menu-item>
          <el-menu-item index="1">
            <el-icon><Bell /></el-icon>
            <span>通知</span>
            <span class="badge">{{ typeCounts.notice }}</span>
          </el-menu-item>
          <el-menu-item index="2">
            <el-icon><DataBoard /></el-icon>
            <span>公告</span>
            <span class="badge">{{ typeCounts.announcement }}</span>
          </el-menu-item>
        </el-menu>
        
        <div class="sidebar-header mt-4">
          <span>快捷操作</span>
        </div>
        <div class="quick-actions">
          <el-button
            v-hasPermi="['system:notice:add']"
            text
            class="quick-action-btn"
            @click="handleAdd"
          >
            <el-icon class="mr-2 text-primary">
              <Plus />
            </el-icon>
            发布公告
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
              <span class="total-count">共 {{ total }} 条公告</span>
            </div>
            <div class="header-right">
              <el-input
                v-model="queryParams.notice_title"
                placeholder="请输入公告标题"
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
                v-hasPermi="['system:notice:add']"
                type="primary"
                @click="handleAdd"
              >
                <el-icon class="mr-1">
                  <Plus />
                </el-icon>发布
              </el-button>
              <el-button @click="getList">
                <el-icon class="mr-1">
                  <Refresh />
                </el-icon>刷新
              </el-button>
            </div>
          </div>

          <!-- 公告列表 -->
          <div class="content-wrapper">
            <el-table
              :data="noticeList"
              style="width: 100%"
              height="calc(100vh - 180px)"
            >
              <el-table-column
                prop="notice_id"
                label="序号"
                width="80"
                align="center"
              />
              <el-table-column
                prop="notice_title"
                label="公告标题"
                :show-overflow-tooltip="true"
                min-width="200"
              />
              <el-table-column
                prop="notice_type"
                label="公告类型"
                width="100"
                align="center"
              >
                <template #default="scope">
                  <el-tag
                    v-if="scope.row.notice_type == '1'"
                    type="warning"
                  >
                    通知
                  </el-tag>
                  <el-tag
                    v-else
                    type="success"
                  >
                    公告
                  </el-tag>
                </template>
              </el-table-column>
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
                label="创建者"
                align="center"
                prop="create_by"
                width="120"
              />
              <el-table-column
                label="创建时间"
                align="center"
                prop="create_time"
                width="180"
              >
                <template #default="scope">
                  <span>{{ scope.row.create_time }}</span>
                </template>
              </el-table-column>
              <el-table-column
                label="操作"
                align="center"
                width="150"
                fixed="right"
              >
                <template #default="scope">
                  <el-button
                    v-hasPermi="['system:notice:edit']"
                    link
                    type="primary"
                    @click="handleUpdate(scope.row)"
                  >
                    <el-icon><Edit /></el-icon>
                  </el-button>
                  <el-button
                    v-hasPermi="['system:notice:remove']"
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

    <!-- 添加或修改公告对话框 -->
    <el-dialog
      v-model="open"
      :title="title"
      width="780px"
      append-to-body
    >
      <el-form
        ref="noticeRef"
        :model="form"
        :rules="rules"
        label-width="80px"
      >
        <el-row>
          <el-col :span="12">
            <el-form-item
              label="公告标题"
              prop="notice_title"
            >
              <el-input
                v-model="form.notice_title"
                placeholder="请输入公告标题"
              />
            </el-form-item>
          </el-col>
          <el-col :span="12">
            <el-form-item
              label="公告类型"
              prop="notice_type"
            >
              <el-select
                v-model="form.notice_type"
                placeholder="请选择公告类型"
              >
                <el-option
                  label="通知"
                  value="1"
                />
                <el-option
                  label="公告"
                  value="2"
                />
              </el-select>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="状态">
              <el-radio-group v-model="form.status">
                <el-radio :value="1">
                  正常
                </el-radio>
                <el-radio :value="0">
                  关闭
                </el-radio>
              </el-radio-group>
            </el-form-item>
          </el-col>
          <el-col :span="24">
            <el-form-item label="内容">
              <el-input
                v-model="form.notice_content"
                type="textarea"
                :rows="6"
                placeholder="请输入内容"
              />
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
import { ref, reactive, toRefs, onMounted } from 'vue'
import { getNoticeList, getNotice, deleteNotice, createNotice, updateNotice } from '@/api/SystemManager/NoticeView'
import { ElMessage, ElMessageBox } from 'element-plus'
import { Menu, Bell, DataBoard, Plus, Refresh, Edit, Delete, Search } from '@element-plus/icons-vue'
import CommonPagination from '@/components/CommonPagination.vue'

const loading = ref(true)
const title = ref("")
const open = ref(false)
const noticeList = ref([])
const activeType = ref('all')
const totalNotices = ref(0)
const total = ref(0)
const typeCounts = reactive({
  notice: 0,
  announcement: 0
})

const data = reactive({
  form: {},
  queryParams: {
    page: 1,
    page_size: 10,
    notice_title: undefined,
    create_by: undefined,
    status: undefined,
    notice_type: undefined
  },
  rules: {
    notice_title: [{ required: true, message: "公告标题不能为空", trigger: "blur" }],
    notice_type: [{ required: true, message: "公告类型不能为空", trigger: "change" }]
  }
})

const { queryParams, form, rules } = toRefs(data)

/** 状态修改 */
function handleStatusChange(row) {
  let text = row.status === 1 ? "启用" : "停用";
  ElMessageBox.confirm('确认要"' + text + '""' + row.notice_title + '"公告吗?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return updateNotice(row);
    }).then(() => {
      ElMessage.success(text + "成功");
    }).catch(function() {
      row.status = row.status === 1 ? 0 : 1;
    });
}

/** 查询公告列表 */
async function getList() {
  loading.value = true
  try {
    const params = { ...queryParams.value }
    if (activeType.value !== 'all') {
      params.notice_type = activeType.value
    } else {
      params.notice_type = undefined
    }
    
    const response = await getNoticeList(params)
    if (response.code === 200) {
      noticeList.value = response.data.list
      total.value = response.data.total
      
      if (activeType.value === 'all' && !params.notice_title) {
        totalNotices.value = total.value
      }
    }
  } finally {
    loading.value = false
  }
}

/** 公告类型切换 */
function handleTypeSelect(type) {
  activeType.value = type
  queryParams.value.page = 1
  getList()
}

function getTypeName(type) {
  const map = {
    'all': '全部公告',
    '1': '通知',
    '2': '公告'
  }
  return map[type] || '全部公告'
}

/** 搜索按钮操作 */
function handleQuery() {
  queryParams.value.page = 1
  getList()
}

/** 重置按钮操作 */
function resetQuery() {
  queryParams.value = {
    page: 1,
    page_size: 10,
    notice_title: undefined,
    create_by: undefined,
    status: undefined,
    notice_type: undefined
  }
  handleQuery()
}

/** 新增按钮操作 */
function handleAdd() {
  reset()
  open.value = true
  title.value = "添加公告"
}

/** 修改按钮操作 */
function handleUpdate(row) {
  reset()
  getNotice(row.notice_id).then(response => {
    form.value = response.data
    open.value = true
    title.value = "修改公告"
  })
}

/** 提交按钮 */
function submitForm() {
  noticeRef.value.validate(valid => {
    if (valid) {
      if (form.value.notice_id != undefined) {
        updateNotice(form.value).then(response => {
          ElMessage.success("修改成功")
          open.value = false
          getList()
        })
      } else {
        createNotice(form.value).then(response => {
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
  ElMessageBox.confirm('是否确认删除公告编号为"' + row.notice_id + '"的数据项?', "警告", {
      confirmButtonText: "确定",
      cancelButtonText: "取消",
      type: "warning"
    }).then(function() {
      return deleteNotice(row.notice_id)
    }).then(() => {
      getList()
      ElMessage.success("删除成功")
    }).catch(() => {})
}

/** 取消按钮 */
function cancel() {
  open.value = false
  reset()
}

/** 表单重置 */
function reset() {
  form.value = {
    notice_id: undefined,
    notice_title: undefined,
    notice_type: undefined,
    notice_content: undefined,
    status: 1
  }
}

onMounted(() => {
  getList()
})

const noticeRef = ref(null)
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

:deep(.el-table__inner-wrapper) {
    height: 100% !important;
}
</style>
