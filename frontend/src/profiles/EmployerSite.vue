<template>
  <SiteHeader role="employer" :tabs="tabs" :current="screen.startsWith('people/') ? '' : screen" @sign-out="signOut" />
  <main>
    <p v-if="problem && !hiring && !posting" class="toast err" role="alert">{{ problem }}</p>
    <p v-if="done" class="toast done" role="status">{{ done }}</p>
    <p v-if="!home && !problem" role="status">Loading…</p>

    <template v-if="screen.startsWith('people/')">
      <a class="back" :href="`#${cameFrom}`">‹ Back to {{ { jobs: 'jobs', contacts: 'contacts' }[cameFrom] ?? 'search' }}</a>
      <ProfileView v-if="person" :person="person" :load-resume="() => employer.file(`employers/people/${person!.slug}/resume/`)">
        <p v-if="person.applied?.length"><strong>Applied for {{ person.applied.join(', ') }}</strong></p>
        <p v-if="person.phone" class="reach"><a :href="`tel:${person.phone}`">{{ person.phone }}</a><a v-if="person.email" :href="`mailto:${person.email}`">{{ person.email }}</a></p>
        <a v-if="person.contact" class="btn main" href="#contacts">Go to your messages</a>
        <form v-else-if="writing" class="form" @submit.prevent="reachOut(person)">
          <label>Message<textarea v-model="message" rows="3" maxlength="600" required placeholder="What’s the job, when, and what does it pay?"></textarea></label>
          <div class="btns"><button class="btn main" :disabled="busy">Send message</button><button type="button" class="btn" @click="writing = false">Cancel</button></div>
        </form>
        <button v-else class="btn main" @click="writing = true">Contact {{ person.name.split(' ')[0] }}</button>
      </ProfileView>
    </template>

    <template v-else-if="home && screen === ''">
      <h1>Find the right person</h1>
      <form class="panel finder" role="search" @submit.prevent>
        <label class="big-search">Who are you looking for?<input v-model="filter.words" type="search" autocomplete="off" placeholder="Friday night guard who speaks Spanish" /></label>
        <p class="note">Type it how you’d say it: a job, skill, certificate, language, day or time.</p>
        <details>
          <summary>More filters</summary>
          <div class="search">
            <label>Type of work<select v-model="filter.field"><option value="">Any</option><option v-for="x in home.fields" :key="x">{{ x }}</option></select></label>
            <label>Certificate<select v-model="filter.credential"><option value="">Any</option><option v-for="x in home.credentials" :key="x">{{ x }}</option></select></label>
            <label>Day<select v-model="filter.day"><option value="">Any day</option><option v-for="[key, label] in DAYS" :key="key" :value="key">{{ label }}</option></select></label>
            <template v-if="filter.day">
              <label>From<select v-model="filter.start"><option v-for="[v, l] in TIMES" :key="v" :value="v">{{ l }}</option></select></label>
              <label>To<select v-model="filter.end"><option v-for="[v, l] in TIMES" :key="v" :value="v">{{ l }}{{ v <= filter.start ? ' (next day)' : '' }}</option></select></label>
            </template>
          </div>
        </details>
      </form>
      <p class="count" role="status">{{ exact }} {{ exact === 1 ? 'person' : 'people' }} {{ filter.words.trim() ? (exact === 1 ? 'matches' : 'match') : 'open to work' }}<template v-if="people.length > exact">, and {{ people.length - exact }} close</template></p>
      <p v-if="!people.length" class="panel">Nobody matches that. Try other words, or <a href="#jobs">post a job</a>.</p>
      <div class="results">
        <a v-for="{ person: row, missing } in people" :key="row.slug" class="result" :href="`#people/${row.slug}`" :data-color="row.color">
          <span class="banner"></span>
          <UserFace :name="row.name" :photo="photoLink(row)" />
          <h2>{{ row.name }}</h2>
          <p class="lead">{{ row.headline }}</p>
          <p v-for="x in row.credentials.slice(0, 2)" :key="x.id" class="ver">✓ {{ x.name }}</p>
          <p class="note">{{ [...row.fields, ...row.skills].slice(0, 5).join(' · ') }}</p>
          <p v-if="missing.length" class="missing">Not on their profile: {{ missing.join(', ') }}</p>
          <span class="more">See profile</span>
        </a>
      </div>
    </template>

    <div v-else-if="home && screen === 'jobs'" class="two">
      <section class="panel">
        <h2>Your jobs</h2>
        <p v-if="!home.jobs.length" class="note">Nothing posted yet.</p>
        <ul class="certs">
          <li v-for="row in home.jobs" :key="row.id" class="posted">
            <JobFacts :job="row" own />
            <button v-if="row.is_open" class="btn" :disabled="busy" @click="closeJob(row.id)">Close</button>
            <span v-else class="note">Closed</span>
            <div class="applied">
              <h3>{{ applicants(row.id).length || 'Nobody has' }} applied{{ applicants(row.id).length ? '' : ' yet' }}</h3>
              <div v-for="c in applicants(row.id)" :key="c.id" class="applicant">
                <UserFace :name="c.name ?? ''" :photo="c.profile ? photoLink(c.profile) : ''" />
                <div>
                  <strong>{{ c.name }}</strong>
                  <p v-if="c.profile">{{ c.profile.headline }}</p>
                  <p v-for="x in c.profile?.credentials.slice(0, 2)" :key="x.id" class="ver">✓ {{ x.name }}</p>
                </div>
                <a v-if="c.profile" class="btn" :href="`#people/${c.profile.slug}`" :aria-label="`See ${c.name}’s profile`">See profile</a>
              </div>
            </div>
          </li>
        </ul>
      </section>
      <JobForm :key="posted" :choices="home.job_choices" :busy="busy" :problem="posting ? problem : ''" @post="postJob" />
    </div>

    <div v-else-if="home && screen === 'contacts'" class="block">
      <h1>Contacts</h1>
      <p v-if="!home.contacts.length" class="panel">Nobody yet. Post a job or contact someone.</p>
      <article v-for="row in home.contacts" :key="row.id" class="panel job">
        <div>
          <h2>{{ row.name }}<span v-if="row.unread" class="new">New message</span></h2>
          <p>{{ row.source === 'applied' ? `Applied: ${row.about}` : `You wrote: ${row.about}` }}</p>
        </div>
        <p v-if="row.shared"><a :href="`tel:${row.phone}`">{{ row.phone }}</a><br /><a v-if="row.email" :href="`mailto:${row.email}`">{{ row.email }}</a></p>
        <span v-else class="open off">Phone not shared yet</span>
        <div v-if="hiring !== row.id" class="btns">
          <a v-if="row.profile" class="btn" :href="`#people/${row.profile.slug}`">See profile</a>
          <button class="btn" :class="{ main: row.unread }" :aria-expanded="talking === row.id" @click="talk(row)">{{ talking === row.id ? 'Close messages' : 'Messages' }}</button>
          <template v-if="row.hire_form">
            <span class="open" :class="{ off: !row.hire_form.done }">{{ row.hire_form.done ? 'Hire form finished' : 'You signed. Waiting for MHH' }}</span>
            <button class="btn" :disabled="busy" @click="getForm(row)">Download form</button>
          </template>
          <button v-if="row.shared && !row.hire_form?.done" class="btn" :class="{ main: !row.hire_form }" @click="hiring = row.id; talking = 0">{{ row.hire_form ? 'Fix it' : 'I hired them' }}</button>
        </div>
        <Conversation v-if="talking === row.id" side="employer" :path="`employers/contacts/${row.id}/messages/`" :other="row.name ?? ''" @signed-out="emit('signedOut')" />
        <HireForm v-if="hiring === row.id" :contact="row" :company="home.company" :last-address="home.last_address" :busy="busy" :problem="problem" @cancel="hiring = 0" @save="saveHire(row, $event)" />
      </article>
    </div>

    <div v-else-if="home && screen === 'events'" class="two">
      <form class="panel form" @submit.prevent="askEvent">
        <h2>Host an event at MHH</h2>
        <p>Tell us who you need. MHH invites clients who fit, and you meet them in one room.</p>
        <label>Event<select v-model="event.kind"><option value="spotlight">Spotlight event: just your company</option><option value="fair">Job fair: several employers</option></select></label>
        <label>Date you’d like<input v-model="event.date" type="date" required /></label>
        <label>Who do you need?<input v-model="event.need" type="text" maxlength="200" placeholder="6 event guards" required /></label>
        <button class="btn main" :disabled="busy">Send request</button>
      </form>
      <section class="panel">
        <h2>Your requests</h2>
        <p v-if="!home.events.length" class="note">None yet.</p>
        <ul class="certs">
          <li v-for="row in home.events" :key="row.id">
            <span><strong>{{ row.kind }}</strong><small>{{ day(row.date) }} · {{ row.need }}</small></span>
            <span class="note">{{ row.status === 'new' ? 'Waiting for MHH' : row.status_label }}</span>
          </li>
        </ul>
      </section>
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import Conversation from './Conversation.vue'
import HireForm from './HireForm.vue'
import JobFacts from './JobFacts.vue'
import JobForm from './JobForm.vue'
import ProfileView from './ProfileView.vue'
import SiteHeader from './SiteHeader.vue'
import UserFace from './UserFace.vue'
import { day, door, photoLink, save, type Contact, type EmployerHome, type FullPerson, type JobDraft } from './api'
import { covers, DAYS, TIMES } from './hours'
import { search } from './search'
import { useTask } from './useTask'

