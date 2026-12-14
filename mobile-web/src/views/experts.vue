<script setup lang="ts">
import { computed, inject, nextTick, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'
import { getExpertCatalog, listExperts, type Expert, type ExpertSelection, type ExpertTeam } from '../api/agents'
import researchImage from '../assets/expert-market/research.jpg'
import engineeringImage from '../assets/expert-market/engineering.jpg'
import writingImage from '../assets/expert-market/writing.jpg'
import officeImage from '../assets/expert-market/office.jpg'
import { expertCategories, expertCategory, featuredExpertGroups, professionalTeamDescriptions, publicDirectory } from '../expert-market'
import { accessTokenKey, chatExpertKey } from '../session'

const router = useRouter()
const accessToken = inject(accessTokenKey)
const chatExpert = inject(chatExpertKey)
const agents = ref<Expert[]>([])
const publicExperts = ref<Expert[]>([])
const teams = ref<ExpertTeam[]>([])
const loading = ref(true)
const agentsFailed = ref(false)
const catalogFailed = ref(false)
const section = ref<'experts' | 'teams'>('experts')
const showingMine = ref(false)
const category = ref<(typeof expertCategories)[number]>('全部')
const searchOpen = ref(false)
const searchInput = ref<HTMLInputElement>()
const query = ref('')

const featuredImages = {
  research: researchImage,
  engineering: engineeringImage,
  writing: writingImage,
  office: officeImage,
}

const avatarColors = ['#d5e9dd', '#dce6ff', '#f6e0c9', '#e9ddf8', '#f8dce8', '#d3edf0']

const profiles: Record<string, { icon: string; tone: string; summary: string }> = {
  general: { icon: 'apps-o', tone: 'violet', summary: '分析问题与任务，区分已有依据和待验证的假设。' },
  planner: { icon: 'cluster-o', tone: 'blue', summary: '拆解目标、梳理步骤和依赖，制定可执行计划。' },
  research: { icon: 'search', tone: 'mint', summary: '梳理提供的资料和证据，提炼要点并找出信息缺口。' },
  coder: { icon: 'description', tone: 'violet', summary: '编写和审阅代码，提供实现思路和修改建议。' },
  office: { icon: 'records-o', tone: 'blue', summary: '起草结构化报告、表格和日常办公文稿。' },
  reviewer: { icon: 'passed', tone: 'mint', summary: '独立复核成果，识别问题并给出修订版本。' },
}

function profileFor(expert: Expert) {
  return profiles[expert.id] ?? { icon: 'manager-o', tone: 'violet' }
}

function scopeLabel(expert: Expert) {
  return expert.scope === 'private' ? '私人专家' : '公共专家'
}

const expertById = computed(() => new Map([...agents.value, ...publicExperts.value].map(expert => [expert.id, expert])))
const marketExperts = computed(() => publicDirectory(publicExperts.value, teams.value))
const recommendedGroups = computed(() => {
  const entries = new Map<string, ExpertSelection>()
  for (const expert of marketExperts.value) entries.set(expert.id, expert)
  for (const team of teams.value) entries.set(team.id, team)
  let avatarIndex = 0
  return featuredExpertGroups.map(group => ({
    ...group,
    entries: group.ids.map(id => entries.get(id))
      .filter(entry => entry !== undefined)
      .map(entry => ({
        entry,
        initial: Array.from(entry.name.trim())[0],
        avatarColor: avatarColors[avatarIndex++ % avatarColors.length],
      })),
  })).filter(group => group.entries.length)
})

function memberNames(team: ExpertTeam) {
  return team.members.map(id => expertById.value.get(id)?.name ?? id)
}

const searchTerm = computed(() => query.value.trim().toLowerCase())
const visibleExperts = computed(() => {
  const source = showingMine.value ? agents.value.filter(expert => expert.scope === 'private') : marketExperts.value
  return source.filter(expert => {
    const group = expertCategory(expert)
    const matchesCategory = showingMine.value || category.value === '全部' || category.value === group
    return matchesCategory && [expert.name, expert.id, group, profileFor(expert).summary]
      .join(' ').toLowerCase().includes(searchTerm.value)
  })
})
const visibleTeams = computed(() => teams.value.filter(team =>
  [team.name, team.id, professionalTeamDescriptions.get(team.id), ...memberNames(team)]
    .join(' ').toLowerCase().includes(searchTerm.value),
))

async function loadDirectory() {
  const token = accessToken?.value
  if (!token) {
    agentsFailed.value = catalogFailed.value = true
    loading.value = false
    return
  }

  loading.value = true
  const [agentResult, catalogResult] = await Promise.allSettled([listExperts(token), getExpertCatalog(token)])
  agentsFailed.value = agentResult.status === 'rejected'
  catalogFailed.value = catalogResult.status === 'rejected'
  if (agentResult.status === 'fulfilled') agents.value = agentResult.value
  if (catalogResult.status === 'fulfilled') {
    publicExperts.value = catalogResult.value.experts
    teams.value = catalogResult.value.teams
  }
  loading.value = false
}

function goBack() {
  if (showingMine.value) {
    showingMine.value = false
    query.value = ''
    return
  }
  if (router.options.history.state.back) router.back()
  else void router.replace({ name: 'discover' })
}

async function toggleSearch() {
  searchOpen.value = !searchOpen.value
  if (!searchOpen.value) {
    query.value = ''
    return
  }
  await nextTick()
  searchInput.value?.focus()
}

function openMyExperts() {
  showingMine.value = true
  query.value = ''
}

function useExpert(expert: ExpertSelection) {
  if (!chatExpert || (!('members' in expert) && !expert.enabled)) return
  chatExpert.value = expert
  if (router.options.history.state.back === '/chat') router.back()
  else void router.replace({ name: 'chat' })
}

onMounted(loadDirectory)
</script>

<template>
  <section class="expert-page" aria-labelledby="expert-title">
    <header class="expert-header">
      <button class="icon-button" type="button" aria-label="返回" @click="goBack">
        <van-icon name="arrow-left" aria-hidden="true" />
      </button>
      <h1 id="expert-title">{{ showingMine ? '我的专家' : '专家' }}</h1>
      <div class="header-actions">
        <button class="icon-button" type="button" aria-label="搜索专家" :aria-expanded="searchOpen" @click="toggleSearch">
          <van-icon name="search" aria-hidden="true" />
        </button>
        <button class="icon-button" type="button" aria-label="刷新专家目录" :disabled="loading" @click="loadDirectory">
          <van-icon name="replay" aria-hidden="true" />
        </button>
      </div>
    </header>

    <form v-if="searchOpen" class="expert-search" role="search" @submit.prevent="searchInput?.blur()">
      <van-icon name="search" aria-hidden="true" />
      <input ref="searchInput" v-model="query" type="search" :placeholder="showingMine ? '搜索我的专家' : '搜索专家或专家团'" aria-label="搜索专家目录" />
    </form>

    <button v-if="!showingMine" class="mine-card" type="button" @click="openMyExperts">
      <span class="expert-avatar mine-icon" aria-hidden="true"><van-icon name="manager-o" /></span>
      <span class="mine-label"><strong>我的专家</strong><small>我创建的专家</small></span>
      <van-icon name="arrow" class="entry-arrow" aria-hidden="true" />
    </button>

    <div v-if="!showingMine && recommendedGroups.length && !searchTerm && !catalogFailed" class="featured-teams" aria-label="推荐专家">
      <article
        v-for="group in recommendedGroups"
        :key="group.theme"
        class="featured-card"
        :data-theme="group.theme"
        :style="{ '--featured-image': `url(${featuredImages[group.theme]})` }"
      >
        <h2>{{ group.label }}</h2>
        <ul>
          <li v-for="{ entry, initial, avatarColor } in group.entries" :key="entry.id">
            <button class="member-row" type="button" @click="useExpert(entry)">
              <span class="featured-avatar" :style="{ backgroundColor: avatarColor }" aria-hidden="true">{{ initial }}</span>
              <span class="featured-name">{{ entry.name }}</span>
            </button>
          </li>
        </ul>
      </article>
    </div>

    <section :aria-label="showingMine ? '私人专家目录' : '专家目录'">
      <div v-if="!showingMine" class="directory-switch" aria-label="目录类型">
        <button type="button" :aria-pressed="section === 'experts'" @click="section = 'experts'">专家</button>
        <button type="button" :aria-pressed="section === 'teams'" @click="section = 'teams'">专家团</button>
      </div>

      <div v-if="!showingMine && section === 'experts'" class="category-filters" aria-label="专家分类">
        <button v-for="filter in expertCategories" :key="filter" type="button" :aria-pressed="category === filter" @click="category = filter">{{ filter }}</button>
      </div>

      <p v-if="loading" class="directory-state" role="status">正在加载专家目录…</p>
      <div v-else-if="showingMine ? agentsFailed : catalogFailed" class="directory-state" role="status">
        <p>目录加载失败</p>
        <button type="button" @click="loadDirectory">重新加载</button>
      </div>
      <template v-else-if="showingMine || section === 'experts'">
        <div v-if="visibleExperts.length" class="directory-grid">
          <button v-for="expert in visibleExperts" :key="expert.id" class="directory-card" type="button" :disabled="!expert.enabled" @click="useExpert(expert)">
            <span class="card-heading">
              <span class="expert-avatar" :class="profileFor(expert).tone" aria-hidden="true"><van-icon :name="profileFor(expert).icon" /></span>
              <strong>{{ expert.name }}</strong>
            </span>
            <span v-if="profileFor(expert).summary" class="card-summary">{{ profileFor(expert).summary }}</span>
            <span class="card-tags"><span>{{ showingMine ? scopeLabel(expert) : expertCategory(expert) }}</span><span v-if="!expert.enabled">已停用</span></span>
          </button>
        </div>
        <p v-else class="directory-state" role="status">{{ searchTerm || (!showingMine && category !== '全部') ? '没有匹配的专家' : showingMine ? '你还没有创建专家' : '暂无专家' }}</p>
      </template>
      <template v-else>
        <div v-if="visibleTeams.length" class="directory-grid">
          <button v-for="team in visibleTeams" :key="team.id" class="directory-card" type="button" @click="useExpert(team)">
            <span class="card-heading">
              <span class="expert-avatar violet" aria-hidden="true"><van-icon name="friends-o" /></span>
              <strong>{{ team.name }}</strong>
            </span>
            <span class="card-summary">{{ professionalTeamDescriptions.get(team.id) ?? memberNames(team).join('、') }}</span>
            <span class="card-tags"><span>{{ team.members.length }} 个候选岗位</span></span>
          </button>
        </div>
        <p v-else class="directory-state" role="status">{{ searchTerm ? '没有匹配的专家团' : '暂无专家团' }}</p>
      </template>
    </section>

  </section>
</template>

<style scoped>
.expert-page { max-width: 640px; margin-inline: auto; padding: calc(16px + env(safe-area-inset-top)) 16px max(24px, env(safe-area-inset-bottom)); }
.expert-header { display: grid; grid-template-columns: 92px 1fr 92px; align-items: center; margin-bottom: 16px; }
.expert-header h1 { margin: 0; font-size: 20px; font-weight: 650; text-align: center; }
.header-actions { display: flex; justify-content: flex-end; gap: 4px; }
.icon-button { display: grid; width: 44px; height: 44px; place-items: center; border: 1px solid #ececf7; border-radius: 50%; background: #fff; color: #343146; font-size: 21px; }
.expert-search { display: flex; align-items: center; gap: 10px; margin-bottom: 12px; padding: 0 14px; border: 1px solid #e3e2f7; border-radius: 14px; background: #fff; color: #625cff; }
.expert-search input { width: 100%; min-height: 44px; padding: 0; border: 0; background: transparent; color: #202333; font-size: 16px; }
.mine-card { display: flex; align-items: center; gap: 13px; width: 100%; padding: 14px; margin-bottom: 16px; border: 1px solid #eceef7; border-radius: 17px; background: #fff; color: #202333; text-align: left; }
.mine-label { display: grid; gap: 4px; }
.mine-label small { color: #686d80; font-size: 13px; }
.entry-arrow { margin-left: auto; color: #797e91; }
.expert-avatar { display: grid; flex: 0 0 auto; width: 36px; height: 36px; place-items: center; border-radius: 50%; background: #eeebff; color: #5045c9; font-size: 18px; }
.expert-avatar.blue { background: #e3f0ff; color: #285dac; }
.expert-avatar.mint { background: #e0f3ee; color: #227565; }
.mine-icon { width: 46px; height: 46px; border-radius: 13px; font-size: 22px; }
.featured-teams {
  display: flex;
  align-items: stretch;
  gap: 12px;
  margin: 0 -16px 18px;
  padding: 0 16px 6px;
  overflow-x: auto;
  overscroll-behavior-x: contain;
  scroll-snap-type: x mandatory;
  scroll-padding-inline: 16px;
  scrollbar-width: none;
}
.featured-card {
  --featured-base: #f4f8f2;
  flex: 0 0 min(87%, 385px);
  min-width: 0;
  padding: 16px clamp(18px, 5.5vw, 28px) 12px;
  scroll-snap-align: start;
  border: 1px solid #2023330c;
  border-radius: 20px;
  background-color: var(--featured-base);
  background-image:
    linear-gradient(180deg, transparent 5%, var(--featured-base) 78%),
    linear-gradient(90deg, var(--featured-base) 0%, transparent 96%),
    var(--featured-image);
  background-repeat: no-repeat;
  background-position: top right;
  background-size: 100% 100%, 100% 100%, auto 78%;
}
.featured-card[data-theme='engineering'] { --featured-base: #f1f6fc; }
.featured-card[data-theme='writing'] { --featured-base: #f6f3fc; }
.featured-card[data-theme='office'] { --featured-base: #f1f8f6; }
.featured-card h2 { margin: 0 0 8px; color: #202333; font-size: 20px; font-weight: 650; }
.featured-card ul { display: grid; gap: 4px; margin: 0; padding: 0; list-style: none; }
.member-row {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-height: 44px;
  padding: 4px 0;
  border: 0;
  border-radius: 10px;
  background: transparent;
  color: #202333;
  font-size: 15px;
  font-weight: 550;
  text-align: left;
}
.member-row:active { background: #ffffffa8; }
.featured-avatar {
  display: grid;
  flex: 0 0 36px;
  height: 36px;
  place-items: center;
  border-radius: 50%;
  color: #302d48;
  font-size: 16px;
  font-weight: 650;
}
.featured-name { min-width: 0; overflow-wrap: anywhere; }
.directory-switch, .category-filters { display: flex; align-items: center; gap: 8px; margin-bottom: 10px; }
.category-filters { overflow-x: auto; padding: 3px; }
.directory-switch button, .category-filters button { flex-shrink: 0; min-height: 38px; padding: 4px 10px; border: 0; border-radius: 10px; background: transparent; color: #6c7084; }
.directory-switch button { min-height: 44px; padding-inline: 6px 12px; font-size: 17px; font-weight: 650; }
.directory-switch button[aria-pressed='true'] { color: #2d28cc; }
.category-filters button { font-size: 13px; }
.category-filters button[aria-pressed='true'] { background: #eeebff; color: #4337bc; font-weight: 600; }
.directory-grid { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; }
.directory-card { display: flex; flex-direction: column; gap: 10px; min-width: 0; min-height: 128px; padding: 12px; border: 1px solid #eceef7; border-radius: 16px; color: #202333; background: #fff; text-align: left; }
.directory-card:disabled { cursor: default; opacity: .65; }
.card-heading { display: flex; align-items: center; gap: 8px; }
.card-heading strong { min-width: 0; font-size: 14px; overflow-wrap: anywhere; }
.card-summary { display: -webkit-box; overflow: hidden; -webkit-box-orient: vertical; -webkit-line-clamp: 2; color: #666c7e; font-size: 13px; line-height: 1.55; }
.card-tags { display: flex; flex-wrap: wrap; gap: 5px; margin-top: auto; }
.card-tags span { padding: 3px 6px; border-radius: 6px; background: #f2f1f9; color: #5d5779; font-size: 11px; }
.directory-state { margin: 0; padding: 28px 12px; border-radius: 14px; background: #fff; color: #676c80; text-align: center; font-size: 14px; }
.directory-state p { margin: 0 0 8px; }
.directory-state button { min-height: 44px; border: 0; background: transparent; color: #4337bc; }
</style>
