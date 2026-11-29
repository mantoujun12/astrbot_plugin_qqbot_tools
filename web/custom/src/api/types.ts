/**
 * Backend contract types for the plugin view Web API.
 *
 * Endpoints live under /<plugin_name>/ and are registered in
 * core/web_api.py; keep these types in sync with the backend payloads.
 */

// ---------------------------------------------------------------------------
// Plugin config (GET/POST config)
// ---------------------------------------------------------------------------

export interface PluginConfig {
  language: string
  primary_color: string
  secondary_color: string
}

// ---------------------------------------------------------------------------
// Unified robot config (GET/POST robots)
// ---------------------------------------------------------------------------

export type SceneKey = 'c2c' | 'group' | 'channel' | 'dm'

export interface PanelItem {
  name: string
  desc: string
}

export interface PanelScene {
  enabled: boolean
  items: PanelItem[]
}

export type MenuItemType = 'send_message' | 'link' | 'switch' | 'menu'

/** Flat menu editor entry; `parent` references a sub-menu's name. */
export interface MenuEntry {
  type: MenuItemType
  name: string
  parent?: string
  message?: string
  link?: string
  switch_id?: string
  default?: boolean
}

export interface Robot {
  id: string
  name: string
  appid: string
  platform: string
  /** Masked secret from the backend; never the plaintext. */
  secret_masked?: string
  secret_set?: boolean
  /** Plaintext secret, only present in submissions (empty = keep stored). */
  secret?: string
  panel: {
    scenes: Record<SceneKey, PanelScene>
  }
  menu: {
    enabled: boolean
    items: MenuEntry[]
  }
}

export interface PanelLimits {
  name_max: number
  desc_max: number
  items_max: number
}

export interface MenuLimits {
  top_level_max: number
  sub_items_max: number
  name_max: number
  sub_name_max: number
}

export interface RobotsConfig {
  version: number
  robots: Robot[]
  available_scenes: SceneKey[]
  panel_limits: PanelLimits
  menu_limits: MenuLimits
}

// ---------------------------------------------------------------------------
// Status overview (GET status)
// ---------------------------------------------------------------------------

export interface RobotSceneStatus {
  enabled: boolean
  items: number
  panel_id: string
  synced: boolean
}

export interface RobotStatus {
  id: string
  name: string
  appid: string
  platform: string
  panel: {
    scenes: Record<SceneKey, RobotSceneStatus>
  }
  menu: {
    enabled: boolean
    top_level: number
    sub_items: number
    total: number
    synced: boolean
  }
}

export interface StatusResponse {
  plugin: { name: string; version: string }
  language: string
  sync: { running: boolean }
  counts: {
    robots: number
    panel_items: number
    panel_scenes: number
    menu_items: number
    menu_enabled: number
  }
  robots: RobotStatus[]
}

// ---------------------------------------------------------------------------
// Sync (POST sync + GET sync/events SSE)
// ---------------------------------------------------------------------------

export type SyncTarget = 'all' | 'panel' | 'menu'

export interface StartSyncResult {
  started: boolean
  busy: boolean
  target: SyncTarget
}

export type SyncEvent =
  | { type: 'start'; target: SyncTarget; seq: number }
  | { type: 'message'; feature: string; text: string; seq: number }
  | {
      type: 'platform'
      feature: 'panel' | 'menu'
      pf_id: string
      name: string
      appid: string
      index: number
      total: number
      status: 'ok' | 'error'
      saved: number
      action?: string
      error?: string | null
      seq: number
    }
  | {
      type: 'finish'
      ok: boolean
      reason: string
      target?: SyncTarget
      succeeded?: number
      failed?: number
      error?: string
      phases?: Record<string, { succeeded: number; failed: number }>
      seq: number
    }

export interface PlatformRunState {
  pf_id: string
  feature: string
  name: string
  appid: string
  index: number
  status: 'ok' | 'error'
  saved: number
  action: string
  error: string
}

export interface SyncRunState {
  status: 'idle' | 'running' | 'done' | 'failed'
  target: SyncTarget | ''
  completed: number
  succeeded: number
  failed: number
  messages: string[]
  platformStates: PlatformRunState[]
  lastSeq: number
  error: string
}

// ---------------------------------------------------------------------------
// Logs (GET logs/events SSE)
// ---------------------------------------------------------------------------

export type LogLevel = 'debug' | 'info' | 'warning' | 'error' | 'critical'

export interface LogEvent {
  type: 'log'
  seq: number
  timestamp: string
  level: LogLevel
  message: string
  traceback?: string
}

export interface LogStreamEvent {
  type: 'stream'
  id: string
  reset: boolean
}

export interface LogGapEvent {
  type: 'gap'
  first_seq: number
  last_seq: number
  count: number
}

export interface LogErrorEvent {
  type: 'error'
  code: string
}

export type LogStreamMessage = LogEvent | LogStreamEvent | LogGapEvent | LogErrorEvent
