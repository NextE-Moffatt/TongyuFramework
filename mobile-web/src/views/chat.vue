<script setup lang="ts">
import { computed, inject, nextTick, onBeforeUnmount, onMounted, reactive, ref, shallowRef } from 'vue'
import { useRouter } from 'vue-router'
import { showConfirmDialog, showToast } from 'vant'
import MarkdownRender from 'markstream-vue'
import 'markstream-vue/index.css'
import 'vant/es/dialog/style'
import 'vant/es/toast/style'
import { listExperts, runExpertTask, type Expert, type ExpertSelection } from '../api/agents'
import { createChatSession, deleteChatSession, getChatMessages, listChatSessions, streamChat, type ChatSession } from '../api/chat'
import { recentExpertUses, rememberExpertUse } from '../recent-experts'
import { accessTokenKey, accountIdKey, chatExpertKey } from '../session'

defineOptions({ name: 'ChatPage' })

const router = useRouter()
const accessToken = inject(accessTokenKey)
const accountId = inject(accountIdKey)
const chatExpert = inject(chatExpertKey, shallowRef<ExpertSelection>())
const activeRequest = shallowRef<AbortController>()
const sessionId = ref<string>()
const recentChats = ref<ChatSession[]>([])
const historyFailed = ref(false)
const listRequest = shallowRef<AbortController>()
const detailRequest = shallowRef<AbortController>()
const deletingChat = ref<string>()
const revealedChat = ref<string>()
const restoringChat = ref(true)
const draft = ref('')
const showHistory = ref(false)
const showAttachments = ref(false)
const expertPanel = ref(false)
const loadingRecent = ref(false)
const recentExperts = ref<Expert[]>([])
const searchExperts = ref(false)
const expertQuery = ref('')
const expertSearchInput = ref<HTMLInputElement>()
const visibleRecent = computed(() => recentExperts.value.filter(expert =>
  expert.name.toLowerCase().includes(expertQuery.value.trim().toLowerCase()),
))
interface ChatTurn {
  message: string
  reply: string
  expertName?: string
  status: 'pending' | 'done' | 'stopped' | 'error'
}
const turns = ref<ChatTurn[]>([])
const attachments = ref<File[]>([])
const attachmentButton = ref<HTMLButtonElement>()
const conversation = ref<HTMLElement>()
const suggestions = [
  { icon: 'friends-o', text: '近期有哪些客户有油服需求？' },
  { icon: 'description', text: '近期有哪些油田服务项目在招标？' },
  { icon: 'balance-o', text: '近期油服市场价格有什么变化？' },
]
const attachmentActions = [
  { label: '拍照', icon: 'photograph', accept: 'image/*', capture: 'environment' as const, multiple: false },
  { label: '照片 / 视频', icon: 'photo-o', accept: 'image/*,video/*', multiple: true },
  { label: '添加文件', icon: 'description', multiple: true },
]
const chatTools = [
  { label: '专家', icon: 'manager-o' },
  { label: '技能', icon: 'apps-o' },
  { label: '连接器', icon: 'link-o' },
]
const canSend = computed(() => Boolean(draft.value.trim() || attachments.value.length))
const deletingCurrentChat = computed(() => Boolean(deletingChat.value && deletingChat.value === sessionId.value))

function storedChatId() {
  const account = accountId?.value
  if (!account) return undefined
  try {
    return sessionStorage.getItem(`tongyu:chat:${account}`) ?? undefined
  } catch {
    return undefined
  }
}

function rememberChat(id: string) {
  const account = accountId?.value
  if (!account) return
  try {
    sessionStorage.setItem(`tongyu:chat:${account}`, id)
  } catch {
    // The server still retains chat history when browser storage is unavailable.
  }
}

