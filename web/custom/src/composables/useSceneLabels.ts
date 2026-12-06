/**
 * Scene keys and their translated labels, shared by the status overview and
 * the panel editor. Fallbacks live here so both pages agree when the bridge
 * has no translation for a scene key.
 */

import { computed } from 'vue'
import { useBridge } from './useBridge'
import type { SceneKey } from '../api/types'

export const SCENE_KEYS: readonly SceneKey[] = ['c2c', 'group', 'channel', 'dm']

export const SCENE_FALLBACKS: Record<SceneKey, string> = {
  c2c: '单聊',
  group: '群聊',
  channel: '文字子频道',
  dm: '频道私信',
}

export function useSceneLabels() {
  const { t } = useBridge()

  function sceneLabel(key: SceneKey): string {
    return t(`views.custom.panel.scene.${key}`, SCENE_FALLBACKS[key])
  }

  const sceneOptions = computed(() =>
    SCENE_KEYS.map((key) => ({ value: key, title: sceneLabel(key) })),
  )

  return { sceneLabel, sceneOptions }
}
