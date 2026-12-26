<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AppHeader from '@/components/AppHeader.vue'
import MemberManagement from '@/components/MemberManagement.vue'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import { api } from '@/lib/api'

// An example page to replace. Run `astrict design` before you design yours.
const status = ref<'checking' | 'connected' | 'unavailable'>('checking')
async function refresh() {
  status.value = 'checking'
  try {
    const result = await api<{ ok: boolean }>('/api/health')
    status.value = result.ok ? 'connected' : 'unavailable'
  } catch { status.value = 'unavailable' }
}
onMounted(refresh)
</script>

<template>
  <AppHeader><span class="font-semibold">Your app</span></AppHeader>
  <main id="main" class="mx-auto grid max-w-6xl gap-12 px-4 py-10 sm:px-8 sm:py-14">
    <div class="grid max-w-prose gap-4">
      <h1 class="text-3xl font-semibold tracking-tight">This page is yours to replace</h1>
      <p class="leading-7 text-muted-foreground">Sign-in, the API and member access already work. The README explains each part.</p>
    </div>
    <section class="grid gap-4 border-t border-border pt-6" aria-labelledby="status-heading">
      <h2 id="status-heading" class="text-xl font-semibold">API</h2>
      <div class="flex flex-wrap items-center gap-3 text-sm">
        <span role="status">
          <Badge v-if="status === 'connected'" variant="success">Connected</Badge>
          <Badge v-else-if="status === 'unavailable'" variant="destructive">Unavailable</Badge>
          <Badge v-else>Checking…</Badge>
        </span>
        <p v-if="status === 'unavailable'">Check that the API service is running, then try again.</p>
        <Button size="sm" variant="outline" :disabled="status === 'checking'" @click="refresh">Check again</Button>
        <a class="text-link underline underline-offset-4" href="/api/docs">Read the API docs</a>
      </div>
    </section>
    <MemberManagement />
  </main>
</template>