async function loadRecentChats(restore = false) {
  const token = accessToken?.value
  if (!token || listRequest.value) return
  const controller = new AbortController()
  listRequest.value = controller
  historyFailed.value = false
  try {
    const chats = await listChatSessions(token, controller.signal)
    if (controller.signal.aborted) return
    recentChats.value = chats
    if (restore && restoringChat.value) {
      const savedId = storedChatId()
      const chat = chats.find(item => item.id === savedId) ?? chats[0]
      if (chat && savedId !== '') await openChat(chat, true)
    }
  } catch {
    if (!controller.signal.aborted) historyFailed.value = true
  } finally {
    if (listRequest.value === controller) listRequest.value = undefined
    if (restore) restoringChat.value = false
  }
}

async function openChat(chat: ChatSession, restore = false) {
  if (deletingChat.value === chat.id) return
  if (!restore && chat.id === sessionId.value) {
    showHistory.value = false
    return
  }
  if (activeRequest.value || detailRequest.value) return
  const token = accessToken?.value
  if (!token) return
  const controller = new AbortController()
  detailRequest.value = controller
  try {
    const messages = await getChatMessages(token, chat.id, controller.signal)
    if (controller.signal.aborted) return
    const savedTurns: ChatTurn[] = []
    for (let index = 0; index < messages.length; index += 2) {
      const message = messages[index]
      const reply = messages[index + 1]
      if (message?.role === 'user' && reply?.role === 'assistant') {
        savedTurns.push({ message: message.content, reply: reply.content, status: 'done' })
      }
    }
    sessionId.value = chat.id
    turns.value = savedTurns
    rememberChat(chat.id)
    if (!restore) {
      draft.value = ''
      attachments.value = []
      chatExpert.value = undefined
      showHistory.value = false
    }
    void scrollToLatest()
  } catch {
    if (!controller.signal.aborted) showToast('会话加载失败，请从会话菜单重试')
  } finally {
    if (detailRequest.value === controller) detailRequest.value = undefined
  }
}

async function removeChat(chat: ChatSession) {
  const token = accessToken?.value
  if (!token || deletingChat.value || restoringChat.value || detailRequest.value) return
  if (activeRequest.value && chat.id === sessionId.value) return

  deletingChat.value = chat.id
  try {
    try {
      await showConfirmDialog({
        title: '删除会话',
        message: '删除后，这段会话及其消息将无法恢复。',
        confirmButtonText: '删除',
        confirmButtonColor: '#b44249',
      })
    } catch {
      return
    }

    await deleteChatSession(token, chat.id)
    listRequest.value?.abort()
    listRequest.value = undefined
    recentChats.value = recentChats.value.filter(item => item.id !== chat.id)
    if (sessionId.value === chat.id) {
      sessionId.value = undefined
      turns.value = []
      rememberChat('')
    }
    showToast('会话已删除')
    if (showHistory.value) void loadRecentChats()
  } catch {
    showToast('删除失败，请重试')
  } finally {
    deletingChat.value = undefined
  }
}

let openExpertDirectoryAfterClose = false

function browseExperts() {
  openExpertDirectoryAfterClose = true
  showAttachments.value = false
}

function onAttachmentPanelClosed() {
  if (openExpertDirectoryAfterClose) {
    openExpertDirectoryAfterClose = false
    void router.push({ name: 'experts' })
    return
  }
  attachmentButton.value?.focus()
}

async function openChatTool(label: string) {
  if (label !== '专家') {
    showToast(`${label}暂未接入`)
    return
  }
  if (loadingRecent.value) return

  const account = accountId?.value
  const token = accessToken?.value
  const recent = account ? recentExpertUses(account) : []
  if (!recent.length || !token) {
    browseExperts()
    return
  }

  loadingRecent.value = true
  try {
    const enabledExperts = new Map((await listExperts(token)).filter(expert => expert.enabled).map(expert => [expert.id, expert]))
    if (!showAttachments.value) return
    recentExperts.value = recent.map(record => enabledExperts.get(record.id)).filter(expert => expert !== undefined)
    if (!recentExperts.value.length) {
      browseExperts()
      return
    }
    expertQuery.value = ''
    searchExperts.value = false
    expertPanel.value = true
  } catch {
    if (showAttachments.value) showToast('近期专家加载失败，请重试')
  } finally {
    loadingRecent.value = false
  }
}

