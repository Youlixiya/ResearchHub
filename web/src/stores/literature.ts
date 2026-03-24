import { defineStore } from "pinia";
import {
  deleteLiterature,
  deleteProject,
  type LiteratureItem,
  type LiteratureProject,
  createProject,
  listLiterature,
  listProjects
} from "../api/modules/literature";

export const useLiteratureStore = defineStore("literature", {
  state: () => ({
    items: [] as LiteratureItem[],
    projects: [] as LiteratureProject[],
    selectedProjectId: null as number | null,
    loading: false,
    projectLoading: false
  }),
  actions: {
    async fetchProjects() {
      this.projectLoading = true;
      try {
        this.projects = await listProjects();
      } finally {
        this.projectLoading = false;
      }
    },
    async createProjectAndSelect(name: string, description = "") {
      const project = await createProject(name, description);
      this.projects = [project, ...this.projects];
      this.selectedProjectId = project.id;
      return project;
    },
    async deleteProjectById(projectId: number) {
      await deleteProject(projectId);
      this.projects = this.projects.filter((project) => project.id !== projectId);
      if (this.selectedProjectId === projectId) {
        this.selectedProjectId = null;
        this.items = [];
      }
    },
    async deleteLiteratureById(literatureId: number) {
      const target = this.items.find((item) => item.id === literatureId) || null;
      await deleteLiterature(literatureId);
      this.items = this.items.filter((item) => item.id !== literatureId);
      if (target) {
        this.projects = this.projects.map((project) => {
          if (project.id !== target.project_id) {
            return project;
          }
          return {
            ...project,
            document_count: Math.max(0, (project.document_count || 0) - 1)
          };
        });
      }
    },
    async fetchItems() {
      if (this.selectedProjectId === null) {
        this.items = [];
        return;
      }
      this.loading = true;
      try {
        this.items = await listLiterature(this.selectedProjectId);
      } finally {
        this.loading = false;
      }
    }
  }
});
