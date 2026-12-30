<template>
  <ul v-if="credentials.length" class="certs">
    <li v-for="row in credentials" :key="row.id">
      <span>
        <strong>{{ row.name }}</strong>
        <small v-if="row.issuer || row.expires_on">
          {{ row.issuer }}<template v-if="row.issuer && row.expires_on">, </template>
          <template v-if="row.expires_on">good until {{ day(row.expires_on) }}</template>
        </small>
        <button v-if="row.has_file" class="btn" :aria-label="`Download ${row.name}`" @click="emit('download', row)">Download</button>
      </span>
      <span class="ver">✓ Verified by MHH</span>
    </li>
  </ul>
</template>

<script setup lang="ts">
import { day, type Credential } from './api'

defineProps<{ credentials: Credential[] }>()
const emit = defineEmits<{ download: [row: Credential] }>()
</script>

<style scoped>
.btn {
  margin-top: 0.5rem;
}
</style>
