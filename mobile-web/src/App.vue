<script setup lang="ts">
import { computed, onMounted, provide, ref, shallowRef } from 'vue'
import { RouterView, useRoute } from 'vue-router'
import type { ExpertSelection } from './api/agents'
import { login } from './api/auth'
import { accessTokenKey, accountIdKey, chatExpertKey } from './session'
import LoadingPage from './views/loading.vue'

const session = shallowRef<Awaited<ReturnType<typeof login>>>()
const loginFailed = ref(false)
const route = useRoute()
provide(accessTokenKey, computed(() => session.value?.access_token))
provide(accountIdKey, computed(() => session.value?.account_id))
provide(chatExpertKey, shallowRef<ExpertSelection>())

async function loginOnStartup() {
  loginFailed.value = false

  try {
    // Temporary test account for local Brain integration.
    const result = await login({ username: 'demouser', password: 'demo12345678' })
    if (!result?.access_token) {
      loginFailed.value = true
      return
    }
    session.value = result
  } catch {
    loginFailed.value = true
  }
}

onMounted(loginOnStartup)

const tabs = [
  { to: '/chat', label: '任务', icon: 'chat-o', activeIcon: 'chat' },
  { to: '/scheduled', label: '定时任务', icon: 'clock-o', activeIcon: 'clock' },
  { to: '/discover', label: '发现', icon: 'guide-o', activeIcon: 'guide-o' },
  { to: '/profile', label: '我的', icon: 'user-o', activeIcon: 'user' },
]
</script>

<template>
  <van-config-provider :theme-vars="{ primaryColor: '#2D28FF' }" theme-vars-scope="global">
    <LoadingPage v-if="!session" :failed="loginFailed" @retry="loginOnStartup" />
    <div v-else class="app-shell">
      <div class="app-content">
        <RouterView v-slot="{ Component }">
          <KeepAlive include="ChatPage">
            <component :is="Component" />
          </KeepAlive>
        </RouterView>
      </div>
      <van-tabbar
        v-if="!route.meta.hideTabbar"
        class="app-tabbar"
        route
        :fixed="false"
        :border="false"
        safe-area-inset-bottom
        active-color="#2D28FF"
        inactive-color="#9599ab"
        aria-label="主导航"
      >
        <van-tabbar-item v-for="tab in tabs" :key="tab.to" :to="tab.to" replace>
          <template #icon="{ active }">
            <van-icon :name="active ? tab.activeIcon : tab.icon" />
          </template>
          {{ tab.label }}
        </van-tabbar-item>
      </van-tabbar>
    </div>
  </van-config-provider>
</template>

<style>
:root {
  color: #202333;
  background: #f4f5fa;
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC',
    'Microsoft YaHei', sans-serif;
  font-synthesis: none;
  -webkit-font-smoothing: antialiased;
  -webkit-tap-highlight-color: transparent;
}
* { box-sizing: border-box; }
html, body, #app { width: 100%; min-width: 280px; height: 100%; margin: 0; }
body { margin: 0; }
button, input, textarea { font: inherit; }
button { cursor: pointer; }
button:focus-visible, a:focus-visible { outline: 2px solid #7975ff; outline-offset: 3px; }
.app-shell {
  display: flex;
  flex-direction: column;
  height: 100vh;
  height: 100dvh;
  overflow: hidden;
  background: radial-gradient(ellipse at 30% 0%, #eeebff 0, transparent 40%),
    radial-gradient(ellipse at 100% 0%, #e4f1ff 0, transparent 40%), #f6f7fb;
}
.app-content { flex: 1; min-height: 0; overflow: auto; }
.app-tabbar.van-tabbar {
  flex-shrink: 0;
  height: auto;
  min-height: 64px;
  padding-top: 7px;
  padding-bottom: max(9px, env(safe-area-inset-bottom));
  background: rgba(255, 255, 255, 0.94);
  box-shadow: 0 -1px 0 rgba(46, 40, 120, 0.04);
}
.app-tabbar .van-tabbar-item { gap: 5px; padding: 3px 0; font-size: 11px; background: transparent; }
.app-tabbar .van-tabbar-item__icon { margin: 0; font-size: 25px; }
.app-tabbar .van-tabbar-item--active { font-weight: 600; }
</style>
