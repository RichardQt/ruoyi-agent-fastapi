import assert from 'node:assert/strict'
import {
  extractReferencedIndices,
  linkifyCitationMarkers,
  parseCitationHref,
} from '../../plugins/ai/utils/knowledge/citations.js'

function run() {
  assert.equal(
    linkifyCitationMarkers('研发单位为兰州大学[1]，转化方式见[2]。', 2),
    '研发单位为兰州大学[1](#kb-cite-1)，转化方式见[2](#kb-cite-2)。'
  )

  // Out-of-range citation indices stay untouched
  assert.equal(
    linkifyCitationMarkers('保留[1]和越界[9]与[0]。', 2),
    '保留[1](#kb-cite-1)和越界[9]与[0]。'
  )

  // Code blocks and inline code are never modified
  assert.equal(
    linkifyCitationMarkers('正文[1] `arr[1]`\n```js\nconst x = list[1]\n```\n结尾[2]', 2),
    '正文[1](#kb-cite-1) `arr[1]`\n```js\nconst x = list[1]\n```\n结尾[2](#kb-cite-2)'
  )

  // Existing markdown links are not double-wrapped
  assert.equal(
    linkifyCitationMarkers('参考 [1](https://example.com) 和 [2]。', 2),
    '参考 [1](https://example.com) 和 [2](#kb-cite-2)。'
  )

  assert.deepEqual(
    extractReferencedIndices('要点[2]与[1]重复[2]，代码`a[3]`忽略，越界[8]忽略', 3),
    [1, 2]
  )

  assert.equal(parseCitationHref('#kb-cite-3'), 3)
  assert.equal(parseCitationHref('#kb-cite-0'), null)
  assert.equal(parseCitationHref('https://example.com'), null)

  console.log('knowledge citations tests passed')
}

run()
