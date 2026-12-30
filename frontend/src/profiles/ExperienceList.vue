<template>
  <ul class="history">
    <li v-for="(row, i) in rows" :key="i">
      <h3>{{ row.title }}</h3>
      <p>{{ row.company }}</p>
      <p v-if="row.start || row.end" class="note">{{ row.start ? `${month(row.start)} to ` : 'Until ' }}{{ row.end ? month(row.end) : 'now' }}</p>
      <p v-if="row.details" class="lines">{{ row.details }}</p>
      <slot :index="i" />
    </li>
  </ul>
</template>

<script setup lang="ts">
import { month, type Experience } from './api'

defineProps<{ rows: Experience[] }>()
</script>
