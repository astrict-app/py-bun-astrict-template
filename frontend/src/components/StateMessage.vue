<script setup lang="ts">
import type { Component } from 'vue'

/**
 * Says why there is nothing here and what to do next: an empty list, no
 * search results, or a failed request. Put the next step in the slot.
 */
withDefaults(defineProps<{ title: string, description?: string, icon?: Component, kind?: 'empty' | 'error' }>(), { kind: 'empty' })
</script>

<template>
  <div class="flex flex-col items-start gap-3 py-8" :role="kind === 'error' ? 'alert' : 'status'">
    <component :is="icon" v-if="icon" class="size-6" :class="kind === 'error' ? 'text-destructive' : 'text-muted-foreground'" aria-hidden="true" />
    <div class="grid max-w-prose gap-1">
      <p class="font-medium">{{ title }}</p>
      <p v-if="description" class="text-sm leading-6 text-muted-foreground">{{ description }}</p>
    </div>
    <slot />
  </div>
</template>
