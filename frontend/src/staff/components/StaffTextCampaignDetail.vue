<template>
  <section class="space-y-3">
    <RouterLink :to="{ name: 'TextCampaigns' }" class="text-sm font-semibold staff-link">
      ← Text everyone
    </RouterLink>

    <BulldozerLoader v-if="loading && !campaign" label="Loading roster…" />

    <div v-else-if="error" class="staff-card p-4 text-center space-y-3">
      <p class="text-sm">{{ error }}</p>
      <button type="button" class="staff-btn staff-btn-secondary" @click="load()">Retry</button>
    </div>

    <template v-else-if="campaign">
      <div class="staff-card p-4 space-y-2">
        <div class="staff-panel-header">
          <span class="material-symbols-outlined" aria-hidden="true">campaign</span>
          <h3>{{ campaign.title }}</h3>
        </div>
        <p class="text-xs text-stone-500">
          {{ formatTime(campaign.created_at) }}
          <span v-if="campaign.created_by_name"> · {{ campaign.created_by_name }}</span>
        </p>
        <p class="text-sm text-stone-800 whitespace-pre-wrap">{{ campaign.body }}</p>
        <p v-if="campaign.status === 'needs_approval'" class="text-sm text-stone-700">
          <template v-if="isAdmin">This text has not gone out. Approve it to send.</template>
          <template v-else>Waiting for an admin to approve this. It has not been sent.</template>
        </p>
        <p v-else-if="campaign.status === 'declined'" class="text-sm text-stone-700">
          Not sent.
          <template v-if="campaign.declined_by_name">{{ campaign.declined_by_name }} decided not to send it.</template>
        </p>
        <p v-else-if="campaign.approved_by_name" class="text-xs text-stone-500">
          Approved by {{ campaign.approved_by_name }}
          <span v-if="campaign.approved_at"> · {{ formatTime(campaign.approved_at) }}</span>
        </p>
        <div v-if="campaign.status === 'needs_approval' && isAdmin" class="flex flex-wrap gap-2">
          <button
            type="button"
            class="staff-btn staff-btn-primary"
            :disabled="finishing"
            @click="approve"
          >
            {{ finishing ? 'Sending…' : 'Approve and send' }}
          </button>
          <button
            type="button"
            class="staff-btn staff-btn-secondary"
            :disabled="finishing"
            @click="decline"
          >
            Don't send
          </button>
        </div>
        <div class="staff-roster-stats">
          <span><strong>{{ campaign.recipient_count }}</strong> people</span>
          <span><strong>{{ campaign.sent_count }}</strong> sent</span>
          <span><strong>{{ campaign.failed_count }}</strong> failed</span>
          <span><strong>{{ campaign.skipped_count }}</strong> same phone</span>
          <span><strong>{{ campaign.reply_count }}</strong> replied</span>
          <span>
            <strong>{{ campaign.reply_rate == null ? '—' : `${campaign.reply_rate}%` }}</strong>
            reply rate
          </span>
          <span><strong>{{ campaign.note_count }}</strong> notes</span>
        </div>
        <p class="text-xs text-stone-500">
          A reply shows in the Reply column when a text comes back to the hall number.
          Until then, write what you heard in Note. Uncheck Future texts to leave someone out of the next send.
        </p>
        <button
          v-if="isAdmin && campaign.status === 'sending' && campaign.pending_count"
          type="button"
          class="staff-btn staff-btn-secondary"
          :disabled="finishing"
          @click="finishSending"
        >
          {{ finishing ? 'Sending…' : `Finish sending (${campaign.pending_count} left)` }}
        </button>
      </div>

      <div class="staff-card p-3 space-y-2">
        <div class="flex flex-wrap gap-2 items-center">
          <input
            v-model="query"
            type="search"
            class="staff-input staff-roster-search"
            placeholder="Search name, phone, program, reply…"
            aria-label="Search roster"
          />
          <button
            v-for="item in filters"
            :key="item.id"
            type="button"
            class="staff-roster-filter"
            :class="{ 'is-on': filter === item.id }"
            @click="filter = item.id"
          >
            {{ item.label }}
          </button>
          <span class="text-xs text-stone-500 ml-auto">
            {{ visible.length }} of {{ campaign.recipients.length }}
          </span>
        </div>

        <div class="staff-roster-wrap">
          <table class="staff-roster">
            <thead>
              <tr>
                <th class="is-name">Name</th>
                <th>Phone</th>
                <th>Email</th>
                <th>Program</th>
                <th>Stage</th>
                <th>Record</th>
                <th>Case manager</th>
                <th>Text</th>
                <th>Sent</th>
                <th>Reply</th>
                <th>Note</th>
                <th>Future texts</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in visible" :key="row.id">
                <td class="is-name">
                  <RouterLink
                    :to="{ name: 'ClientDetail', params: { id: row.client_id } }"
                    class="staff-activity-link"
                  >
                    {{ row.client_name }}
                  </RouterLink>
                </td>
                <td>{{ row.phone || '—' }}</td>
                <td class="is-clip">{{ row.email || '—' }}</td>
                <td>{{ row.program }}</td>
                <td>{{ row.stage || '—' }}</td>
                <td>{{ row.record_status }}</td>
                <td>{{ row.staff_name || '—' }}</td>
                <td>
                  <span :class="statusClass(row.status)">{{ row.status_display }}</span>
                  <span v-if="row.error_message && row.status === 'failed'" class="block text-stone-500">
                    {{ row.error_message }}
                  </span>
                </td>
                <td>{{ formatTime(row.sent_at) || '—' }}</td>
                <td class="is-reply">
                  <template v-if="row.reply_body">
                    {{ row.reply_body }}
                    <span v-if="row.replied_at" class="block text-stone-400">{{ formatTime(row.replied_at) }}</span>
                  </template>
                  <span v-else class="text-stone-400">—</span>
                </td>
                <td>
                  <input
                    type="text"
                    class="staff-roster-note"
                    maxlength="280"
                    placeholder="What you heard"
                    :value="noteValue(row)"
                    :data-recipient="row.id"
                    @input="onNoteInput(row, $event)"
                    @blur="saveNote(row)"
                    @keydown.enter.prevent="blurField"
                  />
                </td>
                <td class="is-check">
                  <input
                    type="checkbox"
                    :checked="row.sms"
                    :aria-label="`Future texts for ${row.client_name}`"
                    @change="onSmsChange(row, $event)"
                  />
                </td>
              </tr>
              <tr v-if="visible.length === 0">
                <td colspan="12" class="text-stone-500">No one matches.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, inject, onMounted, onUnmounted, ref, watch } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { staffFetch } from '../api'