const props = defineProps<{ screen: string }>()
const emit = defineEmits<{ signedOut: [] }>()
const employer = door('employer')
const { busy, problem, done, attempt } = useTask(() => emit('signedOut'))
const home = ref<EmployerHome | null>(null)
const person = ref<FullPerson | null>(null)
/** Where to go back to from someone's profile. */
const cameFrom = ref('')
const writing = ref(false)
const message = ref('')
const hiring = ref(0)
const talking = ref(0)
const filter = reactive({ words: '', credential: '', field: '', day: '', start: '09:00', end: '17:00' })
/** Goes up after each post, which empties the form. */
const posted = ref(0)
/** The form shows its own problems, beside the button. */
const posting = ref(false)
const event = reactive({ kind: 'spotlight', date: '', need: '' })

const tabs = computed<[string, string, number?][]>(() => [
  ['', 'Find people'], ['jobs', 'Jobs'], ['contacts', 'Contacts', home.value?.contacts.filter((c) => c.unread).length], ['events', 'Events'],
])
const people = computed(() =>
  search(
    (home.value?.people ?? []).filter(
      (p) =>
        (!filter.credential || p.credentials.some((c) => c.name === filter.credential)) &&
        (!filter.field || p.fields.includes(filter.field)) &&
        (!filter.day || covers(p.hours, filter.day, filter.start, filter.end)),
    ),
    filter.words,
  ),
)
const exact = computed(() => people.value.filter((row) => !row.missing.length).length)
const applicants = (id: number) => home.value?.contacts.filter((c) => c.source === 'applied' && c.job === id) ?? []

