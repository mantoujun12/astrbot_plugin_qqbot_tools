<script setup lang="ts">
import { computed } from 'vue'
import type { Component } from 'vue'
import { useBridge } from '../../composables/useBridge'

const props = defineProps<{
  to: string
  /** Lucide icon component, matching the host dashboard's sidebar. */
  icon: Component
  labelKey: string
  fallback: string
  /** In rail mode the title is hidden; a tooltip replaces it. */
  rail?: boolean
}>()

const { t } = useBridge()

const label = computed(() => t(props.labelKey, props.fallback))
</script>

<template>
  <v-tooltip :disabled="!rail" location="right" :open-delay="0" :text="label" content-class="sidebar-rail-tooltip">
    <template #activator="{ props: tooltipProps }">
      <v-list-item
        v-bind="tooltipProps"
        class="dashboard-nav-item"
        :to="to"
        :aria-label="label"
        :style="{ '--indent-padding': '0px' }"
      >
        <template #prepend>
          <component :is="icon" :size="18" class="sidebar-lucide-icon" />
        </template>
        <v-list-item-title>{{ label }}</v-list-item-title>
      </v-list-item>
    </template>
  </v-tooltip>
</template>

<style scoped>
/* Host NavItem.vue convention for Lucide icons in the sidebar. */
.sidebar-lucide-icon {
  flex: 0 0 auto;
  color: currentcolor;
  stroke-width: 2;
}
</style>
