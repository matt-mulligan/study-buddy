<script setup lang="ts">
import type { Phrase } from '~/types'

defineProps<{ text: Phrase[] }>()
</script>

<template>
  <p><span v-for="(phrase, i) in text" :key="i" :lang="phrase.lang">{{ phrase.text }}</span></p>
</template>

<style scoped>
p {
  min-width: 0;
  white-space: pre-wrap;
}
</style>
