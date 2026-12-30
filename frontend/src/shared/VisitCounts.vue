<template>
  <div>
    <p class="total"><strong>{{ visits.total }}</strong> total {{ visits.total === 1 ? 'visit' : 'visits' }}</p>
    <dl>
      <div v-for="row in visits.months" :key="row.month">
        <dt>{{ monthName(row.month) }}</dt>
        <dd>{{ row.count }}</dd>
      </div>
    </dl>
  </div>
</template>

<script lang="ts">
export interface Visits {
  total: number
  months: Array<{ month: string; count: number }>
}
</script>

<script setup lang="ts">
defineProps<{ visits: Visits }>()

function monthName(month: string) {
  return new Date(`${month}-01T12:00:00`).toLocaleDateString('en-US', { month: 'long', year: 'numeric' })
}
</script>

<style scoped>
.total {
  margin: 0 0 0.5rem;
}

.total strong {
  font-size: 1.75rem;
}

dl {
  margin: 0;
  font-size: 0.9rem;
}

dl div {
  display: flex;
  justify-content: space-between;
  padding: 0.4rem 0;
  border-top: 1px solid #e7e5e4;
}

dd {
  margin: 0;
  font-weight: 600;
}
</style>
