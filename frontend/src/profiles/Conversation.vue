<template>
  <section class="talk" :aria-label="`Messages with ${other}`">
    <div ref="list" class="messages" role="log" tabindex="0" aria-label="Messages">
      <p v-if="!thread" class="note">Loading…</p>
      <p v-else-if="!thread.messages.length" class="note">No messages yet. Say hello, or ask a question.</p>
      <div v-for="row in thread?.messages" :key="row.id" class="msg" :class="{ me: row.sender === side }">
        <p><span class="vh">{{ row.sender === side ? 'You' : other }}: </span>{{ row.body }}</p>
        <small>{{ time(row.created_at) }}</small>
      </div>
    </div>
    <p v-if="problem" class="err" role="alert">{{ problem }}</p>
    <p v-if="thread?.ended_by" class="note" role="status">
      {{ thread.ended_by === side ? 'You' : other }} ended this conversation.
    </p>
    <form v-else-if="thread" class="form" @submit.prevent="send">
      <label>Your message<textarea v-model="body" rows="2" maxlength="600" required></textarea></label>
      <p class="note">MHH staff can read these messages.</p>
      <div class="btns">
        <button class="btn main" :disabled="busy">Send</button>
        <template v-if="ending">
          <button type="button" class="btn danger" :disabled="busy" @click="end">Yes, end it for good</button>
          <button type="button" class="btn" @click="ending = false">Keep talking</button>
        </template>
        <button v-else type="button" class="btn" @click="ending = true">End conversation</button>
      </div>
    </form>
  </section>
</template>

<script setup lang="ts">
import { nextTick, onMounted, onUnmounted, ref } from 'vue'
import { door, SignedOut, type Thread } from './api'

const props = defineProps<{ side: 'client' | 'employer'; path: string; other: string }>()
const emit = defineEmits<{ signedOut: [] }>()

const CHECK_EVERY = 5000
const api = door(props.side)
const thread = ref<Thread | null>(null)
const list = ref<HTMLElement | null>(null)
const body = ref('')
const problem = ref('')
const busy = ref(false)
const ending = ref(false)
let timer: ReturnType<typeof setInterval> | undefined

const time = (value: string) =>
  new Date(value).toLocaleString('en-US', { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' })

async function show(next: Thread) {
  const isNew = next.messages.length !== thread.value?.messages.length
  thread.value = next
  if (!isNew) return
  await nextTick()
  if (list.value) list.value.scrollTop = list.value.scrollHeight
}

async function call(payload?: unknown, quiet = false) {
  try {
    await show(await api.call<Thread>(props.path, payload ? 'POST' : 'GET', payload))
    return true
  } catch (error) {
    if (error instanceof SignedOut) emit('signedOut')
    else if (!quiet) problem.value = (error as Error).message
    return false
  }
}

async function send() {
  busy.value = true
  problem.value = ''
  if (await call({ body: body.value })) body.value = ''
  busy.value = false
}

async function end() {
  busy.value = true
  problem.value = ''
  await call({ end: true })
  busy.value = ending.value = false
}

onMounted(() => {
  call()
  timer = setInterval(() => {
    if (!document.hidden && !busy.value) call(undefined, true)
  }, CHECK_EVERY)
})
onUnmounted(() => clearInterval(timer))
</script>
