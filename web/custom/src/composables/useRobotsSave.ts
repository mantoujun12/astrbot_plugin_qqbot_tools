/**
 * Save action for the robots / panel / menu editors: runs the shared
 * optimistic-concurrency save and reports success, conflict or failure
 * through the page snackbar.
 */

import { useBridge } from './useBridge'
import { useRobotsConfig } from './useRobotsConfig'
import { useSnackbar } from './useSnackbar'

export function useRobotsSave() {
  const { save, saving, conflict, canSave } = useRobotsConfig()
  const { t } = useBridge()
  const { visible, text, color, notify } = useSnackbar()

  async function saveWithFeedback(): Promise<void> {
    try {
      const ok = await save()
      if (ok) {
        notify(t('views.custom.common.saved', '已保存'), 'success')
      }
    } catch (error) {
      if (conflict.value) {
        notify(t('views.custom.common.conflict', '配置已被其他页面更新，请刷新后重试。'), 'error')
      } else {
        notify(
          `${t('views.custom.common.saveFailed', '保存失败')}: ${
            error instanceof Error ? error.message : String(error)
          }`,
          'error',
        )
      }
    }
  }

  return { visible, text, color, saving, conflict, canSave, saveWithFeedback }
}
