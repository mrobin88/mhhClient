<template>
  <section class="space-y-3">
    <div class="staff-card p-4">
      <div class="staff-panel-header">
        <span class="material-symbols-outlined" aria-hidden="true">event</span>
        <h3>Classes &amp; Trainings</h3>
        <StaffTip text="Classes are grouped by program. Set Program so a Guard Card class lands in Guard Card, not General. City Build info sessions must be City Build to show on public signup. A Guard Card class on the calendar is either Guard Card Orientation or Guard Card Required Training." />
        <button
          type="button"
          class="staff-btn staff-btn-secondary shrink-0"
          @click="toggleCreateForm"
        >
          {{ showCreateForm || editingTemplateId ? 'Cancel' : '+ New class' }}
        </button>
      </div>
      <p class="text-xs text-stone-500 mb-3">
        Click an empty day to add a class. Click a class to change that date or open the
        name list. Each date lists who is signed up and their email. Changing a date,
        time, or place texts and emails the people signed up. The message does not ask
        them to reply.
      </p>
      <div class="flex flex-wrap gap-2 mb-3">
        <button
          type="button"
          class="staff-btn staff-btn-secondary staff-btn-sm"
          :disabled="emailingStaff"
          @click="emailStaffToReview"
        >
          {{ emailingStaff ? 'Sending…' : 'Email staff to check classes' }}
        </button>
      </div>

      <ClassMonthCalendar
        ref="calendarRef"
        :selected-id="selectedSession?.id"
        :selected-date="drawerDate"
        @select="onCalendarSelect"
        @create="onCalendarCreate"
      />
      <p class="staff-cal-hint">Click a day to add a class. Click a class to change it.</p>

      <form v-if="showCreateForm || editingTemplateId" class="space-y-3 border border-stone-200 rounded-xl p-3 mb-3" @submit.prevent="submitTemplate">
        <p class="text-sm font-semibold text-stone-700">
          {{ editingTemplateId ? 'Edit class or JRT' : 'Create a class or JRT' }}
        </p>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div v-if="form.program !== 'guard_card'" class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Class name</label>
            <input v-model="form.name" type="text" class="staff-input" placeholder="e.g. Resume Workshop" />
          </div>
          <div class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Program</label>
            <select v-model="form.program" class="staff-input" @change="onProgramChange">
              <option v-for="opt in PROGRAM_COLUMNS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
            </select>
          </div>
          <div v-if="form.program === 'guard_card'" class="space-y-1 sm:col-span-2">
            <label class="text-xs font-semibold text-stone-600">Class</label>
            <select v-model="form.category" class="staff-input" @change="onGuardClassChange">
              <option v-for="opt in GUARD_CARD_CLASS_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
            </select>
          </div>
          <div v-else class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Category</label>
            <select v-model="form.category" class="staff-input">
              <option v-for="opt in CATEGORY_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
            </select>
          </div>
        </div>

        <div class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">How often does it happen?</label>
          <select v-model="form.recurrence" class="staff-input">
            <option v-for="opt in RECURRENCE_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
          </select>
        </div>

        <div v-if="form.recurrence === 'none'" class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Date</label>
          <input v-model="form.session_date" type="date" class="staff-input" />
        </div>

        <div v-else class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Day of the week</label>
            <select v-model.number="form.recurrence_weekday" class="staff-input">
              <option value="" disabled>Choose a day…</option>
              <option v-for="opt in WEEKDAY_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
            </select>
          </div>
          <div v-if="form.recurrence === 'monthly'" class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Which week of the month</label>
            <select v-model.number="form.recurrence_week_of_month" class="staff-input">
              <option value="" disabled>Choose a week…</option>
              <option v-for="opt in WEEK_OF_MONTH_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
            </select>
          </div>
        </div>

        <div class="grid grid-cols-2 gap-3">
          <div class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Start time</label>
            <input v-model="form.start_time" type="time" class="staff-input" />
          </div>
          <div class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">End time</label>
            <input v-model="form.end_time" type="time" class="staff-input" />
          </div>
        </div>

        <div class="grid grid-cols-1 sm:grid-cols-2 gap-3">
          <div class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Location (optional)</label>
            <input v-model="form.location" type="text" class="staff-input" placeholder="Room or address" />
          </div>
          <div class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Facilitator (optional)</label>
            <input v-model="form.facilitator" type="text" class="staff-input" placeholder="Who's running it" />
          </div>
        </div>

        <div class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Seats</label>
          <input v-model.number="form.capacity" type="number" min="1" class="staff-input" />
        </div>

        <label v-if="editingTemplateId" class="flex items-center gap-2 text-sm text-stone-700">
          <input v-model="form.is_active" type="checkbox" />
          Active and available for new sessions
        </label>

        <div class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Notes (optional)</label>
          <textarea v-model="form.description" rows="2" class="staff-input" placeholder="Anything staff should know"></textarea>
        </div>

        <button type="submit" class="staff-btn staff-btn-primary w-full" :disabled="creating">
          {{ templateSaveLabel }}
        </button>
      </form>

      <h4 class="staff-cal-setup-title">Set up classes</h4>
      <p class="text-xs text-stone-500 mb-3">
        Classes sit in a column for their program (City Build, Pit Stop, CAPSA, Guard Card, General).
        Use the program menu on a class to move it. Print roster lists first name, last name, phone,
        and email, with blank sign-in and sign-out columns.
      </p>
      <CardSkeleton v-if="templatesLoading" variant="list" :count="3" />
      <p v-else-if="templatesError" class="text-sm text-stone-500">{{ templatesError }}</p>

      <div v-else class="staff-program-grid staff-fade-in">
        <section
          v-for="group in programGroups"
          :key="group.value"
          class="staff-program-col"
        >
          <div class="staff-program-col-header">
            <h4>{{ group.label }}</h4>
            <span>{{ group.templates.length }}</span>
          </div>
          <p v-if="group.templates.length === 0" class="staff-program-empty">
            No classes in this program yet.
          </p>
          <ul v-else class="space-y-2">
            <li
              v-for="t in group.templates"
              :key="t.id"
              class="border-t border-stone-200/80 pt-2 first:border-0 first:pt-0"
            >
          <div class="flex items-start justify-between gap-2">
            <button type="button" class="min-w-0 flex-1 text-left" @click="toggleTemplate(t.id)">
              <span class="block text-sm font-semibold truncate">{{ t.name }}</span>
              <span class="block text-xs text-stone-500">
                {{ t.category_display }} · {{ t.recurrence_summary }} · {{ t.capacity }} seats ·
                {{ t.upcoming_sessions_count }} upcoming
              </span>
            </button>
            <span class="material-symbols-outlined text-stone-400 shrink-0 mt-0.5" aria-hidden="true">
              {{ expandedTemplateId === t.id ? 'expand_less' : 'expand_more' }}
            </span>
          </div>

          <div v-if="expandedTemplateId === t.id" class="mt-2 pl-1 space-y-2">
            <div class="flex flex-wrap gap-2">
              <select
                class="staff-input staff-program-pick"
                :value="t.program"
                :disabled="movingProgramId === t.id"
                aria-label="Move to program"
                @change="setTemplateProgram(t, $event)"
              >
                <option v-for="opt in PROGRAM_COLUMNS" :key="opt.value" :value="opt.value">
                  {{ opt.label }}
                </option>
              </select>
              <button
                type="button"
                class="staff-btn staff-btn-secondary staff-btn-sm"
                @click="startEditTemplate(t)"
              >
                Edit class
              </button>
              <button
                v-if="t.recurrence !== 'none'"
                type="button"
                class="staff-btn staff-btn-secondary staff-btn-sm"
                :disabled="generatingId === t.id"
                @click="generateSessions(t)"
              >
                {{ generatingId === t.id ? 'Adding…' : 'Add more sessions (+60 days)' }}
              </button>
              <button
                type="button"
                class="staff-btn staff-btn-secondary staff-btn-sm"
                @click="toggleAddDateForm(t.id)"
              >
                + One-off date
              </button>
              <button
                type="button"
                class="staff-btn staff-btn-danger staff-btn-sm"
                :disabled="deletingTemplateId === t.id"
                @click="askDeleteTemplate(t.id)"
              >
                Delete class
              </button>
            </div>

            <div v-if="pendingDeleteTemplateId === t.id" class="staff-roster-confirm is-delete">
              <p>
                Delete this class and every date? People on upcoming dates get a text that the
                class is cancelled.
              </p>
              <div class="staff-roster-confirm-actions">
                <button type="button" class="staff-btn staff-btn-secondary staff-btn-sm" @click="pendingDeleteTemplateId = null">
                  Keep the class
                </button>
                <button
                  type="button"
                  class="staff-btn staff-btn-danger-solid staff-btn-sm"
                  :disabled="deletingTemplateId === t.id"
                  @click="deleteTemplate(t)"
                >
                  Yes, delete it
                </button>
              </div>
            </div>

            <div v-if="addDateTemplateId === t.id" class="flex gap-2">
              <input v-model="addDateValue" type="date" class="staff-input flex-1" />
              <button
                type="button"
                class="staff-btn staff-btn-primary shrink-0"
                :disabled="!addDateValue || addingDate"
                @click="submitAddDate(t)"
              >
                Add
              </button>
            </div>

            <CardSkeleton v-if="sessionsLoadingId === t.id" variant="list" :count="2" />
            <p v-else-if="(sessionsByTemplate[t.id] || []).length === 0" class="text-xs text-stone-400">
              No upcoming sessions scheduled.
            </p>

            <div v-else class="space-y-1.5 staff-fade-in">
              <div
                v-for="s in sessionsByTemplate[t.id]"
                :key="s.id"
                class="staff-stat-tile"
              >
                <div class="flex items-start gap-2">
                  <button type="button" class="min-w-0 flex-1 text-left" @click="toggleSessionRoster(s.id)">
                    <span class="flex items-center justify-between gap-2">
                      <span class="text-sm">
                        {{ formatSessionDate(s.session_date) }} · {{ formatTimeRange(s.start_time, s.end_time) }}
                        <span v-if="s.location" class="text-stone-500"> · {{ s.location }}</span>
                      </span>
                      <span
                        class="text-[10px] uppercase font-bold tracking-wide rounded-full px-2 py-0.5 shrink-0"
                        :class="s.status === 'cancelled' ? 'bg-red-100 text-red-700' : s.spots_remaining > 0 ? 'bg-emerald-100 text-emerald-700' : 'bg-stone-200 text-stone-600'"
                      >
                        {{ s.status === 'cancelled' ? 'Cancelled' : `${s.enrolled_count}/${s.capacity}` }}
                      </span>
                    </span>
                    <span class="staff-session-people">
                      <template v-if="!(s.roster || []).length">No one signed up</template>
                      <template v-else>
                        <span v-for="(person, index) in (s.roster || []).slice(0, 4)" :key="`${s.id}-${index}`">
                          {{ person.name }} · {{ person.email || 'No email' }}<template v-if="index < Math.min((s.roster || []).length, 4) - 1">; </template>
                        </span>
                        <template v-if="(s.roster || []).length > 4"> +{{ (s.roster || []).length - 4 }} more</template>
                      </template>
                    </span>
                  </button>
                  <button type="button" class="text-xs font-semibold staff-link shrink-0" @click="startEditSession(s, t)">Edit</button>
                </div>

                <div v-if="expandedSessionId === s.id" class="mt-2">
                  <ClassRosterPanel
                    :session-id="s.id"
                    :session-name="t.name"
                    :session-date="s.session_date"
                    :session-status="s.status"
                    @changed="onRosterChanged(t.id)"
                    @cancelled="onRosterChanged(t.id)"
                    @deleted="onSessionDeleted(t.id, s.id)"
                  />
                </div>
              </div>
            </div>
          </div>
            </li>
          </ul>
        </section>
      </div>
    </div>
  </section>

  <Teleport to="body">
    <div v-if="drawerMode" class="staff-cal-scrim" @click="closeDrawer"></div>
    <aside
      v-if="drawerMode"
      class="staff-cal-drawer"
      role="dialog"
      aria-label="Class details"
    >
      <div class="staff-cal-drawer-head">
        <div class="min-w-0">
          <h4>{{ drawerMode === 'create' ? 'Add a class' : selectedSession?.template_name }}</h4>
          <p class="staff-cal-drawer-kicker">
            {{ drawerMode === 'create' ? formatSessionDate(drawerDate) : selectedSession ? sessionHeadline(selectedSession) : '' }}
          </p>
        </div>
        <button type="button" class="staff-btn staff-btn-ghost staff-btn-sm" @click="closeDrawer">
          Close
        </button>
      </div>

      <form v-if="drawerMode === 'create'" class="space-y-3" @submit.prevent="submitTemplate">
        <div class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Program</label>
          <select v-model="form.program" class="staff-input" @change="onProgramChange">
            <option v-for="opt in PROGRAM_COLUMNS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
          </select>
        </div>
        <div v-if="form.program === 'guard_card'" class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Class</label>
          <select v-model="form.category" class="staff-input" @change="onGuardClassChange">
            <option v-for="opt in GUARD_CARD_CLASS_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
          </select>
        </div>
        <div v-else class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Class name</label>
          <input v-model="form.name" type="text" class="staff-input" placeholder="e.g. Resume Workshop" />
        </div>
        <div v-if="form.program !== 'guard_card'" class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Category</label>
          <select v-model="form.category" class="staff-input">
            <option v-for="opt in CATEGORY_OPTIONS" :key="opt.value" :value="opt.value">{{ opt.label }}</option>
          </select>
        </div>
        <div class="grid grid-cols-2 gap-3">
          <div class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">Start</label>
            <input v-model="form.start_time" type="time" class="staff-input" />
          </div>
          <div class="space-y-1">
            <label class="text-xs font-semibold text-stone-600">End</label>
            <input v-model="form.end_time" type="time" class="staff-input" />
          </div>
        </div>
        <div class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Location</label>
          <input v-model="form.location" type="text" class="staff-input" placeholder="Room or address" />
        </div>
        <div class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Facilitator</label>
          <input v-model="form.facilitator" type="text" class="staff-input" placeholder="Who is running it" />
        </div>
        <div class="space-y-1">
          <label class="text-xs font-semibold text-stone-600">Seats</label>
          <input v-model.number="form.capacity" type="number" min="1" class="staff-input" />
        </div>
        <button type="submit" class="staff-btn staff-btn-primary w-full" :disabled="creating">
          {{ creating ? 'Saving…' : 'Add this class' }}
        </button>
      </form>

      <template v-else-if="selectedSession">
        <ClassRosterPanel
          :session-id="selectedSession.id"
          :session-name="selectedSession.template_name"
          :session-date="selectedSession.session_date"
          :session-status="selectedSession.status"
          @changed="onSelectedRosterChanged"
          @cancelled="onSelectedCancelled"
          @deleted="onSelectedDeleted"
        />
        <form class="staff-cal-drawer-edit space-y-3" @submit.prevent="submitSessionEdit(selectedSession.template_id)">
          <p class="text-xs text-stone-500">
            People signed up get a text and an email if you change the date, time, or place.
          </p>
          <div class="grid grid-cols-2 gap-3">
            <input v-model="sessionForm.session_date" type="date" class="staff-input" aria-label="Session date" />
            <select v-model="sessionForm.status" class="staff-input" aria-label="Session status">
              <option value="scheduled">Scheduled</option>
              <option value="completed">Completed</option>
              <option value="cancelled">Cancelled</option>
            </select>
            <input v-model="sessionForm.start_time" type="time" class="staff-input" aria-label="Start time" />
            <input v-model="sessionForm.end_time" type="time" class="staff-input" aria-label="End time" />
          </div>
          <input v-model="sessionForm.location" class="staff-input" placeholder="Location" />
          <input v-model="sessionForm.facilitator" class="staff-input" placeholder="Facilitator" />
          <input v-model.number="sessionForm.capacity" type="number" min="1" class="staff-input" placeholder="Seats" />
          <button type="submit" class="staff-btn staff-btn-primary w-full" :disabled="savingSession">
            {{ sessionSaveLabel }}
          </button>
        </form>
      </template>
    </aside>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { staffFetch } from '../api'
