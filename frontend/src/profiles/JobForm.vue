<template>
  <form class="panel form" @submit.prevent="$emit('post', job)">
    <h2>Post a job</h2>
    <label>Job title<input v-model="job.title" type="text" maxlength="80" required /></label>
    <div class="grid">
      <label>Type of work<select v-model="job.field" required><option value="" disabled>Choose one</option><option v-for="[key, label] in choices.fields" :key="key" :value="key">{{ label }}</option></select></label>
      <label>Full or part time<select v-model="job.kind"><option v-for="[key, label] in choices.kinds" :key="key" :value="key">{{ label }}</option></select></label>
    </div>
    <fieldset>
      <legend>Pay</legend>
      <div class="grid three">
        <label>From ($)<input v-model="job.pay_min" type="number" inputmode="decimal" step="0.01" min="1" required /></label>
        <label>Up to ($, optional)<input v-model="job.pay_max" type="number" inputmode="decimal" step="0.01" min="1" /></label>
        <label>For each<select v-model="job.pay_per"><option value="hour">Hour</option><option value="year">Year</option></select></label>
      </div>
    </fieldset>
    <div class="grid">
      <label>Area<select v-model="job.area" required><option value="" disabled>Choose one</option><option v-for="[key, label] in choices.areas" :key="key" :value="key">{{ label }}</option></select></label>
      <label>Street address (optional)<input v-model="job.address" type="text" maxlength="120" /></label>
    </div>
    <HoursEditor v-model="job.hours" legend="Check each day of the job, then pick the hours" />
    <label>Certificate needed (optional)<input v-model="job.credential" type="text" maxlength="100" placeholder="California Guard Card" /></label>
    <label>About the job (optional)<textarea v-model="job.details" rows="4" maxlength="1000" placeholder="What they’ll do, what to bring, uniform, parking"></textarea></label>
    <button class="btn main" :disabled="busy">Post job</button>
    <p v-if="problem" class="err" role="alert">{{ problem }}</p>
  </form>
</template>

<script setup lang="ts">
import { reactive } from 'vue'
import HoursEditor from './HoursEditor.vue'
import type { JobChoices, JobDraft } from './api'

defineProps<{ choices: JobChoices; busy: boolean; problem: string }>()
defineEmits<{ post: [job: JobDraft] }>()
const job = reactive<JobDraft>({
  title: '', field: '', kind: 'full', pay_min: '', pay_max: '', pay_per: 'hour', area: '', address: '',
  hours: {}, credential: '', details: '',
})
</script>
