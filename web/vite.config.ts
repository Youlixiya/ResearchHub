import { defineConfig, type Plugin } from "vite";
import vue from "@vitejs/plugin-vue";
import http from "node:http";

const apiProxyTarget =
  process.env.VITE_API_PROXY_TARGET || "http://localhost:8000";

const HOP_BY_HOP = new Set([
  "connection",
  "keep-alive",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailers",
  "transfer-encoding",
  "upgrade",
]);

function proxyRequestHeaders(
  req: http.IncomingMessage,
  targetHost: string
): http.OutgoingHttpHeaders {
  const headers: Record<string, string | string[] | undefined> = {};
  for (const [k, v] of Object.entries(req.headers)) {
    if (v === undefined || HOP_BY_HOP.has(k.toLowerCase())) continue;
    headers[k] = v;
  }
  headers.host = targetHost;
  return headers;
}

function sseProxy(): Plugin {
  const target = new URL(apiProxyTarget);
  console.log(`[SSE-Proxy] Plugin loaded. Target: ${apiProxyTarget}`);
  return {
    name: "sse-streaming-proxy",
    enforce: "pre",
    configureServer(server) {
      console.log("[SSE-Proxy] configureServer called, adding middleware");
      server.middlewares.use((req, res, next) => {
        const url = req.url || "";
        if (!url.startsWith("/api/v1/assistant/chat/stream") && !url.includes("/agent/chat/stream")) {
          return next();
        }

        const ts = () => new Date().toISOString();
        console.log(`[SSE-Proxy] ${ts()} Intercepted: ${req.method} ${url}`);

        const proxyReq = http.request(
          {
            hostname: target.hostname,
            port: target.port || 80,
            path: url,
            method: req.method,
            headers: proxyRequestHeaders(req, target.host),
          },
          (proxyRes) => {
            console.log(
              `[SSE-Proxy] ${ts()} Got backend response: ${proxyRes.statusCode} content-type=${proxyRes.headers["content-type"]}`
            );

            const headers: Record<string, string | string[]> = {};
            for (const [k, v] of Object.entries(proxyRes.headers)) {
              if (v != null) headers[k] = v;
            }
            headers["cache-control"] = "no-cache, no-transform";
            headers["x-accel-buffering"] = "no";
            headers["x-sse-via"] = "vite-sse-proxy";
            delete headers["content-length"];

            res.writeHead(proxyRes.statusCode || 200, headers);
            res.flushHeaders();

            const sock = res.socket;
            if (sock && typeof sock.setNoDelay === "function") {
              sock.setNoDelay(true);
            }

            let chunkCount = 0;
            proxyRes.on("data", (chunk: Buffer) => {
              chunkCount++;
              const preview = chunk.toString("utf-8").slice(0, 80);
              if (chunkCount <= 10 || chunkCount % 20 === 0) {
                console.log(
                  `[SSE-Proxy] ${ts()} chunk#${chunkCount} (${chunk.length}B): ${preview}...`
                );
              }
              res.write(chunk);
              if (typeof (res as any).flush === "function") {
                (res as any).flush();
              }
            });
            proxyRes.on("end", () => {
              console.log(
                `[SSE-Proxy] ${ts()} Stream ended after ${chunkCount} chunks`
              );
              res.end();
            });
            proxyRes.on("error", (err) => {
              console.error(`[SSE-Proxy] ${ts()} proxyRes error:`, err);
              res.end();
            });
          }
        );

        proxyReq.on("error", (err) => {
          console.error(`[SSE-Proxy] ${ts()} proxyReq error:`, err);
          if (!res.headersSent) res.writeHead(502);
          res.end();
        });

        req.pipe(proxyReq);
      });
    },
  };
}

export default defineConfig({
  plugins: [sseProxy(), vue()],
  server: {
    host: "0.0.0.0",
    port: 5173,
    proxy: {
      "/api/v1/code-dev/terminal": {
        target: apiProxyTarget,
        ws: true,
        changeOrigin: true,
      },
      "/api/v1/paper": {
        target: apiProxyTarget,
        ws: true,
        changeOrigin: true,
      },
      "/api": {
        target: apiProxyTarget,
        changeOrigin: false,
      },
    },
  },
});
