const originalTexts = new Map()

export function rememberOriginalText(reportId, text) {
  if (!reportId || !text) return
  if (originalTexts.size >= 20 && !originalTexts.has(reportId)) {
    originalTexts.delete(originalTexts.keys().next().value)
  }
  originalTexts.set(reportId, text)
}

export function getOriginalText(reportId) {
  return originalTexts.get(reportId) || ''
}