import { friendlyError, networkErrorMessage } from '../utils/errors'
import { useToast } from '../composables/useToast'
import CardSkeleton from './dashboard/CardSkeleton.vue'
import ClassMonthCalendar, { type CalendarSession } from './ClassMonthCalendar.vue'
import ClassRosterPanel from './ClassRosterPanel.vue'
import StaffTip from './StaffTip.vue'

const toast = useToast()
const calendarRef = ref<{ reload: () => Promise<void> } | null>(null)
const selectedSession = ref<CalendarSession | null>(null)
const drawerMode = ref<'create' | 'edit' | null>(null)
const drawerDate = ref('')
const emailingStaff = ref(false)

const PROGRAM_COLUMNS = [
  { value: 'citybuild', label: 'City Build' },
  { value: 'pit_stop', label: 'Pit Stop' },
  { value: 'capsa', label: 'CAPSA' },
  { value: 'guard_card', label: 'Guard Card' },
  { value: 'general', label: 'General' },
]
const CATEGORY_OPTIONS = [
  { value: 'orientation', label: 'Orientation' },
  { value: 'job_readiness', label: 'Job Readiness Training' },
  { value: 'resume_workshop', label: 'Resume & Application Workshop' },
  { value: 'training', label: 'Skills Training' },
  { value: 'other', label: 'Other' },
]
const GUARD_CARD_CLASS_OPTIONS = [
  { value: 'guard_orientation', label: 'Guard Card Orientation' },
  { value: 'guard_required', label: 'Guard Card Required Training' },
]
const RECURRENCE_OPTIONS = [
  { value: 'none', label: 'Does not repeat (one-time)' },
  { value: 'weekly', label: 'Weekly' },
  { value: 'monthly', label: 'Monthly' },
]
const WEEKDAY_OPTIONS = [
  { value: 0, label: 'Monday' },
  { value: 1, label: 'Tuesday' },
  { value: 2, label: 'Wednesday' },
  { value: 3, label: 'Thursday' },
  { value: 4, label: 'Friday' },
  { value: 5, label: 'Saturday' },
  { value: 6, label: 'Sunday' },
]
const WEEK_OF_MONTH_OPTIONS = [
  { value: 1, label: '1st' },
  { value: 2, label: '2nd' },
  { value: 3, label: '3rd' },
  { value: 4, label: '4th' },
]

