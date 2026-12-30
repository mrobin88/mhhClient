<template>
  <main class="plain">
    <img class="logo" src="/mhh-logo-dark.png" alt="Mission Hiring Hall" />
    <ForgotPin v-if="forgot" @signed-in="emit('signedIn', 'client')" />
    <form v-else-if="!joining" class="panel form narrow" @submit.prevent="signIn">
      <h1>Sign in</h1>
      <p v-if="notice && !problem" class="note" role="status">{{ notice }}</p>
      <label>Phone number or email<input v-model="who" type="text" autocomplete="username" autocapitalize="none" required /></label>
      <label>PIN or password<input v-model="secret" type="password" autocomplete="current-password" required /></label>
      <p v-if="problem" class="err" role="alert">{{ problem }}</p>
      <button class="btn main wide" :disabled="busy">Sign in</button>
      <p class="note"><strong>Looking for work?</strong> Use your phone number and your 6-number MHH PIN. <a href="#pin">Forgot your PIN?</a> No PIN yet? Ask at the front desk.</p>
      <p class="note"><strong>Hiring?</strong> Use your work email and password. New here? <a href="#join">Ask for access</a>.</p>
    </form>

    <section v-else-if="done" class="panel narrow" role="status">
      <h1>Thank you</h1>
      <p>{{ done }}</p>
      <p><a href="#">Back to sign in</a></p>
    </section>
    <form v-else class="panel form narrow" @submit.prevent="ask">
      <h1>Hire from Mission Hiring Hall</h1>
      <p class="note">MHH checks every company first, to keep clients safe, then contacts you about the access fee.</p>
      <label>Company<input v-model="request.company" type="text" maxlength="120" autocomplete="organization" required /></label>
      <label>Your name<input v-model="request.contact_name" type="text" maxlength="100" autocomplete="name" required /></label>
      <label>Phone<input v-model="request.phone" type="tel" maxlength="20" autocomplete="tel" required /></label>
      <label>What jobs are you hiring for?<input v-model="request.hiring_for" type="text" maxlength="300" required /></label>
      <label>Work email<input v-model="request.email" type="email" autocomplete="email" required /></label>
      <label>Choose a password<input v-model="request.password" type="password" minlength="10" maxlength="128" autocomplete="new-password" required /></label>
      <p class="note">At least 10 characters.</p>
      <p v-if="problem" class="err" role="alert">{{ problem }}</p>
      <div class="btns"><button class="btn main" :disabled="busy">Send request</button><a class="btn" href="#">Back</a></div>
    </form>
  </main>
</template>

<script setup lang="ts">
import { reactive, ref } from 'vue'
import { door, type Role } from './api'
import ForgotPin from './ForgotPin.vue'
import { useTask } from './useTask'

defineProps<{ joining: boolean; forgot: boolean; notice: string }>()
const emit = defineEmits<{ signedIn: [role: Role] }>()
const { busy, problem, done, attempt } = useTask(() => {})
const who = ref('')
const secret = ref('')
const request = reactive({ company: '', contact_name: '', phone: '', hiring_for: '', email: '', password: '' })

// One form for everyone. An email means an employer, a phone number means a client.
const signIn = () =>
  attempt(async () => {
    const role: Role = who.value.includes('@') ? 'employer' : 'client'
    const [path, body] =
      role === 'employer'
        ? ['employers/login/', { email: who.value, password: secret.value }]
        : ['climb/login/', { phone: who.value, pin: secret.value }]
    const { token } = await door(role).call<{ token: string }>(path as string, 'POST', body)
    door(role).signIn(token)
    emit('signedIn', role)
  })

const ask = () =>
  attempt(async () => {
    done.value = (await door('employer').call<{ detail: string }>('employers/request/', 'POST', request)).detail
    window.scrollTo(0, 0)
  })
</script>
