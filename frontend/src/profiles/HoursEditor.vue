<template>
  <fieldset class="week">
    <legend>{{ legend }}</legend>
    <div v-for="[key, label] in DAYS" :key="key" class="weekday">
      <label class="check"><input type="checkbox" :checked="!!hours[key]" @change="toggle(key)" />{{ label }}</label>
      <div v-if="hours[key]" class="times">
        <div v-for="(pair, i) in hours[key]" :key="i" class="time">
          <select v-model="pair[0]" :aria-label="`${label} start`"><option v-for="[v, l] in TIMES" :key="v" :value="v">{{ l }}</option></select>
          <span>to</span>
          <select v-model="pair[1]" :aria-label="`${label} end`"><option v-for="[v, l] in TIMES" :key="v" :value="v">{{ l }}{{ v <= pair[0] ? (v === pair[0] ? ' (any time)' : ' (next day)') : '' }}</option></select>
          <button v-if="hours[key].length > 1" type="button" class="linkish" @click="hours[key].splice(i, 1)">Remove</button>
        </div>
        <button v-if="hours[key].length < 3" type="button" class="linkish" @click="hours[key].push(['18:00', '22:00'])">Add more hours</button>
        <button v-if="key === first" type="button" class="linkish" @click="copy(key)">Use these for every day I checked</button>
      </div>
    </div>
  </fieldset>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { DAYS, TIMES, type Hours } from './hours'

withDefaults(defineProps<{ legend?: string }>(), { legend: 'Check each day you can work, then pick your hours' })
const hours = defineModel<Hours>({ required: true })
const first = computed(() => (Object.keys(hours.value).length > 1 ? DAYS.find(([key]) => hours.value[key])?.[0] : ''))

function toggle(key: string) {
  if (hours.value[key]) delete hours.value[key]
  else hours.value[key] = [['09:00', '17:00']]
}
function copy(from: string) {
  for (const key of Object.keys(hours.value)) hours.value[key] = hours.value[from].map((pair) => [...pair] as [string, string])
}
</script>
