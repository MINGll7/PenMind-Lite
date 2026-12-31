"""PenMind Lite. A notebook is an offline reader plus one non-executable JSON record."""
import argparse
import base64
import hashlib
import io
import json
import math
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


def regions(block):
    """Boxes are fractions of the visible, upright page. Legacy blocks have none."""
    boxes = block.get('regions', [])
    if not isinstance(boxes, list):
        raise ValueError('regions 须为定位框数组')
    for box in boxes:
        if not isinstance(box, dict) or set(box) != set('xywh'):
            raise ValueError('每个定位框必须包含 x、y、w、h')
        if not all(type(v) in (int, float) and 0 <= v <= 1
                   for v in box.values()):
            raise ValueError('定位坐标应为 0 到 1 的有限数值')
        if (not box['w'] or not box['h'] or box['x'] + box['w'] > 1.0000001
                or box['y'] + box['h'] > 1.0000001):
            raise ValueError('定位框不能为空或超出原稿边界')
    return boxes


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
            if regions(block) and not page.get('image'):
                raise ValueError('有定位框的页面缺少原稿图片')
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


def pdf_image(file, number):
    """Render only the requested page. Never include the PDF or its other pages."""
    try:
        import pypdfium2 as pdfium
        from PIL import Image
    except ImportError:
        raise ValueError('直接读取 PDF 需要 pypdfium2 和 Pillow，也可先将指定页转图后用 --image 传入。') from None
    try:
        with pdfium.PdfDocument(file) as pdf:
            if not 1 <= number <= len(pdf):
                raise ValueError('PDF 页码超出范围')
            page = pdf[number - 1]
            try:
                size = page.get_size()
                if not all(math.isfinite(v) and v > 0 for v in size):
                    raise ValueError('PDF 页面尺寸无效')
                bitmap = page.render(scale=min(3.0, 2400 / max(size)))
                try:
                    stream = io.BytesIO()
                    with bitmap.to_pil() as image:
                        image.convert('RGB').save(stream, 'JPEG', quality=93, subsampling=0)
                    return stream.getvalue()
                finally:
                    bitmap.close()
            finally:
                page.close()
    except pdfium.PdfiumError:
        raise ValueError('PDF 渲染失败，请检查文件或先将指定页转成图片。') from None


def embed(page, image):
    raw = pdf_image(*image) if isinstance(image, tuple) else Path(image).read_bytes()
    if raw.startswith(b'\xff\xd8\xff'):
        mime = 'jpeg'
    elif raw.startswith(b'\x89PNG\r\n\x1a\n'):
        mime = 'png'
    else:
        raise ValueError('页图必须是 JPG 或 PNG。请先把 PDF 的指定页面转成图片。')
    page['image'] = 'data:image/' + mime + ';base64,' + base64.b64encode(raw).decode()
    page['fingerprint'] = hashlib.sha256(raw).hexdigest()


def convert(spec, image, text_only=False):
    kind = spec.get('sourceType', 'image' if image else 'text')
    if kind not in ('image', 'pdf', 'text'):
        raise ValueError('sourceType 必须为 image、pdf 或 text')
    if not text_only and not image and (kind != 'text' or any(b.get('regions') for b in spec['blocks'])):
        raise ValueError('原稿页缺少对应 --image 页码 图片路径。只有明确放弃原稿时才用 --text-only。')
    blocks = []
    for item in spec['blocks']:
        notes = []
        for n in item.get('notes', []):
            if n['author'] not in ('原注', 'AI', '手记'):
                raise ValueError('新批注请标明来源，使用 原注、AI 或 手记')
            notes.append(dict(id=uid(), author=n['author'], text=text(n['text'])))
        blocks.append(dict(id=uid(), title=item.get('title', ''), body=text(item['body']),
                           notes=notes, regions=regions(item) if not text_only else []))
    page = dict(id=uid(), title=text(spec['title']), source=spec.get('source', ''), blocks=blocks)
    if image and not text_only:
        embed(page, image)
    else:
        raw = '\n\n'.join(b['body'] for b in blocks).replace('\r\n', '\n').encode()
        page['fingerprint'] = hashlib.sha256(raw).hexdigest()
    return page


def image_map(args, count):
    images = {int(i): file for i, file in args.image}
    images.update({int(i): (file, int(number)) for i, file, number in args.pdf})
    if len(images) != len(args.image) + len(args.pdf) or any(i < 1 or i > count for i in images):
        raise ValueError('页图编号必须唯一并在本次输入的页数范围内')
    return images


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
    images = image_map(args, len(items))
    return [convert(item, images.get(i), args.text_only) for i, item in enumerate(items, 1)]


