-- 修改 pm_defect 表 description 列类型为 LONGTEXT
-- 原因：用户在缺陷描述中粘贴 Base64 编码图片，数据量超过 TEXT 类型 65535 字节限制
-- 日期：2026-03-31

ALTER TABLE pm_defect MODIFY COLUMN description LONGTEXT;
