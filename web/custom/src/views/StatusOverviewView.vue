<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import {
  mdiConsoleLine,
  mdiFormatListBulleted,
  mdiMenu,
  mdiRobotOutline,
  mdiSync,
} from '@mdi/js'
import { fetchStatus } from '../api/client'
import StatCard from '../components/status/StatCard.vue'
import { useBridge } from '../composables/useBridge'
import { useSyncRun } from '../composables/useSyncRun'
import type { SceneKey, StatusResponse, SyncTarget } from '../api/types'

const { t, hasBackend, isDark } = useBridge()
const { state: syncState, available, running, start, attach, retry } = useSyncRun()

const status = ref<StatusResponse | null>(null)
const loading = ref(false)
const error = ref('')

const SCENE_ORDER: SceneKey[] = ['c2c', 'group', 'channel', 'dm']

async function load(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    status.value = await fetchStatus()
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  } finally {
    loading.value = false
  }
}

onMounted(() => {
  void load()
  // Attach to any in-flight sync (or replay the last round) and refresh the
  // overview once a real round finishes.
  attach(() => void load())
})

const cards = computed(() => [
  {
    key: 'robots',
    label: t('views.custom.status.cards.robots', '机器人'),
    value: status.value?.counts.robots ?? 0,
    icon: mdiRobotOutline,
  },
  {
    key: 'panelScenes',
    label: t('views.custom.status.cards.panelScenes', '面板场景'),
    value: status.value?.counts.panel_scenes ?? 0,
    icon: mdiFormatListBulleted,
  },
  {
    key: 'panelItems',
    label: t('views.custom.status.cards.panelItems', '指令条目'),
    value: status.value?.counts.panel_items ?? 0,
    icon: mdiConsoleLine,
  },
  {
    key: 'menuItems',
    label: t('views.custom.status.cards.menuItems', '菜单项'),
    value: status.value?.counts.menu_items ?? 0,
    icon: mdiMenu,
  },
])

const syncButtons: { target: SyncTarget; key: string; fallback: string }[] = [
  { target: 'all', key: 'views.custom.status.sync.all', fallback: '同步全部' },
  { target: 'panel', key: 'views.custom.status.sync.panel', fallback: '仅同步指令面板' },
  { target: 'menu', key: 'views.custom.status.sync.menu', fallback: '仅同步自定义菜单' },
]

const syncStatusText = computed(() => {
  if (syncState.value.status === 'running') {
    return t('views.custom.status.sync.running', '同步进行中…')
  }
  if (syncState.value.status === 'done') {
    return t('views.custom.status.sync.finishOk', '同步完成')
  }
  if (syncState.value.status === 'failed') {
    return syncState.value.error || t('views.custom.status.sync.finishFailed', '同步失败')
  }
  return t('views.custom.status.sync.idle', '暂无同步任务')
})

async function triggerSync(target: SyncTarget): Promise<void> {
  try {
    await start(target, { onFinish: () => void load() })
  } catch (err) {
    error.value = err instanceof Error ? err.message : String(err)
  }
}

function sceneLabel(scene: SceneKey): string {
  const fallbacks: Record<SceneKey, string> = {
    c2c: '单聊',
    group: '群聊',
    channel: '文字子频道',
    dm: '频道私信',
  }
  return t(`views.custom.panel.scene.${scene}`, fallbacks[scene])
}

function sceneStateText(scene: { enabled: boolean; synced: boolean }): string {
  if (!scene.enabled) {
    return t('views.custom.status.robot.sceneDisabled', '未启用')
  }
  return scene.synced
    ? t('views.custom.status.robot.sceneSynced', '已同步')
    : t('views.custom.status.robot.scenePending', '待同步')
}

function sceneStateColor(scene: { enabled: boolean; synced: boolean }): string {
  if (!scene.enabled) return 'default'
  return scene.synced ? 'success' : 'warning'
}

function menuStateText(menu: { enabled: boolean; synced: boolean }): string {
  if (!menu.enabled) {
    return t('views.custom.status.robot.menuDisabled', '未启用')
  }
  return menu.synced
    ? t('views.custom.status.robot.menuSynced', '已与线上内容一致')
    : t('views.custom.status.robot.menuPending', '待同步')
}

function menuStateColor(menu: { enabled: boolean; synced: boolean }): string {
  if (!menu.enabled) return 'default'
  return menu.synced ? 'success' : 'warning'
}
</script>

