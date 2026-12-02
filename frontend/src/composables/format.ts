import { useI18n } from 'vue-i18n'

/** Locale-aware date/time helpers. */
export function useFormat() {
  const { locale, t } = useI18n()
  const tag = () => (locale.value === 'zh' ? 'zh-CN' : 'en-GB')

  function time(iso: string | null | undefined): string {
    if (!iso) return ''
    return new Date(iso).toLocaleTimeString(tag(), { hour: '2-digit', minute: '2-digit' })
  }

  function dateTime(iso: string | null | undefined): string {
    if (!iso) return ''
    const d = new Date(iso)
    const today = new Date()
    const sameDay = d.toDateString() === today.toDateString()
    const day = sameDay
      ? new Intl.RelativeTimeFormat(tag(), { numeric: 'auto' }).format(0, 'day')
      : d.toLocaleDateString(tag(), { weekday: 'short', day: 'numeric', month: 'short' })
    return `${day} ${time(iso)}`
  }

  function minutesBetween(a: string | null | undefined, b: string | null | undefined): number {
    if (!a || !b) return 0
    return Math.max(0, Math.round((new Date(b).getTime() - new Date(a).getTime()) / 60000))
  }

  function minutesAgo(iso: string | null | undefined): number {
    if (!iso) return 0
    return Math.max(0, Math.round((Date.now() - new Date(iso).getTime()) / 60000))
  }

  /** "45 分钟", or "1 小时 15 分钟" / "1 h 15 min" from an hour up. */
  function duration(minutes: number): string {
    const total = Math.max(0, Math.round(minutes))
    if (total < 60) return t('units.minutes', { n: total })
    const h = Math.floor(total / 60)
    const m = total % 60
    return m ? t('units.hoursMinutes', { h, m }) : t('units.hours', { h })
  }

  return { time, dateTime, minutesBetween, minutesAgo, duration }
}