interface ClassTemplate {
  id: number
  name: string
  program: string
  program_display: string
  category: string
  category_display: string
  description: string
  location: string
  facilitator: string
  capacity: number
  start_time: string
  end_time: string
  recurrence: 'none' | 'weekly' | 'monthly'
  recurrence_weekday: number | null
  recurrence_week_of_month: number | null
  recurrence_summary: string
  is_active: boolean
  upcoming_sessions_count: number
}

interface RosterContact {
  name: string
  email: string
  phone: string
}

interface ClassSessionSummary {
  id: number
  session_date: string
  start_time: string
  end_time: string
  location: string
  facilitator: string
  capacity: number
  enrolled_count: number
  confirmed_count: number
  spots_remaining: number
  status: 'scheduled' | 'completed' | 'cancelled'
  roster?: RosterContact[]
}

const templates = ref<ClassTemplate[]>([])
const templatesLoading = ref(true)
const templatesError = ref('')
const movingProgramId = ref<number | null>(null)

const knownPrograms = new Set(PROGRAM_COLUMNS.map((col) => col.value))
const programGroups = computed(() => {
  const groups = PROGRAM_COLUMNS.map((col) => ({
    ...col,
    templates: templates.value.filter((t) => t.program === col.value),
  }))
  const leftover = templates.value.filter((t) => !knownPrograms.has(t.program))
  if (leftover.length) {
    groups.push({
      value: 'other',
      label: leftover[0].program_display || 'Other',
      templates: leftover,
    })
  }
  return groups
})

