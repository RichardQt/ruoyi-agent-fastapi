<template>
  <el-dialog
    :model-value="modelValue"
    class="agent-chat-dialog agent-chat-theme"
    :title="t('plugin.ai:agentChat.mcpAddTitle')"
    width="740px"
    append-to-body
    :close-on-click-modal="false"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <el-tabs
      v-model="activeTab"
      class="mcp-tabs"
    >
      <el-tab-pane
        :label="t('plugin.ai:agentChat.mcpTabLibrary')"
        name="library"
      >
        <div class="tab-toolbar">
          <el-input
            v-model="libraryFilter"
            clearable
            size="small"
            :prefix-icon="Search"
            :placeholder="t('plugin.ai:agentChat.mcpLibrarySearchPlaceholder')"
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
          :title="t('plugin.ai:agentChat.mcpNoSessionDesc')"
        />

        <div
          v-loading="libraryLoading"
          class="scroll-area"
        >
          <el-empty
            v-if="!filteredLibrary.length"
            :description="t('plugin.ai:agentChat.mcpLibraryEmpty')"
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
                  v-if="item.hub_id && item.card_id"
                  link
                  type="primary"
                  size="small"
                  @click="openEditLibrary(item)"
                >
                  {{ t('plugin.ai:edit') }}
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
            {{ t('plugin.ai:agentChat.mcpAttachSelected', { count: selectedIds.size }) }}
          </el-button>
        </div>
      </el-tab-pane>

      <el-tab-pane
        :label="t('plugin.ai:agentChat.mcpTabManual')"
        name="manual"
      >
        <el-alert
          type="info"
          :closable="false"
          show-icon
          class="mb-12"
          :title="t('plugin.ai:agentChat.mcpSecurityPolicyNote')"
        />

        <el-radio-group
          v-model="manualMode"
          size="small"
          class="mb-12"
        >
          <el-radio-button value="form">
            {{ t('plugin.ai:agentChat.mcpManualModeForm') }}
          </el-radio-button>
          <el-radio-button value="json">
            {{ t('plugin.ai:agentChat.mcpManualModeJson') }}
          </el-radio-button>
        </el-radio-group>

        <el-form
          v-if="manualMode === 'form'"
          label-position="top"
          class="manual-form"
        >
          <el-form-item :label="t('plugin.ai:agentChat.mcpNameLabel')">
            <el-input
              v-model="manualForm.name"
              :placeholder="t('plugin.ai:agentChat.mcpNamePlaceholder')"
            />
          </el-form-item>
          <el-form-item :label="t('plugin.ai:agentChat.mcpUrlLabel')">
            <el-input
              v-model="manualForm.url"
              :placeholder="t('plugin.ai:agentChat.mcpUrlPlaceholder')"
            />
          </el-form-item>
          <el-form-item :label="t('plugin.ai:agentChat.mcpHeadersLabel')">
            <el-input
              v-model="manualForm.headersText"
              type="textarea"
              :rows="3"
              :placeholder="t('plugin.ai:agentChat.mcpHeadersPlaceholder')"
            />
          </el-form-item>
          <el-form-item>
            <el-checkbox v-model="manualForm.keepAlive">
              {{ t('plugin.ai:agentChat.mcpKeepAlive') }}
            </el-checkbox>
            <div class="field-hint">{{ t('plugin.ai:agentChat.mcpKeepAliveDesc') }}</div>
          </el-form-item>
        </el-form>

        <el-form
          v-else
          label-position="top"
        >
          <el-form-item :label="t('plugin.ai:agentChat.mcpJsonLabel')">
            <el-input
              v-model="manualJson"
              type="textarea"
              :rows="8"
              placeholder='{
  "mcpServers": {
    "docs": {
      "url": "https://example.com/mcp",
      "headers": {}
    }
  }
}'
            />
          </el-form-item>
          <el-form-item>
            <el-checkbox v-model="manualForm.keepAlive">
              {{ t('plugin.ai:agentChat.mcpKeepAlive') }}
            </el-checkbox>
          </el-form-item>
        </el-form>

        <el-alert
          v-if="manualError"
          type="error"
          :closable="false"
          show-icon
          class="mb-10"
          :title="manualError"
        />

        <div class="tab-footer">
          <el-button
            type="primary"
            :disabled="!hasSession"
            :loading="submitting"
            @click="handleSubmitManual"
          >
            {{ t('plugin.ai:agentChat.mcpSubmitManual') }}
          </el-button>
        </div>
      </el-tab-pane>

      <el-tab-pane
        :label="t('plugin.ai:agentChat.mcpTabHub')"
        name="hub"
      >
        <template v-if="installingCard">
          <div class="install-header">
            <el-button
              size="small"
              :icon="ArrowLeft"
              @click="cancelInstallCard"
            >
              {{ t('plugin.ai:agentChat.back') }}
            </el-button>
            <span class="install-header__title">
              {{
                editingMcp
                  ? t('plugin.ai:agentChat.mcpEditTitle', {
                      name: installingCard.display_name || installingCard.name,
                    })
                  : t('plugin.ai:agentChat.mcpInstallTitle', {
                      name: installingCard.display_name || installingCard.name,
                    })
              }}
            </span>
          </div>

          <div
            v-loading="cardDetailLoading"
            class="scroll-area"
          >
            <el-form label-position="top">
              <el-form-item :label="t('plugin.ai:agentChat.mcpNameLabel')">
                <el-input
                  v-model="installName"
                  :placeholder="installingCard.name"
                />
              </el-form-item>

              <template v-if="schemaProperties.length">
                <el-form-item
                  v-for="field in schemaProperties"
                  :key="field.key"
                  :label="field.title"
                  :required="field.required"
                >
                  <el-select
                    v-if="field.enum"
                    v-model="installValues[field.key]"
                    style="width: 100%"
                  >
                    <el-option
                      v-for="opt in field.enum"
                      :key="String(opt)"
                      :label="String(opt)"
                      :value="opt"
                    />
                  </el-select>
                  <el-switch
                    v-else-if="field.type === 'boolean'"
                    v-model="installValues[field.key]"
                  />
                  <el-input-number
                    v-else-if="field.type === 'number' || field.type === 'integer'"
                    v-model="installValues[field.key]"
                  />
                  <el-input
                    v-else
                    v-model="installValues[field.key]"
                    :type="field.secret ? 'password' : 'text'"
                    :show-password="field.secret"
                    :placeholder="field.description || ''"
                  />
                  <div
                    v-if="field.description"
                    class="field-hint"
                  >
                    {{ field.description }}
                  </div>
                </el-form-item>
              </template>
              <p
                v-else
                class="field-hint"
              >
                {{ t('plugin.ai:agentChat.mcpNoInputs') }}
              </p>

              <el-form-item v-if="!editingMcp && hasSession">
                <el-checkbox v-model="installAlsoAttach">
                  {{ t('plugin.ai:agentChat.mcpInstallAlsoAttach') }}
                </el-checkbox>
              </el-form-item>
            </el-form>

            <el-alert
              v-if="installError"
              type="error"
              :closable="false"
              show-icon
              :title="installError"
            />
          </div>

          <div class="tab-footer">
            <el-button @click="cancelInstallCard">{{ t('plugin.ai:agentChat.cancel') }}</el-button>
            <el-button
              type="primary"
              :disabled="!installName.trim()"
              :loading="submitting"
              @click="handleInstallSubmit"
            >
              {{ editingMcp ? t('plugin.ai:agentChat.save') : t('plugin.ai:agentChat.mcpInstall') }}
            </el-button>
          </div>
        </template>

        <template v-else>
          <div class="tab-toolbar">
            <el-select
              v-model="selectedHubId"
              size="small"
              style="width: 160px"
              :placeholder="t('plugin.ai:agentChat.mcpHubPlaceholder')"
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
              :placeholder="t('plugin.ai:agentChat.mcpHubSearchPlaceholder')"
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
              :description="t('plugin.ai:agentChat.mcpHubEmpty')"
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
                    <span
                      v-for="tag in (card.tags || []).slice(0, 3)"
                      :key="tag"
                      class="tag-chip"
                    >
                      {{ tag }}
                    </span>
                    <a
                      v-if="safeExternalUrl(card.url)"
                      :href="safeExternalUrl(card.url)"
                      target="_blank"
                      rel="noopener noreferrer"
                      class="external-link"
                    >
                      {{ t('plugin.ai:agentChat.openExternal') }}
                    </a>
                  </div>
                </div>
                <div class="resource-card__actions">
                  <el-button
                    type="primary"
                    plain
                    size="small"
                    @click="openInstallCard(card)"
                  >
                    {{ t('plugin.ai:agentChat.mcpInstall') }}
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
        </template>
      </el-tab-pane>
    </el-tabs>
  </el-dialog>
