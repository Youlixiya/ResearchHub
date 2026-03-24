import client from "../client";

export interface PaperTemplate {
  id: number;
  name: string;
  conference: string;
  description: string;
  is_builtin: boolean;
  files: { filename: string; content: string; is_main: boolean }[];
}

export interface PaperProject {
  id: number;
  name: string;
  description: string;
  template_id: number | null;
  template_name: string | null;
  file_count: number;
  is_owner?: boolean;
  created_at: string;
  updated_at: string;
}

export interface PaperFile {
  id: number;
  project_id: number;
  filename: string;
  content: string;
  is_main: boolean;
}

export interface CompileResult {
  success: boolean;
  log: string;
  pdf_url: string | null;
}

export async function listTemplates(): Promise<PaperTemplate[]> {
  const { data } = await client.get("/paper/templates");
  return data;
}

export async function uploadTemplate(form: FormData): Promise<PaperTemplate> {
  const { data } = await client.post("/paper/templates/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function listProjects(): Promise<PaperProject[]> {
  const { data } = await client.get("/paper/projects");
  return data;
}

export async function createProject(
  name: string,
  description: string,
  templateId: number | null
): Promise<PaperProject> {
  const { data } = await client.post("/paper/projects", {
    name,
    description,
    template_id: templateId,
  });
  return data;
}

export async function deleteProject(projectId: number): Promise<void> {
  await client.delete(`/paper/projects/${projectId}`);
}

export async function listProjectFiles(projectId: number): Promise<PaperFile[]> {
  const { data } = await client.get(`/paper/projects/${projectId}/files`);
  return data;
}

export async function getFile(projectId: number, fileId: number): Promise<PaperFile> {
  const { data } = await client.get(`/paper/projects/${projectId}/files/${fileId}`);
  return data;
}

export async function updateFile(
  projectId: number,
  fileId: number,
  payload: { content?: string; filename?: string; is_main?: boolean }
): Promise<PaperFile> {
  const { data } = await client.put(
    `/paper/projects/${projectId}/files/${fileId}`,
    payload
  );
  return data;
}

export async function createFile(
  projectId: number,
  filename: string,
  content: string = "",
  isMain: boolean = false
): Promise<PaperFile> {
  const { data } = await client.post(`/paper/projects/${projectId}/files`, {
    filename,
    content,
    is_main: isMain,
  });
  return data;
}

export async function deleteFile(projectId: number, fileId: number): Promise<void> {
  await client.delete(`/paper/projects/${projectId}/files/${fileId}`);
}

export async function compileProject(projectId: number): Promise<CompileResult> {
  const { data } = await client.post(`/paper/projects/${projectId}/compile`, null, {
    timeout: 180_000,
  });
  return data;
}

export function getPdfUrl(projectId: number): string {
  return `/api/v1/paper/projects/${projectId}/pdf`;
}

export async function uploadProjectZip(
  name: string,
  description: string,
  file: File
): Promise<PaperProject> {
  const form = new FormData();
  form.append("name", name);
  form.append("description", description);
  form.append("file", file);
  const { data } = await client.post("/paper/projects/upload", form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}

export async function uploadFilesToProject(
  projectId: number,
  files: File[]
): Promise<PaperFile[]> {
  const form = new FormData();
  files.forEach((f) => form.append("files", f));
  const { data } = await client.post(`/paper/projects/${projectId}/upload`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
  return data;
}
