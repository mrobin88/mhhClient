<template>
  <div>
    <label>{{ label }}
      <span class="adder">
        <input v-model="draft" type="text" maxlength="40" :placeholder="placeholder" @keydown.enter.prevent="add" />
        <button type="button" class="btn" @click="add">Add</button>
      </span>
    </label>
    <ul class="tags">
      <li v-for="(tag, i) in tags" :key="tag">{{ tag }}<button type="button" :aria-label="`Remove ${tag}`" @click="tags.splice(i, 1)">×</button></li>
    </ul>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

defineProps<{ label: string; placeholder: string }>()
const tags = defineModel<string[]>({ required: true })
const draft = ref('')

function add() {
  // Commas work too, so a list can be typed or pasted at once.
  for (const item of draft.value.split(',').map((x) => x.trim()).filter(Boolean)) {
    if (!tags.value.some((tag) => tag.toLowerCase() === item.toLowerCase())) tags.value.push(item)
  }
  draft.value = ''
}
defineExpose({ add })
</script>
