import { createRouter, createWebHistory, RouterView } from 'vue-router'
import { useUserStore } from '@/store/Auth/user'
import { usePermissionStore } from '@/store/permission'
import { ElMessage } from 'element-plus'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('../views/Auth/AuthView.vue')
  },
  {
    path: '/pending',
    name: 'PendingApproval',
    component: () => import('../views/System/PendingApproval.vue')
  },
  {
    path: '/',
    name: 'Dashboard',
    component: () => import('../views/Dashboard/Dashboard.vue'),
    meta: { requiresAuth: true },
    redirect: '/workbench',
    children: [
      {
        path: 'workbench',
        name: 'Workbench',
        component: () => import('../views/Workbench/WorkbenchView.vue'),
        meta: { title: '工作台', icon: 'Odometer' }
      },

      {
        path: 'project',
        name: 'ProjectMgt',
        component: () => import('../views/ProjectMgt/ProjectMgtView.vue'),
        meta: { title: '项目管理', icon: 'Folder' }
      },
      {
        path: 'requirement',
        name: 'RequirementMgt',
        component: () => import('../views/RequirementMgt/RequirementMgtView.vue'),
        meta: { title: '需求管理', icon: 'List', group: 'Requirement' }
      },
      {
        path: 'requirement/detail/:id',
        name: 'RequirementDetail',
        component: () => import('../views/RequirementMgt/RequirementMgtView.vue'),
        meta: { title: '需求详情', group: 'Requirement', activeMenu: '/requirement', hiddenTag: true }
      },
      {
        path: 'quality',
        name: 'QualityMgt',
        component: () => import('../components/ParentView.vue'),
        meta: { title: '质量管理', icon: 'CircleCheck' },
        redirect: '/quality/defect',
        children: [
          {
            path: 'defect',
            name: 'DefectMgt',
            component: () => import('../views/QualityMgt/QualityMgtView.vue'),
            meta: { title: '缺陷管理', icon: 'Warning', group: 'Defect' }
          },
          {
            path: 'defect/detail/:id',
            name: 'DefectDetail',
            component: () => import('../views/QualityMgt/QualityMgtView.vue'),
            meta: { title: '缺陷详情', group: 'Defect', activeMenu: '/quality/defect', hiddenTag: true }
          },
          {
            path: 'plan',
            name: 'TestPlan',
            component: () => import('../views/TestMgt/TestPlanView.vue'),
            meta: { title: '测试计划', icon: 'Tickets' }
          },
          {
            path: 'case',
            name: 'TestCase',
            component: () => import('../views/TestMgt/TestCaseView.vue'),
            meta: { title: '测试用例', icon: 'Document', group: 'TestCase' }
          },
          {
            path: 'case/detail/:id',
            name: 'TestCaseDetail',
            component: () => import('../views/TestMgt/TestCaseView.vue'),
            meta: { title: '测试用例详情', group: 'TestCase', activeMenu: '/quality/case', hiddenTag: true }
          },
          {
            path: 'release',
            name: 'ReleasePlanList',
            component: () => import('../views/QualityMgt/ReleasePlanListView.vue'),
            meta: { title: '发版计划', icon: 'Promotion', group: 'ReleasePlan' }
          },
          {
            path: 'release/detail/:id',
            name: 'ReleasePlanDetail',
            component: () => import('../views/QualityMgt/ReleasePlanListView.vue'),
            meta: { title: '发版计划详情', group: 'ReleasePlan', activeMenu: '/quality/release', hiddenTag: true }
          },
          {
            path: 'cost',
            name: 'CostMgtList',
            component: () => import('../views/QualityMgt/CostMgtListView.vue'),
            meta: { title: '成本管理', icon: 'DataLine', group: 'CostMgt' }
          }
        ]
      },

      {
        path: 'environment',
        name: 'Environment',
        component: () => import('../components/ParentView.vue'),
        meta: { title: '测试环境', icon: 'Connection' },
        redirect: '/environment/list',
        children: [
          {
            path: 'list',
            name: 'TestEnvironment',
            component: () => import('../views/TestEnvironment/TestEnvironmentView.vue'),
            meta: { title: '测试环境管理', icon: 'Operation' }
          }
        ]
      },
      {
        path: 'automation',
        name: 'AutomationPlatform',
        component: () => import('../components/ParentView.vue'),
        meta: { title: '自动化平台', icon: 'VideoPlay' },
        redirect: '/automation/web/dashboard',
        children: [
          {
            path: 'web',
            name: 'WebAutomation',
            component: () => import('../components/ParentView.vue'),
            meta: { title: 'WEB自动化', icon: 'Monitor' },
            redirect: '/automation/web/dashboard',
            children: [
              {
                path: 'dashboard',
                name: 'WebAutomationDashboard',
                component: () => import('../views/AutomationPlatform/WebAutomation/WebAutomationDashboard.vue'),
                meta: { title: '仪表盘', icon: 'Odometer' }
              },
              {
                path: 'product',
                name: 'ProductManagement',
                component: () => import('../views/AutomationPlatform/WebAutomation/ProductManagementView.vue'),
                meta: { title: '产品管理', icon: 'Box' }
              },
              {
                path: 'manage',
                name: 'AutomationManagement',
                component: () => import('../views/AutomationPlatform/WebAutomation/AutomationManagementView.vue'),
                meta: { title: '自动化管理', icon: 'Operation' }
              }
            ]
          },
          {
            path: 'interface',
            name: 'InterfaceAutomation',
            component: () => import('../components/ParentView.vue'),
            meta: { title: '接口自动化', icon: 'Connection' },
            redirect: '/automation/interface/project',
            children: [
              {
                path: 'project',
                name: 'InterfaceProjectManagement',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/ProjectManagementView.vue'),
                meta: { title: '项目管理', icon: 'Folder' }
              },
              {
                path: 'case',
                name: 'InterfaceCaseManagement',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/CaseManagementView.vue'),
                meta: { title: '用例管理', icon: 'Document' }
              },
              {
                path: 'test',
                name: 'InterfaceTestManagement',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/TestManagementView.vue'),
                meta: { title: '测试管理', icon: 'Aim' }
              },
              {
                path: 'api',
                name: 'InterfaceApiManagement',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/ApiManagementView.vue'),
                meta: { title: 'API接口管理', icon: 'Link' }
              },
              {
                path: 'report',
                name: 'InterfaceTestReport',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/TestReportView.vue'),
                meta: { title: '测试报告', icon: 'DataLine' }
              },
              {
                path: 'document',
                name: 'InterfaceDocumentManagement',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/DocumentManagementView.vue'),
                meta: { title: '文档管理', icon: 'Document' }
              },
              {
                path: 'method',
                name: 'InterfaceCommonMethods',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/CommonMethodsView.vue'),
                meta: { title: '公用方法', icon: 'EditPen' }
              },
              {
                path: 'assertion',
                name: 'InterfaceAssertionTemplates',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/AssertionTemplatesView.vue'),
                meta: { title: '断言模板', icon: 'Check' }
              },
              {
                path: 'config',
                name: 'InterfaceCommonConfig',
                component: () => import('../views/AutomationPlatform/InterfaceAutomation/CommonConfigView.vue'),
                meta: { title: '公共配置', icon: 'Setting' }
              }
            ]
          }
        ]
      },
      {
        path: 'ai-testcase',
        name: 'AITestCasePlatform',
        component: () => import('../components/ParentView.vue'),
        meta: { title: 'AI测试用例', icon: 'MagicStick' },
        redirect: '/ai-testcase/generate',
        children: [
          {
            path: 'generate',
            name: 'AITestCase',
            component: () => import('../views/AITestCase/AITestCaseView.vue'),
            meta: { title: 'AI用例生成', icon: 'MagicStick' }
          },
          {
            path: 'knowledge',
            name: 'AIKnowledge',
            component: () => import('../views/AITestCase/AIKnowledgeView.vue'),
            meta: { title: 'AI知识库', icon: 'Collection' }
          }
        ]
      },
      {
        path: 'system',
        name: 'System',
        component: () => import('../components/ParentView.vue'),
        meta: { title: '系统管理', icon: 'Setting' },
        redirect: '/system/user',
        children: [
          {
            path: 'user',
            name: 'UserManagement',
            component: () => import('../views/System/UserView.vue'),
            meta: { title: '用户管理', icon: 'User' }
          },
          {
            path: 'role',
            name: 'RoleManagement',
            component: () => import('../views/System/RoleView.vue'),
            meta: { title: '角色管理', icon: 'Avatar' }
          },
          {
            path: 'menu',
            name: 'MenuManagement',
            component: () => import('../views/System/MenuView.vue'),
            meta: { title: '菜单管理', icon: 'Menu' }
          },
          {
            path: 'dept',
            name: 'DeptManagement',
            component: () => import('../views/System/DeptView.vue'),
            meta: { title: '部门管理', icon: 'OfficeBuilding' }
          },
          {
            path: 'post',
            name: 'PostManagement',
            component: () => import('../views/System/PostView.vue'),
            meta: { title: '岗位管理', icon: 'Postcard' }
          },
          {
            path: 'notice',
            name: 'NoticeManagement',
            component: () => import('../views/System/NoticeView.vue'),
            meta: { title: '通知公告', icon: 'Bell' }
          },
          {
            path: 'automation-assistant',
            name: 'AutomationAssistant',
            component: () => import('../views/System/AutomationAssistant.vue'),
            meta: { title: '自动化助手', icon: 'Cpu' }
          },
          {
            path: 'workflow',
            name: 'WorkflowManagement',
            component: () => import('../views/WorkflowMgt/WorkflowListView.vue'),
            meta: { title: '工作流管理', icon: 'Share', group: 'Workflow' }
          },
          {
            path: 'workflow/editor/:id?',
            name: 'WorkflowEditor',
            component: () => import('../views/WorkflowMgt/WorkflowEditorView.vue'),
            meta: { title: '工作流编辑器', group: 'Workflow', activeMenu: '/system/workflow', hiddenTag: true }
          },
          {
            path: 'workflow/templates',
            name: 'WorkflowTemplates',
            component: () => import('../views/WorkflowMgt/WorkflowTemplateView.vue'),
            meta: { title: '工作流模板库', icon: 'CopyDocument', group: 'Workflow', activeMenu: '/system/workflow' }
          }
        ]
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach(async (to, from, next) => {
  const token = localStorage.getItem('token')
  const userStore = useUserStore()
  const permissionStore = usePermissionStore()

  if (to.path === '/pending') {
      if (!token) {
          next('/login')
      } else {
          next()
      }
      return
  }

  if (to.meta.requiresAuth && !token) {
    next('/login')
  } else if (token && to.path === '/login') {
    next('/')
  } else {
    // 如果没有token（比如访问 /login 且未登录），直接放行
    if (!token) {
        next()
        return
    }

    // 如果有token但没有用户信息，尝试获取用户信息
    if (token && (!userStore.roles || userStore.roles.length === 0)) {
        try {
            await userStore.getInfo()
            if (userStore.userInfo && userStore.userInfo.status === 2) {
                next('/pending')
                return
            }
            // 获取用户信息后，生成路由权限
            await permissionStore.generateRoutes()
        } catch (error) {
            // 获取用户信息失败（可能是token过期），清除token并跳转登录页
            await userStore.logout()
            next('/login')
            return
        }
    } else {
        if (userStore.userInfo && userStore.userInfo.status === 2) {
             next('/pending')
             return
        }
        // 如果已登录但未生成路由权限（例如刷新页面），重新生成
        if (permissionStore.allowedPaths.length === 0) {
            await permissionStore.generateRoutes()
        }
    }

    // 权限校验逻辑
    const targetPath = to.path
    
    // 根路径直接通过（通常重定向到默认页，由默认页再做权限校验）
    if (targetPath === '/') {
        next()
        return
    }

    // 辅助函数：检查是否有权限
    const hasPermission = (path) => {
        // 1. 直接匹配 allowedPaths
        if (permissionStore.allowedPaths.includes(path)) return true
        
        // 2. 检查 meta.activeMenu (用于详情页映射到列表页权限)
        if (to.meta.activeMenu && permissionStore.allowedPaths.includes(to.meta.activeMenu)) return true
        
        // 3. 检查是否为 allowedPath 的子路径 (例如 /requirement/detail/123 属于 /requirement)
        // 排除 '/' 作为前缀匹配，避免误判
        return permissionStore.allowedPaths.some(allowed => {
            if (allowed === '/' || allowed === '') return false
            return path.startsWith(allowed + '/')
        })
    }
    
    if (hasPermission(targetPath)) {
        next()
    } else {
        ElMessage.error('暂无页面权限')
        // 如果是首次加载（没有来源页），重定向到第一个可用页面或登录页，避免白屏
        if (!from.name) {
             const firstAllowed = permissionStore.allowedPaths.find(p => p !== '/' && !p.includes(':'))
             if (firstAllowed) {
                 next(firstAllowed)
             } else {
                 // 避免死循环：如果已登录但没有任何可用页面，强制清除状态并回退到登录页
                 if (token) {
                     await userStore.logout()
                 }
                 next('/login')
             }
        } else {
             // 阻止跳转，停留在当前页
             next(false)
        }
    }
  }
})

export default router
