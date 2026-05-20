<template>
  <div class="sim-view">
    <!-- 未启动推演：显示启动面板 -->
    <div v-if="!runId && !streaming" class="launch-panel">
      <p class="hint">配置并启动 LLM 推演</p>
      <div class="launch-form">
        <input
          v-model="streamForm.run_name"
          placeholder="推演名称"
          class="input"
        />
        <label class="label-sm">轮数：</label>
        <input
          v-model.number="streamForm.max_rounds"
          type="number"
          min="1"
          max="10"
          class="input narrow"
        />
        <button class="btn-primary" @click="startStream">流式推演</button>
      </div>
    </div>

    <!-- 流式推演进行中 -->
    <div v-if="streaming" class="stream-panel">
      <div class="stream-header">
        <span class="spin-icon">⟳</span>
        <span>LLM 推演进行中...</span>
        <button class="btn-danger" @click="abort">中止</button>
      </div>
      <div class="stream-logs">
        <div v-for="(log, i) in streamLogs" :key="i" class="log-entry">
          <span class="log-dot" :class="logDotClass(log.type)"></span>
          <span class="log-msg">{{ log.message }}</span>
        </div>
      </div>
    </div>

    <!-- 推演结果 -->
    <div v-if="run && !streaming" class="result-panel">
      <!-- 顶部概览 -->
      <div class="result-header">
        <h2>{{ run.run_name }}</h2>
        <div class="header-actions">
          <span class="status-badge">{{ run.status }} · {{ run.current_round }}/{{ run.max_rounds }} 轮</span>
          <button class="btn-primary" @click="showIntervention = !showIntervention">+ 干预实验</button>
        </div>
      </div>

      <!-- 干预表单 -->
      <div v-if="showIntervention" class="intervention-form">
        <h3>创建干预变量</h3>
        <div class="form-row">
          <input v-model="interventionForm.title" placeholder="干预标题" class="input" />
          <select v-model="interventionForm.intervention_type" class="input">
            <option value="evidence_revealed">证据曝光</option>
            <option value="info_exposed">信息泄露</option>
            <option value="public_statement">公开声明</option>
            <option value="manual_adjustment">手动调整</option>
          </select>
        </div>
        <textarea
          v-model="interventionForm.raw_input"
          placeholder="描述干预内容..."
          class="textarea"
          rows="3"
        ></textarea>
        <div class="form-row">
          <label class="label-sm">目标轮次：</label>
          <input v-model.number="interventionForm.target_round_no" type="number" min="1" :max="run.max_rounds" class="input narrow" />
          <button
            class="btn-primary"
            :disabled="applying || !interventionForm.title || !interventionForm.raw_input"
            @click="handleIntervention"
          >
            {{ applying ? '执行中...' : '应用干预' }}
          </button>
        </div>
      </div>

      <!-- 轮次导航 -->
      <div v-if="rounds.length > 0" class="round-nav">
        <button :disabled="activeRound <= 1" @click="activeRound = Math.max(1, activeRound - 1)">←</button>
        <button
          v-for="r in rounds"
          :key="r.round_no"
          class="round-btn"
          :class="{ active: activeRound === r.round_no }"
          @click="activeRound = r.round_no"
        >
          第 {{ r.round_no }} 轮
        </button>
        <button
          :disabled="activeRound >= rounds.length"
          @click="activeRound = Math.min(rounds.length, activeRound + 1)"
        >→</button>
        <span class="round-info">{{ currentEvents.length }} 个事件</span>
      </div>

      <!-- 世界状态指标 -->
      <div v-if="currentMetrics" class="metrics">
        <span v-for="(val, key) in currentMetrics" :key="key" class="metric-tag">
          {{ key }}: {{ typeof val === 'number' ? (val as number).toFixed(2) : val }}
        </span>
      </div>

      <!-- 事件列表 -->
      <div class="events-list">
        <div
          v-for="ev in currentEvents"
          :key="ev.id"
          class="event-card"
          :class="{ expanded: expandedEventId === ev.id }"
        >
          <button class="event-header" @click="toggleEvent(ev.id)">
            <span class="event-dot" :style="{ backgroundColor: dotColor(ev.importance_score) }"></span>
            <div class="event-content">
              <div class="event-title-row">
                <span class="event-title">{{ ev.title }}</span>
                <span v-if="isLLMEvent(ev)" class="llm-badge">LLM</span>
                <span v-else-if="ev.payload_json?.decision_source" class="rule-badge">规则</span>
              </div>
              <p v-if="ev.description" class="event-desc">{{ ev.description }}</p>
            </div>
            <span v-if="ev.importance_score != null" class="event-score">
              {{ (ev.importance_score * 100).toFixed(0) }}%
            </span>
          </button>

          <!-- 决策详情展开 -->
          <div v-if="expandedEventId === ev.id" class="event-body">
            <DecisionDetail :payload="(ev.payload_json || {}) as Record<string, unknown>" />
          </div>
        </div>
      </div>

      <!-- 分支出列表 -->
      <div v-if="branches.length > 0" class="section">
        <h3>假设分支出（{{ branches.length }}）</h3>
        <div v-for="br in branches" :key="br.id" class="branch-card">
          <div class="branch-top">
            <span class="branch-name">{{ br.branch_name }}</span>
            <div class="branch-meta">
              <span v-if="br.probability_score != null">概率 {{ (br.probability_score * 100).toFixed(0) }}%</span>
              <span v-if="br.risk_score != null">风险 {{ (br.risk_score * 100).toFixed(0) }}%</span>
            </div>
          </div>
          <div v-if="br.trigger_reason" class="branch-reason">{{ br.trigger_reason }}</div>
        </div>
      </div>

      <!-- 干预历史 -->
      <div v-if="interventions.length > 0" class="section">
        <h3>干预历史（{{ interventions.length }}）</h3>
        <div v-for="iv in interventions" :key="iv.id" class="iv-card">
          <div>
            <span class="iv-title">{{ iv.title }}</span>
            <span class="iv-type">{{ iv.intervention_type }}</span>
          </div>
          <span class="iv-status" :class="iv.status === 'applied' ? 'done' : 'pending'">
            {{ iv.status === 'applied' ? '已应用' : '待处理' }}
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { ref, reactive, computed, onBeforeUnmount } from 'vue'
import DecisionDetail from '../components/DecisionDetail.vue'
import {
  api,
  type SimulationRun,
  type SimulationRound,
  type BranchItem,
  type InterventionItem,
  type SSEEvent,
  type TimelineEvent,
} from '../services/api'

