import { ref, computed, onMounted, onUnmounted } from 'vue'

const MOBILE_BREAKPOINT = 768
const width = ref(0)
const hasTouch = ref(false)

function onResize() { width.value = window.innerWidth }

export function useResponsive() {
  onMounted(() => {
    width.value = window.innerWidth
    hasTouch.value = window.matchMedia('(pointer: coarse)').matches
    window.addEventListener('resize', onResize)
  })
  onUnmounted(() => { window.removeEventListener('resize', onResize) })
  const isMobile = computed(() => width.value < MOBILE_BREAKPOINT)
  type NavMode = 'sidebar' | 'tabbar' | 'drawer'
  const navMode = computed<NavMode>(() => {
    if (!isMobile.value) return 'sidebar'
    if (hasTouch.value) return 'tabbar'
    return 'drawer'
  })
  return { isMobile, hasTouch, navMode, MOBILE_BREAKPOINT }
}
