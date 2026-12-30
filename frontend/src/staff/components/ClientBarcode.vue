<template>
  <div id="client-barcode" class="staff-card p-4 space-y-3">
    <div class="staff-panel-header">
      <span class="material-symbols-outlined" aria-hidden="true">barcode</span>
      <h3>ID card</h3>
      <StaffTip text="Every client has their own. Scanning it at the lobby check-in signs them in and adds a note here." />
    </div>
    <p v-if="loading" class="text-sm text-stone-500">Loading barcode…</p>
    <ClientCard v-if="code" ref="card" class="id-card" :name="name" :code="code" />
    <button v-if="code" type="button" class="staff-btn staff-btn-secondary w-full" @click="print">
      <span class="material-symbols-outlined" aria-hidden="true">print</span>
      Print card
    </button>
    <template v-if="code">
      <p class="text-xs text-stone-500">
        Send them a link to this card on their phone. Anyone with the link can check in as them and see their visit counts.
      </p>
      <div class="grid grid-cols-1 gap-2">
        <button type="button" class="staff-btn staff-btn-secondary" :disabled="sending" @click="send('sms')">Text it</button>
        <button type="button" class="staff-btn staff-btn-secondary" :disabled="sending" @click="send('email')">Email it</button>
        <button type="button" class="staff-btn staff-btn-secondary" @click="copyLink">Copy link</button>
      </div>
      <a :href="cardLink" target="_blank" rel="noopener" class="staff-link text-xs font-semibold">See what they see</a>
    </template>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { staffFetch } from '../api'
import { friendlyError, networkErrorMessage } from '../utils/errors'
import { useToast } from '../composables/useToast'
import ClientCard from '../../shared/ClientCard.vue'
import StaffTip from './StaffTip.vue'

const props = defineProps<{ clientId: number }>()
const toast = useToast()
const loading = ref(true)
const code = ref('')
const name = ref('')
const card = ref<InstanceType<typeof ClientCard> | null>(null)
const sending = ref(false)
const cardLink = computed(() => `${window.location.origin}/card/?c=${code.value}`)

async function send(delivery: 'sms' | 'email') {
  sending.value = true
  try {
    const response = await staffFetch(`/api/staff/clients/${props.clientId}/barcode/`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ delivery }),
    })
    const body = await response.json().catch(() => null)
    if (response.ok) toast.success(body.detail)
    else toast.error(friendlyError(body, 'Could not send the link.'))
  } catch (error) {
    toast.error(networkErrorMessage(error))
  } finally {
    sending.value = false
  }
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(cardLink.value)
    toast.success('Link copied.')
  } catch {
    toast.error('Could not copy the link.')
  }
}

// Prints only the card, at the size of a real plastic card, from a hidden page.
function print() {
  const svg = card.value?.svg
  if (!svg) return
  const frame = document.createElement('iframe')
  frame.style.cssText = 'position:fixed;width:0;height:0;border:0'
  document.body.appendChild(frame)
  const page = frame.contentWindow
  if (!page) return
  page.document.body.innerHTML = svg.outerHTML
  // Browsers skip background colors when printing unless told not to.
  page.document
    .querySelector('svg')
    ?.setAttribute('style', 'width:3.375in;height:2.125in;print-color-adjust:exact;-webkit-print-color-adjust:exact')
  page.addEventListener('afterprint', () => setTimeout(() => frame.remove()))
  let printed = false
  const go = () => {
    if (printed) return
    printed = true
    page.focus()
    page.print()
  }
  // Wait for the logo, but not forever.
  page.document.querySelector('image')?.addEventListener('load', go)
  setTimeout(go, 1500)
}

onMounted(async () => {
  try {
    const response = await staffFetch(`/api/staff/clients/${props.clientId}/barcode/`)
    const body = await response.json().catch(() => null)
    if (!response.ok) {
      toast.error(friendlyError(body, 'Could not load the ID card.'))
      return
    }
    name.value = body.name
    code.value = body.code
  } catch (error) {
    toast.error(networkErrorMessage(error))
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.id-card {
  display: block;
  width: 100%;
  max-width: 28rem;
  margin: 0 auto;
}
</style>