const props = defineProps<{
  projectId: string
  runId: string | null
}>()

const emit = defineEmits<{
  runCreated: [runId: string]
}>()

const run = ref<SimulationRun | null>(null)
const rounds = ref<SimulationRound[]>([])
const branches = ref<BranchItem[]>([])
const interventions = ref<InterventionItem[]>([])

const activeRound = ref(1)
const expandedEventId = ref<string | null>(null)

/* 流式 */
const streaming = ref(false)
const streamLogs = ref<{ type: string; message: string }[]>([])
const streamForm = reactive({ run_name: '主世界线_v1', max_rounds: 3 })
let abortFn: (() => void) | null = null

/* 干预 */
const showIntervention = ref(false)
const applying = ref(false)
const interventionForm = reactive({
  title: '',
  raw_input: '',
  intervention_type: 'evidence_revealed',
  target_round_no: 2,
})

const currentEvents = computed(() => {
  const r = rounds.value.find((r) => r.round_no === activeRound.value)
  return r?.events ?? []
})

const currentMetrics = computed(() => {
  const r = rounds.value.find((r) => r.round_no === activeRound.value)
  const snapshot = r?.state?.snapshot_json
  const metrics = snapshot?.metrics as Record<string, unknown> | undefined
  if (!metrics) return null
  const filtered: Record<string, unknown> = {}
  for (const [k, v] of Object.entries(metrics)) {
    if (k !== 'scenario_type' && k !== 'active_agents') filtered[k] = v
  }
  return Object.keys(filtered).length > 0 ? filtered : null
})

function dotColor(score: number | null): string {
  if (!score) return '#22c55e'
  if (score > 0.8) return '#ef4444'
  if (score > 0.6) return '#f59e0b'
  return '#22c55e'
}

function logDotClass(type: string): string {
  if (type === 'error') return 'dot-red'
  if (type === 'round_completed') return 'dot-green'
  if (type === 'decision_results') return 'dot-amber'
  return 'dot-blue'
}

function isLLMEvent(ev: TimelineEvent): boolean {
  const src = ev.payload_json?.decision_source as string | undefined
  return src?.includes('llm') ?? false
}

function toggleEvent(id: string) {
  expandedEventId.value = expandedEventId.value === id ? null : id
}

