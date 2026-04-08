# -*- coding: utf-8 -*-
"""
工作流引擎 — 核心服务层
负责工作流定义的增删改查、完整数据保存/加载、从模板创建工作流
"""

import logging
from datetime import datetime
from typing import Optional, List

from sqlalchemy import select, update, func, delete
from sqlalchemy.ext.asyncio import AsyncSession

from backend_fastapi.models.workflow_models import (
    WfWorkflowDefinition, WfWorkflowNode, WfWorkflowEdge,
    WfNodeTriggerCondition, WfWorkflowDynamicRole, WfWorkflowTemplate
)
from backend_fastapi.models.pm_models import PMProject

logger = logging.getLogger(__name__)


class WorkflowEngineService:
    """
    工作流引擎核心服务
    提供工作流定义、节点、连线、触发条件的 CRUD 操作，以及完整数据保存/加载
    """

    # ------------------------------------------------------------------
    # 工作流定义 CRUD
    # ------------------------------------------------------------------

    async def get_workflow_list(
        self,
        db: AsyncSession,
        filters: dict,
        page: int,
        page_size: int,
    ) -> dict:
        """
        获取工作流定义列表（分页+条件筛选）
        参数：
            db          (AsyncSession) : 异步数据库会话
            filters     (dict)         : 筛选条件，支持 scope_type/space_id/project_id/entity_type/is_active/keyword
            page        (int)          : 页码（从1开始）
            page_size   (int)          : 每页条数
        返回：
            dict: { total, list } 分页结果
        """
        conditions = [WfWorkflowDefinition.del_flag == 0]

        if filters.get('scope_type'):
            conditions.append(WfWorkflowDefinition.scope_type == filters['scope_type'])
        if filters.get('space_id'):
            conditions.append(WfWorkflowDefinition.space_id == filters['space_id'])
        if filters.get('project_id'):
            conditions.append(WfWorkflowDefinition.project_id == filters['project_id'])
        if filters.get('entity_type'):
            conditions.append(WfWorkflowDefinition.entity_type == filters['entity_type'])
        if filters.get('is_active') is not None:
            conditions.append(WfWorkflowDefinition.is_active == filters['is_active'])
        if filters.get('keyword'):
            kw = f"%{filters['keyword']}%"
            conditions.append(WfWorkflowDefinition.workflow_name.like(kw))

        # 查询总数
        count_stmt = select(func.count()).select_from(WfWorkflowDefinition).where(*conditions)
        total = (await db.execute(count_stmt)).scalar() or 0

        # 查询列表（分页）
        stmt = (
            select(WfWorkflowDefinition)
            .where(*conditions)
            .order_by(WfWorkflowDefinition.create_time.desc())
            .offset((page - 1) * page_size)
            .limit(page_size)
        )
        result = await db.execute(stmt)
        workflows = result.scalars().all()

        # 批量查询节点数、连线数
        workflow_ids = [w.workflow_id for w in workflows]
        wf_list = []
        if workflow_ids:
            # 节点统计
            node_count_stmt = (
                select(
                    WfWorkflowNode.workflow_id,
                    func.count(WfWorkflowNode.node_id).label('cnt')
                )
                .where(WfWorkflowNode.workflow_id.in_(workflow_ids), WfWorkflowNode.del_flag == 0)
                .group_by(WfWorkflowNode.workflow_id)
            )
            node_counts = {r[0]: r[1] for r in (await db.execute(node_count_stmt)).all()}

            # 连线统计
            edge_count_stmt = (
                select(
                    WfWorkflowEdge.workflow_id,
                    func.count(WfWorkflowEdge.edge_id).label('cnt')
                )
                .where(WfWorkflowEdge.workflow_id.in_(workflow_ids), WfWorkflowEdge.del_flag == 0)
                .group_by(WfWorkflowEdge.workflow_id)
            )
            edge_counts = {r[0]: r[1] for r in (await db.execute(edge_count_stmt)).all()}

            for w in workflows:
                d = w.to_dict()
                d['node_count'] = node_counts.get(w.workflow_id, 0)
                d['edge_count'] = edge_counts.get(w.workflow_id, 0)
                wf_list.append(d)
        else:
            wf_list = [w.to_dict() for w in workflows]

        return {'total': total, 'list': wf_list}

    async def get_workflow_by_id(self, db: AsyncSession, workflow_id: int) -> Optional[dict]:
        """
        根据ID获取工作流定义
        参数：
            db          (AsyncSession) : 异步数据库会话
            workflow_id (int)          : 工作流ID
        返回：
            dict | None: 工作流定义字典，不存在返回 None
        """
        stmt = select(WfWorkflowDefinition).where(
            WfWorkflowDefinition.workflow_id == workflow_id,
            WfWorkflowDefinition.del_flag == 0
        )
        result = await db.execute(stmt)
        wf = result.scalar_one_or_none()
        return wf.to_dict() if wf else None

    async def create_workflow(
        self, db: AsyncSession, data: dict, current_user: str
    ) -> dict:
        """
        创建工作流定义
        参数：
            db           (AsyncSession) : 异步数据库会话
            data         (dict)         : 工作流创建参数
            current_user (str)          : 当前操作用户
        返回：
            dict: 新创建的工作流定义字典
        """
        wf = WfWorkflowDefinition(
            workflow_name=data['workflow_name'],
            workflow_desc=data.get('workflow_desc'),
            entity_type=data.get('entity_type', 'requirement'),
            scope_type=data.get('scope_type', 'project'),
            space_id=data.get('space_id'),
            project_id=data.get('project_id'),
            template_id=data.get('template_id'),
            is_active=data.get('is_active', 1),
            version=1,
            create_by=current_user,
            update_by=current_user,
        )
        db.add(wf)
        await db.commit()
        await db.refresh(wf)
        logger.info(f"[工作流引擎] 创建工作流: {wf.workflow_name} (ID={wf.workflow_id})")
        return wf.to_dict()

    async def update_workflow(
        self, db: AsyncSession, data: dict, current_user: str
    ) -> Optional[dict]:
        """
        更新工作流定义
        参数：
            db           (AsyncSession) : 异步数据库会话
            data         (dict)         : 更新参数（必须包含 workflow_id）
            current_user (str)          : 当前操作用户
        返回：
            dict | None: 更新后的工作流定义字典
        """
        workflow_id = data['workflow_id']
        stmt = select(WfWorkflowDefinition).where(
            WfWorkflowDefinition.workflow_id == workflow_id,
            WfWorkflowDefinition.del_flag == 0
        )
        result = await db.execute(stmt)
        wf = result.scalar_one_or_none()
        if not wf:
            return None

        if data.get('workflow_name') is not None:
            wf.workflow_name = data['workflow_name']
        if data.get('workflow_desc') is not None:
            wf.workflow_desc = data['workflow_desc']
        if data.get('is_active') is not None:
            wf.is_active = data['is_active']
        wf.update_by = current_user

        await db.commit()
        await db.refresh(wf)
        logger.info(f"[工作流引擎] 更新工作流: {wf.workflow_name} (ID={wf.workflow_id})")
        return wf.to_dict()

    async def delete_workflow(
        self, db: AsyncSession, workflow_id: int, current_user: str
    ) -> bool:
        """
        逻辑删除工作流（同时逻辑删除关联的节点、连线、触发条件、动态角色）
        参数：
            db           (AsyncSession) : 异步数据库会话
            workflow_id  (int)          : 工作流ID
            current_user (str)          : 当前操作用户
        返回：
            bool: 是否删除成功
        """
        stmt = select(WfWorkflowDefinition).where(
            WfWorkflowDefinition.workflow_id == workflow_id,
            WfWorkflowDefinition.del_flag == 0
        )
        result = await db.execute(stmt)
        wf = result.scalar_one_or_none()
        if not wf:
            return False

        now = datetime.now()

        # 逻辑删除工作流定义
        wf.del_flag = 1
        wf.update_by = current_user
        wf.update_time = now

        # 物理删除关联节点（子表存在唯一约束含 del_flag，逻辑删除会产生唯一键冲突）
        await db.execute(
            delete(WfWorkflowNode)
            .where(WfWorkflowNode.workflow_id == workflow_id)
        )
        # 物理删除关联连线
        await db.execute(
            delete(WfWorkflowEdge)
            .where(WfWorkflowEdge.workflow_id == workflow_id)
        )
        # 物理删除触发条件
        await db.execute(
            delete(WfNodeTriggerCondition)
            .where(WfNodeTriggerCondition.workflow_id == workflow_id)
        )
        # 物理删除动态角色
        await db.execute(
            delete(WfWorkflowDynamicRole)
            .where(WfWorkflowDynamicRole.workflow_id == workflow_id)
        )

        await db.commit()
        logger.info(f"[工作流引擎] 删除工作流 ID={workflow_id}, 操作人={current_user}")
        return True

    # ------------------------------------------------------------------
    # 工作流完整数据保存/加载
    # ------------------------------------------------------------------

    async def get_workflow_full_data(self, db: AsyncSession, workflow_id: int) -> Optional[dict]:
        """
        获取工作流完整数据（定义+节点+连线+动态角色+触发条件）
        参数：
            db          (AsyncSession) : 异步数据库会话
            workflow_id (int)          : 工作流ID
        返回：
            dict | None: 完整工作流数据字典
        """
        # 查询工作流定义
        wf_stmt = select(WfWorkflowDefinition).where(
            WfWorkflowDefinition.workflow_id == workflow_id,
            WfWorkflowDefinition.del_flag == 0
        )
        wf = (await db.execute(wf_stmt)).scalar_one_or_none()
        if not wf:
            return None

        # 查询节点
        node_stmt = (
            select(WfWorkflowNode)
            .where(WfWorkflowNode.workflow_id == workflow_id, WfWorkflowNode.del_flag == 0)
            .order_by(WfWorkflowNode.sort_order)
        )
        nodes = (await db.execute(node_stmt)).scalars().all()

        # 查询连线
        edge_stmt = (
            select(WfWorkflowEdge)
            .where(WfWorkflowEdge.workflow_id == workflow_id, WfWorkflowEdge.del_flag == 0)
            .order_by(WfWorkflowEdge.sort_order)
        )
        edges = (await db.execute(edge_stmt)).scalars().all()

        # 查询动态角色
        role_stmt = (
            select(WfWorkflowDynamicRole)
            .where(WfWorkflowDynamicRole.workflow_id == workflow_id, WfWorkflowDynamicRole.del_flag == 0)
            .order_by(WfWorkflowDynamicRole.sort_order)
        )
        roles = (await db.execute(role_stmt)).scalars().all()

        # 查询触发条件
        condition_stmt = (
            select(WfNodeTriggerCondition)
            .where(WfNodeTriggerCondition.workflow_id == workflow_id, WfNodeTriggerCondition.del_flag == 0)
        )
        conditions = (await db.execute(condition_stmt)).scalars().all()

        return {
            'workflow': wf.to_dict(),
            'nodes': [n.to_dict() for n in nodes],
            'edges': [e.to_dict() for e in edges],
            'dynamic_roles': [r.to_dict() for r in roles],
            'trigger_conditions': [c.to_dict() for c in conditions],
        }

    async def save_workflow_full_data(
        self, db: AsyncSession, data: dict, current_user: str
    ) -> dict:
        """
        保存工作流完整数据（全量覆盖：先逻辑删除旧数据，再新建）
        参数：
            db           (AsyncSession) : 异步数据库会话
            data         (dict)         : { workflow_id, nodes, edges, dynamic_roles, trigger_conditions }
            current_user (str)          : 当前操作用户
        返回：
            dict: 保存后的完整工作流数据
        """
        workflow_id = data['workflow_id']
        now = datetime.now()

        # 验证工作流存在
        wf_stmt = select(WfWorkflowDefinition).where(
            WfWorkflowDefinition.workflow_id == workflow_id,
            WfWorkflowDefinition.del_flag == 0
        )
        wf = (await db.execute(wf_stmt)).scalar_one_or_none()
        if not wf:
            raise ValueError(f"工作流 ID={workflow_id} 不存在")

        # 版本号递增
        wf.version = (wf.version or 0) + 1
        wf.update_by = current_user
        wf.update_time = now

        # 逻辑删除旧数据
        await db.execute(
            update(WfWorkflowNode)
            .where(WfWorkflowNode.workflow_id == workflow_id, WfWorkflowNode.del_flag == 0)
            .values(del_flag=1, update_time=now)
        )
        await db.execute(
            update(WfWorkflowEdge)
            .where(WfWorkflowEdge.workflow_id == workflow_id, WfWorkflowEdge.del_flag == 0)
            .values(del_flag=1, update_time=now)
        )
        await db.execute(
            update(WfNodeTriggerCondition)
            .where(WfNodeTriggerCondition.workflow_id == workflow_id, WfNodeTriggerCondition.del_flag == 0)
            .values(del_flag=1, update_time=now)
        )
        await db.execute(
            update(WfWorkflowDynamicRole)
            .where(WfWorkflowDynamicRole.workflow_id == workflow_id, WfWorkflowDynamicRole.del_flag == 0)
            .values(del_flag=1, update_time=now)
        )

        # 新增节点（需记录临时key到新node_id的映射，供连线引用）
        temp_key_to_node_id = {}
        for node_data in data.get('nodes', []):
            node = WfWorkflowNode(
                workflow_id=workflow_id,
                node_key=node_data['node_key'],
                node_name=node_data['node_name'],
                node_type=node_data.get('node_type', 'normal'),
                node_category=node_data.get('node_category', 'active'),
                parent_group_id=None,  # 第一轮先置空，后面回填
                sort_order=node_data.get('sort_order', 0),
                position_x=node_data.get('position_x', 0),
                position_y=node_data.get('position_y', 0),
                node_config=node_data.get('node_config'),
            )
            db.add(node)
            await db.flush()
            temp_key_to_node_id[node_data['node_key']] = node.node_id

        # 回填分支节点的 parent_group_id
        for node_data in data.get('nodes', []):
            parent_key = node_data.get('parent_group_key')
            if parent_key and parent_key in temp_key_to_node_id:
                node_id = temp_key_to_node_id[node_data['node_key']]
                await db.execute(
                    update(WfWorkflowNode)
                    .where(WfWorkflowNode.node_id == node_id)
                    .values(parent_group_id=temp_key_to_node_id[parent_key])
                )

        # 新增连线
        for edge_data in data.get('edges', []):
            # 同时支持 source_node_key/target_node_key（前端编辑器输出）和 source/target（兼容旧格式）以及直接的 source_node_id/target_node_id
            source_id = (
                edge_data.get('source_node_id')
                or temp_key_to_node_id.get(edge_data.get('source_node_key'))
                or temp_key_to_node_id.get(edge_data.get('source'))
            )
            target_id = (
                edge_data.get('target_node_id')
                or temp_key_to_node_id.get(edge_data.get('target_node_key'))
                or temp_key_to_node_id.get(edge_data.get('target'))
            )
            if not source_id or not target_id:
                logger.warning(f"[工作流引擎] 连线创建跳过，找不到节点: {edge_data}")
                continue
            edge = WfWorkflowEdge(
                workflow_id=workflow_id,
                source_node_id=source_id,
                target_node_id=target_id,
                edge_label=edge_data.get('edge_label') or edge_data.get('label'),
                edge_type=edge_data.get('edge_type', 'normal'),
                sort_order=edge_data.get('sort_order', 0),
            )
            db.add(edge)

        # 新增动态角色（同一工作流中 role_key 全局唯一，对重复 role_key 取首次出现，避免触发唯一键约束）
        seen_role_keys: set = set()
        for role_data in data.get('dynamic_roles', []):
            if role_data['role_key'] in seen_role_keys:
                logger.debug(f"[工作流引擎] 跳过重复角色: role_key={role_data['role_key']}")
                continue
            seen_role_keys.add(role_data['role_key'])
            node_id = None
            if role_data.get('node_id'):
                node_id = role_data['node_id']
            elif role_data.get('node_key') and role_data['node_key'] in temp_key_to_node_id:
                node_id = temp_key_to_node_id[role_data['node_key']]
            role = WfWorkflowDynamicRole(
                workflow_id=workflow_id,
                node_id=node_id,
                role_key=role_data['role_key'],
                role_name=role_data['role_name'],
                role_type=role_data.get('role_type', 'branch'),
                is_required=role_data.get('is_required', 0),
                sort_order=role_data.get('sort_order', 0),
            )
            db.add(role)

        # 新增触发条件
        for cond_data in data.get('trigger_conditions', []):
            node_id = cond_data.get('node_id') or temp_key_to_node_id.get(cond_data.get('node_key'))
            target_id = cond_data.get('target_node_id') or temp_key_to_node_id.get(cond_data.get('target_node_key'))
            if not node_id:
                continue
            condition = WfNodeTriggerCondition(
                node_id=node_id,
                workflow_id=workflow_id,
                condition_type=cond_data['condition_type'],
                condition_config=cond_data.get('condition_config') or cond_data.get('config', {}),
                auto_transition=cond_data.get('auto_transition', 1),
                target_node_id=target_id,
            )
            db.add(condition)

        await db.commit()
        logger.info(f"[工作流引擎] 完整保存工作流 ID={workflow_id}, 版本={wf.version}")

        # 返回最新完整数据
        return await self.get_workflow_full_data(db, workflow_id)

    # ------------------------------------------------------------------
    # 从模板创建工作流
    # ------------------------------------------------------------------

    async def create_from_template(
        self, db: AsyncSession, data: dict, current_user: str
    ) -> dict:
        """
        从预设模板创建工作流（一键套用）
        参数：
            db           (AsyncSession) : 异步数据库会话
            data         (dict)         : { template_id, workflow_name, scope_type, space_id, project_id, entity_type }
            current_user (str)          : 当前操作用户
        返回：
            dict: 创建后的完整工作流数据
        """
        template_id = data['template_id']
        tmpl_stmt = select(WfWorkflowTemplate).where(
            WfWorkflowTemplate.template_id == template_id,
            WfWorkflowTemplate.del_flag == 0
        )
        tmpl = (await db.execute(tmpl_stmt)).scalar_one_or_none()
        if not tmpl:
            raise ValueError(f"模板 ID={template_id} 不存在")

        # 创建工作流定义
        wf_data = {
            'workflow_name': data['workflow_name'],
            'workflow_desc': data.get('workflow_desc') or tmpl.template_desc,
            'entity_type': data.get('entity_type', tmpl.entity_type),
            'scope_type': data.get('scope_type', 'project'),
            'space_id': data.get('space_id'),
            'project_id': data.get('project_id'),
            'template_id': template_id,
        }
        wf_dict = await self.create_workflow(db, wf_data, current_user)

        # 使用模板数据保存全量节点/连线/角色/条件
        template_data = tmpl.template_data or {}
        full_data = {
            'workflow_id': wf_dict['workflow_id'],
            'nodes': template_data.get('nodes', []),
            'edges': template_data.get('edges', []),
            'dynamic_roles': template_data.get('dynamic_roles', []),
            'trigger_conditions': template_data.get('trigger_conditions', []),
        }

        return await self.save_workflow_full_data(db, full_data, current_user)

    # ------------------------------------------------------------------
    # 模板 CRUD
    # ------------------------------------------------------------------

    async def get_template_list(self, db: AsyncSession, entity_type: Optional[str] = None) -> list:
        """
        获取工作流模板列表
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str | None)   : 按实体类型筛选
        返回：
            list: 模板字典列表
        """
        conditions = [WfWorkflowTemplate.del_flag == 0]
        if entity_type:
            conditions.append(WfWorkflowTemplate.entity_type == entity_type)

        stmt = (
            select(WfWorkflowTemplate)
            .where(*conditions)
            .order_by(WfWorkflowTemplate.sort_order)
        )
        result = await db.execute(stmt)
        return [t.to_dict() for t in result.scalars().all()]

    async def get_template_by_id(self, db: AsyncSession, template_id: int) -> Optional[dict]:
        """
        根据ID获取模板详情
        参数：
            db          (AsyncSession) : 异步数据库会话
            template_id (int)          : 模板ID
        返回：
            dict | None: 模板字典
        """
        stmt = select(WfWorkflowTemplate).where(
            WfWorkflowTemplate.template_id == template_id,
            WfWorkflowTemplate.del_flag == 0
        )
        result = await db.execute(stmt)
        tmpl = result.scalar_one_or_none()
        return tmpl.to_dict() if tmpl else None

    # ------------------------------------------------------------------
    # 查找项目可用的工作流（级联查找逻辑）
    # ------------------------------------------------------------------

    async def resolve_workflow_for_entity(
        self,
        db: AsyncSession,
        entity_type: str,
        project_id: Optional[int] = None,
        space_id: Optional[int] = None,
    ) -> Optional[dict]:
        """
        按 project → space → system 级联查找可用的工作流定义
        参数：
            db          (AsyncSession) : 异步数据库会话
            entity_type (str)          : 实体类型
            project_id  (int | None)   : 项目ID
            space_id    (int | None)   : 项目空间ID
        返回：
            dict | None: 找到的工作流定义字典
        """
        # 优先查找项目级
        if project_id:
            stmt = select(WfWorkflowDefinition).where(
                WfWorkflowDefinition.entity_type == entity_type,
                WfWorkflowDefinition.scope_type == 'project',
                WfWorkflowDefinition.project_id == project_id,
                WfWorkflowDefinition.is_active == 1,
                WfWorkflowDefinition.del_flag == 0,
            ).limit(1)
            wf = (await db.execute(stmt)).scalar_one_or_none()
            if wf:
                return wf.to_dict()

            # 项目级未找到且未传入 space_id，自动查询项目所属空间
            if not space_id:
                proj_stmt = select(PMProject.space_id).where(
                    PMProject.project_id == project_id
                ).limit(1)
                proj_space = (await db.execute(proj_stmt)).scalar_one_or_none()
                if proj_space:
                    space_id = proj_space

        # 查找空间级
        if space_id:
            stmt = select(WfWorkflowDefinition).where(
                WfWorkflowDefinition.entity_type == entity_type,
                WfWorkflowDefinition.scope_type == 'space',
                WfWorkflowDefinition.space_id == space_id,
                WfWorkflowDefinition.is_active == 1,
                WfWorkflowDefinition.del_flag == 0,
            ).limit(1)
            wf = (await db.execute(stmt)).scalar_one_or_none()
            if wf:
                return wf.to_dict()

        # 查找系统预设
        stmt = select(WfWorkflowDefinition).where(
            WfWorkflowDefinition.entity_type == entity_type,
            WfWorkflowDefinition.scope_type == 'system',
            WfWorkflowDefinition.is_active == 1,
            WfWorkflowDefinition.del_flag == 0,
        ).limit(1)
        wf = (await db.execute(stmt)).scalar_one_or_none()
        return wf.to_dict() if wf else None
