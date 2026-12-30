<template>
  <div id="client-credentials" class="staff-card p-4 space-y-3">
    <div class="staff-panel-header">
      <span class="material-symbols-outlined" aria-hidden="true">verified</span>
      <h3>Verified certificates</h3>
      <StaffTip text="Employers see these as Verified by MHH. Look at the real certificate before you add one." />
    </div>
    <p v-if="loading" class="text-sm text-stone-500">Loading certificates…</p>
    <template v-else-if="data">
      <p class="text-xs text-stone-500">
        {{ data.listed ? 'Employers can see this person’s work profile now.' : data.has_profile ? 'They have a work profile, but it is hidden from employers.' : 'They have not made a work profile. They sign in at /profiles/ with their phone number and MHH PIN.' }}
      </p>
      <ul class="divide-y divide-stone-100">
        <li v-for="row in data.credentials" :key="row.id" class="py-2 flex justify-between gap-3 items-start">
          <span class="min-w-0 text-sm">
            <strong class="block">{{ row.name }}</strong>
            <span class="text-xs text-stone-500">
              {{ row.expired ? 'Expired, so employers can’t see it. ' : '' }}Checked by {{ row.verified_by || 'staff' }}<template v-if="row.expires_on">, good until {{ row.expires_on }}</template>. {{ row.has_file ? 'They can download it.' : 'No file attached.' }}
            </span>
          </span>
          <button type="button" class="staff-btn staff-btn-ghost staff-btn-sm" :disabled="busy" @click="send('DELETE', `?id=${row.id}`)">Remove</button>
        </li>
      </ul>
      <div v-if="data.evidence.length">
        <h4 class="text-sm font-semibold">On file, not checked yet</h4>
        <ul class="divide-y divide-stone-100">
          <li v-for="row in data.evidence" :key="row.name + row.why" class="py-2 flex justify-between gap-3 items-center">
            <span class="min-w-0 text-sm"><strong class="block">{{ row.name }}</strong><span class="text-xs text-stone-500">{{ row.why }}</span></span>
            <button type="button" class="staff-btn staff-btn-secondary staff-btn-sm" @click="use(row)">Use this</button>
          </li>
        </ul>
      </div>
      <form class="space-y-2" @submit.prevent="add">
        <label class="block text-sm font-semibold">Certificate<input v-model="form.name" class="staff-input" maxlength="100" placeholder="California Guard Card" required /></label>
        <label class="block text-sm font-semibold">Who issued it (optional)<input v-model="form.issuer" class="staff-input" maxlength="100" /></label>
        <label class="block text-sm font-semibold">Expires (optional)<input v-model="form.expires_on" type="date" class="staff-input" /></label>
        <p v-if="form.document" class="text-xs text-stone-500">Using the file already in their Documents. <button type="button" class="staff-link font-semibold" @click="form.document = ''">Don’t use it</button></p>
        <label class="block text-sm font-semibold">Photo or PDF of it (optional)<input ref="file" type="file" class="staff-input" accept="image/*,.pdf" /></label>
        <p class="text-xs text-stone-500">The client can download this. Employers can’t see the file. To add one to a certificate above, enter the same name and details again.</p>
        <button class="staff-btn staff-btn-primary w-full" :disabled="busy">I checked it, mark verified</button>
      </form>
    </template>
  </div>
</template>

<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import { staffFetch } from '../api'
import { friendlyError, networkErrorMessage } from '../utils/errors'
import { useToast } from '../composables/useToast'
import StaffTip from './StaffTip.vue'

interface Data {
  credentials: { id: number; name: string; expires_on: string | null; verified_by: string; expired: boolean; has_file: boolean }[]
  evidence: { name: string; why: string; document?: number }[]
  listed: boolean
  has_profile: boolean
}

const props = defineProps<{ clientId: number }>()
const toast = useToast()
const loading = ref(true)
const busy = ref(false)
const data = ref<Data | null>(null)
const form = reactive({ name: '', issuer: '', expires_on: '', document: '' })
const file = ref<HTMLInputElement | null>(null)

function use(row: Data['evidence'][number]) {
  form.name = row.name
  form.document = row.document ? String(row.document) : ''
}

async function send(method: string, query = '', body?: FormData) {
  busy.value = true
  try {
    const response = await staffFetch(`/api/staff/clients/${props.clientId}/credentials/${query}`, {
      method,
      body,
    })
    const result = await response.json().catch(() => null)
    if (response.ok) data.value = result
    else toast.error(friendlyError(result, 'Could not load or save certificates.'))
    return response.ok
  } catch (error) {
    toast.error(networkErrorMessage(error))
    return false
  } finally {
    busy.value = false
  }
}

async function add() {
  const body = new FormData()
  for (const [key, value] of Object.entries(form)) body.append(key, value)
  const picked = file.value?.files?.[0]
  if (picked) body.append('file', picked)
  if (!(await send('POST', '', body))) return
  Object.assign(form, { name: '', issuer: '', expires_on: '', document: '' })
  if (file.value) file.value.value = ''
  toast.success('Marked verified.')
}

onMounted(async () => {
  await send('GET')
  loading.value = false
})
</script>

<style scoped>
ul {
  list-style: none;
  margin: 0;
  padding: 0;
}
</style>
