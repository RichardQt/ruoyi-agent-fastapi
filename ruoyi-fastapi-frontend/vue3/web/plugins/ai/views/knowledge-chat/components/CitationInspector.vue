<template>
  <aside class="kbc-inspector">
    <div class="kbc-inspector__head">
      <div class="kbc-inspector__title-row">
        <div class="kbc-inspector__title-group">
          <h3 class="kbc-inspector__title">{{ t('plugin.ai:knowledgeChat.citationsTitle') }}</h3>
          <span class="kbc-inspector__count kb-tabular">{{ citations.length }}</span>
        </div>

        <div class="kbc-inspector__head-right">
          <span
            v-if="retrievalMs > 0"
            class="kbc-inspector__latency kb-tabular"
          >
            {{ retrievalMs }}ms
          </span>
          <el-button
            size="small"
            text
            circle
            :aria-label="t('plugin.ai:knowledgeChat.closeInspector')"
            @click="$emit('close')"
          >
            <el-icon><Close /></el-icon>
          </el-button>
        </div>
      </div>

      <div
        v-if="docAggs.length > 0"
        class="kbc-inspector__aggs"
      >
        <button
          type="button"
          class="kbc-agg-chip"
          :class="{ 'is-active': docFilter === '' }"
          @click="docFilter = ''"
        >
          {{ t('plugin.ai:knowledgeBase.docStatus.all') }}
        </button>
        <button
          v-for="agg in docAggs"
          :key="agg.docId || agg.docName"
          type="button"
          class="kbc-agg-chip"
          :class="{ 'is-active': docFilter === agg.docName }"
          @click="docFilter = docFilter === agg.docName ? '' : agg.docName"
        >
          <span class="kbc-agg-chip__name">{{ agg.docName }}</span>
          <span class="kb-tabular">{{ agg.count }}</span>
        </button>
      </div>
    </div>

    <div
      ref="scrollRef"
      class="kbc-inspector__list"
    >
      <div
        v-if="citations.length === 0"
        class="kbc-inspector__empty"
      >
        <el-icon
          :size="28"
          class="kbc-inspector__empty-icon"
        >
          <Document />
        </el-icon>
        <p class="kbc-inspector__empty-title">
          {{ t('plugin.ai:knowledgeChat.noCitationsTitle') }}
        </p>
        <p class="kbc-inspector__empty-desc">{{ t('plugin.ai:knowledgeChat.noCitationsDesc') }}</p>
      </div>

      <article
        v-for="item in filteredCitations"
        :key="item.id || item.index"
        :ref="(el) => setCardRef(item.index, el)"
        class="kbc-cite-card"
        :class="{ 'is-highlighted': highlightedIndex === item.index }"
      >
        <header class="kbc-cite-card__head">
          <div class="kbc-cite-card__title">
            <span class="kbc-cite-num kb-tabular">[{{ item.index }}]</span>
            <span
              class="kbc-cite-doc"
              :title="item.documentName"
            >
              {{ item.documentName || t('plugin.ai:knowledgeBase.unknownDocument') }}
            </span>
          </div>

          <el-button
            link
            size="small"
            :title="t('plugin.ai:copy')"
            @click="copyCitation(item.content)"
          >
            <el-icon><CopyDocument /></el-icon>
          </el-button>
        </header>

        <div class="kbc-cite-card__meta">
          <span
            v-if="item.datasetName"
            class="kbc-cite-kb-tag"
          >
            <el-icon :size="11">
              <Unlock v-if="item.datasetVisibility === 'public'" />
              <Lock v-else />
            </el-icon>
            <span>{{ item.datasetName }}</span>
          </span>

          <div class="kbc-cite-scores kb-tabular">
            <span
              v-if="item.similarity !== null && item.similarity !== undefined"
              class="kbc-score is-primary"
            >
              {{ t('plugin.ai:knowledgeBase.scoreSimilarity') }} {{ formatScore(item.similarity) }}
            </span>
            <span
              v-if="item.vectorSimilarity !== null && item.vectorSimilarity !== undefined"
              class="kbc-score"
            >
              {{ t('plugin.ai:knowledgeBase.scoreVector') }}
              {{ formatScore(item.vectorSimilarity) }}
            </span>
            <span
              v-if="item.termSimilarity !== null && item.termSimilarity !== undefined"
              class="kbc-score"
            >
              {{ t('plugin.ai:knowledgeBase.scoreTerm') }} {{ formatScore(item.termSimilarity) }}
            </span>
          </div>
        </div>

        <pre class="kbc-cite-card__content">{{ item.content }}</pre>

        <div
          v-if="item.importantKeywords?.length"
          class="kbc-cite-card__keywords"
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
  </aside>
</template>

<script setup>
import { computed, nextTick, ref, watch } from 'vue'
import { Close, CopyDocument, Document, Lock, Unlock } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useI18n } from '../../../i18n'
import { formatScore } from '../../../utils/knowledge/format'

