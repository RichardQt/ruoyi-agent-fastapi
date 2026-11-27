<template>
  <el-dialog
    :model-value="modelValue"
    class="agent-chat-dialog agent-chat-theme"
    :title="t('plugin.ai:agentChat.agentSettings')"
    width="560px"
    append-to-body
    :close-on-click-modal="false"
    @update:model-value="$emit('update:modelValue', $event)"
  >
    <p class="dialog-subtitle">{{ t('plugin.ai:agentChat.agentSettingsDesc') }}</p>

    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-position="top"
      @submit.prevent="handleSave"
    >
      <el-form-item
        :label="t('plugin.ai:agentChat.agentNameLabel')"
        prop="name"
      >
        <el-input
          v-model="form.name"
          maxlength="100"
          :placeholder="t('plugin.ai:agentChat.agentNamePlaceholder')"
        />
      </el-form-item>

      <el-form-item
        :label="t('plugin.ai:agentChat.systemPromptLabel')"
        prop="systemPrompt"
      >
        <el-input
          v-model="form.systemPrompt"
          type="textarea"
          :rows="6"
          maxlength="20000"
          show-word-limit
          :placeholder="t('plugin.ai:agentChat.systemPromptPlaceholder')"
        />
      </el-form-item>

      <el-form-item
        :label="t('plugin.ai:agentChat.maxItersLabel')"
        prop="maxIters"
      >
        <el-input-number
          v-model="form.maxIters"
          :min="1"
          :max="200"
          :step="5"
        />
      </el-form-item>
    </el-form>

    <el-alert
      type="info"
      :closable="false"
      show-icon
      class="policy-alert"
      :title="t('plugin.ai:agentChat.agentReadonlyPolicyNotice')"
    />

    <template #footer>
      <el-button
        :disabled="busy"
        @click="$emit('update:modelValue', false)"
      >
        {{ t('plugin.ai:agentChat.cancel') }}
      </el-button>
      <el-button
        type="primary"
        :loading="busy"
        @click="handleSave"
      >
        {{ t('plugin.ai:agentChat.save') }}
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup>
import { reactive, ref, watch } from 'vue'
import { t } from '../../../i18n'

const props = defineProps({
  modelValue: {
    type: Boolean,
    default: false,
  },
  agent: {
    type: Object,
    default: () => ({ name: '', systemPrompt: '', maxIters: 50 }),
  },
  busy: {
    type: Boolean,
    default: false,
  },
})

const emit = defineEmits(['update:modelValue', 'save'])

const formRef = ref(null)
const form = reactive({
  name: '',
  systemPrompt: '',
  maxIters: 50,
})

const rules = {
  name: [
    {
      required: true,
      get message() {
        return t('plugin.ai:agentChat.agentNameRequired')
      },
      trigger: 'blur',
    },
  ],
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      form.name = props.agent?.name || ''
      form.systemPrompt = props.agent?.systemPrompt || ''
      form.maxIters = Number(props.agent?.maxIters) || 50
    }
  }
)

const handleSave = async () => {
  const valid = await formRef.value?.validate().catch(() => false)
  if (!valid) {
    return
  }
  emit('save', {
    name: form.name.trim(),
    systemPrompt: form.systemPrompt,
    maxIters: Number(form.maxIters) || 50,
  })
}
</script>

<style scoped>
.dialog-subtitle {
  margin: -4px 0 14px;
  color: var(--chat-muted);
  font-size: var(--chat-fs-meta);
  line-height: 1.55;
}

.policy-alert {
  margin-top: 4px;
}
</style>
