<script setup lang="ts">
import { computed } from 'vue'
import { Bot } from '@lucide/vue'
import type { Robot } from '../../api/types'

// Left-pane robot selector shared by the robots / panel / menu editors,
// styled after the host dashboard's list surfaces (round icon chip, tinted
// selected state, 16px menu radius).
const props = defineProps<{
  robots: Robot[]
  selectedId: string
  label: string
  showPlatform?: boolean
  /** Custom item key (the robots page keys unsaved drafts client-side). */
  itemKey?: (robot: Robot) => string
}>()

const emit = defineEmits<{ 'update:selectedId': [id: string] }>()

function keyOf(robot: Robot): string {
  return props.itemKey ? props.itemKey(robot) : robot.id || robot.appid
}

const items = computed(() =>
  props.robots.map((robot) => ({ value: keyOf(robot), title: robot.name || robot.appid })),
)
</script>

<template>
  <aside class="qc-editor-list robot-selector">
    <div class="qc-editor-list-header">
      <div class="robot-selector-label">{{ label }}</div>
      <v-select
        class="qc-editor-select"
        :model-value="selectedId"
        :items="items"
        hide-details
        @update:model-value="emit('update:selectedId', $event)"
      />
    </div>
    <div class="robot-selector-items">
      <button
        v-for="robot in robots"
        :key="keyOf(robot)"
        type="button"
        class="robot-selector-item"
        :class="{ 'robot-selector-item--active': keyOf(robot) === selectedId }"
        :aria-pressed="keyOf(robot) === selectedId"
        @click="emit('update:selectedId', keyOf(robot))"
      >
        <span class="robot-selector-icon">
          <Bot :size="18" class="robot-selector-lucide-icon" />
        </span>
        <span class="robot-selector-text">
          <span class="robot-selector-name">{{ robot.name || robot.appid }}</span>
          <span class="robot-selector-meta">
            {{ robot.appid }}<template v-if="showPlatform && robot.platform"> · {{ robot.platform }}</template>
          </span>
        </span>
      </button>
    </div>
  </aside>
</template>

<style scoped>
.robot-selector-label {
  padding: 2px 4px 10px;
  color: rgba(var(--v-theme-on-surface), 0.62);
  font-size: 0.75rem;
  font-weight: 650;
  letter-spacing: 0.02em;
}

.robot-selector-items {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 0 12px 12px;
}

.robot-selector-item {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
  min-width: 0;
  padding: 10px 12px;
  border: 1px solid transparent;
  border-radius: var(--astrbot-radius-menu);
  background: transparent;
  color: rgb(var(--v-theme-on-surface));
  cursor: pointer;
  font: inherit;
  text-align: left;
  transition:
    background 0.15s ease,
    border-color 0.15s ease;
}

.robot-selector-item:hover {
  background: rgba(var(--v-theme-on-surface), 0.04);
}

.robot-selector-item--active,
.robot-selector-item--active:hover {
  border-color: rgba(var(--v-theme-primary), 0.32);
  background: rgba(var(--v-theme-primary), 0.08);
}

.robot-selector-icon {
  display: grid;
  flex-shrink: 0;
  place-items: center;
  width: 34px;
  height: 34px;
  border-radius: 50%;
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
}

.robot-selector-lucide-icon {
  stroke-width: 2;
}

.robot-selector-text {
  display: flex;
  flex-direction: column;
  min-width: 0;
}

.robot-selector-name {
  overflow: hidden;
  font-size: 0.875rem;
  font-weight: 600;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.robot-selector-meta {
  overflow: hidden;
  color: rgba(var(--v-theme-on-surface), 0.56);
  font-size: 0.75rem;
  line-height: 1.4;
  text-overflow: ellipsis;
  white-space: nowrap;
}

@media (max-width: 959.98px) {
  .robot-selector-items {
    display: none;
  }
}
</style>
