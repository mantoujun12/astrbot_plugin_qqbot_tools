<script setup lang="ts">
import {
  mdiCogOutline,
  mdiConsoleLine,
  mdiFormatListBulleted,
  mdiMenu,
  mdiRobotOutline,
  mdiViewDashboardOutline,
} from '@mdi/js'
import NavItem from './NavItem.vue'
import { PLUGIN_VERSION } from '../../version'
import { useBridge } from '../../composables/useBridge'

defineProps<{
  /** Collapse into a rail icon bar. */
  rail?: boolean
  /** Title shown in the brand row (the view title). */
  title: string
  toggleIcon: string
  toggleLabel: string
}>()

defineEmits<{ toggle: [] }>()

const { t } = useBridge()

// Class names and structure mirror the host's VerticalSidebar.vue so the
// ported sidebar styles (scss/layout/_sidebar.scss + _app.scss) apply
// identically, including rail mode.
const mainItems = [
  {
    to: '/status',
    icon: mdiViewDashboardOutline,
    labelKey: 'views.custom.nav.status',
    fallback: '状态概览',
  },
  {
    to: '/robots',
    icon: mdiRobotOutline,
    labelKey: 'views.custom.nav.robots',
    fallback: '机器人',
  },
  {
    to: '/panel',
    icon: mdiFormatListBulleted,
    labelKey: 'views.custom.nav.panel',
    fallback: '指令面板',
  },
  {
    to: '/menu',
    icon: mdiMenu,
    labelKey: 'views.custom.nav.menu',
    fallback: '自定义菜单',
  },
  {
    to: '/logs',
    icon: mdiConsoleLine,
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
        <v-icon :icon="toggleIcon" size="20" />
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
            <v-icon :icon="mdiCogOutline" size="20" />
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
