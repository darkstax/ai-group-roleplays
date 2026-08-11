import { createApp } from 'vue'
import { createPinia } from 'pinia'
import 'element-plus/es/components/message/style/css'
import 'element-plus/es/components/message-box/style/css'
import App from './App.vue'
import router from './router'
import './style.css'

if (import.meta.hot) {
  let disconnected = false
  import.meta.hot.on('vite:ws:disconnect', () => {
    disconnected = true
  })
  import.meta.hot.on('vite:ws:connect', () => {
    if (disconnected) window.location.reload()
  })
}

const app = createApp(App)
app.use(createPinia())
app.use(router)
app.mount('#app')