const showCreateForm = ref(false)
const editingTemplateId = ref<number | null>(null)
const creating = ref(false)
const form = reactive({
  name: '',
  program: 'general',
  category: 'training',
  recurrence: 'none' as 'none' | 'weekly' | 'monthly',
  recurrence_weekday: '' as number | '',
  recurrence_week_of_month: '' as number | '',
  session_date: '',
  start_time: '10:00',
  end_time: '11:00',
  location: '',
  facilitator: '',
  capacity: 20,
  description: '',
  is_active: true,
})

const expandedTemplateId = ref<number | null>(null)
const sessionsByTemplate = reactive<Record<number, ClassSessionSummary[]>>({})
const sessionsLoadingId = ref<number | null>(null)
const generatingId = ref<number | null>(null)

const addDateTemplateId = ref<number | null>(null)
const addDateValue = ref('')
const addingDate = ref(false)

const expandedSessionId = ref<number | null>(null)
const editingSessionId = ref<number | null>(null)
const savingSession = ref(false)
const pendingDeleteTemplateId = ref<number | null>(null)
const deletingTemplateId = ref<number | null>(null)
const sessionForm = reactive({
  session_date: '',
  start_time: '',
  end_time: '',
  location: '',
  facilitator: '',
  capacity: 20,
  status: 'scheduled' as 'scheduled' | 'completed' | 'cancelled',
})

