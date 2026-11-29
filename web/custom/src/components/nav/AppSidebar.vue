<script setup lang="ts">
import { markRaw } from 'vue'
import {
  LayoutDashboard,
  ListTree,
  PanelLeft,
  ScrollText,
  Settings,
  SquareSlash,
  Bot,
  X,
} from '@lucide/vue'
import NavItem from './NavItem.vue'
import { PLUGIN_VERSION } from '../../version'
import { useBridge } from '../../composables/useBridge'

defineProps<{
  /** Collapse into a rail icon bar. */
  rail?: boolean
  /** Title shown in the brand row (the view title). */
  title: string
  toggleLabel: string
  /** Mobile drawer: show a close icon instead of the panel toggle. */
  mobile?: boolean
}>()

defineEmits<{ toggle: [] }>()

const { t } = useBridge()

// Class names and structure mirror the host's VerticalSidebar.vue; icons are
// Lucide components like the host sidebar (sidebarItem.ts).
const mainItems = [
  {
    to: '/status',
    icon: markRaw(LayoutDashboard),
    labelKey: 'views.custom.nav.status',
    fallback: '状态概览',
  },
  {
    to: '/robots',
    icon: markRaw(Bot),
    labelKey: 'views.custom.nav.robots',
    fallback: '机器人',
  },
  {
    to: '/panel',
    icon: markRaw(SquareSlash),
    labelKey: 'views.custom.nav.panel',
    fallback: '指令面板',
  },
  {
    to: '/menu',
    icon: markRaw(ListTree),
    labelKey: 'views.custom.nav.menu',
    fallback: '自定义菜单',
  },
  {
    to: '/logs',
    icon: markRaw(ScrollText),
    labelKey: 'views.custom.nav.logs',
    fallback: '日志',
  },
]
</script>

<template>
  <div class="sidebar-container">
    <div class="dashboard-sidebar-brand" :class="{ collapsed: rail }">
      <div v-if="!rail" class="dashboard-sidebar-brand-title">
        <span class="dashboard-sidebar-brand-name">{{ title }}</span>
      </div>

      <v-btn
        class="dashboard-sidebar-brand-toggle"
        icon
        rounded="sm"
        variant="text"
        :ripple="false"
        :aria-label="toggleLabel"
        @click="$emit('toggle')"
      >
        <component :is="mobile ? X : PanelLeft" :size="20" class="sidebar-lucide-icon" />
      </v-btn>
    </div>

    <v-list
      :class="['dashboard-sidebar-list', 'listitem', 'flex-grow-1', { 'hidden-scrollbar': rail }]"
      nav
      density="comfortable"
    >
      <NavItem v-for="item in mainItems" :key="item.to" v-bind="item" :rail="rail" />
    </v-list>

    <div class="sidebar-footer">
      <v-tooltip
        :disabled="!rail"
        location="right"
        :open-delay="0"
        :text="t('views.custom.nav.settings', '设置')"
        content-class="sidebar-rail-tooltip"
      >
        <template #activator="{ props: tooltipProps }">
          <v-btn
            v-bind="tooltipProps"
            class="sidebar-footer-btn"
            :class="{ 'sidebar-footer-icon-btn': rail }"
            variant="text"
            :to="'/settings'"
          >
            <Settings :size="20" class="sidebar-lucide-icon sidebar-footer-lucide-icon" />
            <span v-if="!rail" class="sidebar-footer-label">
              {{ t('views.custom.nav.settings', '设置') }}
            </span>
          </v-btn>
        </template>
      </v-tooltip>
      <div v-if="!rail" class="sidebar-footer-version">{{ PLUGIN_VERSION }}</div>
    </div>
  </div>
</template>

<style scoped>
.sidebar-lucide-icon {
  flex: 0 0 auto;
  color: currentcolor;
  stroke-width: 2;
}
</style>
