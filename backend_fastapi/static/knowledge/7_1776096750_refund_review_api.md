退款审批接口说明
接口路径: POST /api/refund/review
核心字段: refund_id, decision, operator_remark
业务规则:
1. decision 只允许 approve 或 reject
2. 当 decision=approve 且 refund_amount > 1000 时, 必须要求二次审批
3. operator_remark 最大长度 200
4. 重复提交同一 refund_id 应返回幂等提示
5. 未登录调用必须返回 401
