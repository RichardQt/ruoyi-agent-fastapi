<template>
  <el-dialog
    :model-value="modelValue"
    :title="t('plugin.ai:knowledgeBase.uploadDialogTitle', { name: datasetName })"
    width="560px"
    class="kb-dialog"
    :close-on-click-modal="!uploading"
    destroy-on-close
    @update:model-value="handleClose"
  >
    <div class="kb-upload-body">
      <div
        class="kb-dropzone"
        :class="{ 'is-dragover': dragover, 'is-disabled': uploading }"
        @dragover.prevent="dragover = true"
        @dragleave.prevent="dragover = false"
        @drop.prevent="handleDrop"
        @click="triggerFileInput"
      >
        <input
          ref="fileInputRef"
          type="file"
          multiple
          class="kb-dropzone__input"
          :disabled="uploading"
          @change="handleInputChange"
        />
        <el-icon
          class="kb-dropzone__icon"
          :size="30"
        >
          <UploadFilled />
        </el-icon>
        <p class="kb-dropzone__title">{{ t('plugin.ai:knowledgeBase.uploadDropTitle') }}</p>
        <p class="kb-dropzone__hint">{{ t('plugin.ai:knowledgeBase.uploadDropHint') }}</p>
      </div>

      <div class="kb-upload-option">
        <el-checkbox
          v-model="autoParse"
          :disabled="uploading"
        >
          {{ t('plugin.ai:knowledgeBase.uploadAutoParse') }}
        </el-checkbox>
      </div>

      <div
        v-if="queue.length > 0"
        class="kb-upload-queue"
      >
        <div
          v-for="item in queue"
          :key="item.uid"
          class="kb-upload-item"
        >
          <div class="kb-upload-item__head">
            <span
              class="kb-upload-item__name"
              :title="item.file.name"
            >
              {{ item.file.name }}
            </span>
            <span class="kb-upload-item__size kb-tabular">{{ formatBytes(item.file.size) }}</span>
            <el-button
              v-if="item.status === 'ready' && !uploading"
              link
              type="danger"
              size="small"
              @click="removeFile(item.uid)"
            >
              <el-icon><Close /></el-icon>
            </el-button>
            <el-tag
              v-else-if="item.status === 'done'"
              size="small"
              type="success"
              effect="light"
            >
              {{ t('plugin.ai:knowledgeBase.uploadStatusDone') }}
            </el-tag>
            <el-tag
              v-else-if="item.status === 'error'"
              size="small"
              type="danger"
              effect="light"
            >
              {{ t('plugin.ai:knowledgeBase.uploadStatusError') }}
            </el-tag>
          </div>

          <el-progress
            v-if="item.status === 'uploading' || item.status === 'done'"
            :percentage="item.progress"
            :status="item.status === 'done' ? 'success' : undefined"
            :stroke-width="4"
            :show-text="false"
          />
          <p
            v-if="item.error"
            class="kb-upload-item__error"
          >
            {{ item.error }}
          </p>
        </div>
      </div>
    </div>

    <template #footer>
      <el-button
        :disabled="uploading"
        @click="handleClose(false)"
      >
        {{ t('plugin.ai:cancel') }}
      </el-button>
      <el-button
        type="primary"
        :loading="uploading"
        :disabled="pendingCount === 0"
        @click="handleStartUpload"
      >
        {{ t('plugin.ai:knowledgeBase.uploadStartBtn', { count: pendingCount }) }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { Close, UploadFilled } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { useI18n } from '../../../i18n'
import { startParseDocuments, uploadDocument } from '../../../api/knowledge'
import { extractErrorMessage, formatBytes } from '../../../utils/knowledge/format'

const props = defineProps({
  modelValue: { type: Boolean, default: false },
  datasetId: { type: String, default: '' },
  datasetName: { type: String, default: '' },
})

const emit = defineEmits(['update:modelValue', 'uploaded'])
const { t } = useI18n()

const fileInputRef = ref(null)
const dragover = ref(false)
const autoParse = ref(true)
const uploading = ref(false)
const queue = ref([])
let seq = 0

const pendingCount = computed(
  () => queue.value.filter((i) => i.status === 'ready' || i.status === 'error').length
)

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      queue.value = []
      dragover.value = false
      uploading.value = false
    }
  }
)

function triggerFileInput() {
  if (uploading.value) return
  fileInputRef.value?.click()
}

