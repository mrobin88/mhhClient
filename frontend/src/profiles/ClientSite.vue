<template>
  <SiteHeader role="client" :tabs="tabs" :current="screen === 'preview' ? '' : screen" @sign-out="signOut" />
  <main>
    <p v-if="problem" class="toast err" role="alert">{{ problem }}</p>
    <p v-if="done" class="toast done" role="status">{{ done }}</p>
    <p v-if="!page && !problem" role="status">Loading…</p>

    <StartProfile v-if="page && !page.profile" :page="page" :busy="busy" @create="create" />

    <template v-else-if="page?.profile && screen === 'preview'">
      <div class="previewing"><p>This is what employers see.</p><a class="btn" href="#">Back to editing</a></div>
      <ProfileView v-if="person" :person="person" :load-resume="() => client.file('profiles/me/resume/')" />
    </template>

    <MyCard v-else-if="page?.profile && screen === 'card'" :link="link" @signed-out="emit('signedOut')" />

    <div v-else-if="page?.profile && screen === 'jobs'" class="block">
      <h1>Jobs</h1>
      <JobFinder :all="page.jobs" :choices="page.job_choices" :my-hours="page.profile.hours" :busy="busy" @apply="(job) => run('profiles/me/apply/', { job: job.id }, `Sent. ${job.company} got your profile.`)" />
    </div>

    <div v-else-if="page?.profile && screen === 'messages'" class="block">
      <h1>Messages</h1>
      <p v-if="!page.contacts.length" class="panel">Nothing yet. When you apply for a job or an employer writes to you, it shows up here.</p>
      <article v-for="row in page.contacts" :key="row.id" class="panel job">
        <div><h2>{{ row.company }}<span v-if="row.unread" class="new">New message</span></h2><p>{{ row.source === 'applied' ? `You applied: ${row.about}` : row.about }}</p></div>
        <span v-if="row.shared" class="open">{{ row.source === 'applied' ? 'Applied' : 'Phone shared' }}</span>
        <button class="btn" :class="{ main: row.unread }" :aria-expanded="talking === row.id" @click="talk(row)">{{ talking === row.id ? 'Close messages' : 'Messages' }}</button>
        <button v-if="!row.shared" class="btn" :disabled="busy" @click="run('profiles/me/share/', { contact: row.id }, `${row.company} can now see your full name, phone and email.`)">Share my phone and email</button>
        <Conversation v-if="talking === row.id" side="client" :path="`profiles/me/contacts/${row.id}/messages/`" :other="row.company ?? ''" @signed-out="emit('signedOut')" />
      </article>
    </div>

    <div v-else-if="page?.profile" class="columns">
      <ProfileEditor ref="editor" :page="page" :busy="busy" :submit="saveProfile" @photo="upload('profiles/me/photo/', $event, 'Photo added.')" @remove-photo="removePhoto" />
      <div class="stack">
        <section class="panel">
          <h2>{{ page.profile.status === 'open' ? 'Open to work' : page.profile.status === 'hired' ? 'You’re hired' : 'You’re hidden' }}</h2>
          <template v-if="page.profile.status === 'open'">
            <p class="days">{{ daysLeft }} {{ daysLeft === 1 ? 'day' : 'days' }} left</p>
            <div class="bar"><i :style="{ width: `${Math.min(100, (daysLeft / 21) * 100)}%` }"></i></div>
            <p>After that you’re hidden until you say you’re still looking.</p>
          </template>
          <p v-else-if="page.profile.status === 'off'">Employers can’t find you right now. Nothing was deleted.</p>
          <p v-else-if="page.profile.proof_at">We got your proof of employment. Congratulations!</p>
          <template v-else>
            <p>Congratulations! Please send proof of employment to Mission Hiring Hall, like an offer letter or a pay stub. You can cover private numbers.</p>
            <label class="btn file">Send proof<input type="file" accept="image/*,.pdf,.doc,.docx" @change="upload('profiles/me/proof/', $event, 'Thank you. MHH staff got your proof of employment.')" /></label>
          </template>
          <div class="btns">
            <button class="btn main" :disabled="busy" @click="setStatus('open')">{{ page.profile.status === 'open' ? 'I’m still looking' : 'I’m looking again' }}</button>
            <button v-if="page.profile.status !== 'hired'" class="btn" :disabled="busy" @click="setStatus('hired')">I got hired</button>
            <button v-if="page.profile.status === 'open'" class="btn" :disabled="busy" @click="setStatus('off')">Hide me</button>
          </div>
        </section>
        <a class="btn main wide" href="#preview">See what employers see</a>

        <section class="panel">
          <h2>My resume</h2>
          <template v-if="page.has_resume">
            <label class="check"><input type="checkbox" :checked="page.profile.show_resume" :disabled="busy" @change="showResume" /><span>Let employers MHH has checked open my resume</span></label>
            <p class="note">Resumes often have your phone number and address on them. It’s never on your public link.</p>
          </template>
          <p v-else class="note">Add one so employers can read it, and you can always download it here.</p>
          <div class="btns">
            <button v-if="page.has_resume" class="btn" :disabled="busy" @click="downloadResume">Download</button>
            <label class="btn file">{{ page.has_resume ? 'Replace' : 'Add my resume' }}<input type="file" accept=".pdf,.doc,.docx,image/*" @change="upload('profiles/me/resume/', $event, 'Resume saved.')" /></label>
          </div>
        </section>

        <section class="panel">
          <h2>My certificates</h2>
          <CredentialList :credentials="page.credentials" @download="downloadCertificate" />
          <p class="note">{{ page.credentials.length ? 'Missing one?' : 'None yet.' }} Bring the certificate to MHH staff and they’ll add it, so you can download it here. Employers see its name, not the file.</p>
        </section>

        <section v-if="page.profile.status === 'open'" class="panel">
          <h2>My link</h2>
          <p>Show this code or send the link, like a business card.</p>
          <!-- Drawn by the QR library from our own link. -->
          <div class="qr" role="img" aria-label="QR code for my profile" v-html="qr"></div>
          <div class="btns"><button class="btn" @click="copyLink">Copy link</button><a class="btn" :href="link" target="_blank" rel="noopener">See it</a></div>
        </section>
      </div>
    </div>
  </main>
