<template>
  <div class="block">
    <h1>My MHH card</h1>
    <p v-if="problem" class="toast err" role="alert">{{ problem }}</p>
    <p v-if="!card && !problem" role="status">Loading…</p>
    <div v-if="card" class="columns">
      <section class="panel">
        <ClientCard v-show="!back" class="mhh-card" :name="card.name" :code="card.code" />
        <ClientCardBack v-if="back" class="mhh-card" :link="link" />
        <div class="btns"><button class="btn" @click="back = !back">{{ back ? 'Show the front' : 'Show the back' }}</button></div>
        <p class="note">Scan the front at the MHH front door to check in. Turn your screen brightness up first.</p>
      </section>
      <div class="stack">
        <section v-if="apple || google || card.preview" class="panel">
          <h2>Keep it on your phone</h2>
          <div class="wallets">
            <a v-if="apple" class="btn main" :href="getApiUrl(`/api/card/${card.code}/mhh-card.pkpass`)">Add to Apple Wallet</a>
            <button v-else-if="card.preview" class="btn main" @click="show('Apple')">Add to Apple Wallet</button>
            <a v-if="google" class="btn main" :href="card.google_url">Add to Google Wallet</a>
            <button v-else-if="card.preview" class="btn main" @click="show('Google')">Add to Google Wallet</button>
          </div>
          <p v-if="card.preview && !(apple && google)" class="note">Preview only. MHH is still waiting on Apple and Google.</p>
        </section>
        <section v-if="card.visits" class="panel">
          <h2>My visits</h2>
          <VisitCounts :visits="card.visits" />
        </section>
        <section class="panel">
          <h2>Sharing it</h2>
          <p>The back has a code for your work profile. Show an employer the back, or send them your link.</p>
          <p class="note">Keep the front to yourself. Anyone with a picture of that barcode can check in as you and see your visit counts.</p>
        </section>
      </div>
    </div>

    <dialog v-if="card" ref="box" class="wallet-preview" :class="wallet.toLowerCase()" :aria-label="`${wallet} Wallet preview`" @click.self="box?.close()">
      <p class="tag">Preview only. Nothing is added to your phone.</p>
      <h2>{{ wallet }} Wallet</h2>
      <div v-if="!details" class="pass">
        <header><img src="/mhh-logo-dark.png" alt="Mission Hiring Hall" /><span><small>CLIENT</small>ID card</span></header>
        <small>PARTICIPANT NAME</small><strong class="who">{{ card.name }}</strong>
        <small>CLIENT ID</small><strong>{{ clientId }}</strong>
        <div class="bars"><svg ref="bars" role="img" :aria-label="`Barcode ${clientId}`"></svg>{{ clientId }}</div>
      </div>
      <dl v-else class="pass">
        <template v-if="link"><dt>My work profile</dt><dd><a :href="link" target="_blank" rel="noopener">{{ link }}</a></dd></template>
        <dt>How to use it</dt><dd>Scan this at the front door to check in.</dd>
        <dt>Address</dt><dd>169 11th St., San Francisco, CA 94103</dd>
        <dt>Phone</dt><dd>415.626.1919</dd>
      </dl>
      <div class="btns">
        <button class="btn" @click="flip">{{ details ? 'Show the card' : 'Show the details' }}</button>
        <button class="btn main" @click="box?.close()">Close preview</button>
      </div>
    </dialog>
  </div>
</template>

<script setup lang="ts">
import JsBarcode from 'jsbarcode'
import { computed, nextTick, onMounted, ref } from 'vue'
import { getApiUrl } from '../config/api'
import ClientCard from '../shared/ClientCard.vue'
import ClientCardBack from '../shared/ClientCardBack.vue'
import VisitCounts, { type Visits } from '../shared/VisitCounts.vue'
import { door } from './api'
import { useTask } from './useTask'

interface Card { name: string; code: string; apple: boolean; google_url: string; preview: boolean; visits?: Visits }

const props = defineProps<{ link: string }>()
const emit = defineEmits<{ signedOut: [] }>()
const { problem, attempt } = useTask(() => emit('signedOut'))
const card = ref<Card | null>(null)
const back = ref(false)
const details = ref(false)
const wallet = ref('Apple')
const box = ref<HTMLDialogElement | null>(null)
const bars = ref<SVGSVGElement | null>(null)
const link = computed(() => props.link)
const clientId = computed(() => card.value?.code.replace(/^MHH/, 'MHH-') ?? '')
const apple = computed(() => card.value?.apple && !/android/i.test(navigator.userAgent))
const google = computed(() => card.value?.google_url && !/iphone|ipad/i.test(navigator.userAgent))

async function draw() {
  await nextTick()
  if (bars.value && card.value) JsBarcode(bars.value, card.value.code, { format: 'CODE128', width: 2, height: 70, margin: 0, displayValue: false })
}
async function show(name: string) {
  wallet.value = name
  details.value = false
  box.value?.showModal()
  await draw()
}
async function flip() {
  details.value = !details.value
  await draw()
}
onMounted(() => attempt(async () => {
  card.value = await door('client').call<Card>('profiles/me/card/')
}))
</script>
