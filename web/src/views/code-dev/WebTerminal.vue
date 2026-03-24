<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref, watch, nextTick } from "vue";
import { Terminal } from "@xterm/xterm";
import { FitAddon } from "@xterm/addon-fit";
import { WebLinksAddon } from "@xterm/addon-web-links";
import "@xterm/xterm/css/xterm.css";
import { Unplug, Wifi } from "lucide-vue-next";

export interface ManualSSH {
  host: string;
  port: number;
  password: string;
}

const props = defineProps<{
  authToken: string;
  instanceUuid?: string;
  manualSsh?: ManualSSH;
}>();

const emit = defineEmits<{
  connected: [];
  disconnected: [];
  error: [msg: string];
}>();

const termRef = ref<HTMLDivElement | null>(null);
const connected = ref(false);
const connecting = ref(false);

let term: Terminal | null = null;
let fitAddon: FitAddon | null = null;
let ws: WebSocket | null = null;
let resizeObserver: ResizeObserver | null = null;

function initTerminal() {
  if (term) return;
  term = new Terminal({
    cursorBlink: true,
    fontSize: 13,
    rows: 18,
    fontFamily: '"JetBrains Mono", "Fira Code", "Cascadia Code", monospace',
    theme: {
      background: "#1E293B",
      foreground: "#E2E8F0",
      cursor: "#60A5FA",
      selectionBackground: "rgba(96, 165, 250, 0.3)",
      black: "#1E293B",
      red: "#F87171",
      green: "#34D399",
      yellow: "#FBBF24",
      blue: "#60A5FA",
      magenta: "#C084FC",
      cyan: "#22D3EE",
      white: "#E2E8F0",
    },
    allowProposedApi: true,
  });

  fitAddon = new FitAddon();
  term.loadAddon(fitAddon);
  term.loadAddon(new WebLinksAddon());

  if (termRef.value) {
    term.open(termRef.value);
    fitAddon.fit();
  }

  resizeObserver = new ResizeObserver(() => {
    fitAddon?.fit();
    if (ws && ws.readyState === WebSocket.OPEN && term) {
      ws.send(JSON.stringify({ type: "resize", cols: term.cols, rows: term.rows }));
    }
  });
  if (termRef.value) {
    resizeObserver.observe(termRef.value);
  }
}

function buildWsUrl(): string {
  const protocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const host = window.location.host;

  if (props.manualSsh) {
    const p = new URLSearchParams({
      token: props.authToken,
      host: props.manualSsh.host,
      port: String(props.manualSsh.port),
      password: props.manualSsh.password,
    });
    return `${protocol}//${host}/api/v1/code-dev/terminal/manual?${p.toString()}`;
  }

  return `${protocol}//${host}/api/v1/code-dev/terminal/${props.instanceUuid}?token=${encodeURIComponent(props.authToken)}`;
}

function connect() {
  if (!term || !props.authToken) return;
  if (!props.instanceUuid && !props.manualSsh) return;
  if (ws && ws.readyState === WebSocket.OPEN) return;

  connecting.value = true;
  term.clear();

  const label = props.manualSsh
    ? `${props.manualSsh.host}:${props.manualSsh.port}`
    : props.instanceUuid;
  term.writeln(`\x1b[90mConnecting to ${label}...\x1b[0m`);

  ws = new WebSocket(buildWsUrl());

  ws.onopen = () => {
    connecting.value = false;
    connected.value = true;
    emit("connected");
    if (term && fitAddon) {
      fitAddon.fit();
      ws!.send(JSON.stringify({ type: "resize", cols: term.cols, rows: term.rows }));
    }
  };

  ws.onmessage = (event) => {
    term?.write(event.data);
  };

  ws.onerror = () => {
    connecting.value = false;
    connected.value = false;
    term?.writeln("\r\n\x1b[31mWebSocket connection error\x1b[0m");
    emit("error", "WebSocket connection error");
  };

  ws.onclose = (event) => {
    connecting.value = false;
    connected.value = false;
    if (event.code !== 1000) {
      term?.writeln(`\r\n\x1b[33mConnection closed (code: ${event.code})\x1b[0m`);
    }
    emit("disconnected");
  };

  term.onData((data) => {
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(data);
    }
  });
}

function disconnect() {
  if (ws) {
    ws.close(1000);
    ws = null;
  }
  connected.value = false;
  connecting.value = false;
  term?.writeln("\r\n\x1b[90mDisconnected.\x1b[0m");
}

watch(
  () => [props.instanceUuid, props.manualSsh?.host],
  () => {
    disconnect();
  }
);

onMounted(() => {
  nextTick(() => {
    initTerminal();
  });
});

onBeforeUnmount(() => {
  disconnect();
  resizeObserver?.disconnect();
  term?.dispose();
  term = null;
});

defineExpose({ connect, disconnect });
</script>

<template>
  <div class="web-terminal">
    <div class="terminal-toolbar">
      <div class="terminal-status">
        <span v-if="connected" class="badge badge-accent">
          <Wifi :size="10" /> 已连接
        </span>
        <span v-else-if="connecting" class="badge badge-primary">
          连接中...
        </span>
        <span v-else class="badge badge-warning">
          未连接
        </span>
        <span v-if="manualSsh" class="terminal-instance-id">{{ manualSsh.host }}:{{ manualSsh.port }}</span>
        <span v-else-if="instanceUuid" class="terminal-instance-id">{{ instanceUuid }}</span>
      </div>
      <div class="terminal-actions">
        <button
          v-if="!connected"
          class="btn btn-accent btn-sm"
          :disabled="connecting || (!instanceUuid && !manualSsh)"
          @click="connect"
        >
          <Wifi :size="12" /> {{ connecting ? '连接中...' : '连接' }}
        </button>
        <button
          v-else
          class="btn btn-secondary btn-sm"
          @click="disconnect"
        >
          <Unplug :size="12" /> 断开
        </button>
      </div>
    </div>
    <div ref="termRef" class="terminal-container"></div>
  </div>
</template>

<style scoped>
.web-terminal {
  display: flex;
  flex-direction: column;
}

.terminal-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 8px 12px;
  background: #0F172A;
  border-radius: var(--radius-md) var(--radius-md) 0 0;
  border: 1px solid #334155;
  border-bottom: none;
}

.terminal-status {
  display: flex;
  align-items: center;
  gap: 8px;
}

.terminal-instance-id {
  font-size: 0.6875rem;
  color: #94A3B8;
  font-family: "JetBrains Mono", monospace;
}

.terminal-actions {
  display: flex;
  gap: 6px;
}

.terminal-container {
  background: #1E293B;
  border-radius: 0 0 var(--radius-md) var(--radius-md);
  border: 1px solid #334155;
  border-top: none;
  padding: 4px;
}

.terminal-container :deep(.xterm) {
  height: 100%;
}

.terminal-container :deep(.xterm-viewport) {
  overflow-y: auto !important;
}
</style>
