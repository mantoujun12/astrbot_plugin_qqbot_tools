/**
 * Data access for the plugin view, going through the AstrBot bridge
 * (window.AstrBotPluginView). Local `pnpm dev` has no bridge and falls back
 * to mock data; save/sync entry points are disabled in that mode and the UI
 * labels it explicitly (see common.mockBanner).
 */

import { getBridge } from '../bridge'
import { mockPluginConfig, mockRobotsConfig, mockStatus } from './mock'
import type {
  PluginConfig,
  RobotsConfig,
  StatusResponse,
  SyncTarget,
  StartSyncResult,
} from './types'

/** Backend endpoints, registered in core/web_api.py under /<plugin_name>/. */
const STATUS_ENDPOINT = 'status'
const CONFIG_ENDPOINT = 'config'
const ROBOTS_ENDPOINT = 'robots'
const SYNC_ENDPOINT = 'sync'

/** Error thrown by save endpoints when the submitted version is stale. */
export class ConfigConflictError extends Error {
  constructor(message: string) {
    super(message)
    this.name = 'ConfigConflictError'
  }
}

function isConflict(error: unknown): boolean {
  // The bridge only forwards `message` for plugin Web API errors; the backend
  // answers stale robot config writes with HTTP 409 and the localized
  // `web.robot_config_conflict` text of every shipped locale.
  return (
    error instanceof Error &&
    /409|conflict|重新载入|reload|перезагруз|再読み込み/i.test(error.message)
  )
}

export async function fetchStatus(): Promise<StatusResponse> {
  const bridge = getBridge()
  if (!bridge) {
    return mockStatus()
  }
  return (await bridge.apiGet(STATUS_ENDPOINT)) as StatusResponse
}

export async function fetchConfig(): Promise<PluginConfig> {
  const bridge = getBridge()
  if (!bridge) {
    return mockPluginConfig()
  }
  return (await bridge.apiGet(CONFIG_ENDPOINT)) as PluginConfig
}

export async function saveConfig(values: Partial<PluginConfig>): Promise<PluginConfig> {
  const bridge = getBridge()
  if (!bridge) {
    throw new Error('no backend: saving is unavailable in local dev')
  }
  return (await bridge.apiPost(CONFIG_ENDPOINT, values)) as PluginConfig
}

export async function fetchRobots(): Promise<RobotsConfig> {
  const bridge = getBridge()
  if (!bridge) {
    return mockRobotsConfig()
  }
  return (await bridge.apiGet(ROBOTS_ENDPOINT)) as RobotsConfig
}

/**
 * Persist the unified robot config.
 *
 * The payload carries the loaded `version` for optimistic concurrency; a
 * stale version raises ConfigConflictError so pages can ask the user to
 * reload instead of silently overwriting.
 */
export async function saveRobots(config: RobotsConfig): Promise<RobotsConfig> {
  const bridge = getBridge()
  if (!bridge) {
    throw new Error('no backend: saving is unavailable in local dev')
  }
  try {
    return (await bridge.apiPost(ROBOTS_ENDPOINT, {
      version: config.version,
      robots: config.robots,
    })) as RobotsConfig
  } catch (error) {
    if (isConflict(error)) {
      throw new ConfigConflictError(error instanceof Error ? error.message : String(error))
    }
    throw error
  }
}

/** Trigger a background sync; busy=true means a run is already active. */
export async function startSync(target: SyncTarget = 'all'): Promise<StartSyncResult> {
  const bridge = getBridge()
  if (!bridge) {
    throw new Error('no backend: sync is unavailable in local dev')
  }
  return (await bridge.apiPost(SYNC_ENDPOINT, { target })) as StartSyncResult
}
