import test from 'node:test'
import assert from 'node:assert/strict'
import { utils } from 'xlsx'
import { applicationDate, formatApplicationTime } from '../src/services/applicationTime.js'
import { importOutcome, userSheet } from '../src/services/userImport.js'

test('Shanghai time preserves offsets and midnight independently of browser zone', () => {
  for (const date of ['2026-12-31T07:59:00', '2026-12-30T23:59:00Z', '2026-12-30T18:59:00-05:00']) {
    assert.equal(formatApplicationTime(date), '2026年12月31日 07:59（北京时间）')
  }
  assert.equal(applicationDate('2026-12-31 07:59:00').getTime(), Date.UTC(2026, 11, 30, 23, 59))
  assert.match(formatApplicationTime('2026-12-31'), /00:00/)
  assert.equal(formatApplicationTime(null), '尚未公布')
  assert.equal(formatApplicationTime('invalid'), '日期暂不可用')
})

test('partial and empty imports never announce full success', () => {
  for (const [success_count, error_count, level] of [[1, 1, 'warning'], [0, 1, 'error'], [1, 0, 'success'], [0, 0, 'warning']]) {
    assert.equal(importOutcome({ success_count, error_count }).level, level)
  }
  const headers = utils.sheet_to_json(userSheet(), { header: 1 })[0]
  assert.deepEqual(headers.slice(0, 4), ['用户名', '姓名', '角色', '状态'])
  const rows = utils.sheet_to_json(userSheet([{ row: 3, columns: ['姓名'], reason: '请填写姓名',
    values: { 用户名: '00123', 密码: 'excluded' } }]))
  assert.equal(rows.length, 1)
  assert.equal(rows[0].用户名, '00123')
  assert.equal(rows[0].原行号, 3)
  assert.equal(rows[0].错误列, '姓名')
  assert.ok(!('密码' in rows[0]))
})
