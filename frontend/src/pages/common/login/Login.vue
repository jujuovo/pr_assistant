<template>
  <div class="login-page">
    <!-- 简化背景效果 -->
    <div class="background-container">
      <div class="background-blur"></div>
      <div class="background-overlay"></div>
    </div>

    <div class="login-container">
      <!-- 合并后的登录内容区域 -->
      <div class="login-content">
        <!-- 左侧信息显示区域 - 优化后 -->
        <div class="info-panel">
          <div class="info-content">
            <div class="logo-area">
              <div class="logo">
                <img :src="logoUrl" alt="系统logo" style="width: 260px; height: 60px" />
              </div>
              <div class="logo-text">
                <span class="system-name">推免加分系统</span>
                <span class="auth-title">厦门大学</span>
              </div>
            </div>

            <div class="welcome-content">
              <h1 class="welcome-title">欢迎使用推免加分系统</h1>
              <p class="welcome-subtitle">便捷的在线申请平台</p>
              <p class="welcome-subtitle">助您顺利完成推免加分申请流程</p>

              <!-- 优化时间信息卡片 -->
              <div class="time-card">
                <div class="time-header">
                  <div class="time-icon">
                    <font-awesome-icon :icon="['fas', 'calendar-check']" />
                  </div>
                  <div class="time-header-text">
                    <div class="time-title">推免申请开放时间</div>
                    <div class="time-subtitle">请在规定时间内完成申请</div>
                  </div>
                </div>
                <div class="time-dates">
                  <div class="time-item">
                    <div class="time-item-icon">
                      <font-awesome-icon :icon="['fas', 'hourglass-start']" />
                    </div>
                    <div class="time-item-content">
                      <div class="time-label">开放时间</div>
                      <div class="time-value">
                        {{ applicationTimeStart }}
                        <div v-if="settingsLoading" class="loading-spinner-small"></div>
                      </div>
                    </div>
                  </div>
                  <div class="time-item">
                    <div class="time-item-icon">
                      <font-awesome-icon :icon="['fas', 'hourglass-end']" />
                    </div>
                    <div class="time-item-content">
                      <div class="time-label">截止时间</div>
                      <div class="time-value">
                        {{ applicationTimeEnd }}
                        <div v-if="settingsLoading" class="loading-spinner-small"></div>
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </div>

        <!-- 右侧登录区域 -->
        <div class="login-box">
          <div class="login-header">
            <h2 class="login-title">统一身份认证</h2>
            <p class="login-subtitle">{{ activeTab === 'login' ? '请使用管理员分发的账号登录' : '请输入已有账号的学号或工号，设置新密码' }}</p>
          </div>

          <h3 class="form-title">{{ activeTab === 'login' ? '账号登录' : '密码重置' }}</h3>

          <div class="form-container">
            <span class="login-sr" role="status">{{ captchaStatus }}</span>
            <!-- 登录表单 -->
            <form v-if="activeTab === 'login'" class="login-form" @submit.prevent="handleLogin">
              <div class="input-group">
                <font-awesome-icon :icon="['fas', 'user']" class="input-icon" />
                <label class="login-sr" for="loginForm-username">学号或工号</label>
                <input id="loginForm-username"
                  type="text"
                  v-model="loginForm.username"
                  placeholder="请输入学号/工号"
                  required
                />
              </div>
              <div class="input-group">
                <font-awesome-icon :icon="['fas', 'lock']" class="input-icon" />
                <label class="login-sr" for="loginForm-password">密码</label>
                <input id="loginForm-password"
                  type="password"
                  v-model="loginForm.password"
                  placeholder="请输入密码"
                  required
                />
              </div>
              <div class="input-group captcha-group">
                <div style="display: flex; align-items: center; gap: 10px; width: 100%">
                  <div style="flex: 1; position: relative">
                    <font-awesome-icon :icon="['fas', 'shield-alt']" class="input-icon" />
                    <label class="login-sr" for="loginForm-captcha">验证码</label>
                    <input id="loginForm-captcha"
                      type="text"
                      v-model="loginForm.captcha"
                      placeholder="请输入验证码"
                      required
                    />
                  </div>
                  <div style="position: relative; display: inline-block">
                    <button type="button" class="captcha-refresh" aria-label="刷新验证码"
                      :aria-busy="captchaLoading" @click="refreshCaptcha">
                      <img :src="captchaImage" alt="验证码" />
                    </button>
                    <div v-if="captchaLoading" class="captcha-loading-overlay">
                      <div class="loading-spinner-small" style="width: 20px; height: 20px"></div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="form-actions">
                <div class="links-container">
                  <a href="#" class="tab-link" @click.prevent="switchTab('forgot')"> 忘记密码？ </a>
                </div>
                <button type="submit" class="login-btn" :class="{ loading }" :disabled="loading">
                  <span class="btn-text">登录</span>
                  <div class="btn-loading">
                    <font-awesome-icon :icon="['fas', 'spinner']" spin />
                  </div>
                </button>
              </div>
            </form>

            <!-- 忘记密码表单 -->
            <form
              v-else-if="activeTab === 'forgot'"
              class="login-form"
              @submit.prevent="handleResetPassword"
            >
              <div class="input-group">
                <font-awesome-icon :icon="['fas', 'user']" class="input-icon" />
                <label class="login-sr" for="resetForm-username">学号或工号</label>
                <input id="resetForm-username"
                  type="text"
                  v-model="resetForm.username"
                  placeholder="请输入学号/工号"
                  required
                />
              </div>

              <div class="input-group">
                <font-awesome-icon :icon="['fas', 'lock']" class="input-icon" />
                <label class="login-sr" for="resetForm-newPassword">新密码</label>
                <input id="resetForm-newPassword"
                  type="password"
                  v-model="resetForm.newPassword"
                  placeholder="请设置新密码"
                  required
                  minlength="6"
                />
              </div>

              <div class="input-group">
                <font-awesome-icon :icon="['fas', 'lock']" class="input-icon" />
                <label class="login-sr" for="resetForm-confirmPassword">确认密码</label>
                <input id="resetForm-confirmPassword"
                  type="password"
                  v-model="resetForm.confirmPassword"
                  placeholder="请确认新密码"
                  required
                  minlength="6"
                />
              </div>
              <div class="input-group captcha-group">
                <div style="display: flex; align-items: center; gap: 10px; width: 100%">
                  <div style="flex: 1; position: relative">
                    <font-awesome-icon :icon="['fas', 'shield-alt']" class="input-icon" />
                    <label class="login-sr" for="resetForm-captcha">验证码</label>
                    <input id="resetForm-captcha"
                      type="text"
                      v-model="resetForm.captcha"
                      placeholder="请输入验证码"
                      required
                    />
                  </div>
                  <div style="position: relative; display: inline-block">
                    <button type="button" class="captcha-refresh" aria-label="刷新验证码"
                      :aria-busy="captchaLoading" @click="refreshCaptcha">
                      <img :src="captchaImage" alt="验证码" />
                    </button>
                    <div v-if="captchaLoading" class="captcha-loading-overlay">
                      <div class="loading-spinner-small" style="width: 20px; height: 20px"></div>
                    </div>
                  </div>
                </div>
              </div>

              <div class="form-actions">
                <div class="links-container">
                  <a href="#" class="tab-link" @click.prevent="switchTab('login')"> 返回登录 </a>
                </div>
                <button type="submit" class="login-btn" :class="{ loading }" :disabled="loading">
                  <span class="btn-text">重置</span>
                  <div class="btn-loading">
                    <font-awesome-icon :icon="['fas', 'spinner']" spin />
                  </div>
                </button>
              </div>
            </form>
          </div>

          <div class="help-area">
            <p v-if="activeTab === 'login'" class="help-text">尚未收到账号，请联系管理员。</p>
            <p v-else class="help-text">重置成功后，请使用新密码登录。</p>
          </div>
        </div>
      </div>
    </div>
    <Footer />
  </div>
