<template>
  <el-dialog
    :model-value="modelValue"
    class="agent-chat-dialog agent-chat-theme"
    :title="t('plugin.ai:agentChat.skillAddTitle')"
    width="740px"
    append-to-body
    :close-on-click-modal="false"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <el-tabs v-model="activeTab">
      <el-tab-pane
        :label="t('plugin.ai:agentChat.skillTabLibrary')"
        name="library"
      >
        <div class="tab-toolbar">
          <el-input
            v-model="libraryFilter"
            clearable
            size="small"
            :prefix-icon="Search"
            :placeholder="t('plugin.ai:agentChat.skillLibrarySearchPlaceholder')"
          />
          <el-button
            size="small"
            :icon="Refresh"
            :loading="libraryLoading"
            @click="$emit('refresh-library')"
          >
            {{ t('plugin.ai:agentChat.refresh') }}
          </el-button>
        </div>

        <el-alert
          v-if="!hasSession"
          type="info"
          :closable="false"
          show-icon
          class="mb-10"
          :title="t('plugin.ai:agentChat.skillNoSessionDesc')"
        />

        <div
          v-loading="libraryLoading"
          class="scroll-area"
        >
          <el-empty
            v-if="!filteredLibrary.length"
            :description="t('plugin.ai:agentChat.skillLibraryEmpty')"
            :image-size="64"
          />

          <div
            v-else
            class="card-list"
          >
            <div
              v-for="item in filteredLibrary"
              :key="item.id"
              :class="[
                'resource-card',
                {
                  'is-selected': selectedIds.has(item.id),
                  'is-pickable': canPick(item),
                  'is-attached': hasSession && presentSet.has(item.name),
                },
              ]"
              @click="canPick(item) && togglePick(item.id)"
            >
              <div class="resource-card__main">
                <el-checkbox
                  v-if="hasSession"
                  :model-value="selectedIds.has(item.id)"
                  :disabled="!canPick(item)"
                  :aria-label="item.display_name || item.name"
                  @click.stop
                  @change="togglePick(item.id)"
                />
                <div class="resource-card__body">
                  <div class="resource-card__title">
                    <span class="resource-card__name">{{ item.display_name || item.name }}</span>
                    <code class="resource-card__slug">{{ item.name }}</code>
                    <el-tag
                      v-if="presentSet.has(item.name)"
                      size="small"
                      type="success"
                      effect="plain"
                    >
                      {{ t('plugin.ai:agentChat.mcpAlreadyAttached') }}
                    </el-tag>
                  </div>
                  <p
                    v-if="item.description"
                    class="resource-card__desc"
                  >
                    {{ item.description }}
                  </p>
                  <div class="resource-card__meta">
                    <span v-if="item.author">@{{ item.author }}</span>
                    <span v-if="item.version">v{{ item.version }}</span>
                  </div>
                </div>
              </div>
              <div
                class="resource-card__actions"
                @click.stop
              >
                <el-button
                  link
                  type="primary"
                  size="small"
                  @click="previewLibrarySkill(item)"
                >
                  {{ t('plugin.ai:agentChat.skillPreview') }}
                </el-button>
                <el-button
                  link
                  type="danger"
                  size="small"
                  @click="confirmDeleteLibrary(item)"
                >
                  {{ t('plugin.ai:delete') }}
                </el-button>
              </div>
            </div>
          </div>
        </div>

        <div
          v-if="hasSession && filteredLibrary.length"
          class="tab-footer"
        >
          <el-button
            type="primary"
            :disabled="!selectedIds.size"
            :loading="submitting"
            @click="handleAttachSelected"
          >
            {{ t('plugin.ai:agentChat.skillAttachSelected', { count: selectedIds.size }) }}
          </el-button>
        </div>
      </el-tab-pane>

      <el-tab-pane
        :label="t('plugin.ai:agentChat.skillTabUpload')"
        name="upload"
      >
        <el-alert
          v-if="!hasSession"
          type="info"
          :closable="false"
          show-icon
          class="mb-12"
          :title="t('plugin.ai:agentChat.skillNoSessionDesc')"
        />

        <div
          :class="['upload-box', { 'is-clickable': canPickFolder }]"
          @click="canPickFolder && triggerFolderPick()"
        >
          <input
            ref="folderInputRef"
            type="file"
            webkitdirectory
            directory
            multiple
            class="hidden-input"
            @change="handleFolderSelected"
          />
          <el-icon class="upload-box__icon"><FolderOpened /></el-icon>
          <p class="upload-box__hint">{{ t('plugin.ai:agentChat.skillPickFolderHint') }}</p>
          <el-button
            type="primary"
            plain
            :disabled="!canPickFolder"
            @click.stop="triggerFolderPick"
          >
            {{ t('plugin.ai:agentChat.skillPickFolder') }}
          </el-button>
          <p
            v-if="pickedFiles.length"
            class="upload-box__summary"
          >
            {{
              t('plugin.ai:agentChat.skillFolderSummary', {
                name: pickedRootName,
                count: pickedFiles.length,
                size: pickedSizeLabel,
              })
            }}
          </p>
          <el-progress
            v-if="uploadProgress !== null"
            :percentage="uploadProgress"
            class="upload-box__progress"
          />
        </div>

        <el-alert
          v-if="uploadError"
          type="error"
          :closable="false"
          show-icon
          class="mt-10"
          :title="uploadError"
        />

        <div class="tab-footer">
          <el-button
            type="primary"
            :disabled="!hasSession || !pickedFiles.length"
            :loading="uploading"
            @click="handleUpload"
          >
            {{ t('plugin.ai:agentChat.skillUploadSubmit') }}
          </el-button>
        </div>
      </el-tab-pane>

      <el-tab-pane
        :label="t('plugin.ai:agentChat.skillTabHub')"
        name="hub"
      >
        <div class="tab-toolbar">
          <el-select
            v-model="selectedHubId"
            size="small"
            style="width: 160px"
            @change="searchHubCards(true)"
          >
            <el-option
              v-for="hub in hubs"
              :key="hub.hub_id"
              :label="hub.display_name || hub.hub_id"
              :value="hub.hub_id"
            />
          </el-select>
          <el-input
            v-model="hubQuery"
            clearable
            size="small"
            :prefix-icon="Search"
            :placeholder="t('plugin.ai:agentChat.skillHubSearchPlaceholder')"
            @keyup.enter="searchHubCards(true)"
          />
          <el-button
            size="small"
            type="primary"
            :loading="hubLoading"
            @click="searchHubCards(true)"
          >
            {{ t('plugin.ai:search') }}
          </el-button>
        </div>

        <el-alert
          v-if="hubError"
          type="error"
          :closable="false"
          show-icon
          class="mb-10"
          :title="hubError"
        />

        <div
          v-loading="hubLoading"
          class="scroll-area"
        >
          <el-empty
            v-if="!hubCards.length"
            :description="t('plugin.ai:agentChat.skillHubEmpty')"
            :image-size="64"
          />
          <div
            v-else
            class="card-list"
          >
            <div
              v-for="card in hubCards"
              :key="card.id"
              class="resource-card"
            >
              <div class="resource-card__body">
                <div class="resource-card__title">
                  <span class="resource-card__name">{{ card.display_name || card.name }}</span>
                  <code class="resource-card__slug">{{ card.name }}</code>
                </div>
                <p
                  v-if="card.description"
                  class="resource-card__desc"
                >
                  {{ card.description }}
                </p>
                <div class="resource-card__meta">
                  <span v-if="card.author">@{{ card.author }}</span>
                  <span v-if="card.version">v{{ card.version }}</span>
                  <span
                    v-for="tag in (card.tags || []).slice(0, 3)"
                    :key="tag"
                    class="tag-chip"
                  >
                    {{ tag }}
                  </span>
                </div>
              </div>
              <div class="resource-card__actions">
                <el-button
                  link
                  type="primary"
                  size="small"
                  @click="previewHubCard(card)"
                >
                  {{ t('plugin.ai:agentChat.skillPreview') }}
                </el-button>
                <el-button
                  type="primary"
                  plain
                  size="small"
                  :loading="installingCardId === card.id"
                  @click="handleInstallCard(card)"
                >
                  {{ t('plugin.ai:agentChat.skillInstall') }}
                </el-button>
              </div>
            </div>

            <div
              v-if="hubNextCursor"
              class="load-more-row"
            >
              <el-button
                size="small"
                :loading="hubLoading"
                @click="searchHubCards(false)"
              >
                {{ t('plugin.ai:agentChat.loadMore') }}
              </el-button>
            </div>
          </div>
        </div>
      </el-tab-pane>
    </el-tabs>

    <el-dialog
      v-model="previewOpen"
      class="agent-chat-dialog agent-chat-theme"
      :title="t('plugin.ai:agentChat.skillDetailTitle', { name: previewTitle })"
      width="620px"
      append-to-body
    >
      <div
        v-loading="previewLoading"
        class="skill-markdown-box"
      >
        <pre class="skill-markdown-pre"><code>{{ previewMarkdown }}</code></pre>
      </div>
    </el-dialog>
  </el-dialog>
