# -*- coding: utf-8 -*-
"""
工作流动态角色服务层
负责动态角色查询、实体角色人员分配与管理
"""

import json
import logging
from datetime import datetime
from typing import Optional, List

from sqlalchemy import select, update, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend_fastapi.models.workflow_models import (
    WfWorkflowDynamicRole, WfEntityRoleAssignment
)
from backend_fastapi.models.pm_models import PMTask, PMRequirement
from backend_fastapi.models.sys_models import SysNotification

logger = logging.getLogger(__name__)


class WorkflowRoleService:
    """
    工作流动态角色服务
    提供角色查询、实体人员分配等操作
    """

    # ------------------------------------------------------------------
    # 查询工作流的动态角色列表
    # ------------------------------------------------------------------

    async def get_roles_by_workflow(
        self, db: AsyncSession, workflow_id: int
    ) -> list:
        """
        获取工作流的所有动态角色
        参数：
            db          (AsyncSession) : 异步数据库会话
            workflow_id (int)          : 工作流ID
        返回：
            list: 动态角色字典列表
        """
        stmt = (
            select(WfWorkflowDynamicRole)
            .where(
                WfWorkflowDynamicRole.workflow_id == workflow_id,
                WfWorkflowDynamicRole.del_flag == 0,
            )
            .order_by(WfWorkflowDynamicRole.sort_order)
        )
        result = await db.execute(stmt)
        return [r.to_dict() for r in result.scalars().all()]

    # ------------------------------------------------------------------
    # 实体角色人员分配
    # ------------------------------------------------------------------

    async def get_entity_role_assignments(
        self, db: AsyncSession, entity_type: str, entity_id: int
    ) -> list:
        """
        获取实体的所有角色人员分配
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
        返回：
            list: 角色分配字典列表
        """
        from backend_fastapi.models.sys_models import SysUser
        
        stmt = (
            select(WfEntityRoleAssignment, SysUser.nickname, SysUser.username)
            .outerjoin(SysUser, WfEntityRoleAssignment.user_id == SysUser.user_id)
            .where(
                WfEntityRoleAssignment.entity_type == entity_type,
                WfEntityRoleAssignment.entity_id == entity_id,
                WfEntityRoleAssignment.del_flag == 0,
            )
        )
        result = await db.execute(stmt)
        rows = result.all()
        
        assigned_list = []
        for row in rows:
            a = row.WfEntityRoleAssignment
            nickname = row.nickname
            username = row.username
            
            # 回退到记录的 user_name
            actual_user_name = nickname or username or a.user_name
            
            a_dict = a.to_dict()
            a_dict['user_name'] = actual_user_name
            assigned_list.append(a_dict)
            
        return assigned_list

    async def assign_role(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        role_id: int,
        role_key: str,
        user_id: Optional[int],
        user_name: Optional[str],
        assigned_by: str,
    ) -> dict:
        """
        为实体的某个角色分配人员（已存在则更新）
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
            role_id     (int)          : 动态角色ID
            role_key    (str)          : 角色标识
            user_id     (int | None)   : 分配的用户ID
            user_name   (str | None)   : 用户昵称
            assigned_by (str)          : 分配操作人
        返回：
            dict: 角色分配记录字典
        """
        # 查找是否已存在分配记录
        stmt = select(WfEntityRoleAssignment).where(
            WfEntityRoleAssignment.entity_type == entity_type,
            WfEntityRoleAssignment.entity_id == entity_id,
            WfEntityRoleAssignment.role_id == role_id,
            WfEntityRoleAssignment.del_flag == 0,
        )
        existing = (await db.execute(stmt)).scalar_one_or_none()

        if existing:
            # 更新已有分配
            existing.user_id = user_id
            existing.user_name = user_name
            existing.assigned_by = assigned_by
            existing.assigned_at = datetime.now()
            await db.commit()
            await db.refresh(existing)
            logger.info(
                f"[动态角色] 更新分配: {entity_type}#{entity_id} "
                f"角色={role_key} → 用户={user_name}(ID={user_id})"
            )
            return existing.to_dict()
        else:
            # 新建分配
            assignment = WfEntityRoleAssignment(
                entity_type=entity_type,
                entity_id=entity_id,
                role_id=role_id,
                role_key=role_key,
                user_id=user_id,
                user_name=user_name,
                assigned_by=assigned_by,
                assigned_at=datetime.now(),
            )
            db.add(assignment)
            await db.commit()
            await db.refresh(assignment)
            logger.info(
                f"[动态角色] 新建分配: {entity_type}#{entity_id} "
                f"角色={role_key} → 用户={user_name}(ID={user_id})"
            )
            return assignment.to_dict()

    async def batch_assign_roles(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        assignments: list,
        assigned_by: str,
    ) -> list:
        """
        批量分配角色人员
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
            assignments (list)         : 分配列表，每项包含 role_id, role_key, user_id, user_name
            assigned_by (str)          : 分配操作人
        返回：
            list: 角色分配记录字典列表
        """
        results = []
        for item in assignments:
            result = await self.assign_role(
                db=db,
                entity_type=entity_type,
                entity_id=entity_id,
                role_id=item['role_id'],
                role_key=item['role_key'],
                user_id=item.get('user_id'),
                user_name=item.get('user_name'),
                assigned_by=assigned_by,
            )
            results.append(result)
        return results

    async def remove_role_assignment(
        self, db: AsyncSession, assignment_id: int
    ) -> bool:
        """
        逻辑删除角色分配记录
        参数：
            db            (AsyncSession) : 异步数据库会话
            assignment_id (int)          : 分配记录ID
        返回：
            bool: 是否删除成功
        """
        stmt = select(WfEntityRoleAssignment).where(
            WfEntityRoleAssignment.assignment_id == assignment_id,
            WfEntityRoleAssignment.del_flag == 0,
        )
        record = (await db.execute(stmt)).scalar_one_or_none()
        if not record:
            return False

        record.del_flag = 1
        await db.commit()
        logger.info(f"[动态角色] 删除分配记录 ID={assignment_id}")
        return True

    # ------------------------------------------------------------------
    # 获取所有动态角色字段定义（跨工作流去重合并）
    # ------------------------------------------------------------------

    async def get_all_dynamic_role_fields(
        self, db: AsyncSession, space_id: Optional[int] = None
    ) -> list:
        """
        获取指定空间（或全局）下所有工作流的动态角色字段定义，按 role_key 去重
        参数：
            db       (AsyncSession) : 异步数据库会话
            space_id (int | None)   : 项目空间ID，为 None 时获取全部
        返回：
            list: 去重后的动态角色字段列表，每项含 role_key、role_name、role_type、is_required
        """
        from backend_fastapi.models.workflow_models import WfWorkflowDefinition

        stmt = (
            select(WfWorkflowDynamicRole)
            .join(
                WfWorkflowDefinition,
                WfWorkflowDynamicRole.workflow_id == WfWorkflowDefinition.workflow_id,
            )
            .where(
                WfWorkflowDynamicRole.del_flag == 0,
                WfWorkflowDefinition.del_flag == 0,
                WfWorkflowDefinition.is_active == 1,
            )
            .order_by(WfWorkflowDynamicRole.sort_order)
        )
        if space_id is not None:
            stmt = stmt.where(WfWorkflowDefinition.space_id == space_id)

        result = await db.execute(stmt)
        roles = result.scalars().all()

        # 按 role_key 去重，保留第一个出现的
        seen = set()
        unique_roles = []
        for r in roles:
            if r.role_key not in seen:
                seen.add(r.role_key)
                unique_roles.append({
                    'role_key': r.role_key,
                    'role_name': r.role_name,
                    'role_type': r.role_type,
                    'is_required': r.is_required,
                    'sort_order': r.sort_order,
                })
        return unique_roles

    # ------------------------------------------------------------------
    # 批量获取多个实体的角色分配（用于列表页面）
    # ------------------------------------------------------------------

    async def get_batch_entity_role_assignments(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_ids: list,
    ) -> dict:
        """
        批量查询多个实体的角色人员分配，返回按 entity_id 分组的字典
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_ids  (list)         : 实体ID列表
        返回：
            dict: {entity_id: {role_key: [{'user_id': ..., 'user_name': ...}, ...]}}
        """
        if not entity_ids:
            return {}

        from backend_fastapi.models.sys_models import SysUser
        stmt = (
            select(WfEntityRoleAssignment, SysUser.nickname, SysUser.username)
            .outerjoin(SysUser, WfEntityRoleAssignment.user_id == SysUser.user_id)
            .where(
                WfEntityRoleAssignment.entity_type == entity_type,
                WfEntityRoleAssignment.entity_id.in_(entity_ids),
                WfEntityRoleAssignment.del_flag == 0,
            )
        )
        result = await db.execute(stmt)
        rows = result.all()

        # 按 entity_id → role_key 分组
        grouped = {}
        for row in rows:
            a = row.WfEntityRoleAssignment
            nickname = row.nickname
            username = row.username
            
            # 优先使用实时查询到的 nickname 或 username，回退到记录的 user_name
            actual_user_name = nickname or username or a.user_name

            entity_dict = grouped.setdefault(a.entity_id, {})
            role_list = entity_dict.setdefault(a.role_key, [])
            role_list.append({
                'user_id': a.user_id,
                'user_name': actual_user_name,
                'assignment_id': a.assignment_id,
                'role_id': a.role_id,
            })
        return grouped

    # ------------------------------------------------------------------
    # 更新指定角色的全部人员（整体替换）
    # ------------------------------------------------------------------

    async def update_role_users(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        role_key: str,
        user_ids: list,
        user_names: dict,
        assigned_by: str,
    ) -> list:
        """
        整体替换某个角色下的所有人员分配
        先逻辑删除该角色已有分配，再根据 user_ids 创建新分配记录
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
            role_key    (str)          : 角色标识
            user_ids    (list)         : 新的用户ID列表
            user_names  (dict)         : {user_id: user_name} 映射
            assigned_by (str)          : 分配操作人
        返回：
            list: 新的角色分配记录字典列表
        """
        # 查询该角色的 role_id（从动态角色定义表获取）
        from backend_fastapi.models.workflow_models import WfWorkflowDefinition
        role_stmt = (
            select(WfWorkflowDynamicRole)
            .where(
                WfWorkflowDynamicRole.role_key == role_key,
                WfWorkflowDynamicRole.del_flag == 0,
            )
            .limit(1)
        )
        role_record = (await db.execute(role_stmt)).scalar_one_or_none()
        if not role_record:
            logger.warning(f"[动态角色] 未找到角色定义 role_key={role_key}")
            return []

        role_id = role_record.role_id

        # 逻辑删除现有分配
        del_stmt = (
            update(WfEntityRoleAssignment)
            .where(
                WfEntityRoleAssignment.entity_type == entity_type,
                WfEntityRoleAssignment.entity_id == entity_id,
                WfEntityRoleAssignment.role_key == role_key,
                WfEntityRoleAssignment.del_flag == 0,
            )
            .values(del_flag=1, update_time=datetime.now())
        )
        await db.execute(del_stmt)

        # 创建新分配
        results = []
        for uid in user_ids:
            assignment = WfEntityRoleAssignment(
                entity_type=entity_type,
                entity_id=entity_id,
                role_id=role_id,
                role_key=role_key,
                user_id=uid,
                user_name=user_names.get(uid, ''),
                assigned_by=assigned_by,
                assigned_at=datetime.now(),
            )
            db.add(assignment)
            results.append({
                'user_id': uid,
                'user_name': user_names.get(uid, ''),
                'role_key': role_key,
            })

        await db.commit()
        logger.info(
            f"[动态角色] 更新角色人员: {entity_type}#{entity_id} "
            f"角色={role_key} → 用户ID={user_ids}"
        )

        # 同步角色人员到关联的分支子任务
        await self._sync_role_to_branch_tasks(
            db, entity_type, entity_id, role_key, user_ids, user_names
        )

        return results

    # ------------------------------------------------------------------
    # 角色人员同步到分支子任务
    # ------------------------------------------------------------------

    async def _sync_role_to_branch_tasks(
        self,
        db: AsyncSession,
        entity_type: str,
        entity_id: int,
        role_key: str,
        user_ids: list,
        user_names: dict,
    ) -> None:
        """
        角色人员变更后，将新人员同步到关联分支的子任务 assignee_ids，
        并向新分配的用户发送通知。
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            entity_id   (int)          : 实体ID
            role_key    (str)          : 角色标识
            user_ids    (list)         : 新的用户ID列表
            user_names  (dict)         : {user_id: user_name} 映射
        返回：
            None
        """
        try:
            # 查找该角色关联的分支节点ID
            role_stmt = select(WfWorkflowDynamicRole).where(
                WfWorkflowDynamicRole.role_key == role_key,
                WfWorkflowDynamicRole.del_flag == 0,
            ).limit(1)
            role_def = (await db.execute(role_stmt)).scalar_one_or_none()
            if not role_def or not role_def.node_id:
                return

            branch_node_id = role_def.node_id

            # 查找该分支关联的子任务
            task_stmt = select(PMTask).where(
                PMTask.requirement_id == entity_id,
                PMTask.workflow_branch_id == branch_node_id,
                PMTask.del_flag == 0,
            )
            tasks = (await db.execute(task_stmt)).scalars().all()
            if not tasks:
                return

            # 获取需求标题（用于通知）
            req_title = ''
            if entity_type == 'requirement':
                req_stmt = select(PMRequirement.title).where(
                    PMRequirement.req_id == entity_id
                )
                req_title = (await db.execute(req_stmt)).scalar_one_or_none() or ''

            new_assignee_json = json.dumps(user_ids) if user_ids else None

            for task in tasks:
                # 记录更新前的指派人，用于判断新增通知
                from backend_fastapi.core.utils import parse_ids_field
                old_ids = set(parse_ids_field(task.assignee_ids))
                new_ids = set(user_ids)

                task.assignee_ids = new_assignee_json
                task.update_by = 'system'

                # 向新增的指派人发送通知
                added_ids = new_ids - old_ids
                for uid in added_ids:
                    notification = SysNotification(
                        user_id=uid,
                        title='任务分配通知',
                        content=f'您被分配了任务「{task.title}」（所属需求：{req_title}）',
                        type='task_assign',
                        target_id=entity_id,
                        target_type='requirement',
                    )
                    db.add(notification)

                logger.info(
                    f"[角色同步] 更新子任务 {task.task_id} 的指派人: {user_ids}, "
                    f"新增通知: {added_ids or '无'}"
                )

            await db.commit()

        except Exception as e:
            logger.error(
                f"[角色同步] 同步角色人员到子任务异常: {entity_type}#{entity_id}, "
                f"角色={role_key}, 错误={e}",
                exc_info=True,
            )
