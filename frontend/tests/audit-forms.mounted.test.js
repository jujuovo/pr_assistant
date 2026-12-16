// @vitest-environment happy-dom
import { flushPromises, mount } from '@vue/test-utils'
import { expect, test, vi } from 'vitest'
import Login from '../src/pages/common/login/Login.vue'
import Publication from '../src/pages/admin/rankings/RankingPublication.vue'
import api from '@/services/api.js'

const actions = vi.hoisted(() => ({ login: vi.fn(), logout: vi.fn(), replace: vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({ replace: actions.replace }) }))
vi.mock('@/stores/auth.js', () => ({ useAuthStore: () => ({ user: { faculty_id: 1 }, role: 'student', ...actions }) }))
vi.mock('@/stores/toast.js', () => ({ useToastStore: () => ({ error: vi.fn() }) }))
vi.mock('@/services/api.js', () => ({ default: {
  getPublicSystemInfo: async () => ({ data: { applicationStartTime: '2026-01-01T00:00:00', applicationEndTime: '2026-12-31T07:59:00' } }),
  generateCaptcha: vi.fn(async () => ({ image: 'test', token: 'token' })),
  getFaculties: async () => ({ faculties: [{ id: 1, name: '信息学院' }] }),
  getDepartmentsByFaculty: async () => ({ departments: [{ id: 2, name: '软件系' }] }),
  getRecommendationCycles: vi.fn(), getMajorsAdmin: vi.fn()
} }))

test('registration labels, native captcha button and role changes retain applicable fields', async () => {
  const view = mount(Login, { global: { stubs: { FontAwesomeIcon: true, Footer: true } } })
  await flushPromises()
  expect(view.text()).toContain('07:59（北京时间）')
  await view.findAll('a').find(link => link.text() === '注册账号').trigger('click')
  await flushPromises()
  const role = view.get('#registerForm-role')
  await role.setValue('student')
  await view.get('#registerForm-facultyId').setValue('1')
  await flushPromises()
  const controls = view.findAll('form input, form select')
  expect(controls).toHaveLength(9)
  for (const field of controls) expect(view.get('label[for="' + field.element.id + '"]').text()).toBeTruthy()
  const refresh = view.get('button[aria-label="刷新验证码"]')
  const before = api.generateCaptcha.mock.calls.length
  expect(refresh.attributes('type')).toBe('button')
  await refresh.trigger('click')
  await flushPromises()
  expect(api.generateCaptcha).toHaveBeenCalledTimes(before + 1)
  expect(view.text()).toContain('验证码已刷新')
  await role.setValue('teacher')
  expect(view.find('#registerForm-departmentId').exists()).toBe(false)
  await role.setValue('student')
  await flushPromises()
  expect(view.get('#registerForm-facultyId').element.value).toBe('1')
  expect(view.get('#registerForm-departmentId').text()).toContain('软件系')
  view.unmount()
})

test('ranking choices explain each unavailable state and disambiguate identical names', async () => {
  api.getRecommendationCycles.mockRejectedValueOnce(new Error('读取失败'))
    .mockResolvedValueOnce({ items: [] }).mockResolvedValue({ items: [{ cycle_code: 2028, status: 'active' }] })
  api.getMajorsAdmin.mockResolvedValue({ majors: [] })
  const view = mount(Publication, { global: { stubs: {
    RouterLink: { template: '<a><slot /></a>' },
    RankingBatch: { template: '<section><slot name="before" /></section>' }, RankingExport: true
  } } })
  expect(view.text()).toContain('正在加载')
  await flushPromises()
  await view.get('[role="alert"] button').trigger('click')
  await flushPromises()
  expect(view.text()).toContain('暂无推免周期')
  expect(view.text()).toContain('暂无专业')
  api.getMajorsAdmin.mockResolvedValue({ majors: [1, 2].map(id => ({ id, name: '软件工程', department_name: id + '系' })) })
  await view.get('[role="status"] button').trigger('click')
  await flushPromises()
  expect(view.text()).toContain('软件工程 · 1系 · 专业 ID 1')
  expect(view.text()).toContain('软件工程 · 2系 · 专业 ID 2')
  view.unmount()
})

test.each([-1, 0, 1])('student login boundary at Beijing deadline plus %i ms', async delta => {
  vi.useFakeTimers({ toFake: ['Date'] })
  vi.setSystemTime(Date.UTC(2026, 11, 30, 23, 59) + delta)
  actions.replace.mockClear()
  actions.logout.mockClear()
  const view = mount(Login, { global: { stubs: { FontAwesomeIcon: true, Footer: true } } })
  try {
    await flushPromises()
    await view.get('#loginForm-captcha').setValue('1234')
    await view.get('form').trigger('submit')
    await flushPromises()
    expect(actions.logout).toHaveBeenCalledTimes(delta > 0 ? 1 : 0)
    expect(actions.replace).toHaveBeenCalledTimes(delta > 0 ? 0 : 1)
  } finally {
    view.unmount()
    vi.useRealTimers()
  }
})
