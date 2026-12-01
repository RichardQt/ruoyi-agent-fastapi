<template>
  <div class="kb-retrieval">
    <div class="kb-retrieval__query-panel">
      <div class="kb-retrieval__input-row">
        <el-input
          v-model="question"
          type="textarea"
          :rows="3"
          resize="none"
          :placeholder="t('plugin.ai:knowledgeBase.retrievalPlaceholder')"
          @keydown.ctrl.enter.prevent="runRetrieval"
          @keydown.meta.enter.prevent="runRetrieval"
        />
      </div>

      <div class="kb-retrieval__controls">
        <div class="kb-control-item is-wide">
          <label class="kb-control-label">{{
            t('plugin.ai:knowledgeBase.retrievalTargetKbs')
          }}</label>
          <el-select
            v-model="targetDatasetIds"
            multiple
            collapse-tags
            collapse-tags-tooltip
            filterable
            style="width: 100%"
            :placeholder="t('plugin.ai:knowledgeBase.retrievalSelectKbs')"
          >
            <el-option
              v-for="ds in allDatasets"
              :key="ds.id"
              :label="ds.name"
              :value="ds.id"
            >
              <div class="kb-ds-option">
                <span>{{ ds.name }}</span>
                <span class="kb-ds-option__tag">
                  {{
                    ds.visibility === 'public'
                      ? t('plugin.ai:knowledgeBase.visibilityPublic')
                      : t('plugin.ai:knowledgeBase.visibilityPrivate')
                  }}
                </span>
              </div>
            </el-option>
          </el-select>
        </div>

        <div class="kb-control-item">
          <label class="kb-control-label">{{ t('plugin.ai:knowledgeBase.retrievalTopK') }}</label>
          <el-input-number
            v-model="topK"
            :min="1"
            :max="50"
            size="default"
            controls-position="right"
          />
        </div>

        <div class="kb-control-item">
          <label class="kb-control-label">
            {{ t('plugin.ai:knowledgeBase.retrievalThreshold') }}
            <span class="kb-tabular">({{ similarityThreshold.toFixed(2) }})</span>
          </label>
          <el-slider
            v-model="similarityThreshold"
            :min="0"
            :max="1"
            :step="0.05"
            :show-tooltip="false"
          />
        </div>

        <div class="kb-control-item">
          <label class="kb-control-label">
            {{ t('plugin.ai:knowledgeBase.retrievalVectorWeight') }}
            <span class="kb-tabular">({{ vectorWeight.toFixed(2) }})</span>
          </label>
          <el-slider
            v-model="vectorWeight"
            :min="0"
            :max="1"
            :step="0.05"
            :show-tooltip="false"
          />
        </div>

        <div class="kb-control-item is-switch">
          <label class="kb-control-label">{{ t('plugin.ai:knowledgeBase.retrievalUseKg') }}</label>
          <el-switch v-model="useKg" />
        </div>

        <div class="kb-control-submit">
          <el-button
            type="primary"
            :loading="searching"
            :disabled="!question.trim() || targetDatasetIds.length === 0"
            @click="runRetrieval"
          >
            <el-icon><Search /></el-icon>
            <span>{{ t('plugin.ai:knowledgeBase.retrievalRun') }}</span>
          </el-button>
        </div>
      </div>
    </div>

    <div class="kb-retrieval__results">
      <div
        v-if="searching"
        class="kb-retrieval__skeleton"
        aria-hidden="true"
      >
        <div
          v-for="n in 3"
          :key="n"
          class="kb-retrieval-skel"
        />
      </div>

      <div
        v-else-if="!hasSearched"
        class="kb-retrieval__empty"
      >
        <el-icon
          class="kb-retrieval__empty-icon"
          :size="32"
        >
          <Search />
        </el-icon>
        <p class="kb-retrieval__empty-title">
          {{ t('plugin.ai:knowledgeBase.retrievalReadyTitle') }}
        </p>
        <p class="kb-retrieval__empty-desc">
          {{ t('plugin.ai:knowledgeBase.retrievalReadyDesc') }}
        </p>
      </div>

      <div
        v-else-if="results.length === 0"
        class="kb-retrieval__empty"
      >
        <p class="kb-retrieval__empty-title">
          {{ t('plugin.ai:knowledgeBase.retrievalNoHitsTitle') }}
        </p>
        <p class="kb-retrieval__empty-desc">
          {{ t('plugin.ai:knowledgeBase.retrievalNoHitsDesc') }}
        </p>
      </div>

      <template v-else>
        <div class="kb-retrieval__summary">
          <span class="kb-retrieval__total kb-tabular">
            {{ t('plugin.ai:knowledgeBase.retrievalHitCount', { count: visibleResults.length }) }}
          </span>
          <div
            v-if="docAggs.length > 0"
            class="kb-retrieval__aggs"
          >
            <button
              type="button"
              class="kb-agg-pill"
              :class="{ 'is-active': selectedDocFilter === '' }"
              @click="selectedDocFilter = ''"
            >
              {{ t('plugin.ai:knowledgeBase.docStatus.all') }}
            </button>
            <button
              v-for="agg in docAggs"
              :key="agg.docId || agg.docName"
              type="button"
              class="kb-agg-pill"
              :class="{ 'is-active': selectedDocFilter === agg.docName }"
              @click="selectedDocFilter = selectedDocFilter === agg.docName ? '' : agg.docName"
            >
              <span>{{ agg.docName }}</span>
              <span class="kb-agg-pill__count kb-tabular">{{ agg.count }}</span>
            </button>
          </div>
        </div>

        <div class="kb-retrieval__list">
          <article
            v-for="(item, index) in visibleResults"
            :key="item.id || index"
            class="kb-hit-card"
          >
            <header class="kb-hit-card__head">
              <div class="kb-hit-card__title">
                <span class="kb-hit-rank kb-tabular">#{{ index + 1 }}</span>
                <span
                  class="kb-hit-doc"
                  :title="item.documentName"
                >
                  {{ item.documentName || t('plugin.ai:knowledgeBase.unknownDocument') }}
                </span>
              </div>

              <div class="kb-hit-card__scores kb-tabular">
                <span
                  v-if="item.similarity !== null && item.similarity !== undefined"
                  class="kb-score-chip is-primary"
                >
                  {{ t('plugin.ai:knowledgeBase.scoreSimilarity') }}
                  {{ formatScore(item.similarity) }}
                </span>
                <span
                  v-if="item.vectorSimilarity !== null && item.vectorSimilarity !== undefined"
                  class="kb-score-chip"
                >
                  {{ t('plugin.ai:knowledgeBase.scoreVector') }}
                  {{ formatScore(item.vectorSimilarity) }}
                </span>
                <span
                  v-if="item.termSimilarity !== null && item.termSimilarity !== undefined"
                  class="kb-score-chip"
                >
                  {{ t('plugin.ai:knowledgeBase.scoreTerm') }}
                  {{ formatScore(item.termSimilarity) }}
                </span>
                <el-button
                  link
                  size="small"
                  @click="copyChunk(item.content)"
                >
                  <el-icon><CopyDocument /></el-icon>
                </el-button>
              </div>
            </header>

            <pre class="kb-hit-card__content">{{ item.content }}</pre>

            <div
              v-if="item.importantKeywords?.length"
              class="kb-hit-card__keywords"
            >
              <el-tag
                v-for="kw in item.importantKeywords"
                :key="kw"
                size="small"
                effect="plain"
              >
                {{ kw }}
              </el-tag>
            </div>
          </article>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { CopyDocument, Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useI18n } from '../../../i18n'
