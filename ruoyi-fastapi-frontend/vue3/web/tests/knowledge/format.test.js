import assert from 'node:assert/strict'
import {
  extractErrorMessage,
  formatBytes,
  formatCount,
  formatDateTime,
  formatDurationSeconds,
  formatPercent,
  formatScore,
  getFileExtension,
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

  console.log('knowledge format tests passed')
}

run()
