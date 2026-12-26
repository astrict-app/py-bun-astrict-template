<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { ref } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{ class?: HTMLAttributes['class'] }>()
const value = defineModel<string | number>()
const input = ref<HTMLInputElement | null>(null)
defineExpose({ focus: () => input.value?.focus() })
</script>

<template>
  <!-- 16 px text on phones, or iOS zooms in when the field gets focus. -->
  <input
    ref="input"
    v-model="value"
    :class="cn('h-11 w-full min-w-0 rounded-md border border-input bg-background px-3 text-base placeholder:text-muted-foreground disabled:cursor-not-allowed disabled:opacity-60 aria-invalid:border-destructive sm:h-10 sm:text-sm', props.class)"
  >
</template>
