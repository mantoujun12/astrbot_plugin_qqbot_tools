/**
 * Snackbar state shared by the pages that report save/load feedback.
 * Each caller gets its own refs, so views do not overwrite each other.
 */

import { ref } from 'vue'

export function useSnackbar() {
  const visible = ref(false)
  const text = ref('')
  const color = ref('success')

  function notify(message: string, nextColor = 'success'): void {
    text.value = message
    color.value = nextColor
    visible.value = true
  }

  return { visible, text, color, notify }
}
