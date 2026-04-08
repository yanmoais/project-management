/**
 * 转单确认弹窗 — 公共组合式函数
 *
 * 功能：统一封装成员字段变更时的转单确认逻辑，弹出确认弹窗并收集转单说明
 *
 * 使用示例：
 *   const { confirmTransfer } = useTransferConfirm()
 *   const { confirmed, remark } = await confirmTransfer({
 *     fieldLabel: '负责人',
 *     oldName: '张三',
 *     newName: '李四'
 *   })
 */
import { ElMessageBox } from 'element-plus'

/**
 * 转单确认组合式函数
 * 返回：
 *   { confirmTransfer } - 转单确认方法
 */
export function useTransferConfirm() {
  /**
   * 弹出转单确认弹窗，收集转单说明
   * 参数：
   *   options (Object): 配置项
   *     - fieldLabel (string): 字段中文名称（如 "负责人"、"开发人员"）
   *     - oldName    (string): 原负责人姓名（可选，为空则视为新分配）
   *     - newName    (string): 新负责人姓名
   * 返回：
   *   Promise<{ confirmed: boolean, remark: string }>
   *     - confirmed: 用户是否确认转交
   *     - remark:    转单说明文本（用户取消时为空字符串）
   */
  const confirmTransfer = async ({ fieldLabel = '负责人', oldName = '未分配', newName = '' } = {}) => {
    try {
      const { value: remark } = await ElMessageBox.prompt(
        `确认将「${fieldLabel}」从 ${oldName} 变更为 ${newName}？`,
        '转单确认',
        {
          inputPlaceholder: '请输入转单说明（选填）',
          inputType: 'textarea',
          confirmButtonText: '确认转交',
          cancelButtonText: '取消',
          inputValidator: () => true
        }
      )
      return { confirmed: true, remark: remark || '' }
    } catch {
      // 用户点击取消或关闭弹窗
      return { confirmed: false, remark: '' }
    }
  }

  return { confirmTransfer }
}
