import { createApp } from 'vue'
import { ConfigProvider } from 'vant'
import App from './App.vue'
import router from './router'

createApp(App).use(ConfigProvider).use(router).mount('#app')
