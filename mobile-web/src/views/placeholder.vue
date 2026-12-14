<script setup lang="ts">
import { useRoute } from 'vue-router'

const route = useRoute()
</script>

<template>
  <section class="placeholder-page">
    <h1>{{ route.meta.title }}</h1>
    <van-empty description="页面建设中，敬请期待">
      <template #image>
        <van-icon :name="String(route.meta.icon)" size="72" color="#b6b3ff" />
      </template>
      <van-button type="primary" round to="/chat">返回任务</van-button>
    </van-empty>
  </section>
</template>

<style scoped>
.placeholder-page { padding: 28px 20px; }
h1 { margin: 0 0 64px; font-size: 22px; }
</style>
