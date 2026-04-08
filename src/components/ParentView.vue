<template>
  <router-view v-slot="{ Component, route }">
    <keep-alive>
      <div
        :key="route.meta.group || route.path"
        class="parent-view-container"
      >
        <component :is="Component" />
      </div>
    </keep-alive>
  </router-view>
</template>

<script>
export default {
  name: 'ParentView'
}
</script>

<style scoped>
.parent-view-container {
  height: 100%;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
</style>
