const retentionMs = 30 * 24 * 60 * 60 * 1000
const maximumRecords = 10

interface Usage {
  id: string
  usedAt: number
}

function storageKey(accountId: string) {
  return `tongyu.recent-experts.${accountId}`
}

export function recentExpertUses(accountId: string): Usage[] {
  try {
    const records: Usage[] = JSON.parse(localStorage.getItem(storageKey(accountId)) ?? '[]')
    const cutoff = Date.now() - retentionMs
    return records.filter(record => typeof record?.id === 'string' && record.usedAt >= cutoff)
  } catch {
    return []
  }
}

export function rememberExpertUse(accountId: string, id: string) {
  const previous = recentExpertUses(accountId).filter(record => record.id !== id)
  const updated = [{ id, usedAt: Date.now() }, ...previous].slice(0, maximumRecords)
  try {
    localStorage.setItem(storageKey(accountId), JSON.stringify(updated))
  } catch {
    // Storage may be disabled in the current browser.
  }
}