</template>

<script setup>
import { computed, reactive, ref, watch } from 'vue'
import { ArrowLeft, Refresh, Search } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { t } from '../../../i18n'
import { getMcpHubCard, installMcpHubCard, listMcpHubCards, listMcpHubs } from '../../../api/agent'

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
  onAddManual: {
    type: Function,
    required: true,
  },
  onAttachLibrary: {
    type: Function,
    required: true,
  },
  onUpdateLibrary: {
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

const manualMode = ref('form')
const manualForm = reactive({
  name: '',
  url: '',
  headersText: '',
  keepAlive: true,
})
const manualJson = ref('')
const manualError = ref('')

const hubs = ref([])
const selectedHubId = ref('')
const hubQuery = ref('')
const hubCards = ref([])
const hubNextCursor = ref(null)
const hubLoading = ref(false)
const hubError = ref('')

const installingCard = ref(null)
const editingMcp = ref(null)
const cardDetailLoading = ref(false)
const installName = ref('')
const installValues = ref({})
const installAlsoAttach = ref(true)
const installError = ref('')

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

const schemaProperties = computed(() => {
  const schema = installingCard.value?.inputs_schema || {}
  const propsObj = schema.properties || {}
  const requiredSet = new Set(Array.isArray(schema.required) ? schema.required : [])
  return Object.entries(propsObj).map(([key, def]) => ({
    key,
    title: def.title || key,
    description: def.description || '',
    type: def.type || 'string',
    enum: Array.isArray(def.enum) ? def.enum : null,
    secret: Boolean(def.writeOnly || def.format === 'password'),
    required: requiredSet.has(key),
    defaultValue: def.default,
  }))
})

const safeExternalUrl = (url) => {
  if (!url) {
    return ''
  }
  try {
    const parsed = new URL(url)
    return parsed.protocol === 'https:' || parsed.protocol === 'http:' ? parsed.toString() : ''
  } catch {
    return ''
  }
}

const canPick = (item) =>
  props.hasSession && !presentSet.value.has(item.name) && item.enabled !== false

const togglePick = (id) => {
  const next = new Set(selectedIds.value)
  if (next.has(id)) {
    next.delete(id)
  } else {
    next.add(id)
  }
  selectedIds.value = next
}

const loadHubsIfNeeded = async () => {
  if (hubs.value.length) {
    return
  }
  hubError.value = ''
  try {
    const response = await listMcpHubs()
    const rows = Array.isArray(response.rows) ? response.rows : []
    hubs.value = rows
    if (rows.length && !selectedHubId.value) {
      selectedHubId.value = rows[0].hub_id
      await searchHubCards(true)
    }
  } catch (err) {
    hubError.value = err?.message || t('plugin.ai:agentChat.mcpHubLoadFailed')
  }
}

const searchHubCards = async (reset = true) => {
  if (!selectedHubId.value) {
    return
  }
  hubLoading.value = true
  hubError.value = ''
  try {
    const response = await listMcpHubCards(selectedHubId.value, {
      q: hubQuery.value.trim() || undefined,
      cursor: reset ? undefined : hubNextCursor.value || undefined,
      limit: 20,
    })
    const data = response.data || {}
    const nextCards = Array.isArray(data.cards) ? data.cards : []
    hubCards.value = reset ? nextCards : [...hubCards.value, ...nextCards]
    hubNextCursor.value = data.next_cursor || null
  } catch (err) {
    hubError.value = err?.message || t('plugin.ai:agentChat.mcpHubLoadFailed')
  } finally {
    hubLoading.value = false
  }
}

const openInstallCard = async (card, editTarget = null) => {
  installError.value = ''
  editingMcp.value = editTarget
  installingCard.value = card
  installName.value = editTarget?.name || card.name || ''
  installValues.value = {}
  cardDetailLoading.value = true
  try {
    const response = await getMcpHubCard(card.hub_id, { cardId: card.id })
    const full = response.data || card
    installingCard.value = full
    const init = {}
    if (!editTarget) {
      const schemaProps = full?.inputs_schema?.properties || {}
      for (const [k, v] of Object.entries(schemaProps)) {
        if (v.default !== undefined) {
          init[k] = v.default
        }
      }
    }
    installValues.value = init
  } catch (err) {
    installError.value = err?.message || t('plugin.ai:agentChat.mcpHubLoadFailed')
  } finally {
    cardDetailLoading.value = false
  }
}

const openEditLibrary = async (item) => {
  activeTab.value = 'hub'
  await openInstallCard(
    {
      hub_id: item.hub_id,
      id: item.card_id,
      name: item.name,
      display_name: item.display_name,
    },
    item
  )
}

const cancelInstallCard = () => {
  installingCard.value = null
  editingMcp.value = null
  installError.value = ''
}

const handleInstallSubmit = async () => {
  if (!installingCard.value || !installName.value.trim()) {
    return
  }
  submitting.value = true
  installError.value = ''
  try {
    if (editingMcp.value) {
      const filled = Object.fromEntries(
        Object.entries(installValues.value).filter(([, v]) => v !== undefined && v !== '')
      )
      await props.onUpdateLibrary(editingMcp.value.id, {
        name: installName.value.trim(),
        ...(Object.keys(filled).length ? { values: filled } : {}),
      })
      ElMessage.success(t('plugin.ai:agentChat.mcpUpdated'))
      cancelInstallCard()
      activeTab.value = 'library'
      return
    }

    const response = await installMcpHubCard(installingCard.value.hub_id, {
      cardId: installingCard.value.id,
      name: installName.value.trim(),
      values: installValues.value,
    })
    const installed = response.data || {}
    emit('refresh-library')
    if (installAlsoAttach.value && props.hasSession && installed.id) {
      await props.onAttachLibrary([installed.id])
      ElMessage.success(t('plugin.ai:agentChat.mcpInstallAndAttachSuccess'))
    } else {
      ElMessage.success(t('plugin.ai:agentChat.mcpInstallSuccess'))
    }
    cancelInstallCard()
    activeTab.value = 'library'
  } catch (err) {
    installError.value = err?.message || t('plugin.ai:agentChat.mcpHubLoadFailed')
  } finally {
    submitting.value = false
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
      ElMessage.success(t('plugin.ai:agentChat.mcpAdded'))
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
      t('plugin.ai:agentChat.mcpDeleteLibraryConfirm', { name: item.name }),
      t('plugin.ai:delete'),
      {
        confirmButtonText: t('plugin.ai:agentChat.confirm'),
        cancelButtonText: t('plugin.ai:agentChat.cancel'),
        type: 'warning',
      }
    )
    await props.onDeleteLibrary(item.id)
    ElMessage.success(t('plugin.ai:agentChat.mcpLibraryDeleted'))
  } catch {
    // 取消或已弹出错误提示。
  }
}

