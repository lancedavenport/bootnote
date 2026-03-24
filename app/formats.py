"""
Note format conversions — export and import.
Supports JSON, TXT, and Markdown.
"""
import re
import json
from abc import ABC, abstractmethod


def sanitize_filename(s: str) -> str:
    s = s.strip()
    s = re.sub(r'[<>:"/\\|?*]', '', s)
    return s or "Untitled Note"


def _text_to_ops(text: str) -> dict:
    if not text.endswith('\n'):
        text += '\n'
    return {"ops": [{"insert": text}]}


class BaseExporter(ABC):
    def __init__(self, note):
        self._note_ref = note

    @property
    def filename(self) -> str:
        return sanitize_filename(self._note_ref.title)

    @property
    @abstractmethod
    def media_type(self) -> str: ...

    @property
    @abstractmethod
    def format(self) -> str: ...

    @abstractmethod
    def render_title(self, title: str) -> str: ...

    def parse_ops(self):
        for op in self._note_ref.ops.get('ops', []):
            yield op.get('insert', ''), op.get('attributes', {})


class TextExporter(BaseExporter):
    @property
    def media_type(self): return "text/plain"
    @property
    def format(self): return "txt"
    def render_title(self, title): return f"{title}\n\n"
    def export(self):
        return (self.filename, self._note_ref.plaintext, self.media_type, self.format)


class JSONExporter(BaseExporter):
    @property
    def media_type(self): return "application/json"
    @property
    def format(self): return "json"
    def render_title(self, title): return ""
    def export(self):
        data = {
            "id": self._note_ref.id, "title": self._note_ref.title,
            "ops": self._note_ref.ops, "plaintext": self._note_ref.plaintext,
            "created_at": self._note_ref.created_at, "updated_at": self._note_ref.updated_at,
        }
        return (self.filename, json.dumps(data, indent=2), self.media_type, self.format)


class MarkdownExporter(BaseExporter):
    @property
    def media_type(self): return "text/markdown"
    @property
    def format(self): return "md"
    def render_title(self, title): return f"# {title}\n\n"

    def export(self):
        content = ""
        if self._note_ref.title:
            content += self.render_title(self._note_ref.title)

        list_number = 1
        prev_block_type = None
        current_line = ""

        for insert, attrs in self.parse_ops():
            if isinstance(insert, dict):
                if 'image' in insert:
                    content += f"![image]({insert['image']})\n\n"
                    prev_block_type = 'image'
                continue

            if '\n' not in insert:
                current_line += self._apply_inline(insert, attrs)
                continue

            lines = insert.split('\n')
            current_line += self._apply_inline(lines[0], attrs)

            for i in range(len(lines) - 1):
                block_type = self._block_type(attrs)

                if prev_block_type == 'code-block' and block_type != 'code-block':
                    content += "```\n\n"
                elif prev_block_type and prev_block_type.startswith('list') and block_type and not block_type.startswith('list'):
                    content += "\n"

                if block_type == 'heading_1':
                    content += f"# {current_line}\n"; list_number = 1
                elif block_type == 'heading_2':
                    content += f"## {current_line}\n"; list_number = 1
                elif block_type == 'heading_3':
                    content += f"### {current_line}\n"; list_number = 1
                elif block_type == 'list_bullet':
                    content += f"- {current_line}\n"; list_number = 1
                elif block_type == 'list_ordered':
                    content += f"{list_number}. {current_line}\n"; list_number += 1
                elif block_type == 'code-block':
                    if prev_block_type != 'code-block':
                        lang = attrs.get('code-block')
                        content += f"```{lang}\n" if lang and lang is not True else "```\n"
                    content += current_line + "\n"
                elif block_type == 'blockquote':
                    content += f"> {current_line}\n"; list_number = 1
                else:
                    content += current_line + "\n"; list_number = 1

                prev_block_type = block_type
                current_line = ""
                if i < len(lines) - 2:
                    current_line = self._apply_inline(lines[i + 1], attrs)

            if lines[-1]:
                current_line += self._apply_inline(lines[-1], attrs)

        if current_line.strip():
            content += current_line + "\n```\n" if prev_block_type == 'code-block' else current_line + "\n"
        elif prev_block_type == 'code-block':
            content += "```\n"

        return (self.filename, content.strip(), self.media_type, self.format)

    def _block_type(self, attrs):
        if attrs.get('header') == 1: return 'heading_1'
        if attrs.get('header') == 2: return 'heading_2'
        if attrs.get('header') == 3: return 'heading_3'
        if attrs.get('list') == 'bullet': return 'list_bullet'
        if attrs.get('list') == 'ordered': return 'list_ordered'
        if attrs.get('code-block'): return 'code-block'
        if attrs.get('blockquote'): return 'blockquote'
        return 'paragraph'

    def _apply_inline(self, text, attrs):
        if not text or attrs.get('code-block'):
            return text
        if attrs.get('link'):
            url = attrs['link']
            if attrs.get('bold'): text = f"**{text}**"
            if attrs.get('italic'): text = f"*{text}*"
            if attrs.get('strike'): text = f"~~{text}~~"
            return f"[{text}]({url})"
        if attrs.get('code'): text = f"`{text}`"
        if attrs.get('bold'): text = f"**{text}**"
        if attrs.get('italic'): text = f"*{text}*"
        if attrs.get('strike'): text = f"~~{text}~~"
        return text