const props = defineProps({
  citations: { type: Array, default: () => [] },
  docAggs: { type: Array, default: () => [] },
  retrievalMs: { type: Number, default: 0 },
  highlightedIndex: { type: Number, default: 0 },
})

defineEmits(['close'])
const { t } = useI18n()

const docFilter = ref('')
const cardRefs = new Map()

function setCardRef(index, el) {
  if (el) {
    cardRefs.set(index, el)
  } else {
    cardRefs.delete(index)
  }
}

const filteredCitations = computed(() => {
  if (!docFilter.value) return props.citations || []
  return (props.citations || []).filter((item) => item.documentName === docFilter.value)
})

watch(
  () => props.citations,
  () => {
    docFilter.value = ''
  }
)

watch(
  () => props.highlightedIndex,
  async (idx) => {
    if (!idx) return
    docFilter.value = ''
    await nextTick()
    const target = cardRefs.get(idx)
    if (target && typeof target.scrollIntoView === 'function') {
      target.scrollIntoView({ behavior: 'smooth', block: 'nearest' })
    }
  }
)

async function copyCitation(text) {
  try {
    await navigator.clipboard.writeText(text || '')
    ElMessage.success(t('plugin.ai:copied'))
  } catch {
    ElMessage.error(t('plugin.ai:copyFailed'))
  }
}
</script>

<style scoped>
.kbc-inspector {
  display: flex;
  flex-direction: column;
  width: 368px;
  height: 100%;
  background: var(--kb-rail);
  border-left: 1px solid var(--kb-border);
  flex-shrink: 0;
}

.kbc-inspector__head {
  padding: 14px 14px 10px;
  border-bottom: 1px solid var(--kb-border);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kbc-inspector__title-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kbc-inspector__title-group {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kbc-inspector__title {
  margin: 0;
  font-size: 14px;
  font-weight: 600;
  color: var(--kb-text);
}

.kbc-inspector__count {
  padding: 1px 7px;
  border-radius: var(--kb-radius-pill);
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  font-size: 11.5px;
  font-weight: 600;
}

.kbc-inspector__head-right {
  display: flex;
  align-items: center;
  gap: 6px;
}

.kbc-inspector__latency {
  font-size: 11.5px;
  color: var(--kb-muted);
}

.kbc-inspector__aggs {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
}

.kbc-agg-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  max-width: 100%;
  padding: 2px 8px;
  border-radius: var(--kb-radius-pill);
  border: 1px solid var(--kb-border-strong);
  background: var(--kb-surface);
  color: var(--kb-ink-secondary);
  font-size: 11.5px;
  cursor: pointer;
}

.kbc-agg-chip.is-active {
  border-color: var(--kb-accent);
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
}

.kbc-agg-chip__name {
  max-width: 150px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kbc-inspector__list {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  padding: 10px 12px 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.kbc-inspector__empty {
  padding: 48px 16px;
  text-align: center;
  color: var(--kb-muted);
}

.kbc-inspector__empty-icon {
  opacity: 0.5;
  margin-bottom: 8px;
}

.kbc-inspector__empty-title {
  margin: 0 0 6px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kbc-inspector__empty-desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
}

.kbc-cite-card {
  border: 1px solid var(--kb-border);
  border-radius: var(--kb-radius-sm);
  background: var(--kb-surface);
  padding: 12px 13px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  transition:
    border-color 180ms var(--kb-ease),
    box-shadow 180ms var(--kb-ease);
}

.kbc-cite-card.is-highlighted {
  border-color: var(--kb-accent);
  box-shadow: 0 0 0 3px var(--kb-focus-ring);
}

.kbc-cite-card__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kbc-cite-card__title {
  display: flex;
  align-items: center;
  gap: 6px;
  min-width: 0;
}

.kbc-cite-num {
  font-size: 12px;
  font-weight: 700;
  color: var(--kb-accent);
  flex-shrink: 0;
}

.kbc-cite-doc {
  font-size: 13px;
  font-weight: 600;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kbc-cite-card__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
}

.kbc-cite-kb-tag {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 7px;
  border-radius: var(--kb-radius-xs);
  background: var(--kb-fill);
  color: var(--kb-ink-secondary);
  font-size: 11px;
}

.kbc-cite-scores {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}

.kbc-score {
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--kb-fill);
  color: var(--kb-muted);
  font-size: 11px;
}

.kbc-score.is-primary {
  background: var(--kb-accent-soft);
  color: var(--kb-accent);
  font-weight: 600;
}

.kbc-cite-card__content {
  margin: 0;
  white-space: pre-wrap;
  word-break: break-word;
  font-family: inherit;
  font-size: 12.5px;
  line-height: 1.62;
  color: var(--kb-ink-secondary);
  max-height: 260px;
  overflow-y: auto;
}

.kbc-cite-card__keywords {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
}
</style>