function formatSessionDate(dateStr: string) {
  const d = new Date(`${dateStr}T00:00:00`)
  if (Number.isNaN(d.getTime())) return dateStr
  return d.toLocaleDateString(undefined, { weekday: 'short', month: 'short', day: 'numeric' })
}

function sessionHeadline(session: { session_date: string; start_time: string; end_time: string; status: string; enrolled_count: number; capacity: number }) {
  const when = `${formatSessionDate(session.session_date)} · ${formatTimeRange(session.start_time, session.end_time)}`
  const count = session.status === 'cancelled'
    ? 'Cancelled'
    : `${session.enrolled_count}/${session.capacity} signed up`
  return `${when} · ${count}`
}

function sameClock(left: string, right: string) {
  return (left || '').slice(0, 5) === (right || '').slice(0, 5)
}

const templateSaveLabel = computed(() => {
  if (creating.value) return 'Saving…'
  if (!editingTemplateId.value) return 'Create class'
  const current = templates.value.find((t) => t.id === editingTemplateId.value)
  const name = form.program === 'guard_card' ? (guardCardLabel(form.category) || form.name) : form.name
  const changed = Boolean(current && (
    current.name !== name
    || !sameClock(current.start_time, form.start_time)
    || !sameClock(current.end_time, form.end_time)
    || (current.location || '') !== form.location.trim()
  ))
  if (changed) return `Update on ${name || 'this class'} — text and email`
  return 'Save class'
})

