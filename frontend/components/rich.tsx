import type { ReactNode } from "react";

/** A small, safe subset of Markdown: paragraphs, bullet lists, headings, bold and http(s) links. Never injects HTML. */
function inline(s: string): ReactNode[] {
  return s.split(/(\*\*[^*]+\*\*|\[[^\]]+\]\(https?:\/\/[^\s)]+\))/g).map((p, i) => {
    if (p.startsWith("**") && p.endsWith("**") && p.length > 4) return <strong key={i}>{p.slice(2, -2)}</strong>;
    const m = p.match(/^\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)$/);
    return m ? <a key={i} className="link" href={m[2]} target="_blank" rel="noopener noreferrer">{m[1]}</a> : p;
  });
}

export function Rich({ text }: { text: string }) {
  const blocks = text.split(/\n{2,}/).flatMap((b) => {
    const out: { list: boolean; lines: string[] }[] = [];
    for (const l of b.split("\n")) {
      const list = /^\s*[-*] /.test(l);
      const last = out.at(-1);
      if (last && last.list === list) last.lines.push(l);
      else out.push({ list, lines: [l] });
    }
    return out;
  });
  return <div className="space-y-2.5">{blocks.map((b, i) => b.list ? <ul key={i} className="list-disc space-y-1 pl-5 marker:text-muted">{b.lines.map((l, j) => <li key={j}>{inline(l.replace(/^\s*[-*] /, ""))}</li>)}</ul>
    : <p key={i}>{b.lines.map((l, j) => <span key={j}>{j > 0 && <br />}{/^#{1,4} /.test(l) ? <strong>{l.replace(/^#+ /, "")}</strong> : inline(l)}</span>)}</p>)}</div>;
}
