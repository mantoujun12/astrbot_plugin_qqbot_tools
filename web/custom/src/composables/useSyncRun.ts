/**
 * Shared sync run state (global singleton).
 *
 * The status page's sync card and any other trigger entry share this state:
 * after triggering from anywhere, the status page picks up the progress
 * display without re-triggering.
 */

import { computed, readonly, ref } from 'vue'
import { startSync } from '../api/client'
import {
  initialSyncState,
  reduceSyncEvent,
  subscribeSyncRun,
  type SyncSubscription,
} from '../api/sync'
import { useBridge } from './useBridge'
import type { SyncRunState, SyncTarget } from '../api/types'

const state = ref<SyncRunState>(initialSyncState())
const attaching = ref(false)

let subscription: SyncSubscription | null = null
let attachSeq = 0

/** Release only the established subscription, without invalidating pending
    attaches; used when handing over between streams. */
async function releaseSubscription(): Promise<void> {
  const current = subscription
  subscription = null
  if (current) {
    await current.stop()
  }
}

/** Stop subscribing and invalidate pending attaches (they unsubscribe once
    they receive their id). */
async function stopSubscription(): Promise<void> {
  attachSeq += 1
  await releaseSubscription()
}

function setError(error: unknown): void {
  state.value = {
    ...state.value,
    status: 'failed',
    error: error instanceof Error ? error.message : String(error),
  }
}

/**
 * Subscribe to the progress stream.
 *
 * since=0 replays the whole event buffer (the previous round is visible on
 * first entry); resuming passes the current lastSeq for only new events.
 */
async function subscribe(since: number, onFinish?: () => void): Promise<void> {
  const seq = ++attachSeq
  await releaseSubscription()
  if (seq !== attachSeq) {
    // Stopped or superseded while releasing the old stream.
    return
  }
  const next = await subscribeSyncRun({
    since,
    onEvent: (event) => {
      if (seq !== attachSeq) return
      state.value = reduceSyncEvent(state.value, event)
      if (event.type === 'finish') {
        void stopSubscription()
        // "idle" only means "nothing to resume", not a real finished sync;
        // no status refresh needed.
        if (event.reason !== 'idle') {
          onFinish?.()
        }
      }
    },
    onError: (error) => {
      if (seq !== attachSeq) return
      state.value = { ...state.value, status: 'failed', error: error.message }
    },
  })
  if (seq !== attachSeq) {
    // A newer subscription took over meanwhile; drop this one.
    await next.stop()
    return
  }
  subscription = next
}

export function useSyncRun() {
  const { hasBackend } = useBridge()

  /** Syncing needs the AstrBot backend; the entry is disabled in mock mode. */
  const available = computed(() => hasBackend.value)
  const running = computed(() => state.value.status === 'running')
  const hasRun = computed(() => state.value.status !== 'idle')

  /** Trigger a sync and subscribe to progress; when a run is already active,
      attach to its progress instead. */
  async function start(target: SyncTarget = 'all', options: { onFinish?: () => void } = {}): Promise<void> {
    if (!hasBackend.value) {
      throw new Error('no backend: sync is unavailable in local dev')
    }
    await startSync(target)
    try {
      await subscribe(0, options.onFinish)
    } catch (error) {
      // The task is already running; a failure here only affects progress
      // display, and the page must show the reason and allow reconnecting.
      setError(error)
    }
  }

  /** Attach to the current progress when entering the page; replays the last
      round when the run already finished. */
  function attach(onFinish?: () => void): void {
    if (!hasBackend.value || attaching.value) {
      return
    }
    attaching.value = true
    void subscribe(0, onFinish)
      .catch(setError)
      .finally(() => {
        attaching.value = false
      })
  }

  /** Manual reconnect: continue from the last received position. */
  function retry(onFinish?: () => void): void {
    if (!hasBackend.value) {
      return
    }
    void subscribe(state.value.lastSeq, onFinish).catch(setError)
  }

  return {
    state: readonly(state),
    available,
    running,
    hasRun,
    start,
    attach,
    retry,
    stop: stopSubscription,
  }
}
