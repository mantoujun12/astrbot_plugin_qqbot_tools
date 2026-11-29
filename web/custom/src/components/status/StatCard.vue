<script setup lang="ts">
// Host-style overview card (dashboard-shell.css): 34px icon chip on top,
// then label / value / note.
defineProps<{
  label: string
  value: string | number
  note?: string
  icon?: string
}>()
</script>

<template>
  <div class="dashboard-card dashboard-overview-card">
    <div v-if="icon" class="dashboard-card-icon">
      <v-icon :icon="icon" size="20" />
    </div>
    <div class="dashboard-card-label">{{ label }}</div>
    <div class="dashboard-card-value">{{ value }}</div>
    <div v-if="note" class="dashboard-card-note">{{ note }}</div>
  </div>
</template>
