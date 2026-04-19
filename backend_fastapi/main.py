import os
from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from backend_fastapi.core.config import settings
from backend_fastapi.db.session import AsyncSessionLocal
from backend_fastapi.services.automation_service import AutomationService

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup: Initialize default automation rules
    async with AsyncSessionLocal() as db:
        await AutomationService.initialize_default_rules(db)
    yield
    # Shutdown

from backend_fastapi.routes.Auth import Auth_Router
from backend_fastapi.routes.Workbench import Workbench_Router
from backend_fastapi.routes.ProjectMgt import Project_Router, space_router
from backend_fastapi.routes.RequirementMgt import Requirement_Router
from backend_fastapi.routes.QualityMgt import Quality_Router
from backend_fastapi.routes.Report import Report_Router
from backend_fastapi.routes.QualityMgt import Defect_Router
from backend_fastapi.routes.SystemManager import (
    User_Router as SysUser_Router,
    Role_Router as SysRole_Router,
    Menu_Router as SysMenu_Router,
    Dept_Router as SysDept_Router,
    Post_Router as SysPost_Router,
    Notice_Router as SysNotice_Router,
    Notification_Router as SysNotification_Router,
    Dict_Router as SysDict_Router,
    Automation_Router as SysAutomation_Router,
    File_Router as SysFile_Router
)
from backend_fastapi.routes.TestEnvironment import TestEnvironment_Router
from backend_fastapi.routes.AutomationPlatform.WebAutomation import (
    AutomationManagement_Router,
    ProductManagement_Router,
    WebAutomationDashboard_Router
)
from backend_fastapi.routes.AutomationPlatform.InterfaceAutomation import (
    ProjectManagement_Router as InterfaceProject_Router,
    CaseManagement_Router as InterfaceCase_Router,
    TestManagement_Router as InterfaceTest_Router,
    ApiManagement_Router as InterfaceApi_Router,
    TestReport_Router as InterfaceReport_Router,
    DocumentManagement_Router as InterfaceDocument_Router,
    CommonMethods_Router as InterfaceMethod_Router,
    AssertionTemplates_Router as InterfaceAssertion_Router,
    CommonConfig_Router as InterfaceConfig_Router
)

from backend_fastapi.routes.TestMgt import TestPlan_Router, TestCase_Router
from backend_fastapi.routes.QualityMgt import Release_Router, Cost_Router
from backend_fastapi.routes.WorkflowMgt import Workflow_Router, WorkflowTransition_Router
from backend_fastapi.routes.AITestCase.AIGeneration_Router import router as ai_generation_router
from backend_fastapi.routes.AITestCase.Knowledge_Router import router as ai_knowledge_router
from backend_fastapi.routes.AITestCase.AIRuntime_Router import router as ai_runtime_router

app = FastAPI(
    title=settings.PROJECT_NAME,
    openapi_url=f"/openapi.json",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan
)

# 配置 CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # 生产环境建议指定具体域名
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Authorization"],
)

# 挂载静态文件
static_dir = os.path.join(os.path.dirname(__file__), "static")
if not os.path.exists(static_dir):
    os.makedirs(static_dir)
app.mount("/static", StaticFiles(directory=static_dir), name="static")

@app.get("/docs", include_in_schema=False)
async def custom_swagger_ui_html():
    return get_swagger_ui_html(
        openapi_url=app.openapi_url,
        title=app.title + " - Swagger UI",
        oauth2_redirect_url=app.swagger_ui_oauth2_redirect_url,
        swagger_js_url="/static/swagger-ui/swagger-ui-bundle.js",
        swagger_css_url="/static/swagger-ui/swagger-ui.css",
    )

