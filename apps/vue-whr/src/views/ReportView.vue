<template>
  <div class="report-view">
    <!-- 未选中报告：列表视图 -->
    <template v-if="!selectedReport">
      <div class="header">
        <h2>推演报告</h2>
        <button class="btn-primary" :disabled="creating || !runId" @click="handleCreate">
          <span v-if="creating" class="spin-icon">⟳</span>
          <span v-else>+</span>
          生成报告
        </button>
      </div>
      <p v-if="!runId" class="hint">请先完成推演后再生成报告</p>
      <div v-if="loading" class="loading">加载中...</div>
      <p v-else-if="reports.length === 0" class="hint">暂无报告</p>
      <div v-else class="report-list">
        <button
          v-for="r in reports"
          :key="r.id"
          class="report-card"
          @click="selectReport(r.id)"
        >
          <div class="card-top">
            <span class="report-title">{{ r.title }}</span>
            <span class="report-date">{{ formatDate(r.created_at) }}</span>
          </div>
          <div class="card-meta">{{ r.report_type }} · {{ r.status }}</div>
        </button>
      </div>
    </template>

    <!-- 报告详情 + 对话 -->
    <template v-else>
      <div class="header">
        <div class="header-left">
          <button class="back-btn" @click="selectedReport = null">← 返回列表</button>
          <h2>{{ selectedReport.title }}</h2>
        </div>
        <span class="download-link">下载 Markdown</span>
      </div>

      <!-- 执行摘要 -->
      <div v-if="execSummary" class="card">
        <h3>执行摘要</h3>
        <p>{{ execSummary.headline }}</p>
      </div>

      <!-- 关键转折点 -->
      <div v-if="turningPoints.length > 0" class="card">
        <h3>关键转折点</h3>
        <div v-for="(tp, i) in turningPoints.slice(0, 5)" :key="i" class="tp-row">
          <span class="tp-round">第{{ tp.round_no }}轮</span>
          <span>{{ tp.title }}</span>
        </div>
      </div>

      <!-- Agent 分析 -->
      <div v-if="agentAnalysis.length > 0" class="card">
        <h3>Agent 分析</h3>
        <div v-for="(a, i) in agentAnalysis" :key="i" class="agent-row">
          <span class="agent-action">{{ a.selected_action_type }}</span>
          <span class="agent-summary">{{ a.summary }}</span>
        </div>
      </div>

      <!-- 对话区域 -->
      <div class="chat-box">
        <div class="chat-header">
          <span>报告对话</span>
          <span class="chat-hint">基于报告内容进行问答</span>
        </div>
        <div class="chat-messages">
          <p v-if="chatMessages.length === 0" class="chat-empty">
            试试问："哪一轮是关键转折？" 或 "各角色的决策逻辑是什么？"
          </p>
          <div
            v-for="(msg, i) in chatMessages"
            :key="i"
            class="chat-msg"
            :class="{ user: msg.role === 'user' }"
          >
            <div class="msg-bubble" :class="msg.role">
              {{ msg.content }}
            </div>
            <div v-if="msg.citations && msg.citations.length > 0" class="msg-citations">
              引用：
              <span v-for="(c, j) in msg.citations" :key="j" class="citation">
                第{{ c.round_no }}轮 {{ c.event_code }}
              </span>
            </div>
          </div>
          <div v-if="chatLoading" class="chat-thinking">思考中...</div>
        </div>
        <div class="chat-input-row">
          <input
            v-model="chatInput"
            class="input"
            placeholder="输入问题..."
            @keydown.enter="handleChat"
          />
          <button class="btn-primary" :disabled="chatLoading || !chatInput.trim()" @click="handleChat">
            发送
          </button>
        </div>
      </div>
    </template>
  </div>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue'
import { api, type ReportItem } from '../services/api'

const props = defineProps<{
  projectId: string
  runId: string | null
}>()

const reports = ref<ReportItem[]>([])
const selectedReport = ref<ReportItem | null>(null)
const creating = ref(false)
const loading = ref(false)

const chatMessages = ref<{ role: string; content: string; citations?: Record<string, unknown>[] }[]>([])
const chatInput = ref('')
const chatLoading = ref(false)

const execSummary = computed(() => selectedReport.value?.report_json?.executive_summary as Record<string, unknown> | undefined)
const agentAnalysis = computed(() => (selectedReport.value?.report_json?.agent_analysis || []) as Record<string, unknown>[])
const turningPoints = computed(() => (selectedReport.value?.report_json?.key_turning_points || []) as Record<string, unknown>[])

function formatDate(d: string) {
  if (!d) return ''
  return new Date(d).toLocaleString('zh-CN')
}

async function loadReports() {
  loading.value = true
  try {
    reports.value = await api.listReports(props.projectId)
  } catch (err) {
    console.error('加载报告失败:', err)
  } finally {
    loading.value = false
  }
}

