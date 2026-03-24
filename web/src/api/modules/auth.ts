import client from "../client";

export type AuthTokenPair = {
  access_token: string;
  refresh_token: string;
  token_type: string;
};

export type UserProfile = {
  id: number;
  email: string;
  username: string;
  full_name?: string;
  role: string;
};

export async function login(email: string, password: string): Promise<AuthTokenPair> {
  const { data } = await client.post("/auth/login", { email, password });
  return data;
}

export async function register(email: string, password: string, username: string): Promise<AuthTokenPair> {
  const { data } = await client.post("/auth/register", {
    email,
    password,
    username
  });
  return data;
}

export async function refreshTokens(refreshToken: string): Promise<AuthTokenPair> {
  const { data } = await client.post("/auth/refresh", { refresh_token: refreshToken });
  return data;
}

export async function getMe(): Promise<UserProfile> {
  const { data } = await client.get("/auth/me");
  return data;
}
