<template>
  <!-- The same size as the front, so both sides print on one plastic card. -->
  <svg
    ref="root"
    xmlns="http://www.w3.org/2000/svg"
    viewBox="0 0 1012 638"
    role="img"
    :aria-label="link ? `Back of the card, with a code for the work profile at ${link}` : 'Back of the card'"
    font-family="Helvetica, Arial, sans-serif"
    fill="#1f1f1f"
  >
    <rect width="1012" height="638" rx="36" fill="#fff" />
    <template v-if="link">
      <svg x="42" y="60" width="400" height="400" :viewBox="`0 0 ${size} ${size}`" shape-rendering="crispEdges"><path :d="squares" /></svg>
      <text x="490" y="130" font-size="46" font-weight="700">My work profile</text>
      <rect x="490" y="156" width="480" height="5" fill="#e69225" />
      <text x="490" y="214" font-size="27">Hiring? Scan this to see my</text>
      <text x="490" y="250" font-size="27">experience and skills, and when</text>
      <text x="490" y="286" font-size="27">I can work.</text>
      <text v-for="(line, i) in lines" :key="i" x="490" :y="350 + i * 32" font-size="23" font-weight="700">{{ line }}</text>
    </template>
    <template v-else>
      <text x="42" y="130" font-size="46" font-weight="700">How to use this card</text>
      <rect x="42" y="156" width="928" height="5" fill="#e69225" />
      <text x="42" y="220" font-size="30">Scan the front at the MHH front door to check in.</text>
    </template>
    <text x="42" y="540" font-size="25">Found this card? Please return it to Mission Hiring Hall,</text>
    <text x="42" y="576" font-size="25">169 11th St., San Francisco, CA 94103 | 415.626.1919</text>
    <rect x="1" y="1" width="1010" height="636" rx="35" fill="none" stroke="#d6d3d1" stroke-width="2" />
  </svg>
</template>

<script setup lang="ts">
import qrcode from 'qrcode-generator'
import { computed, ref } from 'vue'

const props = defineProps<{ link: string }>()
const root = ref<SVGSVGElement | null>(null)

const grid = computed(() => {
  const code = qrcode(0, 'M')
  code.addData(props.link)
  code.make()
  return code
})
const size = computed(() => grid.value.getModuleCount())
const squares = computed(() => {
  let path = ''
  for (let y = 0; y < size.value; y++) {
    for (let x = 0; x < size.value; x++) if (grid.value.isDark(y, x)) path += `M${x} ${y}h1v1h-1z`
  }
  return path
})
/** The address in pieces that fit, for anyone who would rather type it. */
const lines = computed(() => props.link.replace(/^https?:\/\//, '').match(/.{1,36}/g) ?? [])
defineExpose({ svg: root })
</script>
