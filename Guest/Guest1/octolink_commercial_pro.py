"""Clean reconstruction of the OctoLink payload.

Readable names come from the earlier refactor; protocol-critical behavior is reconciled against the statically extracted payload. The original obfuscated files remain unchanged."""
import sys
import os
import time
import re
import json
import random
import shutil
import subprocess
import threading
import queue
import math
import base64
import hashlib
import webbrowser
from typing import Optional, Dict, Any, Tuple, List, Set
import requests
import urllib3
import warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings('ignore')
import pyperclip
from urllib.parse import urlparse, parse_qs, unquote, quote, urljoin
from bs4 import BeautifulSoup
from http.server import HTTPServer, BaseHTTPRequestHandler, ThreadingHTTPServer
import hmac
import socket
import urllib.parse
import urllib.request
try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    winsound = None
    HAS_WINSOUND = False
HAS_CLIPBOARD = True
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
    except Exception:
        pass
    try:
        import winreg
    except ImportError:
        winreg = None
    try:
        import msvcrt
    except ImportError:
        msvcrt = None
else:
    winreg = None
    msvcrt = None
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
REQUIRED_PACKAGES = {'requests': 'requests', 'cryptography': 'cryptography', 'pyperclip': 'pyperclip', 'bs4': 'beautifulsoup4'}

def _ensure_dependencies():
    missing_packages = []
    for module_name, package_name in REQUIRED_PACKAGES.items():
        try:
            __import__(module_name)
        except ImportError:
            missing_packages.append(package_name)
    if not missing_packages:
        return
    print(f"\n[📦 HỆ THỐNG] Đang khởi tạo môi trường thực thi và cài đặt thư viện ({', '.join(missing_packages)})...")
    try:
        subprocess.check_call([sys.executable, '-m', 'pip', 'install', *missing_packages, '--quiet', '--no-warn-script-location'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        print('[✅ HỆ THỐNG] Khởi tạo môi trường hoàn tất!\n')
    except Exception as error:
        if 'com.termux' in os.environ.get('PREFIX', '') or os.path.exists('/data/data/com.termux'):
            print('[!] Mẹo trên Termux: Nếu pip lỗi cryptography, bạn hãy chạy lệnh:')
            print('    pkg install python-cryptography -y')
        else:
            print(f'[❌ HỆ THỐNG] Lỗi cài thư viện tự động ({error}).')

def set_network_mode(use_proxy: bool=False):
    try:
        import urllib3.util.connection as urllib3_connection
        urllib3_connection.allowed_gai_family = lambda: socket.AF_UNSPEC
    except Exception:
        pass
set_network_mode(use_proxy=False)
CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))

def get_domain_source_mode() -> str:
    try:
        candidates = [
            os.path.join(os.path.dirname(os.path.abspath(__file__)), 'domain_source_mode.txt'),
            os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'domain_source_mode.txt'),
            os.path.join(os.getcwd(), 'domain_source_mode.txt'),
            os.path.join(os.getcwd(), 'Guest', 'domain_source_mode.txt'),
        ]
        for p in candidates:
            if os.path.exists(p):
                with open(p, 'r', encoding='utf-8') as f:
                    val = f.read().strip().lower()
                    if val in ('github', 'ocr'):
                        return val
    except Exception:
        pass
    return 'ocr'
GITHUB_TOKEN = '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'
GITHUB_REPO = 'ngtrung729301-rgb/cakem'
GITHUB_FILE = 'link.json'
_github_cache = None
_github_cache_time = 0
_github_cache_updating = False

# GitHub Extension Repo (lấy từ Exten+Domain)
GITHUB_EXTENSION_TOKEN = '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'
GITHUB_EXTENSION_REPO = 'ngtrung729301-rgb/aidhisodanidsnds'
GITHUB_EXTENSION_FILE = 'link.json'

_GITHUB_HTTP_SESSION = None

def _github_http_session():
    global _GITHUB_HTTP_SESSION
    if _GITHUB_HTTP_SESSION is None:
        try:
            _GITHUB_HTTP_SESSION = requests.Session()
            _GITHUB_HTTP_SESSION.headers.update({'User-Agent': 'Mozilla/5.0'})
        except Exception:
            _GITHUB_HTTP_SESSION = None
    return _GITHUB_HTTP_SESSION

def _github_download_json(repo: str, file_name: str, token: str):
    """Tải link.json ưu tiên Contents API trước (fresh, cache ~60s, có token),
    fallback về raw.githubusercontent (CDN cache ~5 phút) nếu API lỗi.
    Trả về dict JSON hoặc None."""
    try:
        url = f'https://api.github.com/repos/{repo}/contents/{file_name}'
        headers = {'Authorization': f'token {token}', 'Accept': 'application/vnd.github.v3+json', 'User-Agent': 'Mozilla/5.0'}
        req = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(req, timeout=10) as resp:
            d = json.loads(resp.read().decode())
            c = base64.b64decode(d['content']).decode('utf-8')
            return json.loads(c)
    except Exception:
        pass
    try:
        sess = _github_http_session()
        url = f'https://raw.githubusercontent.com/{repo}/HEAD/{file_name}'
        headers = {'Authorization': f'token {token}'}
        resp = sess.get(url, headers=headers, timeout=10) if sess is not None else requests.get(url, headers=headers, timeout=10)
        if resp.status_code == 200:
            return resp.json()
    except Exception:
        pass
    return None

def get_all_github_redirects(force_refresh: bool = False) -> dict:
    global _github_cache, _github_cache_time, _github_cache_updating
    now = time.time()
    if not force_refresh and _github_cache is not None:
        if now - _github_cache_time < 120:
            return _github_cache
        if not _github_cache_updating:
            _github_cache_updating = True
            def _async_refresh():
                global _github_cache, _github_cache_time, _github_cache_updating
                try:
                    data = _github_download_json(GITHUB_REPO, GITHUB_FILE, GITHUB_TOKEN)
                    if data is not None:
                        _github_cache = data.get('redirects', {})
                        _github_cache_time = time.time()
                except Exception:
                    pass
                finally:
                    _github_cache_updating = False
            threading.Thread(target=_async_refresh, daemon=True).start()
        return _github_cache
    try:
        data = _github_download_json(GITHUB_REPO, GITHUB_FILE, GITHUB_TOKEN)
        if data is not None:
            _github_cache = data.get('redirects', {})
            _github_cache_time = now
            return _github_cache
    except Exception:
        pass
    if _github_cache is not None:
        return _github_cache
    return {}

def clean_mojibake(text: str) -> str:
    if not isinstance(text, str):
        return text
    cur = text
    for _ in range(4):
        try:
            if any(k in cur for k in ['Ã', 'Â', 'Ä', 'Æ', 'áº', 'á»']):
                nxt = cur.encode('latin1').decode('utf-8')
                cur = nxt
            else:
                break
        except Exception:
            break
    return cur.strip()


def parse_task_sponsor_data(raw_data) -> Tuple[Optional[str], str]:
    if isinstance(raw_data, dict):
        domain = clean_mojibake(raw_data.get('domain', ''))
        keyword = clean_mojibake(raw_data.get('keyword', ''))
        return (domain, keyword)
    if isinstance(raw_data, str):
        return (clean_mojibake(raw_data), '')
    return (None, '')

def find_sponsor_domain(task_url_or_id: str, silent: bool = False) -> Tuple[Optional[str], str]:
    if not task_url_or_id:
        return (None, '')
    match = re.search('/([0-9]+(?:-[0-9]+)?)', str(task_url_or_id))
    task_id = match.group(1) if match else str(task_url_or_id).strip()
    
    # LUÔN LUÔN ĐỌC TỪ REPO GITHUB (KHÔNG ĐỌC TỪ FILE LOCAL SPONSOR NỮA)
    # force_refresh=True: bỏ qua cache 120s vì scanner vừa PUT data mới lên GitHub
    redirects = get_all_github_redirects(force_refresh=True)
    if task_id in redirects:
        domain, keyword = parse_task_sponsor_data(redirects[task_id])
        keyword_note = f', Từ khóa: [{C.YELLOW}{keyword}{C.GREEN}]' if keyword else ''
        if not silent:
            print(f'  {C.GREEN}[✓] TÌM THẤY TRÊN GITHUB REPO:{C.RESET} Task [{task_id}] -> Domain: [{domain}]{keyword_note}')
        return (domain, keyword)

    # Thử lấy mới nhất từ GitHub nếu chưa thấy
    redirects = get_all_github_redirects(force_refresh=True)
    if task_id in redirects:
        domain, keyword = parse_task_sponsor_data(redirects[task_id])
        keyword_note = f', Từ khóa: [{C.YELLOW}{keyword}{C.GREEN}]' if keyword else ''
        if not silent:
            print(f'  {C.GREEN}[✓] TÌM THẤY TRÊN GITHUB REPO (MỚI ĐỒNG BỘ):{C.RESET} Task [{task_id}] -> Domain: [{domain}]{keyword_note}')
        return (domain, keyword)

    if not silent:
        print(f'  {C.YELLOW}[!] Chưa lưu Task ID [{task_id}] trên GitHub repo.{C.RESET}')
    return (None, '')

def sync_new_task_to_github(task_id: str, domain: str, keyword: str=''):
    stored_value = {'domain': domain, 'keyword': keyword} if keyword else domain
    global _github_cache
    if _github_cache is not None:
        _github_cache[task_id] = stored_value
    # 1. Đồng bộ lên GitHub Bypass Repo
    url = f'https://api.github.com/repos/{GITHUB_REPO}/contents/{GITHUB_FILE}'
    headers = {'Authorization': f'token {GITHUB_TOKEN}', 'Accept': 'application/vnd.github.v3+json', 'User-Agent': 'Mozilla/5.0'}
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=10) as response:
            data = json.loads(response.read().decode())
            sha = data['sha']
            content = json.loads(base64.b64decode(data['content']).decode('utf-8'))
        content.setdefault('redirects', {})[task_id] = stored_value
        encoded_content = base64.b64encode(json.dumps(content, indent=2, ensure_ascii=False).encode('utf-8')).decode('ascii')
        payload = json.dumps({'message': f'Auto Sync: Task {task_id} -> {domain} (kw: {keyword})', 'content': encoded_content, 'sha': sha}).encode('utf-8')
        request = urllib.request.Request(url, data=payload, headers=headers, method='PUT')
        with urllib.request.urlopen(request, timeout=10) as response:
            pass
    except Exception:
        pass

_LAZY_OCR_ENGINE = None
_TASK_DOMAIN_CACHE = {}
_OCR_VERIFIED_TASKS = set()
_GITHUB_VERIFY_PENDING = set()
_GITHUB_VERIFIED_CONFIG = {}

def _get_ocr_engine_lazy():
    global _LAZY_OCR_ENGINE
    if _LAZY_OCR_ENGINE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _LAZY_OCR_ENGINE = RapidOCR(use_angle_cls=False)
        except Exception:
            _LAZY_OCR_ENGINE = None
    return _LAZY_OCR_ENGINE

_get_ocr_engine = _get_ocr_engine_lazy

def _prewarm_ocr_engine_bg():
    """Khởi động nạp trước model OCR vào RAM và biên dịch trước đồ thị ONNX trong luồng ngầm để khi gặp nhiệm vụ giải mã tức thì 0.0s"""
    try:
        eng = _get_ocr_engine_lazy()
        if eng:
            import numpy as np
            dummy = np.zeros((64, 128, 3), dtype=np.uint8)
            eng(dummy)
    except Exception:
        pass
threading.Thread(target=_prewarm_ocr_engine_bg, daemon=True).start()

def _optimize_img_for_ocr(cv_img):
    """Giảm độ phân giải ảnh quá khổ về kích thước chuẩn ~800p giúp OCR nhanh gấp 4-5 lần mà chữ vẫn cực nét"""
    try:
        import cv2
        h, w = cv_img.shape[:2]
        max_dim = max(h, w)
        if max_dim > 800:
            scale = 800.0 / max_dim
            new_w = int(w * scale)
            new_h = int(h * scale)
            return cv2.resize(cv_img, (new_w, new_h), interpolation=cv2.INTER_AREA)
    except Exception:
        pass
    return cv_img

def _detect_red_box_or_full(cv_img):
    try:
        import cv2, numpy as np
        hsv = cv2.cvtColor(cv_img, cv2.COLOR_BGR2HSV)
        mask1 = cv2.inRange(hsv, np.array([0, 70, 70]), np.array([12, 255, 255]))
        mask2 = cv2.inRange(hsv, np.array([155, 70, 70]), np.array([180, 255, 255]))
        mask = mask1 | mask2
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        boxes = []
        for cnt in contours:
            x, y, w, h = cv2.boundingRect(cnt)
            if w > 80 and h > 35:
                boxes.append((x, y, w, h, w * h))
        if boxes:
            boxes.sort(key=lambda b: b[4], reverse=True)
            x, y, w, h, _ = boxes[0]
            # Mở rộng nhẹ ra ngoài 4px thay vì cắt vào trong để không bao giờ bị lẹm mất chữ cái đầu 'm.'
            y1 = max(0, y - 4)
            y2 = min(cv_img.shape[0], y + h + 4)
            x1 = max(0, x - 4)
            x2 = min(cv_img.shape[1], x + w + 4)
            return cv_img[y1:y2, x1:x2]
    except Exception:
        pass
    return cv_img

_detect_and_crop_red_box_task = _detect_red_box_or_full

def _extract_domain_from_text(lines):
    ignore_domains = {'google.com', 'google.com.vn', 'linkhuongdan.online', 'webflow.com', 'gravatar.com'}
    candidates = []

    full_text = " ".join(lines).lower()

    # Bắt trực tiếp link http/https
    for m in re.finditer(r'https?://(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})', full_text):
        dom = m.group(1).rstrip('.')
        if dom not in ignore_domains:
            candidates.append(dom)

    # Ghép tiền tố m. bị cách bởi khoảng trắng (ví dụ OCR nhận "m. capitolbet100.com" hoặc "m . capitolbet100.com")
    clean_unified = re.sub(r'\bm\s*\.\s*', 'm.', full_text)
    for m in re.finditer(r'\b(m\.[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:io|com|net|org|me|xyz|vn|com\.vn|vip|top|club|site|app|cc|bet|live|online|vin))\b', clean_unified):
        dom = m.group(1).rstrip('.')
        if dom not in ignore_domains:
            candidates.append(dom)

    for line in lines:
        clean = line.strip().lower()
        clean = re.sub(r'\bm\s*\.\s*', 'm.', clean)
        for w in clean.split():
            w = w.strip('.,()[]{}:;*')
            if re.match(r'^[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:io|com|net|org|me|xyz|vn|com\.vn|vip|top|club|site|app|cc|bet|live|online|vin)$', w):
                if w not in ignore_domains:
                    candidates.append(w)

    # Ưu tiên tuyệt đối tên miền di động có tiền tố 'm.' (ví dụ: m.capitolbet100.com)
    m_candidates = [c for c in candidates if c.startswith('m.')]
    if m_candidates:
        return m_candidates[0]
    return candidates[0] if candidates else ""

_extract_domain_from_ocr_lines = _extract_domain_from_text

_RECENT_OCR_SYNCED = {}
_ACTIVE_OCR_SYNC_TASKS = set()
_ACTIVE_OCR_SYNC_LOCK = threading.Lock()

def scan_task_ocr_directly(task_id: str, verbose: bool = True) -> tuple:
    """
    Quet OCR truc tiep tu linkhuongdan.online/{clean_id}/?qq=complete.
    Tra ve (clean_domain, ocr_kw) neu thanh cong, hoac (None, '') neu that bai.
    """
    clean_id = str(task_id).strip('/')
    if not clean_id or clean_id in ('-', '819', 'None'):
        return (None, '')
    url = f"https://linkhuongdan.online/{clean_id}/?qq=complete"
    if verbose:
        print(''.join(('  ', format(C.CYAN, ''), '[OCR] Đang quét OCR siêu tốc cho mã #', format(clean_id, ''), ' trên linkhuongdan.online...', format(C.RESET, ''))))
        sys.stdout.flush()

    ocr_domain = None
    ocr_kw = ''

    try:
        import requests, cv2, numpy as np
        from bs4 import BeautifulSoup

        headers = {
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
        }
        resp = requests.get(url, headers=headers, timeout=8)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            copy_span = soup.find('span', attrs={'data-ctc-copy': True})
            if copy_span:
                ocr_kw = copy_span.get('data-ctc-copy', '').strip()
            if not ocr_kw:
                ctc_inline = soup.find('span', id=re.compile(r'^ctc-inline-'))
                if ctc_inline:
                    ocr_kw = ctc_inline.text.strip()
            
            target_img_url = None
            for img in soup.find_all('img'):
                src = img.get('src') or img.get('data-src') or ''
                if 'photo_' in src or (('wp-content/uploads' in src) and not any(x in src for x in ['step1', 'step2', 'step3', '4step', 'trang-google', 'google'])):
                    target_img_url = src
                    break
            if target_img_url:
                img_resp = requests.get(target_img_url, headers=headers, timeout=8)
                if img_resp.status_code == 200:
                    img_arr = np.frombuffer(img_resp.content, np.uint8)
                    cv_img = cv2.imdecode(img_arr, cv2.IMREAD_COLOR)
                    if cv_img is not None:
                        ocr_img = _detect_red_box_or_full(cv_img)
                        ocr_rgb = cv2.cvtColor(ocr_img, cv2.COLOR_BGR2RGB)
                        engine = _get_ocr_engine_lazy()
                        if engine:
                            res_ocr, _ = engine(ocr_rgb)
                            if res_ocr:
                                lines = [item[1] for item in res_ocr]
                                cand_dom = _extract_domain_from_text(lines)
                                if not cand_dom and ocr_img is not cv_img:
                                    res_full, _ = engine(cv2.cvtColor(_optimize_img_for_ocr(cv_img), cv2.COLOR_BGR2RGB))
                                    if res_full:
                                        cand_dom = _extract_domain_from_text([item[1] for item in res_full])
                                if cand_dom:
                                    ocr_domain = cand_dom
    except Exception as e_ocr:
        if verbose:
            print(''.join(('  ', format(C.YELLOW, ''), '[OCR] Lỗi quá trình quét OCR: ', str(e_ocr), format(C.RESET, ''))))
            sys.stdout.flush()

    if ocr_domain:
        return (ocr_domain.strip().lower(), ocr_kw)
    return (None, '')

def trigger_background_ocr_and_github_sync(task_id: str, force: bool = False):
    """
    CO CHE AN TOAN SONG SONG (Chay hoan toan tren background thread doc lap):
    Khi co link dich (bat ke che do nao, dac biet la khi dung che do GITHUB):
    1. Quet OCR truc tiep tu linkhuongdan.online de lay Domain va Key thuc te moi nhat.
    2. So sanh voi GitHub repo. Neu GitHub chua co hoac co sai lech/khac biet -> dong bo cap nhat ngay len GitHub.
    3. Toan bo tien trinh chay ngam trong luong doc lap, KHONG lam cham hay chan viec gui link sang CryptoLink hoac Userscript.
    """
    clean_id = str(task_id).strip('/')
    if not clean_id or clean_id in ('-', '819', 'None'):
        return

    # Neu da duoc xac thuc som (early check) hoac da kiem tra OCR roi thi bo qua khong quet lai
    if not force and clean_id in _OCR_VERIFIED_TASKS:
        return

    now = time.time()
    if not force and clean_id in _RECENT_OCR_SYNCED and (now - _RECENT_OCR_SYNCED[clean_id] < 60):
        return

    with _ACTIVE_OCR_SYNC_LOCK:
        if clean_id in _ACTIVE_OCR_SYNC_TASKS:
            return
        _ACTIVE_OCR_SYNC_TASKS.add(clean_id)

    _RECENT_OCR_SYNCED[clean_id] = now

    def _worker():
        try:
            def _log(msg):
                try:
                    print(f"  {msg}")
                    sys.stdout.flush()
                except Exception:
                    pass

            try:
                _log(f"[🔄 An toàn ngầm] Bắt đầu quét OCR từ linkhuongdan.online cho Task #{clean_id}...")
                clean_dom, ocr_kw = scan_task_ocr_directly(clean_id, verbose=False)
                if not clean_dom:
                    _log(f"[⚠️ An toàn ngầm] Task #{clean_id}: Không trích xuất được Domain từ OCR bài viết.")
                    return

                # Cap nhat cache cuc bo & danh dau da xac thuc
                _TASK_DOMAIN_CACHE[clean_id] = (clean_dom, ocr_kw)
                _OCR_VERIFIED_TASKS.add(clean_id)

                # Quét OCR xong là tự động cập nhật ngay lên GitHub (không cần kiểm tra so sánh)
                _log(f"[🔄 An toàn ngầm] Đồng bộ Task #{clean_id} (OCR: {clean_dom} | Key: {ocr_kw or 'Không'}) lên GitHub...")
                sync_new_task_to_github(clean_id, clean_dom, keyword=ocr_kw)
                _log(f"[✓ An toàn ngầm] Đã cập nhật xong GitHub cho Task #{clean_id}!")
            except Exception as e:
                _log(f"[⚠️ An toàn ngầm] Lỗi đồng bộ Task #{clean_id}: {e}")
        finally:
            with _ACTIVE_OCR_SYNC_LOCK:
                _ACTIVE_OCR_SYNC_TASKS.discard(clean_id)

    threading.Thread(target=_worker, daemon=True).start()

