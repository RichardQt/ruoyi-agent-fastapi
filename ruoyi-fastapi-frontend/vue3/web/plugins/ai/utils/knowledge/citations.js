/**
 * 将回答文本中有效的引用标记（如 [1]、[2]）转换为可点击的锚点链接 [1](#kb-cite-1)，
 * 同时跳过围栏代码块、行内代码以及已有的 Markdown 链接。
 *
 * @param {string} markdown
 * @param {number} citationCount
 * @returns {string}
 */
export function linkifyCitationMarkers(markdown, citationCount) {
  const source = String(markdown || '')
  const maxIndex = Number(citationCount) || 0
  if (!source || maxIndex <= 0) return source

  const segments = source.split(/(```[\s\S]*?```|`[^`\n]+`)/g)
  return segments
    .map((segment, idx) => {
      // 奇数下标为代码块或行内代码，原样保留
      if (idx % 2 === 1) return segment
      return segment.replace(/\[(\d{1,2})\](?!\(|\[)/g, (match, numStr) => {
        const num = Number(numStr)
        if (!Number.isInteger(num) || num < 1 || num > maxIndex) {
          return match
        }
        return `[${num}](#kb-cite-${num})`
      })
    })
    .join('')
}

/**
 * 提取回答中实际引用的有效编号列表（升序去重）。
 *
 * @param {string} markdown
 * @param {number} citationCount
 * @returns {number[]}
 */
export function extractReferencedIndices(markdown, citationCount) {
  const source = String(markdown || '')
  const maxIndex = Number(citationCount) || 0
  if (!source || maxIndex <= 0) return []

  const found = new Set()
  const segments = source.split(/(```[\s\S]*?```|`[^`\n]+`)/g)
  for (let i = 0; i < segments.length; i += 2) {
    const matches = segments[i].matchAll(/\[(\d{1,2})\](?!\(|\[)/g)
    for (const m of matches) {
      const num = Number(m[1])
      if (Number.isInteger(num) && num >= 1 && num <= maxIndex) {
        found.add(num)
      }
    }
  }
  return Array.from(found).sort((a, b) => a - b)
}

/**
 * 解析引用锚点 href，返回 1-based 编号或 null。
 *
 * @param {string} href
 * @returns {number | null}
 */
export function parseCitationHref(href) {
  const match = /^#kb-cite-(\d+)$/.exec(String(href || '').trim())
  if (!match) return null
  const num = Number(match[1])
  return Number.isInteger(num) && num >= 1 ? num : null
}
