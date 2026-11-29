/**
 * Live log SSE subscription (backend `/<plugin_name>/logs/events`).
 *
 * The stream opens with a `stream` event carrying the buffer instance id;
 * after a plugin reload the id changes and the client resets its cursor.
 */

import { getBridge } from '../bridge'
import type { LogStreamMessage } from './types'

const LOG_EVENTS_ENDPOINT = 'logs/events'

export interface LogSubscription {
  stop(): Promise<void>
}

function isLogStreamMessage(value: unknown): value is LogStreamMessage {
  if (!value || typeof value !== 'object') {
    return false
  }
  const type = (value as { type?: unknown }).type
  return type === 'log' || type === 'stream' || type === 'gap' || type === 'error'
}

export async function subscribeLogs(options: {
  since?: number
  streamId?: string
  onMessage(message: LogStreamMessage): void
  onOpen?(): void
  onError?(error: Error): void
}): Promise<LogSubscription> {
  const bridge = getBridge()
  if (!bridge) {
    throw new Error('no backend: logs are unavailable in local dev')
  }

  const params: Record<string, string | number> = { since: options.since ?? 0 }
  if (options.streamId) {
    params.streamId = options.streamId
  }

  const subscriptionId = await bridge.subscribeSSE(
    LOG_EVENTS_ENDPOINT,
    {
      onOpen: () => options.onOpen?.(),
      onMessage: (message) => {
        if (isLogStreamMessage(message.parsed)) {
          options.onMessage(message.parsed)
        }
      },
      onError: () => options.onError?.(new Error('log stream error')),
    },
    params,
  )

  return {
    async stop(): Promise<void> {
      await bridge.unsubscribeSSE(subscriptionId)
    },
  }
}
