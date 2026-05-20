<template>
  <AppLayout>
    <div class="import-page">
      <div class="header">
        <div>
          <h1>材料导入</h1>
          <p class="desc">上传案件材料、新闻文本、政策文件或剧情设定，启动结构化解析流程</p>
        </div>
      </div>

      <div class="upload-box">
        <div class="upload-icon">↑</div>
        <h3>拖拽文件到这里，或点击上传</h3>
        <p>支持 TXT / PDF / Markdown / JSON</p>
        <input
          ref="fileInput"
          type="file"
          accept=".txt,.md,.json,.pdf"
          style="display:none"
          @change="handleFileUpload"
        />
        <button class="upload-btn" @click="triggerUpload" :disabled="uploading">
          {{ uploading ? '上传中...' : '选择文件' }}
        </button>
        <p v-if="uploadMsg" class="upload-msg" :class="{ error: uploadError }">
          {{ uploadMsg }}
        </p>
      </div>

      <div class="sample-section">
        <h2>示例数据</h2>
        <div class="sample-grid">
          <div class="sample-card">
            <h3>案件推理样例</h3>
            <p>一份经典案件材料，适合演示人物、事件、证据抽取。</p>
            <button @click="importDemo('case_reasoning')" :disabled="demoLoading === 'case'">
              {{ demoLoading === 'case' ? '导入中...' : '一键导入' }}
            </button>
          </div>
          <div class="sample-card">
            <h3>舆情传播样例</h3>
            <p>一份社会热点事件材料，适合演示舆情传播与立场变化。</p>
            <button @click="importDemo('social_opinion')" :disabled="demoLoading === 'social'">
              {{ demoLoading === 'social' ? '导入中...' : '一键导入' }}
            </button>
          </div>
        </div>
      </div>
    </div>
  </AppLayout>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import AppLayout from '../components/Layout/AppLayout.vue'
import { api } from '../services/api'

const router = useRouter()
const fileInput = ref<HTMLInputElement | null>(null)
const uploading = ref(false)
const uploadMsg = ref('')
const uploadError = ref(false)
const demoLoading = ref<string | null>(null)

function triggerUpload() {
  fileInput.value?.click()
}

async function handleFileUpload(e: Event) {
  const input = e.target as HTMLInputElement
  const file = input.files?.[0]
  if (!file) return

  uploading.value = true
  uploadError.value = false
  uploadMsg.value = ''

  try {
    // 先创建项目
    const project = await api.createProject({
      name: file.name,
      scenario_type: 'case_reasoning',
      description: `从文件 "${file.name}" 导入`,
      demo_dataset_code: undefined,
    })

    // 上传文件使用 FormData（需要特殊处理，因为 api 层用的是 axios）
    const formData = new FormData()
    formData.append('file', file)
    formData.append('source_type', 'upload')

    const axios = (await import('axios')).default
    await axios.post(`/api/v1/projects/${project.id}/documents`, formData, {
      headers: { 'Content-Type': 'multipart/form-data' },
    })

    uploadMsg.value = `文件 "${file.name}" 上传成功！`
    setTimeout(() => router.push(`/project/${project.id}`), 1000)
  } catch (err) {
    uploadError.value = true
    uploadMsg.value = '上传失败: ' + String(err)
  } finally {
    uploading.value = false
    if (input) input.value = ''
  }
}

async function importDemo(type: string) {
  const code = type === 'case_reasoning' ? 'case_demo_001' : 'social_demo_001'
  demoLoading.value = type === 'case_reasoning' ? 'case' : 'social'
  try {
    const project = await api.createProject({
      name: type === 'case_reasoning' ? '案件推理沙盘' : '社会舆情推演',
      scenario_type: type,
      description: '',
      demo_dataset_code: code,
    })
    await api.importDemo(project.id, code)
    router.push(`/project/${project.id}`)
  } catch (err) {
    alert('导入失败: ' + String(err))
  } finally {
    demoLoading.value = null
  }
}
</script>

<style scoped>
.import-page {
  display: flex;
  flex-direction: column;
  gap: 24px;
}

.header h1 { margin: 0; }
.desc { color: #64748b; margin-top: 6px; }

.upload-box {
  background: white;
  border: 2px dashed #cbd5e1;
  border-radius: 16px;
  padding: 40px;
  text-align: center;
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
  transition: border-color 0.2s;
}
.upload-box:hover { border-color: #2563eb; }

.upload-icon {
  width: 56px;
  height: 56px;
  margin: 0 auto 16px;
  border-radius: 50%;
  background: #eff6ff;
  color: #2563eb;
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
}
.upload-box h3 { margin: 0 0 8px 0; }
.upload-box p { color: #64748b; margin-bottom: 16px; }

.upload-btn {
  background: #2563eb;
  color: white;
  border: none;
  padding: 10px 18px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 14px;
}
.upload-btn:hover:not(:disabled) { background: #1d4ed8; }
.upload-btn:disabled { opacity: 0.5; cursor: not-allowed; }

.upload-msg {
  margin-top: 12px;
  font-size: 13px;
  color: #22c55e;
}
.upload-msg.error { color: #ef4444; }

.sample-section h2 { margin-bottom: 16px; }

.sample-grid {
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 20px;
}

.sample-card {
  background: white;
  border-radius: 14px;
  padding: 20px;
  box-shadow: 0 4px 16px rgba(15, 23, 42, 0.06);
}
.sample-card h3 { margin: 0 0 8px 0; }
.sample-card p { color: #475569; line-height: 1.7; font-size: 14px; margin-bottom: 12px; }
.sample-card button {
  background: #e2e8f0;
  border: none;
  padding: 8px 14px;
  border-radius: 8px;
  cursor: pointer;
  font-size: 13px;
}
.sample-card button:hover:not(:disabled) { background: #cbd5e1; }
.sample-card button:disabled { opacity: 0.5; cursor: not-allowed; }
</style>
