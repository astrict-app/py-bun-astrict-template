<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{ class?: HTMLAttributes['class'] }>()
</script>

<template>
  <th scope="col" :class="cn('h-10 whitespace-nowrap px-3 align-middle font-medium first:pl-0 last:pr-0', props.class)"><slot /></th>
</template>