def inspect_page(book, number, output):
    if number is None or not 1 <= number <= len(book['pages']):
        raise ValueError('请用 --page 指定已有手记的页码，从 1 开始')
    page = book['pages'][number - 1]
    if output:
        if not page.get('image'):
            raise ValueError('这页没有内嵌原稿')
        head, raw = page['image'].split(',', 1)
        allowed = ('.png',) if 'png' in head else ('.jpg', '.jpeg')
        if output.suffix.lower() not in allowed:
            raise ValueError('请选择未占用的 ' + allowed[0] + ' 文件名')
        image = base64.b64decode(raw, validate=True)
        with output.open('xb') as f:
            f.write(image)
    return dict(number=number, title=page['title'], image=page.get('image', '').split(';', 1)[0][5:],
                blocks=[{k: b.get(k, []) for k in ('id', 'title', 'body', 'regions')}
                        for b in page['blocks']])


def fill_locations(book, path):
    """Only fill missing locations. Never overwrite corrections made in the reader."""
    mapping = json.loads(path.read_text('utf-8-sig'))
    if not isinstance(mapping, dict) or not mapping:
        raise ValueError('请按段落 ID 提供待补充的定位框')
    for page in book['pages']:
        for block in page['blocks']:
            if block['id'] not in mapping:
                continue
            if not page.get('image') or block.get('regions'):
                raise ValueError('仅可为有原稿且尚未定位的段落补框')
            boxes = regions({'regions': mapping.pop(block['id'])})
            if not boxes:
                raise ValueError('请省略无法确定位置的段落')
            block['regions'] = boxes
    if mapping:
        raise ValueError('定位数据包含未知段落 ID，请重新检查手记')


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
    parser = argparse.ArgumentParser(description='创建、检查、追加或升级单文件 HTML 手记')
    commands = parser.add_subparsers(dest='action', required=True)
    for action in ('create', 'inspect', 'append', 'refresh'):
        p = commands.add_parser(action)
        p.add_argument('book', type=Path)
        if action == 'inspect':
            p.add_argument('--page', type=int, help='列出第 N 页的段落、ID 和定位框')
            p.add_argument('--export-image', type=Path, help='提取 --page 指定的原稿到一个新图片文件')
            continue
        p.add_argument('--image', nargs=2, action='append', default=[], metavar=('N', 'FILE'),
                       help='绑定第 N 页的 JPG 或 PNG 原稿，从 1 开始')
        p.add_argument('--pdf', nargs=3, action='append', default=[], metavar=('N', 'PDF', 'PAGE'),
                       help='把 PDF 的第 PAGE 页转为原稿，绑定到输入第 N 页（均从 1 开始）')
        if action != 'create':
            p.add_argument('--expect', required=True, help='inspect 返回的 revision')
        if action == 'refresh':
            p.add_argument('--locations', type=Path, help='按段落 ID 给旧手记补充定位框的 JSON 文件')
            continue
        source = p.add_mutually_exclusive_group(required=True)
        source.add_argument('--input', help='UTF-8 JSON 文件，- 表示标准输入')
        source.add_argument('--text', type=Path, help='按空行分段的 UTF-8 文本')
        p.add_argument('--text-only', action='store_true', help='按用户明确要求，仅保存本批新页文字')
        if action == 'create':
            p.add_argument('--title', required=True)
        else:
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
    if args.action in ('append','refresh') and args.expect != book['revision']:
        raise ValueError('手记已更新，请重新 inspect，确认使用最新文件')
    if args.action == 'refresh':
        # Upgrade the reader, optionally restoring missing images by existing page number.
        for i, file in image_map(args, len(book['pages'])).items():
            page = book['pages'][i - 1]
            if page.get('image'):
                raise ValueError(f'第 {i} 页已有原稿，不会替换')
            embed(page, file)
        if args.locations:
            fill_locations(book, args.locations)
    if args.action in ('create', 'append'):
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
    if added or args.action == 'refresh':
        book['revision'] = uid()
        write(path, book, old)
        if parse(path.read_bytes()) != book:
            raise ValueError('文件在保存后发生变化，请检查版本')
    count = sum(len(b['notes']) for p in book['pages'] for b in p['blocks'])
    summary = dict(title=book['title'], revision=book['revision'], pages=len(book['pages']), annotations=count)
    illustrated = [p for p in book['pages'] if p.get('image')]
    summary.update(images=len(illustrated),
                   unlocated=sum(not b.get('regions') for p in illustrated for b in p['blocks']))
    if args.action == 'inspect' and (args.page is not None or args.export_image):
        summary['page'] = inspect_page(book, args.page, args.export_image)
    if args.action in ('create','append'):
        summary.update(added=added, skipped=skipped)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    try:
        main()
    except (OSError, TypeError, ValueError, KeyError, AttributeError) as exc:
        sys.exit('PenMind Lite · ' + str(exc))
