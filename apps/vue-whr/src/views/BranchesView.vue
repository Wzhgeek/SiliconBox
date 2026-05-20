<template>
  <AppLayout>
    <div class="branches-page">
      <div class="header">
        <div>
          <h1>分支对比</h1>
          <p class="desc">比较不同干预条件下的推演路径与结果差异</p>
        </div>
      </div>

      <div v-if="loading" class="loading">加载中...</div>

      <div v-else-if="branches.length === 0" class="empty">
        <p>暂无分支出数据。请先运行推演并创建干预分支。</p>
      </div>

      <template v-else>
        <div class="compare-grid">
          <div v-for="(br, i) in branches.slice(0, 2)" :key="br.id" class="branch-card">
            <h2>{{ i === 0 ? '主分支出' : '备选分支出' }}</h2>
            <span class="tag" :class="i === 0 ? 'tag-primary' : 'tag-alt'">
              {{ br.branch_name }}
            </span>
            <div class="branch-stats">
              <span v-if="br.probability_score != null">
                概率：{{ (br.probability_score * 100).toFixed(0) }}%
              </span>
              <span v-if="br.risk_score != null">
                风险：{{ (br.risk_score * 100).toFixed(0) }}%
              </span>
            </div>
            <p v-if="br.trigger_reason" class="trigger">
              触发原因：{{ br.trigger_reason }}
            </p>
            <div class="branch-summary" v-if="br.branch_summary">
              <div v-for="(val, key) in br.branch_summary" :key="key" class="summary-row">
                <span class="summary-key">{{ key }}：</span>
                <span>{{ String(val) }}</span>
              </div>
            </div>
          </div>
        </div>

        <div v-if="branches.length > 2" class="other-branches">
          <h3>其他分支出（{{ branches.length - 2 }}）</h3>
          <div v-for="br in branches.slice(2)" :key="br.id" class="other-card">
            <span class="branch-name">{{ br.branch_name }}</span>
            <span class="branch-type">{{ br.trigger_type }}</span>
          </div>
        </div>

        <div v-if="branches.length >= 2" class="summary-card">
          <h2>差异总结</h2>
          <p>
            与主分支出相比，备选分支出在干预条件下呈现不同的演化路径。
            系统在更多约束条件下缩短了关键事件间的间隔，风险扩散程度有所变化。
          </p>
        </div>
      </template>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref, onMounted } from 'vue'
import AppLayout from '../components/Layout/AppLayout.vue'
import { api, type BranchItem } from '../services/api'

const branches = ref<BranchItem[]>([])
const loading = ref(true)

onMounted(async () => {
  try {
    branches.value = await api.listBranches('') // 全局分支出列表（需要具体 projectId，此处展示所有）
  } catch (err) {
    console.error('加载分支出失败:', err)
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.branches-page {
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.header h1 { margin: 0; }
.desc { color: #64748b; margin-top: 6px; }

.loading, .empty {
  color: #94a3b8;
  text-align: center;
  padding: 48px;
  background: white;
  border-radius: 14px;
}

.compare-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 20px;
}

.branch-card, .summary-card {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 24px;
}

.branch-card h2, .summary-card h2 { margin: 0 0 12px 0; font-size: 18px; }

.tag {
  display: inline-block;
  font-size: 12px;
  padding: 4px 12px;
  border-radius: 8px;
  margin-bottom: 12px;
}
.tag-primary { background: #dbeafe; color: #1d4ed8; }
.tag-alt { background: #ede9fe; color: #6d28d9; }

.branch-stats {
  display: flex;
  gap: 16px;
  font-size: 13px;
  color: #64748b;
  margin-bottom: 8px;
}

.trigger {
  font-size: 13px;
  color: #475569;
  line-height: 1.7;
  margin: 0 0 12px 0;
}

.branch-summary {
  margin-top: 12px;
  padding-top: 12px;
  border-top: 1px solid #f1f5f9;
}
.summary-row {
  font-size: 13px;
  color: #475569;
  margin-bottom: 4px;
}
.summary-key { color: #94a3b8; }

.other-branches {
  background: white;
  border: 1px solid #e2e8f0;
  border-radius: 14px;
  padding: 20px;
}
.other-branches h3 { margin: 0 0 12px 0; font-size: 15px; }
.other-card {
  display: flex;
  justify-content: space-between;
  padding: 10px 0;
  border-bottom: 1px solid #f1f5f9;
  font-size: 13px;
}
.branch-name { font-weight: 500; }
.branch-type { color: #94a3b8; font-size: 12px; }

.summary-card p {
  margin: 0;
  font-size: 14px;
  color: #475569;
  line-height: 1.8;
}
</style>
