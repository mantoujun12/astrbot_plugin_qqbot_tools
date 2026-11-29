<script setup lang="ts">
import { computed } from 'vue'
import { isHexColor } from '../../theme'

const props = defineProps<{
  modelValue: string
  label: string
  hint?: string
  disabled?: boolean
}>()

const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const error = computed(() =>
  props.modelValue && !isHexColor(props.modelValue) ? props.hint ?? '' : '',
)
</script>

<template>
  <div class="d-flex align-center ga-3">
    <input
      class="qc-color-swatch"
      type="color"
      :value="isHexColor(modelValue) ? modelValue : '#3c96ca'"
      :disabled="disabled"
      :aria-label="label"
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
    />
    <v-text-field
      :model-value="modelValue"
      :label="label"
      :hint="hint"
      :error-messages="error"
      :disabled="disabled"
      density="comfortable"
      variant="outlined"
      persistent-hint
      hide-details="auto"
      @update:model-value="emit('update:modelValue', $event)"
    />
  </div>
</template>

<style scoped>
.qc-color-swatch {
  flex: 0 0 auto;
  width: 40px;
  height: 40px;
  padding: 0;
  border: 1px solid rgba(var(--v-theme-borderLight), 0.6);
  border-radius: var(--astrbot-radius-control);
  background: transparent;
  cursor: pointer;
}

.qc-color-swatch:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
</style>
