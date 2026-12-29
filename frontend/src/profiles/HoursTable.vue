<template>
  <p v-if="!Object.keys(hours).length" class="note">Hours not added yet.</p>
  <table v-else class="hours">
    <tbody>
      <tr v-for="[key, label] in DAYS" :key="key" :class="{ none: !hours[key] }">
        <th scope="row">{{ label }}</th>
        <td>{{ hours[key]?.map(range).join(', ') ?? 'Not available' }}</td>
      </tr>
    </tbody>
  </table>
</template>

<script setup lang="ts">
import { DAYS, range, type Hours } from './hours'

defineProps<{ hours: Hours }>()
</script>