const sessionWillNotify = computed(() => {
  const session = selectedSession.value
  if (!session) return false
  const cancelling = sessionForm.status === 'cancelled' && session.status !== 'cancelled'
  return (
    sessionForm.session_date !== session.session_date
    || !sameClock(sessionForm.start_time, session.start_time)
    || !sameClock(sessionForm.end_time, session.end_time)
    || (sessionForm.location || '').trim() !== (session.location || '').trim()
    || cancelling
  )
})

const sessionSaveLabel = computed(() => {
  if (savingSession.value) return 'Saving…'
  const name = selectedSession.value?.template_name || 'this class'
  if (sessionWillNotify.value) return `Update on ${name} — text and email`
  return 'Save changes'
})

function formatTimeRange(start: string, end: string) {
  const fmt = (t: string) => {
    const [h, m] = t.split(':').map(Number)
    const period = h >= 12 ? 'PM' : 'AM'
    const hour12 = h % 12 === 0 ? 12 : h % 12
    return `${hour12}:${String(m).padStart(2, '0')} ${period}`
  }
  return `${fmt(start)}–${fmt(end)}`
}

async function loadTemplates() {
  templatesLoading.value = true
  templatesError.value = ''
  try {
    const resp = await staffFetch('/api/staff/classes/templates/')
    if (!resp.ok) {
      templatesError.value = 'Could not load classes.'
      return
    }
    const body = await resp.json()
    templates.value = body.results || []
  } catch {
    templatesError.value = 'No connection.'
  } finally {
    templatesLoading.value = false
  }
}

async function setTemplateProgram(t: ClassTemplate, event: Event) {
  const program = (event.target as HTMLSelectElement).value
  if (!program || program === t.program) return
  movingProgramId.value = t.id
  try {
    const resp = await staffFetch(`/api/staff/classes/templates/${t.id}/`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ program }),
    })
    const body = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(body, 'Could not move that class.'))
      ;(event.target as HTMLSelectElement).value = t.program
      return
    }
    toast.success(`Moved to ${PROGRAM_COLUMNS.find((col) => col.value === program)?.label || program}.`)
    await loadTemplates()
  } catch (e) {
    ;(event.target as HTMLSelectElement).value = t.program
    toast.error(networkErrorMessage(e))
  } finally {
    movingProgramId.value = null
  }
}

function toggleCreateForm() {
  if (showCreateForm.value || editingTemplateId.value) {
    showCreateForm.value = false
    editingTemplateId.value = null
    resetForm()
    return
  }
  showCreateForm.value = true
}

function guardCardLabel(category: string) {
  return GUARD_CARD_CLASS_OPTIONS.find((opt) => opt.value === category)?.label || ''
}

function onGuardClassChange() {
  const label = guardCardLabel(form.category)
  if (label) form.name = label
}

function onProgramChange() {
  if (form.program === 'guard_card') {
    if (!guardCardLabel(form.category)) form.category = 'guard_orientation'
    onGuardClassChange()
    return
  }
  if (form.category === 'guard_orientation' || form.category === 'guard_required') {
    const wasGuardName = GUARD_CARD_CLASS_OPTIONS.some((opt) => opt.label === form.name)
    form.category = 'training'
    if (wasGuardName) form.name = ''
  }
}

function resetForm() {
  form.name = ''
  form.program = 'general'
  form.category = 'training'
  form.recurrence = 'none'
  form.recurrence_weekday = ''
  form.recurrence_week_of_month = ''
  form.session_date = ''
  form.start_time = '10:00'
  form.end_time = '11:00'
  form.location = ''
  form.facilitator = ''
  form.capacity = 20
  form.description = ''
  form.is_active = true
}

