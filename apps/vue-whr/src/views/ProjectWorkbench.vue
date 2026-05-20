<template>
  <AppLayout>
    <div class="workbench" v-if="project">
      <!-- 顶部导航 -->
      <header class="top-bar">
        <div class="breadcrumb">
          <router-link to="/" class="crumb">首页</router-link>
          <span class="sep">/</span>
          <router-link to="/project" class="crumb">项目</router-link>
          <span class="sep">/</span>
          <span class="current">{{ project.name }}</span>
          <span class="scenario-tag">{{ scenarioLabel }}</span>
        </div>
      </header>

      <div class="main-area">
        <!-- 左侧：流程步骤 -->
        <aside class="sidebar">
          <h3 class="sidebar-title">分析流程</h3>
          <button
            v-for="(step, idx) in steps"
            :key="step.key"
            class="step-btn"
            :class="{
              done: stepState(step.key).status === 'done',
              loading: stepState(step.key).status === 'loading',
              error: stepState(step.key).status === 'error',
              disabled: isStepDisabled(idx),
            }"
            :disabled="isStepDisabled(idx)"
            @click="handlers[step.key]()"
          >
            <span class="step-icon">
              <span v-if="stepState(step.key).status === 'loading'" class="spin-icon">⟳</span>
              <span v-else-if="stepState(step.key).status === 'done'">✓</span>
              <span v-else-if="stepState(step.key).status === 'error'">✗</span>
              <span v-else>{{ idx + 1 }}</span>
            </span>
            <div class="step-text">
              <div class="step-label">{{ step.label }}</div>
              <div v-if="stepState(step.key).message" class="step-msg">
                {{ stepState(step.key).message }}
              </div>
            </div>
          </button>

          <!-- 文档列表 -->
          <div v-if="documents.length > 0" class="doc-section">
            <h4 class="doc-title">已导入材料</h4>
            <div v-for="doc in documents" :key="doc.id" class="doc-item">
              <span class="doc-icon">📄</span>
              <span class="doc-name">{{ doc.name }}</span>
            </div>
          </div>
        </aside>

        <!-- 右侧：内容区 -->
        <main class="content">
          <!-- 视图切换标签 -->
          <div v-if="activeView" class="view-tabs">
            <button
              v-for="tab in visibleTabs"
              :key="tab.key"
              class="view-tab"
              :class="{ active: activeView === tab.key }"
              @click="activeView = tab.key"
            >
              {{ tab.label }}
            </button>
          </div>

          <!-- 视图内容 -->
          <div class="view-content">
            <div v-if="!activeView" class="empty-hint">
              <p>按左侧流程依次执行，开始分析</p>
            </div>

            <GraphView
              v-if="activeView === 'graph'"
              :project-id="projectId"
              @select-entity="selectedEntity = $event"
            />
            <TimelineList
              v-if="activeView === 'timeline'"
              :project-id="projectId"
            />
            <AgentsView
              v-if="activeView === 'agents'"
              :project-id="projectId"
            />
            <SimulationView
              v-if="activeView === 'simulation'"
              :project-id="projectId"
              :run-id="runId"
              @run-created="onRunCreated"
            />
            <GraphView
              v-if="activeView === 'sim-graph' && runId"
              :project-id="projectId"
              :run-id="runId"
              @select-entity="selectedEntity = $event"
            />
            <ReportView
              v-if="activeView === 'report'"
              :project-id="projectId"
              :run-id="runId"
            />
          </div>
        </main>
      </div>

      <!-- 实体详情抽屉 -->
      <EntityDrawer
        :entity="selectedEntity"
        @close="selectedEntity = null"
      />
    </div>

    <!-- 加载中 -->
    <div v-else class="loading-full">
      <span class="spin-icon large">⟳</span>
      <p>加载项目...</p>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, computed, onMounted, reactive } from 'vue'
import { useRoute } from 'vue-router'
import AppLayout from '../components/Layout/AppLayout.vue'
import GraphView from './GraphView.vue'
import SimulationView from './SimulationView.vue'
import ReportView from './ReportView.vue'
import AgentsView from '../components/AgentsView.vue'
import EntityDrawer from '../components/EntityDrawer.vue'
import TimelineList from '../components/TimelineList.vue'
import { api, type ProjectDetail, type DocumentItem, type EntityItem } from '../services/api'

const route = useRoute()
const projectId = computed(() => route.params.id as string)

