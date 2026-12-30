<template>
  <!-- 1012 x 638 is a standard plastic card at 300 dots per inch, so it prints at the right size. -->
  <svg
    ref="root"
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 1012 638"
    role="img"
    :aria-label="`Client identification card for ${name}, ${clientId}`"
    font-family="Helvetica, Arial, sans-serif"
    fill="#1f1f1f"
  >
    <defs>
      <clipPath id="card-edge"><rect width="1012" height="638" rx="36" /></clipPath>
      <clipPath id="card-photo"><rect x="42" y="196" width="252" height="296" /></clipPath>
    </defs>
    <g clip-path="url(#card-edge)">
      <rect width="1012" height="638" fill="#fff" />
      <image :href="logo" x="42" y="34" width="310" height="120" preserveAspectRatio="xMinYMid meet" />
      <text x="970" y="106" text-anchor="end" font-size="25" letter-spacing="1.5">CLIENT IDENTIFICATION</text>
      <rect x="42" y="168" width="928" height="5" fill="#e69225" />

      <!-- Stand-in until the system stores client photos. -->
      <g clip-path="url(#card-photo)">
        <rect x="42" y="196" width="252" height="296" fill="#dcdde1" />
        <circle cx="168" cy="296" r="50" fill="#a9abb1" />
        <ellipse cx="168" cy="492" rx="118" ry="122" fill="#a9abb1" />
      </g>

      <text x="330" y="218" font-size="23">Participant name</text>
      <text x="330" y="270" :font-size="nameSize" font-weight="700">{{ name }}</text>
      <text x="330" y="310" font-size="23">Client ID</text>
      <text x="330" y="350" font-size="36" letter-spacing="1">{{ clientId }}</text>
      <svg ref="bars" />

      <rect y="518" width="1012" height="120" fill="#e69225" />
      <text x="506" y="568" text-anchor="middle" font-size="27">169 11th St., San Francisco, CA 94103</text>
      <text x="506" y="608" text-anchor="middle" font-size="27">missionhiringhall.org | 415.626.1919</text>
    </g>
    <rect x="1" y="1" width="1010" height="636" rx="35" fill="none" stroke="#d6d3d1" stroke-width="2" />
  </svg>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import JsBarcode from 'jsbarcode'

const props = defineProps<{ name: string; code: string }>()
const root = ref<SVGSVGElement | null>(null)
const bars = ref<SVGSVGElement | null>(null)
const logo = `${window.location.origin}/mhh-logo-dark.png`
const clientId = computed(() => props.code.replace(/^MHH/, 'MHH-'))
// Long names shrink to stay on the card.
const nameSize = computed(() => Math.max(20, Math.min(48, 640 / (props.name.length * 0.6))))

function draw() {
  if (!bars.value) return
  JsBarcode(bars.value, props.code, { format: 'CODE128', width: 4, height: 100, margin: 0, displayValue: false })
  // Fill the space on the card, whatever size the barcode was drawn at.
  for (const [key, value] of Object.entries({ x: 330, y: 380, width: 640, height: 112, preserveAspectRatio: 'none' })) {
    bars.value.setAttribute(key, String(value))
  }
}

onMounted(draw)
watch(() => props.code, draw)
defineExpose({ svg: root })
</script>