const parseManualMcps = () => {
  if (manualMode.value === 'form') {
    const name = manualForm.name.trim()
    const url = manualForm.url.trim()
    if (!name || !url) {
      throw new Error(
        t('plugin.ai:agentChat.mcpNameLabel') + ' / ' + t('plugin.ai:agentChat.mcpUrlLabel')
      )
    }
    let headers = null
    if (manualForm.headersText.trim()) {
      try {
        headers = JSON.parse(manualForm.headersText)
      } catch (err) {
        throw new Error(t('plugin.ai:agentChat.mcpJsonInvalid', { message: err.message }))
      }
    }
    return [
      {
        name,
        isStateful: manualForm.keepAlive,
        streamProgress: false,
        mcpConfig: {
          type: 'http_mcp',
          url,
          headers,
        },
      },
    ]
  }

  let parsed
  try {
    parsed = JSON.parse(manualJson.value)
  } catch (err) {
    throw new Error(t('plugin.ai:agentChat.mcpJsonInvalid', { message: err.message }))
  }
  const servers = parsed?.mcpServers
  if (!servers || typeof servers !== 'object' || !Object.keys(servers).length) {
    throw new Error(t('plugin.ai:agentChat.mcpJsonMissingServers'))
  }
  return Object.entries(servers).map(([name, cfg]) => {
    if ('url' in cfg) {
      return {
        name,
        isStateful: manualForm.keepAlive,
        streamProgress: Boolean(cfg.stream_progress),
        mcpConfig: {
          type: 'http_mcp',
          url: cfg.url,
          headers: cfg.headers || null,
          timeout: cfg.timeout ?? null,
        },
      }
    }
    return {
      name,
      isStateful: manualForm.keepAlive,
      streamProgress: Boolean(cfg.stream_progress),
      mcpConfig: {
        type: 'stdio_mcp',
        command: cfg.command,
        args: cfg.args || null,
        env: cfg.env || null,
        cwd: cfg.cwd || null,
      },
    }
  })
}

