<script setup lang="ts">
import { computed } from 'vue'
import { isHexColor } from '../../theme'

// Color control for config-form rows built on Vuetify's v-color-picker: a
// swatch button opens the picker in a menu, with a hex text field beside it.
// The row's property-info column carries the label, so the field itself stays
// label-less and hint-less.
const props = defineProps<{
  modelValue: string
  label: string
  disabled?: boolean
}>()

const emit = defineEmits<{ 'update:modelValue': [value: string] }>()

const valid = computed(() => isHexColor(props.modelValue))
const error = computed(() => Boolean(props.modelValue) && !valid.value)

function normalize(value: unknown): string {
  // v-color-picker with format="hex" emits #RRGGBB (or #RRGGBBAA with alpha);
  // strip any alpha channel so only #RRGGBB is persisted.
  const text = String(value ?? '').trim()
  return text.length > 7 ? text.slice(0, 7) : text
}
</script>

<template>
  <div class="qc-color-control">
    <v-menu :close-on-content-click="false" location="bottom start">
      <template #activator="{ props: menuProps }">
        <button
          v-bind="menuProps"
          class="qc-color-swatch"
          :class="{ 'qc-color-swatch--invalid': error }"
          :style="valid ? { background: modelValue } : undefined"
          :disabled="disabled"
          :aria-label="label"
          type="button"
        />
      </template>
      <v-color-picker
        :model-value="valid ? modelValue : undefined"
        format="hex"
        :modes="['hex']"
        hide-eye-dropper
        @update:model-value="emit('update:modelValue', normalize($event))"
      />
    </v-menu>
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

.qc-color-swatch--invalid {
  border-color: rgb(var(--v-theme-error));
}

.qc-color-swatch:disabled {
  cursor: not-allowed;
  opacity: 0.5;
}
</style>
