import React, { useRef, useEffect, useState } from "react";
import Editor from "@monaco-editor/react";

const FILE_EXTENSIONS = {
  python: "py",
  javascript: "js",
  cpp: "cpp",
  java: "java",
  csharp: "cs",
};

const EditorPanel = ({ code, setCode, language, analysis, activeBlock }) => {
  const editorRef = useRef(null);
  const decorationsRef = useRef(null);
  // State, not a ref, so the decoration effect re-runs once the editor mounts.
  const [monaco, setMonaco] = useState(null);

  const handleEditorDidMount = (editor, monacoInstance) => {
    editorRef.current = editor;
    decorationsRef.current = editor.createDecorationsCollection();
    setMonaco(monacoInstance);
  };

  // Gutter markers per reviewed function, plus a highlight on the hovered one.
  useEffect(() => {
    const editor = editorRef.current;
    const decorations = decorationsRef.current;
    if (!editor || !decorations || !monaco) return;

    const newDecorations = [];

    (analysis?.results ?? []).forEach((item) => {
      const report = item.analysis;
      // Failed reviews get the error marker too.
      const isCritical = !report || report.quality_score < 5;
      newDecorations.push({
        range: new monaco.Range(item.meta.start_line, 1, item.meta.end_line, 1),
        options: {
          isWholeLine: true,
          linesDecorationsClassName: isCritical
            ? "squiggly-error-gutter"
            : "squiggly-warning-gutter",
        },
      });
    });

    if (activeBlock) {
      newDecorations.push({
        range: new monaco.Range(activeBlock.start_line, 1, activeBlock.end_line, 1),
        options: { isWholeLine: true, className: "monaco-highlight-active" },
      });
      editor.revealLineInCenter(activeBlock.start_line);
    }

    // Replaces the previous set, so clearing `analysis` removes stale markers.
    decorations.set(newDecorations);
  }, [monaco, analysis, activeBlock]);

  return (
    <div className="h-full w-full flex flex-col border-r border-gray-700 bg-[#1e1e1e]">
      <div className="bg-gray-900 text-gray-400 px-4 py-2 text-xs font-mono border-b border-gray-700 flex items-center justify-between">
        <span>
          📄 source_code.{FILE_EXTENSIONS[language] ?? "txt"}
        </span>
        <span className="text-gray-600 capitalize">{language} Mode</span>
      </div>
      <div className="flex-1 relative">
        <Editor
          height="100%"
          language={language}
          theme="vs-dark"
          value={code}
          onChange={(val) => setCode(val ?? "")}
          onMount={handleEditorDidMount}
          options={{
            minimap: { enabled: false },
            fontSize: 14,
            padding: { top: 16 },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            renderLineHighlight: "none",
            overviewRulerBorder: false, // Cleaner look
            hideCursorInOverviewRuler: true,
          }}
        />
      </div>
    </div>
  );
};

export default EditorPanel;
