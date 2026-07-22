<script setup lang="ts">
defineProps<{ eyebrow: string; title: string; description: string }>()
</script>

<template>
  <section class="page-heading">
    <div><span class="eyebrow">{{ eyebrow }}</span><h2>{{ title }}</h2><p>{{ description }}</p></div>
    <div class="page-heading-actions"><slot /></div>
  </section>
</template>
