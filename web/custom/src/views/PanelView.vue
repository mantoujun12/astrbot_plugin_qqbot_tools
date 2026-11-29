<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { mdiDeleteOutline, mdiPlus } from '@mdi/js'
import { useBridge } from '../composables/useBridge'
import { SCENE_KEYS, useRobotsConfig } from '../composables/useRobotsConfig'
import type { Robot, SceneKey } from '../api/types'

const { t, hasBackend } = useBridge()
const {
  robots,
  panelLimits,
  loading,
  saving,
  loadError,
  conflict,
  canSave,
  load,
  save,
} = useRobotsConfig()

const selectedId = ref('')
const activeScene = ref<SceneKey>('c2c')
const snackbar = ref(false)
const snackbarText = ref('')
const snackbarColor = ref('success')

onMounted(() => void load())

const selected = computed<Robot | null>(
  () => robots.value.find((robot) => robot.id === selectedId.value) ?? robots.value[0] ?? null,
)

const scene = computed(() => selected.value?.panel.scenes[activeScene.value] ?? null)

const sceneItems = computed(() => scene.value?.items ?? [])

function sceneLabel(key: SceneKey): string {
  const fallbacks: Record<SceneKey, string> = {
    c2c: '单聊',
    group: '群聊',
    channel: '文字子频道',
    dm: '频道私信',
  }
  return t(`views.custom.panel.scene.${key}`, fallbacks[key])
}

function addItem(): void {
  scene.value?.items.push({ name: '', desc: '' })
}

function removeItem(index: number): void {
  scene.value?.items.splice(index, 1)
}

function notify(text: string, color: string): void {
  snackbarText.value = text
  snackbarColor.value = color
  snackbar.value = true
}

async function onSave(): Promise<void> {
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
</script>

<template>
  <div class="qc-page qc-editor-page">
    <header class="qc-header">
      <div class="qc-header-main">
        <h1 class="qc-title">{{ t('views.custom.panel.title', '指令面板') }}</h1>
        <p class="qc-subtitle">
          {{ t('views.custom.panel.subtitle', '按机器人、按场景配置要展示在 QQ 指令面板的指令条目。') }}
        </p>
      </div>
      <div class="qc-header-actions">
        <v-btn
          color="primary"
          variant="flat"
          :loading="saving"
          :disabled="!canSave"
          @click="onSave"
        >
          {{ saving ? t('views.custom.common.saving', '保存中…') : t('views.custom.common.save', '保存') }}
        </v-btn>
      </div>
    </header>

    <v-alert
      v-if="!hasBackend"
      type="info"
      variant="tonal"
      class="mb-4"
      :text="t('views.custom.common.mockBanner', '本地开发模式：未连接 AstrBot，当前展示为模拟数据，保存与同步不可用。')"
    />
    <v-alert v-if="conflict" type="warning" variant="tonal" class="mb-4">
      {{ t('views.custom.common.conflict', '配置已被其他页面更新，请刷新后重试。') }}
      <v-btn variant="text" size="small" class="ml-2" @click="load(true)">
        {{ t('views.custom.common.refresh', '刷新') }}
      </v-btn>
    </v-alert>
    <v-alert v-if="loadError" type="error" variant="tonal" class="mb-4" :text="loadError" />
    <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-4" rounded />

    <div v-if="!loading && !robots.length" class="qc-logs-empty">
      <div class="qc-logs-empty-title">{{ t('views.custom.panel.noRobots', '还没有机器人，请先到「机器人」页添加。') }}</div>
      <v-btn color="primary" variant="tonal" class="mt-3" to="/robots">
        {{ t('views.custom.status.robots.goRobots', '去添加机器人') }}
      </v-btn>
    </div>

    <div v-else-if="robots.length" class="qc-editor-shell">
      <div class="qc-editor-list">
        <div class="qc-editor-list-header">
          <div class="text-caption mb-2" style="color: var(--qc-subtle)">
            {{ t('views.custom.panel.selectRobot', '选择机器人') }}
          </div>
          <v-select
            class="qc-editor-select"
            :model-value="selected?.id ?? ''"
            :items="robots.map((robot) => ({ value: robot.id, title: robot.name || robot.appid }))"
            density="comfortable"
            variant="outlined"
            hide-details
            @update:model-value="selectedId = $event"
          />
        </div>
        <v-list class="qc-editor-list-items" nav density="comfortable">
          <v-list-item
            v-for="robot in robots"
            :key="robot.id"
            :active="selected?.id === robot.id"
            rounded
            @click="selectedId = robot.id"
          >
            <v-list-item-title>{{ robot.name || robot.appid }}</v-list-item-title>
            <v-list-item-subtitle>{{ robot.appid }}</v-list-item-subtitle>
          </v-list-item>
        </v-list>
      </div>

      <div v-if="selected" class="qc-editor-detail">
        <v-tabs v-model="activeScene" density="comfortable" class="mb-4">
          <v-tab v-for="key in SCENE_KEYS" :key="key" :value="key">
            {{ sceneLabel(key) }}
          </v-tab>
        </v-tabs>

        <template v-if="scene">
          <v-switch
            v-model="scene.enabled"
            color="primary"
            :label="t('views.custom.panel.scene.enable', '在该场景启用指令面板')"
            hide-details
            class="mb-4"
          />

          <div class="d-flex align-center justify-space-between mb-2">
            <div>
              <div class="text-subtitle-1">{{ t('views.custom.panel.scene.items', '指令条目') }}</div>
              <div class="text-caption" style="color: var(--qc-subtle)">
                {{
                  t('views.custom.panel.scene.itemsHint', '最多 {max} 条；指令名最长 {nameMax} 字符，描述最长 {descMax} 字符。')
                    .replace('{max}', String(panelLimits.items_max))
                    .replace('{nameMax}', String(panelLimits.name_max))
                    .replace('{descMax}', String(panelLimits.desc_max))
                }}
              </div>
            </div>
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
                  variant="outlined"
                  density="comfortable"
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
                  variant="outlined"
                  density="comfortable"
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
</template>
