-- ================================================================
-- 发版计划与成本管理菜单及权限 DDL
-- 说明：向 sys_menu 表插入 发版计划 和 成本管理 菜单及其按钮权限，
--       并将权限赋予超级管理员 (role_id=1)
-- ================================================================

USE project_management_platform;

-- 获取 质量管理 菜单的 menu_id 作为父级 ID
SET @quality_menu_id = (SELECT menu_id FROM sys_menu WHERE menu_name = '质量管理' LIMIT 1);

-- ==========================================
-- 1. 插入【发版计划】菜单及按钮
-- ==========================================
INSERT INTO sys_menu (parent_id, menu_name, menu_type, path, component, is_frame, is_cache, menu_icon, menu_key, menu_sort, status, remark)
VALUES (@quality_menu_id, '发版计划', 'C', 'release', 'QualityMgt/ReleasePlanListView', 0, 0, 'el-icon-promotion', 'quality:release:list', 4, 1, '发版计划菜单');

SET @release_menu_id = LAST_INSERT_ID();

-- 插入发版计划的按钮权限
INSERT INTO sys_menu (parent_id, menu_name, menu_type, path, component, is_frame, is_cache, menu_icon, menu_key, menu_sort, status, remark)
VALUES 
(@release_menu_id, '发版查询', 'F', '', '', 0, 0, '', 'quality:release:query', 1, 1, '发版查询按钮'),
(@release_menu_id, '发版新增', 'F', '', '', 0, 0, '', 'quality:release:add', 2, 1, '发版新增按钮'),
(@release_menu_id, '发版修改', 'F', '', '', 0, 0, '', 'quality:release:edit', 3, 1, '发版修改按钮'),
(@release_menu_id, '发版删除', 'F', '', '', 0, 0, '', 'quality:release:remove', 4, 1, '发版删除按钮');

-- 将发版计划菜单及按钮权限赋予超级管理员
INSERT INTO sys_role_menu (role_id, menu_id)
SELECT 1, menu_id FROM sys_menu WHERE menu_key LIKE 'quality:release:%';

-- ==========================================
-- 2. 插入【成本管理】菜单及按钮
-- ==========================================
INSERT INTO sys_menu (parent_id, menu_name, menu_type, path, component, is_frame, is_cache, menu_icon, menu_key, menu_sort, status, remark)
VALUES (@quality_menu_id, '成本管理', 'C', 'cost', 'QualityMgt/CostMgtListView', 0, 0, 'el-icon-money', 'quality:cost:list', 5, 1, '成本管理菜单');

SET @cost_menu_id = LAST_INSERT_ID();

-- 插入成本管理的按钮权限
INSERT INTO sys_menu (parent_id, menu_name, menu_type, path, component, is_frame, is_cache, menu_icon, menu_key, menu_sort, status, remark)
VALUES 
(@cost_menu_id, '成本查询', 'F', '', '', 0, 0, '', 'quality:cost:query', 1, 1, '成本查询按钮'),
(@cost_menu_id, '成本新增', 'F', '', '', 0, 0, '', 'quality:cost:add', 2, 1, '成本新增按钮'),
(@cost_menu_id, '成本修改', 'F', '', '', 0, 0, '', 'quality:cost:edit', 3, 1, '成本修改按钮'),
(@cost_menu_id, '成本删除', 'F', '', '', 0, 0, '', 'quality:cost:remove', 4, 1, '成本删除按钮');

-- 将成本管理菜单及按钮权限赋予超级管理员
INSERT INTO sys_role_menu (role_id, menu_id)
SELECT 1, menu_id FROM sys_menu WHERE menu_key LIKE 'quality:cost:%';