</template>

<script setup>
import Footer from '@/components/common/Footer.vue'
import { ref, reactive, onMounted, onUnmounted } from 'vue'
import { useRouter } from 'vue-router'
import { useAuthStore } from '@/stores/auth.js'
import { useToastStore } from '@/stores/toast.js'
import { applicationDate, formatApplicationTime as formatDate } from '@/services/applicationTime.js'
import api from '@/services/api.js'

// 添加小型加载动画样式
const style = document.createElement('style')
style.textContent = `
.loading-spinner-small {
  display: inline-block;
  width: 16px;
  height: 16px;
  border: 2px solid #f3f3f3;
  border-top: 2px solid #3498db;
  border-radius: 50%;
  animation: spin-small 1s linear infinite;
  vertical-align: middle;
  margin-left: 5px;
}

@keyframes spin-small {
  0% { transform: rotate(0deg); }
  100% { transform: rotate(360deg); }
}

.captcha-loading-overlay {
  position: absolute;
  top: 0;
  left: 0;
  width: 100%;
  height: 100%;
  background-color: rgba(255, 255, 255, 0.8);
  display: flex;
  justify-content: center;
  align-items: center;
  border-radius: 8px;
}
`
document.head.appendChild(style)

// public 资源使用浏览器 URL，避免组件测试将根路径解析为 Windows 文件路径。
const logoUrl = `${import.meta.env.BASE_URL}images/logo(1).png`
const router = useRouter()
const authStore = useAuthStore()
const toastStore = useToastStore()

