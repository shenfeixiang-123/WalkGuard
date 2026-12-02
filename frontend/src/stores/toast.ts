import { defineStore } from 'pinia'
import { ref } from 'vue'

export const useToastStore = defineStore('toast', () => {
  const message = ref('')
  let timer: ReturnType<typeof setTimeout> | undefined

  function show(text: string, ms = 2600) {
    message.value = text
    clearTimeout(timer)
    timer = setTimeout(() => (message.value = ''), ms)
  }

  return { message, show }
})
