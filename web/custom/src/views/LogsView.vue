<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { mdiDeleteSweepOutline, mdiMagnify } from '@mdi/js'
import { subscribeLogs, type LogSubscription } from '../api/logs'
import { useBridge } from '../composables/useBridge'
import type { LogEvent, LogLevel } from '../api/types'

const MAX_ENTRIES = 1000

const { t, hasBackend, isDark } = useBridge()

const entries = ref<LogEvent[]>([])
const gapNotice = ref(0)
const follow = ref(true)
const connection = ref<'connecting' | 'connected' | 'disconnected' | 'mock'>('connecting')
const search = ref('')
const viewport = ref<HTMLElement | null>(null)

let subscription: LogSubscription | null = null
let streamId = ''
let lastSeq = 0

// Level filter chips and terminal palette ported from the host
// ConsoleDisplayer (features/console).
const LEVELS: { value: LogLevel; label: string }[] = [
  { value: 'debug', label: 'DEBUG' },
  { value: 'info', label: 'INFO' },
  { value: 'warning', label: 'WARNING' },
  { value: 'error', label: 'ERROR' },
  { value: 'critical', label: 'CRITICAL' },
]

// Concrete chip fills: the color pack is disabled ($color-pack: false), so
// palette names like "amber" resolve to nothing — use the host palette hexes.
const LEVEL_CHIP_COLORS: Record<LogLevel, string> = {
  debug: '#9e9e9e',
  info: '#90caf9',
  warning: '#ffc107',
  error: '#f44336',
  critical: '#9c27b0',
}

const LEVEL_TEXT_COLORS: Record<LogLevel, string> = {
  debug: '#9e9e9e',
  info: '#64b5f6',
  warning: '#ffb300',
  error: '#ef5350',
  critical: '#ab47bc',
}

const selectedLevels = ref<LogLevel[]>(LEVELS.map((level) => level.value))

function chipTextColor(level: LogLevel): string {
  return level === 'debug' || level === 'info' ? 'black' : 'white'
}

const filtered = computed(() => {
  const keyword = search.value.trim().toLowerCase()
  return entries.value.filter((entry) => {
    if (!selectedLevels.value.includes(entry.level)) {
      return false
    }
    if (!keyword) {
      return true
    }
    return (
      entry.message.toLowerCase().includes(keyword) ||
      (entry.traceback ?? '').toLowerCase().includes(keyword)
    )
  })
})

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
        </div>
        <div class="dashboard-header-actions">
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

      <v-alert
        v-if="!hasBackend"
        type="info"
        variant="tonal"
        class="mb-4"
        :text="t('views.custom.common.mockBanner', '本地开发模式：未连接 AstrBot，当前展示为模拟数据，保存与同步不可用。')"
      />

      <!-- Filter controls and terminal are ported from the host
           ConsoleDisplayer (features/console). -->
      <div class="console-wrapper">
        <div class="filter-controls">
          <v-chip-group v-model="selectedLevels" class="log-level-filters" column multiple>
            <v-chip
              v-for="level in LEVELS"
              :key="level.value"
              :value="level.value"
              filter
              variant="flat"
              size="small"
              class="font-weight-medium log-level-chip"
              :style="
                selectedLevels.includes(level.value)
                  ? { background: LEVEL_CHIP_COLORS[level.value], color: chipTextColor(level.value) }
                  : undefined
              "
            >
              {{ level.label }}
            </v-chip>
          </v-chip-group>
          <v-text-field
            v-model="search"
            class="log-search-field"
            density="compact"
            variant="solo-filled"
            flat
            hide-details
            single-line
            clearable
            :prepend-inner-icon="mdiMagnify"
            :aria-label="t('views.custom.logs.search', '搜索日志')"
            :placeholder="t('views.custom.logs.search', '搜索日志')"
          />
        </div>

        <div ref="viewport" class="console-term">
          <div v-if="gapNotice" class="console-log-line">
            <span class="console-log-time" />
            <span class="console-log-level" :style="{ color: LEVEL_TEXT_COLORS.warning }">GAP</span>
            <span class="console-log-message">
              {{ t('views.custom.logs.gap', '有 {count} 条日志因缓冲淘汰而缺失。').replace('{count}', String(gapNotice)) }}
            </span>
          </div>

          <div v-if="!filtered.length" class="console-empty">
            {{ t('views.custom.logs.empty', '暂无日志。') }}
          </div>

          <div v-for="entry in filtered" :key="entry.seq" class="console-log-line">
            <span class="console-log-time">{{ formatTime(entry.timestamp) }}</span>
            <span class="console-log-level" :style="{ color: LEVEL_TEXT_COLORS[entry.level] }">
              {{ entry.level.toUpperCase() }}
            </span>
            <div class="console-log-message">
              {{ entry.message }}
              <pre v-if="entry.traceback" class="console-log-traceback">{{ entry.traceback }}</pre>
            </div>
          </div>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
/* Terminal + filter styles ported from the host ConsoleDisplayer. */
.console-wrapper {
  display: flex;
  flex: 1 1 0;
  flex-direction: column;
  min-height: 0;
}

.filter-controls {
  display: flex;
  flex: 0 0 auto;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin-bottom: 10px;
}

.log-level-filters {
  flex: 0 1 auto;
}

.log-level-chip {
  letter-spacing: 0;
}

.log-search-field {
  flex: 1 1 280px;
  max-width: 520px;
  min-width: 160px;
}

.log-search-field :deep(.v-field) {
  border-radius: var(--astrbot-radius-control);
}

.console-term {
  flex: 1 1 auto;
  min-height: 0;
  padding: 14px;
  overflow-x: auto;
  overflow-y: auto;
  border-radius: var(--astrbot-radius-control);
  background: #17191c;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.75rem;
  line-height: 1.55;
}

.console-log-line {
  display: grid;
  grid-template-columns: max-content max-content minmax(0, 1fr);
  gap: 4px 12px;
  align-items: start;
  margin: 0;
  padding: 2px 5px;
  border-radius: 4px;
}

.console-log-line:hover {
  background: rgba(255, 255, 255, 0.04);
}

.console-log-time {
  color: #8a8a8a;
  white-space: nowrap;
}

.console-log-level {
  min-width: 4.5rem;
  font-weight: 700;
}

.console-log-message {
  min-width: 0;
  color: #c8c8c8;
  overflow-wrap: anywhere;
  white-space: pre-wrap;
}

.console-log-traceback {
  margin: 6px 0 2px;
  padding: 9px 11px;
  overflow: auto;
  border: 1px solid rgba(255, 255, 255, 0.08);
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.04);
  color: #a8a8a8;
  font: inherit;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.console-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  min-height: 200px;
  color: #8a8a8a;
}

@media (max-width: 699.98px) {
  .console-log-line {
    grid-template-columns: max-content max-content;
  }

  .console-log-message {
    grid-column: 1 / -1;
  }
}
</style>
