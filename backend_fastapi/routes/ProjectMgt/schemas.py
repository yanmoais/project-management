from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime

class ProjectBase(BaseModel):
    """项目基础数据结构"""
    project_name: str
    project_code: Optional[str] = None
    project_type: Optional[str] = 'Development'
    status: Optional[str] = 'Planning'
    priority: Optional[str] = 'Normal'
    owner_id: Optional[int] = None
    owner_ids: Optional[List[int]] = None  # 负责人ID列表（多选）
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    progress: Optional[int] = 0
    description: Optional[str] = None
    tags: Optional[str] = None          # JSON字符串
    comments: Optional[str] = None      # JSON字符串
    attachments: Optional[str] = None   # JSON字符串
    space_id: Optional[int] = None      # 归属项目空间ID
    dept_id: Optional[int] = None       # 归属部门ID（数据权限核心字段）

class ProjectCreate(ProjectBase):
    """创建项目数据结构"""
    pass

class ProjectUpdate(ProjectBase):
    """更新项目数据结构"""
    project_name: Optional[str] = None

class ProjectResponse(ProjectBase):
    """项目响应数据结构"""
    project_id: int
    create_by: Optional[str] = None
    create_time: Optional[datetime] = None
    update_by: Optional[str] = None
    update_time: Optional[datetime] = None
    owner_name: Optional[str] = None        # 负责人姓名（联查字段）
    delayed_req_count: int = 0              # 延期/过期需求数
    suspended_req_count: int = 0            # 暂停需求数

    class Config:
        from_attributes = True

class ProjectListResponse(BaseModel):
    """项目列表分页响应"""
    total: int
    rows: List[ProjectResponse]
