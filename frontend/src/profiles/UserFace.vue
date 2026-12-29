<template>
  <img v-if="photo && !broken" class="face" :class="{ big }" :src="photo" :alt="`Photo of ${name}`" @error="broken = true" />
  <span v-else class="face" :class="{ big }" aria-hidden="true">{{ initials }}</span>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'

const props = defineProps<{ name: string; photo?: string; big?: boolean }>()
const broken = ref(false)
watch(() => props.photo, () => (broken.value = false))
const initials = computed(() => props.name.split(' ').map((part) => part[0]).filter(Boolean).slice(0, 2).join('').toUpperCase())
</script>