async function loadRunData(rid: string) {
  for (let attempt = 0; attempt <= 2; attempt++) {
    try {
      const [roundsData, branchData, ivData] = await Promise.all([
        api.listRounds(props.projectId, rid),
        api.listBranches(props.projectId, rid).catch(() => [] as BranchItem[]),
        api.listInterventions(props.projectId).catch(() => [] as InterventionItem[]),
      ])
      run.value = roundsData.run
      rounds.value = roundsData.rounds
      branches.value = branchData
      interventions.value = ivData
      if (roundsData.rounds.length > 0) {
        activeRound.value = roundsData.rounds[roundsData.rounds.length - 1].round_no
      }
      return
    } catch (err) {
      console.error(`加载推演数据失败 (第${attempt + 1}次):`, err)
      if (attempt < 2) {
        await new Promise((r) => setTimeout(r, 1000 * (attempt + 1)))
      }
    }
  }
}

function startStream() {
  streaming.value = true
  streamLogs.value = []
  let capturedRunId: string | null = null

  abortFn = api.streamSimulation(
    props.projectId,
    { run_name: streamForm.run_name, max_rounds: streamForm.max_rounds },
    (event: SSEEvent) => {
      const log = { type: event.type, message: '' }
      switch (event.type) {
        case 'simulation_started': log.message = '推演启动...'; break
        case 'round_started': log.message = `第 ${event.round_no} 轮开始`; break
        case 'decision_results': log.message = `第 ${event.round_no} 轮决策完成 · ${(event.decisions as unknown[])?.length || 0} 个 Agent`; break
        case 'round_completed': log.message = `第 ${event.round_no} 轮完成`; break
        case 'simulation_completed': {
          const s = event.summary as Record<string, unknown> | undefined
          log.message = `推演完成 · ${s?.total_rounds || '?'} 轮 · ${s?.total_events || '?'} 个事件`
          break
        }
        case 'simulation_result': capturedRunId = (event.result as Record<string, unknown>)?.run_id as string; log.message = '结果已保存'; break
        case 'error': log.message = `错误: ${event.detail}`; break
        default: log.message = event.type
      }
      streamLogs.value.push(log)
    },
    () => {
      streaming.value = false
      if (capturedRunId) {
        emit('runCreated', capturedRunId)
        loadRunData(capturedRunId)
      }
    },
    (err) => {
      streaming.value = false
      if (capturedRunId) {
        emit('runCreated', capturedRunId)
        loadRunData(capturedRunId)
        streamLogs.value.push({ type: 'warning', message: '连接中断，正在加载已保存的结果...' })
      } else {
        streamLogs.value.push({ type: 'error', message: `连接失败: ${err.message}` })
      }
    },
  )
}

function abort() {
  abortFn?.()
  streaming.value = false
}

async function handleIntervention() {
  if (!props.runId) return
  applying.value = true
  try {
    const iv = await api.createIntervention(props.projectId, {
      run_id: props.runId,
      target_round_no: interventionForm.target_round_no,
      intervention_type: interventionForm.intervention_type,
      title: interventionForm.title,
      raw_input: interventionForm.raw_input,
    })
    await api.applyIntervention(props.projectId, iv.intervention_id, {
      new_run_name: `${interventionForm.title}_分支`,
      max_rounds: 3,
    })
    const [ivs, brs] = await Promise.all([
      api.listInterventions(props.projectId),
      api.listBranches(props.projectId, props.runId),
    ])
    interventions.value = ivs
    branches.value = brs
    showIntervention.value = false
  } catch (err) {
    alert('干预失败: ' + String(err))
  } finally {
    applying.value = false
  }
}

onBeforeUnmount(() => {
  abortFn?.()
})
</script>

<style scoped>
.sim-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

