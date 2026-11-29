<script setup lang="ts">
defineProps<{
  label: string
  value: string | number
  note?: string
  icon?: string
}>()
</script>

<template>
  <v-card flat class="qc-stat-card pa-4" rounded="card">
    <div class="qc-metric-label">{{ label }}</div>
    <div class="qc-metric-value">{{ value }}</div>
    <div v-if="note" class="qc-metric-note">{{ note }}</div>
    <div v-if="icon" class="qc-stat-watermark">
      <v-icon :icon="icon" size="56" />
    </div>
  </v-card>
</template>
