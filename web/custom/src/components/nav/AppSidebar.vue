<script setup lang="ts">
import {
  mdiConsoleLine,
  mdiCogOutline,
  mdiFormatListBulleted,
  mdiMenu,
  mdiRobotOutline,
  mdiViewDashboardOutline,
} from '@mdi/js'
import NavItem from './NavItem.vue'
import { PLUGIN_VERSION } from '../../version'

defineProps<{
  /** Collapse into a rail icon bar. */
  rail?: boolean
  /** Title shown in the brand row (the view title). */
  title: string
  toggleIcon: string
  toggleLabel: string
}>()

defineEmits<{ toggle: [] }>()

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

const bottomItems = [
  {
    to: '/settings',
    icon: mdiCogOutline,
    labelKey: 'views.custom.nav.settings',
    fallback: '设置',
  },
]
</script>

<template>
  <!-- Class names follow the ported host sidebar styles
       (scss/layout/_sidebar.scss): listitem / sidebar-container / sidebar-footer. -->
  <div class="sidebar-container">
    <div class="qc-sidebar-brand" :class="{ 'qc-sidebar-brand--rail': rail }">
      <div v-if="!rail" class="qc-sidebar-brand-title">{{ title }}</div>

      <v-btn
        class="qc-sidebar-brand-toggle"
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

    <div class="flex-grow-1">
      <div class="listitem">
        <v-list nav density="comfortable">
          <NavItem v-for="item in mainItems" :key="item.to" v-bind="item" :rail="rail" />
        </v-list>
      </div>
    </div>

    <div class="sidebar-footer">
      <div class="listitem">
        <v-list nav density="comfortable">
          <NavItem v-for="item in bottomItems" :key="item.to" v-bind="item" :rail="rail" />
        </v-list>
      </div>
      <div v-if="!rail" class="qc-sidebar-version">{{ PLUGIN_VERSION }}</div>
    </div>
  </div>
</template>
