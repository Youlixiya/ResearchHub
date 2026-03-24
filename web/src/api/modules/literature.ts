import client from "../client";

export interface LiteratureProject {
  id: number;
  name: string;
  description: string;
  document_count: number;
}

export interface LiteratureItem {
  id: number;
  project_id: number;
  title: string;
  authors: string;
  abstract: string;
  source: string;
  source_id: string;
  pdf_url: string;
  /** 后端 minio URI；列表缩略图请用 `/literature/:id/thumbnail` */
  thumbnail_url?: string;
  tags: string;
}

export interface ImportProgress {
  progress_id: string;
  percent: number;
  step: string;
  message: string;
  done: boolean;
  error: string;
}

export async function listProjects() {
  const { data } = await client.get<LiteratureProject[]>("/literature/projects");
  return data;
}

export async function createProject(name: string, description = "") {
  const { data } = await client.post<LiteratureProject>("/literature/projects", { name, description });
  return data;
}

export async function deleteProject(projectId: number) {
  const { data } = await client.delete<{ status: string }>(`/literature/projects/${projectId}`);
  return data;
}

export async function deleteLiterature(literatureId: number) {
  const { data } = await client.delete<{ status: string }>(`/literature/${literatureId}`);
  return data;
}

export type LiteratureCreatePayload = {
  project_id: number;
  title: string;
  authors: string;
  abstract?: string;
  source?: string;
  source_id?: string;
  pdf_url?: string;
  tags?: string;
};

export async function createLiterature(payload: LiteratureCreatePayload) {
  const { data } = await client.post<LiteratureItem>("/literature/", {
    abstract: "",
    source: "manual",
    source_id: "",
    pdf_url: "",
    tags: "",
    ...payload,
  });
  return data;
}

export async function uploadLiteraturePdf(literatureId: number, file: File) {
  const form = new FormData();
  form.append("file", file);
  const { data } = await client.post<LiteratureItem>(
    `/literature/${literatureId}/pdf-upload`,
    form,
    {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 300000,
    }
  );
  return data;
}

export async function importLiteratureFromPdf(projectId: number, file: File) {
  const form = new FormData();
  form.append("file", file);
  const { data } = await client.post<LiteratureItem>(
    `/literature/projects/${projectId}/import-from-pdf`,
    form,
    {
      headers: { "Content-Type": "multipart/form-data" },
      timeout: 300000,
    }
  );
  return data;
}

export async function listLiterature(projectId: number) {
  const { data } = await client.get<LiteratureItem[]>("/literature/", {
    params: { project_id: projectId }
  });
  return data;
}

export async function importArxiv(arxivIdOrUrl: string, projectId: number, progressId?: string) {
  const { data } = await client.post<LiteratureItem>("/literature/import/arxiv", {
    arxiv_id_or_url: arxivIdOrUrl,
    project_id: projectId,
    progress_id: progressId
  }, {
    // arXiv 导入会执行“下载 PDF + 上传对象存储”，耗时明显高于普通接口
    timeout: 180000
  });
  return data;
}

export async function getImportProgress(progressId: string) {
  const { data } = await client.get<ImportProgress>(`/literature/import/progress/${encodeURIComponent(progressId)}`);
  return data;
}