import { useToast } from '../composables/useToast'
import { staffUserKey } from '../staffContext'
import type { StaffUser } from '../types'
import { friendlyError, networkErrorMessage } from '../utils/errors'
import BulldozerLoader from './BulldozerLoader.vue'

interface Recipient {
  id: number
  client_id: number
  client_name: string
  phone: string
  email: string
  program: string
  stage: string
  record_status: string
  staff_name: string
  status: string
  status_display: string
  error_message: string
  sent_at: string
  reply_body: string
  replied_at: string
  note: string
  sms: boolean
}

interface Campaign {
  id: number
  title: string
  body: string
  status: string
  created_at: string
  created_by_name: string
  approved_by_name: string
  approved_at: string
  declined_by_name: string
  declined_at: string
  recipient_count: number
  sent_count: number
  failed_count: number
  skipped_count: number
  pending_count: number
  reply_count: number
  note_count: number
  reply_rate: number | null
  recipients: Recipient[]
}

const filters = [
  { id: 'all', label: 'All' },
  { id: 'sent', label: 'Sent' },
  { id: 'failed', label: 'Failed' },
  { id: 'skipped', label: 'Same phone' },
  { id: 'replied', label: 'Replied' },
  { id: 'waiting', label: 'No reply' },
  { id: 'noted', label: 'Has note' },
] as const

type FilterId = (typeof filters)[number]['id']

const route = useRoute()
const toast = useToast()
const staffUser = inject(staffUserKey, ref<StaffUser | null>(null))
const isAdmin = computed(() => {
  const user = staffUser.value
  if (!user) return false
  return user.role === 'admin' || user.is_superuser === true
})
const campaign = ref<Campaign | null>(null)
const loading = ref(true)
const finishing = ref(false)
const error = ref('')
const query = ref('')
const filter = ref<FilterId>('all')
const draftNotes = ref<Record<number, string>>({})
let pollTimer: ReturnType<typeof setInterval> | null = null

const campaignId = computed(() => {
  const raw = route.params.id
  const value = Array.isArray(raw) ? raw[0] : raw
  const id = Number(value)
  return Number.isFinite(id) ? id : 0
})