</template>

<script setup>
import { computed, ref, watch } from 'vue'
import { FolderOpened, Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { t } from '../../../i18n'
import {
  getSkillHubCard,
  getSkillLibraryDetail,
  installSkillHubCard,
  listSkillHubCards,
  listSkillHubs,
} from '../../../api/agent'

const MAX_UPLOAD_BYTES = 20 * 1024 * 1024

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  hasSession: {
    type: Boolean,
    default: false,
  },
  presentNames: {
    type: Array,
    default: () => [],
  },
  library: {
    type: Array,
    default: () => [],
  },
  libraryLoading: {
    type: Boolean,
    default: false,
  },
  onUploadFolder: {
    type: Function,
    required: true,
  },
  onAttachLibrary: {
    type: Function,
    required: true,
  },
  onDeleteLibrary: {
    type: Function,
    required: true,
  },
})

const emit = defineEmits(['update:modelValue', 'refresh-library'])

const activeTab = ref('library')
const libraryFilter = ref('')
const selectedIds = ref(new Set())
const submitting = ref(false)

const folderInputRef = ref(null)
const pickedFiles = ref([])
const uploadProgress = ref(null)
const uploading = ref(false)
const uploadError = ref('')

const hubs = ref([])
const selectedHubId = ref('')
const hubQuery = ref('')
const hubCards = ref([])
const hubNextCursor = ref(null)
const hubLoading = ref(false)
const hubError = ref('')
const installingCardId = ref('')

