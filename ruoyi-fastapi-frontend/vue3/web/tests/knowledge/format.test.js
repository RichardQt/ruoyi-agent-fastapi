import assert from 'node:assert/strict'
import {
  CHUNK_METHOD_OPTIONS,
  computeSmoothProgress,
  extractErrorMessage,
  extractLatestProgressLine,
  formatBytes,
  formatCount,
  formatDateTime,
  formatDurationSeconds,
  formatPercent,
  formatScore,
  getChunkMethodOption,
  getFileExtension,
  getNormalizedFileExtension,
  getSupportedChunkMethodOptions,
  normalizeRunStatus,
} from '../../plugins/ai/utils/knowledge/format.js'

function run() {
  assert.equal(formatBytes(0), '0 B')
  assert.equal(formatBytes(1024), '1.0 KB')
  assert.equal(formatBytes(19794), '19.3 KB')
  assert.equal(formatBytes(2 * 1024 * 1024), '2.0 MB')

  assert.equal(formatCount(12), '12')
  assert.equal(formatCount(15400), '15.4K')
  assert.equal(formatCount(2500000), '2.5M')

  assert.equal(formatPercent(0), 0)
  assert.equal(formatPercent(0.456), 46)
  assert.equal(formatPercent(1), 100)
  assert.equal(formatPercent(75), 75)

  assert.equal(formatScore(0.876), '87.6%')
  assert.equal(formatScore(null), '—')

  assert.equal(formatDateTime('2026-08-17T11:18:52'), '2026-08-17 11:18:52')
  assert.equal(formatDateTime(''), '—')

  assert.equal(formatDurationSeconds(6.04068), '6.0s')
  assert.equal(formatDurationSeconds(125), '2m 5s')

  assert.equal(getFileExtension('成果汇总.xlsx', 'xlsx'), 'XLSX')
  assert.equal(getFileExtension('report.pdf'), 'PDF')
  assert.equal(getFileExtension('README'), 'FILE')

  assert.deepEqual(normalizeRunStatus('RUNNING'), {
    key: 'running',
    tone: 'primary',
    isRunning: true,
  })
  assert.deepEqual(normalizeRunStatus('DONE'), { key: 'done', tone: 'success', isRunning: false })
  assert.deepEqual(normalizeRunStatus('FAIL'), { key: 'fail', tone: 'danger', isRunning: false })
  assert.deepEqual(normalizeRunStatus('UNSTART'), {
    key: 'unstart',
    tone: 'info',
    isRunning: false,
  })

  assert.equal(
    extractErrorMessage(
      { response: { data: { detail: { message: '无权访问该私有知识库' } } } },
      'fallback'
    ),
    '无权访问该私有知识库'
  )
  assert.equal(extractErrorMessage({ message: 'Network Error' }, 'fallback'), 'Network Error')
  assert.equal(extractErrorMessage(null, 'fallback'), 'fallback')

  assert.equal(CHUNK_METHOD_OPTIONS.length, 13)
  assert.deepEqual(
    CHUNK_METHOD_OPTIONS.map((item) => item.value),
    [
      'naive',
      'manual',
      'qa',
      'table',
      'paper',
      'book',
      'laws',
      'presentation',
      'picture',
      'one',
      'knowledge_graph',
      'email',
      'tag',
    ]
  )
  assert.ok(CHUNK_METHOD_OPTIONS.every((item) => item.labelKey && item.descKey))
  assert.equal(getChunkMethodOption('QA')?.value, 'qa')
  assert.equal(getChunkMethodOption('knowledge_graph')?.descKey, 'knowledgeBase.chunkMethodDescs.knowledgeGraph')
  assert.equal(getChunkMethodOption('bad_method'), null)

  assert.equal(extractLatestProgressLine(''), '')
  assert.equal(
    extractLatestProgressLine('11:45:01 Start parsing\n\n  11:45:03 Extracting QA pairs  \n'),
    '11:45:03 Extracting QA pairs'
  )

  assert.equal(computeSmoothProgress(7, 100), 100)
  assert.equal(computeSmoothProgress(7, 25), 25)
  const crept = computeSmoothProgress(7, 7)
  assert.ok(crept > 7 && crept < 92)
  assert.equal(computeSmoothProgress(92, 7), 92)

  assert.equal(getNormalizedFileExtension('notes.markdown'), 'markdown')
  assert.equal(getNormalizedFileExtension('contract.DOCX', '.docx'), 'docx')
  assert.equal(getNormalizedFileExtension('README'), '')

  assert.deepEqual(
    getSupportedChunkMethodOptions('contract.docx').map((item) => item.value),
    ['naive', 'manual', 'qa', 'book', 'laws', 'one', 'knowledge_graph']
  )
  assert.deepEqual(
    getSupportedChunkMethodOptions('a.doc').map((item) => item.value),
    ['naive', 'manual', 'qa', 'book', 'laws', 'one', 'knowledge_graph']
  )
  assert.deepEqual(
    getSupportedChunkMethodOptions('paper.pdf').map((item) => item.value),
    ['naive', 'manual', 'qa', 'paper', 'book', 'laws', 'presentation', 'one', 'knowledge_graph']
  )
  assert.deepEqual(
    getSupportedChunkMethodOptions('data.xlsx').map((item) => item.value),
    ['naive', 'qa', 'table', 'knowledge_graph', 'tag']
  )
  assert.deepEqual(
    getSupportedChunkMethodOptions('slides.pptx').map((item) => item.value),
    ['presentation', 'knowledge_graph']
  )
  assert.deepEqual(
    getSupportedChunkMethodOptions('scan.png').map((item) => item.value),
    ['picture', 'knowledge_graph']
  )
  assert.deepEqual(
    getSupportedChunkMethodOptions('mail.eml').map((item) => item.value),
    ['knowledge_graph', 'email']
  )
  assert.deepEqual(
    getSupportedChunkMethodOptions('notes.markdown').map((item) => item.value),
    ['naive', 'qa', 'knowledge_graph']
  )
  assert.equal(getSupportedChunkMethodOptions('README').length, 13)
  assert.equal(getSupportedChunkMethodOptions('file.unknown').length, 13)

  console.log('knowledge format tests passed')
}

run()
