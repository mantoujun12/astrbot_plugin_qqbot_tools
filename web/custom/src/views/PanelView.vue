<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { mdiDeleteOutline, mdiPlus } from '@mdi/js'
import EditorAlerts from '../components/common/EditorAlerts.vue'
import MockBanner from '../components/common/MockBanner.vue'
import RobotSelectorList from '../components/robot/RobotSelectorList.vue'
import { useBridge } from '../composables/useBridge'
import { robotKey } from '../composables/robotKey'
import { useRobotsConfig } from '../composables/useRobotsConfig'
import { useRobotsSave } from '../composables/useRobotsSave'
import { SCENE_KEYS, useSceneLabels } from '../composables/useSceneLabels'
import type { Robot, SceneKey } from '../api/types'

const { t, hasBackend, isDark } = useBridge()
const { robots, panelLimits, loading, loadError, load } = useRobotsConfig()
const {
  visible: snackbar,
  text: snackbarText,
  color: snackbarColor,
  saving,
  conflict,
  canSave,
  saveWithFeedback,
} = useRobotsSave()
const { sceneLabel } = useSceneLabels()

const selectedId = ref('')
const activeScene = ref<SceneKey>('c2c')

onMounted(() => void load())

const selected = computed<Robot | null>(
  () =>
    robots.value.find((robot) => robotKey(robot) === selectedId.value) ??
    robots.value[0] ??
    null,
)

const scene = computed(() => selected.value?.panel.scenes[activeScene.value] ?? null)

const sceneItems = computed(() => scene.value?.items ?? [])

function addItem(): void {
  scene.value?.items.push({ name: '', desc: '' })
}

function removeItem(index: number): void {
  scene.value?.items.splice(index, 1)
}
</script>

<template>
  <div class="dashboard-page qc-page qc-editor-page" :class="{ 'is-dark': isDark }">
    <div class="dashboard-shell qc-shell">
      <div class="dashboard-header">
        <div class="dashboard-header-main">
          <h1 class="dashboard-title">{{ t('views.custom.panel.title', '指令面板') }}</h1>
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
        <div class="qc-logs-empty-title">{{ t('views.custom.panel.noRobots', '还没有机器人，请先到「机器人」页添加。') }}</div>
        <v-btn color="primary" variant="tonal" class="mt-3" to="/robots">
          {{ t('views.custom.status.robots.goRobots', '去添加机器人') }}
        </v-btn>
      </div>

      <div v-else-if="robots.length" class="dashboard-card qc-editor-shell">
        <RobotSelectorList
          :robots="robots"
          :selected-id="selected ? robotKey(selected) : ''"
          :item-key="robotKey"
          :label="t('views.custom.panel.selectRobot', '选择机器人')"
          @update:selected-id="selectedId = $event"
        />

        <div v-if="selected" class="qc-editor-detail">
          <v-tabs v-model="activeScene" density="comfortable" class="mb-4">
            <v-tab v-for="key in SCENE_KEYS" :key="key" :value="key">
              {{ sceneLabel(key) }}
            </v-tab>
          </v-tabs>

          <template v-if="scene">
            <div class="d-flex align-center justify-space-between flex-wrap ga-3 mb-4">
              <v-switch v-model="scene.enabled" :label="t('views.custom.panel.scene.enable', '在该场景启用指令面板')" />
              <v-btn
                color="primary"
                variant="tonal"
                size="small"
                :prepend-icon="mdiPlus"
                :disabled="!scene.enabled || sceneItems.length >= panelLimits.items_max"
                @click="addItem"
              >
                {{ t('views.custom.panel.item.add', '添加指令') }}
              </v-btn>
            </div>

            <div class="dashboard-section-subtitle mb-4">
              {{
                t('views.custom.panel.scene.itemsHint', '最多 {max} 条；指令名最长 {nameMax} 字符，描述最长 {descMax} 字符。')
                  .replace('{max}', String(panelLimits.items_max))
                  .replace('{nameMax}', String(panelLimits.name_max))
                  .replace('{descMax}', String(panelLimits.desc_max))
              }}
            </div>

            <div v-if="!sceneItems.length" class="qc-config-item text-center" style="color: var(--qc-subtle)">
              {{ t('views.custom.panel.emptyItems', '该场景还没有指令条目。') }}
            </div>

            <div v-for="(item, index) in sceneItems" :key="index" class="qc-config-item mb-3">
              <v-row dense>
                <v-col cols="12" md="5">
                  <v-text-field
                    v-model="item.name"
                    :label="t('views.custom.panel.item.name', '指令名')"
                    :counter="panelLimits.name_max"
                    :maxlength="panelLimits.name_max"
                    hide-details="auto"
                    :disabled="!scene.enabled"
                  />
                </v-col>
                <v-col cols="12" md="6">
                  <v-text-field
                    v-model="item.desc"
                    :label="t('views.custom.panel.item.desc', '指令描述')"
                    :counter="panelLimits.desc_max"
                    :maxlength="panelLimits.desc_max"
                    hide-details="auto"
                    :disabled="!scene.enabled"
                  />
                </v-col>
                <v-col cols="12" md="1" class="d-flex align-center justify-end">
                  <v-btn
                    icon
                    variant="text"
                    color="error"
                    size="small"
                    :disabled="!scene.enabled"
                    :aria-label="t('views.custom.common.delete', '删除')"
                    @click="removeItem(index)"
                  >
                    <v-icon :icon="mdiDeleteOutline" />
                  </v-btn>
                </v-col>
              </v-row>
            </div>
          </template>
        </div>
      </div>

      <v-snackbar v-model="snackbar" :color="snackbarColor" :timeout="4000">
        {{ snackbarText }}
      </v-snackbar>
    </div>
  </div>
</template>
