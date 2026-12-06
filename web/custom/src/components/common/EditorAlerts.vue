<script setup lang="ts">
import { useBridge } from '../../composables/useBridge'

// Shared editor feedback: stale-config conflict banner, load error and the
// initial indeterminate load bar, in the order the editors always shown them.
defineProps<{
  conflict: boolean
  loadError: string
  loading: boolean
}>()

const emit = defineEmits<{ refresh: [] }>()

const { t } = useBridge()
</script>

<template>
  <v-alert v-if="conflict" type="warning" variant="tonal" class="mb-4">
    {{ t('views.custom.common.conflict', '配置已被其他页面更新，请刷新后重试。') }}
    <v-btn variant="text" size="small" class="ml-2" @click="emit('refresh')">
      {{ t('views.custom.common.refresh', '刷新') }}
    </v-btn>
  </v-alert>
  <v-alert v-if="loadError" type="error" variant="tonal" class="mb-4" :text="loadError" />
  <v-progress-linear v-if="loading" indeterminate color="primary" class="mb-4" rounded />
</template>
