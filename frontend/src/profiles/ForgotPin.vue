<template>
  <section v-if="pin" class="panel narrow" role="status">
    <h1>Your new MHH PIN</h1>
    <p class="new-pin">{{ pin }}</p>
    <p>Write it down or take a screenshot. We can’t show it again. Your old PIN no longer works.</p>
    <div class="btns"><button class="btn main" @click="enter">I saved it. Continue</button></div>
  </section>
  <form v-else-if="sent" class="panel form narrow" @submit.prevent="reset">
    <h1>Enter your code</h1>
    <p class="note" role="status">{{ sent }} It works for 10 minutes. Sharing a phone? Use the code with your name.</p>
    <label>6-number code<input v-model="code" type="text" inputmode="numeric" autocomplete="one-time-code" maxlength="6" required /></label>
    <p v-if="problem" class="err" role="alert">{{ problem }}</p>
    <div class="btns"><button class="btn main" :disabled="busy">Get my new PIN</button><button type="button" class="btn" :disabled="busy" @click="again">Send another code</button></div>
    <p class="note">No text after a minute? Ask the front desk for a new PIN. <a href="#">Back to sign in</a></p>
  </form>
  <form v-else class="panel form narrow" @submit.prevent="send">
    <h1>Reset your MHH PIN</h1>
    <p class="note">We’ll text a code to the phone number MHH has for you.</p>
    <label>Phone number<input v-model="phone" type="tel" autocomplete="tel" maxlength="20" required /></label>
    <p v-if="problem" class="err" role="alert">{{ problem }}</p>
    <div class="btns"><button class="btn main" :disabled="busy">Text me a code</button><a class="btn" href="#">Back</a></div>
    <p class="note">New phone number, or never had a PIN? Ask at the front desk.</p>
  </form>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { door } from './api'
import { useTask } from './useTask'

const emit = defineEmits<{ signedIn: [] }>()
const { busy, problem, attempt } = useTask(() => {})
const phone = ref('')
const code = ref('')
const sent = ref('')
const pin = ref('')
let token = ''

const send = () =>
  attempt(async () => {
    sent.value = (await door('client').call<{ detail: string }>('profiles/pin/code/', 'POST', { phone: phone.value })).detail
  })
function again() {
  code.value = sent.value = ''
}
const reset = () =>
  attempt(async () => {
    const result = await door('client').call<{ pin: string; token: string }>(
      'profiles/pin/reset/', 'POST', { phone: phone.value, code: code.value })
    token = result.token
    pin.value = result.pin
  })
function enter() {
  door('client').signIn(token)
  window.location.hash = ''
  emit('signedIn')
}
</script>

<style scoped>
.new-pin {
  margin: 0.5rem 0;
  font-size: 2.4rem;
  font-weight: 700;
  letter-spacing: 0.15em;
}
</style>
