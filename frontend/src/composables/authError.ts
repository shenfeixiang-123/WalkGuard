import { useI18n } from 'vue-i18n'
import { ApiError } from '@/api/client'

/** Turn a failed sign-in / sign-up call into a friendly, translated message. */
export function useAuthError() {
  const { t } = useI18n()
  return (err: unknown): string => {
    if (!(err instanceof ApiError)) return t('auth.invalid')
    if (err.status === 0) return t('welcome.serverDown')
    if (err.status === 401) return t('auth.wrong')
    if (err.status === 429) return t('auth.tooMany')
    if (err.status === 409) return t('auth.exists')
    return t('auth.invalid')
  }
}
