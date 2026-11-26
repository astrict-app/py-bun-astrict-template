<script setup lang="ts">
import { computed, useId } from 'vue'
import { UserRound } from 'lucide-vue-next'
import { avatarColorFor, svg } from '@/lib/ink-seal'
import type { CurrentUser } from '@/lib/current-user'

const props = defineProps<{ user: CurrentUser | null }>()
const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '-')
// The seal generator hashes the subject and validates the color before emitting SVG.
const seal = computed(() => props.user?.avatar_subject
  ? svg(props.user.avatar_subject, avatarColorFor(props.user.avatar_ink), { size: 40, uid, texture: false, decorative: true })
  : '')
</script>

<template>
  <span v-if="seal" class="inline-flex size-10 shrink-0 overflow-hidden rounded-full" aria-hidden="true" v-html="seal" />
  <span v-else class="inline-flex size-10 shrink-0 items-center justify-center rounded-full bg-secondary text-secondary-foreground" aria-hidden="true">
    <UserRound class="size-5" />
  </span>
</template>