<template>
  <div class="dashboard-page qc-page" :class="{ 'is-dark': isDark }">
    <div class="dashboard-shell qc-shell">
      <div class="dashboard-header">
        <div class="dashboard-header-main">
          <h1 class="dashboard-title">{{ t('views.custom.status.title', '状态概览') }}</h1>
          <div class="dashboard-subtitle">
            {{ t('views.custom.status.subtitle', '查看机器人配置与同步状态，并手动触发同步。') }}
          </div>
        </div>
        <div class="dashboard-header-actions">
          <v-btn variant="tonal" :prepend-icon="mdiSync" :loading="loading" @click="load">
            {{ t('views.custom.common.refresh', '刷新') }}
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
      <v-alert v-if="error" type="error" variant="tonal" class="mb-4" :text="error" />

      <div class="dashboard-overview-grid">
        <StatCard
          v-for="card in cards"
          :key="card.key"
          :label="card.label"
          :value="card.value"
          :icon="card.icon"
        />
      </div>

      <div class="dashboard-card dashboard-card--padded mb-5">
        <div class="dashboard-section-head">
          <div>
            <div class="dashboard-section-title">
              {{ t('views.custom.status.sync.title', '同步') }}
            </div>
          </div>
        </div>
        <div class="d-flex flex-wrap align-center ga-3 mb-4">
          <v-btn
            v-for="button in syncButtons"
            :key="button.target"
            color="primary"
            :variant="button.target === 'all' ? 'flat' : 'tonal'"
            :disabled="!available || running"
            :loading="running && syncState.target === button.target"
            @click="triggerSync(button.target)"
          >
            {{ t(button.key, button.fallback) }}
          </v-btn>
          <v-btn v-if="syncState.status === 'failed'" variant="text" @click="retry(() => void load())">
            {{ t('views.custom.common.retry', '重试') }}
          </v-btn>
        </div>
        <div class="text-body-2 mb-2">{{ syncStatusText }}</div>
        <v-progress-linear v-if="running" indeterminate color="primary" class="mb-3" rounded />
        <div v-if="syncState.messages.length" class="qc-sync-log">
          <div v-for="(message, index) in syncState.messages" :key="index">
            {{ message }}
          </div>
        </div>
      </div>

      <div class="dashboard-card dashboard-card--padded">
        <div class="dashboard-section-head">
          <div>
            <div class="dashboard-section-title">
              {{ t('views.custom.status.robots.title', '机器人状态') }}
            </div>
          </div>
        </div>

        <div v-if="!status?.robots.length" class="qc-logs-empty">
          <div class="qc-logs-empty-title">
            {{ t('views.custom.status.robots.empty.title', '还没有配置机器人') }}
          </div>
          <div class="dashboard-subtitle text-center">
            {{ t('views.custom.status.robots.empty.desc', '先到「机器人」页添加 QQ 官方机器人凭证，再配置指令面板与自定义菜单。') }}
          </div>
          <v-btn color="primary" variant="tonal" class="mt-3" to="/robots">
            {{ t('views.custom.status.robots.goRobots', '去添加机器人') }}
          </v-btn>
        </div>

        <div v-for="robot in status?.robots ?? []" :key="robot.id" class="dashboard-list-row">
          <div class="qc-row-main">
            <div class="dashboard-list-label font-weight-medium">{{ robot.name || robot.appid }}</div>
            <div class="text-caption" style="color: var(--qc-subtle)">
              {{ robot.appid }} · {{ robot.platform }}
            </div>
            <div class="d-flex flex-wrap ga-2 mt-2">
              <v-chip
                v-for="scene in SCENE_ORDER"
                :key="scene"
                size="small"
                variant="tonal"
                :color="sceneStateColor(robot.panel.scenes[scene])"
              >
                {{ sceneLabel(scene) }} · {{ sceneStateText(robot.panel.scenes[scene]) }}
              </v-chip>
            </div>
          </div>
          <div class="text-right">
            <div class="text-caption mb-1" style="color: var(--qc-subtle)">
              {{ t('views.custom.status.robot.menu', '自定义菜单') }}
            </div>
            <v-chip size="small" variant="tonal" :color="menuStateColor(robot.menu)">
              {{ menuStateText(robot.menu) }}
            </v-chip>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Row content column inside dashboard-list-row (flex row from _shell.scss). */
.qc-row-main {
  flex: 1 1 auto;
  min-width: 0;
}

.dashboard-list-row {
  align-items: flex-start;
  padding: 14px 0;
}
</style>
