<template>
  <main class="page">
    <p class="brand">Mission Hiring Hall</p>
    <h1>My MHH card</h1>
    <p v-if="problem" class="problem" role="alert">{{ problem }}</p>
    <p v-else-if="!card">Loading your card…</p>
    <p v-else>Scan this at the front door to check in.</p>

    <ClientCard v-if="card" class="id-card" :name="card.name" :code="card.code" />

    <!-- The same barcode again, big enough for any scanner to read off a phone. -->
    <div v-show="card" class="barcode">
      <svg ref="svg" role="img" :aria-label="`Barcode ${card?.code}`" />
    </div>

    <template v-if="card">
      <a v-if="card.apple && !isAndroid" class="wallet" :href="appleUrl">Add to Apple Wallet</a>
      <a v-if="card.google_url && !isApplePhone" class="wallet" :href="card.google_url">Add to Google Wallet</a>
      <p class="hint">Take a screenshot so you always have it. Turn your screen brightness up when you scan.</p>
      <p class="hint">This is just for you. Anyone with it can check in as you and see your visit counts.</p>

      <section v-if="card.visits" class="visits">
        <h2>My visits</h2>
        <VisitCounts :visits="card.visits" />
      </section>
    </template>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import JsBarcode from 'jsbarcode'
import { getApiUrl } from '../config/api'
import ClientCard from '../shared/ClientCard.vue'
import VisitCounts, { type Visits } from '../shared/VisitCounts.vue'

interface Card {
  name: string
  code: string
  apple: boolean
  google_url: string
  visits: Visits
}

const card = ref<Card | null>(null)
const problem = ref('')
const svg = ref<SVGSVGElement | null>(null)
const isAndroid = /android/i.test(navigator.userAgent)
const isApplePhone = /iphone|ipad/i.test(navigator.userAgent)
const appleUrl = computed(() => getApiUrl(`/api/card/${card.value?.code}/mhh-card.pkpass`))

onMounted(async () => {
  try {
    const response = await fetch(getApiUrl('/api/card/'), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ code: new URLSearchParams(window.location.search).get('c') }),
    })
    const body = await response.json().catch(() => ({}))
    if (!response.ok) {
      problem.value = response.status === 404 ? body.detail : 'Something went wrong. Wait a minute and try again.'
      return
    }
    JsBarcode(svg.value, body.code, { format: 'CODE128', width: 3, height: 130, margin: 24, displayValue: false })
    card.value = body
  } catch {
    problem.value = 'No connection. Check your internet and try again.'
  }
})
</script>

<style>
body {
  margin: 0;
  background: #f3f4f1;
}
</style>

<style scoped>
.page {
  box-sizing: border-box;
  max-width: 28rem;
  margin: 0 auto;
  padding: 2rem 1rem;
  font-family: system-ui, -apple-system, 'Segoe UI', sans-serif;
  line-height: 1.4;
  color: #1c1917;
}

.brand {
  margin: 0;
  font-size: 0.75rem;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-transform: uppercase;
  color: #9a5200;
}

h1 {
  margin: 0.2rem 0 0;
  font-size: 1.75rem;
  color: #1f1f1f;
}

.problem {
  color: #991b1b;
}

.id-card {
  display: block;
  width: 100%;
  margin-top: 1rem;
  filter: drop-shadow(0 2px 6px rgb(0 0 0 / 0.15));
}

.barcode {
  margin: 1rem 0;
  background: #fff;
  border-radius: 0.85rem;
  text-align: center;
}

.barcode svg {
  display: block;
  margin: 0 auto;
  max-width: 100%;
  height: auto;
}

.wallet {
  display: block;
  margin-bottom: 0.7rem;
  padding: 0.95rem;
  border-radius: 0.65rem;
  background: #1c1917;
  color: #fff;
  font-weight: 700;
  text-align: center;
  text-decoration: none;
}

.visits {
  margin-top: 1.25rem;
  padding: 1rem;
  background: #fff;
  border-radius: 0.85rem;
}

.visits h2 {
  margin: 0 0 0.5rem;
  font-size: 1.15rem;
}

.hint {
  font-size: 0.9rem;
  color: #57534e;
}
</style>