# --- Import ---

def _import_json(content):
    data = json.loads(content)
    return {"title": data.get("title", ""), "ops": data.get("ops", _text_to_ops("\n")), "plaintext": data.get("plaintext", "")}

def _import_txt(content):
    text = content.strip()
    lines = text.split('\n', 1)
    title = lines[0].strip() if lines[0] and len(lines[0]) <= 50 else ""
    return {"title": title, "ops": _text_to_ops(text), "plaintext": text}

def _import_md(content):
    text = content.strip()
    lines = text.split('\n')
    title, body_start = "", 0
    if lines and lines[0].startswith('# '):
        title = lines[0][2:].strip()
        body_start = 1
        if body_start < len(lines) and not lines[body_start].strip():
            body_start += 1

    ops, plaintext_parts, i = [], [], body_start
    while i < len(lines):
        line = lines[i]
        if line.startswith('```'):
            lang = line[3:].strip() or True
            i += 1
            while i < len(lines) and not lines[i].startswith('```'):
                ops.append({"insert": lines[i]})
                ops.append({"insert": "\n", "attributes": {"code-block": lang}})
                plaintext_parts.append(lines[i]); i += 1
            i += 1; continue
        hm = re.match(r'^(#{1,6})\s+(.+)$', line)
        if hm:
            _inline_ops(ops, hm.group(2)); ops.append({"insert": "\n", "attributes": {"header": len(hm.group(1))}})
            plaintext_parts.append(hm.group(2)); i += 1; continue
        if line.startswith('> '):
            _inline_ops(ops, line[2:]); ops.append({"insert": "\n", "attributes": {"blockquote": True}})
            plaintext_parts.append(line[2:]); i += 1; continue
        if re.match(r'^[-*]\s+', line):
            txt = re.sub(r'^[-*]\s+', '', line); _inline_ops(ops, txt)
            ops.append({"insert": "\n", "attributes": {"list": "bullet"}}); plaintext_parts.append(txt); i += 1; continue
        ol = re.match(r'^\d+\.\s+(.+)$', line)
        if ol:
            _inline_ops(ops, ol.group(1)); ops.append({"insert": "\n", "attributes": {"list": "ordered"}})
            plaintext_parts.append(ol.group(1)); i += 1; continue
        if line.strip(): _inline_ops(ops, line)
        ops.append({"insert": "\n"}); plaintext_parts.append(line); i += 1

    if not ops or ops[-1].get("insert") != "\n":
        ops.append({"insert": "\n"})
    return {"title": title, "ops": {"ops": ops}, "plaintext": '\n'.join(plaintext_parts).strip()}


def _inline_ops(ops, text):
    pattern = re.compile(r'(\*\*(.+?)\*\*)|(\*(.+?)\*)|(`(.+?)`)|(\[(.+?)\]\((.+?)\))')
    last = 0
    for m in pattern.finditer(text):
        if m.start() > last: ops.append({"insert": text[last:m.start()]})
        if m.group(2): ops.append({"insert": m.group(2), "attributes": {"bold": True}})
        elif m.group(4): ops.append({"insert": m.group(4), "attributes": {"italic": True}})
        elif m.group(6): ops.append({"insert": m.group(6), "attributes": {"code": True}})
        elif m.group(8): ops.append({"insert": m.group(8), "attributes": {"link": m.group(9)}})
        last = m.end()
    if last < len(text): ops.append({"insert": text[last:]})


def export_note(note, format: str):
    exporters = {"txt": TextExporter, "json": JSONExporter, "md": MarkdownExporter}
    return exporters[format](note).export() if format in exporters else None

def import_note(content: str, format: str):
    importers = {"json": _import_json, "txt": _import_txt, "md": _import_md}
    fn = importers.get(format)
    return fn(content) if fn else None