/* 启动面板 */
.launch-panel {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 16px;
  padding: 48px;
}
.hint { color: #64748b; font-size: 14px; }

.launch-form {
  display: flex;
  align-items: center;
  gap: 10px;
}

/* 流式 */
.stream-panel {
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.stream-header {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
  font-weight: 500;
}
.stream-logs {
  background: #0f172a;
  color: #e2e8f0;
  border-radius: 12px;
  padding: 16px;
  font-family: monospace;
  font-size: 12px;
  max-height: 360px;
  overflow-y: auto;
}
.log-entry {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 6px;
}
.log-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-top: 5px;
  flex-shrink: 0;
}
.dot-red { background: #ef4444; }
.dot-green { background: #22c55e; }
.dot-amber { background: #f59e0b; }
.dot-blue { background: #3b82f6; }
.log-msg { color: #cbd5e1; }

.spin-icon { display: inline-block; animation: spin 0.8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }

/* 结果面板 */
.result-panel {
  display: flex;
  flex-direction: column;
  gap: 16px;
}
.result-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.result-header h2 {
  margin: 0;
  font-size: 18px;
}
.header-actions {
  display: flex;
  align-items: center;
  gap: 10px;
}

.status-badge {
  font-size: 11px;
  background: #f0fdf4;
  color: #16a34a;
  padding: 4px 10px;
  border-radius: 6px;
}

/* 干预表单 */
.intervention-form {
  background: #eff6ff;
  border: 1px solid #bfdbfe;
  border-radius: 12px;
  padding: 16px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.intervention-form h3 { margin: 0; font-size: 14px; }

.form-row {
  display: flex;
  align-items: center;
  gap: 10px;
}

/* 轮次导航 */
.round-nav {
  display: flex;
  align-items: center;
  gap: 4px;
}
.round-nav button {
  padding: 4px 10px;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  background: white;
  cursor: pointer;
  font-size: 12px;
}
.round-nav button:hover:not(:disabled) { background: #f1f5f9; }
.round-nav button:disabled { opacity: 0.3; cursor: not-allowed; }

.round-btn {
  padding: 4px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 6px;
  background: white;
  cursor: pointer;
  font-size: 12px;
  color: #64748b;
}
.round-btn.active {
  background: #2563eb;
  color: white;
  border-color: #2563eb;
}
.round-info { font-size: 12px; color: #94a3b8; margin-left: 8px; }

/* 指标 */
.metrics {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
.metric-tag {
  font-size: 11px;
  background: #f1f5f9;
  color: #64748b;
  padding: 3px 10px;
  border-radius: 6px;
}

/* 事件 */
.events-list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.event-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  overflow: hidden;
}
.event-card.expanded {
  border-color: #93c5fd;
}

.event-header {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 12px 14px;
  width: 100%;
  border: none;
  background: none;
  cursor: pointer;
  text-align: left;
}
.event-header:hover { background: #f8fafc; }

.event-dot {
  width: 8px;
  height: 8px;
  border-radius: 50%;
  margin-top: 5px;
  flex-shrink: 0;
}

.event-content { flex: 1; min-width: 0; }
.event-title-row { display: flex; align-items: center; gap: 6px; margin-bottom: 2px; }
.event-title { font-size: 13px; font-weight: 500; color: #0f172a; }

.llm-badge {
  font-size: 10px;
  background: #f3e8ff;
  color: #7c3aed;
  padding: 1px 6px;
  border-radius: 4px;
}
.rule-badge {
  font-size: 10px;
  background: #dbeafe;
  color: #2563eb;
  padding: 1px 6px;
  border-radius: 4px;
}

.event-desc {
  margin: 0;
  font-size: 12px;
  color: #64748b;
  line-height: 1.5;
}
.event-score {
  font-size: 11px;
  color: #94a3b8;
  flex-shrink: 0;
}

.event-body {
  padding: 0 14px 12px;
  border-top: 1px solid #f1f5f9;
  padding-top: 10px;
}

/* 分支出 */
.section { margin-top: 12px; }
.section h3 { font-size: 14px; font-weight: 600; margin-bottom: 8px; }
.branch-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 12px 14px;
  margin-bottom: 6px;
}
.branch-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.branch-name { font-size: 13px; font-weight: 500; }
.branch-meta { font-size: 11px; color: #94a3b8; display: flex; gap: 10px; }
.branch-reason { font-size: 12px; color: #64748b; margin-top: 6px; }

.iv-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 10px 14px;
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 4px;
}
.iv-title { font-size: 13px; }
.iv-type { font-size: 11px; color: #94a3b8; margin-left: 8px; }
.iv-status { font-size: 11px; padding: 2px 8px; border-radius: 4px; }
.iv-status.done { background: #f0fdf4; color: #16a34a; }
.iv-status.pending { background: #fffbeb; color: #d97706; }

/* 通用 */
.input {
  padding: 8px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 13px;
  outline: none;
}
.input:focus { border-color: #2563eb; }
.input.narrow { width: 64px; }
.textarea {
  padding: 8px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 13px;
  outline: none;
  resize: none;
}
.textarea:focus { border-color: #2563eb; }
.label-sm { font-size: 12px; color: #64748b; }

.btn-primary {
  background: #2563eb;
  color: white;
  border: none;
  padding: 8px 16px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 13px;
}
.btn-primary:hover:not(:disabled) { background: #1d4ed8; }
.btn-primary:disabled { opacity: 0.5; cursor: not-allowed; }

.btn-danger {
  background: #fef2f2;
  color: #dc2626;
  border: none;
  padding: 6px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
  margin-left: auto;
}
.btn-danger:hover { background: #fee2e2; }
</style>
