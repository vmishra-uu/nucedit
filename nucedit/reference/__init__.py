"""Card reference data model, rendering and user extensions.

An *entry* is a plain dict:

    key          lookup key ("mat", "set pop", "SDEF", "openmc.Material")
    title        human-readable title
    syntax       one or more syntax lines (str, newline separated)
    summary      one-sentence summary (used in tooltips)
    params       list of (name, description) for positional parameters
    options      list of (keyword, syntax, description) for keyword options
    description  longer free text (may contain simple HTML)
    example      example input (str)
    url          link to the official manual
    notes        caveats / version notes
    see_also     list of other keys

User additions: drop JSON files in ~/.nucedit/reference/<language-id>.json
containing a list of entries (same keys; params/options as lists of lists).
They override built-in entries with the same key.
"""

from __future__ import annotations

import html
import json
import os
from pathlib import Path

USER_REF_DIR = Path(os.path.expanduser("~/.nucedit/reference"))


def card(key, title, syntax, summary, params=(), options=(), description="",
         example="", url="", notes="", see_also=()):
    return {
        "key": key, "title": title, "syntax": syntax.strip("\n"),
        "summary": summary, "params": list(params), "options": list(options),
        "description": description, "example": example.strip("\n"),
        "url": url, "notes": notes, "see_also": list(see_also),
    }


def build(entries) -> dict:
    return {e["key"]: e for e in entries}


def load_user_entries(lang_id: str, ref: dict) -> dict:
    """Merge ~/.nucedit/reference/<lang_id>.json into ref (in place)."""
    path = USER_REF_DIR / f"{lang_id}.json"
    if not path.exists():
        return ref
    try:
        data = json.loads(path.read_text())
        for raw in data:
            e = card(raw["key"], raw.get("title", raw["key"]), raw.get("syntax", ""),
                     raw.get("summary", ""), raw.get("params", []), raw.get("options", []),
                     raw.get("description", ""), raw.get("example", ""), raw.get("url", ""),
                     raw.get("notes", ""), raw.get("see_also", []))
            e["user"] = True
            ref[e["key"]] = e
    except Exception as exc:  # pragma: no cover - user file errors
        print(f"[nucedit] could not load {path}: {exc}")
    return ref


# --------------------------------------------------------------------------
# Rendering
# --------------------------------------------------------------------------

def _esc(s: str) -> str:
    return html.escape(s or "")


