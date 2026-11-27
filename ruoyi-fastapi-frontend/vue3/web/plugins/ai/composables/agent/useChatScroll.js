import { nextTick, ref } from 'vue'

/**
 * 会话滚动管理：流式输出时保持贴底，用户上滚后暂停自动跟随。
 * @param {{ threshold?: number }} [options]
 */
export function useChatScroll(options = {}) {
  const threshold = options.threshold ?? 96
  const containerRef = ref(null)
  const atBottom = ref(true)
  const autoScroll = ref(true)
  let frame = 0

  const distanceToBottom = () => {
    const element = containerRef.value
    if (!element) {
      return 0
    }
    return element.scrollHeight - element.scrollTop - element.clientHeight
  }

  const onScroll = () => {
    const distance = distanceToBottom()
    atBottom.value = distance < threshold
    autoScroll.value = atBottom.value
  }

  const scrollToBottom = (behavior = 'auto', force = false) => {
    if (!force && !autoScroll.value) {
      return
    }
    if (force) {
      autoScroll.value = true
      atBottom.value = true
    }
    if (frame) {
      cancelAnimationFrame(frame)
    }
    nextTick(() => {
      frame = requestAnimationFrame(() => {
        frame = 0
        const element = containerRef.value
        if (!element) {
          return
        }
        element.scrollTo({ top: element.scrollHeight, behavior })
      })
    })
  }

  const scrollToBlock = (blockId) => {
    const container = containerRef.value
    if (!container || !blockId) {
      return
    }
    const escaped =
      typeof CSS !== 'undefined' && CSS.escape ? CSS.escape(String(blockId)) : String(blockId)
    const target = container.querySelector(`[data-block-id="${escaped}"]`)
    if (!target) {
      return
    }
    autoScroll.value = false
    target.scrollIntoView({ behavior: 'smooth', block: 'center' })
  }

  const reset = () => {
    atBottom.value = true
    autoScroll.value = true
    scrollToBottom('auto', true)
  }

  return {
    containerRef,
    atBottom,
    autoScroll,
    onScroll,
    scrollToBottom,
    scrollToBlock,
    reset,
  }
}
