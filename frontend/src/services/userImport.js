import * as XLSX from 'xlsx'

const columns = ['用户名', '姓名', '角色', '状态', '学院', '系', '专业', '邮箱', '电话', '性别',
  'CET4成绩', 'CET6成绩', '绩点', '转换分数']

export function importOutcome({ success_count: ok, error_count: failed }) {
  if (!ok && !failed) return { level: 'warning', message: '没有可导入的数据行' }
  const counts = `成功 ${ok}，失败 ${failed}`
  if (!ok) return { level: 'error', message: '全部失败 · ' + counts }
  if (failed) return { level: 'warning', message: '部分成功 · ' + counts }
  return { level: 'success', message: '全部成功 · ' + counts }
}

export function userSheet(rows = []) {
  const headers = rows.length ? [...columns, '原行号', '错误列', '失败原因'] : columns
  const sheet = XLSX.utils.aoa_to_sheet([headers, ...rows.map(item => [
    ...columns.map(key => item.values[key] ?? ''), item.row, item.columns.join('、'), item.reason
  ])])
  sheet['!cols'] = headers.map(key => ({ wch: key === '失败原因' ? 48 : 18 }))
  return sheet
}

export function downloadUsers(rows = []) {
  const book = XLSX.utils.book_new()
  XLSX.utils.book_append_sheet(book, userSheet(rows), '用户')
  XLSX.writeFile(book, rows.length ? '用户导入失败行.xlsx' : '用户导入模板.xlsx')
}
