<template>
  <header class="site" :class="role">
    <div>
      <a href="#" class="brand">
        <img :src="role === 'employer' ? '/mhh-logo.png' : '/mhh-logo-dark.png'" alt="Mission Hiring Hall" />
        <span v-if="role === 'employer'">For employers</span>
      </a>
      <nav aria-label="Main">
        <a v-for="[key, label, count] in tabs" :key="key" :href="`#${key}`" :aria-current="current === key ? 'page' : undefined">
          {{ label }}<span v-if="count" class="count-dot">{{ count }}<span class="vh"> new</span></span>
        </a>
        <button type="button" @click="$emit('signOut')">Sign out</button>
      </nav>
    </div>
  </header>
</template>

<script setup lang="ts">
import type { Role } from './api'

defineProps<{ role: Role; tabs: [string, string, number?][]; current: string }>()
defineEmits<{ signOut: [] }>()
</script>
