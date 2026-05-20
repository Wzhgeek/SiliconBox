import { ref, computed } from 'vue'
import { defineStore } from 'pinia'
import { api, type Project, type ProjectDetail } from '../services/api'

export const useProjectStore = defineStore('project', () => {
  const projects = ref<Project[]>([])
  const currentProject = ref<ProjectDetail | null>(null)
  const loading = ref(false)
  const error = ref<string | null>(null)

  const projectCount = computed(() => projects.value.length)

  async function fetchProjects() {
    loading.value = true
    error.value = null
    try {
      projects.value = await api.listProjects()
    } catch (e) {
      error.value = (e as Error).message
    } finally {
      loading.value = false
    }
  }

  async function fetchProject(id: string) {
    loading.value = true
    error.value = null
    try {
      currentProject.value = await api.getProject(id)
    } catch (e) {
      error.value = (e as Error).message
    } finally {
      loading.value = false
    }
  }

  async function createProject(data: {
    name: string
    scenario_type: string
    description?: string
    demo_dataset_code?: string
  }) {
    error.value = null
    try {
      const project = await api.createProject(data)
      projects.value.unshift(project)
      return project
    } catch (e) {
      error.value = (e as Error).message
      throw e
    }
  }

  return {
    projects,
    currentProject,
    loading,
    error,
    projectCount,
    fetchProjects,
    fetchProject,
    createProject,
  }
})