def get_task_domain_and_keyword_ocr_first(task_id: str, engine=None) -> tuple:
    """
    XỬ LÝ ĐỌC DOMAIN & KEYWORD THEO CHẾ ĐỘ:
    - Chế độ 'github':
        1. Đọc cấu hình từ GitHub repo trước (find_sponsor_domain).
        2. Nếu tìm thấy: trả về ngay (clean_domain, gh_keyword) để TIẾN HÀNH GIẢI LUÔN không cần chờ OCR!
        3. ĐỒNG THỜI khởi động luồng ngầm OCR kiểm tra sớm song song:
           - Nếu OCR phát hiện Domain hoặc Key thực tế khác với GitHub:
             ➜ Dừng ngay tiến trình giải dở dang, cập nhật GitHub mới, xóa khỏi blacklist và quay lại nhận link Cryptolink mới!
        4. Nếu mã chưa có trên GitHub: tự động chuyển sang quét OCR trên linkhuongdan.online và đồng bộ lên GitHub.
    - Chế độ 'ocr' (mặc định):
        1. Quét OCR trực tiếp từ linkhuongdan.online/{task_id}/?qq=complete (luôn quét mới, không dùng cache cũ).
        2. Nếu OCR thành công: Trả về (clean_domain, ocr_kw) giải link ngay, ngầm đồng bộ lên GitHub trong background thread.
        3. Nếu OCR thất bại: Đọc dữ liệu dự phòng từ GitHub repo.
    """
    clean_id = str(task_id).strip('/')
    mode = get_domain_source_mode()

    def _norm(s):
        if not s:
            return ""
        return re.sub(r'^https?://', '', str(s).strip().lower()).rstrip('/')

    if mode == 'github':
        target_d = None
        target_k = ''
        # Không dùng _TASK_DOMAIN_CACHE ở đây: scanner có thể vừa cập nhật domain/key
        # mới lên GitHub -> cache cũ khiến nhiệm vụ đầu sau quét vẫn giải bằng miền cũ.
        # Luôn fetch GitHub mới nhất (find_sponsor_domain đã force_refresh).
        print(''.join(('  ', format(C.CYAN, ''), '[🌐 GITHUB] Đang đọc cấu hình cho mã #', format(clean_id, ''), ' từ GitHub repo...', format(C.RESET, ''))))
        sys.stdout.flush()
        gh_domain, gh_keyword = find_sponsor_domain(clean_id, silent=True)
        if gh_domain:
            target_d = gh_domain.strip().lower()
            target_k = gh_keyword
            _TASK_DOMAIN_CACHE[clean_id] = (target_d, target_k)
            print(''.join(('  ', format(C.CYAN, ''), '[🌐 GITHUB] LẤY ĐƯỢC CẤU HÌNH:\n', format(C.RESET, ''), 'Domain=[', format(C.BOLD + C.GREEN, ''), format(target_d, ''), format(C.RESET, ''), ']\nKey   =[', format(C.BOLD + C.GREEN, ''), format(target_k or 'Không', ''), format(C.RESET, ''), ']\n', format(C.YELLOW, ''), '➜ TIẾN HÀNH GIẢI NGAY!', format(C.RESET, ''))))
            sys.stdout.flush()
        else:
            print(''.join(('  ', format(C.YELLOW, ''), '[🌐 GITHUB] Mã #', str(clean_id), ' chưa có trên GitHub repo ➜ Tự động chuyển sang quét OCR...', format(C.RESET, ''))))
            sys.stdout.flush()

        if target_d:
            # Luồng kiểm tra sớm song song: Quét OCR ngay khi bắt đầu giải để kiểm tra lệch cấu hình GitHub
            def _early_bg_ocr_check(cid=clean_id, cur_d=target_d, cur_k=target_k, eng=engine):
                _GITHUB_VERIFY_PENDING.add(cid)
                try:
                    ocr_d, ocr_k = scan_task_ocr_directly(cid, verbose=False)
                    if not ocr_d:
                        return

                    def _norm_cmp(s):
                        if not s:
                            return ""
                        return re.sub(r'^https?://', '', str(s).strip().lower()).rstrip('/')

                    norm_ocr_d = _norm_cmp(ocr_d)
                    norm_cur_d = _norm_cmp(cur_d)
                    norm_ocr_k = (ocr_k or '').strip().lower()
                    norm_cur_k = (cur_k or '').strip().lower()

                    is_diff = (norm_ocr_d != norm_cur_d) or (norm_ocr_k != norm_cur_k)
                    _GITHUB_VERIFIED_CONFIG[cid] = (ocr_d, ocr_k)
                    if is_diff:
                        print(''.join(('\n  ', format(C.YELLOW, ''), format(C.BOLD, ''), '[⚠️ PHÁT HIỆN LỆCH CẤU HÌNH GITHUB] Task #', format(cid, ''), ':', format(C.RESET, ''))))
                        print(''.join(('     • GitHub (Cũ): Domain=[', format(cur_d, ''), '] | Key=[', format(cur_k or 'Không', ''), ']')))
                        print(''.join(('     • OCR (Mới)  : Domain=[', format(C.GREEN, ''), format(ocr_d, ''), format(C.RESET, ''), '] | Key=[', format(C.GREEN, ''), format(ocr_k or 'Không', ''), format(C.RESET, ''), ']')))
                        print(''.join(('  ', format(C.RED, ''), format(C.BOLD, ''), '[🛑 DỪNG GIẢI MÃ]', format(C.RESET, ''), ' Lập tức dừng tiến trình giải hiện tại do cấu hình GitHub bị sai lệch!')))
                        print(''.join(('  ', format(C.CYAN, ''), '[🔄 ĐỒNG BỘ GITHUB]', format(C.RESET, ''), ' Đang cập nhật Domain & Key mới từ OCR lên GitHub...')))
                        sys.stdout.flush()

                        # 1. Cập nhật cache local & đồng bộ ngay lên GitHub
                        _TASK_DOMAIN_CACHE[cid] = (ocr_d, ocr_k)
                        _OCR_VERIFIED_TASKS.add(cid)
                        sync_new_task_to_github(cid, ocr_d, keyword=ocr_k)
                        print(''.join(('  ', format(C.GREEN, ''), '[✓ ĐỒNG BỘ GITHUB] Đã cập nhật xong cấu hình mới lên GitHub cho Task #', format(cid, ''), '!', format(C.RESET, ''))))
                        sys.stdout.flush()

                        # 2. Báo hiệu cho engine dừng giải ngay
                        if eng:
                            eng.abort_solve = True
                            eng.mismatch_aborted = True
                            eng.mismatch_task_id = cid
                            try:
                                eng.remove_task_from_blacklist(cid)
                            except Exception:
                                pass
                    else:
                        _OCR_VERIFIED_TASKS.add(cid)
                        if eng:
                            try:
                                eng.remove_task_from_blacklist(cid)
                            except Exception:
                                pass
                except Exception:
                    pass
                finally:
                    _GITHUB_VERIFY_PENDING.discard(cid)

            if clean_id not in _OCR_VERIFIED_TASKS:
                threading.Thread(target=_early_bg_ocr_check, daemon=True).start()
            return (target_d, target_k)

    # 1. Thử quét OCR trực tiếp từ linkhuongdan.online
    print(''.join(('  ', format(C.CYAN, ''), '[🛡️ OCR] Đang quét OCR cho mã #', format(clean_id, ''), ' trên linkhuongdan.online...', format(C.RESET, ''))))
    sys.stdout.flush()
    ocr_domain, ocr_kw = scan_task_ocr_directly(clean_id, verbose=True)

    if ocr_domain:
        clean_domain = _norm(ocr_domain)
        _TASK_DOMAIN_CACHE[clean_id] = (clean_domain, ocr_kw)
        print(''.join(('  ', format(C.CYAN, ''), '[🛡️ OCR] LẤY ĐƯỢC CẤU HÌNH:\n', format(C.RESET, ''), 'Domain=[', format(C.BOLD + C.GREEN, ''), format(clean_domain, ''), format(C.RESET, ''), ']\nKey   =[', format(C.BOLD + C.GREEN, ''), format(ocr_kw or 'Không', ''), format(C.RESET, ''), ']\n', format(C.YELLOW, ''), '➜ TIẾN HÀNH GIẢI NGAY!', format(C.RESET, ''))))
        sys.stdout.flush()

        # Luồng ngầm song song: Quét OCR xong là tự động cập nhật ngay lên GitHub (không cần kiểm tra so sánh)
        def _bg_sync_ocr():
            try:
                print(f"  [🔄 An toàn ngầm] Đồng bộ Task #{clean_id} (OCR: {clean_domain} | Key: {ocr_kw or 'Không'}) lên GitHub...")
                sys.stdout.flush()
                sync_new_task_to_github(clean_id, clean_domain, keyword=ocr_kw)
                print(f"  [✓ An toàn ngầm] Đã cập nhật xong GitHub cho Task #{clean_id}!")
                sys.stdout.flush()
            except Exception:
                pass
        threading.Thread(target=_bg_sync_ocr, daemon=True).start()
        return (clean_domain, ocr_kw)

    # 2. Nếu OCR thất bại -> Đọc dữ liệu dự phòng từ GitHub repo
    print(''.join(('  ', format(C.YELLOW, ''), '[🛡️ OCR] Không trích xuất được từ OCR ➜ Đọc dữ liệu dự phòng từ GitHub repo...', format(C.RESET, ''))))
    sys.stdout.flush()
    gh_domain, gh_keyword = find_sponsor_domain(clean_id, silent=True)
    if gh_domain:
        print(''.join(('  ', format(C.CYAN, ''), '[🌐 GITHUB DỰ PHÒNG] LẤY ĐƯỢC CẤU HÌNH:\n', format(C.RESET, ''), 'Domain=[', format(C.BOLD + C.GREEN, ''), format(gh_domain, ''), format(C.RESET, ''), ']\nKey   =[', format(C.BOLD + C.GREEN, ''), format(gh_keyword or 'Không', ''), format(C.RESET, ''), ']\n', format(C.YELLOW, ''), '➜ TIẾN HÀNH GIẢI NGAY!', format(C.RESET, ''))))
        sys.stdout.flush()
        return (gh_domain, gh_keyword)
    return (None, '')

def verify_and_sync_task_domain_ocr(task_id: str, gh_domain: str, gh_keyword: str) -> tuple:
    """Tương thích ngược: chuyển tiếp sang get_task_domain_and_keyword_ocr_first"""
    dom, kw = get_task_domain_and_keyword_ocr_first(task_id)
    return (True, dom or gh_domain, kw or gh_keyword)
RSA_PUBLIC_PEM = b'-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAmFpPEcY7GCHH6HeEunwa\ntCrjHPVWOJN0aQQlgetQ3iZkIHZOGeeUJIErykuXx7QsUIWgDau9xMAjZUTRUWJv\nZ/P3Ds4JYnT+QOGQVefmjeu4l28VIZnWsiAhQt6NOrwcD3rUoRQxHfCj6Kzx5Beu\n2pe2RAz1M7XqWmoVcOTmRESXnCtf2Mq8An284po5ukp1X5DC4Gi50cQRlJVIlVON\n84z1BJMBC2U7qfasHvcC/2IsrS465GveVIHvj0U3rtFTGiUXCFjYA21+SmMbUaFm\nOKErEiGmXQ83LGF2Ge6izyyOJhhaTNqIIawkCKlR0b8sdfmZtsHNxsZ0FZnr69Ro\n7QIDAQAB\n-----END PUBLIC KEY-----'

class C:
    RESET = '\x1b[0m'
    BOLD = '\x1b[1m'
    DIM = '\x1b[2m'
    ITALIC = '\x1b[3m'
    UNDERLINE = '\x1b[4m'
    UNDER = '\x1b[4m'
    RED = '\x1b[91m'
    GREEN = '\x1b[92m'
    YELLOW = '\x1b[93m'
    BLUE = '\x1b[94m'
    MAGENTA = '\x1b[95m'
    CYAN = '\x1b[96m'
    WHITE = '\x1b[97m'
    GRAY = '\x1b[90m'

def get_current_machine_ip():
    try:
        r = requests.get('https://api64.ipify.org?format=json', timeout=4)
        ip = r.json().get('ip', '')
        if ip:
            return ip
    except Exception:
        pass
    return 'Không xác định'

def get_machine_hwid() -> str:
    if winreg is not None and sys.platform == 'win32':
        try:
            key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, 'SOFTWARE\\Microsoft\\Cryptography')
            machine_guid, _ = winreg.QueryValueEx(key, 'MachineGuid')
            digest = hashlib.sha256(machine_guid.encode('utf-8')).hexdigest().upper()
            return f'{digest[:4]}-{digest[4:8]}-{digest[8:12]}-{digest[12:16]}'
        except Exception:
            pass
    hwid_file = os.path.expanduser('~/.octolink_hwid')
    if os.path.exists(hwid_file):
        try:
            with open(hwid_file, 'r', encoding='utf-8') as file:
                stored_hwid = file.read().strip()
                if stored_hwid:
                    return stored_hwid
        except Exception:
            pass
    material = ''
    for source_path in ('/etc/machine-id', '/proc/sys/kernel/random/boot_id', '/system/build.prop'):
        if os.path.exists(source_path):
            try:
                with open(source_path, 'r', errors='ignore') as file:
                    material += file.read(256)
            except Exception:
                pass
    if not material:
        uname = os.uname()
        material = f'{uname.nodename}-{uname.machine}-{time.time()}'
    digest = hashlib.sha256(material.encode('utf-8')).hexdigest().upper()
    hwid = f'{digest[:4]}-{digest[4:8]}-{digest[8:12]}-{digest[12:16]}'
    try:
        with open(hwid_file, 'w', encoding='utf-8') as file:
            file.write(hwid)
    except Exception:
        pass
    return hwid

def clear_screen():
    if sys.platform == 'win32':
        os.system('cls')
    else:
        os.system('clear')

def get_visual_width(s: str) -> int:
    s_clean = re.sub('\\x1b\\[[0-9;]*[a-zA-Z]', '', s)
    w = 0
    for ch in s_clean:
        if ch == '️':
            continue
        cp = ord(ch)
        if 127744 <= cp <= 129535 or 9728 <= cp <= 9983 or 9984 <= cp <= 10175:
            w += 2
        elif ch in ('⚡', '💎', '🔑', '🛡'):
            w += 2
        else:
            w += 1
    return w

def render_banner(hwid: str):
    clear_screen()
    ip = get_current_machine_ip()
    ip_badge = f'{C.GREEN}{C.BOLD}{ip}{C.RESET}' if ip != 'Không xác định' else f'{C.RED}{C.BOLD}Không thể kết nối{C.RESET}'
    W_box = 99
    border_top = f"{C.CYAN}╭{'─' * W_box}╮{C.RESET}"
    border_bot = f"{C.CYAN}╰{'─' * W_box}╯{C.RESET}"
    line_div = f"{C.CYAN}├{'─' * W_box}┤{C.RESET}"

    def print_box_row(content: str):
        vis = get_visual_width(content)
        pad = max(0, W_box - vis)
        print(f"{C.CYAN}│{C.RESET}{content}{' ' * pad}{C.CYAN}│{C.RESET}")
    ascii_art = ['   ██████╗  ██████╗████████╗ ██████╗ ██╗     ██╗███╗   ██╗██╗  ██╗    ██████╗ ██████╗  ██████╗ ', '  ██╔═══██╗██╔════╝╚══██╔══╝██╔═══██╗██║     ██║████╗  ██║██║ ██╔╝    ██╔══██╗██╔══██╗██╔═══██╗', '  ██║   ██║██║        ██║   ██║   ██║██║     ██║██╔██╗ ██║█████╔╝     ██████╔╝██████╔╝██║   ██║', '  ██║   ██║██║        ██║   ██║   ██║██║     ██║██║╚██╗██║██╔═██╗     ██╔═══╝ ██╔══██╗██║   ██║', '  ╚██████╔╝╚██████╗   ██║   ╚██████╔╝███████╗██║██║ ╚████║██║  ██╗    ██║     ██║  ██║╚██████╔╝', '   ╚═════╝  ╚═════╝   ╚═╝    ╚═════╝ ╚══════╝╚═╝╚═╝  ╚═══╝╚═╝  ╚═╝    ╚═╝     ╚═╝  ╚═╝ ╚═════╝ ']
    print(border_top)
    for row in ascii_art:
        print_box_row(f'{C.CYAN}{C.BOLD}{row}{C.RESET}')
    print_box_row(f'  {C.YELLOW}{C.BOLD}OCTOLINK COMMERCIAL ENTERPRISE EDITION v5.0 PRO{C.RESET}')
    print(line_div)
    os_name = 'Termux Android' if 'com.termux' in os.environ.get('PREFIX', '') or os.path.exists('/data/data/com.termux') else 'Windows' if sys.platform == 'win32' else 'Linux'
    print_box_row(f'  {C.YELLOW}⚡ PHIÊN BẢN{C.RESET}   : {C.WHITE}v5.0 ENTERPRISE PRO ({os_name} Edition){C.RESET}')
    print_box_row(f'  {C.GREEN}💎 BẢN QUYỀN{C.RESET}   : {C.GREEN}{C.BOLD}VIP LIFETIME LICENSE [ĐÃ KÍCH HOẠT VĨNH VIỄN]{C.RESET}')
    print_box_row(f'  {C.BLUE}🌐 KẾT NỐI MẠNG{C.RESET} : {ip_badge}')
    print_box_row(f'  {C.MAGENTA}🛡️ CÔNG NGHỆ{C.RESET}   : {C.WHITE}Pure HTTP Requests • Dynamic Sinusoidal Captcha • Zero Browser{C.RESET}')
    print(line_div)
    print_box_row(f'  {C.WHITE}{C.BOLD}HƯỚNG DẪN:{C.RESET} Dán link OctoLink và nhấn Enter (nhập {C.RED}{C.BOLD}exit{C.RESET} để thoát)')
    print(border_bot)
    print()