const handleSubmitManual = async () => {
  manualError.value = ''
  let mcps
  try {
    mcps = parseManualMcps()
  } catch (err) {
    manualError.value = err.message
    return
  }

  submitting.value = true
  try {
    await props.onAddManual(mcps)
    ElMessage.success(t('plugin.ai:agentChat.mcpAdded'))
    manualForm.name = ''
    manualForm.url = ''
    manualForm.headersText = ''
    manualJson.value = ''
    emit('update:modelValue', false)
  } catch (err) {
    manualError.value = err?.message || String(err)
  } finally {
    submitting.value = false
  }
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      selectedIds.value = new Set()
      manualError.value = ''
      installError.value = ''
      emit('refresh-library')
      if (activeTab.value === 'hub') {
        loadHubsIfNeeded()
      }
    } else {
      cancelInstallCard()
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

.external-link {
  color: var(--chat-accent);
  text-decoration: none;
}

.external-link:hover,
.external-link:focus-visible {
  text-decoration: underline;
  text-underline-offset: 3px;
}

.external-link:focus-visible {
  border-radius: var(--chat-radius-xs);
  outline: none;
  box-shadow: 0 0 0 2px var(--chat-focus-ring);
}

.tab-footer {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px solid var(--chat-border);
}

.install-header {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 14px;
}

.install-header__title {
  color: var(--chat-text);
  font-size: var(--chat-fs-ui);
  font-weight: 600;
}

.field-hint {
  margin-top: 4px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-label);
  line-height: 1.45;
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
</style>