const visible = computed(() => {
  const rows = campaign.value?.recipients || []
  const q = query.value.trim().toLowerCase()
  return rows.filter((row) => {
    if (filter.value === 'sent' && row.status !== 'sent') return false
    if (filter.value === 'failed' && row.status !== 'failed') return false
    if (filter.value === 'skipped' && row.status !== 'skipped') return false
    if (filter.value === 'replied' && !row.reply_body) return false
    if (filter.value === 'waiting' && (row.status !== 'sent' || row.reply_body)) return false
    if (filter.value === 'noted' && !(noteValue(row) || '').trim()) return false
    if (!q) return true
    const hay = [
      row.client_name,
      row.phone,
      row.email,
      row.program,
      row.stage,
      row.record_status,
      row.staff_name,
      row.reply_body,
      noteValue(row),
    ].join(' ').toLowerCase()
    return hay.includes(q)
  })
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

function statusClass(status: string) {
  if (status === 'sent') return 'staff-roster-ok'
  if (status === 'failed') return 'staff-roster-bad'
  if (status === 'pending') return 'staff-roster-wait'
  return 'text-stone-500'
}

function noteValue(row: Recipient) {
  const draft = draftNotes.value[row.id]
  return draft == null ? row.note : draft
}

function onNoteInput(row: Recipient, event: Event) {
  const value = (event.target as HTMLInputElement).value
  draftNotes.value = { ...draftNotes.value, [row.id]: value }
}

function blurField(event: Event) {
  ;(event.target as HTMLInputElement).blur()
}

function onSmsChange(row: Recipient, event: Event) {
  setSms(row, (event.target as HTMLInputElement).checked)
}

function mergeRecipients(next: Recipient[]) {
  const current = new Map((campaign.value?.recipients || []).map((row) => [row.id, row]))
  return next.map((row) => {
    const draft = draftNotes.value[row.id]
    if (draft == null) return row
    const previous = current.get(row.id)
    if (previous && previous.note === draft) {
      const rest = { ...draftNotes.value }
      delete rest[row.id]
      draftNotes.value = rest
      return row
    }
    return row
  })
}

async function load(silent = false) {
  if (!campaignId.value) {
    error.value = 'Text not found.'
    loading.value = false
    return
  }
  if (!silent) {
    loading.value = true
    error.value = ''
  }
  try {
    const resp = await staffFetch(`/api/staff/text-campaigns/${campaignId.value}/`)
    const data = await resp.json().catch(() => null)
    if (!resp.ok) {
      if (!silent) error.value = friendlyError(data, 'Could not load this text.')
      return
    }
    data.recipients = mergeRecipients(data.recipients || [])
    campaign.value = data
  } catch (e) {
    if (!silent) error.value = networkErrorMessage(e)
  } finally {
    loading.value = false
  }
}

async function patchRow(row: Recipient, payload: { note?: string; sms?: boolean }) {
  const resp = await staffFetch(
    `/api/staff/text-campaigns/${campaignId.value}/recipients/${row.id}/`,
    {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  )
  const data = await resp.json().catch(() => null)
  if (!resp.ok) {
    throw new Error(friendlyError(data, 'Could not save that row.'))
  }
  if (!campaign.value) return data
  campaign.value.recipients = campaign.value.recipients.map((item) =>
    item.id === row.id ? { ...item, ...data } : item,
  )
  campaign.value.note_count = campaign.value.recipients.filter((item) => item.note.trim()).length
  return data
}

async function saveNote(row: Recipient) {
  const draft = draftNotes.value[row.id]
  if (draft == null || draft === row.note) return
  try {
    await patchRow(row, { note: draft })
    const rest = { ...draftNotes.value }
    delete rest[row.id]
    draftNotes.value = rest
  } catch (e) {
    toast.error(e instanceof Error ? e.message : networkErrorMessage(e))
  }
}

async function setSms(row: Recipient, sms: boolean) {
  const previous = row.sms
  row.sms = sms
  try {
    await patchRow(row, { sms })
    toast.success(sms ? `${row.client_name} will get future texts.` : `${row.client_name} is off future texts.`)
  } catch (e) {
    row.sms = previous
    toast.error(e instanceof Error ? e.message : networkErrorMessage(e))
  }
}

async function postDecision(path: string, failure: string) {
  finishing.value = true
  try {
    const resp = await staffFetch(`/api/staff/text-campaigns/${campaignId.value}/${path}/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: '{}',
    })
    const data = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(data, failure))
      return
    }
    data.recipients = mergeRecipients(data.recipients || [])
    campaign.value = data
  } catch (e) {
    toast.error(networkErrorMessage(e))
  } finally {
    finishing.value = false
  }
}

async function approve() {
  const count = campaign.value?.pending_count || 0
  const ok = window.confirm(
    `Approve and send this to ${count} phone ${count === 1 ? 'number' : 'numbers'}?`,
  )
  if (!ok) return
  await postDecision('send', 'Could not send that text.')
}

async function decline() {
  const ok = window.confirm(`Don't send “${campaign.value?.title || 'this text'}”?`)
  if (!ok) return
  await postDecision('decline', 'Could not update that text.')
}

async function finishSending() {
  await postDecision('send', 'Could not finish sending.')
}

watch(campaignId, () => {
  query.value = ''
  filter.value = 'all'
  draftNotes.value = {}
  load()
})

onMounted(() => {
  load()
  pollTimer = setInterval(() => {
    if (campaign.value) load(true)
  }, 20000)
})

onUnmounted(() => {
  if (pollTimer) clearInterval(pollTimer)
})
</script>