# 注册路由
app.include_router(Auth_Router.router, prefix="/api")
app.include_router(space_router.router, prefix="/api")
app.include_router(Workbench_Router.router, prefix="/api/workbench")
app.include_router(Project_Router.router, prefix="/api/project")
app.include_router(Requirement_Router.router, prefix="/api/requirement")
app.include_router(Quality_Router.router, prefix="/api/quality")
app.include_router(Defect_Router.router, prefix="/api/quality/defect")
app.include_router(Release_Router.router, prefix="/api/quality/release")
app.include_router(Cost_Router.router, prefix="/api/quality/cost")
app.include_router(Report_Router.router, prefix="/api/report")
app.include_router(TestEnvironment_Router.router, prefix="/api/environment")
app.include_router(WebAutomationDashboard_Router.router, prefix="/api/automation/web")
app.include_router(ProductManagement_Router.router, prefix="/api/automation/product")
app.include_router(AutomationManagement_Router.router, prefix="/api/automation/management")

app.include_router(TestPlan_Router.router, prefix="/api/test/plan")
app.include_router(TestCase_Router.router, prefix="/api/test/case")

# 接口自动化路由
app.include_router(InterfaceProject_Router, prefix="/api/automation/interface/project")
app.include_router(InterfaceCase_Router, prefix="/api/automation/interface/case")
app.include_router(InterfaceTest_Router, prefix="/api/automation/interface/test")
app.include_router(InterfaceApi_Router, prefix="/api/automation/interface/api")
app.include_router(InterfaceReport_Router, prefix="/api/automation/interface/report")
app.include_router(InterfaceDocument_Router, prefix="/api/automation/interface/document")
app.include_router(InterfaceMethod_Router, prefix="/api/automation/interface/method")
app.include_router(InterfaceAssertion_Router, prefix="/api/automation/interface/assertion")
app.include_router(InterfaceConfig_Router, prefix="/api/automation/interface/config")

# 系统管理路由
app.include_router(SysUser_Router.router, prefix="/api/system/user")
app.include_router(SysRole_Router.router, prefix="/api/system/role")
app.include_router(SysMenu_Router.router, prefix="/api/system/menu")
app.include_router(SysDept_Router.router, prefix="/api/system/dept")
app.include_router(SysPost_Router.router, prefix="/api/system/post")
app.include_router(SysNotice_Router.router, prefix="/api/system/notice")
app.include_router(SysNotification_Router.router, prefix="/api/system/notification")
app.include_router(SysDict_Router.router, prefix="/api/system/dict")
app.include_router(SysAutomation_Router.router, prefix="/api/system/automation")
app.include_router(SysFile_Router.router, prefix="/api/system/file")

# 工作流管理路由
app.include_router(Workflow_Router.router, prefix="/api/workflow")
app.include_router(WorkflowTransition_Router.router, prefix="/api/workflow/transition")

# AI 测试用例生成路由
app.include_router(ai_generation_router, prefix="/api/ai-testcase")
app.include_router(ai_knowledge_router, prefix="/api/ai-testcase/knowledge")
app.include_router(ai_runtime_router, prefix="/api/ai-testcase")

@app.get("/")
async def root():
    """
    根路径检查
    """
    return {"message": "Welcome to Project Management Platform API (FastAPI)"}

# 2. 挂载 Vue 编译后的 assets 静态资源目录
app.mount("/assets", StaticFiles(directory="dist/assets"), name="assets")

# 3. 捕获所有前端路由，将其交给 Vue 的 index.html 处理 (SPA 单页应用模式)
@app.get("/{catchall:path}")
def serve_vue_app(catchall: str):
    # 如果请求的是实际存在的文件（如 favicon.ico），直接返回
    file_path = f"dist/{catchall}"
    if os.path.exists(file_path) and os.path.isfile(file_path):
        return FileResponse(file_path)
    # 否则统一返回 index.html 交给 Vue Router 处理
    return FileResponse("dist/index.html")

if __name__ == "__main__":
    import uvicorn
    # Allow running from root directory
    uvicorn.run("backend_fastapi.main:app", host="127.0.0.1", port=5000, reload=True)
