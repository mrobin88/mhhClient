<template>
  <div class="facts">
    <h2>{{ job.title }}</h2>
    <p v-if="!own">{{ job.company }}</p>
    <p><strong>{{ job.pay }}</strong> · {{ job.kind_label }}</p>
    <p>{{ [job.address, job.area_label].filter(Boolean).join(', ') }}</p>
    <p>{{ summary(job.hours) }}</p>
    <p v-if="job.credential">Needs: {{ job.credential }}</p>
    <p v-if="job.details" class="lines">{{ job.details }}</p>
    <slot />
  </div>
</template>

<script setup lang="ts">
import type { Job } from './api'
import { summary } from './hours'

defineProps<{ job: Job; own?: boolean }>()
</script>
