/**
 * Sync progress SSE subscription and event reduction.
 *
 * The backend runs syncs in the background (core/sync_runner.py); this module
 * only subscribes to the event stream and folds events into a render-ready
 * state.
 */

import { getBridge } from '../bridge'
import type { SyncEvent, SyncRunState } from './types'

/** Backend `/<plugin_name>/sync/events` (SSE). */
const SYNC_EVENTS_ENDPOINT = 'sync/events'

export interface SyncSubscription {
  stop(): Promise<void>
}

export function initialSyncState(): SyncRunState {
  return {
    status: 'idle',
    target: '',
    completed: 0,
    succeeded: 0,
    failed: 0,
    messages: [],
    platformStates: [],
    lastSeq: 0,
    error: '',
  }
}

function isSyncEvent(value: unknown): value is SyncEvent {
  if (!value || typeof value !== 'object') {
    return false
  }
  const type = (value as { type?: unknown }).type
  return type === 'message' || type === 'start' || type === 'platform' || type === 'finish'
}

/**
 * Fold one progress event into a new run state (pure function).
 *
 * A start event resets the whole round, so duplicate deliveries after a
 * reconnect still converge to a consistent state.
 */
export function reduceSyncEvent(state: SyncRunState, event: SyncEvent): SyncRunState {
  const next: SyncRunState = { ...state, lastSeq: Math.max(state.lastSeq, event.seq) }

  if (event.type === 'start') {
    return {
      ...next,
      status: 'running',
      target: event.target,
      completed: 0,
      succeeded: 0,
      failed: 0,
      messages: [],
      platformStates: [],
      error: '',
    }
  }

  if (event.type === 'message') {
    return { ...next, messages: [...next.messages, event.text] }
  }

  if (event.type === 'platform') {
    // One robot appears once per feature (panel/menu); key rows by both.
    const key = `${event.feature}:${event.pf_id}`
    const platformStates = [
      ...next.platformStates.filter((item) => `${item.feature}:${item.pf_id}` !== key),
      {
        pf_id: event.pf_id,
        feature: event.feature,
        name: event.name ?? '',
        appid: event.appid ?? '',
        index: event.index,
        status: event.status,
        saved: event.saved,
        action: event.action ?? '',
        error: event.error ?? '',
      },
    ].sort((a, b) => a.index - b.index || a.feature.localeCompare(b.feature))
    return {
      ...next,
      platformStates,
      completed: platformStates.length,
      succeeded: platformStates.filter((item) => item.status === 'ok').length,
      failed: platformStates.filter((item) => item.status === 'error').length,
    }
  }

  if (event.reason === 'idle') {
    // Synthetic terminal event for an empty buffer / cancelled run: there is
    // no real round to show, so drop leftovers (especially "running") and
    // return to a re-syncable idle state.
    return initialSyncState()
  }

  return {
    ...next,
    status: event.ok ? 'done' : 'failed',
    succeeded: event.succeeded ?? next.succeeded,
    failed: event.failed ?? next.failed,
    error: event.error ?? '',
  }
}

/**
 * Subscribe to the sync progress stream.
 *
 * Events at or below `since` are not replayed; pass 0 to replay the whole
 * buffer (seeing the previous round on first entry) or the current lastSeq
 * to only receive new events. The backend ends the stream after the round's
 * events; the frontend stops once a finish event arrives.
 */
export async function subscribeSyncRun(options: {
  since?: number
  onEvent(event: SyncEvent): void
  onOpen?(): void
  onError?(error: Error): void
}): Promise<SyncSubscription> {
  const bridge = getBridge()
  if (!bridge) {
    throw new Error('no backend: sync progress is unavailable in local dev')
  }

  const subscriptionId = await bridge.subscribeSSE(
    SYNC_EVENTS_ENDPOINT,
    {
      onOpen: () => options.onOpen?.(),
      onMessage: (message) => {
        if (isSyncEvent(message.parsed)) {
          options.onEvent(message.parsed)
        }
      },
      onError: () => options.onError?.(new Error('sync stream error')),
    },
    { since: options.since ?? 0 },
  )

  return {
    async stop(): Promise<void> {
      await bridge.unsubscribeSSE(subscriptionId)
    },
  }
}
