import { ref, watch } from 'vue'

export function useMobileNavigation() {
  const sidebar = ref(null)
  const mobileOpen = ref(false)

  // 手机导航与正文共用滚动区域。菜单收起后再复位，避免停留在新页面中段。
  watch(mobileOpen, (open) => {
    if (open || !window.matchMedia('(max-width: 768px)').matches) return
    const wrapper = sidebar.value?.closest('.content-wrapper')
    if (wrapper) wrapper.scrollTop = 0
  }, { flush: 'post' })

  return { sidebar, mobileOpen }
}