// 组件挂载时自动获取验证码
onMounted(() => {
  loadPublicSystemInfo()
  refreshCaptcha()
})

// 标签页状态管理
const activeTab = ref('login')
const loading = ref(false)

// 标签页切换函数
const switchTab = (tab) => {
  activeTab.value = tab
  // 切换标签页时刷新验证码
  refreshCaptcha()
}

// 登录表单数据
const loginForm = reactive({
  username: '',
  password: '',
  captcha: ''
})

// 验证码相关
const captchaStatus = ref('')
const captchaImage = ref('')
const captchaToken = ref('')
const captchaLoading = ref(false)
const captchaTimer = ref(null)
const CAPTCHA_EXPIRE_TIME = 300000 // 验证码过期时间，单位毫秒（5分钟）- 与后端保持一致

// 获取验证码
const refreshCaptcha = async () => {
  if (captchaLoading.value) return
  captchaStatus.value = '正在刷新验证码'
  // 清除之前的定时器
  if (captchaTimer.value) {
    clearTimeout(captchaTimer.value)
    captchaTimer.value = null
  }

  captchaLoading.value = true
  try {
    // 使用项目已有的api模块获取验证码
    const response = await api.generateCaptcha()
    // 将base64字符串转换为可显示的图片
    captchaImage.value = `data:image/png;base64,${response.image}`
    // 保存验证码token
    captchaToken.value = response.token
    captchaStatus.value = '验证码已刷新'

    // 设置验证码过期定时器
    captchaTimer.value = setTimeout(() => {
      refreshCaptcha()
    }, CAPTCHA_EXPIRE_TIME)
  } catch (error) {
    captchaStatus.value = '验证码刷新失败，请重试'
    console.error('获取验证码失败:', error)
    toastStore.error('获取验证码失败，请刷新页面重试')
  } finally {
    captchaLoading.value = false
  }
}

// 忘记密码表单数据
const resetForm = reactive({
  username: '',
  newPassword: '',
  confirmPassword: '',
  captcha: ''
})

// 申请时间相关数据
const applicationTimeStart = ref('')
const applicationTimeEnd = ref('')
const settingsLoading = ref(false)

// 组件卸载时清除定时器，防止内存泄漏
onUnmounted(() => {
  if (captchaTimer.value) {
    clearTimeout(captchaTimer.value)
    captchaTimer.value = null
  }
})

// 加载公开系统信息，获取申请时间
const loadPublicSystemInfo = async () => {
  try {
    settingsLoading.value = true
    const response = await api.getPublicSystemInfo()

    // 格式化申请时间 - 数据在response.data对象中
    if (response.data && response.data.applicationStartTime) {
      applicationTimeStart.value = formatDate(response.data.applicationStartTime)
    }
    if (response.data && response.data.applicationEndTime) {
      applicationTimeEnd.value = formatDate(response.data.applicationEndTime)
    }
  } catch (error) {
    console.error('加载公开系统信息失败:', error)
    console.log('使用默认时间:', applicationTimeStart.value, applicationTimeEnd.value)
  } finally {
    settingsLoading.value = false
  }
}

