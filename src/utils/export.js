import service from '@/utils/request'
import { ElMessage } from 'element-plus'

/**
 * 通用服务端导出功能
 * 参数：
 *   url (string): 后端导出接口地址
 *   params (object): 查询参数
 *   filename (string): 导出文件名
 */
export async function exportData(url, params, filename = 'export.xlsx') {
  try {
    const response = await service({
      url: url,
      method: 'get',
      params: { ...params, export: 1 },
      responseType: 'blob'
    })
    
    // 检测后端返回 JSON（错误场景）
    if (response.type === 'application/json') {
        const reader = new FileReader()
        reader.onload = () => {
            const res = JSON.parse(reader.result)
            ElMessage.error(res.msg || '导出失败')
        }
        reader.readAsText(response)
        return
    }

    const blob = new Blob([response])
    const downloadUrl = window.URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = downloadUrl
    link.download = filename
    document.body.appendChild(link)
    link.click()
    document.body.removeChild(link)
    window.URL.revokeObjectURL(downloadUrl)
    ElMessage.success('导出成功')
  } catch (error) {
    console.error('导出失败:', error)
    ElMessage.error('导出失败')
  }
}

/**
 * 前端本地导出 Excel（基于当前列表数据和可见字段）
 * 将数据按照指定列配置转换为 CSV 格式并触发下载
 * 参数：
 *   data (Array): 列表数据数组
 *   columns (Array<{key, label, formatter}>): 列配置
 *     - key (string): 字段标识
 *     - label (string): 列中文名
 *     - formatter (Function|undefined): 可选的值格式化函数 (value, row) => string
 *   filename (string): 导出文件名（含扩展名）
 */
export function exportLocalData(data, columns, filename = '导出数据.csv') {
  if (!data || data.length === 0) {
    ElMessage.warning('暂无数据可导出')
    return
  }
  if (!columns || columns.length === 0) {
    ElMessage.warning('未配置导出列')
    return
  }

  // 构建表头行
  const header = columns.map(col => escapeCsvCell(col.label))
  // 构建数据行
  const rows = data.map(row => {
    return columns.map(col => {
      let val = row[col.key]
      if (typeof col.formatter === 'function') {
        val = col.formatter(val, row)
      }
      if (val === null || val === undefined) val = ''
      return escapeCsvCell(String(val))
    })
  })

  // 拼接 CSV 内容（添加 BOM 头以支持中文在 Excel 中正确显示）
  const BOM = '\uFEFF'
  const csvContent = BOM + [header.join(','), ...rows.map(r => r.join(','))].join('\n')

  // 触发浏览器下载
  const blob = new Blob([csvContent], { type: 'text/csv;charset=utf-8;' })
  const downloadUrl = window.URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = downloadUrl
  link.download = filename
  document.body.appendChild(link)
  link.click()
  document.body.removeChild(link)
  window.URL.revokeObjectURL(downloadUrl)
  ElMessage.success('导出成功')
}

/**
 * CSV 单元格转义：双引号包裹、内部双引号转义
 * 参数：str (string) - 原始单元格文本
 * 返回：string - 转义后的 CSV 单元格
 */
function escapeCsvCell(str) {
  if (str.includes(',') || str.includes('"') || str.includes('\n')) {
    return '"' + str.replace(/"/g, '""') + '"'
  }
  return str
}
