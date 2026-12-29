<template>
  <div>
    <label class="name">Your full name
      <input v-model="model.signer_name" type="text" maxlength="50" autocomplete="name" required class="staff-input" />
    </label>
    <template v-if="!model.sign_typed">
      <p class="hint">Sign with your finger or mouse.</p>
      <canvas ref="canvas" width="1000" height="300" aria-label="Signature box" @pointerdown="start" @pointermove="move" @pointerup="stop" @pointercancel="stop"></canvas>
      <button v-if="model.signature" type="button" class="clear" @click="clear">Clear and sign again</button>
    </template>
    <label class="typed"><input v-model="model.sign_typed" type="checkbox" @change="model.signature = ''" />Use my typed name as my signature instead</label>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'

export interface Signature { signer_name: string; signature: string; sign_typed: boolean }

const model = defineModel<Signature>({ required: true })
const canvas = ref<HTMLCanvasElement | null>(null)
let drawing = false

function point(event: PointerEvent): [number, number] {
  const box = canvas.value!.getBoundingClientRect()
  return [((event.clientX - box.left) / box.width) * 1000, ((event.clientY - box.top) / box.height) * 300]
}

function start(event: PointerEvent) {
  const pen = canvas.value!.getContext('2d')!
  canvas.value!.setPointerCapture(event.pointerId)
  drawing = true
  pen.lineWidth = 7
  pen.lineCap = pen.lineJoin = 'round'
  pen.strokeStyle = '#14143c'
  pen.beginPath()
  pen.moveTo(...point(event))
}

function move(event: PointerEvent) {
  if (!drawing) return
  const pen = canvas.value!.getContext('2d')!
  pen.lineTo(...point(event))
  pen.stroke()
}

function stop() {
  if (!drawing) return
  drawing = false
  model.value.signature = canvas.value!.toDataURL('image/png')
}

function clear() {
  canvas.value!.getContext('2d')!.clearRect(0, 0, 1000, 300)
  model.value.signature = ''
}
</script>

<style scoped>
canvas {
  display: block;
  width: 100%;
  aspect-ratio: 10 / 3;
  border: 1.5px dashed #6f6a62;
  border-radius: 9px;
  background: #fff;
  touch-action: none;
  cursor: crosshair;
}
.name {
  display: block;
  font-weight: 600;
  font-size: 0.9rem;
  margin-bottom: 0.6rem;
}
.hint {
  font-size: 0.9rem;
  margin: 0 0 0.3rem;
}
.clear {
  background: none;
  border: 0;
  padding: 0.5rem 0;
  font-weight: 600;
  text-decoration: underline;
}
.typed {
  display: flex;
  gap: 0.6rem;
  align-items: center;
  font-weight: 400;
  font-size: 0.95rem;
  padding: 0.5rem 0;
}
.typed input {
  width: 1.2rem;
  height: 1.2rem;
  margin: 0;
}
</style>
