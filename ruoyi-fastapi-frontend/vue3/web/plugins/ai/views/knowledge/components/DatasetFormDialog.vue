<template>
  <el-dialog
    :model-value="modelValue"
    :title="t('plugin.ai:knowledgeBase.createDialogTitle')"
    width="560px"
    class="kb-dialog"
    destroy-on-close
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-position="top"
      @submit.prevent="handleSubmit"
    >
      <el-form-item
        :label="t('plugin.ai:knowledgeBase.fieldName')"
        prop="name"
      >
        <el-input
          v-model="form.name"
          :placeholder="t('plugin.ai:knowledgeBase.fieldNamePlaceholder')"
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
          :rows="2"
          :placeholder="t('plugin.ai:knowledgeBase.fieldDescriptionPlaceholder')"
          maxlength="500"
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
            @click="form.visibility = 'private'"
          >
            <div class="kb-vis-option__head">
              <el-icon><Lock /></el-icon>
              <span>{{ t('plugin.ai:knowledgeBase.visibilityPrivate') }}</span>
            </div>
            <p class="kb-vis-option__desc">
              {{
                isAdmin
                  ? t('plugin.ai:knowledgeBase.visibilityPrivateAdminDesc')
                  : t('plugin.ai:knowledgeBase.visibilityPrivateUserDesc')
              }}
            </p>
          </button>

          <button
            type="button"
            class="kb-vis-option"
            :class="{ 'is-selected': form.visibility === 'public' }"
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

      <div class="kb-form-row">
        <el-form-item
          prop="embeddingModel"
          class="kb-form-col"
        >
          <template #label>
            <div class="kb-field-label-bar">
              <span>{{ t('plugin.ai:knowledgeBase.fieldEmbeddingModel') }}</span>
              <div class="kb-field-label-actions">
                <el-button
                  link
                  size="small"
                  :loading="embeddingModelsLoading"
                  @click="$emit('refresh-embedding-models')"
                >
                  <el-icon><Refresh /></el-icon>
                </el-button>
                <el-button
                  link
                  type="primary"
                  size="small"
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
              v-for="model in embeddingModels"
              :key="model.modelId"
              :label="modelOptionLabel(model)"
              :value="model.embeddingValue"
            >
              <div class="kb-emb-option">
                <div class="kb-emb-option__top">
                  <span class="kb-emb-option__name">{{ model.modelName || model.modelCode }}</span>
                  <span class="kb-emb-option__provider">{{ model.provider }}</span>
                </div>
                <div class="kb-emb-option__code">{{ model.embeddingValue }}</div>
              </div>
            </el-option>
          </el-select>
        </el-form-item>

        <el-form-item
          :label="t('plugin.ai:knowledgeBase.fieldChunkMethod')"
          prop="chunkMethod"
          class="kb-form-col"
        >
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
      </div>

      <div
        v-if="!embeddingModelsLoading && embeddingModels.length === 0"
        class="kb-emb-empty-hint"
      >
        <span>{{ t('plugin.ai:knowledgeBase.noManagedEmbeddingModelsHint') }}</span>
        <el-button
          link
          type="primary"
          size="small"
          @click="goToModelManagement"
        >
          {{ t('plugin.ai:knowledgeBase.goToModelManagement') }}
        </el-button>
      </div>
    </el-form>

    <template #footer>
      <el-button @click="$emit('update:modelValue', false)">
        {{ t('plugin.ai:cancel') }}
      </el-button>
      <el-button
        type="primary"
        :loading="submitting"
        @click="handleSubmit"
      >
        {{ t('plugin.ai:knowledgeBase.createSubmit') }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { Lock, Refresh, Unlock } from '@element-plus/icons-vue'
import { useI18n } from '../../../i18n'
import { CHUNK_METHOD_OPTIONS } from '../../../utils/knowledge/format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  submitting: { type: Boolean, default: false },
  isAdmin: { type: Boolean, default: false },
  embeddingModels: { type: Array, default: () => [] },
  embeddingModelsLoading: { type: Boolean, default: false },
})

const emit = defineEmits(['update:modelValue', 'submit', 'refresh-embedding-models'])
const { t } = useI18n()
const router = useRouter()

const formRef = ref(null)
const form = reactive({
  name: '',
  description: '',
  visibility: 'private',
  embeddingModel: '',
  chunkMethod: 'naive',
})

const rules = {
  name: [
    {
      required: true,
      message: () => t('plugin.ai:knowledgeBase.nameRequired'),
      trigger: 'blur',
    },
  ],
}

function modelOptionLabel(model) {
  const name = model.modelName || model.modelCode
  return model.provider ? `${name} (${model.provider})` : name
}

function pickDefaultEmbeddingModel() {
  if (!form.embeddingModel && props.embeddingModels.length > 0) {
    form.embeddingModel = props.embeddingModels[0].embeddingValue
  }
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      form.name = ''
      form.description = ''
      form.visibility = 'private'
      form.embeddingModel = props.embeddingModels[0]?.embeddingValue || ''
      form.chunkMethod = 'naive'
      formRef.value?.clearValidate()
      emit('refresh-embedding-models')
    }
  }
)

watch(
  () => props.embeddingModels,
  () => {
    if (props.modelValue) {
      pickDefaultEmbeddingModel()
    }
  }
)

function goToModelManagement() {
  emit('update:modelValue', false)
  router.push('/ai/model')
}

async function handleSubmit() {
  if (!formRef.value) return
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
  }
  if (form.embeddingModel?.trim()) {
    payload.embeddingModel = form.embeddingModel.trim()
  }
  emit('submit', payload)
}
</script>

<style scoped>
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

.kb-vis-option:hover {
  border-color: var(--kb-accent-border);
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

.kb-form-row {
  display: grid;
  grid-template-columns: 1.4fr 1fr;
  gap: 12px;
}

.kb-form-col {
  min-width: 0;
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

.kb-emb-empty-hint {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  padding: 9px 12px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border-strong);
  background: var(--kb-fill-subtle);
  font-size: 12.5px;
  color: var(--kb-muted);
}

@media (max-width: 600px) {
  .kb-vis-grid,
  .kb-form-row {
    grid-template-columns: 1fr;
  }
}
</style>
