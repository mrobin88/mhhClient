<template>
  <form class="form hire" @submit.prevent="$emit('save', { ...form, ...sign })">
    <h3>Employment verification for {{ contact.name }}</h3>
    <p class="note">This fills in the City’s form for you. MHH signs it after you and sends it in.</p>

    <h4>Your company</h4>
    <label>Street address<input v-model="form.address" type="text" maxlength="100" autocomplete="street-address" required /></label>
    <div class="grid">
      <label>City<input v-model="form.city" type="text" maxlength="50" required /></label>
      <label>State<input v-model="form.state" type="text" minlength="2" maxlength="2" required /></label>
      <label>Zip code<input v-model="form.zip_code" type="text" inputmode="numeric" maxlength="10" required /></label>
    </div>

    <h4>The job</h4>
    <div class="grid">
      <label>Job title<input v-model="form.job_title" type="text" maxlength="80" required /></label>
      <label>Start date<input v-model="form.start_date" type="date" required /></label>
    </div>
    <label>What they do<input v-model="form.duties" type="text" maxlength="120" placeholder="One short line" required /></label>
    <div class="grid">
      <label>Hourly wage ($)<input v-model="form.hourly_wage" type="number" min="0.01" max="1000" step="0.01" required /></label>
      <label>Hours per week<input v-model="form.weekly_hours" type="number" min="0.5" max="168" step="0.5" required /></label>
    </div>
    <label>Kind of employment
      <select v-model="form.category" required>
        <option value="regular">Regular employment</option>
        <option value="apprenticeship">Registered apprenticeship or pre-apprenticeship</option>
        <option value="internship">Internship</option>
        <option value="work_based">Work-based learning</option>
        <option value="other">Other</option>
      </select>
    </label>
    <label v-if="form.category === 'other'">What kind?<input v-model="form.category_other" type="text" maxlength="60" required /></label>
    <fieldset v-for="q in QUESTIONS" :key="q.key">
      <legend>{{ q.label }}</legend>
      <div class="pair">
        <label v-for="[value, label] in q.answers" :key="label" class="check">
          <input v-model="form[q.key]" type="radio" :name="`${q.key}-${contact.id}`" :value="value" required />{{ label }}
        </label>
      </div>
    </fieldset>

    <h4>Sign</h4>
    <SignaturePad v-model="sign" />
    <label class="check"><input type="checkbox" required />Everything here is true, and I’m allowed to sign for {{ company }}.</label>
    <p v-if="problem" class="err" role="alert">{{ problem }}</p>
    <div class="btns">
      <button class="btn main" :disabled="busy">Sign and send to MHH</button>
      <button type="button" class="btn" @click="$emit('cancel')">Cancel</button>
    </div>
  </form>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import SignaturePad, { type Signature } from '../shared/SignaturePad.vue'
import type { Address, Contact } from './api'

const props = defineProps<{ contact: Contact; company: string; lastAddress: Address | null; busy: boolean; problem: string }>()
defineEmits<{ save: [values: Record<string, unknown>]; cancel: [] }>()

const QUESTIONS: { key: 'employment_type' | 'benefits' | 'unemployment_insurance'; label: string; answers: [string | boolean, string][] }[] = [
  { key: 'employment_type', label: 'Does a program help pay their wages?', answers: [['unsubsidized', 'No (unsubsidized)'], ['subsidized', 'Yes (subsidized)']] },
  { key: 'benefits', label: 'Do they get health or other benefits?', answers: [[true, 'Yes'], [false, 'No']] },
  { key: 'unemployment_insurance', label: 'Are they covered by unemployment insurance?', answers: [[true, 'Yes'], [false, 'No']] },
]

const old = props.contact.hire_form
const form = reactive<Record<string, unknown>>({
  address: '', city: '', state: 'CA', zip_code: '', ...props.lastAddress,
  job_title: props.contact.source === 'applied' ? props.contact.about : '',
  start_date: '', duties: '', hourly_wage: '', weekly_hours: '', category: 'regular', category_other: '',
  employment_type: '', benefits: null, unemployment_insurance: null,
  ...old,
})
// Signing again is on purpose: a changed form needs a new signature.
const sign = ref<Signature>({ signer_name: old?.signer_name ?? '', signature: '', sign_typed: false })
</script>
