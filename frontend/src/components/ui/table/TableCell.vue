<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{ class?: HTMLAttributes['class'] }>()
</script>

<template>
  <td :class="cn('h-12 px-3 py-2 align-middle first:pl-0 last:pr-0', props.class)"><slot /></td>
</template>
