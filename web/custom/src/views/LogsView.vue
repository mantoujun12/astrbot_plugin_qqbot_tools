<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { mdiDeleteSweepOutline } from '@mdi/js'
import { subscribeLogs, type LogSubscription } from '../api/logs'
import { useBridge } from '../composables/useBridge'
import type { LogEvent, LogLevel } from '../api/types'

const MAX_ENTRIES = 1000

const { t, hasBackend, isDark } = useBridge()

const entries = ref<LogEvent[]>([])
const gapNotice = ref(0)
const follow = ref(true)
const connection = ref<'connecting' | 'connected' | 'disconnected' | 'mock'>('connecting')
const levelFilter = ref<LogLevel | 'all'>('all')
const viewport = ref<HTMLElement | null>(null)

let subscription: LogSubscription | null = null
let streamId = ''
let lastSeq = 0

const levels: { value: LogLevel | 'all'; label: string }[] = [
  { value: 'all', label: 'ALL' },
  { value: 'debug', label: 'DEBUG' },
  { value: 'info', label: 'INFO' },
  { value: 'warning', label: 'WARN' },
  { value: 'error', label: 'ERROR' },
  { value: 'critical', label: 'CRIT' },
]

const filtered = computed(() =>
  levelFilter.value === 'all'
    ? entries.value
    : entries.value.filter((entry) => entry.level === levelFilter.value),
)

async function connect(since = 0): Promise<void> {
  if (!hasBackend.value) {
    connection.value = 'mock'
    return
  }
  connection.value = 'connecting'
  try {
    subscription = await subscribeLogs({
      since,
      streamId: streamId || undefined,
      onOpen: () => {
        connection.value = 'connected'
      },
      onMessage: (message) => {
        if (message.type === 'stream') {
          streamId = message.id
          if (message.reset) {
            entries.value = []
            lastSeq = 0
          }
          return
        }
        if (message.type === 'gap') {
          gapNotice.value = message.count
          return
        }
        if (message.type === 'error') {
          connection.value = 'disconnected'
          return
        }
        lastSeq = Math.max(lastSeq, message.seq)
        entries.value.push(message)
        if (entries.value.length > MAX_ENTRIES) {
          entries.value.splice(0, entries.value.length - MAX_ENTRIES)
        }
      },
      onError: () => {
        connection.value = 'disconnected'
      },
    })
  } catch {
    connection.value = 'disconnected'
  }
}

function reconnect(): void {
  void subscription?.stop()
  subscription = null
  void connect(lastSeq)
}

function clearView(): void {
  entries.value = []
  gapNotice.value = 0
}

watch([filtered, follow], async () => {
  if (!follow.value) return
  await nextTick()
  const el = viewport.value
  if (el) {
    el.scrollTop = el.scrollHeight
  }
})

onMounted(() => void connect())

onBeforeUnmount(() => {
  void subscription?.stop()
  subscription = null
})

function formatTime(timestamp: string): string {
  const date = new Date(timestamp)
  return Number.isNaN(date.getTime()) ? timestamp : date.toLocaleTimeString()
}

const connectionText = computed(() => {
  if (connection.value === 'connected') return 'LIVE'
  if (connection.value === 'connecting') return 'CONNECTING'
  if (connection.value === 'mock') return 'MOCK'
  return t('views.custom.logs.disconnected', '日志流已断开。')
})
</script>

<template>
  <div class="dashboard-page qc-page qc-logs-page" :class="{ 'is-dark': isDark }">
    <div class="dashboard-shell qc-shell">
      <div class="dashboard-header">
        <div class="dashboard-header-main">
          <h1 class="dashboard-title">{{ t('views.custom.logs.title', '日志') }}</h1>
          <div class="dashboard-subtitle">
            {{ t('views.custom.logs.subtitle', '插件运行日志，实时刷新。') }}
          </div>
        </div>
      </div>

      <v-alert
        v-if="!hasBackend"
        type="info"
        variant="tonal"
        class="mb-4"
        :text="t('views.custom.common.mockBanner', '本地开发模式：未连接 AstrBot，当前展示为模拟数据，保存与同步不可用。')"
      />

      <div class="dashboard-card qc-logs-card">
        <div class="qc-logs-toolbar">
          <v-btn-toggle v-model="levelFilter" mandatory density="comfortable" variant="outlined">
            <v-btn v-for="level in levels" :key="level.value" :value="level.value" size="small">
              {{ level.label }}
            </v-btn>
          </v-btn-toggle>

          <div class="qc-log-actions">
            <v-switch v-model="follow" :label="t('views.custom.logs.follow', '自动滚动')" />
            <v-btn variant="tonal" size="small" :prepend-icon="mdiDeleteSweepOutline" @click="clearView">
              {{ t('views.custom.logs.clear', '清空显示') }}
            </v-btn>
            <v-btn v-if="connection === 'disconnected'" variant="tonal" size="small" color="primary" @click="reconnect">
              {{ t('views.custom.common.retry', '重试') }}
            </v-btn>
            <span class="qc-log-connection" :class="`qc-log-connection--${connection}`">
              {{ connectionText }}
            </span>
          </div>
        </div>

        <div ref="viewport" class="qc-log-viewport">
          <div v-if="gapNotice" class="qc-log-row">
            <span class="qc-log-time" />
            <span class="qc-log-level-badge qc-log-level-badge--warning">GAP</span>
            <span class="qc-log-message">
              {{ t('views.custom.logs.gap', '有 {count} 条日志因缓冲淘汰而缺失。').replace('{count}', String(gapNotice)) }}
            </span>
          </div>

          <div v-if="!filtered.length" class="qc-logs-empty">
            <div class="qc-logs-empty-title">{{ t('views.custom.logs.empty', '暂无日志。') }}</div>
          </div>

          <div v-for="entry in filtered" :key="entry.seq" class="qc-log-row">
            <span class="qc-log-time">{{ formatTime(entry.timestamp) }}</span>
            <span class="qc-log-level-badge" :class="`qc-log-level-badge--${entry.level}`">
              {{ entry.level.toUpperCase() }}
            </span>
            <div class="qc-log-message">
              {{ entry.message }}
              <pre v-if="entry.traceback" class="qc-log-traceback">{{ entry.traceback }}</pre>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>
