<template>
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
        <el-col :span="12">
          <el-form-item
            label="用户昵称"
            prop="nickname"
          >
            <el-input
              v-model="form.nickname"
              placeholder="请输入用户昵称"
            />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item
            label="归属部门"
            prop="dept_ids"
          >
            <el-tree-select
              v-model="form.dept_ids"
              :data="deptOptions"
              :props="{ value: 'dept_id', label: 'dept_name', children: 'children' }"
              value-key="dept_id"
              placeholder="请选择归属部门"
              check-strictly
              multiple
              show-checkbox
            />
          </el-form-item>
        </el-col>
      </el-row>
      <el-row>
        <el-col :span="12">
          <el-form-item
            label="手机号码"
            prop="mobile"
          >
            <el-input
              v-model="form.mobile"
              placeholder="请输入手机号码"
              maxlength="11"
            />
          </el-form-item>
        </el-col>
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
      </el-row>
      <el-row>
        <el-col :span="12">
          <el-form-item
            label="用户名称"
            prop="username"
          >
            <el-input
              v-model="form.username"
              placeholder="请输入用户名称"
              maxlength="30"
              :disabled="form.user_id !== undefined"
            />
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item
            label="用户密码"
            prop="password"
          >
            <el-input
              v-model="form.password"
              :placeholder="form.user_id === undefined ? '请输入用户密码' : '不修改密码请留空'"
              type="password"
              maxlength="20"
              show-password
            />
          </el-form-item>
        </el-col>
      </el-row>
      <el-row>
        <el-col :span="12">
          <el-form-item label="用户性别">
            <el-select
              v-model="form.gender"
              placeholder="请选择"
            >
              <el-option
                label="男"
                :value="1"
              />
              <el-option
                label="女"
                :value="2"
              />
              <el-option
                label="未知"
                :value="0"
              />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item label="状态">
            <el-radio-group v-model="form.status">
              <el-radio :value="0">
                启用
              </el-radio>
              <el-radio :value="1">
                禁用
              </el-radio>
            </el-radio-group>
          </el-form-item>
        </el-col>
      </el-row>
      <el-row>
        <el-col :span="12">
          <el-form-item
            label="岗位"
            prop="post_ids"
          >
            <el-select
              v-model="form.post_ids"
              multiple
              placeholder="请选择"
            >
              <el-option
                v-for="item in postOptions"
                :key="item.post_id"
                :label="item.post_name"
                :value="item.post_id"
                :disabled="item.status === 0"
              />
            </el-select>
          </el-form-item>
        </el-col>
        <el-col :span="12">
          <el-form-item
            label="角色"
            prop="role_ids"
          >
            <el-select
              v-model="form.role_ids"
              multiple
              placeholder="请选择"
            >
              <el-option
                v-for="item in roleOptions"
                :key="item.role_id"
                :label="item.role_name"
                :value="item.role_id"
                :disabled="item.status === 0"
              />
            </el-select>
          </el-form-item>
        </el-col>
      </el-row>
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
</template>

<script setup>
import { ref, reactive, computed, nextTick, getCurrentInstance } from 'vue'
import { getUser, createUser, updateUser } from "@/api/SystemManager/UserView";
import { getDeptList } from "@/api/SystemManager/DeptView";
import { getPostList } from "@/api/SystemManager/PostView";
import { getRoleList } from "@/api/SystemManager/RoleView";
import { ElMessage } from 'element-plus';

const { proxy } = getCurrentInstance() || { proxy: null };
const emit = defineEmits(['success']);

const visible = ref(false);
const title = ref("");
const formRef = ref(null);
const deptOptions = ref([]);
const postOptions = ref([]);
const roleOptions = ref([]);

const form = reactive({
  user_id: undefined,
  dept_ids: [],
  username: undefined,
  nickname: undefined,
  password: undefined,
  email: undefined,
  mobile: undefined,
  gender: 0,
  status: 0,
  remark: undefined,
  post_ids: [],
  role_ids: []
});

