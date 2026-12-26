<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { X } from 'lucide-vue-next'
import { DialogClose, DialogContent, DialogDescription, DialogOverlay, DialogPortal, DialogTitle } from 'reka-ui'
import { cn } from '@/lib/utils'

const props = defineProps<{ title: string, description?: string, class?: HTMLAttributes['class'] }>()
</script>

<template>
  <DialogPortal>
    <DialogOverlay class="fixed inset-0 z-50 bg-black/45 transition-opacity duration-200 starting:opacity-0" />
    <!-- A sheet at the bottom on phones, centered on larger screens. -->
    <DialogContent
      v-bind="description ? {} : { 'aria-describedby': undefined }"
      :class="cn('fixed inset-x-0 bottom-0 z-50 grid max-h-[90dvh] gap-5 overflow-y-auto rounded-t-xl border border-border bg-popover p-6 text-popover-foreground shadow-lg transition duration-200 ease-out starting:translate-y-4 starting:opacity-0 sm:inset-0 sm:m-auto sm:h-fit sm:w-full sm:max-w-lg sm:rounded-xl', props.class)"
    >
      <div class="grid gap-1 pr-10">
        <DialogTitle class="text-lg font-semibold">{{ title }}</DialogTitle>
        <DialogDescription v-if="description" class="text-sm leading-6 text-muted-foreground">{{ description }}</DialogDescription>
      </div>
      <slot />
      <DialogClose class="absolute right-3 top-3 grid size-11 cursor-pointer place-items-center rounded-md hover:bg-accent" aria-label="Close">
        <X class="size-4" aria-hidden="true" />
      </DialogClose>
    </DialogContent>
  </DialogPortal>
</template>
