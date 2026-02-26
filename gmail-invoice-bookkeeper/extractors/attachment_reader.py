import base64
import io
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET


def _try_pdf_text(data: bytes) -> str:
    try:
        from pypdf import PdfReader
    except Exception:
        return ''
    try:
        reader = PdfReader(io.BytesIO(data))
        return '\n'.join([(p.extract_text() or '') for p in reader.pages]).strip()
    except Exception:
        return ''


def _try_image_ocr(data: bytes) -> str:
    try:
        import pytesseract
        from PIL import Image
    except Exception:
        return ''
    try:
        img = Image.open(io.BytesIO(data)).convert('L')
        return pytesseract.image_to_string(img, lang='deu+eng').strip()
    except Exception:
        return ''


def _try_pdf_ocr_pdftoppm(data: bytes, max_pages: int = 2, dpi: int = 150) -> str:
    """Low-resource PDF OCR fallback using pdftoppm + pytesseract.
    Fails gracefully if dependencies are unavailable.
    """
    if not shutil.which('pdftoppm'):
        return ''

    try:
        import pytesseract
        from PIL import Image
    except Exception:
        return ''

    try:
        with tempfile.TemporaryDirectory(prefix='ocr_pdf_') as td:
            pdf_path = f'{td}/in.pdf'
            with open(pdf_path, 'wb') as f:
                f.write(data)

            # Render first N pages only, grayscale for lower memory.
            cmd = [
                'pdftoppm',
                '-f', '1',
                '-l', str(max(1, int(max_pages))),
                '-r', str(max(72, int(dpi))),
                '-gray',
                '-png',
                pdf_path,
                f'{td}/page',
            ]
            subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

            out = []
            for i in range(1, max(1, int(max_pages)) + 1):
                img_path = f'{td}/page-{i}.png'
                try:
                    with Image.open(img_path) as img:
                        txt = pytesseract.image_to_string(img, lang='deu+eng').strip()
                        if txt:
                            out.append(txt)
                except Exception:
                    continue

            return '\n\n'.join(out).strip()
    except Exception:
        return ''


def decode_attachment_data(body):
    raw = body.get('data', '')
    if not raw:
        return b''
    raw = raw.replace('-', '+').replace('_', '/')
    pad = len(raw) % 4
    if pad:
        raw += '=' * (4 - pad)
    return base64.b64decode(raw)


def extract_text_from_attachment(filename: str, data: bytes, ocr_config: dict | None = None) -> str:
    name = (filename or '').lower()
    ocr_config = ocr_config or {}

    if name.endswith('.pdf'):
        text = _try_pdf_text(data)
        if text:
            return text
        if ocr_config.get('enabled', True):
            return _try_pdf_ocr_pdftoppm(
                data,
                max_pages=ocr_config.get('max_pages', 2),
                dpi=ocr_config.get('dpi', 150),
            )
        return ''

    if name.endswith(('.txt', '.csv')):
        for enc in ('utf-8', 'latin-1'):
            try:
                return data.decode(enc)
            except Exception:
                continue
        return ''

    if name.endswith('.xml'):
        try:
            root = ET.fromstring(data)
            return ' '.join([t.strip() for t in root.itertext() if t and t.strip()])
        except Exception:
            return ''

    if name.endswith(('.jpg', '.jpeg', '.png', '.webp')):
        return _try_image_ocr(data)

    if name.endswith('.zip'):
        out = []
        try:
            with zipfile.ZipFile(io.BytesIO(data), 'r') as zf:
                for zname in zf.namelist()[:10]:
                    with zf.open(zname) as f:
                        zbytes = f.read()
                    out.append(extract_text_from_attachment(zname, zbytes, ocr_config=ocr_config))
            return '\n\n'.join([x for x in out if x])
        except Exception:
            return ''

    return ''
