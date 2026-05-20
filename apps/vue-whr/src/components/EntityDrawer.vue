<template>
  <Teleport to="body">
    <div v-if="entity" class="drawer-overlay" @click.self="$emit('close')">
      <div class="drawer">
        <div class="drawer-header">
          <div class="header-left">
            <span class="type-badge" :class="typeColorClass">{{ typeLabel }}</span>
            <h3>{{ entity.name }}</h3>
          </div>
          <button class="close-btn" @click="$emit('close')">✕</button>
        </div>

        <div class="drawer-body">
          <div class="field">
            <div class="field-label">编码</div>
            <div class="field-value mono">{{ entity.entity_code }}</div>
          </div>

          <div v-if="entity.summary" class="field">
            <div class="field-label">摘要</div>
            <div class="field-value">{{ entity.summary }}</div>
          </div>

          <div v-if="entity.confidence_score != null" class="field">
            <div class="field-label">置信度</div>
            <div class="confidence-bar">
              <div class="bar-track">
                <div
                  class="bar-fill"
                  :style="{ width: (entity.confidence_score * 100) + '%' }"
                ></div>
              </div>
              <span class="bar-text">{{ (entity.confidence_score * 100).toFixed(0) }}%</span>
            </div>
          </div>

          <div v-if="Object.keys(entity.attrs_json).length > 0" class="field">
            <div class="field-label">属性</div>
            <div v-for="(val, key) in entity.attrs_json" :key="key" class="attr-row">
              <span class="attr-key">{{ key }}：</span>
              <span class="attr-val">{{ String(val) }}</span>
            </div>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import type { EntityItem } from '../services/api'

const props = defineProps<{ entity: EntityItem | null }>()
defineEmits<{ close: [] }>()

const TYPE_LABEL: Record<string, string> = {
  person: '人物', org: '组织', place: '地点',
  event: '事件', evidence: '证据', resource: '资源',
}

const TYPE_COLOR: Record<string, string> = {
  person: 'badge-indigo',
  org: 'badge-green',
  place: 'badge-amber',
  event: 'badge-red',
  evidence: 'badge-purple',
  resource: 'badge-cyan',
}

const typeLabel = computed(() => TYPE_LABEL[props.entity?.entity_type || ''] || props.entity?.entity_type || '')
const typeColorClass = computed(() => TYPE_COLOR[props.entity?.entity_type || ''] || 'badge-gray')
</script>

<style scoped>
.drawer-overlay {
  position: fixed;
  inset: 0;
  z-index: 1000;
  background: rgba(15, 23, 42, 0.3);
}

.drawer {
  position: absolute;
  top: 0;
  right: 0;
  bottom: 0;
  width: 380px;
  background: white;
  box-shadow: -4px 0 24px rgba(15, 23, 42, 0.12);
  display: flex;
  flex-direction: column;
}

.drawer-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 20px 24px;
  border-bottom: 1px solid #e2e8f0;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
}
.header-left h3 {
  margin: 0;
  font-size: 16px;
}

.type-badge {
  font-size: 11px;
  padding: 3px 10px;
  border-radius: 999px;
}
.badge-indigo { background: #e0e7ff; color: #4338ca; }
.badge-green { background: #dcfce7; color: #16a34a; }
.badge-amber { background: #fef3c7; color: #d97706; }
.badge-red { background: #fee2e2; color: #dc2626; }
.badge-purple { background: #ede9fe; color: #7c3aed; }
.badge-cyan { background: #cffafe; color: #0891b2; }
.badge-gray { background: #f1f5f9; color: #64748b; }

.close-btn {
  border: none;
  background: none;
  font-size: 18px;
  color: #94a3b8;
  cursor: pointer;
  padding: 4px 8px;
  border-radius: 6px;
}
.close-btn:hover { background: #f1f5f9; color: #0f172a; }

.drawer-body {
  flex: 1;
  overflow-y: auto;
  padding: 20px 24px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.field-label {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #94a3b8;
  margin-bottom: 4px;
}

.field-value {
  font-size: 14px;
  color: #334155;
  line-height: 1.6;
}
.mono { font-family: monospace; font-size: 13px; }

.confidence-bar {
  display: flex;
  align-items: center;
  gap: 10px;
}
.bar-track {
  flex: 1;
  height: 8px;
  border-radius: 4px;
  background: #f1f5f9;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: 4px;
  background: #2563eb;
  transition: width 0.3s;
}
.bar-text {
  font-size: 12px;
  color: #64748b;
  width: 36px;
}

.attr-row {
  display: flex;
  gap: 4px;
  font-size: 13px;
  margin-top: 4px;
}
.attr-key {
  color: #64748b;
  flex-shrink: 0;
}
.attr-val {
  color: #334155;
  word-break: break-all;
}
</style>
