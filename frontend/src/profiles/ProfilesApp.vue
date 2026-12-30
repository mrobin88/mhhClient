<template>
  <main v-if="slug" class="plain"><PublicProfile :key="slug" :slug="slug" /></main>
  <ClientSite v-else-if="role === 'client'" :screen="hash" @signed-out="leave" />
  <EmployerSite v-else-if="role === 'employer'" :screen="hash" @signed-out="leave" />
  <SignIn v-else :joining="hash === 'join'" :forgot="hash === 'pin'" :notice="notice" @signed-in="enter" />
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { signedInAs, type Role } from './api'
import ClientSite from './ClientSite.vue'
import EmployerSite from './EmployerSite.vue'
import PublicProfile from './PublicProfile.vue'
import SignIn from './SignIn.vue'

const hash = ref(window.location.hash.slice(1))
const role = ref<Role | null>(signedInAs())
const notice = ref('')

window.addEventListener('hashchange', () => {
  hash.value = window.location.hash.slice(1)
  window.scrollTo(0, 0)
})
const slug = computed(() => (hash.value.startsWith('p/') ? hash.value.slice(2) : ''))

function enter(as: Role) {
  notice.value = ''
  window.location.hash = ''
  role.value = as
}

function leave() {
  notice.value = 'You’re signed out.'
  window.location.hash = ''
  role.value = null
}
</script>
