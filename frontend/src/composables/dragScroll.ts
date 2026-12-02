import type { Directive } from 'vue'

/**
 * v-drag-scroll: a horizontal strip you can drag with the mouse or scroll with a normal
 * (vertical) wheel/trackpad gesture, without a visible scrollbar. Touch scrolling is native.
 */
type State = { down: boolean; startX: number; startLeft: number; moved: boolean; cleanup: () => void }
const states = new WeakMap<HTMLElement, State>()

export const vDragScroll: Directive<HTMLElement> = {
  mounted(el) {
    const s: State = { down: false, startX: 0, startLeft: 0, moved: false, cleanup: () => {} }

    const onDown = (e: PointerEvent) => {
      if (e.pointerType !== 'mouse' || e.button !== 0) return // touch & pen scroll natively
      s.down = true
      s.moved = false
      s.startX = e.clientX
      s.startLeft = el.scrollLeft
    }
    const onMove = (e: PointerEvent) => {
      if (!s.down) return
      const dx = e.clientX - s.startX
      if (!s.moved && Math.abs(dx) < 4) return
      if (!s.moved) {
        s.moved = true
        el.setPointerCapture(e.pointerId)
        el.classList.add('is-dragging')
      }
      el.scrollLeft = s.startLeft - dx
    }
    const onUp = (e: PointerEvent) => {
      if (!s.down) return
      s.down = false
      if (s.moved) {
        el.releasePointerCapture?.(e.pointerId)
        el.classList.remove('is-dragging')
      }
    }
    // Swallow the click that ends a drag so nothing underneath gets "tapped".
    const onClick = (e: MouseEvent) => {
      if (s.moved) {
        e.preventDefault()
        e.stopPropagation()
        s.moved = false
      }
    }
    // A plain mouse wheel only scrolls vertically: turn it sideways while over the strip.
    const onWheel = (e: WheelEvent) => {
      if (Math.abs(e.deltaY) <= Math.abs(e.deltaX)) return
      const max = el.scrollWidth - el.clientWidth
      if (max <= 0) return
      const next = Math.min(max, Math.max(0, el.scrollLeft + e.deltaY))
      if (next === el.scrollLeft) return // at an end: let the page scroll instead
      e.preventDefault()
      el.scrollLeft = next
    }

    el.addEventListener('pointerdown', onDown)
    el.addEventListener('pointermove', onMove)
    el.addEventListener('pointerup', onUp)
    el.addEventListener('pointercancel', onUp)
    el.addEventListener('click', onClick, true)
    el.addEventListener('wheel', onWheel, { passive: false })
    el.classList.add('drag-scroll')
    s.cleanup = () => {
      el.removeEventListener('pointerdown', onDown)
      el.removeEventListener('pointermove', onMove)
      el.removeEventListener('pointerup', onUp)
      el.removeEventListener('pointercancel', onUp)
      el.removeEventListener('click', onClick, true)
      el.removeEventListener('wheel', onWheel)
    }
    states.set(el, s)
  },
  unmounted(el) {
    states.get(el)?.cleanup()
    states.delete(el)
  },
}
