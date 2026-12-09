<template>
  <section class="space-y-3">
    <div class="staff-card p-4">
      <div class="staff-panel-header">
        <span class="material-symbols-outlined" aria-hidden="true">campaign</span>
        <h3>Text everyone</h3>
        <StaffTip text="Write the text here. It does not go out until an admin approves it on the next page." />
      </div>
      <p v-if="audience" class="text-sm text-stone-600">
        Ready to text <strong>{{ audience.will_text }}</strong>
        {{ audience.will_text === 1 ? 'phone number' : 'phone numbers' }}
        <span v-if="audience.roster !== audience.will_text">
          ({{ audience.roster }} people; {{ audience.same_phone }}
          {{ audience.same_phone === 1 ? 'shares a number' : 'share a number' }})
        </span>.
        <span v-if="audience.sms_off"> {{ audience.sms_off }} unchecked.</span>
        <span v-if="audience.no_usable_phone">
          {{ audience.no_usable_phone }} checked with no usable phone.
        </span>
      </p>
    </div>

    <form class="staff-card p-4 space-y-3" @submit.prevent="send">
      <div class="staff-field">
        <label for="campaign-title">Name</label>
        <input
          id="campaign-title"
          v-model="title"
          type="text"
          class="staff-input"
          maxlength="120"
          placeholder="June hiring hall reminder"
          required
        />
      </div>
      <div class="staff-field">
        <label for="campaign-body">Text</label>
        <textarea
          id="campaign-body"
          v-model="body"
          class="staff-input"
          rows="5"
          :maxlength="bodyLimit"
          placeholder="Hi, this is Mission Hiring Hall…"
          required
        />
        <p class="text-xs text-stone-500 mt-1">
          {{ body.length }} / {{ bodyLimit }}
          <span v-if="audience?.footer"> · The hall adds “{{ audience.footer }}” at the end.</span>
        </p>
      </div>
      <button
        type="submit"
        class="staff-btn staff-btn-primary"
        :disabled="sending || !canSend"
      >
        {{ sending ? 'Submitting…' : 'Submit for approval' }}
      </button>
    </form>

    <BulldozerLoader v-if="loading && campaigns.length === 0" label="Loading texts…" />

    <div v-else-if="error" class="staff-card p-4 text-center space-y-3">
      <p class="text-sm">{{ error }}</p>
      <button type="button" class="staff-btn staff-btn-secondary" @click="load">Retry</button>
    </div>

    <div v-else class="staff-card p-4">
      <div class="staff-panel-header">
        <span class="material-symbols-outlined" aria-hidden="true">history</span>
        <h3>Texts</h3>
      </div>
      <p v-if="campaigns.length === 0" class="text-sm text-stone-500">No texts yet.</p>
      <ul v-else class="divide-y divide-stone-200">
        <li v-for="item in campaigns" :key="item.id">
          <RouterLink
            :to="{ name: 'TextCampaignDetail', params: { id: item.id } }"
            class="block py-3 staff-activity-link"
          >
            <div class="flex items-baseline justify-between gap-3">
              <p class="font-semibold text-stone-900">{{ item.title }}</p>
              <span class="text-xs text-stone-500 shrink-0">{{ formatTime(item.created_at) }}</span>
            </div>
            <p class="text-xs text-stone-600 mt-1">
              <template v-if="item.status === 'needs_approval'">Waiting for an admin</template>
              <template v-else-if="item.status === 'declined'">Not sent</template>
              <template v-else>
                {{ item.sent_count }} sent
                <span v-if="item.failed_count"> · {{ item.failed_count }} failed</span>
                <span v-if="item.reply_count"> · {{ item.reply_count }} replied</span>
                <span v-if="item.reply_rate != null"> · {{ item.reply_rate }}% reply</span>
                <span v-if="item.pending_count"> · still sending</span>
              </template>
            </p>
          </RouterLink>
        </li>
      </ul>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { RouterLink, useRouter } from 'vue-router'
import { staffFetch } from '../api'
import { useToast } from '../composables/useToast'
import { friendlyError, networkErrorMessage } from '../utils/errors'
import BulldozerLoader from './BulldozerLoader.vue'
import StaffTip from './StaffTip.vue'

interface Audience {
  will_text: number
  same_phone: number
  roster: number
  no_usable_phone: number
  sms_off: number
  footer: string
  body_limit: number
}

interface CampaignSummary {
  id: number
  title: string
  status: string
  created_at: string
  sent_count: number
  failed_count: number
  reply_count: number
  reply_rate: number | null
  pending_count: number
}

const router = useRouter()
const toast = useToast()
const title = ref('')
const body = ref('')
const audience = ref<Audience | null>(null)
const campaigns = ref<CampaignSummary[]>([])
const loading = ref(true)
const sending = ref(false)
const error = ref('')

const bodyLimit = computed(() => audience.value?.body_limit || 450)
const canSend = computed(() => {
  return Boolean(title.value.trim() && body.value.trim() && (audience.value?.will_text || 0) > 0)
})

function formatTime(iso: string) {
  if (!iso) return ''
  return new Date(iso).toLocaleString('en-US', {
    month: 'short',
    day: 'numeric',
    hour: 'numeric',
    minute: '2-digit',
  })
}

async function load() {
  loading.value = true
  error.value = ''
  try {
    const resp = await staffFetch('/api/staff/text-campaigns/')
    const data = await resp.json().catch(() => null)
    if (!resp.ok) {
      error.value = friendlyError(data, 'Could not load texts.')
      return
    }
    audience.value = data.audience
    campaigns.value = data.campaigns || []
  } catch (e) {
    error.value = networkErrorMessage(e)
  } finally {
    loading.value = false
  }
}

async function send() {
  if (!canSend.value || sending.value) return
  const count = audience.value?.will_text || 0
  const named = title.value.trim()
  const ok = window.confirm(
    `Submit “${named}” for an admin to approve? It will not go out to ${count} phone ${count === 1 ? 'number' : 'numbers'} until an admin approves it.`,
  )
  if (!ok) return
  sending.value = true
  try {
    const resp = await staffFetch('/api/staff/text-campaigns/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ title: named, body: body.value.trim() }),
    })
    const data = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(data, 'Could not submit that text.'))
      return
    }
    toast.success('Submitted. An admin still has to approve it.')
    await router.push({ name: 'TextCampaignDetail', params: { id: data.id } })
  } catch (e) {
    toast.error(networkErrorMessage(e))
  } finally {
    sending.value = false
  }
}

onMounted(load)
</script>