class DeviceProfileGenerator:
    PROFILES = [{'gpu_renderer': 'Mali-G720-Immortalis MC12', 'gpu_vendor': 'ARM', 'canvas_hash': '4a77bb8c5ea16a8b', 'webgl_hash': 'a85f3921', 'audio_hash': 'e18ce3d2', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.260 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '131.0.6778.260', 'major_version': 131, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '7a891bdd', 'set': 'f2eb67cd', 'cv': 'e18ce3d2', 'gl': 'a85f3921', 'fo': 'cb40032e', 'v': 1}, 'cores': 8, 'ram': 8}, {'gpu_renderer': 'Mali-G715-Immortalis MC11', 'gpu_vendor': 'ARM', 'canvas_hash': '5b88cc9d6fb27b9c', 'webgl_hash': 'b96e4832', 'audio_hash': 'f29df4e3', 'screen_raw': '412x892x24@2.625', 'screen_display': '412 x 892', 'nav_details': 'Linux aarch64|vi-VN|8|12', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; Pixel 8 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.6834.163 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '132.0.6834.163', 'major_version': 132, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '6b992cee', 'set': 'e3fa58de', 'cv': 'f29df4e3', 'gl': 'b96e4832', 'fo': 'dc50043f', 'v': 1}, 'cores': 8, 'ram': 12}, {'gpu_renderer': 'Adreno (TM) 750', 'gpu_vendor': 'Qualcomm', 'canvas_hash': '6c99dd0e7ac38cad', 'webgl_hash': 'c07f5943', 'audio_hash': 'a30ea5f4', 'screen_raw': '393x873x24@2.75', 'screen_display': '393 x 873', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; 23127PN0CG) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.6723.107 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '130.0.6723.107', 'major_version': 130, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '8c003dff', 'set': 'd4fb69ef', 'cv': 'a30ea5f4', 'gl': 'c07f5943', 'fo': 'ed60054a', 'v': 1}, 'cores': 8, 'ram': 8}]

    @classmethod
    def generate(cls):
        profile = random.choice(cls.PROFILES).copy()
        random_hash = hashlib.sha256(os.urandom(16)).hexdigest()
        canvas_hash = random_hash[:16]
        webgl_hash = random_hash[16:24]
        audio_hash = random_hash[24:32]
        patch_version = random.randint(80, 260)
        major_version = profile['major_version']
        browser_version = ''.join((format(major_version, ''), '.0.', format(random.randint(6700, 6850), ''), '.', format(patch_version, '')))
        profile['browser_version'] = browser_version
        profile['ua'] = re.sub('Chrome/\\d+\\.\\d+\\.\\d+\\.\\d+', ''.join(('Chrome/', format(browser_version, ''))), profile['ua'])
        device_fingerprint = {'fh': random_hash[4:12], 'set': random_hash[12:20], 'cv': audio_hash, 'gl': webgl_hash, 'fo': random_hash[20:28], 'v': 1}
        profile['device_fh'] = device_fingerprint
        visitor_material = '###'.join([canvas_hash, webgl_hash, profile['gpu_renderer'], profile['gpu_vendor'], audio_hash, profile['screen_raw'], profile['nav_details'], profile['tz_details'], random_hash])
        visitor_id = hashlib.sha256(visitor_material.encode('utf-8')).hexdigest()
        telemetry = {'visitorId': visitor_id, 'confidence': round(random.uniform(float.fromhex('0x1.f0a3d70a3d70ap-1'), float.fromhex('0x1.fae147ae147aep-1')), 2), 'trustScore': 100, 'lies': [], 'lieCount': 0, 'bot_bad': False, 'bot_good': False, 'tampering': False, 'anti_detect_browser': False, 'virtual_machine': False, 'incognito': False, 'webgl_renderer': profile['gpu_renderer'], 'webgl_vendor': profile['gpu_vendor'], 'canvas_hash': canvas_hash, 'screen': profile['screen_raw'], 'touch_points': profile.get('touch_points', 5), 'platform': profile.get('platform', 'Linux aarch64'), 'mobile': True, 'battery': round(random.uniform(float.fromhex('0x1.3333333333333p-1'), float.fromhex('0x1.f5c28f5c28f5cp-1')), 2), 'battery_charging': random.choice([True, False]), 'user_agent': profile['ua'], 'executionTimeMs': random.randint(30, 58), 'engine': 'DeviceShield-v4'}
        job_telemetry = {'screen': profile['screen_display'], 'browser': {'name': profile['browser_name'], 'version': profile['browser_version'], 'majorVersion': profile['major_version']}, 'os': {'name': profile.get('os_name', 'Android'), 'version': profile.get('os_version', '14')}, 'mobile': True, 'cookies': True, 'userscript': 0, 'userscript_score': 0, 'userscript_flags': '', 'gm_apis': {'universal': [], 'modern': [], 'tampermonkey': [], 'violentmonkey': [], 'greasemonkey': [], 'unsafeWindow': False, 'managerInfo': {}.get(30297), 'score': 0, 'flags': [], 'detected': False}, 'layered_userscript': {'nativeIntegrity': {'tampered': [], 'clean': True, 'score': 0}, 'scriptOrder': {'signals': [], 'score': 0}, 'sandbox': {'signals': [], 'score': 0}, 'css': {'count': 0, 'injected': [], 'score': 0}, 'timing': {}.get(18584), 'domWatcher': {'observer': {}, 'log': []}, 'score': 0, 'hard': False}, 'automation': 0, 'automation_score': 0, 'automation_flags': '', 'tamper': {'detected': False, 'score': 0, 'globals': {'gmInfo': False, 'gmRequest': False, 'unsafeWindow': False, 'cloneInto': False, 'exportFunction': False, 'browserRuntime': False, 'chromeRuntime': False, 'externalRuntime': False}, 'patched': {'fetch': False, 'appendChild': False, 'addEventListener': False, 'querySelector': False}, 'foundNames': [], 'globalKeys': [], 'extensionUrls': [], 'userscriptNodes': [], 'overlayCount': 0}, 'webdriver': 0, 'plugins': 0, 'languages': 1, 'hardware_concurrency': profile['cores'], 'device_memory': profile['ram'], 'touch_points': profile.get('touch_points', 5), 'outer_size': profile['screen_display'], 'device_fh': profile['device_fh'], 'creep_visitor': visitor_id, 'creep_fp': visitor_id, 'visitorId': visitor_id}
        return (visitor_id, profile['ua'], telemetry, job_telemetry, profile)

