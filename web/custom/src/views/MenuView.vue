<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useBridge } from '../composables/useBridge'
import { useRobotsConfig } from '../composables/useRobotsConfig'
import MenuTreeEditor from '../components/menu/MenuTreeEditor.vue'
import type { Robot } from '../api/types'

const { t, hasBackend, isDark } = useBridge()
const {
  robots,
  menuLimits,
  loading,
  saving,
  loadError,
  conflict,
  canSave,
  load,
  save,
} = useRobotsConfig()

const selectedId = ref('')
const snackbar = ref(false)
const snackbarText = ref('')
const snackbarColor = ref('success')

onMounted(() => void load())

const selected = computed<Robot | null>(
  () => robots.value.find((robot) => robot.id === selectedId.value) ?? robots.value[0] ?? null,
)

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
  <div class="dashboard-page qc-page qc-editor-page" :class="{ 'is-dark': isDark }">
    <div class="dashboard-shell qc-shell">
      <div class="dashboard-header">
        <div class="dashboard-header-main">
          <h1 class="dashboard-title">{{ t('views.custom.menu.title', '自定义菜单') }}</h1>
          <div class="dashboard-subtitle">
            {{ t('views.custom.menu.subtitle', '按机器人配置 QQ 私聊自定义菜单，支持发送消息、链接、开关与子菜单。') }}
          </div>
        </div>
        <div class="dashboard-header-actions">
          <v-btn color="primary" variant="flat" :loading="saving" :disabled="!canSave" @click="onSave">
            {{ saving ? t('views.custom.common.saving', '保存中…') : t('views.custom.common.save', '保存') }}
          </v-btn>
        </div>
      </div>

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

      <div v-if="!loading && !robots.length" class="dashboard-card dashboard-card--padded qc-logs-empty">
        <div class="qc-logs-empty-title">{{ t('views.custom.menu.noRobots', '还没有机器人，请先到「机器人」页添加。') }}</div>
        <v-btn color="primary" variant="tonal" class="mt-3" to="/robots">
          {{ t('views.custom.status.robots.goRobots', '去添加机器人') }}
        </v-btn>
      </div>

      <div v-else-if="robots.length" class="dashboard-card qc-editor-shell">
        <div class="qc-editor-list">
          <div class="qc-editor-list-header">
            <div class="text-caption mb-2" style="color: var(--qc-subtle)">
              {{ t('views.custom.menu.selectRobot', '选择机器人') }}
            </div>
            <v-select
              class="qc-editor-select"
              :model-value="selected?.id ?? ''"
              :items="robots.map((robot) => ({ value: robot.id, title: robot.name || robot.appid }))"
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
