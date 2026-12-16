// @vitest-environment happy-dom
import { flushPromises, mount } from '@vue/test-utils'
import { expect, test, vi } from 'vitest'
import Login from '../src/pages/common/login/Login.vue'
import Publication from '../src/pages/admin/rankings/RankingPublication.vue'
import api from '@/services/api.js'

const actions = vi.hoisted(() => ({ login: vi.fn(), resetPassword: vi.fn(), logout: vi.fn(), replace: vi.fn() }))
vi.mock('vue-router', () => ({ useRouter: () => ({ replace: actions.replace }) }))
vi.mock('@/stores/auth.js', () => ({ useAuthStore: () => ({ user: { faculty_id: 1 }, role: 'student', ...actions }) }))
vi.mock('@/stores/toast.js', () => ({ useToastStore: () => ({ error: vi.fn(), success: vi.fn() }) }))
vi.mock('@/services/api.js', () => ({ default: {
  getPublicSystemInfo: async () => ({ data: { applicationStartTime: '2026-01-01T00:00:00', applicationEndTime: '2026-12-31T07:59:00' } }),
  generateCaptcha: vi.fn(async () => ({ image: 'test', token: 'token' })),
  getFaculties: vi.fn(), getDepartmentsByFaculty: vi.fn(), getMajorsByDepartment: vi.fn(),
  getRecommendationCycles: vi.fn(), getMajorsAdmin: vi.fn()
} }))

test('only login and password reset are offered, with no signup data requests', async () => {
  const view = mount(Login, { global: { stubs: { FontAwesomeIcon: true, Footer: true } } })
  await flushPromises()
  expect(view.get('.logo img').attributes('src')).toBe('/images/logo(1).png')
  expect(view.text()).toContain('07:59（北京时间）')
  expect(view.text()).toContain('请使用管理员分发的账号登录')
  expect(view.text()).toContain('尚未收到账号，请联系管理员')
  for (const count of [3, 4]) {
    expect(view.text()).not.toContain('注册')
    expect(view.findAll('form')).toHaveLength(1)
    expect(view.find('select').exists()).toBe(false)
    const controls = view.findAll('form input')
    expect(controls).toHaveLength(count)
    for (const field of controls) {
      expect(view.get('label[for="' + field.element.id + '"]').text()).toBeTruthy()
    }
    const refresh = view.get('button[aria-label="刷新验证码"]')
    const before = api.generateCaptcha.mock.calls.length
    expect(refresh.attributes('type')).toBe('button')
    await refresh.trigger('click')
    await flushPromises()
    expect(api.generateCaptcha).toHaveBeenCalledTimes(before + 1)
    expect(view.text()).toContain('验证码已刷新')
    await view.get('.tab-link').trigger('click')
    await flushPromises()
  }
  expect(view.find('#loginForm-username').exists()).toBe(true)
  await view.get('.tab-link').trigger('click')
  await flushPromises()
  for (const [key, value] of Object.entries({
    username: 'person01', newPassword: 'test-new', confirmPassword: 'test-new', captcha: '1234'
  })) await view.get('#resetForm-' + key).setValue(value)
  await view.get('form').trigger('submit')
  await flushPromises()
  expect(actions.resetPassword).toHaveBeenCalledWith('person01', 'test-new', '1234', 'token')
  expect(view.find('#loginForm-username').exists()).toBe(true)
  expect(api.getFaculties).not.toHaveBeenCalled()
  expect(api.getDepartmentsByFaculty).not.toHaveBeenCalled()
  expect(api.getMajorsByDepartment).not.toHaveBeenCalled()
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