const project = ref<ProjectDetail | null>(null)
const documents = ref<DocumentItem[]>([])
const selectedEntity = ref<EntityItem | null>(null)
const activeView = ref<string | null>(null)
const runId = ref<string | null>(null)

type StepStatus = 'idle' | 'loading' | 'done' | 'error'
interface StepState {
  status: StepStatus
  message?: string
}

const stepStates = reactive<Record<string, StepState>>({
  import: { status: 'idle' },
  extract: { status: 'idle' },
  agents: { status: 'idle' },
  simulate: { status: 'idle' },
  branch: { status: 'idle' },
  report: { status: 'idle' },
})

function stepState(key: string): StepState {
  return stepStates[key] || { status: 'idle' }
}

const steps = [
  { key: 'import', label: '导入材料' },
  { key: 'extract', label: '抽取图谱' },
  { key: 'agents', label: '初始化角色' },
  { key: 'simulate', label: '运行模拟' },
  { key: 'branch', label: '干预分支出' },
  { key: 'report', label: '生成报告' },
] as const

type StepKey = (typeof steps)[number]['key']

function isStepDisabled(idx: number): boolean {
  const key = steps[idx].key
  if (stepStates[key].status === 'loading') return true
  if (idx === 0) return false
  const prevKey = steps[idx - 1].key
  return stepStates[prevKey].status !== 'done'
}

const scenarioLabel = computed(() => {
  return project.value?.scenario_type === 'case_reasoning' ? '案件推理' : '舆情推演'
})

const visibleTabs = computed(() => {
  const tabs: { key: string; label: string }[] = []
  if (stepState('extract').status === 'done') {
    tabs.push({ key: 'graph', label: '图谱' })
    tabs.push({ key: 'timeline', label: '时间线' })
  }
  if (stepState('agents').status === 'done') {
    tabs.push({ key: 'agents', label: '角色' })
    tabs.push({ key: 'simulation', label: '推演' })
  }
  if (stepState('simulate').status === 'done') {
    tabs.push({ key: 'sim-graph', label: '推演图谱' })
    tabs.push({ key: 'report', label: '报告' })
  }
  return tabs
})

function updateStep(key: StepKey, state: Partial<StepState>) {
  stepStates[key] = { ...stepStates[key], ...state }
}

// 步骤1：导入Demo材料
async function handleImport() {
  if (!project.value) return
  updateStep('import', { status: 'loading', message: '正在导入示例材料...' })
  try {
    const code = project.value.scenario_type === 'case_reasoning' ? 'case_demo_001' : 'social_demo_001'
    await api.importDemo(projectId.value, code)
    const docs = await api.listDocuments(projectId.value)
    documents.value = docs
    updateStep('import', { status: 'done', message: `已导入 ${docs.length} 份材料` })
  } catch (err) {
    updateStep('import', { status: 'error', message: String(err) })
  }
}

// 步骤2：抽取实体关系
async function handleExtract() {
  updateStep('extract', { status: 'loading', message: '正在抽取实体和关系...' })
  try {
    const result = await api.extract(projectId.value, 'rule')
    updateStep('extract', {
      status: 'done',
      message: `实体 ${result.entity_count} · 关系 ${result.relationship_count} · 事件 ${result.timeline_event_count}`,
    })
    activeView.value = 'graph'
  } catch (err) {
    updateStep('extract', { status: 'error', message: String(err) })
  }
}

// 步骤3：初始化Agent
async function handleInitAgents() {
  updateStep('agents', { status: 'loading', message: '正在初始化角色...' })
  try {
    const result = await api.initAgents(projectId.value)
    updateStep('agents', {
      status: 'done',
      message: `${result.agent_count} 个角色 · ${result.roles.join(', ')}`,
    })
    activeView.value = 'agents'
  } catch (err) {
    updateStep('agents', { status: 'error', message: String(err) })
  }
}

// 步骤4：运行模拟
function handleSimulate() {
  activeView.value = 'simulation'
  if (!runId.value) {
    updateStep('simulate', { status: 'loading', message: '请在右侧配置并启动推演...' })
  }
}

function onRunCreated(newRunId: string) {
  runId.value = newRunId
  updateStep('simulate', { status: 'done', message: '推演完成' })
}

// 步骤5：查看分支出
function handleViewBranches() {
  if (!runId.value) return
  activeView.value = 'simulation'
  updateStep('branch', { status: 'done', message: '查看模拟详情和分支出' })
}