async function handleCreate() {
  if (!props.runId) return
  creating.value = true
  try {
    const result = await api.createReport(props.projectId, { run_id: props.runId, report_type: 'summary' })
    await loadReports()
    const detail = await api.getReport(props.projectId, result.report_id)
    selectedReport.value = detail
    chatMessages.value = []
  } catch (err) {
    alert('创建报告失败: ' + String(err))
  } finally {
    creating.value = false
  }
}

async function selectReport(reportId: string) {
  try {
    selectedReport.value = await api.getReport(props.projectId, reportId)
    chatMessages.value = []
  } catch (err) {
    console.error('加载报告详情失败:', err)
  }
}

async function handleChat() {
  if (!selectedReport.value || !chatInput.value.trim()) return
  const msg = chatInput.value.trim()
  chatInput.value = ''
  chatMessages.value.push({ role: 'user', content: msg })
  chatLoading.value = true
  try {
    const result = await api.chatReport(props.projectId, selectedReport.value.id, msg)
    chatMessages.value.push({
      role: 'assistant',
      content: result.answer,
      citations: result.citations,
    })
  } catch (err) {
    chatMessages.value.push({ role: 'assistant', content: `对话失败: ${String(err)}` })
  } finally {
    chatLoading.value = false
  }
}

onMounted(loadReports)
watch(() => props.runId, () => { if (props.runId) loadReports() })
</script>

<style scoped>
.report-view {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.header {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.header h2 { margin: 0; font-size: 18px; }
.header-left { display: flex; align-items: center; gap: 10px; }

.back-btn {
  border: none;
  background: #f1f5f9;
  color: #64748b;
  padding: 4px 12px;
  border-radius: 6px;
  cursor: pointer;
  font-size: 12px;
}
.back-btn:hover { background: #e2e8f0; color: #334155; }

.download-link { font-size: 12px; color: #64748b; cursor: pointer; }
.download-link:hover { color: #2563eb; }

.hint { color: #94a3b8; font-size: 13px; text-align: center; padding: 32px; }
.loading { color: #94a3b8; text-align: center; padding: 32px; }

.report-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.report-card {
  width: 100%;
  text-align: left;
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 10px;
  padding: 14px 16px;
  cursor: pointer;
  transition: all 0.15s;
}
.report-card:hover { border-color: #93c5fd; }

.card-top {
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.report-title { font-size: 14px; font-weight: 500; color: #0f172a; }
.report-date { font-size: 11px; color: #94a3b8; }
.card-meta { font-size: 11px; color: #94a3b8; margin-top: 4px; }

/* 卡片 */
.card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 12px;
  padding: 16px 20px;
}
.card h3 { margin: 0 0 8px 0; font-size: 14px; }
.card p { margin: 0; font-size: 13px; color: #475569; line-height: 1.7; }

.tp-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 12px;
  color: #475569;
}
.tp-round {
  background: #fffbeb;
  color: #b45309;
  font-size: 11px;
  padding: 2px 8px;
  border-radius: 4px;
  flex-shrink: 0;
}

.agent-row {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-bottom: 6px;
  font-size: 12px;
}
.agent-action {
  background: #f3e8ff;
  color: #7c3aed;
  font-size: 10px;
  padding: 2px 8px;
  border-radius: 4px;
  flex-shrink: 0;
}
.agent-summary { color: #475569; }

/* 对话 */
.chat-box {
  border: 1px solid #bfdbfe;
  border-radius: 12px;
  background: white;
  overflow: hidden;
}
.chat-header {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  border-bottom: 1px solid #e2e8f0;
  font-size: 13px;
  font-weight: 500;
}
.chat-hint { font-weight: 400; color: #94a3b8; font-size: 11px; }

.chat-messages {
  padding: 16px;
  max-height: 260px;
  overflow-y: auto;
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.chat-empty { color: #94a3b8; font-size: 12px; text-align: center; padding: 20px; }
.chat-msg { display: flex; flex-direction: column; }
.chat-msg.user { align-items: flex-end; }

.msg-bubble {
  max-width: 80%;
  padding: 8px 14px;
  border-radius: 10px;
  font-size: 13px;
  line-height: 1.6;
}
.msg-bubble.user {
  background: #eff6ff;
  color: #1e40af;
}
.msg-bubble.assistant {
  background: #f1f5f9;
  color: #334155;
}

.msg-citations {
  font-size: 10px;
  color: #94a3b8;
  margin-top: 4px;
  padding: 0 4px;
}
.citation { margin-right: 8px; }

.chat-thinking {
  font-size: 12px;
  color: #94a3b8;
}

.chat-input-row {
  display: flex;
  gap: 8px;
  padding: 12px 16px;
  border-top: 1px solid #e2e8f0;
}

.input {
  flex: 1;
  padding: 8px 12px;
  border: 1px solid #e2e8f0;
  border-radius: 8px;
  font-size: 13px;
  outline: none;
}
.input:focus { border-color: #2563eb; }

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

.spin-icon { display: inline-block; animation: spin 0.8s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
</style>
