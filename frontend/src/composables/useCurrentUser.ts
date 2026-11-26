import { onMounted, ref } from 'vue'
import { getCurrentUser, type CurrentUser } from '@/lib/current-user'

/** Loads the current gateway user and lets a view retry a failed request. */
export function useCurrentUser() {
  const user = ref<CurrentUser | null>(null)
  const loading = ref(true)
  const error = ref(false)
  async function refreshUser() {
    loading.value = true
    error.value = false
    try {
      user.value = await getCurrentUser()
      error.value = user.value.profile_status === 'unavailable'
    } catch {
      user.value = null
      error.value = true
    } finally {
      loading.value = false
    }
  }
  onMounted(refreshUser)
  return { user, loading, error, refreshUser }
}
