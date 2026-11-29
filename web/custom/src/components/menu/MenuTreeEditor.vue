<script setup lang="ts">
import { computed } from 'vue'
import { mdiDeleteOutline, mdiPlus } from '@mdi/js'
import { normalizeLink } from '../../api/menuLink'
import { useBridge } from '../../composables/useBridge'
import type { MenuEntry, MenuItemType } from '../../api/types'

const props = defineProps<{
  items: MenuEntry[]
  limits: { top_level_max: number; sub_items_max: number; name_max: number; sub_name_max: number }
  disabled?: boolean
}>()

const emit = defineEmits<{ 'update:items': [items: MenuEntry[]] }>()

const { t } = useBridge()

interface TreeNode {
  entry: MenuEntry
  index: number
  children: { entry: MenuEntry; index: number }[]
}

/** Group the flat entry list into top-level nodes with their sub-items. */
const tree = computed<TreeNode[]>(() => {
  const nodes: TreeNode[] = []
  const byName = new Map<string, TreeNode>()
  props.items.forEach((entry, index) => {
    if (entry.type === 'menu') {
      const node: TreeNode = { entry, index, children: [] }
      nodes.push(node)
      byName.set(entry.name, node)
    } else if (!entry.parent) {
      nodes.push({ entry, index, children: [] })
    }
  })
  props.items.forEach((entry, index) => {
    if (entry.parent) {
      byName.get(entry.parent)?.children.push({ entry, index })
    }
  })
  return nodes
})

const topLevelCount = computed(() => tree.value.length)

function update(mutator: (items: MenuEntry[]) => void): void {
  const next = props.items.map((item) => ({ ...item }))
  mutator(next)
  emit('update:items', next)
}

function addTop(kind: MenuItemType): void {
  update((items) => {
    if (kind === 'menu') {
      items.push({ type: 'menu', name: '' })
    } else if (kind === 'send_message') {
      items.push({ type: 'send_message', name: '', message: '', parent: '' })
    } else if (kind === 'link') {
      items.push({ type: 'link', name: '', link: '', parent: '' })
    } else {
      items.push({ type: 'switch', name: '', switch_id: '', default: false })
    }
  })
}

function addSub(parentName: string): void {
  update((items) => {
    items.push({ type: 'send_message', name: '', message: '', parent: parentName })
  })
}

function patchEntry(index: number, patch: Partial<MenuEntry>): void {
  update((items) => {
    const target = items[index]
    if (!target) return
    const oldName = target.name
    Object.assign(target, patch)
    // Keep sub-item parent references in sync when a sub-menu is renamed.
    if (patch.name !== undefined && target.type === 'menu' && patch.name !== oldName) {
      for (const item of items) {
        if (item.parent === oldName) {
          item.parent = patch.name
        }
      }
    }
  })
}

function removeEntry(index: number): void {
  update((items) => {
    const target = items[index]
    if (!target) return
    if (target.type === 'menu') {
      // Removing a sub-menu removes its children with it.
      items.splice(
        0,
        items.length,
        ...items.filter((item) => item.parent !== target.name && item !== target),
      )
      return
    }
    items.splice(index, 1)
  })
}

function linkHint(entry: MenuEntry): string {
  if (entry.type !== 'link' || !entry.link) {
    return ''
  }
  const normalized = normalizeLink(entry.link)
  return normalized && normalized !== entry.link ? normalized : ''
}

const typeOptions = computed(() => [
  { value: 'send_message', title: t('views.custom.menu.item.type.send_message', '发送消息') },
  { value: 'link', title: t('views.custom.menu.item.type.link', '链接跳转') },
  { value: 'switch', title: t('views.custom.menu.item.type.switch', '开关') },
  { value: 'menu', title: t('views.custom.menu.item.type.menu', '子菜单') },
])

function typeLabel(type: MenuItemType): string {
  return typeOptions.value.find((option) => option.value === type)?.title ?? type
}
</script>

