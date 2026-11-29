<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { Button } from '@/components/ui/button'
import UserAvatar from '@/components/UserAvatar.vue'
import MemberManagement from '@/components/MemberManagement.vue'
import { useCurrentUser } from '@/composables/useCurrentUser'
import { api } from '@/lib/api'

const status = ref('Checking connection…')
const { user, loading, error, refreshUser } = useCurrentUser()
async function refresh() {
  status.value = 'Checking connection…'
  try {
    const result = await api<{ok: boolean}>('/api/health')
    status.value = result.ok ? 'API connected' : 'API unavailable'
  } catch { status.value = 'API unavailable. Check the service and try again.' }
}
onMounted(refresh)
</script>

<template>
  <main class="mx-auto flex min-h-screen max-w-5xl flex-col px-6 py-10 sm:px-10">
    <header class="flex items-center justify-between border-b border-border pb-6">
      <span class="text-sm font-semibold tracking-wide">ASTRICT / STARTER</span>
      <div class="flex items-center gap-3">
        <div class="text-right text-sm leading-5" aria-live="polite">
          <p class="font-medium">{{ user?.name || 'Signed-in user' }}</p>
          <p v-if="loading" class="text-muted-foreground">Loading profile…</p>
          <button v-else-if="error" type="button" class="cursor-pointer text-muted-foreground underline underline-offset-2 hover:text-foreground focus-visible:outline-2 focus-visible:outline-ring" @click="refreshUser">Retry profile</button>
          <p v-else class="text-muted-foreground">Your account</p>
        </div>
        <UserAvatar :user="user" />
      </div>
    </header>
    <section class="grid flex-1 content-center gap-8 py-16 md:grid-cols-2 md:items-center">
      <div class="flex flex-col items-start gap-5">
        <p class="text-sm font-semibold uppercase tracking-widest text-muted-foreground">Your starting point</p>
        <h1 class="text-balance text-4xl font-semibold tracking-tight sm:text-5xl">Build something useful.</h1>
        <p class="max-w-prose text-base leading-7 text-muted-foreground">A Vue frontend and Python API, ready to connect to your Astrict project. Start with the README and make it your own.</p>
        <Button as-child><a href="/api/docs">Explore the API</a></Button>
      </div>
      <div class="rounded-lg border border-border bg-background p-6 shadow-sm">
        <p class="text-sm font-medium">Service status</p>
        <p class="mt-4 text-lg font-semibold" role="status">{{ status }}</p>
        <p class="mt-3 text-sm leading-6 text-muted-foreground">Your app connects through the Astrict gateway.</p>
        <Button class="mt-6" variant="outline" @click="refresh">Check again</Button>
      </div>
    </section>
    <MemberManagement />
    <footer class="border-t border-border pt-6 text-sm text-muted-foreground">Vue · FastAPI · Astrict</footer>
  </main>
</template>