import { retrieveKnowledge } from '../../../api/knowledge'
import { extractErrorMessage, formatScore } from '../../../utils/knowledge/format'

const props = defineProps({
  dataset: { type: Object, required: true },
  allDatasets: { type: Array, default: () => [] },
})

const { t } = useI18n()

const question = ref('')
const targetDatasetIds = ref([props.dataset.id])
const topK = ref(10)
const similarityThreshold = ref(0.2)
const vectorWeight = ref(0.3)
const useKg = ref(false)
const searching = ref(false)
const hasSearched = ref(false)
const results = ref([])
const docAggs = ref([])
const selectedDocFilter = ref('')

watch(
  () => props.dataset?.id,
  (newId) => {
    if (newId) {
      targetDatasetIds.value = [newId]
      selectedDocFilter.value = ''
    }
  }
)

const visibleResults = computed(() => {
  if (!selectedDocFilter.value) return results.value
  return results.value.filter((item) => item.documentName === selectedDocFilter.value)
})

async function runRetrieval() {
  const q = question.value.trim()
  if (!q || targetDatasetIds.value.length === 0) return
  searching.value = true
  hasSearched.value = true
  selectedDocFilter.value = ''
  try {
    const res = await retrieveKnowledge({
      question: q,
      datasetIds: targetDatasetIds.value,
      topK: topK.value,
      similarityThreshold: similarityThreshold.value,
      vectorSimilarityWeight: vectorWeight.value,
      useKg: useKg.value,
    })
    results.value = res?.data?.chunks || []
    docAggs.value = res?.data?.docAggs || []
  } catch (error) {
    ElMessage.error(extractErrorMessage(error, t('plugin.ai:knowledgeBase.retrievalFailed')))
  } finally {
    searching.value = false
  }
}

