/**
 * Shared unified robot config state.
 *
 * The robots / panel / menu pages all edit facets of the same robots.json.
 * This composable loads it once, hands out the reactive draft, and saves the
 * whole payload with optimistic concurrency: a stale version surfaces as
 * ConfigConflictError so pages can ask the user to reload.
 */

import { computed, readonly, ref } from 'vue'
import { ConfigConflictError, fetchRobots, saveRobots } from '../api/client'
import { useBridge } from './useBridge'
import type { MenuEntry, Robot, RobotsConfig, SceneKey } from '../api/types'

export const SCENE_KEYS: SceneKey[] = ['c2c', 'group', 'channel', 'dm']

export function emptyScenes(): Robot['panel']['scenes'] {
  return {
    c2c: { enabled: false, items: [] },
    group: { enabled: false, items: [] },
    channel: { enabled: false, items: [] },
    dm: { enabled: false, items: [] },
  }
}

export function emptyRobot(): Robot {
  return {
    id: '',
    name: '',
    appid: '',
    platform: 'qq_official',
    secret: '',
    secret_set: false,
    panel: { scenes: emptyScenes() },
    menu: { enabled: false, items: [] },
  }
}

/** Normalize one robot loaded from the backend so every editable field
    exists (the backend may omit empty sections). */
function normalizeRobot(raw: Robot): Robot {
  const scenes = emptyScenes()
  for (const key of SCENE_KEYS) {
    const scene = raw.panel?.scenes?.[key]
    if (scene) {
      scenes[key] = {
        enabled: Boolean(scene.enabled),
        items: (scene.items ?? []).map((item) => ({
          name: item.name ?? '',
          desc: item.desc ?? '',
        })),
      }
    }
  }
  return {
    id: raw.id ?? '',
    name: raw.name ?? '',
    appid: raw.appid ?? '',
    platform: raw.platform || 'qq_official',
    secret: '',
    secret_masked: raw.secret_masked ?? '',
    secret_set: Boolean(raw.secret_set),
    panel: { scenes },
    menu: {
      enabled: Boolean(raw.menu?.enabled),
      items: (raw.menu?.items ?? []).map((item) => ({ ...item })),
    },
  }
}

const config = ref<RobotsConfig | null>(null)
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
const conflict = ref(false)
const loaded = ref(false)

/** Deep-clone the draft into a submittable payload: new robots get a fresh
    id placeholder (backend assigns uuid when empty). */
function toPayload(state: RobotsConfig): RobotsConfig {
  return {
    ...state,
    robots: state.robots.map((robot) => ({
      ...robot,
      panel: {
        scenes: Object.fromEntries(
          SCENE_KEYS.map((key) => [
            key,
            {
              enabled: robot.panel.scenes[key]?.enabled ?? false,
              items: (robot.panel.scenes[key]?.items ?? []).map((item) => ({
                name: item.name,
                desc: item.desc,
              })),
            },
          ]),
        ) as Robot['panel']['scenes'],
      },
      menu: {
        enabled: robot.menu.enabled,
        items: robot.menu.items.map((item) => {
          const entry: MenuEntry = { type: item.type, name: item.name }
          if (item.parent) entry.parent = item.parent
          if (item.message !== undefined) entry.message = item.message
          if (item.link !== undefined) entry.link = item.link
          if (item.switch_id !== undefined) entry.switch_id = item.switch_id
          if (item.default !== undefined) entry.default = item.default
          return entry
        }),
      },
    })),
  }
}

export function useRobotsConfig() {
  const { hasBackend, ready } = useBridge()

  async function load(force = false): Promise<void> {
    if (loading.value || (loaded.value && !force)) {
      return
    }
    loading.value = true
    loadError.value = ''
    try {
      const data = await fetchRobots()
      config.value = {
        ...data,
        robots: data.robots.map(normalizeRobot),
      }
      conflict.value = false
      loaded.value = true
    } catch (error) {
      loadError.value = error instanceof Error ? error.message : String(error)
    } finally {
      loading.value = false
    }
  }

  /** Save the whole draft; on conflict flags it for the page to surface. */
  async function save(): Promise<boolean> {
    if (!config.value || !hasBackend.value) {
      return false
    }
    saving.value = true
    try {
      const saved = await saveRobots(toPayload(config.value))
      config.value = { ...saved, robots: saved.robots.map(normalizeRobot) }
      conflict.value = false
      return true
    } catch (error) {
      if (error instanceof ConfigConflictError) {
        conflict.value = true
      }
      throw error
    } finally {
      saving.value = false
    }
  }

  return {
    config,
    robots: computed(() => config.value?.robots ?? []),
    panelLimits: computed(
      () => config.value?.panel_limits ?? { name_max: 14, desc_max: 30, items_max: 20 },
    ),
    menuLimits: computed(
      () =>
        config.value?.menu_limits ?? {
          top_level_max: 10,
          sub_items_max: 5,
          name_max: 10,
          sub_name_max: 14,
        },
    ),
    loading: readonly(loading),
    saving: readonly(saving),
    loadError: readonly(loadError),
    conflict: readonly(conflict),
    loaded: readonly(loaded),
    canSave: computed(() => hasBackend.value && config.value !== null),
    ready,
    load,
    save,
  }
}
