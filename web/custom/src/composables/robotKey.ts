/**
 * Stable client-side selection key for a robot.
 *
 * Robots with an id use it; server-side placeholders fall back to the appid;
 * unsaved drafts get a WeakMap-backed key so the same object keeps its
 * selection across pages without leaking placeholder values into the payload.
 */

import { toRaw } from 'vue'

let draftSeq = 0
const draftKeys = new WeakMap<object, string>()

export function robotKey(robot: { id: string; appid: string }): string {
  if (robot.id) return robot.id
  if (robot.appid) return `appid:${robot.appid}`
  const raw = toRaw(robot)
  let key = draftKeys.get(raw)
  if (!key) {
    key = `draft:${++draftSeq}`
    draftKeys.set(raw, key)
  }
  return key
}
