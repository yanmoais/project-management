import { defineStore } from 'pinia'
import { getRouters } from '@/api/SystemManager/MenuView'

export const usePermissionStore = defineStore('permission', {
  state: () => ({
    menuRoutes: [],
    allowedPaths: [] // Flat list of allowed paths
  }),
  actions: {
    async generateRoutes() {
      try {
        const res = await getRouters()
        if (res.code === 200 && res.data) {
          this.menuRoutes = res.data
          this.allowedPaths = this.extractPaths(res.data)
          return this.menuRoutes
        }
        return []
      } catch (error) {
        console.error('Failed to generate routes', error)
        return []
      }
    },
    extractPaths(routes, parentPath = '') {
      let paths = []
      routes.forEach(route => {
        // Construct full path
        let fullPath = route.path
        
        // If it's a root path (starts with /), use it directly as base for children if needed
        // But in nested structure, usually children are relative path fragments
        
        if (parentPath && !route.path.startsWith('/')) {
            fullPath = `${parentPath}/${route.path}`
        }
        
        // Normalize path (remove double slashes)
        fullPath = fullPath.replace(/\/\//g, '/')
        
        paths.push(fullPath)
        
        if (route.children && route.children.length > 0) {
          paths = paths.concat(this.extractPaths(route.children, fullPath))
        }
      })
      return paths
    },
    resetRoutes() {
        this.menuRoutes = []
        this.allowedPaths = []
    }
  }
})
