<template>
  <div id="client-visits" class="staff-card p-4 space-y-3">
    <div class="staff-panel-header">
      <span class="material-symbols-outlined" aria-hidden="true">calendar_month</span>
      <h3>Visits</h3>
      <StaffTip text="Days they checked in at the front door. Clients see these counts on their card page too, but never case notes." />
    </div>
    <p v-if="loading" class="text-sm text-stone-500">Loading visits…</p>
    <VisitCounts v-else-if="visits" :visits="visits" />
    <p v-else class="text-sm text-stone-500">Could not load visits.</p>
  </div>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { staffFetch } from '../api'
import VisitCounts, { type Visits } from '../../shared/VisitCounts.vue'
import StaffTip from './StaffTip.vue'

const props = defineProps<{ clientId: number }>()
const loading = ref(true)
const visits = ref<Visits | null>(null)

onMounted(async () => {
  try {
    const response = await staffFetch(`/api/staff/clients/${props.clientId}/visits/`)
    if (response.ok) visits.value = await response.json()
  } catch {
    // The box says it could not load.
  } finally {
    loading.value = false
  }
})
</script>
