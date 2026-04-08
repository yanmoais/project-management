# 项目管理平台 (Project Management Platform)

> 一站式研发项目管理平台，覆盖需求、缺陷、测试、自动化全链路管理。

---

## 目录

- [项目概览](#项目概览)
- [技术栈](#技术栈)
- [系统架构](#系统架构)
- [快速启动](#快速启动)
- [目录结构](#目录结构)
- [数据库设计](#数据库设计)
- [模块完整链路](#模块完整链路)
  - [01. 认证与权限模块](#01-认证与权限模块)
  - [02. 工作台模块](#02-工作台模块)
  - [03. 项目管理模块](#03-项目管理模块)
  - [04. 需求管理模块](#04-需求管理模块)
  - [05. 质量管理模块（缺陷）](#05-质量管理模块缺陷)
  - [06. 测试管理模块](#06-测试管理模块)
  - [07. 测试环境模块](#07-测试环境模块)
  - [08. WEB自动化平台](#08-web自动化平台)
  - [09. 接口自动化平台](#09-接口自动化平台)
  - [10. 报告模块](#10-报告模块)
  - [11. 系统管理模块](#11-系统管理模块)
  - [12. 自动化规则引擎](#12-自动化规则引擎)
- [API 路由总览](#api-路由总览)
- [前端路由总览](#前端路由总览)
- [权限体系说明](#权限体系说明)
- [中间件与基础设施](#中间件与基础设施)

---

## 项目概览

本平台是一套面向研发团队的项目管理工具，提供从**项目立项 → 需求拆解 → 缺陷追踪 → 测试管理 → 自动化测试** 的全链路研发管理能力。

**核心能力：**

| 能力域 | 说明 |
|---|---|
| 项目空间 | 多空间隔离，支持个人与部门维度权限 |
| 需求管理 | 需求树（父需求/子需求）、任务分解、状态流转 |
| 缺陷管理 | 全生命周期缺陷追踪，关联需求与测试用例 |
| 测试管理 | 测试计划 + 测试用例，关联需求与缺陷 |
| WEB自动化 | 基于 Selenium/Appium 的 UI 自动化执行与监控 |
| 接口自动化 | 接口定义、用例编排、断言模板、测试报告 |
| 自动化规则引擎 | 事件触发 + 定时扫描，实现状态自动流转与消息推送 |
| 系统管理 | RBAC 权限体系，用户/角色/菜单/部门/岗位/字典 |

---

## 技术栈

### 后端

| 组件 | 版本/说明 |
|---|---|
| Python | 3.12+ |
| FastAPI | 异步 Web 框架，入口 `backend_fastapi/main.py` |
| SQLAlchemy | 2.x 异步 ORM，使用 `aiomysql` 驱动 |
| MySQL | 主数据库 `project_management_platform`；自动化库 `automation` |
| Redis | 权限缓存（DB0）+ Celery Broker（DB1）+ Celery Result（DB2） |
| Celery | 异步任务队列，Beat 定时扫描自动化规则 |
| PyMySQL | Celery 同步任务使用 |
| JWT (python-jose) | 用户认证，Bearer Token |
| Pydantic Settings | 统一读取 `.env` 配置 |

### 前端

| 组件 | 版本/说明 |
|---|---|
| Vue 3 | 核心框架，Composition API |
| Vite 6 | 构建工具 |
| Element Plus | UI 组件库（强制使用，禁止原生标签） |
| Vue Router 4 | 路由管理，`src/router/index.js` |
| Pinia | 状态管理 |
| Axios | HTTP 请求，统一封装在 `src/api/` |
| ECharts 6 | 图表可视化 |
| Monaco Editor | 代码编辑器（接口自动化用例） |
| Quill 2 | 富文本编辑器 |

---

## 系统架构

```
┌─────────────────────────────────────────────────────┐
│                     浏览器客户端                      │
│          Vue3 + Element Plus + Pinia                 │
│   src/views/ → src/api/ → Axios → HTTP/HTTPS        │
└────────────────────────┬────────────────────────────┘
                         │ REST API (JSON)
                         ▼
┌─────────────────────────────────────────────────────┐
│               FastAPI 应用服务器 (port: 5000)         │
│  ┌─────────────────────────────────────────────┐    │
│  │  中间件层：CORS / JWT鉴权 / 静态文件         │    │
│  └──────────────────┬──────────────────────────┘    │
│  ┌──────────────────▼──────────────────────────┐    │
│  │  路由层 (routes/)                            │    │
│  │  Auth / ProjectMgt / RequirementMgt /        │    │
│  │  QualityMgt / TestMgt / TestEnvironment /    │    │
│  │  AutomationPlatform / Report / SystemManager │    │
│  └──────────────────┬──────────────────────────┘    │
│  ┌──────────────────▼──────────────────────────┐    │
│  │  服务层 (services/)                          │    │
│  │  AutomationService / ProjectDashboardService │    │
│  └──────────────────┬──────────────────────────┘    │
│  ┌──────────────────▼──────────────────────────┐    │
│  │  模型层 (models/)                            │    │
│  │  SQLAlchemy ORM 异步读写                     │    │
│  └──────────────────┬──────────────────────────┘    │
└───────────────────┬─┴─────────────────┬─────────────┘
                    │                   │
         ┌──────────▼──┐         ┌──────▼──────┐
         │   MySQL      │         │    Redis     │
         │ 主库 + 自动  │         │  权限缓存+  │
         │ 化库         │         │  Celery队列 │
         └─────────────┘         └──────┬──────┘
                                        │
                               ┌────────▼────────┐
                               │  Celery Worker   │
                               │  Celery Beat     │
                               │  (定时任务扫描)  │
                               └─────────────────┘
```

---

## 快速启动

### 环境依赖

- Python 3.12+
- Node.js 18+
- MySQL 8.0+
- Redis 6+

### 后端启动

```powershell
# 1. 安装 Python 依赖
pip install -r requirements.txt

# 2. 初始化数据库（执行 SQL 文件）
# mysql -u root -p < create.sql
# mysql -u root -p < workflow.sql

# 3. 启动 FastAPI 服务
python -m uvicorn backend_fastapi.main:app --host 127.0.0.1 --port 5000 --reload

# 4. 启动 Celery Worker（新终端）
celery -A backend_fastapi.core.celery_app.celery_app worker --loglevel=info -P solo

# 5. 启动 Celery Beat（定时任务，新终端）
celery -A backend_fastapi.core.celery_app.celery_app beat --loglevel=info
```

### 前端启动

```powershell
# 安装依赖
npm install

# 开发模式
npm run dev

# 生产构建
npm run build
```

### 一键启动（Windows）

```powershell
# 使用预置脚本
.\start_all.bat
```

### 配置说明

后端配置通过 `backend_fastapi/core/config.py` 读取，支持 `.env` 文件覆盖：

```ini
# .env 示例
SQLALCHEMY_DATABASE_URI=mysql+aiomysql://root:123456@127.0.0.1/project_management_platform
REDIS_URL=redis://127.0.0.1:6379/0
SECRET_KEY=your_secret_key_here
```

前端 API 基础地址配置在 `src/settings.js`。

---

## 目录结构

```
project-management-platform/
├── backend_fastapi/              # 后端服务
│   ├── main.py                   # FastAPI 应用入口，注册所有路由
│   ├── core/
│   │   ├── config.py             # Pydantic Settings 全局配置
│   │   ├── deps.py               # 依赖注入（get_db、get_current_user 等）
│   │   ├── security.py           # JWT 生成/验证、密码加密
│   │   ├── redis_client.py       # Redis 异步客户端，权限缓存管理
│   │   ├── celery_app.py         # Celery 实例配置 + Beat 定时任务
│   │   ├── constants.py          # 全局常量（状态映射、阈值等）
│   │   └── utils.py              # 通用工具函数
│   ├── db/
│   │   └── session.py            # 异步/同步 SQLAlchemy 引擎与 Session 工厂
│   ├── models/                   # ORM 数据模型
│   │   ├── pm_models.py          # 项目、需求、缺陷、任务、模块、空间等
│   │   ├── sys_models.py         # 用户、角色、菜单、部门、岗位、通知、环境等
│   │   ├── test_mgt_models.py    # 测试计划、测试用例、模块
│   │   ├── automation_models.py  # WEB自动化产品、案例、执行记录等
│   │   ├── interface_automation_models.py  # 接口自动化项目、用例、报告等
│   │   ├── sys_automation_models.py        # 自动化规则、执行日志
│   │   └── sys_dict_models.py    # 数据字典
│   ├── routes/                   # 路由层（控制器）
│   │   ├── Auth/                 # 登录、注册、获取用户信息
│   │   ├── Workbench/            # 工作台数据
│   │   ├── ProjectMgt/           # 项目管理、项目空间
│   │   ├── RequirementMgt/       # 需求管理
│   │   ├── QualityMgt/           # 缺陷管理
│   │   ├── TestMgt/              # 测试计划、测试用例
│   │   ├── TestEnvironment/      # 测试环境
│   │   ├── Report/               # 自动化报告
│   │   ├── AutomationPlatform/
│   │   │   ├── WebAutomation/    # WEB自动化（产品/管理/仪表盘）
│   │   │   └── InterfaceAutomation/  # 接口自动化（9个子路由）
│   │   └── SystemManager/        # 系统管理（10个子路由）
│   ├── services/                 # 业务服务层
│   │   ├── automation_service.py # 自动化规则引擎核心服务
│   │   └── project_dashboard_service.py  # 项目概览数据聚合
│   ├── tasks/
│   │   └── automation_tasks.py   # Celery 异步任务（规则扫描、执行）
│   └── utils/                    # 工具类（日志、空间权限计算等）
│
├── src/                          # 前端源码
│   ├── main.js                   # Vue 应用入口
│   ├── settings.js               # 前端全局配置（API 地址等）
│   ├── App.vue                   # 根组件
│   ├── router/
│   │   └── index.js              # Vue Router 路由配置 + 导航守卫
│   ├── store/                    # Pinia 状态管理
│   │   ├── Auth/user.js          # 用户信息、登录状态
│   │   └── permission.js         # 路由权限管理
│   ├── api/                      # Axios API 封装（按模块分目录）
│   │   ├── Auth/
│   │   ├── ProjectMgt/
│   │   ├── RequirementMgt/
│   │   ├── QualityMgt/
│   │   ├── TestMgt/
│   │   ├── TestEnvironment/
│   │   ├── AutomationPlatform/
│   │   ├── Report/
│   │   ├── SystemManager/
│   │   ├── Workbench/
│   │   └── Dashboard/
│   ├── views/                    # 页面视图组件（按模块分目录）
│   │   ├── Auth/                 # 登录页
│   │   ├── Dashboard/            # 主布局框架
│   │   ├── Workbench/            # 工作台
│   │   ├── ProjectMgt/           # 项目管理
│   │   ├── RequirementMgt/       # 需求管理
│   │   ├── QualityMgt/           # 质量管理
│   │   ├── TestMgt/              # 测试管理
│   │   ├── TestEnvironment/      # 测试环境
│   │   ├── AutomationPlatform/   # 自动化平台
│   │   │   ├── WebAutomation/
│   │   │   └── InterfaceAutomation/
│   │   └── System/               # 系统管理
│   └── components/               # 公共组件
│
├── create.sql                    # 主库 DDL 初始化脚本
├── workflow.sql                  # 工作流相关 DDL
├── start_all.bat                 # Windows 一键启动脚本
├── requirements.txt              # Python 依赖清单
└── package.json                  # Node.js 依赖清单
```

---

## 数据库设计

### 主库：`project_management_platform`

| 数据表 | 模型类 | 说明 |
|---|---|---|
| `pm_project` | `PMProject` | 项目基本信息 |
| `project_space` | `PMProjectSpace` | 项目空间（多项目隔离容器） |
| `project_space_member` | `PMProjectSpaceMember` | 空间成员（个人授权） |
| `project_space_dept` | `PMProjectSpaceDept` | 空间部门授权 |
| `pm_module` | `PMModule` | 项目模块 |
| `pm_requirement` | `PMRequirement` | 父需求（含树形父子关系） |
| `pm_sub_requirement` | `PMSubRequirement` | 子需求 |
| `pm_requirement_follow` | `PMRequirementFollow` | 需求关注记录 |
| `pm_sub_requirement_follow` | `PMSubRequirementFollow` | 子需求关注记录 |
| `pm_task` | `PMTask` | 需求子任务 |
| `pm_defect` | `PMDefect` | 缺陷记录 |
| `test_plan` | `TestPlan` | 测试计划 |
| `test_case` | `TestCase` | 测试用例 |
| `pm_test_case_module` | `PMTestCaseModule` | 测试用例模块 |
| `test_environment` | `TestEnvironment` | 测试环境配置 |
| `test_environment_log` | `TestEnvironmentLog` | 环境变更日志 |
| `sys_user` | `SysUser` | 系统用户 |
| `sys_role` | `SysRole` | 角色信息 |
| `sys_menu` | `SysMenu` | 菜单权限 |
| `sys_dept` | `SysDept` | 部门信息 |
| `sys_post` | `SysPost` | 岗位信息 |
| `sys_user_role` | `SysUserRole` | 用户角色关联 |
| `sys_role_menu` | `SysRoleMenu` | 角色菜单关联 |
| `sys_user_dept` | `SysUserDept` | 用户部门关联 |
| `sys_user_post` | `SysUserPost` | 用户岗位关联 |
| `sys_notice` | `SysNotice` | 通知公告 |
| `sys_notification` | `SysNotification` | 站内消息通知 |
| `sys_user_follow` | `SysUserFollow` | 用户关注（需求/任务/缺陷） |
| `sys_automation_rule` | `SysAutomationRule` | 自动化规则定义 |
| `sys_automation_log` | `SysAutomationLog` | 自动化规则执行日志 |
| `app_user_log` | `AppUserLog` | 用户登录日志 |

### 自动化库：`automation`

| 数据表 | 模型类 | 说明 |
|---|---|---|
| `projects` | `Project` | WEB自动化产品信息 |
| `automation_projects` | `AutomationProject` | 自动化测试案例（流程） |
| `automation_executions` | `AutomationExecution` | 执行记录 |
| `interface_projects` | `InterfaceProject` | 接口自动化项目 |
| `interface_cases` | `InterfaceCase` | 接口用例 |
| `interface_test_plans` | `InterfaceTestPlan` | 接口测试计划 |
| `interface_definitions` | `InterfaceDefinition` | 接口定义（URL/方法） |
| `interface_reports` | `InterfaceReport` | 接口测试报告 |

---

## 模块完整链路

### 01. 认证与权限模块

**功能描述：** 负责用户登录、注册、Token 刷新及权限信息下发。

#### 完整链路

```
前端登录页 (src/views/Auth/AuthView.vue)
    ↓ 提交表单 (用户名/邮箱 + 密码)
src/api/Auth/ → POST /api/login
    ↓
后端路由 backend_fastapi/routes/Auth/Auth_Router.py
    ↓ 查询 sys_user 表（用户名或邮箱匹配）
    ↓ verify_password 校验哈希密码
    ↓ create_access_token 生成 JWT (payload: user_id, sub)
    ↓ 更新 login_ip、login_date，写 app_user_log 日志
    ↓ 返回 token + 用户基础信息
前端 store/Auth/user.js 存储 token 到 localStorage
    ↓
router/index.js 导航守卫 beforeEach
    ↓ 检测 token 有效性
    ↓ 调用 GET /api/user/info 获取用户完整信息（角色、权限）
    ↓ permissionStore.generateRoutes() 计算可访问路由集合
    ↓ 权限校验通过后，进入目标页面
```

**关键接口：**

| 接口 | 方法 | 说明 |
|---|---|---|
| `/api/login` | POST | 登录，返回 JWT Token |
| `/api/register` | POST | 注册新用户（状态默认待审核） |
| `/api/user/info` | GET | 获取当前用户信息+权限集合 |
| `/api/user/logout` | POST | 登出，清除 Redis 权限缓存 |

**权限缓存机制：**

- 用户登录后，权限标识 (`menu_key`) 写入 `Redis Key: user:permissions:{user_id}`，TTL 3600秒。
- 角色/菜单变更后，调用 `clear_user_permissions_cache` 使缓存失效。
- 超级管理员（`role_key='admin'`）直接返回 `{"*:*:*"}` 万能权限。

---

### 02. 工作台模块

**功能描述：** 登录后的首页，聚合展示待办事项、动态、关注内容及统计数据。

#### 完整链路

```
前端 (src/views/Workbench/WorkbenchView.vue)
    ↓ 页面挂载后调用多个接口
src/api/Workbench/ → GET /api/workbench/
    ↓
backend_fastapi/routes/Workbench/Workbench_Router.py
    ↓ get_current_user 获取当前用户
    ↓ calc_accessible_project_ids() 计算空间权限过滤列表
    ↓ 并发聚合以下数据：
       · 待办 (todos)：分配给我的未完成需求/任务/缺陷
       · 动态 (activities)：近期自动化执行记录 + 需求/缺陷变更
       · 关注 (followed)：我关注的需求/任务/缺陷实时状态
       · 统计 (stats)：自动化项目总数、执行总次数
    ↓ 返回聚合数据
前端渲染工作台卡片、图表、列表
```

**项目空间权限过滤：**
- 超级管理员：返回 `None`，查询不过滤，全量可见。
- 普通用户：通过 `sys_user_dept` 找到用户所属部门，联查 `project_space_dept` 获得可访问空间，再查 `pm_project.space_id`，只返回授权空间内的项目数据。

---

### 03. 项目管理模块

**功能描述：** 管理项目基本信息、项目空间、成员权限、仪表盘概览。

#### 完整链路

```
前端 (src/views/ProjectMgt/ProjectMgtView.vue)
    ↓
src/api/ProjectMgt/ → GET/POST/PUT/DELETE /api/project/**
    ↓
backend_fastapi/routes/ProjectMgt/Project_Router.py
    ↓ 读写 pm_project 表（增删改查）
    ↓ 关联查询 sys_user（负责人信息）
    ↓ 计算项目进度、风险等级
    ↓
backend_fastapi/routes/ProjectMgt/space_router.py
    ↓ 管理 project_space（空间CRUD）
    ↓ 管理 project_space_member（成员增删）
    ↓ 管理 project_space_dept（部门权限授权）
    ↓
services/project_dashboard_service.py（项目仪表盘聚合）
    ↓ 统计需求完成率、缺陷分布、质量趋势（日粒度折线图）
    ↓ 计算风险分布（正常/轻度延期/严重延期/资源告急）
    ↓ 使用 ProjectDashboardService 异步查询并组装返回
```

**核心数据模型关系：**

```
project_space  1──N  pm_project  1──N  pm_requirement
                                  1──N  pm_defect
                                  1──N  test_plan
                                  1──N  test_case
```

---

### 04. 需求管理模块

**功能描述：** 管理需求树（父需求 → 子需求 → 子任务），支持状态流转和关注订阅。

#### 完整链路

```
前端 (src/views/RequirementMgt/RequirementMgtView.vue)
    ↓ 树形列表 / 详情抽屉
src/api/RequirementMgt/ → /api/requirement/**
    ↓
backend_fastapi/routes/RequirementMgt/Requirement_Router.py
    ↓
    ├── 父需求 CRUD → pm_requirement 表
    │       ├── 新建：生成 req_code（递增编号）
    │       ├── 更新状态：触发 AutomationService.trigger_event('requirement:update')
    │       │           → 检查 automation_rule，推送 sys_notification
    │       └── 分配负责人：触发 AutomationService.trigger_event('requirement:assign')
    │
    ├── 子需求 CRUD → pm_sub_requirement 表
    │       └── 状态变更：触发 automation_rule 子项完成检查
    │
    ├── 子任务 CRUD → pm_task 表
    │       └── 完成任务：触发自动化规则检查父需求是否可自动完成
    │
    └── 关注管理 → pm_requirement_follow / pm_sub_requirement_follow
```

**需求状态流转图：**

```
草稿(draft) → 待评审(pending) → 评审中(reviewing) → 技术评审(tech_review)
    → 规划中(planning) → 开发中(developing) → 测试中(testing)
    → 验收中(accepting) → 已完成(completed) / 已上线(online)
    → 已关闭(closed) / 已挂起(suspended) / 已取消(cancelled)
```

---

### 05. 质量管理模块（缺陷）

**功能描述：** 全生命周期缺陷追踪，支持关联需求、测试用例，附件上传及评论。

#### 完整链路

```
前端 (src/views/QualityMgt/QualityMgtView.vue)
    ↓ 列表筛选（项目/严重等级/状态/负责人/时间范围）
    ↓ 点击行 → 打开 DefectDrawer.vue 详情抽屉
src/api/QualityMgt/ → /api/quality/defect/**
    ↓
backend_fastapi/routes/QualityMgt/Defect_Router.py
    ↓
    ├── 缺陷列表（分页+多条件筛选）→ pm_defect 表
    ├── 创建缺陷
    │       ├── 生成 defect_code（项目前缀 + 递增序号）
    │       ├── 写入 pm_defect
    │       └── 触发 AutomationService.trigger_event('defect:create')
    │              → 推送站内通知给相关人员
    ├── 更新缺陷
    │       ├── 状态变更 → 触发 'defect:update' 事件
    │       └── 重新分配 → 触发 'defect:assign' 事件
    ├── 附件管理 → sys_file 表 + 静态文件存储
    └── 评论管理 → pm_defect.comments（JSON字段存储）
backend_fastapi/routes/QualityMgt/Quality_Router.py
    └── 质量概览统计（缺陷状态分布、严重等级分布、趋势图）
```

**缺陷状态流转：**

```
新建(New) → 处理中(In_Progress) → 已解决(Resolved)
         ↘ 已拒绝(Rejected)
Resolved → 已验证(Verified) → 已关闭(Closed)
         ↘ 重新打开(Reopened) → In_Progress
```

---

### 06. 测试管理模块

**功能描述：** 管理测试计划与测试用例，支持关联需求、绑定缺陷。

#### 完整链路

```
前端 (src/views/TestMgt/TestPlanView.vue / TestCaseView.vue)
    ↓
src/api/TestMgt/ → /api/test/plan/** 和 /api/test/case/**
    ↓
backend_fastapi/routes/TestMgt/TestPlan_Router.py
    ↓ CRUD 操作 → test_plan 表
    ↓ 关联查询 pm_project（所属项目）、sys_user（负责人）

backend_fastapi/routes/TestMgt/TestCase_Router.py
    ↓ CRUD 操作 → test_case 表
    ↓ 关联模块 pm_test_case_module（树形模块管理）
    ↓ 关联需求 pm_requirement（req_id 外键）
    ↓ 关联计划 test_plan（plan_id 外键）
    ↓ 用例执行状态：未执行/通过/阻塞/失败/遗留
    ↓ 评论列表 → test_case.comments（JSON字段）
```

**数据关联关系：**

```
test_plan ──── pm_project（项目维度管理）
              └── sys_user（负责人）

test_case ──── pm_test_case_module（模块归属）
           ──── pm_requirement（关联需求）
           ──── test_plan（所属计划）
           ──── pm_defect（通过 case_id 反向关联）
```

---

### 07. 测试环境模块

**功能描述：** 集中管理各类测试环境（SIT/UAT/PERF）的配置信息。

#### 完整链路

```
前端 (src/views/TestEnvironment/TestEnvironmentView.vue)
    ↓ 按环境类型分类展示（SIT/UAT/PERF/其他）
src/api/TestEnvironment/ → /api/environment/**
    ↓
backend_fastapi/routes/TestEnvironment/TestEnvironment_Router.py
    ↓
    ├── 环境统计 → 统计各类型数量
    ├── 环境列表 → test_environment 表（支持按项目名称/类型/状态筛选）
    ├── 创建/更新/删除 → test_environment 表
    └── 操作日志 → test_environment_log 表（记录每次变更详情）
```

**环境字段说明：**
- `env_type`：SIT（系统集成测试）/ UAT（用户验收测试）/ PERF（性能测试）
- `db_type`：MySQL / PostgreSQL / Oracle 等
- `status`：Active（运行中）/ Inactive（已停用）/ Maintenance（维护中）

---

### 08. WEB自动化平台

**功能描述：** 管理基于 Selenium/Appium 的 UI 自动化测试产品与执行案例。

#### 完整链路

```
前端
├── WebAutomationDashboard.vue → 执行仪表盘（成功率、趋势图）
├── ProductManagementView.vue  → 产品管理
└── AutomationManagementView.vue → 自动化案例管理与执行

src/api/AutomationPlatform/ → /api/automation/web/**
                              /api/automation/product/**
                              /api/automation/management/**
    ↓
backend_fastapi/routes/AutomationPlatform/WebAutomation/
    ├── WebAutomationDashboard_Router.py → 聚合执行统计数据
    │       ↓ 查询 automation 库 AutomationExecution 表
    │       ↓ 计算成功率、执行趋势、失败原因分布
    │
    ├── ProductManagement_Router.py → 产品 CRUD
    │       ↓ 读写 automation 库 projects 表
    │
    └── AutomationManagement_Router.py → 自动化案例管理
            ↓ 读写 automation 库 automation_projects 表
            ↓ 触发执行：创建 AutomationExecution 记录
            ↓ 调用 Celery 任务异步执行自动化脚本
            ↓ 执行结果实时回写 AutomationExecution.status
            ↓ 截图日志存储在 IMG_LOGS/ 目录
```

**自动化执行流程：**

```
触发执行请求
    ↓
Celery Task（backend_fastapi/tasks/automation_tasks.py）
    ↓ subprocess 调用自动化脚本
    ↓ 日志通过 LogManeger 实时写入
    ↓ 步骤截图保存到 IMG_LOGS/
    ↓ 更新 AutomationExecution 状态（running → success/failed）
```

---

### 09. 接口自动化平台

**功能描述：** 支持接口定义、用例编排（含前后置脚本）、批量执行与报告查看。

#### 完整链路

```
前端 (src/views/AutomationPlatform/InterfaceAutomation/)
    ↓
src/api/AutomationPlatform/ → /api/automation/interface/**
    ↓
backend_fastapi/routes/AutomationPlatform/InterfaceAutomation/
    ├── ProjectManagement_Router → interface_projects（接口项目CRUD）
    ├── ApiManagement_Router     → interface_definitions（接口定义：URL/方法/参数）
    ├── CaseManagement_Router    → interface_cases（用例管理，含 request_data JSON）
    ├── TestManagement_Router    → interface_test_plans（测试计划，关联用例批量执行）
    ├── TestReport_Router        → interface_reports（执行报告查看，含通过率/耗时）
    ├── DocumentManagement_Router → 接口文档管理（Markdown/Word预览）
    ├── CommonMethods_Router     → 公用方法库（封装可复用的前后置脚本）
    ├── AssertionTemplates_Router → 断言模板（JSON Path/正则/状态码断言）
    └── CommonConfig_Router      → 公共配置（全局请求头/环境变量/基础URL）
```

**用例执行数据流：**

```
选择测试计划 → 关联用例集合
    ↓
按顺序执行各接口用例：
    读取 CommonConfig（基础URL + 全局Header）
    → 代入用例 request_data（动态变量替换）
    → 执行 HTTP 请求
    → 对比 AssertionTemplate 断言规则
    → 写入执行结果到 interface_reports
    ↓
生成测试报告（通过率/失败用例/耗时分布）
```

---

### 10. 报告模块

**功能描述：** 生成并展示 WEB 自动化测试的 HTML 报告，含执行日志与截图。

#### 完整链路

```
前端（通常从工作台/自动化仪表盘跳转）
    ↓
src/api/Report/ → /api/report/**
    ↓
backend_fastapi/routes/Report/Report_Router.py
    ↓ 读取 automation 库 AutomationExecution 执行记录
    ↓ 读取 IMG_LOGS/ 目录截图（Base64 内嵌 HTML）
    ↓ 解析执行日志文件（高亮 INFO/WARNING/ERROR 级别）
    ↓ 生成 HTML 格式报告（支持直接在浏览器展示）
    ↓ 可按产品包名+日期范围筛选
```

---

### 11. 系统管理模块

**功能描述：** 提供完整的 RBAC 权限体系，以及字典、通知、文件等基础功能。

#### 完整链路

```
前端 (src/views/System/)
    ↓
src/api/SystemManager/ → /api/system/**
    ↓
backend_fastapi/routes/SystemManager/

├── User_Router（/api/system/user）
│       ↓ sys_user 增删改查
│       ↓ 分配角色（sys_user_role）、部门（sys_user_dept）、岗位（sys_user_post）
│       ↓ 重置密码（bcrypt 重新加密）
│
├── Role_Router（/api/system/role）
│       ↓ sys_role 增删改查
│       ↓ 绑定菜单权限（sys_role_menu）
│       ↓ 角色变更后清除 Redis 权限缓存（全量刷新）
│
├── Menu_Router（/api/system/menu）
│       ↓ sys_menu 增删改查（树形结构：目录M/菜单C/按钮F）
│       ↓ menu_key 作为权限标识传递给前端
│
├── Dept_Router（/api/system/dept）
│       ↓ sys_dept 树形增删改查
│
├── Post_Router（/api/system/post）
│       ↓ sys_post 增删改查
│
├── Notice_Router（/api/system/notice）
│       ↓ sys_notice 公告管理（富文本内容）
│
├── Notification_Router（/api/system/notification）
│       ↓ sys_notification 站内消息（自动化规则触发后写入）
│       ↓ 标记已读、批量清除
│
├── Dict_Router（/api/system/dict）
│       ↓ sys_dict 数据字典（供各模块枚举值使用）
│
├── Automation_Router（/api/system/automation）
│       ↓ sys_automation_rule 规则 CRUD
│       ↓ 规则初始化（应用启动时执行 AutomationService.initialize_default_rules）
│       ↓ 查看 sys_automation_log 执行历史
│
└── File_Router（/api/system/file）
        ↓ 通用文件上传（存储到 static/ 目录）
        ↓ 返回可访问的静态文件 URL
```

---

### 12. 自动化规则引擎

**功能描述：** 事件驱动 + 定时扫描的双模式自动化规则引擎，实现状态自动流转与消息推送。

#### 完整链路

```
规则定义（sys_automation_rule 表）
├── rule_type='event'：事件触发型
│       trigger_event  ← 触发事件（如 defect:create、requirement:update）
│       conditions     ← 触发条件（JSON，如 status_changed、assignee_changed）
│       actions        ← 执行动作（推送通知、更新状态）
│
└── rule_type='schedule'：定时扫描型
        cron_expression ← Cron 表达式
        query_config    ← 扫描配置（如 check_all_children_completed）
```

**事件触发链路：**

```
业务操作（如缺陷状态变更）
    ↓
路由层调用 AutomationService.trigger_event(event_type, target, db)
    ↓ 查询所有匹配 trigger_event 且 is_active=True 的规则
    ↓ 逐条判断 conditions 是否满足
    ↓ 执行 actions（推送 sys_notification、更新状态字段）
    ↓ 写入 sys_automation_log 执行记录
```

**定时扫描链路：**

```
Celery Beat（每 60 秒）
    ↓ 触发 scan_automation_rules Task
    ↓ 查询所有 rule_type='schedule' 且 is_active=True 的规则
    ↓ 根据 query_config.condition 执行对应检查逻辑
       · check_all_children_completed：
           扫描所有未完成父需求
           → 检查子需求 + 子任务是否全部完成/已上线
           → 若全部完成，自动将父需求状态流转为 completed
           → 触发 notification 推送给关注人
    ↓ 写入 sys_automation_log
```

**支持的触发事件：**

| 事件标识 | 说明 |
|---|---|
| `requirement:child:update` | 自动更新需求状态（子项联动） |
| `requirement:update` | 需求状态变更通知 |
| `requirement:assign` | 需求分配通知 |
| `requirement:comment` | 需求评论通知 |
| `task:assign` | 任务分配通知 |
| `task:update` | 任务信息更新通知 |
| `defect:create` | 新建缺陷通知 |
| `defect:update` | 缺陷状态变更通知 |
| `defect:assign` | 缺陷分配通知 |
| `defect:comment` | 缺陷评论通知 |
| `test_case:comment` | 测试用例评论通知 |
| `project:comment` | 项目评论通知 |

---

## API 路由总览

| 路由前缀 | 模块 | 说明 |
|---|---|---|
| `/api` | 认证 | 登录、注册、用户信息 |
| `/api/workbench` | 工作台 | 汇总数据、待办、动态、关注 |
| `/api/project` | 项目管理 | 项目 CRUD、仪表盘 |
| `/api` (space) | 项目空间 | 空间 CRUD、成员管理、部门授权 |
| `/api/requirement` | 需求管理 | 需求/子需求/任务 CRUD、关注 |
| `/api/quality` | 质量概览 | 缺陷统计、趋势 |
| `/api/quality/defect` | 缺陷管理 | 缺陷 CRUD、评论、附件 |
| `/api/report` | 报告 | 自动化 HTML 报告生成 |
| `/api/environment` | 测试环境 | 环境配置 CRUD |
| `/api/automation/web` | WEB自动化仪表盘 | 统计数据 |
| `/api/automation/product` | 产品管理 | 自动化产品 CRUD |
| `/api/automation/management` | 自动化管理 | 案例 CRUD、触发执行 |
| `/api/test/plan` | 测试计划 | 计划 CRUD |
| `/api/test/case` | 测试用例 | 用例 CRUD、模块管理 |
| `/api/automation/interface/project` | 接口项目 | 接口自动化项目 CRUD |
| `/api/automation/interface/case` | 接口用例 | 用例 CRUD |
| `/api/automation/interface/test` | 接口测试管理 | 测试计划 CRUD |
| `/api/automation/interface/api` | 接口定义 | API 定义 CRUD |
| `/api/automation/interface/report` | 接口报告 | 测试报告查看 |
| `/api/automation/interface/document` | 接口文档 | 文档管理 |
| `/api/automation/interface/method` | 公用方法 | 方法库 CRUD |
| `/api/automation/interface/assertion` | 断言模板 | 断言模板 CRUD |
| `/api/automation/interface/config` | 公共配置 | 配置 CRUD |
| `/api/system/user` | 用户管理 | 用户 CRUD、角色分配 |
| `/api/system/role` | 角色管理 | 角色 CRUD、菜单绑定 |
| `/api/system/menu` | 菜单管理 | 菜单树 CRUD |
| `/api/system/dept` | 部门管理 | 部门树 CRUD |
| `/api/system/post` | 岗位管理 | 岗位 CRUD |
| `/api/system/notice` | 通知公告 | 公告 CRUD |
| `/api/system/notification` | 站内消息 | 通知读取/清除 |
| `/api/system/dict` | 数据字典 | 字典 CRUD |
| `/api/system/automation` | 自动化规则 | 规则 CRUD、日志查看 |
| `/api/system/file` | 文件上传 | 通用文件管理 |

---

## 前端路由总览

| 路由路径 | 页面组件 | 说明 |
|---|---|---|
| `/login` | `AuthView` | 登录页 |
| `/pending` | `PendingApproval` | 待审核提示页 |
| `/workbench` | `WorkbenchView` | 工作台首页 |
| `/project` | `ProjectMgtView` | 项目管理 |
| `/requirement` | `RequirementMgtView` | 需求管理列表 |
| `/requirement/detail/:id` | `RequirementMgtView` | 需求详情 |
| `/quality/defect` | `QualityMgtView` | 缺陷管理列表 |
| `/quality/defect/detail/:id` | `QualityMgtView` | 缺陷详情 |
| `/quality/plan` | `TestPlanView` | 测试计划 |
| `/quality/case` | `TestCaseView` | 测试用例 |
| `/environment/list` | `TestEnvironmentView` | 测试环境管理 |
| `/automation/web/dashboard` | `WebAutomationDashboard` | WEB自动化仪表盘 |
| `/automation/web/product` | `ProductManagementView` | 产品管理 |
| `/automation/web/manage` | `AutomationManagementView` | 自动化管理 |
| `/automation/interface/project` | `InterfaceProjectManagementView` | 接口项目 |
| `/automation/interface/case` | `InterfaceCaseManagementView` | 接口用例 |
| `/automation/interface/test` | `InterfaceTestManagementView` | 测试管理 |
| `/automation/interface/api` | `InterfaceApiManagementView` | API管理 |
| `/automation/interface/report` | `InterfaceTestReportView` | 测试报告 |
| `/automation/interface/document` | `InterfaceDocumentManagementView` | 文档管理 |
| `/automation/interface/method` | `InterfaceCommonMethodsView` | 公用方法 |
| `/automation/interface/assertion` | `InterfaceAssertionTemplatesView` | 断言模板 |
| `/automation/interface/config` | `InterfaceCommonConfigView` | 公共配置 |
| `/system/user` | `UserView` | 用户管理 |
| `/system/role` | `RoleView` | 角色管理 |
| `/system/menu` | `MenuView` | 菜单管理 |
| `/system/dept` | `DeptView` | 部门管理 |
| `/system/post` | `PostView` | 岗位管理 |
| `/system/notice` | `NoticeView` | 通知公告 |
| `/system/automation-assistant` | `AutomationAssistant` | 自动化助手 |

---

## 权限体系说明

本系统采用 **RBAC（基于角色的访问控制）** 模型，结合**项目空间数据权限**实现双层隔离。

### 功能权限（菜单维度）

```
SysUser（用户）
    └── sys_user_role（关联）
            └── SysRole（角色）
                    └── sys_role_menu（关联）
                            └── SysMenu（菜单/按钮）
                                    └── menu_key（权限标识）
```

- 权限标识 `menu_key` 缓存于 `Redis`，前端路由守卫校验 `permissionStore.allowedPaths`。
- 超级管理员角色 `role_key='admin'` 拥有全部权限。
- 新注册用户状态为 `pending（待审核）`，通过审核后方可登录。

### 数据权限（空间维度）

```
SysUser
    └── sys_user_dept（所属部门）
            └── project_space_dept（部门授权空间）
                    └── project_space（项目空间）
                            └── pm_project（项目）
```

- 普通用户只能查看授权空间内的项目数据。
- 超管不受空间限制，可查看全量数据。
- 空间管理员可通过 `project_space_member` 表单独授权个人。

---

## 中间件与基础设施

### CORS 跨域配置

在 `main.py` 中配置 `CORSMiddleware`，开发环境放行全部来源（`allow_origins=["*"]`），生产环境建议配置为具体域名。

### JWT 认证

- 算法：`HS256`
- 有效期：24小时（`ACCESS_TOKEN_EXPIRE_MINUTES = 60 * 24`）
- 传输方式：HTTP Header `Authorization: Bearer <token>`
- 依赖注入：所有需鉴权接口通过 `Depends(get_current_user)` 获取当前用户

### Redis 缓存

| 用途 | Redis DB | Key 格式 |
|---|---|---|
| 用户权限缓存 | DB 0 | `user:permissions:{user_id}` |
| Celery 消息队列（Broker） | DB 1 | — |
| Celery 任务结果（Backend） | DB 2 | — |

### 数据库连接池

```python
# 异步引擎（FastAPI 使用）
pool_size=20, max_overflow=20, pool_recycle=3600

# 同步引擎（Celery Worker 使用）
pool_pre_ping=True, pool_size=20, max_overflow=20, pool_recycle=3600
```

### 静态文件服务

- `/static` → `backend_fastapi/static/`（上传文件、Swagger UI 静态资源）
- `/assets` → `dist/assets/`（Vue 构建产物）
- `/{catchall:path}` → `dist/index.html`（Vue SPA 单页应用兜底路由）

---

> 文档生成日期：2026-03-21 | 版本：v1.0