async function copyChunk(content) {
  try {
    await navigator.clipboard.writeText(content || '')
    ElMessage.success(t('plugin.ai:copied'))
  } catch {
    ElMessage.error(t('plugin.ai:copyFailed'))
  }
}
</script>

<style scoped>
.kb-retrieval {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  gap: 14px;
}

.kb-retrieval__query-panel {
  border: 1px solid var(--kb-border);
  border-radius: var(--kb-radius-md);
  background: var(--kb-surface);
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.kb-retrieval__controls {
  display: flex;
  align-items: flex-end;
  flex-wrap: wrap;
  gap: 14px;
}

.kb-control-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 132px;
}

.kb-control-item.is-wide {
  flex: 1;
  min-width: 220px;
}

.kb-control-item.is-switch {
  min-width: 96px;
}

.kb-control-label {
  font-size: 12px;
  color: var(--kb-muted);
}

.kb-control-submit {
  margin-left: auto;
}

.kb-ds-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kb-ds-option__tag {
  font-size: 11px;
  color: var(--kb-muted);
}

.kb-retrieval__results {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kb-retrieval__skeleton {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kb-retrieval-skel {
  height: 120px;
  border-radius: var(--kb-radius-md);
  background: var(--kb-fill);
}

.kb-retrieval__empty {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  text-align: center;
  border: 1px dashed var(--kb-border-strong);
  border-radius: var(--kb-radius-md);
  padding: 40px 20px;
  color: var(--kb-muted);
}

.kb-retrieval__empty-icon {
  opacity: 0.55;
  margin-bottom: 10px;
}

.kb-retrieval__empty-title {
  margin: 0 0 6px;
  font-size: 14.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-retrieval__empty-desc {
  margin: 0;
  font-size: 13px;
  max-width: 48ch;
}

.kb-retrieval__summary {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.kb-retrieval__total {
  font-size: 13px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-retrieval__aggs {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.kb-agg-pill {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 3px 9px;
  border-radius: var(--kb-radius-pill);
  border: 1px solid var(--kb-border-strong);
  background: var(--kb-surface);
  color: var(--kb-ink-secondary);
  font-size: 12px;
  cursor: pointer;
}

.kb-agg-pill.is-active {
  border-color: var(--kb-accent);
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
}

.kb-agg-pill__count {
  font-size: 11px;
  opacity: 0.8;
}

.kb-retrieval__list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
  padding-right: 2px;
}

.kb-hit-card {
  border: 1px solid var(--kb-border);
  border-radius: var(--kb-radius-md);
  background: var(--kb-surface);
  padding: 14px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kb-hit-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}

.kb-hit-card__title {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.kb-hit-rank {
  font-size: 12px;
  font-weight: 700;
  color: var(--kb-accent);
}

.kb-hit-doc {
  font-size: 13px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-hit-card__scores {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.kb-score-chip {
  padding: 2px 7px;
  border-radius: var(--kb-radius-xs);
  background: var(--kb-fill);
  color: var(--kb-ink-secondary);
  font-size: 11.5px;
}

.kb-score-chip.is-primary {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  font-weight: 600;
}

.kb-hit-card__content {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 13.5px;
  line-height: 1.65;
  color: var(--kb-text);
  max-width: 74ch;
}

.kb-hit-card__keywords {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
</style>
