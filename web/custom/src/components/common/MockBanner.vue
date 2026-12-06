<script setup lang="ts">
import { useBridge } from '../../composables/useBridge'

const { t } = useBridge()
</script>

<template>
  <v-alert
    type="info"
    variant="tonal"
    class="mb-4"
    :text="t('views.custom.common.mockBanner', '本地开发模式：未连接 AstrBot，当前展示为模拟数据，保存与同步不可用。')"
  />
</template>
