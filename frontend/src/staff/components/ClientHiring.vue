<template>
  <div id="client-hiring" class="staff-card p-4 space-y-3">
    <div class="staff-panel-header">
      <span class="material-symbols-outlined" aria-hidden="true">handshake</span>
      <h3>Hiring activity</h3>
      <StaffTip text="Only MHH staff see this. An employer sees only their own contact with this person." />
    </div>
    <p v-if="loading" class="text-sm text-stone-500">Loading hiring activity…</p>
    <div v-else-if="!data" class="text-sm space-y-2">
      <p>Could not load hiring activity.</p>
      <button type="button" class="staff-btn staff-btn-secondary staff-btn-sm" @click="load">Retry</button>
    </div>
    <template v-else>
      <p v-if="data.hired_at" class="text-sm">
        <strong>Said they were hired on {{ day(data.hired_at) }}.</strong>
        {{ data.proof_at ? 'Proof received, in their Documents.' : 'Waiting for proof of employment.' }}
      </p>
      <p v-if="!data.contacts.length" class="text-sm text-stone-600">No applications or employer contacts yet.</p>
      <ul v-else class="divide-y divide-stone-100">
        <li v-for="row in data.contacts" :key="row.id" class="py-3 flex flex-wrap items-center justify-between gap-3">
          <span class="min-w-0 flex-1 basis-56 text-sm break-words">
            <strong>{{ row.company }}</strong>
            <span class="block text-xs text-stone-500">{{ row.source_label }} on {{ day(row.created_at) }}: {{ row.about }}</span>
            <span class="block text-xs text-stone-500">
              {{ row.message_count }} {{ row.message_count === 1 ? 'message' : 'messages' }}<template v-if="row.hire_form">.
              {{ FORM[row.hire_form] }}</template>
            </span>
          </span>
          <select class="staff-input status" :value="row.status" :disabled="busy" :aria-label="`Status with ${row.company}`" @change="setStatus(row, $event)">
            <option v-for="[key, label] in data.statuses" :key="key" :value="key">{{ label }}</option>
          </select>
        </li>
      </ul>
      <RouterLink v-if="data.contacts.length" class="staff-link text-sm" to="/jobs-employers">Read messages and sign forms in Jobs and employers</RouterLink>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { staffFetch } from '../api'
import { friendlyError, networkErrorMessage } from '../utils/errors'
import { useToast } from '../composables/useToast'
import StaffTip from './StaffTip.vue'

interface Row {
  id: number; company: string; source_label: string; about: string; status: string
  created_at: string; message_count: number; hire_form: '' | 'signed' | 'done' | 'recorded'
}
interface Data {
  statuses: [string, string][]; hired_at: string | null; proof_at: string | null; contacts: Row[]
}

const FORM = {
  signed: 'Hiring form needs MHH’s signature',
  done: 'Hiring form finished. The placement still needs to be confirmed',
  recorded: 'Hiring form finished and placement recorded',
}

const props = defineProps<{ clientId: number }>()
const toast = useToast()
const loading = ref(true)
const busy = ref(false)
const data = ref<Data | null>(null)
const day = (value: string) => new Date(value).toLocaleDateString()

async function load() {
  loading.value = true
  try {
    const response = await staffFetch(`/api/staff/clients/${props.clientId}/hiring/`)
    data.value = response.ok ? await response.json() : null
  } catch {
    data.value = null
  }
  loading.value = false
}

async function setStatus(row: Row, event: Event) {
  const box = event.target as HTMLSelectElement
  const status = box.value
  busy.value = true
  try {
    const response = await staffFetch(`/api/staff/profiles/contacts/${row.id}/`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ status }),
    })
    if (response.ok) {
      row.status = status
      toast.success('Status saved.')
    } else {
      box.value = row.status
      toast.error(friendlyError(await response.json().catch(() => null), 'Could not save the status.'))
    }
  } catch (error) {
    box.value = row.status
    toast.error(networkErrorMessage(error))
  } finally {
    busy.value = false
  }
}

onMounted(load)
</script>

<style scoped>
ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
.status {
  width: auto;
}
</style>
