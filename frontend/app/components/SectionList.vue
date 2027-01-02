<script setup lang="ts">
import type { SectionSummary } from '~/types'

defineProps<{ collection: string, sections: SectionSummary[] }>()
</script>

<template>
  <ul>
    <li v-for="section in sections" :key="section.path">
      <NuxtLink
        v-if="section.questionCount"
        :to="{ path: `/study/${collection}`, query: { section: section.path } }"
      >
        <span>{{ section.name }}</span>
        <span class="muted count">{{ describeWaiting(section.waiting) }}</span>
      </NuxtLink>
      <span v-else class="empty muted">{{ section.name }}</span>
      <SectionList
        v-if="section.children.length"
        :collection="collection"
        :sections="section.children"
      />
    </li>
  </ul>
</template>

<style scoped>
ul {
  margin: 0;
  padding: 0;
  list-style: none;
}

ul ul {
  margin-left: 0.5rem;
  padding-left: 0.75rem;
  border-left: 1px solid var(--border);
}

a,
.empty {
  display: flex;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.6rem 0.5rem;
  border-radius: 0.4rem;
  text-decoration: none;
}

.count {
  flex: none;
}

a:hover {
  background: var(--bg);
}
</style>