const handleLogin = async () => {
  // 验证验证码是否输入
  if (!loginForm.captcha.trim()) {
    toastStore.error('请输入验证码')
    return
  }

  // 验证验证码token是否存在
  if (!captchaToken.value) {
    toastStore.error('验证码已失效，请刷新页面重新获取验证码')
    return
  }

  // 演示构建使用固定账号，避免后端状态和申请时间校验阻断角色体验。
  if (import.meta.env.MODE === 'demo') {
    const demoAccounts = new Set(['student001', 'teacher001', 'admin001'])
    const username = loginForm.username.trim()

    if (
      !demoAccounts.has(username) ||
      loginForm.password !== 'demo123' ||
      loginForm.captcha.trim() !== '1234'
    ) {
      toastStore.error('账号、密码或验证码错误，请使用页面提供的演示账号登录')
      refreshCaptcha()
      return
    }
  }

  loading.value = true

  try {
    // 使用auth store的登录方法，包含验证码和验证码token
    await authStore.login(
      loginForm.username,
      loginForm.password,
      loginForm.captcha,
      captchaToken.value
    )

    // 演示账号完成认证后直接进入对应角色首页；正式环境继续执行下方业务校验。
    if (import.meta.env.MODE === 'demo') {
      const demoRouteMap = {
        student: '/student',
        reviewer_level1: '/reviewer_level1',
      reviewer_level2: '/reviewer_level2',
      teacher: '/teacher',
        admin: '/admin'
      }
      await router.replace(demoRouteMap[authStore.role] || '/login')
      toastStore.success('登录成功')
      return
    }

    // 检查系统维护状态
    try {
      const systemInfoResponse = await api.getPublicSystemInfo()
      const systemStatus = systemInfoResponse.data?.status

      // 如果系统处于维护模式且用户不是管理员，则阻止登录
      if (systemStatus === '维护中' && authStore.role !== 'admin') {
        await authStore.logout()
        toastStore.error('系统正在维护中，暂时无法登录，请稍后再试')
        return
      }
    } catch (systemStatusError) {
      console.error('系统状态检查失败:', systemStatusError)
      // 如果获取系统状态失败，继续登录流程
    }

    // 学生角色登录时间验证
    if (authStore.role === 'student') {
      const now = new Date()

      // 尝试重新获取最新的系统信息，确保时间准确
      try {
        const systemInfoResponse = await api.getPublicSystemInfo()
        const startTimeStr = systemInfoResponse.data?.applicationStartTime
        const endTimeStr = systemInfoResponse.data?.applicationEndTime

        // 直接使用API返回的原始时间字符串，确保包含时区信息
        if (!startTimeStr || !endTimeStr) {
          throw new Error('系统时间配置不完整')
        }

        const startTime = applicationDate(startTimeStr)
        const endTime = applicationDate(endTimeStr)

        // 检查是否为有效日期
        if (isNaN(startTime.getTime()) || isNaN(endTime.getTime())) {
          throw new Error('系统时间格式错误')
        }

        // 检查当前时间是否在申请时间范围内
        if (now < startTime) {
          // 退出登录并提示错误
          await authStore.logout()
          toastStore.error(`申请未开始，开始时间：${formatDate(startTimeStr)}`)
          return
        } else if (now > endTime) {
          await authStore.logout()
          toastStore.error(`申请已结束，结束时间：${formatDate(endTimeStr)}`)
          return
        }
      } catch (systemInfoError) {
        console.error('时间验证失败:', systemInfoError)
        // 获取失败时使用更明确的错误处理
        await authStore.logout()
        toastStore.error(`系统时间验证失败，请联系管理员`)
        return
      }
    }

    // 登录成功，根据角色跳转
    const routeMap = {
      student: '/student',
      reviewer_level1: '/reviewer_level1',
      reviewer_level2: '/reviewer_level2',
      teacher: '/teacher',
      admin: '/admin'
    }

    await router.replace(routeMap[authStore.role])
  } catch (error) {
    console.error('登录错误:', error)
    toastStore.error(error.message || '登录失败，请稍后重试')
    // 登录失败后刷新验证码
    refreshCaptcha()
  } finally {
    loading.value = false
  }
}

// 密码重置处理
const handleResetPassword = async () => {
  // 检测输入框是否为空
  if (!resetForm.username.trim()) {
    toastStore.error('请输入学号/工号')
    return
  }
  if (!resetForm.newPassword) {
    toastStore.error('请设置新密码')
    return
  }
  if (!resetForm.confirmPassword) {
    toastStore.error('请确认新密码')
    return
  }
  // 验证码验证
  if (!resetForm.captcha.trim()) {
    toastStore.error('请输入验证码')
    return
  }
  if (!captchaToken.value) {
    toastStore.error('验证码已失效，请刷新验证码')
    return
  }

  // 密码一致性和长度验证
  if (resetForm.newPassword !== resetForm.confirmPassword) {
    toastStore.error('两次输入的密码不一致')
    return
  }
  if (resetForm.newPassword.length < 6) {
    toastStore.error('密码长度不能少于6位')
    return
  }

  loading.value = true

  try {
    // 调用密码重置函数，包含验证码和验证码token
    await authStore.resetPassword(
      resetForm.username,
      resetForm.newPassword,
      resetForm.captcha,
      captchaToken.value
    )

    toastStore.success('密码重置成功！请使用新密码登录')
    switchTab('login')
    // 清空重置表单
    Object.assign(resetForm, {
      username: '',
      newPassword: '',
      confirmPassword: ''
    })
  } catch (error) {
    console.error('密码重置错误:', error)
    toastStore.error(`密码重置失败: ${error.message || '请稍后重试'}`)
    // 密码重置失败后刷新验证码
    refreshCaptcha()
  } finally {
    loading.value = false
  }
}
</script>

<style scoped src="@/assets/styles/pages/common/login/Login.css"></style>
