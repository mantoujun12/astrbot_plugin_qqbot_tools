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

// Host WelcomePage-style metric cards; tones map to the theme palettes.
const metrics = computed(() => [
  {
    key: 'robots',
    tone: 'primary',
    icon: mdiRobotOutline,
    label: t('views.custom.status.cards.robots', '机器人'),
    value: status.value?.counts.robots ?? 0,
    note: t('views.custom.status.metrics.robotsNote', '已配置凭证的机器人'),
  },
  {
    key: 'panelScenes',
    tone: 'info',
    icon: mdiFormatListBulleted,
    label: t('views.custom.status.cards.panelScenes', '面板场景'),
    value: status.value?.counts.panel_scenes ?? 0,
    note: t('views.custom.status.metrics.panelScenesNote', '已启用的指令面板场景'),
  },
  {
    key: 'panelItems',
    tone: 'success',
    icon: mdiConsoleLine,
    label: t('views.custom.status.cards.panelItems', '指令条目'),
    value: status.value?.counts.panel_items ?? 0,
    note: t('views.custom.status.metrics.panelItemsNote', '将写入面板的指令总数'),
  },
  {
    key: 'menuItems',
    tone: 'warning',
    icon: mdiMenu,
    label: t('views.custom.status.cards.menuItems', '菜单项'),
    value: status.value?.counts.menu_items ?? 0,
    note: t('views.custom.status.metrics.menuItemsNote', '私聊自定义菜单项总数'),
  },
])

const syncButtons: { target: SyncTarget; key: string; fallback: string }[] = [
  { target: 'all', key: 'views.custom.status.sync.all', fallback: '同步全部' },
  { target: 'panel', key: 'views.custom.status.sync.panel', fallback: '仅同步指令面板' },
  { target: 'menu', key: 'views.custom.status.sync.menu', fallback: '仅同步自定义菜单' },
]

// Header status pill (host OverviewStatus style): reflects the sync state.
const statusPill = computed(() => {
  if (syncState.value.status === 'running') {
    return { color: 'secondary', text: t('views.custom.status.sync.running', '同步进行中…') }
  }
  if (syncState.value.status === 'done') {
    return { color: 'success', text: t('views.custom.status.sync.finishOk', '同步完成') }
  }
  if (syncState.value.status === 'failed') {
    return { color: 'error', text: t('views.custom.status.sync.finishFailed', '同步失败') }
  }
  return { color: 'secondary', text: t('views.custom.status.sync.idle', '暂无同步任务') }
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
    <!-- Layout and cards are ported from the host WelcomePage (stats
         overview); charts are intentionally not ported. -->
    <div class="welcome-page">
      <header class="overview-header">
        <div class="overview-header-main">
          <h1 class="overview-greeting">{{ t('views.custom.status.title', '状态概览') }}</h1>
          <div class="overview-subtitle">
            {{ t('views.custom.status.subtitle', '查看机器人配置与同步状态，并手动触发同步。') }}
          </div>
        </div>
        <v-btn
          class="overview-status"
          :color="statusPill.color"
          variant="tonal"
          rounded="pill"
          :disabled="loading"
          @click="load"
        >
          <span class="status-dot" aria-hidden="true" />
          <span aria-live="polite">{{ statusPill.text }}</span>
        </v-btn>
      </header>

      <v-alert
        v-if="!hasBackend"
        type="info"
        variant="tonal"
        class="mb-4"
        :text="t('views.custom.common.mockBanner', '本地开发模式：未连接 AstrBot，当前展示为模拟数据，保存与同步不可用。')"
      />
      <v-alert v-if="error" type="error" variant="tonal" class="mb-4" :text="error" />

      <section class="metrics-grid" :aria-busy="loading">
        <article v-for="metric in metrics" :key="metric.key" class="metric-card" :class="`metric-card--${metric.tone}`">
          <div class="metric-icon"><v-icon :icon="metric.icon" size="24" /></div>
          <div class="metric-content">
            <h2 class="metric-label">{{ metric.label }}</h2>
            <div class="metric-value">{{ metric.value }}</div>
            <div class="metric-comparison">
              <span class="text-medium-emphasis">{{ metric.note }}</span>
            </div>
          </div>
        </article>
      </section>

      <div class="overview-panels">
        <section class="overview-panel">
          <div class="panel-header">
            <div class="panel-icon"><v-icon :icon="mdiSync" size="22" /></div>
            <div class="panel-heading">
              <h2>{{ t('views.custom.status.sync.title', '同步') }}</h2>
              <p>{{ t('views.custom.status.sync.subtitle', '将配置写入 QQ 官方机器人，进度实时显示。') }}</p>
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
          <v-progress-linear v-if="running" indeterminate color="primary" class="mb-3" rounded />
          <div v-if="syncState.messages.length" class="qc-sync-log">
            <div v-for="(message, index) in syncState.messages" :key="index">
              {{ message }}
            </div>
          </div>
        </section>

        <section class="overview-panel">
          <div class="panel-header">
            <div class="panel-icon"><v-icon :icon="mdiRobotOutline" size="22" /></div>
            <div class="panel-heading">
              <h2>{{ t('views.custom.status.robots.title', '机器人状态') }}</h2>
              <p>{{ t('views.custom.status.robots.subtitle', '各机器人指令面板与自定义菜单的同步情况。') }}</p>
            </div>
          </div>

          <div v-if="!status?.robots.length" class="qc-logs-empty">
            <div class="qc-logs-empty-title">
              {{ t('views.custom.status.robots.empty.title', '还没有配置机器人') }}
            </div>
            <v-btn color="primary" variant="tonal" class="mt-3" to="/robots">
              {{ t('views.custom.status.robots.goRobots', '去添加机器人') }}
            </v-btn>
          </div>

          <div v-for="robot in status?.robots ?? []" :key="robot.id" class="robot-row">
            <div class="robot-row-main">
              <div class="robot-row-name">{{ robot.name || robot.appid }}</div>
              <div class="robot-row-meta">{{ robot.appid }} · {{ robot.platform }}</div>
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
            <div class="robot-row-side">
              <div class="robot-row-meta mb-1">
                {{ t('views.custom.status.robot.menu', '自定义菜单') }}
              </div>
              <v-chip size="small" variant="tonal" :color="menuStateColor(robot.menu)">
                {{ menuStateText(robot.menu) }}
              </v-chip>
            </div>
          </div>
        </section>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Ported from the host WelcomePage.vue / OverviewStatus.vue scoped styles;
   charts (apexcharts) are intentionally not ported. */
.welcome-page {
  max-width: 1560px;
  margin: 0 auto;
  padding: 24px 20px;
}

.overview-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 24px;
}

.overview-header-main {
  min-width: 0;
}

.overview-greeting {
  font-size: clamp(22px, 2vw, 26px);
  line-height: 1.3;
  font-weight: 700;
  letter-spacing: -0.4px;
  overflow-wrap: anywhere;
}

.overview-subtitle {
  margin-top: 4px;
  max-width: 860px;
  color: rgba(var(--v-theme-on-surface), 0.68);
  font-size: 0.875rem;
  line-height: 1.6;
}

.overview-status {
  flex-shrink: 0;
  height: 32px;
  padding-inline: 14px;
  font-size: 13px;
  letter-spacing: 0;
}

.status-dot {
  width: 8px;
  height: 8px;
  margin-inline-end: 9px;
  border-radius: 50%;
  background: currentcolor;
}

.metrics-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 20px;
}

