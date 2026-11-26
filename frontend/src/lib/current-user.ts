import { api } from '@/lib/api'

export interface CurrentUser {
  user_id: string
  name: string | null
  avatar_ink: string | null
  avatar_subject: string | null
  profile_status: 'available' | 'not_found' | 'unavailable'
}

/** The backend identifies the caller from the private Astrict gateway. */
export function getCurrentUser(): Promise<CurrentUser> {
  return api<CurrentUser>('/api/me', { cache: 'no-store' })
}
