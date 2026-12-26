<script setup lang="ts">
import UserAvatar from '@/components/UserAvatar.vue'
import { useCurrentUser } from '@/composables/useCurrentUser'

// Put the logo or app name in the default slot and navigation in "nav".
// Keep the account: this app is behind Astrict sign-in.
const { user, loading, error, refreshUser } = useCurrentUser()
</script>

<template>
  <a href="#main" class="sr-only z-50 rounded-md bg-primary px-4 py-3 text-primary-foreground focus:not-sr-only focus:fixed focus:left-4 focus:top-4">Skip to content</a>
  <header class="border-b border-border">
    <div class="mx-auto flex min-h-16 max-w-6xl flex-wrap items-center justify-between gap-x-6 gap-y-2 px-4 py-2 sm:px-8">
      <slot />
      <slot name="nav" />
      <div class="flex min-w-0 items-center gap-3 text-sm" aria-live="polite">
        <button v-if="error" type="button" class="min-h-11 cursor-pointer text-link underline underline-offset-4" @click="refreshUser">Retry profile</button>
        <span v-else class="hidden truncate sm:block">{{ loading ? 'Loading profile…' : user?.name || 'Signed in' }}</span>
        <UserAvatar :user="user" />
      </div>
    </div>
  </header>
</template>
