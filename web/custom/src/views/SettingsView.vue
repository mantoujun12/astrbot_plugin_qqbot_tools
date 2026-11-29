<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useTheme } from 'vuetify'
import { fetchConfig, saveConfig } from '../api/client'
import ThemeColorField from '../components/settings/ThemeColorField.vue'
import { useBridge } from '../composables/useBridge'
import { applyThemeColors, resolveThemeColors } from '../theme'

const LANGUAGE_OPTIONS = [
  { value: 'zh-CN', title: '简体中文' },
  { value: 'en-US', title: 'English' },
  { value: 'ru-RU', title: 'Русский' },
  { value: 'ja-JP', title: '日本語' },
]

const { t, hasBackend } = useBridge()
const theme = useTheme()

const language = ref('zh-CN')
const primaryColor = ref('#3c96ca')
const secondaryColor = ref('#2f86bd')
const loading = ref(false)
const saving = ref(false)
const loadError = ref('')
const snackbar = ref(false)
const snackbarText = ref('')
const snackbarColor = ref('success')

onMounted(async () => {
  loading.value = true
  try {
    const config = await fetchConfig()
    language.value = config.language
    primaryColor.value = config.primary_color
    secondaryColor.value = config.secondary_color
  } catch (error) {
    loadError.value = error instanceof Error ? error.message : String(error)
  } finally {
    loading.value = false
  }
})

function notify(text: string, color: string): void {
  snackbarText.value = text
  snackbarColor.value = color
  snackbar.value = true
}

async function onSave(): Promise<void> {
  saving.value = true
  try {
    const saved = await saveConfig({
      language: language.value,
      primary_color: primaryColor.value,
      secondary_color: secondaryColor.value,
    })
    language.value = saved.language
    primaryColor.value = saved.primary_color
    secondaryColor.value = saved.secondary_color
    applyThemeColors(theme, resolveThemeColors(saved))
    notify(t('views.custom.common.saved', '已保存'), 'success')
  } catch (error) {
    notify(
      `${t('views.custom.common.saveFailed', '保存失败')}: ${
        error instanceof Error ? error.message : String(error)
      }`,
      'error',
    )
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <div class="qc-page">
    <header class="qc-header">
      <div class="qc-header-main">
        <h1 class="qc-title">{{ t('views.custom.settings.title', '设置') }}</h1>
        <p class="qc-subtitle">
          {{ t('views.custom.settings.subtitle', '插件日志语言与视图外观。') }}
        </p>
      </div>
      <div class="qc-header-actions">
        <v-btn
          color="primary"
          variant="flat"
          :loading="saving"
          :disabled="!hasBackend || loading"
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
    <v-alert v-if="loadError" type="error" variant="tonal" class="mb-4" :text="loadError" />
    <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-4" rounded />

    <v-card flat border rounded="card">
      <v-card-text>
        <v-select
          v-model="language"
          :items="LANGUAGE_OPTIONS"
          :label="t('views.custom.settings.language', '日志语言')"
          :hint="t('views.custom.settings.languageHint', '仅影响插件日志输出语言。')"
          persistent-hint
          variant="outlined"
          density="comfortable"
          class="mb-6"
          :disabled="!hasBackend"
        />

        <div class="text-subtitle-1 mb-1">
          {{ t('views.custom.settings.primaryColor', '主色') }}
        </div>
        <ThemeColorField
          v-model="primaryColor"
          :label="t('views.custom.settings.primaryColor', '主色')"
          :hint="t('views.custom.settings.colorHint', '使用 #RRGGBB 格式。')"
          :disabled="!hasBackend"
          class="mb-4"
        />

        <div class="text-subtitle-1 mb-1">
          {{ t('views.custom.settings.secondaryColor', '辅助色') }}
        </div>
        <ThemeColorField
          v-model="secondaryColor"
          :label="t('views.custom.settings.secondaryColor', '辅助色')"
          :hint="t('views.custom.settings.colorHint', '使用 #RRGGBB 格式。')"
          :disabled="!hasBackend"
        />
      </v-card-text>
    </v-card>

    <v-snackbar v-model="snackbar" :color="snackbarColor" :timeout="4000">
      {{ snackbarText }}
    </v-snackbar>
  </div>
</template>
