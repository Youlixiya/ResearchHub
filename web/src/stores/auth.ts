import { defineStore } from "pinia";
import {
  getMe,
  login as loginApi,
  register as registerApi,
  refreshTokens,
  type UserProfile,
} from "../api/modules/auth";

export const useAuthStore = defineStore("auth", {
  state: () => ({
    accessToken: localStorage.getItem("access_token") || "",
    refreshToken: localStorage.getItem("refresh_token") || "",
    user: null as UserProfile | null,
    initialized: false,
  }),
  getters: {
    isAuthenticated: (state) => Boolean(state.accessToken),
  },
  actions: {
    setTokens(accessToken: string, refreshToken: string) {
      this.accessToken = accessToken;
      this.refreshToken = refreshToken;
      localStorage.setItem("access_token", accessToken);
      localStorage.setItem("refresh_token", refreshToken);
    },
    clearAuth() {
      this.accessToken = "";
      this.refreshToken = "";
      this.user = null;
      localStorage.removeItem("access_token");
      localStorage.removeItem("refresh_token");
    },
    async initialize() {
      if (!this.accessToken) {
        this.initialized = true;
        return;
      }
      try {
        this.user = await getMe();
      } catch {
        if (this.refreshToken) {
          try {
            const tokens = await refreshTokens(this.refreshToken);
            this.setTokens(tokens.access_token, tokens.refresh_token);
            this.user = await getMe();
          } catch {
            this.clearAuth();
          }
        } else {
          this.clearAuth();
        }
      } finally {
        this.initialized = true;
      }
    },
    async login(email: string, password: string) {
      const tokenPair = await loginApi(email, password);
      this.setTokens(tokenPair.access_token, tokenPair.refresh_token);
      this.user = await getMe();
    },
    async register(email: string, password: string, username: string) {
      const tokenPair = await registerApi(email, password, username);
      this.setTokens(tokenPair.access_token, tokenPair.refresh_token);
      this.user = await getMe();
    },
    logout() {
      this.clearAuth();
    },
  },
});
