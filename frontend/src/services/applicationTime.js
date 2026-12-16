// 系统设置返回的无偏移时间按北京时间解释，显式时区保留原意。
export function applicationDate(value) {
  const raw = String(value).trim().replace(' ', 'T')
  const iso = raw.length === 10 ? raw + 'T00:00:00' : raw
  return new Date(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(iso) ? iso : iso + '+08:00')
}

const clock = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23'
})

export function formatApplicationTime(value) {
  if (!value) return '尚未公布'
  const date = applicationDate(value)
  if (Number.isNaN(date.getTime())) return '日期暂不可用'
  const parts = Object.fromEntries(clock.formatToParts(date).map(p => [p.type, p.value]))
  return `${parts.year}年${parts.month}月${parts.day}日 ${parts.hour}:${parts.minute}（北京时间）`
}
