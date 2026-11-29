/**
 * AppShell sidebar and title state.
 *
 * Extracted as a composable so the "narrow temporary drawer / wide rail"
 * interactions can be driven without the template; the template only binds.
 */

import { computed, ref, watch } from 'vue'
import { mdiClose, mdiMenuClose, mdiMenuOpen } from '@mdi/js'
import { useDisplay } from 'vuetify'
import { useBridge } from '../composables/useBridge'

export function useAppShell() {
  const { mobile } = useDisplay()
  const { context, isDark, t } = useBridge()

  // Narrow screens: the drawer is temporary and toggled; wide screens: the
  // drawer is permanent and toggling collapses it into a rail.
  const drawer = ref(!mobile.value)
  const rail = ref(false)

  watch(mobile, (isMobile) => {
    drawer.value = !isMobile
  })

  const railActive = computed(() => !mobile.value && rail.value)

  function toggleSidebar(): void {
    if (mobile.value) {
      drawer.value = !drawer.value
      return
    }
    rail.value = !rail.value
  }

  function onDrawerUpdate(value: boolean): void {
    // The wide-screen drawer is permanent, only our own toggle controls it.
    if (mobile.value) {
      drawer.value = value
    }
  }

  const toggleIcon = computed(() => {
    if (mobile.value) return mdiClose
    return railActive.value ? mdiMenuOpen : mdiMenuClose
  })

  const toggleLabel = computed(() => {
    if (mobile.value) {
      return t('views.custom.nav.closeDrawer', '关闭侧边栏')
    }
    return railActive.value
      ? t('views.custom.nav.expand', '展开侧边栏')
      : t('views.custom.nav.collapse', '收起侧边栏')
  })

  // pageTitle is the view title (views.custom.title); displayName is the
  // plugin name.
  const title = computed(
    () =>
      context.value?.pageTitle ??
      context.value?.displayName ??
      t('views.custom.title', 'QQ 机器人工具'),
  )

  return {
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
  }
}
