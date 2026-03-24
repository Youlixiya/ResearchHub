/**
 * 设置 VITE_API_BASE（如 http://127.0.0.1:8000）时，流式 fetch 直连后端，绕过 Vite 代理，
 * 可避免部分环境下 SSE 被缓冲或长时间 pending。需后端 CORS 允许当前页面来源。
 */
export function apiBaseUrl(): string {
  const v = import.meta.env.VITE_API_BASE;
  if (typeof v === "string" && v.trim()) return v.replace(/\/$/, "");
  return "";
}

export function apiAbsoluteUrl(path: string): string {
  const base = apiBaseUrl();
  const p = path.startsWith("/") ? path : `/${path}`;
  return base ? `${base}${p}` : p;
}
