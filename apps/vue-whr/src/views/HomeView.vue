<template>
  <AppLayout>
    <div class="home">
      <!-- 主内容 -->
      <main class="hero-section">
        <h1 class="title">复杂事件，<span class="accent">可推演</span></h1>
        <p class="subtitle">
          导入材料，自动构建世界图谱，运行多角色模拟，输出因果链和分支出未来。
        </p>

        <div class="card-grid">
          <button
            v-for="s in scenarios"
            :key="s.key"
            class="scenario-card"
            :class="[s.borderClass]"
            :disabled="!!loadingScenario"
            @click="handleStart(s)"
          >
            <div class="card-header">
              <span class="badge">{{ s.subtitle }}</span>
            </div>
            <h2>{{ s.title }}</h2>
            <p class="card-desc">{{ s.description }}</p>
            <div class="card-action">
              <span v-if="loadingScenario === s.key" class="spinner"></span>
              <span v-else class="arrow">→</span>
              <span>{{ loadingScenario === s.key ? '创建中...' : '开始体验' }}</span>
            </div>
          </button>
        </div>
      </main>

      <footer class="footer">Silicon Sandbox v0.1 · 智能沙盘模拟平台</footer>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import AppLayout from '../components/Layout/AppLayout.vue'
import { api } from '../services/api'

const router = useRouter()
const loadingScenario = ref<string | null>(null)

const scenarios = [
  {
    key: 'case_reasoning',
    title: '案件推理沙盘',
    subtitle: 'Demo A',
    description: '导入案件材料，自动构建关系图谱，模拟调查过程，输出最可能事件链和关键证据冲突点。',
    demo_code: 'case_demo_001',
    borderClass: 'border-indigo',
  },
  {
    key: 'social_opinion',
    title: '社会舆情推演',
    subtitle: 'Demo B',
    description: '导入新闻或政策材料，模拟信息传播和立场变化，输出舆情走向和干预建议。',
    demo_code: 'social_demo_001',
    borderClass: 'border-emerald',
  },
]

async function handleStart(s: (typeof scenarios)[number]) {
  loadingScenario.value = s.key
  try {
    const project = await api.createProject({
      name: s.title,
      scenario_type: s.key,
      description: s.description,
      demo_dataset_code: s.demo_code,
    })
    router.push(`/project/${project.id}`)
  } catch (err) {
    console.error('创建项目失败:', err)
    alert('创建项目失败，请确认后端服务已启动。')
  } finally {
    loadingScenario.value = null
  }
}
</script>

<style scoped>
.home {
  display: flex;
  flex-direction: column;
  min-height: calc(100vh - 48px);
  justify-content: center;
}

.hero-section {
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  padding: 48px 24px;
}

.title {
  font-size: 40px;
  font-weight: 800;
  color: #0f172a;
  margin: 0 0 12px 0;
  text-align: center;
}

.accent {
  color: #2563eb;
}

.subtitle {
  font-size: 17px;
  color: #64748b;
  margin: 0 0 40px 0;
  text-align: center;
  max-width: 480px;
}

.card-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
  width: 100%;
  max-width: 640px;
}

.scenario-card {
  text-align: left;
  background: white;
  border: 2px solid #e2e8f0;
  border-radius: 16px;
  padding: 28px;
  cursor: pointer;
  transition: all 0.2s;
}

.scenario-card:hover:not(:disabled) {
  transform: translateY(-2px);
  box-shadow: 0 8px 24px rgba(15, 23, 42, 0.1);
}

.scenario-card:disabled {
  opacity: 0.6;
  cursor: not-allowed;
}

.border-indigo {
  border-color: #c7d2fe;
}
.border-indigo:hover:not(:disabled) {
  border-color: #818cf8;
}

.border-emerald {
  border-color: #a7f3d0;
}
.border-emerald:hover:not(:disabled) {
  border-color: #34d399;
}

.card-header {
  margin-bottom: 12px;
}

.badge {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #64748b;
  background: #f1f5f9;
  padding: 4px 10px;
  border-radius: 6px;
}

.scenario-card h2 {
  margin: 0 0 10px 0;
  font-size: 20px;
  color: #0f172a;
}

.card-desc {
  font-size: 14px;
  color: #64748b;
  line-height: 1.7;
  margin: 0 0 16px 0;
}

.card-action {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 14px;
  color: #2563eb;
  font-weight: 500;
}

.arrow {
  display: inline-block;
  transition: transform 0.2s;
}
.scenario-card:hover:not(:disabled) .arrow {
  transform: translateX(4px);
}

.spinner {
  width: 16px;
  height: 16px;
  border: 2px solid #e2e8f0;
  border-top-color: #2563eb;
  border-radius: 50%;
  animation: spin 0.6s linear infinite;
}

@keyframes spin {
  to {
    transform: rotate(360deg);
  }
}

.footer {
  text-align: center;
  padding: 16px;
  font-size: 12px;
  color: #94a3b8;
  border-top: 1px solid #e2e8f0;
}
</style>
