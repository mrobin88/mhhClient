<template>
  <section class="space-y-3">
    <CardSkeleton v-if="loading" variant="list" :count="6" />
    <div v-else-if="!data" class="staff-card p-4 text-center space-y-3">
      <p class="text-sm">Could not load this page.</p>
      <button type="button" class="staff-btn staff-btn-secondary" @click="load">Retry</button>
    </div>
    <template v-else>
      <div class="staff-card p-4">
        <div class="staff-panel-header">
          <span class="material-symbols-outlined" aria-hidden="true">handshake</span>
          <h3>Jobs and employers</h3>
          <StaffTip text="Applications and employer messages from the site show up here by themselves. Change the status as things move along." />
        </div>
        <dl class="counts">
          <div v-for="[label, value] in counts" :key="label">
            <dd class="text-2xl font-bold">{{ value }}</dd>
            <dt class="text-xs text-stone-500">{{ label }}</dt>
          </div>
        </dl>
      </div>

      <div v-if="waiting.length || newEvents.length" class="staff-card p-4">
        <h3 class="font-semibold">Waiting for MHH</h3>
        <p v-if="!data.can_approve" class="text-xs text-stone-500">Only an admin can approve these.</p>
        <ul class="divide-y divide-stone-100">
          <li v-for="row in waiting" :key="`e${row.id}`" class="py-3 space-y-2">
            <p class="text-sm"><strong>{{ row.company }}</strong> wants employer access. {{ row.status_label }}.</p>
            <p class="text-xs text-stone-500">{{ row.contact_name }} · {{ row.email }} · {{ row.phone }} · Hiring for: {{ row.hiring_for }}</p>
            <div v-if="data.can_approve" class="flex flex-wrap gap-2">
              <button v-if="row.status === 'new'" type="button" class="staff-btn staff-btn-primary staff-btn-sm" :disabled="busy" @click="employer(row.id, 'approve')">I checked them, approve</button>
              <button v-else type="button" class="staff-btn staff-btn-primary staff-btn-sm" :disabled="busy" @click="employer(row.id, 'paid')">Fee paid, turn on access</button>
              <button type="button" class="staff-btn staff-btn-secondary staff-btn-sm" :disabled="busy" @click="employer(row.id, 'decline')">Decline</button>
            </div>
          </li>
          <li v-for="row in newEvents" :key="`v${row.id}`" class="py-3 space-y-2">
            <p class="text-sm"><strong>{{ row.company }}</strong> wants a {{ row.kind.toLowerCase() }} on {{ row.date }}.</p>
            <p class="text-xs text-stone-500">They need: {{ row.need }}</p>
            <div v-if="data.can_approve" class="flex flex-wrap gap-2">
              <button type="button" class="staff-btn staff-btn-primary staff-btn-sm" :disabled="busy" @click="post(`events/${row.id}/`, { status: 'booked' })">Mark booked</button>
              <button type="button" class="staff-btn staff-btn-secondary staff-btn-sm" :disabled="busy" @click="post(`events/${row.id}/`, { status: 'declined' })">Decline</button>
            </div>
          </li>
        </ul>
      </div>

      <div v-if="data.hire_forms.length" class="staff-card p-4">
        <h3 class="font-semibold">Employment verification forms</h3>
        <p class="text-xs text-stone-500">The employer filled in the OEWD form. Read it, then sign for MHH. The finished form is saved in the client’s Documents.</p>
        <ul class="divide-y divide-stone-100">
          <li v-for="row in data.hire_forms" :key="row.id" class="py-3 space-y-2">
            <p class="text-sm">
              <RouterLink class="staff-link font-semibold" :to="`/clients/${row.client_id}`">{{ row.name }}</RouterLink>,
              {{ row.job_title }} at <strong>{{ row.company }}</strong>.
              {{ row.provider_signed_at ? `Finished, signed by ${row.provider_name}.` : `Signed by ${row.signer_name}. Needs MHH’s signature.` }}
            </p>
            <div class="flex flex-wrap gap-2">
              <a class="staff-btn staff-btn-secondary staff-btn-sm" :href="getApiUrl(`/api/staff/hire-forms/${row.id}/pdf/`)" target="_blank" rel="noopener">Open the form</a>
              <button v-if="!row.provider_signed_at && signing !== row.id" type="button" class="staff-btn staff-btn-primary staff-btn-sm" @click="startSigning(row.id)">Sign for MHH</button>
            </div>
            <p v-if="row.recorded" class="text-xs text-stone-500">Placement recorded in MHH’s records.</p>
            <form v-else-if="row.provider_signed_at" class="placement" @submit.prevent="recordPlacement(row, $event)">
              <p class="text-sm"><strong>Add this to MHH’s job placements?</strong> {{ row.job_title }} at {{ row.company }}, ${{ row.hourly_wage }} an hour, {{ Number(row.weekly_hours) }} hours a week, starting {{ new Date(`${row.start_date}T12:00`).toLocaleDateString() }}.</p>
              <div class="flex flex-wrap items-center gap-2">
                <select name="work_type" class="staff-input status" :aria-label="`Work type for ${row.name}`">
                  <option v-for="[key, label] in data.work_types" :key="key" :value="key" :selected="key === (Number(row.weekly_hours) >= 35 ? 'full_time' : 'part_time')">{{ label }}</option>
                </select>
                <button class="staff-btn staff-btn-primary staff-btn-sm" :disabled="busy">Add to placements</button>
              </div>
            </form>
            <form v-if="signing === row.id && !row.provider_signed_at" class="sign" @submit.prevent="signForm(row)">
              <SignaturePad v-model="sign" />
              <div class="flex flex-wrap gap-2">
                <button class="staff-btn staff-btn-primary" :disabled="busy">I read it, sign and finish</button>
                <button type="button" class="staff-btn staff-btn-secondary" @click="signing = 0">Cancel</button>
              </div>
            </form>
          </li>
        </ul>
      </div>

      <div v-if="data.hired.length" class="staff-card p-4">
        <h3 class="font-semibold">Said they were hired</h3>
        <ul class="divide-y divide-stone-100">
          <li v-for="row in data.hired" :key="row.client_id" class="py-2 flex justify-between gap-3 text-sm">
            <RouterLink class="staff-link font-semibold" :to="`/clients/${row.client_id}`">{{ row.name }}</RouterLink>
            <span>{{ row.proof_at ? 'Proof received, in their Documents' : 'Waiting for proof of employment' }}</span>
          </li>
        </ul>
      </div>

      <div class="staff-card p-4">
        <h3 class="font-semibold">Who’s talking to whom</h3>
        <p v-if="!data.contacts.length" class="text-sm text-stone-600">Nothing yet.</p>
        <ul class="divide-y divide-stone-100">
          <li v-for="row in data.contacts" :key="row.id" class="py-3 flex flex-wrap items-center justify-between gap-3">
            <span class="min-w-0 flex-1 basis-56 text-sm">
              <RouterLink class="staff-link font-semibold" :to="`/clients/${row.client_id}`">{{ row.name }}</RouterLink>
              and <strong>{{ row.company }}</strong>
              <span class="block text-xs text-stone-500 break-words">{{ row.source_label }} on {{ new Date(row.created_at).toLocaleDateString() }}: {{ row.about }}</span>
            </span>
            <button v-if="row.message_count" type="button" class="staff-btn staff-btn-secondary staff-btn-sm" :aria-expanded="reading?.id === row.id" @click="read(row.id)">
              {{ reading?.id === row.id ? 'Close' : `Read ${row.message_count} ${row.message_count === 1 ? 'message' : 'messages'}` }}
            </button>
            <select class="staff-input status" :value="row.status" :aria-label="`Status for ${row.name} and ${row.company}`" @change="post(`contacts/${row.id}/`, { status: ($event.target as HTMLSelectElement).value })">
              <option v-for="[key, label] in data.statuses" :key="key" :value="key">{{ label }}</option>
            </select>
            <div v-if="reading?.id === row.id" class="thread text-sm">
              <p v-for="m in reading.messages" :key="m.id">
                <strong>{{ m.sender === 'client' ? row.name : row.company }}</strong>
                <span class="text-xs text-stone-500">, {{ new Date(m.created_at).toLocaleString() }}</span><br />{{ m.body }}
              </p>
              <p v-if="reading.ended_by" class="text-xs text-stone-500">{{ reading.ended_by === 'client' ? row.name : row.company }} ended this conversation.</p>
            </div>
          </li>
        </ul>
      </div>

      <div v-if="active.length" class="staff-card p-4">
        <h3 class="font-semibold">Employers with access</h3>
        <p v-if="newPassword" class="text-sm" role="status">New password for {{ newPassword.company }}: <strong class="select-all">{{ newPassword.password }}</strong>. It is shown once.</p>
        <ul class="divide-y divide-stone-100">
          <li v-for="row in active" :key="row.id" class="py-3 flex flex-wrap items-center justify-between gap-2">
            <span class="text-sm"><strong>{{ row.company }}</strong><span class="block text-xs text-stone-500">{{ row.contact_name }} · {{ row.email }} · {{ row.phone }}</span></span>
            <span v-if="data.can_approve" class="flex gap-2">
              <button type="button" class="staff-btn staff-btn-secondary staff-btn-sm" :disabled="busy" @click="resetPassword(row)">New password</button>
              <button type="button" class="staff-btn staff-btn-secondary staff-btn-sm" :disabled="busy" @click="employer(row.id, 'decline')">Turn off access</button>
            </span>
          </li>
        </ul>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { getApiUrl } from '../../config/api'