function appendFiles(fileList) {
  const incoming = Array.from(fileList || [])
  for (const file of incoming) {
    const duplicate = queue.value.some(
      (item) =>
        item.file.name === file.name && item.file.size === file.size && item.status !== 'error'
    )
    if (duplicate) continue
    queue.value.push({
      uid: ++seq,
      file,
      status: 'ready',
      progress: 0,
      error: '',
      docId: '',
    })
  }
}

function handleInputChange(event) {
  appendFiles(event.target.files)
  event.target.value = ''
}

function handleDrop(event) {
  dragover.value = false
  if (uploading.value) return
  appendFiles(event.dataTransfer?.files)
}

function removeFile(uid) {
  queue.value = queue.value.filter((item) => item.uid !== uid)
}

function handleClose(val) {
  if (uploading.value) return
  emit('update:modelValue', val)
}

async function handleStartUpload() {
  if (!props.datasetId || pendingCount.value === 0) return
  uploading.value = true
  const uploadedDocIds = []
  let succeeded = 0

  for (const item of queue.value) {
    if (item.status === 'done') continue
    item.status = 'uploading'
    item.progress = 5
    item.error = ''
    try {
      const res = await uploadDocument(props.datasetId, item.file, (pct) => {
        item.progress = pct
      })
      item.progress = 100
      item.status = 'done'
      const docId = res?.data?.id || ''
      item.docId = docId
      if (docId) uploadedDocIds.push(docId)
      succeeded += 1
    } catch (error) {
      item.status = 'error'
      item.error = extractErrorMessage(error, t('plugin.ai:knowledgeBase.uploadFailed'))
    }
  }

  if (autoParse.value && uploadedDocIds.length > 0) {
    try {
      await startParseDocuments(props.datasetId, uploadedDocIds)
    } catch (error) {
      ElMessage.warning(
        extractErrorMessage(error, t('plugin.ai:knowledgeBase.autoParseTriggerFailed'))
      )
    }
  }

  uploading.value = false
  if (succeeded > 0) {
    ElMessage.success(t('plugin.ai:knowledgeBase.uploadSuccessCount', { count: succeeded }))
    emit('uploaded', { count: succeeded, autoParsed: autoParse.value && uploadedDocIds.length > 0 })
    if (queue.value.every((i) => i.status === 'done')) {
      emit('update:modelValue', false)
    }
  }
}
</script>

<style scoped>
.kb-upload-body {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.kb-dropzone {
  position: relative;
  border: 1.5px dashed var(--kb-border-strong);
  border-radius: var(--kb-radius-md);
  background: var(--kb-fill-subtle);
  padding: 28px 20px;
  text-align: center;
  cursor: pointer;
  transition:
    border-color 150ms var(--kb-ease),
    background-color 150ms var(--kb-ease);
}

.kb-dropzone:hover:not(.is-disabled),
.kb-dropzone.is-dragover {
  border-color: var(--kb-accent);
  background: var(--kb-accent-soft);
}

.kb-dropzone.is-disabled {
  cursor: not-allowed;
  opacity: 0.65;
}

.kb-dropzone__input {
  display: none;
}

.kb-dropzone__icon {
  color: var(--kb-accent);
  margin-bottom: 8px;
}

.kb-dropzone__title {
  margin: 0 0 4px;
  font-size: 14px;
  font-weight: 600;
  color: var(--kb-text);
}

.kb-dropzone__hint {
  margin: 0;
  font-size: 12px;
  color: var(--kb-muted);
}

.kb-upload-option {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.kb-upload-queue {
  display: flex;
  flex-direction: column;
  gap: 8px;
  max-height: 220px;
  overflow-y: auto;
}

.kb-upload-item {
  padding: 8px 10px;
  border-radius: var(--kb-radius-sm);
  border: 1px solid var(--kb-border);
  background: var(--kb-fill-subtle);
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.kb-upload-item__head {
  display: flex;
  align-items: center;
  gap: 8px;
}

.kb-upload-item__name {
  flex: 1;
  min-width: 0;
  font-size: 13px;
  color: var(--kb-text);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.kb-upload-item__size {
  font-size: 12px;
  color: var(--kb-muted);
  flex-shrink: 0;
}

.kb-upload-item__error {
  margin: 0;
  font-size: 12px;
  color: var(--kb-danger);
}
</style>
