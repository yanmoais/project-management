import { defineStore } from 'pinia'
import { getDefectList, getDefectStatistics } from '@/api/QualityMgt/QualityMgt'

export const useQualityMgtViewStore = defineStore('QualityMgtView', {
  state: () => ({
    loading: false,
    data: [],
    total: 0,
    currentPage: 1,
    pageSize: 20,
    viewMode: 'list',
    statistics: {
      all: 0,
      my: 0,
      unclassified: 0,
      functional: 0,
      ui: 0,
      performance: 0,
      security: 0,
      compatibility: 0,
      projects: []
    },
    filters: {
      defect_type: '',
      status: '',
      priority: '',
      assignee_id: null,
      reporter_id: null,
      severity: '',
      timeRange: '',
      project_id: null,
      search_term: '',
      is_my: false
    },
    // 高级筛选参数（独立于列表筛选栏，不映射到 UI 上）
    advancedFilters: {}
  }),
  actions: {
    async fetchDefects() {
      this.loading = true
      try {
        const params = {
          page: this.currentPage,
          page_size: this.pageSize,
          ...this.filters,
          ...this.advancedFilters  // 高级筛选参数覆盖
        }
        // Remove empty filters
        Object.keys(params).forEach(key => {
          if (params[key] === '' || params[key] === null) {
            delete params[key]
          }
        })
        
        const res = await getDefectList(params)
        if (res.code === 200) {
          this.data = res.data.items
          this.total = res.data.total
        }
      } catch (error) {
        console.error('Failed to fetch defect list:', error)
      } finally {
        this.loading = false
      }
    },
    
    async fetchStatistics() {
      try {
        const res = await getDefectStatistics()
        if (res.code === 200) {
          this.statistics = res.data
        }
      } catch (error) {
        console.error('Failed to fetch statistics:', error)
      }
    },
    
    setFilter(key, value, fetch = true) {
      this.filters[key] = value
      this.currentPage = 1 // Reset to first page
      if (fetch) {
          this.fetchDefects()
      }
    },
    
    resetFilters() {
      this.filters = {
        defect_type: '',
        status: '',
        priority: '',
        assignee_id: null,
        timeRange: '',
        project_id: null,
        reporter_id: null,
        search_term: '',
        is_my: false
      }
      this.advancedFilters = {}
      this.currentPage = 1
      this.fetchDefects()
    },

    /**
     * 设置高级筛选参数（不影响列表筛选栏 UI）
     * @param {Object} filters - 高级筛选键值对
     */
    setAdvancedFilters(filters) {
      this.advancedFilters = filters
    },

    /**
     * 清除高级筛选参数
     */
    clearAdvancedFilters() {
      this.advancedFilters = {}
    },
    
    handlePageChange(page) {
      this.currentPage = page
      this.fetchDefects()
    },
    
    changeViewMode(mode) {
      this.viewMode = mode
    }
  }
})
