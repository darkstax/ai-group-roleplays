import { ref } from 'vue'

const STORAGE_KEY = 'sidebar_collapsed'
const collapsed = ref(false)

export function useSidebar() {
  // Initialize from localStorage
  if (!collapsed.value) {
    collapsed.value = localStorage.getItem(STORAGE_KEY) === 'true'
  }

  function toggleSidebar() {
    collapsed.value = !collapsed.value
    localStorage.setItem(STORAGE_KEY, String(collapsed.value))
  }

  return { collapsed, toggleSidebar }
}