</template>

<script setup lang="ts">
import qrcode from 'qrcode-generator'
import { computed, onMounted, ref, watch } from 'vue'
import Conversation from './Conversation.vue'
import CredentialList from './CredentialList.vue'
import JobFinder from './JobFinder.vue'
import MyCard from './MyCard.vue'
import ProfileEditor from './ProfileEditor.vue'
import ProfileView from './ProfileView.vue'
import SiteHeader from './SiteHeader.vue'
import StartProfile from './StartProfile.vue'
import { door, save, type Contact, type FullPerson, type MyPage, type MyProfile } from './api'
import { useTask } from './useTask'

const props = defineProps<{ screen: string }>()
const emit = defineEmits<{ signedOut: [] }>()
const client = door('client')
const { busy, problem, done, attempt } = useTask(() => emit('signedOut'))
const page = ref<MyPage | null>(null)
const person = ref<FullPerson | null>(null)
const talking = ref(0)

const tabs = computed<[string, string, number?][]>(() => [
  ['', 'My profile'], ['card', 'My card'], ['jobs', 'Jobs'], ['messages', 'Messages', page.value?.contacts.filter((c) => c.unread).length],
])
const daysLeft = computed(() => {
  const until = page.value?.profile?.open_until
  return until ? Math.max(0, Math.ceil((new Date(until).getTime() - Date.now()) / 86_400_000)) : 0
})
const link = computed(() => `${window.location.origin}/profiles/#p/${page.value?.profile?.slug ?? ''}`)
const qr = computed(() => {
  const code = qrcode(0, 'M')
  code.addData(link.value)
  code.make()
  return code.createSvgTag({ scalable: true, margin: 2 })
})

const load = async () => {
  page.value = await client.call<MyPage>('profiles/me/')
  if (props.screen === 'preview' && page.value.profile) person.value = await client.call<FullPerson>('profiles/me/preview/')
}
const change = (path: string, method: string, body: unknown, message: string) =>
  attempt(async () => {
    page.value = await client.call<MyPage>(path, method, body)
    done.value = message
  })
const run = (path: string, body: unknown, message: string) => change(path, 'POST', body, message)
const create = (values: object) => change('profiles/me/', 'PUT', values, 'Your profile is live for 3 weeks. Now make it stand out.')
const saveProfile = (values: Partial<MyProfile>) => change('profiles/me/', 'PUT', values, 'Saved.')
const removePhoto = () => change('profiles/me/photo/', 'DELETE', undefined, 'Photo removed.')
const setStatus = (status: 'open' | 'hired' | 'off') =>
  run('profiles/me/status/', { status }, {
    open: 'You’re listed for 3 more weeks.', hired: 'Congratulations!', off: 'You’re hidden from employers.',
  }[status])

async function showResume(event: Event) {
  const box = event.target as HTMLInputElement
  const on = box.checked
  if (!(await saveProfile({ show_resume: on }))) box.checked = !on
  else done.value = on ? 'Employers can open your resume.' : 'Your resume is private.'
}

function upload(path: string, event: Event, message: string) {
  const input = event.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return
  const body = new FormData()
  body.append('file', file)
  input.value = ''
  change(path, 'POST', body, message)
}

const downloadResume = () =>
  attempt(async () => {
    const { blob, name } = await client.file('profiles/me/resume/')
    save(blob, `my-${name}`)
  })

const downloadCertificate = (row: { id: number }) =>
  attempt(async () => {
    const { blob, name } = await client.file(`profiles/me/credentials/${row.id}/file/`)
    save(blob, name)
  })

function talk(row: Contact) {
  talking.value = talking.value === row.id ? 0 : row.id
  row.unread = false
}

async function copyLink() {
  try {
    await navigator.clipboard.writeText(link.value)
    done.value = 'Link copied.'
  } catch {
    problem.value = 'Could not copy the link.'
  }
}

async function signOut() {
  await client.call('climb/logout/', 'POST').catch(() => null)
  client.signOut()
  emit('signedOut')
}

watch(() => props.screen, () => {
  person.value = null
  talking.value = 0
  attempt(load)
})
onMounted(() => attempt(load))
</script>
