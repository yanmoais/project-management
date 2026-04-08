-- ============================================================
-- 变更说明：
--   为 pm_release_requirement 表新增 is_primary 字段
--   用于标记该关联是否为当前主版本关联（1=是，0=历史版本关联）
--
-- 业务规则：
--   - 手动绑定需求到版本时：is_primary = 1
--   - 回滚操作时：
--       原版本中对应需求的关联记录批量置 is_primary = 0（降为历史记录）
--       新回滚版本的关联记录写入 is_primary = 1（成为主版本）
--   - 需求列表展示：只取 is_primary = 1 的发版计划名称，避免多版本堆叠显示
--   - 版本详情页：不受限制，展示所有关联需求（含 is_primary=0 历史记录）
--
-- 存量数据处理：
--   全部现有记录默认置为 1，与变更前展示行为保持一致
-- ============================================================

ALTER TABLE `pm_release_requirement`
    ADD COLUMN `is_primary` TINYINT(1) NOT NULL DEFAULT 1
        COMMENT '是否为主版本关联：1-是（当前主版本），0-否（历史版本，如已被回滚替代）'
    AFTER `remark`;

-- 存量数据全部标记为主版本（行为与变更前保持一致）
UPDATE `pm_release_requirement` SET `is_primary` = 1;
