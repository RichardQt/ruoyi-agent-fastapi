<template>
  <div class="markdown-block">
    <MarkdownRender
      :content="content"
      :is-dark="isDark"
      :final="final"
      mode="chat"
    />
  </div>
</template>

<script setup>
import { useDark } from '@vueuse/core'
import { MarkdownRender, enableKatex, enableMermaid, preloadCodeBlockRuntime } from 'markstream-vue'
import 'markstream-vue/index.css'
import 'katex/dist/katex.min.css'

enableMermaid()
enableKatex()
preloadCodeBlockRuntime()

defineProps({
  content: {
    type: String,
    default: '',
  },
  final: {
    type: Boolean,
    default: true,
  },
})

const isDark = useDark()
</script>

<style scoped>
.markdown-block {
  min-width: 0;
  color: var(--chat-text);
  font-size: var(--chat-fs-body);
  line-height: 1.76;
  overflow-wrap: break-word;
}

.markdown-block :deep(p) {
  margin: 0 0 0.9em;
}

.markdown-block :deep(p:last-child) {
  margin-bottom: 0;
}

.markdown-block :deep(h1),
.markdown-block :deep(h2),
.markdown-block :deep(h3),
.markdown-block :deep(h4) {
  margin: 1.35em 0 0.55em;
  color: var(--chat-text);
  font-weight: 650;
  line-height: 1.32;
  letter-spacing: -0.02em;
}

.markdown-block :deep(h1:first-child),
.markdown-block :deep(h2:first-child),
.markdown-block :deep(h3:first-child) {
  margin-top: 0.1em;
}

.markdown-block :deep(h1) {
  font-size: 1.38em;
}

.markdown-block :deep(h2) {
  font-size: 1.22em;
}

.markdown-block :deep(h3) {
  font-size: 1.1em;
}

.markdown-block :deep(ul),
.markdown-block :deep(ol) {
  margin: 0.5em 0 0.95em;
  padding-left: 1.4em;
}

.markdown-block :deep(li) {
  margin: 0.28em 0;
}

.markdown-block :deep(li::marker) {
  color: var(--chat-muted);
}

.markdown-block :deep(blockquote) {
  margin: 0.9em 0;
  padding: 0.45em 1em;
  border-left: 2px solid var(--chat-accent-border);
  border-radius: 0 var(--chat-radius-xs) var(--chat-radius-xs) 0;
  background: var(--chat-fill-subtle);
  color: var(--chat-ink-secondary);
}

.markdown-block :deep(a) {
  color: var(--chat-accent);
  text-decoration: none;
  background-image: linear-gradient(currentColor, currentColor);
  background-repeat: no-repeat;
  background-position: 0 100%;
  background-size: 0% 1px;
  padding-bottom: 1px;
  transition: background-size var(--chat-m-in) var(--chat-ease);
}

.markdown-block :deep(a:hover),
.markdown-block :deep(a:focus-visible) {
  background-size: 100% 1px;
}

.markdown-block :deep(code) {
  padding: 0.14em 0.4em;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-xs);
  background: var(--chat-code-bg);
  font-family: var(--chat-mono);
  font-size: 0.86em;
}

.markdown-block :deep(pre) {
  margin: 0.95em 0;
  border: 1px solid var(--chat-border);
  border-radius: var(--chat-radius-md);
  background: var(--chat-code-bg);
  overflow: auto;
}

.markdown-block :deep(pre code) {
  border: 0;
  background: transparent;
  padding: 0;
}

.markdown-block :deep(table) {
  display: block;
  width: 100%;
  margin: 1em 0;
  border-collapse: collapse;
  overflow-x: auto;
  font-size: 0.92em;
}

.markdown-block :deep(th),
.markdown-block :deep(td) {
  padding: 8px 12px;
  border: 1px solid var(--chat-border);
  text-align: left;
}

.markdown-block :deep(th) {
  background: var(--chat-fill);
  color: var(--chat-text);
  font-weight: 600;
}

.markdown-block :deep(hr) {
  margin: 1.5em 0;
  border: 0;
  border-top: 1px solid var(--chat-border);
}

.markdown-block :deep(img) {
  max-width: 100%;
  border-radius: var(--chat-radius-md);
}
</style>
