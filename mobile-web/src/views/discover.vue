<script setup lang="ts">
import { useRouter } from 'vue-router'
import { showToast } from 'vant'
import 'vant/es/toast/style'

const router = useRouter()
const groups = [
  [{ label: '资料库', icon: 'records-o' }],
  [
    { label: '专家', icon: 'manager-o' },
    { label: '技能', icon: 'bulb-o' },
    { label: '连接器', icon: 'link-o' },
  ],
  [{ label: '项目', icon: 'cluster-o' }],
] as const

function openEntry(label: string) {
  if (label === '专家') {
    void router.push({ name: 'experts' })
    return
  }
  showToast(`${label}暂未接入`)
}
</script>

<template>
  <section class="discover-page" aria-labelledby="discover-title">
    <h1 id="discover-title" class="page-title">发现</h1>

    <ul v-for="group in groups" :key="group[0].label" class="discover-group">
      <li v-for="entry in group" :key="entry.label">
        <button class="discover-entry" type="button" @click="openEntry(entry.label)">
          <van-icon class="entry-icon" :name="entry.icon" aria-hidden="true" />
          <span>{{ entry.label }}</span>
          <van-icon class="entry-arrow" name="arrow" aria-hidden="true" />
        </button>
      </li>
    </ul>
  </section>
</template>

<style scoped>
.discover-page {
  display: grid;
  gap: 10px;
  max-width: 560px;
  margin-inline: auto;
  padding: calc(24px + env(safe-area-inset-top)) 16px 24px;
}

.page-title {
  margin: 0 0 18px;
  font-size: 20px;
  font-weight: 600;
  line-height: 32px;
  text-align: center;
}

.discover-group {
  margin: 0;
  padding: 0;
  list-style: none;
  border: 1px solid #eceef7;
  border-radius: 18px;
  background: #fff;
}

.discover-entry {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-height: 56px;
  padding: 12px 16px;
  border: 0;
  border-radius: 17px;
  background: transparent;
  color: #202333;
  font-size: 16px;
  text-align: left;
}

.discover-entry:active { background: #f2f0ff; }
.discover-entry:focus-visible { outline-offset: -3px; }
.entry-icon { color: #625cff; font-size: 22px; }
.entry-arrow { margin-left: auto; color: #9599ab; font-size: 16px; }
</style>
