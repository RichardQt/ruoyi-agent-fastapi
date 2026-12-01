<template>
  <div class="kb-settings">
    <div
      v-if="!dataset.canManage"
      class="kb-readonly-banner"
    >
      <el-icon><InfoFilled /></el-icon>
      <span>{{
        t('plugin.ai:knowledgeBase.settingsReadOnlyNotice', { owner: dataset.ownerUserName })
      }}</span>
    </div>

    <div class="kb-settings__scroll">
      <el-form
        ref="formRef"
        :model="form"
        :rules="rules"
        label-position="top"
        :disabled="!dataset.canManage"
        class="kb-settings__form"
      >
        <section class="kb-settings-section">
          <h3 class="kb-settings-section__title">
            {{ t('plugin.ai:knowledgeBase.sectionBasic') }}
          </h3>

          <el-form-item
            :label="t('plugin.ai:knowledgeBase.fieldName')"
            prop="name"
          >
            <el-input
              v-model="form.name"
              maxlength="128"
              show-word-limit
            />
          </el-form-item>

          <el-form-item
            :label="t('plugin.ai:knowledgeBase.fieldDescription')"
            prop="description"
          >
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="3"
              maxlength="1000"
              show-word-limit
            />
          </el-form-item>

          <el-form-item
            :label="t('plugin.ai:knowledgeBase.fieldVisibility')"
            prop="visibility"
          >
            <div class="kb-vis-grid">
              <button
                type="button"
                class="kb-vis-option"
                :class="{ 'is-selected': form.visibility === 'private' }"
                :disabled="!dataset.canManage"
                @click="form.visibility = 'private'"
              >
                <div class="kb-vis-option__head">
                  <el-icon><Lock /></el-icon>
                  <span>{{ t('plugin.ai:knowledgeBase.visibilityPrivate') }}</span>
                </div>
                <p class="kb-vis-option__desc">
                  {{
                    dataset.ownerIsAdmin
                      ? t('plugin.ai:knowledgeBase.visibilityPrivateAdminDesc')
                      : t('plugin.ai:knowledgeBase.visibilityPrivateUserDesc')
                  }}
                </p>
              </button>

              <button
                type="button"
                class="kb-vis-option"
                :class="{ 'is-selected': form.visibility === 'public' }"
                :disabled="!dataset.canManage"
                @click="form.visibility = 'public'"
              >
                <div class="kb-vis-option__head">
                  <el-icon><Unlock /></el-icon>
                  <span>{{ t('plugin.ai:knowledgeBase.visibilityPublic') }}</span>
                </div>
                <p class="kb-vis-option__desc">
                  {{ t('plugin.ai:knowledgeBase.visibilityPublicDesc') }}
                </p>
              </button>
            </div>
          </el-form-item>
        </section>

        <section class="kb-settings-section">
          <h3 class="kb-settings-section__title">
            {{ t('plugin.ai:knowledgeBase.sectionModelAndParser') }}
          </h3>

          <div class="kb-settings-grid">
            <el-form-item>
              <template #label>
                <div class="kb-field-label-bar">
                  <span>{{ t('plugin.ai:knowledgeBase.fieldEmbeddingModel') }}</span>
                  <div
                    v-if="dataset.canManage"
                    class="kb-field-label-actions"
                  >
                    <el-button
                      link
                      size="small"
                      :disabled="false"
                      :loading="embeddingModelsLoading"
                      @click="$emit('refresh-embedding-models')"
                    >
                      <el-icon><Refresh /></el-icon>
                    </el-button>
                    <el-button
                      link
                      type="primary"
                      size="small"
                      :disabled="false"
                      @click="goToModelManagement"
                    >
                      {{ t('plugin.ai:knowledgeBase.manageModelsLink') }}
                    </el-button>
                  </div>
                </div>
              </template>

              <el-select
                v-model="form.embeddingModel"
                filterable
                :loading="embeddingModelsLoading"
                :placeholder="t('plugin.ai:knowledgeBase.selectManagedEmbeddingModel')"
                :no-data-text="t('plugin.ai:knowledgeBase.noManagedEmbeddingModels')"
                style="width: 100%"
              >
                <el-option
                  v-for="model in embeddingModelOptions"
                  :key="model.value"
                  :label="model.label"
                  :value="model.value"
                >
                  <div class="kb-emb-option">
                    <div class="kb-emb-option__top">
                      <span class="kb-emb-option__name">{{ model.name }}</span>
                      <span class="kb-emb-option__provider">{{ model.badge }}</span>
                    </div>
                    <div class="kb-emb-option__code">{{ model.value }}</div>
                  </div>
                </el-option>
              </el-select>
            </el-form-item>

            <el-form-item :label="t('plugin.ai:knowledgeBase.fieldChunkMethod')">
              <el-select
                v-model="form.chunkMethod"
                style="width: 100%"
              >
                <el-option
                  v-for="opt in CHUNK_METHOD_OPTIONS"
                  :key="opt.value"
                  :label="t('plugin.ai:' + opt.labelKey)"
                  :value="opt.value"
                />
              </el-select>
            </el-form-item>

            <el-form-item :label="t('plugin.ai:knowledgeBase.fieldChunkTokenNum')">
              <el-input-number
                v-model="form.chunkTokenNum"
                :min="64"
                :max="4096"
                :step="64"
                controls-position="right"
                style="width: 100%"
              />
            </el-form-item>

            <el-form-item :label="t('plugin.ai:knowledgeBase.fieldLayoutRecognize')">
              <el-select
                v-model="form.layoutRecognize"
                allow-create
                filterable
                style="width: 100%"
              >
                <el-option
                  label="DeepDOC"
                  value="DeepDOC"
                />
                <el-option
                  label="Plain Text"
                  value="Plain Text"
                />
              </el-select>
            </el-form-item>
          </div>

          <div class="kb-switch-row">
            <div class="kb-switch-item">
              <div>
                <div class="kb-switch-item__title">
                  {{ t('plugin.ai:knowledgeBase.fieldUseRaptor') }}
                </div>
                <div class="kb-switch-item__desc">
                  {{ t('plugin.ai:knowledgeBase.fieldUseRaptorDesc') }}
                </div>
              </div>
              <el-switch v-model="form.useRaptor" />
            </div>

            <div class="kb-switch-item">
              <div>
                <div class="kb-switch-item__title">
                  {{ t('plugin.ai:knowledgeBase.fieldUseGraphrag') }}
                </div>
                <div class="kb-switch-item__desc">
                  {{ t('plugin.ai:knowledgeBase.fieldUseGraphragDesc') }}
                </div>
              </div>
              <el-switch v-model="form.useGraphrag" />
            </div>
          </div>

          <el-collapse
            v-model="advancedOpen"
            class="kb-advanced-collapse"
          >
            <el-collapse-item
              :title="t('plugin.ai:knowledgeBase.advancedParserJson')"
              name="json"
            >
              <el-input
                v-model="rawParserConfigText"
                type="textarea"
                :rows="8"
                class="kb-json-editor"
                @change="handleRawJsonEdit"
              />
              <p
                v-if="jsonError"
                class="kb-json-error"
              >
                {{ jsonError }}
              </p>
            </el-collapse-item>
          </el-collapse>
        </section>

        <section class="kb-settings-section">
          <h3 class="kb-settings-section__title">
            {{ t('plugin.ai:knowledgeBase.sectionAudit') }}
          </h3>
          <el-descriptions
            :column="2"
            border
            size="small"
          >
            <el-descriptions-item
              :label="t('plugin.ai:knowledgeBase.datasetId')"
              :span="2"
            >
              <div class="kb-id-copy">
                <span class="kb-mono">{{ dataset.id }}</span>
                <el-button
                  link
                  type="primary"
                  size="small"
                  :disabled="false"
                  @click="copyId"
                >
                  {{ t('plugin.ai:copy') }}
                </el-button>
              </div>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.creator')">
              <span>{{ dataset.ownerUserName }}</span>
              <el-tag
                size="small"
                :type="dataset.ownerIsAdmin ? 'warning' : 'info'"
                effect="light"
                style="margin-left: 6px"
              >
                {{
                  dataset.ownerIsAdmin
                    ? t('plugin.ai:knowledgeBase.roleAdmin')
                    : t('plugin.ai:knowledgeBase.roleUser')
                }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.fieldVisibility')">
              <el-tag
                size="small"
                :type="dataset.visibility === 'public' ? 'success' : 'info'"
                effect="light"
              >
                {{
                  dataset.visibility === 'public'
                    ? t('plugin.ai:knowledgeBase.visibilityPublic')
                    : t('plugin.ai:knowledgeBase.visibilityPrivate')
                }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:createdAt')">
              <span class="kb-tabular">{{ formatDateTime(dataset.createDate) }}</span>
            </el-descriptions-item>
            <el-descriptions-item :label="t('plugin.ai:knowledgeBase.colUpdatedAt')">
              <span class="kb-tabular">{{ formatDateTime(dataset.updateDate) }}</span>
            </el-descriptions-item>
          </el-descriptions>
        </section>
      </el-form>

      <section
        v-if="dataset.canManage"
        class="kb-danger-zone"
      >
        <div>
          <h4 class="kb-danger-zone__title">{{ t('plugin.ai:knowledgeBase.dangerZoneTitle') }}</h4>
          <p class="kb-danger-zone__desc">{{ t('plugin.ai:knowledgeBase.dangerZoneDesc') }}</p>
        </div>
        <el-button
          type="danger"
          plain
          @click="$emit('delete', dataset)"
        >
          {{ t('plugin.ai:knowledgeBase.deleteDataset') }}
        </el-button>
      </section>
    </div>

    <div
      v-if="dataset.canManage"
      class="kb-settings__footer"
    >
      <el-button @click="resetForm">{{ t('plugin.ai:reset') }}</el-button>
      <el-button
        type="primary"
        :loading="saving"
        :disabled="Boolean(jsonError)"
        @click="handleSave"
      >
        {{ t('plugin.ai:save') }}
      </el-button>
    </div>
  </div>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { InfoFilled, Lock, Refresh, Unlock } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useI18n } from '../../../i18n'
import { CHUNK_METHOD_OPTIONS, formatDateTime } from '../../../utils/knowledge/format'

const props = defineProps({
  dataset: { type: Object, required: true },
  saving: { type: Boolean, default: false },
  embeddingModels: { type: Array, default: () => [] },
  embeddingModelsLoading: { type: Boolean, default: false },
})

const emit = defineEmits(['save', 'delete', 'refresh-embedding-models'])
const { t } = useI18n()
const router = useRouter()

const formRef = ref(null)
const advancedOpen = ref([])
const rawParserConfigText = ref('{}')
const jsonError = ref('')
let baseParserConfig = {}

const form = reactive({
  name: '',
  description: '',
  visibility: 'private',
  embeddingModel: '',
  chunkMethod: 'naive',
  chunkTokenNum: 512,
  layoutRecognize: 'DeepDOC',
  useRaptor: false,
  useGraphrag: false,
})

const embeddingModelOptions = computed(() => {
  const options = (props.embeddingModels || []).map((model) => {
    const name = model.modelName || model.modelCode
    return {
      value: model.embeddingValue,
      name,
      badge: model.provider || '',
      label: model.provider ? `${name} (${model.provider})` : name,
    }
  })
  const current = (form.embeddingModel || '').trim()
  if (current && !options.some((opt) => opt.value === current)) {
    options.unshift({
      value: current,
      name: current,
      badge: t('plugin.ai:knowledgeBase.currentConfiguredBadge'),
      label: current,
    })
  }
  return options
})

function goToModelManagement() {
  router.push('/ai/model')
}

const rules = {
  name: [
    {
      required: true,
      message: () => t('plugin.ai:knowledgeBase.nameRequired'),
      trigger: 'blur',
    },
  ],
}

function hydrateFromDataset(ds) {
  if (!ds) return
  const pc =
    ds.parserConfig && typeof ds.parserConfig === 'object'
      ? JSON.parse(JSON.stringify(ds.parserConfig))
      : {}
  baseParserConfig = pc
  form.name = ds.name || ''
  form.description = ds.description || ''
  form.visibility = ds.visibility === 'public' ? 'public' : 'private'
  form.embeddingModel = ds.embeddingModel || props.embeddingModels[0]?.embeddingValue || ''
  form.chunkMethod = ds.chunkMethod || 'naive'
  form.chunkTokenNum = Number(pc.chunk_token_num) || 512
  form.layoutRecognize = pc.layout_recognize || 'DeepDOC'
  form.useRaptor = Boolean(pc.raptor?.use_raptor)
  form.useGraphrag = Boolean(pc.graphrag?.use_graphrag)
  rawParserConfigText.value = JSON.stringify(pc, null, 2)
  jsonError.value = ''
}

watch(
  () => props.dataset,
  (ds) => {
    hydrateFromDataset(ds)
  },
  { immediate: true, deep: true }
)

function buildMergedParserConfig() {
  let merged = JSON.parse(JSON.stringify(baseParserConfig || {}))
  if (rawParserConfigText.value.trim()) {
    try {
      const parsed = JSON.parse(rawParserConfigText.value)
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
        merged = parsed
      }
    } catch {
      // validated separately
    }
  }
  merged.chunk_token_num = form.chunkTokenNum
  merged.layout_recognize = form.layoutRecognize
  merged.raptor = { ...(merged.raptor || {}), use_raptor: form.useRaptor }
  merged.graphrag = { ...(merged.graphrag || {}), use_graphrag: form.useGraphrag }
  return merged
}

