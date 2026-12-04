<template>
  <el-dialog
    :model-value="modelValue"
    :title="t('plugin.ai:knowledgeBase.rechunkDialogTitle')"
    width="560px"
    class="kb-dialog"
    :close-on-click-modal="!submitting"
    destroy-on-close
    @update:model-value="handleClose"
  >
    <div
      v-if="document"
      class="kb-rechunk-body"
    >
      <div class="kb-rechunk-doc">
        <div class="kb-rechunk-doc__head">
          <span class="kb-ext-badge">{{ getFileExtension(document.name, document.suffix) }}</span>
          <span
            class="kb-rechunk-doc__name"
            :title="document.name"
          >
            {{ document.name }}
          </span>
        </div>
        <div class="kb-rechunk-doc__meta kb-tabular">
          <span class="kb-rechunk-meta-item">
            <span class="kb-rechunk-meta-item__label">
              {{ t('plugin.ai:knowledgeBase.rechunkCurrentMethod') }}:
            </span>
            <span class="kb-rechunk-meta-item__value">
              {{ currentMethodDisplay }}
            </span>
          </span>
          <span class="kb-rechunk-meta-sep" />
          <span class="kb-rechunk-meta-item">
            <span class="kb-rechunk-meta-item__label">
              {{ t('plugin.ai:knowledgeBase.rechunkCurrentChunks') }}:
            </span>
            <span class="kb-rechunk-meta-item__value">
              {{ formatCount(document.chunkCount) }}
            </span>
          </span>
        </div>
      </div>

      <div
        class="kb-rechunk-warning"
        role="note"
      >
        <el-icon class="kb-rechunk-warning__icon"><WarningFilled /></el-icon>
        <div class="kb-rechunk-warning__content">
          <p class="kb-rechunk-warning__title">
            {{ t('plugin.ai:knowledgeBase.rechunkWarningTitle') }}
          </p>
          <p class="kb-rechunk-warning__desc">
            {{
              t('plugin.ai:knowledgeBase.rechunkWarningDesc', {
                count: formatCount(document.chunkCount),
              })
            }}
          </p>
        </div>
      </div>

      <el-form
        label-position="top"
        class="kb-rechunk-form"
        @submit.prevent="handleSubmit"
      >
        <el-form-item>
          <template #label>
            <div class="kb-rechunk-label-bar">
              <span>{{ t('plugin.ai:knowledgeBase.rechunkNewMethod') }}</span>
              <span
                v-if="isFilteredByFileType"
                class="kb-rechunk-filter-hint"
              >
                {{
                  t('plugin.ai:knowledgeBase.rechunkFilteredByType', {
                    ext: getFileExtension(document.name, document.suffix),
                    count: availableMethodOptions.length,
                  })
                }}
              </span>
            </div>
          </template>
          <el-select
            v-model="selectedMethod"
            filterable
            :disabled="submitting"
            style="width: 100%"
            popper-class="kb-rechunk-select-popper"
          >
            <el-option
              v-for="opt in availableMethodOptions"
              :key="opt.value"
              :label="t('plugin.ai:' + opt.labelKey)"
              :value="opt.value"
            >
              <div class="kb-method-option">
                <span class="kb-method-option__label">{{ t('plugin.ai:' + opt.labelKey) }}</span>
                <div class="kb-method-option__desc">{{ t('plugin.ai:' + opt.descKey) }}</div>
              </div>
            </el-option>
          </el-select>

          <p
            v-if="selectedMethodOption"
            class="kb-rechunk-method-desc"
          >
            {{ t('plugin.ai:' + selectedMethodOption.descKey) }}
          </p>

          <p
            v-if="isSameMethod"
            class="kb-rechunk-same-hint"
          >
            <el-icon :size="14"><InfoFilled /></el-icon>
            <span>{{ t('plugin.ai:knowledgeBase.rechunkSameMethodHint') }}</span>
          </p>
        </el-form-item>

        <div class="kb-rechunk-parse-box">
          <el-checkbox
            v-model="autoParse"
            :disabled="submitting"
          >
            {{ t('plugin.ai:knowledgeBase.rechunkAutoParse') }}
          </el-checkbox>
          <p class="kb-rechunk-parse-box__desc">
            {{ t('plugin.ai:knowledgeBase.rechunkAutoParseDesc') }}
          </p>
        </div>
      </el-form>
    </div>

    <template #footer>
      <el-button
        :disabled="submitting"
        @click="handleClose(false)"
      >
        {{ t('plugin.ai:cancel') }}
      </el-button>
      <el-button
        type="primary"
        :loading="submitting"
        :disabled="!selectedMethod"
        @click="handleSubmit"
      >
        {{
          autoParse
            ? t('plugin.ai:knowledgeBase.rechunkSubmitAndParse')
            : t('plugin.ai:knowledgeBase.rechunkSubmitOnly')
        }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { InfoFilled, WarningFilled } from '@element-plus/icons-vue'
import { useI18n } from '../../../i18n'
import {
  CHUNK_METHOD_OPTIONS,
  formatCount,
  getChunkMethodOption,
  getFileExtension,
  getSupportedChunkMethodOptions,
} from '../../../utils/knowledge/format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  document: { type: Object, default: null },
  datasetChunkMethod: { type: String, default: 'naive' },
  submitting: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'submit'])
