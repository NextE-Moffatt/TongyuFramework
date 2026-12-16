<script setup lang="ts">
import loadingBackground from '../assets/loading-bg.png'

defineProps<{ failed: boolean }>()
defineEmits<{ retry: [] }>()
</script>

<template>
  <main
    class="loading-page"
    :style="{ backgroundImage: `url(${loadingBackground})` }"
    :aria-busy="!failed"
  >
    <div v-if="failed" class="loading-content">
      <p class="loading-text" role="alert">登录失败，请重试</p>
      <button class="retry-button" type="button" @click="$emit('retry')">重新登录</button>
    </div>
    <div v-else class="loading-content" role="status" aria-live="polite">
      <svg
        class="loading-icon"
        viewBox="0 0 48 48"
        fill="none"
        aria-hidden="true"
      >
        <ellipse cx="24" cy="24" rx="21" ry="9" transform="rotate(45 24 24)" />
        <ellipse cx="24" cy="24" rx="21" ry="9" transform="rotate(-45 24 24)" />
        <circle cx="24" cy="24" r="3" fill="currentColor" stroke="none" />
      </svg>
      <p class="loading-text">正在登录，请稍候</p>
    </div>
  </main>
</template>

<style>
html,
body,
#app {
  min-width: 280px;
  min-height: 100%;
  margin: 0;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', 'PingFang SC',
    'Microsoft YaHei', sans-serif;
}
</style>

<style scoped>
.loading-page {
  box-sizing: border-box;
  display: grid;
  min-height: 100vh;
  min-height: 100dvh;
  padding: 24px;
  padding: max(24px, env(safe-area-inset-top))
    max(24px, env(safe-area-inset-right))
    max(24px, env(safe-area-inset-bottom))
    max(24px, env(safe-area-inset-left));
  place-items: center;
  color: #fff;
  background-color: #3976ff;
  background-repeat: no-repeat;
  background-position: center;
  background-size: cover;
}

.loading-content {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 16px;
  text-align: center;
}

.loading-icon {
  width: 40px;
  height: 40px;
  stroke: currentColor;
  stroke-width: 3.5;
  animation: loading-rotate 2.8s linear infinite;
}

.loading-text {
  margin: 0;
  font-size: 16px;
  font-weight: 500;
  line-height: 24px;
  letter-spacing: 0.5px;
}

.retry-button {
  min-height: 44px;
  padding: 0 20px;
  border: 0;
  border-radius: 10px;
  color: #2d28ff;
  background: #fff;
  font-weight: 500;
}

@keyframes loading-rotate {
  to {
    transform: rotate(360deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .loading-icon {
    animation: none;
  }
}
</style>