async function openRecentSearch() {
  searchExperts.value = !searchExperts.value
  expertQuery.value = ''
  if (searchExperts.value) {
    await nextTick()
    expertSearchInput.value?.focus()
  }
}

function useRecentExpert(expert: Expert) {
  chatExpert.value = expert
  showAttachments.value = false
}

function addAttachments(event: Event) {
  const input = event.target as HTMLInputElement
  if (!input.files?.length) return
  attachments.value.push(...input.files)
  input.value = ''
  showAttachments.value = false
}

function chooseSuggestion(text: string) {
  draft.value = text
}

function onEditorKeydown(event: KeyboardEvent) {
  if (event.key === 'Enter' && !event.shiftKey && !event.isComposing) {
    event.preventDefault()
    void sendMessage()
  }
}

async function sendMessage() {
  if (!canSend.value || activeRequest.value || restoringChat.value || detailRequest.value || deletingCurrentChat.value) return
  if (attachments.value.length) {
    showToast('聊天接口目前只支持文字，请先移除附件')
    return
  }
  const token = accessToken?.value
  if (!token) {
    showToast('请重新登录后发送消息')
    return
  }

  const controller = new AbortController()
  const expert = chatExpert.value
  const account = accountId?.value
  activeRequest.value = controller
  const turn = reactive<ChatTurn>({ message: draft.value.trim(), reply: '', status: 'pending', expertName: expert?.name })
  turns.value.push(turn)
  draft.value = ''
  void scrollToLatest()

  try {
    if (expert) {
      turn.reply = await runExpertTask(token, expert, turn.message, controller.signal)
      if (!controller.signal.aborted) {
        turn.status = 'done'
        if (account && !('members' in expert)) rememberExpertUse(account, expert.id)
        if (chatExpert.value === expert) chatExpert.value = undefined
        void scrollToLatest()
      }
      return
    }
    const currentSession = sessionId.value ?? await createChatSession(token, turn.message, controller.signal)
    if (controller.signal.aborted) return
    sessionId.value = currentSession
    await streamChat(token, currentSession, turn.message, controller.signal, (text) => {
      if (controller.signal.aborted) return
      const panel = conversation.value
      const nearBottom = !panel || panel.scrollHeight - panel.scrollTop - panel.clientHeight < 64
      turn.reply += text
      if (nearBottom) void scrollToLatest()
    })
    turn.status = controller.signal.aborted ? 'stopped' : 'done'
    if (turn.status === 'done') {
      rememberChat(currentSession)
      if (showHistory.value) void loadRecentChats()
    }
  } catch {
    turn.status = controller.signal.aborted ? 'stopped' : 'error'
  } finally {
    if (turn.status === 'pending') turn.status = 'stopped'
    if (activeRequest.value === controller) activeRequest.value = undefined
  }
}

async function scrollToLatest() {
  await nextTick()
  const panel = conversation.value
  if (panel) panel.scrollTop = panel.scrollHeight
}

function startNewChat() {
  activeRequest.value?.abort()
  activeRequest.value = undefined
  detailRequest.value?.abort()
  detailRequest.value = undefined
  restoringChat.value = false
  sessionId.value = undefined
  rememberChat('')
  turns.value = []
  draft.value = ''
  attachments.value = []
  chatExpert.value = undefined
  showHistory.value = false
}

onMounted(() => {
  if (accessToken?.value) void loadRecentChats(true)
  else restoringChat.value = false
})
onBeforeUnmount(() => {
  activeRequest.value?.abort()
  listRequest.value?.abort()
  detailRequest.value?.abort()
})
</script>

