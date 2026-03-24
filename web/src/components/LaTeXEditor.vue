<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch, shallowRef } from "vue";
import { EditorView, keymap, placeholder as cmPlaceholder } from "@codemirror/view";
import { EditorState, Compartment } from "@codemirror/state";
import { defaultKeymap, indentWithTab, history, historyKeymap } from "@codemirror/commands";
import { lineNumbers, highlightActiveLineGutter, highlightActiveLine, drawSelection, rectangularSelection, highlightSpecialChars } from "@codemirror/view";
import { bracketMatching, indentOnInput, foldGutter, foldKeymap } from "@codemirror/language";
import { searchKeymap, highlightSelectionMatches } from "@codemirror/search";
import { autocompletion, completionKeymap, closeBrackets, closeBracketsKeymap } from "@codemirror/autocomplete";
import { latex } from "codemirror-lang-latex";
import * as Y from "yjs";
import { yCollab } from "y-codemirror.next";
import { WebsocketProvider } from "y-websocket";

const props = defineProps<{
  modelValue: string;
  readonly?: boolean;
  fileId?: number | null;
  projectId?: number | null;
  collaborationEnabled?: boolean;
  userName?: string;
  userColor?: string;
}>();

const emit = defineEmits<{
  (e: "update:modelValue", value: string): void;
  (e: "save"): void;
  (e: "dirty"): void;
}>();

const editorContainer = ref<HTMLDivElement | null>(null);
const view = shallowRef<EditorView | null>(null);
const readonlyComp = new Compartment();
const yjsComp = new Compartment();

let ydoc: Y.Doc | null = null;
let wsProvider: WebsocketProvider | null = null;
let skipExternalUpdate = false;

const lightTheme = EditorView.theme({
  "&": {
    fontSize: "13px",
    fontFamily: '"JetBrains Mono", "Fira Code", "Cascadia Code", "SF Mono", "Consolas", monospace',
  },
  ".cm-content": {
    padding: "16px 0",
    lineHeight: "1.7",
  },
  ".cm-gutters": {
    background: "var(--bg)",
    borderRight: "1px solid var(--surface-border)",
    color: "var(--text-tertiary)",
    minWidth: "40px",
  },
  ".cm-activeLineGutter": {
    background: "var(--surface-hover)",
    color: "var(--text-secondary)",
  },
  ".cm-activeLine": {
    background: "color-mix(in srgb, var(--primary) 4%, transparent)",
  },
  ".cm-cursor": {
    borderLeftColor: "var(--primary)",
    borderLeftWidth: "2px",
  },
  ".cm-selectionBackground": {
    background: "color-mix(in srgb, var(--primary) 15%, transparent) !important",
  },
  "&.cm-focused .cm-selectionBackground": {
    background: "color-mix(in srgb, var(--primary) 20%, transparent) !important",
  },
  ".cm-matchingBracket": {
    background: "color-mix(in srgb, var(--primary) 25%, transparent)",
    outline: "1px solid color-mix(in srgb, var(--primary) 40%, transparent)",
  },
  ".cm-foldPlaceholder": {
    background: "var(--surface-hover)",
    border: "1px solid var(--surface-border)",
    color: "var(--text-secondary)",
  },
  ".cm-tooltip": {
    background: "var(--bg-elevated)",
    border: "1px solid var(--surface-border)",
    boxShadow: "var(--shadow-md)",
  },
  ".cm-ySelectionInfo": {
    padding: "1px 4px",
    borderRadius: "3px",
    fontSize: "10px",
    fontFamily: "var(--font-sans, system-ui)",
    fontWeight: "600",
    opacity: "0.9",
  },
});

const saveKeymap = keymap.of([{
  key: "Mod-s",
  run: () => { emit("save"); return true; },
}]);

