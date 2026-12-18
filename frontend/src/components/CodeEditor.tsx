import { useEffect, useRef } from "react";
import { EditorView, basicSetup } from "codemirror";
import { EditorState, Compartment } from "@codemirror/state";
import { keymap } from "@codemirror/view";
import { indentWithTab, undo, redo, cursorCharLeft, cursorCharRight } from "@codemirror/commands";
import { python } from "@codemirror/lang-python";
import { yaml } from "@codemirror/lang-yaml";
import { oneDark } from "@codemirror/theme-one-dark";

type Props = {
  value: string;
  onChange?: (code: string) => void;
  readOnly?: boolean;
  /** Called on Ctrl/Cmd+Enter. */
  onRun?: () => void;
  minLines?: number;
  language?: "python" | "yaml";
};

const baseTheme = EditorView.theme({
  "&": { fontSize: "16px" }, // Smaller text makes iOS Safari zoom in on focus.
  ".cm-content": { fontFamily: "var(--mono)", padding: "10px 0" },
  ".cm-gutters": { fontFamily: "var(--mono)" },
  ".cm-scroller": { lineHeight: "1.55" },
  "&.cm-focused": { outline: "none" },
});

// Symbols that are hard to reach on phone keyboards.
const KEYS: { label: string; insert?: string; action?: (v: EditorView) => void; wide?: boolean }[] = [
  { label: "Tab", insert: "    ", wide: true },
  { label: "(", insert: "(" },
  { label: ")", insert: ")" },
  { label: '"', insert: '"' },
  { label: ":", insert: ":" },
  { label: "=", insert: "=" },
  { label: "_", insert: "_" },
  { label: "[", insert: "[" },
  { label: "]", insert: "]" },
  { label: "{", insert: "{" },
  { label: "}", insert: "}" },
  { label: "+", insert: "+" },
  { label: "-", insert: "-" },
  { label: "*", insert: "*" },
  { label: "/", insert: "/" },
  { label: "%", insert: "%" },
  { label: "#", insert: "# " },
  { label: ".", insert: "." },
  { label: ",", insert: ", " },
  { label: "'", insert: "'" },
  { label: "←", action: (v) => cursorCharLeft(v) },
  { label: "→", action: (v) => cursorCharRight(v) },
  { label: "↶", action: (v) => undo(v) },
  { label: "↷", action: (v) => redo(v) },
];

export default function CodeEditor({ value, onChange, readOnly = false, onRun, minLines = 4, language = "python" }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const view = useRef<EditorView | null>(null);
  const onChangeRef = useRef(onChange);
  const onRunRef = useRef(onRun);
  onChangeRef.current = onChange;
  onRunRef.current = onRun;
  const ro = useRef(new Compartment());

  useEffect(() => {
    if (!host.current) return;
    const state = EditorState.create({
      doc: value,
      extensions: [
        basicSetup,
        language === "yaml" ? yaml() : python(),
        oneDark,
        baseTheme,
        keymap.of([
          indentWithTab,
          {
            key: "Mod-Enter",
            run: () => {
              onRunRef.current?.();
              return true;
            },
          },
        ]),
        EditorView.contentAttributes.of({
          autocapitalize: "off",
          autocorrect: "off",
          spellcheck: "false",
          autocomplete: "off",
          "aria-label": "Code editor",
        }),
        EditorState.tabSize.of(language === "yaml" ? 2 : 4),
        ro.current.of([EditorState.readOnly.of(readOnly), EditorView.editable.of(!readOnly)]),
        EditorView.updateListener.of((u) => {
          if (u.docChanged) onChangeRef.current?.(u.state.doc.toString());
        }),
        EditorView.theme({ ".cm-content": { minHeight: `${minLines * 1.55}em` } }),
      ],
    });
    view.current = new EditorView({ state, parent: host.current });
    return () => {
      view.current?.destroy();
      view.current = null;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Follow changes made outside the editor, such as a reset.
  useEffect(() => {
    const v = view.current;
    if (v && v.state.doc.toString() !== value) {
      v.dispatch({ changes: { from: 0, to: v.state.doc.length, insert: value } });
    }
  }, [value]);

  useEffect(() => {
    view.current?.dispatch({
      effects: ro.current.reconfigure([EditorState.readOnly.of(readOnly), EditorView.editable.of(!readOnly)]),
    });
  }, [readOnly]);

  const press = (k: (typeof KEYS)[number]) => {
    const v = view.current;
    if (!v) return;
    if (k.insert) v.dispatch(v.state.replaceSelection(k.insert));
    if (k.action) k.action(v);
    v.focus();
  };

  return (
    <div className={`editor ${readOnly ? "editor--ro" : ""}`}>
      <div ref={host} />
      {!readOnly && language === "python" && (
        <div className="keybar" role="toolbar" aria-label="Code symbols">
          {KEYS.map((k) => (
            <button
              key={k.label}
              type="button"
              className={k.wide ? "wide" : ""}
              // Keeps the editor focused, so the phone keyboard stays open.
              onPointerDown={(e) => {
                e.preventDefault();
                press(k);
              }}
              onKeyDown={(e) => {
                if (e.key === "Enter" || e.key === " ") press(k);
              }}
            >
              {k.label}
            </button>
          ))}
        </div>
      )}
    </div>
  );
}