<template>
  <section class="chat-page" aria-label="任务对话">
    <header class="chat-header">
      <button class="menu-button" aria-label="打开会话菜单" @click="showHistory = true">
        <van-icon name="wap-nav" size="20" />
      </button>
      <div class="header-info">
        <h1>Tongyu</h1>
      </div>
    </header>

    <div ref="conversation" class="conversation">
      <van-loading v-if="restoringChat" class="chat-loading">正在恢复会话…</van-loading>
      <div v-else-if="!turns.length" class="welcome">
        <h2>Tongyu<span>，我帮你</span></h2>
        <div class="suggestions" aria-label="推荐问题">
          <button
            v-for="(suggestion, index) in suggestions"
            :key="suggestion.text"
            class="suggestion"
            @click="chooseSuggestion(suggestion.text)"
          >
            <span class="suggestion-icon" :class="`suggestion-icon--${index}`">
              <van-icon :name="suggestion.icon" size="19" />
            </span>
            <span>{{ suggestion.text }}</span>
          </button>
        </div>
      </div>
      <div v-else class="message-list">
        <p class="conversation-label">当前会话</p>
        <template v-for="(turn, index) in turns" :key="index">
          <div class="user-message">{{ turn.message }}</div>
          <div class="assistant-message" :aria-busy="turn.status === 'pending'" aria-live="polite">
            <p class="assistant-name">{{ turn.expertName ?? 'Tongyu' }}</p>
            <MarkdownRender
              v-if="turn.reply"
              class="assistant-reply"
              mode="chat"
              :content="turn.reply"
              :final="turn.status !== 'pending'"
              :smooth-streaming="false"
              html-policy="escape"
            />
            <p v-if="turn.status === 'pending' && !turn.reply" class="reply-status">
              <van-loading size="14" aria-hidden="true" /> 正在生成回复…
            </p>
            <p v-if="turn.status === 'stopped'" class="reply-status">已停止生成</p>
            <p v-if="turn.status === 'error'" class="reply-status reply-error">回复未能完成，请稍后重新发送。</p>
            <p v-if="turn.status === 'done' && !turn.reply" class="reply-status">未收到回复内容。</p>
          </div>
        </template>
      </div>
    </div>

    <footer class="composer-area">
      <div v-if="chatExpert" class="selected-expert">
        <van-icon :name="'members' in chatExpert ? 'friends-o' : 'manager-o'" aria-hidden="true" />
        <span>{{ chatExpert.name }}</span>
        <button type="button" :aria-label="'members' in chatExpert ? '移除已选专家团' : '移除已选专家'" @click="chatExpert = undefined"><van-icon name="cross" aria-hidden="true" /></button>
      </div>
      <ul v-if="attachments.length" class="attachment-list composer-attachments" aria-label="待发送附件">
        <li v-for="(file, index) in attachments" :key="index" class="attachment-chip">
          <van-icon name="description" aria-hidden="true" />
          <span :title="file.name">{{ file.name }}</span>
          <button type="button" :aria-label="`移除 ${file.name}`" @click="attachments.splice(index, 1)">
            <van-icon name="cross" aria-hidden="true" />
          </button>
        </li>
      </ul>
      <form class="composer" @submit.prevent="sendMessage">
        <button
          type="button"
          class="composer-icon"
          aria-label="语音输入"
          @click="showToast('语音输入暂未接入，请使用文字输入')"
        >
          <van-icon name="volume-o" size="25" />
        </button>
        <van-field
          v-model="draft"
          class="message-input"
          type="textarea"
          :autosize="{ minHeight: 24, maxHeight: 96 }"
          rows="1"
          maxlength="4000"
          placeholder="发消息或按住说话…"
          aria-label="消息内容"
          @keydown="onEditorKeydown"
        />
        <button v-if="activeRequest" class="send-button" type="button" aria-label="停止生成" @click="activeRequest.abort()">
          <span class="stop-icon" aria-hidden="true" />
        </button>
        <button v-else-if="canSend" class="send-button" type="submit" :disabled="restoringChat || !!detailRequest || deletingCurrentChat" aria-label="发送消息">
          <van-icon name="arrow-up" size="20" />
        </button>
        <button
          v-if="!draft.trim()"
          ref="attachmentButton"
          type="button"
          class="composer-icon"
          aria-label="打开添加菜单"
          aria-haspopup="dialog"
          :aria-expanded="showAttachments"
          @click="expertPanel = false; showAttachments = true"
        >
          <van-icon name="plus" size="26" />
        </button>
      </form>
    </footer>

    <van-popup v-model:show="showHistory" position="left" class="history-panel" closeable safe-area-inset-top safe-area-inset-bottom @open="loadRecentChats()">
      <h2>会话</h2>
      <van-button
        block
        round
        type="primary"
        color="linear-gradient(135deg,#6366F1,#8B5CF6)"
        icon="plus"
        @click="startNewChat"
      >新建对话</van-button>
      <div v-if="turns.length && !recentChats.some(chat => chat.id === sessionId)" class="current-conversation">
        <p>当前会话</p>
        <button class="history-item" @click="showHistory = false">
          <van-icon name="chat-o" />
          <span>{{ turns[0]?.message }}</span>
        </button>
      </div>
      <div class="current-conversation">
        <p v-if="recentChats.length">近期会话</p>
        <van-swipe-cell
          v-for="chat in recentChats"
          :key="chat.id"
          class="history-row"
          :disabled="!!deletingChat || restoringChat || !!detailRequest || (!!activeRequest && chat.id === sessionId)"
          @open="revealedChat = chat.id"
          @close="revealedChat = revealedChat === chat.id ? undefined : revealedChat"
          @click="position => position === 'cell' && revealedChat !== chat.id && openChat(chat)"
        >
          <button
            type="button"
            class="history-item"
            :aria-current="chat.id === sessionId ? 'true' : undefined"
            :disabled="deletingChat === chat.id || !!detailRequest || (!!activeRequest && chat.id !== sessionId)"
            aria-keyshortcuts="Delete"
            @keydown.delete.prevent="removeChat(chat)"
          >
            <span>{{ chat.title }}</span>
          </button>
          <template #right>
            <button
              type="button"
              class="history-delete"
              :aria-label="`删除会话 ${chat.title}`"
              :aria-hidden="revealedChat !== chat.id"
              :tabindex="revealedChat === chat.id ? 0 : -1"
              :disabled="!!deletingChat || restoringChat || !!detailRequest || (!!activeRequest && chat.id === sessionId)"
              @click="removeChat(chat)"
            >
              <van-icon name="delete-o" size="20" aria-hidden="true" />
            </button>
          </template>
        </van-swipe-cell>
        <van-loading v-if="listRequest" class="history-loading" size="16">正在加载会话…</van-loading>
        <van-button v-else-if="historyFailed" plain block @click="loadRecentChats()">会话加载失败，点击重试</van-button>
        <van-empty v-else-if="!recentChats.length && !turns.length" description="暂无会话" image-size="88" />
      </div>
    </van-popup>

    <van-popup
      v-model:show="showAttachments"
      position="bottom"
      teleport="body"
      class="attachment-panel"
      :aria-label="expertPanel ? '专家' : '添加菜单'"
      aria-modal="true"
      :tabindex="0"
      safe-area-inset-bottom
      @keydown.esc.stop="showAttachments = false"
      @closed="onAttachmentPanelClosed"
    >
      <div v-if="expertPanel" class="recent-expert-panel">
        <header class="recent-expert-header">
          <button type="button" aria-label="返回添加菜单" @click="expertPanel = false"><van-icon name="arrow-left" /></button>
          <h2>专家</h2>
          <button type="button" aria-label="搜索近期专家" :aria-expanded="searchExperts" @click="openRecentSearch"><van-icon name="search" /></button>
          <button type="button" aria-label="关闭专家弹层" @click="showAttachments = false"><van-icon name="cross" /></button>
        </header>
        <input v-if="searchExperts" ref="expertSearchInput" v-model="expertQuery" class="recent-expert-search" type="search" placeholder="搜索近期专家" aria-label="搜索近期专家" />
        <div class="recent-expert-list">
          <button
            v-for="expert in visibleRecent"
            :key="expert.id"
            type="button"
            class="recent-expert-card"
            @click="useRecentExpert(expert)"
          >
            <span class="recent-expert-avatar" aria-hidden="true"><van-icon name="manager-o" /></span>
            <span class="recent-expert-label"><strong>{{ expert.name }}</strong><small>{{ expert.scope === 'private' ? '私人专家' : '公共专家' }}</small></span>
          </button>
          <p v-if="!visibleRecent.length" class="recent-expert-empty" role="status">没有匹配的近期专家</p>
        </div>
        <button class="browse-experts" type="button" @click="browseExperts">获取更多专家</button>
      </div>
      <div v-else class="attachment-panel-content">
        <div class="attachment-actions">
          <label v-for="action in attachmentActions" :key="action.label" class="attachment-action">
            <van-icon :name="action.icon" size="22" aria-hidden="true" />
            <span>{{ action.label }}</span>
            <input
              type="file"
              :accept="action.accept"
              :capture="action.capture"
              :multiple="action.multiple"
              @change="addAttachments"
            />
          </label>
        </div>
        <div class="chat-tools">
          <button
            v-for="tool in chatTools"
            :key="tool.label"
            type="button"
            class="chat-tool"
            :disabled="tool.label === '专家' && loadingRecent"
            @click="openChatTool(tool.label)"
          >
            <van-icon :name="tool.icon" size="20" class="chat-tool-icon" aria-hidden="true" />
            <span>{{ tool.label }}</span>
            <van-icon name="arrow" size="14" class="chat-tool-arrow" aria-hidden="true" />
          </button>
        </div>
      </div>
    </van-popup>
  </section>
