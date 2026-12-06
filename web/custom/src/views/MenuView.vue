<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import EditorAlerts from '../components/common/EditorAlerts.vue'
import MockBanner from '../components/common/MockBanner.vue'
import RobotSelectorList from '../components/robot/RobotSelectorList.vue'
import { useBridge } from '../composables/useBridge'
import { robotKey } from '../composables/robotKey'
import { useRobotsConfig } from '../composables/useRobotsConfig'
import { useRobotsSave } from '../composables/useRobotsSave'
import MenuTreeEditor from '../components/menu/MenuTreeEditor.vue'
import type { Robot } from '../api/types'

const { t, hasBackend, isDark } = useBridge()
const { robots, menuLimits, loading, loadError, load } = useRobotsConfig()
const {
  visible: snackbar,
  text: snackbarText,
  color: snackbarColor,
  saving,
  conflict,
  canSave,
  saveWithFeedback,
} = useRobotsSave()

const selectedId = ref('')

onMounted(() => void load())

const selected = computed<Robot | null>(
  () =>
    robots.value.find((robot) => robotKey(robot) === selectedId.value) ??
    robots.value[0] ??
    null,
)
</script>

<template>
  <div class="dashboard-page qc-page qc-editor-page" :class="{ 'is-dark': isDark }">
    <div class="dashboard-shell qc-shell">
      <div class="dashboard-header">
        <div class="dashboard-header-main">
          <h1 class="dashboard-title">{{ t('views.custom.menu.title', '自定义菜单') }}</h1>
        </div>
        <div class="dashboard-header-actions">
          <v-btn color="primary" variant="flat" :loading="saving" :disabled="!canSave" @click="saveWithFeedback">
            {{ saving ? t('views.custom.common.saving', '保存中…') : t('views.custom.common.save', '保存') }}
          </v-btn>
        </div>
      </div>

      <MockBanner v-if="!hasBackend" />
      <EditorAlerts
        :conflict="conflict"
        :load-error="loadError"
        :loading="loading"
        @refresh="load(true)"
      />

      <div v-if="!loading && !robots.length" class="dashboard-card dashboard-card--padded qc-logs-empty">
        <div class="qc-logs-empty-title">{{ t('views.custom.menu.noRobots', '还没有机器人，请先到「机器人」页添加。') }}</div>
        <v-btn color="primary" variant="tonal" class="mt-3" to="/robots">
          {{ t('views.custom.status.robots.goRobots', '去添加机器人') }}
        </v-btn>
      </div>

      <div v-else-if="robots.length" class="dashboard-card qc-editor-shell">
        <RobotSelectorList
          :robots="robots"
          :selected-id="selected ? robotKey(selected) : ''"
          :item-key="robotKey"
          :label="t('views.custom.menu.selectRobot', '选择机器人')"
          @update:selected-id="selectedId = $event"
        />

        <div v-if="selected" class="qc-editor-detail">
          <v-switch v-model="selected.menu.enabled" :label="t('views.custom.menu.enable', '启用私聊自定义菜单')" class="mb-2" />
          <div class="dashboard-section-subtitle mb-4">
            {{
              t('views.custom.menu.limitsHint', '一级菜单最多 {topMax} 个，每个子菜单最多 {subMax} 个子项；链接会以 https:// 开头。')
                .replace('{topMax}', String(menuLimits.top_level_max))
                .replace('{subMax}', String(menuLimits.sub_items_max))
            }}
          </div>

          <MenuTreeEditor
            :items="selected.menu.items"
            :limits="menuLimits"
            :disabled="!selected.menu.enabled"
            @update:items="selected.menu.items = $event"
          />
        </div>
      </div>

      <v-snackbar v-model="snackbar" :color="snackbarColor" :timeout="4000">
        {{ snackbarText }}
      </v-snackbar>
    </div>
  </div>
</template>