def render_html(entry: dict, theme, option: str | None = None,
                context_html: str | None = None, lang_name: str = "") -> str:
    t = theme
    opt_l = option.lower() if option else None
    css = f"""
    <style>
      body {{ font-family: -apple-system, 'Segoe UI', Helvetica, Arial, sans-serif;
              color: {t.foreground}; background: {t.sidebar_bg}; font-size: 13px; }}
      h2 {{ margin: 2px 0 2px 0; font-size: 17px; }}
      .key {{ color: {t.formats['card'][0]}; font-family: Menlo, Consolas, monospace; }}
      .lang {{ color: {t.gutter_fg}; font-size: 11px; }}
      .summary {{ color: {t.foreground}; margin: 6px 0 8px 0; }}
      pre {{ background: {t.background}; padding: 8px; border-radius: 4px;
             font-family: Menlo, Consolas, monospace; font-size: 12px;
             white-space: pre-wrap; }}
      .syntax {{ color: {t.formats['type'][0]}; }}
      table {{ border-collapse: collapse; width: 100%; }}
      td {{ padding: 3px 6px; vertical-align: top; border-bottom: 1px solid {t.current_line}; }}
      td.k {{ font-family: Menlo, Consolas, monospace; color: {t.formats['option'][0]};
              white-space: nowrap; }}
      .s {{ font-family: Menlo, Consolas, monospace; color: {t.formats['type'][0]}; font-size: 12px; }}
      tr.hit td {{ background: {t.selection}; }}
      h3 {{ font-size: 12px; text-transform: uppercase; letter-spacing: 1px;
            color: {t.gutter_fg}; margin: 12px 0 4px 0; }}
      .ctx {{ background: {t.selection}; padding: 8px; border-left: 3px solid {t.accent};
              margin: 6px 0; }}
      .notes {{ color: {t.formats['nuclide'][0]}; }}
      a {{ color: {t.accent}; }}
    </style>"""
    parts = [css, "<body>"]
    parts.append(f"<h2><span class='key'>{_esc(entry['key'])}</span> &nbsp;{_esc(entry['title'])}</h2>")
    if lang_name:
        tag = " · user entry" if entry.get("user") else ""
        parts.append(f"<div class='lang'>{_esc(lang_name)}{tag}</div>")
    if context_html:
        parts.append(f"<div class='ctx'>{context_html}</div>")
    if entry.get("summary") and not (context_html and _esc(entry["summary"]) in context_html):
        parts.append(f"<div class='summary'>{_esc(entry['summary'])}</div>")
    if entry.get("syntax"):
        parts.append(f"<pre class='syntax'>{_esc(entry['syntax'])}</pre>")
    if entry.get("params"):
        parts.append("<h3>Parameters</h3><table>")
        for name, desc in entry["params"]:
            hit = " class='hit'" if opt_l and name.lower() == opt_l else ""
            parts.append(f"<tr{hit}><td class='k'>{_esc(name)}</td><td>{_esc(desc)}</td></tr>")
        parts.append("</table>")
    if entry.get("options"):
        parts.append("<h3>Options / keywords</h3><table>")
        for row in entry["options"]:
            kw, syn, desc = (list(row) + ["", ""])[:3]
            hit = " class='hit'" if opt_l and kw.lower().rstrip("=") == opt_l.rstrip("=") else ""
            syn_html = f"<span class='s'>{_esc(syn)}</span><br>" if syn and syn != kw else ""
            parts.append(f"<tr{hit}><td class='k'>{_esc(kw)}</td><td>{syn_html}{_esc(desc)}</td></tr>")
        parts.append("</table>")
    if entry.get("description"):
        parts.append(f"<h3>Details</h3><div>{entry['description']}</div>")
    if entry.get("notes"):
        parts.append(f"<h3>Notes</h3><div class='notes'>{_esc(entry['notes'])}</div>")
    if entry.get("example"):
        parts.append(f"<h3>Example</h3><pre>{_esc(entry['example'])}</pre>")
    if entry.get("see_also"):
        links = ", ".join(f"<a href='ref:{_esc(k)}'>{_esc(k)}</a>" for k in entry["see_also"])
        parts.append(f"<h3>See also</h3><div>{links}</div>")
    if entry.get("url"):
        parts.append(f"<h3>Manual</h3><a href='{_esc(entry['url'])}'>{_esc(entry['url'])}</a>")
    parts.append("</body>")
    return "".join(parts)


def tooltip_html(entry: dict, theme, option: str | None = None,
                 context_html: str | None = None) -> str:
    t = theme
    out = [f"<b style='color:{t.formats['card'][0]}'>{_esc(entry['key'])}</b> — {_esc(entry['title'])}"]
    if context_html:
        out.append(f"<div style='margin-top:4px'>{context_html}</div>")
    if option and not context_html:
        for row in entry.get("options", []):
            if row[0].lower().rstrip("=") == option.lower().rstrip("="):
                out.append(f"<div style='margin-top:4px'><b style='color:{t.formats['option'][0]}'>"
                           f"{_esc(row[0])}</b> <code>{_esc(row[1])}</code><br>{_esc(row[2])}</div>")
                break
        for name, desc in entry.get("params", []):
            if name.lower() == option.lower():
                out.append(f"<div style='margin-top:4px'><b style='color:{t.formats['option'][0]}'>"
                           f"{_esc(name)}</b>: {_esc(desc)}</div>")
                break
    syn = entry.get("syntax", "").splitlines()
    if syn:
        shown = "<br>".join(_esc(s) for s in syn[:3])
        out.append(f"<pre style='margin:4px 0'>{shown}</pre>")
    if entry.get("summary") and not context_html:
        out.append(_esc(entry["summary"]))
    out.append(f"<div style='color:{t.gutter_fg};font-size:11px;margin-top:4px'>F1 for full reference</div>")
    return "<div style='max-width:520px'>" + "".join(out) + "</div>"