function startEditTemplate(template: ClassTemplate) {
  editingTemplateId.value = template.id
  showCreateForm.value = false
  form.name = template.name
  form.program = template.program
  form.category = template.category
  if (template.program === 'guard_card') {
    if (template.category !== 'guard_orientation' && template.category !== 'guard_required') {
      const looksLikeOrientation = template.category === 'orientation'
        || template.name.toLowerCase().includes('orientation')
      form.category = looksLikeOrientation ? 'guard_orientation' : 'guard_required'
    }
    onGuardClassChange()
  }
  form.recurrence = template.recurrence
  form.recurrence_weekday = template.recurrence_weekday ?? ''
  form.recurrence_week_of_month = template.recurrence_week_of_month ?? ''
  form.session_date = ''
  form.start_time = template.start_time
  form.end_time = template.end_time
  form.location = template.location
  form.facilitator = template.facilitator
  form.capacity = template.capacity
  form.description = template.description
  form.is_active = template.is_active
  window.scrollTo({ top: 0, behavior: 'smooth' })
}

async function submitTemplate() {
  if (creating.value) return
  creating.value = true
  try {
    if (form.program === 'guard_card') onGuardClassChange()
    const editing = editingTemplateId.value
    const endpoint = editing
      ? `/api/staff/classes/templates/${editing}/`
      : '/api/staff/classes/templates/create/'
    const resp = await staffFetch(endpoint, {
      method: editing ? 'PATCH' : 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(form),
    })
    const body = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(body, 'Could not create that class.'))
      return
    }
    toast.success(body?.message || 'Class created.')
    resetForm()
    showCreateForm.value = false
    editingTemplateId.value = null
    closeDrawer()
    await loadTemplates()
    calendarRef.value?.reload()
  } catch (e) {
    toast.error(networkErrorMessage(e))
  } finally {
    creating.value = false
  }
}

async function loadSessions(templateId: number) {
  sessionsLoadingId.value = templateId
  try {
    const resp = await staffFetch(`/api/staff/classes/templates/${templateId}/sessions/`)
    const body = resp.ok ? await resp.json() : { results: [] }
    sessionsByTemplate[templateId] = body.results || []
  } catch {
    sessionsByTemplate[templateId] = sessionsByTemplate[templateId] || []
  } finally {
    sessionsLoadingId.value = null
  }
}

function toggleTemplate(templateId: number) {
  if (expandedTemplateId.value === templateId) {
    expandedTemplateId.value = null
    return
  }
  expandedTemplateId.value = templateId
  addDateTemplateId.value = null
  if (!sessionsByTemplate[templateId]) loadSessions(templateId)
}

async function generateSessions(t: ClassTemplate) {
  generatingId.value = t.id
  try {
    const resp = await staffFetch(`/api/staff/classes/templates/${t.id}/generate-sessions/`, { method: 'POST' })
    const body = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(body, 'Could not schedule more sessions.'))
      return
    }
    toast.success(body?.message || 'Sessions added.')
    await Promise.all([loadSessions(t.id), loadTemplates()])
    calendarRef.value?.reload()
  } catch (e) {
    toast.error(networkErrorMessage(e))
  } finally {
    generatingId.value = null
  }
}

function toggleAddDateForm(templateId: number) {
  addDateTemplateId.value = addDateTemplateId.value === templateId ? null : templateId
  addDateValue.value = ''
}

async function submitAddDate(t: ClassTemplate) {
  if (!addDateValue.value || addingDate.value) return
  addingDate.value = true
  try {
    const resp = await staffFetch('/api/staff/classes/sessions/create/', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ template_id: t.id, session_date: addDateValue.value }),
    })
    const body = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(body, 'Could not add that date.'))
      return
    }
    toast.success(body?.message || 'Date added.')
    addDateTemplateId.value = null
    addDateValue.value = ''
    await Promise.all([loadSessions(t.id), loadTemplates()])
    calendarRef.value?.reload()
  } catch (e) {
    toast.error(networkErrorMessage(e))
  } finally {
    addingDate.value = false
  }
}

async function toggleSessionRoster(sessionId: number) {
  expandedSessionId.value = expandedSessionId.value === sessionId ? null : sessionId
}

function fillSessionForm(session: { session_date: string; start_time: string; end_time: string; location: string; facilitator: string; capacity: number; status: CalendarSession['status'] }) {
  sessionForm.session_date = session.session_date
  sessionForm.start_time = (session.start_time || '').slice(0, 5)
  sessionForm.end_time = (session.end_time || '').slice(0, 5)
  sessionForm.location = session.location || ''
  sessionForm.facilitator = session.facilitator || ''
  sessionForm.capacity = session.capacity
  sessionForm.status = session.status
}

function openSessionDrawer(session: CalendarSession) {
  drawerMode.value = 'edit'
  drawerDate.value = session.session_date
  selectedSession.value = session
  editingSessionId.value = null
  fillSessionForm(session)
}

