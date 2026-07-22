<script setup lang="ts">
import type { Component } from 'vue'

defineProps<{ label: string; value: string; meta: string; tone?: 'red' | 'green' | 'gold'; icon: Component }>()
</script>

<template>
  <article :class="['metric-card', `tone-${tone || 'green'}`]">
    <div class="metric-icon"><component :is="icon" :size="19" /></div>
    <span>{{ label }}</span><strong>{{ value }}</strong><small>{{ meta }}</small>
  </article>
</template>