const { t } = useI18n()

const selectedMethod = ref('naive')
const autoParse = ref(true)

const currentMethodCode = computed(() => {
  const raw = props.document?.chunkMethod || props.datasetChunkMethod || 'naive'
  return String(raw).trim().toLowerCase() || 'naive'
})

const currentMethodDisplay = computed(() => {
  const opt = getChunkMethodOption(currentMethodCode.value)
  return opt ? t('plugin.ai:' + opt.labelKey) : currentMethodCode.value
})

const availableMethodOptions = computed(() =>
  getSupportedChunkMethodOptions(props.document?.name, props.document?.suffix)
)
const isFilteredByFileType = computed(
  () => availableMethodOptions.value.length < CHUNK_METHOD_OPTIONS.length
)

const selectedMethodOption = computed(() => getChunkMethodOption(selectedMethod.value))
const isSameMethod = computed(() => selectedMethod.value === currentMethodCode.value)

watch(
  () => [props.modelValue, props.document?.id],
  ([open]) => {
    if (!open) return
    const options = availableMethodOptions.value
    const validValues = new Set(options.map((item) => item.value))
    const docOption = getChunkMethodOption(props.document?.chunkMethod)
    const dsOption = getChunkMethodOption(props.datasetChunkMethod)
    if (docOption && validValues.has(docOption.value)) {
      selectedMethod.value = docOption.value
    } else if (dsOption && validValues.has(dsOption.value)) {
      selectedMethod.value = dsOption.value
    } else {
      selectedMethod.value = options[0]?.value || 'naive'
    }
    autoParse.value = true
  }
)

function handleClose(val) {
  if (props.submitting) return
  emit('update:modelValue', val)
}

function handleSubmit() {
  if (!selectedMethod.value || props.submitting) return
  emit('submit', {
    chunkMethod: selectedMethod.value,
    autoParse: Boolean(autoParse.value),
  })
}
</script>

<style scoped>
.kb-rechunk-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.kb-rechunk-doc {
  padding: 12px 14px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.kb-rechunk-doc__head {
  display: flex;
  align-items: center;
  gap: 8px;
  min-width: 0;
}

.kb-ext-badge {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-width: 38px;
  padding: 1px 5px;
  border-radius: 4px;
  background: var(--kb-fill);
  border: 1px solid var(--kb-border);
  color: var(--kb-ink-secondary);
  font-family: var(--kb-mono);
  font-size: 10.5px;
  font-weight: 600;
  flex-shrink: 0;
}

.kb-rechunk-doc__name {
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kb-rechunk-doc__meta {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 10px;
  font-size: 12px;
}

.kb-rechunk-meta-item {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}

.kb-rechunk-meta-item__label {
  color: var(--kb-muted);
}

.kb-rechunk-meta-item__value {
  color: var(--kb-ink-secondary);
  font-weight: 500;
}

.kb-rechunk-meta-sep {
  width: 1px;
  height: 11px;
  background: var(--kb-border-strong);
}

.kb-rechunk-warning {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 11px 13px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid color-mix(in srgb, var(--kb-warning) 35%, var(--kb-border));
  background: var(--kb-warning-soft);
}

.kb-rechunk-warning__icon {
  color: var(--kb-warning);
  margin-top: 2px;
  flex-shrink: 0;
}

.kb-rechunk-warning__content {
  min-width: 0;
}

.kb-rechunk-warning__title {
  margin: 0 0 2px;
  font-size: 12.5px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-rechunk-warning__desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.5;
  color: var(--kb-ink-secondary);
}

.kb-rechunk-form :deep(.el-form-item) {
  margin-bottom: 12px;
}

.kb-rechunk-form :deep(.el-form-item__label) {
  width: 100%;
  padding-right: 0;
}

.kb-rechunk-label-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  width: 100%;
}

.kb-rechunk-filter-hint {
  font-size: 11.5px;
  font-weight: 400;
  color: var(--kb-muted);
}

.kb-method-option {
  display: flex;
  flex-direction: column;
  padding: 4px 0;
  line-height: 1.35;
}

.kb-method-option__label {
  font-size: 13px;
  font-weight: 500;
  color: var(--kb-text);
}

.kb-method-option__desc {
  margin-top: 2px;
  font-size: 11.5px;
  color: var(--kb-muted);
  white-space: normal;
}

.kb-rechunk-method-desc {
  margin: 6px 0 0;
  font-size: 12px;
  line-height: 1.45;
  color: var(--kb-muted);
}

.kb-rechunk-same-hint {
  margin: 6px 0 0;
  display: flex;
  align-items: flex-start;
  gap: 6px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--kb-accent);
}

.kb-rechunk-same-hint .el-icon {
  margin-top: 2px;
  flex-shrink: 0;
}

.kb-rechunk-parse-box {
  padding: 10px 12px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
}

.kb-rechunk-parse-box__desc {
  margin: 4px 0 0 24px;
  font-size: 12px;
  line-height: 1.45;
  color: var(--kb-muted);
}
</style>

<style>
.kb-rechunk-select-popper .el-select-dropdown__item {
  height: auto;
  line-height: 1.35;
  padding-top: 4px;
  padding-bottom: 4px;
}
</style>
