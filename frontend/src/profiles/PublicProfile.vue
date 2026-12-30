<template>
  <p v-if="problem" class="panel" role="alert">{{ problem }}</p>
  <ProfileView v-else-if="person" :person="person">
    <p>Want to hire {{ person.name.split(' ')[0] }}? <a href="#">Sign in</a> or <a href="#join">ask for employer access</a>, and MHH will connect you.</p>
  </ProfileView>
  <p v-else role="status">Loading…</p>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import ProfileView from './ProfileView.vue'
import { door, type FullPerson } from './api'

const props = defineProps<{ slug: string }>()
const person = ref<FullPerson | null>(null)
const problem = ref('')

onMounted(async () => {
  try {
    person.value = await door('employer').call<FullPerson>(`profiles/card/${encodeURIComponent(props.slug)}/`)
  } catch (error) {
    problem.value = (error as Error).message
  }
})
</script>
