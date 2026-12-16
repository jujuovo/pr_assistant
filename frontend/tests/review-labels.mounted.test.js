// @vitest-environment happy-dom
import { mount } from '@vue/test-utils'
import { expect, test } from 'vitest'

import ReviewTimeline from '../src/components/common/ReviewTimeline.vue'
import { eventLabel, reviewOutcome } from '../src/services/reviewPresentation.js'

// 后端给每条事件都盖上 review_stage，学生提交时该值为 1。
const submitEvents = [
  { action: 'created', review_stage: 1, actor: { name: '张三', role: 'student' }, created_at: '2026-11-29T03:24:00Z' },
  { action: 'attachments_added', review_stage: 1, actor: { name: '张三', role: 'student' }, created_at: '2026-11-29T03:24:00Z' },
  { action: 'submitted', review_stage: 1, actor: { name: '张三', role: 'student' }, created_at: '2026-11-29T03:24:00Z' }
]

test('学生自己的操作不会被标成一级审核', () => {
  const labels = submitEvents.map(eventLabel)
  expect(labels).toEqual(['创建材料', '添加附件', '提交审核'])
  expect(labels).not.toContain('一级审核')

  const wrapper = mount(ReviewTimeline, { props: { events: submitEvents } })
  const text = wrapper.text()
  expect(text).toContain('创建材料')
  expect(text).toContain('提交审核')
  expect(text).not.toContain('一级审核')
  // 标题要说明这里包含材料流转，而不只是审核
  expect(text).toContain('完整流转记录')
})

test('真正的审核事件仍显示所处阶段', () => {
  const events = [
    { action: 'stage_reviewed', review_stage: 1, decision: 'return', comment: '请补充证明' },
    { action: 'stage_reviewed', review_stage: 2, decision: 'approve' },
    { action: 'reviewed', review_stage: 3, decision: 'approve' }
  ]
  expect(events.map(eventLabel)).toEqual(['一级审核', '二级审核', '教师终审'])

  const wrapper = mount(ReviewTimeline, { props: { events } })
  expect(wrapper.text()).toContain('一级审核')
  expect(wrapper.text()).toContain('请补充证明')
})

test('没有 action 的历史事件回退到阶段名', () => {
  expect(eventLabel({ review_stage: 3 })).toBe('教师终审')
  expect(eventLabel({ action: 'some_future_action', review_stage: 2 })).toBe('材料操作')
  expect(eventLabel({})).toBe('审核')
})

test('审核结论按实际审核角色措辞', () => {
  const base = { decision: 'return', comment: '不通过' }
  expect(reviewOutcome({ ...base, actor: { role: 'reviewer_level1' } }).label).toBe('一级审核员未通过')
  expect(reviewOutcome({ ...base, actor: { role: 'reviewer_level2' } }).label).toBe('二级审核员未通过')
  expect(reviewOutcome({ ...base, actor: { role: 'teacher' } }).label).toBe('教师未通过')
  expect(reviewOutcome({ ...base, actor: { role: 'admin' } }).label).toBe('管理员未通过')
  // 缺 actor 的旧数据保持原措辞
  expect(reviewOutcome(base).label).toBe('教师未通过')
  expect(
    reviewOutcome({ decision: 'approve', actor: { role: 'reviewer_level1' } }).label
  ).toBe('一级审核员已通过')
  expect(reviewOutcome({ decision: 'unknown' })).toBeNull()
  expect(reviewOutcome(undefined)).toBeNull()
})
