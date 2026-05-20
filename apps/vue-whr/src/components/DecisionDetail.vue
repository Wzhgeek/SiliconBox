<template>
  <div class="decision-detail">
    <div class="row">
      <span class="label">决策来源：</span>
      <span class="badge" :class="isLLM ? 'badge-purple' : 'badge-blue'">
        {{ payload.decision_source || 'unknown' }}
      </span>
      <template v-if="payload.selected_action_type">
        <span class="label">选中动作：</span>
        <span class="badge badge-green">{{ payload.selected_action_type }}</span>
      </template>
    </div>

    <div v-if="payload.priority_score != null || payload.risk_score != null" class="row scores">
      <span v-if="payload.priority_score != null" class="score-item">
        ⚡ 优先级 {{ ((payload.priority_score as number) * 100).toFixed(0) }}%
      </span>
      <span v-if="payload.risk_score != null" class="score-item risk">
        ⚠ 风险 {{ ((payload.risk_score as number) * 100).toFixed(0) }}%
      </span>
    </div>

    <div v-if="payload.decision_summary" class="block">
      <span class="label">决策总结：</span>
      <span class="text">{{ payload.decision_summary }}</span>
    </div>

    <div v-if="payload.decision_rationale" class="block">
      <span class="label">决策理由：</span>
      <span class="text">{{ payload.decision_rationale }}</span>
    </div>

    <div v-if="payload.reflection_notes && (payload.reflection_notes as string[]).length > 0" class="block">
      <span class="label">反思笔记：</span>
      <span class="text">{{ (payload.reflection_notes as string[]).join('；') }}</span>
    </div>

    <div v-if="payload.llm_error" class="error-box">
      LLM 降级：{{ payload.llm_error }}
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'

const props = defineProps<{ payload: Record<string, unknown> }>()

const isLLM = computed(() => {
  const src = props.payload.decision_source as string | undefined
  return src?.includes('llm')
})
</script>

<style scoped>
.decision-detail {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.row {
  display: flex;
  align-items: center;
  gap: 6px;
  flex-wrap: wrap;
}

.label {
  font-size: 11px;
  color: #94a3b8;
}

.text {
  font-size: 12px;
  color: #334155;
  line-height: 1.6;
}

.badge {
  font-size: 10px;
  padding: 1px 8px;
  border-radius: 999px;
}
.badge-purple { background: #f3e8ff; color: #7c3aed; }
.badge-blue { background: #dbeafe; color: #2563eb; }
.badge-green { background: #dcfce7; color: #16a34a; }

.scores {
  gap: 12px;
}
.score-item {
  font-size: 11px;
  color: #d97706;
}
.score-item.risk {
  color: #ef4444;
}

.block {
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.error-box {
  font-size: 11px;
  background: #fef2f2;
  color: #dc2626;
  padding: 6px 10px;
  border-radius: 6px;
}
</style>