def clean_destination_url(url: Optional[str]) -> Optional[str]:
    if not url:
        return None
    cleaned = url.strip()
    cleaned = re.sub('/?\\?qq=earn.*$', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub('&qq=earn.*$', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub('/&type=\\d+.*$', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub('&type=\\d+.*$', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub('\\?type=\\d+.*$', '', cleaned, flags=re.IGNORECASE)
    return cleaned

class KiotProxyManager:
    CONFIG_FILE = os.path.join(CURRENT_DIR, 'kiotproxy_config.json')

    def __init__(self, api_key: str=None, switch_after_solves: int=None):
        config = self.load_config()
        self.api_key = api_key if api_key is not {}.get(60630) else config.get('api_key', '')
        if switch_after_solves is not {}.get(10013):
            self.switch_after_solves = max(1, int(switch_after_solves))
        else:
            self.switch_after_solves = max(1, int(config.get('switch_after_solves', 3)))
        self.current_proxy = {}.get(15908)
        self.current_ip = {}.get(37858)
        self.solve_count = 0
        if self.api_key:
            self.get_current_or_new_proxy()

    @classmethod
    def load_config(cls) -> dict:
        if os.path.exists(cls.CONFIG_FILE):
            try:
                with open(cls.CONFIG_FILE, 'r', encoding='utf-8') as f:
                    return json.load(f)
            except Exception:
                pass
        return {}

    @classmethod
    def load_key(cls) -> str:
        return cls.load_config().get('api_key', '').strip()

    @classmethod
    def save_config(cls, key: str, switch_after_solves: int=3):
        try:
            with open(cls.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump({'api_key': key.strip(), 'switch_after_solves': max(1, int(switch_after_solves))}, f, indent=2)
        except Exception:
            pass

    @classmethod
    def save_key(cls, key: str):
        config = cls.load_config()
        switch_after_solves = config.get('switch_after_solves', 3)
        cls.save_config(key, switch_after_solves)

    @staticmethod
    def _call_api(url: str):
        if sys.platform == 'win32' and shutil.which('curl.exe'):
            try:
                command = ['curl.exe', '-4', '-s', '-m', '10', url]
                output = subprocess.check_output(command, stderr=subprocess.DEVNULL, timeout=12).decode('utf-8', errors='ignore')
                return json.loads(output)
            except Exception:
                pass
        urllib3_connection = None
        previous_family = None
        try:
            urllib3_connection = __import__('importlib').import_module('urllib3.util.connection')
            previous_family = urllib3_connection.allowed_gai_family
            urllib3_connection.allowed_gai_family = lambda: socket.AF_INET
            response = requests.get(url, timeout=10)
            return response.json()
        except Exception:
            return {}
        finally:
            if urllib3_connection is not None and previous_family is not None:
                urllib3_connection.allowed_gai_family = previous_family

    def is_proxy_alive(self, timeout: int=3) -> bool:
        if not self.current_proxy or ':' not in self.current_proxy:
            return False
        try:
            proxy_parts = self.current_proxy.split(':')
            host = proxy_parts[0]
            port = int(proxy_parts[1])
            s = socket.create_connection((host, port), timeout=timeout)
            s.close()
            return True
        except Exception:
            return False

    def get_remaining_ttc(self) -> int:
        response = self._call_api(''.join(('https://api.kiotproxy.com/api/v1/proxies/current?key=', format(self.api_key, ''))))
        if response.get('success') and response.get('data'):
            ttc = response['data'].get('ttc', 0)
            try:
                return max(0, int(ttc))
            except Exception:
                pass
        return 0

    def wait_for_ttc(self, ttc_seconds: int):
        if ttc_seconds <= 0:
            return
        print(''.join(('\n  ', format(C.YELLOW, ''), '[⏳ KIOTPROXY TTC]:', format(C.RESET, ''), ' Proxy chưa đến hạn đổi. Cần chờ tối thiểu ', format(C.BOLD, ''), format(ttc_seconds, ''), 's', format(C.RESET, ''), ' để nhận IP mới.')))
        spinner = [symbol for order, symbol in sorted([(9, '⠏'), (0, '⠋'), (4, '⠼'), (3, '⠸'), (2, '⠹'), (5, '⠴'), (7, '⠧'), (8, '⠇'), (1, '⠙'), (6, '⠦')], key=lambda item: item[0])]
        for remaining in range(ttc_seconds, 0, -1):
            symbol = spinner[(ttc_seconds - remaining) % len(spinner)]
            message = ''.join(('\r\x1b[2K  ', format(C.YELLOW, ''), format(symbol, ''), format(C.RESET, ''), ' ', format(C.BOLD, ''), 'Chờ đổi IP:', format(C.RESET, ''), ' còn ', format(C.YELLOW, ''), format(C.BOLD, ''), format(remaining, ''), 's', format(C.RESET, ''), '...'))
            sys.stdout.write(message)
            sys.stdout.flush()
            time.sleep(1)
        sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.GREEN, ''), '[✓] Đã sẵn sàng đổi IP mới!', format(C.RESET, ''), '\n')))
        sys.stdout.flush()

    def get_current_or_new_proxy(self, force_new: bool=False) -> str:
        if not self.api_key:
            return {}.get(8193)
        if force_new:
            ttc = self.get_remaining_ttc()
            if ttc > 0:
                self.wait_for_ttc(ttc + 1)
            for url in [''.join(('https://api.kiotproxy.com/api/v1/proxies/new?key=', format(self.api_key, ''))), ''.join(('https://api.kiotproxy.com/api/v1/proxies/new?key=', format(self.api_key, ''), '&region=random'))]:
                response = self._call_api(url)
                if response.get('success') and response.get('data'):
                    self.current_proxy = response['data'].get('http')
                    self.current_ip = response['data'].get('realIpAddress')
                    return self.current_proxy
                elif not response.get('success') and response.get('message'):
                    wait_match = re.search('(\\d+)\\s*giây', str(response.get('message', '')))
                    if wait_match:
                        wait_seconds = int(wait_match.group(1))
                        self.wait_for_ttc(wait_seconds + 1)
                        retry_response = self._call_api(url)
                        if retry_response.get('success') and retry_response.get('data'):
                            self.current_proxy = retry_response['data'].get('http')
                            self.current_ip = retry_response['data'].get('realIpAddress')
                            return self.current_proxy
        if not self.current_proxy:
            response = self._call_api(''.join(('https://api.kiotproxy.com/api/v1/proxies/current?key=', format(self.api_key, ''))))
            if response.get('success') and response.get('data'):
                self.current_proxy = response['data'].get('http')
                self.current_ip = response['data'].get('realIpAddress')
                ttc = self.get_remaining_ttc()
                if ttc <= 0 or not self.is_proxy_alive(timeout=2):
                    new_proxy = self.get_current_or_new_proxy(force_new=True)
                    if new_proxy:
                        return new_proxy
                return self.current_proxy
            ttc = self.get_remaining_ttc()
            if ttc > 0:
                self.wait_for_ttc(ttc + 1)
            for url in [''.join(('https://api.kiotproxy.com/api/v1/proxies/new?key=', format(self.api_key, ''))), ''.join(('https://api.kiotproxy.com/api/v1/proxies/new?key=', format(self.api_key, ''), '&region=random'))]:
                response = self._call_api(url)
                if response.get('success') and response.get('data'):
                    self.current_proxy = response['data'].get('http')
                    self.current_ip = response['data'].get('realIpAddress')
                    return self.current_proxy
        return self.current_proxy

    def record_solve_success(self) -> bool:
        if not self.api_key:
            return False
        self.solve_count += 1
        if self.solve_count >= self.switch_after_solves:
            print(''.join(('\n  ', format(C.YELLOW, ''), '[🔄] Đã hoàn thành ', format(self.solve_count, ''), '/', format(self.switch_after_solves, ''), ' link. Đang yêu cầu KiotProxy đổi IP mới...', format(C.RESET, ''))))
            old_ip = self.current_ip
            new_proxy = self.get_current_or_new_proxy(force_new=True)
            self.solve_count = 0
            if new_proxy and self.current_ip != old_ip:
                print(''.join(('  ', format(C.GREEN, ''), format(C.BOLD, ''), '[✓] ĐÃ ĐỔI IP KIOTPROXY THÀNH CÔNG:', format(C.RESET, ''), ' ', format(old_ip, ''), ' ➜ ', format(C.CYAN, ''), format(self.current_ip, ''), format(C.RESET, ''), ' (', format(self.current_proxy, ''), ')')))
                return True
            else:
                print(''.join(('  ', format(C.YELLOW, ''), '[•] Đã cập nhật phiên KiotProxy (IP: ', format(self.current_ip or 'Proxy', ''), ' │ ', format(self.current_proxy, ''), ').', format(C.RESET, ''))))
                return True
        else:
            remaining_solves = self.switch_after_solves - self.solve_count
            ttc_seconds = self.get_remaining_ttc()
            ttc_text = ''.join((' │ TTC còn: ', format(ttc_seconds, ''), 's')) if ttc_seconds > 0 else ' │ TTC: Sẵn sàng'
            print(''.join(('  ', format(C.CYAN, ''), '[ℹ] KiotProxy: Đã vượt ', format(self.solve_count, ''), '/', format(self.switch_after_solves, ''), ' link với IP ', format(self.current_ip or 'Proxy', ''), ' (Còn ', format(remaining_solves, ''), ' link nữa sẽ đổi IP', format(ttc_text, ''), ')', format(C.RESET, ''))))
            return False

class OctoLinkCommercialEngine:
    STATUS_LINE_HOOK = None
    BLACKLIST_FILE = os.path.join(CURRENT_DIR, 'blacklist.txt')
    FAVORITE_TASKS_FILE = os.path.join(CURRENT_DIR, 'favorite_tasks.json')
    FAVORITE_TASKS_TXT = os.path.join(CURRENT_DIR, 'favorite_tasks.txt')

    @classmethod
    def load_favorite_tasks(cls) -> set:
        favs = set()
        candidate_dirs = []
        base_dir = CURRENT_DIR if 'CURRENT_DIR' in globals() else os.getcwd()
        candidate_dirs.append(base_dir)
        try:
            parent_d = os.path.dirname(base_dir)
            if parent_d and parent_d not in candidate_dirs:
                candidate_dirs.append(parent_d)
        except Exception:
            pass
        cwd = os.getcwd()
        if cwd not in candidate_dirs:
            candidate_dirs.append(cwd)

        for d in candidate_dirs:
            p = os.path.join(d, 'favorite_tasks.json')
            if os.path.exists(p):
                try:
                    with open(p, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        if isinstance(data, list):
                            for item in data:
                                s = str(item).strip()
                                if s:
                                    favs.add(s)
                            if favs:
                                return favs
                except Exception:
                    pass

        for d in candidate_dirs:
            p = os.path.join(d, 'favorite_tasks.txt')
            if os.path.exists(p):
                try:
                    with open(p, 'r', encoding='utf-8') as f:
                        for line in f:
                            line = line.strip()
                            if line and not line.startswith('#'):
                                favs.add(line)
                        if favs:
                            return favs
                except Exception:
                    pass
        return favs

    def is_task_allowed_by_favorites(self, task_id: str) -> bool:
        if not task_id:
            return True
        favs = self.load_favorite_tasks()
        if not favs:
            return True
        tid = str(task_id).strip()
        root_task_id = tid.split('-')[0] if '-' in tid else tid
        if tid in favs:
            return True
        for fav_item in favs:
            if '-' not in fav_item and fav_item == root_task_id:
                return True
        return False
    SHARED_SESSION_LIMIT = set()
    SHARED_LIMIT_LOCK = threading.Lock()
    _BLACKLIST_WRITE_LOCK = threading.Lock()

    def __init__(self, proxy_manager: KiotProxyManager=None, enable_auto_proxy_rotation: bool=True):
        self.enable_auto_proxy_rotation = enable_auto_proxy_rotation
        self.blacklist = self.load_blacklist()
        self.proxy_manager = proxy_manager
        self.session_limit_tasks = self.SHARED_SESSION_LIMIT
        self.reset_session()
        self.target_url = {}.get(60197)
        self.alias = {}.get(16732)
        self.start_time = {}.get(7424)

    @classmethod
    def load_blacklist(cls) -> set:
        blacklist = set()
        bl_file = cls.BLACKLIST_FILE
        if os.path.exists(bl_file):
            try:
                with open(bl_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        line = line.strip()
                        if line and (not line.startswith('#')):
                            blacklist.add(line)
            except Exception as error:
                pass
        return blacklist

    def add_task_to_blacklist(self, task_id: str, reason: str='Không có link đích'):
        if not task_id:
            return
        task_id = str(task_id).strip()
        blacklist = self.load_blacklist()
        if task_id not in blacklist:
            try:
                with self._BLACKLIST_WRITE_LOCK:
                    with open(self.BLACKLIST_FILE, 'a', encoding='utf-8') as f:
                        f.write(f"{task_id}\n")
                    parent_bl = os.path.join(os.path.dirname(CURRENT_DIR), 'blacklist.txt')
                    if os.path.exists(parent_bl) and os.path.abspath(parent_bl) != os.path.abspath(self.BLACKLIST_FILE):
                        try:
                            with open(parent_bl, 'a', encoding='utf-8') as f_parent:
                                f_parent.write(f"{task_id}\n")
                        except Exception:
                            pass
                    self.blacklist.add(task_id)
                print(''.join(('  ', format(C.RED, ''), format(C.BOLD, ''), '[⛔] ĐÃ TỰ ĐỘNG THÊM VÀO BLACKLIST (blacklist.txt):', format(C.RESET, ''), ' Mã [', format(task_id, ''), '] (', format(reason, ''), ')')))
            except Exception as error:
                print(''.join(('  ', format(C.RED, ''), '[!] Không thể ghi vào blacklist.txt: ', format(error, ''), format(C.RESET, ''))))

    @classmethod
    def remove_task_from_blacklist(cls, task_id: str):
        if not task_id:
            return
        task_id = str(task_id).strip()
        candidate_paths = [getattr(cls, 'BLACKLIST_FILE', os.path.join(CURRENT_DIR, 'blacklist.txt'))]
        try:
            cwd_bl = os.path.join(os.getcwd(), 'blacklist.txt')
            if cwd_bl not in candidate_paths:
                candidate_paths.append(cwd_bl)
        except Exception:
            pass
        try:
            parent_bl = os.path.join(os.path.dirname(CURRENT_DIR), 'blacklist.txt')
            if parent_bl not in candidate_paths:
                candidate_paths.append(parent_bl)
        except Exception:
            pass
        if getattr(sys, 'frozen', False):
            try:
                exe_bl = os.path.join(os.path.dirname(sys.executable), 'blacklist.txt')
                if exe_bl not in candidate_paths:
                    candidate_paths.append(exe_bl)
            except Exception:
                pass
        for bl_file in candidate_paths:
            try:
                with cls._BLACKLIST_WRITE_LOCK:
                    if os.path.exists(bl_file):
                        with open(bl_file, 'r', encoding='utf-8') as f:
                            lines = f.readlines()
                        new_lines = [l for l in lines if l.strip().split('#')[0].strip() != task_id]
                        if len(new_lines) != len(lines):
                            with open(bl_file, 'w', encoding='utf-8') as f:
                                f.writelines(new_lines)
            except Exception:
                pass
        try:
            if hasattr(cls, 'blacklist') and isinstance(cls.blacklist, set):
                cls.blacklist.discard(task_id)
        except Exception:
            pass

    def is_task_blacklisted(self, task_id: str) -> bool:
        if not task_id:
            return False
        blacklist = self.load_blacklist()
        self.blacklist = blacklist
        tid = str(task_id).strip()
        root_task_id = tid.split('-')[0] if '-' in tid else tid
        
        # 1. Khớp chuẩn chính xác mã nhiệm vụ (vd: 179-2 thì chỉ bỏ qua 179-2, không bỏ qua 179-1 hay 179-3)
        if tid in blacklist:
            return True
            
        # 2. Chỉ khi trong blacklist lưu mã tổng quát không có dấu '-' (vd: người dùng ghi '179')
        # thì mới áp dụng chặn các mã con 179-1, 179-2...
        for bl_item in blacklist:
            if '-' not in bl_item and bl_item == root_task_id:
                return True

        with self.SHARED_LIMIT_LOCK:
            if tid in self.SHARED_SESSION_LIMIT:
                return True
            for lim_item in self.SHARED_SESSION_LIMIT:
                if '-' not in lim_item and lim_item == root_task_id:
                    return True
        return False

    def reset_session(self):
        self.session = requests.Session()
        self.ga_tracking = {}.get(9116)
        self.current_sponsor_domain = {}.get(19142)
        self.visitor_id, self.ua, self.telemetry, self.job_telemetry, self.profile = DeviceProfileGenerator.generate()
        major_version = self.profile.get('major_version', 131)
        self.session.headers.update({'User-Agent': self.ua, 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7', 'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7', 'Accept-Encoding': 'gzip, deflate', 'sec-ch-ua': ''.join(('"Chromium";v="', format(major_version, ''), '", "Not?A_Brand";v="24", "Google Chrome";v="', format(major_version, ''), '"')), 'sec-ch-ua-mobile': '?1', 'sec-ch-ua-platform': '"Android"', 'sec-fetch-dest': 'document', 'sec-fetch-mode': 'navigate', 'sec-fetch-site': 'none', 'sec-fetch-user': '?1', 'upgrade-insecure-requests': '1'})
        if hasattr(self, 'proxy_manager') and self.proxy_manager and self.proxy_manager.current_proxy:
            set_network_mode(use_proxy=True)
            proxy_url = ''.join(('http://', format(self.proxy_manager.current_proxy, '')))
            self.session.proxies = {'http': proxy_url, 'https': proxy_url}
        else:
            set_network_mode(use_proxy=False)
            self.session.proxies = {}

    def _send_engagement_ping(self, elapsed_seconds: int):
        if not hasattr(self, 'ga_tracking') or not self.ga_tracking:
            return
        try:
            domain = self.ga_tracking.get('domain', '')
            ga4_ids = self.ga_tracking.get('ga4', [])
            cid = self.ga_tracking.get('cid', ''.join((format(random.randint(100000000, 999999999), ''), '.', format(int(time.time()), ''))))
            sid = self.ga_tracking.get('sid', str(int(time.time())))
            title = self.ga_tracking.get('title', domain)
            if ga4_ids:
                analytics_url = 'https://www.google-analytics.com/g/collect'
                analytics_params = {'v': '2', 'tid': ga4_ids[0], 'cid': cid, 'sid': sid, 'en': 'user_engagement', '_et': str(int(elapsed_seconds * 1000)), 'dl': ''.join(('https://', format(domain, ''), '/')), 'dt': title[:80], 'dr': 'https://www.google.com/'}
                self.session.post(analytics_url, params=analytics_params, headers={'User-Agent': self.ua, 'Referer': ''.join(('https://', format(domain, ''), '/'))}, timeout=5)
            else:
                self.session.get(''.join(('https://', format(domain, ''), '/')), headers={'User-Agent': self.ua, 'Referer': ''.join(('https://', format(domain, ''), '/'))}, timeout=5, verify=False)
        except Exception:
            pass

    def simulate_google_search_and_visit(self, sponsor_domain: str, keyword: str='') -> tuple:
        sponsor_domain = sponsor_domain.replace('https://', '').replace('http://', '').strip('/')
        self.current_sponsor_domain = sponsor_domain
        if not keyword:
            dom_parts = [p for p in sponsor_domain.split('.') if p not in ('m', 'www') and p]
            default_keyword = (dom_parts[0] if dom_parts else sponsor_domain.split('.')[0]).replace('-', ' ').replace('_', ' ')
            keyword = default_keyword.strip()
        print(''.join(('  ', format(C.CYAN, ''), '[🔍 GOOGLE SEARCH]', format(C.RESET, ''), ' Đang mô phỏng tìm kiếm từ khóa: ', format(C.BOLD, ''), "'", format(keyword, ''), "'", format(C.RESET, ''), ' trên Google...')))
        sys.stdout.flush()
        try:
            google_url = ''.join(('https://www.google.com/search?q=', format(urllib.parse.quote_plus(keyword), ''), '&hl=vi'))
            google_headers = {'User-Agent': self.ua, 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8', 'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7', 'sec-ch-ua': self.session.headers.get('sec-ch-ua', ''), 'sec-ch-ua-mobile': self.session.headers.get('sec-ch-ua-mobile', '?1'), 'sec-ch-ua-platform': self.session.headers.get('sec-ch-ua-platform', '"Android"'), 'sec-fetch-dest': 'document', 'sec-fetch-mode': 'navigate', 'sec-fetch-site': 'none', 'sec-fetch-user': '?1', 'upgrade-insecure-requests': '1'}
            self.session.get(google_url, headers=google_headers, timeout=5, verify=False)
            print(''.join(('  ', format(C.GREEN, ''), '[✓] Đã nhận kết quả tìm kiếm Google!', format(C.RESET, ''), ' (Mô phỏng người dùng chọn web đích...)')))
            sys.stdout.flush()
            time.sleep(float.fromhex('0x1.0000000000000p-1'))
        except Exception:
            pass
        print(''.join(('  ', format(C.CYAN, ''), '[🌐 ORGANIC ENTRY]', format(C.RESET, ''), ' Người dùng nhấp vào web (', format(sponsor_domain, ''), ') với Referer từ Google Search...')))
        sys.stdout.flush()
        sponsor_html = ''
        reachable = False
        sponsor_headers = {'User-Agent': self.ua, 'Referer': 'https://www.google.com/', 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document', 'Sec-Fetch-User': '?1', 'Upgrade-Insecure-Requests': '1', 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8'}
        try:
            sponsor_response = self.session.get(''.join(('https://', format(sponsor_domain, ''), '/')), headers=sponsor_headers, timeout=4, verify=False)
            reachable = sponsor_response.status_code == 200 or len(sponsor_response.text) > 200
            sponsor_html = sponsor_response.text
        except Exception as error:
            if 'ssl' in str(error).lower():
                try:
                    sponsor_response = self.session.get(''.join(('http://', format(sponsor_domain, ''), '/')), headers=sponsor_headers, timeout=3, verify=False)
                    reachable = sponsor_response.status_code == 200 or len(sponsor_response.text) > 200
                    sponsor_html = sponsor_response.text
                except Exception:
                    pass
        if not reachable:
            return (False, False, '')
        title_match = re.search('<title[^>]*>(.*?)</title>', sponsor_html, re.IGNORECASE | re.DOTALL)
        page_title = title_match.group(1).strip() if title_match else sponsor_domain
        ga4_ids = list(set(re.findall('\\b(G-[A-Z0-9]{6,12})\\b', sponsor_html)))
        ua_ids = list(set(re.findall('\\b(UA-\\d+-\\d+)\\b', sponsor_html)))
        cid = ''.join((format(random.randint(100000000, 999999999), ''), '.', format(int(time.time()), '')))
        sid = str(int(time.time()))
        self.ga_tracking = {'domain': sponsor_domain, 'title': page_title, 'ga4': ga4_ids, 'ua': ua_ids, 'cid': cid, 'sid': sid}
        if ga4_ids:
            ga4_id = ga4_ids[0]
            try:
                analytics_url = 'https://www.google-analytics.com/g/collect'
                screen_width = self.profile.get('screen_width', 412)
                screen_height = self.profile.get('screen_height', 915)
                analytics_params = {'v': '2', 'tid': ga4_id, 'gtm': '45je49e0', '_p': str(random.randint(100000000, 999999999)), 'cid': cid, 'ul': 'vi-vn', 'sr': ''.join((format(screen_width, ''), 'x', format(screen_height, ''))), '_s': '1', 'sid': sid, 'sct': '1', 'seg': '1', 'dl': ''.join(('https://', format(sponsor_domain, ''), '/')), 'dr': 'https://www.google.com/', 'dt': page_title[:80], 'en': 'page_view'}
                self.session.post(analytics_url, params=analytics_params, headers={'User-Agent': self.ua, 'Referer': ''.join(('https://', format(sponsor_domain, ''), '/')), 'Origin': ''.join(('https://', format(sponsor_domain, '')))}, timeout=5)
                print(''.join(('  ', format(C.GREEN, ''), format(C.BOLD, ''), '[📊 GOOGLE ANALYTICS]', format(C.RESET, ''), ' Đã ghi nhận 1 View tự nhiên (', format(sponsor_domain, ''), ') vào mã GA4 [', format(C.YELLOW, ''), format(ga4_id, ''), format(C.RESET, ''), ']!')))
            except Exception:
                pass
        else:
            try:
                self.session.get(''.join(('https://', format(sponsor_domain, ''), '/favicon.ico')), headers={'User-Agent': self.ua, 'Referer': ''.join(('https://', format(sponsor_domain, ''), '/'))}, timeout=4, verify=False)
            except Exception:
                pass
            print(''.join(('  ', format(C.GREEN, ''), format(C.BOLD, ''), '[📊 WEB ACCESS LOG]', format(C.RESET, ''), ' Đã ghi nhận 1 View tự nhiên (', format(sponsor_domain, ''), ') từ Google Search vào máy chủ web đích!')))
        sys.stdout.flush()
        html_lower = sponsor_html.lower()
        button_markers = [marker for order, marker in sorted([(1, 'lay ma'), (0, 'lấy mã'), (10, 'traffic'), (5, 'step 2'), (11, 'btn-getcode'), (13, 'traffic12s'), (8, 'jsconfig'), (3, 'step 1'), (12, 'layma'), (2, 'step1'), (7, 'step3'), (14, 'lay_ma'), (9, 'octolink'), (4, 'step2'), (6, 'step 3')], key=lambda item: item[0])]
        matched_markers = [k for k in button_markers if k in html_lower]
        has_button = bool(matched_markers)
        if has_button:
            print(''.join(('  ', format(C.GREEN, ''), '[✓] Web tài trợ hợp lệ! Tìm thấy script/nút lấy mã (', format(matched_markers[0], ''), ').', format(C.RESET, ''))))
        return (has_button, reachable, sponsor_html)

    @classmethod
    def get_current_speed_factor(cls) -> float:
        try:
            cfg_file = os.path.join(os.path.dirname(CURRENT_DIR), 'speed_config.txt')
            if os.path.exists(cfg_file):
                with open(cfg_file, 'r', encoding='utf-8') as f:
                    content = f.read().strip().lower().replace('x', '').split()
                    if content:
                        val = float(content[0])
                        if val > 0:
                            return (1.0 / val) if val >= 1.0 else val
        except Exception:
            pass
        try:
            env_val = os.environ.get("OCTOLINK_SPEED_FACTOR", "").strip().lower().replace('x', '')
            if env_val:
                val = float(env_val)
                if val > 0:
                    return (1.0 / val) if val >= 1.0 else val
        except Exception:
            pass
        return 1.0

    def execute_countdown_bar(self, total_seconds: int, step_num: int, total_steps: int=4, speed_factor: float=None):
        if getattr(self, 'abort_solve', False):
            sys.stdout.write('\r\x1b[2K  [🛑] Dừng đếm ngược do phát hiện lệch cấu hình GitHub!\n')
            sys.stdout.flush()
            return
        if speed_factor is None:
            speed_factor = self.get_current_speed_factor()
        spinner = [symbol for order, symbol in sorted([(5, '⠴'), (1, '⠙'), (7, '⠧'), (8, '⠇'), (2, '⠹'), (6, '⠦'), (0, '⠋'), (3, '⠸'), (4, '⠼'), (9, '⠏')], key=lambda item: item[0])]
        if speed_factor >= 0.995:
            for remaining in range(total_seconds, 0, -1):
                if getattr(self, 'abort_solve', False):
                    sys.stdout.write('\r\x1b[2K  [🛑] Dừng đếm ngược do phát hiện lệch cấu hình GitHub!\n')
                    sys.stdout.flush()
                    return
                elapsed = total_seconds - remaining
                symbol = spinner[elapsed % len(spinner)]
                percent = int(elapsed / total_seconds * 100)
                message = ''.join(('\r\x1b[2K  ', format(C.CYAN, ''), format(symbol, ''), format(C.RESET, ''), ' ', format(C.BOLD, ''), 'Bước ', format(step_num, ''), ':', format(C.RESET, ''), ' (', format(remaining, ''), 's - ', format(percent, ''), '%)'))
                sys.stdout.write(message)
                sys.stdout.flush()
                if remaining == total_seconds // 2 and total_seconds >= 6:
                    try:
                        threading.Thread(target=self._send_engagement_ping, args=(elapsed,), daemon=True).start()
                    except Exception:
                        pass
                for _ in range(10):
                    if getattr(self, 'abort_solve', False):
                        sys.stdout.write('\r\x1b[2K  [🛑] Dừng đếm ngược do phát hiện lệch cấu hình GitHub!\n')
                        sys.stdout.flush()
                        return
                    time.sleep(0.1)
            sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.GREEN, ''), '[✓] Hoàn thành Bước ', format(step_num, ''), '! (', format(total_seconds, ''), 's)', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            return

        start_time = time.perf_counter()
        target_duration = total_seconds * speed_factor
        target_end = start_time + max(0.3, target_duration)
        halfway_ping_sent = False
        speed_tag = f" [{1.0/speed_factor:.2f}x]" if abs(speed_factor - 1.0) > 0.005 else ""
        while True:
            if getattr(self, 'abort_solve', False):
                sys.stdout.write('\r\x1b[2K  [🛑] Dừng đếm ngược do phát hiện lệch cấu hình GitHub!\n')
                sys.stdout.flush()
                return
            now = time.perf_counter()
            remaining_float = target_end - now
            if remaining_float <= 0.0:
                break
            elapsed_real = now - start_time
            progress_ratio = min(1.0, elapsed_real / max(0.001, target_duration))
            remaining = max(0, int(total_seconds * (1.0 - progress_ratio) + 0.999))
            percent = max(0, min(99, int(progress_ratio * 100)))
            symbol = spinner[int(now * 4) % len(spinner)]
            message = ''.join(('\r\x1b[2K  ', format(C.CYAN, ''), format(symbol, ''), format(C.RESET, ''), ' ', format(C.BOLD, ''), 'Bước ', format(step_num, ''), ':', format(C.RESET, ''), ' (', format(remaining, ''), 's - ', format(percent, ''), '%)', speed_tag, '\r'))
            sys.stdout.write(message)
            sys.stdout.flush()
            if not halfway_ping_sent and progress_ratio >= 0.5 and total_seconds >= 6:
                halfway_ping_sent = True
                try:
                    threading.Thread(target=self._send_engagement_ping, args=(int(elapsed_real),), daemon=True).start()
                except Exception:
                    pass
            time.sleep(min(0.15, max(0.01, remaining_float)))
        sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.GREEN, ''), '[✓] Hoàn thành Bước ', format(step_num, ''), '! (', format(total_seconds, ''), 's)', format(C.RESET, ''), '\n')))
        sys.stdout.flush()

    def build_signed_packet(self, path: str, token: str, origin: str, pub_key) -> tuple:
        aes_key = os.urandom(32)
        encrypted_aes_key = pub_key.encrypt(aes_key, padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA1()), algorithm=hashes.SHA1(), label={}.get(63015)))
        iv = os.urandom(12)
        payload = dict(self.job_telemetry)
        payload['ts'] = int(time.time() * 1000)
        plaintext = json.dumps(payload, separators=(',', ':')).encode('utf-8')
        aesgcm = AESGCM(aes_key)
        ciphertext = aesgcm.encrypt(iv, plaintext, {}.get(13093))
        packet = bytes([82]) + encrypted_aes_key + iv + ciphertext
        packet_hash = hashlib.sha256(packet).hexdigest()
        timestamp_ms = int(time.time() * 1000)
        nonce = os.urandom(16).hex()
        signature_material = ''.join(('POST|', format(path, ''), '|', format(timestamp_ms, ''), '|', format(nonce, ''), '|', format(token, ''), '|', format(packet_hash, '')))
        signature = hmac.new(aes_key, signature_material.encode('utf-8'), hashlib.sha256).hexdigest()
        headers = {'Content-Type': 'application/octet-stream', 'Content-Length': str(len(packet)), 'content-value-fp': getattr(self, 'visitor_id', '006e9043ed554316de9a1fe38044f07a5a84d9ac5009ea228f7a85e607f4da05'), 'Content-Value-Random': token, 'x-nonce': nonce, 'x-client-time': str(timestamp_ms), 'x-timestamp': str(timestamp_ms), 'x-ce': 'rsa', 'x-signature': signature, 'User-Agent': self.session.headers.get('User-Agent', 'Mozilla/5.0'), 'Origin': origin, 'Referer': origin + '/', 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'cors', 'Sec-Fetch-Dest': 'empty', 'Accept': '*/*'}
        self.last_raw_aes = aes_key
        return (packet, headers)

    def decrypt_packet_response(self, content: bytes, raw_aes: bytes=None) -> dict:
        if not content:
            return {}
        if content.strip().startswith(bytes([123])):
            try:
                return json.loads(content.decode('utf-8'))
            except Exception:
                pass
        aes_key = raw_aes or getattr(self, 'last_raw_aes', {}.get(64538))
        if not aes_key:
            return {}
        try:
            aesgcm = AESGCM(aes_key)
            if content[0] == 83:
                response_iv = content[1:13]
                response_ciphertext = content[13:]
            else:
                response_iv = content[:12]
                response_ciphertext = content[12:]
            plaintext = aesgcm.decrypt(response_iv, response_ciphertext, {}.get(12518))
            return json.loads(plaintext.decode('utf-8'))
        except Exception:
            return {}

    def extract_server_error(self, html: str):
        if not html:
            return None
        # 1. Khung thong bao alert cua Bootstrap (danger, warning, info...)
        m_alert = re.search(r'<div[^>]*class=["\'][^"\']*alert(?:-danger|-warning|-info)?(?:\s+[^"\']*)?["\'][^>]*>(.*?)</div>', html, re.DOTALL | re.IGNORECASE)
        if m_alert:
            badge_match = re.search(r'<span class=["\']badge["\'][^>]*>([^<]+)</span>', m_alert.group(1))
            badge = badge_match.group(1).strip() if badge_match else ''
            clean_text = re.sub(r'<[^>]+>', ' ', m_alert.group(1)).strip()
            clean_text = ' '.join(clean_text.split())
            if clean_text:
                return f"[{badge}] {clean_text}" if badge else clean_text

        # 2. Flash message hoac khung message loi cua CakePHP / OctoLink
        m_flash = re.search(r'<div[^>]*id=["\']flashMessage["\'][^>]*>(.*?)</div>', html, re.DOTALL | re.IGNORECASE)
        if not m_flash:
            m_flash = re.search(r'<div[^>]*class=["\'][^"\']*message(?:\s+error)?[^"\']*["\'][^>]*>(.*?)</div>', html, re.DOTALL | re.IGNORECASE)
        if m_flash:
            clean_text = re.sub(r'<[^>]+>', ' ', m_flash.group(1)).strip()
            clean_text = ' '.join(clean_text.split())
            if clean_text:
                return clean_text

        # 3. Text loi trong the p hoac span
        m_p = re.search(r'<(?:p|span)[^>]*class=["\'][^"\']*(?:text-danger|error-message)[^"\']*["\'][^>]*>(.*?)</(?:p|span)>', html, re.DOTALL | re.IGNORECASE)
        if m_p:
            clean_text = re.sub(r'<[^>]+>', ' ', m_p.group(1)).strip()
            clean_text = ' '.join(clean_text.split())
            if clean_text:
                return clean_text

        # 4. Thong bao SweetAlert / Swal
        m_swal = re.search(r'swal(?:\.fire)?\s*\(\s*["\']([^"\']+)["\'](?:\s*,\s*["\']([^"\']+)["\'])?', html, re.IGNORECASE)
        if m_swal:
            t = m_swal.group(1).strip()
            msg = m_swal.group(2).strip() if m_swal.group(2) else ""
            return f"{t}: {msg}" if msg else t

        # 5. Cac loi he thong pho bien tren link999 / octolink
        if 'DEVICE_LIMIT' in html or 'hoàn thành chiến dịch này trong 24h' in html:
            return "Chiến dịch đã hoàn thành trên IP này trong 24h (DEVICE_LIMIT_24H)"
        if 'TOKEN_NOT_FOUND' in html or 'TOKEN_EXPIRED' in html:
            return "Mã token nhiệm vụ không tồn tại hoặc đã hết hạn (TOKEN_EXPIRED)"
        if 'black-hole' in html.lower():
            return "Yêu cầu bị chặn bởi bộ lọc bảo mật máy chủ (Security Component Black-hole)"
        if 'invalid captcha' in html.lower() or 'captcha không hợp lệ' in html.lower():
            return "Mã Captcha không hợp lệ hoặc đã hết hạn"
        return None

    def _extract_destination(self, r_submit, final_html: str, finish_url: str='') -> str:
        if not final_html and (not r_submit):
            return {}.get(63300)
        destination = {}.get(45069)
        base_origin = getattr(self, 'base_origin', 'https://link999.app')
        base_domain = getattr(self, 'base_domain', 'link999.app')
        ignored_targets = ['/finish/', 'octolink.vip', 'link999.app', 'link999.win', base_domain]
        if r_submit and r_submit.url and (not any((k in r_submit.url for k in ignored_targets))):
            destination = r_submit.url
        if not destination and r_submit and hasattr(r_submit, 'history') and r_submit.history:
            for history_response in r_submit.history:
                location = history_response.headers.get('Location')
                if location and (not any((k in location for k in ignored_targets))):
                    destination = location
                    break
        if not destination and r_submit:
            try:
                response_json = r_submit.json()
                if isinstance(response_json, dict):
                    destination = response_json.get('url') or response_json.get('redirect') or response_json.get('destination')
            except Exception:
                pass
        if not destination and final_html and ('id="go-link"' in final_html):
            try:
                action_match = re.search('<form[^>]+id=["\\\']go-link["\\\'][^>]+action=["\\\']([^"\\\']+)["\\\']', final_html)
                form_action = action_match.group(1) if action_match else '/links/go'
                form_url = urllib.parse.urljoin(base_origin, form_action)
                form_match = re.search('<form[^>]+id=["\\\']go-link["\\\'][^>]*>(.*?)</form>', final_html, re.DOTALL)
                form_html = form_match.group(1) if form_match else final_html
                form_data = {}
                for input_match in re.finditer('<input[^>]+name=["\\\']([^"\\\']+)["\\\'](?:[^>]*value=["\\\']([^"\\\']*)["\\\'])?', form_html):
                    input_name = input_match.group(1)
                    input_value = input_match.group(2) or ''
                    form_data[input_name] = input_value
                form_response = self.session.post(form_url, data=form_data, headers={'Referer': finish_url or ''.join((format(base_origin, ''), '/')), 'Origin': base_origin, 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*; q=0.01'}, timeout=20)
                if form_response.status_code == 200:
                    try:
                        form_json = form_response.json()
                        if form_json.get('url'):
                            destination = form_json.get('url')
                    except Exception:
                        if form_response.text.strip().startswith('http'):
                            destination = form_response.text.strip()
            except Exception:
                pass
        if not destination and final_html:
            try:
                bs4_module = __import__('bs4', fromlist=['BeautifulSoup'])
                bs4_path = getattr(bs4_module, '__file__', {}.get(30502))
                try:
                    BeautifulSoup = bs4_module.BeautifulSoup
                except AttributeError:
                    raise ImportError("cannot import name 'BeautifulSoup' from 'bs4'", name='bs4', path=bs4_path) from {}.get(45611)
                soup = BeautifulSoup(final_html, 'html.parser')
                target_keywords = [keyword for order, keyword in sorted([(5, 'tiếp tục'), (1, 'link goc'), (4, 'lay link'), (6, 'continue'), (2, 'get link'), (0, 'link gốc'), (3, 'lấy link')], key=lambda item: item[0])]
                form_view = soup.find(id='link-view')
                search_roots = [form_view, soup] if form_view else [soup]
                for root in search_roots:
                    if not root:
                        continue
                    for a in root.find_all('a', href=True):
                        href = a['href'].strip()
                        text = a.get_text().strip().lower()
                        classes = [c.lower() for c in a.get('class', [])]
                        if any((x in href.lower() for x in ['signin', 'signup', 'terms', 'privacy', 'blog', 'payout', 'javascript', '#'])):
                            continue
                        if href.rstrip('/') in ['https://example.com', 'http://example.com', 'https://www.example.com', 'http://www.example.com'] or any((x in href.lower() for x in ['facebook.com', 'twitter.com', 't.co'])):
                            continue
                        if href.rstrip('/') in ['https://octolink.vip', 'http://octolink.vip', 'https://link999.app', 'http://link999.app', 'https://link999.win', 'http://link999.win', getattr(self, 'base_origin', ''), '']:
                            continue
                        if any((k in text for k in target_keywords)):
                            destination = clean_destination_url(href)
                            break
                        if any((c in classes for c in ['btn-primary', 'btn-success', 'get-link', 'btn-captcha'])):
                            if not any((d in href for d in ['octolink.vip', 'link999.app', getattr(self, 'base_domain', 'link999.app')])) or any((q in href for q in ['qq=earn', 'type='])):
                                destination = clean_destination_url(href)
                                break
                    if destination:
                        break
            except Exception:
                pass
        if not destination and final_html:
            patterns = [pattern for order, pattern in sorted([(6, 'location\\.replace\\(["\\\']([^"\\\']+)["\\\']\\)'), (1, 'id=["\\\']btn-main["\\\'][^>]*href=["\\\']([^"\\\']+)["\\\']'), (5, 'window\\.location(?:\\.href)?\\s*=\\s*["\\\']([^"\\\']+)["\\\']'), (2, 'href=["\\\']([^"\\\']+)["\\\'][^>]*id=["\\\']btn-main["\\\']'), (4, 'href=["\\\']([^"\\\']*(?:qq=earn|type=\\d+)[^"\\\']*)["\\\']'), (3, 'class=["\\\'][^"\\\']*btn[^"\\\']*["\\\'][^>]*href=["\\\']([^"\\\']*(?:qq=earn|type=\\d+)[^"\\\']*)["\\\']'), (0, '<a\\s+[^>]*href=["\\\']([^"\\\']+)["\\\'][^>]*>\\s*(?:<[^>]+>)*\\s*(?:Link\\s*Gốc|Get\\s*Link|Lấy\\s*Link)')], key=lambda item: item[0])]
            for pattern in patterns:
                match = re.search(pattern, final_html, re.IGNORECASE)
                if match:
                    candidate = match.group(1).strip()
                    if candidate and (candidate.rstrip('/') not in ['https://example.com', 'http://example.com', 'https://www.example.com', 'http://www.example.com']) and (not any((x in candidate.lower() for x in ['facebook.com', 'twitter.com', 'octolink.vip/', 'link999.app/', 'link999.win/', 'signin', 'signup', '#']))):
                        destination = clean_destination_url(candidate)
                        break
        if destination:
            if destination.rstrip('/') in ['https://example.com', 'http://example.com', 'https://www.example.com', 'http://www.example.com'] or any((x in destination.lower() for x in ['facebook.com', 'twitter.com'])):
                destination = {}.get(16365)
            elif destination.rstrip('/') in ['https://octolink.vip', 'http://octolink.vip', 'https://link999.app', 'http://link999.app', getattr(self, 'base_origin', ''), '']:
                destination = {}.get(51100)
            else:
                destination = clean_destination_url(destination)
        return destination

    @staticmethod
    def decrypt_hold_captcha_params(raw_bytes: bytes) -> dict:
        magic = bytes([81, 81, 45, 69, 110, 99, 114, 121, 112, 116, 105, 111, 110])
        key = bytes([81, 81, 46, 69, 110, 99, 114, 121, 112, 116, 105, 111, 110, 124, 78, 69, 87, 124, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57, 57])
        padding_size = 16
        shift = 13
        if not raw_bytes:
            return {}
        if not raw_bytes.startswith(magic):
            try:
                return json.loads(raw_bytes.decode('utf-8'))
            except Exception:
                return {}
        payload_start = len(magic) + padding_size
        payload_end = len(raw_bytes) - padding_size
        if payload_start >= payload_end:
            return {}
        encrypted_payload = raw_bytes[payload_start:payload_end]
        key_length = len(key)
        u = bytearray(len(encrypted_payload))
        for i in range(len(encrypted_payload)):
            b = encrypted_payload[i]
            b = (b - shift + 256) % 256
            b = b ^ key[i % key_length]
            u[i] = b
        S = list(range(256))
        j = 0
        for i in range(256):
            j = (j + S[i] + key[i % key_length]) % 256
            S[i], S[j] = (S[j], S[i])
        decrypted = bytearray(len(u))
        i = 0
        j = 0
        for index in range(len(u)):
            i = (i + 1) % 256
            j = (j + S[i]) % 256
            S[i], S[j] = (S[j], S[i])
            decrypted[index] = u[index] ^ S[(S[i] + S[j]) % 256]
        try:
            return json.loads(decrypted.decode('utf-8'))
        except Exception:
            return {}

    @staticmethod
    def generate_hold_trajectory(p: dict) -> str:
        fx1 = float(p.get('fx1', float.fromhex('0x1.0000000000000p-1')))
        fy1 = float(p.get('fy1', float.fromhex('0x1.0000000000000p-1')))
        fx2 = float(p.get('fx2', float.fromhex('0x1.999999999999ap-2')))
        fy2 = float(p.get('fy2', float.fromhex('0x1.999999999999ap-2')))
        px1 = float(p.get('px1', float.fromhex('0x0.0p+0')))
        py1 = float(p.get('py1', float.fromhex('0x0.0p+0')))
        px2 = float(p.get('px2', float.fromhex('0x0.0p+0')))
        py2 = float(p.get('py2', float.fromhex('0x0.0p+0')))
        width = 448
        height = 240
        x_amplitude = width / float.fromhex('0x1.0000000000000p+1') - float.fromhex('0x1.9000000000000p+4')
        y_amplitude = height / float.fromhex('0x1.0000000000000p+1') - float.fromhex('0x1.9000000000000p+4')
        points = []
        total_steps = 437
        last_x = round(width / float.fromhex('0x1.0000000000000p+1') + x_amplitude * float.fromhex('0x1.3333333333333p-1') * math.sin(px1) + x_amplitude * float.fromhex('0x1.999999999999ap-2') * math.sin(px2))
        last_y = round(height / float.fromhex('0x1.0000000000000p+1') + y_amplitude * float.fromhex('0x1.3333333333333p-1') * math.sin(py1) + y_amplitude * float.fromhex('0x1.999999999999ap-2') * math.sin(py2))
        for i in range(total_steps):
            time_ms = round(i * (float.fromhex('0x1.c700000000000p+10') / (total_steps - 1)))
            time_seconds = time_ms / float.fromhex('0x1.f400000000000p+9')
            if i % 2 == 0 or i == total_steps - 1:
                ideal_x = width / float.fromhex('0x1.0000000000000p+1') + x_amplitude * float.fromhex('0x1.3333333333333p-1') * math.sin(time_seconds * fx1 + px1) + x_amplitude * float.fromhex('0x1.999999999999ap-2') * math.sin(time_seconds * fx2 + px2)
                ideal_y = height / float.fromhex('0x1.0000000000000p+1') + y_amplitude * float.fromhex('0x1.3333333333333p-1') * math.sin(time_seconds * fy1 + py1) + y_amplitude * float.fromhex('0x1.999999999999ap-2') * math.sin(time_seconds * fy2 + py2)
                last_x = round(ideal_x)
                last_y = round(ideal_y)
            points.append([time_ms, last_x, last_y])
        return json.dumps(points, separators=(',', ':'))

    def solve(self, target_url: str, auto_confirm: bool=True, open_browser: bool=False, show_card: bool=True):
        self.start_time = time.time()
        self.target_url = target_url.strip()
        self.reset_session()
        self.abort_solve = False
        self.mismatch_aborted = False
        self.mismatch_task_id = None
        parsed_target = urllib.parse.urlparse(self.target_url)
        self.base_origin = ''.join((format(parsed_target.scheme, ''), '://', format(parsed_target.netloc, ''))) if parsed_target.netloc else 'https://link999.app'
        self.base_domain = parsed_target.netloc or 'link999.app'
        alias_match = re.search('(?:octolink\\.vip|link999\\.app|[a-zA-Z0-9.-]+)/([A-Za-z0-9_-]+)', self.target_url)
        if not alias_match:
            print(''.join(('\n', format(C.RED, ''), '[!] Lỗi: Link không đúng định dạng (vd: https://link999.app/xxxxx hoặc https://octolink.vip/xxxxx)', format(C.RESET, ''))))
            return {}.get(3964)
        self.alias = alias_match.group(1)
        task_id = {}.get(40537)
        task_url = {}.get(15079)
        max_task_attempts = 35
        saw_task_code = False
        for task_attempt in range(max_task_attempts):
            if task_attempt > 0:
                print(''.join(('\n  ', format(C.YELLOW, ''), '[•] Đang đổi phiên thiết bị để lấy Task ID khác... (Lần ', format(task_attempt + 1, ''), '/', format(max_task_attempts, ''), ')', format(C.RESET, ''))))
                self.reset_session()
                time.sleep(1)
            box_width = 86
            print(''.join(('\n', format(C.CYAN, ''), '╭', format('─' * box_width, ''), '╮', format(C.RESET, ''))))

            def print_box_row(content_str):
                visible_width = get_visual_width(content_str)
                padding_width = max(0, box_width - visible_width)
                print(f"{C.CYAN}│{C.RESET}{content_str}{' ' * padding_width}{C.CYAN}│{C.RESET}")
            print_box_row(''.join((' 🎯 ', format(C.BOLD, ''), 'BẮT ĐẦU XỬ LÝ:', format(C.RESET, ''), ' ', format(C.UNDER, ''), format(self.target_url, ''), format(C.RESET, ''))))
            if self.proxy_manager and self.proxy_manager.current_ip:
                print_box_row(''.join((' 🌐 ', format(C.BOLD, ''), 'IP PROXY KIOT :', format(C.RESET, ''), ' ', format(C.GREEN, ''), format(self.proxy_manager.current_ip, ''), format(C.RESET, ''), ' (', format(self.proxy_manager.current_proxy, ''), ')')))
            print(''.join((format(C.CYAN, ''), '╰', format('─' * box_width, ''), '╯', format(C.RESET, ''))))
            print(''.join(('  ', format(C.BLUE, ''), '[•]', format(C.RESET, ''), ' Đang kết nối thiết lập phiên bảo mật...')))
            sys.stdout.flush()
            try:
                main_response = self.session.get(self.target_url, timeout=(6, 25))
            except Exception as error:
                error_text = str(error)
                is_proxy_error = 'ProxyError' in error_text or 'proxy' in error_text.lower() or (self.proxy_manager and self.proxy_manager.current_proxy and (self.proxy_manager.current_proxy.split(':')[0] in error_text))
                if is_proxy_error and self.proxy_manager:
                    print(''.join(('  ', format(C.RED, ''), '[!] Proxy KiotProxy [', format(self.proxy_manager.current_proxy, ''), '] bị lỗi kết nối hoặc timeout.', format(C.RESET, ''))))
                    print(''.join(('  ', format(C.YELLOW, ''), '[🔄] Đang tự động đổi sang IP Proxy mới từ KiotProxy...', format(C.RESET, ''))))
                    new_proxy = self.proxy_manager.get_current_or_new_proxy(force_new=True)
                    if new_proxy and self.proxy_manager.is_proxy_alive(timeout=3):
                        print(''.join(('  ', format(C.GREEN, ''), '[✓] Đã nhận Proxy mới hoạt động: ', format(self.proxy_manager.current_ip, ''), ' (', format(new_proxy, ''), ')', format(C.RESET, ''))))
                        self.reset_session()
                    else:
                        print(''.join(('  ', format(C.YELLOW, ''), '[!] Mạng 4G/5G hoặc thiết bị không kết nối được tới Proxy (', format(self.proxy_manager.current_proxy or 'N/A', ''), ').', format(C.RESET, ''))))
                        print(''.join(('  ', format(C.CYAN, ''), '[•] Tự động chuyển sang dùng mạng máy trực tiếp để tiếp tục...', format(C.RESET, ''))))
                        self.proxy_manager = {}.get(21361)
                        self.reset_session()
                    continue
                print(''.join(('  ', format(C.RED, ''), '[!] Lỗi kết nối tới máy chủ: ', format(error, ''), format(C.RESET, ''))))
                continue
            if main_response.status_code != 200:
                print(''.join(('  ', format(C.RED, ''), '[!] Máy chủ phản hồi mã lỗi: ', format(main_response.status_code, ''), format(C.RESET, ''))))
                continue
            public_key_match = re.search('-----BEGIN PUBLIC KEY-----.*?-----END PUBLIC KEY-----', main_response.text, re.DOTALL)
            public_key = {}.get(35593)
            if public_key_match:
                try:
                    pem_text = public_key_match.group(0).replace('\\/', '/').replace('\\n', '\n').replace('\\r', '').strip()
                    public_key = serialization.load_pem_public_key(pem_text.encode('utf-8'))
                except Exception:
                    public_key = {}.get(46515)
            if public_key is {}.get(23647):
                public_key = serialization.load_pem_public_key(RSA_PUBLIC_PEM)
            print(''.join(('  ', format(C.BLUE, ''), '[•]', format(C.RESET, ''), ' Đang ký số và gửi gói tin định danh phần cứng (RSA-AESGCM)...')))
            device_aes_key = os.urandom(32)
            encrypted_device_key = public_key.encrypt(device_aes_key, padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA1()), algorithm=hashes.SHA1(), label={}.get(55649)))
            device_iv = os.urandom(12)
            device_payload = {'alias': self.alias, 'dv': json.dumps(self.telemetry), 'ts': int(time.time() * 1000)}
            device_plaintext = json.dumps(device_payload, separators=(',', ':')).encode('utf-8')
            device_aesgcm = AESGCM(device_aes_key)
            device_ciphertext = device_aesgcm.encrypt(device_iv, device_plaintext, {}.get(38135))
            device_packet = bytes([82]) + encrypted_device_key + device_iv + device_ciphertext
            device_response = {}.get(5609)
            for attempt in range(2):
                try:
                    device_response = self.session.post(''.join((format(self.base_origin, ''), '/check/device')), data=device_packet, headers={'Content-Type': 'application/octet-stream', 'x-ce': 'rsa', 'Origin': self.base_origin, 'Referer': self.target_url, 'X-Requested-With': 'XMLHttpRequest'}, timeout=35)
                    break
                except Exception as error:
                    if attempt == 1:
                        print(''.join(('  ', format(C.RED, ''), '[!] Lỗi xác thực thiết bị: ', format(error, ''), format(C.RESET, ''))))
                    time.sleep(1)
            if not device_response or device_response.status_code != 200 or len(device_response.content) < 28:
                print(''.join(('  ', format(C.RED, ''), '[!] Không thể xác thực thiết bị với máy chủ.', format(C.RESET, ''))))
                continue
            try:
                if device_response.text.strip().startswith('{'):
                    task_info = device_response.json()
                    candidate_task_url = task_info.get('url', '')
                else:
                    response_data = device_response.content
                    if response_data and response_data[0] == 83:
                        response_iv = response_data[1:13]
                        response_ciphertext = response_data[13:]
                    else:
                        response_iv = response_data[:12]
                        response_ciphertext = response_data[12:]
                    decrypted_response = device_aesgcm.decrypt(response_iv, response_ciphertext, {}.get(33381))
                    task_info = json.loads(decrypted_response.decode('utf-8'))
                    candidate_task_url = task_info.get('url', '')
            except Exception:
                print(''.join(('  ', format(C.RED, ''), '[!] Lỗi giải mã phản hồi thiết bị.', format(C.RESET, ''))))
                continue
            if not candidate_task_url or any(x in candidate_task_url.lower() for x in ['link999.app', 'octolink.vip', 'link999.win']):
                print(''.join(('  ', format(C.YELLOW, ''), '[⏳] Link rút gọn chưa chuyển hướng sang linkhuongdan.online, đợi 5s kiểm tra lại...', format(C.RESET, ''))))
                time.sleep(5.0)
                return 'NO_REDIRECT_LINKHUONGDAN'
            candidate_task_id = None
            # TUYỆT ĐỐI KHÔNG lấy mã từ link rút gọn (link999.app, octolink.vip, link999.win)
            # CHỈ lấy mã nhiệm vụ khi URL trỏ tới linkhuongdan.online
            if candidate_task_url:
                if any(x in candidate_task_url.lower() for x in ['link999.app', 'octolink.vip', 'link999.win']):
                    candidate_task_id = None
                else:
                    m = re.search(r'linkhuongdan\.online/(?:[^/]+/)*([0-9]+(?:-[0-9]+)?)', candidate_task_url, re.I)
                    if m:
                        candidate_task_id = m.group(1)
                    elif 'linkhuongdan' in candidate_task_url.lower():
                        m2 = re.search(r'/(?:tasks?/)?([0-9]+(?:-[0-9]+)?)/?', candidate_task_url)
                        if m2:
                            candidate_task_id = m2.group(1)
            saw_task_code = True
            if candidate_task_id and not self.is_task_allowed_by_favorites(candidate_task_id):
                print(''.join(('  ', format(C.YELLOW, ''), format(C.BOLD, ''), '[⭐ BỎ QUA] Mã #', format(candidate_task_id, ''), ' KHÔNG NẰM TRONG DANH SÁCH YÊU THÍCH (Chỉ giải mã yêu thích)!', format(C.RESET, ''))))
                print(''.join(('  ', format(C.CYAN, ''), '[🔄] Tự động đổi phiên thiết bị để xoay Task ID khác ngay trên link này... (Lần ', format(task_attempt + 1, ''), '/', format(max_task_attempts, ''), ')', format(C.RESET, ''), '\n')))
                sys.stdout.flush()
                self.reset_session()
                time.sleep(0.05)
                continue

            if candidate_task_id and self.is_task_blacklisted(candidate_task_id):
                root_task_id = candidate_task_id.split('-')[0] if '-' in candidate_task_id else candidate_task_id
                if candidate_task_id in self.SHARED_SESSION_LIMIT or root_task_id in self.SHARED_SESSION_LIMIT:
                    print(''.join(('  ', format(C.YELLOW, ''), format(C.BOLD, ''), '[⛔] PHÁT HIỆN MÃ GIỚI HẠN 24H #', format(candidate_task_id, ''), '!', format(C.RESET, ''))))
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄] Mã này đã hoàn thành hôm nay. Hệ thống tự động mở lại link để đổi cổng khác...', format(C.RESET, ''))))
                else:
                    print(''.join(('  ', format(C.YELLOW, ''), format(C.BOLD, ''), '[⛔] PHÁT HIỆN MÃ BLACKLIST #', format(candidate_task_id, ''), '!', format(C.RESET, ''))))
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄] Mã này đã mất link gốc. Hệ thống tự động mở lại link để đổi cổng khác...', format(C.RESET, ''))))
                sys.stdout.flush()
                continue
            task_url = candidate_task_url
            task_id = candidate_task_id
            print(''.join(('  ', format(C.GREEN, ''), '[✓] Vượt qua kiểm tra thiết bị ban đầu thành công!', format(C.RESET, ''))))
            print(''.join(('  ', format(C.CYAN, ''), '[+] URL nhiệm vụ:', format(C.RESET, ''), ' ', format(C.UNDER, ''), format(task_url, ''), format(C.RESET, ''))))
            print(''.join(('  ', format(C.MAGENTA, ''), '[*] Nhận diện cổng xác thực: Gateway #', format(task_id if task_id else 'Default', ''), format(C.RESET, ''))))
            sys.stdout.flush()
            break
        if not task_url or not task_id or not self.is_task_allowed_by_favorites(task_id):
            if not saw_task_code:
                print(''.join(('  ', format(C.YELLOW, ''), '[⏸️] Link rút gọn đã thử ', format(max_task_attempts, ''), ' lần vẫn KHÔNG tạo được mã nhiệm vụ (không ra linkhuongdan.online)!', format(C.RESET, ''), '\n')))
                sys.stdout.flush()
                return 'NO_TASK_CODE_35X'
            print(''.join(('  ', format(C.YELLOW, ''), '[⭐] Đã xoay phiên ', format(max_task_attempts, ''), ' lần trên link này nhưng không gặp mã yêu thích. Đổi sang nhận link nhiệm vụ khác...', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            return 'SKIPPED_FAVORITES'
        sys.stdout.flush()

        def verify_sponsor_site(domain: str, kw: str='') -> tuple:
            print(''.join(('  ', format(C.BLUE, ''), '[•]', format(C.RESET, ''), ' Đang kết nối kiểm tra và kích hoạt View tự nhiên cho web (', format(domain, ''), ')...')))
            sys.stdout.flush()
            has_button, reachable, sponsor_html = self.simulate_google_search_and_visit(domain, keyword=kw)
            if reachable:
                return (has_button, True)
            dns_endpoints = [''.join(('https://cloudflare-dns.com/dns-query?name=', format(domain, ''), '&type=A')), ''.join(('https://dns.google/resolve?name=', format(domain, ''), '&type=A'))]
            for dns_url in dns_endpoints:
                try:
                    dns_response = requests.get(dns_url, headers={'accept': 'application/dns-json'}, timeout=2)
                    if dns_response.status_code == 200:
                        dns_data = dns_response.json()
                        dns_answers = dns_data.get('Answer', [])
                        resolved_ips = [a.get('data') for a in dns_answers if a.get('data') and (not str(a.get('data')).startswith('127.'))]
                        if resolved_ips:
                            print(''.join(('  ', format(C.YELLOW, ''), '[!] Domain có IP Cloudflare (', format(resolved_ips[0], ''), ') nhưng chưa quét được nút lấy mã trong HTML.', format(C.RESET, ''))))
                            return (False, True)
                except Exception:
                    continue
            return (False, False)
        # ƯU TIÊN HÀNG ĐẦU: QUÉT OCR TRỰC TIẾP TRƯỚC TIÊN TỪ LINKHUONGDAN.ONLINE
        # Ra được domain & key là giải luôn, đồng thời cập nhật GitHub ngầm ở phía sau
        sponsor_domain, sponsor_keyword = get_task_domain_and_keyword_ocr_first(task_id, engine=self) if task_id else ({}.get(12758), '')
        if getattr(self, 'abort_solve', False):
            print(''.join(('  ', format(C.YELLOW, ''), '[🔄 QUAY LẠI CRYPTOLINK] Nhiệm vụ đã dừng do phát hiện lệch cấu hình GitHub. Đang nhận link nhiệm vụ mới...', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            return 'GITHUB_MISMATCH_NEW_TASK'
        session_token = ''
        wait_seconds = 30
        sponsor_origin = ''
        if sponsor_domain:
            pass
        while True:
            if getattr(self, 'abort_solve', False):
                print(''.join(('  ', format(C.YELLOW, ''), '[🔄 QUAY LẠI CRYPTOLINK] Nhiệm vụ đã dừng do phát hiện lệch cấu hình GitHub. Đang nhận link nhiệm vụ mới...', format(C.RESET, ''), '\n')))
                sys.stdout.flush()
                return 'GITHUB_MISMATCH_NEW_TASK'
            if not sponsor_domain:
                print(''.join(('  ', format(C.YELLOW, ''), '[!] Không tìm thấy domain trên GitHub cho Task [', format(task_id, ''), '] (Chế độ tự động). Đang đổi link khác...', format(C.RESET, ''), '\n')))
                return 'RETRY_NEW_LINK'
            has_button, reachable = verify_sponsor_site(sponsor_domain, kw=sponsor_keyword)
            if not has_button:
                if reachable:
                    print(''.join(('  ', format(C.YELLOW, ''), '[!] Ko tìm thấy nút step [', format(sponsor_domain, ''), '].', format(C.RESET, ''))))
                    print(''.join(('  ', format(C.GREEN, ''), '[⚡ TỰ ĐỘNG TIẾP TỤC DÙNG DOMAIN NÀY]', format(C.RESET, ''))))
                else:
                    print(''.join(('  ', format(C.RED, ''), '[!] Domain [', format(sponsor_domain, ''), '] không thể kết nối hoặc không tồn tại.', format(C.RESET, ''))))
                    sponsor_domain = {}.get(9391)
                    return 'RETRY_NEW_LINK'
            sponsor_origin = ''.join(('https://', format(sponsor_domain, '')))
            print(''.join(('  ', format(C.BLUE, ''), '[•]', format(C.RESET, ''), ' Đang nạp cấu hình cổng xác thực (', format(sponsor_domain, ''), ')...')))
            sys.stdout.flush()
            try:
                config_response = self.session.get(''.join((format(self.base_origin, ''), '/statics/jsconfig.js')), headers={'Referer': sponsor_origin + '/', 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'no-cors', 'Sec-Fetch-Dest': 'script'}, timeout=35)
            except Exception:
                config_response = {}.get(24187)
            config_match = re.search('\\(\\s*"([A-Za-z0-9+/=]+)"\\s*,\\s*"([a-f0-9]+)"\\s*\\)', config_response.text) if config_response else {}.get(39003)
            if not config_match:
                print(''.join(('  ', format(C.RED, ''), '[!] Cổng xác thực [', format(sponsor_domain, ''), '] không nhận được cấu hình.', format(C.RESET, ''))))
                print(''.join(('  ', format(C.YELLOW, ''), '[🔄] Đang tự động thử lại link mới...', format(C.RESET, ''), '\n')))
                return 'RETRY_NEW_LINK'
            decoded_config = ''
            try:
                encoded_config, config_key = (config_match.group(1), config_match.group(2))
                cipher_bytes = base64.b64decode(encoded_config)
                ascii_key = config_key.encode('utf-8')
                decoded_ascii = bytes([cipher_bytes[i] ^ ascii_key[i % len(ascii_key)] for i in range(len(cipher_bytes))]).decode('utf-8', errors='ignore')
                if any((k in decoded_ascii for k in ['rd', 'dm', 'token', 'domain'])):
                    decoded_config = decoded_ascii
                else:
                    hex_key = bytes.fromhex(config_key)
                    decoded_hex = bytes([cipher_bytes[i] ^ hex_key[i % len(hex_key)] for i in range(len(cipher_bytes))]).decode('utf-8', errors='ignore')
                    decoded_config = decoded_hex
            except Exception:
                decoded_config = ''
            token_match = re.search('(?:var|const|let)?\\s*(?:rd|token)\\s*=\\s*["\\\']([^"\\\']+)["\\\']', decoded_config)
            session_token = token_match.group(1) if token_match else ''
            if not session_token:
                print(''.join(('  ', format(C.RED, ''), '[!] Không trích xuất được token phiên từ cổng.', format(C.RESET, ''))))
                sponsor_domain = {}.get(60202)
                continue
            print(''.join(('  ', format(C.GREEN, ''), '[✓] Đồng bộ khóa phiên bảo mật thành công! Đang kích hoạt cổng...', format(C.RESET, ''))))
            sys.stdout.flush()
            packet, headers = self.build_signed_packet('/check/job', session_token, sponsor_origin, public_key)
            try:
                job_response = self.session.post(''.join((format(self.base_origin, ''), '/check/job')), data=packet, headers=headers, timeout=35)
                job_data = self.decrypt_packet_response(job_response.content)
            except Exception:
                job_data = {}
            if job_data.get('status') == 'success':
                wait_seconds = int(job_data.get('wait', 30))
                print(''.join(('  ', format(C.GREEN, ''), format(C.BOLD, ''), '[+] ✅ Cổng xác thực hợp lệ! Bắt đầu tiến trình đếm ngược...', format(C.RESET, ''))))
                sys.stdout.flush()
                if task_id and sponsor_domain:
                    try:
                        _tid_key = str(task_id).strip('/')
                        if _tid_key in _GITHUB_VERIFY_PENDING:
                            pass
                        else:
                            _vc = _GITHUB_VERIFIED_CONFIG.get(_tid_key)
                            if _vc:
                                sync_new_task_to_github(task_id, _vc[0], keyword=_vc[1] or '')
                            else:
                                sync_new_task_to_github(task_id, sponsor_domain, keyword=sponsor_keyword)
                    except Exception:
                        pass
                break
            else:
                error_code = job_data.get('code', 'UNKNOWN')
                print(''.join(('  ', format(C.RED, ''), '[!] Xác thực cổng không thành công (', format(error_code, ''), ').', format(C.RESET, ''))))
                print(''.join(('  ', format(C.YELLOW, ''), '💡 Gợi ý: Domain [', format(sponsor_domain, ''), '] chưa chính xác với Task [', format(task_id, ''), '].', format(C.RESET, ''))))
                print(''.join(('  ', format(C.YELLOW, ''), '[🔄] Đang tự động thử lại link mới...', format(C.RESET, ''), '\n')))
                return 'RETRY_NEW_LINK'
        finish_url = {}.get(37233)
        step_index = 1
        current_wait = wait_seconds
        time.sleep(round(random.uniform(float.fromhex('0x1.0000000000000p-1'), float.fromhex('0x1.0000000000000p+0')), 1))
        while step_index <= 6:
            if getattr(self, 'abort_solve', False):
                print(''.join(('  ', format(C.YELLOW, ''), '[🔄 QUAY LẠI CRYPTOLINK] Nhiệm vụ đã dừng do phát hiện lệch cấu hình GitHub. Đang nhận link nhiệm vụ mới...', format(C.RESET, ''), '\n')))
                sys.stdout.flush()
                return 'GITHUB_MISMATCH_NEW_TASK'
            try:
                countdown_packet, countdown_headers = self.build_signed_packet('/check/countdown', session_token, sponsor_origin, public_key)
                self.session.post(''.join((format(self.base_origin, ''), '/check/countdown')), data=countdown_packet, headers=countdown_headers, timeout=20)
            except Exception:
                pass
            # Khi vào Bước 1: Tự động xóa màn hình các log trước đó, dòng 1 luôn là số dư, dòng 2 là thông tin Task
            if step_index == 1:
                os.system('cls' if os.name == 'nt' else 'clear')
                hook = getattr(self, 'status_line_hook', None) or getattr(OctoLinkCommercialEngine, 'STATUS_LINE_HOOK', None)
                if callable(hook):
                    try:
                        hook()
                    except Exception:
                        pass
                kw_str = f", Từ khóa: [{C.YELLOW}{sponsor_keyword}{C.GREEN}]" if sponsor_keyword else ""
                print(f"  {C.GREEN}[✓] Task [{task_id}] -> Domain: [{sponsor_domain}]{kw_str}{C.RESET}")
                sys.stdout.flush()

            base_speed_factor = self.get_current_speed_factor()
            if os.environ.get("OCTOLINK_CRY_FAST_STEPS") == "1" and base_speed_factor >= 0.995:
                step_speed_factor = 1.0 if step_index == 1 else 0.001
            else:
                step_speed_factor = base_speed_factor
            self.execute_countdown_bar(current_wait, step_index, total_steps=4, speed_factor=step_speed_factor)
            time.sleep(float.fromhex('0x1.999999999999ap-3'))
            while True:
                continue_packet, continue_headers = self.build_signed_packet('/check/continue', session_token, sponsor_origin, public_key)
                try:
                    continue_response = self.session.post(''.join((format(self.base_origin, ''), '/check/continue')), data=continue_packet, headers=continue_headers, timeout=35)
                    continue_data = self.decrypt_packet_response(continue_response.content)
                except Exception:
                    continue_data = {}
                if continue_data.get('redirect') or continue_data.get('url') or continue_data.get('status') == 'finish':
                    finish_url = continue_data.get('redirect') or continue_data.get('url')
                    break
                if continue_data.get('code') == 'TIME_NOT_MET':
                    server_message = continue_data.get('message', '')
                    time_match = re.search('\\((\\d+)/(\\d+)s?\\)', server_message)
                    extra_wait = max(2, int(time_match.group(2)) - int(time_match.group(1)) + 2) if time_match else 5
                    self.execute_countdown_bar(extra_wait, step_index, total_steps=4, speed_factor=step_speed_factor)
                    time.sleep(float.fromhex('0x1.999999999999ap-3'))
                    continue
                if continue_data.get('status') == 'success':
                    time.sleep(float.fromhex('0x1.999999999999ap-3'))
                    break
                else:
                    time.sleep(float.fromhex('0x1.0000000000000p-1'))
                    break
            if finish_url:
                break
            step_index += 1
            packet, headers = self.build_signed_packet('/check/job', session_token, sponsor_origin, public_key)
            try:
                job_response = self.session.post(''.join((format(self.base_origin, ''), '/check/job')), data=packet, headers=headers, timeout=35)
                job_data = self.decrypt_packet_response(job_response.content)
            except Exception:
                job_data = {}
            if job_data.get('status') == 'finish' or job_data.get('url') or job_data.get('redirect'):
                finish_url = job_data.get('redirect') or job_data.get('url')
                break
            current_wait = int(job_data.get('wait', continue_data.get('wait', 15)))
        if not finish_url:
            print(''.join(('  ', format(C.RED, ''), '[!] Không nhận được link mở cổng xác thực cuối.', format(C.RESET, ''))))
            return {}.get(10883)
        time.sleep(round(random.uniform(float.fromhex('0x1.0000000000000p+0'), float.fromhex('0x1.8000000000000p+0')), 1))
        print(''.join(('  ', format(C.BLUE, ''), '[•]', format(C.RESET, ''), ' Đã hoàn thành các bước đếm ngược! Đang mở cổng xác thực cuối...')))
        finish_url = urllib.parse.urljoin(self.base_origin, finish_url)
        m_finish = re.search('/(?:tasks?/)?([0-9]+(?:-[0-9]+)?)/?', finish_url)
        if m_finish:
            finish_task_id = m_finish.group(1)
            if self.is_task_blacklisted(finish_task_id):
                print(''.join(('  ', format(C.YELLOW, ''), format(C.BOLD, ''), '[⛔] PHÁT HIỆN LINK TRANG CUỐI ĐÃ NẰM TRONG BLACKLIST: #', format(finish_task_id, ''), '!', format(C.RESET, ''))))
                print(''.join(('  ', format(C.CYAN, ''), '[🔄] Hệ thống tự động đổi sang Gateway nhiệm vụ khác...', format(C.RESET, ''), '\n')))
                sys.stdout.flush()
                return 'RETRY_NEW_LINK'
            if '-' in finish_task_id:
                task_id = finish_task_id
        finish_headers = {'Referer': sponsor_origin + '/', 'Origin': sponsor_origin, 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document', 'Sec-Fetch-User': '?1', 'Upgrade-Insecure-Requests': '1', 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8'}
        finish_html = ''
        finish_response = None
        for _finish_attempt in range(3):
            try:
                finish_response = self.session.get(finish_url, headers=finish_headers, timeout=35)
                finish_html = finish_response.text
                break
            except Exception as error:
                print(''.join(('  ', format(C.YELLOW, ''), '[!] Lỗi tải trang cuối (lần ', format(str(_finish_attempt + 1), ''), '/3): ', format(error, ''), format(C.RESET, ''))))
                if _finish_attempt < 2:
                    time.sleep(2)
        if finish_response is None:
            return {}.get(12241)
        try:
            with open(os.path.join(CURRENT_DIR, 'finish_raw.html'), 'w', encoding='utf-8') as debug_file:
                debug_file.write(finish_html)
        except Exception:
            pass
        destination = self._extract_destination(finish_response, finish_html, finish_url)
        if destination:
            pass
        else:
            if 'DEVICE_LIMIT' in finish_html or 'hoàn thành chiến dịch này trong 24h' in finish_html:
                badge_match = re.search('class=["\\\']badge["\\\'][^>]*>([^<]+)</span>', finish_html)
                badge = badge_match.group(1).strip() if badge_match else 'DEVICE_LIMIT_24H'
                print(''.join(('\n  ', format(C.YELLOW, ''), format(C.BOLD, ''), '[⚠️ GIỚI HẠN MÁY CHỦ]: [', format(badge, ''), ']', format(C.RESET, ''))))
                print(''.join(('  ', format(C.RED, ''), 'Chiến dịch này đã hoàn thành trên IP hiện tại trong 24h qua.', format(C.RESET, ''))))
                if task_id:
                    with self.SHARED_LIMIT_LOCK:
                        self.SHARED_SESSION_LIMIT.add(task_id)
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄] Đã tự động tạm khóa mã Task #', format(task_id, ''), ' trong phiên này để tự động đổi cổng khác.', format(C.RESET, ''))))
                if self.proxy_manager:
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄] Phát hiện đang dùng KiotProxy! Đang tự động đổi sang IP mới để giải phóng IP bị giới hạn...', format(C.RESET, ''))))
                    old_ip = self.proxy_manager.current_ip
                    new_proxy = self.proxy_manager.get_current_or_new_proxy(force_new=True)
                    if new_proxy and self.proxy_manager.current_ip != old_ip:
                        print(''.join(('  ', format(C.GREEN, ''), format(C.BOLD, ''), '[✓] ĐÃ ĐỔI SANG IP MỚI:', format(C.RESET, ''), ' ', format(old_ip, ''), ' ➜ ', format(C.CYAN, ''), format(self.proxy_manager.current_ip, ''), format(C.RESET, ''), ' (', format(self.proxy_manager.current_proxy, ''), ')')))
                    else:
                        print(''.join(('  ', format(C.YELLOW, ''), '[•] Đã cập nhật proxy KiotProxy (IP: ', format(self.proxy_manager.current_ip or 'Proxy', ''), ').', format(C.RESET, ''))))
                    self.reset_session()
                    return 'RETRY_NEW_LINK'
                else:
                    self.reset_session()
                    print(''.join(('  ', format(C.YELLOW, ''), '👉 Gợi ý: Bạn có thể đổi MAC (dùng nút Đổi MAC trong InstantIPv6Rotator / TMAC) hoặc đổi mạng để vượt tiếp nha!', format(C.RESET, ''), '\n')))
                    return None
            else:
                server_err = self.extract_server_error(finish_html)
                if server_err:
                    print(''.join(('  ', format(C.RED, ''), '[!] ❌ Máy chủ thông báo trang cuối: ', format(server_err, ''), format(C.RESET, ''))))
                    if 'IP_MISMATCH' in server_err.upper():
                        print(''.join(('  ', format(C.YELLOW, ''), '[🔄 IP_MISMATCH] Máy chủ báo trùng/xung đột IPv6 ➜ KHÔNG thêm Blacklist! Sẽ xoay IPv6 & nhận nhiệm vụ link999 mới...', format(C.RESET, ''), '\n')))
                        sys.stdout.flush()
                        return 'IP_MISMATCH_RETRY'
                    return 'RETRY_NEW_LINK'
            token_fields_match = re.search('name=["\\\']_Token\\[fields\\]["\\\'][^>]*value=["\\\']([^"\\\']+)["\\\']', finish_html)
            if not token_fields_match:
                token_fields_match = re.search('value=["\\\']([^"\\\']+)["\\\'][^>]*name=["\\\']_Token\\[fields\\]["\\\']', finish_html)
            token_fields = token_fields_match.group(1) if token_fields_match else ''
            token_unlocked_match = re.search('name=["\\\']_Token\\[unlocked\\]["\\\'][^>]*value=["\\\']([^"\\\']+)["\\\']', finish_html)
            if not token_unlocked_match:
                token_unlocked_match = re.search('value=["\\\']([^"\\\']+)["\\\'][^>]*name=["\\\']_Token\\[unlocked\\]["\\\']', finish_html)
            token_unlocked = token_unlocked_match.group(1) if token_unlocked_match else ''
            csrf_match = re.search('name=["\\\']_csrfToken["\\\'][^>]*value=["\\\']([^"\\\']+)["\\\']', finish_html)
            if not csrf_match:
                csrf_match = re.search('value=["\\\']([^"\\\']+)["\\\'][^>]*name=["\\\']_csrfToken["\\\']', finish_html)
            csrf_token = csrf_match.group(1) if csrf_match else self.session.cookies.get('csrfToken', '')
            captcha_id_match = re.search('(?:HOLD_CAPTCHA_CID|cid)\\s*[:=]\\s*[\'\\"]([^\'\\"]+)[\'\\"]', finish_html, re.IGNORECASE)
            if not captcha_id_match:
                captcha_id_match = re.search('id=["\\\']([a-zA-Z0-9_-]{6,25})["\\\'][^>]*class=["\\\'][^"\\\']*hold-captcha', finish_html, re.IGNORECASE)
            if not captcha_id_match:
                captcha_id_match = re.search('data-cid=["\\\']([^"\\\']+)["\\\']', finish_html, re.IGNORECASE)
            if not captcha_id_match:
                captcha_id_match = re.search('/api/captcha/init\\?cid=([a-zA-Z0-9_-]+)', finish_html, re.IGNORECASE)
            trajectory = ''
            if captcha_id_match:
                cid = captcha_id_match.group(1)
                try:
                    timestamp_ms = int(time.time() * 1000)
                    captcha_response = self.session.get(''.join((format(self.base_origin, ''), '/api/captcha/init?cid=', format(cid, ''), '&t=', format(timestamp_ms, ''))), headers={'Referer': finish_url, 'Accept': '*/*'}, timeout=15)
                    if captcha_response.status_code == 200 and len(captcha_response.content) > 10:
                        captcha_params = self.decrypt_hold_captcha_params(captcha_response.content)
                        if captcha_params:
                            trajectory = self.generate_hold_trajectory(captcha_params)
                            print(''.join(('  ', format(C.GREEN, ''), '[✓] Đã giải mã tham số động và tính toán quỹ đạo vòng cung chuẩn 100%!', format(C.RESET, ''))))
                except Exception:
                    pass
            self.session.cookies.set('ab', '2', domain=self.base_domain)
            if not trajectory:
                trajectory = self.generate_hold_trajectory({})
            print(''.join(('  ', format(C.CYAN, ''), '[+] Đang giữ vòng tròn bảo vệ...', format(C.RESET, ''))))
            sys.stdout.flush()
            time.sleep(float.fromhex('0x1.2666666666666p+1'))
            time.sleep(round(random.uniform(float.fromhex('0x1.999999999999ap-1'), float.fromhex('0x1.3333333333333p+0')), 1))
            form_action_match = re.search('<form[^>]+id=["\\\']link-view["\\\'][^>]+action=["\\\']([^"\\\']+)["\\\']', finish_html)
            submit_url = urllib.parse.urljoin(finish_url, form_action_match.group(1)) if form_action_match else finish_url
            form_body_match = re.search('<form[^>]+id=["\\\']link-view["\\\'][^>]*>(.*?)</form>', finish_html, re.DOTALL)
            form_html = form_body_match.group(1) if form_body_match else finish_html
            post_fields = {}
            for input_match in re.finditer('<input[^>]+name=["\\\']([^"\\\']+)["\\\'](?:[^>]*value=["\\\']([^"\\\']*)["\\\'])?', form_html):
                post_fields[input_match.group(1)] = input_match.group(2) or ''
            if '_method' not in post_fields:
                post_fields['_method'] = 'POST'
            if '_csrfToken' not in post_fields and csrf_token:
                post_fields['_csrfToken'] = csrf_token
            if 'action' not in post_fields:
                post_fields['action'] = 'captcha'
            if 'dv' not in post_fields:
                post_fields['dv'] = ''
            if 'f_n' not in post_fields:
                post_fields['f_n'] = 'slc'
            post_fields['captcha_target'] = 'hold_captcha'
            if token_fields and '_Token[fields]' not in post_fields:
                post_fields['_Token[fields]'] = token_fields
            if token_unlocked and '_Token[unlocked]' not in post_fields:
                post_fields['_Token[unlocked]'] = token_unlocked
            if 'hold_captcha_response' in form_html or 'hold_captcha_response' in token_unlocked:
                post_fields['hold_captcha_response'] = trajectory
            try:
                with open(os.path.join(CURRENT_DIR, 'debug_post_fields.json'), 'w', encoding='utf-8') as debug_fields_file:
                    json.dump(post_fields, debug_fields_file, indent=2, ensure_ascii=False)
            except Exception:
                pass
            print(''.join(('  ', format(C.MAGENTA, ''), '[+] Đang tự động gửi xác nhận Captcha bảo vệ...', format(C.RESET, ''))))
            sys.stdout.flush()
            submitted_html = ''
            try:
                submit_response = self.session.post(submit_url, data=post_fields, headers={'Referer': finish_url, 'Origin': self.base_origin, 'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-User': '?1', 'Sec-Fetch-Dest': 'document', 'Upgrade-Insecure-Requests': '1'}, timeout=35, allow_redirects=True)
                submitted_html = submit_response.text
                destination = self._extract_destination(submit_response, submitted_html, finish_url)
            except Exception as error:
                print(''.join(('  ', format(C.RED, ''), '[!] Lỗi gửi xác thực trang cuối: ', format(error, ''), format(C.RESET, ''))))
            if not destination and submitted_html and ('black-hole' in submitted_html.lower()):
                print(''.join(('  ', format(C.YELLOW, ''), '[•] Đang tự động làm mới phiên bảo mật từ máy chủ...', format(C.RESET, ''))))
                time.sleep(float.fromhex('0x1.8000000000000p+0'))
                try:
                    reload_response = self.session.get(finish_url, headers=finish_headers, timeout=30)
                    reloaded_destination = self._extract_destination(reload_response, reload_response.text, finish_url)
                    if reloaded_destination:
                        destination = reloaded_destination
                        submitted_html = reload_response.text
                    else:
                        reload_action_match = re.search('<form[^>]+id=["\\\']link-view["\\\'][^>]+action=["\\\']([^"\\\']+)["\\\']', reload_response.text)
                        reload_submit_url = urllib.parse.urljoin(finish_url, reload_action_match.group(1)) if reload_action_match else finish_url
                        retry_fields = {}
                        for input_match in re.finditer('<input[^>]+name=["\\\']([^"\\\']+)["\\\'](?:[^>]*value=["\\\']([^"\\\']*)["\\\'])?', reload_response.text):
                            retry_fields[input_match.group(1)] = input_match.group(2) or ''
                        retry_fields['captcha_target'] = 'hold_captcha'
                        retry_fields['hold_captcha_response'] = trajectory
                        retry_response = self.session.post(reload_submit_url, data=retry_fields, headers={'Referer': finish_url, 'Origin': self.base_origin, 'Sec-Fetch-Site': 'same-origin', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-User': '?1', 'Sec-Fetch-Dest': 'document', 'Upgrade-Insecure-Requests': '1'}, timeout=35, allow_redirects=True)
                        destination = self._extract_destination(retry_response, retry_response.text, finish_url)
                        if destination:
                            submitted_html = retry_response.text
                except Exception:
                    pass
            if not destination and submitted_html:
                server_err = self.extract_server_error(submitted_html)
                if server_err:
                    print(''.join(('  ', format(C.RED, ''), '[!] ❌ Máy chủ từ chối sau khi giải Captcha: ', format(server_err, ''), format(C.RESET, ''))))
        if destination:
            destination = urllib.parse.urljoin(self.base_origin, destination)
            elapsed = time.time() - self.start_time
            if getattr(self, 'quiet_dest', False) or getattr(OctoLinkCommercialEngine, 'QUIET_DEST', False):
                print(f"⏱️ Thời gian giải : {elapsed:.1f} giây")
                print(f"Link đích: {destination}")
                if HAS_CLIPBOARD:
                    try:
                        pyperclip.copy(destination)
                    except Exception:
                        pass
                return destination
            print(''.join(('  ', format(C.GREEN, ''), format(C.BOLD, ''), '[✓] Vượt mã xác thực thành công!', format(C.RESET, ''), '\n')))
            if show_card:
                box_width = 86
                card_top = ''.join((format(C.GREEN, ''), '╭─ KẾT QUẢ VƯỢT LINK THÀNH CÔNG ', format('─' * (box_width - 31), ''), '╮', format(C.RESET, '')))
                card_bottom = ''.join((format(C.GREEN, ''), '╰', format('─' * box_width, ''), '╯', format(C.RESET, '')))
                card_divider = ''.join((format(C.GREEN, ''), '├', format('─' * box_width, ''), '┤', format(C.RESET, '')))

                def print_result_row(content_str):
                    visible_width = get_visual_width(content_str)
                    padding_width = max(0, box_width - visible_width)
                    print(f"{C.GREEN}│{C.RESET}{content_str}{' ' * padding_width}{C.GREEN}│{C.RESET}")
                print(card_top)
                print_result_row(''.join(('  🎉 ', format(C.BOLD, ''), 'TRẠNG THÁI', format(C.RESET, ''), '       : ', format(C.GREEN, ''), format(C.BOLD, ''), 'HOÀN THÀNH 100%', format(C.RESET, ''))))
                max_destination_length = box_width - 24
                displayed_destination = destination if len(destination) <= max_destination_length else destination[:max_destination_length - 3] + '...'
                print_result_row(''.join(('  👉 ', format(C.BOLD, ''), 'LINK ĐÍCH', format(C.RESET, ''), '        : ', format(C.CYAN, ''), format(C.BOLD, ''), format(displayed_destination, ''), format(C.RESET, ''))))
                print(card_divider)
                print_result_row(''.join(('  ⏱️ ', format(C.YELLOW, ''), 'Thời gian giải', format(C.RESET, ''), '  : ', format(elapsed, '.1f'), ' giây')))
                gateway_text = ''.join(('Gateway #', format(task_id, ''), ' -> ', format(sponsor_domain, '')))
                max_gateway_length = box_width - 24
                displayed_gateway = gateway_text if len(gateway_text) <= max_gateway_length else gateway_text[:max_gateway_length - 3] + '...'
                print_result_row(''.join(('  🛡️ ', format(C.MAGENTA, ''), 'Cổng xác thực', format(C.RESET, ''), '   : ', format(displayed_gateway, ''))))
                if HAS_CLIPBOARD:
                    try:
                        pyperclip.copy(destination)
                        print_result_row(''.join(('  📋 ', format(C.WHITE, ''), 'Bộ nhớ tạm', format(C.RESET, ''), '      : ', format(C.GREEN, ''), 'Đã tự động sao chép link đích vào Clipboard!', format(C.RESET, ''))))
                    except Exception:
                        pass
                print(card_bottom)
                print()
            elif HAS_CLIPBOARD:
                try:
                    pyperclip.copy(destination)
                except Exception:
                    pass
            if HAS_CLIPBOARD:
                try:
                    pyperclip.copy(destination)
                except Exception:
                    pass
            if HAS_WINSOUND:
                try:
                    winsound.MessageBeep(winsound.MB_ICONASTERISK)
                except Exception:
                    pass
            curr_tid = str(task_id).strip('/') if task_id else (getattr(self, 'task_id', '') or getattr(self, 'candidate_task_id', ''))
            if curr_tid and curr_tid != '-':
                if get_domain_source_mode() == 'github':
                    trigger_background_ocr_and_github_sync(curr_tid, force=False)
            if self.proxy_manager and getattr(self, 'enable_auto_proxy_rotation', True):
                ip_changed = self.proxy_manager.record_solve_success()
                if ip_changed and self.proxy_manager.current_proxy:
                    proxy_url = ''.join(('http://', format(self.proxy_manager.current_proxy, '')))
                    self.session.proxies = {'http': proxy_url, 'https': proxy_url}
            return destination
        elif getattr(self, 'mismatch_aborted', False):
            print(''.join(('  ', format(C.YELLOW, ''), '[🔄 QUAY LẠI CRYPTOLINK] Đã cập nhật xong GitHub cho Task lệch! Quay lại nhận link nhiệm vụ mới từ Cryptolink...\n', format(C.RESET, ''))))
            sys.stdout.flush()
            return 'GITHUB_MISMATCH_NEW_TASK'
        else:
            server_err = self.extract_server_error(submitted_html) or self.extract_server_error(finish_html)
            is_ip_mismatch = bool(server_err and 'IP_MISMATCH' in server_err.upper())
            if server_err:
                print(''.join(('  ', format(C.RED, ''), '[!] ❌ Máy chủ từ chối trang cuối: ', format(server_err, ''), format(C.RESET, ''))))
                if is_ip_mismatch:
                    print(''.join(('  ', format(C.YELLOW, ''), '[🔄 IP_MISMATCH] Máy chủ báo trùng/xung đột IP ➜ KHÔNG thêm Blacklist! Sẽ đổi IP & nhận nhiệm vụ mới...', format(C.RESET, ''), '\n')))
            else:
                print(''.join(('  ', format(C.RED, ''), '[!] Không tìm thấy liên kết đích trong phản hồi trang cuối.', format(C.RESET, ''))))
            if task_id and not getattr(self, 'mismatch_aborted', False) and not is_ip_mismatch:
                reason = f"Trang cuối báo: {server_err}" if server_err else "Giải xong captcha nhưng không nhận được link gốc"
                self.add_task_to_blacklist(task_id, reason=reason)
            try:
                with open(os.path.join(CURRENT_DIR, 'debug_final.html'), 'w', encoding='utf-8') as debug_file:
                    debug_file.write(submitted_html or finish_html or '')
            except Exception:
                pass
            if server_err and ('DEVICE_LIMIT' in server_err or '24h' in server_err):
                return 'DEVICE_LIMIT_24H'
            if is_ip_mismatch:
                return 'IP_MISMATCH_RETRY'
            return 'RETRY_NEW_LINK'
_job_queue = queue.Queue()
_last_solved = {}
_latest_solve_result = {'status': 'idle', 'destination': None, 'url': None, 'timestamp': 0}
_active_jobs = {}
_bridge_lock = threading.Lock()

def update_latest_solve_result(status: str, destination: Optional[str]=None, url: Optional[str]=None):
    with _bridge_lock:
        global _latest_solve_result
        _latest_solve_result = {'status': status, 'destination': destination, 'url': url, 'timestamp': time.time()}
        if url:
            _last_solved[url] = dict(_latest_solve_result)

def _start_tampermonkey_bridge_server(port: int=8765):

    class TampermonkeyBridgeHandler(BaseHTTPRequestHandler):

        def log_message(self, format, *args):
            return

        def _send_cors_headers(self):
            self.send_header('Access-Control-Allow-Origin', '*')
            self.send_header('Access-Control-Allow-Methods', 'POST, GET, OPTIONS')
            self.send_header('Access-Control-Allow-Headers', '*')
            self.send_header('Access-Control-Allow-Private-Network', 'true')

        def do_OPTIONS(self):
            self.send_response(200)
            self._send_cors_headers()
            self.end_headers()

        def do_GET(self):
            if self.path.startswith('/latest_result') or self.path.startswith('/result') or self.path.startswith('/api/result'):
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                with _bridge_lock:
                    latest_result = dict(_latest_solve_result)
                self.wfile.write(json.dumps(latest_result, ensure_ascii=False).encode('utf-8'))
                return
            if self.path in ('/status', '/health', '/'):
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(bytes([123, 34, 115, 116, 97, 116, 117, 115, 34, 58, 34, 114, 117, 110, 110, 105, 110, 103, 34, 44, 34, 115, 101, 114, 118, 101, 114, 34, 58, 34, 79, 99, 116, 111, 76, 105, 110, 107, 32, 66, 114, 105, 100, 103, 101, 32, 80, 114, 111, 34, 125]))
                return
            self.send_response(404)
            self._send_cors_headers()
            self.end_headers()

        def do_POST(self):
            if self.path in ('/solve', '/api/solve', '/add_link'):
                content_length = int(self.headers.get('Content-Length', 0))
                request_body = self.rfile.read(content_length).decode('utf-8', errors='ignore')
                try:
                    data = json.loads(request_body)
                except Exception:
                    data = {}
                target_url = data.get('url', '').strip()
                if not target_url:
                    self.send_response(400)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self._send_cors_headers()
                    self.end_headers()
                    response_json = json.dumps({'status': 'error', 'message': 'Thiếu URL hợp lệ'}, ensure_ascii=False)
                    self.wfile.write(response_json.encode('utf-8'))
                    return
                if not target_url.startswith('http://') and (not target_url.startswith('https://')):
                    target_url = 'https://' + target_url
                with _bridge_lock:
                    cached_result = _last_solved.get(target_url)
                    if not cached_result and _latest_solve_result.get('url') == target_url:
                        cached_result = _latest_solve_result
                if cached_result and cached_result.get('status') == 'success' and cached_result.get('destination') and (time.time() - cached_result.get('timestamp', 0) < 300):
                    destination = cached_result['destination']
                    print(''.join(('  ', format(C.GREEN, ''), '[⚡ LINK NÀY VỪA ĐƯỢC GIẢI XONG - TRẢ LẠI KẾT QUẢ NGAY CHO TRÌNH DUYỆT]', format(C.RESET, ''))))
                    print(''.join(('  ', format(C.CYAN, ''), '👉 Link đích:', format(C.RESET, ''), ' ', format(destination, ''), '\n')))
                    sys.stdout.flush()
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self._send_cors_headers()
                    self.end_headers()
                    response_payload = {'status': 'success', 'destination': destination, 'url': target_url, 'timestamp': cached_result.get('timestamp', time.time()), 'elapsed': float.fromhex('0x1.999999999999ap-4')}
                    self.wfile.write(json.dumps(response_payload, ensure_ascii=False).encode('utf-8'))
                    return
                with _bridge_lock:
                    if target_url in _active_jobs:
                        job = _active_jobs[target_url]
                        is_new_job = False
                    else:
                        job = {'url': target_url, 'event': threading.Event(), 'destination': {}.get(23113)}
                        _active_jobs[target_url] = job
                        is_new_job = True
                        _job_queue.put(job)
                job['event'].wait(timeout=600)
                destination = job.get('destination')
                if is_new_job:
                    with _bridge_lock:
                        _active_jobs.pop(target_url, {}.get(49629))
                try:
                    if destination:
                        print(''.join(('  ', format(C.GREEN, ''), format(C.BOLD, ''), '[🚀 ĐÃ TRẢ LINK GỐC VỀ TRÌNH DUYỆT ĐỂ MỞ]', format(C.RESET, ''), '\n')))
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/json; charset=utf-8')
                        self._send_cors_headers()
                        self.end_headers()
                        response_payload = {'status': 'success', 'destination': destination, 'url': target_url, 'timestamp': time.time()}
                        self.wfile.write(json.dumps(response_payload, ensure_ascii=False).encode('utf-8'))
                    else:
                        self.send_response(200)
                        self.send_header('Content-Type', 'application/json; charset=utf-8')
                        self._send_cors_headers()
                        self.end_headers()
                        response_payload = dict(((key, value) for order, key, value in sorted([(0, 'status', 'error'), (1, 'message', 'Không tìm thấy link gốc')], key=lambda item: item[0])))
                        self.wfile.write(json.dumps(response_payload, ensure_ascii=False).encode('utf-8'))
                except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError, OSError):
                    pass
                except Exception:
                    pass
                return
            self.send_response(404)
            self._send_cors_headers()
            self.end_headers()
    try:
        server = ThreadingHTTPServer(('127.0.0.1', port), TampermonkeyBridgeHandler)
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        return server
    except Exception:
        return {}.get(19974)

def check_and_request_admin():
    return None

_stdin_queue = queue.Queue()
_stdin_reader_started = False

def _stdin_reader_worker():
    while True:
        try:
            line = sys.stdin.readline()
            if not line:
                break
            line_str = line.strip()
            if line_str:
                _stdin_queue.put(line_str)
        except Exception:
            break

def read_input_or_job(job_queue: queue.Queue):
    global _stdin_reader_started
    if not _stdin_reader_started and (not sys.stdin.isatty()):
        _stdin_reader_started = True
        threading.Thread(target=_stdin_reader_worker, daemon=True).start()

    buffer = []
    sys.stdout.write(f'{C.CYAN}{C.BOLD}❯{C.RESET} {C.YELLOW}{C.BOLD}[NHẬP LINK]:{C.RESET} ')
    sys.stdout.flush()
    while True:
        # 1. Nhận từ HTTP Job Queue (Tampermonkey Bridge)
        try:
            job = job_queue.get_nowait()
            sys.stdout.write('\r' + ' ' * (len(buffer) + 25) + '\r')
            sys.stdout.flush()
            return ('job', job)
        except queue.Empty:
            pass

        # 2. Nhận từ STDIN Queue (khi chạy dưới dạng pipe/subprocess từ GUI)
        try:
            line = _stdin_queue.get_nowait()
            return ('text', line)
        except queue.Empty:
            pass

        # 3. Khi chạy tương tác trực tiếp trên cửa sổ Terminal CMD
        if sys.platform == 'win32' and msvcrt is not None and sys.stdin.isatty():
            try:
                if msvcrt.kbhit():
                    chars_to_print = []
                    while msvcrt.kbhit():
                        ch = msvcrt.getwch()
                        if ch in ('\r', '\n'):
                            if chars_to_print:
                                sys.stdout.write(''.join(chars_to_print))
                            sys.stdout.write('\n')
                            sys.stdout.flush()
                            return ('text', ''.join(buffer).strip())
                        elif ch == '\x08':
                            if chars_to_print:
                                sys.stdout.write(''.join(chars_to_print))
                                chars_to_print.clear()
                            if buffer:
                                buffer.pop()
                                sys.stdout.write('\x08 \x08')
                                sys.stdout.flush()
                        elif ch == '\x03':
                            raise KeyboardInterrupt
                        elif ch == '\x16':
                            try:
                                pasted = pyperclip.paste().strip()
                                if pasted:
                                    buffer.extend(list(pasted))
                                    chars_to_print.append(pasted)
                            except Exception:
                                pass
                        elif ord(ch) >= 32:
                            buffer.append(ch)
                            chars_to_print.append(ch)
                    if chars_to_print:
                        sys.stdout.write(''.join(chars_to_print))
                        sys.stdout.flush()
            except (KeyboardInterrupt, EOFError):
                raise
            except Exception:
                pass
        time.sleep(0.02)

def main():
    check_and_request_admin()
    hwid = get_machine_hwid()
    if '--engine-worker' not in sys.argv and '--no-banner' not in sys.argv:
        render_banner(hwid)
    saved_config = KiotProxyManager.load_config()
    saved_key = saved_config.get('api_key', '')
    saved_switch = max(1, int(saved_config.get('switch_after_solves', 3)))
    active_key = {}.get(32641)
    active_switch = saved_switch
    if '--engine-worker' not in sys.argv and '--no-banner' not in sys.argv:
        print(''.join(('\n  ', format(C.CYAN, ''), '╭──────────────────────────────────────────────────────────────╮', format(C.RESET, ''))))
        print(''.join(('  ', format(C.CYAN, ''), '│', format(C.RESET, ''), '  🌐 ', format(C.BOLD, ''), 'CẤU HÌNH KẾT NỐI MẠNG / PROXY XOAY IP (KIOTPROXY)', format(C.RESET, ''), '           ', format(C.CYAN, ''), '│', format(C.RESET, ''))))
        print(''.join(('  ', format(C.CYAN, ''), '╰──────────────────────────────────────────────────────────────╯', format(C.RESET, ''))))
    port = 111
    cli_url = {}.get(63142)
    no_proxy = False
    proxy_key = {}.get(27819)
    i = 1
    while i < len(sys.argv):
        arg = sys.argv[i].strip()
        if arg in ('--port', '-p') and i + 1 < len(sys.argv):
            try:
                port = int(sys.argv[i + 1])
                i += 1
            except ValueError:
                pass
        elif arg.startswith('--port='):
            try:
                port = int(arg.split('=', 1)[1])
            except ValueError:
                pass
        elif arg in ('--no-proxy', '-np'):
            no_proxy = True
        elif arg in ('--key', '-k') and i + 1 < len(sys.argv):
            proxy_key = sys.argv[i + 1].strip()
            i += 1
        elif arg.isdigit():
            port = int(arg)
        elif arg.startswith('http://') or arg.startswith('https://'):
            cli_url = arg
        i += 1
    if sys.platform == 'win32':
        try:
            ctypes = __import__('importlib').import_module('ctypes')
            ctypes.windll.kernel32.SetConsoleTitleW(''.join(('OctoLink Auto Solver [Cổng ', format(port, ''), ']')))
        except Exception:
            pass
    if no_proxy:
        print(''.join(('  ', format(C.GREEN, ''), '[⚡ TỰ ĐỘNG CHỌN]', format(C.RESET, ''), ' Chạy trực tiếp IP máy (Tùy chọn --no-proxy)\n')))
        active_key = {}.get(34466)
        active_switch = 3
    elif proxy_key:
        print(''.join(('  ', format(C.GREEN, ''), '[⚡ TỰ ĐỘNG CHỌN]', format(C.RESET, ''), ' Dùng Proxy Key từ tham số: ', format(proxy_key[:4], ''), '...', format(proxy_key[-4:] if len(proxy_key) > 8 else '', ''), '\n')))
        active_key = proxy_key
        active_switch = saved_switch
    elif saved_key:
        masked_key = saved_key[:4] + '...' + saved_key[-4:] if len(saved_key) > 8 else saved_key
        print(''.join(('  ', format(C.YELLOW, ''), '[ℹ] KiotProxy đã lưu:', format(C.RESET, ''), ' ', format(C.CYAN, ''), format(masked_key, ''), format(C.RESET, ''), ' │ Đổi IP sau mỗi: ', format(C.GREEN, ''), format(C.BOLD, ''), format(saved_switch, ''), ' link', format(C.RESET, ''))))
        print(''.join(('  ', format(C.GREEN, ''), '[⚡ TỰ ĐỘNG CHỌN]', format(C.RESET, ''), ' Sử dụng cấu hình Proxy đã lưu (', format(C.CYAN, ''), format(masked_key, ''), format(C.RESET, ''), ')\n')))
        active_key = saved_key
        active_switch = saved_switch
    else:
        print(''.join(('  ', format(C.GREEN, ''), '[⚡ TỰ ĐỘNG CHỌN]', format(C.RESET, ''), ' Sử dụng kết nối mạng trực tiếp từ máy (Không dùng proxy)\n')))
        active_key = {}.get(956)
        active_switch = 3
    proxy_manager = KiotProxyManager(active_key, switch_after_solves=active_switch) if active_key else {}.get(39897)
    if proxy_manager and proxy_manager.current_proxy:
        if not proxy_manager.is_proxy_alive(timeout=2):
            print(''.join(('  ', format(C.YELLOW, ''), '[!] Proxy hiện tại [', format(proxy_manager.current_proxy, ''), '] không phản hồi. Đang thử xin cấp mới...', format(C.RESET, ''))))
            proxy_manager.get_current_or_new_proxy(force_new=True)
        proxy_alive = proxy_manager.is_proxy_alive(timeout=2)
        remaining_ttc = proxy_manager.get_remaining_ttc()
        ttc_info = ''.join((' │ TTC: Chờ ', format(remaining_ttc, ''), 's')) if remaining_ttc > 0 else ' │ TTC: Sẵn sàng đổi'
        status_color = C.GREEN if proxy_alive else C.RED
        status_text = 'Đang hoạt động' if proxy_alive else 'Không thể kết nối'
        print(''.join(('  ', format(C.GREEN, ''), '[✓] Đã kích hoạt KiotProxy:', format(C.RESET, ''), ' IP: ', format(C.CYAN, ''), format(proxy_manager.current_ip or 'Proxy', ''), format(C.RESET, ''), ' (', format(proxy_manager.current_proxy, ''), ') [', format(status_color, ''), format(status_text, ''), format(C.RESET, ''), '] │ Đổi IP sau mỗi ', format(C.GREEN, ''), format(C.BOLD, ''), format(active_switch, ''), ' link', format(C.RESET, ''), format(ttc_info, ''))))
        if not proxy_alive:
            print(''.join(('  ', format(C.YELLOW, ''), '💡 LƯU Ý MẠNG: Nếu mạng của bạn chặn cổng Proxy, bạn hãy chạy kèm --no-proxy nhé!', format(C.RESET, ''), '\n')))
        else:
            print()
    elif active_key:
        print(''.join(('  ', format(C.YELLOW, ''), '[!] Không thể lấy proxy từ KiotProxy (kiểm tra lại Key hoặc số dư). Chạy bằng IP máy trực tiếp.', format(C.RESET, ''), '\n')))
        proxy_manager = {}.get(20087)
    engine = OctoLinkCommercialEngine(proxy_manager=proxy_manager)
    server = _start_tampermonkey_bridge_server(port=port)
    if cli_url:
        print(''.join((format(C.CYAN, ''), '──────────────────────────────────────────────────────────────────────────────────────────', format(C.RESET, ''))))
        engine.solve(cli_url, auto_confirm=True, open_browser=False)
        return
    if server:
        print(''.join(('  ', format(C.CYAN, ''), '🚀 Server cầu nối Tampermonkey đang hoạt động tại cổng ', format(C.BOLD, ''), format(C.YELLOW, ''), format(port, ''), format(C.RESET, ''), '...')))
        print(''.join(('  ', format(C.GRAY, ''), 'Endpoint: http://127.0.0.1:', format(port, ''), ' | Nhận link tự động từ Tampermonkey.', format(C.RESET, ''), '\n')))
    else:
        print(''.join(('  ', format(C.RED, ''), '[!] LỖI: Không thể khởi chạy Server tại cổng ', format(port, ''), '. Có thể cổng đang bị chiếm dụng!', format(C.RESET, ''), '\n')))
    while True:
        try:
            input_kind, input_item = read_input_or_job(_job_queue)
        except (KeyboardInterrupt, EOFError):
            print(''.join(('\n', format(C.GREEN, ''), 'Cảm ơn bạn đã sử dụng OctoLink Commercial Enterprise Edition! Tạm biệt.', format(C.RESET, ''))))
            break
        if input_kind == 'job':
            job = input_item
            target_url = job.get('url', '').strip()
            with _bridge_lock:
                cached_result = _last_solved.get(target_url)
            if cached_result and cached_result.get('status') == 'success' and cached_result.get('destination') and (time.time() - cached_result.get('timestamp', 0) < 300):
                job['destination'] = cached_result['destination']
                job['event'].set()
                continue
            print('╭──────────────────────────────────────────────────────────────────────────╮')
            print('│ 📥 [TAMPERMONKEY] Tự động nhận link từ trình duyệt:                   │')
            print(''.join(('│ 🔗 ', format(target_url, '<70'), ' │')))
            print('╰──────────────────────────────────────────────────────────────────────────╯\n')
            sys.stdout.flush()
            update_latest_solve_result('processing', {}.get(60830), target_url)
            destination = {}.get(16876)
            for attempt in range(5):
                solve_result = engine.solve(target_url, auto_confirm=True, open_browser=False)
                if solve_result and solve_result not in ('RETRY_NEW_LINK', 'DEVICE_LIMIT_24H', 'SKIPPED_FAVORITES', 'GITHUB_MISMATCH_NEW_TASK', 'IP_MISMATCH_RETRY'):
                    destination = solve_result
                    break
                if solve_result == 'GITHUB_MISMATCH_NEW_TASK':
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄 CRYPTOLINK] Đã hủy link cũ và cập nhật xong GitHub! Đang nhận nhiệm vụ link999 mới từ Cryptolink...\n', format(C.RESET, ''))))
                    sys.stdout.flush()
                    update_latest_solve_result('mismatch_retry', None, target_url)
                    break
                if solve_result == 'IP_MISMATCH_RETRY':
                    print(''.join(('  ', format(C.YELLOW, ''), '[🌐 IP_MISMATCH] Trùng IPv6 ➜ Không blacklist! Đang xoay IPv6 & nhận nhiệm vụ link999 mới...\n', format(C.RESET, ''))))
                    sys.stdout.flush()
                    break
                if solve_result == 'RETRY_NEW_LINK':
                    print(''.join(('  ', format(C.YELLOW, ''), '[🔄] Đang khởi động lại link với cổng nhiệm vụ mới... (Lần ', format(attempt + 2, ''), '/5)', format(C.RESET, ''), '\n')))
                    time.sleep(1)
            if destination:
                update_latest_solve_result('success', destination, target_url)
            elif solve_result == 'IP_MISMATCH_RETRY':
                update_latest_solve_result('ip_mismatch', None, target_url)
            else:
                update_latest_solve_result('error', None, target_url)
            job['destination'] = destination
            job['event'].set()
        elif input_kind == 'text':
            user_input = input_item
            if user_input.lower() in ['bl', 'blacklist']:
                blacklist = sorted(list(OctoLinkCommercialEngine.load_blacklist()))
                print(''.join(('\n  ', format(C.CYAN, ''), '📋 DANH SÁCH BLACKLIST HIỆN TẠI (', format(len(blacklist), ''), ' mã):', format(C.RESET, ''))))
                print(''.join(('  ', format(C.GRAY, ''), format(', '.join(blacklist), ''), format(C.RESET, ''), '\n')))
                try:
                    task_id_to_add = input('  👉 Nhập mã Task ID muốn thêm vào Blacklist (hoặc Enter để quay lại): ').strip()
                    if task_id_to_add:
                        engine.add_task_to_blacklist(task_id_to_add, reason='Người dùng thêm thủ công từ menu chính')
                except (KeyboardInterrupt, EOFError):
                    pass
                continue
            if user_input.lower() in ['exit', 'quit', 'q']:
                print(''.join(('\n', format(C.GREEN, ''), 'Cảm ơn bạn đã sử dụng OctoLink Commercial Enterprise Edition! Tạm biệt.', format(C.RESET, ''))))
                break
            target_url = user_input
            if not target_url.startswith('http://') and (not target_url.startswith('https://')):
                target_url = 'https://' + target_url
            destination = {}.get(9659)
            update_latest_solve_result('processing', {}.get(34177), target_url)
            for attempt in range(5):
                solve_result = engine.solve(target_url, auto_confirm=True, open_browser=False)
                if solve_result and solve_result not in ('RETRY_NEW_LINK', 'DEVICE_LIMIT_24H', 'SKIPPED_FAVORITES', 'GITHUB_MISMATCH_NEW_TASK', 'IP_MISMATCH_RETRY'):
                    destination = solve_result
                    break
                if solve_result == 'GITHUB_MISMATCH_NEW_TASK':
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄 CRYPTOLINK] Đã hủy link cũ và cập nhật xong GitHub! Đang nhận nhiệm vụ link999 mới từ Cryptolink...\n', format(C.RESET, ''))))
                    sys.stdout.flush()
                    update_latest_solve_result('mismatch_retry', None, target_url)
                    break
                if solve_result == 'IP_MISMATCH_RETRY':
                    print(''.join(('  ', format(C.YELLOW, ''), '[🌐 IP_MISMATCH] Trùng IPv6 ➜ Không blacklist! Đang xoay IPv6 & nhận nhiệm vụ link999 mới...\n', format(C.RESET, ''))))
                    sys.stdout.flush()
                    break
                if solve_result == 'RETRY_NEW_LINK':
                    print(''.join(('  ', format(C.YELLOW, ''), '[🔄] Đang khởi động lại link với cổng nhiệm vụ mới... (Lần ', format(attempt + 2, ''), '/5)', format(C.RESET, ''), '\n')))
                    time.sleep(1)
            if destination:
                update_latest_solve_result('success', destination, target_url)
            elif solve_result == 'IP_MISMATCH_RETRY':
                update_latest_solve_result('ip_mismatch', None, target_url)
            else:
                update_latest_solve_result('error', None, target_url)
if __name__ == '__main__':
    print('\n===========================================================================')
    print('  [!] THÔNG BÁO BẢO MẬT: ĐÂY LÀ MODULE NỘI BỘ (INTERNAL ENGINE MODULE)!')
    print('  [!] Không thể khởi chạy độc lập tệp tin này.')
    print('  👉 Vui lòng khởi động công cụ bằng cách click đúp vào: CHAY_TOOL.bat')
    print('===========================================================================\n')
    try:
        input('Nhấn phím Enter để thoát...')
    except EOFError:
        pass
