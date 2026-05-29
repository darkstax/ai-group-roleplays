import { ref, watch } from 'vue'

type Theme = 'dark' | 'light'

const STORAGE_KEY = 'theme'
const theme = ref<Theme>('dark')

function getSystemTheme(): Theme {
  return window.matchMedia('(prefers-color-scheme: light)').matches ? 'light' : 'dark'
}

function applyTheme(t: Theme) {
  document.documentElement.setAttribute('data-theme', t)
}

export function useTheme() {
  // Initialize on first use
  if (theme.value === 'dark' && !document.documentElement.getAttribute('data-theme')) {
    const stored = localStorage.getItem(STORAGE_KEY) as Theme | null
    theme.value = stored || getSystemTheme()
    applyTheme(theme.value)
  }

  // Listen for system theme changes
  window.matchMedia('(prefers-color-scheme: light)').addEventListener('change', (e) => {
    if (!localStorage.getItem(STORAGE_KEY)) {
      theme.value = e.matches ? 'light' : 'dark'
      applyTheme(theme.value)
    }
  })

  watch(theme, (t) => {
    applyTheme(t)
    localStorage.setItem(STORAGE_KEY, t)
  })

  function toggleTheme() {
    theme.value = theme.value === 'dark' ? 'light' : 'dark'
  }

  function resetToSystem() {
    localStorage.removeItem(STORAGE_KEY)
    theme.value = getSystemTheme()
    applyTheme(theme.value)
  }

  return { theme, toggleTheme, resetToSystem }
}