.metric-card {
  --metric-color: var(--v-theme-primary);

  display: flex;
  align-items: flex-start;
  gap: 16px;
  padding: 20px;
  border-radius: 18px;
  background: rgba(var(--metric-color), 0.07);
}

.metric-card--info {
  --metric-color: var(--v-theme-info);
}

.metric-card--success {
  --metric-color: var(--v-theme-success);
}

.metric-card--warning {
  --metric-color: var(--v-theme-warning);
}

.metric-icon,
.panel-icon {
  display: grid;
  flex-shrink: 0;
  place-items: center;
  width: 44px;
  height: 44px;
  border-radius: 50%;
  background: rgba(var(--metric-color, var(--v-theme-primary)), 0.09);
  color: rgb(var(--metric-color, var(--v-theme-primary)));
}

.metric-content {
  min-width: 0;
}

.metric-label {
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
}

.metric-value {
  margin: 6px 0;
  font-size: clamp(26px, 2.4vw, 30px);
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  line-height: 1.25;
  letter-spacing: -1px;
  overflow-wrap: anywhere;
}

.metric-comparison {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  font-size: 13px;
}

.overview-panels {
  display: grid;
  grid-template-columns: 1.08fr 1fr;
  gap: 20px;
}

.overview-panel {
  min-width: 0;
  padding: 20px;
  border: 1px solid rgba(var(--v-theme-primary), 0.08);
  border-radius: 18px;
  background: rgb(var(--v-theme-surface));
  box-shadow: 0 3px 16px rgba(var(--v-theme-primary), 0.025);
}

.panel-header {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
}

.panel-icon {
  width: 40px;
  height: 40px;
  background: rgba(var(--v-theme-primary), 0.09);
  color: rgb(var(--v-theme-primary));
}

.panel-heading {
  flex: 1;
  min-width: 0;
}

.panel-heading h2 {
  font-size: 18px;
  font-weight: 700;
  line-height: 1.4;
}

.panel-heading p {
  margin: 4px 0 0;
  color: rgba(var(--v-theme-on-surface), 0.62);
  font-size: 13px;
  line-height: 1.6;
}

.robot-row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 0;
  border-bottom: 1px solid rgba(var(--v-theme-on-surface), 0.1);
  font-size: 14px;
}

.robot-row:last-child {
  border-bottom: 0;
}

.robot-row-main {
  flex: 1 1 auto;
  min-width: 0;
}

.robot-row-name {
  font-weight: 600;
}

.robot-row-meta {
  color: rgba(var(--v-theme-on-surface), 0.56);
  font-size: 12px;
}

.robot-row-side {
  flex-shrink: 0;
  text-align: right;
}

@media (max-width: 1200px) {
  .welcome-page {
    padding: 24px 16px;
  }

  .metric-card {
    padding: 18px;
    gap: 12px;
  }

  .metric-icon {
    width: 40px;
    height: 40px;
  }

  .metrics-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .overview-panels {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 700px) {
  .welcome-page {
    padding: 20px 4px;
  }

  .overview-header {
    flex-direction: column;
    align-items: flex-start;
    gap: 16px;
    margin-bottom: 20px;
  }

  .metrics-grid {
    grid-template-columns: 1fr;
    gap: 12px;
    margin-bottom: 20px;
  }

  .metric-card {
    padding: 16px;
    border-radius: 16px;
  }

  .overview-panel {
    padding: 16px;
    border-radius: 16px;
  }

  .panel-header {
    flex-wrap: wrap;
    gap: 12px;
    margin-bottom: 20px;
  }

  .robot-row {
    flex-direction: column;
  }

  .robot-row-side {
    text-align: left;
  }
}
</style>
