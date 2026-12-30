<template>
  <p v-if="!all.length" class="panel">No jobs posted right now. Check back soon.</p>
  <template v-else>
    <form class="panel finder" role="search" @submit.prevent>
      <label class="big-search">What kind of job do you want?<input v-model="filter.words" type="search" autocomplete="off" placeholder="Weekend security" /></label>
      <div class="search">
        <label>Type of work<select v-model="filter.field"><option value="">Any</option><option v-for="[key, label] in choices.fields" :key="key" :value="key">{{ label }}</option></select></label>
        <label>Area<select v-model="filter.area"><option value="">Anywhere</option><option v-for="[key, label] in areas" :key="key" :value="key">{{ label }}</option></select></label>
        <label>Pays at least<select v-model="filter.pay"><option :value="0">Any pay</option><option v-for="n in PAY" :key="n" :value="n">${{ n }} an hour</option></select></label>
        <label>Day<select v-model="filter.day"><option value="">Any day</option><option value="weekday">Weekdays</option><option value="weekend">Weekends</option><option v-for="[key, label] in DAYS" :key="key" :value="key">{{ label }}</option></select></label>
        <label>Time of day<select v-model="filter.part"><option value="">Any time</option><option v-for="[key, label] in PARTS_OF_DAY" :key="key" :value="key">{{ label }}</option></select></label>
        <label>Full or part time<select v-model="filter.kind"><option value="">Either</option><option v-for="[key, label] in choices.kinds" :key="key" :value="key">{{ label }}</option></select></label>
      </div>
      <label v-if="Object.keys(myHours).length" class="check"><input v-model="filter.mine" type="checkbox" /><span>Only jobs that fit my hours</span></label>
      <button v-if="filtering" type="button" class="linkish" @click="Object.assign(filter, blank())">Clear all</button>
    </form>
    <p class="count" role="status">{{ exact }} {{ exact === 1 ? 'job' : 'jobs' }} {{ filtering ? (exact === 1 ? 'matches' : 'match') : 'open' }}<template v-if="found.length > exact">, and {{ found.length - exact }} close</template></p>
    <p v-if="found.length" class="note">When you apply, the employer gets your profile, full name, phone and email.</p>
    <p v-else class="panel">No jobs match all of that. Try taking something off.</p>
    <article v-for="{ job, missing } in found" :key="job.id" class="panel job">
      <JobFacts :job="job"><p v-if="missing.length" class="note">Not in this job: {{ missing.join(', ') }}</p></JobFacts>
      <span v-if="job.applied" class="open">Applied</span>
      <button v-else class="btn main" :disabled="busy" @click="$emit('apply', job)">Apply</button>
    </article>
  </template>
</template>

<script setup lang="ts">
import { computed, reactive } from 'vue'
import JobFacts from './JobFacts.vue'
import type { Job, JobChoices } from './api'
import { DAYS, type Hours } from './hours'
import { fitsMe, jobFits, searchJobs, WEEKDAYS, WEEKEND } from './search'

const props = defineProps<{ all: Job[]; choices: JobChoices; myHours: Hours; busy: boolean }>()
defineEmits<{ apply: [job: Job] }>()

const PAY = [20, 22, 25, 28, 30, 35, 40, 50]
const PARTS_OF_DAY = [
  ['morning', 'Mornings'], ['afternoon', 'Afternoons'], ['evening', 'Evenings'], ['overnight', 'Overnight'],
]
const blank = () => ({ words: '', field: '', area: '', pay: 0, day: '', part: '', kind: '', mine: false })
const filter = reactive(blank())
const filtering = computed(() => Object.values(filter).some((x) => (typeof x === 'string' ? x.trim() : x)))
/** Only areas that have a job, so nobody picks an empty one. */
const areas = computed(() => props.choices.areas.filter(([key]) => props.all.some((job) => job.area === key)))
const found = computed(() => {
  const days = filter.day === 'weekday' ? WEEKDAYS : filter.day === 'weekend' ? WEEKEND : filter.day ? [filter.day] : []
  return searchJobs(
    props.all.filter(
      (job) =>
        (!filter.field || job.field === filter.field) &&
        (!filter.area || job.area === filter.area) &&
        (!filter.kind || job.kind === filter.kind) &&
        job.hourly >= filter.pay &&
        jobFits(job.hours, { days, time: null, part: filter.part }) &&
        (!filter.mine || fitsMe(job.hours, props.myHours)),
    ),
    filter.words,
  )
})
const exact = computed(() => found.value.filter((row) => !row.missing.length).length)
</script>
