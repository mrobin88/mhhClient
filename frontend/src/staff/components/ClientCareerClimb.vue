<template>
  <div id="career-climb" class="staff-card p-4 space-y-3">
    <div class="staff-panel-header">
      <span class="material-symbols-outlined" aria-hidden="true">keyboard</span>
      <h3>MHH PIN and Career Climb</h3>
      <StaffTip text="Clients sign in to their work profile and the Career Climb typing game with their phone number and this PIN. Their game scores show up here." />
    </div>
    <p v-if="loading" class="text-sm text-stone-500">Loading progress…</p>
    <template v-else>
      <template v-if="progress">
        <p class="text-xs text-stone-500">
          {{ progress.nickname }} · {{ progress.levels_done }} level(s) done · {{ progress.minutes }} min over
          {{ progress.days }} day(s)<template v-if="lastPlayed"> · last played {{ lastPlayed }}</template>
        </p>
        <table v-if="progress.speeds.length" class="w-full text-sm">
          <thead>
            <tr class="text-left text-xs text-stone-500 border-b border-stone-200">
              <th class="py-1.5 font-semibold">Words per minute</th>
              <th class="py-1.5 font-semibold">Start</th>
              <th class="py-1.5 font-semibold">Now</th>
              <th class="py-1.5 font-semibold">Runs</th>
            </tr>
          </thead>
          <tbody>
            <tr v-for="speed in progress.speeds" :key="speed.label" class="border-b border-stone-100">
              <td class="py-1.5">{{ speed.label }}</td>
              <td class="py-1.5">{{ speed.start }}</td>
              <td class="py-1.5 font-semibold">{{ speed.now }}</td>
              <td class="py-1.5">{{ speed.runs }}</td>
            </tr>
          </tbody>
        </table>
      </template>
      <p v-else class="text-sm text-stone-500">
        {{ hasPin ? 'Has a PIN, but has not played yet.' : 'No MHH PIN yet.' }}
      </p>
      <div v-if="pin" class="staff-stat-tile space-y-1" role="status">
        <p class="text-xs text-stone-500">New PIN. Write it down now. It will not be shown again.</p>
        <p class="text-2xl font-bold">{{ pin }}</p>
      </div>
      <button type="button" class="staff-btn staff-btn-secondary w-full" :disabled="creating" @click="createPin">
        {{ creating ? 'Making a PIN…' : hasPin ? 'Make a new PIN' : 'Make an MHH PIN' }}
      </button>
      <p class="text-xs text-stone-500 break-words">
        If they forget it, they can reset it by text at the work profile sign-in page. Clients play at <strong>{{ gameUrl }}</strong>. Use a computer where no staff member is signed in, so they
        cannot open client records.
      </p>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { staffFetch } from '../api'
import { friendlyError, networkErrorMessage } from '../utils/errors'
import { useToast } from '../composables/useToast'
import StaffTip from './StaffTip.vue'

interface ClimbProgress {
  nickname: string
  speeds: Array<{ label: string; runs: number; start: number; now: number }>
  levels_done: number
  minutes: number
  days: number
  last_played: string | null
}

const props = defineProps<{ clientId: number }>()
const toast = useToast()
const loading = ref(true)
const creating = ref(false)
const hasPin = ref(false)
const pin = ref('')
const progress = ref<ClimbProgress | null>(null)
// staticwebapp.config.json sends /climb to the game. Vite needs the full file name.
const gameUrl = `${window.location.origin}/climb${import.meta.env.DEV ? '/index.html' : ''}`
const lastPlayed = computed(() =>
  progress.value?.last_played ? new Date(`${progress.value.last_played}T12:00:00`).toLocaleDateString() : '',
)

async function request(method: 'GET' | 'POST') {
  try {
    const response = await staffFetch(`/api/staff/clients/${props.clientId}/climb/`, { method })
    const body = await response.json().catch(() => null)
    if (!response.ok) {
      toast.error(friendlyError(body, 'Could not load Career Climb.'))
      return
    }
    hasPin.value = body.has_pin
    pin.value = body.pin || ''
    progress.value = body.progress
  } catch (error) {
    toast.error(networkErrorMessage(error))
  }
}

async function createPin() {
  if (hasPin.value && !window.confirm('Make a new PIN? The old one will stop working. Their scores are kept.')) return
  creating.value = true
  await request('POST')
  creating.value = false
}

onMounted(async () => {
  await request('GET')
  loading.value = false
})
</script>
