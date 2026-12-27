// Bundle Monaco locally (no CDN) so the editor works offline and under a strict Content-Security-Policy.
// Only the editor core + Monarch syntax highlighters are loaded: no TypeScript language service, so one
// small worker is enough.
import { loader } from "@monaco-editor/react";
import * as monaco from "monaco-editor/esm/vs/editor/edcore.main.js";
import "monaco-editor/esm/vs/basic-languages/python/python.contribution.js";
import "monaco-editor/esm/vs/basic-languages/java/java.contribution.js";
import "monaco-editor/esm/vs/basic-languages/cpp/cpp.contribution.js";
import "monaco-editor/esm/vs/basic-languages/javascript/javascript.contribution.js";
import EditorWorker from "monaco-editor/esm/vs/editor/editor.worker?worker";

self.MonacoEnvironment = { getWorker: () => new EditorWorker() };

// Ink-only syntax colours (matching the landing page), so red and amber stay reserved for flags.
const inkRules = (ink, ink2, ink3) => [
  { token: "", foreground: ink }, { token: "keyword", foreground: ink, fontStyle: "bold" },
  { token: "string", foreground: ink2, fontStyle: "italic" }, { token: "number", foreground: ink2 },
  { token: "comment", foreground: ink3, fontStyle: "italic" }, { token: "type", foreground: ink2 }, { token: "delimiter", foreground: ink2 },
];
monaco.editor.defineTheme("cg-dark", {
  base: "vs-dark", inherit: true, rules: inkRules("ede6d6", "cfc7b6", "a69e8f"),
  colors: { "editor.background": "#211f1b", "editor.foreground": "#ede6d6", "editor.lineHighlightBackground": "#2a2823", "editorLineNumber.foreground": "#6f685c",
    "editorLineNumber.activeForeground": "#cfc7b6", "editorGutter.background": "#211f1b", "editor.selectionBackground": "#ede6d62e",
    "editorCursor.foreground": "#ede6d6", "scrollbarSlider.background": "#ede6d614", "scrollbarSlider.hoverBackground": "#ede6d624", "editorWidget.background": "#24221e",
    "editorHoverWidget.background": "#24221e", "editorHoverWidget.border": "#ede6d638" },
});
monaco.editor.defineTheme("cg-light", {
  base: "vs", inherit: true, rules: inkRules("1c1a17", "4a453d", "6b6458"),
  colors: { "editor.background": "#fbf8f2", "editor.foreground": "#1c1a17", "editor.lineHighlightBackground": "#f3ede2", "editorLineNumber.foreground": "#a39a8a",
    "editorLineNumber.activeForeground": "#4a453d", "editorGutter.background": "#fbf8f2", "editor.selectionBackground": "#1c1a1724",
    "editorCursor.foreground": "#1c1a17", "editorWidget.background": "#eee6d6", "editorHoverWidget.background": "#fbf8f2", "editorHoverWidget.border": "#cbbfa9" },
});

loader.config({ monaco });
export { monaco };
