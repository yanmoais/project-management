# -*- coding: utf-8 -*-
"""
AI 测试用例生成 — 主路由
处理会话管理、测试点提取与确认、用例生成与入库、附件解析与导出等核心接口
"""

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File
from fastapi.responses import StreamingResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession
from backend_fastapi.db.session import get_db
from backend_fastapi.core.deps import get_current_user
from backend_fastapi.core.config import settings
from backend_fastapi.models.sys_models import SysUser
from backend_fastapi.services.AITestCase.ai_testcase_service import AITestCaseService
from backend_fastapi.services.AITestCase.attachment_service import AttachmentService
from backend_fastapi.services.AITestCase.export_service import ExportService
from backend_fastapi.services.AITestCase.custom_model_service import CustomModelService
from backend_fastapi.utils.sse_heartbeat import sse_heartbeat_wrapper
from .schemas import (
    CreateSessionRequest, ExtractTestPointsRequest,
    ConfirmTestPointsRequest, SaveCasesRequest, ChatRequest,
    ParseUrlRequest, ExportCasesRequest, UpdateSessionContextRequest,
    UpdateSessionTitleRequest, CustomModelCreateRequest, CustomModelUpdateRequest,
)
from typing import Optional, List
import logging

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AI测试用例生成"])


@router.post("/session/create")
async def create_session(
    req: CreateSessionRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    创建 AI 生成会话
    参数：
        req (CreateSessionRequest): 创建会话请求体
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 包含 session_id、session_code、dify_conversation_id
    """
    try:
        service = AITestCaseService()
        result = await service.create_session(
            db=db,
            project_id=req.project_id,
            context_config=req.context_config.model_dump(),
            user_id=str(current_user.user_id),
            user_name=current_user.nickname or current_user.username
        )
        return {"code": 200, "msg": "会话创建成功", "data": result}
    except Exception as e:
        logger.error(f"创建会话失败: {e}")
        raise HTTPException(status_code=500, detail=f"创建会话失败: {str(e)}")


@router.get("/session/list")
async def get_session_list(
    project_id: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取会话列表
    参数：
        project_id (int): 项目ID
        page (int): 页码
        page_size (int): 每页数量
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 分页会话列表
    """
    try:
        service = AITestCaseService()
        result = await service.get_session_list(
            db=db,
            project_id=project_id,
            user_name=current_user.nickname or current_user.username,
            owner_user_id=int(current_user.user_id),
            page=page,
            page_size=page_size
        )
        return {"code": 200, "msg": "查询成功", "data": result}
    except Exception as e:
        logger.error(f"获取会话列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取会话列表失败: {str(e)}")


@router.get("/session/grouped-list")
async def get_grouped_session_list(
    project_id: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    按日期分组获取当前用户的会话列表（今天/昨天/本周/更早）
    参数：
        project_id (str, optional): 项目ID（字符串形式，内部安全转换为整数）
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 按日期分组的会话列表
    """
    # 仅容忍空值语义，其他非法字符串直接拒绝，避免误放大查询范围
    parsed_project_id = None
    normalized_project_id = (project_id or "").strip()
    if normalized_project_id:
        if normalized_project_id.lower() in ("null", "undefined", "none"):
            normalized_project_id = ""

    if normalized_project_id:
        try:
            parsed_project_id = int(normalized_project_id)
        except (ValueError, TypeError):
            logger.warning(f"project_id 参数格式非法，已拒绝本次请求: {project_id}")
            raise HTTPException(status_code=400, detail="project_id 必须是整数或空值")

    try:
        service = AITestCaseService()
        result = await service.get_grouped_session_list(
            db=db,
            user_name=current_user.nickname or current_user.username,
            project_id=parsed_project_id,
            owner_user_id=int(current_user.user_id),
        )
        return {"code": 200, "msg": "查询成功", "data": result}
    except Exception as e:
        logger.error(f"获取分组会话列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取分组会话列表失败: {str(e)}")


@router.get("/session/{session_id}")
async def get_session_detail(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取会话详情
    参数：
        session_id (int): 会话ID
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 会话详情数据
    """
    try:
        service = AITestCaseService()
        result = await service.get_session_detail(
            db=db,
            session_id=session_id,
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        if not result:
            raise HTTPException(status_code=404, detail="会话不存在")
        return {"code": 200, "msg": "查询成功", "data": result}
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"获取会话详情失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取会话详情失败: {str(e)}")


@router.put("/session/context")
async def update_session_context(
    req: UpdateSessionContextRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    更新当前会话的上下文配置
    参数：
        req (UpdateSessionContextRequest): 会话ID和最新上下文配置
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 更新后的会话详情
    """
    try:
        service = AITestCaseService()
        result = await service.update_session_context(
            db=db,
            session_id=req.session_id,
            context_config=req.context_config.model_dump(),
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return {"code": 200, "msg": "会话上下文更新成功", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"更新会话上下文失败: {e}")
        raise HTTPException(status_code=500, detail=f"更新会话上下文失败: {str(e)}")


@router.post("/generate/test-points")
async def extract_test_points(
    req: ExtractTestPointsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    阶段1：提取测试点（SSE 流式响应）
    参数：
        req (ExtractTestPointsRequest): 请求体
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        StreamingResponse: SSE 流式事件
    """
    try:
        service = AITestCaseService()
        generator = service.extract_test_points(
            db=db,
            session_id=req.session_id,
            user_message=req.message,
            user_id=str(current_user.user_id),
            attachment_context=req.attachment_context or "",
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return StreamingResponse(
            sse_heartbeat_wrapper(generator),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    except Exception as e:
        logger.error(f"提取测试点失败: {e}")
        raise HTTPException(status_code=500, detail=f"提取测试点失败: {str(e)}")


@router.get("/test-points/{session_id}")
async def get_test_points(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取指定会话的测试点列表
    参数：
        session_id (int): 会话ID
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 测试点列表数据
    """
    try:
        service = AITestCaseService()
        result = await service.get_test_points(
            db=db,
            session_id=session_id,
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return {"code": 200, "msg": "查询成功", "data": result}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"获取测试点列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取测试点列表失败: {str(e)}")


@router.put("/test-points/confirm")
async def confirm_test_points(
    req: ConfirmTestPointsRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    确认测试点（用户审核后提交）
    参数：
        req (ConfirmTestPointsRequest): 确认请求体
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 确认结果
    """
    try:
        service = AITestCaseService()
        result = await service.confirm_test_points(
            db=db,
            session_id=req.session_id,
            confirmed_points=[p.model_dump() for p in req.confirmed_points],
            user_id=str(current_user.user_id),
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return {"code": 200, "msg": "测试点确认成功", "data": result}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"确认测试点失败: {e}")
        raise HTTPException(status_code=500, detail=f"确认测试点失败: {str(e)}")


@router.post("/generate/cases/{session_id}")
async def generate_cases(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    阶段2：基于确认的测试点生成用例（SSE 流式响应）
    参数：
        session_id (int): 会话ID
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        StreamingResponse: SSE 流式事件
    """
    try:
        service = AITestCaseService()
        generator = service.generate_cases(
            db=db,
            session_id=session_id,
            user_id=str(current_user.user_id),
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return StreamingResponse(
            sse_heartbeat_wrapper(generator),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    except Exception as e:
        logger.error(f"生成用例失败: {e}")
        raise HTTPException(status_code=500, detail=f"生成用例失败: {str(e)}")


@router.post("/cases/save")
async def save_cases(
    req: SaveCasesRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    将生成的用例保存入库到 test_case 表
    参数：
        req (SaveCasesRequest): 入库请求体
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 入库结果（保存数量、用例编号列表）
    """
    try:
        service = AITestCaseService()
        result = await service.save_cases_to_db(
            db=db,
            session_id=req.session_id,
            cases=[c.model_dump() for c in req.cases],
            module_id=req.module_id,
            plan_id=req.plan_id,
            req_id=req.req_id,
            sub_req_id=req.sub_req_id,
            user_name=current_user.nickname or current_user.username,
            owner_user_id=int(current_user.user_id),
        )
        return {"code": 200, "msg": f"成功入库 {result['saved_count']} 条用例", "data": result}
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error(f"用例入库失败: {e}")
        raise HTTPException(status_code=500, detail=f"用例入库失败: {str(e)}")


@router.post("/chat")
async def chat_with_agent(
    req: ChatRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    通用 Agent 对话接口（SSE 流式响应）
    参数：
        req (ChatRequest): 对话请求体
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        StreamingResponse: SSE 流式事件
    """
    try:
        service = AITestCaseService()
        generator = service.chat_with_agent(
            db=db,
            session_id=req.session_id,
            message=req.message,
            user_id=str(current_user.user_id),
            attachment_context=req.attachment_context or "",
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return StreamingResponse(
            sse_heartbeat_wrapper(generator),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no"
            }
        )
    except Exception as e:
        logger.error(f"对话失败: {e}")
        raise HTTPException(status_code=500, detail=f"对话失败: {str(e)}")


@router.delete("/session/{session_id}")
async def delete_session(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    删除会话（软删除）
    参数：
        session_id (int): 会话ID
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 删除结果
    """
    try:
        service = AITestCaseService()
        await service.delete_session(
            db=db,
            session_id=session_id,
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return {"code": 200, "msg": "会话删除成功"}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"删除会话失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除会话失败: {str(e)}")


@router.post("/attachment/upload")
async def upload_attachment(
    files: List[UploadFile] = File(..., description="要上传的文件列表"),
    current_user: SysUser = Depends(get_current_user)
):
    """
    上传文件附件并提取文本内容
    参数：
        files (List[UploadFile]): 上传的文件列表
        current_user (SysUser): 当前登录用户
    返回：
        dict: 包含每个文件的解析结果列表
    """
    try:
        service = AttachmentService()
        results = []
        for file in files:
            content = await file.read()
            result = await service.parse_uploaded_file(file.filename, content)
            results.append(result)
        return {"code": 200, "msg": f"成功解析 {len(results)} 个文件", "data": results}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"文件上传解析失败: {e}")
        raise HTTPException(status_code=500, detail=f"文件解析失败: {str(e)}")


@router.post("/attachment/parse-url")
async def parse_url(
    req: ParseUrlRequest,
    current_user: SysUser = Depends(get_current_user)
):
    """
    解析URL链接内容
    参数：
        req (ParseUrlRequest): 包含 url 字段
        current_user (SysUser): 当前登录用户
    返回：
        dict: 包含链接标题和提取的文本内容
    """
    try:
        service = AttachmentService()
        result = await service.parse_url(req.url)
        return {"code": 200, "msg": "链接解析成功", "data": result}
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"URL解析失败: {e}")
        raise HTTPException(status_code=500, detail=f"链接解析失败: {str(e)}")


@router.post("/export")
async def export_cases(
    req: ExportCasesRequest,
    current_user: SysUser = Depends(get_current_user)
):
    """
    导出用例为 Excel 或 Xmind 格式
    参数：
        req (ExportCasesRequest): 包含用例列表、导出格式、会话编号
        current_user (SysUser): 当前登录用户
    返回：
        Response: 文件下载响应
    """
    try:
        service = ExportService()
        cases_data = [c.model_dump() for c in req.cases]
        session_code = req.session_code or "export"

        if req.format == "excel":
            file_bytes = service.export_to_excel(cases_data, session_code)
            filename = f"AI测试用例_{session_code}.xlsx"
            media_type = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        elif req.format == "xmind":
            file_bytes = service.export_to_xmind(cases_data, session_code)
            filename = f"AI测试用例_{session_code}.xmind"
            media_type = "application/octet-stream"
        else:
            raise ValueError(f"不支持的导出格式: {req.format}，支持: excel / xmind")

        return Response(
            content=file_bytes,
            media_type=media_type,
            headers={
                "Content-Disposition": f'attachment; filename="{filename}"',
                "Access-Control-Expose-Headers": "Content-Disposition"
            }
        )
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        logger.error(f"导出用例失败: {e}")
        raise HTTPException(status_code=500, detail=f"导出用例失败: {str(e)}")


@router.get("/models/custom-list")
async def get_custom_model_list(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取当前用户的自定义模型配置列表（API-02）
    参数：
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 自定义模型配置列表（API Key 已脱敏）
    """
    try:
        result = await CustomModelService.get_custom_model_list(
            db=db,
            owner_user_id=int(current_user.user_id),
        )
        return {"code": 200, "msg": "查询成功", "data": result}
    except Exception as e:
        logger.error(f"获取自定义模型列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取自定义模型列表失败: {str(e)}")


@router.post("/models/custom")
async def create_custom_model(
    req: CustomModelCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    新增自定义模型配置（API-03）
    参数：
        req (CustomModelCreateRequest): 新增请求体
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 包含 config_id 的创建结果
    """
    try:
        result = await CustomModelService.create_custom_model(
            db=db,
            data=req.model_dump(),
            owner_user_id=int(current_user.user_id),
            create_by=current_user.nickname or current_user.username,
        )
        return {"code": 200, "msg": "模型配置创建成功", "data": result}
    except ValueError as e:
        detail = str(e)
        status_code = 409 if "已存在相同模型标识" in detail else 400
        raise HTTPException(status_code=status_code, detail=detail)
    except Exception as e:
        logger.error(f"创建自定义模型配置失败: {e}")
        raise HTTPException(status_code=500, detail=f"创建自定义模型配置失败: {str(e)}")


@router.put("/models/custom/{config_id}")
async def update_custom_model(
    config_id: int,
    req: CustomModelUpdateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    更新自定义模型配置（API-04）
    参数：
        config_id (int): 配置ID
        req (CustomModelUpdateRequest): 更新请求体
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 更新后的完整配置信息
    """
    try:
        result = await CustomModelService.update_custom_model(
            db=db,
            config_id=config_id,
            data=req.model_dump(exclude_unset=True),
            owner_user_id=int(current_user.user_id),
        )
        return {"code": 200, "msg": "更新成功", "data": result}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except ValueError as e:
        detail = str(e)
        status_code = 409 if "已存在相同模型标识" in detail else 400
        raise HTTPException(status_code=status_code, detail=detail)
    except Exception as e:
        logger.error(f"更新自定义模型配置失败: {e}")
        raise HTTPException(status_code=500, detail=f"更新自定义模型配置失败: {str(e)}")


@router.delete("/models/custom/{config_id}")
async def delete_custom_model(
    config_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    删除自定义模型配置（API-05，软删除）
    参数：
        config_id (int): 配置ID
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 删除成功消息
    """
    try:
        await CustomModelService.delete_custom_model(
            db=db,
            config_id=config_id,
            owner_user_id=int(current_user.user_id),
        )
        return {"code": 200, "msg": "删除成功"}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"删除自定义模型配置失败: {e}")
        raise HTTPException(status_code=500, detail=f"删除自定义模型配置失败: {str(e)}")


@router.get("/models/available")
async def get_available_models(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取当前供应商配置下所有可用 LLM 模型列表（API-01 改造）
    合并返回系统预置模型 + 当前用户自定义模型
    参数：
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 可用模型列表（系统预置 + 自定义模型）
    """
    try:
        service = AITestCaseService()
        # 获取系统预置模型列表
        system_models = await service.get_available_models()
        # 为系统模型追加扩展字段（保持兼容）
        provider = getattr(settings, "LLM_PROVIDER", "ofox")
        for model in system_models:
            model.setdefault("provider_id", provider)
            model.setdefault("provider_name", provider.capitalize())
            model.setdefault("is_custom", False)
            model.setdefault("max_context_length", model.get("context_window"))
            model.setdefault("capabilities", [])

        # 获取用户自定义模型列表并合并
        custom_models = await CustomModelService.get_user_custom_models_for_available(
            db=db,
            owner_user_id=int(current_user.user_id),
        )
        merged = system_models + custom_models
        return {"code": 200, "msg": "查询成功", "data": merged}
    except Exception as e:
        logger.error(f"获取可用模型列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取可用模型列表失败: {str(e)}")


@router.get("/session/{session_id}/token-stats")
async def get_session_token_stats(
    session_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取指定会话的 Token 统计和资费信息
    参数：
        session_id (int): 会话ID
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: Token 统计和资费数据
    """
    try:
        service = AITestCaseService()
        result = await service.get_session_token_stats(
            db=db,
            session_id=session_id,
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return {"code": 200, "msg": "查询成功", "data": result}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"获取Token统计失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取Token统计失败: {str(e)}")


@router.get("/knowledge/user-list")
async def get_user_knowledge_list(
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user)
):
    """
    获取当前登录用户的知识库文档列表
    参数：
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 用户知识库列表
    """
    try:
        service = AITestCaseService()
        result = await service.get_user_knowledge_list(
            db=db,
            user_name=current_user.nickname or current_user.username,
        )
        return {"code": 200, "msg": "查询成功", "data": result}
    except Exception as e:
        logger.error(f"获取用户知识库列表失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取用户知识库列表失败: {str(e)}")


@router.put("/session/{session_id}/title")
async def update_session_title(
    session_id: int,
    req: UpdateSessionTitleRequest,
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    更新会话标题
    参数：
        session_id (int): 会话ID
        req (UpdateSessionTitleRequest): 包含 title 字段
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 更新后的标题信息
    """
    try:
        service = AITestCaseService()
        result = await service.update_session_title(
            db=db,
            session_id=session_id,
            title=req.title,
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
        )
        return {"code": 200, "msg": "标题更新成功", "data": result}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"更新会话标题失败: {e}")
        raise HTTPException(status_code=500, detail=f"更新会话标题失败: {str(e)}")


@router.get("/session/{session_id}/messages")
async def get_session_messages(
    session_id: int,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=100, ge=1, le=500),
    db: AsyncSession = Depends(get_db),
    current_user: SysUser = Depends(get_current_user),
):
    """
    获取会话历史消息列表
    参数：
        session_id (int): 会话ID
        page (int): 页码
        page_size (int): 每页数量
        db (AsyncSession): 数据库会话
        current_user (SysUser): 当前登录用户
    返回：
        dict: 消息列表和分页信息
    """
    try:
        service = AITestCaseService()
        result = await service.get_session_messages(
            db=db,
            session_id=session_id,
            owner_user_id=int(current_user.user_id),
            user_name=current_user.nickname or current_user.username,
            page=page,
            page_size=page_size,
        )
        return {"code": 200, "msg": "查询成功", "data": result}
    except LookupError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except PermissionError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except Exception as e:
        logger.error(f"获取会话消息失败: {e}")
        raise HTTPException(status_code=500, detail=f"获取会话消息失败: {str(e)}")
