// @vitest-environment happy-dom
import { flushPromises, mount } from '@vue/test-utils'
import { afterEach, beforeEach, expect, test, vi } from 'vitest'
import { createPinia, setActivePinia } from 'pinia'
import Login from '../src/pages/common/login/Login.vue'
import Profile from '../src/pages/common/profile/Profile.vue'
import UserManagement from '../src/pages/admin/users/UserManagement.vue'
import { useAuthStore } from '../src/stores/auth'
import { useToastStore } from '../src/stores/toast'

const replace = vi.hoisted(() => vi.fn())
vi.mock('vue-router', () => ({ useRouter: () => ({ replace }) }))

let wrapper, calls, info
beforeEach(() => {
  setActivePinia(createPinia())
  replace.mockReset()
  calls = []
  info = () => Response.json({ data: { status: '正常运行', applicationState: 'open' } })
  vi.stubGlobal('fetch', vi.fn(async (url, options = {}) => {
    calls.push([url, options.body && JSON.parse(options.body)])
    if (url === '/api/public/system-info') return info()
    if (url === '/api/generate-captcha') return Response.json({ token: 'image-token', image: 'abc' })
    if (url.endsWith('/faculties')) return Response.json({ faculties: [{ id: 1, name: '学院' }] })
    if (url.includes('/departments')) return Response.json({ departments: [{ id: 1, name: '系' }] })
    if (url.includes('/majors')) return Response.json({ majors: [{ id: 1, name: '专业' }] })
    if (url.includes('/admin/users?')) return Response.json({
      users: [{ id: 2, name: '用户', username: 'admin02', role: 'admin', email: 'user@example.org' }],
      total: 1, pages: 1
    })
    if (url === '/api/user/profile') return Response.json({
      user: { username: 'abc01', role: 'teacher', email: 'changed@example.org' }
    })
    if (url === '/api/admin/system-settings') return Response.json({ settings: {} })
    if (url === '/api/login') return Response.json({ user: { username: 'S0001', role: 'student' } })
    return Response.json({ message: '成功' })
  }))
})
afterEach(() => {
  wrapper?.unmount()
  vi.unstubAllGlobals()
  localStorage.clear()
  useToastStore().clearAllToasts()
})

async function open() {
  wrapper = mount(Login, { global: { stubs: { FontAwesomeIcon: true, Footer: true } } })
  await flushPromises()
}

async function submit(values) {
  const fields = wrapper.findAll('form input')
  for (const [index, value] of values.entries()) await fields[index].setValue(value)
  await wrapper.get('form').trigger('submit')
  await flushPromises()
}

test.each(['network', 'http', 'error body', 'slow', 'closed'])('login survives %s system information', async (mode) => {
  info = () => {
    if (mode === 'network') throw new Error('断网')
    if (mode === 'http') return Response.json({ message: '服务异常' }, { status: 500 })
    if (mode === 'error body') return Response.json({ code: 500, data: null })
    if (mode === 'slow') return new Promise(() => {})
    return Response.json({ data: { applicationState: 'closed' } })
  }
  await open()
  await submit(['S0001', 'password', 'abcd'])
  expect(useAuthStore().isAuthenticated).toBe(true)
  expect(replace).toHaveBeenCalledWith('/student')
  expect(calls.some(([url]) => url === '/api/logout')).toBe(false)
  expect(useToastStore().toasts[0].message).toContain(mode === 'closed' ? '已结束' : '暂不可用')
})

test('a confirmed maintenance notice still blocks students', async () => {
  info = () => Response.json({ data: { status: '维护中' } })
  await open()
  await submit(['S0001', 'password', 'abcd'])
  expect(useAuthStore().isAuthenticated).toBe(false)
  expect(replace).not.toHaveBeenCalled()
})

test('public registration submits the student role without a staff role selector', async () => {
  await open()
  await wrapper.findAll('.tab-link')[1].trigger('click')
  expect(wrapper.get('form.register-form').findAll('select')).toHaveLength(3)
  expect(wrapper.find('option[value="teacher"]').exists()).toBe(false)
  for (const select of wrapper.findAll('form select')) {
    await select.setValue('1')
    await flushPromises()
  }
  await submit(['S12345', '新同学', 'password', 'password', 'abcd'])
  expect(calls).toContainEqual(['/api/register', expect.objectContaining({ role: 'student' })])
  expect(wrapper.get('.tab-btn').text()).toBe('账号登录')
})

test('a change to the recovery email asks for the current password', async () => {
  useAuthStore().user = { username: 'abc01', role: 'teacher', email: 'old@example.org' }
  wrapper = mount(Profile, { global: { stubs: { FontAwesomeIcon: true } } })
  await flushPromises()
  await wrapper.get('.page-title button').trigger('click')
  expect(wrapper.find('#recovery-password').exists()).toBe(false)
  await wrapper.get('input[type="email"]').setValue('changed@example.org')
  await wrapper.get('#recovery-password').setValue('example')
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(calls).toContainEqual(['/api/user/profile', expect.objectContaining({
    currentPassword: 'example', email: 'changed@example.org'
  })])
  expect(wrapper.find('#recovery-password').exists()).toBe(false)
})

test('staff recovery needs manual approval and never sends a replacement password', async () => {
  const auth = useAuthStore()
  auth.user = { id: 1, username: 'admin01', role: 'admin' }
  auth.isAuthenticated = true
  vi.stubGlobal('confirm', vi.fn().mockReturnValueOnce(false).mockReturnValueOnce(true))
  wrapper = mount(UserManagement, { global: { stubs: { FontAwesomeIcon: true } } })
  await flushPromises()
  const action = wrapper.get('button[title*="核验身份"]')
  await action.trigger('click')
  expect(calls.some(([url]) => url.endsWith('reset-password'))).toBe(false)
  await action.trigger('click')
  await flushPromises()
  expect(calls).toContainEqual(['/api/admin/users/2/reset-password', { approve: true }])
})

test('the image challenge only requests an email, and a separate code is needed to reset', async () => {
  await open()
  await wrapper.get('.tab-link').trigger('click')
  await flushPromises()
  await submit(['S0001', 'abcd'])
  expect(calls).toContainEqual(['/api/reset-password/code', {
    username: 'S0001', captcha: 'abcd', captchaToken: 'image-token'
  }])
  await submit(['S0001', '12', 'pass1234', 'pass1234'])
  expect(calls.some(([path]) => path === '/api/reset-password')).toBe(false)
  await submit(['S0001', '00123456', 'pass1234', 'pass1234'])
  expect(calls).toContainEqual(['/api/reset-password', {
    username: 'S0001', emailCode: '00123456', newPassword: 'pass1234'
  }])
  expect(wrapper.get('.tab-btn').text()).toBe('账号登录')
})
