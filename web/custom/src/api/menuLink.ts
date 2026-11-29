/**
 * Frontend mirror of core/menu.py's normalize_link: QQ requires menu links to
 * start with https://, so a missing scheme or an accidental http:// prefix is
 * completed here. Must stay consistent with the backend implementation.
 */
export function normalizeLink(value: string): string | null {
  const trimmed = value.trim()
  if (!trimmed) {
    return null
  }
  const lowered = trimmed.toLowerCase()
  if (lowered.startsWith('https://')) {
    return 'https://' + trimmed.slice('https://'.length)
  }
  if (lowered.startsWith('http://')) {
    return 'https://' + trimmed.slice('http://'.length)
  }
  if (trimmed.startsWith('//')) {
    return 'https:' + trimmed
  }
  return 'https://' + trimmed
}
