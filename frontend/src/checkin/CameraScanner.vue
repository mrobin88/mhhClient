<template>
  <div class="camera">
    <video v-show="!problem" ref="video" autoplay muted playsinline />
    <p role="status">{{ problem || 'Hold your barcode up to the camera.' }}</p>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'

// Built into Chrome, but not in TypeScript's list of browser features yet.
interface Detector {
  detect(source: HTMLVideoElement): Promise<Array<{ rawValue: string }>>
}
interface DetectorClass {
  new (options: { formats: string[] }): Detector
  getSupportedFormats(): Promise<string[]>
}

const LOOK_EVERY_MS = 200
// A card still being held up is not scanned again until it has been away this long.
const AWAY_MS = 2000

const props = defineProps<{ paused: boolean }>()
const emit = defineEmits<{ code: [code: string] }>()
const video = ref<HTMLVideoElement | null>(null)
const problem = ref('')
let stream: MediaStream | undefined
let timer: ReturnType<typeof setTimeout> | undefined
let stopped = false
let lastCode = ''
let lastSeenAt = 0

async function look(detector: Detector) {
  if (stopped) return
  if (video.value && !props.paused) {
    const found = await detector.detect(video.value).catch(() => [])
    const code = found.map((item) => item.rawValue).find((value) => /^MHH\d{12}$/.test(value))
    if (code && !stopped && !props.paused) {
      const isNew = code !== lastCode || Date.now() - lastSeenAt > AWAY_MS
      lastCode = code
      lastSeenAt = Date.now()
      if (isNew) emit('code', code)
    }
  }
  if (!stopped) timer = setTimeout(() => look(detector), LOOK_EVERY_MS)
}

onMounted(async () => {
  const BarcodeDetector = (window as unknown as { BarcodeDetector?: DetectorClass }).BarcodeDetector
  const formats = (await BarcodeDetector?.getSupportedFormats().catch(() => [])) ?? []
  if (!BarcodeDetector || !formats.includes('code_128')) {
    problem.value = 'This browser cannot read barcodes with the camera. Use Chrome on a Mac.'
    return
  }
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { width: { ideal: 1920 }, height: { ideal: 1080 } } })
  } catch {
    problem.value = 'The camera is off or blocked. Allow it for this page, then refresh.'
    return
  }
  if (stopped || !video.value) {
    stream.getTracks().forEach((track) => track.stop())
    return
  }
  video.value.srcObject = stream
  look(new BarcodeDetector({ formats: ['code_128'] }))
})

onBeforeUnmount(() => {
  stopped = true
  clearTimeout(timer)
  stream?.getTracks().forEach((track) => track.stop())
})
</script>

<style scoped>
.camera {
  margin-bottom: 1rem;
  text-align: center;
}

.camera video {
  display: block;
  width: 100%;
  aspect-ratio: 16 / 9;
  object-fit: cover;
  border-radius: 0.85rem;
  background: #1c1917;
  /* Like a mirror, so moving the card feels natural. */
  transform: scaleX(-1);
}

.camera p {
  margin: 0.5rem 0 0;
  font-size: 0.9rem;
  color: #57534e;
}
</style>