function handleRawJsonEdit() {
  const txt = rawParserConfigText.value.trim()
  if (!txt) {
    jsonError.value = ''
    return
  }
  try {
    const parsed = JSON.parse(txt)
    if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
      jsonError.value = t('plugin.ai:knowledgeBase.invalidJsonObject')
      return
    }
    jsonError.value = ''
    baseParserConfig = parsed
    if (parsed.chunk_token_num) form.chunkTokenNum = Number(parsed.chunk_token_num)
    if (parsed.layout_recognize) form.layoutRecognize = String(parsed.layout_recognize)
    if (parsed.raptor && typeof parsed.raptor.use_raptor === 'boolean') {
      form.useRaptor = parsed.raptor.use_raptor
    }
    if (parsed.graphrag && typeof parsed.graphrag.use_graphrag === 'boolean') {
      form.useGraphrag = parsed.graphrag.use_graphrag
    }
  } catch {
    jsonError.value = t('plugin.ai:knowledgeBase.invalidJsonObject')
  }
}

function resetForm() {
  hydrateFromDataset(props.dataset)
}

async function handleSave() {
  if (!formRef.value || jsonError.value) return
  try {
    await formRef.value.validate()
  } catch {
    return
  }
  const payload = {
    name: form.name.trim(),
    description: form.description.trim(),
    visibility: form.visibility,
    chunkMethod: form.chunkMethod || 'naive',
    parserConfig: buildMergedParserConfig(),
  }
  if (form.embeddingModel?.trim()) {
    payload.embeddingModel = form.embeddingModel.trim()
  }
  emit('save', payload)
}