// 步骤6：生成报告
function handleReport() {
  activeView.value = 'report'
  updateStep('report', { status: 'done', message: '查看或生成推演报告' })
}

const handlers: Record<StepKey, () => void> = {
  import: handleImport,
  extract: handleExtract,
  agents: handleInitAgents,
  simulate: handleSimulate,
  branch: handleViewBranches,
  report: handleReport,
}

onMounted(async () => {
  try {
    const [p, docs] = await Promise.all([
      api.getProject(projectId.value),
      api.listDocuments(projectId.value),
    ])
    project.value = p
    documents.value = docs
  } catch (err) {
    console.error('加载项目失败:', err)
  }
})
</script>

<style scoped>
.workbench {
  display: flex;
  flex-direction: column;
  min-height: calc(100vh - 48px);
}

.top-bar {
  padding: 12px 24px;
  border-bottom: 1px solid #e2e8f0;
  background: white;
}

.breadcrumb {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 14px;
}

.crumb {
  color: #64748b;
  text-decoration: none;
}
.crumb:hover {
  color: #2563eb;
}

.sep {
  color: #cbd5e1;
}

.current {
  font-weight: 600;
  color: #0f172a;
}

.scenario-tag {
  font-size: 11px;
  background: #f1f5f9;
  color: #64748b;
  padding: 2px 8px;
  border-radius: 4px;
  margin-left: 8px;
}

.main-area {
  display: flex;
  flex: 1;
}

/* 左侧 */
.sidebar {
  width: 260px;
  border-right: 1px solid #e2e8f0;
  background: white;
  padding: 20px 16px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.sidebar-title {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #94a3b8;
  margin: 0 0 4px 8px;
}

.step-btn {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 12px;
  border: 1px solid transparent;
  border-radius: 10px;
  background: transparent;
  cursor: pointer;
  text-align: left;
  font-size: 14px;
  transition: all 0.15s;
}

.step-btn:hover:not(.disabled) {
  background: #f1f5f9;
}

.step-btn.disabled {
  opacity: 0.4;
  cursor: not-allowed;
}

.step-btn.done {
  background: #f0fdf4;
  border-color: #bbf7d0;
}
.step-btn.loading {
  background: #eff6ff;
  border-color: #bfdbfe;
}
.step-btn.error {
  background: #fef2f2;
  border-color: #fecaca;
}

.step-icon {
  width: 28px;
  height: 28px;
  border-radius: 50%;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 13px;
  font-weight: 600;
  background: #f1f5f9;
  color: #94a3b8;
  flex-shrink: 0;
}

.done .step-icon {
  background: #22c55e;
  color: white;
}
.loading .step-icon {
  background: #2563eb;
  color: white;
}
.error .step-icon {
  background: #ef4444;
  color: white;
}

.spin-icon {
  display: inline-block;
  animation: spin 0.8s linear infinite;
}
.spin-icon.large {
  font-size: 32px;
}

@keyframes spin {
  to { transform: rotate(360deg); }
}

.step-text {
  flex: 1;
  min-width: 0;
}
.step-label {
  font-weight: 500;
  color: #0f172a;
}
.step-msg {
  font-size: 11px;
  color: #64748b;
  margin-top: 2px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 文档 */
.doc-section {
  margin-top: 16px;
  padding-top: 16px;
  border-top: 1px solid #e2e8f0;
}
.doc-title {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #94a3b8;
  margin: 0 0 8px 8px;
}
.doc-item {
  display: flex;
  align-items: center;
  gap: 6px;
  padding: 6px 8px;
  font-size: 12px;
  color: #64748b;
}
.doc-name {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 右侧内容 */
.content {
  flex: 1;
  display: flex;
  flex-direction: column;
  background: #f8fafc;
}

.view-tabs {
  display: flex;
  gap: 4px;
  padding: 10px 20px;
  background: white;
  border-bottom: 1px solid #e2e8f0;
}

.view-tab {
  padding: 6px 14px;
  border: none;
  border-radius: 6px;
  background: transparent;
  color: #64748b;
  font-size: 13px;
  cursor: pointer;
  transition: all 0.15s;
}
.view-tab:hover {
  background: #f1f5f9;
}
.view-tab.active {
  background: #eff6ff;
  color: #2563eb;
  font-weight: 500;
}

.view-content {
  flex: 1;
  padding: 20px;
  overflow-y: auto;
}

.empty-hint {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
  color: #94a3b8;
}

.loading-full {
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  min-height: 400px;
  color: #64748b;
  gap: 12px;
}
</style>
