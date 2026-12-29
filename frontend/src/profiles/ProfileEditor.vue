<template>
  <div class="stack">
    <section class="panel hero" :data-color="editing === 'intro' ? draft.color : profile.color">
      <div class="banner"></div>
      <div class="intro">
        <UserFace :name="page.public_name" :photo="profile.photo" big />
        <div class="grow">
          <h1>{{ page.name }}</h1>
          <p class="lead">{{ profile.headline }}</p>
          <ul class="tags"><li v-for="key in profile.fields" :key="key">{{ labels[key] }}</li></ul>
        </div>
      </div>
      <div class="inside">
        <p class="note">Employers see you as {{ page.public_name }}</p>
        <div v-if="editing !== 'intro'" class="btns">
          <button class="btn" @click="edit('intro')">Edit intro</button>
          <label class="btn file">{{ profile.photo ? 'Change photo' : 'Add a photo' }}<input type="file" accept="image/jpeg,image/png,image/webp" @change="$emit('photo', $event)" /></label>
          <button v-if="profile.photo" class="btn" :disabled="busy" @click="$emit('removePhoto')">Remove photo</button>
        </div>
        <form v-else class="form" @submit.prevent="save(['headline', 'fields', 'color'])">
          <label>Your headline<input v-model="draft.headline" type="text" maxlength="100" required /></label>
          <fieldset><legend>Types of work</legend><div class="pair"><label v-for="[key, label] in page.fields" :key="key" class="check"><input v-model="draft.fields" type="checkbox" :value="key" />{{ label }}</label></div></fieldset>
          <fieldset><legend>Banner color</legend><div class="pair"><label v-for="[key, label] in page.colors" :key="key" class="check"><input v-model="draft.color" type="radio" name="color" :value="key" /><i class="swatch" :data-color="key"></i>{{ label }}</label></div></fieldset>
          <SaveButtons :busy="busy" @cancel="editing = ''" />
        </form>
      </div>
    </section>

    <section v-for="part in PARTS" :key="part.key" class="panel" :aria-label="part.title">
      <div class="title"><h2>{{ part.title }}</h2><button v-if="editing !== part.key && filled(part.key)" class="btn small" @click="edit(part.key)">Edit</button></div>

      <form v-if="editing === part.key" class="form" @submit.prevent="save(part.saves)">
        <label v-if="part.key === 'about'">Tell employers about you<textarea v-model="draft.about" rows="6" maxlength="1500" placeholder="What are you good at? What are you proud of? What kind of job do you want?"></textarea></label>

        <template v-else-if="part.key === 'hours'">
          <HoursEditor v-model="draft.hours" />
          <label>Anything else about your schedule? (optional)<input v-model="draft.hours_note" type="text" maxlength="120" placeholder="Can start right away. No Sundays before noon." /></label>
        </template>

        <template v-else-if="part.key === 'experience'">
          <fieldset v-for="(row, i) in draft.experience" :key="i" class="entry">
            <legend>Job {{ i + 1 }}</legend>
            <div class="grid"><label>Job title<input v-model="row.title" type="text" maxlength="80" required /></label><label>Where<input v-model="row.company" type="text" maxlength="80" required /></label></div>
            <div class="grid"><label>Started<input v-model="row.start" type="month" min="1940-01" /></label><label>Ended (leave blank if you work there now)<input v-model="row.end" type="month" min="1940-01" /></label></div>
            <label>What did you do? (optional)<textarea v-model="row.details" rows="3" maxlength="500"></textarea></label>
            <button type="button" class="linkish" @click="draft.experience.splice(i, 1)">Remove this job</button>
          </fieldset>
          <button v-if="draft.experience.length < 12" type="button" class="btn" @click="draft.experience.push({ title: '', company: '', start: '', end: '', details: '' })">Add another job</button>
        </template>

        <template v-else-if="part.key === 'education'">
          <fieldset v-for="(row, i) in draft.education" :key="i" class="entry">
            <legend>School or training {{ i + 1 }}</legend>
            <label>School or program<input v-model="row.school" type="text" maxlength="100" required /></label>
            <div class="grid"><label>What you studied (optional)<input v-model="row.study" type="text" maxlength="100" /></label><label>Year (optional)<input v-model="row.year" type="text" inputmode="numeric" pattern="\d{4}" maxlength="4" /></label></div>
            <button type="button" class="linkish" @click="draft.education.splice(i, 1)">Remove this one</button>
          </fieldset>
          <button v-if="draft.education.length < 8" type="button" class="btn" @click="draft.education.push({ school: '', study: '', year: '' })">Add another one</button>
        </template>

        <TagInput v-else-if="part.key === 'skills'" ref="tags" v-model="draft.skills" label="Add a skill" placeholder="CPR, customer service, forklift" />
        <TagInput v-else ref="tags" v-model="draft.languages" label="Add a language" placeholder="Spanish" />
        <SaveButtons :busy="busy" @cancel="editing = ''" />
      </form>

      <template v-else-if="filled(part.key)">
        <p v-if="part.key === 'about'" class="lines">{{ profile.about }}</p>
        <template v-else-if="part.key === 'hours'"><HoursTable :hours="profile.hours" /><p v-if="profile.hours_note" class="after">{{ profile.hours_note }}</p></template>
        <ExperienceList v-else-if="part.key === 'experience'" :rows="profile.experience" />
        <ul v-else-if="part.key === 'education'" class="history"><li v-for="(row, i) in profile.education" :key="i"><h3>{{ row.school }}</h3><p>{{ [row.study, row.year].filter(Boolean).join(', ') }}</p></li></ul>
        <ul v-else class="tags"><li v-for="x in profile[part.key as 'skills' | 'languages']" :key="x">{{ x }}</li></ul>
      </template>
      <template v-else><p class="note">{{ part.empty }}</p><button class="btn" @click="edit(part.key)">{{ part.add }}</button></template>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, reactive, ref } from 'vue'
