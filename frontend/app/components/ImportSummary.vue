<script setup lang="ts">
import type { ImportPreview } from '~/types'

const props = defineProps<{ preview: ImportPreview, removeMissing: boolean }>()

/** Long lists are cut short, as a file can have thousands of items. */
const SHOWN = 100

const nothingToDo = computed(() => {
  const { isNew, added, changed, otherChanges, missing } = props.preview
  return !isNew && !added.length && !changed.length && !otherChanges.length && !(props.removeMissing && missing.length)
})
defineExpose({ nothingToDo })
</script>

<template>
  <div>
    <h2>{{ preview.name }}</h2>
    <p class="muted">{{ preview.isNew ? 'This is a new collection.' : 'This updates a collection you already have.' }}</p>

    <p v-if="nothingToDo" class="counts">Nothing would change.</p>
    <p v-else class="counts">
      <strong>{{ preview.added.length }}</strong> new ·
      <strong>{{ preview.changed.length }}</strong> changed ·
      <strong>{{ preview.unchanged }}</strong> unchanged
      <template v-if="removeMissing && preview.missing.length"> · <strong>{{ preview.missing.length }}</strong> removed</template>
    </p>

    <details v-if="preview.changed.length" open>
      <summary>Changed items</summary>
      <ul>
        <li v-for="(item, i) in preview.changed.slice(0, SHOWN)" :key="i">
          <strong>{{ item.title }}</strong>
          <div v-for="change in item.changes" :key="change.label">
            {{ change.label }}: <del v-if="change.before">{{ change.before }}</del><span v-else class="muted">empty</span>
            → <ins v-if="change.after">{{ change.after }}</ins><span v-else class="muted">empty</span>
          </div>
        </li>
        <li v-if="preview.changed.length > SHOWN" class="muted">and {{ preview.changed.length - SHOWN }} more</li>
      </ul>
    </details>

    <details v-if="preview.otherChanges.length" open>
      <summary>Other changes</summary>
      <ul>
        <li v-for="(change, i) in preview.otherChanges.slice(0, SHOWN)" :key="i">{{ change }}</li>
      </ul>
    </details>

    <details v-if="preview.added.length">
      <summary>New items</summary>
      <p>{{ preview.added.slice(0, SHOWN).join(' · ') }}<template v-if="preview.added.length > SHOWN"> and {{ preview.added.length - SHOWN }} more</template></p>
    </details>

    <details v-if="preview.missing.length">
      <summary>{{ preview.missing.length }} in the app but not in this file</summary>
      <p>{{ preview.missing.slice(0, SHOWN).join(' · ') }}<template v-if="preview.missing.length > SHOWN"> and {{ preview.missing.length - SHOWN }} more</template></p>
    </details>
  </div>
</template>

<style scoped>
.counts {
  margin: 1rem 0;
}

details {
  padding: 0.6rem 0;
  border-top: 1px solid var(--border);
  overflow-wrap: anywhere;
}

summary {
  cursor: pointer;
}

ul {
  margin: 0.5rem 0 0;
  padding: 0;
  list-style: none;
}

li {
  padding: 0.3rem 0;
}

details p {
  margin-top: 0.5rem;
}

del {
  color: var(--wrong);
}

ins {
  color: var(--right);
  text-decoration: none;
}
</style>
