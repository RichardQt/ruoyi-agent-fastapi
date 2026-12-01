<template>
  <el-dialog
    :model-value="modelValue"
    class="agent-chat-dialog agent-chat-theme"
    :title="t('plugin.ai:agentChat.filesPreviewTitle', { path: file?.path || '' })"
    width="760px"
    append-to-body
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <div class="preview-toolbar">
      <el-tag
        size="small"
        type="info"
        effect="plain"
      >
        {{ t('plugin.ai:agentChat.filesReadOnlyTag') }}
      </el-tag>
      <el-button
        size="small"
        :icon="CopyDocument"
        :disabled="!file?.text"
        @click="copyContent"
      >
        {{ t('plugin.ai:agentChat.copy') }}
      </el-button>
    </div>

    <div
      v-loading="loading"
      class="preview-body"
    >
      <pre
        v-if="file?.text"
        class="preview-code"
      ><code>{{ file.text }}</code></pre>
      <p
        v-else-if="!loading"
        class="preview-empty"
      >
        {{ t('plugin.ai:agentChat.filesFileEmpty') }}
      </p>
    </div>
  </el-dialog>
</template>

<script setup>
import { CopyDocument } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { t } from '../../../i18n'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  file: {
    type: Object,
    default: null,
  },
  loading: {
    type: Boolean,
    default: false,
  },
})

defineEmits(['update:modelValue'])

const copyContent = async () => {
  const text = props.file?.text || ''
  if (!text) {
    return
  }
  try {
    await navigator.clipboard.writeText(text)
    ElMessage.success(t('plugin.ai:agentChat.copied'))
  } catch {
    ElMessage.error(t('plugin.ai:agentChat.copyFailed'))
  }
}
</script>

<style scoped>
.preview-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin-bottom: 10px;
}

.preview-body {
  min-height: 160px;
  max-height: 62vh;
  overflow: auto;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-sm);
  background: var(--chat-code-bg);
}

.preview-code {
  margin: 0;
  padding: 14px 16px;
  color: var(--chat-ink-secondary);
  font-family: var(--chat-mono);
  font-size: var(--chat-fs-meta);
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
  tab-size: 4;
}

.preview-empty {
  margin: 0;
  padding: 56px 16px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  text-align: center;
}
</style>
