<template>
  <form class="panel form narrow start" @submit.prevent="create">
    <h1>Hi, {{ page.first_name }}. Let’s get you noticed.</h1>
    <p class="note">{{ known ? 'We started your profile from your MHH record. Change anything you want.' : 'Start with the basics.' }} You can add your hours, photo and more next.</p>

    <section v-if="known || page.has_resume || page.credentials.length" class="known">
      <h2>Already here from MHH</h2>
      <template v-if="known">
        <p>Uncheck anything you don’t want on your profile.</p>
        <label v-for="(row, i) in from.education" :key="`e${i}`" class="check"><input v-model="keep.education" type="checkbox" :value="i" /><span><strong>{{ row.school }}</strong><br />{{ [row.study, row.year].filter(Boolean).join(', ') }}</span></label>
        <label v-for="(row, i) in from.experience" :key="`j${i}`" class="check"><input v-model="keep.experience" type="checkbox" :value="i" /><span><strong>{{ row.title }}</strong><br />{{ row.company }}{{ row.start ? `, since ${month(row.start)}` : '' }}</span></label>
        <label v-for="(row, i) in from.languages" :key="`l${i}`" class="check"><input v-model="keep.languages" type="checkbox" :value="i" /><span>Speaks {{ row }}</span></label>
        <p v-if="from.experience.length" class="note">Left a job? Add the end date on the next page.</p>
      </template>
      <p v-for="row in page.credentials" :key="row.id"><span class="ver">✓ {{ row.name }}</span>, verified by MHH. Employers will see this.</p>
      <p v-if="page.has_resume">Your resume. It stays private until you choose to share it.</p>
    </section>

    <label>Your headline<input v-model="headline" type="text" maxlength="100" placeholder="Friendly security guard with 4 years of night work" required /></label>
    <fieldset><legend>Types of work you want</legend><label v-for="[key, label] in page.fields" :key="key" class="check"><input v-model="fields" type="checkbox" :value="key" />{{ label }}</label></fieldset>
    <label class="check"><input v-model="agree" type="checkbox" required />
      <span>Employers MHH has checked, and anyone I give my link to, can see my first name, last initial and what I put on this profile. They don’t see my full name, phone or email unless I apply or choose to share them.</span></label>
    <button class="btn main" :disabled="busy">Create my profile</button>
  </form>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { month, type MyPage, type Suggested } from './api'

const props = defineProps<{ page: MyPage; busy: boolean }>()
const emit = defineEmits<{ create: [values: Suggested & { agree: boolean }] }>()

const from: Suggested = props.page.suggested ?? { headline: '', fields: [], education: [], experience: [], languages: [] }
const known = from.education.length + from.experience.length + from.languages.length > 0
const headline = ref(from.headline)
const fields = ref([...from.fields])
const agree = ref(false)
const all = (rows: unknown[]) => rows.map((_, i) => i)
const keep = reactive({ education: all(from.education), experience: all(from.experience), languages: all(from.languages) })

const create = () =>
  emit('create', {
    headline: headline.value,
    fields: fields.value,
    education: from.education.filter((_, i) => keep.education.includes(i)),
    experience: from.experience.filter((_, i) => keep.experience.includes(i)),
    languages: from.languages.filter((_, i) => keep.languages.includes(i)),
    agree: agree.value,
  })
</script>
