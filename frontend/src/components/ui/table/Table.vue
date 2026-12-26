<script setup lang="ts">
import type { HTMLAttributes } from 'vue'
import { cn } from '@/lib/utils'

const props = defineProps<{ class?: HTMLAttributes['class'] }>()
</script>

<template>
  <!-- On phones, prefer a list with two lines per row over sideways scrolling. -->
  <div class="relative w-full overflow-x-auto">
    <table :class="cn('w-full border-collapse text-left text-sm', props.class)"><slot /></table>
  </div>
</template>
