<template>
  <article class="view" :data-color="person.color">
    <section class="panel hero">
      <div class="banner"></div>
      <div class="intro">
        <UserFace :name="person.name" :photo="person.photo" big />
        <div class="grow">
          <h1>{{ person.name }}</h1>
          <p class="lead">{{ person.headline }}</p>
          <ul class="tags"><li v-for="x in person.fields" :key="x">{{ x }}</li></ul>
          <span class="open" :class="{ off: !person.listed }">{{ person.listed ? 'Open to work' : 'Not listed right now' }}</span>
        </div>
      </div>
      <div class="inside"><slot /></div>
    </section>
    <div class="columns">
      <div class="stack">
        <section v-if="person.about" class="panel"><h2>About</h2><p class="lines">{{ person.about }}</p></section>
        <section v-if="person.experience.length" class="panel">
          <h2>Experience</h2>
          <ExperienceList :rows="person.experience" />
        </section>
        <section v-if="person.education.length" class="panel">
          <h2>Education and training</h2>
          <ul class="history">
            <li v-for="(row, i) in person.education" :key="i">
              <h3>{{ row.school }}</h3>
              <p>{{ [row.study, row.year].filter(Boolean).join(', ') }}</p>
            </li>
          </ul>
        </section>
        <section v-if="person.skills.length" class="panel">
          <h2>Skills</h2>
          <ul class="tags"><li v-for="x in person.skills" :key="x">{{ x }}</li></ul>
        </section>
        <section v-if="person.has_resume && loadResume" class="panel">
          <h2>Resume</h2>
          <div class="btns">
            <button v-if="!shown" class="btn" :disabled="loading" @click="open">{{ loading ? 'Opening…' : 'View resume' }}</button>
            <button v-if="shown || saved" class="btn" @click="save(file!.blob, `${person.name.replace(/\W+/g, '-')}${file!.name}`)">Download</button>
          </div>
          <p v-if="problem" class="err" role="alert">{{ problem }}</p>
          <p v-if="saved" class="note">This kind of file can’t be shown here, but you can download it.</p>
          <iframe v-if="shown === 'pdf'" class="resume" :src="`${address}#navpanes=0`" :title="`Resume for ${person.name}`"></iframe>
          <img v-if="shown === 'image'" class="resume-image" :src="address" :alt="`Resume for ${person.name}`" />
        </section>
      </div>
      <div class="stack">
        <section class="panel">
          <h2>Certificates</h2>
          <CredentialList :credentials="person.credentials" />
          <p v-if="!person.credentials.length" class="note">None yet.</p>
        </section>
        <section class="panel">
          <h2>When {{ person.name.split(' ')[0] }} can work</h2>
          <HoursTable :hours="person.hours" />
          <p v-if="person.hours_note" class="after">{{ person.hours_note }}</p>
        </section>
        <section v-if="person.languages.length" class="panel">
          <h2>Languages</h2>
          <ul class="tags"><li v-for="x in person.languages" :key="x">{{ x }}</li></ul>
        </section>
      </div>
    </div>
  </article>
</template>

<script setup lang="ts">
import { onUnmounted, ref } from 'vue'
import CredentialList from './CredentialList.vue'
import ExperienceList from './ExperienceList.vue'
import HoursTable from './HoursTable.vue'
import UserFace from './UserFace.vue'
import { save, type FullPerson } from './api'

const props = defineProps<{ person: FullPerson; loadResume?: () => Promise<{ blob: Blob; name: string }> }>()
const file = ref<{ blob: Blob; name: string } | null>(null)
const shown = ref<'' | 'pdf' | 'image'>('')
const saved = ref(false)
const loading = ref(false)
const problem = ref('')
const address = ref('')

async function open() {
  loading.value = true
  problem.value = ''
  try {
    file.value = await props.loadResume!()
    const { type } = file.value.blob
    // Only these two kinds are safe to show on our own page.
    shown.value = type === 'application/pdf' ? 'pdf' : ['image/jpeg', 'image/png'].includes(type) ? 'image' : ''
    saved.value = !shown.value
    if (shown.value) address.value = URL.createObjectURL(file.value.blob)
  } catch (error) {
    problem.value = (error as Error).message
  } finally {
    loading.value = false
  }
}
onUnmounted(() => URL.revokeObjectURL(address.value))
</script>