import SignaturePad, { type Signature } from '../../shared/SignaturePad.vue'
import { staffFetch } from '../api'
import { useToast } from '../composables/useToast'
import { networkErrorMessage } from '../utils/errors'
import CardSkeleton from './dashboard/CardSkeleton.vue'
import StaffTip from './StaffTip.vue'

interface Employer {
  id: number; company: string; contact_name: string; email: string; phone: string
  hiring_for: string; status: string; status_label: string
}
interface Data {
  can_approve: boolean
  statuses: [string, string][]
  counts: { applied: number; employer: number; interview: number; hired: number }
  contacts: {
    id: number; client_id: number; name: string; company: string; source_label: string
    about: string; status: string; created_at: string; message_count: number
  }[]
  my_name: string
  work_types: [string, string][]
  hire_forms: {
    start_date: string; hourly_wage: string; weekly_hours: string; recorded: boolean
    id: number; client_id: number; name: string; company: string; job_title: string; signer_name: string
    signed_at: string; provider_name: string; provider_signed_at: string | null
  }[]
  hired: { client_id: number; name: string; proof_at: string | null }[]
  employers: Employer[]
  events: { id: number; company: string; kind: string; date: string; need: string; status: string }[]
}

const toast = useToast()
const loading = ref(true)
const busy = ref(false)
const data = ref<Data | null>(null)
const signing = ref(0)
const reading = ref<null | { id: number; ended_by: string; messages: { id: number; sender: string; body: string; created_at: string }[] }>(null)
const sign = ref<Signature>({ signer_name: '', signature: '', sign_typed: false })
const newPassword = ref<{ company: string; password: string } | null>(null)

