<template>
  <div class="btns">
    <button class="btn main" :disabled="busy">Save</button>
    <button type="button" class="btn" @click="$emit('cancel')">Cancel</button>
  </div>
</template>

<script setup lang="ts">
defineProps<{ busy: boolean }>()
defineEmits<{ cancel: [] }>()
</script>
