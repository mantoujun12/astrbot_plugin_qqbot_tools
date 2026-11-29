<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { mdiDeleteOutline, mdiPlus, mdiRobotOutline } from '@mdi/js'
import { useBridge } from '../composables/useBridge'
import { emptyRobot, useRobotsConfig } from '../composables/useRobotsConfig'

const { t, hasBackend, isDark } = useBridge()
const {
  config,
  robots,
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
const deleteTarget = ref('')

onMounted(() => void load())

const selected = computed(() => {
  const found = robots.value.find((robot) => keyOf(robot) === selectedId.value)
  return found ?? robots.value[0] ?? null
})

let draftSeq = 0
// Client-side selection keys for drafts that have no id/appid yet; kept out
// of the payload so placeholder values are never submitted.
const draftKeys = new WeakMap<object, string>()

function keyOf(robot: { id: string; appid: string }): string {
  if (robot.id) return robot.id
  if (robot.appid) return `appid:${robot.appid}`
  let key = draftKeys.get(robot)
  if (!key) {
    key = `draft:${++draftSeq}`
    draftKeys.set(robot, key)
  }
  return key
}

function select(robot: { id: string; appid: string }): void {
  selectedId.value = keyOf(robot)
}

function addRobot(): void {
  if (!config.value) return
  const robot = emptyRobot()
  config.value.robots.push(robot)
  select(robot)
}

function requestDelete(robot: { id: string; appid: string; name: string }): void {
  deleteTarget.value = keyOf(robot)
}

const deleteTargetName = computed(() => {
  const robot = robots.value.find((item) => keyOf(item) === deleteTarget.value)
  return robot?.name || robot?.appid || ''
})

function confirmDelete(): void {
  if (!config.value) return
  config.value.robots = config.value.robots.filter(
    (robot) => keyOf(robot) !== deleteTarget.value,
  )
  deleteTarget.value = ''
  selectedId.value = ''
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

const platformOptions = [
  { value: 'qq_official', title: 'qq_official' },
  { value: 'qq_official_webhook', title: 'qq_official_webhook' },
]
</script>

<template>
  <div class="dashboard-page qc-page qc-editor-page" :class="{ 'is-dark': isDark }">
    <div class="dashboard-shell qc-shell">
      <div class="dashboard-header">
        <div class="dashboard-header-main">
          <h1 class="dashboard-title">{{ t('views.custom.robots.title', '机器人') }}</h1>
          <div class="dashboard-subtitle">
            {{ t('views.custom.robots.subtitle', '维护 QQ 官方机器人凭证（AppID + ClientSecret），指令面板与自定义菜单共用这里的机器人。') }}
          </div>
        </div>
        <div class="dashboard-header-actions">
          <v-btn color="primary" :prepend-icon="mdiPlus" variant="tonal" :disabled="!config" @click="addRobot">
            {{ t('views.custom.robots.add', '添加机器人') }}
          </v-btn>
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
        <div class="qc-logs-empty-title">{{ t('views.custom.robots.empty.title', '还没有机器人') }}</div>
        <div class="dashboard-subtitle text-center">
          {{ t('views.custom.robots.empty.desc', '点击「添加机器人」，填写 QQ 开放平台机器人后台「开发设置」中的 AppID 与 ClientSecret。') }}
        </div>
        <v-btn color="primary" variant="tonal" class="mt-3" :prepend-icon="mdiPlus" @click="addRobot">
          {{ t('views.custom.robots.add', '添加机器人') }}
        </v-btn>
      </div>

      <div v-else-if="robots.length" class="dashboard-card qc-editor-shell">
        <div class="qc-editor-list">
          <div class="qc-editor-list-header">
            <v-select
              class="qc-editor-select"
              :model-value="selected ? keyOf(selected) : ''"
              :items="robots.map((robot) => ({ value: keyOf(robot), title: robot.name || robot.appid }))"
              hide-details
              @update:model-value="selectedId = $event"
            />
          </div>
          <v-list class="qc-editor-list-items" nav density="comfortable">
            <v-list-item
              v-for="robot in robots"
              :key="keyOf(robot)"
              :active="selected ? keyOf(selected) === keyOf(robot) : false"
              rounded
              :prepend-icon="mdiRobotOutline"
              @click="select(robot)"
            >
              <v-list-item-title>{{ robot.name || robot.appid }}</v-list-item-title>
              <v-list-item-subtitle>{{ robot.appid }} · {{ robot.platform }}</v-list-item-subtitle>
            </v-list-item>
          </v-list>
        </div>

        <div v-if="selected" class="qc-editor-detail">
          <div class="dashboard-section-head">
            <div>
              <div class="dashboard-section-title">{{ selected.name || selected.appid }}</div>
            </div>
            <div class="dashboard-section-actions">
              <v-btn color="error" variant="text" :prepend-icon="mdiDeleteOutline" @click="requestDelete(selected)">
                {{ t('views.custom.common.delete', '删除') }}
              </v-btn>
            </div>
          </div>

          <v-row>
            <v-col cols="12" md="6">
              <v-text-field
                v-model="selected.name"
                :label="t('views.custom.robots.field.name', '备注名')"
                :hint="t('views.custom.robots.field.nameHint', '仅用于在视图里区分机器人')"
                persistent-hint
                maxlength="64"
              />
            </v-col>
            <v-col cols="12" md="6">
              <v-select v-model="selected.platform" :items="platformOptions" :label="t('views.custom.robots.field.platform', '平台类型')" />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field
                v-model="selected.appid"
                :label="t('views.custom.robots.field.appid', 'AppID')"
                :hint="t('views.custom.robots.field.appidHint', 'QQ 机器人后台 → 开发设置 → 机器人基本信息')"
                persistent-hint
              />
            </v-col>
            <v-col cols="12" md="6">
              <v-text-field
                v-model="selected.secret"
                type="password"
                :label="t('views.custom.robots.field.secret', 'ClientSecret')"
                :hint="
                  selected.secret_set
                    ? `${t('views.custom.robots.field.secretKeep', '留空保持不变')} (${selected.secret_masked})`
                    : t('views.custom.robots.field.secretHint', '仅掩码显示；留空表示沿用已保存的密钥')
                "
                persistent-hint
                autocomplete="new-password"
              />
            </v-col>
          </v-row>
        </div>
      </div>

      <v-dialog :model-value="Boolean(deleteTarget)" max-width="480" @update:model-value="deleteTarget = ''">
        <v-card class="dashboard-dialog-card">
          <v-card-title class="text-h3 pa-4 pb-0 pl-6">
            {{ t('views.custom.robots.deleteConfirm.title', '删除机器人') }}
          </v-card-title>
          <v-card-text class="px-5 pb-2">
            {{
              t('views.custom.robots.deleteConfirm.text', '确定删除机器人「{name}」吗？其指令面板与自定义菜单配置会一并删除，线上已写入的内容不会被清理。').replace(
                '{name}',
                deleteTargetName,
              )
            }}
          </v-card-text>
          <v-card-actions class="justify-end px-5 pb-5">
            <v-btn variant="text" @click="deleteTarget = ''">
              {{ t('views.custom.common.cancel', '取消') }}
            </v-btn>
            <v-btn color="error" variant="flat" @click="confirmDelete">
              {{ t('views.custom.common.delete', '删除') }}
            </v-btn>
          </v-card-actions>
        </v-card>
      </v-dialog>

      <v-snackbar v-model="snackbar" :color="snackbarColor" :timeout="4000">
        {{ snackbarText }}
      </v-snackbar>
    </div>
  </div>
</template>