const waiting = computed(() => data.value?.employers.filter((e) => ['new', 'payment'].includes(e.status)) ?? [])
const active = computed(() => data.value?.employers.filter((e) => e.status === 'active') ?? [])
const newEvents = computed(() => data.value?.events.filter((e) => e.status === 'new') ?? [])
const counts = computed<[string, number][]>(() => {
  const c = data.value!.counts
  return [['Applications', c.applied], ['Employers reached out', c.employer], ['Interviews', c.interview], ['Hired', c.hired]]
})

async function load() {
  try {
    const response = await staffFetch('/api/staff/profiles/')
    data.value = response.ok ? await response.json() : null
  } catch (error) {
    toast.error(networkErrorMessage(error))
  } finally {
    loading.value = false
  }
}

async function post(path: string, body: unknown, area = 'profiles') {
  busy.value = true
  try {
    const response = await staffFetch(`/api/staff/${area}/${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
    const result = await response.json().catch(() => null)
    if (!response.ok) toast.error(result?.detail || 'Could not save that.')
    await load()
    return response.ok ? result : null
  } catch (error) {
    toast.error(networkErrorMessage(error))
    return null
  } finally {
    busy.value = false
  }
}

const employer = (id: number, action: string) => post(`employers/${id}/`, { action })

async function read(id: number) {
  if (reading.value?.id === id) {
    reading.value = null
    return
  }
  try {
    const response = await staffFetch(`/api/staff/profiles/contacts/${id}/messages/`)
    if (response.ok) reading.value = { id, ...(await response.json()) }
    else toast.error('Could not load the messages.')
  } catch (error) {
    toast.error(networkErrorMessage(error))
  }
}

function startSigning(id: number) {
  sign.value = { signer_name: data.value!.my_name, signature: '', sign_typed: false }
  signing.value = id
}

async function recordPlacement(row: Data['hire_forms'][number], event: Event) {
  const work_type = new FormData(event.target as HTMLFormElement).get('work_type')
  if (await post(`${row.id}/placement/`, { work_type }, 'hire-forms')) toast.success('Added to job placements.')
}

async function signForm(row: Data['hire_forms'][number]) {
  if (!(await post(`${row.id}/sign/`, { ...sign.value, signed_at: row.signed_at }, 'hire-forms'))) return
  signing.value = 0
  toast.success('Signed and saved in their Documents.')
}

async function resetPassword(row: Employer) {
  const result = await employer(row.id, 'password')
  if (result) newPassword.value = { company: row.company, password: result.password }
}

onMounted(load)
</script>

<style scoped>
.thread {
  flex-basis: 100%;
  max-height: 20rem;
  overflow-y: auto;
  white-space: pre-line;
  overflow-wrap: anywhere;
}
.sign {
  max-width: 32rem;
}
.counts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(7.5rem, 1fr));
  gap: 0.75rem;
  margin: 0;
}
dd,
h3 {
  margin: 0;
}
ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
p {
  margin-top: 0;
}
.status {
  width: 10rem;
}
</style>