const previewOpen = ref(false)
const previewTitle = ref('')
const previewMarkdown = ref('')
const previewLoading = ref(false)

const presentSet = computed(() => new Set(props.presentNames || []))

const filteredLibrary = computed(() => {
  const kw = libraryFilter.value.trim().toLowerCase()
  if (!kw) {
    return props.library
  }
  return props.library.filter((item) =>
    [item.name, item.display_name, item.description]
      .filter(Boolean)
      .some((text) => String(text).toLowerCase().includes(kw))
  )
})

const pickedRootName = computed(() => {
  const first = pickedFiles.value[0]
  if (!first) {
    return ''
  }
  return (first.webkitRelativePath || first.name).split('/')[0] || first.name
})

const pickedTotalBytes = computed(() =>
  pickedFiles.value.reduce((acc, file) => acc + (file.size || 0), 0)
)

const pickedSizeLabel = computed(() => {
  const bytes = pickedTotalBytes.value
  if (bytes < 1024) {
    return `${bytes} B`
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`
})

const canPick = (item) =>
  props.hasSession && !presentSet.value.has(item.name) && item.enabled !== false

const canPickFolder = computed(() => props.hasSession && !uploading.value)

const togglePick = (id) => {
  const next = new Set(selectedIds.value)
  if (next.has(id)) {
    next.delete(id)
  } else {
    next.add(id)
  }
  selectedIds.value = next
}

const triggerFolderPick = () => {
  uploadError.value = ''
  folderInputRef.value?.click()
}

const handleFolderSelected = (event) => {
  const files = Array.from(event.target?.files || [])
  event.target.value = ''
  uploadError.value = ''
  if (!files.length) {
    pickedFiles.value = []
    return
  }
  const totalBytes = files.reduce((sum, f) => sum + (f.size || 0), 0)
  if (totalBytes > MAX_UPLOAD_BYTES) {
    pickedFiles.value = []
    uploadError.value = t('plugin.ai:agentChat.skillFolderTooLarge')
    return
  }
  const hasSkillMd = files.some((file) => {
    const rel = String(file.webkitRelativePath || file.name).replace(/\\/g, '/')
    const parts = rel.split('/').filter(Boolean)
    return (parts.length === 2 && parts[1] === 'SKILL.md') || parts[0] === 'SKILL.md'
  })
  if (!hasSkillMd) {
    pickedFiles.value = []
    uploadError.value = t('plugin.ai:agentChat.skillMissingSkillMd')
    return
  }
  pickedFiles.value = files
}

const handleUpload = async () => {
  if (!pickedFiles.value.length) {
    return
  }
  uploading.value = true
  uploadError.value = ''
  uploadProgress.value = 0
  try {
    await props.onUploadFolder(pickedFiles.value, (percent) => {
      uploadProgress.value = percent
    })
    ElMessage.success(t('plugin.ai:agentChat.skillUploaded'))
    pickedFiles.value = []
    uploadProgress.value = null
    emit('update:modelValue', false)
  } catch (err) {
    uploadError.value = err?.message || t('plugin.ai:agentChat.skillUploadFailed')
    uploadProgress.value = null
  } finally {
    uploading.value = false
  }
}

const handleAttachSelected = async () => {
  if (!selectedIds.value.size) {
    return
  }
  submitting.value = true
  try {
    const res = await props.onAttachLibrary([...selectedIds.value])
    const failed = res?.failed || {}
    const failedKeys = Object.keys(failed)
    if (failedKeys.length) {
      ElMessage.warning(failedKeys.map((k) => `${k}: ${failed[k]}`).join('; '))
    } else {
      ElMessage.success(t('plugin.ai:agentChat.skillInstallAndAttachSuccess'))
    }
    selectedIds.value = new Set()
    emit('update:modelValue', false)
  } finally {
    submitting.value = false
  }
}

const confirmDeleteLibrary = async (item) => {
  try {
    await ElMessageBox.confirm(
      t('plugin.ai:agentChat.skillDeleteLibraryConfirm', { name: item.name }),
      t('plugin.ai:delete'),
      {
        confirmButtonText: t('plugin.ai:agentChat.confirm'),
        cancelButtonText: t('plugin.ai:agentChat.cancel'),
        type: 'warning',
      }
    )
    await props.onDeleteLibrary(item.id)
    ElMessage.success(t('plugin.ai:agentChat.skillLibraryDeleted'))
  } catch {
    // 取消或失败。
  }
}

const previewLibrarySkill = async (item) => {
  previewTitle.value = item.display_name || item.name
  previewMarkdown.value = ''
  previewOpen.value = true
  previewLoading.value = true
  try {
    const response = await getSkillLibraryDetail(item.id)
    previewMarkdown.value = response?.data?.markdown || item.description || ''
  } finally {
    previewLoading.value = false
  }
}

const loadHubsIfNeeded = async () => {
  if (hubs.value.length) {
    return
  }
  hubError.value = ''
  try {
    const response = await listSkillHubs()
    const rows = Array.isArray(response.rows) ? response.rows : []
    hubs.value = rows
    if (rows.length && !selectedHubId.value) {
      selectedHubId.value = rows[0].hub_id
      await searchHubCards(true)
    }
  } catch (err) {
    hubError.value = err?.message || t('plugin.ai:agentChat.skillHubLoadFailed')
  }
}

const searchHubCards = async (reset = true) => {
  if (!selectedHubId.value) {
    return
  }
  hubLoading.value = true
  hubError.value = ''
  try {
    const response = await listSkillHubCards(selectedHubId.value, {
      q: hubQuery.value.trim() || undefined,
      cursor: reset ? undefined : hubNextCursor.value || undefined,
      limit: 20,
    })
    const data = response.data || {}
    const nextCards = Array.isArray(data.cards) ? data.cards : []
    hubCards.value = reset ? nextCards : [...hubCards.value, ...nextCards]
    hubNextCursor.value = data.next_cursor || null
  } catch (err) {
    hubError.value = err?.message || t('plugin.ai:agentChat.skillHubLoadFailed')
  } finally {
    hubLoading.value = false
  }
}

const previewHubCard = async (card) => {
  previewTitle.value = card.display_name || card.name
  previewMarkdown.value = ''
  previewOpen.value = true
  previewLoading.value = true
  try {
    const response = await getSkillHubCard(card.hub_id, { cardId: card.id })
    previewMarkdown.value = response?.data?.markdown || card.description || ''
  } finally {
    previewLoading.value = false
  }
}

const handleInstallCard = async (card) => {
  installingCardId.value = card.id
  try {
    const response = await installSkillHubCard(card.hub_id, {
      cardId: card.id,
      name: card.name,
    })
    const installed = response.data || {}
    emit('refresh-library')
    if (props.hasSession && installed.id) {
      try {
        await props.onAttachLibrary([installed.id])
        ElMessage.success(t('plugin.ai:agentChat.skillInstallAndAttachSuccess'))
      } catch {
        ElMessage.success(t('plugin.ai:agentChat.skillInstallSuccess'))
      }
    } else {
      ElMessage.success(t('plugin.ai:agentChat.skillInstallSuccess'))
    }
  } finally {
    installingCardId.value = ''
  }
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      selectedIds.value = new Set()
      uploadError.value = ''
      uploadProgress.value = null
      emit('refresh-library')
      if (activeTab.value === 'hub') {
        loadHubsIfNeeded()
      }
    }
  }
)

watch(activeTab, (tab) => {
  if (tab === 'hub' && props.modelValue) {
    loadHubsIfNeeded()
  }
})
</script>

<style scoped>
.tab-toolbar {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 12px;
}

.scroll-area {
  max-height: 370px;
  min-height: 200px;
  overflow-y: auto;
  padding-right: 4px;
}

.card-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.resource-card {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
  padding: 11px 13px;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-md);
  background: var(--chat-canvas);
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    background-color var(--chat-m-out) var(--chat-ease);
}

.resource-card:hover {
  border-color: var(--chat-border-strong);
}

.resource-card.is-pickable {
  cursor: pointer;
}

.resource-card.is-selected {
  border-color: var(--chat-accent-border);
  background: var(--chat-accent-soft);
}

.resource-card.is-attached {
  background: var(--chat-fill-subtle);
}

.resource-card.is-attached .resource-card__name {
  color: var(--chat-ink-secondary);
}

.resource-card__main {
  display: flex;
  min-width: 0;
  flex: 1;
  align-items: flex-start;
  gap: 10px;
}

.resource-card__body {
  min-width: 0;
  flex: 1;
}

.resource-card__title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
}

.resource-card__name {
  color: var(--chat-text);
  font-size: var(--chat-fs-sub);
  font-weight: 600;
}

.resource-card__slug {
  padding: 1px 6px;
  border-radius: var(--chat-radius-xs);
  background: var(--chat-fill);
  color: var(--chat-muted);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-label);
}

.resource-card__desc {
  margin: 4px 0 0;
  color: var(--chat-ink-secondary);
  font-size: var(--chat-fs-meta);
  line-height: 1.5;
}

.resource-card__meta {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 6px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
}

.resource-card__actions {
  display: flex;
  flex: none;
  align-items: center;
  gap: 6px;
}

.tag-chip {
  padding: 1px 6px;
  border-radius: var(--chat-radius-xs);
  background: var(--chat-fill);
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
}

.upload-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 10px;
  min-height: 220px;
  padding: 24px 20px;
  border: 1px dashed var(--chat-border-strong);
  border-radius: var(--chat-radius-md);
  background: var(--chat-fill-subtle);
  text-align: center;
  transition:
    border-color var(--chat-m-out) var(--chat-ease),
    background-color var(--chat-m-out) var(--chat-ease);
}

.upload-box.is-clickable {
  cursor: pointer;
}

.upload-box.is-clickable:hover {
  border-color: var(--chat-accent-border);
  background: var(--chat-accent-soft);
}

.upload-box__icon {
  color: var(--chat-accent);
  font-size: 32px;
}

.upload-box__hint {
  margin: 0;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  line-height: 1.55;
}

.upload-box__summary {
  margin: 0;
  color: var(--chat-text);
  font-size: var(--chat-fs-meta);
  font-weight: 500;
}

.upload-box__progress {
  width: 260px;
}

.hidden-input {
  display: none;
}

.tab-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--chat-border);
}

.skill-markdown-box {
  max-height: 56vh;
  overflow: auto;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-code-bg);
}

.skill-markdown-pre {
  margin: 0;
  padding: 14px 16px;
  color: var(--chat-ink-secondary);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-meta);
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
}

.load-more-row {
  display: flex;
  justify-content: center;
  padding: 8px 0;
}

.mb-10 {
  margin-bottom: 10px;
}

.mb-12 {
  margin-bottom: 12px;
}

.mt-10 {
  margin-top: 10px;
}
</style>