<template>
  <div>
    <div class="d-flex flex-wrap align-center ga-2 mb-3">
      <v-btn
        color="primary"
        variant="tonal"
        size="small"
        :prepend-icon="mdiPlus"
        :disabled="disabled || topLevelCount >= limits.top_level_max"
        @click="addTop('send_message')"
      >
        {{ t('views.custom.menu.item.type.send_message', '发送消息') }}
      </v-btn>
      <v-btn
        color="primary"
        variant="tonal"
        size="small"
        :prepend-icon="mdiPlus"
        :disabled="disabled || topLevelCount >= limits.top_level_max"
        @click="addTop('link')"
      >
        {{ t('views.custom.menu.item.type.link', '链接跳转') }}
      </v-btn>
      <v-btn
        color="primary"
        variant="tonal"
        size="small"
        :prepend-icon="mdiPlus"
        :disabled="disabled || topLevelCount >= limits.top_level_max"
        @click="addTop('switch')"
      >
        {{ t('views.custom.menu.item.type.switch', '开关') }}
      </v-btn>
      <v-btn
        color="primary"
        variant="tonal"
        size="small"
        :prepend-icon="mdiPlus"
        :disabled="disabled || topLevelCount >= limits.top_level_max"
        @click="addTop('menu')"
      >
        {{ t('views.custom.menu.item.type.menu', '子菜单') }}
      </v-btn>
    </div>

    <div v-if="!tree.length" class="qc-config-item text-center" style="color: var(--qc-subtle)">
      {{ t('views.custom.menu.empty', '还没有菜单项。') }}
    </div>

    <div v-for="node in tree" :key="node.index" class="qc-config-item mb-3">
      <div class="d-flex align-center ga-2 mb-2">
        <v-chip size="x-small" variant="tonal" color="primary">{{ typeLabel(node.entry.type) }}</v-chip>
        <v-spacer />
        <v-btn
          v-if="node.entry.type === 'menu'"
          size="small"
          variant="text"
          :prepend-icon="mdiPlus"
          :disabled="disabled || node.children.length >= limits.sub_items_max"
          @click="addSub(node.entry.name)"
        >
          {{ t('views.custom.menu.addSub', '添加子项') }}
        </v-btn>
        <v-btn
          icon
          variant="text"
          color="error"
          size="small"
          :disabled="disabled"
          :aria-label="t('views.custom.common.delete', '删除')"
          @click="removeEntry(node.index)"
        >
          <v-icon :icon="mdiDeleteOutline" />
        </v-btn>
      </div>

      <v-row dense>
        <v-col cols="12" md="4">
          <v-text-field
            :model-value="node.entry.name"
            :label="t('views.custom.menu.item.name', '名称')"
            variant="outlined"
            density="comfortable"
            hide-details="auto"
            :disabled="disabled"
            @update:model-value="patchEntry(node.index, { name: $event })"
          />
        </v-col>
        <v-col v-if="node.entry.type === 'send_message'" cols="12" md="8">
          <v-text-field
            :model-value="node.entry.message"
            :label="t('views.custom.menu.item.message', '消息内容')"
            variant="outlined"
            density="comfortable"
            hide-details="auto"
            :disabled="disabled"
            @update:model-value="patchEntry(node.index, { message: $event })"
          />
        </v-col>
        <v-col v-else-if="node.entry.type === 'link'" cols="12" md="8">
          <v-text-field
            :model-value="node.entry.link"
            :label="t('views.custom.menu.item.link', '链接')"
            :hint="linkHint(node.entry)"
            persistent-hint
            variant="outlined"
            density="comfortable"
            hide-details="auto"
            :disabled="disabled"
            @update:model-value="patchEntry(node.index, { link: $event })"
          />
        </v-col>
        <template v-else-if="node.entry.type === 'switch'">
          <v-col cols="12" md="5">
            <v-text-field
              :model-value="node.entry.switch_id"
              :label="t('views.custom.menu.item.switchId', '开关标识 (switch_id)')"
              variant="outlined"
              density="comfortable"
              hide-details="auto"
              :disabled="disabled"
              @update:model-value="patchEntry(node.index, { switch_id: $event })"
            />
          </v-col>
          <v-col cols="12" md="3" class="d-flex align-center">
            <v-checkbox
              :model-value="node.entry.default"
              :label="t('views.custom.menu.item.switchDefault', '默认打开')"
              density="comfortable"
              hide-details
              :disabled="disabled"
              @update:model-value="patchEntry(node.index, { default: Boolean($event) })"
            />
          </v-col>
        </template>
      </v-row>

      <div v-if="node.entry.type === 'menu' && node.children.length" class="mt-3 pl-4">
        <div v-for="child in node.children" :key="child.index" class="qc-config-item mb-2">
          <div class="d-flex align-center ga-2 mb-2">
            <v-chip size="x-small" variant="tonal">{{ typeLabel(child.entry.type) }}</v-chip>
            <v-spacer />
            <v-btn
              icon
              variant="text"
              color="error"
              size="small"
              :disabled="disabled"
              :aria-label="t('views.custom.common.delete', '删除')"
              @click="removeEntry(child.index)"
            >
              <v-icon :icon="mdiDeleteOutline" />
            </v-btn>
          </div>
          <v-row dense>
            <v-col cols="12" md="3">
              <v-select
                :model-value="child.entry.type"
                :items="typeOptions.filter((option) => option.value !== 'menu' && option.value !== 'switch')"
                :label="t('views.custom.menu.item.type', '类型')"
                variant="outlined"
                density="comfortable"
                hide-details="auto"
                :disabled="disabled"
                @update:model-value="patchEntry(child.index, { type: $event })"
              />
            </v-col>
            <v-col cols="12" md="4">
              <v-text-field
                :model-value="child.entry.name"
                :label="t('views.custom.menu.item.name', '名称')"
                variant="outlined"
                density="comfortable"
                hide-details="auto"
                :disabled="disabled"
                @update:model-value="patchEntry(child.index, { name: $event })"
              />
            </v-col>
            <v-col v-if="child.entry.type === 'send_message'" cols="12" md="5">
              <v-text-field
                :model-value="child.entry.message"
                :label="t('views.custom.menu.item.message', '消息内容')"
                variant="outlined"
                density="comfortable"
                hide-details="auto"
                :disabled="disabled"
                @update:model-value="patchEntry(child.index, { message: $event })"
              />
            </v-col>
            <v-col v-else-if="child.entry.type === 'link'" cols="12" md="5">
              <v-text-field
                :model-value="child.entry.link"
                :label="t('views.custom.menu.item.link', '链接')"
                :hint="linkHint(child.entry)"
                persistent-hint
                variant="outlined"
                density="comfortable"
                hide-details="auto"
                :disabled="disabled"
                @update:model-value="patchEntry(child.index, { link: $event })"
              />
            </v-col>
          </v-row>
        </div>
      </div>
    </div>
  </div>
</template>
