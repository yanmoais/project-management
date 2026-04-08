-- 为测试用例表添加独立的执行时间字段
-- 执行时间：仅在用例状态从"未执行"变更为其他状态时写入
-- 解决问题：之前使用 update_time 充当执行时间，导致新建且未执行的用例也显示"执行时间"

ALTER TABLE test_case ADD COLUMN executed_at DATETIME NULL DEFAULT NULL COMMENT '执行时间（首次状态变更时记录）' AFTER update_time;

-- 历史数据修补：已执行的用例（case_status != 0），将 update_time 回填为 executed_at
UPDATE test_case SET executed_at = update_time WHERE case_status != 0 AND executed_at IS NULL;