async function copyId() {
  try {
    await navigator.clipboard.writeText(props.dataset.id)
    ElMessage.success(t('plugin.ai:copied'))
  } catch {
    ElMessage.error(t('plugin.ai:copyFailed'))
  }
}
</script>

<style scoped>
.kb-settings {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
  gap: 12px;
}

.kb-readonly-banner {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 9px 14px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border-strong);
  background: var(--kb-fill-subtle);
  color: var(--kb-ink-secondary);
  font-size: 13px;
}

.kb-settings__scroll {
  flex: 1;
  min-height: 0;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 18px;
  padding-right: 4px;
}

.kb-settings__form {
  max-width: 780px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.kb-settings-section {
  border: 1px solid var(--kb-border);
  border-radius: var(--kb-radius-md);
  background: var(--kb-surface);
  padding: 18px 20px;
}

.kb-settings-section__title {
  margin: 0 0 14px;
  font-size: 14px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-vis-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
  width: 100%;
}

.kb-vis-option {
  text-align: left;
  padding: 12px 14px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border-strong);
  background: var(--kb-fill-subtle);
  cursor: pointer;
  transition:
    border-color 140ms var(--kb-ease),
    background-color 140ms var(--kb-ease);
}

.kb-vis-option:disabled {
  cursor: not-allowed;
  opacity: 0.72;
}

