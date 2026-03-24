import client from "../client";

// ── Types ────────────────────────────────────────────────────

export interface Collaborator {
  id: number;
  project_id: number;
  user_id: number;
  email: string;
  full_name: string;
  role: "owner" | "editor" | "viewer";
  status: "pending" | "accepted";
  invited_by: number | null;
  created_at: string;
  updated_at: string;
}

export interface Invitation {
  id: number;
  project_id: number;
  project_name: string;
  role: string;
  inviter_name: string;
  inviter_email: string;
  created_at: string;
}

// ── Collaborator API ─────────────────────────────────────────

export async function listCollaborators(
  projectId: number
): Promise<Collaborator[]> {
  const { data } = await client.get(
    `/paper/projects/${projectId}/collaborators`
  );
  return data;
}

export async function inviteCollaborator(
  projectId: number,
  email: string,
  role: "editor" | "viewer" = "editor"
): Promise<Collaborator> {
  const { data } = await client.post(
    `/paper/projects/${projectId}/collaborators`,
    { email, role }
  );
  return data;
}

export async function updateCollaboratorRole(
  projectId: number,
  collaboratorId: number,
  role: "editor" | "viewer"
): Promise<Collaborator> {
  const { data } = await client.put(
    `/paper/projects/${projectId}/collaborators/${collaboratorId}`,
    { role }
  );
  return data;
}

export async function removeCollaborator(
  projectId: number,
  collaboratorId: number
): Promise<void> {
  await client.delete(
    `/paper/projects/${projectId}/collaborators/${collaboratorId}`
  );
}

export async function acceptInvitation(
  projectId: number,
  collaboratorId: number
): Promise<void> {
  await client.post(
    `/paper/projects/${projectId}/collaborators/${collaboratorId}/accept`
  );
}

// ── Invitations API ──────────────────────────────────────────

export async function listMyInvitations(): Promise<Invitation[]> {
  const { data } = await client.get("/paper/invitations");
  return data;
}
