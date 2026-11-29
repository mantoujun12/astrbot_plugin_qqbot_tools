<script setup lang="ts">
import { computed } from 'vue'
import { isHexColor } from '../../theme'

// Compact color control for config-form rows: swatch + text field. The row's
// property-info column carries the label, so the field itself stays
// label-less and hint-less.
const props = defineProps<{
  modelValue: string
  label: string
  disabled?: boolean
}>()

const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const error = computed(() => Boolean(props.modelValue) && !isHexColor(props.modelValue))
</script>

<template>
  <div class="qc-color-control">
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
      :aria-label="label"
      :error="error"
      :disabled="disabled"
      hide-details
      @update:model-value="emit('update:modelValue', $event)"
    />
  </div>
</template>

<style scoped>
.qc-color-control {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
}

.qc-color-swatch {
  flex: 0 0 auto;
  width: 36px;
  height: 36px;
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