const rules = computed(() => ({
  username: [
    { required: true, message: "用户名称不能为空", trigger: "blur" },
    { min: 2, max: 20, message: '用户名称长度必须介于 2 和 20 之间', trigger: ["blur", "change"] }
  ],
  nickname: [
    { required: true, message: "用户昵称不能为空", trigger: "blur" }
  ],
  password: [
    { required: form.user_id === undefined, message: "用户密码不能为空", trigger: "blur" },
    { 
      validator: (rule, value, callback) => {
        if (form.user_id !== undefined && (!value || value === "")) {
          return callback();
        }
        if (value && (value.length < 5 || value.length > 20)) {
          return callback(new Error("用户密码长度必须介于 5 和 20 之间"));
        }
        callback();
      }, 
      trigger: ["blur", "change"] 
    }
  ],
  email: [
    { type: "email", message: "请输入正确的邮箱地址", trigger: ["blur", "change"] }
  ],
  mobile: [
    { pattern: /^1[3|4|5|6|7|8|9][0-9]\d{8}$/, message: "请输入正确的手机号码", trigger: "blur" }
  ],
  post_ids: [
    { required: true, message: "岗位不能为空", trigger: "change", type: "array" }
  ],
  role_ids: [
    { required: true, message: "角色不能为空", trigger: "change", type: "array" }
  ]
}));

const open = async (userId) => {
  title.value = userId ? "修改用户" : "新增用户";
  reset();
  
  // 并行获取下拉数据
  await Promise.all([
    getTreeselect(),
    getPost(),
    getRole()
  ]);
  
  if (userId) {
    const response = await getUser(userId);
    Object.assign(form, response.data);
    form.post_ids = response.data.post_ids || [];
    form.role_ids = response.data.role_ids || [];
    form.dept_ids = response.data.dept_ids || [];
    form.password = undefined; // Do not show password
  }
  
  // 数据准备完毕后再显示弹窗，避免数据回显时的闪烁和校验报错
  visible.value = true;
  
  nextTick(() => {
    if (formRef.value) formRef.value.clearValidate();
  });
};

const reset = () => {
  form.user_id = undefined;
  form.dept_ids = [];
  form.username = undefined;
  form.nickname = undefined;
  form.password = undefined;
  form.email = undefined;
  form.mobile = undefined;
  form.gender = 0;
  form.status = 0;
  form.remark = undefined;
  form.post_ids = [];
  form.role_ids = [];
  if (formRef.value) formRef.value.resetFields();
};

const getTreeselect = async () => {
  getDeptList().then(response => {
    deptOptions.value = handleTree(response.data, "dept_id");
  });
};

const getPost = async () => {
  getPostList().then(response => {
    postOptions.value = response.data.list || response.data;
  });
};

const getRole = async () => {
  getRoleList().then(response => {
    roleOptions.value = response.data.list || response.data;
  });
};

const submitForm = () => {
  formRef.value.validate(valid => {
    if (valid) {
      if (form.user_id !== undefined) {
        updateUser(form).then(response => {
          ElMessage.success("修改成功");
          visible.value = false;
          emit("success");
        });
      } else {
        createUser(form).then(response => {
          ElMessage.success("新增成功");
          visible.value = false;
          emit("success");
        });
      }
    }
  });
};

const cancel = () => {
  visible.value = false;
  reset();
};

function handleTree(data, id, parentId, children, rootId) {
  id = id || 'id'
  parentId = parentId || 'parent_id'
  children = children || 'children'
  rootId = rootId || 0
  const cloneData = JSON.parse(JSON.stringify(data))
  const treeData = cloneData.filter(father => {
    let branchArr = cloneData.filter(child => {
      return father[id] === child[parentId]
    })
    if (branchArr.length > 0) {
      father[children] = branchArr
    }
    return father[parentId] === rootId
  })
  return treeData.length > 0 ? treeData : data
}

defineExpose({
  open
});
</script>