const refresh = async () => {
  home.value = await employer.call<EmployerHome>('employers/home/')
}
const load = async () => {
  if (props.screen.startsWith('people/')) {
    person.value = await employer.call<FullPerson>(`employers/people/${encodeURIComponent(props.screen.slice(7))}/`)
  }
  await refresh()
}
const act = (path: string, body: unknown, text: string) =>
  attempt(async () => {
    await employer.call(path, 'POST', body)
    await refresh()
    done.value = text
  })

async function reachOut(to: FullPerson) {
  const text = `Sent. When ${to.name} answers, you’ll see it under Contacts.`
  if (!(await act('employers/contact/', { slug: to.slug, message: message.value }, text))) return
  writing.value = false
  message.value = ''
  person.value = { ...to, contact: 1 }
}

function talk(row: Contact) {
  talking.value = talking.value === row.id ? 0 : row.id
  row.unread = false
}

async function saveHire(row: Contact, values: Record<string, unknown>) {
  if (await act(`employers/contacts/${row.id}/hire-form/`, values, `Signed. MHH will finish the form for ${row.name}.`)) {
    hiring.value = 0
    window.scrollTo(0, 0)
  }
}

const getForm = (row: Contact) =>
  attempt(async () => {
    const { blob } = await employer.file(`employers/hire-forms/${row.hire_form!.id}/pdf/`)
    save(blob, 'employment-verification.pdf')
  })

async function postJob(job: JobDraft) {
  posting.value = true
  if (await act('employers/jobs/', job, 'Posted. Clients can see it now.')) posted.value += 1
}

function closeJob(id: number) {
  posting.value = false
  act(`employers/jobs/${id}/close/`, {}, 'Job closed.')
}

async function askEvent() {
  if (await act('employers/events/', event, 'Request sent. MHH will contact you.')) Object.assign(event, { date: '', need: '' })
}

async function signOut() {
  await employer.call('employers/logout/', 'POST').catch(() => null)
  employer.signOut()
  emit('signedOut')
}

watch(() => props.screen, (_, before) => {
  if (!before.startsWith('people/')) cameFrom.value = before
  person.value = null
  writing.value = posting.value = false
  hiring.value = talking.value = 0
  attempt(load)
})
onMounted(() => attempt(load))
</script>
