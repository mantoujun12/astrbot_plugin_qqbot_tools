<script setup lang="ts">
import { watch } from 'vue'
import { mdiMenu } from '@mdi/js'
import { useTheme } from 'vuetify'
import { fetchConfig } from '../api/client'
import AppSidebar from '../components/nav/AppSidebar.vue'
import { useBridge } from '../composables/useBridge'
import { useAppShell } from './useAppShell'
import {
  THEME_DARK,
  THEME_LIGHT,
  applyThemeColors,
  resolveThemeColors,
} from '../theme'

const {
  mobile,
  isDark,
  t,
  drawer,
  railActive,
  toggleSidebar,
  onDrawerUpdate,
  toggleIcon,
  toggleLabel,
  title,
} = useAppShell()

const { ready, hasBackend } = useBridge()
const theme = useTheme()

watch(
  [ready, hasBackend],
  async ([isReady, backendReady]) => {
    if (!isReady || !backendReady) return
    try {
      applyThemeColors(theme, resolveThemeColors(await fetchConfig()))
    } catch (err) {
      console.warn('[qqbot-tools] failed to load theme colors', err)
    }
  },
  { immediate: true },
)
</script>

<template>
  <!-- Theme follows the host: v-app's theme prop provides it to the subtree. -->
  <v-app :theme="isDark ? THEME_DARK : THEME_LIGHT">
    <!-- Class names (leftSidebar / listitem / sidebar-container) match the
         ported AstrBot sidebar style set in scss/layout/_sidebar.scss. -->
    <v-navigation-drawer
      class="leftSidebar"
      :model-value="drawer"
      :permanent="!mobile"
      :temporary="mobile"
      :mobile-breakpoint="0"
      :rail="railActive"
      rail-width="56"
      width="245"
      location="left"
      floating
      elevation="0"
      @update:model-value="onDrawerUpdate"
    >
      <AppSidebar
        :rail="railActive"
        :title="title"
        :toggle-icon="toggleIcon"
        :toggle-label="toggleLabel"
        @toggle="toggleSidebar"
      />
    </v-navigation-drawer>

    <!-- The narrow-screen drawer is temporary and needs an open entry. -->
    <v-app-bar v-if="mobile" flat border>
      <v-app-bar-nav-icon
        :icon="mdiMenu"
        :aria-label="t('views.custom.nav.openDrawer', '打开侧边栏')"
        @click="drawer = true"
      />
      <v-app-bar-title>{{ title }}</v-app-bar-title>
    </v-app-bar>

    <v-main>
      <router-view />
    </v-main>
  </v-app>
</template>