</template>

<style scoped>
.chat-page { display: flex; flex-direction: column; height: 100%; min-height: 0; }
.chat-header {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-shrink: 0;
  padding: calc(20px + env(safe-area-inset-top)) 20px 12px;
}
.menu-button {
  display: grid;
  width: 46px;
  height: 46px;
  padding: 0;
  place-items: center;
  border: 0;
  border-radius: 0;
  background: transparent;
  color: #343146;
  box-shadow: none;
}
.header-info h1 { margin: 0; font-size: 19px; font-weight: 600; letter-spacing: -.4px; }
.conversation { display: flex; flex: 1; min-height: 0; overflow-y: auto; overscroll-behavior: contain; }
.chat-loading { margin: auto; }
.welcome { width: 100%; margin: auto 0; padding: 30px 24px 60px; }
.welcome h2 { margin: 0 0 27px; color: #252338; font-size: clamp(25px, 6.7vw, 34px); font-weight: 600; letter-spacing: -.8px; }
.welcome h2 span { color: #4e47e5; }
.suggestions { display: flex; flex-direction: column; align-items: flex-start; gap: 12px; }
.suggestion {
  display: inline-flex;
  align-items: center;
  gap: 10px;
  max-width: 100%;
  min-height: 44px;
  padding: 9px 16px 9px 10px;
  border: 1px solid #fff;
  border-radius: 14px;
  background: rgba(255,255,255,.9);
  color: #454356;
  text-align: left;
  font-size: 14px;
  line-height: 22px;
  box-shadow: 0 3px 15px #342d7903;
  transition: background .15s, border-color .15s;
}
.suggestion:active { background: #eeecff; border-color: #d4d0ff; }
.suggestion-icon { display: grid; width: 28px; height: 28px; flex-shrink: 0; place-items: center; border-radius: 9px; color: #7971ff; background: #f2f0ff; }
.suggestion-icon--1 { color: #e7a43a; background: #fff8ed; }
.suggestion-icon--2 { color: #4eb6ed; background: #eef9ff; }
.suggestion-icon--3 { color: #8d7ae6; background: #f5f1ff; }
.composer-area { flex-shrink: 0; padding: 12px 16px 14px; }
.selected-expert { display: inline-flex; align-items: center; gap: 6px; max-width: 100%; margin-bottom: 8px; padding: 2px 4px 2px 10px; border-radius: 12px; background: #eeebff; color: #4337bc; font-size: 13px; }
.selected-expert span { min-width: 0; overflow-wrap: anywhere; }
.selected-expert button { display: grid; flex-shrink: 0; width: 32px; height: 32px; place-items: center; border: 0; background: transparent; color: inherit; }
.recent-expert-panel { display: flex; flex-direction: column; gap: 12px; height: min(60dvh, 540px); max-width: 640px; margin: auto; padding: 12px 18px 18px; }
.recent-expert-header { display: grid; grid-template-columns: 40px 1fr 40px 40px; align-items: center; gap: 2px; }
.recent-expert-header h2 { margin: 0; font-size: 17px; font-weight: 650; }
.recent-expert-header button { display: grid; width: 40px; height: 44px; place-items: center; border: 0; background: transparent; color: #454356; font-size: 22px; }
.recent-expert-search { width: 100%; min-height: 42px; padding: 0 12px; border: 1px solid #e4e1f5; border-radius: 12px; color: #202333; background: #fff; font-size: 16px; }
.recent-expert-list { display: grid; flex: 1; align-content: start; gap: 8px; min-height: 0; padding: 3px; overflow-y: auto; }
.recent-expert-card { display: flex; align-items: center; gap: 10px; width: 100%; padding: 12px; border: 1px solid #eceaf5; border-radius: 16px; background: #fff; color: #202333; text-align: left; }
.recent-expert-card:active { border-color: #d8d1ff; background: #f7f5ff; }
.recent-expert-avatar { display: grid; flex-shrink: 0; width: 38px; height: 38px; place-items: center; border-radius: 50%; background: #eeebff; color: #5045c9; font-size: 19px; }
.recent-expert-label { display: grid; gap: 4px; min-width: 0; overflow-wrap: anywhere; }
.recent-expert-label small { color: #686d80; font-size: 12px; }
.recent-expert-empty { color: #686d80; font-size: 14px; text-align: center; }
.browse-experts { min-height: 44px; border: 1px solid #ded9f4; border-radius: 999px; background: #fff; color: #4337bc; font-weight: 600; }
.composer { display: flex; align-items: center; gap: 5px; min-height: 58px; padding: 7px 10px; border: 1px solid #ebeaf3; border-radius: 22px; background: #fff; box-shadow: 0 4px 24px #3b337b08; }
.composer-icon { display: grid; width: 36px; height: 38px; flex-shrink: 0; padding: 0; place-items: center; border: 0; background: transparent; color: #5a576c; }
.message-input.van-cell { flex: 1; min-width: 0; padding: 0 4px; background: transparent; }
.message-input :deep(.van-field__control) { font-size: 15px; line-height: 24px; }
.message-input :deep(.van-field__control::placeholder) { color: #abadbb; }
.message-input::after { display: none; }
.send-button { display: grid; width: 34px; height: 34px; flex-shrink: 0; padding: 0; place-items: center; border: 0; border-radius: 12px; background: #2d28ff; color: #fff; }
.message-list { display: flex; flex-direction: column; gap: 18px; width: 100%; padding: 20px; }
.conversation-label { margin: 0; color: #a3a1b2; text-align: center; font-size: 11px; }
.user-message { align-self: flex-end; max-width: 85%; padding: 12px 16px; border-radius: 16px 4px 16px 16px; color: #35304f; background: #eae7ff; font-size: 15px; line-height: 1.65; white-space: pre-wrap; overflow-wrap: anywhere; }
.stop-icon { width: 12px; height: 12px; border-radius: 2px; background: currentColor; }
.assistant-message { min-width: 0; color: #252338; }
.assistant-name { margin: 0 0 7px; color: #5049d4; font-size: 13px; font-weight: 600; }
.assistant-reply { margin: 0; min-width: 0; font-size: 15px; line-height: 1.65; overflow-wrap: anywhere; }
.reply-status { display: flex; align-items: center; gap: 6px; margin: 4px 0 0; color: #67637b; font-size: 13px; }
.reply-error { color: #a64248; }
.history-panel { width: min(82vw, 340px); height: 100%; padding: 30px 20px; background: #f7f7fc; }
.history-panel h2 { margin: 20px 0 28px; font-size: 22px; }
.current-conversation { margin-top: 30px; }
.current-conversation p { color: #9290a2; font-size: 12px; }
.history-item { display: flex; align-items: center; gap: 10px; width: 100%; padding: 14px; border: 0; border-radius: 12px; color: #5049d4; background: #eceaff; text-align: left; }
.history-item span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.history-row { border-radius: 12px; }
.history-row + .history-row { margin-top: 8px; }
.history-row .history-item { border-radius: 0; }
.history-delete { display: grid; width: 48px; height: 100%; place-items: center; padding: 0; border: 0; background: transparent; color: #c83440; }
.history-delete:active { color: #a52230; }
.history-delete:disabled { opacity: .45; }
.history-item[aria-current='true'] { background: #dedaff; font-weight: 600; }
.history-loading { margin-top: 12px; }
.attachment-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0;
  padding: 0;
  list-style: none;
}
.composer-attachments { max-height: 104px; margin-bottom: 8px; overflow-y: auto; }
.attachment-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
  max-width: 100%;
  padding: 4px 8px;
  border-radius: 8px;
  background: #f7f6ff;
  color: #45436a;
  font-size: 13px;
}
.attachment-chip span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.attachment-chip button {
  display: grid;
  width: 26px;
  height: 26px;
  flex-shrink: 0;
  padding: 0;
  place-items: center;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: inherit;
}
.attachment-panel.van-popup {
  inset-inline: 0;
  width: min(100%, 480px);
  max-height: 90dvh;
  margin-inline: auto;
  border-radius: 22px 22px 0 0;
  background: #fbfbff;
  box-shadow: 0 -8px 32px #28234c14;
}
.attachment-panel-content { padding: 16px; }
.attachment-actions { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; }
.attachment-action {
  position: relative;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 7px;
  min-height: 76px;
  padding: 8px 3px;
  border: 1px solid transparent;
  border-radius: 12px;
  background: #eeecff;
  color: #4841cf;
  font-size: 13px;
  font-weight: 500;
}
.attachment-action input { position: absolute; inset: 0; width: 100%; height: 100%; opacity: 0; cursor: pointer; }
.attachment-action:focus-within { border-color: #7975ff; }
.chat-tools { margin-top: 10px; }
.chat-tool {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-height: 48px;
  padding: 6px 8px;
  border: 0;
  background: transparent;
  color: #35304f;
  text-align: left;
  font-size: 14px;
}
.chat-tool + .chat-tool { border-top: 1px solid #eeedf6; }
.chat-tool-icon { color: #6159d8; }
.chat-tool-arrow { margin-left: auto; color: #77738e; }
.chat-tool:active { background: #f1efff; }
@media (max-height: 600px) {
  .welcome { padding-top: 20px; padding-bottom: 20px; }
  .welcome h2 { margin-bottom: 18px; }
  .suggestions { gap: 8px; }
}
</style>
