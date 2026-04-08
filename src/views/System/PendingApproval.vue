<template>
  <div class="pending-container">
    <div class="pending-content">
      <el-icon class="pending-icon">
        <Timer />
      </el-icon>
      <h1>账号等待审批中</h1>
      <p class="desc">
        您的账号注册申请已提交，请等待管理员审批后方可登录系统。
      </p>
      <div class="actions">
        <el-button
          type="primary"
          @click="handleLogout"
        >
          返回登录
        </el-button>
      </div>
    </div>
  </div>
</template>

<script setup>
import { Timer } from '@element-plus/icons-vue'
import { useUserStore } from '@/store/Auth/user'
import { useRouter } from 'vue-router'

const userStore = useUserStore()
const router = useRouter()

const handleLogout = async () => {
  await userStore.logout()
  router.push('/login')
}
</script>

<style scoped>
.pending-container {
  height: 100vh;
  display: flex;
  justify-content: center;
  align-items: center;
  background-color: #f0f2f5;
}
.pending-content {
  text-align: center;
  background: white;
  padding: 50px;
  border-radius: 8px;
  box-shadow: 0 4px 12px rgba(0,0,0,0.1);
}
.pending-icon {
  font-size: 64px;
  color: #e6a23c;
  margin-bottom: 20px;
}
.desc {
  color: #606266;
  margin: 20px 0;
}
</style>
