import { onScopeDispose, ref, watch, type Ref } from 'vue'

/**
 * Current playback second of a YouTube embed (needs `enablejsapi=1` and `origin` in its URL).
 * The embed reports its state through postMessage once a page says it is listening; this keeps
 * the last reported time so a song can continue in another player from the same point.
 */
export function useEmbedTime(iframe: Ref<HTMLIFrameElement | null | undefined>) {
  const time = ref(0)
  function listen() {
    try {
      iframe.value?.contentWindow?.postMessage(
        JSON.stringify({ event: 'listening', id: 1, channel: 'widget' }),
        'https://www.youtube.com',
      )
    } catch {
      // The embed may not be ready yet; the next load event tries again.
    }
  }
  function onMessage(event: MessageEvent) {
    if (event.origin !== 'https://www.youtube.com' || event.source !== iframe.value?.contentWindow)
      return
    try {
      const data = typeof event.data === 'string' ? JSON.parse(event.data) : event.data
      const current = data?.info?.currentTime
      if (typeof current === 'number' && Number.isFinite(current)) time.value = current
    } catch {
      // Ignore messages that are not the embed's JSON state.
    }
  }
  window.addEventListener('message', onMessage)
  watch(iframe, (element, _, onCleanup) => {
    time.value = 0
    if (!element) return
    element.addEventListener('load', listen)
    onCleanup(() => element.removeEventListener('load', listen))
  })
  onScopeDispose(() => window.removeEventListener('message', onMessage))
  return { time, reset: () => (time.value = 0) }
}