function createExtensions() {
  const exts = [
    lineNumbers(),
    highlightActiveLineGutter(),
    highlightSpecialChars(),
    history(),
    foldGutter(),
    drawSelection(),
    rectangularSelection(),
    highlightActiveLine(),
    indentOnInput(),
    bracketMatching(),
    closeBrackets(),
    autocompletion(),
    highlightSelectionMatches(),
    latex(),
    lightTheme,
    keymap.of([
      ...closeBracketsKeymap,
      ...defaultKeymap,
      ...searchKeymap,
      ...historyKeymap,
      ...foldKeymap,
      ...completionKeymap,
      indentWithTab,
    ]),
    saveKeymap,
    cmPlaceholder("输入 LaTeX 内容..."),
    readonlyComp.of(EditorState.readOnly.of(props.readonly ?? false)),
    yjsComp.of([]),
    EditorView.updateListener.of((update) => {
      if (update.docChanged && !skipExternalUpdate) {
        emit("dirty");
        emit("update:modelValue", update.state.doc.toString());
      }
    }),
  ];
  return exts;
}

function initEditor() {
  if (!editorContainer.value) return;
  const state = EditorState.create({
    doc: props.modelValue,
    extensions: createExtensions(),
  });
  view.value = new EditorView({
    state,
    parent: editorContainer.value,
  });
}

function setupCollaboration() {
  cleanupCollaboration();
  if (!props.collaborationEnabled || !props.fileId || !props.projectId || !view.value) return;

  ydoc = new Y.Doc();
  const ytext = ydoc.getText("codemirror");
  const token = localStorage.getItem("access_token") || "";

  const wsProtocol = window.location.protocol === "https:" ? "wss:" : "ws:";
  const baseUrl = `${wsProtocol}//${window.location.host}/api/v1/paper/projects/${props.projectId}/files/${props.fileId}`;

  wsProvider = new WebsocketProvider(baseUrl, "collaborate", ydoc, {
    params: { token },
  });

  const awareness = wsProvider.awareness;
  const color = props.userColor || generateColor();
  awareness.setLocalStateField("user", {
    name: props.userName || "匿名用户",
    color,
    colorLight: color + "33",
  });

  const yjsExt = yCollab(ytext, awareness, { undoManager: new Y.UndoManager(ytext) });
  view.value.dispatch({
    effects: yjsComp.reconfigure(yjsExt),
  });
}

function cleanupCollaboration() {
  if (wsProvider) {
    wsProvider.destroy();
    wsProvider = null;
  }
  if (ydoc) {
    ydoc.destroy();
    ydoc = null;
  }
  if (view.value) {
    view.value.dispatch({
      effects: yjsComp.reconfigure([]),
    });
  }
}

function generateColor(): string {
  const colors = [
    "#1E40AF", "#DC2626", "#059669", "#D97706",
    "#7C3AED", "#DB2777", "#0891B2", "#65A30D",
  ];
  return colors[Math.floor(Math.random() * colors.length)];
}

watch(() => props.readonly, (val) => {
  if (view.value) {
    view.value.dispatch({
      effects: readonlyComp.reconfigure(EditorState.readOnly.of(val ?? false)),
    });
  }
});

watch(() => props.modelValue, (val) => {
  if (!view.value) return;
  if (props.collaborationEnabled && wsProvider?.synced) return;
  const current = view.value.state.doc.toString();
  if (val !== current) {
    skipExternalUpdate = true;
    view.value.dispatch({
      changes: { from: 0, to: current.length, insert: val },
    });
    skipExternalUpdate = false;
  }
});

watch([() => props.fileId, () => props.collaborationEnabled], () => {
  if (props.collaborationEnabled) {
    setupCollaboration();
  } else {
    cleanupCollaboration();
  }
});

onMounted(() => {
  initEditor();
  if (props.collaborationEnabled) {
    setupCollaboration();
  }
});

onBeforeUnmount(() => {
  cleanupCollaboration();
  if (view.value) {
    view.value.destroy();
    view.value = null;
  }
});

defineExpose({
  getView: () => view.value,
  getProvider: () => wsProvider,
  getAwareness: () => wsProvider?.awareness,
});
</script>

<template>
  <div ref="editorContainer" class="latex-editor" />
</template>

<style scoped>
.latex-editor {
  flex: 1;
  display: flex;
  min-height: 0;
  overflow: hidden;
}

.latex-editor :deep(.cm-editor) {
  flex: 1;
  width: 100%;
  height: 100%;
  outline: none;
}

.latex-editor :deep(.cm-scroller) {
  overflow: auto;
  font-family: "JetBrains Mono", "Fira Code", "Cascadia Code", "SF Mono", "Consolas", monospace;
}
</style>
