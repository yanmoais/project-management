<template>
  <div id="app">
    <router-view />
  </div>
</template>

<script>
export default {
  name: 'App'
}
</script>

<style>
/* Global styles can go here */
#app {
  font-family: Avenir, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  -moz-osx-font-smoothing: grayscale;
  color: #2c3e50;
  height: 100%;
}
#app .header-actions {
  display: flex;
  justify-content: flex-end;
  align-items: center;
  margin-bottom: 20px;
}

/* 统一可点击标题及悬停效果 */
.cursor-pointer {
  cursor: pointer !important;
}
.hover\:text-primary {
  transition: color 0.3s;
}
.hover\:text-primary:hover {
  color: var(--el-color-primary) !important;
}
.el-table__row.cursor-pointer:hover .hover\:text-primary {
  color: var(--el-color-primary) !important;
}
</style>