.kb-vis-option.is-selected {
  border-color: var(--kb-accent);
  background: var(--kb-accent-soft);
}

.kb-vis-option__head {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-text);
  margin-bottom: 4px;
}

.kb-vis-option.is-selected .kb-vis-option__head {
  color: var(--kb-accent);
}

.kb-vis-option__desc {
  margin: 0;
  font-size: 12px;
  line-height: 1.45;
  color: var(--kb-muted);
}

.kb-settings-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 14px;
}

.kb-field-label-bar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  width: 100%;
  gap: 8px;
}

.kb-field-label-actions {
  display: inline-flex;
  align-items: center;
  gap: 2px;
}

.kb-emb-option {
  display: flex;
  flex-direction: column;
  padding: 2px 0;
  line-height: 1.35;
}

.kb-emb-option__top {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.kb-emb-option__name {
  font-size: 13px;
  font-weight: 500;
}

.kb-emb-option__provider {
  font-size: 11px;
  padding: 0 5px;
  border-radius: 4px;
  background: var(--kb-fill);
  color: var(--kb-muted);
}

.kb-emb-option__code {
  font-family: var(--kb-mono);
  font-size: 11px;
  color: var(--kb-muted);
}

.kb-switch-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 14px;
}

.kb-switch-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 10px 12px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
}