import ExperienceList from './ExperienceList.vue'
import HoursEditor from './HoursEditor.vue'
import HoursTable from './HoursTable.vue'
import SaveButtons from './SaveButtons.vue'
import TagInput from './TagInput.vue'
import UserFace from './UserFace.vue'
import type { MyPage, MyProfile } from './api'

type Part = 'about' | 'hours' | 'experience' | 'education' | 'skills' | 'languages'
const PARTS: { key: Part; title: string; empty: string; add: string; saves: (keyof MyProfile)[] }[] = [
  { key: 'about', title: 'About', empty: 'This is where you stand out. Say what you’re good at, in your own words.', add: 'Write about yourself', saves: ['about'] },
  { key: 'hours', title: 'When I can work', empty: 'Employers search by day and time, so this helps them find you.', add: 'Add my hours', saves: ['hours', 'hours_note'] },
  { key: 'experience', title: 'Experience', empty: 'Paid jobs, gigs and volunteer work all count.', add: 'Add a job', saves: ['experience'] },
  { key: 'education', title: 'Education and training', empty: 'Schools, MHH programs and classes.', add: 'Add a school or training', saves: ['education'] },
  { key: 'skills', title: 'Skills', empty: 'What can you do well?', add: 'Add skills', saves: ['skills'] },
  { key: 'languages', title: 'Languages', empty: 'Speaking more than one language helps you get noticed.', add: 'Add languages', saves: ['languages'] },
]

const props = defineProps<{ page: MyPage; busy: boolean; submit: (values: Partial<MyProfile>) => Promise<boolean> }>()
defineEmits<{ photo: [event: Event]; removePhoto: [] }>()

const profile = computed(() => props.page.profile!)
const labels = computed(() => Object.fromEntries(props.page.fields))
const editing = ref<'' | 'intro' | Part>('')
const draft = reactive({} as MyProfile)
const tags = ref<InstanceType<typeof TagInput>[] | InstanceType<typeof TagInput> | null>(null)

const filled = (key: Part) => Object.keys(profile.value[key]).length > 0

function edit(key: 'intro' | Part) {
  Object.assign(draft, JSON.parse(JSON.stringify(profile.value)))
  if (key === 'experience' && !draft.experience.length) draft.experience.push({ title: '', company: '', start: '', end: '', details: '' })
  if (key === 'education' && !draft.education.length) draft.education.push({ school: '', study: '', year: '' })
  editing.value = key
}

async function save(keys: (keyof MyProfile)[]) {
  // Someone may type a skill and press Save without pressing Add.
  for (const input of [tags.value].flat()) input?.add()
  if (await props.submit(Object.fromEntries(keys.map((key) => [key, draft[key]])))) editing.value = ''
}
defineExpose({ edit })
</script>
