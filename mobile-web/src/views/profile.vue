<script setup lang="ts">
import { ref } from 'vue'
import { version } from '../../package.json'

defineOptions({ name: 'ProfilePage' })

const showSettings = ref(false)
const showAbout = ref(false)

const username = 'Tongyu用户'
</script>

<template>
  <section class="profile-page" aria-label="我的">
    <h1 class="page-title">我的</h1>
    <div class="profile-card">
      <div class="profile-avatar" role="img" aria-label="默认头像">
        <van-icon name="user-o" size="36" aria-hidden="true" />
      </div>
      <div class="profile-info">
        <h2 class="profile-name">{{ username }}</h2>
        <p class="profile-subtitle">你的智能工作伙伴</p>
      </div>
    </div>

    <van-cell-group class="profile-menu" :border="false">
      <van-cell title="设置" is-link @click="showSettings = true">
        <template #icon>
          <span class="menu-icon"><van-icon name="setting-o" /></span>
        </template>
      </van-cell>
      <van-cell title="关于 Tongyu" is-link @click="showAbout = true">
        <template #icon>
          <span class="menu-icon"><van-icon name="info-o" /></span>
        </template>
      </van-cell>
      <van-cell title="当前版本" :value="`v${version}`">
        <template #icon>
          <span class="menu-icon"><van-icon name="label-o" /></span>
        </template>
      </van-cell>
    </van-cell-group>

    <p class="profile-footer">Tongyu · 让工作更轻松</p>

    <van-popup
      v-model:show="showSettings"
      position="bottom"
      round
      closeable
      safe-area-inset-bottom
      class="profile-popup"
      aria-label="设置"
    >
      <h2 class="popup-title">设置</h2>
      <van-cell-group :border="false">
        <van-cell title="用户名" :value="username" />
        <van-cell title="当前版本" :value="`v${version}`" />
      </van-cell-group>
      <p class="popup-description">更多设置功能将陆续开放</p>
    </van-popup>

    <van-popup
      v-model:show="showAbout"
      position="bottom"
      round
      closeable
      safe-area-inset-bottom
      class="profile-popup"
      aria-label="关于 Tongyu"
    >
      <h2 class="popup-title">关于 Tongyu</h2>
      <div class="about-content">
        <div class="about-logo" aria-hidden="true"><van-icon name="chat-o" size="30" /></div>
        <h3>Tongyu</h3>
        <p>你的智能工作伙伴</p>
        <span class="about-version">v{{ version }}</span>
      </div>
    </van-popup>
  </section>
</template>

<style scoped>
.profile-page {
  min-height: 100%;
  padding: calc(32px + env(safe-area-inset-top)) 20px 24px;
}

.page-title { margin: 0 0 24px; font-size: 22px; font-weight: 600; }
.profile-info { min-width: 0; }
.profile-subtitle { margin: 8px 0 0; color: #9599ab; font-size: 13px; line-height: 1.5; }
.profile-menu {
  margin-top: 22px;
  overflow: hidden;
  border: 1px solid #eceef7;
  border-radius: 16px;
  background: #fff;
}
.profile-menu :deep(.van-cell) {
  align-items: center;
  min-height: 64px;
  padding: 15px 18px;
  color: #303345;
  background: transparent;
}
.profile-menu :deep(.van-cell::after) { border-color: #f0f1f7; }
.profile-menu :deep(.van-cell__value) { color: #9599ab; }
.menu-icon {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 32px;
  height: 32px;
  margin-right: 12px;
  border-radius: 10px;
  color: #625cff;
  background: #f2f1ff;
  font-size: 21px;
}
.profile-footer { margin: 32px 0 0; color: #a5a9b9; font-size: 12px; text-align: center; }
.profile-popup { color: #202333; }
.popup-title { margin: 0; padding: 24px; font-size: 18px; font-weight: 600; }
.popup-description { margin: 0; padding: 20px 24px 32px; color: #9599ab; font-size: 13px; }
.about-content { display: flex; flex-direction: column; align-items: center; padding: 8px 24px 36px; }
.about-logo {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  border-radius: 18px;
  color: #625cff;
  background: linear-gradient(135deg, #eeebff, #e4f1ff);
}
.about-content h3 { margin: 16px 0 8px; font-size: 22px; }
.about-content p { margin: 0; color: #9599ab; font-size: 14px; }
.about-version { margin-top: 18px; color: #9599ab; font-size: 12px; }

.profile-card {
  display: flex;
  align-items: center;
  gap: 18px;
  padding: 28px 24px;
  border: 1px solid #eceef7;
  border-radius: 20px;
  background: rgba(255, 255, 255, 0.88);
  box-shadow: 0 4px 20px rgba(46, 40, 120, 0.03);
}

.profile-avatar {
  display: flex;
  flex-shrink: 0;
  align-items: center;
  justify-content: center;
  width: 72px;
  height: 72px;
  border-radius: 50%;
  color: #625cff;
  background: linear-gradient(135deg, #eeebff, #e4f1ff);
}

.profile-name {
  min-width: 0;
  margin: 0;
  color: #202333;
  font-size: 22px;
  font-weight: 600;
  line-height: 1.4;
  overflow-wrap: anywhere;
}
@media (max-width: 340px) {
  .profile-page { padding-right: 16px; padding-left: 16px; }
  .profile-card { gap: 14px; padding: 24px 16px; }
  .profile-avatar { width: 60px; height: 60px; }
  .profile-name { font-size: 18px; }
}
</style>