.kb-switch-item__title {
  font-size: 13px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-switch-item__desc {
  font-size: 11.5px;
  color: var(--kb-muted);
}

.kb-advanced-collapse {
  border: none;
}

.kb-json-editor :deep(textarea) {
  font-family: var(--kb-mono);
  font-size: 12px;
}

.kb-json-error {
  margin: 6px 0 0;
  font-size: 12px;
  color: var(--kb-danger);
}

.kb-id-copy {
  display: flex;
  align-items: center;
  gap: 10px;
}

.kb-mono {
  font-family: var(--kb-mono);
  font-size: 12px;
}

.kb-danger-zone {
  max-width: 780px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  padding: 16px 20px;
  border-radius: var(--kb-radius-md);
  border: 1px solid color-mix(in srgb, var(--kb-danger) 35%, var(--kb-border));
  background: var(--kb-danger-soft);
}

.kb-danger-zone__title {
  margin: 0 0 4px;
  font-size: 13.5px;
  font-weight: 600;
  color: var(--kb-danger);
}

.kb-danger-zone__desc {
  margin: 0;
  font-size: 12.5px;
  color: var(--kb-ink-secondary);
}

.kb-settings__footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  padding-top: 10px;
  border-top: 1px solid var(--kb-border);
  max-width: 780px;
}

@media (max-width: 767px) {
  .kb-vis-grid,
  .kb-settings-grid,
  .kb-switch-row {
    grid-template-columns: 1fr;
  }
}
</style>
