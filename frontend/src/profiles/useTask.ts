import { ref } from 'vue'
import { SignedOut } from './api'

/** Runs one thing at a time, and keeps the message to show when it works or fails. */
export function useTask(onSignedOut: () => void) {
  const busy = ref(false)
  const problem = ref('')
  const done = ref('')
  async function attempt(task: () => Promise<void>) {
    busy.value = true
    problem.value = done.value = ''
    try {
      await task()
      return true
    } catch (error) {
      if (error instanceof SignedOut) onSignedOut()
      problem.value = (error as Error).message
      return false
    } finally {
      busy.value = false
    }
  }
  return { busy, problem, done, attempt }
}
