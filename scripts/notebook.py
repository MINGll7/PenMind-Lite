"""PenMind Lite. A notebook is an offline reader plus one non-executable JSON record."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path
import re
import sys
from tempfile import NamedTemporaryFile
from uuid import uuid4

TEMPLATE = Path(__file__).resolve().parents[1] / "assets" / "reader.html"
START = '<script id="pm-book" type="application/json">'
END = '</script>'
FORMAT = 'penmind-lite/1'


def uid():
    return uuid4().hex


def text(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError("标题、正文和批注须为非空文本")
    return value.strip()


def check(data):
    if data['format'] != FORMAT:
        raise ValueError("仅支持 PenMind Lite 第一版手记")
    text(data['title'])
    text(data['revision'])
    seen = set()

    def register(item):
        key = text(item['id'])
        if key in seen or not re.fullmatch(r'[a-f0-9]{32}', key):
            raise ValueError("编号重复或损坏，保留原文件")
        seen.add(key)

    register(data)
    if not data['pages']:
        raise ValueError('缺少笔记页')
    for page in data['pages']:
        register(page)
        text(page['title'])
        text(page['fingerprint'])
        if not isinstance(page['source'], str) or not page['blocks']:
            raise ValueError('页来源或段落有误')
        if page.get('image') and not page['image'].startswith(('data:image/jpeg;base64,', 'data:image/png;base64,')):
            raise ValueError('仅接受嵌入的 JPG、PNG 页图')
        for block in page['blocks']:
            register(block)
            text(block['body'])
            if not isinstance(block['title'], str) or not isinstance(block['notes'], list):
                raise ValueError('段落格式有误')
            for note in block['notes']:
                register(note)
                text(note['text'])
                text(note['author'])
    return data


def parse(raw):
    html = raw.decode('utf-8-sig')
    if html.count(START) != 1:
        raise ValueError("找不到唯一的 Lite 手记数据。普通 HTML 和桌面版只读导出不能直接追加。")
    payload, sep, _ = html.split(START, 1)[1].partition(END)
    if not sep:
        raise ValueError("手记不完整")
    return check(json.loads(payload))


def render(data):
    template = TEMPLATE.read_text(encoding='utf8')
    js = template.split('<script>', 1)[1].split(END, 1)[0]
    digest = base64.b64encode(hashlib.sha256(js.encode()).digest()).decode()
    payload = json.dumps(check(data), ensure_ascii=False, separators=(',', ':')).replace('<', r'\u003c')
    html = template.replace('@@SCRIPT_HASH@@', digest).replace('@@BOOK@@', payload)
    raw = html.encode('utf8')
    if parse(raw) != data:
        raise ValueError('写入前复核失败')
    return raw


def convert(spec, image):
    blocks = []
    for item in spec['blocks']:
        notes = []
        for n in item.get('notes', []):
            if n['author'] not in ('原注', 'AI', '手记'):
                raise ValueError('新批注请标明来源，使用 原注、AI 或 手记')
            notes.append(dict(id=uid(), author=n['author'], text=text(n['text'])))
        blocks.append(dict(id=uid(), title=item.get('title', ''), body=text(item['body']), notes=notes))
    page = dict(id=uid(), title=text(spec['title']), source=spec.get('source', ''), blocks=blocks)
    if image is not None:
        raw = Path(image).read_bytes()
        if raw.startswith(b'\xff\xd8\xff'):
            mime = 'jpeg'
        elif raw.startswith(b'\x89PNG\r\n\x1a\n'):
            mime = 'png'
        else:
            raise ValueError('页图必须是 JPG 或 PNG')
        page['image'] = 'data:image/' + mime + ';base64,' + base64.b64encode(raw).decode()
    else:
        raw = '\n\n'.join(b['body'] for b in blocks).replace('\r\n', '\n').encode()
    page['fingerprint'] = hashlib.sha256(raw).hexdigest()
    return page


def batch(args):
    if args.text:
        raw = args.text.read_text('utf-8-sig').strip()
        lines = raw.splitlines()
        heading = lines[0].startswith('# ') if lines else False
        title = lines[0][2:].strip() if heading else args.text.stem
        body = '\n'.join(lines[1:]) if heading else raw
        items = [{'title': title, 'blocks': [{'body': para} for para in re.split(r'\n\s*\n', body) if para.strip()]}]
    else:
        raw = sys.stdin.buffer.read() if args.input == '-' else Path(args.input).read_bytes()
        items = json.loads(raw.decode('utf-8-sig'))['pages']
    if not isinstance(items, list) or not items:
        raise ValueError('请提供至少一页笔记')
    images = {int(i): file for i, file in args.image}
    if len(images) != len(args.image) or any(i < 1 or i > len(items) for i in images):
        raise ValueError('页图编号必须对应本次输入中的一页，且不能重复')
    return [convert(item, images.get(i)) for i, item in enumerate(items, 1)]


def write(path, data, old):
    result = render(data)
    # Same-volume replacement. Never truncate the user's notebook during generation.
    with NamedTemporaryFile(dir=path.parent, prefix='.penmind-', delete=False) as tmp:
        scratch = Path(tmp.name)
    try:
        with scratch.open('wb') as out:
            out.write(result)
            out.flush()
            os.fsync(out.fileno())
        if path.is_symlink() or (old is not None and path.read_bytes() != old):
            raise ValueError('手记已有变化，请重新检查后追加')
        if old is not None:
            os.replace(scratch, path)
        elif os.name == 'nt':
            os.rename(scratch, path)  # Windows refuses to overwrite a file created meanwhile.
        else:
            os.link(scratch, path)
    finally:
        scratch.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description='创建、检查或追加单文件 HTML 手记')
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('create', 'inspect', 'append'):
        p = commands.add_parser(action)
        p.add_argument('book', type=Path)
        if action == 'inspect':
            continue
        source = p.add_mutually_exclusive_group(required=True)
        source.add_argument('--input', help='UTF-8 JSON 文件，- 表示标准输入')
        source.add_argument('--text', type=Path, help='按空行分段的 UTF-8 文本')
        p.add_argument('--image', nargs=2, action='append', default=[], metavar=('N', 'FILE'))
        if action == 'create':
            p.add_argument('--title', required=True)
        else:
            p.add_argument('--expect', required=True, help='inspect 返回的 revision')
            p.add_argument('--after', type=int, help='在第 N 页后插入，0 为开头，默认末尾')
    args = parser.parse_args()
    path = args.book.absolute()
    if path.suffix.lower() != '.html' or path.is_symlink():
        raise ValueError('请选择普通的 .html 文件')
    if args.action == 'create':
        if path.exists():
            raise ValueError('同名文件已存在，请检查后用 append 追加')
        old = None
        book = dict(format=FORMAT, id=uid(), title=text(args.title), pages=[])
    else:
        old = path.read_bytes()
        book = parse(old)
    added = skipped = 0
    if args.action != 'inspect':
        if args.action == 'append' and args.expect != book['revision']:
            raise ValueError('手记已更新，请重新 inspect，确认使用最新文件')
        pos = getattr(args, 'after', None)
        if pos is None:
            pos = len(book['pages'])
        if not 0 <= pos <= len(book['pages']):
            raise ValueError('插入位置不在手记范围内')
        known = {p['fingerprint'] for p in book['pages']}
        for page in batch(args):
            if page['fingerprint'] in known:
                skipped += 1
                continue
            known.add(page['fingerprint'])
            book['pages'].insert(pos + added, page)
            added += 1
        if added:
            book['revision'] = uid()
            write(path, book, old)
            if parse(path.read_bytes()) != book:
                raise ValueError('文件在保存后发生变化，请检查版本')
    count = sum(len(b['notes']) for p in book['pages'] for b in p['blocks'])
    summary = dict(title=book['title'], revision=book['revision'], pages=len(book['pages']), annotations=count)
    if args.action != 'inspect':
        summary.update(added=added, skipped=skipped)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (OSError, TypeError, ValueError, KeyError, AttributeError) as exc:
        sys.exit('PenMind Lite · ' + str(exc))