function onCalendarSelect(session: CalendarSession) {
  openSessionDrawer(session)
}

function onCalendarCreate(date: string) {
  drawerMode.value = 'create'
  drawerDate.value = date
  selectedSession.value = null
  editingSessionId.value = null
  resetForm()
  form.recurrence = 'none'
  form.session_date = date
}

function closeDrawer() {
  drawerMode.value = null
  drawerDate.value = ''
  selectedSession.value = null
}

async function emailStaffToReview() {
  if (emailingStaff.value) return
  emailingStaff.value = true
  try {
    const resp = await staffFetch('/api/staff/classes/review-email/', { method: 'POST' })
    const body = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(body, 'Could not email staff.'))
      return
    }
    toast.success(body?.message || 'Email sent.')
  } catch (e) {
    toast.error(networkErrorMessage(e))
  } finally {
    emailingStaff.value = false
  }
}

function onRosterChanged(templateId: number) {
  loadSessions(templateId)
  loadTemplates()
  calendarRef.value?.reload()
}

function onSelectedRosterChanged() {
  if (selectedSession.value?.template_id) onRosterChanged(selectedSession.value.template_id)
  else {
    loadTemplates()
    calendarRef.value?.reload()
  }
}

function onSelectedCancelled() {
  if (selectedSession.value) selectedSession.value = { ...selectedSession.value, status: 'cancelled' }
  onSelectedRosterChanged()
}

function onSelectedDeleted() {
  const templateId = selectedSession.value?.template_id
  const sessionId = selectedSession.value?.id
  closeDrawer()
  if (templateId && sessionId) onSessionDeleted(templateId, sessionId)
  else calendarRef.value?.reload()
}

function onSessionDeleted(templateId: number, sessionId: number) {
  sessionsByTemplate[templateId] = (sessionsByTemplate[templateId] || []).filter((s) => s.id !== sessionId)
  if (expandedSessionId.value === sessionId) expandedSessionId.value = null
  if (selectedSession.value?.id === sessionId) selectedSession.value = null
  loadTemplates()
  calendarRef.value?.reload()
}

function askDeleteTemplate(templateId: number) {
  pendingDeleteTemplateId.value = pendingDeleteTemplateId.value === templateId ? null : templateId
}

async function deleteTemplate(t: ClassTemplate) {
  deletingTemplateId.value = t.id
  try {
    const resp = await staffFetch(`/api/staff/classes/templates/${t.id}/`, { method: 'DELETE' })
    const body = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(body, 'Could not delete that class.'))
      return
    }
    toast.success(body?.message || 'Class deleted.')
    pendingDeleteTemplateId.value = null
    if (expandedTemplateId.value === t.id) expandedTemplateId.value = null
    if (selectedSession.value?.template_id === t.id) selectedSession.value = null
    await loadTemplates()
    calendarRef.value?.reload()
  } catch (e) {
    toast.error(networkErrorMessage(e))
  } finally {
    deletingTemplateId.value = null
  }
}

function startEditSession(session: ClassSessionSummary, template: ClassTemplate) {
  openSessionDrawer({
    id: session.id,
    template_id: template.id,
    template_name: template.name,
    program: template.program,
    program_display: template.program_display,
    session_date: session.session_date,
    start_time: session.start_time,
    end_time: session.end_time,
    location: session.location,
    facilitator: session.facilitator,
    capacity: session.capacity,
    enrolled_count: session.enrolled_count,
    spots_remaining: session.spots_remaining,
    status: session.status,
  })
}

async function submitSessionEdit(templateId: number) {
  const sessionId = selectedSession.value?.id || editingSessionId.value
  if (!sessionId || savingSession.value) return
  savingSession.value = true
  try {
    const resp = await staffFetch(`/api/staff/classes/sessions/${sessionId}/`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(sessionForm),
    })
    const body = await resp.json().catch(() => null)
    if (!resp.ok) {
      toast.error(friendlyError(body, 'Could not update that session.'))
      return
    }
    toast.success(body?.message || 'Session updated.')
    if (selectedSession.value && body?.session && selectedSession.value.id === body.session.id) {
      selectedSession.value = { ...selectedSession.value, ...body.session }
      if (body.session.session_date) drawerDate.value = body.session.session_date
    }
    editingSessionId.value = null
    await Promise.all([loadSessions(templateId), loadTemplates()])
    calendarRef.value?.reload()
  } catch (e) {
    toast.error(networkErrorMessage(e))
  } finally {
    savingSession.value = false
  }
}

onMounted(loadTemplates)
</script>
