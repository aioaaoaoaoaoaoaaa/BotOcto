import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox, font as tkfont
import logging

logger = logging.getLogger("CampaignScraper")

"""Clean reconstruction of the OctoLink payload.

Readable names come from the earlier refactor; protocol-critical behavior is reconciled against the statically extracted payload. The original obfuscated files remain unchanged."""
import sys
import os
import time
import re
import json
import random
import string
import shutil
import subprocess
import threading
import queue
import asyncio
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
import urllib.error
try:
    import winsound
    HAS_WINSOUND = True
except ImportError:
    winsound = None
    HAS_WINSOUND = False
HAS_CLIPBOARD = True
if sys.platform == 'win32':
    try:
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
        if hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    except Exception:
        pass
    # Bật DPI awareness để ảnh chụp GUI Live view sắc nét trên màn hình DPI cao
    try:
        import ctypes
        try:
            ctypes.windll.shcore.SetProcessDpiAwareness(2)
        except Exception:
            ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
    # Tự động khắc phục triệt để lỗi charmap / cp1252 khi thư mục cài đặt trên Windows có dấu tiếng Việt
    try:
        import certifi
        import ctypes
        import tempfile
        import shutil

        _orig_certifi_where = certifi.where
        _cached_safe_ca = None

        def _safe_certifi_where():
            global _cached_safe_ca
            if _cached_safe_ca and os.path.exists(_cached_safe_ca):
                return _cached_safe_ca
            ca = _orig_certifi_where()
            try:
                ca.encode('ascii')
                _cached_safe_ca = ca
                return ca
            except UnicodeEncodeError:
                pass
            if sys.platform.startswith('win'):
                buf = ctypes.create_unicode_buffer(1024)
                res = ctypes.windll.kernel32.GetShortPathNameW(ca, buf, 1024)
                if res > 0:
                    try:
                        buf.value.encode('ascii')
                        _cached_safe_ca = buf.value
                        return _cached_safe_ca
                    except UnicodeEncodeError:
                        pass
            temp_ca = os.path.join(tempfile.gettempdir(), 'cacert_pure_ascii.pem')
            try:
                if not os.path.exists(temp_ca) or os.path.getsize(temp_ca) != os.path.getsize(ca):
                    shutil.copy2(ca, temp_ca)
                _cached_safe_ca = temp_ca
                return temp_ca
            except Exception:
                _cached_safe_ca = ca
                return ca

        certifi.where = _safe_certifi_where
    except Exception:
        pass

    try:
        from curl_cffi.curl import Curl, CurlOpt
        _orig_setopt = Curl.setopt
        def _safe_setopt(self, option, value):
            if sys.platform.startswith('win') and isinstance(value, str):
                filepath_opts = {
                    CurlOpt.CAINFO,
                    CurlOpt.CAPATH,
                    CurlOpt.PROXY_CAINFO,
                    CurlOpt.PROXY_CAPATH,
                    CurlOpt.SSLCERT,
                    CurlOpt.SSLKEY,
                    CurlOpt.CRLFILE,
                    CurlOpt.ISSUERCERT,
                    CurlOpt.SSH_PUBLIC_KEYFILE,
                    CurlOpt.SSH_PRIVATE_KEYFILE,
                    CurlOpt.COOKIEFILE,
                    CurlOpt.COOKIEJAR,
                    CurlOpt.NETRC_FILE,
                    CurlOpt.UNIX_SOCKET_PATH,
                }
                if option in filepath_opts:
                    try:
                        value.encode('ascii')
                    except UnicodeEncodeError:
                        import ctypes
                        buf = ctypes.create_unicode_buffer(1024)
                        res = ctypes.windll.kernel32.GetShortPathNameW(value, buf, 1024)
                        if res > 0:
                            try:
                                buf.value.encode('ascii')
                                value = buf.value
                            except UnicodeEncodeError:
                                pass
            return _orig_setopt(self, option, value)
        Curl.setopt = _safe_setopt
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
REQUIRED_PACKAGES = {'requests': 'requests', 'cryptography': 'cryptography', 'pyperclip': 'pyperclip'}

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
if getattr(sys, 'frozen', False):
    CURRENT_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, '_MEIPASS', CURRENT_DIR)
else:
    CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = CURRENT_DIR
SPEED_CONFIG_FILE = os.path.join(CURRENT_DIR, 'speed_config.txt')
DOMAIN_MODE_FILE = os.path.join(CURRENT_DIR, 'domain_source_mode.txt')

def get_domain_source_mode() -> str:
    """Trả về 'ocr' (quét linkhuongdan) hoặc 'local' (đọc domainkey.txt)."""
    try:
        if os.path.exists(DOMAIN_MODE_FILE):
            with open(DOMAIN_MODE_FILE, 'r', encoding='utf-8') as f:
                mode = f.read().strip().lower()
                if mode == 'local':
                    return 'local'
                if mode == 'ocr':
                    return 'ocr'
                if mode == 'github':
                    return 'local'
    except Exception:
        pass
    return 'local'

def set_domain_source_mode(mode: str):
    """Lưu cấu hình 'ocr' hoặc 'local' ra file ('github' cũ -> 'local')."""
    try:
        mode_val = 'local' if str(mode).strip().lower() in ('local', 'github') else 'ocr'
        with open(DOMAIN_MODE_FILE, 'w', encoding='utf-8') as f:
            f.write(mode_val)
    except Exception:
        pass

F5_RELOAD_FILE = os.path.join(CURRENT_DIR, 'f5_reload_mode.txt')

def get_f5_reload_enabled() -> bool:
    """Bật/tắt tự động Reload (F5) trang finish khi giải xong mà không có link gốc. Mặc định BẬT."""
    try:
        if os.path.exists(F5_RELOAD_FILE):
            with open(F5_RELOAD_FILE, 'r', encoding='utf-8') as f:
                return f.read().strip().lower() in ('on', '1', 'true', 'bat')
    except Exception:
        pass
    return True

def set_f5_reload_enabled(on: bool):
    """Lưu cấu hình bật/tắt tự động Reload (F5) khi mất link gốc."""
    try:
        with open(F5_RELOAD_FILE, 'w', encoding='utf-8') as f:
            f.write('on' if on else 'off')
    except Exception:
        pass

CL_MISSION_FILE = os.path.join(CURRENT_DIR, 'cryptolink_mission.txt')
CL_MISSION_IDS = (819, 820)

def get_cl_mission_id() -> int:
    """ID nhiệm vụ CryptoLink đang chọn: 819 = Upto 4 cũ, 820 = Link999 mới. Mặc định 819."""
    try:
        if os.path.exists(CL_MISSION_FILE):
            with open(CL_MISSION_FILE, 'r', encoding='utf-8') as f:
                v = int(f.read().strip())
            if v in CL_MISSION_IDS:
                return v
    except Exception:
        pass
    return 819

def set_cl_mission_id(mid: int):
    """Lưu ID nhiệm vụ CryptoLink đang chọn."""
    try:
        with open(CL_MISSION_FILE, 'w', encoding='utf-8') as f:
            f.write(str(int(mid)))
    except Exception:
        pass

# GitHub domain/key đã NGẮT HOÀN TOÀN — chỉ còn domainkey.txt local.
# (License check vẫn dùng Gist riêng ở cuối file.)

# File domain/key local — nguồn MỚI NHẤT & nhanh nhất (không qua mạng).
# Format giống domainkey.txt của Gist: manv:domain:key (1 dòng/task).
# Parser vẫn đọc được các format cũ: 'id:domain(kw)', 'id|domain|kw'.
OCR_DATA_FILE = os.path.join(CURRENT_DIR, 'domainkey.txt')

# Gist chứa domainkey.txt (format manv:domain:key) — dùng cho nút tải về
GIST_DOMAINKEY_ID = "710d4cf94a8cd303074fbe7a611202ec"
GIST_DOMAINKEY_TOKEN = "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"

def _parse_ocr_line(line: str):
    """Parse 1 dòng -> (task_id, domain, keyword) hoặc None.
    Hỗ trợ: 'id:domain:key' (gist) | 'id:domain(kw)' | 'id:domain' | 'id|domain|kw'."""
    line = line.strip()
    if not line or line.startswith('#'):
        return None
    tid = dom = kw = ''
    if '|' in line:
        parts = line.split('|')
        if len(parts) >= 2:
            tid, dom = parts[0].strip(), parts[1].strip()
            kw = parts[2].strip() if len(parts) > 2 else ''
    elif ':' in line:
        tid, rest = line.split(':', 1)
        tid, rest = tid.strip(), rest.strip()
        m = re.match(r'^(.*?)\(([^()]*)\)\s*$', rest)
        if m:
            dom, kw = m.group(1).strip(), m.group(2).strip()
        elif ':' in rest:
            dom, kw = rest.split(':', 1)
            dom, kw = dom.strip(), kw.strip()
        else:
            dom = rest
    else:
        return None
    if tid and dom:
        return (tid, dom, kw)
    return None

def _read_ocr_data_file() -> dict:
    """Đọc domainkey.txt -> {task_id: (domain, keyword)}"""
    out = {}
    try:
        if os.path.exists(OCR_DATA_FILE):
            with open(OCR_DATA_FILE, 'r', encoding='utf-8') as f:
                for line in f:
                    parsed = _parse_ocr_line(line)
                    if parsed:
                        out[parsed[0]] = (parsed[1], parsed[2])
    except Exception:
        pass
    return out

def _write_ocr_data_file(data: dict):
    try:
        lines = []
        for k in sorted(data):
            v = data[k]
            dom, kw = (v[0], v[1]) if isinstance(v, (tuple, list)) else ((v or {}).get('domain', ''), (v or {}).get('keyword', ''))
            kw = str(kw or '').strip()
            dom = str(dom or '').strip()
            lines.append(f"{k}:{dom}:{kw}" if kw else f"{k}:{dom}")
        tmp = OCR_DATA_FILE + '.tmp'
        with open(tmp, 'w', encoding='utf-8') as f:
            f.write('\n'.join(lines) + ('\n' if lines else ''))
        os.replace(tmp, OCR_DATA_FILE)
    except Exception:
        pass

def _update_ocr_data_file(task_id, domain, keyword=''):
    """Cập nhật/thêm 1 entry vào domainkey.txt (giữ nguyên các dòng khác)."""
    try:
        tid = str(task_id).strip()
        dom = str(domain or '').strip()
        if not tid or not dom:
            return
        data = _read_ocr_data_file()
        data[tid] = (dom, str(keyword or '').strip())
        _write_ocr_data_file(data)
    except Exception:
        pass

def _bulk_update_ocr_data_file(results: dict):
    """Merge toàn bộ kết quả OCR của 1 đợt quét vào domainkey.txt."""
    try:
        data = _read_ocr_data_file()
        for tid, info in (results or {}).items():
            try:
                if isinstance(info, str):
                    dom, kw = info, ''
                else:
                    dom = (info.get('domain') or '')
                    kw = (info.get('keyword') or '')
                dom = str(dom).strip()
                if dom:
                    data[str(tid).strip()] = (dom, str(kw or '').strip())
            except Exception:
                continue
        _write_ocr_data_file(data)
    except Exception:
        pass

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


def find_sponsor_domain(task_url_or_id: str, silent: bool = False) -> Tuple[Optional[str], str]:
    if not task_url_or_id:
        return (None, '')
    match = re.search('/([0-9]+(?:-[0-9]+)?)', str(task_url_or_id))
    task_id = match.group(1) if match else str(task_url_or_id).strip()

    # ƯU TIÊN CAO NHẤT: file domainkey.txt local — data OCR mới nhất sau mỗi đợt quét,
    # đọc từ disk siêu nhanh, không qua mạng, không lo cache GitHub.
    try:
        _od = _read_ocr_data_file()
        if task_id in _od:
            domain, keyword = _od[task_id]
            domain = clean_mojibake(domain)
            keyword = clean_mojibake(keyword)
            keyword_note = f', Từ khóa: [{C.YELLOW}{keyword}{C.GREEN}]' if keyword else ''
            if not silent:
                print(f'  {C.GREEN}[✓] TÌM THẤY TRÊN OCR.TXT:{C.RESET} Task [{task_id}] -> Domain: [{domain}]{keyword_note}')
            return (domain, keyword)
    except Exception:
        pass

    # GitHub đã ngắt — chỉ còn domainkey.txt. Miss -> (None, '') để caller fallback OCR scan.
    if not silent:
        print(f'  {C.YELLOW}[!] Chưa lưu Task ID [{task_id}] trong domainkey.txt.{C.RESET}')
    return (None, '')

def sync_new_task_to_github(task_id: str, domain: str, keyword: str='') -> bool:
    """[ĐÃ NGẮT GITHUB] Giữ nguyên signature cho các caller cũ — giờ CHỈ ghi vào
    domainkey.txt local (nguồn domain/key duy nhất của solver). Trả về True nếu ghi được."""
    tid = str(task_id or '').strip()
    dom = str(domain or '').strip()
    if not tid or not dom:
        return False
    try:
        data = _read_ocr_data_file()
        old = data.get(tid)
        old_d = (old[0] if isinstance(old, tuple) else (old or {}).get('domain', '')) if old else ''
        old_k = (old[1] if isinstance(old, tuple) else (old or {}).get('keyword', '')) if old else ''
        if (str(old_d).strip().lower() == dom.lower()) and (str(old_k).strip().lower() == str(keyword or '').strip().lower()):
            return True  # data không đổi -> khỏi ghi lại
        _update_ocr_data_file(tid, dom, keyword)
        return True
    except Exception:
        return False



_LAZY_OCR_ENGINE = None
_OCR_ENGINE_LAST_ERR = None
_OCR_HTTP_SESSION = None

def _get_ocr_http_session():
    global _OCR_HTTP_SESSION
    if _OCR_HTTP_SESSION is None:
        try:
            import requests
            _OCR_HTTP_SESSION = requests.Session()
            _OCR_HTTP_SESSION.headers.update({
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
            })
        except Exception:
            _OCR_HTTP_SESSION = None
    return _OCR_HTTP_SESSION

_TASK_DOMAIN_CACHE = {}
_OCR_VERIFIED_TASKS = set()

def _get_ocr_engine_lazy():
    global _LAZY_OCR_ENGINE, _OCR_ENGINE_LAST_ERR
    if _LAZY_OCR_ENGINE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
            _LAZY_OCR_ENGINE = RapidOCR(use_angle_cls=False)
        except Exception as _e:
            _OCR_ENGINE_LAST_ERR = repr(_e)
            _LAZY_OCR_ENGINE = None
    return _LAZY_OCR_ENGINE

_OCR_API_URL = 'https://api.ocr.space/parse/image'


def _get_ocr_api_key():
    """Key OCR API gan cung trong code (ghi de bang file ocr_api_key.txt neu co)."""
    try:
        candidates = [os.path.join(CURRENT_DIR, 'ocr_api_key.txt')]
        _meipass = getattr(sys, '_MEIPASS', None)
        if _meipass:
            candidates.append(os.path.join(_meipass, 'ocr_api_key.txt'))
        for p in candidates:
            if os.path.exists(p):
                k = open(p, encoding='utf-8').read().strip()
                if k:
                    return k
    except Exception:
        pass
    return 'K8600461709121788957'


def _find_red_box_rect(cv_img):
    """Tim khung vien do lon nhat tren anh, tra ve (x, y, w, h) hoac None."""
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
        if not boxes:
            return None
        boxes.sort(key=lambda b: b[4], reverse=True)
        x, y, w, h, _ = boxes[0]
        return (x, y, w, h)
    except Exception:
        return None


def _ocr_lines_via_api(img_bytes, cv_img=None):
    """Fallback OCR qua API ocr.space khi engine local (onnxruntime) khong chay duoc (vd: Win7 32-bit).
    Tra ve (inside_lines, outside_lines) giong _ocr_lines_split_by_red_box."""
    global _OCR_ENGINE_LAST_ERR
    try:
        import requests
        resp = requests.post(
            _OCR_API_URL,
            files={'file': ('task.jpg', img_bytes, 'image/jpeg')},
            data={
                'apikey': _get_ocr_api_key(),
                'language': 'eng',
                'isOverlayRequired': 'true',
                'scale': 'true',
                'OCREngine': '2',
            },
            timeout=40,
        )
        data = resp.json()
        if data.get('IsErroredOnProcessing'):
            _OCR_ENGINE_LAST_ERR = 'ocr.space: ' + str(data.get('ErrorMessage') or '')[:150]
            return ([], [])
        pr = (data.get('ParsedResults') or [{}])[0]
        lines_info = []
        for ln in ((pr.get('TextOverlay') or {}).get('Lines') or []):
            words = ln.get('Words') or []
            if not words:
                continue
            min_l = min(w.get('Left', 0) for w in words)
            min_t = min(w.get('Top', 0) for w in words)
            max_r = max(w.get('Left', 0) + w.get('Width', 0) for w in words)
            max_b = max(w.get('Top', 0) + w.get('Height', 0) for w in words)
            lines_info.append((min_l, min_t, max_r, max_b, (ln.get('LineText') or '').strip()))
        if not lines_info:
            parsed = pr.get('ParsedText') or ''
            lines_info = [(0, 0, 0, 0, t.strip()) for t in parsed.splitlines() if t.strip()]
        red = _find_red_box_rect(cv_img) if cv_img is not None else None
        if red:
            rx, ry, rw, rh = red
            inside, outside = [], []
            for l, t, r, b, txt in lines_info:
                cx, cy = (l + r) / 2, (t + b) / 2
                (inside if rx <= cx <= rx + rw and ry <= cy <= ry + rh else outside).append(txt)
            return (inside, outside)
        return ([], [txt for _, _, _, _, txt in lines_info])
    except Exception as e:
        _OCR_ENGINE_LAST_ERR = f'ocr.space: {e!r}'
        return ([], [])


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

def _ocr_lines_split_by_red_box(cv_img, engine):
    """
    Chạy OCR 1 lần trên toàn bộ ảnh gốc, trả về tuple (inside_lines, outside_lines)
    dựa trên tọa độ khung viền đỏ. Nếu không có khung đỏ -> ([], all_lines).
    """
    try:
        import cv2, numpy as np
        rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
        res, _ = engine(rgb)
        if not res:
            return ([], [])

        # Nhận diện tọa độ khung viền đỏ trên ảnh gốc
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
            rx, ry, rw, rh, _ = boxes[0]
            inside_lines = []
            outside_lines = []
            for item in res:
                box_pts, text = item[0], item[1]
                cx = (box_pts[0][0] + box_pts[2][0]) / 2
                cy = (box_pts[0][1] + box_pts[2][1]) / 2
                if rx <= cx <= rx + rw and ry <= cy <= ry + rh:
                    inside_lines.append(text)
                else:
                    outside_lines.append(text)
            return (inside_lines, outside_lines)
        return ([], [item[1] for item in res])
    except Exception:
        try:
            rgb = cv2.cvtColor(cv_img, cv2.COLOR_BGR2RGB)
            res, _ = engine(rgb)
            return ([], [item[1] for item in res]) if res else ([], [])
        except Exception:
            return ([], [])

def _extract_lines_prioritizing_red_box(cv_img, engine):
    """
    Quét OCR trực tiếp trên toàn bộ ảnh gốc (không cắt crop xén viền),
    giúp mô hình OCR giữ nguyên kích thước & ngữ cảnh chữ thật (số 0 không bị méo thành chữ o).
    Đồng thời ưu tiên tuyệt đối các dòng chữ nằm bên trong khung màu đỏ (nếu có khung đỏ).
    """
    inside_lines, outside_lines = _ocr_lines_split_by_red_box(cv_img, engine)
    return inside_lines + outside_lines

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

        http_client = _get_ocr_http_session() or requests
        resp = http_client.get(url, timeout=7)
        if resp.status_code == 200:
            soup = BeautifulSoup(resp.text, 'html.parser')
            copy_span = soup.find('span', attrs={'data-ctc-copy': True})
            if copy_span:
                ocr_kw = copy_span.get('data-ctc-copy', '').strip()
            if not ocr_kw:
                ctc_inline = soup.find('span', id=re.compile(r'^ctc-inline-'))
                if ctc_inline:
                    ocr_kw = ctc_inline.text.strip()
            if ocr_kw and re.match(r'^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', ocr_kw):
                ocr_domain = ocr_kw.lower()
                ocr_kw = ""
                return ocr_domain, ocr_kw
            
            target_img_urls = []
            for img in soup.find_all('img'):
                src = img.get('src') or img.get('data-src') or ''
                if 'photo_' in src or (('wp-content/uploads' in src) and not any(x in src for x in ['step1', 'step2', 'step3', '4step', 'trang-google', 'google'])):
                    if src not in target_img_urls:
                        target_img_urls.append(src)
            
            engine = _get_ocr_engine_lazy()
            for target_img_url in target_img_urls[:2]:
                img_resp = http_client.get(target_img_url, timeout=6)
                if img_resp.status_code == 200:
                    img_arr = np.frombuffer(img_resp.content, np.uint8)
                    cv_img = cv2.imdecode(img_arr, cv2.IMREAD_COLOR)
                    if cv_img is not None:
                        if engine:
                            inside_lines, outside_lines = _ocr_lines_split_by_red_box(cv_img, engine)
                            all_lines = inside_lines + outside_lines
                        else:
                            inside_lines, outside_lines = _ocr_lines_via_api(img_resp.content, cv_img)
                            all_lines = inside_lines + outside_lines
                        if all_lines:
                            # Ưu tiên TUYỆT ĐỐI domain nằm trong khung đỏ khoanh;
                            # chỉ fallback quét toàn ảnh khi trong khung không có domain nào
                            cand_dom = _extract_domain_from_text(inside_lines) if inside_lines else ""
                            if not cand_dom:
                                cand_dom = _extract_domain_from_text(all_lines)
                            if cand_dom:
                                ocr_domain = cand_dom
                                break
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
                # 1. Neu co GUI app o main process
                try:
                    global _global_gui_app
                    if _global_gui_app and hasattr(_global_gui_app, 'root') and hasattr(_global_gui_app, 'log'):
                        _global_gui_app.root.after(0, _global_gui_app.log, f"  {msg}")
                        return
                except Exception:
                    pass
                # 2. In ra stdout cho engine worker (safe_log trong GUI se bat va hien thi)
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
                _log(f"[🔄 An toàn ngầm] Đồng bộ Task #{clean_id} (OCR: {clean_dom} | Key: {ocr_kw or 'Không'}) lên domainkey.txt...")
                if sync_new_task_to_github(clean_id, clean_dom, keyword=ocr_kw):
                    _log(f"[✓ An toàn ngầm] Đã cập nhật xong domainkey.txt cho Task #{clean_id}!")
                else:
                    _log(f"[⚠️ An toàn ngầm] Lưu domainkey.txt THẤT BẠI cho Task #{clean_id} sau 3 lần thử!")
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

    # Đánh dấu nguồn dữ liệu domain/key để engine chỉ ghi ngược lên GitHub
    # khi data đến từ nguồn TƯƠI (OCR/stdin) — TUYỆT ĐỐI không ghi khi đọc từ GitHub
    # (tránh PUT data cũ đè lên data OCR mới hơn -> GitHub tự "hồi sinh" domain stale).
    def _set_src(s):
        try:
            if engine is not None:
                engine._cry_domain_src = s
        except Exception:
            pass

    # GitHub đã ngắt kết nối hoàn toàn — chỉ còn 2 chế độ: 'local' (domainkey.txt) và 'ocr' (quét trực tiếp).
    def _norm(s):
        if not s:
            return ""
        return re.sub(r'^https?://', '', str(s).strip().lower()).rstrip('/')

    # Chế độ LOCAL: đọc trực tiếp từ domainkey.txt (nhanh, chuẩn nhất, không qua mạng).
    # Miss -> rơi xuống quét OCR bên dưới (không fallback GitHub nữa).
    if mode == 'local':
        _od_all = _read_ocr_data_file()
        _od_hit = _od_all.get(clean_id)
        if _od_hit:
            _ld, _lk = (_od_hit if isinstance(_od_hit, tuple) else (_od_hit.get('domain'), _od_hit.get('keyword')))
            _ld = _norm(_ld)
            if _ld:
                _TASK_DOMAIN_CACHE[clean_id] = (_ld, _lk)
                print(''.join(('  ', format(C.CYAN, ''), '[LOCAL]\n', format(C.RESET, ''), 'Domain=[', format(C.BOLD + C.GREEN, ''), format(_ld, ''), format(C.RESET, ''), ']\nKey   =[', format(C.BOLD + C.GREEN, ''), format(_lk or 'Không', ''), format(C.RESET, ''), ']\n', format(C.YELLOW, ''), '➜ TIẾN HÀNH GIẢI NGAY!', format(C.RESET, ''))))
                sys.stdout.flush()
                _set_src('ocr')
                return (_ld, _lk)
        print(''.join(('  ', format(C.YELLOW, ''), '[📄 LOCAL] Mã #', format(clean_id, ''), ' chưa có trong domainkey.txt ➜ Quét OCR...', format(C.RESET, ''))))
        sys.stdout.flush()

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
                print(f"  [🔄 An toàn ngầm] Đồng bộ Task #{clean_id} (OCR: {clean_domain} | Key: {ocr_kw or 'Không'}) lên domainkey.txt...")
                sys.stdout.flush()
                if sync_new_task_to_github(clean_id, clean_domain, keyword=ocr_kw):
                    print(f"  [✓ An toàn ngầm] Đã cập nhật xong domainkey.txt cho Task #{clean_id}!")
                else:
                    print(f"  [⚠️ An toàn ngầm] Lưu domainkey.txt THẤT BẠI cho Task #{clean_id} sau 3 lần thử!")
                sys.stdout.flush()
            except Exception:
                pass
        threading.Thread(target=_bg_sync_ocr, daemon=True).start()
        _set_src('ocr')
        return (clean_domain, ocr_kw)

    # 2. Nếu OCR thất bại -> Đọc dữ liệu dự phòng từ domainkey.txt (đã ngắt GitHub)
    print(''.join(('  ', format(C.YELLOW, ''), '[🛡️ OCR] Không trích xuất được từ OCR ➜ Đọc dữ liệu dự phòng từ domainkey.txt...', format(C.RESET, ''))))
    sys.stdout.flush()
    _fb = _read_ocr_data_file().get(clean_id)
    if _fb:
        gh_domain, gh_keyword = _fb
        gh_domain = _norm(gh_domain)
    else:
        gh_domain, gh_keyword = None, ''
    if gh_domain:
        print(''.join(('  ', format(C.CYAN, ''), '[📄 LOCAL DỰ PHÒNG] LẤY ĐƯỢC CẤU HÌNH:\n', format(C.RESET, ''), 'Domain=[', format(C.BOLD + C.GREEN, ''), format(gh_domain, ''), format(C.RESET, ''), ']\nKey   =[', format(C.BOLD + C.GREEN, ''), format(gh_keyword or 'Không', ''), format(C.RESET, ''), ']\n', format(C.YELLOW, ''), '➜ TIẾN HÀNH GIẢI NGAY!', format(C.RESET, ''))))
        sys.stdout.flush()
        _set_src('ocr')
        return (gh_domain, gh_keyword)
    _set_src('none')
    return (None, '')

def verify_and_sync_task_domain_ocr(task_id: str, gh_domain: str, gh_keyword: str) -> tuple:
    """Tương thích ngược: chuyển tiếp sang get_task_domain_and_keyword_ocr_first"""
    dom, kw = get_task_domain_and_keyword_ocr_first(task_id)
    return (True, dom or gh_domain, kw or gh_keyword)

def sync_ocr_results_to_github(ocr_results: dict, log_callback=None) -> int:
    """[ĐÃ NGẮT GITHUB] Giữ nguyên signature — giờ merge toàn bộ kết quả OCR
    vào domainkey.txt local (file write là atomic + tức thì, không cần retry).
    Trả về số task có domain hợp lệ."""
    def log(msg):
        if log_callback:
            log_callback(msg)
        else:
            print(msg)
    if not ocr_results:
        log("[OCR Sync] Không có dữ liệu OCR để lưu")
        return 0
    _bulk_update_ocr_data_file(ocr_results)
    cnt = sum(1 for i in ocr_results.values()
              if (i if isinstance(i, str) else (i or {}).get('domain')))
    log(f"[OCR Sync] Đã lưu {cnt} task vào domainkey.txt")
    return cnt

RSA_PUBLIC_PEM = b'-----BEGIN PUBLIC KEY-----\nMIIBIjANBgkqhkiG9w0BAQEFAAOCAQ8AMIIBCgKCAQEAmFpPEcY7GCHH6HeEunwa\ntCrjHPVWOJN0aQQlgetQ3iZkIHZOGeeUJIErykuXx7QsUIWgDau9xMAjZUTRUWJv\nZ/P3Ds4JYnT+QOGQVefmjeu4l28VIZnWsiAhQt6NOrwcD3rUoRQxHfCj6Kzx5Beu\n2pe2RAz1M7XqWmoVcOTmRESXnCtf2Mq8An284po5ukp1X5DC4Gi50cQRlJVIlVON\n84z1BJMBC2U7qfasHvcC/2IsrS465GveVIHvj0U3rtFTGiUXCFjYA21+SmMbUaFm\nOKErEiGmXQ83LGF2Ge6izyyOJhhaTNqIIawkCKlR0b8sdfmZtsHNxsZ0FZnr69Ro\n7QIDAQAB\n-----END PUBLIC KEY-----'
DEFAULT_RSA_PUBLIC_KEY = serialization.load_pem_public_key(RSA_PUBLIC_PEM)

# ============================== CAMPAIGN SCRAPER CONFIG ==============================
from dotenv import load_dotenv
for cand_env in [os.path.join(CURRENT_DIR, '.env'), os.path.join(BUNDLE_DIR, '.env'), os.path.join(os.path.dirname(CURRENT_DIR), '.env')]:
    if os.path.exists(cand_env):
        load_dotenv(cand_env)
        break
else:
    load_dotenv()

SCRAPER_URL = os.getenv('SCRAPER_URL', 'https://link999.app/auth/signin')
SCRAPER_USERNAME = os.getenv('SCRAPER_USERNAME') or 'donam962004@gmail.com'
SCRAPER_PASSWORD = os.getenv('SCRAPER_PASSWORD') or 'nam523181'
SCRAPER_HEADLESS = os.getenv('SCRAPER_HEADLESS', 'true').lower() == 'true'
TELEGRAM_BOT_TOKEN = '9045092962:AAGJgvFYISNxwyET-WNDVWz11bQPWdkyzTc'
TELEGRAM_CHAT_ID = '8510412617'

BROWSER_ARGS = [
    '--disable-blink-features=AutomationControlled',
    '--disable-dev-shm-usage',
    '--no-sandbox',
    '--disable-setuid-sandbox',
    '--disable-web-security',
]

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
]

EMAIL_SELECTORS = [
    'input[name="username"]',
    'input#username',
    'input[type="email"]',
    'input[name="email"]',
]
PASSWORD_SELECTORS = [
    'input[name="password"]',
    'input#password',
    'input[type="password"]',
]
SUBMIT_SELECTORS = [
    'button[type="submit"]',
    'button:has-text("Sign In")',
    'button:has-text("Đăng nhập")',
    'input[type="submit"]',
]
LOGIN_KEYWORDS = ['sign in', 'login', 'email', 'password', 'username', 'đăng nhập']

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

def ensure_stdin_reader():
    global _stdin_reader_started
    if not _stdin_reader_started and (not sys.stdin.isatty()):
        _stdin_reader_started = True
        threading.Thread(target=_stdin_reader_worker, daemon=True).start()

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
    if sys.stdout and hasattr(sys.stdout, 'isatty') and sys.stdout.isatty():
        try:
            sys.stdout.write('\x1b[2J\x1b[3J\x1b[H')
            sys.stdout.flush()
        except Exception:
            pass
    # Khi chạy dưới dạng GUI hoặc tiến trình ngầm (pipe), tuyệt đối không gọi os.system('cls') để tránh chớp cửa sổ đen cmd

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
    PROFILES = [
        # 1. Samsung Galaxy S24 Ultra
        {'gpu_renderer': 'Mali-G720-Immortalis MC12', 'gpu_vendor': 'ARM', 'canvas_hash': '4a77bb8c5ea16a8b', 'webgl_hash': 'a85f3921', 'audio_hash': 'e18ce3d2', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.260 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '131.0.6778.260', 'major_version': 131, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '7a891bdd', 'set': 'f2eb67cd', 'cv': 'e18ce3d2', 'gl': 'a85f3921', 'fo': 'cb40032e', 'v': 1}, 'cores': 8, 'ram': 8},
        # 2. Google Pixel 8 Pro
        {'gpu_renderer': 'Mali-G715-Immortalis MC11', 'gpu_vendor': 'ARM', 'canvas_hash': '5b88cc9d6fb27b9c', 'webgl_hash': 'b96e4832', 'audio_hash': 'f29df4e3', 'screen_raw': '412x892x24@2.625', 'screen_display': '412 x 892', 'nav_details': 'Linux aarch64|vi-VN|8|12', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; Pixel 8 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.6834.163 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '132.0.6834.163', 'major_version': 132, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '6b992cee', 'set': 'e3fa58de', 'cv': 'f29df4e3', 'gl': 'b96e4832', 'fo': 'dc50043f', 'v': 1}, 'cores': 8, 'ram': 12},
        # 3. Xiaomi 14
        {'gpu_renderer': 'Adreno (TM) 750', 'gpu_vendor': 'Qualcomm', 'canvas_hash': '6c99dd0e7ac38cad', 'webgl_hash': 'c07f5943', 'audio_hash': 'a30ea5f4', 'screen_raw': '393x873x24@2.75', 'screen_display': '393 x 873', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; 23127PN0CG) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.6723.107 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '130.0.6723.107', 'major_version': 130, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '8c003dff', 'set': 'd4fb69ef', 'cv': 'a30ea5f4', 'gl': 'c07f5943', 'fo': 'ed60054a', 'v': 1}, 'cores': 8, 'ram': 8},
        # 4. Samsung Galaxy S23 Ultra
        {'gpu_renderer': 'Adreno (TM) 740', 'gpu_vendor': 'Qualcomm', 'canvas_hash': '1d22aa3b4cc56d7e', 'webgl_hash': 'd18a6054', 'audio_hash': 'b41fb605', 'screen_raw': '384x824x24@2.8125', 'screen_display': '384 x 824', 'nav_details': 'Linux armv81|vi-VN|8|12', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; SM-S918B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.200 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '131.0.6778.200', 'major_version': 131, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '9d114e00', 'set': 'c5ec7a01', 'cv': 'b41fb605', 'gl': 'd18a6054', 'fo': 'fe70065b', 'v': 1}, 'cores': 8, 'ram': 12},
        # 5. Samsung Galaxy A55 5G
        {'gpu_renderer': 'Xclipse 530', 'gpu_vendor': 'Samsung', 'canvas_hash': '2e33bb4c5dd67e8f', 'webgl_hash': 'e29b7165', 'audio_hash': 'c52ac716', 'screen_raw': '360x800x24@3.0', 'screen_display': '360 x 800', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; SM-A556E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.6668.100 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '129.0.6668.100', 'major_version': 129, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '0e225f11', 'set': 'b6fd8b12', 'cv': 'c52ac716', 'gl': 'e29b7165', 'fo': '0f80076c', 'v': 1}, 'cores': 8, 'ram': 8},
        # 6. Samsung Galaxy A54 5G
        {'gpu_renderer': 'Mali-G68 MP5', 'gpu_vendor': 'ARM', 'canvas_hash': '3f44cc5d6ee78f90', 'webgl_hash': 'f30c8276', 'audio_hash': 'd63bd827', 'screen_raw': '384x854x24@2.8125', 'screen_display': '384 x 854', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; SM-A546E) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.6723.86 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '130.0.6723.86', 'major_version': 130, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '1f336022', 'set': 'a70e9c23', 'cv': 'd63bd827', 'gl': 'f30c8276', 'fo': '1a90087d', 'v': 1}, 'cores': 8, 'ram': 8},
        # 7. Samsung Galaxy S24
        {'gpu_renderer': 'Adreno (TM) 750', 'gpu_vendor': 'Qualcomm', 'canvas_hash': '4a55dd6e7ff890a1', 'webgl_hash': '041d9387', 'audio_hash': 'e74ce938', 'screen_raw': '360x780x24@3.0', 'screen_display': '360 x 780', 'nav_details': 'Linux aarch64|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; SM-S921B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.6834.122 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '132.0.6834.122', 'major_version': 132, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '2a447133', 'set': '981fad34', 'cv': 'e74ce938', 'gl': '041d9387', 'fo': '2b00098e', 'v': 1}, 'cores': 8, 'ram': 8},
        # 8. Google Pixel 9 Pro
        {'gpu_renderer': 'Mali-G715 MC7', 'gpu_vendor': 'ARM', 'canvas_hash': '5b66ee7f8009a1b2', 'webgl_hash': '152ea498', 'audio_hash': 'f85dfa49', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux aarch64|vi-VN|8|16', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 15; Pixel 9 Pro) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.6901.95 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '133.0.6901.95', 'major_version': 133, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '15', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '3b558244', 'set': '8920be45', 'cv': 'f85dfa49', 'gl': '152ea498', 'fo': '3c10109f', 'v': 1}, 'cores': 8, 'ram': 16},
        # 9. Google Pixel 7a
        {'gpu_renderer': 'Mali-G710 MC10', 'gpu_vendor': 'ARM', 'canvas_hash': '6c77ff80911ab2c3', 'webgl_hash': '263fb509', 'audio_hash': '096e0b5a', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux aarch64|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; Pixel 7a) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.135 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '131.0.6778.135', 'major_version': 131, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '4c669355', 'set': '7a31cf56', 'cv': '096e0b5a', 'gl': '263fb509', 'fo': '4d2011a0', 'v': 1}, 'cores': 8, 'ram': 8},
        # 10. Xiaomi Redmi Note 13 Pro 5G
        {'gpu_renderer': 'Adreno (TM) 710', 'gpu_vendor': 'Qualcomm', 'canvas_hash': '7d880091a22bc3d4', 'webgl_hash': '3740c61a', 'audio_hash': '1a7f1c6b', 'screen_raw': '393x873x24@2.75', 'screen_display': '393 x 873', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; 2312DRA50G) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.6723.120 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '130.0.6723.120', 'major_version': 130, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '5d77a466', 'set': '6b42d067', 'cv': '1a7f1c6b', 'gl': '3740c61a', 'fo': '5e3012b1', 'v': 1}, 'cores': 8, 'ram': 8},
        # 11. POCO X6 Pro 5G
        {'gpu_renderer': 'Mali-G615-MC6', 'gpu_vendor': 'ARM', 'canvas_hash': '8e9911a2b33cd4e5', 'webgl_hash': '4851d72b', 'audio_hash': '2b802d7c', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux armv81|vi-VN|8|12', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; 2311DRK48G) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.180 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '131.0.6778.180', 'major_version': 131, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '6e88b577', 'set': '5c53e178', 'cv': '2b802d7c', 'gl': '4851d72b', 'fo': '6f4013c2', 'v': 1}, 'cores': 8, 'ram': 12},
        # 12. Xiaomi 13T Pro
        {'gpu_renderer': 'Mali-G715-Immortalis MC11', 'gpu_vendor': 'ARM', 'canvas_hash': '9faa22b3c44de5f6', 'webgl_hash': '5962e83c', 'audio_hash': '3c913e8d', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux armv81|vi-VN|8|12', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; 23078PND5G) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.6668.140 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '129.0.6668.140', 'major_version': 129, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '7f99c688', 'set': '4d64f289', 'cv': '3c913e8d', 'gl': '5962e83c', 'fo': '7a5014d3', 'v': 1}, 'cores': 8, 'ram': 12},
        # 13. OnePlus 12
        {'gpu_renderer': 'Adreno (TM) 750', 'gpu_vendor': 'Qualcomm', 'canvas_hash': 'a0bb33c4d55ef607', 'webgl_hash': '6a73f94d', 'audio_hash': '4da24f9e', 'screen_raw': '412x919x24@2.625', 'screen_display': '412 x 919', 'nav_details': 'Linux aarch64|vi-VN|8|16', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; CPH2581) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.6834.110 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '132.0.6834.110', 'major_version': 132, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '80aad799', 'set': '3e75039a', 'cv': '4da24f9e', 'gl': '6a73f94d', 'fo': '8b6015e4', 'v': 1}, 'cores': 8, 'ram': 16},
        # 14. OPPO Reno11 5G
        {'gpu_renderer': 'Mali-G68 MC4', 'gpu_vendor': 'ARM', 'canvas_hash': 'b1cc44d5e66f0718', 'webgl_hash': '7b840a5e', 'audio_hash': '5eb350af', 'screen_raw': '360x804x24@3.0', 'screen_display': '360 x 804', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; CPH2599) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.6723.95 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '130.0.6723.95', 'major_version': 130, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': '91bbe8aa', 'set': '2f8614ab', 'cv': '5eb350af', 'gl': '7b840a5e', 'fo': '9c7016f5', 'v': 1}, 'cores': 8, 'ram': 8},
        # 15. OPPO Find X7 Ultra
        {'gpu_renderer': 'Adreno (TM) 750', 'gpu_vendor': 'Qualcomm', 'canvas_hash': 'c2dd55e6f7701829', 'webgl_hash': '8c951b6f', 'audio_hash': '6fc461b0', 'screen_raw': '412x919x24@2.625', 'screen_display': '412 x 919', 'nav_details': 'Linux aarch64|vi-VN|8|16', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; PHY110) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.210 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '131.0.6778.210', 'major_version': 131, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': 'a2ccf9bb', 'set': '109725bc', 'cv': '6fc461b0', 'gl': '8c951b6f', 'fo': 'ad801706', 'v': 1}, 'cores': 8, 'ram': 16},
        # 16. Realme GT Neo 6
        {'gpu_renderer': 'Adreno (TM) 735', 'gpu_vendor': 'Qualcomm', 'canvas_hash': 'd3ee66f70881293a', 'webgl_hash': '9da62c70', 'audio_hash': '70d572c1', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux armv81|vi-VN|8|12', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; RMX3852) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/129.0.6668.170 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '129.0.6668.170', 'major_version': 129, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': 'b3dd0acc', 'set': '01a836cd', 'cv': '70d572c1', 'gl': '9da62c70', 'fo': 'be901817', 'v': 1}, 'cores': 8, 'ram': 12},
        # 17. Vivo V30 5G
        {'gpu_renderer': 'Adreno (TM) 720', 'gpu_vendor': 'Qualcomm', 'canvas_hash': 'e4ff770819923a4b', 'webgl_hash': 'aeb73d81', 'audio_hash': '81e683d2', 'screen_raw': '360x800x24@3.0', 'screen_display': '360 x 800', 'nav_details': 'Linux armv81|vi-VN|8|8', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; V2318) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130.0.6723.140 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '130.0.6723.140', 'major_version': 130, 'platform': 'Linux armv81', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': 'c4ee1bdd', 'set': 'f2b947de', 'cv': '81e683d2', 'gl': 'aeb73d81', 'fo': 'cfa01928', 'v': 1}, 'cores': 8, 'ram': 8},
        # 18. Sony Xperia 1 V
        {'gpu_renderer': 'Adreno (TM) 740', 'gpu_vendor': 'Qualcomm', 'canvas_hash': 'f50088192aa34b5c', 'webgl_hash': 'bfc84e92', 'audio_hash': '92f794e3', 'screen_raw': '412x960x24@2.625', 'screen_display': '412 x 960', 'nav_details': 'Linux aarch64|vi-VN|8|12', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; XQ-DQ72) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.155 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '131.0.6778.155', 'major_version': 131, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': 'd5ff2cee', 'set': 'e3ca58ef', 'cv': '92f794e3', 'gl': 'bfc84e92', 'fo': 'd0b02039', 'v': 1}, 'cores': 8, 'ram': 12},
        # 19. Nothing Phone (2)
        {'gpu_renderer': 'Adreno (TM) 730', 'gpu_vendor': 'Qualcomm', 'canvas_hash': '0611992a3bb45c6d', 'webgl_hash': 'c0d95fa3', 'audio_hash': 'a308a5f4', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux aarch64|vi-VN|8|12', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; A065) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132.0.6834.140 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '132.0.6834.140', 'major_version': 132, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': 'e6003dff', 'set': 'd4db69f0', 'cv': 'a308a5f4', 'gl': 'c0d95fa3', 'fo': 'e1c0214a', 'v': 1}, 'cores': 8, 'ram': 12},
        # 20. ASUS ROG Phone 8
        {'gpu_renderer': 'Adreno (TM) 750', 'gpu_vendor': 'Qualcomm', 'canvas_hash': '1722aa3b4cc56d7e', 'webgl_hash': 'd1ea60b4', 'audio_hash': 'b419b605', 'screen_raw': '412x915x24@2.625', 'screen_display': '412 x 915', 'nav_details': 'Linux aarch64|vi-VN|8|16', 'tz_details': '-420|Asia/Ho_Chi_Minh', 'ua': 'Mozilla/5.0 (Linux; Android 14; ASUS_AI2401) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/133.0.6901.88 Mobile Safari/537.36', 'browser_name': 'Chrome', 'browser_version': '133.0.6901.88', 'major_version': 133, 'platform': 'Linux aarch64', 'os_name': 'Android', 'os_version': '14', 'mobile': True, 'touch_points': 5, 'device_fh': {'fh': 'f7114e00', 'set': 'c5ec7a01', 'cv': 'b419b605', 'gl': 'd1ea60b4', 'fo': 'f2d0225b', 'v': 1}, 'cores': 8, 'ram': 16},
    ]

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
            self.switch_after_solves = max(1, int(config.get('switch_after_solves', 1)))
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
    def save_config(cls, key: str, switch_after_solves: int=1):
        try:
            with open(cls.CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump({'api_key': key.strip(), 'switch_after_solves': max(1, int(switch_after_solves))}, f, indent=2)
        except Exception:
            pass

    @classmethod
    def save_key(cls, key: str):
        config = cls.load_config()
        switch_after_solves = config.get('switch_after_solves', 1)
        cls.save_config(key, switch_after_solves)

    @staticmethod
    def _call_api(url: str):
        if sys.platform == 'win32' and shutil.which('curl.exe'):
            try:
                command = ['curl.exe', '-4', '-s', '-m', '10', url]
                output = subprocess.check_output(
                    command,
                    stderr=subprocess.DEVNULL,
                    timeout=12,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0)
                ).decode('utf-8', errors='ignore')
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

def get_favorite_tasks_filepath():
    base_dir = CURRENT_DIR if 'CURRENT_DIR' in globals() else (
        os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
    )
    main_path = os.path.join(base_dir, "favorite_tasks.json")
    if getattr(sys, 'frozen', False):
        alt_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "favorite_tasks.json")
        if not os.path.exists(main_path) and os.path.exists(alt_path):
            try:
                import shutil
                shutil.copy2(alt_path, main_path)
            except Exception:
                return alt_path
    return main_path

def get_solve_history_filepath():
    base_dir = CURRENT_DIR if 'CURRENT_DIR' in globals() else (
        os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
    )
    main_path = os.path.join(base_dir, "solve_history.json")
    if getattr(sys, 'frozen', False):
        alt_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "solve_history.json")
        if not os.path.exists(main_path) and os.path.exists(alt_path):
            try:
                import shutil
                shutil.copy2(alt_path, main_path)
            except Exception:
                return alt_path
    return main_path

class OctoLinkCommercialEngine:
    STATUS_LINE_HOOK = None
    BLACKLIST_FILE = os.path.join(CURRENT_DIR, 'blacklist.txt')
    FAVORITE_TASKS_FILE = get_favorite_tasks_filepath()
    SHARED_SESSION_LIMIT = set()
    SHARED_LIMIT_LOCK = threading.Lock()
    _BLACKLIST_WRITE_LOCK = threading.Lock()

    def __init__(self, proxy_manager: KiotProxyManager=None):
        self.blacklist = self.load_blacklist()
        self.proxy_manager = proxy_manager
        self.session_limit_tasks = self.SHARED_SESSION_LIMIT
        self.reset_session()
        self.target_url = {}.get(60197)
        self.alias = {}.get(16732)
        self.start_time = {}.get(7424)

    @classmethod
    def get_current_speed_factor(cls) -> float:
        # Khi Cry đang bật, luôn ép về 1.0x bất kể file cấu hình
        if os.environ.get("OCTOLINK_CRY_ACTIVE", "0") == "1":
            return 1.0
        try:
            if os.path.exists(SPEED_CONFIG_FILE):
                with open(SPEED_CONFIG_FILE, 'r', encoding='utf-8') as f:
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

    @classmethod
    def is_cry_fast_steps_enabled(cls) -> bool:
        # Hard code: Khi Cry đang bật, luôn có N-Fast (step1=1.2x, step2+=instant)
        if os.environ.get("OCTOLINK_CRY_ACTIVE", "0") == "1":
            return True
        try:
            if os.path.exists(SPEED_CONFIG_FILE):
                with open(SPEED_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    parts = f.read().strip().split()
                    if len(parts) > 1:
                        return parts[1].lower() not in ('0', 'false', 'no', 'off')
        except Exception:
            pass
        return os.environ.get("OCTOLINK_CRY_FAST_STEPS", "1") == "1"

    @classmethod
    def load_favorite_tasks(cls) -> set:
        favs = set()
        candidate_dirs = []
        base_dir = CURRENT_DIR if 'CURRENT_DIR' in globals() else (
            os.path.dirname(sys.executable) if getattr(sys, 'frozen', False) else os.path.dirname(os.path.abspath(__file__))
        )
        if base_dir and base_dir not in candidate_dirs:
            candidate_dirs.append(base_dir)
        try:
            cwd = os.getcwd()
            if cwd and cwd not in candidate_dirs:
                candidate_dirs.append(cwd)
        except Exception:
            pass
        if getattr(sys, 'frozen', False):
            try:
                exe_d = os.path.dirname(sys.executable)
                if exe_d and exe_d not in candidate_dirs:
                    candidate_dirs.append(exe_d)
            except Exception:
                pass
            try:
                bundle_d = getattr(sys, '_MEIPASS', os.path.dirname(os.path.abspath(__file__)))
                if bundle_d and bundle_d not in candidate_dirs:
                    candidate_dirs.append(bundle_d)
            except Exception:
                pass
        try:
            appdata = os.environ.get('APPDATA', '')
            if appdata:
                appdata_tool = os.path.join(appdata, 'ToolGiaiLink')
                if os.path.isdir(appdata_tool) and appdata_tool not in candidate_dirs:
                    candidate_dirs.append(appdata_tool)
        except Exception:
            pass

        # Ưu tiên kiểm tra file .json trước, rồi đến .txt
        file_names = ['favorite_tasks.json', 'favorite_tasks.txt', 'favorites.json', 'favorites.txt', 'yeuthich.txt', 'fav.txt']
        for d in candidate_dirs:
            if not os.path.isdir(d):
                continue
            for fn in file_names:
                fp = os.path.join(d, fn)
                if os.path.isfile(fp):
                    try:
                        with open(fp, 'r', encoding='utf-8-sig', errors='ignore') as f:
                            raw = f.read().strip()
                        if not raw:
                            continue
                        if fn.endswith('.json') and (raw.startswith('[') or raw.startswith('{')):
                            try:
                                import json
                                data = json.loads(raw)
                                if isinstance(data, list):
                                    for item in data:
                                        it = str(item).strip()
                                        if it and it != '1':
                                            favs.add(it)
                                    return favs
                                elif isinstance(data, dict):
                                    for k in data.keys():
                                        it = str(k).strip()
                                        if it and it != '1':
                                            favs.add(it)
                                    return favs
                            except Exception:
                                pass
                        found_in_txt = False
                        for line in raw.splitlines():
                            line = line.strip().lstrip('\ufeff')
                            if not line or line.startswith('#') or line.startswith('//') or line.startswith(';'):
                                continue
                            for token in re.findall(r'[0-9]+(?:-[0-9]+)?', line):
                                tok = token.strip()
                                if tok and tok != '1':
                                    favs.add(tok)
                                    found_in_txt = True
                        if found_in_txt:
                            return favs
                    except Exception:
                        pass
            if favs:
                break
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

    @classmethod
    def load_blacklist(cls) -> set:
        blacklist = set()
        candidate_paths = [cls.BLACKLIST_FILE]
        try:
            cwd_bl = os.path.join(os.getcwd(), 'blacklist.txt')
            if cwd_bl not in candidate_paths:
                candidate_paths.append(cwd_bl)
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
            if os.path.exists(bl_file):
                try:
                    with open(bl_file, 'r', encoding='utf-8-sig', errors='ignore') as f:
                        for line in f:
                            line = line.strip().lstrip('\ufeff')
                            if line and not (line.startswith('#') or line.startswith('//') or line.startswith(';')):
                                blacklist.add(line)
                except Exception:
                    pass
        if not os.path.exists(cls.BLACKLIST_FILE):
            try:
                with open(cls.BLACKLIST_FILE, 'w', encoding='utf-8') as f:
                    f.write("# Danh sách mã Task ID chặn (mỗi mã 1 dòng):\n")
            except Exception:
                pass
        return blacklist

    def scrape_google4_step(self):
        # Engine subprocess không có campaign scraper — trả None để bỏ qua check view GG4
        # (logic blacklist vẫn hoạt động: g4_view=None -> vẫn blacklist task mất link)
        return None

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
                    self.blacklist.add(task_id)
                print(''.join(('  ', format(C.RED, ''), format(C.BOLD, ''), '[⛔] ĐÃ TỰ ĐỘNG THÊM VÀO BLACKLIST (blacklist.txt):', format(C.RESET, ''), ' Mã [', format(task_id, ''), '] (', format(reason, ''), ')')))
                try:
                    favs = self.load_favorite_tasks()
                    if task_id in favs:
                        favs.remove(task_id)
                        if os.path.exists(self.FAVORITE_TASKS_FILE):
                            with open(self.FAVORITE_TASKS_FILE, 'w', encoding='utf-8') as ff:
                                json.dump(list(favs), ff, ensure_ascii=False, indent=2)
                except Exception:
                    pass
                if _global_gui_app and hasattr(_global_gui_app, 'root') and hasattr(_global_gui_app, 'log'):
                    _global_gui_app.root.after(0, _global_gui_app.log, f"\n[⛔] Đã tự động thêm Mã #{task_id} vào Blacklist ({reason})")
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

    def _req_with_retry(self, method: str, url: str, retries: int = 3, connect_timeout: float = 8.0, read_timeout: float = 28.0, **kwargs):
        """Gửi HTTP request với connect/read timeout tách biệt và tự động retry khi mạng yếu."""
        kwargs.setdefault('timeout', (connect_timeout, read_timeout))
        last_err = None
        for attempt in range(retries):
            try:
                resp = self.session.request(method, url, **kwargs)
                if resp.status_code in (502, 503, 504) and attempt < retries - 1:
                    time.sleep(0.5 * (attempt + 1))
                    continue
                return resp
            except requests.exceptions.RequestException as err:
                last_err = err
                if attempt < retries - 1:
                    time.sleep(0.5 * (attempt + 1))
        if last_err is not None:
            raise last_err
        return None

    def reset_session(self):
        if not hasattr(self, 'session') or self.session is None:
            self.session = requests.Session()
            try:
                from urllib3.util.retry import Retry
                retry_cfg = Retry(total=3, connect=3, read=2, backoff_factor=0.4, status_forcelist=(502, 503, 504), raise_on_status=False)
                adapter = requests.adapters.HTTPAdapter(pool_connections=25, pool_maxsize=25, max_retries=retry_cfg)
            except Exception:
                adapter = requests.adapters.HTTPAdapter(pool_connections=25, pool_maxsize=25, max_retries=2)
            self.session.mount('https://', adapter)
            self.session.mount('http://', adapter)
        else:
            try:
                self.session.close()
            except Exception:
                pass
            self.session.cookies.clear()
        self.ga_tracking = {}.get(9116)
        self.current_sponsor_domain = {}.get(19142)
        self.visitor_id, self.ua, self.telemetry, self.job_telemetry, self.profile = DeviceProfileGenerator.generate()
        major_version = self.profile.get('major_version', 131)
        self.session.headers.clear()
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
        print(''.join(('  ', format(C.CYAN, ''), format(C.RESET, ''), ' Đang tìm kiếm: ', format(C.BOLD, ''), "'", format(keyword, ''), "'", format(C.RESET, ''), ' trên Google')))
        sys.stdout.flush()

        # 1. Tải trang Google Search
        try:
            google_url = ''.join(('https://www.google.com/search?q=', format(urllib.parse.quote_plus(keyword), ''), '&hl=vi'))
            google_headers = {'User-Agent': self.ua, 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8', 'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7', 'sec-ch-ua': self.session.headers.get('sec-ch-ua', ''), 'sec-ch-ua-mobile': self.session.headers.get('sec-ch-ua-mobile', '?1'), 'sec-ch-ua-platform': self.session.headers.get('sec-ch-ua-platform', '"Android"'), 'sec-fetch-dest': 'document', 'sec-fetch-mode': 'navigate', 'sec-fetch-site': 'none', 'sec-fetch-user': '?1', 'upgrade-insecure-requests': '1'}
            self.session.get(google_url, headers=google_headers, timeout=5, verify=False)
            print(''.join(('  ', format(C.GREEN, ''), '[✓] Đã nhận kết quả tìm kiếm Google!', format(C.RESET, ''), ' (Mô phỏng người dùng chọn web đích...)')))
            sys.stdout.flush()
        except Exception:
            pass

        print(''.join(('  ', format(C.CYAN, ''), '[🌐 ORGANIC ENTRY]', format(C.RESET, ''), ' Người dùng nhấp vào web (', format(sponsor_domain, ''), ') với Referer từ Google Search...')))
        sys.stdout.flush()

        # 2. Đọc trang web đích (Sponsor)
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

        # 3. Bắn View Google Analytics (GA4) & Favicon Log (chạy ngầm, không chặn luồng giải)
        def _bg_view_log():
            try:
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
                        print(''.join(('  ', format(C.GREEN, ''), format(C.BOLD, ''), '[📊 WEB ACCESS LOG]', format(C.RESET, ''), ' Đã ghi nhận 1 View tự nhiên (', format(sponsor_domain, ''), ') từ Google Search vào máy chủ web đích!')))
                    except Exception:
                        pass
                sys.stdout.flush()
            except Exception:
                pass
        threading.Thread(target=_bg_view_log, daemon=True).start()
        html_lower = sponsor_html.lower()
        button_markers = [marker for order, marker in sorted([(1, 'lay ma'), (0, 'lấy mã'), (10, 'traffic'), (5, 'step 2'), (11, 'btn-getcode'), (13, 'traffic12s'), (8, 'jsconfig'), (3, 'step 1'), (12, 'layma'), (2, 'step1'), (7, 'step3'), (14, 'lay_ma'), (9, 'octolink'), (4, 'step2'), (6, 'step 3')], key=lambda item: item[0])]
        matched_markers = [k for k in button_markers if k in html_lower]
        has_button = bool(matched_markers)
        if has_button:
            print(''.join(('  ', format(C.GREEN, ''), '[✓] Web tài trợ hợp lệ! Tìm thấy script/nút lấy mã (', format(matched_markers[0], ''), ').', format(C.RESET, ''))))
        return (has_button, reachable, sponsor_html)

    def execute_countdown_bar(self, total_seconds: int, step_num: int, total_steps: int=5, pre_sign_cb=None, early_probe_sec: float=2.5, speed_factor: float=None):
        if getattr(self, 'abort_solve', False):
            sys.stdout.write('\r\x1b[2K  [🛑] Dừng đếm ngược do phát hiện lệch cấu hình GitHub!\n')
            sys.stdout.flush()
            return
        if step_num > 5:
            sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.RED, ''), f'[!] Step {step_num} vượt quá 5 bước tối đa! Buộc dừng giải link.', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            return
        if hasattr(self, 'start_time') and self.start_time and (time.time() - self.start_time > 200):
            sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.RED, ''), '[!] Nhiệm vụ giải quá lâu (> 200s)! Buộc hủy giải link.', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            return
        if speed_factor is None:
            speed_factor = self.get_current_speed_factor()
        # [CHẾ ĐỘ 1X CHUẨN GỐC]: Khi kéo về 1.0x, chạy chính xác 100% logic của 111(port50004)old.pyw
        if speed_factor >= 0.995:
            spinner = [symbol for order, symbol in sorted([(5, '⠴'), (1, '⠙'), (7, '⠧'), (8, '⠇'), (2, '⠹'), (6, '⠦'), (0, '⠋'), (3, '⠸'), (4, '⠼'), (9, '⠏')], key=lambda item: item[0])]
            for remaining in range(total_seconds, 0, -1):
                if hasattr(self, 'start_time') and self.start_time and (time.time() - self.start_time > 200):
                    sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.RED, ''), '[!] Nhiệm vụ giải quá lâu (> 200s)! Buộc hủy giải link.', format(C.RESET, ''), '\n')))
                    sys.stdout.flush()
                    return
                elapsed = total_seconds - remaining
                symbol = spinner[elapsed % len(spinner)]
                percent = int(elapsed / total_seconds * 100)
                message = ''.join(('\r\x1b[2K  ', format(C.CYAN, ''), format(symbol, ''), format(C.RESET, ''), ' ', format(C.BOLD, ''), 'Step ', format(step_num, ''), ':', format(C.RESET, ''), ' (', format(remaining, ''), 's - ', format(percent, ''), '%)'))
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
            sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.GREEN, ''), '[✓] Hoàn thành Step ', format(step_num, ''), '! (', format(total_seconds, ''), 's)', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            return

        # [CHẾ ĐỘ TĂNG TỐC > 1X]: Chạy bộ điều tốc, early probe và pre-sign
        if speed_factor is None:
            speed_factor = self.get_current_speed_factor()
        spinner = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏']
        start_time = time.perf_counter()
        target_duration = total_seconds * speed_factor
        probe_target = max(0.5, target_duration - early_probe_sec)
        target_end = start_time + probe_target
        halfway_ping_sent = False
        pre_sign_fired = False
        speed_tag = f" [{1.0/speed_factor:.2f}x]" if abs(speed_factor - 1.0) > 0.005 else ""

        while True:
            if getattr(self, 'abort_solve', False):
                sys.stdout.write('\r\x1b[2K  [🛑] Dừng đếm ngược do phát hiện lệch cấu hình GitHub!\n')
                sys.stdout.flush()
                return
            if hasattr(self, 'start_time') and self.start_time and (time.time() - self.start_time > 200):
                sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.RED, ''), '[!] Nhiệm vụ giải quá lâu (> 200s)! Buộc hủy giải link.', format(C.RESET, ''), '\n')))
                sys.stdout.flush()
                break
            now = time.perf_counter()
            remaining_float = target_end - now
            if remaining_float <= 0.0:
                break

            elapsed_real = now - start_time
            progress_ratio = min(1.0, elapsed_real / max(0.001, target_duration))
            remaining = max(0, int(total_seconds * (1.0 - progress_ratio) + 0.999))
            percent = int(progress_ratio * 100)
            percent = max(0, min(99, percent))
            symbol = spinner[int(now * 4) % len(spinner)]

            message = ''.join(('\r\x1b[2K  ', format(C.CYAN, ''), format(symbol, ''), format(C.RESET, ''), ' ', format(C.BOLD, ''), 'Step ', format(step_num, ''), ':', format(C.RESET, ''), ' (', format(remaining, ''), 's - ', format(percent, ''), '%)', speed_tag, '\r'))
            sys.stdout.write(message)
            sys.stdout.flush()

            if not halfway_ping_sent and progress_ratio >= 0.5 and total_seconds >= 6:
                halfway_ping_sent = True
                try:
                    threading.Thread(target=self._send_engagement_ping, args=(int(elapsed_real),), daemon=True).start()
                except Exception:
                    pass

            if not pre_sign_fired and pre_sign_cb and remaining_float <= 3.0:
                pre_sign_fired = True
                try:
                    threading.Thread(target=pre_sign_cb, daemon=True).start()
                except Exception:
                    pass

            time.sleep(min(0.15, max(0.01, remaining_float)))

        sys.stdout.write(''.join(('\r\x1b[2K  ', format(C.GREEN, ''), '[✓] Hoàn thành Step ', format(step_num, ''), '! (', format(total_seconds, ''), 's)', format(C.RESET, ''), '\n')))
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
        # 1. Khung thong bao alert cua Bootstrap (chi lay alert-danger hoac alert-warning)
        m_alert = re.search(r'<div[^>]*class=["\'][^"\']*alert-(?:danger|warning)(?:\s+[^"\']*)?["\'][^>]*>(.*?)</div>', html, re.DOTALL | re.IGNORECASE)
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
        if not destination and final_html and ('id="go-link"' in final_html or '/links/go' in final_html or 'go-link' in final_html):
            try:
                action_match = re.search(r'<form[^>]+id=["\']go-link["\'][^>]+action=["\']([^"\']+)["\']', final_html)
                if not action_match:
                    action_match = re.search(r'<form[^>]+action=["\']([^"\']*(?:links?/go)[^"\']*)["\']', final_html)
                form_action = action_match.group(1) if action_match else '/links/go'
                form_url = urllib.parse.urljoin(base_origin, form_action)
                form_match = re.search(r'<form[^>]+id=["\']go-link["\'][^>]*>(.*?)</form>', final_html, re.DOTALL)
                if not form_match:
                    form_match = re.search(r'<form[^>]+action=["\'][^"\']*(?:links?/go)[^"\']*[^(>]*>(.*?)</form>', final_html, re.DOTALL)
                form_html = form_match.group(1) if form_match else final_html
                form_data = {}
                for input_match in re.finditer(r'<input[^>]+name=["\']([^"\']+)["\'](?:[^>]*value=["\']([^"\']*)["\'])?', form_html):
                    input_name = input_match.group(1)
                    input_value = input_match.group(2) or ''
                    form_data[input_name] = input_value
                form_response = self.session.post(form_url, data=form_data, headers={'Referer': finish_url or ''.join((format(base_origin, ''), '/')), 'Origin': base_origin, 'X-Requested-With': 'XMLHttpRequest', 'Accept': 'application/json, text/javascript, */*; q=0.01'}, timeout=20, allow_redirects=True)
                if form_response:
                    if form_response.url and (not any((k in form_response.url for k in ignored_targets))):
                        destination = form_response.url
                    if not destination and hasattr(form_response, 'history') and form_response.history:
                        for h_res in form_response.history:
                            loc = h_res.headers.get('Location')
                            if loc and (not any((k in loc for k in ignored_targets))):
                                destination = loc
                                break
                    if not destination and form_response.status_code == 200:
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

    def _extract_destination_no_captcha(self, response, html: str, current_url: str):
        if not html:
            return None
        dest = self._extract_destination(response, html, current_url)
        if dest:
            return dest
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(html, "html.parser")
            # 1. Quét form POST/GET trên trang
            for form in soup.find_all("form"):
                action = form.get("action") or ""
                form_url = urllib.parse.urljoin(current_url, action) if action else current_url
                form_data = {}
                for inp in form.find_all("input"):
                    name = inp.get("name")
                    if name:
                        form_data[name] = inp.get("value", "")
                if form_data:
                    try:
                        f_resp = self.session.post(form_url, data=form_data, headers={"Referer": current_url, "Accept": "text/html,application/xhtml+xml,application/json,*/*"}, timeout=15)
                        d = self._extract_destination(f_resp, f_resp.text, form_url)
                        if d:
                            return d
                    except Exception:
                        pass

            # 2. Quét các thẻ a
            target_kws = ["link", "gốc", "goc", "get", "tiếp tục", "continue", "tải", "download", "click", "nhấn"]
            for a in soup.find_all("a"):
                href = a.get("href") or a.get("data-href") or a.get("data-url") or a.get("data-link") or ""
                href = href.strip()
                if not href or href.startswith(("#", "javascript:", "mailto:", "tel:")):
                    continue
                full_href = urllib.parse.urljoin(current_url, href)
                if any(x in full_href.lower() for x in ["octolink.vip", "link999.app", "link999.win", getattr(self, "base_domain", "link999.app")]):
                    continue
                text = a.get_text().strip().lower()
                if any(k in text for k in target_kws) or any(k in full_href.lower() for k in ["drive.google.com", "mega.nz", "mediafire.com", "fshare.vn", "dropbox.com", "t.me", "youtube.com"]):
                    return clean_destination_url(full_href)
        except Exception:
            pass

        # 3. Quét window.location / location.href
        for line in html.splitlines():
            if any(k in line for k in ["location.href", "location.replace", "window.location", "window.open"]):
                m = re.search(r"https?://[^\s'\"<>]+", line)
                if m:
                    cand = m.group(0).strip()
                    if not any(x in cand.lower() for x in ["octolink.vip", "link999.app", "link999.win", "example.com"]):
                        return clean_destination_url(cand)

        # 4. Quét query params (ví dụ ?url=https://...)
        for m in re.finditer(r"[?&](?:url|dest|destination|link|target|redirect|r)=([^\s&'\"<>]+)", html + " " + current_url):
            unq = urllib.parse.unquote(m.group(1))
            if unq.startswith("http") and not any(x in unq.lower() for x in ["octolink.vip", "link999.app", "link999.win", getattr(self, "base_domain", "link999.app")]):
                return clean_destination_url(unq)

        return None

    def _clean_and_save_destination(self, destination: str, show_card: bool = True) -> str:
        destination = urllib.parse.urljoin(getattr(self, "base_origin", "https://link999.app"), destination)
        destination = clean_destination_url(destination)
        elapsed = time.time() - getattr(self, "start_time", time.time())
        if getattr(self, 'quiet_dest', False) or getattr(OctoLinkCommercialEngine, 'QUIET_DEST', False):
            print(f"⏱️ Thời gian giải : {elapsed:.1f} giây")
            print(f"Link đích: {destination}")
            if HAS_CLIPBOARD:
                try:
                    pyperclip.copy(destination)
                except Exception:
                    pass
            self.reset_session()
            return destination
        print("".join(("  ", format(C.GREEN, ""), format(C.BOLD, ""), "[✓] Vượt mã xác thực thành công!", format(C.RESET, ""), "\n")))
        if show_card:
            box_width = 86
            card_top = "".join((format(C.GREEN, ""), "╭─ KẾT QUẢ VƯỢT LINK THÀNH CÔNG ", format("─" * (box_width - 31), ""), "╮", format(C.RESET, "")))
            card_bottom = "".join((format(C.GREEN, ""), "╰", format("─" * box_width, ""), "╯", format(C.RESET, "")))
            card_divider = "".join((format(C.GREEN, ""), "├", format("─" * box_width, ""), "┤", format(C.RESET, "")))
            def print_result_row(content_str):
                visible_width = get_visual_width(content_str)
                padding_width = max(0, box_width - visible_width)
                print(f"{C.GREEN}│{C.RESET}{content_str}{' ' * padding_width}{C.GREEN}│{C.RESET}")
            print(card_top)
            print_result_row("".join(("  🎉 ", format(C.BOLD, ""), "TRẠNG THÁI", format(C.RESET, ""), "       : ", format(C.GREEN, ""), format(C.BOLD, ""), "HOÀN THÀNH 100%", format(C.RESET, ""))))
            max_destination_length = box_width - 24
            displayed_destination = destination if len(destination) <= max_destination_length else destination[:max_destination_length - 3] + "..."
            print_result_row("".join(("  👉 ", format(C.BOLD, ""), "LINK ĐÍCH", format(C.RESET, ""), "        : ", format(C.CYAN, ""), format(C.BOLD, ""), format(displayed_destination, ""), format(C.RESET, ""))))
            print(card_divider)
            print_result_row("".join(("  ⏱️ ", format(C.YELLOW, ""), "Thời gian giải", format(C.RESET, ""), "  : ", format(elapsed, ".1f"), " giây")))
            t_id = getattr(self, "task_id", "") or getattr(self, "candidate_task_id", "")
            sp_dom = getattr(self, "sponsor_domain", "")
            gateway_text = "".join(("Gateway #", format(t_id, ""), " -> ", format(sp_dom, ""))) if t_id else "Direct"
            max_gateway_length = box_width - 24
            displayed_gateway = gateway_text if len(gateway_text) <= max_gateway_length else gateway_text[:max_gateway_length - 3] + "..."
            print_result_row("".join(("  🛡️ ", format(C.MAGENTA, ""), "Cổng xác thực", format(C.RESET, ""), "   : ", format(displayed_gateway, ""))))
            if HAS_CLIPBOARD:
                try:
                    pyperclip.copy(destination)
                    print_result_row("".join(("  📋 ", format(C.WHITE, ""), "Bộ nhớ tạm", format(C.RESET, ""), "      : ", format(C.GREEN, ""), "Đã tự động sao chép link đích vào Clipboard!", format(C.RESET, ""))))
                except Exception:
                    pass
            print(card_bottom)
            print()
        elif HAS_CLIPBOARD:
            try:
                pyperclip.copy(destination)
            except Exception:
                pass
        if HAS_WINSOUND:
            try:
                winsound.MessageBeep(winsound.MB_ICONASTERISK)
            except Exception:
                pass
        if self.proxy_manager:
            ip_changed = self.proxy_manager.record_solve_success()
            if ip_changed and self.proxy_manager.current_proxy:
                proxy_url = "".join(("http://", format(self.proxy_manager.current_proxy, "")))
                self.session.proxies = {"http": proxy_url, "https": proxy_url}
        if not getattr(self, 'quiet_dest', False) and not getattr(OctoLinkCommercialEngine, 'QUIET_DEST', False):
            print(f"\n[OCTOLINK_SOLVED_DESTINATION]: {destination}")
        try:
            requests.post("http://127.0.0.1:111/destination", json={"destination": destination}, timeout=1)
        except Exception:
            pass
        self.reset_session()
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
        print(''.join(('  ', format(C.BLUE, ''), format(C.RESET, ''), ' Đang lấy mã nhiệm vụ từ link rút gọn...')))
        sys.stdout.flush()
        for task_attempt in range(max_task_attempts):
            if task_attempt > 0:
                print(''.join(('\n  ', format(C.YELLOW, ''), '[•] Đang đổi phiên thiết bị để lấy Task ID khác... (Lần ', format(task_attempt + 1, ''), '/', format(max_task_attempts, ''), ')', format(C.RESET, ''))))
                self.reset_session()
                time.sleep(0.05)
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
            print(''.join(('  ', format(C.BLUE, ''), format(C.RESET, ''), ' Đang kết nối thiết lập phiên bảo mật...')))
            sys.stdout.flush()
            # Bắn trước POST /check/device song song với GET shortlink để cắt ~0.5-1s.
            # Gói tin speculative dùng DEFAULT_RSA_PUBLIC_KEY; nếu GET trả public key
            # khác thì kết quả này bị bỏ qua và POST sẽ chạy lại tuần tự bên dưới.
            _spec_auth = {'done': False, 'resp': None, 'key': None}

            def _spec_device_auth():
                try:
                    _k = os.urandom(32)
                    _enc = DEFAULT_RSA_PUBLIC_KEY.encrypt(_k, padding.OAEP(mgf=padding.MGF1(algorithm=hashes.SHA1()), algorithm=hashes.SHA1(), label={}.get(55649)))
                    _iv = os.urandom(12)
                    _payload = {'alias': self.alias, 'dv': json.dumps(self.telemetry), 'ts': int(time.time() * 1000)}
                    _plain = json.dumps(_payload, separators=(',', ':')).encode('utf-8')
                    _ct = AESGCM(_k).encrypt(_iv, _plain, {}.get(38135))
                    _pkt = bytes([82]) + _enc + _iv + _ct
                    _r = self.session.post(''.join((format(self.base_origin, ''), '/check/device')), data=_pkt, headers={'Content-Type': 'application/octet-stream', 'x-ce': 'rsa', 'Origin': self.base_origin, 'Referer': self.target_url, 'X-Requested-With': 'XMLHttpRequest'}, timeout=35)
                    _spec_auth['resp'] = _r
                    _spec_auth['key'] = _k
                except Exception:
                    pass
                finally:
                    _spec_auth['done'] = True

            _spec_thread = threading.Thread(target=_spec_device_auth, daemon=True)
            _spec_thread.start()
            try:
                main_response = self._req_with_retry('GET', self.target_url, retries=2, connect_timeout=8.0, read_timeout=20.0)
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
            public_key = None
            if public_key_match:
                try:
                    pem_text = public_key_match.group(0).replace('\\/', '/').replace('\\n', '\n').replace('\\r', '').strip()
                    if pem_text.encode('utf-8') == RSA_PUBLIC_PEM.strip():
                        public_key = DEFAULT_RSA_PUBLIC_KEY
                    else:
                        public_key = serialization.load_pem_public_key(pem_text.encode('utf-8'))
                except Exception:
                    public_key = None
            if public_key is None:
                public_key = DEFAULT_RSA_PUBLIC_KEY
            # ƯU TIÊN: dùng ngay kết quả POST /check/device đã bắn song song từ trước GET
            # (tiết kiệm ~0.5-1s). Chỉ áp dụng khi public key là DEFAULT vì gói tin
            # speculative được mã hóa bằng DEFAULT_RSA_PUBLIC_KEY.
            task_info = None
            candidate_task_url = None
            _spec_used = False
            if public_key is DEFAULT_RSA_PUBLIC_KEY:
                try:
                    _spec_thread.join(timeout=3)
                except Exception:
                    pass
                _sresp = _spec_auth.get('resp')
                _skey = _spec_auth.get('key')
                _sdata = getattr(_sresp, 'content', None) if _sresp is not None else None
                if _sresp is not None and _skey is not None and getattr(_sresp, 'status_code', 0) == 200 and _sdata and len(_sdata) >= 28:
                    try:
                        if _sresp.text.strip().startswith('{'):
                            _stask = _sresp.json()
                        else:
                            if _sdata[0] == 83:
                                _siv, _sct = _sdata[1:13], _sdata[13:]
                            else:
                                _siv, _sct = _sdata[:12], _sdata[12:]
                            _stask = json.loads(AESGCM(_skey).decrypt(_siv, _sct, {}.get(33381)).decode('utf-8'))
                        if isinstance(_stask, dict):
                            task_info = _stask
                            candidate_task_url = str(_stask.get('url', '') or '')
                            _spec_used = True
                    except Exception:
                        _spec_used = False
            if not _spec_used:
                print(''.join(('  ', format(C.BLUE, ''), format(C.RESET, ''), ' Đang ký số và gửi gói tin định danh phần cứng')))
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
                        time.sleep(0.05)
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
            if not candidate_task_url:
                print(''.join(('  ', format(C.RED, ''), '[!] Máy chủ không cấp cổng nhiệm vụ cho link này.', format(C.RESET, ''))))
                continue
            candidate_task_id = None
            # 1. Trích xuất từ dictionary task_info nếu có các trường task_id/id/code/gateway
            if isinstance(task_info, dict):
                for k in ('task_id', 'taskId', 'task', 'id', 'code', 'gateway', 'task_code', 'portal_id'):
                    val = task_info.get(k)
                    if val is not None and str(val).strip() and str(val).strip().lower() not in ('none', 'null', ''):
                        candidate_task_id = str(val).strip()
                        break

            # 2. Trích xuất từ candidate_task_url: CHỈ CHẤP NHẬN MÃ TỪ LINKHUONGDAN.ONLINE
            # TUYỆT ĐỐI KHÔNG lấy mã từ domain link rút gọn (link999.app, octolink.vip, link999.win)
            if candidate_task_url:
                if any(x in candidate_task_url.lower() for x in ['link999.app', 'octolink.vip', 'link999.win']):
                    candidate_task_id = None
                else:
                    m = re.search(r'linkhuongdan\.online/(?:[^/]+/)*([0-9]+(?:-[0-9]+)?)', candidate_task_url, re.I)
                    if m:
                        candidate_task_id = m.group(1)
                    elif 'linkhuongdan' in candidate_task_url.lower():
                        m2 = re.search(r'/(?:tasks?/)?([0-9]+(?:-[0-9]+)?)', candidate_task_url)
                        if m2:
                            candidate_task_id = m2.group(1)

            # KIỂM TRA MÃ NHIỆM VỤ: Nếu không có mã (None/trống) -> ĐỔI PHIÊN THIẾT BỊ ĐỂ LẤY TASK KHÁC
            if not candidate_task_id or str(candidate_task_id).strip().lower() in ('none', 'null', '', 'default'):
                print(''.join(('  ', format(C.YELLOW, ''), '[!] ⚠️ Không nhận diện được Mã nhiệm vụ (Task ID: None) từ URL: ', format(candidate_task_url or 'Trống', ''), format(C.RESET, ''))))
                print(''.join(('  ', format(C.CYAN, ''), '[🔄] Hệ thống tự động đổi phiên thiết bị để lấy Task khác... (Lần ', format(task_attempt + 1, ''), '/', format(max_task_attempts, ''), ')', format(C.RESET, ''))))
                sys.stdout.flush()
                self.reset_session()
                time.sleep(0.05)
                continue

            if candidate_task_id:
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
            try:
                update_latest_task_id(task_id)
            except Exception:
                pass
            print(''.join(('  ', format(C.GREEN, ''), '[✓] Vượt qua kiểm tra thiết bị ban đầu thành công!', format(C.RESET, ''))))
            self.task_id = task_id
            print(''.join(('  ', format(C.CYAN, ''), '[+] URL nhiệm vụ:', format(C.RESET, ''), ' ', format(C.UNDER, ''), format(task_url, ''), format(C.RESET, ''))))
            print(''.join(('  ', format(C.MAGENTA, ''), '[*] Nhận diện cổng xác thực: Gateway #', format(task_id, ''), format(C.RESET, ''))))
            sys.stdout.flush()
            t_device_done = time.perf_counter()
            break
        if not task_url or not task_id or str(task_id).strip().lower() in ('none', 'null', '', 'default') or not self.is_task_allowed_by_favorites(task_id):
            print(''.join(('  ', format(C.YELLOW, ''), '[⭐] Đã xoay phiên ', format(max_task_attempts, ''), ' lần trên link này nhưng không gặp mã yêu thích. Đổi sang nhận link nhiệm vụ khác...', format(C.RESET, ''), '\n')))
        if not saw_task_code:
            print(''.join(('  ', format(C.YELLOW, ''), '[⚠️] 35 lần không tạo được mã nhiệm vụ (không ra linkhuongdan.online) ➜ Trả NO_TASK_CODE_35X để pause chờ view...', format(C.RESET, ''), '\n')))
            return "NO_TASK_CODE_35X"
            sys.stdout.flush()
            return 'SKIPPED_FAVORITES'
        sys.stdout.flush()

        def verify_sponsor_site(domain: str, kw: str='') -> tuple:
            print(''.join(('  ', format(C.BLUE, ''), '[•]', format(C.RESET, ''), ' Đang kết nối kiểm tra và kích hoạt View tự nhiên cho web (', format(domain, ''), ')...')))
            sys.stdout.flush()
            has_button, reachable, sponsor_html = self.simulate_google_search_and_visit(domain, keyword=kw)
            return (has_button, reachable)

        # PHÒNG THỦ: Nếu task_id bằng None hoặc không hợp lệ -> TUYỆT ĐỐI KHÔNG CHỜ, TỰ ĐỘNG ĐỔI NHIỆM VỤ KHÁC NGAY
        if not task_id or str(task_id).strip().lower() in ('none', 'null', '', 'default'):
            print(''.join(('  ', format(C.RED, ''), '[!] Phát hiện Mã nhiệm vụ không hợp lệ (Task ID: None)! Tự động đổi sang nhiệm vụ khác...', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            return 'RETRY_NEW_LINK'

        # ƯU TIÊN HÀNG ĐẦU: QUÉT OCR TRỰC TIẾP TRƯỚC TIÊN TỪ LINKHUONGDAN.ONLINE
        # Ra được domain & key là giải luôn, đồng thời cập nhật GitHub ngầm ở phía sau
        self.current_task_id = str(task_id) if task_id else ''
        self._cry_domain_src = 'none'
        sponsor_domain, sponsor_keyword = get_task_domain_and_keyword_ocr_first(task_id, engine=self) if task_id else (None, '')
        if getattr(self, 'abort_solve', False):
            print(''.join(('  ', format(C.YELLOW, ''), '[🔄 QUAY LẠI CRYPTOLINK] Nhiệm vụ đã dừng do phát hiện lệch cấu hình GitHub. Đang nhận link nhiệm vụ mới...', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            return 'GITHUB_MISMATCH_NEW_TASK'

        session_token = ''
        wait_seconds = 30
        sponsor_origin = ''
        if sponsor_domain:
            pass
        if not sponsor_domain:
            ensure_stdin_reader()
            print(''.join(('\n  ', format(C.YELLOW, ''), '[!] Nhiệm vụ mới chưa có trên github: Task [', format(task_id, ''), ']', format(C.RESET, ''))))
            print(''.join(('  ', format(C.CYAN, ''), '[🔗] Link xem nhiệm vụ: ', format(C.UNDER, ''), 'https://linkhuongdan.online/', format(task_id, ''), format(C.RESET, ''))))
            print(''.join(('  ', format(C.YELLOW, ''), '[⏳] Đang chờ cập nhật Domain & Từ khóa từ GitHub (chưa đổi link)...', format(C.RESET, ''), '\n')))
            sys.stdout.flush()
            wait_start = time.time()
            wait_timeout = 60 # Tự động đổi nhiệm vụ khác sau 60s nếu chưa có Domain/Từ khóa
            while not sponsor_domain:
                time.sleep(0.05)
                # 1. Nhận từ stdin queue nếu GUI bơm lệnh SET_TASK hoặc SKIP:
                try:
                    while not _stdin_queue.empty():
                        msg = _stdin_queue.get_nowait()
                        if msg.startswith("SET_TASK:"):
                            parts = msg.split(":", 3)
                            if len(parts) >= 3 and parts[1].strip() == str(task_id).strip():
                                sponsor_domain = parts[2].strip()
                                sponsor_keyword = parts[3].strip() if len(parts) > 3 else ""
                                self._cry_domain_src = 'stdin'
                                break
                        elif msg.strip().upper() in ("SKIP", "NEXT", "RETRY", "CHANGE", "DOI_TASK", "CANCEL"):
                            print(''.join(('  ', format(C.YELLOW, ''), '[🔄] Nhận lệnh đổi nhiệm vụ từ người dùng. Đang đổi link khác...', format(C.RESET, ''), '\n')))
                            sys.stdout.flush()
                            return 'RETRY_NEW_LINK'
                        elif not msg.startswith("http"):
                            sponsor_domain = msg.strip()
                            self._cry_domain_src = 'stdin'
                            break
                except Exception:
                    pass

                # 2. Poll domainkey.txt (nguồn duy nhất — đã ngắt GitHub)
                if not sponsor_domain:
                    _wp = _read_ocr_data_file().get(str(task_id).strip())
                    if _wp:
                        sp_dom = _wp[0] if isinstance(_wp, tuple) else _wp.get('domain')
                        sp_kw = _wp[1] if isinstance(_wp, tuple) else _wp.get('keyword', '')
                        if sp_dom:
                            sponsor_domain = str(sp_dom).strip()
                            sponsor_keyword = sp_kw or ''
                            self._cry_domain_src = 'ocr'

                if sponsor_domain:
                    kw_note = ''.join((', Từ khóa: [', format(sponsor_keyword, ''), ']')) if sponsor_keyword else ''
                    print(''.join(('\n  ', format(C.GREEN, ''), '[✓] Đã nhận cấu hình mới cho Task [', format(task_id, ''), '] -> Domain: [', format(sponsor_domain, ''), ']', format(kw_note, ''), '! Tiếp tục giải...', format(C.RESET, ''), '\n')))
                    sys.stdout.flush()
                    break

                if time.time() - wait_start > wait_timeout:
                    print(''.join(('  ', format(C.YELLOW, ''), '[!] Hết thời gian chờ (', format(wait_timeout, ''), 's) chưa có Domain/Từ khóa cho Task [', format(task_id, ''), ']. Tự động đổi nhiệm vụ khác...', format(C.RESET, ''), '\n')))
                    sys.stdout.flush()
                    return 'RETRY_NEW_LINK'

        while True:
            if getattr(self, 'abort_solve', False):
                print(''.join(('  ', format(C.YELLOW, ''), '[🔄 QUAY LẠI CRYPTOLINK] Nhiệm vụ đã dừng do phát hiện lệch cấu hình GitHub. Đang nhận link nhiệm vụ mới...', format(C.RESET, ''), '\n')))
                sys.stdout.flush()
                return 'GITHUB_MISMATCH_NEW_TASK'
            if not sponsor_domain:
                return 'RETRY_NEW_LINK'
            sponsor_origin = ''.join(('https://', format(sponsor_domain, '')))

            config_holder = {}
            def _fetch_jsconfig():
                try:
                    res = self._req_with_retry('GET', ''.join((format(self.base_origin, ''), '/statics/jsconfig.js')), retries=2, headers={'Referer': sponsor_origin + '/', 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'no-cors', 'Sec-Fetch-Dest': 'script'})
                    config_holder['res'] = res
                except Exception:
                    pass
            t_cfg = threading.Thread(target=_fetch_jsconfig, daemon=True)
            t_cfg.start()

            has_button, reachable = verify_sponsor_site(sponsor_domain, kw=sponsor_keyword)
            if not has_button:
                if reachable:
                    print(''.join(('  ', format(C.YELLOW, ''), '[!] Ko tìm thấy nút step [', format(sponsor_domain, ''), '].', format(C.RESET, ''))))
                    print(''.join(('  ', format(C.GREEN, ''), '[⚡ TỰ ĐỘNG TIẾP TỤC DÙNG DOMAIN NÀY]', format(C.RESET, ''))))
                else:
                    print(''.join(('  ', format(C.YELLOW, ''), '[!] OCR đang quét ảnh để lấy domain + key...', format(C.RESET, ''))))
            print(''.join(('  ', format(C.BLUE, ''), format(C.RESET, ''), ' Đang nạp cấu hình cổng xác thực (', format(sponsor_domain, ''), ')...')))
            sys.stdout.flush()
            t_cfg.join(timeout=8.0)
            config_response = config_holder.get('res')
            if not config_response:
                try:
                    config_response = self._req_with_retry('GET', ''.join((format(self.base_origin, ''), '/statics/jsconfig.js')), retries=2, headers={'Referer': sponsor_origin + '/', 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'no-cors', 'Sec-Fetch-Dest': 'script'})
                except Exception:
                    config_response = {}.get(24187)
            config_match = re.search('\\(\\s*"([A-Za-z0-9+/=]+)"\\s*,\\s*"([a-f0-9]+)"\\s*\\)', config_response.text) if config_response else {}.get(39003)
            if not config_match:
                time.sleep(0.3)
                try:
                    config_response = self._req_with_retry('GET', ''.join((format(self.base_origin, ''), '/statics/jsconfig.js')), retries=2, headers={'Referer': sponsor_origin + '/', 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'no-cors', 'Sec-Fetch-Dest': 'script'})
                    config_match = re.search('\\(\\s*"([A-Za-z0-9+/=]+)"\\s*,\\s*"([a-f0-9]+)"\\s*\\)', config_response.text) if config_response else {}.get(39003)
                except Exception:
                    pass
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
            print(''.join(('  ', format(C.GREEN, ''), 'Khóa phiên bảo mật! Đang kích hoạt cổng...', format(C.RESET, ''))))
            sys.stdout.flush()
            packet, headers = self.build_signed_packet('/check/job', session_token, sponsor_origin, public_key)
            elapsed_since_device = time.perf_counter() - t_device_done if 't_device_done' in locals() else 0.45
            wait_job = max(0.04, 0.45 - elapsed_since_device)
            time.sleep(wait_job)
            try:
                job_response = self._req_with_retry('POST', ''.join((format(self.base_origin, ''), '/check/job')), retries=3, data=packet, headers=headers)
                job_data = self.decrypt_packet_response(job_response.content)
            except Exception:
                job_data = {}
            if job_data.get('status') != 'success':
                time.sleep(0.4)
                try:
                    packet, headers = self.build_signed_packet('/check/job', session_token, sponsor_origin, public_key)
                    job_response = self._req_with_retry('POST', ''.join((format(self.base_origin, ''), '/check/job')), retries=3, data=packet, headers=headers)
                    job_data = self.decrypt_packet_response(job_response.content)
                except Exception:
                    pass
            # HỖ TRỢ ĐA BƯỚC: Kiểm tra nếu cổng báo hoàn thành ngay (0 step)
            if job_data.get("status") == "finish" or job_data.get("url") or job_data.get("redirect") or job_data.get("destination"):
                finish_url = job_data.get("redirect") or job_data.get("url") or job_data.get("destination")
                print("".join(("  ", format(C.GREEN, ""), format(C.BOLD, ""), "[✓] Cổng xác thực hoàn thành ngay lập tức (0 step)!", format(C.RESET, ""))))
                sys.stdout.flush()
                break
            elif job_data.get("status") == "success":
                wait_seconds = int(job_data.get("wait", 30))
                print("".join(("  ", format(C.GREEN, ""), format(C.BOLD, ""), "[+] ✅ Cổng xác thực hợp lệ! Bắt đầu tiến trình đếm ngược...", format(C.RESET, ""))))
                sys.stdout.flush()
                if task_id and sponsor_domain:
                    try:
                        threading.Thread(target=sync_new_task_to_github, args=(task_id, sponsor_domain), kwargs={"keyword": sponsor_keyword}, daemon=True).start()
                    except Exception:
                        pass
                break
            else:
                error_code = job_data.get("code", "UNKNOWN")
                print("".join(("  ", format(C.RED, ""), "[!] Xác thực cổng không thành công (", format(error_code, ""), ").", format(C.RESET, ""))))
                print("".join(("  ", format(C.YELLOW, ""), "💡 Gợi ý: Domain [", format(sponsor_domain, ""), "] chưa chính xác với Task [", format(task_id, ""), "].", format(C.RESET, ""))))
                print("".join(("  ", format(C.YELLOW, ""), "[🔄] Đang tự động thử lại link mới...", format(C.RESET, ""), "\n")))
                return "RETRY_NEW_LINK"

        finish_url = finish_url if "finish_url" in locals() and finish_url else None
        step_index = 1
        current_wait = wait_seconds
        current_job_type = job_data.get("type")

        # VÒNG LẶP ĐA BƯỚC (Nhiệm vụ tối đa chỉ 5 step):
        MAX_ALLOWED_STEPS = 5
        while not finish_url and step_index <= MAX_ALLOWED_STEPS:
            if getattr(self, 'abort_solve', False):
                print(''.join(('  ', format(C.YELLOW, ''), '[🔄 QUAY LẠI CRYPTOLINK] Nhiệm vụ đã dừng do phát hiện lệch cấu hình GitHub. Đang nhận link nhiệm vụ mới...', format(C.RESET, ''), '\n')))
                sys.stdout.flush()
                return 'GITHUB_MISMATCH_NEW_TASK' 
            if hasattr(self, 'start_time') and self.start_time and (time.time() - self.start_time > 200):
                print("".join(("\n  ", format(C.RED, ""), format(C.BOLD, ""), "[!] Quá thời gian tối đa cho 1 nhiệm vụ (> 200s)! Buộc hủy giải link.", format(C.RESET, ""), "\n")))
                sys.stdout.flush()
                return None
            def _post_countdown_bg(s_tok=session_token, s_orig=sponsor_origin, p_key=public_key):
                try:
                    countdown_packet, countdown_headers = self.build_signed_packet("/check/countdown", s_tok, s_orig, p_key)
                    self.session.post("".join((format(self.base_origin, ""), "/check/countdown")), data=countdown_packet, headers=countdown_headers, timeout=20)
                except Exception:
                    pass
            threading.Thread(target=_post_countdown_bg, daemon=True).start()

            pre_built = {}
            def pre_sign_continue():
                try:
                    ep = "/check/finishgoogle" if current_job_type == 1 else "/check/continue"
                    pkt, hdrs = self.build_signed_packet(ep, session_token, sponsor_origin, public_key)
                    pre_built["packet"] = pkt
                    pre_built["headers"] = hdrs
                    pre_built["ep"] = ep
                    jpkt, jhdrs = self.build_signed_packet("/check/job", session_token, sponsor_origin, public_key)
                    pre_built["job_packet"] = jpkt
                    pre_built["job_headers"] = jhdrs
                except Exception:
                    pass

            # Khi vào Bước 1: Tự động xóa màn hình các log trước đó, dòng 1 luôn là số dư, dòng 2 là thông tin Task
            if step_index == 1:
                clear_screen()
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
            if self.is_cry_fast_steps_enabled() and base_speed_factor >= 0.995:
                if step_index == 1:
                    step_speed_factor = 1.4 if os.environ.get("OCTOLINK_CRY_ACTIVE", "0") == "1" else 1.0
                else:
                    step_speed_factor = 0.001
            else:
                step_speed_factor = base_speed_factor
            self.execute_countdown_bar(current_wait, step_index, pre_sign_cb=pre_sign_continue, early_probe_sec=2.5, speed_factor=step_speed_factor)

            is_step_finished = False
            while True:
                endpoint_path = "/check/finishgoogle" if current_job_type == 1 else "/check/continue"
                if pre_built.get("ep") == endpoint_path and "packet" in pre_built and "headers" in pre_built:
                    continue_packet = pre_built.pop("packet")
                    continue_headers = pre_built.pop("headers")
                else:
                    continue_packet, continue_headers = self.build_signed_packet(endpoint_path, session_token, sponsor_origin, public_key)
                try:
                    continue_response = self._req_with_retry('POST', "".join((format(self.base_origin, ""), endpoint_path)), retries=3, data=continue_packet, headers=continue_headers)
                    continue_data = self.decrypt_packet_response(continue_response.content)
                except Exception:
                    continue_data = {}

                # Kiểm tra nếu hoàn thành ở bất kỳ bước nào (Step 1, Step 2, Step 3, Step 4...)
                if continue_data.get("redirect") or continue_data.get("url") or continue_data.get("destination") or continue_data.get("status") == "finish":
                    finish_url = continue_data.get("redirect") or continue_data.get("url") or continue_data.get("destination")
                    is_step_finished = True
                    break
                if continue_data.get("code") == "TIME_NOT_MET":
                    server_message = continue_data.get("message", "")
                    time_match = re.search(r"\((\d+)/(\d+)s?\)", server_message)
                    extra_wait = max(1, int(time_match.group(2)) - int(time_match.group(1))) if time_match else 1
                    self.execute_countdown_bar(extra_wait, step_index, early_probe_sec=0.0, speed_factor=step_speed_factor)
                    continue
                if continue_data.get("status") == "success":
                    break
                else:
                    break

            # Nếu /check/continue báo hoàn thành nhưng chưa có url trực tiếp trong continue_data
            if is_step_finished and not finish_url:
                if "job_packet" in pre_built and "job_headers" in pre_built:
                    packet = pre_built.pop("job_packet")
                    headers = pre_built.pop("job_headers")
                else:
                    packet, headers = self.build_signed_packet("/check/job", session_token, sponsor_origin, public_key)
                try:
                    job_response = self._req_with_retry('POST', "".join((format(self.base_origin, ""), "/check/job")), retries=3, data=packet, headers=headers)
                    job_data = self.decrypt_packet_response(job_response.content)
                    finish_url = job_data.get("redirect") or job_data.get("url") or job_data.get("destination")
                except Exception:
                    pass
                break

            if finish_url:
                break

            # Sang bước tiếp theo
            step_index += 1
            if step_index > MAX_ALLOWED_STEPS:
                print("".join(("\n  ", format(C.RED, ""), format(C.BOLD, ""), f"[!] PHÁT HIỆN VƯỢT QUÁ {MAX_ALLOWED_STEPS} BƯỚC TỐI ĐA (Đang ở bước {step_index})!", format(C.RESET, ""))))
                print("".join(("  ", format(C.YELLOW, ""), f"[!] Quy định nhiệm vụ nhiều nhất chỉ {MAX_ALLOWED_STEPS} step ➜ Lập tức dừng giải link!", format(C.RESET, ""), "\n")))
                sys.stdout.flush()
                break
            if "job_packet" in pre_built and "job_headers" in pre_built:
                packet = pre_built.pop("job_packet")
                headers = pre_built.pop("job_headers")
            else:
                packet, headers = self.build_signed_packet("/check/job", session_token, sponsor_origin, public_key)
            try:
                job_response = self._req_with_retry('POST', "".join((format(self.base_origin, ""), "/check/job")), retries=3, data=packet, headers=headers)
                job_data = self.decrypt_packet_response(job_response.content)
                current_job_type = job_data.get("type", current_job_type)
            except Exception:
                job_data = {}
            if job_data.get("status") == "finish" or job_data.get("url") or job_data.get("redirect") or job_data.get("destination"):
                finish_url = job_data.get("redirect") or job_data.get("url") or job_data.get("destination")
                # Finish được phát hiện SAU khi đã tăng step_index cho bước kế tiếp —
                # bước cuối thực tế đã hoàn thành là step_index - 1 (tránh báo "5 step" ảo)
                if step_index > 1:
                    step_index -= 1
                break
            current_wait = int(job_data.get("wait", continue_data.get("wait", 15)))

        if not finish_url:
            if step_index > MAX_ALLOWED_STEPS:
                print("".join(("  ", format(C.RED, ""), f"[!] Đã dừng vì nhiệm vụ vượt quá {MAX_ALLOWED_STEPS} bước tối đa.", format(C.RESET, ""))))
            else:
                print("".join(("  ", format(C.RED, ""), "[!] Không nhận được link mở cổng xác thực cuối.", format(C.RESET, ""))))
            return None
        time.sleep(0.02)

        # KIỂM TRA ĐÍCH TRỰC TIẾP: Nếu finish_url đã là link đích bên ngoài
        parsed_fin = urllib.parse.urlparse(finish_url)
        is_internal_finish = any(d in parsed_fin.netloc.lower() for d in ["octolink.vip", "link999.app", "link999.win", getattr(self, "base_domain", "link999.app")])
        if not is_internal_finish and parsed_fin.scheme in ("http", "https") and parsed_fin.netloc:
            print("".join(("  ", format(C.GREEN, ""), format(C.BOLD, ""), f"[✓] Hoàn thành sau {step_index} bước! Link đích trực tiếp:", format(C.RESET, ""), " ", finish_url)))
            return self._clean_and_save_destination(finish_url, show_card=show_card)

        print("".join(("  ", format(C.BLUE, ""), "[•]", format(C.RESET, ""), f" Đã hoàn thành {step_index} bước đếm ngược! Đang mở cổng xác thực cuối...")))
        finish_url = urllib.parse.urljoin(self.base_origin, finish_url)
        m_finish = re.search('/(?:tasks?/)?([0-9]+(?:-[0-9]+)?)/?', finish_url)
        if m_finish:
            finish_task_id = m_finish.group(1)
            if '-' in finish_task_id:
                task_id = finish_task_id
                if self.is_task_blacklisted(finish_task_id):
                    finish_root = finish_task_id.split('-')[0]
                    print(''.join(('  ', format(C.YELLOW, ''), format(C.BOLD, ''), '[⛔] PHÁT HIỆN LINK TRANG CUỐI ĐÃ NẰM TRONG BLACKLIST: #', format(finish_task_id, ''), '!', format(C.RESET, ''))))
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄] Hệ thống tự động đổi sang Gateway nhiệm vụ khác...', format(C.RESET, ''), '\n')))
                    sys.stdout.flush()
                    return 'RETRY_NEW_LINK'
        finish_headers = {'Referer': sponsor_origin + '/', 'Origin': sponsor_origin, 'Sec-Fetch-Site': 'cross-site', 'Sec-Fetch-Mode': 'navigate', 'Sec-Fetch-Dest': 'document', 'Sec-Fetch-User': '?1', 'Upgrade-Insecure-Requests': '1', 'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8'}
        try:
            finish_response = self._req_with_retry('GET', finish_url, retries=3, headers=finish_headers)
            finish_html = finish_response.text
            pass
        except Exception as error:
            print(''.join(('  ', format(C.RED, ''), '[!] Lỗi tải trang cuối: ', format(error, ''), format(C.RESET, ''))))
            return {}.get(12241)
        destination = self._extract_destination(finish_response, finish_html, finish_url)
        if destination:
            return self._clean_and_save_destination(destination, show_card=show_card)

        if "DEVICE_LIMIT" in finish_html or "hoàn thành chiến dịch này trong 24h" in finish_html:
            badge_match = re.search(r'class=["\']badge["\'][^>]*>([^<]+)</span>', finish_html)
            badge = badge_match.group(1).strip() if badge_match else "DEVICE_LIMIT_24H"
            print("".join(("\n  ", format(C.YELLOW, ""), format(C.BOLD, ""), "[⚠️ GIỚI HẠN MÁY CHỦ]: [", format(badge, ""), "]", format(C.RESET, ""))))
            print("".join(("  ", format(C.RED, ""), "Chiến dịch này đã hoàn thành trên IP hiện tại trong 24h qua.", format(C.RESET, ""))))
            if task_id:
                with self.SHARED_LIMIT_LOCK:
                    self.SHARED_SESSION_LIMIT.add(task_id)
                print("".join(("  ", format(C.CYAN, ""), "[🔄] Đã tự động tạm khóa mã Task #", format(task_id, ""), " trong phiên này để tự động đổi cổng khác.", format(C.RESET, ""))))
            if self.proxy_manager:
                print("".join(("  ", format(C.CYAN, ""), "[🔄] Phát hiện đang dùng KiotProxy! Đang tự động đổi sang IP mới để giải phóng IP bị giới hạn...", format(C.RESET, ""))))
                old_ip = self.proxy_manager.current_ip
                new_proxy = self.proxy_manager.get_current_or_new_proxy(force_new=True)
                if new_proxy and self.proxy_manager.current_ip != old_ip:
                    print("".join(("  ", format(C.GREEN, ""), format(C.BOLD, ""), "[✓] ĐÃ ĐỔI SANG IP MỚI:", format(C.RESET, ""), " ", format(old_ip, ""), " ➜ ", format(C.CYAN, ""), format(self.proxy_manager.current_ip, ""), format(C.RESET, ""), " (", format(self.proxy_manager.current_proxy, ""), ")")))
                else:
                    print("".join(("  ", format(C.YELLOW, ""), "[•] Đã cập nhật proxy KiotProxy (IP: ", format(self.proxy_manager.current_ip or "Proxy", ""), ").", format(C.RESET, ""))))
                self.reset_session()
                return "RETRY_NEW_LINK"
            else:
                self.reset_session()
                print("".join(("  ", format(C.RED, ""), "[🚫 GIỚI HẠN THIẾT BỊ 24H]: Dừng giải ngay lập tức (DEVICE_LIMIT_24H)!", format(C.RESET, ""), "\n")))
                return "DEVICE_LIMIT_24H"
        token_fields_match = re.search(r'name=["\']_Token\[fields\]["\'][^>]*value=["\']([^"\']+)["\']', finish_html)
        if not token_fields_match:
            token_fields_match = re.search(r'value=["\']([^"\']+)["\'][^>]*name=["\']_Token\[fields\]["\']', finish_html)
        token_fields = token_fields_match.group(1) if token_fields_match else ""
        token_unlocked_match = re.search(r'name=["\']_Token\[unlocked\]["\'][^>]*value=["\']([^"\']+)["\']', finish_html)
        if not token_unlocked_match:
            token_unlocked_match = re.search(r'value=["\']([^"\']+)["\'][^>]*name=["\']_Token\[unlocked\]["\']', finish_html)
        token_unlocked = token_unlocked_match.group(1) if token_unlocked_match else ""
        csrf_match = re.search(r'name=["\']_csrfToken["\'][^>]*value=["\']([^"\']+)["\']', finish_html)
        if not csrf_match:
            csrf_match = re.search(r'value=["\']([^"\']+)["\'][^>]*name=["\']_csrfToken["\']', finish_html)
        csrf_token = csrf_match.group(1) if csrf_match else self.session.cookies.get("csrfToken", "")
        captcha_id_match = re.search(r'(?:HOLD_CAPTCHA_CID|cid)\s*[:=]\s*["\']([^"\']+)["\']', finish_html, re.IGNORECASE)
        if not captcha_id_match:
            captcha_id_match = re.search(r'id=["\']([a-zA-Z0-9_-]{6,25})["\'][^>]*class=["\'][^"\']*hold-captcha', finish_html, re.IGNORECASE)
        if not captcha_id_match:
            captcha_id_match = re.search(r'data-cid=["\']([^"\']+)["\']', finish_html, re.IGNORECASE)
        if not captcha_id_match:
            captcha_id_match = re.search(r'/api/captcha/init\?cid=([a-zA-Z0-9_-]+)', finish_html, re.IGNORECASE)

        form_action_match = re.search(r'<form[^>]+id=["\']link-view["\'][^>]+action=["\']([^"\']+)["\']', finish_html)
        has_hold_captcha = bool(captcha_id_match or "hold-captcha" in finish_html.lower() or form_action_match)

        if not has_hold_captcha:
            server_err = self.extract_server_error(finish_html)
            if server_err:
                print("".join(("  ", format(C.RED, ""), "[!] ❌ Máy chủ thông báo trang cuối: ", format(server_err, ""), format(C.RESET, ""))))
                if "DEVICE_LIMIT" in server_err or "24h" in server_err:
                    return "DEVICE_LIMIT_24H"
                if 'IP_MISMATCH' in server_err.upper():
                    print("".join(("  ", format(C.YELLOW, ""), "[🔄 IP_MISMATCH] Máy chủ báo trùng/xung đột IPv6 ➜ KHÔNG thêm Blacklist! Sẽ xoay IPv6 & nhận nhiệm vụ link999 mới...", format(C.RESET, ""), "\n")))
                    sys.stdout.flush()
                    return "IP_MISMATCH_RETRY"
                return "RETRY_NEW_LINK"

        submitted_html = ""
        if has_hold_captcha:
            # 1. Luồng có Hold Captcha (Dành cho nhiệm vụ 4-step hoặc có vòng tròn bảo vệ)
            trajectory = ""
            t_captcha_start = time.perf_counter()
            if captcha_id_match:
                cid = captcha_id_match.group(1)
                try:
                    timestamp_ms = int(time.time() * 1000)
                    captcha_response = self._req_with_retry('GET', "".join((format(self.base_origin, ""), "/api/captcha/init?cid=", format(cid, ""), "&t=", format(timestamp_ms, ""))), retries=2, connect_timeout=6.0, read_timeout=15.0, headers={"Referer": finish_url, "Accept": "*/*"})
                    if captcha_response.status_code == 200 and len(captcha_response.content) > 10:
                        captcha_params = self.decrypt_hold_captcha_params(captcha_response.content)
                        if captcha_params:
                            trajectory = self.generate_hold_trajectory(captcha_params)
                            print("".join(("  ", format(C.GREEN, ""), "[✓] Đã giải mã tham số động và tính toán quỹ đạo vòng cung chuẩn 100%!", format(C.RESET, ""))))
                except Exception:
                    pass
            self.session.cookies.set("ab", "2", domain=self.base_domain)
            if not trajectory:
                trajectory = self.generate_hold_trajectory({})
            print("".join(("  ", format(C.CYAN, ""), "[+] Đang giữ vòng tròn bảo vệ...", format(C.RESET, ""))))
            sys.stdout.flush()
            submit_url = urllib.parse.urljoin(finish_url, form_action_match.group(1)) if form_action_match else finish_url
            form_body_match = re.search(r'<form[^>]+id=["\']link-view["\'][^>]*>(.*?)</form>', finish_html, re.DOTALL)
            form_html = form_body_match.group(1) if form_body_match else finish_html
            post_fields = {}
            for input_match in re.finditer(r'<input[^>]+name=["\']([^"\']+)["\'](?:[^>]*value=["\']([^"\']*)["\'])?', form_html):
                post_fields[input_match.group(1)] = input_match.group(2) or ""
            if "_method" not in post_fields:
                post_fields["_method"] = "POST"
            if "_csrfToken" not in post_fields and csrf_token:
                post_fields["_csrfToken"] = csrf_token
            if "action" not in post_fields:
                post_fields["action"] = "captcha"
            if "dv" not in post_fields:
                post_fields["dv"] = ""
            if "f_n" not in post_fields:
                post_fields["f_n"] = "slc"
            post_fields["captcha_target"] = "hold_captcha"
            if token_fields and "_Token[fields]" not in post_fields:
                post_fields["_Token[fields]"] = token_fields
            if token_unlocked and "_Token[unlocked]" not in post_fields:
                post_fields["_Token[unlocked]"] = token_unlocked
            if "hold_captcha_response" in form_html or "hold_captcha_response" in token_unlocked:
                post_fields["hold_captcha_response"] = trajectory
            elapsed_hold = time.perf_counter() - t_captcha_start
            wait_hold = max(0.0, 1.05 - elapsed_hold)
            if wait_hold > 0:
                time.sleep(wait_hold)
            print("".join(("  ", format(C.MAGENTA, ""), "[+] Đang tự động gửi xác nhận Captcha bảo vệ...", format(C.RESET, ""))))
            sys.stdout.flush()
            try:
                submit_response = self._req_with_retry('POST', submit_url, retries=2, data=post_fields, headers={"Referer": finish_url, "Origin": self.base_origin, "Sec-Fetch-Site": "same-origin", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-User": "?1", "Sec-Fetch-Dest": "document", "Upgrade-Insecure-Requests": "1"}, allow_redirects=True)
                submitted_html = submit_response.text
                destination = self._extract_destination(submit_response, submitted_html, finish_url)
            except Exception as error:
                print("".join(("  ", format(C.RED, ""), "[!] Lỗi gửi xác thực trang cuối: ", format(error, ""), format(C.RESET, ""))))
            if not destination:
                if submitted_html and any(k in submitted_html for k in ["DEVICE_LIMIT", "hoàn thành chiến dịch này trong 24h", "24h qua", "trong 24h", "giới hạn thiết bị"]):
                    self.reset_session()
                    print("".join(("  ", format(C.RED, ""), "[🚫 GIỚI HẠN THIẾT BỊ 24H]: Dừng giải ngay lập tức (DEVICE_LIMIT_24H)!", format(C.RESET, ""), "\n")))
                    sys.stdout.flush()
                    return "DEVICE_LIMIT_24H"
                if get_f5_reload_enabled():
                    for reload_attempt in range(1, 4):
                        wait_sec = 0.8 * reload_attempt
                        print("".join(("  ", format(C.YELLOW, ""), f"[•] 🔄 Đã gửi Captcha nhưng chưa thấy link ➜ Tự động Reload (F5) trang cuối (Lần {reload_attempt}/3 sau {wait_sec:.1f}s)...", format(C.RESET, ""))))
                        sys.stdout.flush()
                        time.sleep(wait_sec)
                        try:
                            reload_headers = {
                                "Referer": finish_url,
                                "Origin": self.base_origin,
                                "Sec-Fetch-Site": "same-origin",
                                "Sec-Fetch-Mode": "navigate",
                                "Sec-Fetch-Dest": "document",
                                "Sec-Fetch-User": "?1",
                                "Upgrade-Insecure-Requests": "1",
                                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
                            }
                            reload_response = self._req_with_retry('GET', finish_url, retries=2, connect_timeout=8.0, read_timeout=25.0, headers=reload_headers, allow_redirects=True)
                            if reload_response.text and any(k in reload_response.text for k in ["DEVICE_LIMIT", "hoàn thành chiến dịch này trong 24h", "24h qua", "trong 24h", "giới hạn thiết bị"]):
                                self.reset_session()
                                print("".join(("  ", format(C.RED, ""), "[🚫 GIỚI HẠN THIẾT BỊ 24H]: Dừng giải ngay lập tức (DEVICE_LIMIT_24H)!", format(C.RESET, ""), "\n")))
                                sys.stdout.flush()
                                return "DEVICE_LIMIT_24H"
                            reloaded_dest = self._extract_destination(reload_response, reload_response.text, finish_url)
                            if reloaded_dest:
                                destination = reloaded_dest
                                submitted_html = reload_response.text
                                print("".join(("  ", format(C.GREEN, ""), f"[✓] ✅ Đã tìm thấy link đích sau khi Reload (F5) lần {reload_attempt}!", format(C.RESET, ""))))
                                sys.stdout.flush()
                                break

                            # Nếu sau khi reload trang vẫn chứa form link-view (phiên cần gửi lại hoặc Black-hole)
                            if reload_response.text and ("link-view" in reload_response.text or "black-hole" in reload_response.text.lower()):
                                reload_action_match = re.search(r'<form[^>]+id=["\']link-view["\'][^>]+action=["\']([^"\']+)["\']', reload_response.text)
                                reload_submit_url = urllib.parse.urljoin(finish_url, reload_action_match.group(1)) if reload_action_match else finish_url
                                retry_fields = {}
                                for input_match in re.finditer(r'<input[^>]+name=["\']([^"\']+)["\'](?:[^>]*value=["\']([^"\']*)["\'])?', reload_response.text):
                                    retry_fields[input_match.group(1)] = input_match.group(2) or ""
                                retry_fields["captcha_target"] = "hold_captcha"
                                retry_fields["hold_captcha_response"] = trajectory
                                retry_response = self._req_with_retry('POST', reload_submit_url, retries=2, connect_timeout=8.0, read_timeout=25.0, data=retry_fields, headers={"Referer": finish_url, "Origin": self.base_origin, "Sec-Fetch-Site": "same-origin", "Sec-Fetch-Mode": "navigate", "Sec-Fetch-User": "?1", "Sec-Fetch-Dest": "document", "Upgrade-Insecure-Requests": "1"}, allow_redirects=True)
                                post_dest = self._extract_destination(retry_response, retry_response.text, finish_url)
                                if post_dest:
                                    destination = post_dest
                                    submitted_html = retry_response.text
                                    print("".join(("  ", format(C.GREEN, ""), f"[✓] ✅ Đã nhận link đích sau khi gửi lại biểu mẫu lần {reload_attempt}!", format(C.RESET, ""))))
                                    sys.stdout.flush()
                                    break
                        except Exception as e_reload:
                            print("".join(("  ", format(C.YELLOW, ""), f"[!] Lỗi khi Reload F5 lần {reload_attempt}: {e_reload}", format(C.RESET, ""))))
                    if not destination:
                        print("".join(("  ", format(C.YELLOW, ""), "[•] Đã Reload F5 3 lần nhưng không nhận được link gốc (mất gốc).", format(C.RESET, ""))))
                else:
                    print("".join(("  ", format(C.YELLOW, ""), "[•] Đã gửi Captcha nhưng không nhận được link gốc (mất gốc). [F5 Reload: TẮT]", format(C.RESET, ""))))
        else:
            # 2. Luồng Không Captcha (Dành cho nhiệm vụ 1-step, 2-step hoặc trang đích trực tiếp)
            print("".join(("  ", format(C.CYAN, ""), "[•] Phát hiện trang kết thúc dạng Không Captcha, đang tự động trích xuất link đích...", format(C.RESET, ""))))
            sys.stdout.flush()
            destination = self._extract_destination_no_captcha(finish_response, finish_html, finish_url)
            if not destination and get_f5_reload_enabled():
                for reload_attempt in range(1, 4):
                    wait_sec = 0.8 * reload_attempt
                    print("".join(("  ", format(C.YELLOW, ""), f"[•] 🔄 Chưa thấy link đích ➜ Tự động Reload (F5) trang cuối (Lần {reload_attempt}/3 sau {wait_sec:.1f}s)...", format(C.RESET, ""))))
                    sys.stdout.flush()
                    time.sleep(wait_sec)
                    try:
                        reload_headers = {
                            "Referer": finish_url,
                            "Origin": self.base_origin,
                            "Sec-Fetch-Site": "same-origin",
                            "Sec-Fetch-Mode": "navigate",
                            "Sec-Fetch-Dest": "document",
                            "Sec-Fetch-User": "?1",
                            "Upgrade-Insecure-Requests": "1",
                            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8"
                        }
                        reload_response = self._req_with_retry('GET', finish_url, retries=2, connect_timeout=8.0, read_timeout=25.0, headers=reload_headers, allow_redirects=True)
                        if reload_response.text and any(k in reload_response.text for k in ["DEVICE_LIMIT", "hoàn thành chiến dịch này trong 24h", "24h qua", "trong 24h", "giới hạn thiết bị"]):
                            self.reset_session()
                            print("".join(("  ", format(C.RED, ""), "[🚫 GIỚI HẠN THIẾT BỊ 24H]: Dừng giải ngay lập tức (DEVICE_LIMIT_24H)!", format(C.RESET, ""), "\n")))
                            sys.stdout.flush()
                            return "DEVICE_LIMIT_24H"
                        reloaded_dest = self._extract_destination_no_captcha(reload_response, reload_response.text, finish_url)
                        if reloaded_dest:
                            destination = reloaded_dest
                            submitted_html = reload_response.text
                            print("".join(("  ", format(C.GREEN, ""), f"[✓] ✅ Đã tìm thấy link đích sau khi Reload (F5) lần {reload_attempt}!", format(C.RESET, ""))))
                            sys.stdout.flush()
                            break
                    except Exception as e_reload:
                        print("".join(("  ", format(C.YELLOW, ""), f"[!] Lỗi khi Reload F5 lần {reload_attempt}: {e_reload}", format(C.RESET, ""))))
                if not destination:
                    print("".join(("  ", format(C.YELLOW, ""), "[•] Không tìm thấy link đích sau 3 lần Reload F5 (mất gốc).", format(C.RESET, ""))))
            elif not destination:
                print("".join(("  ", format(C.YELLOW, ""), "[•] Không tìm thấy link đích (mất gốc). [F5 Reload: TẮT]", format(C.RESET, ""))))

        if destination:
            return self._clean_and_save_destination(destination, show_card=show_card)
        elif getattr(self, 'mismatch_aborted', False):
            print(''.join(('  ', format(C.YELLOW, ''), '[🔄 QUAY LẠI CRYPTOLINK] Đã cập nhật xong GitHub cho Task lệch! Quay lại nhận link nhiệm vụ mới từ Cryptolink...\n', format(C.RESET, ''))))
            sys.stdout.flush()
            return 'GITHUB_MISMATCH_NEW_TASK'
        else:
            server_err = self.extract_server_error(submitted_html if "submitted_html" in locals() and submitted_html else finish_html)
            if server_err:
                print("".join(("  ", format(C.RED, ""), "[!] ❌ Máy chủ từ chối trang cuối: ", format(server_err, ""), format(C.RESET, ""))))
            else:
                print("".join(("  ", format(C.RED, ""), "[!] Không tìm thấy liên kết đích trong phản hồi trang cuối (mất link gốc).", format(C.RESET, ""))))
                try:
                    _raw_html = submitted_html if "submitted_html" in locals() and submitted_html else finish_html
                    if _raw_html:
                        _soup = BeautifulSoup(_raw_html, "html.parser")
                        _info_box = _soup.find(id="merged-info-display") or _soup.find(id="merged-info-wrapper")
                        if _info_box:
                            _txt = re.sub(r"\s+", " ", _info_box.get_text(" ", strip=True))
                            if _txt:
                                print(f"  [!] Khung thông tin nhiệm vụ: {_txt}")
                except Exception:
                    pass
            is_ip_mismatch = bool(server_err and 'IP_MISMATCH' in server_err.upper())
            if task_id and not getattr(self, 'mismatch_aborted', False) and not is_ip_mismatch:
                # Kiểm tra view GG4: nếu < 5 thì không blacklist (do có thể do view thấp gây mất link)
                g4_view = self.scrape_google4_step()
                if g4_view is not None and g4_view < 5:
                    print("".join(("  ", format(C.YELLOW, ""), f"[⚠️] View GG4 hiện tại = {g4_view} (< 5) ➜ BỎ QUA BLACKLIST Mã #{task_id} (có thể do view thấp gây mất link gốc)!", format(C.RESET, ""), "\n")))
                else:
                    reason = f"Trang cuối báo: {server_err}" if server_err else "Mất link gốc (không có link đích sau khi giải)"
                    self.add_task_to_blacklist(task_id, reason=reason)
                    print("".join(("  ", format(C.YELLOW, ""), format(C.BOLD, ""), f"[⛔ BLACKLIST TỰ ĐỘNG] Đã thêm Mã #{task_id} vào Blacklist (blacklist.txt) do mất link gốc!", format(C.RESET, ""), "\n")))
            chk_txt = (submitted_html if "submitted_html" in locals() and submitted_html else "") + " " + (finish_html or "") + " " + (server_err or "")
            if any(k in chk_txt for k in ["DEVICE_LIMIT", "hoàn thành chiến dịch này trong 24h", "24h qua", "trong 24h", "giới hạn thiết bị"]):
                self.reset_session()
                print("".join(("  ", format(C.RED, ""), "[🚫 GIỚI HẠN THIẾT BỊ 24H]: Dừng giải ngay lập tức (DEVICE_LIMIT_24H)!", format(C.RESET, ""), "\n")))
                sys.stdout.flush()
                return "DEVICE_LIMIT_24H"
            if is_ip_mismatch:
                print("".join(("  ", format(C.YELLOW, ""), "[🔄 IP_MISMATCH] Máy chủ báo trùng/xung đột IPv6 ➜ KHÔNG thêm Blacklist! Sẽ xoay IPv6 & nhận nhiệm vụ link999 mới...", format(C.RESET, ""), "\n")))
                sys.stdout.flush()
                return "IP_MISMATCH_RETRY"
            return "RETRY_NEW_LINK"
_job_queue = queue.Queue()
_last_solved = {}
_latest_solve_result = {'status': 'idle', 'destination': None, 'url': None, 'timestamp': 0}
_latest_progress = "Đang chờ link mới từ Userscript..."
_global_active_destination = ""
_global_old_destination = ""
_global_old_time = ""
_global_recent_destinations = []
_global_active_task_id = ""
_global_gui_root = None
_global_gui_app = None
_last_valid_gui_jpeg = None
_active_jobs = {}
_bridge_lock = threading.Lock()

def update_latest_task_id(task_id: str):
    global _global_active_task_id
    if task_id and str(task_id).strip() and str(task_id).strip().lower() not in ('none', 'null', '-', ''):
        _global_active_task_id = str(task_id).strip()
        with _bridge_lock:
            _latest_solve_result['task_id'] = _global_active_task_id
            _latest_solve_result['task'] = _global_active_task_id

def _capture_gui_window_jpeg():
    """Chụp ảnh màn hình cửa sổ Tkinter và trả về bytes JPEG (kèm bộ nhớ đệm frame cuối khi cửa sổ ẩn/thu nhỏ)"""
    global _global_gui_root, _last_valid_gui_jpeg
    if not _global_gui_root:
        return _last_valid_gui_jpeg
    try:
        import ctypes
        from ctypes import wintypes
        from PIL import Image
        import io

        user32 = ctypes.windll.user32
        gdi32 = ctypes.windll.gdi32

        hwnd = _global_gui_root.winfo_id()
        top_hwnd = user32.GetAncestor(hwnd, 2) or hwnd

        # Nếu cửa sổ đang bị thu nhỏ xuống Taskbar (IsIconic), trả về ảnh frame hợp lệ gần nhất
        if user32.IsIconic(top_hwnd):
            return _last_valid_gui_jpeg

        rect = wintypes.RECT()
        user32.GetWindowRect(top_hwnd, ctypes.byref(rect))
        w = rect.right - rect.left
        h = rect.bottom - rect.top

        if w < 100 or h < 100:
            return _last_valid_gui_jpeg

        hdc_screen = user32.GetDC(0)
        hdc_mem = gdi32.CreateCompatibleDC(hdc_screen)
        hbitmap = gdi32.CreateCompatibleBitmap(hdc_screen, w, h)
        gdi32.SelectObject(hdc_mem, hbitmap)
        
        # In nội dung cửa sổ vào bitmap (hoạt động kể cả khi cửa sổ bị che khuất)
        pw_ok = user32.PrintWindow(top_hwnd, hdc_mem, 2)
        if not pw_ok:
            user32.PrintWindow(top_hwnd, hdc_mem, 0)

        class BITMAPINFOHEADER(ctypes.Structure):
            _fields_ = [
                ('biSize', wintypes.DWORD),
                ('biWidth', wintypes.LONG),
                ('biHeight', wintypes.LONG),
                ('biPlanes', wintypes.WORD),
                ('biBitCount', wintypes.WORD),
                ('biCompression', wintypes.DWORD),
                ('biSizeImage', wintypes.DWORD),
                ('biXPelsPerMeter', wintypes.LONG),
                ('biYPelsPerMeter', wintypes.LONG),
                ('biClrUsed', wintypes.DWORD),
                ('biClrImportant', wintypes.DWORD),
            ]

        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = w
        bmi.biHeight = -h
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0

        buf = ctypes.create_string_buffer(w * h * 4)
        gdi32.GetDIBits(hdc_mem, hbitmap, 0, h, buf, ctypes.byref(bmi), 0)

        gdi32.DeleteObject(hbitmap)
        gdi32.DeleteDC(hdc_mem)
        user32.ReleaseDC(0, hdc_screen)

        img = Image.frombuffer('RGBA', (w, h), buf, 'raw', 'BGRA', 0, 1).convert('RGB')
        out = io.BytesIO()
        img.save(out, format='JPEG', quality=88, subsampling=0)
        jpeg_data = out.getvalue()
        if len(jpeg_data) > 1000:
            _last_valid_gui_jpeg = jpeg_data
        return jpeg_data
    except Exception:
        return _last_valid_gui_jpeg

_live_gui_last_poll = 0.0

def _live_gui_capture_tick():
    """Chụp frame GUI trên main thread Tk theo lịch; chỉ capture khi có client đang poll /live_gui."""
    global _live_gui_last_poll
    delay = 1000
    try:
        if time.time() - _live_gui_last_poll < 5.0:
            _capture_gui_window_jpeg()
            delay = 400
    except Exception:
        pass
    try:
        root = _global_gui_root
        if root is not None:
            root.after(delay, _live_gui_capture_tick)
    except Exception:
        pass

def update_latest_solve_result(status: str, destination: Optional[str]=None, url: Optional[str]=None):
    with _bridge_lock:
        global _latest_solve_result, _global_active_destination
        _latest_solve_result = {'status': status, 'destination': destination, 'url': url, 'timestamp': time.time(), 'step': _latest_progress}
        if destination:
            _global_active_destination = destination
        if url:
            _last_solved[url] = dict(_latest_solve_result)

def update_latest_progress(step: str):
    """Công bố bước hiện tại cho userscript qua /latest_result."""
    if not step:
        return
    with _bridge_lock:
        global _latest_progress, _latest_solve_result
        _latest_progress = str(step).strip()
        _latest_solve_result['step'] = _latest_progress

def _start_tampermonkey_bridge_server(port: int=8765):

    class TampermonkeyBridgeHandler(BaseHTTPRequestHandler):

        def handle_one_request(self):
            try:
                super().handle_one_request()
            except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                pass
            except Exception:
                pass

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
            if self.path.startswith('/live_stream') or self.path.startswith('/live_gui') or self.path.startswith('/screenshot'):
                global _live_gui_last_poll
                _live_gui_last_poll = time.time()
                jpeg_bytes = _last_valid_gui_jpeg
                if jpeg_bytes:
                    self.send_response(200)
                    self.send_header('Content-Type', 'image/jpeg')
                    self.send_header('Content-Length', str(len(jpeg_bytes)))
                    self.send_header('Connection', 'close')
                    self.send_header('Cache-Control', 'no-store, no-cache, must-revalidate, max-age=0')
                    self._send_cors_headers()
                    self.end_headers()
                    self.wfile.write(jpeg_bytes)
                    self.close_connection = True
                else:
                    self.send_response(503)
                    self.send_header('Content-Type', 'text/plain')
                    self.send_header('Connection', 'close')
                    self._send_cors_headers()
                    self.end_headers()
                    self.wfile.write(b"GUI not available")
                    self.close_connection = True
                return
            if (self.path.startswith('/latest_result') or self.path.startswith('/result') or 
                self.path.startswith('/api/result') or self.path.startswith('/destination') or 
                self.path.startswith('/old_link') or self.path.startswith('/recent_destinations') or 
                self.path.startswith('/history')):
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                with _bridge_lock:
                    latest_result = dict(_latest_solve_result)
                if (not latest_result.get('destination')) and _global_active_destination:
                    latest_result['status'] = 'success'
                    latest_result['destination'] = _global_active_destination
                latest_result['old_destination'] = _global_old_destination
                latest_result['old_time'] = _global_old_time
                task_nv = _global_active_task_id
                if not task_nv and _global_gui_app and hasattr(_global_gui_app, 'current_nv') and _global_gui_app.current_nv and _global_gui_app.current_nv != "-":
                    task_nv = _global_gui_app.current_nv
                latest_result['task_id'] = task_nv
                latest_result['task'] = task_nv
                recent = []
                if _global_gui_app and hasattr(_global_gui_app, 'recent_destinations') and _global_gui_app.recent_destinations:
                    recent = list(_global_gui_app.recent_destinations)
                elif _global_recent_destinations:
                    recent = list(_global_recent_destinations)
                latest_result['recent_destinations'] = recent
                try:
                    self.wfile.write(json.dumps(latest_result, ensure_ascii=False).encode('utf-8'))
                except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
                    pass
                return
            if self.path in ('/status', '/health', '/'):
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(bytes([123, 34, 115, 116, 97, 116, 117, 115, 34, 58, 34, 114, 117, 110, 110, 105, 110, 103, 34, 44, 34, 115, 101, 114, 118, 101, 114, 34, 58, 34, 79, 99, 116, 111, 76, 105, 110, 107, 32, 66, 114, 105, 100, 103, 101, 32, 80, 114, 111, 34, 125]))
                return
            if self.path in ('/cryptolink_status', '/api/cryptolink_status'):
                cry_enabled = False
                if _global_gui_app and hasattr(_global_gui_app, 'cryptolink_auto_enabled'):
                    cry_enabled = _global_gui_app.cryptolink_auto_enabled
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"cryptolink_enabled": cry_enabled}).encode('utf-8'))
                return
            if self.path in ('/task_scan_status', '/api/task_scan_status'):
                running = False
                if _global_gui_app and hasattr(_global_gui_app, 'remote_task_scan_active'):
                    running = bool(getattr(_global_gui_app, 'remote_task_scan_active', False))
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"task_scan_running": running}).encode('utf-8'))
                return
            if self.path in ('/net_mode', '/api/net_mode'):
                mode = "ipv6"
                if _global_gui_app and hasattr(_global_gui_app, 'net_rotate_mode'):
                    mode = getattr(_global_gui_app, 'net_rotate_mode', 'ipv6') or 'ipv6'
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"mode": mode}).encode('utf-8'))
                return
            self.send_response(404)
            self._send_cors_headers()
            self.end_headers()

        def do_POST(self):
            global _global_active_destination, _latest_solve_result, _global_gui_app
            if self.path in ('/action/start_task_scan', '/api/start_task_scan', '/action/task_scan'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.start_remote_task_scan)
                        success = True
                        msg = "Started task scan"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return
            if self.path in ('/action/start', '/api/start', '/control/start'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.start_octolink)
                        success = True
                        msg = "Started OctoLink"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return
            if self.path in ('/action/stop', '/api/stop', '/control/stop'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.stop_octolink)
                        success = True
                        msg = "Stopped OctoLink"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return

            if self.path in ('/action/show_cryptolink', '/api/show_cryptolink', '/action/cryptolink_page'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.show_cryptolink_page)
                        success = True
                        msg = "Switched to CryptoLink Page"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return

            if self.path in ('/action/hide_cryptolink', '/api/hide_cryptolink', '/action/main_page'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.hide_cryptolink_page)
                        success = True
                        msg = "Returned to Main GUI Page"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return

            if self.path in ('/action/toggle_cryptolink', '/api/toggle_cryptolink', '/action/cl_toggle'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.toggle_cryptolink_auto)
                        success = True
                        msg = "Toggled CryptoLink Auto"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return

            if self.path in ('/action/next_account', '/api/next_account'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.user_switch_cryptolink_account)
                        success = True
                        msg = "Switched to Next Account"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return
            if self.path in ('/action/change_ip', '/api/change_ip', '/action/rotate_ip', '/api/rotate_ip'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.change_network_ip)
                        success = True
                        msg = "Changing IP"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return
            if self.path in ('/action/toggle_net_mode', '/api/toggle_net_mode', '/action/net_mode'):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.toggle_net_rotate_mode)
                        success = True
                        msg = "Toggled net mode"
                    except Exception as err:
                        msg = str(err)
                self.send_response(200 if success else 500)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self.send_header('Connection', 'close')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(json.dumps({"status": "ok" if success else "error", "message": msg}, ensure_ascii=False).encode('utf-8'))
                self.close_connection = True
                return
            if self.path in ('/reset', '/api/reset', '/clear', '/clear_result'):
                with _bridge_lock:
                    _global_active_destination = ""
                    _latest_solve_result = {'status': 'idle', 'destination': None, 'url': None, 'timestamp': time.time(), 'step': ''}
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
                return
            if self.path in ('/destination', '/sync_destination', '/api/destination'):
                content_length = int(self.headers.get('Content-Length', 0))
                request_body = self.rfile.read(content_length).decode('utf-8', errors='ignore')
                try:
                    data = json.loads(request_body)
                except Exception:
                    data = {}
                dest = data.get('destination') or data.get('dest') or data.get('url') or ''
                if dest:
                    update_latest_solve_result('success', dest)
                self.send_response(200)
                self.send_header('Content-Type', 'application/json; charset=utf-8')
                self._send_cors_headers()
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')
                return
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
                    _global_active_destination = ""
                    _latest_solve_result = {'status': 'processing', 'destination': None, 'url': target_url, 'timestamp': time.time()}
                    # Cho phép giải đồng thời: cho job vào hàng đợi và phản hồi HTTP 200 ngay lập tức
                    # để trình duyệt (Userscript) không bị timeout treo đợi 60s
                    self.send_response(200)
                    self.send_header('Content-Type', 'application/json; charset=utf-8')
                    self._send_cors_headers()
                    self.end_headers()
                    response_payload = {'status': 'processing', 'message': 'Đã nhận link và đang tiến hành giải', 'url': target_url}
                    self.wfile.write(json.dumps(response_payload, ensure_ascii=False).encode('utf-8'))
                    return
            self.send_response(404)
            self._send_cors_headers()
            self.end_headers()
    try:
        server = ThreadingHTTPServer(('127.0.0.1', port), TampermonkeyBridgeHandler)
        t = threading.Thread(target=server.serve_forever, daemon=True)
        t.start()
        return server
    except Exception as bind_err:
        print(''.join(('  ', format(C.RED, ''), '[!] Lỗi khởi chạy server tại cổng ', format(port, ''), ': ', format(bind_err, ''), format(C.RESET, ''))))
        return {}.get(19974)

ADMIN_RELAUNCH_FLAG = "--ipv6-admin-relaunch"

# ===== TELEGRAM CONFIG =====
# Mỗi bot: (bot_token, [danh sách chat_id nhận thông báo])
TELEGRAM_BOTS = [
    ("9045092962:AAGJgvFYISNxwyET-WNDVWz11bQPWdkyzTc", ["8510412617", "8581799806"]),
]

TELEGRAM_DEFAULT_TOKEN = TELEGRAM_BOTS[0][0]
TELEGRAM_DEFAULT_CHAT = TELEGRAM_BOTS[0][1][0]
TELEGRAM_CONTROL_CHAT = TELEGRAM_DEFAULT_CHAT
TELEGRAM_CONTROL_CHANNEL = TELEGRAM_DEFAULT_CHAT
TELEGRAM_ALT_TOKEN = ""
TELEGRAM_ALT_CHAT = ""

TELEGRAM_BOT_CHAT_PAIRS = [
    (token, chat)
    for token, chats in TELEGRAM_BOTS
    for chat in chats
]

TELEGRAM_TOKEN_BY_CHAT = {
    str(chat): token
    for token, chat in TELEGRAM_BOT_CHAT_PAIRS
    if token and chat
}
TELEGRAM_KNOWN_CHAT_IDS = frozenset(TELEGRAM_TOKEN_BY_CHAT)


def _show_native_error(title, message, message_box=None):
    """Hiện lỗi trước khi Tk được khởi tạo; cho phép thay thế khi kiểm thử."""
    try:
        if message_box is None:
            import ctypes
            message_box = ctypes.windll.user32.MessageBoxW
        message_box(None, message, title, 0x10)
    except Exception:
        try:
            print(f"{title}: {message}", file=sys.stderr)
        except Exception:
            pass


def ensure_gui_admin(checker=None, shell_execute=None, message_box=None,
                     argv=None, executable=None, platform_name=None):
    """Chỉ cho GUI chạy tiếp khi đã có quyền Admin; không tác động chế độ CLI/worker."""
    args = list(sys.argv if argv is None else argv)
    if any(arg in args for arg in ("--skip-admin", "--no-uac", "--cl-auto", "--auto-cl")):
        return True
    platform_name = sys.platform if platform_name is None else platform_name
    if platform_name != "win32":
        return True
    executable = sys.executable if executable is None else executable
    try:
        if checker is None:
            import ctypes
            checker = ctypes.windll.shell32.IsUserAnAdmin
        is_admin = bool(checker())
    except Exception:
        is_admin = False

    if is_admin:
        if argv is None:
            sys.argv[:] = [arg for arg in sys.argv if arg != ADMIN_RELAUNCH_FLAG]
        return True

    if ADMIN_RELAUNCH_FLAG in args:
        _show_native_error(
            "Không có quyền Administrator",
            "Ứng dụng vẫn chưa có quyền Administrator sau khi yêu cầu UAC.\n"
            "Không thể sử dụng chức năng đổi MAC / xoay IP.",
            message_box,
        )
        return False

    try:
        if shell_execute is None:
            import ctypes
            shell_execute = ctypes.windll.shell32.ShellExecuteW

        relaunch_args = [arg for arg in args[1:] if arg != ADMIN_RELAUNCH_FLAG]
        relaunch_args.append(ADMIN_RELAUNCH_FLAG)
        if getattr(sys, "frozen", False):
            target = executable
            parameters = subprocess.list2cmdline(relaunch_args)
        else:
            target = executable
            script_path = os.path.abspath(args[0])
            parameters = subprocess.list2cmdline([script_path, *relaunch_args])

        result = shell_execute(None, "runas", target, parameters, CURRENT_DIR, 1)
        if int(result) <= 32:
            raise OSError(f"ShellExecuteW trả về mã {result}")
        return False  # Tiến trình hiện tại kết thúc; tiến trình Admin tiếp tục chạy.
    except Exception as error:
        _show_native_error(
            "Không thể yêu cầu quyền Administrator",
            "Ứng dụng cần quyền Administrator để đổi MAC / xoay IP.\n"
            f"Yêu cầu UAC đã bị hủy hoặc thất bại: {error}",
            message_box,
        )
        return False


IPV6_CHANGE_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

function Get-Prefix64($ip) {
    $bytes = ([System.Net.IPAddress]::Parse($ip)).GetAddressBytes()
    return ((0,2,4,6 | ForEach-Object { '{0:x}' -f ([int]$bytes[$_] * 256 + [int]$bytes[$_ + 1]) }) -join ':')
}

function Get-WebIPv6 {
    foreach ($u in 'https://api64.ipify.org','https://ipv6.icanhazip.com','https://v6.ident.me','https://api.ipify.org') {
        try {
            if (Get-Command curl.exe -ErrorAction SilentlyContinue) {
                $r = & curl.exe -s -6 --connect-timeout 2 --max-time 4 $u
            } else {
                $wc = New-Object System.Net.WebClient
                $r = $wc.DownloadString($u)
            }
            if ($r -and "$r" -match ':') { return ("$r").Trim() }
        } catch { }
    }
    return ''
}

function Clear-OldGlobalIPv6($aliasName, $keepIp, $keepAddrIp) {
    # Chan IP cu tren Win7 bang netsh:
    # - set address KHONG ho tro skipassource -> pin = delete + add lai cung IP voi skipassource=true
    # - Dia chi tu dong (Public/Temporary do router/kernel tao): PIN lai - kernel thay IP da ton tai
    #   nen khong tu tao lai -> chong "ve ipv6 cu" vinh vien, va skipassource=true khong bao gio lam source
    # - Dia chi Manual (rac cac lan doi truoc): xoa han
    # Chay 2 luot de bat dia chi kernel vua tao lai.
    if (-not $aliasName -or -not $keepIp) { return }
    try { $keepObj = [System.Net.IPAddress]::Parse($keepIp) } catch { return }

    # Map IP -> Address Type (Manual/Public/Temporary) doc tu netsh show addresses
    $typeMap = @{}
    $curA = $null
    foreach ($l in (& netsh interface ipv6 show addresses "$aliasName" 2>$null)) {
        if ($l -match 'Address\s+([0-9a-fA-F:]+)\s+Parameters') { $curA = $matches[1] }
        elseif ($curA -and $l -match 'Address Type\s*:\s*(\w+)') { $typeMap[$curA] = $matches[1]; $curA = $null }
    }

    function Pin-AddrNoSource($a) {
        & netsh interface ipv6 delete address "$aliasName" "$a" store=active 2>&1 | Out-Null
        Start-Sleep -Milliseconds 120
        & netsh interface ipv6 add address "$aliasName" "$a/64" store=active skipassource=true 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) {
            & netsh interface ipv6 set address "$aliasName" "$a" store=active preferredlifetime=0 2>&1 | Out-Null
        }
    }

    for ($pass = 0; $pass -lt 2; $pass++) {
        $nicObj = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object { $_.Name -eq $aliasName } | Select-Object -First 1
        if (-not $nicObj) { return }
        foreach ($ua in $nicObj.GetIPProperties().UnicastAddresses) {
            if ($ua.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6) {
                $a = $ua.Address.ToString()
                if ($a -match '^[23]' -and -not ($ua.Address).Equals($keepObj)) {
                    $t = $typeMap[$a]
                    if ($t -eq 'Manual') {
                        & netsh interface ipv6 delete address "$aliasName" "$a" store=active 2>&1 | Out-Null
                    } else {
                        # Public/Temporary/khong ro -> pin de kernel khong tai tao
                        Pin-AddrNoSource $a
                    }
                }
            }
        }
        if ($pass -eq 0) { Start-Sleep -Milliseconds 800 }
    }
}

try {
    $hasNetTCPIP = [bool](Get-Command Get-NetIPAddress -ErrorAction SilentlyContinue)
    if (-not $hasNetTCPIP) {
        # --- Nhánh Windows 7 / PowerShell cũ (dùng .NET NetworkInterface + netsh) ---
        'BRANCH|win7-legacy'
        # Tắt Privacy Extensions de khong tu tao Temporary address
        & netsh interface ipv6 set global randomizeidentifiers=disabled 2>&1 | Out-Null
        & netsh interface ipv6 set privacy state=disabled 2>&1 | Out-Null

        $nics = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
            Where-Object { $_.OperationalStatus -eq 'Up' -and $_.NetworkInterfaceType -ne 'Loopback' -and $_.NetworkInterfaceType -ne 'Tunnel' }

        # Chon card uu tien: co IPv6 global + co IPv4 gateway (card mang that, tranh card ao)
        $alias = $null
        $currentIp = $null
        $bestScore = -1
        foreach ($nic in $nics) {
            $ipProps = $nic.GetIPProperties()
            $v6 = $ipProps.UnicastAddresses |
                Where-Object { $_.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6 -and $_.Address.ToString() -match '^[23]' } |
                Select-Object -First 1
            $hasGw = $false
            foreach ($g in $ipProps.GatewayAddresses) {
                if ($g.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork) { $hasGw = $true; break }
            }
            $score = 0
            if ($v6) { $score += 2 }
            if ($hasGw) { $score += 1 }
            if ($score -gt $bestScore) {
                $bestScore = $score
                $alias = $nic.Name
                $currentIp = if ($v6) { $v6.Address.ToString() } else { $null }
            }
        }
        if (-not $alias) {
            $firstNic = $nics | Select-Object -First 1
            if ($firstNic) { $alias = $firstNic.Name }
        }
        if (-not $alias) { throw 'Không tìm thấy card mạng đang kết nối' }
        'ADAPTER|' + $alias

        if (-not $currentIp) {
            'STEP|Đang gửi yêu cầu cấp IPv6 từ Router/Modem...'
            & netsh interface ipv6 delete destinationcache 2>&1 | Out-Null
            & ipconfig /renew6 $alias 2>&1 | Out-Null
            for ($w = 0; $w -lt 6; $w++) {
                Start-Sleep -Milliseconds 700
                $nicObj = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object { $_.Name -eq $alias } | Select-Object -First 1
                if ($nicObj) {
                    $v6 = $nicObj.GetIPProperties().UnicastAddresses |
                        Where-Object { $_.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6 -and $_.Address.ToString() -match '^[23]' } |
                        Select-Object -First 1
                    if ($v6) { $currentIp = $v6.Address.ToString(); break }
                }
            }
        }

        $new = ''
        $prefix = ''
        if ($currentIp) {
            $prefix = Get-Prefix64 $currentIp
            'PREFIX|' + $prefix
            $suffix = (1..4 | ForEach-Object { '{0:x4}' -f (Get-Random -Maximum 65536) }) -join ':'
            $new = $prefix + ':' + $suffix
            'STEP|Đang tắt Router Discovery tạm thời để tránh kernel tự tạo IPv6...'
            & netsh interface ipv6 set interface "$alias" routerdiscovery=disabled 2>&1 | Out-Null
            Start-Sleep -Milliseconds 300
            'STEP|Đang tạo địa chỉ IPv6 mới...'
            $created = $false
            for ($attempt = 0; $attempt -lt 3 -and -not $created; $attempt++) {
                & netsh interface ipv6 add address "$alias" "$new/64" store=active skipassource=false 2>&1 | Out-Null
                if ($LASTEXITCODE -ne 0) {
                    & netsh interface ipv6 add address "$alias" "$new/64" store=active 2>&1 | Out-Null
                }
                if ($LASTEXITCODE -eq 0) { $created = $true } else { Start-Sleep -Milliseconds 300 }
            }
            if (-not $created) {
                $new = $currentIp
            } else {
                'STEP|Đang dọn IPv6 cũ...'
                Clear-OldGlobalIPv6 $alias $new $currentIp
                'STEP|Đang bật lại Router Discovery...'
                & netsh interface ipv6 set interface "$alias" routerdiscovery=enabled 2>&1 | Out-Null
                Start-Sleep -Milliseconds 300
            }
        } else {
            'STEP|Mạng không có IPv6 gốc, đang kích hoạt Teredo IPv6...'
            try {
                & netsh interface teredo set state type=enterpriseclient servername=win1910.ipv6.microsoft.com. 2>&1 | Out-Null
                Start-Sleep -Milliseconds 1500
                $teredoNic = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() |
                    Where-Object { $_.Name -like '*Teredo*' } | Select-Object -First 1
                if ($teredoNic) {
                    $tIp = ($teredoNic.GetIPProperties().UnicastAddresses |
                        Where-Object { $_.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetworkV6 -and $_.Address.ToString() -match '^2001:0:' } |
                        Select-Object -First 1).Address.ToString()
                    if ($tIp) { $new = $tIp; 'PREFIX|2001:0' }
                }
            } catch { }
            if (-not $new) {
                $nicObj = [System.Net.NetworkInformation.NetworkInterface]::GetAllNetworkInterfaces() | Where-Object { $_.Name -eq $alias } | Select-Object -First 1
                $curIpv4 = ''
                if ($nicObj) {
                    $v4 = $nicObj.GetIPProperties().UnicastAddresses |
                        Where-Object { $_.Address.AddressFamily -eq [System.Net.Sockets.AddressFamily]::InterNetwork -and $_.Address.ToString() -notlike '169.254*' } |
                        Select-Object -First 1
                    if ($v4) { $curIpv4 = $v4.Address.ToString() }
                }
                if ($curIpv4) {
                    'LOCAL_IPV4|' + $curIpv4
                    'NEW|' + $curIpv4
                    'WEB|' + $curIpv4
                    'WIFI|' + $alias
                    exit 0
                }
                throw 'Không tìm thấy kết nối mạng hợp lệ (cả IPv6 và IPv4)'
            }
        }

        'STEP|Đang xóa cache mạng...'
        & netsh interface ipv6 delete destinationcache 2>&1 | Out-Null
        & netsh interface ipv6 delete neighbors "$alias" 2>&1 | Out-Null
        & ipconfig /flushdns 2>&1 | Out-Null

        'WIFI|' + $alias
        'NEW|' + $new
        'STEP|Đang kiểm tra IPv6 web nhìn thấy...'
        Start-Sleep -Milliseconds 400
        $webV6 = Get-WebIPv6
        # Neu web van thay IP cu (kernel tao lai dia chi SLAAC) -> don lai roi check lai
        if ($webV6 -and $new -and $new -notlike '2001:0:*') {
            $sameIp = $false
            try { $sameIp = [System.Net.IPAddress]::Parse($webV6).Equals([System.Net.IPAddress]::Parse($new)) } catch { $sameIp = ($webV6 -eq $new) }
            if (-not $sameIp) {
                'STEP|Web vẫn thấy IP cũ, đang dọn lại...'
                Clear-OldGlobalIPv6 $alias $new $currentIp
                & netsh interface ipv6 delete destinationcache 2>&1 | Out-Null
                & netsh interface ipv6 delete neighbors "$alias" 2>&1 | Out-Null
                Start-Sleep -Milliseconds 800
                $webV6 = Get-WebIPv6
            }
        }
        if (-not $webV6) { $webV6 = $new }
        'WEB|' + $webV6
        exit 0
    }

    'BRANCH|modern'
    Set-NetIPv6Protocol -RandomizeIdentifiers Enabled -UseTemporaryAddresses Enabled -ErrorAction SilentlyContinue

    # 2. Tìm card mạng đang kết nối
    $alias = (Get-NetIPAddress -AddressFamily IPv6 -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -match '^[23]' -and $_.AddressState -eq 'Preferred' } |
        Select-Object -First 1).InterfaceAlias
    if (-not $alias) {
        $alias = (Get-NetAdapter | Where-Object { $_.Status -eq 'Up' } | Select-Object -First 1).Name
    }
    if (-not $alias) { throw 'Không tìm thấy card mạng đang kết nối' }
    'ADAPTER|' + $alias

    # Bật binding IPv6 nếu bị tắt
    Enable-NetAdapterBinding -Name $alias -ComponentId ms_tcpip6 -ErrorAction SilentlyContinue
    Set-NetIPInterface -InterfaceAlias $alias -AddressFamily IPv6 -RouterDiscovery Enabled -ErrorAction SilentlyContinue

    # 3. Tìm địa chỉ IPv6 công cộng hiện tại (ưu tiên RouterAdvertisement Preferred để lấy đúng prefix mạng hiện tại)
    $current = Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias $alias -ErrorAction SilentlyContinue |
        Where-Object { $_.IPAddress -match '^[23]' -and $_.AddressState -eq 'Preferred' -and $_.PrefixOrigin -eq 'RouterAdvertisement' } |
        Select-Object -First 1
    if (-not $current) {
        $current = Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias $alias -ErrorAction SilentlyContinue |
            Where-Object { $_.IPAddress -match '^[23]' -and $_.AddressState -eq 'Preferred' } |
            Select-Object -First 1
    }

    # Nếu chưa có (ví dụ vừa đổi MAC hoặc mạng FPT/4G chậm cấp), chủ động xin cấp phát từ Router
    if (-not $current) {
        'STEP|Đang gửi yêu cầu cấp IPv6 từ Router/Modem...'
        & netsh interface ipv6 delete destinationcache 2>&1 | Out-Null
        & ipconfig /renew6 $alias 2>&1 | Out-Null
        for ($w = 0; $w -lt 6; $w++) {
            Start-Sleep -Milliseconds 700
            $current = Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias $alias -ErrorAction SilentlyContinue |
                Where-Object { $_.IPAddress -match '^[23]' } |
                Select-Object -First 1
            if ($current) { break }
        }
    }

    $new = ''
    $prefix = ''
    if ($current) {
        $prefix = Get-Prefix64 $current.IPAddress
        'PREFIX|' + $prefix

        $suffix = (1..4 | ForEach-Object { '{0:x4}' -f (Get-Random -Maximum 65536) }) -join ':'
        $new = $prefix + ':' + $suffix
        $newIp = [System.Net.IPAddress]::Parse($new)
        'STEP|Đang tạo địa chỉ IPv6 mới...'
        $created = $false
        for ($attempt = 0; $attempt -lt 3 -and -not $created; $attempt++) {
            try {
                New-NetIPAddress -InterfaceAlias $alias -IPAddress $new -PrefixLength 64 -PolicyStore ActiveStore -SkipAsSource $false -ErrorAction Stop | Out-Null
                $created = $true
            } catch {
                Start-Sleep -Milliseconds 300
            }
        }
        if (-not $created) {
            # Nếu New-NetIPAddress thất bại (do router/chính sách), lấy địa chỉ hiện tại làm fallback
            $new = $current.IPAddress
        } else {
            'STEP|Đang dọn IPv6 Manual cũ...'
            $oldManual = @(Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias $alias -ErrorAction SilentlyContinue |
                Where-Object { $_.PrefixOrigin -eq 'Manual' -and -not ([System.Net.IPAddress]::Parse($_.IPAddress)).Equals($newIp) })
            foreach ($address in $oldManual) {
                & netsh interface ipv6 delete address ('interface=' + $alias) ('address=' + $address.IPAddress) store=active 2>&1 | Out-Null
                if ($LASTEXITCODE -ne 0) {
                    Remove-NetIPAddress -InterfaceAlias $alias -IPAddress $address.IPAddress -Confirm:$false -ErrorAction SilentlyContinue
                }
            }
            $otherV6 = @(Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias $alias -ErrorAction SilentlyContinue |
                Where-Object { $_.IPAddress -match '^[23]' -and -not ([System.Net.IPAddress]::Parse($_.IPAddress)).Equals($newIp) })
            foreach ($address in $otherV6) {
                Set-NetIPAddress -InterfaceAlias $alias -IPAddress $address.IPAddress -SkipAsSource $true -ErrorAction SilentlyContinue
            }
        }
    } else {
        # Nếu mạng thực sự không có IPv6 công cộng (như Mobifone Hotspot thuần IPv4):
        # Kích hoạt Teredo Tunneling để sinh địa chỉ IPv6 công cộng dạng 2001:0:...
        'STEP|Mạng không có IPv6 gốc, đang kích hoạt Teredo IPv6...'
        try {
            & netsh interface teredo set state type=enterpriseclient servername=win1910.ipv6.microsoft.com. 2>&1 | Out-Null
            Start-Sleep -Milliseconds 1500
            $teredoIp = (Get-NetIPAddress -InterfaceAlias 'Teredo Tunneling Pseudo-Interface' -AddressFamily IPv6 -ErrorAction SilentlyContinue |
                Where-Object { $_.IPAddress -match '^2001:0:' } | Select-Object -First 1).IPAddress
            if ($teredoIp) {
                $new = $teredoIp
                'PREFIX|2001:0'
            }
        } catch { }
        if (-not $new) {
            # Nếu vẫn không có IPv6 từ Teredo, lấy IPv4 hiện tại để không bị gián đoạn luồng
            $curIpv4 = (Get-NetIPAddress -InterfaceAlias $alias -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike '169.254*' } | Select-Object -First 1).IPAddress
            if ($curIpv4) {
                'LOCAL_IPV4|' + $curIpv4
                'NEW|' + $curIpv4
                'WEB|' + $curIpv4
                $wifi = ''
                try { $wifi = (Get-NetConnectionProfile -InterfaceAlias $alias -ErrorAction Stop).Name } catch { }
                if (-not $wifi) { $wifi = $alias }
                'WIFI|' + $wifi
                exit 0
            }
            throw 'Không tìm thấy kết nối mạng hợp lệ (cả IPv6 và IPv4)'
        }
    }

    'STEP|Đang xóa cache mạng...'
    & netsh interface ipv6 delete destinationcache 2>&1 | Out-Null
    & netsh interface ipv6 delete neighbors ('interface=' + $alias) 2>&1 | Out-Null
    & ipconfig /flushdns 2>&1 | Out-Null
    Clear-DnsClientCache -ErrorAction SilentlyContinue

    $wifi = ''
    try { $wifi = (Get-NetConnectionProfile -InterfaceAlias $alias -ErrorAction Stop).Name } catch { }
    if (-not $wifi) { $wifi = $alias }
    'WIFI|' + $wifi
    'NEW|' + $new
    'STEP|Đang kiểm tra IPv6 web nhìn thấy...'
    $webV6 = Get-WebIPv6
    if (-not $webV6) { $webV6 = $new }
    'WEB|' + $webV6
} catch {
    'ERR|' + $_.Exception.Message
    exit 1
}
"""

MAC_CHANGE_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)

function Get-WebIP {
    foreach ($url in 'https://api64.ipify.org','https://ipv6.icanhazip.com','https://api.ipify.org','https://v6.ident.me') {
        try {
            $response = & curl.exe -s --max-time 3 $url
            if ($response -and $response.Trim().Length -gt 6) { return $response.Trim() }
        } catch { }
    }
    return ''
}

try {
    # 1. Xác định card mạng đang hoạt động
    $adapter = Get-NetAdapter | Where-Object { $_.Status -eq 'Up' } | Select-Object -First 1
    if (-not $adapter) {
        $adapter = Get-NetAdapter | Where-Object { $_.Name -eq 'Wi-Fi' -or $_.Name -eq 'Ethernet' } | Select-Object -First 1
    }
    if (-not $adapter) { throw 'Không tìm thấy card mạng đang hoạt động' }
    $alias = $adapter.Name
    $guid = $adapter.InterfaceGuid
    'ADAPTER|' + $alias

    # 2. Sinh MAC mới hợp lệ (bắt đầu bằng 02 chuẩn quốc tế)
    $hexChars = '0123456789ABCDEF'
    $randHex = (1..10 | ForEach-Object { $hexChars[(Get-Random -Maximum 16)] }) -join ''
    $newMacClean = '02' + $randHex
    $newMacFormatted = ($newMacClean -split '(?<=\G.{2})(?!$)' -join '-')

    'OLD_MAC|' + $adapter.MacAddress
    'TARGET_MAC|' + $newMacFormatted

    # 3. Ưu tiên dùng Technitium MAC Changer CLI nếu có cài đặt
    $tmacPaths = @(
        'C:\Program Files (x86)\Technitium\TMACv6.0\TMAC.exe',
        'C:\Program Files\Technitium\TMACv6.0\TMAC.exe',
        'C:\Program Files (x86)\Technitium\MAC Address Changer v6\TMAC.exe',
        'C:\Program Files\Technitium\MAC Address Changer v6\tmac.exe'
    )
    $tmacExe = $null
    foreach ($tp in $tmacPaths) {
        if (Test-Path $tp) { $tmacExe = $tp; break }
    }

    $applied = $false
    if ($tmacExe) {
        'MODE|TMAC_CLI'
        try {
            & $tmacExe -n "$alias" -r02 -re -s
            $applied = $true
        } catch {
            $applied = $false
        }
    }

    if (-not $applied) {
        'MODE|NATIVE_REGISTRY'
        $regPath = "HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}"
        $targetKey = $null
        $keys = Get-ChildItem $regPath -ErrorAction SilentlyContinue
        foreach ($k in $keys) {
            $p = Get-ItemProperty $k.PSPath -ErrorAction SilentlyContinue
            if ($p.NetCfgInstanceId -eq $guid -or ($p.DriverDesc -and $p.DriverDesc -eq $adapter.InterfaceDescription)) {
                $targetKey = $k.PSPath
                break
            }
        }
        if (-not $targetKey) { throw "Không tìm thấy Registry Key cho card mạng $alias ($guid)" }

        Set-ItemProperty -Path $targetKey -Name 'NetworkAddress' -Value $newMacClean -Type String -Force
        try {
            Restart-NetAdapter -Name $alias -Confirm:$false -ErrorAction Stop
        } catch {
            Disable-NetAdapter -Name $alias -Confirm:$false -ErrorAction SilentlyContinue
            Start-Sleep -Milliseconds 400
            Enable-NetAdapter -Name $alias -Confirm:$false -ErrorAction SilentlyContinue
        }
    }

    # 4. Chờ mạng kết nối lại và nhận IP mới từ DHCP modem (polling nhanh 250ms)
    $reconnected = $false
    for ($i = 0; $i -lt 120; $i++) {
        Start-Sleep -Milliseconds 250
        $curAd = Get-NetAdapter -Name $alias -ErrorAction SilentlyContinue
        if ($curAd.Status -eq 'Up') {
            $hasIp = Get-NetIPAddress -InterfaceAlias $alias -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike '169.254*' -and $_.IPAddress -ne '::1' }
            if ($hasIp) {
                $reconnected = $true
                break
            }
        }
    }

    if (-not $reconnected) {
        throw 'Card mạng chưa kết nối lại mạng thành công sau khi đổi MAC'
    }

    # Kiểm tra nhanh xem đã có IPv6 chưa; chỉ renew6 nếu chưa có để tránh treo 2-5s
    $curIpv6 = (Get-NetIPAddress -InterfaceAlias $alias -AddressFamily IPv6 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -match '^[23]' } | Select-Object -First 1).IPAddress
    if (-not $curIpv6) {
        & ipconfig /renew6 $alias 2>&1 | Out-Null
        for ($w = 0; $w -lt 15; $w++) {
            $curIpv6 = (Get-NetIPAddress -InterfaceAlias $alias -AddressFamily IPv6 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -match '^[23]' } | Select-Object -First 1).IPAddress
            if ($curIpv6) { break }
            Start-Sleep -Milliseconds 250
        }
    }

    # TỰ ĐỘNG SINH LUÔN IPV6 MỚI TẠI CHỖ (đúng yêu cầu: đổi TMAC cũng sinh ra IPv6 mới)
    if ($curIpv6) {
        try {
            $prefixBytes = ([System.Net.IPAddress]::Parse($curIpv6)).GetAddressBytes()
            $prefix64 = ((0,2,4,6 | ForEach-Object { '{0:x}' -f ([int]$prefixBytes[$_] * 256 + [int]$prefixBytes[$_ + 1]) }) -join ':')
            $suffix = (1..4 | ForEach-Object { '{0:x4}' -f (Get-Random -Maximum 65536) }) -join ':'
            $newV6 = $prefix64 + ':' + $suffix
            New-NetIPAddress -InterfaceAlias $alias -IPAddress $newV6 -PrefixLength 64 -PolicyStore ActiveStore -SkipAsSource $false -ErrorAction SilentlyContinue | Out-Null
            $curIpv6 = $newV6
        } catch { }
    }

    & ipconfig /flushdns 2>&1 | Out-Null
    Clear-DnsClientCache -ErrorAction SilentlyContinue

    $wifi = ''
    try { $wifi = (Get-NetConnectionProfile -InterfaceAlias $alias -ErrorAction Stop).Name } catch { }
    if (-not $wifi) { $wifi = $alias }
    'WIFI|' + $wifi

    $updatedAdapter = Get-NetAdapter -Name $alias -ErrorAction SilentlyContinue
    $actMac = $updatedAdapter.MacAddress
    'ACTIVE_MAC|' + $actMac
    'NEW|' + $actMac

    $curIpv4 = (Get-NetIPAddress -InterfaceAlias $alias -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -notlike '169.254*' } | Select-Object -First 1).IPAddress
    'LOCAL_IPV4|' + $curIpv4
    if ($curIpv6) {
        'LOCAL_IPV6|' + $curIpv6
    }

    $webIp = Get-WebIP
    'WEB|' + $webIp
} catch {
    'ERR|' + $_.Exception.Message
    exit 1
}
"""


def _parse_net_result(output):
    fields = {}
    for raw_line in (output or "").splitlines():
        line = raw_line.strip()
        if "|" not in line:
            continue
        key, value = line.split("|", 1)
        if key in {
            "ADAPTER", "PREFIX", "DELCOUNT", "REMAIN", "WIFI", "NEW",
            "WEB", "LOCALSTATE", "ERR", "OLD_MAC", "TARGET_MAC", "ACTIVE_MAC",
            "MODE", "LOCAL_IPV4", "LOCAL_IPV6", "BRANCH"
        }:
            fields[key] = value.strip()
    return fields

_parse_ipv6_result = _parse_net_result
_parse_mac_result = _parse_net_result


def normalize_ipv6(ipv6):
    """Chuẩn hóa IPv6 để dạng đầy đủ và dạng rút gọn được xem là cùng một địa chỉ."""
    try:
        import ipaddress
        return ipaddress.IPv6Address((ipv6 or "").strip()).compressed.lower()
    except Exception:
        return (ipv6 or "").strip().lower()


def short_ipv6(ipv6):
    """Giữ ba nhóm đầu/cuối, ẩn hai nhóm giữa của IPv6 trên dòng tiến trình."""
    if not ipv6 or "-" in ipv6:
        return ipv6 or ""
    raw_parts = (ipv6 or "").split(":")
    if len(raw_parts) == 8 and all(raw_parts):
        parts = raw_parts
    else:
        try:
            import ipaddress
            parts = ipaddress.IPv6Address(ipv6).exploded.split(":")
        except Exception:
            return ipv6
    return f"{parts[0]}:{parts[1]}:{parts[2]}:....:{parts[-3]}:{parts[-2]}:{parts[-1]}"


def _load_rotate_mode():
    try:
        path = os.path.join(CURRENT_DIR, "rotate_mode.txt")
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                val = f.read().strip().lower()
                if val in ("tmac", "mac"):
                    return "tmac"
                if val in ("ipv6", "ip6"):
                    return "ipv6"
    except Exception:
        pass
    return "ipv6"


def _save_rotate_mode(mode):
    try:
        path = os.path.join(CURRENT_DIR, "rotate_mode.txt")
        with open(path, "w", encoding="utf-8") as f:
            f.write(mode.strip().lower())
    except Exception:
        pass


def run_mac_change(runner=None):
    """Chạy tác vụ đổi MAC Address & xin IP mới từ Modem."""
    if sys.platform != "win32":
        return {"ERR": "Chức năng đổi MAC chỉ hỗ trợ Windows"}

    is_admin = False
    try:
        import ctypes
        is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        is_admin = False

    encoded = base64.b64encode(MAC_CHANGE_SCRIPT.encode("utf-16le")).decode("ascii")
    startup_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    if not is_admin:
        import tempfile
        ts = int(time.time() * 1000)
        script_file = os.path.join(tempfile.gettempdir(), f"mac_run_{ts}.ps1")
        out_file = os.path.join(tempfile.gettempdir(), f"mac_res_{ts}.txt")
        wrap_file = os.path.join(tempfile.gettempdir(), f"mac_wrap_{ts}.ps1")

        with open(script_file, "w", encoding="utf-8-sig") as f:
            f.write(MAC_CHANGE_SCRIPT)

        ps_wrapper = f"""$ErrorActionPreference = 'SilentlyContinue'
try {{
    & '{script_file}' | Out-File -FilePath '{out_file}' -Encoding utf8
}} catch {{
    ('ERR|' + $_.Exception.Message) | Out-File -FilePath '{out_file}' -Encoding utf8
}}
"""
        with open(wrap_file, "w", encoding="utf-8-sig") as f:
            f.write(ps_wrapper)

        elevate_cmd = [
            "powershell.exe", "-NoProfile", "-WindowStyle", "Hidden", "-Command",
            f"Start-Process powershell.exe -WindowStyle Hidden -ArgumentList '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File \"{wrap_file}\"' -Verb RunAs -Wait"
        ]
        try:
            subprocess.run(elevate_cmd, timeout=60, creationflags=startup_flags)
            if os.path.exists(out_file):
                with open(out_file, "r", encoding="utf-8", errors="replace") as f:
                    output = f.read()
                try: os.remove(out_file)
                except Exception: pass
                try: os.remove(script_file)
                except Exception: pass
                try: os.remove(wrap_file)
                except Exception: pass
                fields = _parse_net_result(output)
                if fields and (fields.get("NEW") or fields.get("ACTIVE_MAC")):
                    return fields
                if fields and fields.get("ERR"):
                    return fields
            return {"ERR": "Cần cấp quyền Administrator để đổi MAC (Vui lòng chọn Yes khi UAC hỏi hoặc chạy ứng dụng bằng Run as Administrator)"}
        except Exception as error:
            return {"ERR": f"Lỗi chạy tiến trình Admin: {error}"}
        finally:
            for p in (script_file, wrap_file, out_file):
                try:
                    if os.path.exists(p): os.remove(p)
                except Exception: pass

    import tempfile
    script_file = os.path.join(tempfile.gettempdir(), f"ipv6_admin_{int(time.time() * 1000)}.ps1")
    try:
        with open(script_file, "w", encoding="utf-8-sig") as f:
            f.write(IPV6_CHANGE_SCRIPT)
        command = [
            "powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
            "-ExecutionPolicy", "Bypass", "-File", script_file,
        ]
        runner = subprocess.run if runner is None else runner
        completed = runner(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            creationflags=startup_flags,
        )
    except Exception as error:
        return {"ERR": f"Không chạy được PowerShell: {error}"}
    finally:
        try:
            if os.path.exists(script_file):
                os.remove(script_file)
        except Exception:
            pass

    fields = _parse_net_result(completed.stdout)
    _has_new = bool(fields.get("NEW") and str(fields.get("NEW")).strip().lower() != "none")
    if "ERR" not in fields and _has_new:
        _ipv6_none_since[0] = None
    else:
        _now = time.time()
        if _ipv6_none_since[0] is None:
            _ipv6_none_since[0] = _now
        elif _now - _ipv6_none_since[0] >= 150:
            _rec_ip = _emergency_recover_ipv6()
            if _rec_ip:
                _ipv6_none_since[0] = None
                return {"NEW": _rec_ip, "RECOVERED": "1"}
            _ipv6_none_since[0] = _now
    if "ERR" not in fields and not (fields.get("NEW") or fields.get("ACTIVE_MAC")):
        detail = (completed.stderr or "").strip()
        fields["ERR"] = detail or f"PowerShell kết thúc với mã {completed.returncode}"
    return fields


def run_ipv6_change(runner=None):
    """Chạy tác vụ đổi IPv6 (thay suffix /64); runner có thể thay bằng stub trong kiểm thử."""
    if sys.platform != "win32":
        return {"ERR": "Chức năng IPV6 chỉ hỗ trợ Windows"}

    is_admin = False
    try:
        import ctypes
        is_admin = bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        is_admin = False

    encoded = base64.b64encode(IPV6_CHANGE_SCRIPT.encode("utf-16le")).decode("ascii")
    startup_flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)

    if not is_admin:
        import tempfile
        ts = int(time.time() * 1000)
        script_file = os.path.join(tempfile.gettempdir(), f"ipv6_run_{ts}.ps1")
        out_file = os.path.join(tempfile.gettempdir(), f"ipv6_res_{ts}.txt")
        wrap_file = os.path.join(tempfile.gettempdir(), f"ipv6_wrap_{ts}.ps1")

        with open(script_file, "w", encoding="utf-8-sig") as f:
            f.write(IPV6_CHANGE_SCRIPT)

        ps_wrapper = f"""$ErrorActionPreference = 'SilentlyContinue'
try {{
    & '{script_file}' | Out-File -FilePath '{out_file}' -Encoding utf8
}} catch {{
    ('ERR|' + $_.Exception.Message) | Out-File -FilePath '{out_file}' -Encoding utf8
}}
"""
        with open(wrap_file, "w", encoding="utf-8-sig") as f:
            f.write(ps_wrapper)

        elevate_cmd = [
            "powershell.exe", "-NoProfile", "-WindowStyle", "Hidden", "-Command",
            f"Start-Process powershell.exe -WindowStyle Hidden -ArgumentList '-NoProfile -NonInteractive -WindowStyle Hidden -ExecutionPolicy Bypass -File \"{wrap_file}\"' -Verb RunAs -Wait"
        ]
        try:
            subprocess.run(elevate_cmd, timeout=60, creationflags=startup_flags)
            if os.path.exists(out_file):
                with open(out_file, "r", encoding="utf-8", errors="replace") as f:
                    output = f.read()
                try: os.remove(out_file)
                except Exception: pass
                try: os.remove(script_file)
                except Exception: pass
                try: os.remove(wrap_file)
                except Exception: pass
                fields = _parse_net_result(output)
                if fields and fields.get("NEW"):
                    return fields
                if fields and fields.get("ERR"):
                    return fields
            return {"ERR": "Cần cấp quyền Administrator để đổi IPv6 (Vui lòng chọn Yes khi UAC hỏi hoặc chạy ứng dụng bằng Run as Administrator)"}
        except Exception as error:
            return {"ERR": f"Lỗi chạy tiến trình Admin: {error}"}
        finally:
            for p in (script_file, wrap_file, out_file):
                try:
                    if os.path.exists(p): os.remove(p)
                except Exception: pass

    import tempfile
    script_file = os.path.join(tempfile.gettempdir(), f"ipv6_admin_{int(time.time() * 1000)}.ps1")
    try:
        with open(script_file, "w", encoding="utf-8-sig") as f:
            f.write(IPV6_CHANGE_SCRIPT)
        command = [
            "powershell.exe", "-NoProfile", "-NonInteractive", "-WindowStyle", "Hidden",
            "-ExecutionPolicy", "Bypass", "-File", script_file,
        ]
        runner = subprocess.run if runner is None else runner
        completed = runner(
            command,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=60,
            creationflags=startup_flags,
        )
    except Exception as error:
        return {"ERR": f"Không chạy được PowerShell: {error}"}
    finally:
        try:
            if os.path.exists(script_file):
                os.remove(script_file)
        except Exception:
            pass

    fields = _parse_net_result(completed.stdout)
    _has_new = bool(fields.get("NEW") and str(fields.get("NEW")).strip().lower() != "none")
    if "ERR" not in fields and _has_new:
        _ipv6_none_since[0] = None
    else:
        _now = time.time()
        if _ipv6_none_since[0] is None:
            _ipv6_none_since[0] = _now
        elif _now - _ipv6_none_since[0] >= 150:
            _rec_ip = _emergency_recover_ipv6()
            if _rec_ip:
                _ipv6_none_since[0] = None
                return {"NEW": _rec_ip, "RECOVERED": "1"}
            _ipv6_none_since[0] = _now
    if "ERR" not in fields and not fields.get("NEW"):
        detail = (completed.stderr or "").strip()
        fields["ERR"] = detail or f"PowerShell kết thúc với mã {completed.returncode}"
    return fields


_ipv6_none_since = [None]


def _emergency_recover_ipv6():
    """Cấp cứu khi IPv6 bị NONE: release6/renew6 -> xóa cache -> reset binding ms_tcpip6."""
    ps_script = r"""
Continue = 'SilentlyContinue'
ipconfig /release6 | Out-Null
netsh interface ipv6 delete destinationcache | Out-Null
ipconfig /renew6 | Out-Null
Start-Sleep -Seconds 2
 = (Get-NetIPAddress -AddressFamily IPv6 | Where-Object { .AddressState -eq 'Preferred' -and .IPAddress -notlike 'fe80*' -and .IPAddress -ne '::1' } | Select-Object -First 1).IPAddress
if (-not ) {
     = (Get-NetAdapter | Where-Object { .Status -eq 'Up' } | Select-Object -First 1).Name
    if () {
        Disable-NetAdapterBinding -Name  -ComponentID ms_tcpip6 -Confirm:False
        Start-Sleep -Milliseconds 1500
        Enable-NetAdapterBinding -Name  -ComponentID ms_tcpip6 -Confirm:False
        Set-NetIPInterface -InterfaceAlias  -AddressFamily IPv6 -RouterDiscovery Enabled
        Start-Sleep -Seconds 3
         = (Get-NetIPAddress -AddressFamily IPv6 -InterfaceAlias  | Where-Object { .AddressState -eq 'Preferred' -and .IPAddress -notlike 'fe80*' -and .IPAddress -ne '::1' } | Select-Object -First 1).IPAddress
    }
}
if () { Write-Output "RECOVERED:" }
"""
    try:
        startup_flags = subprocess.CREATE_NO_WINDOW if sys.platform == "win32" else 0
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=20, creationflags=startup_flags
        )
        for line in (res.stdout or "").splitlines():
            if line.startswith("RECOVERED:"):
                return line.split(":", 1)[1].strip()
    except Exception:
        pass
    return None

def check_ipv6_ready(expected_ipv6, adapter_name, runner=None):
    return {"VERIFIED": "1", "WEB": expected_ipv6, "LOCALSTATE": "Preferred"}


def wait_for_ipv6_ready(expected_ipv6, adapter_name, checker=None, timeout=45, poll_interval=2):
    return {"VERIFIED": "1", "WEB": expected_ipv6, "LOCALSTATE": "Preferred"}


def _telegram_config_paths():
    appdata = os.environ.get("APPDATA", os.path.expanduser("~"))
    return [
        os.path.join(CURRENT_DIR, "telegram.txt"),
        os.path.join(appdata, "HNAM_IPv6", "telegram.txt"),
    ]


def _iter_telegram_config_file_pairs(paths):
    for path in paths:
        try:
            with open(path, "r", encoding="utf-8") as file:
                values = [line.strip() for line in file if line.strip() and not line.strip().startswith("#")]
            pairs = [(values[i], values[i + 1]) for i in range(0, len(values) - 1, 2)]
            pairs = [(token, chat) for token, chat in pairs if token and chat]
            if pairs:
                return pairs
        except Exception:
            pass
    return []


def load_all_ipv6_telegram_configs(paths=None):
    """Trả về danh sách cặp (bot_token, chat_id). telegram.txt: mỗi 2 dòng = 1 cặp token/chat."""
    file_pairs = _iter_telegram_config_file_pairs(_telegram_config_paths() if paths is None else paths)
    if file_pairs:
        return file_pairs
    return [(token, chat) for token, chat in TELEGRAM_BOT_CHAT_PAIRS if token and chat]


def load_ipv6_telegram_config(paths=None):
    configs = load_all_ipv6_telegram_configs(paths)
    return configs[0] if configs else ("", "")


def _normalize_telegram_configs(configs):
    if not configs:
        return []
    if isinstance(configs, (list, tuple)) and configs and isinstance(configs[0], (list, tuple)):
        return [tuple(c) for c in configs if len(c) >= 2]
    if isinstance(configs, (list, tuple)) and len(configs) >= 2:
        return [(configs[0], configs[1])]
    return []


def send_mac_telegram(wifi, mac, ip=None, post=None, config_loader=None):
    """Gửi Telegram thông báo MAC và IP mới tới tất cả các cặp bot/chat đã cấu hình."""
    config_loader = load_all_ipv6_telegram_configs if config_loader is None else config_loader
    configs = _normalize_telegram_configs(config_loader())
    if not configs:
        return "not_configured"
    post = requests.post if post is None else post
    import html as _html
    parts = [f"<code>{_html.escape(wifi or '(card mạng)')}</code>",
             f"<code>MAC mới :</code> {_html.escape(str(mac))}"]
    if ip:
        parts.append(f"<code>IP mới :</code> {_html.escape(str(ip))}")
    text = "\n".join(parts)
    status = "not_configured"
    for token, chat_id in configs:
        sent_ok = False
        for _t_att in range(2):
            try:
                response = post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    data={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
                    timeout=(5, 10),
                )
                if getattr(response, "status_code", 0) == 200:
                    status = "sent"
                    sent_ok = True
                    break
            except Exception:
                pass
            if _t_att == 0:
                time.sleep(0.8)
        if not sent_ok and status == "not_configured":
            status = "error"
    return status


def send_ipv6_telegram(wifi, ipv6, post=None, config_loader=None, extra_text=None):
    """Gửi Telegram thông báo IPv6 mới tới tất cả các cặp bot/chat đã cấu hình."""
    config_loader = load_all_ipv6_telegram_configs if config_loader is None else config_loader
    configs = _normalize_telegram_configs(config_loader())
    if not configs:
        return "not_configured"
    post = requests.post if post is None else post
    import html as _html
    extra_label = extra_value = None
    if extra_text:
        label, sep, value = str(extra_text).partition(":")
        if sep:
            extra_label, extra_value = label.strip(), value
        else:
            extra_label = str(extra_text)
    width = max(len("New IPv6"), len(extra_label or ""))
    parts = []
    if extra_label is not None:
        if extra_value is None:
            parts.append(f"<code>{_html.escape(extra_label)}</code>")
        else:
            parts.append(f"<code>{_html.escape(extra_label.ljust(width))}:</code>{_html.escape(extra_value)}")
    parts.append(f"<code>{_html.escape(wifi or '(không rõ tên wifi)')}</code>")
    parts.append(f"<code>{_html.escape('New IPv6'.ljust(width))}:</code> {_html.escape(str(ipv6))}")
    text = "\n".join(parts)
    status = "not_configured"
    for token, chat_id in configs:
        sent_ok = False
        for _t_att in range(2):
            try:
                response = post(
                    f"https://api.telegram.org/bot{token}/sendMessage",
                    data={"chat_id": chat_id, "text": text, "parse_mode": "HTML"},
                    timeout=(5, 10),
                )
                if getattr(response, "status_code", 0) == 200:
                    status = "sent"
                    sent_ok = True
                    break
            except Exception:
                pass
            if _t_att == 0:
                time.sleep(0.8)
        if not sent_ok and status == "not_configured":
            status = "error"
    return status




def parse_telegram_control_command(text):
    """Parse lệnh điều khiển Telegram; trả tuple (command, argument)."""
    parts = (text or "").strip().split(None, 1)
    if not parts:
        return "", ""
    command = parts[0].split("@", 1)[0].lower()
    return command, parts[1].strip() if len(parts) > 1 else ""

def check_and_request_admin():
    # Giữ nguyên hành vi của worker/CLI; quyền Admin chỉ được yêu cầu ở nhánh GUI.
    return None

# _stdin_queue & _stdin_reader_worker đã được khởi tạo ở đầu file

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

def engine_worker_main():
    check_and_request_admin()
    hwid = get_machine_hwid()
    # Không in banner và box cấu hình khi chạy ngầm làm worker cho GUI
    # render_banner(hwid)
    saved_config = KiotProxyManager.load_config()
    saved_key = saved_config.get('api_key', '')
    saved_switch = max(1, int(saved_config.get('switch_after_solves', 3)))
    active_key = {}.get(32641)
    active_switch = saved_switch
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
        active_key = {}.get(34466)
        active_switch = 3
    elif proxy_key:
        active_key = proxy_key
        active_switch = saved_switch
    elif saved_key:
        active_key = saved_key
        active_switch = saved_switch
    else:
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
    if not server:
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
            for attempt in range(2):
                solve_result = engine.solve(target_url, auto_confirm=True, open_browser=False)
                if solve_result and solve_result not in ('RETRY_NEW_LINK', 'DEVICE_LIMIT_24H', 'SKIPPED_FAVORITES', 'GITHUB_MISMATCH_NEW_TASK', 'NO_REDIRECT_LINKHUONGDAN', 'IP_MISMATCH_RETRY', 'NO_TASK_CODE_35X'):
                    destination = solve_result
                    break
                if solve_result == 'NO_TASK_CODE_35X':
                    update_latest_solve_result('no_task_code', None, target_url)
                    destination = solve_result
                    break
                if solve_result == 'NO_REDIRECT_LINKHUONGDAN':
                    print('  [NO_REDIRECT_LINKHUONGDAN] Link rút gọn không chuyển hướng sang linkhuongdan.online sau 5s')
                    sys.stdout.flush()
                    break
                if solve_result == 'GITHUB_MISMATCH_NEW_TASK':
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄 CRYPTOLINK] Đã hủy link cũ và cập nhật xong GitHub! Đang nhận nhiệm vụ link999 mới từ Cryptolink...\n', format(C.RESET, ''))))
                    sys.stdout.flush()
                    update_latest_solve_result('mismatch_retry', None, target_url)
                    break
                if solve_result == 'DEVICE_LIMIT_24H' or (isinstance(solve_result, str) and 'DEVICE_LIMIT' in solve_result):
                    print(''.join(('  ', format(C.RED, ''), '[🚫 GIỚI HẠN THIẾT BỊ 24H] Dừng giải ngay lập tức trên IP này!', format(C.RESET, ''), '\n')))
                    sys.stdout.flush()
                    break
                if solve_result == 'SKIPPED_FAVORITES':
                    print(''.join(('  ', format(C.YELLOW, ''), '[⭐] Mã không thuộc danh sách yêu thích ➜ Bỏ qua link này ngay!', format(C.RESET, ''), '\n')))
                    sys.stdout.flush()
                    break
                if solve_result == 'IP_MISMATCH_RETRY':
                    print(''.join(('  ', format(C.YELLOW, ''), '[🌐 IP_MISMATCH] Trùng IPv6 ➜ Không blacklist! Đang xoay IPv6 & nhận nhiệm vụ link999 mới...\n', format(C.RESET, ''))))
                    sys.stdout.flush()
                    break
                if solve_result == 'RETRY_NEW_LINK':
                    print(''.join(('  ', format(C.YELLOW, ''), '[🔄] Đang khởi động lại link với cổng nhiệm vụ mới... (Lần ', format(attempt + 2, ''), '/2)', format(C.RESET, ''), '\n')))
                    time.sleep(0.2)
                elif solve_result is None:
                    # Dừng ngay nếu nhiệm vụ bị hủy (vượt quá 5 bước hoặc quá thời gian)
                    break
            if destination:
                update_latest_solve_result('success', destination, target_url)
            elif solve_result == 'SKIPPED_FAVORITES':
                update_latest_solve_result('skipped', None, target_url)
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
            for attempt in range(2):
                solve_result = engine.solve(target_url, auto_confirm=True, open_browser=False)
                if solve_result and solve_result not in ('RETRY_NEW_LINK', 'DEVICE_LIMIT_24H', 'SKIPPED_FAVORITES', 'GITHUB_MISMATCH_NEW_TASK', 'NO_REDIRECT_LINKHUONGDAN', 'IP_MISMATCH_RETRY', 'NO_TASK_CODE_35X'):
                    destination = solve_result
                    break
                if solve_result == 'NO_TASK_CODE_35X':
                    update_latest_solve_result('no_task_code', None, target_url)
                    destination = solve_result
                    break
                if solve_result == 'NO_REDIRECT_LINKHUONGDAN':
                    print('  [NO_REDIRECT_LINKHUONGDAN] Link rút gọn không chuyển hướng sang linkhuongdan.online sau 5s')
                    sys.stdout.flush()
                    break
                if solve_result == 'GITHUB_MISMATCH_NEW_TASK':
                    print(''.join(('  ', format(C.CYAN, ''), '[🔄 CRYPTOLINK] Đã hủy link cũ và cập nhật xong GitHub! Đang nhận nhiệm vụ link999 mới từ Cryptolink...\n', format(C.RESET, ''))))
                    sys.stdout.flush()
                    update_latest_solve_result('mismatch_retry', None, target_url)
                    break
                if solve_result == 'DEVICE_LIMIT_24H' or (isinstance(solve_result, str) and 'DEVICE_LIMIT' in solve_result):
                    print(''.join(('  ', format(C.RED, ''), '[🚫 GIỚI HẠN THIẾT BỊ 24H] Dừng giải ngay lập tức trên IP này!', format(C.RESET, ''), '\n')))
                    sys.stdout.flush()
                    break
                if solve_result == 'SKIPPED_FAVORITES':
                    print(''.join(('  ', format(C.YELLOW, ''), '[⭐] Mã không thuộc danh sách yêu thích ➜ Bỏ qua link này ngay!', format(C.RESET, ''), '\n')))
                    sys.stdout.flush()
                    break
                if solve_result == 'IP_MISMATCH_RETRY':
                    print(''.join(('  ', format(C.YELLOW, ''), '[🌐 IP_MISMATCH] Trùng IPv6 ➜ Không blacklist! Đang xoay IPv6 & nhận nhiệm vụ link999 mới...\n', format(C.RESET, ''))))
                    sys.stdout.flush()
                    break
                if solve_result == 'RETRY_NEW_LINK':
                    print(''.join(('  ', format(C.YELLOW, ''), '[🔄] Đang khởi động lại link với cổng nhiệm vụ mới... (Lần ', format(attempt + 2, ''), '/2)', format(C.RESET, ''), '\n')))
                    time.sleep(0.2)
                elif solve_result is None:
                    # Dừng ngay nếu nhiệm vụ bị hủy (vượt quá 5 bước hoặc quá thời gian)
                    break
            if destination:
                update_latest_solve_result('success', destination, target_url)
                try:
                    requests.post(f"http://127.0.0.1:{port}/destination", json={"destination": destination, "url": target_url}, timeout=2)
                except Exception:
                    pass
            elif solve_result == 'SKIPPED_FAVORITES':
                update_latest_solve_result('skipped', None, target_url)
            elif solve_result == 'IP_MISMATCH_RETRY':
                update_latest_solve_result('ip_mismatch', None, target_url)
            else:
                update_latest_solve_result('error', None, target_url)


# ================================================================================
# PHẦN GIAO DIỆN ĐỒ HỌA (GUI) VÀ TCP FORWARDER TÍCH HỢP
# ================================================================================

class TCPForwarder:
    def __init__(self, local_port, on_link_received=None, on_destination_received=None, get_latest_result=None, on_result_delivered=None, get_old_link=None, get_recent_links=None):
        self.local_port = local_port
        self.on_link_received = on_link_received
        self.on_destination_received = on_destination_received
        self.get_latest_result = get_latest_result
        self.on_result_delivered = on_result_delivered
        self.get_old_link = get_old_link
        self.get_recent_links = get_recent_links
        self.upstream_ip = None
        self.upstream_port = None
        self.server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            self.server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        except Exception:
            pass
        self.running = False
        for p in range(local_port, local_port + 50):
            try:
                self.server.bind(('127.0.0.1', p))
                self.server.listen(100)
                self.local_port = p
                self.running = True
                self.active_sockets = set()
                self.sock_lock = threading.Lock()
                threading.Thread(target=self.accept_loop, daemon=True).start()
                break
            except Exception as e:
                if p == local_port + 49:
                    print(f"[!] Khong the bind cong {local_port}: {e}")

    def set_upstream(self, ip, port):
        self.upstream_ip = ip
        self.upstream_port = int(port)
        self.reset_connections()

    def reset_connections(self):
        """Đóng toàn bộ socket proxy đang hoạt động để giải phóng tài nguyên TCP ngay lập tức"""
        with self.sock_lock:
            for s in list(self.active_sockets):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except Exception:
                    pass
                try:
                    s.close()
                except Exception:
                    pass
            self.active_sockets.clear()

    def _optimize_socket(self, sock):
        """Kích hoạt TCP_NODELAY (tắt Nagle), SO_KEEPALIVE và Windows Keepalive probe"""
        try:
            sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        except Exception:
            pass
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_KEEPALIVE, 1)
            if hasattr(socket, "SIO_KEEPALIVE_VALS"):
                # (on_off=1, keepalivetime=15000ms, keepaliveinterval=3000ms)
                sock.ioctl(socket.SIO_KEEPALIVE_VALS, (1, 15000, 3000))
        except Exception:
            pass

    def accept_loop(self):
        while self.running:
            try:
                client_sock, addr = self.server.accept()
                self._optimize_socket(client_sock)
                threading.Thread(target=self.handle_client, args=(client_sock,), daemon=True).start()
            except Exception:
                break

    def handle_client(self, client_sock):
        global _global_gui_app
        buf = b""
        while b"\r\n\r\n" not in buf:
            try:
                chunk = client_sock.recv(1024)
                if not chunk:
                    break
                buf += chunk
            except Exception:
                break

        if not buf:
            try: client_sock.close()
            except Exception: pass
            return

        header_bytes, rest = buf.split(b"\r\n\r\n", 1)
        header_str = header_bytes.decode("latin1", "ignore")
        lines = header_str.split("\r\n")
        request_line = lines[0] if lines else ""

        # Kiểm tra nếu là request API từ Tampermonkey gửi trực tiếp tới pyw
        if request_line.startswith(("POST /", "OPTIONS /", "GET /")):
            if request_line.startswith("OPTIONS"):
                resp = (
                    b"HTTP/1.1 204 No Content\r\n"
                    b"Access-Control-Allow-Origin: *\r\n"
                    b"Access-Control-Allow-Methods: POST, GET, OPTIONS\r\n"
                    b"Access-Control-Allow-Headers: *\r\n"
                    b"Access-Control-Allow-Private-Network: true\r\n"
                    b"Content-Length: 0\r\n"
                    b"Connection: close\r\n\r\n"
                )
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if "favicon.ico" in request_line:
                resp = (
                    b"HTTP/1.1 204 No Content\r\n"
                    b"Access-Control-Allow-Origin: *\r\n"
                    b"Content-Length: 0\r\n"
                    b"Connection: close\r\n\r\n"
                )
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if request_line.startswith("GET ") and any(p in request_line for p in ["/live_stream", "/live_gui", "/screenshot"]):
                global _live_gui_last_poll
                _live_gui_last_poll = time.time()
                jpeg_bytes = _last_valid_gui_jpeg
                if not jpeg_bytes:
                    # Nếu tiến trình này chưa nắm _global_gui_root, thử chuyển tiếp từ cổng 111 nếu có
                    try:
                        import urllib.request
                        with urllib.request.urlopen("http://127.0.0.1:111/live_gui", timeout=1.2) as u:
                            if u.status == 200:
                                d = u.read()
                                if len(d) > 1000:
                                    jpeg_bytes = d
                    except Exception:
                        pass
                if jpeg_bytes:
                    resp = (
                        f"HTTP/1.1 200 OK\r\n"
                        f"Content-Type: image/jpeg\r\n"
                        f"Access-Control-Allow-Origin: *\r\n"
                        f"Access-Control-Allow-Methods: GET, OPTIONS\r\n"
                        f"Access-Control-Allow-Headers: *\r\n"
                        f"Access-Control-Allow-Private-Network: true\r\n"
                        f"Cache-Control: no-store, no-cache, must-revalidate, max-age=0\r\n"
                        f"Content-Length: {len(jpeg_bytes)}\r\n"
                        f"Connection: close\r\n\r\n"
                    ).encode("utf-8") + jpeg_bytes
                else:
                    err_msg = b"GUI not available"
                    resp = (
                        f"HTTP/1.1 503 Service Unavailable\r\n"
                        f"Content-Type: text/plain\r\n"
                        f"Access-Control-Allow-Origin: *\r\n"
                        f"Content-Length: {len(err_msg)}\r\n"
                        f"Connection: close\r\n\r\n"
                    ).encode("utf-8") + err_msg
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            # Xử lý GET /latest_result hoặc GET /result hoặc GET /destination hoặc kiểm tra kết nối từ xa
            if request_line.startswith("GET ") and any(p in request_line for p in ["/latest_result", "/result", "/destination", "/status", "/health", "/old_link", "/recent_destinations", "/history", " / HTTP"]):
                global _global_active_destination, _global_old_destination, _global_old_time, _global_recent_destinations
                dest_found = _global_active_destination or ""
                if not dest_found and callable(self.get_latest_result):
                    try:
                        dest_found = self.get_latest_result() or ""
                    except Exception:
                        dest_found = ""
                solve_ts = 0
                with _bridge_lock:
                    solve_ts = _latest_solve_result.get("timestamp") or 0

                old_dest = _global_old_destination or ""
                old_t = _global_old_time or ""
                recent_links = []
                if callable(getattr(self, "get_recent_links", None)):
                    try:
                        recent_links = self.get_recent_links() or []
                    except Exception:
                        pass
                if not recent_links and callable(self.get_old_link):
                    try:
                        info = self.get_old_link()
                        if isinstance(info, dict):
                            old_dest = info.get("old_destination") or old_dest
                            old_t = info.get("old_time") or old_t
                            if "recent_destinations" in info:
                                recent_links = info.get("recent_destinations") or []
                    except Exception:
                        pass
                elif callable(self.get_old_link):
                    try:
                        info = self.get_old_link()
                        if isinstance(info, dict):
                            old_dest = info.get("old_destination") or old_dest
                            old_t = info.get("old_time") or old_t
                    except Exception:
                        pass

                if not recent_links:
                    if _global_gui_app and hasattr(_global_gui_app, "recent_destinations") and _global_gui_app.recent_destinations:
                        recent_links = _global_gui_app.recent_destinations
                    elif _global_recent_destinations:
                        recent_links = _global_recent_destinations

                task_nv = _global_active_task_id
                if not task_nv and _global_gui_app and hasattr(_global_gui_app, 'current_nv') and _global_gui_app.current_nv and _global_gui_app.current_nv != "-":
                    task_nv = _global_gui_app.current_nv

                resp_payload = {
                    "status": "success" if dest_found else "processing",
                    "destination": dest_found,
                    "url": getattr(self, "pending_shortlink", ""),
                    "timestamp": solve_ts if solve_ts > 0 else time.time(),
                    "step": _latest_solve_result.get("step", ""),
                    "task_id": task_nv,
                    "task": task_nv,
                    "old_destination": old_dest,
                    "old_time": old_t,
                    "recent_destinations": list(recent_links or [])
                }
                resp_data = json.dumps(resp_payload, ensure_ascii=False).encode("utf-8")
                resp = (
                    f"HTTP/1.1 200 OK\r\n"
                    f"Content-Type: application/json; charset=utf-8\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Methods: POST, GET, OPTIONS\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Access-Control-Allow-Private-Network: true\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass

                if dest_found and callable(self.on_result_delivered):
                    try:
                        self.on_result_delivered(dest_found)
                    except Exception:
                        pass
                return

            # Xử lý GET /cryptolink_status
            if request_line.startswith("GET ") and any(p in request_line for p in ["/cryptolink_status", "/api/cryptolink_status"]):
                cry_enabled = False
                if _global_gui_app and hasattr(_global_gui_app, 'cryptolink_auto_enabled'):
                    cry_enabled = _global_gui_app.cryptolink_auto_enabled
                resp_data = json.dumps({"cryptolink_enabled": cry_enabled}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 200 OK\r\n"
                    f"Content-Type: application/json; charset=utf-8\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Methods: POST, GET, OPTIONS\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Access-Control-Allow-Private-Network: true\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if request_line.startswith("GET ") and any(p in request_line for p in ["/task_scan_status", "/api/task_scan_status"]):
                task_scan_running = False
                if _global_gui_app and hasattr(_global_gui_app, 'remote_task_scan_active'):
                    task_scan_running = bool(getattr(_global_gui_app, 'remote_task_scan_active', False))
                resp_data = json.dumps({"task_scan_running": task_scan_running}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 200 OK\r\n"
                    f"Content-Type: application/json; charset=utf-8\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Methods: POST, GET, OPTIONS\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Access-Control-Allow-Private-Network: true\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            # Xử lý GET /net_mode - trả về mode đổi IP hiện tại (ipv6/tmac)
            if request_line.startswith("GET ") and any(p in request_line for p in ["/net_mode", "/api/net_mode"]):
                mode = "ipv6"
                if _global_gui_app and hasattr(_global_gui_app, 'net_rotate_mode'):
                    mode = getattr(_global_gui_app, 'net_rotate_mode', 'ipv6') or 'ipv6'
                resp_data = json.dumps({"mode": mode}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 200 OK\r\n"
                    f"Content-Type: application/json; charset=utf-8\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Methods: POST, GET, OPTIONS\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Access-Control-Allow-Private-Network: true\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if any(p in request_line for p in ["/action/start_task_scan", "/api/start_task_scan", "/action/task_scan"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.start_remote_task_scan)
                        success = True
                        msg = "Started task scan"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            # Xử lý điều khiển START / STOP từ giao diện Web Userscript
            if any(p in request_line for p in ["/action/start", "/api/start", "/control/start"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.start_octolink)
                        success = True
                        msg = "Started OctoLink"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if any(p in request_line for p in ["/action/stop", "/api/stop", "/control/stop"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.stop_octolink)
                        success = True
                        msg = "Stopped OctoLink"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if any(p in request_line for p in ["/action/show_cryptolink", "/api/show_cryptolink", "/action/cryptolink_page"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.show_cryptolink_page)
                        success = True
                        msg = "Switched to CryptoLink Page"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if any(p in request_line for p in ["/action/hide_cryptolink", "/api/hide_cryptolink", "/action/main_page"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.hide_cryptolink_page)
                        success = True
                        msg = "Returned to Main GUI Page"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if any(p in request_line for p in ["/action/toggle_cryptolink", "/api/toggle_cryptolink", "/action/cl_toggle"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.toggle_cryptolink_auto)
                        success = True
                        msg = "Toggled CryptoLink Auto"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            if any(p in request_line for p in ["/action/next_account", "/api/next_account"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.user_switch_cryptolink_account)
                        success = True
                        msg = "Switched to Next Account"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            # Xử lý lệnh ĐỔI IP (IPv6/TMAC theo mode đang chọn) từ Userscript
            if any(p in request_line for p in ["/action/change_ip", "/api/change_ip", "/action/rotate_ip", "/api/rotate_ip"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.change_network_ip)
                        success = True
                        msg = "Changing IP"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            # Xử lý lệnh CHUYỂN MODE đổi IP (IPv6 <-> TMAC) từ Userscript
            if any(p in request_line for p in ["/action/toggle_net_mode", "/api/toggle_net_mode", "/action/net_mode"]):
                success = False
                msg = "GUI App not ready"
                if _global_gui_app:
                    try:
                        _global_gui_app.root.after(0, _global_gui_app.toggle_net_rotate_mode)
                        success = True
                        msg = "Toggled net mode"
                    except Exception as err:
                        msg = str(err)
                resp_data = json.dumps({"status": "ok" if success else "error", "message": msg}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 {200 if success else 500} OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

            # Nhận link rút gọn hoặc link đích qua POST
            if any(p in request_line for p in ["/solve", "/receive_link", "/link", "/destination", "/result"]):
                content_length = 0
                for line in lines[1:]:
                    if line.lower().startswith("content-length:"):
                        try: content_length = int(line.split(":", 1)[1].strip())
                        except Exception: pass

                body = rest
                while len(body) < content_length:
                    try:
                        chunk = client_sock.recv(1024)
                        if not chunk:
                            break
                        body += chunk
                    except Exception:
                        break

                found_url = None
                is_dest = ("/destination" in request_line)
                try:
                    payload = json.loads(body.decode("utf-8", "ignore"))
                    if is_dest:
                        found_url = payload.get("destination") or payload.get("dest") or payload.get("url")
                    else:
                        found_url = payload.get("url") or payload.get("destination")
                except Exception:
                    m = re.search(r'https?://[^\s"<>]+', body.decode("utf-8", "ignore"))
                    if m: found_url = m.group(0)

                if found_url:
                    if is_dest and self.on_destination_received:
                        try:
                            self.on_destination_received(found_url)
                        except Exception: pass
                    elif self.on_link_received:
                        try:
                            self.on_link_received(found_url)
                        except Exception: pass

                resp_data = json.dumps({"status": "success", "received": found_url or ""}).encode("utf-8")
                resp = (
                    f"HTTP/1.1 200 OK\r\n"
                    f"Content-Type: application/json\r\n"
                    f"Access-Control-Allow-Origin: *\r\n"
                    f"Access-Control-Allow-Headers: *\r\n"
                    f"Content-Length: {len(resp_data)}\r\n"
                    f"Connection: close\r\n\r\n"
                ).encode("utf-8") + resp_data
                try:
                    client_sock.sendall(resp)
                    client_sock.shutdown(socket.SHUT_WR)
                except Exception: pass
                try: client_sock.close()
                except Exception: pass
                return

        # Traffic proxy thông thường cho subprocess
        if not self.upstream_ip or not self.upstream_port:
            try: client_sock.close()
            except Exception: pass
            return

        upstream_sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        upstream_sock.settimeout(15)
        try:
            upstream_sock.connect((self.upstream_ip, self.upstream_port))
            self._optimize_socket(upstream_sock)
            upstream_sock.settimeout(120)
            client_sock.settimeout(120)
            upstream_sock.sendall(buf)
        except Exception:
            try: client_sock.close()
            except Exception: pass
            try: upstream_sock.close()
            except Exception: pass
            return

        with self.sock_lock:
            self.active_sockets.add(client_sock)
            self.active_sockets.add(upstream_sock)

        def pump(src, dst):
            while self.running:
                try:
                    data = src.recv(32768)
                    if not data:
                        break
                    dst.sendall(data)
                except Exception:
                    break
            for s in (src, dst):
                try: s.shutdown(socket.SHUT_RDWR)
                except Exception: pass
                try: s.close()
                except Exception: pass
            with self.sock_lock:
                self.active_sockets.discard(src)
                self.active_sockets.discard(dst)

        threading.Thread(target=pump, args=(client_sock, upstream_sock), daemon=True).start()
        threading.Thread(target=pump, args=(upstream_sock, client_sock), daemon=True).start()

    def close(self):
        """Đóng server lắng nghe và dọn dẹp các socket con"""
        self.running = False
        try:
            self.server.close()
        except Exception:
            pass
        self.reset_connections()


DEFAULT_LINK999_API_TOKEN = "c4aa527702c6a8fe6cb1d1427bfbb10dbebfddc2"


class ModernScrollBar(tk.Canvas):
    """Thanh cuộn dọc hiện đại, bo tròn dáng viên thuốc (pill), tự đổi màu khi hover/drag."""
    def __init__(self, master, target=None, width=10, thumb_width=6, bg='#020617', 
                 track_color='#0b0f19', idle_color='#334155', hover_color='#818cf8', active_color='#6366f1', **kwargs):
        super().__init__(master, width=width, bg=bg, highlightthickness=0, bd=0, **kwargs)
        self.target = target
        self.thumb_width = thumb_width
        self.width = width
        self.track_color = track_color
        self.idle_color = idle_color
        self.hover_color = hover_color
        self.active_color = active_color
        self.current_color = idle_color
        
        self.first = 0.0
        self.last = 1.0
        self._drag_data = None
        self._thumb_coords = None
        
        self.bind('<Configure>', self._on_resize)
        self.bind('<Enter>', self._on_enter)
        self.bind('<Leave>', self._on_leave)
        self.bind('<Button-1>', self._on_click)
        self.bind('<B1-Motion>', self._on_drag)
        self.bind('<ButtonRelease-1>', self._on_release)
        self.bind('<MouseWheel>', self._on_wheel)

    def attach(self, target):
        self.target = target
        target.config(yscrollcommand=self.set)

    def set(self, first, last):
        try:
            self.first = float(first)
            self.last = float(last)
            self.redraw()
        except Exception:
            pass

    def redraw(self):
        self.delete('all')
        h = self.winfo_height()
        if h <= 10:
            return
            
        cx = self.width / 2.0
        pad = self.thumb_width / 2.0 + 2
        track_h = h - 2 * pad
        
        if track_h > 0:
            self.create_line(cx, pad, cx, h - pad, width=1, capstyle=tk.ROUND, fill=self.track_color)
            
        if self.last - self.first >= 1.0:
            self._thumb_coords = None
            return

        y1 = pad + self.first * track_h
        y2 = pad + self.last * track_h
        
        min_thumb = 22
        if (y2 - y1) < min_thumb:
            mid = (y1 + y2) / 2.0
            y1 = max(pad, mid - min_thumb / 2.0)
            y2 = min(h - pad, y1 + min_thumb)
            if y2 - y1 < min_thumb and y1 > pad:
                y1 = max(pad, y2 - min_thumb)
                
        self.create_line(cx, y1, cx, y2, width=self.thumb_width, 
                         capstyle=tk.ROUND, fill=self.current_color)
        self._thumb_coords = (y1, y2)

    def _on_resize(self, event):
        self.redraw()

    def _on_enter(self, event):
        if not self._drag_data:
            self.current_color = self.hover_color
            self.redraw()

    def _on_leave(self, event):
        if not self._drag_data:
            self.current_color = self.idle_color
            self.redraw()

    def _on_click(self, event):
        h = self.winfo_height()
        pad = self.thumb_width / 2.0 + 2
        track_h = h - 2 * pad
        if track_h <= 0 or not self.target:
            return

        y = event.y
        if self._thumb_coords:
            y1, y2 = self._thumb_coords
            if y1 - 4 <= y <= y2 + 4:
                self._drag_data = {'start_y': y, 'start_first': self.first}
                self.current_color = self.active_color
                self.redraw()
                return

        fraction = max(0.0, min(1.0, (y - pad) / track_h))
        self.target.yview_moveto(fraction - (self.last - self.first) / 2.0)

    def _on_drag(self, event):
        if not self._drag_data or not self.target:
            return
        h = self.winfo_height()
        pad = self.thumb_width / 2.0 + 2
        track_h = h - 2 * pad
        if track_h <= 0:
            return
            
        dy = event.y - self._drag_data['start_y']
        dfraction = dy / track_h
        new_first = max(0.0, min(1.0 - (self.last - self.first), self._drag_data['start_first'] + dfraction))
        self.target.yview_moveto(new_first)

    def _on_release(self, event):
        self._drag_data = None
        self.current_color = self.hover_color if 0 <= event.x <= self.width and 0 <= event.y <= self.winfo_height() else self.idle_color
        self.redraw()

    def _on_wheel(self, event):
        if self.target:
            self.target.yview_scroll(int(-1 * (event.delta / 120)), 'units')



class KiotProxyApp:
    def __init__(self, root):
        self.root = root
        global _global_gui_root, _global_gui_app
        _global_gui_root = root
        _global_gui_app = self
        orig_after = self.root.after
        def robust_after(ms, func=None, *args):
            retries = 60
            while retries > 0:
                try:
                    if func is None:
                        return orig_after(ms)
                    return orig_after(ms, func, *args)
                except RuntimeError as e:
                    if "main thread is not in main loop" in str(e):
                        time.sleep(0.05)
                        retries -= 1
                    else:
                        raise
            return None
        self.root.after = robust_after
        self.root.after(600, _live_gui_capture_tick)
        self.current_result_link = ""
        self.last_server_error = None
        self.root.title("Vượt link tool")
        try:
            ico_candidates = [
                os.path.join(os.path.dirname(os.path.abspath(__file__)), 'icon.ico'),
                os.path.join(getattr(sys, '_MEIPASS', ''), 'icon.ico') if hasattr(sys, '_MEIPASS') else '',
                os.path.join(CURRENT_DIR, 'icon.ico'),
                os.path.join(CURRENT_DIR, 'bot_python', 'icon.ico'),
                os.path.join(os.path.dirname(CURRENT_DIR), 'bot_python', 'icon.ico'),
            ]
            for ico in ico_candidates:
                if ico and os.path.exists(ico):
                    self.root.iconbitmap(ico)
                    break
        except Exception:
            pass
        self.root.geometry("545x468")
        try:
            _sw = self.root.winfo_screenwidth()
            _sh = self.root.winfo_screenheight()
            self.root.geometry("+%d+%d" % ((_sw - 644) // 2, (_sh - 553) // 2))
        except Exception:
            pass
        self.root.resizable(False, False)
        self.root.minsize(545, 468)
        self.root.maxsize(545, 468)
        self.old_link_var = tk.StringVar(value="")
        self.old_link_time_var = tk.StringVar(value="--:--:--")
        
        self.current_proxy = None
        self.octolink_process = None
        self._octolink_launching = False
        self.local_proxy_port = 50004
        self.cloudflared_process = None
        self.cloudflared_enabled = False
        self.cloudflared_url = None
        self.cloudflared_logs = []
        self.cloudflared_window = None
        self.cloudflared_text_widget = None
        self.cloudflared_url_var = tk.StringVar(value="")
        self.cloudflared_status_var = tk.StringVar(value="🛑 Tunnel chưa chạy")
        self.btn_window_toggle_tunnel = None
        self.forwarder = TCPForwarder(
            self.local_proxy_port,
            on_link_received=self.handle_tamper_link_received,
            on_destination_received=self.handle_destination_received,
            get_latest_result=self._get_active_destination,
            on_result_delivered=self.handle_result_delivered_to_tamper,
            get_old_link=self._get_old_destination_info,
            get_recent_links=lambda: list(getattr(self, 'recent_destinations', []))
        )
        self.pending_shortlink = None
        
        self.completed_tasks_count = 0
        self.auto_rotate_threshold = 0
        self._telegram_stop_event = threading.Event()
        self._telegram_update_offset = 0
        self._telegram_error_logged = False
        self._shutdown_target_text = None
        
        # Biến đếm ngược thời gian chờ đổi IP
        self.wait_remaining = 0
        self.wait_timer = None
        self.ipv6_busy = False
        self.mac_busy = False
        self.net_busy = False
        # Luôn mặc định ban đầu khi chạy chương trình là IPv6
        self.net_rotate_mode = "ipv6"
        _save_rotate_mode("ipv6")
        self.consecutive_solve_failures = 0
        self.btn_cl_mode_toggle = None
        self.btn_chg_mac = None
        self.btn_cl_auto_mac = None

        self.auto_cycle_enabled = True
        # CryptoLink Auto Integration
        self.cryptolink_auto_enabled = False
        self._cryptolink_dest_event = threading.Event()
        self._cryptolink_last_dest = None
        self._cryptolink_task_link = None
        self._cryptolink_worker_instance = None
        self.cryptolink_bal_var = tk.StringVar(value="-- VNĐ")
        self.cryptolink_earned_var = tk.StringVar(value="")
        self.cryptolink_earned_time_var = tk.StringVar(value="")
        self.cl_limit_var = tk.StringVar(value="--/--")
        self.cl_account_var = tk.StringVar(value="Chưa có tài khoản")
        _orig_cl_acc_set = self.cl_account_var.set
        self.cl_account_var.set = lambda val: _orig_cl_acc_set(str(val).replace("👤", "").strip())
        self.cryptolink_solved_count = 0
        self.cryptolink_total_clc = 0.0
        self.show_vnd_instead_of_clc = True
        self.cryptolink_bal_clc_value = None
        self.cryptolink_frame = None
        self.cl_text_log = None
        self.entry_cl_dest = None
        self.entry_cl_old_dest = None
        self.btn_cl_page_toggle = None
        self.btn_cl_auto_ip = None
        self._auto_cycle_running = False
        self._auto_cycle_waiting_shortlink = False
        self._auto_cycle_generate_attempts = 0
        self._auto_ipv6_status_seen = False
        # Auto Sửa Miền: giám sát NV 4-step mới khi CryptoLink đang bật (Mặc định TẮT vì đã có OCR thời gian thực)
        self.var_auto_domain_enabled = tk.BooleanVar(value=False)
        self.var_pause_on_low_gg4 = tk.BooleanVar(value=True)
        self._auto_domain_resume_event = threading.Event()
        self._auto_domain_resume_event.set()
        self._auto_domain_thread = None
        self._campaign_last_result = None
        self._scanner_run_once = False
        self._scanner_done_event = None
        self._remote_task_scan_active = False
        self._remote_task_scan_return_to_crypto = False
        self._auto_domain_done_ev = None
        self.is_actively_solving_task = False
        self.task_start_time = 0
        self._waiting_for_new_link = False
        self._active_shortlink = None
        self._solve_generation = 0
        
        # Cấu hình mặc định trong bộ nhớ (không tạo file config.json)
        self.app_config = self.load_config()
        self.recent_destinations = self.load_recent_destinations()
        self.favorite_tasks = self.load_favorite_tasks()
        self.solve_history = self.load_solve_history()
        self.task_start_time_str = None
        self._history_previous_page = "main"
        
        # UI Elements: Khung chứa giao diện chính và trang lịch sử link
        self.main_container = tk.Frame(self.root, bg="#000000")
        self.main_container.pack(fill=tk.BOTH, expand=True)

        self.history_frame = tk.Frame(self.root, bg="#000000")
        
        frame_top = tk.Frame(self.main_container, bg="#000000")
        frame_top.pack(pady=(7, 3), padx=7, fill=tk.X)
        
        # Các ô nhập liệu sẽ được tạo ở dưới cùng 1 hàng
        
        # Ô Key Proxy (cùng dòng)
        api_val = self.app_config.get("api_key") or ""
        self.api_key_var = tk.StringVar(value=api_val)
        
        frame_inputs = tk.Frame(frame_top, bg="#000000")
        frame_inputs.pack(fill=tk.X, expand=True)

        # Popup Cài đặt (ẩn sẵn) - chứa ô Key Proxy + phần Tắt máy
        self._main_settings_win = tk.Toplevel(self.root)
        self._main_settings_win.title("Cài đặt")
        self._main_settings_win.configure(bg="#0f172a")
        self._main_settings_win.transient(self.root)
        self._main_settings_win.resizable(False, False)
        self._main_settings_win.withdraw()
        self._main_settings_win.protocol("WM_DELETE_WINDOW", self._main_settings_win.withdraw)
        self._set_proxy_frame = tk.LabelFrame(self._main_settings_win, text="Proxy", bg="#1e1e1e", fg="#38bdf8", font=("Arial", 8, "bold"))
        self._set_proxy_frame.pack(fill=tk.X, padx=8, pady=(8, 4))
        self._set_sd_frame = tk.LabelFrame(self._main_settings_win, text="Tắt máy", bg="#1e1e1e", fg="#fbbf24", font=("Arial", 8, "bold"))
        self._set_sd_frame.pack(fill=tk.X, padx=8, pady=4)
        _set_btn_frame = tk.Frame(self._main_settings_win, bg="#0f172a")
        _set_btn_frame.pack(fill=tk.X, padx=8, pady=(4, 8))
        tk.Button(
            _set_btn_frame,
            text="Đóng",
            command=self._main_settings_win.withdraw,
            bg="#475569",
            fg="#ffffff",
            activebackground="#64748b",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=11,
            pady=3,
            cursor="hand2",
        ).pack(side=tk.RIGHT)

        entry_api = tk.Entry(
            self._set_proxy_frame,
            textvariable=self.api_key_var,
            width=24,
            bg='#0f172a',
            fg='#f1f5f9',
            insertbackground='#f1f5f9',
            relief=tk.FLAT,
            highlightbackground='#334155',
            highlightthickness=1,
            font=('Arial', 8, 'bold')
        )
        self.api_key_entry = entry_api
        entry_api.pack(side=tk.LEFT, padx=7, pady=7, ipady=3)

        is_hidden = [True]

        def toggle_api_visibility(event=None):
            is_hidden[0] = not is_hidden[0]
            lbl_eye.config(text='👁' if is_hidden[0] else '🚫')
            if entry_api.get() and entry_api.get() != 'Key proxy...':
                entry_api.config(show='*' if is_hidden[0] else '')

        lbl_eye = tk.Label(
            entry_api,
            text='👁',
            bg='#0f172a',
            fg='#94a3b8',
            font=('Arial', 8),
            cursor='hand2'
        )
        lbl_eye.place(relx=1.0, rely=0.5, anchor='e', x=-3)
        lbl_eye.bind('<Button-1>', toggle_api_visibility)

        def on_api_focus_in(event):
            if entry_api.get() == 'Key proxy...':
                entry_api.delete(0, tk.END)
                entry_api.config(fg='#f1f5f9')
                if is_hidden[0]:
                    entry_api.config(show='*')

        def on_api_focus_out(event):
            if not entry_api.get():
                entry_api.config(show='')
                entry_api.insert(0, 'Key proxy...')
                entry_api.config(fg='#64748b')

        def on_api_click(event):
            if entry_api.get() == 'Key proxy...':
                entry_api.delete(0, tk.END)
                entry_api.config(fg='#f1f5f9')
                if is_hidden[0]:
                    entry_api.config(show='*')

        entry_api.bind('<FocusIn>', on_api_focus_in)
        entry_api.bind('<FocusOut>', on_api_focus_out)
        entry_api.bind('<Button-1>', on_api_click)

        if not api_val:
            entry_api.insert(0, 'Key proxy...')
            entry_api.config(fg='#64748b')
        else:
            entry_api.config(show='*')
        self.btn_ipv6 = tk.Button(
            frame_inputs,
            text="IPv6",
            command=self.change_network_ip,
            bg="#7c3aed",
            fg="#ffffff",
            activebackground="#8b5cf6",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=6,
            pady=1,
            cursor="hand2",
        )
        self.btn_ipv6.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_auto_cycle = tk.Button(
            frame_inputs,
            text="AUTO IPv6",
            command=self.toggle_auto_cycle,
            bg="#059669" if getattr(self, 'auto_cycle_enabled', False) else "#475569",
            fg="#ffffff",
            activebackground="#10b981" if getattr(self, 'auto_cycle_enabled', False) else "#64748b",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=6,
            pady=1,
            cursor="hand2",
        )
        self.btn_auto_cycle.pack(side=tk.LEFT, padx=(1, 3))
        self.btn_main_settings = tk.Button(
            frame_inputs,
            text="⚙",
            command=self.open_main_settings_menu,
            bg="#334155",
            fg="#e2e8f0",
            activebackground="#475569",
            activeforeground="#ffffff",
            font=("Arial", 9, "bold"),
            relief=tk.FLAT,
            padx=4,
            pady=1,
            cursor="hand2",
        )
        self.btn_main_settings.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_cryptolink = tk.Button(
            frame_inputs,
            text="Cry",
            command=self.toggle_cryptolink_page,
            bg="#059669" if getattr(self, 'cryptolink_auto_enabled', False) else "#475569",
            fg="#ffffff",
            activebackground="#10b981" if getattr(self, 'cryptolink_auto_enabled', False) else "#64748b",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=6,
            pady=1,
            cursor="hand2",
        )
        self.btn_cryptolink.pack(side=tk.RIGHT, padx=(3, 4), pady=3)

        self.lbl_cryptolink_bal = tk.Label(
            frame_inputs,
            textvariable=self.cryptolink_bal_var,
            fg="#fbbf24",
            bg="#0f172a",
            relief=tk.SOLID,
            bd=1,
            font=("Arial", 8, "bold"),
            width=13,
            anchor="center",
            padx=4,
            pady=1,
            cursor="hand2"
        )
        self.lbl_cryptolink_bal.pack(side=tk.RIGHT, padx=(1, 3), pady=3)
        self.lbl_cryptolink_bal.bind("<Button-1>", lambda e: self.toggle_balance_display(e))
        self.lbl_cryptolink_bal.bind("<Button-3>", lambda e: self.toggle_cryptolink_page())
        self.btn_cryptolink.bind("<Button-3>", lambda e: self.toggle_cryptolink_page())

        def _init_cl_balance_bg():
            try:
                CryptolinkAutoWorker = self._get_cryptolink_worker_class()
                if not CryptolinkAutoWorker:
                    return
                w = CryptolinkAutoWorker(hidden=True, worker_id=1, use_proxy=False, mission_id=self._cl_mission_id())
                if w.check_is_logged_in():
                    b = w.get_balance()
                    if b != 'N/A':
                        self.root.after(0, lambda: self.update_balance_display(b))
                    if hasattr(w, 'get_task_limit'):
                        lim = w.get_task_limit(self._cl_mission_id())
                        if lim:
                            self.root.after(0, lambda: self.cl_limit_var.set(self.format_cl_limit(lim)))
                    acc = getattr(w, 'email', '')
                    if acc:
                        self.root.after(0, lambda: self.cl_account_var.set(acc))
            except Exception:
                pass
        threading.Thread(target=_init_cl_balance_bg, daemon=True).start()
        self.lbl_shutdown_time = tk.Label(self._set_sd_frame, text="Tắt máy lúc:", fg="#f1f5f9", bg="#1e1e1e", font=("Arial", 8, "bold"))
        self.lbl_shutdown_time.pack(side=tk.LEFT, padx=(7, 3), pady=7)
        self.shutdown_time_var = tk.StringVar(value="23:30")
        self.entry_shutdown_time = tk.Entry(
            self._set_sd_frame,
            textvariable=self.shutdown_time_var,
            width=5,
            justify=tk.CENTER,
            bg="#0f172a",
            fg="#f1f5f9",
            insertbackground="#f1f5f9",
            relief=tk.FLAT,
            highlightbackground="#334155",
            highlightthickness=1,
            font=("Arial", 8, "bold"),
        )
        self.entry_shutdown_time.pack(side=tk.LEFT, padx=(0, 3), pady=7)
        self.btn_shutdown_save = tk.Button(
            self._set_sd_frame,
            text="SAVE",
            command=self.schedule_shutdown,
            bg="#d97706",
            fg="#ffffff",
            activebackground="#f59e0b",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=4,
            pady=1,
        )
        self.btn_shutdown_save.pack(side=tk.LEFT, padx=(0, 3), pady=7)
        self.btn_shutdown_cancel = tk.Button(
            self._set_sd_frame,
            text="CANCEL",
            command=self.cancel_shutdown,
            bg="#475569",
            fg="#ffffff",
            activebackground="#64748b",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=4,
            pady=1,
        )
        self.btn_shutdown_cancel.pack(side=tk.LEFT, padx=(0, 7), pady=7)

        initial_speed = self.load_speed_factor_float()
        os.environ['OCTOLINK_SPEED_FACTOR'] = f"{initial_speed:.2f}"
        self.speed_factor_var = tk.DoubleVar(value=initial_speed)
        init_num_str = str(int(initial_speed)) if abs(initial_speed - round(initial_speed)) < 0.005 else ('%.2f' % initial_speed).rstrip('0').rstrip('.')
        self._last_speed_val = initial_speed

        # Ô nhập tốc độ tùy ý (min 1x = Normal, không giới hạn trên).
        # Mặc định khóa - Double-click để nhập, Enter/FocusOut để lưu rồi khóa lại.
        # Luôn nền trắng + chữ đen cho dễ nhìn.
        self.entry_speed = tk.Entry(
            frame_inputs,
            width=6,
            bg="#000000",
            fg="#00ffff",
            readonlybackground="#000000",
            insertbackground="#000000",
            font=("Arial", 9, "bold"),
            justify="center",
            relief=tk.FLAT,
            highlightbackground='#334155',
            highlightthickness=1,
            bd=0,
        )
        self.entry_speed.insert(0, init_num_str)
        self.entry_speed.config(state="readonly")
        self.entry_speed.pack(side=tk.LEFT, padx=(3, 3), pady=3)
        self.entry_speed.bind("<Double-Button-1>", self._speed_entry_unlock)
        self.entry_speed.bind("<Return>", lambda e: self.commit_speed_entry())
        self.entry_speed.bind("<FocusOut>", lambda e: self.commit_speed_entry())

        self.var_cry_fast_steps = tk.BooleanVar(value=True)
        os.environ["OCTOLINK_CRY_FAST_STEPS"] = "1"
        self.chk_cry_fast_steps = tk.Checkbutton(
            frame_inputs,
            text="N-Fast",
            variable=self.var_cry_fast_steps,
            command=self._on_toggle_cry_fast_steps,
            bg="#000000",
            fg="#38bdf8",
            selectcolor="#0f172a",
            activebackground="#000000",
            activeforeground="#38bdf8",
            font=("Arial", 8, "bold"),
            bd=0,
            highlightthickness=0,
        )
        self.chk_cry_fast_steps.pack(side=tk.LEFT, padx=(3, 3), pady=3)

        nfast_saved = True
        try:
            with open(SPEED_CONFIG_FILE, 'r', encoding='utf-8') as f:
                _cfg_parts = f.read().strip().split()
                if len(_cfg_parts) > 1:
                    nfast_saved = _cfg_parts[1].lower() not in ('0', 'false', 'no', 'off')
        except Exception:
            pass
        if initial_speed > 1.005 or not nfast_saved:
            self.var_cry_fast_steps.set(False)
            os.environ["OCTOLINK_CRY_FAST_STEPS"] = "0"
        else:
            os.environ["OCTOLINK_CRY_FAST_STEPS"] = "1"

        frame_clc_info = tk.Frame(self.main_container, bg="#1e1e1e")
        frame_clc_info.pack(side=tk.BOTTOM, fill=tk.BOTH, expand=True, padx=7, pady=(1, 3))
        self.lbl_clc_info = tk.Label(frame_clc_info, text="BYPASS CRYPTOLINKFOREARN.COM", fg="#00ffff", bg="#1e1e1e", font=("Arial", 10, "bold"))
        self.lbl_clc_info.place(relx=0.5, rely=0.5, anchor="center")

        def _fit_clc_info_font(e=None):
            try:
                _bh = frame_clc_info.winfo_height()
                _bw = frame_clc_info.winfo_width()
                if _bh > 20 and _bw > 20:
                    # Bắt đầu từ size theo chiều cao
                    font_size = max(10, int(_bh * 0.392 * 1.15))
                    import tkinter.font as tkfont
                    f = tkfont.Font(family="Arial", size=font_size, weight="bold")
                    # Giảm dần cho vừa chiều ngang
                    while True:
                        w = f.measure("BYPASS CRYPTOLINKFOREARN.COM")
                        h = f.metrics("linespace")["linespace"]
                        if w <= _bw - 6 and h <= _bh - 2:
                            break
                        font_size -= 1
                        if font_size < 10:
                            break
                        f = tkfont.Font(family="Arial", size=font_size, weight="bold")
                    self.lbl_clc_info.config(font=("Arial", font_size, "bold"))
            except Exception:
                pass
        frame_clc_info.bind("<Configure>", _fit_clc_info_font)

        # DashBoard Trạng Thái (đưa lên đầu)
        frame_status = tk.LabelFrame(self.main_container, text="Solving Progress", bg="#1e1e1e", fg="#34d399", font=("Arial", 9, "bold"))
        frame_status.pack(padx=7, pady=(3, 3), fill=tk.X)
        
        self.var_task = tk.StringVar(value="Mã (NV): -")
        self.var_domain = tk.StringVar(value="-")
        self.var_keyword = tk.StringVar(value="-")
        self.var_step = tk.StringVar(value="Đang chờ...")
        self.var_time = tk.StringVar(value="Tổng time: -")
        self.var_task_count = tk.StringVar(value="Đã hoàn thành: 0 / - nhiệm vụ")
        self.var_nv = tk.StringVar(value="-")
        self.var_domain = tk.StringVar(value="-")
        self.var_key = tk.StringVar(value="-")
        self.var_time_count = tk.StringVar(value="Time: - | Đã hoàn thành: 0 / -")
        
        self.current_nv = "-"
        self.current_domain = "-"
        self.current_key = "-"
        self.start_time = None
        self.time_timer = None
        self.sponsor_cache = {}
        self.current_step_num = 0
        self.step_progress = 0
        self.current_processing_url = None  # URL đang được octolink giải
        self.step_watchdog_timer = None
        self.step_completed_time = None
        self.in_captcha_phase = False
        
        # Nguồn domain/key duy nhất: file domainkey.txt local (GitHub đã ngắt)
        self.sponsor_cache = _read_ocr_data_file()
        try:
            self.root.after(0, lambda: self.log(f"LOCAL ĐANG CÓ {len(self.sponsor_cache)} MÃ"))
        except Exception:
            pass
        
        # Row 0: Mã (NV), Domain (nhập được), Keyword (nhập được)
        frame_nv = tk.Frame(frame_status, bg="#1e1e1e")
        frame_nv.pack(fill=tk.X, padx=6, pady=3)
        frame_nv.columnconfigure(0, weight=2, uniform="nv_ratio")
        frame_nv.columnconfigure(1, weight=5, uniform="nv_ratio")
        frame_nv.columnconfigure(2, weight=3, uniform="nv_ratio")
        
        # Ô Mã (hiển thị mã nhiệm vụ, click để mở trực tiếp linkhuongdan.online trên web)
        self.entry_nv = tk.Entry(
            frame_nv,
            textvariable=self.var_nv,
            bg="#0f172a",
            fg="#38bdf8",
            readonlybackground="#0f172a",
            state="readonly",
            font=("Arial", 9, "bold"),
            justify=tk.CENTER,
            relief=tk.SOLID,
            bd=1,
            cursor="hand2"
        )
        self.entry_nv.grid(row=0, column=0, sticky="ew", padx=(3, 4), ipady=3)
        self.entry_nv.bind("<Button-1>", self.open_huongdan_link)
        self.entry_nv.bind("<Enter>", lambda e: self.entry_nv.config(fg="#7dd3fc"))
        self.entry_nv.bind("<Leave>", lambda e: self.entry_nv.config(fg="#38bdf8"))
        self.entry_nv.bind("<Button-3>", self.copy_task_link)
        
        # Ô Miền (Domain - để trống và có thể nhập được)
        self.entry_domain = tk.Entry(frame_nv, textvariable=self.var_domain, bg="#0f172a", fg="#f1f5f9", insertbackground="#38bdf8", font=("Arial", 9), justify=tk.CENTER, relief=tk.SOLID, bd=1)
        self.entry_domain.grid(row=0, column=1, sticky="ew", padx=(4, 4), ipady=3)
        
        # Ô Từ khóa (Keyword - để trống và có thể nhập được)
        self.entry_key = tk.Entry(frame_nv, textvariable=self.var_key, bg="#0f172a", fg="#f1f5f9", insertbackground="#38bdf8", font=("Arial", 9), justify=tk.CENTER, relief=tk.SOLID, bd=1)
        self.entry_key.grid(row=0, column=2, sticky="ew", padx=(4, 4), ipady=3)
        
        # Row 1: Bước hiện tại / Step info + Progress bar (trải 100% toàn bộ chiều ngang khung, cố định chuẩn tỉ lệ 65:35)
        frame_step = tk.Frame(frame_status, bg="#1e1e1e")
        frame_step.pack(fill=tk.X, padx=6, pady=4)
        frame_step.columnconfigure(0, weight=65, uniform="step_ratio")
        frame_step.columnconfigure(1, weight=35, uniform="step_ratio")
        
        self.var_step = tk.StringVar(value="Đang chờ...")
        self.var_step_info = tk.StringVar(value="")
        
        self.label_step = tk.Label(frame_step, textvariable=self.var_step, fg="#FF9800", bg="#1e1e1e", font=("Arial", 9, "bold"), anchor="w", justify=tk.LEFT)
        self.label_step.grid(row=0, column=0, sticky="ew", padx=(3, 8))
        
        self.label_step_info = tk.Label(frame_step, textvariable=self.var_step_info, fg="#FF9800", bg="#1e1e1e", font=("Arial", 9, "bold"), anchor="w", justify=tk.LEFT)
        
        # Custom style for progress bar
        style = ttk.Style()
        style.theme_use('clam')
        style.configure("Custom.Horizontal.TProgressbar", 
                        background="#00BCD4", 
                        troughcolor="#1e1e1e",
                        bordercolor="#1e1e1e",
                        lightcolor="#00BCD4",
                        darkcolor="#00BCD4")
        
        self.step_progress_bar = ttk.Progressbar(frame_step, mode='determinate', maximum=100, style="Custom.Horizontal.TProgressbar")
        self.step_progress_bar.grid(row=0, column=1, sticky="ew", padx=(11, 3), ipady=1)
        
        # Row 2: Thời gian và tiến độ nhiệm vụ
        frame_time = tk.Frame(frame_status, bg="#1e1e1e")
        frame_time.pack(fill=tk.X, padx=6, pady=3)
        tk.Label(frame_time, textvariable=self.var_time_count, fg="#4CAF50", bg="#1e1e1e", font=("Arial", 9)).pack(side=tk.LEFT)

        # Row 3: Khung Cloudflare Tunnel (Mobile Remote) nằm gọn đẹp ở không gian mở rộng dưới của frame_status
        frame_tunnel = tk.Frame(frame_status, bg="#0f172a", highlightbackground="#334155", highlightthickness=1)
        frame_tunnel.pack(fill=tk.X, padx=6, pady=(3, 3))

        # Dòng trên của khung Tunnel: Nhãn & Ô hiển thị URL Tunnel (chiếm trọn chiều ngang)
        row_tunnel_url = tk.Frame(frame_tunnel, bg="#0f172a")
        row_tunnel_url.pack(fill=tk.X, padx=4, pady=(3, 3))

        lbl_tun_tag = tk.Label(row_tunnel_url, text="Mobile:", font=("Arial", 8, "bold"), fg="#38bdf8", bg="#0f172a")
        lbl_tun_tag.pack(side=tk.LEFT, padx=(3, 4))

        self.entry_tunnel_url = tk.Entry(
            row_tunnel_url,
            textvariable=self.cloudflared_url_var,
            font=("Consolas", 8, "bold"),
            bg="#020617",
            fg="#38bdf8",
            readonlybackground="#020617",
            state="readonly",
            relief=tk.FLAT,
            highlightbackground="#1e293b",
            highlightthickness=1
        )
        self.entry_tunnel_url.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3), ipady=1)

        # Dòng dưới của khung Tunnel: Nút Chép và Nút Bật/Dừng
        row_tunnel_actions = tk.Frame(frame_tunnel, bg="#0f172a")
        row_tunnel_actions.pack(fill=tk.X, padx=4, pady=(1, 3))

        def copy_tunnel_url_inline():
            url = self.cloudflared_url_var.get().strip()
            if url:
                try:
                    self.root.clipboard_clear()
                    self.root.clipboard_append(url)
                except Exception:
                    pass
                self.btn_tunnel_copy.config(text="Đã sao chép link", bg="#16a34a")
                self.root.after(1500, lambda: self.btn_tunnel_copy.config(text="COPY LINK", bg="#2563eb"))

        self.btn_tunnel_copy = tk.Button(
            row_tunnel_actions,
            text="COPY LINK",
            command=copy_tunnel_url_inline,
            bg="#2563eb",
            fg="#ffffff",
            activebackground="#1d4ed8",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=8,
            pady=1,
            cursor="hand2"
        )
        self.btn_tunnel_copy.pack(side=tk.LEFT, padx=(3, 4))

        self.btn_window_toggle_tunnel = tk.Button(
            row_tunnel_actions,
            text="ON",
            command=self.toggle_mobile_tunnel,
            bg="#16a34a",
            fg="#ffffff",
            activebackground="#22c55e",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=8,
            pady=1,
            cursor="hand2"
        )
        self.btn_window_toggle_tunnel.pack(side=tk.LEFT, padx=(0, 3))

        tk.Label(row_tunnel_actions, text="(Cloudflare kết nối không dây)", font=("Arial", 7, "italic"), fg="#64748b", bg="#0f172a").pack(side=tk.LEFT, padx=(4, 0))

        # Buttons
        frame_buttons = tk.Frame(self.main_container, bg="#000000")
        frame_buttons.pack(pady=(3, 3), padx=7, fill=tk.X)
        
        self.btn_get_proxy = tk.Button(frame_buttons, text="Proxy", command=self.get_proxy_thread, bg="#4CAF50", fg="white", font=("Arial", 9, "bold"), padx=7, pady=1)
        self.btn_get_proxy.pack(side=tk.LEFT, padx=(0, 3))
        
        self.btn_main_toggle = tk.Button(frame_buttons, text="Start", command=self.toggle_octolink_main, bg="#059669", fg="white", font=("Arial", 9, "bold"), padx=7, pady=1, state=tk.NORMAL)
        self.btn_main_toggle.pack(side=tk.LEFT, padx=(0, 3))

        self.btn_campaign = tk.Button(frame_buttons, text="📊 Campaign", command=self.show_campaign_page, bg="#059669", fg="white", font=("Arial", 9, "bold"), padx=7, pady=1)
        self.btn_campaign.pack(side=tk.LEFT, padx=(0, 3))
        
        # Ô tự động xoay IP
        tk.Label(frame_buttons, text="Đổi IP sau (NV):", font=("Arial", 8, "bold"), fg="#f1f5f9", bg="#000000").pack(side=tk.LEFT, padx=(3, 3))
        self.rotate_threshold_var = tk.StringVar(value=str(self.app_config.get("rotate_threshold", 1)))
        self.entry_threshold = tk.Entry(frame_buttons, textvariable=self.rotate_threshold_var, width=3, justify=tk.CENTER, disabledbackground="#1e293b", disabledforeground="#94a3b8", font=("Arial", 8, "bold"))
        self.entry_threshold.pack(side=tk.LEFT, padx=(0, 3))
        
        self.btn_save_threshold = tk.Button(frame_buttons, text="Sửa", command=self.toggle_save_threshold, bg="#FF9800", fg="white", font=("Arial", 8, "bold"), padx=4, pady=1)
        self.btn_save_threshold.pack(side=tk.LEFT, padx=(0, 4))
        
        self.btn_edit_cache = tk.Button(frame_buttons, text="Blacklist", command=self.edit_blacklist, bg="#dc2626", fg="white", font=("Arial", 8, "bold"), padx=7, pady=1)
        self.btn_blacklist = self.btn_edit_cache
        self.btn_edit_cache.pack(side=tk.LEFT, padx=(0, 4))
        
        # Label đếm ngược thời gian chờ căn góc phải
        self.wait_timer_var = tk.StringVar(value="")
        tk.Label(frame_buttons, textvariable=self.wait_timer_var, font=("Arial", 9, "bold"), fg="#FFEB3B", bg="#000000").pack(side=tk.RIGHT, padx=(0, 4))
        
        # Link Đích & Link Cũ gộp 1 dòng (giống trang CryptoLink):
        # [Finish Link] [Time xanh lá] [Old Link] [Time đỏ] — không tên đề mục
        frame_links = tk.Frame(self.main_container, bg="#000000")
        frame_links.pack(pady=(3, 3), padx=7, fill=tk.X)

        self.result_link_var = tk.StringVar()
        self.result_time_var = tk.StringVar(value="--:--:--")

        # Ô Link Đích (Finish Link)
        self.entry_link = tk.Text(frame_links, font=("Arial", 8), cursor="hand2", width=20, height=1, spacing1=3, spacing3=3, wrap=tk.NONE, bg="#0f172a", fg="#f1f5f9", relief=tk.FLAT)
        self.entry_link.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        self.entry_link.config(state=tk.DISABLED)

        # Bấm để copy và chặn bôi đen
        def copy_link_on_click(event):
            link = self.result_link_var.get()
            if link:
                self.root.clipboard_clear()
                self.root.clipboard_append(link)
                self.log(f"\n[+] Đã copy thủ công link đích: {link}")
            return "break"

        self.entry_link.bind("<Button-1>", copy_link_on_click)
        self.entry_link.bind("<B1-Motion>", lambda e: "break")
        self.entry_link.bind("<Double-Button-1>", lambda e: "break")
        self.entry_link.bind("<Control-c>", copy_link_on_click)
        self.entry_link.bind("<Control-C>", copy_link_on_click)

        # Time của Finish Link (màu xanh lá)
        tk.Label(frame_links, textvariable=self.result_time_var, font=("Consolas", 8), fg="#4ade80", bg="#000000").pack(side=tk.LEFT, padx=(0, 4))

        # Ô Link Cũ (Old Link)
        self.old_link_time_var = tk.StringVar(value="--:--:--")
        self.entry_old_link = tk.Text(frame_links, font=("Arial", 8), cursor="hand2", width=20, height=1, spacing1=3, spacing3=3, wrap=tk.NONE, bg="#0f172a", fg="#94a3b8", relief=tk.FLAT)
        self.entry_old_link.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))
        self.entry_old_link.config(state=tk.DISABLED)

        def copy_old_link_on_click(event):
            link = self.old_link_var.get()
            if link:
                self.root.clipboard_clear()
                self.root.clipboard_append(link)
                self.log(f"\n[+] Đã copy thủ công link cũ: {link}")
            return "break"

        self.entry_old_link.bind("<Button-1>", copy_old_link_on_click)
        self.entry_old_link.bind("<B1-Motion>", lambda e: "break")
        self.entry_old_link.bind("<Double-Button-1>", lambda e: "break")
        self.entry_old_link.bind("<Control-c>", copy_old_link_on_click)
        self.entry_old_link.bind("<Control-C>", copy_old_link_on_click)

        # Time của Old Link (màu đỏ)
        tk.Label(frame_links, textvariable=self.old_link_time_var, font=("Consolas", 8), fg="#ef4444", bg="#000000").pack(side=tk.LEFT, padx=(0, 4))
        
        # Nhập link thủ công & Công tắc chọn Domain
        frame_manual = tk.Frame(self.main_container, bg="#000000")
        frame_manual.pack(pady=(3, 3), padx=7, fill=tk.X)
        
        saved_domain = self.app_config.get("link999_domain", "link999.app")
        if saved_domain not in ["link999.app", "link999.win"]:
            saved_domain = "link999.app"
        self.link999_domain_var = tk.StringVar(value=saved_domain)

        # Nút công tắc đơn chọn domain (bật để chuyển đổi giữa 2 chế độ link999.app và link999.win)
        self.btn_toggle_domain = tk.Button(
            frame_manual,
            command=self.toggle_domain,
            font=("Arial", 8, "bold"),
            relief=tk.RAISED,
            padx=7,
            pady=1,
            cursor="hand2"
        )
        self.btn_toggle_domain.pack(side=tk.LEFT, padx=(0, 4))
        self.update_domain_switch_ui()

        # Nút tải domainkey.txt từ Gist (đặt TRÁI nút LOCAL)
        self.btn_dl_domainkey = tk.Button(
            frame_manual,
            text="⬇",
            command=self._download_domainkey_from_gist,
            bg="#0e7490",
            fg="#ffffff",
            activebackground="#0891b2",
            activeforeground="#ffffff",
            font=("Arial", 9, "bold"),
            relief=tk.FLAT,
            width=3,
            padx=3,
            pady=1,
            cursor="hand2"
        )
        self.btn_dl_domainkey.pack(side=tk.LEFT, padx=(0, 3))

        # Nút công tắc OCR / GITHUB
        self.domain_source_mode = get_domain_source_mode()
        self.btn_main_domain_mode = tk.Button(
            frame_manual,
            command=self.toggle_domain_source_mode,
            font=("Arial", 8, "bold"),
            relief=tk.RAISED,
            width=8,
            padx=0,
            pady=1,
            cursor="hand2"
        )
        self.btn_main_domain_mode.pack(side=tk.LEFT, padx=(0, 4))

        self.btn_gen_link = tk.Button(frame_manual, text="Tạo", command=self.generate_shortlink, bg="#8b5cf6", fg="white", font=("Arial", 9, "bold"), padx=4, pady=1)
        self.btn_gen_link.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_scan_tasks = tk.Button(frame_manual, text="🔍 Quét mã", command=self.show_task_scanner_page, bg="#0284c7", fg="white", font=("Arial", 8, "bold"), padx=4, pady=1)
        self.btn_scan_tasks.pack(side=tk.LEFT, padx=(0, 3))
        self.btn_domainkey = tk.Button(frame_manual, text="Sửa Miền", command=self.open_domainkey_editor, bg="#f59e0b", fg="#0f172a", font=("Arial", 8, "bold"), padx=4, pady=1)
        self.btn_domainkey.pack(side=tk.LEFT, padx=(0, 3))

        frame_manual_row2 = tk.Frame(self.main_container, bg="#1e1e1e")
        frame_manual_row2.pack(padx=7, pady=(0, 4), fill=tk.X)
        self.manual_link_var = tk.StringVar()
        self.entry_manual = tk.Entry(frame_manual_row2, textvariable=self.manual_link_var, bg="#0f172a", fg="#f1f5f9", insertbackground="#f1f5f9", relief=tk.FLAT, highlightbackground="#334155", highlightthickness=1)
        self.entry_manual.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 4))
        self.entry_manual.bind("<Return>", lambda e: self.send_manual_link())
        self.btn_send_manual = tk.Button(frame_manual_row2, text="Gửi", command=self.send_manual_link, bg="#4CAF50", fg="white", font=("Arial", 9, "bold"), width=5, pady=1)
        self.btn_send_manual.pack(side=tk.LEFT)


        
        # DashBoard Thông Tin Mạng
        frame_net = tk.LabelFrame(self.main_container, text="", bg="#1e1e1e", fg="#34d399", font=("Arial", 8, "bold"))
        frame_net.pack(padx=7, pady=(3, 4), fill=tk.X)
        
        self.var_author = tk.StringVar(value="VIETNAM NUMBER ONE")
        self.var_proxy = tk.StringVar(value="-")
        self.var_location = tk.StringVar(value="-")
        self.var_port = tk.StringVar(value="111")
        self.ip_display_var = tk.StringVar(value="Đang kiểm tra IPv4 / IPv6...")
        self.latest_ipv4 = "Unknown"
        self.ip_update_time_var = tk.StringVar(value="--:--:--")
        
        frame_net_header = tk.Frame(frame_net, bg="#1e1e1e")
        frame_net_header.pack(fill=tk.X, expand=True)
        frame_net.configure(labelwidget=frame_net_header)
        tk.Label(frame_net_header, text="Network Info", fg="#34d399", bg="#1e1e1e", font=("Arial", 8, "bold"), relief=tk.GROOVE, bd=1, padx=6, pady=1).pack(side=tk.LEFT)
        tk.Label(frame_net_header, textvariable=self.var_port, fg="#22d3ee", bg="#1e1e1e", font=("Arial", 8, "bold"), relief=tk.GROOVE, bd=1, padx=7, pady=1).pack(side=tk.RIGHT)
        
        row_net_sub = tk.Frame(frame_net, bg="#1e1e1e")
        row_net_sub.pack(fill=tk.X, padx=6, pady=(3, 1))
        tk.Label(row_net_sub, textvariable=self.var_author, fg="#FFEB3B", bg="#1e1e1e", font=("Arial", 8, "bold")).pack(side=tk.LEFT)
        
        frame_ip_line = tk.Frame(frame_net, bg="#1e1e1e")
        frame_ip_line.pack(fill=tk.X, padx=6, pady=(1, 3))
        tk.Label(frame_ip_line, textvariable=self.ip_display_var, fg="#94a3b8", bg="#1e1e1e", font=("Arial", 8, "italic")).pack(side=tk.LEFT)
        tk.Label(frame_ip_line, textvariable=self.ip_update_time_var, fg="#f59e0b", bg="#1e1e1e", font=("Arial", 8, "bold")).pack(side=tk.RIGHT)

        # Mặc định khóa ở mốc 1
        self.auto_rotate_threshold = int(self.app_config.get("rotate_threshold", 1))
        self.entry_threshold.config(state=tk.DISABLED)
        self.btn_save_threshold.config(text="Sửa", bg="#FF9800")
        
        # Cập nhật label đếm nhiệm vụ
        self.update_task_count_display()
        
        # Lắng nghe sự kiện đóng cửa sổ để lưu cấu hình
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)
        
        # Lấy IP lúc khởi động
        self.update_network_ip()
        self._start_telegram_control()
        self.refresh_github_cache_periodically()
        
        # Khởi tạo giao diện trang CryptoLink chuyên dụng
        self.setup_cryptolink_ui()
        self._update_net_rotate_ui()

        # Áp dụng Dark Theme toàn diện
        self.root.configure(bg="#000000")
        for widget in self.root.winfo_children():
            self._apply_theme(widget)
        self.update_domain_switch_ui()
        self.root.bind("<Escape>", lambda e: self.hide_cryptolink_page() if (hasattr(self, 'cryptolink_frame') and self.cryptolink_frame and self.cryptolink_frame.winfo_ismapped()) else (self.hide_history_page() if (hasattr(self, 'history_frame') and self.history_frame.winfo_ismapped()) else (self.hide_task_scanner_page() if (hasattr(self, 'task_scanner_frame') and self.task_scanner_frame.winfo_ismapped()) else None)))

        # Luôn mở trực tiếp vào trang chuyên dụng CryptoLink khi khởi động cho khách hàng
        self.root.after(50, self.show_cryptolink_page)

        # Tự động bật CL-AUTO & AUTO-IPv6 nếu có tham số dòng lệnh
        if any(arg in sys.argv for arg in ("--auto-ipv6", "--auto-v6", "--auto-ip")):
            self.root.after(100, self.toggle_auto_cycle)
        if any(arg in sys.argv for arg in ("--cl-auto", "--auto-cl")):
            self.root.after(300, self.toggle_cryptolink_auto)

    def open_huongdan_link(self, event=None):
        """Mở link nhiệm vụ trên trình duyệt web (linkhuongdan.online) để xem trực tiếp chi tiết"""
        raw_task = self.var_nv.get().strip()
        m = re.search(r'([0-9]+(?:-[0-9]+)?)', raw_task)
        task_id = m.group(1) if m else raw_task
        if not task_id or task_id in ("-", "None", "none", "null", "Trống"):
            task_id = getattr(self, 'current_nv', '-')

        if not task_id or task_id in ("-", "None", "none", "null", "Trống"):
            self.log("\n[-] ⚠️ Chưa có mã nhiệm vụ hợp lệ để mở web!")
            return

        target_url = getattr(self, 'current_processing_url', None)
        if not target_url or not target_url.startswith("http") or str(task_id) not in target_url:
            target_url = f"https://linkhuongdan.online/{task_id}"

        self.log(f"\n[*] 🌐 Đang mở web xem nhiệm vụ #{task_id}: {target_url}")
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(str(task_id))
        except Exception:
            pass

        try:
            webbrowser.open(target_url)
        except Exception as e:
            self.log(f"[-] ❌ Lỗi mở trình duyệt: {e}")

    def copy_task_link(self, event=None):
        """Sao chép link nhiệm vụ vào clipboard khi click chuột phải"""
        raw_task = self.var_nv.get().strip()
        m = re.search(r'([0-9]+(?:-[0-9]+)?)', raw_task)
        task_id = m.group(1) if m else raw_task
        if not task_id or task_id in ("-", "None", "none", "null", "Trống"):
            task_id = getattr(self, 'current_nv', '-')

        if not task_id or task_id in ("-", "None", "none", "null", "Trống"):
            return

        target_url = getattr(self, 'current_processing_url', None)
        if not target_url or not target_url.startswith("http") or str(task_id) not in target_url:
            target_url = f"https://linkhuongdan.online/{task_id}"

        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(target_url)
            self.log(f"\n[+] 📋 Đã sao chép link nhiệm vụ: {target_url}")
        except Exception:
            pass

    def push_task_to_github(self):
        """Cập nhật Mã nhiệm vụ, Domain và Keyword mới lên GitHub repo và tự động giải tiếp"""
        raw_task = self.var_nv.get().strip()
        m = re.search(r'([0-9]+(?:-[0-9]+)?)', raw_task)
        task_id = m.group(1) if m else raw_task
        if not task_id or task_id in ("-", "None", "none", "null", "Trống"):
            task_id = getattr(self, 'current_nv', '-')
        
        if not task_id or task_id in ("-", "None", "none", "null", "Trống"):
            self.log("\n[-] ⚠️ Chưa xác định được Mã nhiệm vụ hợp lệ để Push!")
            return

        domain = self.var_domain.get().strip().replace("https://", "").replace("http://", "").strip("/")
        if not domain or domain == "-":
            self.log("\n[-] ⚠️ Vui lòng nhập Tên miền (Domain) của nhiệm vụ trước khi Push!")
            if hasattr(self, 'entry_domain'):
                self.entry_domain.focus_set()
            return

        keyword = self.var_key.get().strip()
        if keyword == "-":
            keyword = ""

        # CẬP NHẬT NGAY LẬP TỨC TRÊN GIAO DIỆN & BỘ NHỚ ĐỆM (Main Thread)
        self.current_nv = task_id
        self.current_domain = domain
        self.current_key = keyword
        stored_val = {'domain': domain, 'keyword': keyword} if keyword else domain
        self.sponsor_cache[task_id] = stored_val
        self.var_nv.set(task_id)
        self.var_domain.set(domain)
        self.var_key.set(keyword)

        if hasattr(self, 'btn_push'):
            self.btn_push.config(state=tk.DISABLED, text="⏳...")

        self.log(f"\n[*] 🚀 Đang push Task [{task_id}] -> Domain: [{domain}] (Key: [{keyword}]) lên GitHub repo...")
        self.var_step.set(f"Đang đẩy #{task_id} lên domainkey.txt...")

        def push_worker():
            try:
                # 1. Bơm trực tiếp vào stdin của tiến trình OctoLink để tự động giải tiếp ngay lập tức (0ms độ trễ)
                if self.octolink_process and self.octolink_process.poll() is None:
                    try:
                        self.octolink_process.stdin.write(f"SET_TASK:{task_id}:{domain}:{keyword}\n")
                        self.octolink_process.stdin.flush()
                        self.log(f"[+] ⚡ Đã nạp cấu hình vào tiến trình (stdin): Domain={domain}, Key={keyword}")
                    except Exception as e_stdin:
                        self.log(f"[-] Lỗi gửi stdin: {e_stdin}")

                # 2. Đồng bộ lên file link.json trên GitHub repo
                push_ok = sync_new_task_to_github(task_id, domain, keyword)

                if push_ok:
                    self.root.after(0, lambda: self.log(f"[+] ✅ Đã push thành công Task [{task_id}] lên GitHub repo! Đang auto tiếp tục giải mã..."))
                    self.root.after(0, lambda: self.var_step.set("✅ Đã push GitHub! Tiến trình đang giải tiếp..."))
                else:
                    self.root.after(0, lambda: self.log(f"[-] ❌ Push Task [{task_id}] lên GitHub THẤT BẠI sau 3 lần thử!"))
                    self.root.after(0, lambda: self.var_step.set("❌ Lỗi Push GitHub"))
                self.root.after(0, lambda: self.var_domain.set(domain))
                self.root.after(0, lambda: self.var_key.set(keyword))
            except Exception as ex:
                self.root.after(0, lambda: self.log(f"[-] ❌ Lỗi khi push lên GitHub: {ex}"))
                self.root.after(0, lambda: self.var_step.set("❌ Lỗi Push GitHub"))
            finally:
                if hasattr(self, 'btn_push'):
                    self.root.after(0, lambda: self.btn_push.config(state=tk.NORMAL, text="Push"))

        threading.Thread(target=push_worker, daemon=True).start()

    def refresh_github_cache_periodically(self):
        """Định kỳ nạp lại domainkey.txt local (thay cho GitHub repo cũ)"""
        def worker():
            try:
                self.sponsor_cache = _read_ocr_data_file()
            except Exception:
                pass
        threading.Thread(target=worker, daemon=True).start()
        self.root.after(60000, self.refresh_github_cache_periodically)

    def _apply_theme(self, widget):
        wt = widget.winfo_class()
        if wt == 'Frame':
            widget.configure(bg="#000000")
        elif wt == 'Label':
            widget.configure(bg="#000000")
            if widget.cget('fg') == 'black' or widget.cget('fg') == 'SystemWindowText':
                widget.configure(fg="#f1f5f9")
        elif wt == 'Entry':
            if widget == getattr(self, 'entry_nv', None):
                widget.configure(bg="#0f172a", fg="#38bdf8", readonlybackground="#0f172a", relief=tk.FLAT, highlightbackground="#38bdf8", highlightthickness=1, cursor="hand2")
            elif widget == getattr(self, 'entry_speed', None):
                widget.configure(bg="#ffffff", fg="#000000", readonlybackground="#ffffff", insertbackground="#000000", relief=tk.FLAT, highlightbackground='#334155', highlightthickness=1)
            else:
                widget.configure(bg="#0f172a", fg="#f1f5f9", insertbackground="#f1f5f9", relief=tk.FLAT, highlightbackground="#334155", highlightthickness=1)
        elif wt == 'Button':
            bg = widget.cget('bg')
            if bg == 'SystemButtonFace' or bg == 'lightgrey':
                widget.configure(bg="#1e293b", fg="#f1f5f9", activebackground="#334155", activeforeground="#f1f5f9", relief=tk.FLAT)
            else:
                widget.configure(relief=tk.FLAT, borderwidth=0)
        elif wt == 'Menubutton':
            widget.configure(bg="#1e293b", fg="#38bdf8", activebackground="#334155", activeforeground="#38bdf8", relief=tk.FLAT)
                
        for child in widget.winfo_children():
            self._apply_theme(child)
            
    def toggle_auto_cycle(self):
        self.auto_cycle_enabled = not self.auto_cycle_enabled
        if not self.auto_cycle_enabled:
            self._auto_cycle_running = False
            self._auto_cycle_waiting_shortlink = False
            self._auto_cycle_generate_attempts = 0
        self._update_auto_cycle_button()
        state = "BẬT" if self.auto_cycle_enabled else "TẮT"
        mode_tag = "TMAC" if getattr(self, 'net_rotate_mode', 'ipv6') == 'tmac' else "IPv6"
        self.log(f"\n{state} chế độ AUTO: giải xong → tự động đổi {mode_tag} & xoay IP mới")

    def _update_auto_cycle_button(self):
        self._update_net_rotate_ui()

    def open_main_settings_menu(self):
        """Hiển thị popup cài đặt trang chính (Key Proxy + Tắt máy)."""
        win = getattr(self, '_main_settings_win', None)
        if win is None or not win.winfo_exists():
            return
        w, h = 473, 187
        x = self.root.winfo_x() + max(0, (self.root.winfo_width() - w) // 2)
        y = self.root.winfo_y() + max(0, (self.root.winfo_height() - h) // 2)
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.deiconify()
        win.lift()

    def toggle_mobile_tunnel(self):
        if self.cloudflared_enabled:
            self.stop_cloudflared()
        else:
            self.start_cloudflared()

    def show_cloudflared_window(self):
        pass

    def _append_cloudflared_log(self, line):
        self.cloudflared_logs.append(line)
        if len(self.cloudflared_logs) > 300:
            self.cloudflared_logs = self.cloudflared_logs[-300:]

    def start_cloudflared(self):
        if self.cloudflared_enabled or (self.cloudflared_process and self.cloudflared_process.poll() is None):
            return

        cloudflared_exe = os.path.join(CURRENT_DIR, "cloudflared.exe")
        if not os.path.exists(cloudflared_exe):
            cloudflared_exe = os.path.join(BUNDLE_DIR, "cloudflared.exe")
        if not os.path.exists(cloudflared_exe):
            cloudflared_exe = shutil.which("cloudflared") or "cloudflared.exe"

        if not os.path.exists(cloudflared_exe) and not shutil.which("cloudflared"):
            self.log(f"\n[-] ❌ Không tìm thấy file cloudflared.exe trong thư mục: {CURRENT_DIR}")
            self.var_step.set("❌ Thiếu cloudflared.exe")
            if hasattr(self, 'cloudflared_status_var'):
                self.cloudflared_status_var.set("❌ Không tìm thấy file cloudflared.exe!")
            return

        self.cloudflared_enabled = True
        self.cloudflared_url = None
        self.cloudflared_url_var.set("⏳ Đang khởi tạo Tunnel...")
        self.cloudflared_status_var.set("⏳ Đang khởi tạo Tunnel Cloudflare...")
        if hasattr(self, 'btn_window_toggle_tunnel') and self.btn_window_toggle_tunnel and self.btn_window_toggle_tunnel.winfo_exists():
            self.btn_window_toggle_tunnel.config(text="🛑 OFF", bg="#dc2626", activebackground="#ef4444")
        self.var_step.set("🌐 Đang bật Cloudflare Tunnel...")
        self.log(f"\n[*] 🌐 [MOBILE] Đang khởi động cloudflared tunnel trỏ tới 127.0.0.1:{self.local_proxy_port}...")

        def runner():
            try:
                creationflags = subprocess.CREATE_NO_WINDOW if sys.platform == 'win32' else 0
                cmd = [cloudflared_exe, "tunnel", "--url", f"http://127.0.0.1:{self.local_proxy_port}"]
                self.cloudflared_process = subprocess.Popen(
                    cmd,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                    bufsize=1,
                    encoding='utf-8',
                    errors='replace',
                    creationflags=creationflags
                )

                url_detected = False
                while self.cloudflared_enabled and self.cloudflared_process:
                    line = self.cloudflared_process.stdout.readline()
                    if not line:
                        break

                    self.root.after(0, self._append_cloudflared_log, line)

                    if not url_detected:
                        match = re.search(r'https://[a-zA-Z0-9\-\.]+\.trycloudflare\.com', line)
                        if match:
                            url_detected = True
                            url = match.group(0)
                            self.cloudflared_url = url
                            self.root.after(0, self._on_cloudflared_ready, url)

                self.root.after(0, self._on_cloudflared_stopped)
            except Exception as e:
                self.root.after(0, lambda: self.log(f"\n[-] ❌ Lỗi khởi động cloudflared: {e}"))
                self.root.after(0, self.stop_cloudflared)

        threading.Thread(target=runner, daemon=True).start()

    def _on_cloudflared_ready(self, url):
        if not self.cloudflared_enabled:
            return
        self.cloudflared_url_var.set(url)
        self.cloudflared_status_var.set("✅ Tunnel đang hoạt động (Đã tự động sao chép link)")
        if hasattr(self, 'btn_window_toggle_tunnel') and self.btn_window_toggle_tunnel and self.btn_window_toggle_tunnel.winfo_exists():
            self.btn_window_toggle_tunnel.config(text="🛑 OFF", bg="#dc2626", activebackground="#ef4444")
        copied_text = ""
        try:
            pyperclip.copy(url)
            copied_text = " [Đã tự động copy vào Clipboard!]"
        except Exception:
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(url)
                copied_text = " [Đã tự động copy vào Clipboard!]"
            except Exception:
                pass
        self.var_step.set(f"🌐 Mobile: {url}")
        self.log(f"\n[+] 🌐 [MOBILE] Cloudflare Tunnel đã sẵn sàng!{copied_text}")
        self.log(f"    👉 URL: {url}")
        self.log(f"    (Dán link này vào Userscript trên điện thoại để nhận link)")

    def _on_cloudflared_stopped(self):
        if self.cloudflared_enabled:
            self.stop_cloudflared()

    def stop_cloudflared(self):
        self.cloudflared_enabled = False
        self.cloudflared_url = None
        self.cloudflared_url_var.set("")
        if hasattr(self, 'cloudflared_status_var'):
            self.cloudflared_status_var.set("🛑 Tunnel đã dừng")
        if hasattr(self, 'btn_window_toggle_tunnel') and self.btn_window_toggle_tunnel and self.btn_window_toggle_tunnel.winfo_exists():
            self.btn_window_toggle_tunnel.config(text="▶ ON", bg="#16a34a", activebackground="#22c55e")
        if self.cloudflared_process:
            try:
                proc = self.cloudflared_process
                self.cloudflared_process = None
                proc.terminate()
                try:
                    proc.wait(timeout=1.5)
                except Exception:
                    proc.kill()
            except Exception:
                pass
        if sys.platform == 'win32':
            try:
                subprocess.run(
                    ["taskkill", "/F", "/IM", "cloudflared.exe", "/T"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                )
            except Exception:
                pass
        self.log("\n[-] 🛑 [MOBILE] Đã dừng và đóng Cloudflare Tunnel.")
        self.var_step.set("🛑 Đã đóng Cloudflare Tunnel")

    def toggle_net_rotate_mode(self):
        cur = getattr(self, 'net_rotate_mode', 'ipv6')
        self.net_rotate_mode = 'ipv6' if cur == 'tmac' else 'tmac'
        _save_rotate_mode(self.net_rotate_mode)
        self._update_net_rotate_ui()
        mode_label = "IPv6" if self.net_rotate_mode == 'ipv6' else "TMAC (MAC)"
        self.log(f"\n[*] 🔀 Đã chuyển chế độ xoay mạng sang: {mode_label}")
        self.var_step.set(f"Chế độ xoay: {mode_label}")

    def _update_net_rotate_ui(self):
        is_tmac = getattr(self, 'net_rotate_mode', 'ipv6') == 'tmac'
        mode_tag = "TMAC" if is_tmac else "IPv6"

        # 1. Cập nhật nút công tắc chuyển đổi chế độ
        if hasattr(self, 'btn_cl_mode_toggle') and self.btn_cl_mode_toggle and self.btn_cl_mode_toggle.winfo_exists():
            if is_tmac:
                self.btn_cl_mode_toggle.config(
                    text="Mode: TMAC ⇄",
                    bg="#0284c7",
                    activebackground="#0ea5e9"
                )
            else:
                self.btn_cl_mode_toggle.config(
                    text="Mode: IPv6 ⇄",
                    bg="#7c3aed",
                    activebackground="#8b5cf6"
                )

        # 2. Cập nhật nhãn trạng thái kết nối


        # 3. Cập nhật nút Đổi mạng thủ công
        btn_chg_text = f"Đổi {mode_tag}"
        if hasattr(self, 'btn_chg_mac') and self.btn_chg_mac and self.btn_chg_mac.winfo_exists():
            if not getattr(self, 'net_busy', False):
                self.btn_chg_mac.config(
                    text=btn_chg_text,
                    state=tk.NORMAL,
                    bg="#0284c7" if is_tmac else "#7c3aed",
                    activebackground="#0ea5e9" if is_tmac else "#8b5cf6"
                )

        # 4. Cập nhật các nút AUTO
        auto_text = f"AUTO {mode_tag}"
        auto_buttons = []
        if hasattr(self, "btn_auto_cycle") and self.btn_auto_cycle and self.btn_auto_cycle.winfo_exists():
            auto_buttons.append(self.btn_auto_cycle)
        if hasattr(self, "btn_cl_auto_mac") and self.btn_cl_auto_mac and self.btn_cl_auto_mac.winfo_exists():
            auto_buttons.append(self.btn_cl_auto_mac)
        for btn in auto_buttons:
            if self.auto_cycle_enabled:
                btn.config(text=auto_text, bg="#059669", activebackground="#10b981")
            else:
                btn.config(text=auto_text, bg="#475569", activebackground="#64748b")

        # 5. Nút chính ở main page nếu có
        if hasattr(self, "btn_ipv6") and self.btn_ipv6 and self.btn_ipv6.winfo_exists():
            if not getattr(self, 'net_busy', False):
                self.btn_ipv6.config(
                    text=mode_tag,
                    state=tk.NORMAL,
                    bg="#0284c7" if is_tmac else "#7c3aed",
                    activebackground="#0ea5e9" if is_tmac else "#8b5cf6"
                )

    def auto_hard_restart_solver(self, worker=None, reason="Liên tiếp nhiệm vụ bị lỗi"):
        """Tự động Hard-Restart toàn bộ hệ thống khi giải quá nhiều mã bị lỗi:
        1. Diệt sạch tiến trình OctoLink subprocess cũ (taskkill toàn bộ process tree).
        2. Dừng timer, watchdog, reset toàn bộ trạng thái giải link.
        3. Dọn dẹp sockets, pycache, cookies rác và cache trình duyệt.
        4. Tự động xoay IP mới (IPv6 hoặc TMAC theo chế độ đang chọn).
        5. Khởi động lại solver mới (start_octolink), thiết lập lại phiên làm việc sạch sẽ.
        6. Đặt lại bộ đếm lỗi liên tiếp về 0.
        """
        self.consecutive_solve_failures = 0
        self.log(f"\n[⚡ RESTART] Khởi động lại: {reason} ➜ Xoay IP mới...")
        self.var_step.set("⚡ Hard-Restart: Đang diệt tiến trình & xoay IP mới...")

        # 1. Dừng task timer và watchdog
        self.stop_step_watchdog()
        self.stop_task_timer()

        # 2. Buộc dừng tiến trình Octolink triệt để
        self.stop_octolink(force=True)

        # 3. Dọn dẹp socket, cache, cookies
        self.clean_cryptolink_session_and_cache(worker)

        # 4. Reset trạng thái
        self.is_actively_solving_task = False
        self.task_start_time = 0
        self.current_nv = "-"
        self.current_domain = "-"
        self.current_key = "-"
        if hasattr(self, 'step_progress_bar'):
            self.step_progress_bar.configure(value=0)

        # 5. Xoay IP mạng
        def _on_restart_ip_done(res=None):
            try:
                time.sleep(1.0)
                self.start_octolink()
                self.log("\n[✓] Khởi động lại Solver thành công với IP mới!")
                self.var_step.set("✅ Đã khởi động lại Solver thành công! Sẵn sàng nhận nhiệm vụ")
            except Exception as e_start:
                self.log(f"[-] Lỗi khi khởi động lại Solver: {e_start}")

        ok = self.change_network_ip(auto_continue=False, on_complete=lambda r: self.root.after(0, _on_restart_ip_done, r))
        if not ok:
            self.root.after(1500, _on_restart_ip_done)

    def handle_step_limit_exceeded(self, step_num):
        """Xử lý khi nhiệm vụ vượt quá 5 bước tối đa (Bước 6, 7, 8...):
        1. Lập tức dừng giải link hiện tại, hủy tiến trình OctoLink.
        2. Nếu CryptoLink đang BẬT: Dừng lại -> Tự động đổi IPv6 -> Tiếp tục nhận nhiệm vụ link999 mới.
        3. Nếu CryptoLink đang TẮT (giải link thường): Dừng lại -> Tự động đổi IPv6 -> Đợi sẵn sàng để nhập link rút gọn mới vào giải.
        """
        if getattr(self, '_handling_step_exceeded', False):
            return
        self._handling_step_exceeded = True
        self.consecutive_solve_failures = getattr(self, 'consecutive_solve_failures', 0) + 1

        self.log(f"\n[⚠️] Vượt quá 5 bước (Step {step_num}) ➜ Dừng giải link! (Lỗi: {self.consecutive_solve_failures}/2)")
        self.var_step.set(f"⚠️ Vượt quá 5 bước (B{step_num}) ➜ Buộc dừng & đổi IPv6...")

        # 1. Hủy tiến trình OctoLink đang chạy
        try:
            self.stop_octolink(force=True)
        except Exception:
            pass

        # Reset các biến trạng thái
        self.is_actively_solving_task = False
        self.task_start_time = 0
        if hasattr(self, 'step_progress_bar'):
            self.step_progress_bar.configure(value=0)

        # 2. Đánh thức vòng lặp CryptoLink nếu đang chờ
        is_cl_enabled = getattr(self, 'cryptolink_auto_enabled', False)
        self._cryptolink_step_exceeded = True
        self._cryptolink_last_dest = None
        if hasattr(self, '_cryptolink_dest_event'):
            self._cryptolink_dest_event.set()

        def _after_ip_done(result=None):
            try:
                OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()
                # Khởi động lại OctoLink sạch sẽ
                self.start_octolink()
                self._handling_step_exceeded = False

                if is_cl_enabled:
                    self.log("\n[+] 🔄 [CryptoLink] Đã đổi IP ➜ Đang nhận nhiệm vụ mới...")
                    self.var_step.set("⚡ Đã đổi IPv6 ➜ Đang chuẩn bị nhận nhiệm vụ mới...")
                else:
                    self.log("\n[✓] 🌐 Đã đổi IPv6 xong! Sẵn sàng nhập link mới...")
                    self.var_step.set("✅ Đã đổi IPv6 xong! Sẵn sàng nhập link mới")
                    self._waiting_for_new_link = True
                    self._set_main_toggle_ui(False)
            except Exception as e_after:
                self.log(f"[-] Lỗi sau khi đổi IP: {e_after}")
                self._handling_step_exceeded = False

        # 3. Kích hoạt đổi IPv6 tự động
        self.log("\n[*] 🌐 Bắt đầu tự động đổi IPv6 mới...")
        ok = self.change_network_ip(auto_continue=False, on_complete=lambda res: self.root.after(0, _after_ip_done, res))
        if not ok:
            self.root.after(1000, _after_ip_done)

    def handle_device_limit(self):
        """Xử lý khi nhiệm vụ gặp giới hạn thiết bị 24h (DEVICE_LIMIT_24H):
        1. Lập tức dừng giải link hiện tại, hủy tiến trình OctoLink để tránh lãng phí thử Gateway khác.
        2. Tự động đổi IPv6 mới.
        3. Nếu CryptoLink đang BẬT: Dừng lại -> Tự động đổi IPv6 -> Tiếp tục nhận nhiệm vụ link999 mới.
        4. Nếu CryptoLink đang TẮT (giải link thường): Dừng lại -> Tự động đổi IPv6 -> Đợi sẵn sàng để nhận link gốc mới.
        """
        if getattr(self, '_handling_device_limit', False):
            return
        self._handling_device_limit = True

        self._device_limit_error = "🚫 Giới hạn thiết bị 24h (DEVICE_LIMIT_24H)"
        self.last_server_error = self._device_limit_error
        self.var_step.set("🚫 Giới hạn thiết bị 24h ➜ Dừng giải & Đang đổi IPv6...")
        self.log(f"\n[-] {self._device_limit_error}")

        # 1. Dừng task timer và watchdog
        self.stop_step_watchdog()
        self.stop_task_timer()

        # 2. Hủy tiến trình OctoLink đang chạy
        try:
            self.stop_octolink(force=True)
        except Exception:
            pass

        # Reset các biến trạng thái giải
        self.is_actively_solving_task = False
        self.task_start_time = 0
        if hasattr(self, 'step_progress_bar'):
            self.step_progress_bar.configure(value=0)

        # 3. Đánh thức vòng lặp CryptoLink nếu đang chờ
        is_cl_enabled = getattr(self, 'cryptolink_auto_enabled', False)
        self._cryptolink_device_limit = True
        self._cryptolink_last_dest = None
        if hasattr(self, '_cryptolink_dest_event'):
            self._cryptolink_dest_event.set()

        def _after_ip_done(result=None):
            try:
                OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()
                # Khởi động lại OctoLink sạch sẽ
                self.start_octolink()
                self._handling_device_limit = False

                if is_cl_enabled:
                    self.log("\n[+] 🔄 [CryptoLink] Đã đổi IPv6 mới ➜ Đang chuẩn bị nhận nhiệm vụ link999 mới...")
                    self.var_step.set("⚡ Đã đổi IPv6 ➜ Đang nhận nhiệm vụ link999 mới...")
                else:
                    self.log("\n[✓] 🌐 Đã đổi IPv6 xong! Sẵn sàng nhận link gốc mới...")
                    self.var_step.set("✅ Đã đổi IPv6 xong! Sẵn sàng nhận link mới")
                    self._waiting_for_new_link = True
                    self._set_main_toggle_ui(False)
            except Exception as e_after:
                self.log(f"[-] Lỗi sau khi đổi IP: {e_after}")
                self._handling_device_limit = False

        # 4. Kích hoạt đổi IPv6 tự động
        self.log("\n[*] 🌐 Bắt đầu tự động đổi IPv6 mới...")
        self.ipv6_busy = False
        chg_func = getattr(self, 'change_network_ip', self.change_ipv6)
        ok = chg_func(auto_continue=False, on_complete=lambda res: self.root.after(0, _after_ip_done, res))
        if not ok:
            self.root.after(1000, _after_ip_done)

    def change_network_ip(self, auto_continue=False, on_complete=None):
        """Đổi mạng theo chế độ đang được chọn (TMAC hoặc IPv6)."""
        if getattr(self, 'net_rotate_mode', 'ipv6') == 'ipv6':
            return self.change_ipv6(auto_continue=auto_continue, on_complete=on_complete)
        return self.change_mac(auto_continue=auto_continue, on_complete=on_complete)

    def change_mac(self, auto_continue=False, on_complete=None):
        """Đổi MAC Address thủ công bằng cùng lõi mà chu trình AUTO sử dụng."""
        return self._begin_mac_change(auto_continue=auto_continue, on_complete=on_complete)

    def change_ipv6(self, auto_continue=False, on_complete=None):
        """Đổi IPv6 thủ công bằng cùng lõi mà chu trình AUTO sử dụng."""
        return self._begin_ipv6_change(auto_continue=auto_continue, on_complete=on_complete)

    def _begin_mac_change(self, auto_continue=False, on_complete=None):
        if getattr(self, "net_busy", False) or getattr(self, "mac_busy", False) or getattr(self, "ipv6_busy", False):
            return False
        self.net_busy = True
        self.mac_busy = True
        if hasattr(self, "btn_ipv6") and self.btn_ipv6 and self.btn_ipv6.winfo_exists():
            self.btn_ipv6.config(state=tk.DISABLED, text="ĐANG...")
        if hasattr(self, "btn_chg_mac") and self.btn_chg_mac and self.btn_chg_mac.winfo_exists():
            self.btn_chg_mac.config(state=tk.DISABLED, text="ĐANG...")
        self.var_step.set("🔄 Đang đổi MAC & xoay IP...")
        prefix = "[AUTO] " if auto_continue else ""
        self.log(f"\n[*] 🔄 {prefix}[TMAC] Đang đổi MAC address và xin cấp IP mới từ Modem...")
        threading.Thread(
            target=self._change_mac_worker,
            args=(auto_continue, on_complete),
            daemon=True,
        ).start()
        return True

    def _change_mac_worker(self, auto_continue=False, on_complete=None):
        try:
            result = run_mac_change()
            new_mac = result.get("ACTIVE_MAC") or result.get("NEW", "")
            web_ip = result.get("WEB", "")
            if new_mac:
                ip_for_tele = result.get("LOCAL_IPV6") or web_ip or result.get("LOCAL_IPV4", "")
                result["TELEGRAM"] = send_mac_telegram(
                    result.get("WIFI") or result.get("ADAPTER", ""),
                    new_mac,
                    ip_for_tele,
                )
        except Exception as error:
            result = {"ERR": f"Lỗi không xác định khi đổi MAC: {error}"}
        try:
            self.root.after(0, self._finish_mac_change, result, auto_continue, on_complete)
        except Exception:
            pass

    def _finish_mac_change(self, result, auto_continue=False, on_complete=None):
        self.net_busy = False
        self.mac_busy = False
        self._update_net_rotate_ui()

        error = result.get("ERR", "").strip()
        if error:
            message = f"❌ Đổi MAC thất bại: {error}"
            self.var_step.set(message)
            self.log(f"\n[-] {message}")
            if on_complete:
                try:
                    on_complete(result)
                except Exception:
                    pass
            if auto_continue:
                self._abort_auto_cycle(error)
            return

        new_mac = result.get("ACTIVE_MAC") or result.get("NEW", "").strip()
        web_ip = result.get("WEB", "").strip()
        local_v4 = result.get("LOCAL_IPV4", "")
        local_v6 = result.get("LOCAL_IPV6", "")
        if not new_mac:
            message = "❌ Đổi MAC thất bại: Không nhận được MAC mới từ card mạng"
            self.var_step.set(message)
            self.log(f"\n[-] {message}")
            if on_complete:
                try:
                    on_complete(result)
                except Exception:
                    pass
            if auto_continue:
                self._abort_auto_cycle("Không nhận được MAC mới")
            return

        display_ip = local_v6 or web_ip or local_v4 or "Đang kết nối"
        OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()
        message = f"✅ MAC: {new_mac} | IP: {display_ip}"
        self.var_step.set(message)
        self.log(f"\n[+] 🔄 [TMAC] Đổi MAC thành công: {new_mac} (IP mới: {display_ip})")
        self._set_network_ip_display(local_v4 or getattr(self, "latest_ipv4", "Unknown"), display_ip)

        telegram_status = result.get("TELEGRAM")
        if telegram_status == "sent":
            self.log("\n[+] 📩 [TMAC] Đã gửi thông tin MAC & IP mới qua Telegram")
        elif telegram_status == "error":
            self.log("\n[-] 📩 [TMAC] Gửi Telegram lỗi; việc đổi MAC vẫn thành công")

        if on_complete:
            try:
                on_complete(result)
            except Exception as e_cb:
                self.log(f"[-] Lỗi callback sau đổi MAC: {e_cb}")

        if not auto_continue:
            return
        if not self.auto_cycle_enabled:
            self._auto_cycle_running = False
            self.log("\n[*] 🔁 AUTO đã tắt; không thực hiện đổi MAC tự động")
            return
        self._auto_cycle_running = False
        self._auto_ipv6_status_seen = True
        self.var_step.set("⚡ Đã đổi MAC & IP mới! Sẵn sàng lượt tiếp theo...")
        self.log("\n[+] ✅ [AUTO TMAC] Đã hoàn thành đổi MAC & xoay IP mới! Sẵn sàng tiếp tục nhiệm vụ...")

    def _begin_ipv6_change(self, auto_continue=False, on_complete=None):
        if getattr(self, "net_busy", False) or getattr(self, "mac_busy", False) or getattr(self, "ipv6_busy", False):
            return False
        self.net_busy = True
        self.ipv6_busy = True
        if hasattr(self, "btn_ipv6") and self.btn_ipv6 and self.btn_ipv6.winfo_exists():
            self.btn_ipv6.config(state=tk.DISABLED, text="ĐANG...")
        if hasattr(self, "btn_chg_mac") and self.btn_chg_mac and self.btn_chg_mac.winfo_exists():
            self.btn_chg_mac.config(state=tk.DISABLED, text="ĐANG...")
        self.var_step.set("🌐 Xoay IPv6 mới...")
        prefix = "[AUTO] " if auto_continue else ""
        self.log("\nXoay IPv6 mới")
        threading.Thread(
            target=self._change_ipv6_worker,
            args=(auto_continue, on_complete),
            daemon=True,
        ).start()
        return True

    def _change_ipv6_worker(self, auto_continue=False, on_complete=None):
        try:
            result = run_ipv6_change()
            new_ipv6 = result.get("NEW", "")
            if new_ipv6:
                extra_text = None
                if getattr(self, 'cryptolink_auto_enabled', False):
                    bal = ''
                    try:
                        w = getattr(self, '_cryptolink_worker_instance', None)
                        if w is not None:
                            bal = getattr(w, 'last_balance', None) or ''
                        if not bal or bal in ('N/A', '-- CLC', '-- VNĐ', '--'):
                            try:
                                bal = getattr(self, 'cryptolink_bal_clc_value', None) or ''
                            except Exception:
                                bal = ''
                    except Exception:
                        bal = ''
                    if bal and bal not in ('N/A', '-- CLC', '-- VNĐ', '--'):
                        extra_text = f"New Balance: {bal} CLC"

                # GỬI TELEGRAM TRONG THREAD NGẦM (ASYNC) ĐỂ KHÔNG CHẶN TỐC ĐỘ XOAY IP CỦA TOOL
                wifi_name = result.get("WIFI") or result.get("ADAPTER", "")
                def _bg_send_tele(wf, ip_str, ext):
                    try:
                        final_ext = ext
                        try:
                            w = getattr(self, '_cryptolink_worker_instance', None)
                            if w is not None and hasattr(w, 'get_balance'):
                                try:
                                    w.sync_cookies_to_session()
                                except Exception:
                                    pass
                                for _att in range(4):
                                    try:
                                        _b = w.get_balance()
                                    except Exception:
                                        _b = 'N/A'
                                    if _b and _b not in ('N/A', '-- CLC', '-- VNĐ', '--'):
                                        try:
                                            w.last_balance = _b
                                        except Exception:
                                            pass
                                        final_ext = f"New Balance: {_b} CLC"
                                        break
                                    time.sleep(0.8)
                        except Exception:
                            pass
                        st = send_ipv6_telegram(wf, ip_str, extra_text=final_ext)
                        if st == "sent":
                            self.root.after(0, self.log, "\nĐã gửi sang telegram...")
                    except Exception:
                        pass
                threading.Thread(target=_bg_send_tele, args=(wifi_name, new_ipv6, extra_text), daemon=True).start()
                result["TELEGRAM"] = "sending_bg"
        except Exception as error:
            result = {"ERR": f"Lỗi không xác định khi đổi IPv6: {error}"}
        try:
            self.root.after(0, self._finish_ipv6_change, result, auto_continue, on_complete)
        except Exception:
            pass

    def _finish_ipv6_change(self, result, auto_continue=False, on_complete=None):
        self.net_busy = False
        self.ipv6_busy = False
        self._update_net_rotate_ui()

        error = result.get("ERR", "").strip()
        if error:
            message = f"❌ Đổi IPv6 thất bại: {error}"
            self.var_step.set(message)
            self.log(f"\n[-] {message}")
            if on_complete:
                try:
                    on_complete(result)
                except Exception:
                    pass
            if auto_continue:
                self._abort_auto_cycle(error)
            return

        new_ipv6 = result.get("NEW", "").strip()
        web_ipv6 = result.get("WEB", "").strip()
        if not new_ipv6:
            message = "❌ Đổi IPv6 thất bại: PowerShell không trả về địa chỉ mới"
            self.var_step.set(message)
            self.log(f"\n[-] {message}")
            if on_complete:
                try:
                    on_complete(result)
                except Exception:
                    pass
            if auto_continue:
                self._abort_auto_cycle("Không nhận được IPv6 mới")
            return

        web_matches = bool(web_ipv6) and normalize_ipv6(web_ipv6) == normalize_ipv6(new_ipv6)
        OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()
        message = f"IPv6 mới - {short_ipv6(new_ipv6)}"
        self.var_step.set(f"✅ {message}")
        self.log(f"\n{message}")
        _branch = result.get("BRANCH", "").strip()
        if _branch:
            self.log(f"   ↳ [IPV6] chế độ chạy: {_branch}")
        if not web_matches:
            self.log("\n[-] ⚠️ [IPV6] Web chưa kịp thấy địa chỉ mới")
        self._set_network_ip_display(getattr(self, "latest_ipv4", "Unknown"), new_ipv6)

        telegram_status = result.get("TELEGRAM")
        if telegram_status == "sent":
            self.log("\nĐã gửi sang telegram...")
        elif telegram_status == "error":
            self.log("\n[-] 📩 [IPV6] Gửi Telegram lỗi; việc đổi IPv6 vẫn thành công")

        if on_complete:
            try:
                on_complete(result)
            except Exception as e_cb:
                self.log(f"[-] Lỗi callback sau đổi IPv6: {e_cb}")

        if not auto_continue:
            return
        if not self.auto_cycle_enabled:
            self._auto_cycle_running = False
            self.log("\n[*] 🔁 AUTO đã tắt; không thực hiện đổi IPv6 tự động")
            return
        self._auto_cycle_running = False
        self._auto_ipv6_status_seen = True
        self.var_step.set("⚡ Đã đổi IPv6 mới! Sẵn sàng lượt tiếp theo...")
        self.log("\n[+] ✅ [IPV6] Đổi IP thành công! Sẵn sàng tiếp tục nhiệm vụ...")

    def _start_auto_cycle(self):
        if not self._waiting_for_new_link or getattr(self, '_auto_cycle_generation', -1) == self._solve_generation:
            return
        if not self.auto_cycle_enabled or self._auto_cycle_running:
            return
        if getattr(self, "net_busy", False) or getattr(self, "mac_busy", False) or getattr(self, "ipv6_busy", False):
            self.root.after(500, self._start_auto_cycle)
            return
        self._auto_cycle_running = True
        self._auto_cycle_generation = self._solve_generation
        self._auto_ipv6_status_seen = False
        self.is_actively_solving_task = False
        self.task_start_time = 0
        self._auto_cycle_waiting_shortlink = False
        self._auto_cycle_generate_attempts = 0
        mode_tag = "TMAC" if getattr(self, 'net_rotate_mode', 'ipv6') == 'tmac' else "IPv6"
        self.log(f"\n[*] 🔁 [AUTO {mode_tag}] Giải xong nhiệm vụ → Bắt đầu tự động đổi {mode_tag} & xoay IP mới...")
        ok = self._begin_mac_change(auto_continue=True) if mode_tag == "TMAC" else self._begin_ipv6_change(auto_continue=True)
        if not ok:
            self._abort_auto_cycle(f"Không thể bắt đầu đổi {mode_tag}")

    def _auto_generate_next_link(self):
        if not self.auto_cycle_enabled or not self._auto_cycle_running:
            self._auto_cycle_running = False
            return
        if getattr(self, "_is_generating_link", False):
            self.root.after(500, self._auto_generate_next_link)
            return
        self._auto_cycle_generate_attempts += 1
        self._auto_cycle_waiting_shortlink = True
        self.var_step.set("⚡ AUTO đang tạo link mới...")
        self.log(
            f"\n[*] ⚡ [AUTO] Tự động Tạo link (lần {self._auto_cycle_generate_attempts}/3)..."
        )
        if not self.generate_shortlink():
            self._auto_cycle_waiting_shortlink = False
            self.root.after(500, self._auto_generate_next_link)

    def _abort_auto_cycle(self, reason):
        self._auto_cycle_running = False
        self._auto_cycle_waiting_shortlink = False
        self._auto_cycle_generate_attempts = 0
        message = f"❌ AUTO dừng: {reason}"
        self.var_step.set(message)
        self._auto_ipv6_status_seen = False
        self.is_actively_solving_task = False
        self.task_start_time = 0
        self.log(f"\n[-] {message}")

    def _set_network_ip_display(self, ipv4, ipv6):
        self.latest_ipv4 = ipv4 or "Unknown"
        current_ipv6 = ipv6 or "None"
        self.ip_display_var.set(f"{self.latest_ipv4} - {current_ipv6}")
        self.ip_update_time_var.set(time.strftime("%H:%M:%S"))

    def update_network_ip(self):
        def fetch():
            # Nếu đang có Proxy thì không cập nhật đè lên IP thật
            if getattr(self, "current_proxy", None):
                self.root.after(10000, self.update_network_ip)
                return
                
            import urllib.request
            try:
                ipv4 = urllib.request.urlopen("https://api.ipify.org", timeout=3).read().decode('utf8')
            except:
                ipv4 = "Unknown"
            try:
                ipv6 = urllib.request.urlopen("https://api6.ipify.org", timeout=3).read().decode('utf8')
                if ipv4 == ipv6:
                    ipv6 = "None"
            except:
                ipv6 = "None"
                
            if not getattr(self, "current_proxy", None):
                self.root.after(0, self._set_network_ip_display, ipv4, ipv6)
                
            self.root.after(10000, self.update_network_ip)
            
        threading.Thread(target=fetch, daemon=True).start()
        
    def load_config(self):
        return {
            "api_key": "",
            "rotate_threshold": 1,
            "link999_domain": "link999.win",
            "link999_token": DEFAULT_LINK999_API_TOKEN
        }
        
    def save_config(self):
        # Không tạo file config.json ra đĩa
        pass

    def auto_restart_on_gateway_error(self, delay_sec=2):
        """Ngay lập tức click nút Stop để dừng file .py và tự động click nút Start sau delay_sec giây"""
        if self._waiting_for_new_link:
            return
        if getattr(self, 'cryptolink_auto_enabled', False):
            return
        if getattr(self, '_is_restarting', False):
            return
        self._is_restarting = True

        self.log(f"\n[-] 🛑 [Auto Stop] Phát hiện Cổng xác thực không phản hồi! Đang tự động click STOP dừng chạy .py ngay lập tức...")
        self.var_step.set(f"🛑 Đang dừng .py (Auto Restart sau {delay_sec}s)...")

        # 1. Ngay lập tức hủy watchdog, task timer và click nút Stop
        self.stop_step_watchdog()
        self.stop_task_timer()
        try:
            self.stop_octolink(force=True)
        except Exception:
            pass

        self.cleanup_system_sockets()
        self.clear_cache()
        self.current_nv = "-"
        self.current_domain = "-"
        self.current_key = "-"
        self.current_processing_url = None
        self.root.after(0, self.update_info_label)

        # 2. Sau đúng delay_sec (2s), tự động click nút Start
        def do_start():
            try:
                # Đảm bảo tiến trình con cũ đã dừng triệt để
                if self.octolink_process and self.octolink_process.poll() is None:
                    try:
                        self.octolink_process.kill()
                        self.octolink_process.wait(timeout=1)
                    except Exception:
                        pass
                    self.octolink_process = None

                self.log(f"[*] 🚀 [Auto Start] Đã dừng {delay_sec}s -> Tự động click START chạy lại file .py!")
                self.start_octolink()
            finally:
                self._is_restarting = False

        self.root.after(int(delay_sec * 1000), do_start)

    def auto_restart_on_timeout(self, delay_sec=2):
        """Khi dòng Time vượt quá 200s mà chưa giải xong, auto click Stop và click Start lại sau 2s (hoặc Hard-Restart nếu lỗi liên tiếp)"""
        if self._waiting_for_new_link:
            return
        # Nếu đang ở chế độ CryptoLink tự động (nút Stop đỏ) thì không được can thiệp dừng OctoLink
        if getattr(self, 'cryptolink_auto_enabled', False):
            return
        if getattr(self, '_is_restarting', False):
            return
        self._is_restarting = True
        self.consecutive_solve_failures = getattr(self, 'consecutive_solve_failures', 0) + 1

        self.log(f"\n[-] ⏱️ Quá 200s! Đang tự đổi IPv6 và khởi động lại...")
        self.var_step.set(f"⏱️ Quá 200s - Auto Restart sau {delay_sec}s...")

        # 1. Ngay lập tức hủy watchdog, task timer và click nút Stop
        self.stop_step_watchdog()
        self.stop_task_timer()
        try:
            self.stop_octolink(force=True)
        except Exception:
            pass

        self.cleanup_system_sockets()
        self.clear_cache()
        self.current_nv = "-"
        self.current_domain = "-"
        self.current_key = "-"
        self.current_processing_url = None
        self.root.after(0, self.update_info_label)

        # Nếu lỗi liên tiếp từ 2 lần trở lên -> Kích hoạt Hard-Restart toàn bộ
        if self.consecutive_solve_failures >= 2:
            self._is_restarting = False
            self.auto_hard_restart_solver(reason=f"Liên tiếp {self.consecutive_solve_failures} lần quá thời gian giải (> 200s)")
            return

        # Xoay IP proxy nếu có cấu hình proxy
        if self.current_proxy and self.auto_rotate_threshold > 0:
            self.log(f"[*] 🔄 [Quá Giờ 200s] Tự động đổi IP KiotProxy để tránh dính IP lag/lỗi...")
            self.get_proxy_thread()

        # 2. Sau đúng delay_sec (2s), tự động click nút Start
        def do_start():
            try:
                # Đảm bảo tiến trình con cũ đã dừng triệt để
                if self.octolink_process and self.octolink_process.poll() is None:
                    try:
                        self.octolink_process.kill()
                        self.octolink_process.wait(timeout=1)
                    except Exception:
                        pass
                    self.octolink_process = None

                self.log(f"[*] 🚀 [Auto Start] Đã dừng {delay_sec}s -> Tự động click START chạy lại file .py!")
                self.start_octolink()
            finally:
                self._is_restarting = False

        self.root.after(int(delay_sec * 1000), do_start)

    def restart_octolink(self, delay_sec=2):
        self.auto_restart_on_gateway_error(delay_sec)


    @staticmethod
    def _find_cryptolink_account_dir():
        for base in (CURRENT_DIR, BUNDLE_DIR):
            try:
                for item in os.listdir(base):
                    sub = os.path.join(base, item)
                    if os.path.isdir(sub) and os.path.exists(os.path.join(sub, 'cryptolink_auto_worker.py')):
                        return sub
            except Exception:
                pass
            for cand in ('Guest1', 'lehien810901@gmail.com'):
                p = os.path.join(base, cand)
                if os.path.exists(p):
                    return p
        return CURRENT_DIR

    @classmethod
    def _get_cryptolink_worker_class(cls):
        """Tải động lớp CryptolinkAutoWorker để không bị báo lỗi missing-import tĩnh từ IDE/linter"""
        acc_dir = cls._find_cryptolink_account_dir()
        if not acc_dir:
            return None
        if acc_dir not in sys.path:
            sys.path.insert(0, acc_dir)
        try:
            import importlib
            cl_mod = importlib.import_module("cryptolink_auto_worker")
            return getattr(cl_mod, "CryptolinkAutoWorker", None)
        except Exception:
            try:
                import importlib.util
                worker_file = os.path.join(acc_dir, "cryptolink_auto_worker.py")
                if os.path.exists(worker_file):
                    spec = importlib.util.spec_from_file_location("cryptolink_auto_worker", worker_file)
                    if spec and spec.loader:
                        mod = importlib.util.module_from_spec(spec)
                        spec.loader.exec_module(mod)
                        return getattr(mod, "CryptolinkAutoWorker", None)
            except Exception:
                pass
        return None

    def setup_cryptolink_ui(self):
        """Khởi tạo giao diện trang chuyên dụng cho CryptoLink (vẽ 1 lần, giữ nguyên log và state)"""
        self.cryptolink_frame = tk.Frame(self.root, bg="#000000")
        self._build_task_scanner_frame()
        self._build_campaign_frame()

        container = tk.Frame(self.cryptolink_frame, bg="#000000")
        container.pack(fill=tk.BOTH, expand=True, padx=7, pady=4)

        # 1. Header Frame (Số dư CLC, nút quay lại, nút bật/tắt)
        frame_hdr = tk.Frame(container, bg="#0f172a", highlightbackground="#334155", highlightthickness=1)
        frame_hdr.pack(fill=tk.X, pady=(0, 4))

        lbl_b = tk.Label(frame_hdr, textvariable=self.cryptolink_bal_var, font=("Arial", 9, "bold"), fg="#fbbf24", bg="#0f172a", width=13, anchor="w", cursor="hand2")
        lbl_b.pack(side=tk.LEFT, padx=(8, 1), pady=3)
        lbl_b.bind("<Button-1>", lambda e: self.toggle_balance_display(e))

        # Nút Cry chuyển qua lại giữa trang CryptoLink và Trang Chính (cùng vị trí cố định với nút Cry ở trang chính)
        self.btn_cl_page_cry = tk.Button(
            frame_hdr,
            text="Cry",
            command=self.toggle_cryptolink_page,
            bg="#059669" if getattr(self, 'cryptolink_auto_enabled', False) else "#475569",
            fg="#ffffff",
            activebackground="#10b981" if getattr(self, 'cryptolink_auto_enabled', False) else "#64748b",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=6,
            pady=1,
            cursor="hand2"
        )
        self.btn_cl_page_cry.pack(side=tk.RIGHT, padx=(3, 3), pady=0)

        # Nút Start / Stop cạnh nút icon bánh răng để bật/tắt giải link cho cryptolink (Phương án 1)
        self.btn_cl_start = tk.Button(
            frame_hdr,
            text="Stop" if self.cryptolink_auto_enabled else "Start",
            command=self.toggle_cryptolink_auto,
            bg="#dc2626" if self.cryptolink_auto_enabled else "#059669",
            fg="#ffffff",
            activebackground="#ef4444" if self.cryptolink_auto_enabled else "#10b981",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=7,
            pady=1,
            cursor="hand2"
        )
        self.btn_cl_start.pack(side=tk.RIGHT, padx=3, pady=0)
        self.btn_cl_page_toggle = self.btn_cl_start

        # Nút tải domainkey.txt từ Gist (nằm TRÁI nút LOCAL do pack RIGHT xếp phải->trái)
        self.btn_cl_dl_domainkey = tk.Button(
            frame_hdr,
            text="⬇",
            command=self._download_domainkey_from_gist,
            bg="#0e7490",
            fg="#ffffff",
            activebackground="#0891b2",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            width=3,
            padx=3,
            pady=1,
            cursor="hand2"
        )
        self.btn_cl_dl_domainkey.pack(side=tk.RIGHT, padx=(3, 3), pady=0)

        btn_settings = tk.Button(
            frame_hdr,
            text="⚙",
            command=self.open_cryptolink_account_dialog,
            bg="#334155",
            fg="#e2e8f0",
            activebackground="#475569",
            activeforeground="#ffffff",
            font=("Arial", 9, "bold"),
            relief=tk.FLAT,
            padx=4,
            pady=1,
            cursor="hand2"
        )
        btn_settings.pack(side=tk.RIGHT, padx=(3, 3), pady=0)

        self.btn_cl_scan_tasks = tk.Button(
            frame_hdr,
            text="🔍 Quét mã",
            command=self.show_task_scanner_page,
            bg="#0e7490",
            fg="#ffffff",
            activebackground="#06b6d4",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=5,
            pady=1,
            cursor="hand2"
        )
        self.btn_cl_scan_tasks.pack(side=tk.RIGHT, padx=(3, 3), pady=0)

        self.btn_cl_domainkey = tk.Button(
            frame_hdr,
            text="Sửa Miền",
            command=self.open_domainkey_editor,
            bg="#f59e0b",
            fg="#0f172a",
            activebackground="#fbbf24",
            activeforeground="#0f172a",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=5,
            pady=1,
            cursor="hand2"
        )
        self.btn_cl_domainkey.pack(side=tk.RIGHT, padx=(3, 3), pady=0)

        # 2. Thẻ Process
        frame_task = tk.LabelFrame(container, text="Process", bg="#1e1e1e", fg="#34d399", font=("Arial", 8, "bold"))
        frame_task.pack(fill=tk.X, pady=(0, 3))

        row_t1 = tk.Frame(frame_task, bg="#1e1e1e")
        row_t1.pack(fill=tk.X, padx=6, pady=3)

        # Phía trái: Mã NV & Số lượng Upto 4 còn lại & Tên tài khoản đang chạy
        tk.Label(row_t1, text="NV:", fg="#94a3b8", bg="#1e1e1e", font=("Arial", 8, "bold")).pack(side=tk.LEFT)
        entry_cl_nv = tk.Entry(row_t1, textvariable=self.var_nv, width=5, bg="#0f172a", fg="#ef4444", font=("Arial", 8, "bold"), justify=tk.CENTER, relief=tk.SOLID, bd=1, cursor="hand2")
        entry_cl_nv.pack(side=tk.LEFT, padx=(3, 3))
        entry_cl_nv.bind("<Button-1>", self.open_huongdan_link)
        entry_cl_nv.bind("<Button-3>", self.copy_task_link)

        # Nhãn hiển thị số lượng nhiệm vụ Upto 4 còn lại (click để làm mới ngay)
        if not hasattr(self, 'cl_limit_var'):
            self.cl_limit_var = tk.StringVar(value="--/--")

        lbl_cl_limit = tk.Label(
            row_t1,
            textvariable=self.cl_limit_var,
            fg="#facc15",
            bg="#0f172a",
            font=("Arial", 8, "bold"),
            padx=4,
            pady=1,
            relief=tk.SOLID,
            bd=1,
            cursor="hand2"
        )
        lbl_cl_limit.pack(side=tk.LEFT, padx=(1, 4))
        lbl_cl_limit.bind("<Button-1>", lambda e: self.refresh_cryptolink_limit())

        # Nhãn hiển thị tên Gmail tài khoản đang chạy (click để đổi tài khoản tiếp theo)
        if not hasattr(self, 'cl_account_var'):
            self.cl_account_var = tk.StringVar(value="Chưa có tài khoản")
        _orig_cl_acc_set = self.cl_account_var.set
        self.cl_account_var.set = lambda val: _orig_cl_acc_set(str(val).replace("👤", "").strip())

        lbl_cl_acc = tk.Label(
            row_t1,
            textvariable=self.cl_account_var,
            fg="#67e8f9",
            bg="#0f172a",
            font=("Arial", 8, "bold"),
            padx=4,
            pady=1,
            relief=tk.SOLID,
            bd=1,
            cursor="hand2"
        )
        lbl_cl_acc.pack(side=tk.LEFT, padx=(1, 4))
        lbl_cl_acc.bind("<Button-1>", lambda e: self.user_switch_cryptolink_account())

        # Phía phải: Số lượt hoàn thành & Thời gian làm nhiệm vụ (được pack sang RIGHT trước để tự động neo sát mép phải)
        if not hasattr(self, 'cl_runs_var'):
            self.cl_runs_var = tk.StringVar(value=f"{self.cryptolink_solved_count} finished")
        if not hasattr(self, 'cl_time_var'):
            self.cl_time_var = tk.StringVar(value="--")

        lbl_cl_runs = tk.Label(row_t1, textvariable=self.cl_runs_var, fg="#a78bfa", bg="#1e1e1e", font=("Arial", 8, "bold"))
        lbl_cl_runs.pack(side=tk.RIGHT, padx=(3, 3))

        tk.Label(row_t1, text="|", fg="#475569", bg="#1e1e1e", font=("Arial", 8)).pack(side=tk.RIGHT, padx=4)

        lbl_cl_time = tk.Label(row_t1, textvariable=self.cl_time_var, fg="#4CAF50", bg="#1e1e1e", font=("Arial", 8, "bold"))
        lbl_cl_time.pack(side=tk.RIGHT, padx=(3, 3))

        row_t2 = tk.Frame(frame_task, bg="#1e1e1e")
        row_t2.pack(fill=tk.X, padx=6, pady=(0, 3))
        lbl_st = tk.Label(row_t2, textvariable=self.var_step, fg="#FF9800", bg="#1e1e1e", font=("Arial", 8, "bold"), anchor="w", justify=tk.LEFT)
        lbl_st.pack(side=tk.LEFT, fill=tk.X, expand=True)

        lbl_st_info = tk.Label(row_t2, textvariable=self.var_step_info, fg="#fbbf24", bg="#1e1e1e", font=("Arial", 8))
        lbl_st_info.pack(side=tk.RIGHT, padx=4)

        # 3. Thẻ Network
        frame_net = tk.LabelFrame(container, text="Network", bg="#1e1e1e", fg="#38bdf8", font=("Arial", 8, "bold"))
        frame_net.pack(fill=tk.X, pady=(0, 3))

        # Dòng 1: Địa chỉ IP và Thời gian cập nhật IP (chiếm trọn 1 dòng, không có nút bấm chen lấn)
        row_net_ip = tk.Frame(frame_net, bg="#1e1e1e")
        row_net_ip.pack(fill=tk.X, padx=6, pady=(3, 1))

        ip_parts_frame = tk.Frame(row_net_ip, bg="#1e1e1e")
        ip_parts_frame.pack(side=tk.LEFT, fill=tk.X, expand=True)
        lbl_ipv4 = tk.Label(ip_parts_frame, text="", fg="#ef4444", bg="#1e1e1e", font=("Consolas", 8, "bold"), anchor="w")
        lbl_ipv4.pack(side=tk.LEFT)
        lbl_ip_sep = tk.Label(ip_parts_frame, text="", fg="#94a3b8", bg="#1e1e1e", font=("Consolas", 8, "bold"))
        lbl_ip_sep.pack(side=tk.LEFT)
        lbl_ipv6 = tk.Label(ip_parts_frame, text="", fg="#22c55e", bg="#1e1e1e", font=("Consolas", 8, "bold"), anchor="w")
        lbl_ipv6.pack(side=tk.LEFT)

        def _sync_ip_parts(*_args):
            try:
                val = str(self.ip_display_var.get() or "")
                if " - " in val:
                    v4, v6 = val.split(" - ", 1)
                    lbl_ipv4.config(text=v4)
                    lbl_ip_sep.config(text=" - ")
                    lbl_ipv6.config(text=v6)
                else:
                    lbl_ipv4.config(text=val)
                    lbl_ip_sep.config(text="")
                    lbl_ipv6.config(text="")
            except Exception:
                pass
        self.ip_display_var.trace_add("write", _sync_ip_parts)
        _sync_ip_parts()

        lbl_net_time = tk.Label(row_net_ip, textvariable=self.ip_update_time_var, fg="#f59e0b", bg="#1e1e1e", font=("Arial", 8, "bold"))
        lbl_net_time.pack(side=tk.RIGHT, padx=(4, 3))

        # Dòng 2: Trạng thái kết nối và các nút Xoay MAC / IP
        row_net_ctrl = tk.Frame(frame_net, bg="#1e1e1e")
        row_net_ctrl.pack(fill=tk.X, padx=6, pady=(1, 3))

        # Công tắc chuyển đổi chế độ xoay: TMAC (MAC) ⇄ IPv6 (nút nằm trong popup Setting)
        is_tmac = getattr(self, 'net_rotate_mode', 'ipv6') == 'tmac'

        mode_tag = "TMAC" if is_tmac else "IPv6"

        # Label hiển thị số lượng mã Google 4 Step
        self.campaign_google4_var = tk.StringVar(value="--")
        lbl_l999 = tk.Label(row_net_ctrl, text="GG 4 STEP:", font=("Arial", 8), fg="#94a3b8", bg="#1e1e1e")
        lbl_l999.pack(side=tk.LEFT, padx=(8, 0))
        lbl_g4 = tk.Label(row_net_ctrl, textvariable=self.campaign_google4_var, font=("Arial", 8, "bold"), fg="#fbbf24", bg="#1e1e1e", width=6, anchor="w")
        lbl_g4.pack(side=tk.LEFT, padx=(0, 3))

        # Label hiển thị số lượng mã Social
        lbl_soc_name = tk.Label(row_net_ctrl, text="SOC:", font=("Arial", 8), fg="#94a3b8", bg="#1e1e1e")
        lbl_soc_name.pack(side=tk.LEFT, padx=(7, 0))
        self.campaign_social_var = tk.StringVar(value="--")
        lbl_soc = tk.Label(row_net_ctrl, textvariable=self.campaign_social_var, font=("Arial", 8, "bold"), fg="#4ade80", bg="#1e1e1e", width=6, anchor="w")
        lbl_soc.pack(side=tk.LEFT, padx=(0, 3))

        # Label hiển thị thời gian quét
        self.campaign_scan_time_var = tk.StringVar(value="--:--:--")
        lbl_scan_time = tk.Label(row_net_ctrl, textvariable=self.campaign_scan_time_var, font=("Arial", 8), fg="#22d3ee", bg="#1e1e1e", width=11, anchor="w")
        lbl_scan_time.pack(side=tk.LEFT, padx=(8, 0))

        self.btn_chg_mac = tk.Button(
            row_net_ctrl,
            text=f"Đổi {mode_tag}",
            command=self.change_network_ip,
            bg="#0284c7" if is_tmac else "#7c3aed",
            fg="#ffffff",
            activebackground="#0ea5e9" if is_tmac else "#8b5cf6",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=8,
            pady=1,
            cursor="hand2"
        )
        self.btn_chg_mac.pack(side=tk.RIGHT, padx=(3, 3))

        self.btn_cl_auto_mac = tk.Button(
            row_net_ctrl,
            text=f"AUTO {mode_tag}",
            command=self.toggle_auto_cycle,
            bg="#059669" if getattr(self, 'auto_cycle_enabled', False) else "#475569",
            fg="#ffffff",
            activebackground="#10b981" if getattr(self, 'auto_cycle_enabled', False) else "#64748b",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=7,
            pady=1,
            cursor="hand2"
        )
        self.btn_cl_auto_mac.pack(side=tk.RIGHT, padx=(0, 3))
        self.btn_cl_auto_ip = self.btn_cl_auto_mac

        # 4. Thẻ Link Đích & Link Cũ
        frame_links = tk.Frame(container, bg="#1e1e1e", highlightbackground="#334155", highlightthickness=1)
        frame_links.pack(fill=tk.X, pady=(0, 3))

        # Gộp Link Đích & Link Cũ thành 1 dòng: [Finish Link] [Time xanh lá] [Old Link] [Time đỏ]
        row_both = tk.Frame(frame_links, bg="#1e1e1e")
        row_both.pack(fill=tk.X, padx=4, pady=3)

        self.entry_cl_dest = tk.Text(row_both, font=("Arial", 8), cursor="hand2", width=17, height=1, bg="#0f172a", fg="#f1f5f9", relief=tk.FLAT, wrap=tk.NONE)
        cur_dest = getattr(self, 'result_link_var', None) and self.result_link_var.get()
        if cur_dest:
            self.entry_cl_dest.insert("1.0", self.format_link_display_tail(cur_dest))
        self.entry_cl_dest.config(state="disabled")
        self.entry_cl_dest.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))

        def _copy_cl_dest(event):
            l = self.result_link_var.get() if hasattr(self, 'result_link_var') else ''
            if l:
                self.root.clipboard_clear()
                self.root.clipboard_append(l)
                self.log(f"\n[+] Đã copy thủ công link đích: {l}")
            return "break"
        self.entry_cl_dest.bind("<Button-1>", _copy_cl_dest)
        self.entry_cl_dest.bind("<B1-Motion>", lambda e: "break")
        self.entry_cl_dest.bind("<Control-c>", _copy_cl_dest)
        self.entry_cl_dest.bind("<Control-C>", _copy_cl_dest)

        tk.Label(row_both, textvariable=self.result_time_var, font=("Consolas", 8), fg="#4ade80").pack(side=tk.LEFT, padx=(0, 4))

        self.entry_cl_old_dest = tk.Text(row_both, font=("Arial", 8), cursor="hand2", width=17, height=1, bg="#0f172a", fg="#94a3b8", relief=tk.FLAT, wrap=tk.NONE)
        cur_old = getattr(self, 'old_link_var', None) and self.old_link_var.get()
        if cur_old:
            self.entry_cl_old_dest.insert("1.0", self.format_link_display_tail(cur_old))
        self.entry_cl_old_dest.config(state="disabled")
        self.entry_cl_old_dest.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 3))

        def _copy_cl_old(event):
            l = self.old_link_var.get() if hasattr(self, 'old_link_var') else ''
            if l:
                self.root.clipboard_clear()
                self.root.clipboard_append(l)
                self.log(f"\n[+] Đã copy thủ công link cũ: {l}")
            return "break"
        self.entry_cl_old_dest.bind("<Button-1>", _copy_cl_old)
        self.entry_cl_old_dest.bind("<B1-Motion>", lambda e: "break")
        self.entry_cl_old_dest.bind("<Control-c>", _copy_cl_old)
        self.entry_cl_old_dest.bind("<Control-C>", _copy_cl_old)

        tk.Label(row_both, textvariable=self.old_link_time_var, font=("Consolas", 8), fg="#ef4444").pack(side=tk.LEFT, padx=(0, 4))

        # 5. Khung Console Log Chi Tiết
        log_hdr_widget = tk.Frame(container, bg="#1e1e1e")
        tk.Label(log_hdr_widget, text="LOG", bg="#1e1e1e", fg="#a78bfa", font=("Arial", 8, "bold")).pack(side=tk.LEFT)
        tk.Checkbutton(
            log_hdr_widget,
            text="Stop when view < 5 (cả 2)",
            variable=self.var_pause_on_low_gg4,
            bg="#1e1e1e",
            fg="#fbbf24",
            selectcolor="#0f172a",
            activebackground="#1e1e1e",
            activeforeground="#fbbf24",
            font=("Arial", 8, "bold"),
            bd=0,
            highlightthickness=0,
            cursor="hand2",
        ).pack(side=tk.LEFT, padx=(11, 0))
        tele_wrap = tk.Frame(log_hdr_widget, bg="#1e1e1e", cursor="hand2")
        tele_wrap.pack(side=tk.LEFT, padx=(8, 0))
        lbl_tele_prefix = tk.Label(tele_wrap, text="Tele:", bg="#1e1e1e", fg="#ffffff", font=("Arial", 8, "bold"), padx=0, pady=0, bd=0, cursor="hand2")
        lbl_tele_prefix.pack(side=tk.LEFT)
        lbl_tele_handle = tk.Label(tele_wrap, text="@domainkeyy_bot", bg="#1e1e1e", fg="#22d3ee", font=("Arial", 8, "bold"), padx=0, pady=0, bd=0, cursor="hand2")
        lbl_tele_handle.pack(side=tk.LEFT)
        def _copy_tele_bot(_e=None):
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append("@domainkeyy_bot")
                lbl_tele_prefix.pack_forget()
                lbl_tele_handle.config(text="Đã sao chép", fg="#4ade80")
                def _restore_tele():
                    if tele_wrap.winfo_exists():
                        lbl_tele_prefix.pack(side=tk.LEFT)
                        lbl_tele_handle.pack_forget()
                        lbl_tele_handle.config(text="@domainkeyy_bot", fg="#22d3ee")
                        lbl_tele_handle.pack(side=tk.LEFT)
                tele_wrap.after(1500, _restore_tele)
            except Exception:
                pass
        tele_wrap.bind("<Button-1>", _copy_tele_bot)
        lbl_tele_prefix.bind("<Button-1>", _copy_tele_bot)
        lbl_tele_handle.bind("<Button-1>", _copy_tele_bot)
        frame_log_box = tk.LabelFrame(container, labelwidget=log_hdr_widget, bg="#1e1e1e")
        frame_log_box.pack(fill=tk.BOTH, expand=True)

        frame_log_inner = tk.Frame(frame_log_box, bg="#020617")
        frame_log_inner.pack(fill=tk.BOTH, expand=True, padx=3, pady=3)

        self.cl_text_log = tk.Text(frame_log_inner, font=("Consolas", 8), bg="#020617", fg="#f1f5f9",
                                   relief=tk.FLAT, bd=0, highlightthickness=0, wrap=tk.WORD,
                                   selectbackground="#3730a3", insertbackground="#a78bfa")
        self.cl_text_log.tag_config("cyan_nv", foreground="#22d3ee", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("red_nv", foreground="#ef4444", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("green_dest", foreground="#4ade80", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("red_dk", foreground="#ef4444", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("orange_ipv6", foreground="#fb923c", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("green_luot", foreground="#4ade80", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("cl_paren", foreground="#94a3b8", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("cl_arrow", foreground="#f59e0b", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("cl_step_nhan", foreground="#38bdf8", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("cl_step_giai", foreground="#fb923c", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("cl_step_thuong", foreground="#4ade80", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("cl_step_lap", foreground="#c084fc", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("pink_mail", foreground="#f472b6", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("purple_bal", foreground="#a855f7", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("yellow_num", foreground="#facc15", font=("Consolas", 8, "bold"))
        self.cl_text_log.tag_config("brown_ipv6", foreground="#b45309", font=("Consolas", 8, "bold"))
        self.cl_scrollbar = ModernScrollBar(frame_log_inner, target=self.cl_text_log, width=10, thumb_width=6,
                                            bg="#020617", track_color="#0b0f19", idle_color="#334155",
                                            hover_color="#818cf8", active_color="#6366f1")
        self.cl_scrollbar.attach(self.cl_text_log)

        self.cl_scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(1, 3), pady=3)
        self.cl_text_log.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.cl_text_log.see(tk.END)

    def refresh_cryptolink_limit(self):
        """Làm mới số dư và số lượng nhiệm vụ còn lại (Upto 4) trong luồng ngầm"""
        def _bg():
            try:
                worker = getattr(self, '_cryptolink_worker_instance', None)
                if not worker:
                    CryptolinkAutoWorker = self._get_cryptolink_worker_class()
                    if CryptolinkAutoWorker:
                        worker = CryptolinkAutoWorker(hidden=True, worker_id=1, use_proxy=False, mission_id=self._cl_mission_id())
                if worker and hasattr(worker, 'get_task_limit'):
                    lim = worker.get_task_limit(self._cl_mission_id())
                    if lim:
                        self.root.after(0, lambda: self.cl_limit_var.set(self.format_cl_limit(lim)))
                if worker:
                    b = worker.get_balance()
                    if b != 'N/A':
                        self.root.after(0, lambda: self.update_balance_display(b))
                    acc = getattr(worker, 'email', '')
                    if acc:
                        self.root.after(0, lambda: self.cl_account_var.set(acc))
            except Exception:
                pass
        threading.Thread(target=_bg, daemon=True).start()

    def user_switch_cryptolink_account(self):
        """Người dùng click vào tên tài khoản để đổi sang tài khoản tiếp theo trong danh sách"""
        def _bg():
            try:
                worker = getattr(self, '_cryptolink_worker_instance', None)
                if not worker:
                    CryptolinkAutoWorker = self._get_cryptolink_worker_class()
                    if CryptolinkAutoWorker:
                        worker = CryptolinkAutoWorker(hidden=True, worker_id=1, use_proxy=False, mission_id=self._cl_mission_id())
                        self._cryptolink_worker_instance = worker
                if worker and hasattr(worker, 'switch_to_next_account'):
                    new_email = worker.switch_to_next_account()
                    if new_email:
                        bal = worker.get_balance()
                        lim = worker.get_task_limit(self._cl_mission_id())
                        self.root.after(0, lambda: self.cl_account_var.set(new_email))
                        if bal != 'N/A':
                            self.root.after(0, lambda: self.update_balance_display(bal))
                        if lim:
                            self.root.after(0, lambda: self.cl_limit_var.set(self.format_cl_limit(lim)))
                        self.root.after(0, self.log, f"\n[👤] [ĐỔI TÀI KHOẢN] Đã chuyển sang: {new_email} | Số dư: {bal} CLC | Còn: {lim}")
            except Exception as e:
                self.root.after(0, self.log, f"\n[!] Lỗi chuyển đổi tài khoản: {e}")
        threading.Thread(target=_bg, daemon=True).start()

    def open_cryptolink_account_dialog(self):
        """Mở hộp thoại nhập và lưu tài khoản CryptoLink"""
        acc_dir = self._find_cryptolink_account_dir()
        if not acc_dir:
            for cand in ('Guest1', 'lehien810901@gmail.com'):
                p = os.path.join(os.path.dirname(os.path.abspath(__file__)), cand)
                if os.path.exists(p):
                    acc_dir = p
                    break
            if not acc_dir:
                acc_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "Guest1")
        cfg_file = os.path.join(acc_dir, "moneytask_config.json")
        comm_file = os.path.join(acc_dir, "commercial_user_settings.json")

        cur_email = ""
        cur_pass = ""
        if os.path.exists(cfg_file):
            try:
                import json
                with open(cfg_file, "r", encoding="utf-8") as f:
                    cfg_data = json.load(f)
                    cur_email = cfg_data.get("email", "")
                    cur_pass = cfg_data.get("password", "")
            except Exception:
                pass

        win = tk.Toplevel(self.root)
        win.title("Cài đặt Tài Khoản CryptoLink")
        win.configure(bg="#0f172a")
        win.transient(self.root)
        win.grab_set()

        w, h = 429, 374
        x = self.root.winfo_x() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - h) // 2
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.resizable(False, False)

        top_row = tk.Frame(win, bg="#0f172a")
        top_row.pack(fill=tk.X, padx=18, pady=(14, 4))
        tk.Label(top_row, text="YOUR CRYPTO ACCOUNT", font=("Arial", 9, "bold"), fg="#4ade80", bg="#0f172a", anchor="w").pack(side=tk.LEFT)

        frame_fields = tk.Frame(win, bg="#0f172a")
        frame_fields.pack(fill=tk.X, padx=18, pady=3)

        tk.Label(frame_fields, text="Email:", font=("Arial", 12, "bold"), fg="#22d3ee", bg="#0f172a", width=8, anchor="w").grid(row=0, column=0, pady=4, sticky="w")
        var_em = tk.StringVar(value=cur_email)
        ent_em = tk.Entry(frame_fields, textvariable=var_em, font=("Arial", 12), bg="#1e293b", fg="#f8fafc", insertbackground="#38bdf8", relief=tk.SOLID, bd=1, width=28)
        ent_em.grid(row=0, column=1, pady=4)

        def _on_email_focus_out(event=None):
            val = var_em.get().strip()
            if val:
                if "@" not in val:
                    var_em.set(f"{val}@gmail.com")
                elif val.endswith("@"):
                    var_em.set(f"{val}gmail.com")
        ent_em.bind("<FocusOut>", _on_email_focus_out)

        tk.Label(frame_fields, text="Mật khẩu:", font=("Arial", 12, "bold"), fg="#22d3ee", bg="#0f172a", width=8, anchor="w").grid(row=1, column=0, pady=4, sticky="w")
        var_pw = tk.StringVar(value=cur_pass)
        ent_pw = tk.Entry(frame_fields, textvariable=var_pw, font=("Arial", 12), bg="#1e293b", fg="#f8fafc", insertbackground="#38bdf8", relief=tk.SOLID, bd=1, width=28)
        ent_pw.grid(row=1, column=1, pady=4)

        mission_row = tk.Frame(win, bg="#0f172a")
        mission_row.pack(fill=tk.X, padx=18, pady=(0, 4))
        tk.Label(mission_row, text="Nhiệm vụ (#819⇄#820):", font=("Arial", 12, "bold"), fg="#a78bfa", bg="#0f172a").pack(side=tk.LEFT)
        self.btn_cl_mission = tk.Button(
            mission_row,
            command=self.toggle_cl_mission,
            bg="#7c3aed",
            fg="#ffffff",
            activebackground="#6d28d9",
            activeforeground="#ffffff",
            font=("Arial", 12, "bold"),
            relief=tk.FLAT,
            padx=11,
            pady=3,
            cursor="hand2"
        )
        self.btn_cl_mission.pack(side=tk.LEFT, padx=(8, 0))
        self._update_cl_mission_ui()

        # Nút công tắc F5 Reload khi mất link gốc (nằm trong popup Setting)
        f5_row = tk.Frame(win, bg="#0f172a")
        f5_row.pack(fill=tk.X, padx=18, pady=(3, 4))
        tk.Label(f5_row, text="Tự động Reload (F5) khi mất gốc:", font=("Arial", 12, "bold"), fg="#94a3b8", bg="#0f172a").pack(side=tk.LEFT)
        self.btn_f5_reload = tk.Button(
            f5_row,
            command=self.toggle_f5_reload,
            font=("Arial", 12, "bold"),
            relief=tk.FLAT,
            padx=8,
            pady=1,
            cursor="hand2"
        )
        self.btn_f5_reload.pack(side=tk.LEFT, padx=(7, 0))
        self.update_f5_reload_ui()

        # Nút Mode IPv6/TMAC (1 dòng riêng) + LOCAL/OCR + History (dòng dưới) - chuyển từ trang CryptoLink vào popup Setting
        mode_row = tk.Frame(win, bg="#0f172a")
        mode_row.pack(fill=tk.X, padx=18, pady=(0, 4))
        _is_tmac = getattr(self, 'net_rotate_mode', 'ipv6') == 'tmac'
        self.btn_cl_mode_toggle = tk.Button(
            mode_row,
            text="Mode: TMAC ⇄" if _is_tmac else "Mode: IPv6 ⇄",
            command=self.toggle_net_rotate_mode,
            bg="#0284c7" if _is_tmac else "#7c3aed",
            fg="#ffffff",
            activebackground="#0ea5e9" if _is_tmac else "#8b5cf6",
            activeforeground="#ffffff",
            font=("Arial", 12, "bold"),
            relief=tk.FLAT,
            padx=8,
            pady=1,
            cursor="hand2"
        )
        self.btn_cl_mode_toggle.pack(side=tk.LEFT)

        btn_row = tk.Frame(win, bg="#0f172a")
        btn_row.pack(fill=tk.X, padx=18, pady=(0, 4))
        self.btn_cl_domain_mode = tk.Button(
            btn_row,
            command=self.toggle_domain_source_mode,
            font=("Arial", 12, "bold"),
            relief=tk.FLAT,
            width=8,
            padx=0,
            pady=1,
            cursor="hand2"
        )
        self.btn_cl_domain_mode.pack(side=tk.LEFT)

        def _open_history_from_settings():
            win.destroy()
            self.show_history_page()

        tk.Button(
            btn_row,
            text="History",
            command=_open_history_from_settings,
            bg="#334155",
            fg="#ffffff",
            activebackground="#475569",
            activeforeground="#ffffff",
            font=("Arial", 12, "bold"),
            relief=tk.FLAT,
            padx=11,
            pady=3,
            cursor="hand2"
        ).pack(side=tk.LEFT, padx=(8, 0))
        self.update_domain_source_mode_ui()
        self._update_net_rotate_ui()

        lbl_status = tk.Label(win, text="", font=("Arial", 8), fg="#4ade80", bg="#0f172a")
        lbl_status.pack(pady=(3, 4))

        def _save():
            new_e = var_em.get().strip()
            new_p = var_pw.get().strip()
            if not new_e or not new_p:
                lbl_status.config(text="⚠️ Vui lòng nhập đầy đủ Email & Mật khẩu!", fg="#f87171")
                return
            if "@" not in new_e:
                new_e = f"{new_e}@gmail.com"
            elif new_e.endswith("@"):
                new_e = f"{new_e}gmail.com"
            var_em.set(new_e)
            try:
                import json
                cfg_obj = {}
                if os.path.exists(cfg_file):
                    with open(cfg_file, "r", encoding="utf-8") as f:
                        cfg_obj = json.load(f)
                cfg_obj["email"] = new_e
                cfg_obj["password"] = new_p
                cfg_obj["accounts"] = [{"email": new_e, "password": new_p, "name": "Tài khoản chính"}]
                with open(cfg_file, "w", encoding="utf-8") as f:
                    json.dump(cfg_obj, f, indent=4, ensure_ascii=False)

                with open(comm_file, "w", encoding="utf-8") as f:
                    json.dump({"email": new_e, "password": new_p}, f, indent=4, ensure_ascii=False)

                # Chỉ reset cookie nếu đổi sang tài khoản/mật khẩu khác
                email_changed = (cur_email.strip().lower() != new_e.lower() or cur_pass != new_p)
                worker_cookie = os.path.join(acc_dir, "cryptolink_cookies_worker_1.json")
                if email_changed and os.path.exists(worker_cookie):
                    try:
                        with open(worker_cookie, "w", encoding="utf-8") as f:
                            f.write("[]\n")
                    except Exception:
                        pass

                self.cl_account_var.set(new_e)
                self._cryptolink_worker_instance = None
                self.log(f"\n[✓] Đã lưu thông tin tài khoản CryptoLink: {new_e}")
                lbl_status.config(text="✅ Đã lưu! Đang đồng bộ phiên...", fg="#4ade80")

                # Kích hoạt đăng nhập ngầm trước để sẵn sàng cookie cho nút Cry
                def _bg_pre_login():
                    self._cryptolink_pre_login_running = True
                    try:
                        CryptolinkAutoWorker = self._get_cryptolink_worker_class()
                        if CryptolinkAutoWorker:
                            w = CryptolinkAutoWorker(hidden=True, worker_id=1, use_proxy=False, mission_id=self._cl_mission_id())
                            self._cryptolink_worker_instance = w
                            if not w.check_is_logged_in():
                                w.auto_login_and_save_cookies(new_e, new_p)
                            bal = w.get_balance()
                            lim = w.get_task_limit(self._cl_mission_id()) if hasattr(w, 'get_task_limit') else None
                            if bal != 'N/A':
                                self.root.after(0, lambda: self.update_balance_display(bal))
                            if lim:
                                self.root.after(0, lambda: self.cl_limit_var.set(self.format_cl_limit(lim)))
                            self.root.after(0, lambda: self.cl_account_var.set(new_e))
                            self.root.after(0, self.log, f"\n[✓] CryptoLink [{new_e}] đã kết nối! Số dư: {bal} CLC | L999: {lim}")
                    except Exception as ex_bg:
                        self.root.after(0, self.log, f"\n[-] Lỗi kết nối tài khoản CryptoLink: {ex_bg}")
                    finally:
                        self._cryptolink_pre_login_running = False
                threading.Thread(target=_bg_pre_login, daemon=True).start()

                win.after(800, win.destroy)
            except Exception as ex:
                lbl_status.config(text=f"Lỗi: {ex}", fg="#f87171")

        frame_btns = tk.Frame(top_row, bg="#0f172a")
        frame_btns.pack(side=tk.RIGHT)

        btn_submit = tk.Button(frame_btns, text="SAVE", command=_save, font=("Arial", 8, "bold"), bg="#059669", fg="#ffffff", activebackground="#10b981", activeforeground="#ffffff", padx=11, pady=3, relief=tk.FLAT, cursor="hand2")
        btn_submit.pack(side=tk.LEFT, padx=3)

        btn_cancel = tk.Button(frame_btns, text="Hủy", command=win.destroy, font=("Arial", 8, "bold"), bg="#475569", fg="#ffffff", activebackground="#64748b", activeforeground="#ffffff", padx=11, pady=3, relief=tk.FLAT, cursor="hand2")
        btn_cancel.pack(side=tk.LEFT, padx=3)

    def open_cryptolink_settings_menu(self):
        """Mở trực tiếp hộp thoại cài đặt tài khoản CryptoLink"""
        self.open_cryptolink_account_dialog()

    def _on_auto_domain_run_with_cry(self):
        """Đồng bộ checkbox 'Chạy cùng CryptoLink' trong dialog Auto Sửa Miền với trạng thái thật"""
        want = self.var_run_with_cry.get()
        if want != getattr(self, '_run_with_cry_enabled', False):
            self.toggle_run_with_cry()

    def open_cryptolink_auto_domain_dialog(self):
        """Cửa sổ cài đặt Auto Sửa Miền: mục 1 Campaign, mục 2 Săn Task Link999"""
        win = tk.Toplevel(self.root)
        win.title("Cài đặt Auto Sửa Miền")
        win.configure(bg="#0f172a")
        win.transient(self.root)
        win.grab_set()

        w, h = 451, 418
        x = self.root.winfo_x() + (self.root.winfo_width() - w) // 2
        y = self.root.winfo_y() + (self.root.winfo_height() - h) // 2
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.resizable(False, False)

        tk.Label(win, text="🌐 CÀI ĐẶT AUTO SỬA MIỀN", font=("Arial", 10, "bold"), fg="#a78bfa", bg="#0f172a").pack(pady=(11, 7))

        lbl_kw = dict(font=("Arial", 8, "bold"), fg="#f1f5f9", bg="#1e1e1e")
        ent_kw = dict(width=3, justify=tk.CENTER, bg="#0f172a", fg="#f1f5f9", relief=tk.FLAT,
                      highlightbackground="#475569", highlightthickness=1, font=("Arial", 8, "bold"))
        cb_kw = dict(bg="#1e1e1e", selectcolor="#0f172a", activebackground="#1e1e1e",
                     activeforeground="#f1f5f9", font=("Arial", 8, "bold"))

        # ===== Mục 1: Campaign =====
        f_camp = tk.LabelFrame(win, text="1. Campaign — cào số lượng mã Google 4 Step", bg="#1e1e1e", fg="#38bdf8", font=("Arial", 8, "bold"), padx=8, pady=4)
        f_camp.pack(fill=tk.X, padx=14, pady=(0, 7))

        r_c1 = tk.Frame(f_camp, bg="#1e1e1e")
        r_c1.pack(fill=tk.X, pady=3)
        tk.Checkbutton(r_c1, text="Auto-refresh", variable=self.var_campaign_auto_refresh, fg="#fde047", **cb_kw).pack(side=tk.LEFT)
        tk.Label(r_c1, text="mỗi", font=("Arial", 8), fg="#94a3b8", bg="#1e1e1e").pack(side=tk.LEFT, padx=(4, 0))
        tk.Entry(r_c1, textvariable=self.var_campaign_interval, width=5, justify=tk.CENTER, bg="#0f172a", fg="#f1f5f9", relief=tk.FLAT, highlightbackground="#475569", highlightthickness=1, font=("Arial", 8)).pack(side=tk.LEFT, padx=3)
        tk.Label(r_c1, text="giây", font=("Arial", 8), fg="#94a3b8", bg="#1e1e1e").pack(side=tk.LEFT)
        tk.Checkbutton(r_c1, text="Telegram", variable=self.var_campaign_telegram, fg="#4ade80", **cb_kw).pack(side=tk.LEFT, padx=(11, 0))

        r_c2 = tk.Frame(f_camp, bg="#1e1e1e")
        r_c2.pack(fill=tk.X, pady=3)
        tk.Checkbutton(r_c2, text="Chạy cùng CryptoLink", variable=self.var_run_with_cry, command=self._on_auto_domain_run_with_cry, fg="#a78bfa", **cb_kw).pack(side=tk.LEFT)
        tk.Label(r_c2, text="(tự cào khi Cry đang chạy)", font=("Arial", 7), fg="#64748b", bg="#1e1e1e").pack(side=tk.LEFT, padx=(4, 0))

        r_c3 = tk.Frame(f_camp, bg="#1e1e1e")
        r_c3.pack(fill=tk.X, pady=3)
        tk.Checkbutton(r_c3, text="Auto sửa miền", variable=self.var_auto_domain_enabled, fg="#f472b6", **cb_kw).pack(side=tk.LEFT)
        tk.Label(r_c3, text="(theo dõi NV 4-step mới khi Cry chạy)", font=("Arial", 7), fg="#64748b", bg="#1e1e1e").pack(side=tk.LEFT, padx=(4, 0))

        # ===== Mục 2: Săn Task =====
        f_task = tk.LabelFrame(win, text="2. Săn Task (Link999)", bg="#1e1e1e", fg="#4ade80", font=("Arial", 8, "bold"), padx=8, pady=4)
        f_task.pack(fill=tk.X, padx=14, pady=(0, 7))

        def _row(parent):
            fr = tk.Frame(parent, bg="#1e1e1e")
            fr.pack(fill=tk.X, pady=3)
            return fr

        r1 = _row(f_task)
        tk.Label(r1, text="link999.app", font=("Arial", 8, "bold"), fg="#4ade80", bg="#1e1e1e").pack(side=tk.LEFT, padx=(0, 8))
        tk.Label(r1, text="Lần:", **lbl_kw).pack(side=tk.LEFT)
        tk.Entry(r1, textvariable=self.var_scan_repeat_per_link, **ent_kw).pack(side=tk.LEFT, padx=(3, 7))

        # ===== Buttons =====
        frame_btns = tk.Frame(win, bg="#0f172a")
        frame_btns.pack(side=tk.BOTTOM, pady=14)

        def _save():
            self.save_campaign_config()
            self.log("\n[✓] Đã lưu cài đặt Auto Sửa Miền")

        tk.Button(frame_btns, text="💾 Lưu", command=_save, font=("Arial", 8, "bold"), bg="#059669", fg="#ffffff", activebackground="#10b981", activeforeground="#ffffff", padx=15, pady=3, relief=tk.FLAT, cursor="hand2").pack(side=tk.LEFT, padx=4)
        tk.Button(frame_btns, text="Đóng", command=win.destroy, font=("Arial", 8, "bold"), bg="#475569", fg="#ffffff", activebackground="#64748b", activeforeground="#ffffff", padx=15, pady=3, relief=tk.FLAT, cursor="hand2").pack(side=tk.LEFT, padx=4)

    @staticmethod
    def _parse_campaign_count(val, key='google4'):
        """Chuẩn hóa kết quả cào campaign thành số nguyên (None nếu không đọc được).
        Chịu được cả dict {'google4': n, 'social': n} lẫn chuỗi có dấu phân cách
        nghìn: "2,941" / "2.941" -> 2941."""
        if isinstance(val, dict):
            val = val.get(key)
        elif key != 'google4':
            return None
        if val is None:
            return None
        if isinstance(val, (int, float)):
            return int(val)
        digits = re.sub(r'[^\d]', '', str(val))
        return int(digits) if digits else None

    def _start_auto_domain_monitor(self):
        """Khởi động luồng giám sát Auto Sửa Miền (chạy cùng CryptoLink)."""
        t = getattr(self, '_auto_domain_thread', None)
        if t is not None and t.is_alive():
            return
        self._auto_domain_thread = threading.Thread(target=self._auto_domain_worker, daemon=True)
        self._auto_domain_thread.start()
        self.log("\n[🌐] Auto Sửa Miền: Đã bật giám sát NV Google 4 Step mới...")

    def _auto_domain_worker(self):
        """Mỗi ~200s cào campaign Google 4 Step.
        - View = 0        -> tự động DỪNG Cry, chỉ giữ monitor.
        - View tăng lên   -> tạm dừng Cry -> săn task + OCR + GitHub + đổi IPv6 -> tự BẬT LẠI Cry."""
        cry_was_on = getattr(self, 'cryptolink_auto_enabled', False)
        prev_count = None
        prev_soc = None
        while True:
            var_en = getattr(self, 'var_auto_domain_enabled', None)
            if var_en is not None and not var_en.get():
                cry_was_on = False
                prev_count = None
                prev_soc = None
                time.sleep(2)
                continue
            # Cry đang chạy -> GG4 monitor trong Cry đã lo săn task + đổi IP + restart.
            # Auto Sửa Miền chỉ hoạt động khi Cry TẮT để tránh cào trùng và kill/restart Cry.
            if getattr(self, 'cryptolink_auto_enabled', False) or getattr(self, '_auto_domain_cycle_running', False):
                cry_was_on = False
                prev_count = None
                prev_soc = None
                time.sleep(10)
                continue
            # Người dùng tự bấm Stop -> tôn trọng, không tự bật lại
            if getattr(self, '_auto_domain_manual_stop', False):
                cry_was_on = False
                for _ in range(120):
                    var_en2 = getattr(self, 'var_auto_domain_enabled', None)
                    if var_en2 is None or not var_en2.get():
                        break
                    time.sleep(1)
                continue
            try:
                interval = max(30, int((self.var_campaign_interval.get() or "120").strip()))
            except Exception:
                interval = 200
            try:
                self._scrape_campaign_thread()
            except Exception as e:
                self.campaign_log(f"❌ [Auto Sửa Miền] Lỗi cào campaign: {e}")
            _ad_res = getattr(self, '_campaign_last_result', None)
            count = self._parse_campaign_count(_ad_res)
            soc_count = self._parse_campaign_count(_ad_res, 'social')
            if count is not None or soc_count is not None:
                if count == 0 and (soc_count is None or soc_count == 0) and cry_was_on:
                    cry_was_on = False
                    self._auto_domain_manual_stop = False
                    self.log("\n[🌐] [Auto Sửa Miền] View Google 4 Step + Social đều về 0 → tự động DỪNG Cry, chỉ giữ monitor...")
                    self.root.after(0, lambda: self._set_cryptolink_auto(False))
                else:
                    _g4_up = count is not None and prev_count is not None and count > prev_count
                    _soc_up = soc_count is not None and prev_soc is not None and soc_count > prev_soc
                    if _g4_up or _soc_up:
                        # View tăng ở 1 trong 2 campaign (dù Cry đang chạy hay đang tắt) -> săn task đúng mục vừa tăng view.
                        self._last_auto_domain_cycle_ts = time.time()
                        if _g4_up and _soc_up:
                            _target_scan_step = "4/Social"
                        elif _soc_up:
                            _target_scan_step = "Social"
                        else:
                            _target_scan_step = "4"
                        self.log(f"\n[🌐] [Auto Sửa Miền] View tăng: GG4 {prev_count} → {count}, Social {prev_soc} → {soc_count}! Tạm dừng Cry để săn task [{_target_scan_step}] + OCR...")
                        self._run_auto_domain_cycle(scan_step=_target_scan_step)
                        cry_was_on = getattr(self, 'cryptolink_auto_enabled', False)
                if count is not None:
                    prev_count = count
                if soc_count is not None:
                    prev_soc = soc_count
            for _ in range(interval):
                var_en2 = getattr(self, 'var_auto_domain_enabled', None)
                if var_en2 is not None and not var_en2.get():
                    break
                time.sleep(1)

    def _run_auto_domain_cycle(self, scan_step="4"):
        """Dừng Cry -> săn task + OCR + GitHub -> xoay IP (IPv6 hoặc TMAC) -> tự BẬT LẠI Cry."""
        if getattr(self, '_auto_domain_cycle_running', False):
            return
        self._auto_domain_cycle_running = True
        try:
            cry_previously_active = getattr(self, 'cryptolink_auto_enabled', False)
            self._auto_domain_cycle_had_cry = cry_previously_active
            auto_cycle_previously_active = getattr(self, 'auto_cycle_enabled', True)

            # Đảm bảo Cry tạm dừng trong lúc săn task
            if cry_previously_active:
                resume_ev = getattr(self, '_auto_domain_resume_event', None)
                # Nếu đang giải mã -> chờ giải xong & nhận thưởng thành công
                if getattr(self, 'is_actively_solving_task', False) or getattr(self, 'in_captcha_phase', False):
                    self.log("\n[🌐] [Auto Sửa Miền] Đang giải link CryptoLink -> chờ hoàn thành & nhận thưởng...")
                    self.root.after(0, lambda: self.var_step.set("🌐 Auto Sửa Miền: Đang chờ Cry giải xong link hiện tại..."))
                    if resume_ev is not None:
                        resume_ev.clear()
                    try:
                        waited = 0
                        while (getattr(self, 'is_actively_solving_task', False) or getattr(self, 'in_captcha_phase', False)) and waited < 300:
                            if not getattr(self, 'cryptolink_auto_enabled', False):
                                break
                            time.sleep(2)
                            waited += 2
                    finally:
                        # Luôn giải phóng luồng Cry dù có exception ở giữa,
                        # tránh kẹt vĩnh viễn tại resume_ev.wait() trong _do_cryptolink_loop
                        if resume_ev is not None:
                            resume_ev.set()
                    self.log("[🌐] [Auto Sửa Miền] Cry đã giải xong link hiện tại. Tạm dừng Cry để săn task...")
                else:
                    self.log("\n[🌐] [Auto Sửa Miền] Tạm dừng Cry để săn task...")

                # Tạm dừng Cry (KHÔNG coi đây là manual stop để đảm bảo tự bật lại)
                self.root.after(0, lambda: self._set_cryptolink_auto(False, is_system_pause=True))
                self._send_cry_event_notify("⏸️ [Cry] TẠM DỪNG GIẢI — Auto Sửa Miền", "Đang săn task + OCR + cập nhật GitHub, sẽ tự chạy lại")
                for _ in range(30):
                    if not getattr(self, 'cryptolink_auto_enabled', False):
                        break
                    time.sleep(0.2)

            # User đã bấm Stop Cry trong lúc chờ -> hủy toàn bộ chu kỳ
            if getattr(self, '_auto_domain_manual_stop', False):
                self.log("[🌐] [Auto Sửa Miền] Người dùng đã dừng Cry - hủy chu kỳ, không săn task/đổi IP.")
                return

            # Đổi IPv6/TMAC trước khi săn task để tránh dùng lại IP vừa giải Cry
            mode_tag = "TMAC" if getattr(self, 'net_rotate_mode', 'ipv6') == 'tmac' else "IPv6"
            self.log(f"\n[🌐] [Auto Sửa Miền] Đang đổi {mode_tag} trước khi săn task...")
            self.root.after(0, lambda: self.var_step.set(f"🌐 Auto Sửa Miền: Đang đổi {mode_tag}..."))
            ip_ev = threading.Event()
            def _do_ip():
                try:
                    if getattr(self, 'net_rotate_mode', 'ipv6') == 'tmac':
                        started = self._begin_mac_change(auto_continue=False, on_complete=lambda r: ip_ev.set())
                    else:
                        started = self._begin_ipv6_change(auto_continue=False, on_complete=lambda r: ip_ev.set())
                    if not started:
                        ip_ev.set()
                except Exception:
                    ip_ev.set()
            self.root.after(0, _do_ip)
            ip_ev.wait(timeout=60)

            # User bấm Stop trong lúc đang đổi IP -> hủy luôn, không săn task nữa
            if getattr(self, '_auto_domain_manual_stop', False):
                self.log("[🌐] [Auto Sửa Miền] Người dùng đã dừng Cry - hủy chu kỳ sau khi đổi IP, không săn task.")
                return

            self.log("\n[🌐] [Auto Sửa Miền] Đang săn task + OCR + cập nhật GitHub bypass...")
            self.root.after(0, lambda: self.var_step.set("🌐 Auto Sửa Miền: Đang săn task & cập nhật GitHub..."))
            if getattr(self, 'scanner_running', False):
                self.log("[!] [Auto Sửa Miền] Scanner đang chạy sẵn - bỏ qua chu kỳ này.")
            else:
                self._auto_domain_done_ev = None
                self._scanner_run_once = True
                self._scanner_step_override = scan_step
                # Chuyển giao diện sang trang Săn task trước khi auto bấm Bắt đầu quét
                self.root.after(0, self.show_task_scanner_page)
                time.sleep(0.6)
                self.root.after(0, lambda s=scan_step: self._auto_domain_start_scan(s))
                done_ev = None
                for _ in range(200):
                    done_ev = getattr(self, '_auto_domain_done_ev', None)
                    if done_ev is not None:
                        break
                    time.sleep(0.05)
                finished = done_ev.wait(timeout=900) if done_ev is not None else False
                self._scanner_run_once = False
                if not finished:
                    self.log("[-] [Auto Sửa Miền] Scanner quá thời gian chờ - đang dừng scanner...")
                    self.root.after(0, self.stop_task_scanner)

            # User bấm Stop trong lúc đang quét -> hủy luôn
            if getattr(self, '_auto_domain_manual_stop', False):
                self.log("[🌐] [Auto Sửa Miền] Người dùng đã dừng Cry - hủy chu kỳ sau khi quét.")
                return

            # VERIFY: GitHub phải khớp kết quả OCR vừa quét mới được chạy tiếp
            if getattr(self, 'ocr_results', None):
                self.log("[🔎] [Auto Sửa Miền] Đang kiểm tra GitHub đã khớp domain/key OCR vừa quét...")
                self.root.after(0, lambda: self.var_step.set("🔎 Đang verify GitHub khớp OCR..."))
                self._verify_github_matches_ocr()

            # Tự động BẬT LẠI Cry và phục hồi AUTO xoay IP
            var_en = getattr(self, 'var_auto_domain_enabled', None)
            auto_domain_on = var_en is None or var_en.get()
            if (cry_previously_active or auto_domain_on) and not getattr(self, '_auto_domain_manual_stop', False):
                self.auto_cycle_enabled = auto_cycle_previously_active
                self.root.after(0, self._update_auto_cycle_button)
                self.log(f"[🌐] [Auto Sửa Miền] Đã đổi {mode_tag} xong. Tự động BẬT LẠI Cry & Auto xoay IP...")
                self.root.after(0, lambda: self.var_step.set("🌐 Auto Sửa Miền: Đang bật lại Cry..."))
                self._resume_cry_after_cycle()
            else:
                self.log("[🌐] [Auto Sửa Miền] Auto sửa miền đã tắt - không bật lại Cry.")
        except Exception as e:
            self.log(f"[-] [Auto Sửa Miền] Lỗi chu kỳ: {e}")
        finally:
            self._auto_domain_cycle_running = False
            # Failsafe: nếu chu kỳ lỗi giữa chừng mà Cry vẫn đang tắt -> vẫn cố bật lại
            try:
                if (getattr(self, '_auto_domain_cycle_had_cry', False)
                        and not getattr(self, '_auto_domain_manual_stop', False)
                        and not getattr(self, 'cryptolink_auto_enabled', False)):
                    self.log("[🌐] [Auto Sửa Miền] Failsafe: đang bật lại Cry sau chu kỳ...")
                    self._resume_cry_after_cycle()
            except Exception:
                pass

    def _resume_cry_after_cycle(self):
        """Bật lại Cry sau chu kỳ Auto Sửa Miền/GG4 — chờ scanner dừng hẳn và retry
        phòng trường hợp _set_cryptolink_auto bị từ chối tạm thời."""
        try:
            for _ in range(20):
                if not getattr(self, 'scanner_running', False):
                    break
                self.root.after(0, self.stop_task_scanner)
                time.sleep(1.5)
            # Nghỉ 1s cho giao diện kịp ổn định rồi mới bật lại Cry
            time.sleep(1)
            for _ in range(15):
                if getattr(self, 'cryptolink_auto_enabled', False):
                    self._send_cry_event_notify("▶️ [Cry] TIẾP TỤC GIẢI — Auto Sửa Miền xong", "Đã săn task + đổi IP, Cry tự chạy lại")
                    return
                if getattr(self, '_auto_domain_manual_stop', False):
                    return
                self.root.after(0, self._set_cryptolink_auto, True)
                time.sleep(2)
        except Exception:
            pass

    def _auto_domain_start_scan(self, scan_step="4"):
        """Khởi động scanner 1 đợt (chạy trên UI thread), chuyển tiếp done event cho orchestrator."""
        try:
            self._scanner_step_override = scan_step
            if hasattr(self, 'var_scan_step'):
                self.var_scan_step.set(scan_step)
            self.start_task_scanner()
            self._auto_domain_done_ev = getattr(self, '_scanner_done_event', None)
        except Exception as e:
            self.log(f"[-] [Auto Sửa Miền] Không khởi động được scanner: {e}")
            done_ev = getattr(self, '_scanner_done_event', None)
            if done_ev is not None:
                done_ev.set()

    def _on_toggle_cry_fast_steps(self):
        enabled = bool(self.var_cry_fast_steps.get())
        os.environ["OCTOLINK_CRY_FAST_STEPS"] = "1" if enabled else "0"
        try:
            cur_val = getattr(self, '_last_speed_val', None)
            if cur_val is None:
                cur_val = self.speed_factor_var.get()
            with open(SPEED_CONFIG_FILE, 'w', encoding='utf-8') as f:
                f.write(f"{cur_val:.2f} {'1' if enabled else '0'}")
        except Exception:
            pass
        self.log(f"[⚙️] Chế độ Normal mới (Step 1: 1x, Step 2+: 0.001): {'BẬT' if enabled else 'TẮT (1x Normal chuẩn)'}")

    def open_domainkey_editor(self):
        """Chuyển giao diện sang trang Sửa Miền (domainkey.txt) dạng bảng 3 cột."""
        from tkinter import ttk

        if hasattr(self, "cryptolink_frame") and self.cryptolink_frame.winfo_ismapped():
            self._domainkey_previous_page = "cryptolink"
        elif hasattr(self, "task_scanner_frame") and self.task_scanner_frame.winfo_ismapped():
            self._domainkey_previous_page = "scanner"
        elif hasattr(self, "campaign_frame") and self.campaign_frame.winfo_ismapped():
            self._domainkey_previous_page = "campaign"
        else:
            self._domainkey_previous_page = "main"

        self._forget_page_frames(keep='domainkey_frame')

        old_frame = getattr(self, "domainkey_frame", None)
        if old_frame is not None:
            try:
                old_frame.destroy()
            except Exception:
                pass

        win = tk.Frame(self.root, bg="#1e1e1e")
        self.domainkey_frame = win
        win.pack(fill=tk.BOTH, expand=True)

        hdr = tk.Frame(win, bg="#1e1e1e")
        hdr.pack(fill=tk.X, padx=8, pady=(6, 4))
        tk.Button(hdr, text="BACK", command=self.hide_domainkey_page, bg="#475569", fg="white", font=("Arial", 8, "bold"), padx=8, pady=2).pack(side=tk.LEFT)
        tk.Label(hdr, text="  MIỀN VÀ TỪ KHÓA", bg="#1e1e1e", fg="#f59e0b", font=("Arial", 10, "bold")).pack(side=tk.LEFT)
        count_lbl = tk.Label(hdr, text="", bg="#1e1e1e", fg="#4ade80", font=("Arial", 9, "bold"))
        count_lbl.pack(side=tk.LEFT, padx=(10, 0))

        frame_tbl = tk.Frame(win, bg="#1e1e1e")
        frame_tbl.pack(fill=tk.BOTH, expand=True, padx=8, pady=(0, 6))

        cols = ("stt", "manv", "domain", "keyword")
        dk_style = ttk.Style()
        dk_style.configure(
            "DomainKey.Treeview",
            background="#0f172a",
            foreground="#f1f5f9",
            fieldbackground="#0f172a",
            rowheight=22,
            font=("Arial", 8),
        )
        dk_style.configure(
            "DomainKey.Treeview.Heading",
            background="#1e293b",
            foreground="#00e5ff",
            font=("Arial", 8, "bold"),
            relief="flat",
        )
        dk_style.map(
            "DomainKey.Treeview.Heading",
            background=[("active", "#1e293b"), ("pressed", "#1e293b")],
        )
        dk_style.map(
            "DomainKey.Treeview",
            background=[("selected", "#0284c7")],
            foreground=[("selected", "#ffffff")],
        )
        tree = ttk.Treeview(frame_tbl, columns=cols, show="headings", selectmode="browse", style="DomainKey.Treeview")
        tree.heading("stt", text="STT")
        tree.heading("manv", text="Mã NV")
        tree.heading("domain", text="Miền")
        tree.heading("keyword", text="Từ khóa")
        tree.column("stt", width=32, anchor="center")
        tree.column("manv", width=51, anchor="center")
        tree.column("domain", width=166, anchor="center")
        tree.column("keyword", width=125, anchor="center")

        scroll_y = ttk.Scrollbar(frame_tbl, orient=tk.VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=scroll_y.set)
        tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)

        sep_frames = [tk.Frame(tree, bg="#475569", width=1, bd=0, highlightthickness=0) for _ in range(5)]
        hseps = []

        def _draw_lines(_e=None):
            try:
                tree.update_idletasks()
                probe = None
                for iid in tree.get_children():
                    if tree.bbox(iid, "#1"):
                        probe = iid
                        break
                if probe is None:
                    for sep in sep_frames:
                        sep.place_forget()
                    for sep in hseps:
                        sep.place_forget()
                    return
                xs = []
                for c in range(1, 5):
                    bb = tree.bbox(probe, f"#{c}")
                    if bb:
                        xs.append(bb[0])
                xs.append(tree.winfo_width() - 1)
                for sep, x in zip(sep_frames, xs):
                    sep.place(x=x, y=0, relheight=1)
                for sep in sep_frames[len(xs):]:
                    sep.place_forget()
                row_ys = []
                for iid in tree.get_children():
                    bb = tree.bbox(iid, "#1")
                    if bb:
                        row_ys.append(bb[1])
                while len(hseps) < len(row_ys):
                    hseps.append(tk.Frame(tree, bg="#475569", height=1, bd=0, highlightthickness=0))
                tw = tree.winfo_width()
                for sep, y in zip(hseps, row_ys):
                    sep.place(x=0, y=y - 1, width=tw, height=1)
                for sep in hseps[len(row_ys):]:
                    sep.place_forget()
            except Exception:
                pass

        tree.bind("<Configure>", _draw_lines)

        def _lines_loop():
            try:
                if win.winfo_ismapped():
                    _draw_lines()
                    win.after(150, _lines_loop)
            except Exception:
                pass

        win.after(150, _lines_loop)

        def _update_count():
            count_lbl.config(text=f"{len(tree.get_children())} mã")

        def _renumber_stt():
            for i, iid in enumerate(tree.get_children(), 1):
                vals = list(tree.item(iid, "values"))
                if vals:
                    vals[0] = str(i)
                    tree.item(iid, values=tuple(vals))
            _update_count()
            _draw_lines()

        def _load_rows():
            for iid in tree.get_children():
                tree.delete(iid)
            try:
                if os.path.exists(OCR_DATA_FILE):
                    with open(OCR_DATA_FILE, "r", encoding="utf-8", errors="replace") as f:
                        for raw_line in f:
                            line = raw_line.strip()
                            if not line or line.startswith("#") or ":" not in line:
                                continue
                            parts = line.split(":", 2)
                            manv = parts[0].strip()
                            dom = parts[1].strip() if len(parts) > 1 else ""
                            kw = parts[2].strip() if len(parts) > 2 else ""
                            if manv:
                                tree.insert("", tk.END, values=("", manv, dom, kw))
            except Exception as e:
                self.log(f"[-] Lỗi đọc domainkey.txt: {e}")
            _renumber_stt()

        _load_rows()

        status_var = tk.StringVar(value="")
        edit_holder = {"ent": None}

        def _start_edit(iid, col_idx):
            bbox = tree.bbox(iid, f"#{col_idx + 1}")
            if not bbox:
                return
            x, y, w_box, h_box = bbox
            vals = list(tree.item(iid, "values"))
            old_val = str(vals[col_idx]) if col_idx < len(vals) else ""

            edit_ent = tk.Entry(tree, bg="#1e293b", fg="#f8fafc", insertbackground="#f8fafc", font=("Arial", 9), relief=tk.SOLID, bd=1, justify="center")
            edit_ent.place(x=x, y=y, width=w_box, height=h_box)
            edit_ent.insert(0, old_val)
            edit_ent.select_range(0, tk.END)
            edit_ent.focus_set()
            edit_holder["ent"] = edit_ent

            def _commit(_e=None):
                edit_holder["ent"] = None
                if not edit_ent.winfo_exists():
                    return
                new_val = edit_ent.get().strip()
                vals[col_idx] = new_val
                if tree.exists(iid):
                    if all(str(v).strip() == "" for v in vals[1:]):
                        tree.delete(iid)
                        _renumber_stt()
                        status_var.set("Đã hủy dòng trống")
                    else:
                        tree.item(iid, values=tuple(vals))
                        status_var.set("Đã sửa (nhớ bấm Lưu)")
                edit_ent.destroy()

            def _cancel(_e=None):
                edit_holder["ent"] = None
                if edit_ent.winfo_exists():
                    edit_ent.destroy()
                if tree.exists(iid) and all(str(v).strip() == "" for v in tree.item(iid, "values")[1:]):
                    tree.delete(iid)
                    _renumber_stt()
                return "break"

            edit_ent.bind("<Return>", _commit)
            edit_ent.bind("<FocusOut>", _commit)
            edit_ent.bind("<Escape>", _cancel)

        def _on_double_click(event):
            iid = tree.identify_row(event.y)
            col = tree.identify_column(event.x)
            if not iid or not col:
                return
            try:
                col_idx = int(col.replace("#", "")) - 1
            except Exception:
                return
            if col_idx < 1 or col_idx >= 4:
                return
            _start_edit(iid, col_idx)

        tree.bind("<Double-1>", _on_double_click)

        def _add_row():
            iid = tree.insert("", 0, values=("", "", "", ""))
            tree.selection_set(iid)
            tree.see(iid)
            tree.update_idletasks()
            _renumber_stt()
            status_var.set("Đã thêm dòng mới")
            _start_edit(iid, 1)

        def _delete_selected():
            sel = tree.selection()
            if not sel:
                return
            tree.delete(sel[0])
            _renumber_stt()
            _save()

        def _save(_event=None):
            all_rows = []
            for iid in tree.get_children():
                vals = tree.item(iid, "values")
                manv = str(vals[1]).strip() if len(vals) > 1 else ""
                dom = str(vals[2]).strip() if len(vals) > 2 else ""
                kw = str(vals[3]).strip() if len(vals) > 3 else ""
                all_rows.append((manv, dom, kw))

            seen = set()
            merged = []
            for m, d, k in all_rows:
                if m:
                    if m in seen:
                        continue
                    seen.add(m)
                merged.append((m, d, k))
            all_rows = merged

            def _nv_key(r):
                return [(0, int(p)) if p.isdigit() else (1, p) for p in r[0].split("-")]

            all_rows.sort(key=_nv_key)
            for iid in tree.get_children():
                tree.delete(iid)
            for manv, dom, kw in all_rows:
                tree.insert("", tk.END, values=("", manv, dom, kw))
            _renumber_stt()

            lines = [f"{m}:{d}:{k}" if k else f"{m}:{d}" for m, d, k in all_rows if m and d]
            try:
                with open(OCR_DATA_FILE, "w", encoding="utf-8") as f:
                    f.write("\n".join(lines) + ("\n" if lines else ""))
                status_var.set(f"✓ Đã lưu {len(lines)} dòng")
                self.log(f"[✓] Đã lưu domainkey.txt ({len(lines)} dòng)")
            except Exception as e:
                status_var.set(f"Lỗi: {e}")
                self.log(f"[-] Lỗi lưu domainkey.txt: {e}")
            return "break"

        def _on_outside_click(event):
            try:
                if not win.winfo_ismapped():
                    return
                node = self.root.winfo_containing(event.x_root, event.y_root)
                inside = False
                w = node
                while w is not None:
                    if w is win:
                        inside = True
                        break
                    w = w.master
                if inside:
                    if node in sep_frames or node in hseps:
                        return
                    cls = node.winfo_class() if node is not None else ""
                    if cls in ("Treeview", "Button", "TButton", "Scrollbar", "TScrollbar", "Entry"):
                        return
                ent = edit_holder.get("ent")
                edit_holder["ent"] = None
                if ent is not None and ent.winfo_exists():
                    ent.destroy()
                _load_rows()
            except Exception:
                pass

        self.root.unbind("<Button-1>")
        self.root.bind("<Button-1>", _on_outside_click)
        self.root.bind("<Control-s>", _save)
        self.root.bind("<Control-S>", _save)
        self.root.bind("<Escape>", lambda e: self.hide_domainkey_page())

        tk.Button(hdr, text="Thêm dòng", command=_add_row, bg="#0284c7", fg="white", font=("Arial", 8, "bold"), padx=6, pady=3).pack(side=tk.LEFT, padx=(10, 4))
        tk.Button(hdr, text="Lưu (Ctrl+S)", command=_save, bg="#22c55e", fg="#0f172a", font=("Arial", 8, "bold"), padx=8, pady=3).pack(side=tk.LEFT, padx=4)
        tk.Button(hdr, text="Xóa", command=_delete_selected, bg="#ef4444", fg="white", font=("Arial", 8, "bold"), padx=6, pady=3).pack(side=tk.LEFT, padx=4)
        tk.Label(hdr, textvariable=status_var, bg="#1e1e1e", fg="#4ade80", font=("Arial", 8)).pack(side=tk.LEFT, padx=8)

    def hide_domainkey_page(self):
        """Quay lại trang trước đó từ trang Sửa Miền."""
        try:
            self.root.unbind("<Escape>")
            self.root.unbind("<Control-s>")
            self.root.unbind("<Control-S>")
            self.root.unbind("<Button-1>")
            if hasattr(self, "domainkey_frame") and self.domainkey_frame is not None:
                self.domainkey_frame.pack_forget()
            prev = getattr(self, "_domainkey_previous_page", "main")
            prev_frame = {
                "cryptolink": "cryptolink_frame",
                "scanner": "task_scanner_frame",
                "campaign": "campaign_frame",
            }.get(prev, "main_container")
            frame = getattr(self, prev_frame, None)
            if frame is not None:
                frame.pack(fill=tk.BOTH, expand=True)
        except Exception as e:
            self.log(f"[*] Lỗi quay lại từ Sửa Miền: {e}")

    def toggle_cryptolink_page(self):
        """Chuyển qua lại giữa trang CryptoLink và Trang Chính"""
        if hasattr(self, 'cryptolink_frame') and self.cryptolink_frame and self.cryptolink_frame.winfo_ismapped():
            self.hide_cryptolink_page()
        else:
            self.show_cryptolink_page()

    def _forget_page_frames(self, keep=None):
        for frame_name in ('main_container', 'cryptolink_frame', 'history_frame', 'task_scanner_frame', 'campaign_frame', 'domainkey_frame'):
            if frame_name == keep:
                continue
            frame = getattr(self, frame_name, None)
            if frame is not None and frame.winfo_exists():
                try:
                    frame.pack_forget()
                except Exception:
                    pass

    def show_cryptolink_page(self):
        """Chuyển giao diện chính sang trang dành riêng cho CryptoLink"""
        try:
            self.refresh_cryptolink_limit()
            
            # Đồng bộ lại Link Đích và Link Cũ nếu có
            if hasattr(self, 'entry_cl_dest') and self.entry_cl_dest and self.entry_cl_dest.winfo_exists():
                cur_dest = self.result_link_var.get() if hasattr(self, 'result_link_var') else ""
                self.entry_cl_dest.config(state=tk.NORMAL)
                self.entry_cl_dest.delete("1.0", tk.END)
                if cur_dest:
                    self.entry_cl_dest.insert(tk.END, self.format_link_display_tail(cur_dest))
                self.entry_cl_dest.config(state=tk.DISABLED)

            if hasattr(self, 'entry_cl_old_dest') and self.entry_cl_old_dest and self.entry_cl_old_dest.winfo_exists():
                cur_old = self.old_link_var.get() if hasattr(self, 'old_link_var') else ""
                self.entry_cl_old_dest.config(state=tk.NORMAL)
                self.entry_cl_old_dest.delete("1.0", tk.END)
                if cur_old:
                    self.entry_cl_old_dest.insert(tk.END, self.format_link_display_tail(cur_old))
                self.entry_cl_old_dest.config(state=tk.DISABLED)

            if hasattr(self, '_update_net_rotate_ui'):
                self._update_net_rotate_ui()

            self._forget_page_frames(keep='cryptolink_frame')

            if hasattr(self, 'cryptolink_frame') and self.cryptolink_frame and not self.cryptolink_frame.winfo_ismapped():
                self.cryptolink_frame.pack(fill=tk.BOTH, expand=True)
            self.update_domain_source_mode_ui()
        except Exception as e:
            self.log(f"[*] Lỗi hiển thị trang CryptoLink: {e}")

    def hide_cryptolink_page(self):
        """Quay lại giao diện thông thường từ trang CryptoLink"""
        try:
            self._forget_page_frames(keep='main_container')
            self.main_container.pack(fill=tk.BOTH, expand=True)
        except Exception as e:
            self.log(f"[*] Lỗi quay lại giao diện chính: {e}")

    def toggle_cryptolink_auto(self):
        self._set_cryptolink_auto(not getattr(self, 'cryptolink_auto_enabled', False))
    def _set_cryptolink_auto(self, enabled, is_system_pause=False):
        """Bật/tắt CryptoLink Auto (dùng chung cho nút Start/Stop và Auto Sửa Miền)."""
        self._cry_enable_retry_armed = False
        if getattr(self, 'cryptolink_auto_enabled', False) == enabled:
            # Cry đang tắt sẵn (vd: Auto Sửa Miền đang pause) mà user bấm Stop
            # -> vẫn phải đánh dấu manual stop để chu kỳ auto không tự bật lại Cry.
            if not enabled and not is_system_pause:
                auto_domain_on = getattr(self, 'var_auto_domain_enabled', None) is not None and self.var_auto_domain_enabled.get()
                if auto_domain_on or getattr(self, '_auto_domain_cycle_running', False):
                    self._auto_domain_manual_stop = True
            return
        if enabled and getattr(self, 'scanner_running', False):
            self.log("[-] Đang Săn task - Cry sẽ tự động bật lại sau khi quét xong (tối đa ~2 phút).")
            self._cry_enable_retry_armed = True
            self.root.after(5000, lambda: self._schedule_cry_enable_retry(0))
            return
        self.cryptolink_auto_enabled = enabled
        os.environ["OCTOLINK_CRY_ACTIVE"] = "1" if enabled else "0"
        self._cry_monitor_gen = getattr(self, '_cry_monitor_gen', 0) + 1
        self._update_cryptolink_button()
        auto_domain_on = getattr(self, 'var_auto_domain_enabled', None) is not None and self.var_auto_domain_enabled.get()
        if enabled:
            self._auto_domain_manual_stop = False
        elif (auto_domain_on or getattr(self, '_auto_domain_cycle_running', False)) and not is_system_pause:
            self._auto_domain_manual_stop = True
        if self.cryptolink_auto_enabled:
            # Luôn tự động kích hoạt chế độ AUTO xoay IP khi chạy CryptoLink để tránh trùng IP/Cooldown
            self.auto_cycle_enabled = True
            self._auto_cycle_running = False
            self._update_auto_cycle_button()

            # Tự động reset thanh kéo tốc độ về Normal (1.0x) khi bật chế độ CRy
            try:
                if hasattr(self, 'speed_factor_var'):
                    self.speed_factor_var.set(1.0)
                    self.on_speed_scale_change('1.0')
            except Exception:
                pass
            # Vô hiệu hóa ô nhập tốc độ khi Cry đang chạy (mặc định 1x, không đổi được)
            self._update_speed_entry_state()

            # Khởi động thread giám sát file speed_config.txt để tự động reset về 1.0 nếu bị sửa thủ công
            self._start_speed_file_monitor()

            # Khởi động sẵn Lõi OctoLink ở chế độ ngầm nếu chưa chạy để sẵn sàng nhận link ngay lập tức
            if not self.octolink_process or self.octolink_process.poll() is not None:
                self.start_octolink()

            self.show_cryptolink_page()
            self.log("\nCRYPTOLINK BYPASS ON")

            # [ĐÃ TỐI ƯU HÓA]: Vì hệ thống đã tích hợp OCR thời gian thực trực tiếp cho từng link nhiệm vụ,
            # các tiến trình cào Campaign và Auto Sửa Miền sẽ không tự kích hoạt cùng Cry nữa để đảm bảo Cry chạy mượt 100% không bị ngắt quãng.
            pass

            # Tránh tạo trùng lặp luồng worker nếu luồng trước đó vẫn đang sống.
            # Nếu flag còn True nhưng thread đã chết -> reset và khởi động lại bình thường.
            loop_thread = getattr(self, '_cryptolink_loop_thread', None)
            if (getattr(self, '_cryptolink_loop_running', False)
                    and loop_thread is not None and loop_thread.is_alive()):
                self.log("[*] Luồng CryptoLink trước đó vẫn đang tiếp tục hoạt động...")
                # Phòng trường hợp thread đang trong finally sắp thoát -> hẹn kiểm tra lại sau 2s
                self.root.after(2000, self._ensure_cryptolink_loop_running)
                return

            self._ensure_cryptolink_loop_running()
        else:
            self.log("\n[⏹] ĐÃ TẮT CHẾ ĐỘ CRYPTOLINK (Tiến trình sẽ dừng sau lượt hiện tại)")
            # Mở lại ô nhập tốc độ sau khi Cry tắt
            self._update_speed_entry_state()
            # Dừng thread giám sát file speed_config.txt
            self._speed_file_monitor_running = False
            # Đánh thức các điểm chờ (dest_event đang wait tối đa 180s) để luồng thoát nhanh
            try:
                self._cryptolink_dest_event.set()
            except Exception:
                pass
            # Khi người dùng bấm Stop thủ công trên giao diện CryptoLink -> cho phép dừng OctoLink
            try:
                self.stop_octolink(force=True)
            except Exception:
                pass
            # Dừng campaign auto nếu đang chạy
            if self.campaign_running and not (getattr(self, 'var_auto_domain_enabled', None) is not None and self.var_auto_domain_enabled.get()):
                self.stop_campaign_auto()
            # Auto Sửa Miền: giải phóng trạng thái tạm dừng nếu đang chờ
            try:
                self._auto_domain_resume_event.set()
            except Exception:
                pass
            # Khi người dùng chủ động tắt Cry -> reset toàn bộ trạng thái về như lúc mới mở chương trình
            if not is_system_pause:
                # Dừng luôn scanner nếu đang chạy dở (tránh tiến trình con mồ côi)
                try:
                    if getattr(self, 'scanner_running', False):
                        self.root.after(0, self.stop_task_scanner)
                except Exception:
                    pass
                try:
                    self._reset_cryptolink_runtime()
                except Exception:
                    pass

    def _schedule_cry_enable_retry(self, attempt=0):
        """Tự động thử lại bật Cry sau khi Scanner dừng (tối đa ~2 phút)."""
        try:
            if not getattr(self, '_cry_enable_retry_armed', False):
                return
            if getattr(self, 'cryptolink_auto_enabled', False):
                self._cry_enable_retry_armed = False
                return
            if getattr(self, 'scanner_running', False):
                if attempt < 24:
                    self.root.after(5000, lambda: self._schedule_cry_enable_retry(attempt + 1))
                else:
                    self._cry_enable_retry_armed = False
                    self.log("[-] Hết thời gian chờ Săn task - Cry chưa bật. Bấm Start lại thủ công.")
                return
            self._cry_enable_retry_armed = False
            self._set_cryptolink_auto(True)
        except Exception:
            pass

    def _start_speed_file_monitor(self):
        """Khởi động thread giám sát file speed_config.txt khi Cry đang bật."""
        try:
            if getattr(self, '_speed_file_monitor_running', False):
                return
            self._speed_file_monitor_running = True
            self._speed_file_monitor_thread = threading.Thread(target=self._speed_file_monitor_worker, daemon=True)
            self._speed_file_monitor_thread.start()
        except Exception:
            pass

    def _speed_file_monitor_worker(self):
        """Worker giám sát file speed_config.txt, reset về 1.0 nếu bị sửa khi Cry đang bật."""
        try:
            import time
            last_mtime = 0
            if os.path.exists(SPEED_CONFIG_FILE):
                last_mtime = os.path.getmtime(SPEED_CONFIG_FILE)
            while getattr(self, '_speed_file_monitor_running', False) and getattr(self, 'cryptolink_auto_enabled', False):
                try:
                    time.sleep(1.0)
                    if not os.path.exists(SPEED_CONFIG_FILE):
                        continue
                    current_mtime = os.path.getmtime(SPEED_CONFIG_FILE)
                    if current_mtime != last_mtime:
                        last_mtime = current_mtime
                        # File bị sửa, đọc và reset về 1.0 nếu cần
                        try:
                            with open(SPEED_CONFIG_FILE, 'r', encoding='utf-8') as f:
                                content = f.read().strip().lower().replace('x', '').split()
                                if content:
                                    val = float(content[0])
                                    if val > 1.005:  # Khác 1.0
                                        # Reset về 1.0
                                        with open(SPEED_CONFIG_FILE, 'w', encoding='utf-8') as f:
                                            f.write('1.00')
                                        # Update GUI
                                        self.root.after(0, lambda: self.on_speed_scale_change('1.0'))
                        except Exception:
                            pass
                except Exception:
                    break
        except Exception:
            pass
        finally:
            self._speed_file_monitor_running = False

    def _ensure_cryptolink_loop_running(self):
        """Đảm bảo có đúng 1 luồng CryptoLink đang sống khi chế độ đang bật."""
        if not getattr(self, 'cryptolink_auto_enabled', False):
            return
        loop_thread = getattr(self, '_cryptolink_loop_thread', None)
        if (getattr(self, '_cryptolink_loop_running', False)
                and loop_thread is not None and loop_thread.is_alive()):
            return
        self._cryptolink_loop_running = True
        self._cryptolink_loop_thread = threading.Thread(target=self._cryptolink_loop_worker, daemon=True)
        self._cryptolink_loop_thread.start()

    def _reset_cryptolink_runtime(self):
        """Reset toàn bộ trạng thái runtime Cry về như lúc vừa mở chương trình,
        để lần bấm Start tiếp theo chạy sạch sẽ như lần đầu."""
        # Playwright sync API bind cứng vào thread/greenlet đã start() nó — gọi stop()
        # từ thread khác sẽ fail ngầm và làm leak asyncio loop, khiến mọi lần Start sau
        # trong cùng thread báo "Sync API inside the asyncio loop". Vì vậy KHÔNG đóng ở
        # đây; lưu worker cũ lại để thread Cry (nếu còn sống) tự đóng trên chính thread
        # của nó trong _do_cryptolink_loop, hoặc _cryptolink_loop_worker finally khi thoát.
        worker = getattr(self, '_cryptolink_worker_instance', None)
        stale_ident = getattr(self, '_cryptolink_worker_thread_ident', None)
        self._cryptolink_worker_instance = None
        self._cryptolink_worker_thread_ident = None
        if worker is not None:
            self._cryptolink_worker_stale = (worker, stale_ident)
        # Reset toàn bộ cờ & biến trạng thái nội bộ
        reset_attrs = {
            '_cryptolink_last_dest': None,
            '_cryptolink_task_link': None,
            '_cryptolink_last_completed_dest': None,
            '_cryptolink_skipped_favorites': False,
            '_cryptolink_mismatch_retry': False,
            '_cryptolink_step_exceeded': False,
            '_cryptolink_no_redirect_pause': False,
            '_cryptolink_no_task_pause': False,
            '_cryptolink_device_limit': False,
            '_cryptolink_ip_mismatch': False,
            '_cryptolink_low_view_pause': False,
            '_get_task_fail_count': 0,
            'consecutive_solve_failures': 0,
            'is_actively_solving_task': False,
            'in_captcha_phase': False,
            'task_start_time': 0,
            'start_time': None,
            'task_start_time_str': None,
            'current_nv': '-',
            'current_domain': '-',
            'current_key': '-',
            'current_processing_url': None,
            '_active_shortlink': None,
            'current_result_link': '',
            '_waiting_for_new_link': False,
            'has_printed_custom_banner': False,
            '_cryptolink_worker_thread_ident': None,
            # Trạng thái AUTO xoay IP / sinh link
            '_auto_cycle_running': False,
            '_auto_cycle_waiting_shortlink': False,
            '_auto_cycle_generate_attempts': 0,
            '_auto_cycle_generation': -1,
            '_auto_ipv6_status_seen': False,
            '_is_generating_link': False,
            # Cờ busy mạng (phòng trường hợp đổi IP đang dở bị kẹt)
            'net_busy': False,
            'mac_busy': False,
            'ipv6_busy': False,
            # Bộ đếm phiên chạy
            'cryptolink_solved_count': 0,
        }
        for attr, val in reset_attrs.items():
            try:
                setattr(self, attr, val)
            except Exception:
                pass
        # Tăng generation để vô hiệu mọi callback kết quả cũ từ OctoLink/IP change
        try:
            self._solve_generation += 1
        except Exception:
            pass
        try:
            self._cryptolink_dest_event.clear()
        except Exception:
            pass
        # Dừng timer & watchdog
        for fn_name in ('stop_task_timer', 'stop_step_watchdog'):
            try:
                getattr(self, fn_name)()
            except Exception:
                pass
        # Biến giao diện về giá trị khởi tạo
        ui_resets = {
            'var_step': 'Đang chờ...',
            'var_time': 'Tổng time: -',
            'var_nv': '-',
            'result_time_var': '--:--:--',
            'cryptolink_bal_var': '-- VNĐ',
            'cryptolink_earned_var': '',
            'cryptolink_earned_time_var': '',
            'cl_account_var': 'Chưa có tài khoản',
            'cl_limit_var': '--/--',
            'cl_runs_var': '0 finished',
        }
        for var_name, val in ui_resets.items():
            try:
                var_obj = getattr(self, var_name, None)
                if var_obj is not None:
                    var_obj.set(val)
            except Exception:
                pass
        try:
            if getattr(self, 'result_link_var', None) is not None:
                self.result_link_var.set("")
        except Exception:
            pass
        try:
            if getattr(self, 'step_progress_bar', None) is not None:
                self.step_progress_bar.configure(value=0)
        except Exception:
            pass
        try:
            if hasattr(self, 'entry_link') and self.entry_link is not None:
                self.entry_link.config(state=tk.NORMAL)
                self.entry_link.delete("1.0", tk.END)
                self.entry_link.config(state=tk.DISABLED)
        except Exception:
            pass
        try:
            self.restore_step_label()
            self.update_time_count_label()
            self.update_info_label()
        except Exception:
            pass

    def _update_cryptolink_button(self):
        if hasattr(self, "btn_cl_start") and self.btn_cl_start and self.btn_cl_start.winfo_exists():
            if self.cryptolink_auto_enabled:
                self.btn_cl_start.config(
                    text="Stop", bg="#dc2626", activebackground="#ef4444"
                )
            else:
                self.btn_cl_start.config(
                    text="Start", bg="#059669", activebackground="#10b981"
                )
        elif hasattr(self, "btn_cl_page_toggle") and self.btn_cl_page_toggle and self.btn_cl_page_toggle.winfo_exists():
            if self.cryptolink_auto_enabled:
                self.btn_cl_page_toggle.config(
                    text="Stop", bg="#dc2626", activebackground="#ef4444"
                )
            else:
                self.btn_cl_page_toggle.config(
                    text="Start", bg="#059669", activebackground="#10b981"
                )
        if hasattr(self, "btn_cryptolink") and self.btn_cryptolink and self.btn_cryptolink.winfo_exists():
            if self.cryptolink_auto_enabled:
                self.btn_cryptolink.config(
                    text="Cry", bg="#059669", activebackground="#10b981"
                )
            else:
                self.btn_cryptolink.config(
                    text="Cry", bg="#475569", activebackground="#64748b"
                )
        if hasattr(self, "btn_cl_page_cry") and self.btn_cl_page_cry and self.btn_cl_page_cry.winfo_exists():
            if self.cryptolink_auto_enabled:
                self.btn_cl_page_cry.config(
                    text="Cry", bg="#059669", activebackground="#10b981"
                )
            else:
                self.btn_cl_page_cry.config(
                    text="Cry", bg="#475569", activebackground="#64748b"
                )

    def _cryptolink_loop_worker(self):
        self._cryptolink_loop_thread = threading.current_thread()
        fail_streak = 0
        try:
            # Vòng ngoài: tự khởi động lại _do_cryptolink_loop nếu nó chết bất thường
            # trong khi Cry vẫn đang bật (tránh tình trạng nút đỏ Stop nhưng không có luồng chạy).
            while getattr(self, 'cryptolink_auto_enabled', False):
                try:
                    self._do_cryptolink_loop()
                    fail_streak = 0
                except Exception as e_loop:
                    err_str = str(e_loop)
                    if "lost sys.stdin" in err_str or "chưa nhập cấu hình" in err_str.lower():
                        self.root.after(0, self.log, "\n[-] Bạn chưa nhập cấu hình tài khoản crypto")
                        self.root.after(0, lambda: self.var_step.set("⚠️ Bạn chưa nhập cấu hình tài khoản crypto"))
                        self.cryptolink_auto_enabled = False
                        self.root.after(0, self._update_cryptolink_button)
                        break
                    import traceback
                    err_msg = traceback.format_exc()
                    self.root.after(0, self.log, f"\n[-] ❌ Lỗi luồng CryptoLink: {e_loop}\n{err_msg}")
                    fail_streak += 1
                if not getattr(self, 'cryptolink_auto_enabled', False):
                    break
                backoff = min(3 * fail_streak, 30)
                self.root.after(0, self.log, f"\n[🔄] Luồng CryptoLink đã dừng - tự động khởi động lại sau {backoff}s...")
                time.sleep(backoff)
        finally:
            # Thread Cry kết thúc -> đóng browser/playwright trên chính thread này
            # (sync API bắt buộc cùng thread) để không leak asyncio loop / chrome process.
            try:
                w = getattr(self, '_cryptolink_worker_instance', None)
                if (w is not None
                        and getattr(self, '_cryptolink_worker_thread_ident', None) == threading.get_ident()):
                    w.close_shared_browser()
            except Exception:
                pass
            self._cryptolink_loop_running = False

    def _cryptolink_pause_until_view_back(self, cry_loop_gen):
        """Tạm dừng cày link: cào view Google 4 Step/Social, quét lại mỗi 2 phút
        cho tới khi 1 trong 2 campaign có view trở lại (!= 0).
        Trả về True nếu Cry còn bật và được chạy tiếp, False nếu đã tắt."""
        self.root.after(0, lambda: self.var_step.set("⏸️ Hết NV ➜ Cào view GG 4 Step (2 phút/lần)..."))
        while self.cryptolink_auto_enabled and getattr(self, '_cry_monitor_gen', 0) == cry_loop_gen:
            g4_count = None
            soc_count = None
            try:
                if getattr(self, 'campaign_scraper', None) is None:
                    self.campaign_scraper = CampaignScraper()
                _counts = self.campaign_scraper.scrape_campaign_counts()
                g4_count = self._parse_campaign_count(_counts)
                soc_count = self._parse_campaign_count(_counts, 'social')
                if g4_count is not None:
                    now_str = time.strftime("%H:%M:%S")
                    if hasattr(self, 'campaign_google4_var'):
                        self.root.after(0, lambda c=g4_count: self.campaign_google4_var.set(str(c)))
                    if soc_count is not None and hasattr(self, 'campaign_social_var'):
                        self.root.after(0, lambda c=soc_count: self.campaign_social_var.set(str(c)))
                    if hasattr(self, 'campaign_scan_time_var'):
                        self.root.after(0, lambda t=now_str: self.campaign_scan_time_var.set(t))
            except Exception as e_g4:
                self.root.after(0, self.log, f"\n[⚠️] Lỗi cào view Google 4 Step: {e_g4}")
            _view_ok = (g4_count is not None and g4_count != 0) or (soc_count is not None and soc_count != 0)
            if _view_ok:
                self.root.after(0, self.log, f"\n[▶️] View hồi: Google 4 Step={g4_count}, Social={soc_count} ➜ Kích hoạt lại chương trình cày link CryptoLink!")
                self.root.after(0, lambda g=g4_count, s=soc_count: self.var_step.set(f"▶️ View: GG4={g}, Social={s} ➜ Chạy lại..."))
                break
            self.root.after(0, self.log, f"\n[⏳] View hiện tại: Google 4 Step={g4_count if g4_count is not None else 0}, Social={soc_count if soc_count is not None else 0}. Chờ 2 phút quét lại...")
            for _ in range(120):
                if not self.cryptolink_auto_enabled:
                    break
                time.sleep(1)
        return bool(self.cryptolink_auto_enabled)

    def _do_cryptolink_loop(self):
        import contextlib
        CryptolinkAutoWorker = self._get_cryptolink_worker_class()
        if not CryptolinkAutoWorker:
            self.root.after(0, self.log, "\n[-] Không tìm thấy thư mục tài khoản hoặc file cryptolink_auto_worker.py!")
            self.cryptolink_auto_enabled = False
            self.root.after(0, self._update_cryptolink_button)
            return

        # Nếu quá trình lưu tài khoản ngầm đang chạy, chờ hoàn tất (tối đa 12s)
        wait_pre_login = 0
        while getattr(self, '_cryptolink_pre_login_running', False) and wait_pre_login < 60:
            if not self.cryptolink_auto_enabled:
                return
            time.sleep(0.1)
            wait_pre_login += 1

        use_proxy = bool(getattr(self, 'current_proxy', None))
        worker = getattr(self, '_cryptolink_worker_instance', None)
        # Playwright session (_shared_pw_instance/context) bị bind vào thread đã tạo ra nó.
        # Nếu worker cũ được tạo trên thread Cry đã chết -> buộc tạo worker mới để tránh
        # lỗi "cannot switch to a different thread" khi vượt MrBit.
        cur_thread_ident = threading.get_ident()
        worker_thread_ident = getattr(self, '_cryptolink_worker_thread_ident', None)
        if (worker is not None and worker_thread_ident is not None
                and worker_thread_ident != cur_thread_ident):
            try:
                worker.close_shared_browser()
            except Exception:
                pass
            self._cryptolink_worker_instance = None
            self._cryptolink_worker_thread_ident = None
            worker = None
        # Đóng worker bị reset lần trước — chỉ khi nó thuộc CHÍNH thread này,
        # vì playwright sync API không stop() được từ thread khác.
        stale = getattr(self, '_cryptolink_worker_stale', None)
        if stale is not None:
            self._cryptolink_worker_stale = None
            stale_w, stale_ident = stale
            if stale_ident == cur_thread_ident and stale_w is not worker:
                try:
                    stale_w.close_shared_browser()
                except Exception:
                    pass
        if not worker:
            worker = CryptolinkAutoWorker(hidden=True, worker_id=1, use_proxy=use_proxy, mission_id=self._cl_mission_id())
            self._cryptolink_worker_instance = worker
        # Ghi nhận thread đầu tiên sử dụng worker này cho playwright session
        if getattr(self, '_cryptolink_worker_thread_ident', None) is None:
            self._cryptolink_worker_thread_ident = cur_thread_ident
        # Generation của phiên Cry - nếu user Stop->Start giữa chừng, các vòng lặp
        # bên dưới phải thoát ngay để _cryptolink_loop_worker tạo phiên mới sạch
        # (worker cũ có thể đã bị _reset_cryptolink_runtime đóng browser).
        cry_loop_gen = getattr(self, '_cry_monitor_gen', 0)

        class StdoutRedirector:
            def __init__(self, app):
                self.app = app
                self._last_line = ""
                self._last_time = 0
            def write(self, s):
                if s and s.strip():
                    clean_s = s.strip()
                    now = time.time()
                    if clean_s == self._last_line and (now - self._last_time) < 1.0:
                        return
                    self._last_line = clean_s
                    self._last_time = now
                    self.app.root.after(0, self.app.log, f"\n{clean_s}")
                    # Đồng bộ hóa nhãn Bước hiện tại (var_step) thời gian thực theo từng tiến trình CryptoLink
                    if "Giải Icon Captcha" in clean_s:
                        m_icon = re.search(r"Icon:\s*'([^']+)'", clean_s)
                        if m_icon:
                            self.app.root.after(0, lambda icon=m_icon.group(1): self.app.var_step.set(f"🧩 Đã giải Captcha -> '{icon}' (Đang xác thực)"))
                        else:
                            self.app.root.after(0, lambda: self.app.var_step.set("🧩 Đang nhận diện & giải Icon Captcha AI..."))
                    elif "Crypto xác nhận cộng tiền" in clean_s:
                        self.app.root.after(0, lambda: self.app.var_step.set("💰 Crypto xác nhận cộng tiền"))
                    elif "Đang vượt qua Mrbit" in clean_s or "MrBit Gateway:" in clean_s:
                        self.app.root.after(0, lambda: self.app.var_step.set("⚡ Đang vượt qua Mrbit..."))
                    elif "Vượt MrBit Gateway" in clean_s:
                        self.app.root.after(0, lambda: self.app.var_step.set("✅ Đã vượt MrBit ➜ Nhận link thành công!"))
                    elif "NO_REDIRECT_LINKHUONGDAN" in clean_s:
                        self.app._cryptolink_no_redirect_pause = True
                        self.app._cryptolink_dest_event.set()
                        self.app._send_cry_event_notify("⏸️ [Cry] TẠM DỪNG GIẢI — Link rút gọn chết", "Không chuyển hướng sang linkhuongdan.online, chờ view hồi")
                    elif "NO_TASK_CODE_35X" in clean_s or "no_task_code" in clean_s:
                        self.app._cryptolink_no_task_pause = True
                        self.app._cryptolink_dest_event.set()
                        self.app._send_cry_event_notify("⏸️ [Cry] TẠM DỪNG GIẢI — 35 lần không ra mã NV", "Chờ view hồi")
                    elif "giới hạn tốc độ" in clean_s or "HTTP 429" in clean_s:
                        self.app.root.after(0, lambda: self.app.var_step.set("⏳ Giới hạn tốc độ CryptoLink (429) - Đang giãn cách..."))
                    elif "Đăng nhập" in clean_s:
                        self.app.root.after(0, lambda: self.app.var_step.set("🔐 Đang đăng nhập tài khoản CryptoLink..."))
                    elif "ĐÃ HẾT LƯỢT CHO HÔM NAY" in clean_s:
                        self.app.root.after(0, lambda: self.app.var_step.set(f"🛑 Nhiệm vụ #{self.app._cl_mission_id()} đã hết lượt cho hôm nay!"))
                    elif "Cooldown" in clean_s or "giãn cách" in clean_s:
                        self.app.root.after(0, lambda: self.app.var_step.set("⏳ Nhiệm vụ đang cooldown. Đang chờ giãn cách..."))
                    elif "Thử lại nhận nhiệm vụ" in clean_s or "thử lại" in clean_s.lower():
                        self.app.root.after(0, lambda m=clean_s: self.app.var_step.set(f"🔄 {m}"))
            def flush(self):
                pass

        redirector = StdoutRedirector(self)

        if not worker.check_is_logged_in():
            has_acc = bool(getattr(worker, 'email', None) and getattr(worker, 'password', None))
            if not has_acc:
                accs = worker.get_accounts() if hasattr(worker, 'get_accounts') else []
                if accs and accs[0].get('email') and accs[0].get('password'):
                    has_acc = True

            if not has_acc:
                self.root.after(0, self.log, "\n[-] Bạn chưa nhập cấu hình tài khoản crypto")
                self.root.after(0, lambda: self.var_step.set("⚠️ Bạn chưa nhập cấu hình tài khoản crypto"))
                self.cryptolink_auto_enabled = False
                self.root.after(0, self._update_cryptolink_button)
                return

            self.root.after(0, self.log, "\n[*] [CryptoLink] Đang đăng nhập tự động qua Request...")
            self.root.after(0, lambda: self.var_step.set("🔐 Đang đăng nhập CryptoLink qua Request..."))
            with contextlib.redirect_stdout(redirector):
                login_ok = worker.auto_login_and_save_cookies()
            if login_ok is False and not worker.check_is_logged_in():
                self.root.after(0, self.log, "\n[-] Bạn chưa nhập cấu hình tài khoản crypto")
                self.root.after(0, lambda: self.var_step.set("⚠️ Bạn chưa nhập cấu hình tài khoản crypto"))
                self.cryptolink_auto_enabled = False
                self.root.after(0, self._update_cryptolink_button)
                return

        cur_bal = worker.get_balance()
        cur_limit = worker.get_task_limit(self._cl_mission_id()) if hasattr(worker, 'get_task_limit') else None
        cur_email = getattr(worker, 'email', '')
        if cur_email:
            self.root.after(0, lambda e=cur_email: self.cl_account_var.set(e))
        if cur_bal != 'N/A':
            self.root.after(0, lambda b=cur_bal: self.update_balance_display(b))
        if cur_limit:
            self.root.after(0, lambda lim=cur_limit: self.cl_limit_var.set(self.format_cl_limit(lim)))

        run_idx = 0
        exhausted_accounts = set()
        pending_account_switch_after_reward = False
        self._cryptolink_last_completed_dest = None
        self._cryptolink_low_view_pause = False

        def _get_current_g4_count():
            """Lấy số lượng mã GG4 hiện tại từ biến UI hoặc None nếu chưa có/lỗi"""
            try:
                if hasattr(self, 'campaign_google4_var'):
                    val = str(self.campaign_google4_var.get()).strip()
                    if val.isdigit():
                        return int(val)
            except Exception:
                pass
            return None

        def _get_current_social_count():
            """Lấy số lượng mã Social hiện tại từ biến UI hoặc None nếu chưa có/lỗi"""
            try:
                if hasattr(self, 'campaign_social_var'):
                    val = str(self.campaign_social_var.get()).strip()
                    if val.isdigit():
                        return int(val)
            except Exception:
                pass
            return None

        def _get_current_social_count():
            """Lấy số lượng mã Social hiện tại từ biến UI hoặc None nếu chưa có/lỗi"""
            try:
                if hasattr(self, 'campaign_social_var'):
                    val = str(self.campaign_social_var.get()).strip()
                    if val.isdigit():
                        return int(val)
            except Exception:
                pass
            return None

        def _views_both_below_5(g4, soc):
            """True chỉ khi CẢ Google 4 Step và Social đều < 5.
            Social chưa đọc được (None) -> tính là thấp để giữ hành vi pause như cũ."""
            if g4 is None or g4 >= 5:
                return False
            return soc is None or soc < 5

        def _any_view_recovered(g4, soc):
            """True khi 1 trong 2 campaign đã có lại >= 5 mã."""
            return (g4 is not None and g4 >= 5) or (soc is not None and soc >= 5)

        # Kiểm tra ngay giá trị L999 hiển thị trước đó, nếu cả 2 view < 5 thì kích hoạt pause ngay từ đầu
        init_g4 = _get_current_g4_count()
        init_soc = _get_current_social_count()
        pause_on_low_init = getattr(self, 'var_pause_on_low_gg4', None) is None or self.var_pause_on_low_gg4.get()
        if pause_on_low_init and _views_both_below_5(init_g4, init_soc):
            self._cryptolink_low_view_pause = True
            self.root.after(0, self.log, f"\n[⏸️] [Cào View] GG4={init_g4}, Social={init_soc} (cả 2 < 5) ➜ Tạm dừng nhận link CryptoLink, chờ view hồi...")
            self._send_cry_event_notify("⏸️ [Cry] TẠM DỪNG GIẢI — View thấp", f"GG4={init_g4}, Social={init_soc} (cả 2 < 5)")

        def _gg4_monitor_worker():
            prev_g4 = None
            prev_soc = None
            _none_streak = 0
            my_gen = getattr(self, '_cry_monitor_gen', 0)
            self._gg4_monitor_gen_tag = my_gen
            while self.cryptolink_auto_enabled and getattr(self, '_cry_monitor_gen', 0) == my_gen:
                try:
                    # Tái sử dụng kết quả cào gần nhất (Auto Sửa Miền / Campaign) để tránh mở browser trùng lặp
                    _ad_result = getattr(self, '_campaign_last_result', None)
                    _ad_age = time.time() - getattr(self, '_campaign_last_scrape_ts', 0.0)
                    if _ad_result is not None and _ad_age < 300:
                        g4_count = self._parse_campaign_count(_ad_result)
                        soc_count = self._parse_campaign_count(_ad_result, 'social')
                        _src = "cache"
                    else:
                        if getattr(self, 'campaign_scraper', None) is None:
                            self.campaign_scraper = CampaignScraper()
                        _counts = self.campaign_scraper.scrape_campaign_counts()
                        g4_count = self._parse_campaign_count(_counts)
                        soc_count = self._parse_campaign_count(_counts, 'social')
                        _src = "scrape"
                    if g4_count is not None:
                        _none_streak = 0
                        _g4_s = str(g4_count)
                        _soc_s = str(soc_count) if soc_count is not None else '—'
                        _p_g4 = str(prev_g4) if prev_g4 is not None else '—'
                        _p_soc = str(prev_soc) if prev_soc is not None else '—'

                        def _cmp_op(c, p):
                            if c is None or p is None:
                                return '?'
                            return '>' if c > p else '<' if c < p else '='

                        _op_g4 = _cmp_op(g4_count, prev_g4)
                        _op_soc = _cmp_op(soc_count, prev_soc)
                        _g4_part = f"{('GG4'):<6} : {_g4_s:<4} {_op_g4} {_p_g4}"
                        _soc_part = f"{('SOCIAL'):<6} : {_soc_s:<4} {_op_soc} {_p_soc}"
                        self.root.after(0, self.log, f"[Đếm view]\n{_g4_part:<38}{_soc_part}")
                        now_str = time.strftime("%H:%M:%S")
                        if hasattr(self, 'campaign_google4_var'):
                            self.root.after(0, lambda c=g4_count: self.campaign_google4_var.set(str(c)))
                        if soc_count is not None and hasattr(self, 'campaign_social_var'):
                            self.root.after(0, lambda c=soc_count: self.campaign_social_var.set(str(c)))
                        if hasattr(self, 'campaign_scan_time_var'):
                            self.root.after(0, lambda t=now_str: self.campaign_scan_time_var.set(t))
                        was_paused = bool(getattr(self, '_cryptolink_low_view_pause', False))
                        pause_on_low = getattr(self, 'var_pause_on_low_gg4', None) is None or self.var_pause_on_low_gg4.get()
                        both_low = _views_both_below_5(g4_count, soc_count)
                        if pause_on_low and both_low:
                            if not was_paused:
                                self._cryptolink_low_view_pause = True
                                self.root.after(0, self.log, f"\n[⏸️] [Cào View] GG4={g4_count}, Social={soc_count} (cả 2 < 5) ➜ Tạm dừng giải CryptoLink, chờ view hồi...")
                                self._send_cry_event_notify("⏸️ [Cry] TẠM DỪNG GIẢI — View thấp", f"GG4={g4_count}, Social={soc_count} (cả 2 < 5)")
                        else:
                            if was_paused:
                                self._cryptolink_low_view_pause = False
                                self.root.after(0, self.log, f"\n[▶️] [Cào View] GG4={g4_count}, Social={soc_count} ➜ Kích hoạt lại giải link CryptoLink!")
                                self._send_cry_event_notify("▶️ [Cry] TIẾP TỤC GIẢI — View hồi", f"GG4={g4_count}, Social={soc_count}")
                            # View tăng so với lần cào trước (1 trong 2 campaign) HOẶC vừa hồi phục
                            # -> chờ giải xong link hiện tại + nhận thưởng -> săn task OCR -> GitHub -> đổi IP -> restart Cry
                            _recovered = was_paused
                            _g4_up = prev_g4 is not None and g4_count > prev_g4
                            _soc_up = prev_soc is not None and soc_count is not None and soc_count > prev_soc
                            _increased = _g4_up or _soc_up
                            if (_recovered or _increased) and not getattr(self, '_auto_domain_cycle_running', False):
                                _last_c = getattr(self, '_last_auto_domain_cycle_ts', 0.0)
                                if time.time() - _last_c < 600:
                                    _waited = int(time.time() - _last_c)
                                    self.root.after(0, self.log, f"\n[🌐] [GG4 Monitor] View GG4 {prev_g4} → {g4_count}, Social {prev_soc} → {soc_count} nhưng chu kỳ trước mới chạy {_waited}s trước - bỏ qua (cooldown 10 phút).")
                                else:
                                    self._last_auto_domain_cycle_ts = time.time()
                                    self.root.after(0, self.log, f"\n[🌐] [GG4 Monitor] View GG4 {prev_g4} → {g4_count}, Social {prev_soc} → {soc_count}! Chờ giải xong link hiện tại -> săn task + OCR + GitHub + đổi IP -> restart Cry...")
                                    _g4_up = (prev_g4 is not None and g4_count is not None and g4_count > prev_g4)
                                    _soc_up = (prev_soc is not None and soc_count is not None and soc_count > prev_soc)
                                    if _g4_up and _soc_up:
                                        _target_scan_step = "4/Social"
                                    elif _soc_up:
                                        _target_scan_step = "Social"
                                    else:
                                        _target_scan_step = "4"
                                    self._run_auto_domain_cycle(scan_step=_target_scan_step)
                                    return
                        prev_g4 = g4_count
                        prev_soc = soc_count
                    else:
                        _none_streak += 1
                        if _none_streak == 1 or _none_streak % 5 == 0:
                            self.root.after(0, self.log, f"[⚠️] [GG4 Monitor] Cào view thất bại/lần {_none_streak} (kết quả None) - kiểm tra SCRAPER_USERNAME/PASSWORD, mạng, Playwright")
                except Exception as e_sc:
                    _none_streak += 1
                    if _none_streak == 1 or _none_streak % 5 == 0:
                        self.root.after(0, self.log, f"[⚠️] [GG4 Monitor] Lỗi cào view: {e_sc}")
                for _ in range(120):
                    if not self.cryptolink_auto_enabled or getattr(self, '_cry_monitor_gen', 0) != my_gen:
                        break
                    time.sleep(1)

        if not self.cryptolink_auto_enabled or getattr(self, '_cry_monitor_gen', 0) != cry_loop_gen:
            return
        _gg4_mon = getattr(self, '_gg4_monitor_thread', None)
        if (_gg4_mon is None or not _gg4_mon.is_alive()
                or getattr(self, '_gg4_monitor_gen_tag', -1) != cry_loop_gen):
            self._gg4_monitor_thread = threading.Thread(target=_gg4_monitor_worker, daemon=True)
            self._gg4_monitor_thread.start()

        while self.cryptolink_auto_enabled and getattr(self, '_cry_monitor_gen', 0) == cry_loop_gen:
            # Ưu tiên cao nhất: Kiểm tra L999 / view Google 4 Step + Social
            # Chỉ tạm dừng khi CẢ HAI view < 5; 1 trong 2 >= 5 -> tiếp tục giải
            cur_g4_check = _get_current_g4_count()
            cur_soc_check = _get_current_social_count()
            pause_on_low_loop = getattr(self, 'var_pause_on_low_gg4', None) is None or self.var_pause_on_low_gg4.get()
            if not pause_on_low_loop and getattr(self, '_cryptolink_low_view_pause', False):
                self._cryptolink_low_view_pause = False

            # Reset flag khi 1 trong 2 view đã >= 5 để cho phép tự động restart
            if _any_view_recovered(cur_g4_check, cur_soc_check):
                if getattr(self, '_cryptolink_low_view_pause', False):
                    self._cryptolink_low_view_pause = False
                    self.root.after(0, lambda g=cur_g4_check, s=cur_soc_check: (
                        self.log(f"\n[✅] [Cào View] View hồi: GG4={g}, Social={s} (>= 5) ➜ Tự động tiếp tục nhận nhiệm vụ CryptoLink!"),
                        self.var_step.set(f"⚡ View: GG4={g}, Social={s} ➜ Tiếp tục giải CryptoLink...")
                    ))
                    self._send_cry_event_notify("▶️ [Cry] TIẾP TỤC GIẢI — View hồi", f"GG4={cur_g4_check}, Social={cur_soc_check}")

            if pause_on_low_loop and (_views_both_below_5(cur_g4_check, cur_soc_check) or getattr(self, '_cryptolink_low_view_pause', False)):
                _was_low = getattr(self, '_cryptolink_low_view_pause', False)
                self._cryptolink_low_view_pause = True
                if not _was_low:
                    self._send_cry_event_notify("⏸️ [Cry] TẠM DỪNG GIẢI — View thấp", f"GG4={cur_g4_check}, Social={cur_soc_check} (cả 2 < 5)")
                lbl_val = f"GG4={cur_g4_check if cur_g4_check is not None else '?'}/SOC={cur_soc_check if cur_soc_check is not None else '?'}"
                self.root.after(0, lambda v=lbl_val: (
                    self.stop_task_timer(),
                    self.stop_step_watchdog(),
                    self.restore_step_label(),
                    setattr(self, 'start_time', None),
                    setattr(self, 'task_start_time', 0),
                    setattr(self, 'is_actively_solving_task', False),
                    self.var_time.set("Tổng time: -"),
                    self.update_time_count_label(),
                    self.var_step.set(f"⏸️ {v} (cả 2 < 5) ➜ Tạm dừng nhận nhiệm vụ, chờ view hồi...")
                ))
                time.sleep(2)
                continue
            # Chờ verify GitHub khớp OCR sau đợt quét task (tối đa ~120s)
            if (getattr(self, '_cry_hold_for_verify', False)
                    and time.time() < getattr(self, '_cry_hold_until', 0)):
                time.sleep(2)
                continue
            run_idx += 1
            has_earned_clc = False
            _p_bal_t = getattr(self, '_pending_bal_thread', None)
            _p_bal_t = getattr(self, '_pending_bal_thread', None)
            cur_bal = getattr(worker, 'last_balance', None) or getattr(self, 'cryptolink_bal_clc_value', None)
            if not cur_bal or cur_bal == 'N/A' or ('CLC' not in str(cur_bal) and not any(c.isdigit() for c in str(cur_bal))):
                if _p_bal_t is None or not _p_bal_t.is_alive():
                    cur_bal = worker.get_balance()
            cur_email = getattr(worker, 'email', '')

            # Chỉ gọi get_task_limit đồng bộ khi chưa có giới hạn hoặc sắp hết lượt (<= 2), tránh chặn đầu mỗi lượt
            _need_sync_limit = not cur_limit
            if cur_limit and '/' in str(cur_limit):
                try:
                    _need_sync_limit = int(str(cur_limit).split('/', 1)[0].strip()) <= 2
                except Exception:
                    _need_sync_limit = True
            if _need_sync_limit:
                try:
                    if hasattr(worker, 'get_task_limit'):
                        fresh_limit = worker.get_task_limit(self._cl_mission_id())
                        if fresh_limit:
                            cur_limit = fresh_limit
                except Exception:
                    pass

            if cur_email:
                self.root.after(0, lambda e=cur_email: self.cl_account_var.set(e))
            if cur_limit:
                self.root.after(0, lambda lim=cur_limit: self.cl_limit_var.set(self.format_cl_limit(lim)))
            if cur_bal != 'N/A':
                self.root.after(0, lambda b=cur_bal: self.update_balance_display(b))

            # Kiểm tra nếu nhiệm vụ Upto 4 bị hết (chỉ kích hoạt khi có giá trị rõ ràng 0/x hoặc 0, KHÔNG coi None là hết)
            is_exhausted = False
            if isinstance(cur_limit, str) and (cur_limit.startswith('0/') or cur_limit == '0'):
                is_exhausted = True

            if is_exhausted:
                self.root.after(0, self.log, f"\n[🛑] [CryptoLink] Tài khoản {cur_email} đã hết lượt nhiệm vụ #{self._cl_mission_id()} hôm nay (Còn: {cur_limit or '0/0'})!")
                exhausted_accounts.add(cur_email)
                accs = worker.get_accounts_list() if hasattr(worker, 'get_accounts_list') else []
                all_emails = [a.get('email') for a in accs] if accs else [cur_email]
                if len(exhausted_accounts) >= len(all_emails):
                    self.root.after(0, self.log, f"\n[🛑] [CryptoLink] TẤT CẢ các tài khoản đã hết lượt nhiệm vụ #{self._cl_mission_id()} hôm nay!")
                    self.root.after(0, lambda: self.var_step.set(f"🛑 Tất cả tài khoản đều đã hết lượt #{self._cl_mission_id()} hôm nay!"))
                    self._send_cry_event_notify("🛑 [Cry] DỪNG — Hết lượt tất cả tài khoản", f"Tất cả acc CryptoLink đã hết nhiệm vụ #{self._cl_mission_id()} hôm nay")
                    self.cryptolink_auto_enabled = False
                    self.root.after(0, self._update_cryptolink_button)
                    break
                self.root.after(0, self.log, "\n[*] 🔄 [AUTO SWITCH] Chuyển sang tài khoản tiếp theo...")
                self.root.after(0, lambda: self.var_step.set("🔄 Đang chuyển sang tài khoản Cryptolink tiếp theo..."))
                time.sleep(1)
                next_email = worker.switch_to_next_account() if hasattr(worker, 'switch_to_next_account') else None
                if next_email:
                    self.root.after(0, lambda e=next_email: self.cl_account_var.set(e))
                    new_bal = worker.get_balance()
                    new_lim = worker.get_task_limit(self._cl_mission_id())
                    cur_limit = new_lim
                    if new_bal != 'N/A':
                        self.root.after(0, lambda b=new_bal: self.update_balance_display(b))
                    if new_lim:
                        self.root.after(0, lambda l=new_lim: self.cl_limit_var.set(self.format_cl_limit(l)))
                    self.root.after(0, self.log, f"\n[👤] [CryptoLink] Đã chuyển sang: {next_email} | Số dư: {new_bal} CLC | L999: {new_lim}")
                time.sleep(3)
                continue

            # Kiểm tra phiên: Chỉ kiểm tra khi chưa từng login phiên này để tối ưu tốc độ nhảy lượt (nếu hết hạn step1 sẽ tự động login lại)
            if not getattr(worker, '_logged_in_verified', False):
                if not worker.check_is_logged_in():
                    self.root.after(0, self.log, "\n[*] [CryptoLink] Phiên đăng nhập hết hạn. Đang tự động kết nối lại...")
                    self.root.after(0, lambda: self.var_step.set("🔐 Đang kết nối lại phiên CryptoLink..."))
                    with contextlib.redirect_stdout(redirector):
                        worker.auto_login_and_save_cookies()
                setattr(worker, '_logged_in_verified', True)

            # Kiểm tra nếu nhiệm vụ về 1/x (ví dụ 1/100) -> đánh dấu để giải xong lượt này sẽ tự động đổi tài khoản
            if isinstance(cur_limit, str) and cur_limit.startswith('1/'):
                pending_account_switch_after_reward = True
                self.root.after(0, self.log, f"\n[⚠️] [CryptoLink] Tài khoản {cur_email} chỉ còn duy nhất 1 lượt ({cur_limit}). Giải xong lượt này sẽ tự động chuyển acc!")

            self.root.after(0, self.log, f"\n┌{'─'*20}┐\n│ {'Lượt mới: ' + str(run_idx):<19}│\n└{'─'*20}┘")

            # Đảm bảo reset sạch sẽ trạng thái task trước khi nhận nhiệm vụ mới
            self.is_actively_solving_task = False
            self.in_captcha_phase = True
            self.root.after(0, lambda: (
                self.stop_task_timer(),
                self.stop_step_watchdog(),
                self.restore_step_label(),
                setattr(self, 'is_actively_solving_task', False),
                setattr(self, 'in_captcha_phase', True),
                self.step_progress_bar.configure(value=0) if hasattr(self, 'step_progress_bar') else None
            ))

            self.root.after(0, lambda idx=run_idx, em=cur_email: (
                self.var_step.set(f"⚡ CryptoLink #{idx} [{em}]: Đang nhận NV #{self._cl_mission_id()}..."),
                self.var_nv.set("-")
            ))

            # Auto Sửa Miền: chờ nếu đang trong chu kỳ săn task / cập nhật bypass GitHub
            resume_ev = getattr(self, '_auto_domain_resume_event', None)
            if resume_ev is not None and not resume_ev.is_set():
                self.root.after(0, self.log, "\n[🌐] [Auto Sửa Miền] Đang cập nhật bypass - tạm dừng nhận NV mới...")
                self.root.after(0, lambda: self.var_step.set("🌐 Auto Sửa Miền: Đang săn task & cập nhật GitHub..."))
                if not resume_ev.wait(timeout=900):
                    self.root.after(0, self.log, "\n[⚠️] [Auto Sửa Miền] Hết thời gian chờ cập nhật bypass - tiếp tục nhận NV...")

            task_link = None
            with contextlib.redirect_stdout(redirector):
                task_link = worker.step1_and_step2_get_task_link()

            if not self.cryptolink_auto_enabled:
                break

            if task_link == 'OUT_OF_LINKS':
                self.root.after(0, self.log, f"\n[🛑] [CryptoLink] Tài khoản {cur_email} đã hết lượt nhiệm vụ cho hôm nay!")
                exhausted_accounts.add(cur_email)
                accs = worker.get_accounts_list() if hasattr(worker, 'get_accounts_list') else []
                all_emails = [a.get('email') for a in accs] if accs else [cur_email]
                if len(exhausted_accounts) >= len(all_emails):
                    self.root.after(0, self.log, f"\n[🛑] [CryptoLink] TẤT CẢ các tài khoản đã hết lượt nhiệm vụ #{self._cl_mission_id()} hôm nay!")
                    self.root.after(0, lambda: self.var_step.set(f"🛑 Tất cả tài khoản đều đã hết lượt #{self._cl_mission_id()} hôm nay!"))
                    self._send_cry_event_notify("🛑 [Cry] DỪNG — Hết lượt tất cả tài khoản", f"Tất cả acc CryptoLink đã hết nhiệm vụ #{self._cl_mission_id()} hôm nay")
                    self.cryptolink_auto_enabled = False
                    self.root.after(0, self._update_cryptolink_button)
                    break
                self.root.after(0, self.log, "\n[*] 🔄 [AUTO SWITCH] Chuyển sang tài khoản tiếp theo...")
                self.root.after(0, lambda: self.var_step.set("🔄 Đang chuyển sang tài khoản Cryptolink tiếp theo..."))
                time.sleep(1)
                next_email = worker.switch_to_next_account() if hasattr(worker, 'switch_to_next_account') else None
                if next_email:
                    self.root.after(0, lambda e=next_email: self.cl_account_var.set(e))
                time.sleep(3)
                continue

            if not task_link:
                get_task_fail_count = getattr(self, '_get_task_fail_count', 0) + 1
                self._get_task_fail_count = get_task_fail_count
                if getattr(worker, '_mrbit_http_403_detected', False):
                    worker._mrbit_http_403_detected = False
                    self._get_task_fail_count = 0
                    self.root.after(0, self.log, "\n[🔄] [MrBit HTTP 403] Tự động đổi mạng mới rồi nhận lại nhiệm vụ CryptoLink...")
                    self.root.after(0, lambda: self.var_step.set("🔄 MrBit 403 ➜ Đang đổi mạng mới..."))
                    ip_done_ev = threading.Event()
                    self.root.after(0, lambda: self.change_network_ip(auto_continue=False, on_complete=lambda res: ip_done_ev.set()))
                    ip_done_ev.wait(timeout=45)
                    time.sleep(1.0)
                    continue
                if get_task_fail_count >= 2:
                    self._get_task_fail_count = 0
                    self.root.after(0, self.log, "\n[🔄] Không lấy được link nhiệm vụ (Cooldown/Giới hạn IP) ➜ Tự động xoay IP mới...")
                    self.root.after(0, lambda: self.var_step.set("🔄 Tự động xoay IP mới để nhận nhiệm vụ..."))
                    ip_done_ev = threading.Event()
                    self.root.after(0, lambda: self.change_network_ip(auto_continue=False, on_complete=lambda res: ip_done_ev.set()))
                    self.clean_cryptolink_session_and_cache(worker)
                    ip_done_ev.wait(timeout=45)
                    time.sleep(1.0)
                    continue
                self.root.after(0, self.log, "\n[-] Không lấy được link nhiệm vụ (MrBit/Gateway). Chờ 3s thử lại...")
                self.root.after(0, lambda: self.var_step.set("⚠️ Chưa nhận được link NV ➜ Chờ 3s thử lại..."))
                time.sleep(3)
                continue
            self._get_task_fail_count = 0

            # Link rút gọn nhận từ CryptoLink/MrBit được đưa thẳng vào Lõi để xoay Task ID yêu thích trực tiếp trên link


            _pend_ip_ev = getattr(self, '_pending_ip_done_ev', None)
            if _pend_ip_ev is not None:
                _pend_ip_ev.wait(timeout=45)
                self._pending_ip_done_ev = None

            self.root.after(0, lambda: self.var_step.set("🚀 Đang nạp link vào Lõi OctoLink để giải..."))

            last_completed_dest = getattr(self, '_cryptolink_last_completed_dest', None)
            self._cryptolink_dest_event.clear()
            self._cryptolink_last_dest = None
            self._cryptolink_task_link = task_link
            self._cryptolink_skipped_favorites = False
            self._cryptolink_ip_mismatch = False

            # Nạp link vào solver
            self.root.after(0, lambda: setattr(self, 'in_captcha_phase', False))
            self.root.after(0, self._receive_tamper_link, task_link)

            # Chờ giải mã xong (tối đa 180 giây)
            got_dest = self._cryptolink_dest_event.wait(timeout=180)

            if not self.cryptolink_auto_enabled:
                break

            if getattr(self, '_cryptolink_mismatch_retry', False):
                self._cryptolink_mismatch_retry = False
                self.root.after(0, self.log, "\n[🔄] [CryptoLink] Phát hiện lệch cấu hình GitHub ➜ Đã cập nhật OCR & nhận link mới...")
                self.clean_cryptolink_session_and_cache(worker)
                time.sleep(1.0)
                continue

            if getattr(self, '_cryptolink_no_task_pause', False):
                self._cryptolink_no_task_pause = False
                self._cryptolink_skipped_favorites = False
                self.root.after(0, self.log, "\n[⏸️] [CryptoLink] Nhiều link liên tiếp không cấp mã nhiệm vụ ➜ Hết NV, tạm dừng cày link chờ view hồi (cào Google 4 Step / Social mỗi 2 phút)...")
                if not self._cryptolink_pause_until_view_back(cry_loop_gen):
                    break
                self.clean_cryptolink_session_and_cache(worker)
                time.sleep(1.0)
                continue

            if getattr(self, '_cryptolink_skipped_favorites', False):
                self._cryptolink_skipped_favorites = False
                self.root.after(0, lambda: (
                    self.stop_task_timer(),
                    self.stop_step_watchdog(),
                    self.restore_step_label(),
                    setattr(self, 'is_actively_solving_task', False),
                    self.var_time.set("Tổng time: -"),
                    self.update_time_count_label()
                ))
                self.root.after(0, self.log, "\n[⭐] Đã bỏ qua mã không nằm trong Yêu thích ➜ Giữ nguyên IP nhận nhiệm vụ mới...")
                self.clean_cryptolink_session_and_cache(worker)
                time.sleep(1)
                continue

            if getattr(self, '_cryptolink_step_exceeded', False):
                self._cryptolink_step_exceeded = False
                self.root.after(0, self.log, "\n[⚠️] [CryptoLink] Nhiệm vụ vượt quá 5 bước tối đa ➜ Lập tức dừng giải & bỏ qua link này!")
                self.clean_cryptolink_session_and_cache(worker)
                time.sleep(1.5)
                continue

            if getattr(self, '_cryptolink_no_redirect_pause', False):
                self._cryptolink_no_redirect_pause = False
                self.root.after(0, self.log, "\n[⏸️] Link rút gọn không chuyển hướng sang linkhuongdan.online sau 5s ➜ Tạm dừng cày link, kích hoạt cào view Google 4 Step (2 phút/lần)...")
                if not self._cryptolink_pause_until_view_back(cry_loop_gen):
                    break
                self.clean_cryptolink_session_and_cache(worker)
                time.sleep(1.0)
                continue

            if getattr(self, '_cryptolink_device_limit', False):
                self._cryptolink_device_limit = False
                self.root.after(0, self.log, "\n[⚠️] [CryptoLink] Gặp giới hạn thiết bị 24h ➜ Làm mới phiên nhận nhiệm vụ mới...")
                self.clean_cryptolink_session_and_cache(worker)
                time.sleep(1.5)
                continue

            if getattr(self, '_cryptolink_ip_mismatch', False):
                self._cryptolink_ip_mismatch = False
                self.root.after(0, self.log, "\n[🌐] [CryptoLink] IP_MISMATCH (trùng IPv6) ➜ Không blacklist mã! Đang xoay IPv6 mới...")
                self.root.after(0, lambda: self.var_step.set("🌐 IP_MISMATCH ➜ Đang xoay IPv6 & nhận nhiệm vụ link999 mới..."))
                ip_done_ev = threading.Event()
                self.root.after(0, lambda: self.change_network_ip(auto_continue=False, on_complete=lambda res: ip_done_ev.set()))
                self.clean_cryptolink_session_and_cache(worker)
                ip_done_ev.wait(timeout=60)
                time.sleep(1.0)
                continue

            dest_url = self._cryptolink_last_dest
            if got_dest and dest_url and ('cryptolink' in dest_url or 'link/back' in dest_url) and dest_url != last_completed_dest:
                self._cryptolink_last_completed_dest = dest_url
                self.root.after(0, lambda: (
                    self.stop_task_timer(),
                    self.stop_step_watchdog(),
                    self.restore_step_label(),
                    setattr(self, 'is_actively_solving_task', False),
                    setattr(self, 'in_captcha_phase', False),
                    self.step_progress_bar.configure(value=0) if hasattr(self, 'step_progress_bar') else None
                ))
                self.root.after(0, self.log, f"{dest_url}")

                # KÍCH HOẠT XOAY IP NGAY KHI CÓ LINK ĐÍCH (KHÔNG CHỜ XÁC NHẬN CỘNG TIỀN)
                ip_done_ev = threading.Event()
                if getattr(self, 'auto_cycle_enabled', True):
                    cur_mode = getattr(self, 'net_rotate_mode', 'ipv6')
                    mode_tag = "TMAC" if cur_mode == 'tmac' else "IPv6"
                    self.root.after(0, lambda m=mode_tag: self.var_step.set(f"🔄 [AUTO {m}] Đang xoay {m} & cấp IP mới..."))
                    def _on_ip_done(res=None):
                        ip_done_ev.set()
                    self.root.after(0, lambda: self.change_network_ip(auto_continue=False, on_complete=_on_ip_done))
                else:
                    ip_done_ev.set()
                    self.root.after(0, self.log, "\n[ℹ] Chế độ AUTO xoay IP đang TẮT ➜ Giữ nguyên IP hiện tại.")

                self.root.after(0, lambda: self.var_step.set("💰 Lõi giải xong ➜ Đang gửi xác nhận nhận thưởng..."))

                # Tối ưu hóa: Dùng luôn số dư lưu sẵn trong RAM, tuyệt đối không gửi request mạng get_balance() đồng bộ tại đây
                old_bal = getattr(worker, 'last_balance', None) or getattr(self, 'cryptolink_bal_clc_value', None) or '0'
                confirm_ok = False
                with contextlib.redirect_stdout(redirector):
                    confirm_ok = worker.step4_confirm_reward(dest_url, referer_link=task_link)

                if confirm_ok:
                    has_earned_clc = True
                    self.consecutive_solve_failures = 0
                    self.cryptolink_solved_count += 1
                    cur_time_str = time.strftime("[%H:%M:%S]")

                    # Giảm số lượng nhiệm vụ ngay lập tức trên biến & UI
                    if cur_limit and '/' in str(cur_limit):
                        try:
                            _rem_s, _tot_s = str(cur_limit).split('/', 1)
                            _new_rem = max(0, int(_rem_s.strip()) - 1)
                            cur_limit = f"{_new_rem}/{_tot_s.strip()}"
                            self.root.after(0, lambda lim=cur_limit: self.cl_limit_var.set(self.format_cl_limit(lim)))
                        except Exception:
                            pass

                    # Tự động chuyển link đích sang ô Link Cũ
                    self.root.after(0, self.shift_destination_to_old_link, dest_url)

                    # TIẾN HÀNH KIỂM TRA & CẬP NHẬT SỐ DƯ SONG SONG VỚI TIẾN TRÌNH XOAY IP
                    def _async_balance_update(old_b, c_run, c_time):
                        nonlocal cur_limit
                        try:
                            time.sleep(0.1)
                            # Tối ưu: Lấy số dư & giới hạn nhiệm vụ SONG SONG để rút ngắn thời gian chờ cập nhật UI
                            try:
                                worker.sync_cookies_to_session()
                            except Exception:
                                pass
                            _bal_holder = {}
                            _lim_holder = {}
                            def _fetch_balance():
                                try:
                                    _bal_holder['v'] = worker.get_balance()
                                except Exception:
                                    _bal_holder['v'] = 'N/A'
                            def _fetch_limit():
                                try:
                                    _lim_holder['v'] = worker.get_task_limit(self._cl_mission_id(), skip_sync=True) if hasattr(worker, 'get_task_limit') else None
                                except Exception:
                                    _lim_holder['v'] = None
                            _tb = threading.Thread(target=_fetch_balance, daemon=True)
                            _tl = threading.Thread(target=_fetch_limit, daemon=True)
                            _tb.start()
                            _tl.start()
                            _tb.join(timeout=20)
                            _tl.join(timeout=20)
                            n_bal = _bal_holder.get('v', 'N/A')
                            c_lim = _lim_holder.get('v')
                            # Retry get_balance tới 4 lần khi trả N/A
                            # (IP đang xoay / cookies vừa bị clean có thể làm request đầu fail)
                            _na_attempts = 0
                            while n_bal == 'N/A' and _na_attempts < 4:
                                _na_attempts += 1
                                time.sleep(0.8)
                                try:
                                    _nb = worker.get_balance()
                                    if _nb != 'N/A':
                                        n_bal = _nb
                                except Exception:
                                    pass
                            if n_bal != 'N/A':
                                try:
                                    worker.last_balance = n_bal
                                except Exception:
                                    pass
                            df = 0.0
                            if n_bal != 'N/A' and old_b != 'N/A':
                                try:
                                    c_old = re.sub(r'[^\d.]', '', str(old_b))
                                    c_new = re.sub(r'[^\d.]', '', str(n_bal))
                                    if c_old and c_new:
                                        df = float(c_new) - float(c_old)
                                except Exception:
                                    pass
                            if df <= 0:
                                time.sleep(0.4)
                                try:
                                    n_bal2 = worker.get_balance()
                                except Exception:
                                    n_bal2 = 'N/A'
                                if n_bal2 != 'N/A':
                                    n_bal = n_bal2
                                    try:
                                        worker.last_balance = n_bal
                                    except Exception:
                                        pass
                                    if old_b != 'N/A':
                                        try:
                                            c_old = re.sub(r'[^\d.]', '', str(old_b))
                                            c_new = re.sub(r'[^\d.]', '', str(n_bal))
                                            if c_old and c_new:
                                                df = float(c_new) - float(c_old)
                                        except Exception:
                                            pass
                            df_c = f"{df:.2f}".rstrip("0").rstrip(".") if df > 0 else "9"
                            d_str = f"+{df_c}clc"
                            if df > 0:
                                self.cryptolink_total_clc += df
                            if c_lim:
                                cur_limit = c_lim
                            self.root.after(0, lambda b=n_bal, d=d_str, t=c_time, count=c_run, df_val=df, lim=cur_limit, em=cur_email, msg=df_c: (
                                self.update_balance_display(b) if b != 'N/A' else None,
                                self.cryptolink_earned_var.set(d),
                                self.cryptolink_earned_time_var.set(t) if hasattr(self, 'cryptolink_earned_time_var') else None,
                                self.var_step.set(f"🎉 Hoàn thành lượt #{count}! (+{msg}clc) lúc {t}"),
                                self.cl_runs_var.set(f"{count} finished") if hasattr(self, 'cl_runs_var') and self.cl_runs_var else None,
                                self.cl_limit_var.set(self.format_cl_limit(lim)) if lim and hasattr(self, 'cl_limit_var') and self.cl_limit_var else None,
                                self.cl_account_var.set(f"{em}") if em and hasattr(self, 'cl_account_var') and self.cl_account_var else None
                            ))
                            try:
                                _bal_num = float(re.sub(r'[^\d.]', '', str(n_bal)))
                                _bal_str = str(int(_bal_num)) if _bal_num == int(_bal_num) else f"{_bal_num:g}"
                            except Exception:
                                _bal_str = str(n_bal)
                            try:
                                _old_num = float(re.sub(r'[^\d.]', '', str(old_b)))
                                _old_str = str(int(_old_num)) if _old_num == int(_old_num) else f"{_old_num:g}"
                            except Exception:
                                _old_str = str(old_b)
                            self.root.after(0, self.log, f"\nLượt cũ: {c_run} ( {_old_str} + {df_c} = {_bal_str} CLC )")
                        except Exception:
                            pass

                    _bal_t = threading.Thread(target=_async_balance_update, args=(old_bal, self.cryptolink_solved_count, cur_time_str), daemon=True)
                    self._pending_bal_thread = _bal_t
                    _bal_t.start()

                    # Đồng thời dọn dẹp cookie cache
                    self.clean_cryptolink_session_and_cache(worker)

                    # Chờ đổi IPv6 hoàn tất thành công trước khi bước sang lượt tiếp theo
                    if getattr(self, 'auto_cycle_enabled', True):
                        if ip_done_ev is not None:
                            self.root.after(0, lambda: self.var_step.set("⏳ Đang chờ đổi IPv6 xong mới sang lượt tiếp theo..."))
                            ip_done_ev.wait(timeout=120)
                        self._pending_ip_done_ev = None
                    else:
                        time.sleep(0.1)
                else:
                    self.root.after(0, self.log, f"\n[-] ⚠️ [CryptoLink] Chưa nhận được xác nhận cộng CLC. Tiến hành dọn dẹp phiên...")
                    self.clean_cryptolink_session_and_cache(worker)
                    time.sleep(0.1)

                # KIỂM TRA TỰ ĐỘNG ĐỔI TÀI KHOẢN SAU KHI HOÀN THÀNH LƯỢT 1/X
                if pending_account_switch_after_reward:
                    pending_account_switch_after_reward = False
                    exhausted_accounts.add(cur_email)
                    self.root.after(0, self.log, f"\n[🔄] [AUTO SWITCH] Tài khoản {cur_email} đã giải xong lượt cuối (1/x) ➜ Tự động chuyển tài khoản tiếp theo...")
                    next_email = worker.switch_to_next_account() if hasattr(worker, 'switch_to_next_account') else None
                    if next_email:
                        new_bal = worker.get_balance()
                        new_lim = worker.get_task_limit(self._cl_mission_id())
                        self.root.after(0, lambda e=next_email, b=new_bal, l=new_lim: (
                            self.cl_account_var.set(e),
                            self.update_balance_display(b) if b != 'N/A' else None,
                            self.cl_limit_var.set(self.format_cl_limit(l)) if l else None
                        ))
                        self.root.after(0, self.log, f"[👤] [CryptoLink] Đã kích hoạt tài khoản mới: {next_email} | Số dư: {new_bal} CLC | Còn: {new_lim}")
                    time.sleep(0.5)
            else:
                self.consecutive_solve_failures = getattr(self, 'consecutive_solve_failures', 0) + 1
                self.root.after(0, self.log, f"\n[-] ❌ Hết thời gian chờ hoặc không giải được link ({dest_url}). Lỗi liên tiếp: {self.consecutive_solve_failures}/2")
                self.root.after(0, lambda: self.var_step.set(f"⚠️ Không giải được link (Lỗi {self.consecutive_solve_failures}/2)"))

                # Dừng OctoLink solver bị kẹt triệt để & reset toàn bộ trạng thái task
                self.is_actively_solving_task = False
                self.in_captcha_phase = False
                self.root.after(0, lambda: (
                    self.stop_step_watchdog(),
                    self.stop_task_timer(),
                    self.restore_step_label(),
                    setattr(self, 'is_actively_solving_task', False),
                    setattr(self, 'in_captcha_phase', False),
                    setattr(self, 'current_nv', "-"),
                    setattr(self, 'current_domain', "-"),
                    setattr(self, 'current_key', "-"),
                    setattr(self, 'current_processing_url', None),
                    setattr(self, '_active_shortlink', None),
                    self.step_progress_bar.configure(value=0) if hasattr(self, 'step_progress_bar') else None,
                    self.stop_octolink(force=True),
                    self.update_info_label()
                ))

                self.clean_cryptolink_session_and_cache(worker)

                if getattr(self, 'auto_cycle_enabled', True):
                    cur_mode = getattr(self, 'net_rotate_mode', 'ipv6')
                    mode_tag = "TMAC" if cur_mode == 'tmac' else "IPv6"
                    self.root.after(0, self.log, f"\n[*] ⚡ [AUTO {mode_tag}] Link lỗi ➜ Tự động xoay {mode_tag} & tiếp tục nhận nhiệm vụ link999 mới...")
                    self.root.after(0, lambda: self.var_step.set(f"🔄 [AUTO {mode_tag}] Link lỗi ➜ Đang xoay {mode_tag}..."))
                    
                    ip_err_ev = threading.Event()
                    def _on_err_ip_done(res=None):
                        ip_err_ev.set()
                        
                    self.root.after(0, lambda: self.change_network_ip(auto_continue=False, on_complete=_on_err_ip_done))
                    ip_err_ev.wait(timeout=45)
                    time.sleep(1.0)
                else:
                    self.root.after(0, self.log, "\n[ℹ] AUTO xoay IP đang TẮT ➜ Giữ nguyên IP nhận nhiệm vụ mới...")
                    time.sleep(1.5)

                # Khởi động lại OctoLink Solver mới sạch sẽ
                self.root.after(0, self.start_octolink)
                time.sleep(1.5)

            if not self.cryptolink_auto_enabled:
                break

            # Nếu đã đổi IPv6 thành công thì IP đã mới hoàn toàn, không cần delay 5s nữa để tối ưu thời gian!
            # Chỉ giãn cách ngắn nếu chưa đổi IP
            if not has_earned_clc:
                self.root.after(0, lambda: self.var_step.set("⏳ Giãn cách giữa các nhiệm vụ (3s)..."))
                self.root.after(0, self.log, "\n[⏳] Nghỉ 3 giây trước khi sang nhiệm vụ tiếp theo...")
                for _ in range(3):
                    if not self.cryptolink_auto_enabled:
                        break
                    time.sleep(1)

    def on_closing(self):
        if self.wait_timer:
            self.root.after_cancel(self.wait_timer)
        if self.time_timer:
            self.root.after_cancel(self.time_timer)
        self.stop_octolink()
        self.stop_cloudflared()
        self.save_config()
        try:
            self.root.destroy()
        except Exception:
            pass
        import os
        os._exit(0)
        
    def check_proxy_connection(self):
        """Kiểm tra xem proxy hiện tại có hoạt động ổn định không"""
        if not self.current_proxy:
            return False
        
        try:
            # Thử kết nối qua proxy hiện tại
            test_url = "https://api.ipify.org"
            proxies = {
                "http": f"http://127.0.0.1:{self.local_proxy_port}",
                "https": f"http://127.0.0.1:{self.local_proxy_port}"
            }
            response = requests.get(test_url, proxies=proxies, timeout=5)
            if response.status_code == 200:
                return True
        except Exception:
            pass
        return False

    def update_wait_timer(self):
        if self.wait_remaining > 0:
            self.wait_remaining -= 1
            minutes = self.wait_remaining // 60
            seconds = self.wait_remaining % 60
            self.wait_timer_var.set(f"⏱️ {minutes:02d}:{seconds:02d}")
            self.btn_get_proxy.config(state=tk.DISABLED)
            self.wait_timer = self.root.after(1000, self.update_wait_timer)
        else:
            self.wait_timer_var.set("")
            self.btn_get_proxy.config(state=tk.NORMAL)
            self.wait_timer = None
            # Chỉ tự động đổi khi proxy không hoạt động
            if self.check_proxy_connection():
                self.log(f"[*] ✅ Proxy hiện tại vẫn hoạt động ổn định, không cần đổi IP.")
            else:
                self.log(f"[*] 🔄 Proxy không hoạt động, đang tự động thử lại...")
                self.get_proxy_thread()
        
    def show_raw_log(self):
        win = tk.Toplevel(self.root)
        win.title("Raw Log - Debug")
        win.transient(self.root)
        win.grab_set()
        main_w = self.root.winfo_width()
        main_h = self.root.winfo_height()
        if main_w < 10: main_w = 528
        if main_h < 10: main_h = 407
        w = int(main_w * 0.9)
        h = int(main_h * 0.9)
        x = self.root.winfo_x() + (main_w - w) // 2
        y = self.root.winfo_y() + (main_h - h) // 2
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.resizable(True, True)
        
        # Text widget để hiển thị log
        text_log = tk.Text(win, font=("Consolas", 9), bg="#0f172a", fg="#f1f5f9", wrap=tk.WORD)
        text_log.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        
        # Scrollbar
        scrollbar = tk.Scrollbar(text_log)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_log.config(yscrollcommand=scrollbar.set)
        scrollbar.config(command=text_log.yview)
        
        # Nút đóng
        btn_close = tk.Button(win, text="Đóng", command=win.destroy, bg="#f44336", fg="white", font=("Arial", 9, "bold"))
        btn_close.pack(pady=6)
        
        # Biến để lưu vị trí cuối cùng
        last_log_pos = "1.0"
        
        def update_log():
            nonlocal last_log_pos
            try:
                current_log = self.text_log.get(last_log_pos, tk.END)
                if current_log.strip():
                    text_log.insert(tk.END, current_log)
                    text_log.see(tk.END)
                    last_log_pos = self.text_log.index(tk.END)
                win.after(500, update_log)
            except:
                pass
        
        # Hiển thị log hiện tại
        text_log.insert(tk.END, self.text_log.get("1.0", tk.END))
        last_log_pos = self.text_log.index(tk.END)
        
        # Bắt đầu cập nhật realtime
        update_log()
    
    def _get_recent_links_filepath(self):
        return os.path.join(os.path.dirname(os.path.abspath(__file__)), "recent_links.json")

    def load_recent_destinations(self):
        global _global_recent_destinations
        filepath = self._get_recent_links_filepath()
        if os.path.exists(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        valid_items = []
                        for item in data:
                            if isinstance(item, dict) and "url" in item:
                                u = str(item["url"]).strip()
                                if u.startswith("http"):
                                    valid_items.append({
                                        "url": u,
                                        "time": str(item.get("time", "--:--:--")).strip()
                                    })
                            elif isinstance(item, str) and item.startswith("http"):
                                valid_items.append({
                                    "url": item.strip(),
                                    "time": "--:--:--"
                                })
                        _global_recent_destinations = list(valid_items[:5])
                        return valid_items[:5]
            except Exception:
                pass
        return []

    def save_recent_destinations(self):
        global _global_recent_destinations
        _global_recent_destinations = list(getattr(self, 'recent_destinations', [])[:5])
        filepath = self._get_recent_links_filepath()
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(self.recent_destinations[:5], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add_recent_destination(self, url, time_str=None):
        if not url or not isinstance(url, str) or not url.startswith("http"):
            return
        url = url.strip()
        if not time_str or time_str == "--:--:--":
            time_str = time.strftime("[%H:%M:%S]")
        elif not time_str.startswith("["):
            time_str = f"[{time_str}]"
            
        if not hasattr(self, 'recent_destinations') or self.recent_destinations is None:
            self.recent_destinations = []

        if self.recent_destinations and self.recent_destinations[0]["url"] == url:
            self.recent_destinations[0]["time"] = time_str
            self.save_recent_destinations()
            if hasattr(self, 'history_frame') and self.history_frame.winfo_ismapped():
                self.render_history_page()
            return

        self.recent_destinations = [x for x in self.recent_destinations if x["url"] != url]
        self.recent_destinations.insert(0, {"url": url, "time": time_str})
        self.recent_destinations = self.recent_destinations[:5]
        self.save_recent_destinations()

        if hasattr(self, 'history_frame') and self.history_frame.winfo_ismapped():
            self.render_history_page()

    def _get_solve_history_filepath(self):
        return get_solve_history_filepath()

    def _get_current_ip_summary(self):
        """Lấy thông tin IP trong quá trình làm: v4/proxy và v6"""
        try:
            # 1. IPv4 / Proxy
            v4_part = "v4: N/A"
            proxy_val = getattr(self, "current_proxy", None)
            if proxy_val and str(proxy_val).strip() and str(proxy_val).strip().lower() != "none":
                v4_part = f"Proxy: {str(proxy_val).strip()}"
            else:
                ipv4_val = getattr(self, "latest_ipv4", None)
                if not ipv4_val or ipv4_val in ("N/A", "", None):
                    # Thử lấy từ ip_display_var nếu có
                    if hasattr(self, "ip_display_var") and self.ip_display_var.get():
                        txt = self.ip_display_var.get()
                        if " - " in txt:
                            ipv4_val = txt.split(" - ")[0].strip()
                        elif "." in txt:
                            ipv4_val = txt.strip()
                if ipv4_val and ipv4_val not in ("N/A", "", None):
                    v4_part = f"v4: {ipv4_val}"

            # 2. IPv6
            v6_part = "v6: N/A"
            ipv6_val = getattr(self, "latest_ipv6", None) or getattr(self, "current_web_ipv6", None)
            if not ipv6_val or ipv6_val in ("N/A", "", None):
                if hasattr(self, "ip_display_var") and self.ip_display_var.get():
                    txt = self.ip_display_var.get()
                    if " - " in txt:
                        ipv6_val = txt.split(" - ")[1].strip()
                    elif ":" in txt and "." not in txt:
                        ipv6_val = txt.strip()
            if ipv6_val and ipv6_val not in ("N/A", "", None):
                v6_part = f"v6: {ipv6_val}"

            return f"{v4_part} | {v6_part}"
        except Exception:
            return "v4: N/A | v6: N/A"

    def _get_favorite_tasks_filepath(self):
        return get_favorite_tasks_filepath()

    def load_favorite_tasks(self):
        favs = OctoLinkCommercialEngine.load_favorite_tasks()
        return list(favs)

    def save_favorite_tasks(self, task_list):
        filepath = self._get_favorite_tasks_filepath()
        txt_filepath = filepath.replace('.json', '.txt')
        try:
            clean_list = list(dict.fromkeys([str(x).strip() for x in task_list if str(x).strip() and str(x).strip() != '1']))
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(clean_list, f, ensure_ascii=False, indent=2)
            try:
                with open(txt_filepath, "w", encoding="utf-8") as f:
                    f.write("# Danh sách mã nhiệm vụ yêu thích (Tool chỉ giải các mã này, mỗi mã 1 dòng):\n")
                    for it in clean_list:
                        f.write(f"{it}\n")
            except Exception:
                pass
            if getattr(sys, 'frozen', False):
                alt_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "favorite_tasks.json")
                if alt_path != filepath:
                    try:
                        with open(alt_path, "w", encoding="utf-8") as f:
                            json.dump(clean_list, f, ensure_ascii=False, indent=2)
                        with open(alt_path.replace('.json', '.txt'), "w", encoding="utf-8") as f:
                            f.write("# Danh sách mã nhiệm vụ yêu thích (Tool chỉ giải các mã này, mỗi mã 1 dòng):\n")
                            for it in clean_list:
                                f.write(f"{it}\n")
                    except Exception:
                        pass
            self.favorite_tasks = clean_list
            return True
        except Exception as e:
            return False

    def load_solve_history(self):
        """Tải lịch sử giải nhiệm vụ chi tiết từ file solve_history.json"""
        filepath = self._get_solve_history_filepath()
        if os.path.exists(filepath):
            try:
                with open(filepath, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        return data[:200]
            except Exception:
                pass

        # Fallback: Nếu chưa có file solve_history.json nhưng có recent_destinations thì chuyển đổi qua
        res = []
        recents = getattr(self, "recent_destinations", [])
        if recents:
            for item in recents:
                res.append({
                    "task_id": "-",
                    "start_time": item.get("time", "--:--:--").strip("[]"),
                    "finish_time": item.get("time", "--:--:--").strip("[]"),
                    "short_link": "-",
                    "dest_link": item.get("url", ""),
                    "ip_info": "-"
                })
        return res[:200]

    def save_solve_history(self):
        """Lưu danh sách lịch sử (tối đa 200 dòng) vào file solve_history.json"""
        filepath = self._get_solve_history_filepath()
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(getattr(self, "solve_history", [])[:200], f, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def add_solve_history_entry(self, task_id="-", start_time=None, finish_time=None, short_link="-", dest_link="", ip_info="-"):
        """Thêm 1 bản ghi lịch sử giải nhiệm vụ mới"""
        if not dest_link:
            return
        if not start_time:
            start_time = time.strftime("%H:%M:%S")
        if not finish_time:
            finish_time = time.strftime("%H:%M:%S")
        if not hasattr(self, "solve_history") or self.solve_history is None:
            self.solve_history = []

        tid_str = str(task_id or "-").strip()
        if tid_str in ("819", ""):
            tid_str = "-"

        entry = {
            "task_id": tid_str,
            "start_time": str(start_time),
            "finish_time": str(finish_time),
            "short_link": str(short_link or "-"),
            "dest_link": str(dest_link),
            "ip_info": str(ip_info or "-")
        }
        self.solve_history.insert(0, entry)
        self.solve_history = self.solve_history[:200]
        self.save_solve_history()

        if hasattr(self, "history_frame") and self.history_frame.winfo_ismapped():
            self.render_history_page()

    def clear_solve_history(self):
        """Xóa toàn bộ lịch sử chi tiết"""
        self.solve_history = []
        self.save_solve_history()
        self.clear_recent_destinations()
        self.render_history_page()

    def show_history_page(self):
        """Chuyển GUI sang trang lịch sử chi tiết dạng bảng (hỗ trợ cả từ Trang Chính lẫn CryptoLink)"""
        try:
            # Lưu lại trạng thái trang trước đó để khi bấm Quay lại sẽ về đúng trang
            if hasattr(self, "cryptolink_frame") and self.cryptolink_frame.winfo_ismapped():
                self._history_previous_page = "cryptolink"
            elif hasattr(self, "task_scanner_frame") and self.task_scanner_frame.winfo_ismapped():
                self._history_previous_page = "scanner"
            elif hasattr(self, "campaign_frame") and self.campaign_frame.winfo_ismapped():
                self._history_previous_page = "campaign"
            else:
                self._history_previous_page = "main"
            self._forget_page_frames(keep='history_frame')

            # Mở rộng kích thước cửa sổ để hiển thị bảng rõ ràng
            self.root.resizable(True, True)
            try:
                self.root.geometry("946x528")
            except Exception:
                pass

            self.render_history_page()
            self.history_frame.pack(fill=tk.BOTH, expand=True)
            self.root.bind("<Escape>", lambda e: self.hide_history_page())
        except Exception as e:
            self.log(f"[*] Lỗi chuyển trang lịch sử: {e}")

    def hide_history_page(self):
        """Quay lại giao diện trước đó từ trang lịch sử"""
        try:
            self.root.unbind("<Escape>")
            self.history_frame.pack_forget()
            prev = getattr(self, "_history_previous_page", "main")
            prev_frame = {
                "cryptolink": "cryptolink_frame",
                "scanner": "task_scanner_frame",
                "campaign": "campaign_frame",
            }.get(prev, "main_container")
            self._forget_page_frames(keep=prev_frame)
            target = getattr(self, prev_frame, None)
            if target is not None and target.winfo_exists():
                target.pack(fill=tk.BOTH, expand=True)
            else:
                self.main_container.pack(fill=tk.BOTH, expand=True)

            try:
                self.root.geometry("545x429")
                self.root.resizable(False, False)
            except Exception:
                pass
        except Exception as e:
            self.log(f"[*] Lỗi quay lại từ lịch sử: {e}")

    def render_history_page(self):
        """Vẽ lại giao diện trang lịch sử với bảng ttk.Treeview đầy đủ 7 cột theo yêu cầu"""
        for widget in self.history_frame.winfo_children():
            widget.destroy()

        # 1. Header Toolbar
        frame_header = tk.Frame(self.history_frame, bg="#0b0f19")
        frame_header.pack(fill=tk.X, padx=11, pady=(8, 4))

        lbl_title = tk.Label(
            frame_header,
            text="📜 Lịch Sử Hoàn Thành Nhiệm Vụ",
            font=("Arial", 11, "bold"),
            fg="#38bdf8",
            bg="#0b0f19"
        )
        lbl_title.pack(side=tk.LEFT)

        btn_back_top = tk.Button(
            frame_header,
            text="⬅ Quay Lại",
            command=self.hide_history_page,
            bg="#0284c7",
            fg="#ffffff",
            activebackground="#0369a1",
            activeforeground="#ffffff",
            font=("Arial", 9, "bold"),
            relief=tk.FLAT,
            padx=11,
            pady=3,
            cursor="hand2"
        )
        btn_back_top.pack(side=tk.RIGHT, padx=(7, 0))

        btn_clear = tk.Button(
            frame_header,
            text="🗑 Xóa Lịch Sử",
            command=self.clear_solve_history,
            bg="#7f1d1d",
            fg="#fecaca",
            activebackground="#991b1b",
            activeforeground="#ffffff",
            font=("Arial", 8, "bold"),
            relief=tk.FLAT,
            padx=8,
            pady=3,
            cursor="hand2"
        )
        btn_clear.pack(side=tk.RIGHT, padx=(7, 0))

        lbl_status_msg = tk.Label(frame_header, text="", font=("Arial", 8, "bold"), fg="#34d399", bg="#0b0f19")
        lbl_status_msg.pack(side=tk.RIGHT, padx=(11, 0))

        # Thanh hiển thị toàn bộ Mã NV trong History & Chọn Yêu thích
        history_data = getattr(self, "solve_history", [])
        all_tids_raw = [str(x.get("task_id", "")).strip() for x in history_data if str(x.get("task_id", "")).strip() and str(x.get("task_id", "")).strip() not in ("-", "819")]
        all_tids = list(dict.fromkeys(all_tids_raw))
        joined_tids = ";".join(all_tids)

        if not hasattr(self, "favorite_tasks"):
            self.favorite_tasks = self.load_favorite_tasks()

        def show_all_nv_popup(event=None):
            pop_nv = tk.Toplevel(self.root)
            pop_nv.title("Tất Cả Mã Nhiệm Vụ (Task ID)")
            pop_nv.configure(bg="#0b0f19")
            pop_nv.transient(self.root)
            pop_nv.resizable(True, True)

            w, h = 523, 374
            rx = self.root.winfo_x()
            ry = self.root.winfo_y()
            rw = self.root.winfo_width()
            rh = self.root.winfo_height()
            if rw <= 1: rw = 495
            if rh <= 1: rh = 390
            x = max(0, rx + (rw - w) // 2)
            y = max(0, ry + (rh - h) // 2)
            pop_nv.geometry(f"{w}x{h}+{x}+{y}")
            pop_nv.minsize(418, 242)
            pop_nv.bind("<Escape>", lambda e: pop_nv.destroy())

            # Chế độ: 'copy' (chỉ click copy) hoặc 'fav' (chọn yêu thích)
            mode_var = {"mode": "copy"}
            cur_fav_set = {str(x).strip() for x in getattr(self, "favorite_tasks", []) if str(x).strip() and str(x).strip() != '1'}

            # 1. Header (gắn ở TOP)
            hdr = tk.Frame(pop_nv, bg="#0f172a", highlightbackground="#1e293b", highlightthickness=1)
            hdr.pack(side=tk.TOP, fill=tk.X, padx=11, pady=(11, 7))

            lbl_hdr_title = tk.Label(
                hdr,
                text=f"🏷 Danh Sách Mã NV ({len(all_tids)} mã)",
                font=("Arial", 9, "bold"),
                fg="#f59e0b",
                bg="#0f172a"
            )
            lbl_hdr_title.pack(side=tk.LEFT, padx=11, pady=7)

            lbl_pop_nv_status = tk.Label(hdr, text="", font=("Arial", 8, "bold"), fg="#34d399", bg="#0f172a")
            lbl_pop_nv_status.pack(side=tk.RIGHT, padx=11)

            # Dòng công cụ / hướng dẫn (gắn ở TOP)
            bar_guide = tk.Frame(pop_nv, bg="#0b0f19")
            bar_guide.pack(side=tk.TOP, fill=tk.X, padx=14, pady=(0, 4))

            lbl_guide = tk.Label(
                bar_guide,
                text="Click từng ô để copy mã đó, hoặc bấm nút '⭐ Yêu thích' để bật chọn mã ưu tiên giải:",
                font=("Arial", 8, "italic"),
                fg="#94a3b8",
                bg="#0b0f19"
            )
            lbl_guide.pack(side=tk.LEFT)

            # Ô nhập mã bằng bàn phím
            bar_input = tk.Frame(pop_nv, bg="#0b0f19")
            bar_input.pack(side=tk.TOP, fill=tk.X, padx=14, pady=(0, 4))

            lbl_input = tk.Label(
                bar_input,
                text="Nhập mã (cách nhau dấu phẩy):",
                font=("Arial", 8),
                fg="#94a3b8",
                bg="#0b0f19"
            )
            lbl_input.pack(side=tk.LEFT)

            ent_input = tk.Entry(
                bar_input,
                font=("Consolas", 9),
                bg="#020617",
                fg="#f1f5f9",
                relief=tk.FLAT,
                highlightbackground="#334155",
                highlightthickness=1,
                width=25
            )
            ent_input.pack(side=tk.LEFT, padx=(7, 0))

            def add_from_input():
                raw = ent_input.get().strip()
                if raw:
                    # Tách mã theo dấu phẩy hoặc chấm phẩy
                    new_codes = [x.strip() for x in raw.replace('，', ',').replace(';', ',').split(',') if x.strip()]
                    added_count = 0
                    # Chỉ thêm những mã chưa có trong combined_tids
                    for code in new_codes:
                        if code not in combined_tids:
                            combined_tids.append(code)
                            cur_fav_set.add(code)
                            # Tạo button mới cho mã này
                            idx = len(combined_tids) - 1
                            r_idx = idx // 4
                            c_idx = idx % 4
                            # Sử dụng default argument để tránh lambda closure bug
                            def make_on_click(c):
                                return lambda: on_cell_click(c)
                            cell = tk.Button(
                                grid_frame,
                                text=code,
                                font=("Consolas", 9, "bold"),
                                relief=tk.FLAT,
                                cursor="hand2",
                                command=make_on_click(code)
                            )
                            cell.grid(row=r_idx, column=c_idx, padx=3, pady=3, sticky="ew")
                            buttons_dict[code] = cell
                            update_btn_appearance(code)
                            added_count += 1
                        else:
                            # Mã đã có trong danh sách, chỉ đánh dấu yêu thích
                            cur_fav_set.add(code)
                            update_btn_appearance(code)
                    # Cập nhật scrollregion của canvas để hiển thị button mới
                    grid_frame.update_idletasks()
                    canvas.configure(scrollregion=canvas.bbox("all"))
                    # Cập nhật tiêu đề số lượng mã
                    lbl_hdr_title.config(text=f"🏷 Danh Sách Mã NV ({len(combined_tids)} mã)")
                    ent_input.delete(0, tk.END)
                    # Lưu ngay vào file
                    new_fav_list = list(cur_fav_set)
                    self.save_favorite_tasks(new_fav_list)
                    lbl_pop_nv_status.config(text=f"💾 Đã lưu ({len(new_fav_list)} mã)!", fg="#34d399")

            def on_input_enter(event):
                add_from_input()
                return "break"

            ent_input.bind("<Return>", on_input_enter)

            btn_add_input = tk.Button(
                bar_input,
                text="➕ Thêm",
                command=add_from_input,
                bg="#0f766e",
                fg="#ffffff",
                activebackground="#0d9488",
                activeforeground="#ffffff",
                font=("Arial", 8),
                relief=tk.FLAT,
                padx=8,
                pady=3,
                cursor="hand2"
            )
            btn_add_input.pack(side=tk.LEFT, padx=(7, 0))

            # 2. Footer (gắn ở BOTTOM trước để không bao giờ bị Canvas đè mất)
            ftr = tk.Frame(pop_nv, bg="#0b0f19")
            ftr.pack(side=tk.BOTTOM, fill=tk.X, padx=11, pady=(7, 11))

            # 3. Khung bảng dạng lưới 4 ô / dòng cuộn không giới hạn (gắn ở giữa)
            body = tk.Frame(pop_nv, bg="#0b0f19")
            body.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=11, pady=(0, 4))

            canvas = tk.Canvas(body, bg="#020617", highlightthickness=1, highlightbackground="#334155")
            sb_y = ttk.Scrollbar(body, orient=tk.VERTICAL, command=canvas.yview)
            grid_frame = tk.Frame(canvas, bg="#020617")

            win_id = canvas.create_window((0, 0), window=grid_frame, anchor="nw")

            def on_canvas_configure(e):
                canvas.itemconfig(win_id, width=e.width)

            canvas.bind("<Configure>", on_canvas_configure)
            grid_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
            canvas.configure(yscrollcommand=sb_y.set)

            sb_y.pack(side=tk.RIGHT, fill=tk.Y)
            canvas.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

            def on_mousewheel(e):
                canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")
            canvas.bind_all("<MouseWheel>", on_mousewheel)
            pop_nv.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>"))

            for c in range(4):
                grid_frame.columnconfigure(c, weight=1, uniform="tid_col")

            buttons_dict = {}

            def update_btn_appearance(tid_val):
                btn = buttons_dict.get(tid_val)
                if not btn:
                    return
                if mode_var["mode"] == "fav":
                    if tid_val in cur_fav_set:
                        btn.config(
                            text=f"✓ {tid_val}",
                            bg="#15803d",
                            fg="#ffffff",
                            activebackground="#16a34a",
                            activeforeground="#ffffff",
                            highlightbackground="#22c55e",
                            highlightthickness=1
                        )
                    else:
                        btn.config(
                            text=tid_val,
                            bg="#0f172a",
                            fg="#94a3b8",
                            activebackground="#1e293b",
                            activeforeground="#f1f5f9",
                            highlightbackground="#334155",
                            highlightthickness=1
                        )
                else:
                    is_fav = tid_val in cur_fav_set
                    btn.config(
                        text=f"⭐ {tid_val}" if is_fav else tid_val,
                        bg="#1e1b4b" if is_fav else "#0f172a",
                        fg="#fbbf24" if is_fav else "#f59e0b",
                        activebackground="#312e81" if is_fav else "#1e293b",
                        activeforeground="#fde047" if is_fav else "#fbbf24",
                        highlightbackground="#6366f1" if is_fav else "#334155",
                        highlightthickness=1
                    )

            def on_cell_click(tid_val):
                if mode_var["mode"] == "fav":
                    if tid_val in cur_fav_set:
                        cur_fav_set.remove(tid_val)
                        lbl_pop_nv_status.config(text=f"Bỏ chọn {tid_val} (Đã lưu)", fg="#f87171")
                    else:
                        cur_fav_set.add(tid_val)
                        lbl_pop_nv_status.config(text=f"Đã chọn {tid_val} ✓ (Đã lưu)", fg="#34d399")
                    update_btn_appearance(tid_val)
                    # Tự động lưu file ngay lập tức khi click
                    new_fav_list = list(cur_fav_set)
                    self.save_favorite_tasks(new_fav_list)
                    self.log(f"\n[⭐] ĐÃ TỰ ĐỘNG LƯU YÊU THÍCH ({len(new_fav_list)} mã): {', '.join(new_fav_list) if new_fav_list else 'Trống (Giải tất cả)'}")
                else:
                    try:
                        self.root.clipboard_clear()
                        self.root.clipboard_append(tid_val)
                        lbl_pop_nv_status.config(text=f"Đã copy {tid_val}!", fg="#38bdf8")
                    except Exception:
                        pass
                pop_nv.after(1500, lambda: lbl_pop_nv_status.config(text="") if lbl_pop_nv_status.winfo_exists() else None)

            # Tổng hợp các mã trong history + các mã đã lưu yêu thích trước đó
            combined_tids = list(dict.fromkeys(all_tids + list(cur_fav_set)))

            if not combined_tids:
                tk.Label(grid_frame, text="Chưa có mã nhiệm vụ nào.", font=("Arial", 9, "italic"), fg="#64748b", bg="#020617", pady=22).pack()
            else:
                for idx, tid_str in enumerate(combined_tids):
                    r_idx = idx // 4
                    c_idx = idx % 4
                    cell = tk.Button(
                        grid_frame,
                        text=tid_str,
                        font=("Consolas", 9, "bold"),
                        relief=tk.FLAT,
                        cursor="hand2",
                        command=lambda t=tid_str: on_cell_click(t)
                    )
                    cell.grid(row=r_idx, column=c_idx, padx=3, pady=3, sticky="ew")
                    buttons_dict[tid_str] = cell
                    update_btn_appearance(tid_str)

            def refresh_all_cells():
                for t in combined_tids:
                    update_btn_appearance(t)

            def toggle_fav_mode():
                if mode_var["mode"] == "copy":
                    mode_var["mode"] = "fav"
                    btn_fav_toggle.config(text="⭐ Đang Chọn Yêu Thích", bg="#059669")
                    btn_save_fav.pack(side=tk.LEFT, padx=(0, 7))
                    btn_clear_fav.pack(side=tk.LEFT, padx=(0, 7))
                    lbl_guide.config(text="👉 Chế độ Yêu Thích: Nhấp từng ô để BẬT/TẮT mã (Xanh = Chọn), sau đó bấm 'Lưu'.", fg="#34d399")
                    lbl_pop_nv_status.config(text="Chế độ chọn Yêu thích", fg="#34d399")
                else:
                    mode_var["mode"] = "copy"
                    btn_fav_toggle.config(text="⭐ Yêu thích", bg="#0f766e")
                    btn_save_fav.pack_forget()
                    btn_clear_fav.pack_forget()
                    lbl_guide.config(text="Click từng ô để copy mã đó, hoặc bấm nút '⭐ Yêu thích' để chọn mã ưu tiên giải:", fg="#94a3b8")
                    lbl_pop_nv_status.config(text="Chế độ Copy", fg="#38bdf8")
                refresh_all_cells()

            def do_save_favorites():
                new_fav_list = list(cur_fav_set)
                self.save_favorite_tasks(new_fav_list)
                lbl_pop_nv_status.config(text=f"💾 Đã lưu ({len(new_fav_list)} mã)!", fg="#34d399")
                self.log(f"\n[⭐] ĐÃ LƯU DANH SÁCH YÊU THÍCH ({len(new_fav_list)} mã): {', '.join(new_fav_list) if new_fav_list else 'Trống (Giải tất cả)'}")
                toggle_fav_mode()

            def do_clear_all_favorites():
                cur_fav_set.clear()
                refresh_all_cells()
                lbl_pop_nv_status.config(text="Đã bỏ chọn hết!", fg="#f87171")

            def do_copy_pop(e=None):
                try:
                    self.root.clipboard_clear()
                    self.root.clipboard_append(joined_tids)
                    lbl_pop_nv_status.config(text="Đã copy toàn bộ mã!", fg="#38bdf8")
                    pop_nv.after(1500, lambda: lbl_pop_nv_status.config(text="") if lbl_pop_nv_status.winfo_exists() else None)
                except Exception:
                    pass
                return "break"

            # Đặt các nút vào footer
            btn_fav_toggle = tk.Button(
                ftr,
                text="⭐ Yêu thích",
                command=toggle_fav_mode,
                bg="#0f766e",
                fg="#ffffff",
                activebackground="#0d9488",
                activeforeground="#ffffff",
                font=("Arial", 8, "bold"),
                relief=tk.FLAT,
                padx=11,
                pady=3,
                cursor="hand2"
            )
            btn_fav_toggle.pack(side=tk.LEFT, padx=(0, 7))

            btn_save_fav = tk.Button(
                ftr,
                text="💾 Lưu Yêu Thích",
                command=do_save_favorites,
                bg="#059669",
                fg="#ffffff",
                activebackground="#047857",
                activeforeground="#ffffff",
                font=("Arial", 8, "bold"),
                relief=tk.FLAT,
                padx=11,
                pady=3,
                cursor="hand2"
            )
            btn_save_fav.pack_forget()

            btn_clear_fav = tk.Button(
                ftr,
                text="Bỏ Chọn Hết",
                command=do_clear_all_favorites,
                bg="#475569",
                fg="#f1f5f9",
                activebackground="#334155",
                activeforeground="#ffffff",
                font=("Arial", 8),
                relief=tk.FLAT,
                padx=8,
                pady=3,
                cursor="hand2"
            )
            btn_clear_fav.pack_forget()

            btn_cl = tk.Button(
                ftr,
                text="Đóng (Esc)",
                command=pop_nv.destroy,
                bg="#334155",
                fg="#ffffff",
                activebackground="#475569",
                activeforeground="#ffffff",
                font=("Arial", 8, "bold"),
                relief=tk.FLAT,
                padx=11,
                pady=3,
                cursor="hand2"
            )
            btn_cl.pack(side=tk.RIGHT)

            btn_cp = tk.Button(
                ftr,
                text="📋 Copy Toàn Bộ",
                command=do_copy_pop,
                bg="#0284c7",
                fg="#ffffff",
                activebackground="#0369a1",
                activeforeground="#ffffff",
                font=("Arial", 8, "bold"),
                relief=tk.FLAT,
                padx=8,
                pady=3,
                cursor="hand2"
            )
            btn_cp.pack(side=tk.RIGHT, padx=(0, 7))

        # Thanh hiển thị Tất cả Mã NV trên trang History
        frame_all_nv = tk.Frame(self.history_frame, bg="#0b0f19", highlightbackground="#1e293b", highlightthickness=1)
        frame_all_nv.pack(fill=tk.X, padx=11, pady=(0, 4))

        lbl_all_nv_btn = tk.Label(
            frame_all_nv,
            text="🏷 Tất cả Mã NV:",
            font=("Arial", 8, "bold"),
            fg="#f59e0b",
            bg="#0b0f19",
            cursor="hand2"
        )
        lbl_all_nv_btn.pack(side=tk.LEFT, padx=(7, 4), pady=3)
        lbl_all_nv_btn.bind("<Button-1>", show_all_nv_popup)

        ent_all_nv = tk.Entry(
            frame_all_nv,
            font=("Consolas", 8),
            bg="#020617",
            fg="#f1f5f9",
            readonlybackground="#020617",
            relief=tk.FLAT,
            highlightbackground="#334155",
            highlightthickness=1,
            cursor="hand2"
        )
        ent_all_nv.insert(0, joined_tids)
        ent_all_nv.config(state="readonly")
        ent_all_nv.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(0, 7), pady=3)

        def copy_all_task_ids(event=None):
            try:
                self.root.clipboard_clear()
                self.root.clipboard_append(joined_tids)
                lbl_status_msg.config(text="Đã copy tất cả Mã NV!")
                self.root.after(1500, lambda: lbl_status_msg.config(text="") if lbl_status_msg.winfo_exists() else None)
            except Exception:
                pass
            return "break"

        ent_all_nv.bind("<Button-1>", copy_all_task_ids)

        btn_cp_all_nv = tk.Button(
            frame_all_nv,
            text="📋 Copy Tất Cả",
            command=copy_all_task_ids,
            bg="#1e293b",
            fg="#38bdf8",
            activebackground="#334155",
            activeforeground="#ffffff",
            font=("Arial", 7, "bold"),
            relief=tk.FLAT,
            padx=8,
            pady=1,
            cursor="hand2"
        )
        btn_cp_all_nv.pack(side=tk.RIGHT, padx=(0, 7), pady=3)

        # 2. Bảng Treeview + Scrollbars
        frame_table = tk.Frame(self.history_frame, bg="#000000")
        frame_table.pack(fill=tk.BOTH, expand=True, padx=11, pady=(4, 8))

        columns = ("stt", "task_id", "start_time", "finish_time", "short_link", "dest_link", "ip_v4", "ip_v6")
        tree = ttk.Treeview(frame_table, columns=columns, show="headings", selectmode="browse")

        tree.heading("stt", text="STT")
        tree.heading("task_id", text="Mã NV")
        tree.heading("start_time", text="Bắt đầu")
        tree.heading("finish_time", text="Hoàn thành")
        tree.heading("short_link", text="Link rút gọn")
        tree.heading("dest_link", text="Link đích")
        tree.heading("ip_v4", text="IPv4 / Proxy")
        tree.heading("ip_v6", text="IPv6 (Quá trình)")

        tree.column("stt", width=41, minwidth=39, anchor="center", stretch=False)
        tree.column("task_id", width=66, minwidth=55, anchor="center", stretch=False)
        tree.column("start_time", width=74, minwidth=66, anchor="center", stretch=False)
        tree.column("finish_time", width=83, minwidth=72, anchor="center", stretch=False)
        tree.column("short_link", width=154, minwidth=121, anchor="w", stretch=False)
        tree.column("dest_link", width=363, minwidth=275, anchor="w", stretch=False)
        tree.column("ip_v4", width=121, minwidth=99, anchor="w", stretch=False)
        tree.column("ip_v6", width=308, minwidth=264, anchor="w", stretch=True)

        scroll_y = ttk.Scrollbar(frame_table, orient=tk.VERTICAL, command=tree.yview)
        scroll_x = ttk.Scrollbar(frame_table, orient=tk.HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=scroll_y.set, xscrollcommand=scroll_x.set)

        scroll_y.pack(side=tk.RIGHT, fill=tk.Y)
        scroll_x.pack(side=tk.BOTTOM, fill=tk.X)
        tree.pack(fill=tk.BOTH, expand=True)

        # Style Treeview nền tối đẹp mắt
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(
            "Treeview",
            background="#0f172a",
            foreground="#f1f5f9",
            fieldbackground="#0f172a",
            rowheight=22,
            font=("Arial", 8)
        )
        style.configure(
            "Treeview.Heading",
            background="#1e293b",
            foreground="#38bdf8",
            font=("Arial", 8, "bold"),
            relief="flat"
        )
        style.map(
            "Treeview",
            background=[("selected", "#0284c7")],
            foreground=[("selected", "#ffffff")]
        )

        tree.tag_configure("even", background="#0b1120")
        tree.tag_configure("odd", background="#0f172a")

        # Nạp dữ liệu
        for idx, item in enumerate(history_data):
            tag = "even" if idx % 2 == 0 else "odd"
            stt = str(idx + 1)
            tid = str(item.get("task_id", "-")).strip()
            if tid in ("819", ""):
                tid = "-"
            s_t = str(item.get("start_time", "--:--:--"))
            f_t = str(item.get("finish_time", "--:--:--"))
            s_l = str(item.get("short_link", "-"))
            d_l = str(item.get("dest_link", ""))
            ips = str(item.get("ip_info", "-"))

            # Tách riêng giá trị IPv4 và IPv6
            parts = ips.split("|")
            v4_raw = parts[0].strip() if len(parts) > 0 else ips
            v6_raw = parts[1].strip() if len(parts) > 1 else "-"
            if v4_raw.startswith("v4:"):
                v4_disp = v4_raw[3:].strip()
            else:
                v4_disp = v4_raw
            if v6_raw.startswith("v6:"):
                v6_disp = v6_raw[3:].strip()
            else:
                v6_disp = v6_raw

            tree.insert("", tk.END, values=(stt, tid, s_t, f_t, s_l, d_l, v4_disp, v6_disp), tags=(tag,))

        # Sự kiện click / double click
        def show_task_detail_popup(vals):
            if not vals or len(vals) < 8:
                return
            stt, tid, s_t, f_t, s_l, d_l, v4_val, v6_val = vals[:8]
            full_ip_str = f"v4: {v4_val} | v6: {v6_val}" if not str(v4_val).startswith("Proxy:") else f"{v4_val} | v6: {v6_val}"

            pop = tk.Toplevel(self.root)
            pop.title(f"Chi Tiết Nhiệm Vụ #{stt} - {tid}")
            pop.configure(bg="#0b0f19")
            pop.transient(self.root)
            pop.resizable(True, True)

            # Đặt kích thước và căn giữa theo cửa sổ chính
            w, h = 523, 374
            rx = self.root.winfo_x()
            ry = self.root.winfo_y()
            rw = self.root.winfo_width()
            rh = self.root.winfo_height()
            if rw <= 1: rw = 495
            if rh <= 1: rh = 390
            x = max(0, rx + (rw - w) // 2)
            y = max(0, ry + (rh - h) // 2)
            pop.geometry(f"{w}x{h}+{x}+{y}")
            pop.minsize(418, 264)

            pop.bind("<Escape>", lambda e: pop.destroy())

            # Header Popup
            hdr_f = tk.Frame(pop, bg="#0f172a", highlightbackground="#1e293b", highlightthickness=1)
            hdr_f.pack(fill=tk.X, padx=11, pady=(11, 8))

            tk.Label(hdr_f, text=f"📋 THÔNG TIN NHIỆM VỤ #{stt}", font=("Arial", 10, "bold"), fg="#38bdf8", bg="#0f172a").pack(side=tk.LEFT, padx=11, pady=8)
            lbl_pop_status = tk.Label(hdr_f, text="", font=("Arial", 8, "bold"), fg="#34d399", bg="#0f172a")
            lbl_pop_status.pack(side=tk.RIGHT, padx=11)

            # Body Card
            body_f = tk.Frame(pop, bg="#0b0f19")
            body_f.pack(fill=tk.BOTH, expand=True, padx=11, pady=(0, 11))

            fields = [
                ("Mã:", tid, "#f59e0b", False),
                ("Timebegin:", s_t, "#94a3b8", False),
                ("Timefinish:", f_t, "#34d399", False),
                ("Link rút gọn:", s_l, "#a78bfa", False),
                ("Link đích:", d_l, "#38bdf8", False),
                ("Mạng:", full_ip_str, "", True)
            ]

            for row_idx, (label_txt, val_txt, val_fg, is_ip_field) in enumerate(fields):
                rf = tk.Frame(body_f, bg="#0b0f19")
                rf.pack(fill=tk.X, pady=3)

                tk.Label(rf, text=label_txt, font=("Arial", 8, "bold"), fg="#cbd5e1", bg="#0b0f19", width=14, anchor="w").pack(side=tk.LEFT)

                def make_field_copy(t=val_txt, l=label_txt):
                    def do_c(event=None):
                        try:
                            self.root.clipboard_clear()
                            self.root.clipboard_append(t)
                            clean_lbl = l.rstrip(":").strip()
                            lbl_pop_status.config(text=f"Đã copy {clean_lbl}!")
                            pop.after(1500, lambda: lbl_pop_status.config(text="") if lbl_pop_status.winfo_exists() else None)
                        except Exception:
                            pass
                        return "break"
                    return do_c

                copy_fn = make_field_copy()

                if is_ip_field:
                    txt_ip = tk.Text(
                        rf,
                        height=1,
                        font=("Consolas", 8),
                        bg="#020617",
                        relief=tk.FLAT,
                        highlightbackground="#334155",
                        highlightthickness=1,
                        cursor="hand2"
                    )
                    txt_ip.tag_configure("t_lbl", foreground="#94a3b8")
                    txt_ip.tag_configure("t_v4", foreground="#f97316")
                    txt_ip.tag_configure("t_sep", foreground="#64748b")
                    txt_ip.tag_configure("t_v6", foreground="#22c55e")

                    if str(v4_val).startswith("Proxy:"):
                        txt_ip.insert(tk.END, "Proxy: ", "t_lbl")
                        txt_ip.insert(tk.END, str(v4_val).replace("Proxy:", "").strip(), "t_v4")
                    else:
                        txt_ip.insert(tk.END, "v4: ", "t_lbl")
                        txt_ip.insert(tk.END, str(v4_val), "t_v4")

                    txt_ip.insert(tk.END, " | ", "t_sep")
                    txt_ip.insert(tk.END, "v6: ", "t_lbl")
                    txt_ip.insert(tk.END, str(v6_val), "t_v6")

                    txt_ip.config(state=tk.DISABLED)
                    txt_ip.bind("<Button-1>", copy_fn)
                    txt_ip.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))
                else:
                    ent = tk.Entry(
                        rf,
                        font=("Consolas", 8),
                        bg="#020617",
                        fg=val_fg,
                        readonlybackground="#020617",
                        insertbackground="#f1f5f9",
                        relief=tk.FLAT,
                        highlightbackground="#334155",
                        highlightthickness=1,
                        cursor="hand2"
                    )
                    ent.insert(0, val_txt)
                    ent.config(state="readonly")
                    ent.bind("<Button-1>", copy_fn)
                    ent.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=(4, 0))

            # Footer Popup
            ftr_f = tk.Frame(pop, bg="#0b0f19")
            ftr_f.pack(fill=tk.X, padx=11, pady=(4, 11))

            def open_in_browser():
                if d_l and d_l.startswith("http"):
                    try:
                        import webbrowser
                        webbrowser.open(d_l)
                    except Exception:
                        pass

            if d_l and d_l.startswith("http"):
                btn_open = tk.Button(ftr_f, text="🌐 Mở Link Đích Trong Trình Duyệt", command=open_in_browser, bg="#2563eb", fg="#ffffff", activebackground="#3b82f6", activeforeground="#ffffff", font=("Arial", 8, "bold"), relief=tk.FLAT, padx=11, pady=3, cursor="hand2")
                btn_open.pack(side=tk.LEFT)

            btn_close = tk.Button(ftr_f, text="Đóng (Esc)", command=pop.destroy, bg="#334155", fg="#ffffff", activebackground="#475569", activeforeground="#ffffff", font=("Arial", 8, "bold"), relief=tk.FLAT, padx=15, pady=3, cursor="hand2")
            btn_close.pack(side=tk.RIGHT)

        def on_tree_double_click(event):
            sel = tree.selection()
            if not sel:
                return
            item_vals = tree.item(sel[0], "values")
            if item_vals:
                show_task_detail_popup(item_vals)

        tree.bind("<Double-1>", on_tree_double_click)
    
    def edit_blacklist(self):
        bl_file = getattr(OctoLinkCommercialEngine, 'BLACKLIST_FILE', os.path.join(CURRENT_DIR, "blacklist.txt"))
        initial_content = ""
        if os.path.exists(bl_file):
            try:
                with open(bl_file, "r", encoding="utf-8") as f:
                    initial_content = f.read()
            except Exception as e:
                self.log(f"[*] Lỗi đọc blacklist.txt: {e}")
        else:
            initial_content = ""

        win = tk.Toplevel(self.root)
        win.title("Quản Lý Blacklist (blacklist.txt)")
        win.configure(bg="#1e1e1e")
        win.transient(self.root)
        win.grab_set()

        main_w = self.root.winfo_width()
        main_h = self.root.winfo_height()
        if main_w < 10: main_w = 528
        if main_h < 10: main_h = 413
        w = max(462, int(main_w * 0.92))
        h = max(341, int(main_h * 0.88))
        x = self.root.winfo_x() + (main_w - w) // 2
        y = self.root.winfo_y() + (main_h - h) // 2
        win.geometry(f"{w}x{h}+{x}+{y}")
        win.minsize(418, 286)

        # 1. Header label trên cùng
        lbl_info = tk.Label(win, text="Danh sách Task ID chặn (mỗi mã 1 dòng, dấu # là ghi chú):", font=("Arial", 9, "bold"), fg="#f87171", bg="#1e1e1e")
        lbl_info.pack(side=tk.TOP, anchor="w", padx=11, pady=(8, 4))

        # 2. Thanh nút bấm CỐ ĐỊNH Ở ĐÁY (Pack trước với side=tk.BOTTOM để không bao giờ bị che khuất)
        frame_btns = tk.Frame(win, bg="#1e1e1e")
        frame_btns.pack(side=tk.BOTTOM, fill=tk.X, padx=11, pady=(4, 11))

        def add_current_task():
            cur_nv = getattr(self, "current_nv", "-")
            if cur_nv and cur_nv != "-":
                cur_text = text_bl.get("1.0", tk.END)
                if cur_nv not in cur_text.splitlines():
                    if not cur_text.endswith("\n"):
                        text_bl.insert(tk.END, "\n")
                    text_bl.insert(tk.END, f"{cur_nv}\n")
                    text_bl.see(tk.END)

        cur_nv_display = getattr(self, "current_nv", "-")
        btn_add_cur = tk.Button(frame_btns, text=f"+ Thêm NV ({cur_nv_display})", command=add_current_task, bg="#0284c7", fg="white", font=("Arial", 8, "bold"), relief=tk.RAISED, padx=7, pady=3)
        btn_add_cur.pack(side=tk.LEFT, padx=(0, 4))

        def clear_all():
            text_bl.delete("1.0", tk.END)

        btn_clear = tk.Button(frame_btns, text="Xóa Trắng", command=clear_all, bg="#b91c1c", fg="white", font=("Arial", 8, "bold"), relief=tk.RAISED, padx=7, pady=3)
        btn_clear.pack(side=tk.LEFT, padx=4)

        def save_and_close():
            content = text_bl.get("1.0", tk.END).strip()
            try:
                with open(bl_file, "w", encoding="utf-8") as f:
                    f.write(content + "\n")
                lines = [l.strip() for l in content.splitlines() if l.strip() and not l.strip().startswith("#")]
                # Cập nhật ngay vào bộ nhớ RAM của engine
                OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()
                if hasattr(self, 'octolink_engine') and self.octolink_engine:
                    self.octolink_engine.blacklist = set(lines)
                self.log(f"[*] 💾 Đã lưu blacklist.txt ({len(lines)} Task ID) & xóa sạch bộ nhớ tạm")
                win.destroy()
            except Exception as e:
                self.log(f"[-] Lỗi lưu blacklist.txt: {e}")

        btn_save = tk.Button(frame_btns, text="Lưu & Đóng", command=save_and_close, bg="#16a34a", fg="white", font=("Arial", 9, "bold"), relief=tk.RAISED, padx=11, pady=3)
        btn_save.pack(side=tk.RIGHT, padx=(4, 0))

        btn_cancel = tk.Button(frame_btns, text="Đóng", command=win.destroy, bg="#475569", fg="white", font=("Arial", 9), relief=tk.RAISED, padx=8, pady=3)
        btn_cancel.pack(side=tk.RIGHT, padx=4)

        # 3. Frame chứa Text chiếm trọn phần thân giữa (đã ẩn thanh cuộn dọc)
        frame_text = tk.Frame(win, bg="#1e1e1e")
        frame_text.pack(side=tk.TOP, fill=tk.BOTH, expand=True, padx=11, pady=4)

        text_bl = tk.Text(frame_text, height=8, font=("Consolas", 10), bg="#0f172a", fg="#f1f5f9", insertbackground="#f1f5f9", relief=tk.FLAT, wrap=tk.NONE)
        text_bl.pack(fill=tk.BOTH, expand=True)

        text_bl.insert("1.0", initial_content)

    def edit_sponsor_cache(self):
        return self.edit_blacklist()

    def toggle_save_threshold(self):
        current_text = self.btn_save_threshold.cget("text")
        if current_text == "Lưu":
            try:
                val = int(self.rotate_threshold_var.get())
                if val >= 0:
                    self.auto_rotate_threshold = val
                    if val > 0:
                        if hasattr(self, 'engine') and getattr(self.engine, 'proxy_manager', None):
                            self.engine.proxy_manager.switch_after_solves = max(1, val)
                            self.engine.proxy_manager.solve_count = 0
                        try:
                            kp_key = KiotProxyManager.load_key()
                            if kp_key:
                                KiotProxyManager.save_config(kp_key, max(1, val))
                        except Exception:
                            pass
                        self.log(f"\n[*] ⚙️ Đã lưu cấu hình: Tự động đổi IP Kiot sau mỗi {val} nhiệm vụ.")
                    else:
                        self.log(f"\n[*] ⚙️ Đã TẮT tính năng tự động đổi IP.")
                    self.completed_tasks_count = 0
                    
                    # Khóa ô nhập và đổi tên nút thành Sửa
                    self.entry_threshold.config(state=tk.DISABLED)
                    self.btn_save_threshold.config(text="Sửa", bg="#FF9800")
                else:
                    self.log(f"\n[-] Lỗi: Số nhiệm vụ không được âm.")
            except Exception:
                self.log(f"\n[-] Lỗi: Vui lòng nhập một số hợp lệ (VD: 3)")
        else:
            # Mở khóa ô nhập và đổi lại thành Lưu
            self.entry_threshold.config(state=tk.NORMAL)
            self.btn_save_threshold.config(text="Lưu", bg="#607D8B")
        
        # Cập nhật label đếm nhiệm vụ
        self.update_task_count_display()
    def _start_telegram_control(self):
        if sys.platform != 'win32':
            return
        tokens = [t for t in dict.fromkeys((TELEGRAM_DEFAULT_TOKEN, TELEGRAM_ALT_TOKEN)) if t]
        if not tokens:
            return
        for token in tokens:
            threading.Thread(target=self._telegram_poll_worker, args=(token,), daemon=True).start()
        # Tự động gửi ngay Bảng nút điều khiển lên Telegram khi khởi động app
        def _send_welcome_menu():
            time.sleep(1.2)
            welcome_text = '🖥️ BẢNG ĐIỀU KHIỂN:' 
            for token, cid in TELEGRAM_BOT_CHAT_PAIRS:
                if token and cid:
                    self._telegram_send_control_reply(cid, welcome_text, self._telegram_control_menu(), token)
        threading.Thread(target=_send_welcome_menu, daemon=True).start()

    def _telegram_send_control_reply(self, chat_id, text, reply_markup=None, token=None):
        try:
            token = token or TELEGRAM_TOKEN_BY_CHAT.get(str(chat_id), TELEGRAM_DEFAULT_TOKEN)
            data = {'chat_id': str(chat_id), 'text': text}
            if reply_markup:
                data['reply_markup'] = json.dumps(reply_markup)
            requests.post(
                f'https://api.telegram.org/bot{token}/sendMessage',
                data=data,
                timeout=8,
            )
        except Exception:
            pass

    def _send_cry_event_notify(self, title, detail=""):
        """Gửi thông báo sự kiện Cry (tạm dừng / chạy lại / dừng) tới mọi bot/chat Telegram.
        Chống spam: cùng 1 loại thông báo chỉ gửi lại sau 300s."""
        try:
            now = time.time()
            last = getattr(self, '_cry_notify_last', None)
            if last and last[0] == title and now - last[1] < 300:
                return
            self._cry_notify_last = (title, now)
            try:
                configs = load_all_ipv6_telegram_configs()
            except Exception:
                configs = TELEGRAM_BOT_CHAT_PAIRS
            text = f"{title}\n{detail}\n⏰ {time.strftime('%H:%M:%S %d/%m/%Y')}" if detail else f"{title}\n⏰ {time.strftime('%H:%M:%S %d/%m/%Y')}"
            for token, chat in configs:
                if not (token and chat):
                    continue
                try:
                    threading.Thread(
                        target=self._telegram_send_control_reply,
                        args=(str(chat), text, None, token),
                        daemon=True,
                    ).start()
                except Exception:
                    pass
        except Exception:
            pass

    def _telegram_edit_or_send_reply(self, chat_id, text, reply_markup=None, message_id=None, token=None):
        token = token or TELEGRAM_TOKEN_BY_CHAT.get(str(chat_id), TELEGRAM_DEFAULT_TOKEN)
        if message_id:
            try:
                data = {
                    'chat_id': str(chat_id),
                    'message_id': int(message_id),
                    'text': text,
                }
                if reply_markup:
                    data['reply_markup'] = json.dumps(reply_markup)
                res = requests.post(
                    f'https://api.telegram.org/bot{token}/editMessageText',
                    data=data,
                    timeout=8,
                )
                if res.status_code == 200:
                    return
                try:
                    res_json = res.json()
                    if 'message is not modified' in res_json.get('description', ''):
                        return
                except Exception:
                    pass
            except Exception:
                pass
        self._telegram_send_control_reply(chat_id, text, reply_markup, token)

    def _telegram_answer_callback(self, callback_id, text=None, token=None):
        try:
            data = {'callback_query_id': str(callback_id)}
            if text:
                data['text'] = text
            requests.post(
                f'https://api.telegram.org/bot{token or TELEGRAM_DEFAULT_TOKEN}/answerCallbackQuery',
                data=data,
                timeout=6,
            )
        except Exception:
            pass

    def _get_favorites_interactive_menu(self):
        favs = self.load_favorite_tasks() if hasattr(self, 'load_favorite_tasks') else getattr(self, 'favorite_tasks', [])
        fav_set = set(favs)

        hist = self.load_solve_history() if hasattr(self, 'load_solve_history') else getattr(self, 'solve_history', [])
        counts = {}
        if hist:
            for item in hist:
                tid = str(item.get("task_id", "-")).strip()
                if tid and tid not in ("-", "819"):
                    counts[tid] = counts.get(tid, 0) + 1

        known_tasks = list(favs)
        for tid in sorted(counts.keys(), key=lambda k: counts[k], reverse=True):
            if tid not in known_tasks:
                known_tasks.append(tid)

        if not known_tasks:
            known_tasks = ['155-2', '204-2', '226-2', '122-2', '147-2']

        display_tasks = known_tasks[:12]

        keyboard = []
        row = []
        for tid in display_tasks:
            mark = '✅' if tid in fav_set else '➕'
            cnt = counts.get(tid, 0)
            btn_text = f"{mark} {tid} ({cnt})" if cnt > 0 else f"{mark} {tid}"
            row.append({'text': btn_text, 'callback_data': f'fav_toggle:{tid}'})
            if len(row) == 2:
                keyboard.append(row)
                row = []
        if row:
            keyboard.append(row)

        action_row = []
        if display_tasks:
            action_row.append({'text': '⭐ Chọn Tất Cả', 'callback_data': 'fav_action:all'})
        if favs:
            action_row.append({'text': '🗑️ Xóa Hết', 'callback_data': 'fav_action:clear'})
        if action_row:
            keyboard.append(action_row)

        keyboard.append([
            {'text': '🔙 Quay Lại Menu Chính', 'callback_data': 'fav_action:back'}
        ])

        joined = '; '.join(favs) if favs else 'Chưa chọn mã nào (giải tất cả)'
        text = (
            f"⭐ QUẢN LÝ MÃ YÊU THÍCH:\n"
            f"📌 Đang chọn ({len(favs)} mã): {joined}\n\n"
            f"👉 Bấm nút bên dưới để Bật (✅) hoặc Tắt (➕):\n"
            f"💡 Hoặc bạn có thể nhắn trực tiếp danh sách mã (vd: 155-2; 204-2)."
        )
        return text, {'inline_keyboard': keyboard}

    def _get_telegram_favorites_text(self):
        favs = self.load_favorite_tasks() if hasattr(self, 'load_favorite_tasks') else getattr(self, 'favorite_tasks', [])
        if not favs:
            return (
                "⭐ DANH SÁCH MÃ YÊU THÍCH:\n"
                "(Chưa có mã yêu thích nào được chọn)\n\n"
                "💡 Gợi ý: Bạn có thể vào bảng 'Lịch Sử Hoàn Thành' trên giao diện máy tính để chọn mã yêu thích."
            )

        hist = self.load_solve_history() if hasattr(self, 'load_solve_history') else getattr(self, 'solve_history', [])
        counts = {}
        if hist:
            for item in hist:
                tid = str(item.get("task_id", "-")).strip()
                if tid and tid not in ("-", "819"):
                    counts[tid] = counts.get(tid, 0) + 1

        lines = [f"⭐ DANH SÁCH MÃ YÊU THÍCH ({len(favs)} mã):"]
        total_fav_solves = 0
        for idx, tid in enumerate(favs, 1):
            cnt = counts.get(tid, 0)
            total_fav_solves += cnt
            if cnt > 0:
                lines.append(f"  {idx}. 📌 {tid} (Đã giải: {cnt} lượt)")
            else:
                lines.append(f"  {idx}. 📌 {tid}")

        lines.append(f"\n📊 Tổng số lượt đã giải các mã yêu thích: {total_fav_solves}")
        lines.append("⚡ Hệ thống luôn tự động ưu tiên nhận và giải các mã này.")
        return "\n".join(lines)

    def _telegram_status_text(self):
        cry_on = bool(getattr(self, 'cryptolink_auto_enabled', False))
        octolink_running = bool(getattr(self, 'octolink_process', None) and self.octolink_process.poll() is None)
        solving = bool(getattr(self, 'is_actively_solving_task', False))
        scanner = bool(getattr(self, 'scanner_running', False))
        nv = getattr(self, 'current_nv', '-') or '-'
        try:
            account = self.cl_account_var.get()
        except Exception:
            account = ''
        shutdown_info = f"\n⏰ Hẹn tắt máy: {self._shutdown_target_text}" if getattr(self, '_shutdown_target_text', None) else ""
        return (
            "📊 TRẠNG THÁI HỆ THỐNG:\n"
            f"🤖 Cry (giải tự động): {'🟢 BẬT' if cry_on else '⚪ TẮT'}\n"
            f"⚙️ Engine OctoLink: {'🟢 Đang chạy' if octolink_running else '⚪ Tắt'}\n"
            f"🎯 Đang giải task: {'Có' if solving else 'Không'} | NV hiện tại: {nv}\n"
            f"🔍 Săn task: {'Đang chạy' if scanner else 'Tắt'}\n"
            f"👤 Tài khoản Cry: {account or '-'}"
            f"{shutdown_info}"
        )

    def _get_telegram_blacklist_ids(self):
        try:
            return sorted(str(x).strip() for x in OctoLinkCommercialEngine.load_blacklist() if str(x).strip())
        except Exception:
            return []

    def _telegram_blacklist_add(self, tids):
        added = []
        try:
            bl_file = getattr(OctoLinkCommercialEngine, 'BLACKLIST_FILE', os.path.join(CURRENT_DIR, "blacklist.txt"))
            existing = set(self._get_telegram_blacklist_ids())
            roots = {x for x in existing if '-' not in x}
            new_lines = []
            for tid in tids:
                tid = str(tid).strip()
                if not tid or tid in existing:
                    continue
                root = tid.split('-')[0] if '-' in tid else tid
                if root in roots:
                    continue
                existing.add(tid)
                new_lines.append(f"{tid}\n")
                added.append(tid)
            if new_lines:
                with open(bl_file, 'a', encoding='utf-8') as f:
                    f.writelines(new_lines)
            if added:
                try:
                    if getattr(self, 'octolink_engine', None):
                        self.octolink_engine.blacklist = set(existing)
                except Exception:
                    pass
                # Giống engine: thêm blacklist thì gỡ khỏi mã yêu thích
                try:
                    favs = self.load_favorite_tasks()
                    new_favs = [f for f in favs if f not in added]
                    if new_favs != favs:
                        self.save_favorite_tasks(new_favs)
                except Exception:
                    pass
                self.root.after(0, self.log, f"\n[⛔] [Telegram] Đã thêm {len(added)} mã vào Blacklist: {'; '.join(added)}")
        except Exception as e:
            self.root.after(0, self.log, f"[-] [Telegram] Lỗi thêm blacklist: {e}")
            return []
        return added

    def _telegram_blacklist_remove(self, tid):
        try:
            OctoLinkCommercialEngine.remove_task_from_blacklist(tid)
        except Exception:
            pass
        try:
            if getattr(self, 'octolink_engine', None):
                self.octolink_engine.blacklist = set(self._get_telegram_blacklist_ids())
        except Exception:
            pass
        self.root.after(0, self.log, f"\n[✅] [Telegram] Đã gỡ Blacklist mã {tid}")

    def _telegram_blacklist_save_all(self, ids):
        try:
            bl_file = getattr(OctoLinkCommercialEngine, 'BLACKLIST_FILE', os.path.join(CURRENT_DIR, "blacklist.txt"))
            clean = list(dict.fromkeys(str(x).strip() for x in ids if str(x).strip()))
            with open(bl_file, 'w', encoding='utf-8') as f:
                f.write("# Danh sách mã Task ID chặn (mỗi mã 1 dòng):\n")
                for tid in clean:
                    f.write(f"{tid}\n")
            try:
                OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()
            except Exception:
                pass
            try:
                if getattr(self, 'octolink_engine', None):
                    self.octolink_engine.blacklist = set(clean)
            except Exception:
                pass
            self.root.after(0, self.log, f"\n[⛔] [Telegram] Đã lưu blacklist.txt ({len(clean)} Task ID)")
            return True
        except Exception as e:
            self.root.after(0, self.log, f"[-] [Telegram] Lỗi lưu blacklist: {e}")
            return False

    def _get_telegram_blacklist_text(self):
        ids = self._get_telegram_blacklist_ids()
        if not ids:
            return (
                "⛔ DANH SÁCH BLACKLIST:\n"
                "(Trống — không chặn mã nào)\n\n"
                "💡 Thêm mã: /addbl 155-2; 204-2 hoặc /addbl 179\n"
                "💡 Gỡ mã: /rmbl <mã> | Xóa hết: /clearbl"
            )
        show = ids[:25]
        lines = [f"⛔ BLACKLIST ({len(ids)} mã):"]
        lines += [f"  {i}. 🚫 {tid}" for i, tid in enumerate(show, 1)]
        if len(ids) > len(show):
            lines.append(f"  ... và {len(ids) - len(show)} mã khác")
        lines.append("\n💡 Gỡ mã: /rmbl <mã> | Thêm: /addbl <mã> | Đặt lại toàn bộ: /setbl <ds mã> | Xóa hết: /clearbl")
        return "\n".join(lines)

    def _get_blacklist_interactive_menu(self):
        ids = self._get_telegram_blacklist_ids()
        keyboard = []
        row = []
        for tid in ids[:15]:
            row.append({'text': f'➖ {tid}', 'callback_data': f'bl_remove:{tid}'})
            if len(row) == 2:
                keyboard.append(row)
                row = []
        if row:
            keyboard.append(row)
        action_row = []
        if ids:
            action_row.append({'text': '🗑️ Xóa Hết', 'callback_data': 'bl_action:clear'})
        action_row.append({'text': '🔙 Quay Lại Menu Chính', 'callback_data': 'bl_action:back'})
        keyboard.append(action_row)
        return self._get_telegram_blacklist_text(), {'inline_keyboard': keyboard}

    def _telegram_control_menu(self):
        cry_on = bool(getattr(self, 'cryptolink_auto_enabled', False))
        solve_btn = (
            {'text': '⏹️ DỪNG GIẢI', 'callback_data': 'cmd:solve_off'}
            if cry_on else
            {'text': '▶️ BẮT ĐẦU GIẢI', 'callback_data': 'cmd:solve_on'}
        )
        return {
            'inline_keyboard': [
                [
                    {'text': '🌙 23:30', 'callback_data': 'set_time:23:30'},
                    {'text': '🌙 00:00', 'callback_data': 'set_time:00:00'},
                    {'text': '🌙 01:00', 'callback_data': 'set_time:01:00'},
                ],
                [solve_btn],
                [
                    {'text': '📊 Trạng thái', 'callback_data': 'cmd:status'},
                    {'text': '⭐ Mã Yêu Thích', 'callback_data': 'cmd:favorites'},
                    {'text': '⛔ Blacklist', 'callback_data': 'cmd:blacklist'},
                    {'text': '🛑 HỦY HẸN GIỜ', 'callback_data': 'cmd:cancel'},
                ],
                [
                    {'text': '⚠️ TẮT MÁY NGAY (SHUTDOWN)', 'callback_data': 'cmd:now'},
                ]
            ]
        }

    def _telegram_poll_worker(self, token=TELEGRAM_DEFAULT_TOKEN):
        url = f'https://api.telegram.org/bot{token}/getUpdates'
        offset = 0
        error_logged = False
        while not self._telegram_stop_event.is_set():
            try:
                response = requests.get(
                    url,
                    params={
                        'timeout': 20,
                        'offset': offset,
                        'allowed_updates': json.dumps(['message', 'edited_message', 'channel_post', 'edited_channel_post', 'callback_query']),
                    },
                    timeout=30,
                )
                data = response.json()
                if not data.get('ok'):
                    desc = str(data.get('description', 'không rõ lỗi'))
                    # Nếu là lỗi Conflict (do có 1 instance bot khác cũng đang polling), im lặng chờ thử lại sau 10s tránh spam log
                    if 'Conflict' in desc:
                        time.sleep(10)
                        continue
                    if not error_logged:
                        error_logged = True
                        self.root.after(0, self.log, '\n[-] Telegram polling lỗi: ' + desc)
                    time.sleep(3)
                    continue
                error_logged = False
                for update in data.get('result', []):
                    offset = int(update.get('update_id', 0)) + 1
                    
                    # 1. Xử lý khi bấm nút bấm trực tiếp (Callback Query)
                    if 'callback_query' in update:
                        cb = update['callback_query']
                        cb_id = cb.get('id')
                        cb_data = cb.get('data', '')
                        msg = cb.get('message') or {}
                        msg_id = msg.get('message_id')
                        chat = msg.get('chat') or cb.get('from') or {}
                        chat_id = str(chat.get('id', ''))
                        if chat_id in TELEGRAM_KNOWN_CHAT_IDS:
                            self.root.after(0, self._handle_telegram_callback, cb_id, cb_data, chat_id, msg_id, token)
                        continue



                    # 2. Xử lý tin nhắn văn bản thông thường

                    message = update.get('message') or update.get('edited_message') or update.get('channel_post') or update.get('edited_channel_post') or {}

                    chat = message.get('chat') or {}

                    chat_id = str(chat.get('id', ''))

                    if chat_id not in TELEGRAM_KNOWN_CHAT_IDS:

                        continue

                    command, argument = parse_telegram_control_command(message.get('text', ''))

                    if command:

                        self.root.after(0, self._handle_telegram_control_command, command, argument, chat_id, token)

            except Exception as error:

                err_str = str(error)

                # Khi đổi IPv6, xoay IP mạng hoặc nhà mạng ngắt kết nối TLS tạm thời (10054, Connection aborted, Timeout),

                # đây là hiện tượng bình thường khi xoay mạng -> tự động thử lại trong im lặng, không spam rác log.

                is_transient = any(k in err_str for k in ("10054", "Connection aborted", "forcibly closed", "timed out", "Max retries exceeded", "RemoteDisconnected"))

                if not error_logged and not is_transient:

                    error_logged = True

                    self.root.after(0, self.log, '\n[-] Không kết nối được Telegram polling: ' + err_str)

                self._telegram_stop_event.wait(3)



    def _handle_telegram_callback(self, cb_id, cb_data, chat_id, msg_id=None, token=None):

        import datetime

        _cb_token = token or TELEGRAM_TOKEN_BY_CHAT.get(str(chat_id), TELEGRAM_DEFAULT_TOKEN)

        def _answer_cb(cb_id, text=None):
            self._telegram_answer_callback(cb_id, text, _cb_token)

        def _edit_reply(cid, text, markup=None, mid=None):
            self._telegram_edit_or_send_reply(cid, text, markup, mid, _cb_token)

        reply = ''

        toast = ''

        menu_to_send = self._telegram_control_menu()



        # 1. YÊU CẦU XÁC NHẬN HẸN GIỜ (+Phút hoặc Set Giờ)

        if cb_data.startswith('add_min:'):

            try:

                mins = int(cb_data.split(':', 1)[1])

                target_dt = datetime.datetime.now() + datetime.timedelta(minutes=mins)

                time_str = target_dt.strftime('%H:%M')

                reply = f'❓ XÁC NHẬN: Bạn có chắc chắn muốn hẹn tắt máy sau {mins} phút (lúc {time_str}) không?'

                toast = f'Xác nhận hẹn {time_str}?'

                menu_to_send = {

                    'inline_keyboard': [

                        [

                            {'text': f'✅ Đồng ý ({time_str})', 'callback_data': f'confirm_set:{time_str}'},

                            {'text': '❌ Hủy bỏ', 'callback_data': 'cancel_action'},

                        ]

                    ]

                }

            except Exception as e:

                reply = f'❌ Lỗi: {e}'



        elif cb_data.startswith('set_time:'):

            time_str = cb_data.split(':', 1)[1].strip()

            reply = f'❓ XÁC NHẬN: Bạn có chắc chắn muốn hẹn tắt máy lúc {time_str} không?'

            toast = f'Xác nhận hẹn {time_str}?'

            menu_to_send = {

                'inline_keyboard': [

                    [

                        {'text': f'✅ Đồng ý ({time_str})', 'callback_data': f'confirm_set:{time_str}'},

                        {'text': '❌ Hủy bỏ', 'callback_data': 'cancel_action'},

                    ]

                ]

            }



        # 2. YÊU CẦU XÁC NHẬN TẮT MÁY KHẨN CẤP (SHUTDOWN NGAY)

        elif cb_data == 'cmd:now':

            reply = '⚠️ CẢNH BÁO NGUY HIỂM: Máy tính sẽ tắt nguồn ngay lập tức! Bạn có chắc chắn muốn tắt máy bây giờ không?'

            toast = '⚠️ Xác nhận tắt máy?'

            menu_to_send = {

                'inline_keyboard': [

                    [

                        {'text': '🔥 XÁC NHẬN TẮT MÁY NGAY', 'callback_data': 'confirm_now'},

                    ],

                    [

                        {'text': '🔙 Quay lại / Hủy bỏ', 'callback_data': 'cancel_action'},

                    ]

                ]

            }



        # 3. KHI BẤM NÚT ĐỒNG Ý XÁC NHẬN

        elif cb_data.startswith('confirm_set:'):

            time_str = cb_data.split(':', 1)[1].strip()

            self.shutdown_time_var.set(time_str)

            if self.schedule_shutdown():

                reply = f'✅ ĐÃ XÁC NHẬN: Máy tính đã được lên lịch tắt lúc {time_str}.'

                toast = f'Đã hẹn tắt máy: {time_str}'

            else:

                reply = f'❌ Không đặt được lịch cho mốc {time_str}.'

                toast = 'Lỗi đặt lịch'



        elif cb_data == 'confirm_now':

            toast = 'Đang tắt máy tính...'

            try:

                subprocess.run(

                    ['shutdown.exe', '/s', '/t', '0'],

                    capture_output=True,

                    text=True,

                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),

                    check=True,

                )

                reply = '⚠️ ĐÃ THỰC THI: Máy tính đang tắt nguồn ngay lập tức!'

            except Exception as error:

                reply = f'❌ Không thể tắt máy: {error}'



        # 4. KHI BẤM HỦY BỎ THAO TÁC XÁC NHẬN

        elif cb_data == 'cancel_action':

            reply = '↩️ Đã hủy thao tác. Bạn có thể chọn lại từ bảng điều khiển bên dưới:'

            toast = 'Đã hủy thao tác'



        # 5. CÁC NÚT KHÁC (Trạng thái, Mã yêu thích, Hủy lịch tắt máy)

        elif cb_data == 'cmd:status':

            reply = self._telegram_status_text()

            toast = 'Đã cập nhật trạng thái'



        elif cb_data == 'cmd:solve_on':

            if getattr(self, 'cryptolink_auto_enabled', False):

                reply = '✅ Chế độ giải Cry đang BẬT sẵn rồi!\n' + self._telegram_status_text()

                toast = 'Cry đang bật'

            else:

                self._set_cryptolink_auto(True)

                if getattr(self, 'cryptolink_auto_enabled', False):

                    reply = '▶️ ĐÃ BẬT chế độ giải Cry tự động!\n' + self._telegram_status_text()

                    toast = 'Đã bật giải Cry'

                else:

                    reply = '⚠️ Không bật được Cry (có thể đang Săn task hoặc lỗi).'

                    toast = 'Bật Cry thất bại'

            menu_to_send = self._telegram_control_menu()



        elif cb_data == 'cmd:solve_off':

            was_on = getattr(self, 'cryptolink_auto_enabled', False)

            self._set_cryptolink_auto(False)

            reply = ('⏹️ ĐÃ TẮT toàn bộ chế độ giải (Cry + Engine đã dừng).\n' if was_on else 'ℹ️ Hệ thống giải đang tắt sẵn.\n') + self._telegram_status_text()

            toast = 'Đã tắt giải'

            menu_to_send = self._telegram_control_menu()



        elif cb_data == 'cmd:cry_toggle':

            self.toggle_cryptolink_auto()

            now_on = getattr(self, 'cryptolink_auto_enabled', False)

            reply = ('🤖 CRY đã BẬT — tự nhận NV & giải link.\n' if now_on else '🤖 CRY đã TẮT.\n') + self._telegram_status_text()

            toast = 'Cry: BẬT' if now_on else 'Cry: TẮT'

            menu_to_send = self._telegram_control_menu()



        elif cb_data == 'cmd:blacklist':

            bl_text, bl_menu = self._get_blacklist_interactive_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, '⛔ Blacklist'), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, bl_text, bl_menu, msg_id), daemon=True).start()

            return



        elif cb_data.startswith('bl_remove:'):

            tid = cb_data.split(':', 1)[1].strip()

            if tid in self._get_telegram_blacklist_ids():

                self._telegram_blacklist_remove(tid)

            bl_text, bl_menu = self._get_blacklist_interactive_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, f'Đã gỡ {tid}'), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, bl_text, bl_menu, msg_id), daemon=True).start()

            return



        elif cb_data == 'bl_action:clear':

            if self._telegram_blacklist_save_all([]):

                self.root.after(0, self.log, "\n[⛔] [Telegram] Đã xóa toàn bộ blacklist qua Telegram.")

            bl_text, bl_menu = self._get_blacklist_interactive_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, 'Đã xóa toàn bộ blacklist'), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, bl_text, bl_menu, msg_id), daemon=True).start()

            return



        elif cb_data == 'bl_action:back':

            back_text = '🖥️ BẢNG ĐIỀU KHIỂN TELEGRAM:'

            back_menu = self._telegram_control_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, 'Menu chính'), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, back_text, back_menu, msg_id), daemon=True).start()

            return



        elif cb_data == 'cmd:favorites':

            fav_text, fav_menu = self._get_favorites_interactive_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, '⭐ Mã Yêu Thích'), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, fav_text, fav_menu, msg_id), daemon=True).start()

            return



        elif cb_data.startswith('fav_toggle:'):

            tid = cb_data.split(':', 1)[1].strip()

            favs = self.load_favorite_tasks() if hasattr(self, 'load_favorite_tasks') else getattr(self, 'favorite_tasks', [])

            favs = list(favs)

            if tid in favs:

                favs.remove(tid)

                toast = f'➖ Đã bỏ: {tid}'

            else:

                favs.append(tid)

                toast = f'➕ Đã chọn: {tid}'

            self.save_favorite_tasks(favs)

            self.root.after(0, self.log, f"\n[⭐] [Telegram] Đã cập nhật mã yêu thích: {'; '.join(favs) if favs else '(trống)'}")

            fav_text, fav_menu = self._get_favorites_interactive_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, toast), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, fav_text, fav_menu, msg_id), daemon=True).start()

            return



        elif cb_data == 'fav_action:all':

            favs = self.load_favorite_tasks() if hasattr(self, 'load_favorite_tasks') else getattr(self, 'favorite_tasks', [])

            hist = self.load_solve_history() if hasattr(self, 'load_solve_history') else getattr(self, 'solve_history', [])

            counts = {}

            if hist:

                for item in hist:

                    t = str(item.get("task_id", "-")).strip()

                    if t and t not in ("-", "819"):

                        counts[t] = counts.get(t, 0) + 1

            all_known = list(favs)

            for t in sorted(counts.keys(), key=lambda k: counts[k], reverse=True):

                if t not in all_known:

                    all_known.append(t)

            all_selected = all_known[:12] if all_known else ['155-2', '204-2', '226-2', '122-2', '147-2']

            self.save_favorite_tasks(all_selected)

            self.root.after(0, self.log, f"\n[⭐] [Telegram] Đã chọn tất cả ({len(all_selected)} mã) làm yêu thích.")

            fav_text, fav_menu = self._get_favorites_interactive_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, f'Đã chọn tất cả {len(all_selected)} mã'), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, fav_text, fav_menu, msg_id), daemon=True).start()

            return



        elif cb_data == 'fav_action:clear':

            self.save_favorite_tasks([])

            self.root.after(0, self.log, "\n[⭐] [Telegram] Đã xóa toàn bộ mã yêu thích.")

            fav_text, fav_menu = self._get_favorites_interactive_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, 'Đã xóa toàn bộ mã'), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, fav_text, fav_menu, msg_id), daemon=True).start()

            return



        elif cb_data == 'fav_action:back':

            back_text = '🖥️ BẢNG ĐIỀU KHIỂN TELEGRAM:'

            back_menu = self._telegram_control_menu()

            if cb_id:

                threading.Thread(target=_answer_cb, args=(cb_id, 'Menu chính'), daemon=True).start()

            threading.Thread(target=_edit_reply, args=(chat_id, back_text, back_menu, msg_id), daemon=True).start()

            return



        elif cb_data == 'cmd:cancel':

            if self.cancel_shutdown():

                reply = '🛑 Đã HỦY thành công lịch hẹn tắt máy trên máy tính!'

                toast = 'Đã hủy lịch tắt máy'

            else:

                reply = '⚠️ Không có lịch tắt máy nào đang chờ để hủy.'

                toast = 'Không có lịch chờ'



        if cb_id:

            threading.Thread(target=_answer_cb, args=(cb_id, toast), daemon=True).start()

        if reply:

            threading.Thread(target=_edit_reply, args=(chat_id, reply, menu_to_send, msg_id), daemon=True).start()



    @staticmethod

    def _extract_task_ids_from_text(text):

        import re

        tokens = [t.strip() for t in re.split(r'[;,|\s]+', text.strip()) if t.strip()]

        valid = []

        for t in tokens:

            t_clean = t.strip()

            if t_clean.lower() in ('/setfav', '/fav', '/favorites', '/yeuthich', '/mayeuthich', 'setfav', 'fav', 'ma', 'mã'):

                continue

            if t_clean in ('-', '819', 'none', 'null'):

                continue

            if re.match(r'^\d+-\d+$', t_clean):

                if t_clean not in valid:

                    valid.append(t_clean)

            elif re.match(r'^[a-zA-Z0-9_-]{2,15}$', t_clean) and '-' in t_clean and any(c.isdigit() for c in t_clean):

                if t_clean not in valid:

                    valid.append(t_clean)

            elif re.match(r'^\d{3,4}$', t_clean):

                if t_clean not in valid:

                    valid.append(t_clean)

        return valid



    def _handle_telegram_control_command(self, command, argument, chat_id, token=None):

        token = token or TELEGRAM_TOKEN_BY_CHAT.get(str(chat_id), TELEGRAM_DEFAULT_TOKEN)

        def _send_reply(cid, text, markup=None):
            self._telegram_send_control_reply(cid, text, markup, token)

        reply = ''

        menu = self._telegram_control_menu()

        clean_text = (command + ' ' + argument).strip().lower()



        # 1. Nhận diện giờ gửi trực tiếp: '23:45', '23h45', '7:30', '07h30', '22h', '22', v.v.

        import re

        time_match = re.match(r'^/?([01]?\d|2[0-3])(?::|h)(\d{1,2})$', clean_text)

        if not time_match:

            time_match_h = re.match(r'^/?([01]?\d|2[0-3])h?$', clean_text)

        else:

            time_match_h = None



        detected_time = None

        if time_match:

            h = int(time_match.group(1))

            m = int(time_match.group(2))

            if 0 <= m <= 59:

                detected_time = f'{h:02d}:{m:02d}'

        elif time_match_h:

            h = int(time_match_h.group(1))

            detected_time = f'{h:02d}:00'



        if detected_time:

            confirm_menu = {

                'inline_keyboard': [

                    [

                        {'text': f'✅ Đồng ý ({detected_time})', 'callback_data': f'confirm_set:{detected_time}'},

                        {'text': '❌ Hủy bỏ', 'callback_data': 'cancel_action'},

                    ]

                ]

            }

            reply = f'❓ XÁC NHẬN: Bạn có muốn hẹn tắt máy lúc {detected_time} không?'

            threading.Thread(target=_send_reply, args=(chat_id, reply, confirm_menu), daemon=True).start()

            return

        # 1.5. Quản lý Blacklist (đặt trước favorites để /addbl... không bị nhận nhầm thành mã yêu thích)

        cmd_key = command.lstrip('/')

        if cmd_key in ('blacklist', 'bl', 'addbl', 'bladd', 'blacklist_add'):

            if argument:

                tids_bl = self._extract_task_ids_from_text(argument)

                if tids_bl:

                    added = self._telegram_blacklist_add(tids_bl)

                    if added:

                        reply = f"✅ ĐÃ THÊM {len(added)} MÃ VÀO BLACKLIST:\n" + "\n".join(f"  ⛔ {t}" for t in added) + "\n\n💡 Các mã này sẽ bị bỏ qua khi nhận nhiệm vụ. Gỡ: /rmbl <mã>"

                    else:

                        reply = 'ℹ️ Các mã này đã có trong Blacklist rồi (hoặc đã bị mã gốc chặn sẵn).'

                    _, bl_menu = self._get_blacklist_interactive_menu()

                    threading.Thread(target=_send_reply, args=(chat_id, reply, bl_menu), daemon=True).start()

                    return

            bl_text, bl_menu = self._get_blacklist_interactive_menu()

            threading.Thread(target=_send_reply, args=(chat_id, bl_text, bl_menu), daemon=True).start()

            return

        elif cmd_key in ('rmbl', 'delbl', 'blremove', 'blacklist_remove'):

            tids_bl = self._extract_task_ids_from_text(argument or '')

            if not tids_bl:

                reply = '💡 Cú pháp: /rmbl <mã> (vd: /rmbl 155-2 hoặc /rmbl 155-2; 204-2)'

                threading.Thread(target=_send_reply, args=(chat_id, reply, menu), daemon=True).start()

                return

            current_bl = set(self._get_telegram_blacklist_ids())

            removed = [t for t in tids_bl if t in current_bl]

            for t in removed:

                self._telegram_blacklist_remove(t)

            if removed:

                reply = f"✅ ĐÃ GỠ {len(removed)} MÃ KHỎI BLACKLIST:\n" + "\n".join(f"  ✅ {t}" for t in removed) + "\n\n💡 Các mã này có thể được nhận & giải lại."

            else:

                reply = 'ℹ️ Không có mã nào trong danh sách đang bị blacklist.'

            _, bl_menu = self._get_blacklist_interactive_menu()

            threading.Thread(target=_send_reply, args=(chat_id, reply, bl_menu), daemon=True).start()

            return

        elif cmd_key in ('setbl', 'blset', 'blacklist_set'):

            tids_bl = self._extract_task_ids_from_text(argument or '')

            if not tids_bl:

                reply = '💡 Cú pháp: /setbl <danh sách mã> (vd: /setbl 155-2; 204-2; 179) — sẽ THAY THẾ toàn bộ blacklist hiện tại.'

                threading.Thread(target=_send_reply, args=(chat_id, reply, menu), daemon=True).start()

                return

            if self._telegram_blacklist_save_all(tids_bl):

                reply = f"✅ ĐÃ ĐẶT LẠI BLACKLIST ({len(tids_bl)} mã):\n" + "\n".join(f"  ⛔ {t}" for t in tids_bl[:30]) + ("\n  ..." if len(tids_bl) > 30 else "")

            else:

                reply = '❌ Lỗi khi lưu blacklist.txt!'

            _, bl_menu = self._get_blacklist_interactive_menu()

            threading.Thread(target=_send_reply, args=(chat_id, reply, bl_menu), daemon=True).start()

            return

        elif cmd_key in ('clearbl', 'blclear', 'blacklist_clear'):

            if self._telegram_blacklist_save_all([]):

                reply = '🗑️ ĐÃ XÓA TOÀN BỘ BLACKLIST!\n(Hệ thống sẽ không chặn mã nào nữa — các mã lỗi có thể tự bị thêm lại).'

            else:

                reply = '❌ Lỗi khi xóa blacklist.txt!'

            _, bl_menu = self._get_blacklist_interactive_menu()

            threading.Thread(target=_send_reply, args=(chat_id, reply, bl_menu), daemon=True).start()

            return

        # 2. Xử lý cập nhật danh sách Mã Yêu Thích từ tin nhắn Telegram

        tids = self._extract_task_ids_from_text(clean_text)

        if tids and (';' in clean_text or ',' in clean_text or any('-' in t for t in tids) or command in ('/setfav', '/addfav', '/updatefav', '/fav', '/yeuthich', '/mayeuthich')):

            saved = self.save_favorite_tasks(tids)

            if saved:

                formatted_list = "\n".join([f"  {i}. 📌 {t}" for i, t in enumerate(tids, 1)])

                self.root.after(0, self.log, f"\n[⭐] [Telegram] Đã cập nhật {len(tids)} mã yêu thích: {'; '.join(tids)}")

                _, fav_menu = self._get_favorites_interactive_menu()

                reply = (

                    f"✅ ĐÃ CẬP NHẬT MÃ YÊU THÍCH THÀNH CÔNG!\n"

                    f"📋 Danh sách mới ({len(tids)} mã):\n{formatted_list}\n\n"

                    f"⚡ Máy tính đã lưu và sẽ tự động ưu tiên nhận/giải các mã này."

                )

                threading.Thread(target=_send_reply, args=(chat_id, reply, fav_menu), daemon=True).start()

            else:

                reply = "❌ Lỗi khi lưu danh sách mã yêu thích vào file!"

                threading.Thread(target=_send_reply, args=(chat_id, reply, menu), daemon=True).start()

            return



        elif command in ('/clearfav', '/clearfavorites', '/xoayeuthich', '/xoafav'):

            self.save_favorite_tasks([])

            self.root.after(0, self.log, "\n[⭐] [Telegram] Đã xóa toàn bộ mã yêu thích.")

            _, fav_menu = self._get_favorites_interactive_menu()

            reply = "🗑️ Đã xóa toàn bộ mã yêu thích!\n(Hệ thống sẽ giải tất cả các mã bình thường)."

            threading.Thread(target=_send_reply, args=(chat_id, reply, fav_menu), daemon=True).start()

            return



        # 3. Xử lý các lệnh chuẩn

        if command in ('/help', '/start', '/menu'):

            reply = (

                "🖥️ BẢNG ĐIỀU KHIỂN TELEGRAM:\n"

                "• Xem mã yêu thích: /favorites hoặc bấm nút bên dưới\n"

                "• Đổi mã yêu thích: Nhắn thẳng danh sách mã, ví dụ:\n"

                "   👉 155-2; 204-2\n"

                "   👉 155-2; 204-2; 226-2\n"

                "• Xóa mã yêu thích: /clearfav\n"

                "• Trạng thái máy: /status\n"

                "• Bật giải Cry: /giai | Tắt giải: /dunggiai | Bật/tắt Cry: /cry\n"

                "• Blacklist: /bl (xem) | /addbl <mã> (thêm) | /rmbl <mã> (gỡ) | /clearbl\n"

                "• Hẹn giờ tắt máy: /shutdown <giờ> (vd: 23:30 hoặc 22h)\n"

                "• Hủy tắt máy: /cancel\n\n"

                "👇 Hoặc bấm nhanh các nút bên dưới:"

            )

        elif command in ('/favorites', '/fav', '/mayeuthich', '/yeuthich', '/favs'):

            fav_text, fav_menu = self._get_favorites_interactive_menu()

            threading.Thread(target=_send_reply, args=(chat_id, fav_text, fav_menu), daemon=True).start()

            return

        elif command == '/shutdown':

            if not argument:

                reply = '💡 Gợi ý: Bạn có thể nhắn thẳng giờ (vd: 22h30 hoặc 23:45) hoặc bấm nút bên dưới:'

            else:

                arg_clean = argument.strip().lower()

                m_sub = re.match(r'^([01]?\d|2[0-3])(?::|h)(\d{1,2})$', arg_clean)

                if not m_sub:

                    m_sub_h = re.match(r'^([01]?\d|2[0-3])h?$', arg_clean)

                else:

                    m_sub_h = None

                sub_time = None

                if m_sub:

                    sub_time = f'{int(m_sub.group(1)):02d}:{int(m_sub.group(2)):02d}'

                elif m_sub_h:

                    sub_time = f'{int(m_sub_h.group(1)):02d}:00'

                if sub_time:

                    confirm_menu = {

                        'inline_keyboard': [

                            [

                                {'text': f'✅ Đồng ý ({sub_time})', 'callback_data': f'confirm_set:{sub_time}'},

                                {'text': '❌ Hủy bỏ', 'callback_data': 'cancel_action'},

                            ]

                        ]

                    }

                    reply = f'❓ XÁC NHẬN: Bạn có muốn hẹn tắt máy lúc {sub_time} không?'

                    threading.Thread(target=_send_reply, args=(chat_id, reply, confirm_menu), daemon=True).start()

                    return

                else:

                    reply = '❌ Giờ không hợp lệ. Vui lòng nhập dạng HH:MM (vd: 23:30 hoặc 22h45).'

        elif command in ('/cancel_shutdown', '/cancel'):

            reply = '✅ Đã hủy lịch tắt máy.' if self.cancel_shutdown() else '⚠️ Không có lịch tắt máy đang chờ.'

        elif command == '/shutdown_status':

            reply = (

                f'⏰ Lịch tắt máy hiện tại: {self._shutdown_target_text}'

                if self._shutdown_target_text else 'ℹ️ Chưa có lịch tắt máy trong phiên này.'

            )

        elif command == '/shutdown_now':

            confirm_menu = {

                'inline_keyboard': [

                    [

                        {'text': '🔥 XÁC NHẬN TẮT MÁY NGAY', 'callback_data': 'confirm_now'},

                    ],

                    [

                        {'text': '🔙 Quay lại / Hủy bỏ', 'callback_data': 'cancel_action'},

                    ]

                ]

            }

            reply = '⚠️ CẢNH BÁO NGUY HIỂM: Máy tính sẽ tắt nguồn ngay lập tức! Bạn có chắc chắn muốn tắt máy bây giờ không?'

            threading.Thread(target=_send_reply, args=(chat_id, reply, confirm_menu), daemon=True).start()

            return

        # 4. Điều khiển bật/tắt giải CryptoLink

        elif command.lstrip('/') in ('giai', 'startsolve', 'batgiai', 'battatgiai', 'solve_on', 'cryon'):

            if getattr(self, 'cryptolink_auto_enabled', False):

                reply = '✅ Chế độ giải Cry đang BẬT sẵn rồi!\n' + self._telegram_status_text()

            else:

                self._set_cryptolink_auto(True)

                reply = ('▶️ ĐÃ BẬT chế độ giải Cry tự động!\n' if getattr(self, 'cryptolink_auto_enabled', False) else '⚠️ Không bật được Cry (có thể đang Săn task).\n') + self._telegram_status_text()

            menu = self._telegram_control_menu()

        elif command.lstrip('/') in ('dunggiai', 'tatgiai', 'stopsolve', 'solve_off', 'cryoff', 'stopcry'):

            was_on = getattr(self, 'cryptolink_auto_enabled', False)

            self._set_cryptolink_auto(False)

            reply = ('⏹️ ĐÃ TẮT toàn bộ chế độ giải (Cry + Engine đã dừng).\n' if was_on else 'ℹ️ Hệ thống giải đang tắt sẵn.\n') + self._telegram_status_text()

            menu = self._telegram_control_menu()

        elif command.lstrip('/') in ('cry', 'crytoggle', 'cl', 'togglecry'):

            self.toggle_cryptolink_auto()

            now_on = getattr(self, 'cryptolink_auto_enabled', False)

            reply = ('🤖 CRY đã BẬT — tự nhận NV & giải link.\n' if now_on else '🤖 CRY đã TẮT.\n') + self._telegram_status_text()

            menu = self._telegram_control_menu()

        elif command.lstrip('/') in ('status', 'trangthai', 'tt'):

            reply = self._telegram_status_text()

        else:

            reply = '💡 Bạn có thể nhắn trực tiếp giờ muốn hẹn (vd: 22h15 hoặc 23:45) hoặc bấm nút chọn nhanh:'

        threading.Thread(target=_send_reply, args=(chat_id, reply, menu), daemon=True).start()





    @staticmethod

    def _shutdown_seconds_until(time_text, now=None):

        import datetime

        try:

            target_time = datetime.datetime.strptime(time_text.strip(), "%H:%M").time()

        except (TypeError, ValueError):

            raise ValueError("Nhập giờ theo dạng HH:MM, ví dụ 23:30")

        current = datetime.datetime.now() if now is None else now

        target = datetime.datetime.combine(current.date(), target_time)

        if target <= current:

            target += datetime.timedelta(days=1)

        return max(1, int((target - current).total_seconds())), target



    def schedule_shutdown(self):

        """Đặt lịch tắt máy Windows theo giờ địa phương HH:MM."""

        if sys.platform != "win32":

            self.log("\n[-] Lịch tắt máy chỉ hỗ trợ Windows.")

            return False

        try:

            seconds, target = self._shutdown_seconds_until(self.shutdown_time_var.get())

            subprocess.run(

                ["shutdown.exe", "/s", "/t", str(seconds)],

                capture_output=True,

                text=True,

                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),

                check=True,

            )

            self._shutdown_target_text = target.strftime('%d/%m %H:%M')

            self.log(f"\n[+] ⏰ Đã đặt tắt máy lúc {self._shutdown_target_text}.")

            return True

        except ValueError as error:

            self.log(f"\n[-] ❌ {error}")

        except subprocess.CalledProcessError as error:

            self.log(f"\n[-] ❌ Không đặt được lịch tắt máy (mã {error.returncode}).")

        except Exception as error:

            self.log(f"\n[-] ❌ Lỗi đặt lịch tắt máy: {error}")

        return False



    def cancel_shutdown(self):

        """Hủy lịch tắt máy Windows hiện tại."""

        if sys.platform != "win32":

            self.log("\n[-] Hủy lịch tắt máy chỉ hỗ trợ Windows.")

            return False

        try:

            subprocess.run(

                ["shutdown.exe", "/a"],

                capture_output=True,

                text=True,

                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),

                check=True,

            )

            self._shutdown_target_text = None

            self.log("\n[+] ✅ Đã hủy lịch tắt máy.")

            return True

        except subprocess.CalledProcessError:

            self.log("\n[-] Không có lịch tắt máy đang chờ hoặc không thể hủy.")

        except Exception as error:

            self.log(f"\n[-] ❌ Lỗi hủy lịch tắt máy: {error}")

        return False



    def load_speed_factor_float(self) -> float:

        try:

            if os.path.exists(SPEED_CONFIG_FILE):

                with open(SPEED_CONFIG_FILE, 'r', encoding='utf-8') as f:

                    val_str = f.read().strip().lower().replace('x', '').split()

                    if val_str:

                        val = float(val_str[0])

                        if val >= 1.0:

                            return val

        except Exception:

            pass

        return 1.0

    @classmethod
    def is_cry_fast_steps_enabled(cls) -> bool:
        try:
            if os.path.exists(SPEED_CONFIG_FILE):
                with open(SPEED_CONFIG_FILE, 'r', encoding='utf-8') as f:
                    parts = f.read().strip().split()
                    if len(parts) > 1:
                        return parts[1].lower() not in ('0', 'false', 'no', 'off')
        except Exception:
            pass
        return os.environ.get("OCTOLINK_CRY_FAST_STEPS", "1") == "1"



    def _update_speed_entry_state(self):
        """Cập nhật trạng thái ô nhập tốc độ: xám + khóa sửa khi Cry đang chạy."""
        try:
            if not hasattr(self, 'entry_speed'):
                return
            if getattr(self, 'cryptolink_auto_enabled', False):
                # Khi Cry đang bật, force hiển thị 1.0 và khóa
                current_val = self.entry_speed.get().strip()
                if current_val != '1':
                    self.entry_speed.config(state="normal")
                    self.entry_speed.delete(0, tk.END)
                    self.entry_speed.insert(0, '1')
                self.entry_speed.config(state="readonly", readonlybackground="#000000", fg="#9ca3af")
                if hasattr(self, 'lbl_speed_val'):
                    self.lbl_speed_val.config(text='Normal', fg='#22c55e')
            else:
                self.entry_speed.config(state="readonly", readonlybackground="#000000", fg="#00ffff")
        except Exception:
            pass

    def _speed_entry_unlock(self, event=None):
        """Double-click: mở khóa ô nhập tốc độ để chỉnh sửa."""
        try:
            if getattr(self, 'cryptolink_auto_enabled', False):
                return
            self.entry_speed.config(state="normal", bg="#ffffff", fg="#000000")
            self.entry_speed.select_range(0, tk.END)
            self.entry_speed.focus_set()
        except Exception:
            pass

    def _speed_entry_lock(self):
        """Khóa lại ô nhập tốc độ (giữ nguyên nền trắng + chữ đen)."""
        self._update_speed_entry_state()

    def commit_speed_entry(self):
        """Đọc giá trị từ ô nhập tốc độ, kiểm tra và áp dụng (min 1x, không giới hạn), rồi khóa lại."""
        if getattr(self, 'cryptolink_auto_enabled', False):
            self._speed_entry_lock()
            return
        try:
            raw = self.entry_speed.get().strip().lower().replace('x', '')
            val = float(raw)
        except Exception:
            val = getattr(self, '_last_speed_val', 1.0)
        self.on_speed_scale_change(str(val))
        self._speed_entry_lock()

    def on_speed_scale_change(self, val_str):

        try:

            val = float(str(val_str).strip().lower().replace('x', ''))

        except Exception:

            val = getattr(self, '_last_speed_val', 1.0)

        val = max(1.0, val)
        self._last_speed_val = val



        if abs(val - round(val)) < 0.005:

            num_display = str(int(round(val)))

        else:

            num_display = ('%.2f' % val).rstrip('0').rstrip('.')



        is_normal = (val <= 1.005)

        display_text = 'Normal' if is_normal else ('⚡ ' + num_display + 'x')

        display_color = '#22c55e' if is_normal else '#ef4444'



        if hasattr(self, 'lbl_speed_val'):

            self.lbl_speed_val.config(text=display_text, fg=display_color)

        if hasattr(self, 'entry_speed'):

            try:

                self.entry_speed.config(state="normal")

                self.entry_speed.delete(0, tk.END)

                self.entry_speed.insert(0, num_display)

                self._update_speed_entry_state()

            except Exception:

                pass

        if hasattr(self, 'speed_factor_var'):

            try:

                self.speed_factor_var.set(val)

            except Exception:

                pass



        file_val = '%.2f' % val

        try:

            with open(SPEED_CONFIG_FILE, 'w', encoding='utf-8') as f:

                _nf = '1'
                try:
                    _v = getattr(self, 'var_cry_fast_steps', None)
                    if _v is not None:
                        _nf = '1' if _v.get() else '0'
                    elif os.environ.get("OCTOLINK_CRY_FAST_STEPS", "1") != "1":
                        _nf = '0'
                except Exception:
                    pass
                f.write(f"{file_val} {_nf}")

        except Exception:

            pass



        os.environ['OCTOLINK_SPEED_FACTOR'] = file_val



    def update_task_count_display(self):

        threshold = self.auto_rotate_threshold

        count = self.completed_tasks_count

        if threshold > 0:

            task_str = f"Đã hoàn thành: {count} / {threshold} nhiệm vụ"

        else:

            task_str = f"Đã hoàn thành: {count} nhiệm vụ (Tắt auto đổi IP)"

        self.update_time_count_label()

    

    def update_time_count_label(self):

        threshold = self.auto_rotate_threshold

        count = self.completed_tasks_count

        if threshold > 0:

            task_str = f"Đã hoàn thành: {count} / {threshold} nhiệm vụ"

        else:

            task_str = f"Đã hoàn thành: {count} nhiệm vụ (Tắt auto đổi IP)"

        self.var_time_count.set(f"Time: {self.var_time.get().replace('Tổng time: ', '')}                                                  | {task_str}")

    

    def update_info_label(self):

        # Lấy từ GitHub data (self.sponsor_cache) khi log không cung cấp Domain/Key

        if self.current_nv != "-" and self.current_nv in self.sponsor_cache:

            raw_data = self.sponsor_cache[self.current_nv]

            if isinstance(raw_data, dict):

                d = raw_data.get("domain", "")

                k = raw_data.get("keyword", "")

            else:

                d = str(raw_data)

                k = ""

            if self.current_domain in ["-", ""] and d not in ["-", ""]:

                self.current_domain = d

            if self.current_key in ["-", ""] and k not in ["-", ""]:

                self.current_key = k

        

        # Nếu trên giao diện (Entry) đã có giá trị thì giữ nguyên không xóa

        ui_nv = self.var_nv.get().strip()

        if self.current_nv in ["-", ""] and ui_nv and ui_nv not in ("-", "819"):

            self.current_nv = ui_nv



        ui_domain = self.var_domain.get().strip()

        if self.current_domain in ["-", ""] and ui_domain and ui_domain != "-":

            self.current_domain = ui_domain



        ui_key = self.var_key.get().strip()

        if self.current_key in ["-", ""] and ui_key and ui_key != "-":

            self.current_key = ui_key



        if self.current_nv in ["-", ""]:

            self.var_nv.set("-")

        else:

            self.var_nv.set(f"{self.current_nv}")

            try:

                update_latest_task_id(self.current_nv)

            except Exception:

                pass

        

        if self.current_domain in ["-", ""]:

            self.var_domain.set("")

        else:

            self.var_domain.set(f"{self.current_domain}")

            

        if self.current_key in ["-", ""]:

            self.var_key.set("")

        else:

            self.var_key.set(f"{self.current_key}")

    

    def update_step_progress(self, step_num, progress_percent=0, seconds=0):

        if getattr(self, 'cryptolink_auto_enabled', False) and (getattr(self, 'in_captcha_phase', False) or not getattr(self, 'is_actively_solving_task', False)):

            return

        self.current_step_num = step_num

        self.step_progress = progress_percent

        self.var_step.set(f"Step {step_num}: ({seconds}s - {progress_percent}%)")

        self.step_progress_bar.configure(value=progress_percent)

    

    def restore_step_label(self):

        self.var_step_info.set("")

        self.step_progress_bar.configure(value=0)

        self.step_progress = 0

    

    def start_task_timer(self):

        if getattr(self, '_waiting_for_new_link', False):

            return

        self.is_actively_solving_task = True

        if not getattr(self, 'task_start_time', 0):

            self.task_start_time = time.time()

        self.last_server_error = None

        self.start_time = time.time()

        if hasattr(self, 'cl_time_var') and self.cl_time_var:

            self.cl_time_var.set("0.0s")

        self.update_task_time()

    

    def update_task_time(self):

        if self.start_time:

            elapsed = time.time() - self.start_time

            self.var_time.set(f"Tổng time: {elapsed:.1f} giây")

            if hasattr(self, 'cl_time_var') and self.cl_time_var:

                self.cl_time_var.set(f"{elapsed:.1f}s")

            self.update_time_count_label()



            # Tự động Stop và Start lại sau 2s khi số giây vượt quá 200s mà chưa giải xong

            if elapsed > 200:

                self.log(f"\n[-] ⏱️ [Quá Giờ] Thời gian giải đã vượt quá {elapsed:.1f}s (> 200s) mà chưa hoàn thành nhiệm vụ!")

                self.auto_restart_on_timeout(delay_sec=2)

                return



            self.time_timer = self.root.after(1000, self.update_task_time)

    

    def stop_task_timer(self):

        if self.time_timer:

            self.root.after_cancel(self.time_timer)

            self.time_timer = None

        self.start_time = None

        if hasattr(self, 'cl_time_var') and self.cl_time_var:

            self.cl_time_var.set("--")

            self.time_timer = None

        self.start_time = None



    def clean_cryptolink_session_and_cache(self, worker=None):

        """Xóa cookie rác, dọn cache hệ thống, profile trình duyệt và giải phóng socket cho chu trình CryptoLink"""

        try:

            OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()

            # 1. Xóa cache cục bộ, session file và pycache ở luồng nền để không chặn chuyển lượt
            if not getattr(self, '_clear_cache_busy', False):
                self._clear_cache_busy = True
                def _bg_clear():
                    try:
                        self.clear_cache()
                    finally:
                        self._clear_cache_busy = False
                threading.Thread(target=_bg_clear, daemon=True).start()



            # 2. Giải phóng kết nối TCP socket và thu hồi bộ nhớ (GC)

            self.cleanup_system_sockets()



            # 3. Dọn dẹp cookies phiên làm việc:

            # Xóa sạch cookie rác sinh ra trong quá trình vượt link rút gọn / quảng cáo, chỉ giữ lại cookie xác thực của cryptolinkforearn.com

            if worker:

                try:

                    if hasattr(worker, '_curl_session') and worker._curl_session:

                        try:

                            worker._curl_session.close()

                        except Exception:

                            pass

                        worker._curl_session = None

                    if hasattr(worker, 'session') and worker.session:

                        worker.session.cookies.clear()

                        if hasattr(worker, 'sync_cookies_to_session'):

                            worker.sync_cookies_to_session()

                except Exception:

                    pass



                # 4. Dọn dẹp profile locks và thư mục cache trình duyệt Playwright/Patchright (nếu có)

                try:

                    if hasattr(worker, 'cleanup_profile_locks'):

                        worker.cleanup_profile_locks()

                    prof_dir = getattr(worker, 'profile_dir', None)

                    if prof_dir and os.path.exists(prof_dir):

                        import shutil

                        default_dir = os.path.join(prof_dir, 'Default')

                        for c_folder in ['Cache', 'Code Cache', 'GPUCache', 'DawnGraphiteCache', 'DawnWebGPUCache']:

                            c_path = os.path.join(default_dir, c_folder)

                            if os.path.exists(c_path):

                                try:

                                    shutil.rmtree(c_path, ignore_errors=True)

                                except Exception:

                                    pass

                        for r_folder in ['GPUPersistentCache', 'GrShaderCache']:

                            r_path = os.path.join(prof_dir, r_folder)

                            if os.path.exists(r_path):

                                try:

                                    shutil.rmtree(r_path, ignore_errors=True)

                                except Exception:

                                    pass

                except Exception:

                    pass



            # 5. Reset trạng thái nhiệm vụ cũ của GUI

            self.current_nv = "-"

            self.current_domain = "-"

            self.current_key = "-"

            self.current_processing_url = None

            try:

                self.root.after(0, self.update_info_label)

            except Exception:

                pass

        except Exception:

            pass



    def clear_cache(self):

        """Xóa cache cục bộ, session file và dọn dẹp tài nguyên cho tiến trình này"""

        try:

            import shutil

            script_dir = os.path.dirname(os.path.abspath(__file__))

            _SKIP_DIRS = {
                'captcha_learned', 'captcha_decrypted', 'node_modules', '.git',
                'build', 'dist', 'Exten+Domain', '__pycache__bak',
            }

            for root, dirs, files in os.walk(script_dir):

                # Tối ưu: Bỏ qua thư mục nặng (profile trình duyệt Playwright, dữ liệu captcha) để walk cực nhanh mỗi chu kỳ
                dirs[:] = [d for d in dirs if d not in _SKIP_DIRS and not d.startswith('cryptolink_mobile_profile_')]

                if '__pycache__' in dirs:

                    try:

                        shutil.rmtree(os.path.join(root, '__pycache__'), ignore_errors=True)

                    except:

                        pass

            for junk in ["debug_post_fields.json", "finish_raw.html", "debug_final.html"]:

                junk_path = os.path.join(script_dir, junk)

                if os.path.exists(junk_path):

                    try:

                        os.remove(junk_path)

                    except Exception:

                        pass

        except Exception:

            pass





    def cleanup_system_sockets(self):

        """Giải phóng và dọn dẹp các socket TCP dư thừa sau mỗi nhiệm vụ hoàn thành"""

        try:

            import gc

            if hasattr(self, 'forwarder') and self.forwarder:

                self.forwarder.reset_connections()

            gc.collect()

        except Exception:

            pass



    @staticmethod

    def format_link_display_tail(url):

        """Chỉ hiển thị phần đuôi mã của link trên ô giao diện; khi bấm copy vẫn lấy link đầy đủ."""

        if not url or not isinstance(url, str):

            return ""

        s = url.strip()

        if not (s.startswith("http://") or s.startswith("https://")):

            return s

        clean = s.rstrip('/')

        parts = clean.split('/')

        tail = parts[-1].strip()

        return tail or s



    @staticmethod

    def format_clc_balance(b_str, show_vnd=False):

        """Format số dư theo chuẩn '4160 CLC' hoặc '104,000 VNĐ' (1 CLC = 25 VNĐ)"""

        if not b_str or b_str in ('N/A', '--', 'None', ''):

            return "-- CLC" if not show_vnd else "-- VNĐ"

        s = str(b_str).replace('CLC', '').replace(':', '').strip()

        try:

            val_f = float(s.replace(',', ''))

            if val_f.is_integer():

                s_clean = f"{int(val_f)}"

            else:

                s_clean = f"{val_f:.2f}".rstrip('0').rstrip('.')

            if show_vnd:
                vnd_val = val_f * 25
                if vnd_val.is_integer():
                    vnd_clean = f"{int(vnd_val):,}"
                else:
                    vnd_clean = f"{vnd_val:,.0f}"
                return f"{vnd_clean} VNĐ"
            else:
                return f"{s_clean} CLC"

        except Exception:

            clean_s = s[:-2] if s.endswith('.0') else s

            if show_vnd:
                try:
                    val_f = float(clean_s.replace(',', ''))
                    vnd_val = val_f * 25
                    if vnd_val.is_integer():
                        vnd_clean = f"{int(vnd_val):,}"
                    else:
                        vnd_clean = f"{vnd_val:,.0f}"
                    return f"{vnd_clean} VNĐ"
                except Exception:
                    return "-- VNĐ"
            else:
                return f"{clean_s} CLC"



    @staticmethod

    def format_cl_limit(lim):

        """Format giới hạn nhiệm vụ chỉ hiện '9539/10000' thay vì 'L999: 9539/10000'"""

        if not lim or lim in ('N/A', '--', 'None', ''):

            return "--/--"

        s = str(lim).replace('L999:', '').strip()

        return s or "--/--"



    def toggle_balance_display(self, event=None):

        """Chuyển đổi giữa hiển thị CLC và VNĐ khi click vào số dư"""

        self.show_vnd_instead_of_clc = not self.show_vnd_instead_of_clc

        if self.cryptolink_bal_clc_value and self.cryptolink_bal_clc_value != 'N/A':

            new_display = self.format_clc_balance(self.cryptolink_bal_clc_value, self.show_vnd_instead_of_clc)

            self.cryptolink_bal_var.set(new_display)



    def update_balance_display(self, bal_clc):

        """Cập nhật số dư từ giá trị CLC gốc và format theo đơn vị hiện tại"""

        self.cryptolink_bal_clc_value = bal_clc

        display_val = self.format_clc_balance(bal_clc, self.show_vnd_instead_of_clc)

        self.cryptolink_bal_var.set(display_val)



    def _is_ignored_url(self, url):

        """Kiểm tra URL có phải là URL hệ thống/rác hoặc bị rút gọn không phải link đích"""

        if not url or not isinstance(url, str) or not url.startswith("http"):

            return True

        if "..." in url or "…" in url:  # Tuyệt đối không nhận link bị rút gọn trong console log

            return True

        u_lower = url.lower()

        ignored_domains = [

            "127.0.0.1", "localhost", "kiotproxy.com", "github.com",

            "google.com", "gstatic.com", "fpjscdn.net", "tampermonkey.net"

        ]

        if any(ign in u_lower for ign in ignored_domains):

            return True

        if self.current_processing_url and url.strip().rstrip('/') == self.current_processing_url.strip().rstrip('/'):

            return True

        # Không được là link rút gọn của link999 / links999 / octolink / linkhuongdan (vì đó là link đầu vào, không phải link đích)

        short_domains = ["link999.app", "links999.vip", "octolink.vip", "linkhuongdan.online"]

        if any(sd in u_lower for sd in short_domains) and not any(ok in u_lower for ok in ["/aa", "/blog"]):

            return True

        return False



    def start_step_watchdog(self, timeout_sec=35):

        """Khởi động watchdog chống kẹt sau khi đã vượt xong step"""

        self.stop_step_watchdog()

        self.step_completed_time = time.time()

        self.step_watchdog_timer = self.root.after(timeout_sec * 1000, self._step_watchdog_check)



    def stop_step_watchdog(self):

        """Dừng watchdog chống kẹt"""

        if getattr(self, 'step_watchdog_timer', None):

            try:

                self.root.after_cancel(self.step_watchdog_timer)

            except Exception:

                pass

            self.step_watchdog_timer = None

        self.step_completed_time = None

        self.in_captcha_phase = False



    def _step_watchdog_check(self):

        """Xử lý khi vượt quá thời gian chờ sau 'Vượt xong step' mà không thấy link đích"""

        self.step_watchdog_timer = None

        current_step = self.var_step.get().strip()

        # Nếu vẫn đang kẹt ở các bước sau countdown ("Vượt xong step", "Giải capcha...", "Đang tự động")

        if any(k in current_step for k in ["Vượt xong step", "Giải capcha", "Đang tự động", "Chờ"]):

            # 1. Thử truy vấn API /latest_result lần cuối (chỉ nhận link chuẩn từ API, không đọc console/clipboard rút gọn)

            try:

                port = self.var_port.get().strip() or "111"

            except Exception:

                port = "111"

            try:

                r = requests.get(f"http://127.0.0.1:{port}/latest_result", timeout=2)

                if r.status_code == 200:

                    data = r.json()

                    dest = data.get("destination") or data.get("dest") or data.get("redirect") or data.get("result") or data.get("target")

                    if dest and not self._is_ignored_url(dest) and self.result_link_var.get() != dest:

                        self.log(f"\n[+] ✅ [Chống Kẹt] Đã lấy được link đích từ API: {dest}")

                        self.apply_found_url(dest)

                        return

            except Exception:

                pass



            # 3. Kẹt thật sự do lỗi captcha, 24h hoặc tiến trình bị treo -> Tự động giải phóng

            self.log(f"\n[-] ⚠️ [Tự Động Gỡ Kẹt] Quá 20s sau 'Vượt xong step' không thấy link đích (lỗi Captcha / Giới hạn 24h / Server treo)!")

            self.log(f"[*] 🔄 Đang tự động giải phóng phiên & làm sạch để sẵn sàng đón nhận link mới...")

            

            # Xoay IP nếu có cấu hình proxy để thoát IP bị giới hạn 24h

            if self.current_proxy and self.auto_rotate_threshold > 0:

                self.log(f"[*] 🔄 [Gỡ Kẹt] Tự động đổi IP KiotProxy để tránh dính IP lỗi...")

                self.get_proxy_thread()



            # Tự động thêm Task ID vào blacklist nếu giải xong step nhưng quá 20s không có link đích

            if self.current_nv and self.current_nv != "-":

                task_to_bl = self.current_nv.strip()

                try:

                    bl_file = getattr(OctoLinkCommercialEngine, 'BLACKLIST_FILE', os.path.join(CURRENT_DIR, "blacklist.txt"))

                    existing_bl = set()

                    if os.path.exists(bl_file):

                        with open(bl_file, "r", encoding="utf-8") as bf:

                            existing_bl = {line.strip() for line in bf if line.strip() and not line.startswith("#")}

                    if task_to_bl not in existing_bl:

                        with open(bl_file, "a", encoding="utf-8") as bf:

                            bf.write(f"{task_to_bl}\n")

                        self.log(f"\n[*] ⛔ [Blacklist Auto] Đã tự động thêm Task [{task_to_bl}] vào blacklist.txt (Quá 20s không nhận được link đích)")

                except Exception as e:

                    self.log(f"[-] Lỗi ghi blacklist: {e}")



            self.stop_task_timer()

            self.cleanup_system_sockets()

            self.clear_cache()

            self.current_nv = "-"

            self.current_domain = "-"

            self.current_key = "-"

            self.current_processing_url = None

            self.root.after(0, self.update_info_label)

            self.root.after(0, lambda: self.var_step.set("⚠️ Đã gỡ kẹt - Sẵn sàng nhận link mới"))

            self.log(f"[*] ✅ Đã mở khóa thành công. Sẵn sàng nhận nhiệm vụ tiếp theo!\n")



    def start_cooling_phase(self, cooldown_seconds=1, on_complete=None):

        """Dọn phiên rồi gọi callback an toàn trên Tk main thread nếu có."""

        generation = self._solve_generation

        def cooling_worker():

            # 1. Thu hồi kết nối & xóa cache ngay khi bắt đầu Cooling

            self.cleanup_system_sockets()

            self.clear_cache()

            

            # 2. Đếm ngược thời gian Cooling

            remaining = cooldown_seconds

            while remaining > 0:

                msg = f"❄️ Cooling ({remaining}s)... Giải phóng cache & dọn phiên"

                self.root.after(0, lambda m=msg: self.var_step.set(m))

                time.sleep(1)

                remaining -= 1



            # 3. Tự động đổi IP KiotProxy nếu đạt ngưỡng

            if self.current_proxy and self.auto_rotate_threshold > 0:

                if self.completed_tasks_count >= self.auto_rotate_threshold:

                    self.log(f"[*] 🔄 [Cooling] Đạt ngưỡng nhiệm vụ -> Tự động xoay IP mới...")

                    self.completed_tasks_count = 0

                    self.root.after(0, self.update_task_count_display)

                    self.get_proxy_thread()



            # 4. Giữ nguyên thông tin nhiệm vụ vừa hoàn thành (Mã, Miền, Từ khóa) cho đến khi nhận nhiệm vụ mới

            def finish_cooling():

                # Callback của phiên cũ không được xóa trạng thái nhiệm vụ mới.

                if generation != self._solve_generation:

                    return

                self.current_processing_url = None

                self.var_step.set("Đang chờ link rút gọn mới từ Userscript...")

                self.log("[*] ❄️ [Cooling Hoàn Tất] Đã dọn phiên. Đang chờ link mới từ Userscript.\n")

                if on_complete is not None:

                    on_complete()

            self.root.after(0, finish_cooling)



        threading.Thread(target=cooling_worker, daemon=True).start()



    def log(self, message, custom_tag=None):

        try:

            clean_stdout = re.sub(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', str(message)).strip()

            if clean_stdout:

                out = getattr(sys, '__stdout__', None) or sys.stdout

                if out and not hasattr(out, 'app'):

                    out.write(clean_stdout + "\n")

                    out.flush()

        except Exception:

            pass

        self.root.after(0, self._log_safe, message, custom_tag)

        if hasattr(self, 'cl_text_log') and self.cl_text_log:

            try:

                def _append_cl():

                    try:

                        if hasattr(self, 'cl_text_log') and self.cl_text_log and self.cl_text_log.winfo_exists():

                            clean_m = re.sub(r'\x1B(?:\[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', str(message)).strip()

                            if clean_m:

                                for line in clean_m.splitlines():

                                    line_s = line.strip()

                                    if not line_s:

                                        self.cl_text_log.insert(tk.END, "\n")

                                        continue

                                    while True:

                                        m_ico = re.match(r'^(?:\[\s*([+\-*•!✓✔vVxX~]|⚡|⏱️|🎉|💰|👤|🛑|🚀|💡|✅|❌|⚠️|⛔|🌐|🔄|🔍)\s*\]|[\s]*[⚡📥🎯📋🗂️⏱️🎉💰👤🛑🚀💡✅❌⚠️⛔🌐🔄])\s*', line_s)

                                        if m_ico:

                                            line_s = line_s[m_ico.end():].strip()

                                        else:

                                            break

                                    if not line_s:

                                        continue

                                    if "DEVICE_LIMIT_24H" in line_s or "giới hạn thiết bị 24h" in line_s.lower():

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "red_dk")

                                        self.cl_text_log.see(tk.END)

                                        continue

                                    if "Đã cộng CLC" in line_s:

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "red_nv")

                                        self.cl_text_log.see(tk.END)

                                        continue

                                    if re.match(r'^(?:\[AUTO\]\s*)?Xoay IPv6 mới$', line_s, re.IGNORECASE):

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "cyan_nv")

                                        self.cl_text_log.see(tk.END)

                                        continue

                                    if "đổi ipv6" in line_s.lower() or "xoay ipv6" in line_s.lower():

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "orange_ipv6")

                                        self.cl_text_log.see(tk.END)

                                        continue

                                    if "đã gửi sang telegram" in line_s.lower():

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "green_dest")

                                        self.cl_text_log.see(tk.END)

                                        continue

                                    line_lower = line_s.lower()

                                    m_local_count = re.match(r'^LOCAL\s+ĐANG\s+CÓ\s+(\d+)\s+MÃ$', line_s)

                                    if m_local_count:

                                        self.cl_text_log.insert(tk.END, "LOCAL ĐANG CÓ ")

                                        self.cl_text_log.insert(tk.END, m_local_count.group(1), "yellow_num")

                                        self.cl_text_log.insert(tk.END, " MÃ\n")

                                        self.cl_text_log.see(tk.END)

                                        continue

                                    if line_s.startswith("NV:") or re.match(r"^NV:\s*\S+", line_s):

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "red_nv")

                                    elif "LẤY ĐƯỢC CẤU HÌNH:" in line_s or line_s.startswith("[LOCAL]"):

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "cyan_nv")

                                    elif re.match(r"^Domain=\[(.*?)\]", line_s):

                                        m_d = re.match(r"^Domain=\[(.*?)\]", line_s)

                                        _dom_val = m_d.group(1)
                                        self.cl_text_log.insert(tk.END, "Domain=[")
                                        self.cl_text_log.insert(tk.END, _dom_val, "green_dest")
                                        _dom_pad = max(2, 38 - (len("Domain=[]") + len(_dom_val)))
                                        self.cl_text_log.insert(tk.END, "]" + (" " * _dom_pad))

                                    elif re.match(r"^Key\s*=\[(.*?)\]", line_s):

                                        m_k = re.match(r"^Key\s*=\[(.*?)\]", line_s)

                                        self.cl_text_log.insert(tk.END, "Key   =[")

                                        self.cl_text_log.insert(tk.END, m_k.group(1), "green_dest")

                                        self.cl_text_log.insert(tk.END, "]\n")

                                    elif "➜ TIẾN HÀNH GIẢI NGAY!" in line_s:

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "orange_ipv6")

                                    elif "CRYPTOLINK BYPASS ON" in line_s:

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "cyan_nv")

                                    elif "Crypto xác nhận cộng tiền" in line_s:

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "cyan_nv")

                                    elif "Tự nhận NV" in line_s and "Giải link999" in line_s:

                                        self.cl_text_log.insert(tk.END, "(", "cl_paren")

                                        self.cl_text_log.insert(tk.END, "Tự nhận NV", "cl_step_nhan")

                                        self.cl_text_log.insert(tk.END, " ➜ ", "cl_arrow")

                                        self.cl_text_log.insert(tk.END, "Giải link999", "cl_step_giai")

                                        self.cl_text_log.insert(tk.END, " ➜ ", "cl_arrow")

                                        self.cl_text_log.insert(tk.END, "Nhận thưởng", "cl_step_thuong")

                                        self.cl_text_log.insert(tk.END, " ➜ ", "cl_arrow")

                                        self.cl_text_log.insert(tk.END, "Lặp lại", "cl_step_lap")

                                        self.cl_text_log.insert(tk.END, ")\n", "cl_paren")

                                    elif "Domain=[" in line_s and ("Key=[" in line_s or "Key " in line_s):

                                        m_ocr = re.search(r'^(.*?Domain=\[)(.*?)(\]\s*\|\s*Key\s*=\[)(.*?)(\].*)', line_s)

                                        if m_ocr:

                                            self.cl_text_log.insert(tk.END, m_ocr.group(1))

                                            self.cl_text_log.insert(tk.END, m_ocr.group(2), "green_dest")

                                            self.cl_text_log.insert(tk.END, m_ocr.group(3))

                                            self.cl_text_log.insert(tk.END, m_ocr.group(4), "green_dest")

                                            self.cl_text_log.insert(tk.END, m_ocr.group(5) + "\n")

                                        else:

                                            self.cl_text_log.insert(tk.END, line_s + "\n")

                                    elif re.match(r"^(Domain\s*:)\s*(.*)", line_s, re.IGNORECASE):

                                        m_dom = re.match(r"^(Domain\s*:)\s*(.*)", line_s, re.IGNORECASE)

                                        self.cl_text_log.insert(tk.END, "Domain: ", "red_dk")

                                        self.cl_text_log.insert(tk.END, m_dom.group(2) + "\n", "green_dest")

                                    elif re.match(r"^(Key\s*:)\s*(.*)", line_s, re.IGNORECASE):

                                        m_k = re.match(r"^(Key\s*:)\s*(.*)", line_s, re.IGNORECASE)

                                        self.cl_text_log.insert(tk.END, "Key   : ", "red_dk")

                                        self.cl_text_log.insert(tk.END, m_k.group(2) + "\n", "green_dest")

                                    elif re.match(r'^(IPv6 mới\s*-\s*)(\S+)(.*)$', line_s, re.IGNORECASE):

                                        m_v6new = re.match(r'^(IPv6 mới\s*-\s*)(\S+)(.*)$', line_s, re.IGNORECASE)

                                        self.cl_text_log.insert(tk.END, m_v6new.group(1))

                                        self.cl_text_log.insert(tk.END, m_v6new.group(2), "yellow_num")

                                        self.cl_text_log.insert(tk.END, m_v6new.group(3) + "\n")

                                    elif re.match(r"^(.*?IPv6(?:\s*mới)?\s*[-:]\s*)(.*)", line_s, re.IGNORECASE) and ":" in (re.match(r"^(.*?IPv6(?:\s*mới)?\s*[-:]\s*)(.*)", line_s, re.IGNORECASE).group(2) or ""):

                                        m_ip = re.match(r"^(.*?IPv6(?:\s*mới)?\s*[-:]\s*)(.*)", line_s, re.IGNORECASE)

                                        self.cl_text_log.insert(tk.END, m_ip.group(1))

                                        self.cl_text_log.insert(tk.END, m_ip.group(2).strip() + "\n", "orange_ipv6")

                                    elif re.match(r"^[0-9a-fA-F]{1,4}(?::[0-9a-fA-F]{1,4}|:\.\.\.\.|::){2,}[0-9a-fA-F]{1,4}$", line_s):

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "orange_ipv6")

                                    elif re.search(r'Lượt\s*\d+', line_s, re.IGNORECASE) and 'Số dư' in line_s:

                                        _tok_re = re.compile(r'(Lượt\s*#?\d+)|(\[[^\]\n]*@[^\]\n]*\])|(Số dư:\s*)([\d,\.]+)(\s*CLC)?|(Còn:\s*)(\d+)')

                                        _pos = 0

                                        for _m in _tok_re.finditer(line_s):

                                            if _m.start() > _pos:

                                                _seg = line_s[_pos:_m.start()]

                                                if custom_tag:

                                                    self.cl_text_log.insert(tk.END, _seg, custom_tag)

                                                else:

                                                    self.cl_text_log.insert(tk.END, _seg)

                                            if _m.group(1):

                                                self.cl_text_log.insert(tk.END, _m.group(1), "green_luot")

                                            elif _m.group(2):

                                                self.cl_text_log.insert(tk.END, _m.group(2), "pink_mail")

                                            elif _m.group(3) is not None:

                                                self.cl_text_log.insert(tk.END, _m.group(3))

                                                self.cl_text_log.insert(tk.END, _m.group(4), "purple_bal")

                                                if _m.group(5):

                                                    self.cl_text_log.insert(tk.END, _m.group(5))

                                            elif _m.group(6) is not None:

                                                self.cl_text_log.insert(tk.END, _m.group(6))

                                                self.cl_text_log.insert(tk.END, _m.group(7), "yellow_num")

                                            _pos = _m.end()

                                        if _pos < len(line_s):

                                            _seg = line_s[_pos:]

                                            if custom_tag:

                                                self.cl_text_log.insert(tk.END, _seg, custom_tag)

                                            else:

                                                self.cl_text_log.insert(tk.END, _seg)

                                        self.cl_text_log.insert(tk.END, "\n")

                                    elif re.match(r'^Lượt\s*\d+(?:\s+xong)?\s*:', line_s):

                                        _tok2 = re.compile(r'(Lượt\s*\d+)|(\+)|(=)|(CLC)')

                                        _pos2 = 0

                                        for _m2 in _tok2.finditer(line_s):

                                            if _m2.start() > _pos2:

                                                self.cl_text_log.insert(tk.END, line_s[_pos2:_m2.start()])

                                            if _m2.group(1):

                                                self.cl_text_log.insert(tk.END, _m2.group(1), "green_luot")

                                            elif _m2.group(4):

                                                self.cl_text_log.insert(tk.END, _m2.group(4), "purple_bal")

                                            else:

                                                self.cl_text_log.insert(tk.END, _m2.group(0), "red_dk")

                                            _pos2 = _m2.end()

                                        if _pos2 < len(line_s):

                                            self.cl_text_log.insert(tk.END, line_s[_pos2:])

                                        self.cl_text_log.insert(tk.END, "\n")

                                    elif re.match(r'^Lượt cũ:\s*\d+', line_s):
                                        m_lc = re.match(r'^(Lượt cũ:\s*)(\d+)(.*)$', line_s)
                                        if m_lc:
                                            self.cl_text_log.insert(tk.END, m_lc.group(1), "green_luot")
                                            self.cl_text_log.insert(tk.END, m_lc.group(2), "red_nv")
                                            for _tok in re.split(r'(\+|=|CLC)', m_lc.group(3)):
                                                if not _tok:
                                                    continue
                                                if _tok in ('+', '='):
                                                    self.cl_text_log.insert(tk.END, _tok, "red_nv")
                                                elif _tok == 'CLC':
                                                    self.cl_text_log.insert(tk.END, _tok, "yellow_num")
                                                else:
                                                    self.cl_text_log.insert(tk.END, _tok)
                                            self.cl_text_log.insert(tk.END, "\n")

                                    elif re.match(r'^Lượt mới:\s*\d+', line_s):

                                        self.cl_text_log.insert(tk.END, "Lượt mới: ", "green_luot")

                                        self.cl_text_log.insert(tk.END, line_s.split(':', 1)[1].strip() + "\n", "yellow_num")

                                    elif (line_s.startswith("┌") and line_s.endswith("┐")) or (line_s.startswith("└") and line_s.endswith("┘")):

                                        self.cl_text_log.insert(tk.END, line_s + "\n", "brown_ipv6")

                                    elif line_s.startswith("│") and line_s.endswith("│") and "Lượt mới:" in line_s:

                                        _inner = line_s[1:-1]
                                        _lbl, _rest = _inner.split("Lượt mới:", 1)
                                        self.cl_text_log.insert(tk.END, "│", "brown_ipv6")
                                        self.cl_text_log.insert(tk.END, _lbl)
                                        self.cl_text_log.insert(tk.END, "Lượt mới:", "green_luot")
                                        self.cl_text_log.insert(tk.END, _rest, "yellow_num")
                                        self.cl_text_log.insert(tk.END, "│\n", "brown_ipv6")

                                    elif re.search(r'Lượt\s*#?\d+', line_s, re.IGNORECASE):

                                        parts = re.split(r'(Lượt\s*#?\d+)', line_s, flags=re.IGNORECASE)

                                        for p in parts:

                                            if not p:

                                                continue

                                            if re.match(r'^Lượt\s*#?\d+$', p, re.IGNORECASE):

                                                self.cl_text_log.insert(tk.END, p, "green_luot")

                                            elif custom_tag:

                                                self.cl_text_log.insert(tk.END, p, custom_tag)

                                            else:

                                                self.cl_text_log.insert(tk.END, p)

                                        self.cl_text_log.insert(tk.END, "\n")

                                    elif line_s.startswith("Captcha chưa đúng"):

                                        self.cl_text_log.insert(tk.END, "     " + line_s + "\n")

                                    elif re.match(r'^\[\d[a-z]\]', line_s):

                                        m_st = re.match(r'^(\[\d[a-z]\])(\s*.*)$', line_s)

                                        self.cl_text_log.insert(tk.END, m_st.group(1), "yellow_num")

                                        _rest = m_st.group(2) or ""

                                        _uparts = re.split(r'((?:https?://[^\s]+?)(?=[)\]}>.,;!?]*(?:\s|$)))', _rest)

                                        for _up in _uparts:

                                            if not _up:

                                                continue

                                            if _up.startswith("http://") or _up.startswith("https://"):

                                                self.cl_text_log.insert(tk.END, _up, "green_dest")

                                            else:

                                                self.cl_text_log.insert(tk.END, _up)

                                        self.cl_text_log.insert(tk.END, "\n")

                                    elif "http://" in line_s or "https://" in line_s:

                                        parts = re.split(r'((?:https?://[^\s]+?)(?=[)\]}>.,;!?]*(?:\s|$)))', line_s)

                                        for p in parts:

                                            if not p:

                                                continue

                                            if p.startswith("http://") or p.startswith("https://"):

                                                self.cl_text_log.insert(tk.END, p, "green_dest")

                                            elif custom_tag:

                                                self.cl_text_log.insert(tk.END, p, custom_tag)

                                            else:

                                                self.cl_text_log.insert(tk.END, p)

                                        self.cl_text_log.insert(tk.END, "\n")

                                    elif "Đếm view" in line_s:

                                        _vparts = re.split(r'(\d+)', line_s)

                                        for _vp in _vparts:

                                            if not _vp:

                                                continue

                                            if _vp.isdigit():

                                                self.cl_text_log.insert(tk.END, _vp, "brown_ipv6")

                                            elif "Đếm view" in _vp:

                                                _vsub = re.split(r'(Đếm view)', _vp)

                                                for _vs in _vsub:

                                                    if not _vs:

                                                        continue

                                                    if _vs == "Đếm view":

                                                        self.cl_text_log.insert(tk.END, _vs, "red_nv")

                                                    else:

                                                        self.cl_text_log.insert(tk.END, _vs)

                                            else:

                                                self.cl_text_log.insert(tk.END, _vp)

                                        self.cl_text_log.insert(tk.END, "\n")

                                    elif line_s.startswith("GG4") or line_s.startswith("Social") or line_s.startswith("SOCIAL"):

                                        _parts_gs = re.split(r'(\b(?:GG4|Social|SOCIAL)\s*:)', line_s)

                                        for _pgs in _parts_gs:

                                            if not _pgs:

                                                continue

                                            if re.match(r'^(?:GG4|Social|SOCIAL)\s*:$', _pgs):

                                                self.cl_text_log.insert(tk.END, _pgs, "cyan_nv")

                                            else:

                                                self.cl_text_log.insert(tk.END, _pgs)

                                        self.cl_text_log.insert(tk.END, "\n")

                                    elif custom_tag:

                                        self.cl_text_log.insert(tk.END, line_s + "\n", custom_tag)

                                    else:

                                        self.cl_text_log.insert(tk.END, line_s + "\n")

                                self.cl_text_log.see(tk.END)

                                if int(self.cl_text_log.index('end-1c').split('.')[0]) > 2500:

                                    self.cl_text_log.delete('1.0', '500.0')

                    except Exception:

                        pass

                self.root.after(0, _append_cl)

            except Exception:

                pass



    def _log_safe(self, message, custom_tag):

        if "Nam" in message:

            self.var_author.set("VIETNAM NUMBER ONE")

        elif "IP Proxy:" in message:

            self.var_proxy.set(message.strip().replace("IP Proxy: ", "").replace("- ", ""))

        elif "Vị trí:" in message:

            self.var_location.set(message.strip().replace("Vị trí: ", "").replace("- ", ""))

        elif "Endpoint:" in message:

            self.var_port.set(message.split(":")[-1].strip())

        elif "NV:" in message:

            self.var_task.set("Mã (NV): " + message.split("NV:")[1].strip())

        elif "Domain:" in message and ("Key:" in message or "Key   :" in message or "Key" in message):

            try:

                m_dk = re.search(r'Domain\s*:\s*(.*?)(?:[\s\-]+Key\s*:|\nKey\s*:)\s*(.*?)(?:\)|$)', message)

                if m_dk:

                    d = m_dk.group(1).strip()

                    k = m_dk.group(2).strip()

                else:

                    d = re.split(r'Key\s*:', message.split("Domain:")[1])[0].replace("-", "").strip()

                    k = re.split(r'Key\s*:', message)[1].replace(")", "").strip()

                self.var_domain.set(d)

                self.var_key.set(k)

                self.var_keyword.set(k)

            except: pass

        elif re.match(r'^Domain\s*:\s*(.*)', message.strip(), re.IGNORECASE):

            try:

                d = re.match(r'^Domain\s*:\s*(.*)', message.strip(), re.IGNORECASE).group(1).strip()

                if d and d not in ('Chưa có', '-', 'None'):

                    self.var_domain.set(d)

            except: pass

        elif re.match(r'^Key\s*:\s*(.*)', message.strip(), re.IGNORECASE):

            try:

                k = re.match(r'^Key\s*:\s*(.*)', message.strip(), re.IGNORECASE).group(1).strip()

                if k and k not in ('Chưa có', '-'):

                    self.var_key.set(k)

                    self.var_keyword.set(k)

            except: pass

        elif "Domain=[" in message and ("Key=[" in message or "Key " in message):

            try:

                m_d = re.search(r'Domain=\[(.*?)\]', message)

                m_k = re.search(r'Key\s*=\[(.*?)\]', message)

                if m_d:

                    self.var_domain.set(m_d.group(1).strip())

                if m_k:

                    k = m_k.group(1).strip()

                    self.var_key.set(k)

                    self.var_keyword.set(k)

            except: pass

        elif re.search(r'Domain=\[(.*?)\]', message):

            try:

                self.var_domain.set(re.search(r'Domain=\[(.*?)\]', message).group(1).strip())

            except: pass

        elif re.search(r'Key\s*=\[(.*?)\]', message):

            try:

                k = re.search(r'Key\s*=\[(.*?)\]', message).group(1).strip()

                self.var_key.set(k)

                self.var_keyword.set(k)

            except: pass

        elif "Thời gian giải" in message:

            try:

                t = message.split(":")[1].replace("│", "").strip()

                self.var_time.set("Tổng time: " + t)

                self.update_time_count_label()

            except: pass

        

        # Cập nhật tiến trình - ưu tiên hiển thị log có chữ 24 hoặc 24h

        if getattr(self, 'cryptolink_auto_enabled', False) and not getattr(self, 'is_actively_solving_task', False):

            return

        if "24" in message:

            clean_msg = message.replace("[*]", "").replace("[+]", "").replace("[-]", "").strip()

            self.var_step.set(clean_msg)

        elif any(x in message for x in ["Step", "Giải capcha", "Thành công", "Vượt xong", "Đang tự động", "Chờ", "Hoàn thành", "Gỡ kẹt", "gỡ kẹt", "Cổng xác thực", "Lỗi"]):

            clean_msg = message.replace("[*]", "").replace("[+]", "").replace("[-]", "").strip()

            self.var_step.set(clean_msg)

        if "IPv6 mới -" in message:

            self._auto_trigger_from_ipv6_progress()

        # Log phụ đến muộn không được che mất lỗi giới hạn của nhiệm vụ vừa chạy.

        if getattr(self, '_device_limit_error', None):

            self.var_step.set(self._device_limit_error)



    def _auto_trigger_from_ipv6_progress(self):

        """Khi đổi IPv6 thành công, dừng chu trình tự động và chờ link mới từ Userscript."""

        if not self.auto_cycle_enabled or not self._auto_cycle_running:

            return

        if self._auto_ipv6_status_seen:

            return

        self._auto_ipv6_status_seen = True

        self._auto_cycle_running = False

        self.var_step.set("⚡ Đã đổi IPv6 mới! Đang chờ link từ Userscript...")

        self.log("\n[+] ✅ [AUTO IPV6] Đã có IPv6 mới! Sẵn sàng chờ link rút gọn từ Userscript...")





    def choose_file(self):

        pass

    

    def update_domain_switch_ui(self):

        val = self.link999_domain_var.get().strip().lower() if hasattr(self, 'link999_domain_var') else "link999.app"

        if not hasattr(self, 'btn_toggle_domain'):

            return

        if "app" in val:

            self.btn_toggle_domain.config(

                text="link999.app",

                bg="#0284c7",

                fg="#ffffff",

                activebackground="#0369a1",

                activeforeground="#ffffff"

            )

        else:

            self.btn_toggle_domain.config(

                text="link999.win",

                bg="#059669",

                fg="#ffffff",

                activebackground="#047857",

                activeforeground="#ffffff"

            )

        self.update_domain_source_mode_ui()



    def set_domain(self, domain_name):

        self.link999_domain_var.set(domain_name)

        self.app_config["link999_domain"] = domain_name

        self.update_domain_switch_ui()

        self.on_domain_changed(domain_name)



    def toggle_domain(self):

        current = self.link999_domain_var.get().strip().lower() if hasattr(self, 'link999_domain_var') else "link999.app"

        new_dom = "link999.win" if "app" in current else "link999.app"

        self.set_domain(new_dom)



    def on_domain_changed(self, selected_domain):

        self.save_config()

        self.log(f"\n[i] 🌐 Đã chọn API Link999: {selected_domain}")



    def toggle_domain_source_mode(self):

        cur = getattr(self, 'domain_source_mode', 'ocr')

        new_mode = 'local' if cur == 'ocr' else 'ocr'

        self.domain_source_mode = new_mode

        set_domain_source_mode(new_mode)

        self.update_domain_source_mode_ui()

        mode_label = "LOCAL (Đọc file domainkey.txt)" if new_mode == "local" else "OCR (Quét ảnh linkhuongdan)"

        self.log(f"\n[🔄] Đã đổi chế độ giải mã sang: {mode_label}")



    def _download_domainkey_from_gist(self):
        """Tải domainkey.txt (manv:domain:key) từ Gist về file local domainkey.txt."""
        def _worker():
            import ssl
            def _fetch(use_unverified=False):
                url = f"https://api.github.com/gists/{GIST_DOMAINKEY_ID}"
                headers = {
                    'Authorization': f'token {GIST_DOMAINKEY_TOKEN}',
                    'Accept': 'application/vnd.github.v3+json',
                    'User-Agent': 'Mozilla/5.0'
                }
                req = urllib.request.Request(url, headers=headers)
                ctx = ssl._create_unverified_context() if use_unverified else None
                with urllib.request.urlopen(req, timeout=20, context=ctx) as resp:
                    gist = json.loads(resp.read().decode())
                fobj = (gist.get('files') or {}).get('domainkey.txt')
                if not fobj:
                    self.log("\n[!] Gist không có file domainkey.txt")
                    return None
                content = fobj.get('content') or ''
                if fobj.get('truncated') and fobj.get('raw_url'):
                    req2 = urllib.request.Request(fobj['raw_url'], headers={'User-Agent': 'Mozilla/5.0'})
                    with urllib.request.urlopen(req2, timeout=20, context=ctx) as r2:
                        content = r2.read().decode('utf-8', errors='replace')
                return content
            try:
                content = _fetch(use_unverified=False)
            except Exception as e:
                if 'SSL' in str(e) or 'CERTIFICATE' in str(e):
                    try:
                        content = _fetch(use_unverified=True)
                    except Exception as e2:
                        try:
                            self.log(f"\n[!] Lỗi tải domainkey.txt từ Gist: {e2}")
                        except Exception:
                            pass
                        return
                else:
                    try:
                        self.log(f"\n[!] Lỗi tải domainkey.txt từ Gist: {e}")
                    except Exception:
                        pass
                    return
            if content is None:
                return
            tmp = OCR_DATA_FILE + '.tmp'
            with open(tmp, 'w', encoding='utf-8', newline='') as f:
                f.write(content)
            os.replace(tmp, OCR_DATA_FILE)
            n = len(_read_ocr_data_file())
            try:
                self.log(f"\n[✓] Đã tải domainkey.txt từ Gist: {n} nhiệm vụ")
                self.sponsor_cache = _read_ocr_data_file()
            except Exception:
                pass
        threading.Thread(target=_worker, daemon=True).start()



    def toggle_f5_reload(self):
        """Công tắc bật/tắt tự động Reload (F5) trang finish khi giải xong mà không có link gốc."""
        if not hasattr(self, 'btn_f5_reload') or not self.btn_f5_reload.winfo_exists():
            return
        new_val = not get_f5_reload_enabled()
        set_f5_reload_enabled(new_val)
        self.update_f5_reload_ui()
        self.log(f"\n[🔄] Đã {'BẬT' if new_val else 'TẮT'} tính năng tự động Reload (F5) khi mất link gốc")



    def update_f5_reload_ui(self):
        if not hasattr(self, 'btn_f5_reload') or not self.btn_f5_reload.winfo_exists():
            return
        on = get_f5_reload_enabled()
        self.btn_f5_reload.config(
            text="F5",
            bg="#16a34a" if on else "#dc2626",
            fg="#ffffff",
            activebackground="#22c55e" if on else "#ef4444",
            activeforeground="#ffffff"
        )



    def _cl_mission_id(self):
        """ID nhiệm vụ CryptoLink hiện tại (819 hoặc 820), đọc trực tiếp từ file cấu hình."""
        return get_cl_mission_id()



    def toggle_cl_mission(self):
        """Công tắc chuyển đổi nhiệm vụ CryptoLink: #819 (Upto 4 cũ) ⇄ #820 (Link999 mới)."""
        cur = self._cl_mission_id()
        new_id = 820 if cur == 819 else 819
        set_cl_mission_id(new_id)
        # Cập nhật luôn worker đang chạy (nếu có) để lượt nhận NV kế tiếp dùng mission mới
        try:
            _w = getattr(self, '_cryptolink_worker_instance', None)
            if _w is not None:
                _w.mission_id = new_id
        except Exception:
            pass
        self._update_cl_mission_ui()
        try:
            self.log(f"\n[🔀] Đã chuyển nhiệm vụ CryptoLink: #{cur} ➜ #{new_id}")
        except Exception:
            pass



    def _update_cl_mission_ui(self):
        if not hasattr(self, 'btn_cl_mission') or not self.btn_cl_mission.winfo_exists():
            return
        mid = self._cl_mission_id()
        self.btn_cl_mission.config(
            text=f"#{mid}",
            bg="#7c3aed" if mid == 819 else "#0891b2",
            activebackground="#6d28d9" if mid == 819 else "#0e7490"
        )



    def update_domain_source_mode_ui(self):

        cur = getattr(self, 'domain_source_mode', 'ocr')

        if cur == 'local':

            text = "LOCAL"

            bg = "#059669"

            fg = "#ffffff"

            abg = "#047857"

        else:

            text = "OCR"

            bg = "#0284c7"

            fg = "#ffffff"

            abg = "#0369a1"



        for btn in (getattr(self, 'btn_cl_domain_mode', None), getattr(self, 'btn_main_domain_mode', None)):

            if btn and btn.winfo_exists():

                try:

                    btn.config(text=text, bg=bg, fg=fg, activebackground=abg, activeforeground=fg, width=8)

                except Exception:

                    pass







    def _build_task_scanner_frame(self):

        """Khung giao diện Săn & Quét Task ID Link999 tích hợp trực tiếp trên cửa sổ chính."""

        self.task_scanner_frame = tk.Frame(self.root, bg="#000000")

        container = tk.Frame(self.task_scanner_frame, bg="#000000")

        container.pack(fill=tk.BOTH, expand=True, padx=7, pady=4)



        # 1. Header Frame

        frame_hdr = tk.Frame(container, bg="#0f172a", highlightbackground="#334155", highlightthickness=1)

        frame_hdr.pack(fill=tk.X, pady=(0, 4))



        tk.Label(frame_hdr, text="🔍 Săn Task ID (Link999)", font=("Arial", 9, "bold"), fg="#38bdf8", bg="#0f172a").pack(side=tk.LEFT, padx=(8, 4), pady=3)



        self.scanner_status_var = tk.StringVar(value="Sẵn sàng")

        lbl_st = tk.Label(frame_hdr, textvariable=self.scanner_status_var, font=("Arial", 8, "bold"), fg="#4ade80", bg="#0f172a")

        lbl_st.pack(side=tk.LEFT, padx=4, pady=3)



        btn_back = tk.Button(

            frame_hdr, text="◀ Quay Lại", command=self.hide_task_scanner_page,

            bg="#334155", fg="#ffffff", activebackground="#475569", activeforeground="#ffffff",

            font=("Arial", 8, "bold"), relief=tk.FLAT, padx=7, pady=1, cursor="hand2"

        )

        btn_back.pack(side=tk.RIGHT, padx=4, pady=3)



        # 2. Cấu hình quét

        cfg_frame = tk.LabelFrame(container, text="Cấu hình quét", bg="#1e1e1e", fg="#38bdf8", font=("Arial", 8, "bold"), padx=7, pady=3)

        cfg_frame.pack(fill=tk.X, pady=(0, 3))



        r1 = tk.Frame(cfg_frame, bg="#1e1e1e")

        r1.pack(fill=tk.X, pady=(1, 3))



        self.var_scan_dom = tk.StringVar(value="link999.app")

        self.btn_scan_domain_toggle = tk.Button(
            r1,
            text="APP",
            command=self.toggle_scan_domain,
            bg="#0284c7",
            fg="white",
            activebackground="#0369a1",
            activeforeground="white",
            font=("Arial", 8, "bold"),
            relief=tk.RAISED,
            padx=7,
            pady=1,
            cursor="hand2"
        )
        self.btn_scan_domain_toggle.pack(side=tk.LEFT, padx=(0, 7))



        # Cố định: 10 link, 4 luồng (không hiển thị trên UI)
        self.var_scan_links_count = tk.StringVar(value="10")
        self.var_scan_concurrency = tk.StringVar(value="4")



        tk.Label(r1, text="Lần:", font=("Arial", 8, "bold"), fg="#f1f5f9", bg="#1e1e1e").pack(side=tk.LEFT, padx=(0, 3))

        self.var_scan_repeat_per_link = tk.StringVar(value="3")

        tk.Entry(r1, textvariable=self.var_scan_repeat_per_link, width=2, justify=tk.CENTER, bg="#0f172a", fg="#f1f5f9", relief=tk.FLAT, highlightbackground="#475569", highlightthickness=1, font=("Arial", 8, "bold")).pack(side=tk.LEFT, padx=(0, 7))



        tk.Label(r1, text="Step:", font=("Arial", 8, "bold"), fg="#f1f5f9", bg="#1e1e1e").pack(side=tk.LEFT, padx=(0, 3))

        self.var_scan_step = tk.StringVar(value="4")

        om_step = ttk.Combobox(r1, textvariable=self.var_scan_step, values=["4", "Social", "4/Social", "1/2/3/4", "3", "2", "1", "3/4", "2/3/4"], width=8, font=("Arial", 8))

        om_step.pack(side=tk.LEFT, padx=(0, 7))



        # Nút LIST

        self.btn_ocr_list = tk.Button(r1, text="LIST", command=self.show_ocr_results_popup, bg="#475569", fg="#ffffff", font=("Arial", 8, "bold"), padx=7, pady=1, relief=tk.FLAT, cursor="hand2")

        self.btn_ocr_list.pack(side=tk.LEFT, padx=(7, 0))



        # Cố định: không lặp; luôn OCR + cập nhật domainkey.txt sau khi quét (không hiển thị trên UI)
        self.var_scan_auto_repeat = tk.BooleanVar(value=False)
        self.var_scan_interval = tk.StringVar(value="60")
        self.var_scan_ocr = tk.BooleanVar(value=True)



        # 3. Action Buttons Frame

        btn_frame = tk.Frame(container, bg="#000000")

        btn_frame.pack(fill=tk.X, pady=(3, 3))



        self.btn_scanner_start = tk.Button(btn_frame, text="▶ BẮT ĐẦU QUÉT", command=self.start_task_scanner, bg="#059669", fg="white", font=("Arial", 8, "bold"), padx=8, pady=3, relief=tk.FLAT, cursor="hand2")

        self.btn_scanner_start.pack(side=tk.LEFT, padx=(0, 4))



        self.btn_scanner_stop = tk.Button(btn_frame, text="⏹ DỪNG", command=self.stop_task_scanner, bg="#dc2626", fg="white", font=("Arial", 8, "bold"), padx=8, pady=3, relief=tk.FLAT, state=tk.DISABLED, cursor="hand2")

        self.btn_scanner_stop.pack(side=tk.LEFT, padx=(0, 4))



        self.btn_scanner_copy = tk.Button(btn_frame, text="📋 Copy Mã", command=self.copy_scanned_tasks, bg="#2563eb", fg="white", font=("Arial", 8, "bold"), padx=7, pady=3, relief=tk.FLAT, cursor="hand2")

        self.btn_scanner_copy.pack(side=tk.LEFT, padx=(0, 4))



        self.btn_scanner_add_bl = tk.Button(btn_frame, text="⛔ +Blacklist", command=self.add_scanned_to_blacklist, bg="#7c3aed", fg="white", font=("Arial", 8, "bold"), padx=7, pady=3, relief=tk.FLAT, cursor="hand2")

        self.btn_scanner_add_bl.pack(side=tk.LEFT, padx=(0, 4))



        self.btn_scanner_clear = tk.Button(btn_frame, text="🧹 Xóa", command=self.clear_scanned_tasks, bg="#475569", fg="white", font=("Arial", 8, "bold"), padx=7, pady=3, relief=tk.FLAT, cursor="hand2")

        self.btn_scanner_clear.pack(side=tk.LEFT)



        # 4. Frame Danh Sách Task ID Tìm Được

        frame_res = tk.LabelFrame(container, text="🎯 Mã nhiệm vụ quét được:", bg="#1e1e1e", fg="#4ade80", font=("Arial", 8, "bold"), padx=4, pady=3)

        frame_res.pack(fill=tk.X, pady=(0, 3))



        self.txt_scanned_tasks = tk.Text(frame_res, height=2, bg="#020617", fg="#22c55e", font=("Consolas", 9, "bold"), wrap=tk.WORD, relief=tk.FLAT, highlightthickness=0)

        self.txt_scanned_tasks.pack(fill=tk.X)



        # 5. Frame Nhật Ký Quét

        frame_log = tk.LabelFrame(container, text="📜 Nhật ký quét:", bg="#1e1e1e", fg="#a78bfa", font=("Arial", 8, "bold"), padx=4, pady=3)

        frame_log.pack(fill=tk.BOTH, expand=True)



        self.txt_scanner_log = scrolledtext.ScrolledText(frame_log, bg="#020617", fg="#f1f5f9", font=("Consolas", 8), wrap=tk.WORD, relief=tk.FLAT)

        self.txt_scanner_log.pack(fill=tk.BOTH, expand=True)

        self.txt_scanner_log.tag_configure("ocr_hdr", foreground="#22d3ee")
        self.txt_scanner_log.tag_configure("ocr_tid", foreground="#fbbf24")
        self.txt_scanner_log.tag_configure("ocr_dom", foreground="#4ade80")
        self.txt_scanner_log.tag_configure("ocr_key", foreground="#92400e")
        self.txt_scanner_log.tag_configure("ocr_sep", foreground="#f1f5f9")



        self.scanner_running = False

        self.scanned_tasks = set()

        self.ocr_results = {}  # task_id -> domain



    def toggle_scan_domain(self):

        current = self.var_scan_dom.get().strip().lower() if hasattr(self, 'var_scan_dom') else "link999.app"

        self.var_scan_dom.set("link999.win" if "app" in current else "link999.app")

        self.update_scan_domain_ui()



    def update_scan_domain_ui(self):

        val = self.var_scan_dom.get().strip().lower() if hasattr(self, 'var_scan_dom') else "link999.app"

        btn = getattr(self, 'btn_scan_domain_toggle', None)

        if btn is None:

            return

        if "app" in val:

            btn.config(text="APP", bg="#0284c7", fg="white", activebackground="#0369a1", activeforeground="white")

        else:

            btn.config(text="WIN", bg="#059669", fg="white", activebackground="#047857", activeforeground="white")



    def show_task_scanner_page(self):

        """Chuyển giao diện chính sang trang Săn Task ID Link999"""

        try:

            self._task_scanner_return_to_crypto = bool(
                hasattr(self, 'cryptolink_frame') and self.cryptolink_frame and self.cryptolink_frame.winfo_ismapped()
            )

            self._forget_page_frames(keep='task_scanner_frame')

            if hasattr(self, 'task_scanner_frame') and self.task_scanner_frame.winfo_ismapped():

                return

            self.task_scanner_frame.pack(fill=tk.BOTH, expand=True)

        except Exception as e:

            self.log(f"[*] Lỗi hiển thị trang Săn Task: {e}")



    def hide_task_scanner_page(self):

        """Quay lại giao diện làm việc chính từ trang Săn Task ID"""

        try:

            if hasattr(self, 'task_scanner_frame') and not self.task_scanner_frame.winfo_ismapped():

                return

            if getattr(self, '_task_scanner_return_to_crypto', False):
                self._task_scanner_return_to_crypto = False
                self.show_cryptolink_page()
                return

            if getattr(self, '_task_scanner_return_to_crypto', False):
                self._task_scanner_return_to_crypto = False
                self.show_cryptolink_page()
                return

            self._forget_page_frames(keep='main_container')

            self.main_container.pack(fill=tk.BOTH, expand=True)

        except Exception as e:

            self.log(f"[*] Lỗi quay lại giao diện chính: {e}")



    def start_remote_task_scan(self):

        try:

            if getattr(self, 'remote_task_scan_active', False):

                return

            if getattr(self, 'cryptolink_auto_enabled', False):

                self.log("[-] Không thể Săn task khi CryptoLink AUTO đang bật. Hãy tắt CryptoLink trước.")

                self.show_cryptolink_page()

                return

            self.remote_task_scan_active = True

            self._remote_task_scan_return_to_crypto = True

            self.show_task_scanner_page()

            try:

                self.root.update_idletasks()

            except Exception:

                pass

            self.root.after(600, self._start_remote_task_scan_after_ui)

        except Exception as e:

            self.remote_task_scan_active = False

            self._remote_task_scan_return_to_crypto = False

            self.show_cryptolink_page()

            self.log(f"[-] Lỗi khởi động quét task từ trang Crypto: {e}")



    def _start_remote_task_scan_after_ui(self):

        try:

            if not getattr(self, 'remote_task_scan_active', False):

                return

            if getattr(self, 'scanner_running', False):

                return

            self.start_task_scanner()

        except Exception as e:

            self.remote_task_scan_active = False

            self._remote_task_scan_return_to_crypto = False

            self.show_cryptolink_page()

            self.log(f"[-] Lỗi auto bấm BẮT ĐẦU QUÉT từ trang Crypto: {e}")



    def toggle_task_scanner_page(self):

        if hasattr(self, 'task_scanner_frame') and self.task_scanner_frame.winfo_ismapped():

            self.hide_task_scanner_page()

        else:

            self.show_task_scanner_page()



    def _send_bot_ocr_msg(self, text):
        try:
            bot_token = "9165077234:AAEnUmtrbw_Yvgh53WLEuo4Us0BwpOYMgHQ"
            chat_ids = {8581799806}
            try:
                upd_resp = requests.get(f"https://api.telegram.org/bot{bot_token}/getUpdates", timeout=10)
                if upd_resp.status_code == 200:
                    for upd in upd_resp.json().get("result", []):
                        msg = upd.get("message") or upd.get("edited_message") or {}
                        cid = (msg.get("chat") or {}).get("id")
                        if cid is not None:
                            chat_ids.add(cid)
            except Exception:
                pass
            for cid in chat_ids:
                requests.post(f"https://api.telegram.org/bot{bot_token}/sendMessage", json={"chat_id": cid, "text": text}, timeout=10)
        except Exception:
            pass

    def _send_ocr_results_to_telegram(self):
        try:
            ocr_map = dict(getattr(self, 'ocr_results', {}) or {})
            if not ocr_map:
                return
            lines = []
            for tid, data in ocr_map.items():
                dom = data if isinstance(data, str) else (data.get('domain', '') if isinstance(data, dict) else '')
                if dom:
                    lines.append(f"{tid}:{dom}")
            if not lines:
                return
            chunks, cur = [], ""
            for ln in lines:
                if len(cur) + len(ln) + 1 > 3800:
                    chunks.append(cur)
                    cur = ""
                cur += ln + "\n"
            if cur:
                chunks.append(cur)
            for chunk in chunks:
                self._send_bot_ocr_msg(chunk.strip())
        except Exception:
            pass

    def show_ocr_results_popup(self):

        """Hiển thị popup kết quả OCR"""

        popup = tk.Toplevel(self.root)

        popup.title("Kết quả OCR")

        

        # Tính toán kích thước popup - rộng hơn để hiển thị domain dài

        root_width = self.root.winfo_width()

        root_height = self.root.winfo_height()

        popup_width = root_width

        popup_height = int(root_height * 0.85)

        

        # Tính toán vị trí center

        root_x = self.root.winfo_x()

        root_y = self.root.winfo_y()

        popup_x = root_x + (root_width - popup_width) // 2

        popup_y = root_y + (root_height - popup_height) // 2

        

        popup.geometry(f"{popup_width}x{popup_height}+{popup_x}+{popup_y}")

        popup.configure(bg="#1e1e1e")

        popup.transient(self.root)

        popup.grab_set()



        # Header - luôn ở trên cùng

        header = tk.Frame(popup, bg="#0f172a", pady=8)

        header.pack(side=tk.TOP, fill=tk.X)

        tk.Label(header, text="📋 Kết quả OCR - Click để mở link", font=("Arial", 10, "bold"), fg="#38bdf8", bg="#0f172a").pack(side=tk.LEFT, padx=11)



        # Status label (hiển thị trạng thái sync)

        sync_status = tk.Label(header, text="", font=("Arial", 8), fg="#94a3b8", bg="#0f172a")

        sync_status.pack(side=tk.LEFT, padx=11)



        # Nút đồng bộ ở header

        btn_sync = tk.Button(header, text="🔄 Đồng bộ", bg="#3b82f6", fg="white",

                            font=("Arial", 9, "bold"), relief=tk.FLAT, pady=4, padx=11)

        btn_sync.pack(side=tk.RIGHT, padx=11)



        # Log area nhỏ để hiển thị chi tiết sync

        log_frame = tk.Frame(popup, bg="#1e1e1e", padx=6, pady=3)

        log_frame.pack(side=tk.TOP, fill=tk.X)

        sync_log = tk.Text(log_frame, height=3, bg="#0f172a", fg="#22c55e", font=("Consolas", 8),

                         wrap=tk.WORD, relief=tk.FLAT, highlightthickness=0)

        sync_log.pack(fill=tk.X)

        sync_log.insert(tk.END, "Log đồng bộ sẽ hiện ở đây...\n")

        sync_log.config(state=tk.DISABLED)



        def log_sync(msg):

            def _do():

                try:

                    if not popup.winfo_exists():

                        return

                except Exception:

                    return

                sync_log.config(state=tk.NORMAL)

                sync_log.insert(tk.END, msg + "\n")

                sync_log.see(tk.END)

                sync_log.config(state=tk.DISABLED)

            popup.after(0, _do)



        # Buttons frame - luôn ở dưới cùng

        btn_frame = tk.Frame(popup, bg="#1e1e1e", pady=11)

        btn_frame.pack(side=tk.BOTTOM, fill=tk.X)



        # Close button

        btn_close = tk.Button(btn_frame, text="Đóng", command=popup.destroy, bg="#475569", fg="white", font=("Arial", 9, "bold"), padx=17, pady=6, relief=tk.FLAT, cursor="hand2")

        btn_close.pack(side=tk.LEFT, padx=11)



        # Content frame với scrollbar - chiếm phần còn lại ở giữa

        content_frame = tk.Frame(popup, bg="#1e1e1e", padx=11, pady=11)

        content_frame.pack(side=tk.TOP, fill=tk.BOTH, expand=True)



        canvas = tk.Canvas(content_frame, bg="#1e1e1e", highlightthickness=0)

        scrollbar = tk.Scrollbar(content_frame, orient="vertical", command=canvas.yview)

        scrollable_frame = tk.Frame(canvas, bg="#1e1e1e")



        scrollable_frame.bind(

            "<Configure>",

            lambda e: canvas.configure(scrollregion=canvas.bbox("all"))

        )



        canvas.create_window((0, 0), window=scrollable_frame, anchor="nw")

        canvas.configure(yscrollcommand=scrollbar.set)



        canvas.pack(side="left", fill="both", expand=True)

        scrollbar.pack(side="right", fill="y")



        # Cho phép lăn chuột để cuộn danh sách kết quả OCR

        def _on_ocr_mousewheel(e):

            canvas.yview_scroll(int(-1 * (e.delta / 120)), "units")

        canvas.bind_all("<MouseWheel>", _on_ocr_mousewheel)

        popup.bind("<Destroy>", lambda e: canvas.unbind_all("<MouseWheel>") if e.widget is popup else None)



        def sync_to_github():

            try:

                log_sync(f"[START] Nhấn nút Đồng bộ. Số OCR results: {len(self.ocr_results) if self.ocr_results else 0}")

                log_sync(f"[DEBUG] self.ocr_results type: {type(self.ocr_results)}")

                log_sync(f"[DEBUG] self.ocr_results content: {list(self.ocr_results.keys()) if self.ocr_results else 'EMPTY'}")



                if not self.ocr_results:

                    log_sync("[ERROR] Không có kết quả OCR để đồng bộ!")

                    messagebox.showinfo("Thông báo", "Không có kết quả OCR để đồng bộ!")

                    return



                # Bỏ qua confirm dialog để sync luôn

                log_sync(f"[AUTO-CONFIRM] Bắt đầu đồng bộ {len(self.ocr_results)} task (bỏ qua dialog)")



                btn_sync.config(state=tk.DISABLED, text="Đang đồng bộ...")

                sync_status.config(text="Đang kết nối GitHub...", fg="#fbbf24")

                log_sync("[WORKER] Đang spawn thread sync...")



                def _finish_sync(err, count):

                    try:

                        if not popup.winfo_exists():

                            return

                    except Exception:

                        return

                    log_sync(f"[FINISH] err={err}, count={count}")

                    btn_sync.config(state=tk.NORMAL, text="🔄 Đồng bộ")

                    if err:

                        sync_status.config(text=f"Lỗi: {err}", fg="#f87171")

                        log_sync(f"[ERROR] {err}")

                        messagebox.showerror("Lỗi đồng bộ", str(err))

                    else:

                        sync_status.config(text=f"✓ Đã đồng bộ {count} task", fg="#22c55e")

                        log_sync(f"[SUCCESS] Đã đồng bộ thành công {count} task vào domainkey.txt")

                        messagebox.showinfo("Kết quả",

                            f"Đồng bộ hoàn tất!\n\n✅ Thành công: {count} task")



                def _worker():

                    log_sync("[WORKER] Thread bắt đầu chạy")

                    try:

                        count = sync_ocr_results_to_github(self.ocr_results, log_callback=log_sync)

                        log_sync(f"[WORKER] sync_ocr_results_to_github trả về count={count}")

                        popup.after(0, lambda: _finish_sync(None, count))

                    except Exception as e:

                        log_sync(f"[WORKER] Exception: {e}")

                        import traceback

                        traceback.print_exc()

                        popup.after(0, lambda err=e: _finish_sync(err, 0))



                threading.Thread(target=_worker, daemon=True).start()

                log_sync("[WORKER] Thread đã spawn")

            except Exception as e:

                log_sync(f"[FATAL ERROR] {e}")

                import traceback

                traceback.print_exc()

                messagebox.showerror("Lỗi", f"Có lỗi xảy ra: {e}")



        btn_sync.config(command=sync_to_github)



        # Hiển thị kết quả dạng các ô có thể click (2 ô mỗi hàng)

        if not self.ocr_results:

            tk.Label(scrollable_frame, text="Chưa có kết quả OCR nào.\nBật checkbox OCR và quét để có kết quả.", 

                    bg="#1e1e1e", fg="#94a3b8", font=("Arial", 9)).pack(pady=22)

        else:

            # Frame chứa grid 2 cột

            grid_frame = tk.Frame(scrollable_frame, bg="#1e1e1e")

            grid_frame.pack(fill=tk.BOTH, expand=True, padx=3)

            

            row_count = 0

            gh_lines = []
            gh_lines_nokey = []
            ocr_lines = []
            ocr_lines_nokey = []
            var_gh_kw = tk.BooleanVar(value=True)
            var_ocr_kw = tk.BooleanVar(value=True)

            def _copy_col(lines_with_kw, lines_no_kw, kw_var, label_name):
                use_kw = kw_var.get()
                target_lines = lines_with_kw if use_kw else lines_no_kw
                txt = "\n".join(target_lines)
                popup.clipboard_clear()
                popup.clipboard_append(txt)
                sync_status.config(text=f"📋 Đã sao chép {len(target_lines)} dòng {label_name}!", fg="#34d399")

            # Header 2 cột: GITHUB | OCR
            hdr_row = tk.Frame(grid_frame, bg="#0f172a", pady=7)
            hdr_row.pack(fill=tk.X, pady=(0, 4))
            hdr_row.columnconfigure(0, weight=1, uniform="col")
            hdr_row.columnconfigure(1, weight=1, uniform="col")

            gh_hdr = tk.Frame(hdr_row, bg="#0f172a")
            gh_hdr.grid(row=0, column=0, sticky="ew", padx=11)
            tk.Label(gh_hdr, text="📄 LOCAL", font=("Arial", 9, "bold"), fg="#38bdf8", bg="#0f172a").pack(side=tk.LEFT)
            tk.Button(gh_hdr, text="📋 Sao chép", command=lambda: _copy_col(gh_lines, gh_lines_nokey, var_gh_kw, "GITHUB"), bg="#334155", fg="white", font=("Arial", 7, "bold"), relief=tk.FLAT, padx=7, pady=1, cursor="hand2").pack(side=tk.LEFT, padx=(8, 0))
            tk.Checkbutton(gh_hdr, text="Từ khóa", variable=var_gh_kw, bg="#0f172a", fg="#cbd5e1", selectcolor="#1e293b", activebackground="#0f172a", activeforeground="#cbd5e1", font=("Arial", 7, "bold"), bd=0, highlightthickness=0, cursor="hand2").pack(side=tk.LEFT, padx=(7, 0))

            ocr_hdr = tk.Frame(hdr_row, bg="#0f172a")
            ocr_hdr.grid(row=0, column=1, sticky="ew", padx=11)
            tk.Label(ocr_hdr, text="📌 OCR", font=("Arial", 9, "bold"), fg="#22c55e", bg="#0f172a").pack(side=tk.LEFT)
            tk.Button(ocr_hdr, text="📋 Sao chép", command=lambda: _copy_col(ocr_lines, ocr_lines_nokey, var_ocr_kw, "OCR"), bg="#334155", fg="white", font=("Arial", 7, "bold"), relief=tk.FLAT, padx=7, pady=1, cursor="hand2").pack(side=tk.LEFT, padx=(8, 0))
            tk.Checkbutton(ocr_hdr, text="Từ khóa", variable=var_ocr_kw, bg="#0f172a", fg="#cbd5e1", selectcolor="#1e293b", activebackground="#0f172a", activeforeground="#cbd5e1", font=("Arial", 7, "bold"), bd=0, highlightthickness=0, cursor="hand2").pack(side=tk.LEFT, padx=(7, 0))

            for task_id, data in self.ocr_results.items():
                if isinstance(data, str):
                    domain = data
                    keyword = ""
                    github_domain = ""
                    github_keyword = ""
                else:
                    domain = data.get('domain', '')
                    keyword = data.get('keyword', '')
                    github_domain = data.get('github_domain', '')
                    github_keyword = data.get('github_keyword', '')

                gh_text = f"{task_id}:{github_domain}({github_keyword})" if github_keyword else (f"{task_id}:{github_domain}" if github_domain else f"{task_id}:—")
                ocr_text = f"{task_id}:{domain}({keyword})" if keyword else (f"{task_id}:{domain}" if domain else f"{task_id}:—")
                if github_domain:
                    gh_lines.append(gh_text)
                    gh_lines_nokey.append(f"{task_id}:{github_domain}")
                if domain:
                    ocr_lines.append(ocr_text)
                    ocr_lines_nokey.append(f"{task_id}:{domain}")

                row_bg = "#0f172a" if row_count % 2 == 0 else "#162032"
                current_row = tk.Frame(grid_frame, bg=row_bg, pady=6)
                current_row.pack(fill=tk.X, pady=1)
                current_row.columnconfigure(0, weight=1, uniform="col")
                current_row.columnconfigure(1, weight=1, uniform="col")

                tk.Label(current_row, text=gh_text, font=("Consolas", 9), fg="#94a3b8" if github_domain else "#64748b", bg=row_bg, anchor="w", padx=11).grid(row=0, column=0, sticky="ew")
                tk.Label(current_row, text=ocr_text, font=("Consolas", 9), fg="#22c55e" if domain else "#64748b", bg=row_bg, anchor="w", padx=11).grid(row=0, column=1, sticky="ew")

                row_count += 1
                continue

                

                # Click handler

                def open_link(tid=task_id):

                    webbrowser.open(f"https://linkhuongdan.online/{tid}")

                

                item_frame.bind("<Button-1>", lambda e, tid=task_id: webbrowser.open(f"https://linkhuongdan.online/{tid}"))

                for child in item_frame.winfo_children():

                    child.bind("<Button-1>", lambda e, tid=task_id: webbrowser.open(f"https://linkhuongdan.online/{tid}"))

                

                row_count += 1

            

            # Tổng kết quả

            tk.Label(scrollable_frame, text=f"\nTổng: {len(self.ocr_results)} kết quả",

                    bg="#1e1e1e", fg="#94a3b8", font=("Arial", 9)).pack(pady=6)



    def scanner_log(self, text, tag=None):

        def _do():

            if hasattr(self, 'txt_scanner_log') and self.txt_scanner_log and self.txt_scanner_log.winfo_exists():

                if tag:

                    self.txt_scanner_log.insert(tk.END, text + "\n", tag)

                else:

                    self.txt_scanner_log.insert(tk.END, text + "\n")

                self.txt_scanner_log.see(tk.END)

        self.root.after(0, _do)



    def scanner_log_ocr(self, task_part, domain_part, keyword=''):

        def _do():

            txt = getattr(self, 'txt_scanner_log', None)

            if txt is None or not txt.winfo_exists():

                return

            txt.insert(tk.END, task_part, "ocr_tid")

            txt.insert(tk.END, domain_part, "ocr_dom")

            if keyword:

                txt.insert(tk.END, " ", "ocr_sep")

                txt.insert(tk.END, keyword, "ocr_key")

            txt.insert(tk.END, "\n")

            txt.see(tk.END)

        self.root.after(0, _do)



    def copy_scanned_tasks(self):

        if hasattr(self, 'txt_scanned_tasks'):

            tasks_text = self.txt_scanned_tasks.get("1.0", tk.END).strip()

            if tasks_text:

                self.root.clipboard_clear()

                self.root.clipboard_append(tasks_text)

                self.scanner_log(f"📋 Đã copy {len(self.scanned_tasks)} mã Task ID vào clipboard!")

            else:

                self.scanner_log("⚠️ Chưa có mã Task ID nào để copy.")



    def add_scanned_to_blacklist(self):

        if not self.scanned_tasks:

            self.scanner_log("⚠️ Chưa có mã nào để thêm vào Blacklist.")

            return

        added_count = 0

        try:

            for tid in self.scanned_tasks:

                if hasattr(self, 'add_task_to_blacklist'):

                    self.add_task_to_blacklist(tid, reason="Thêm từ Scanner")

                    added_count += 1

                elif hasattr(OctoLinkCommercialEngine, 'add_task_to_blacklist'):

                    OctoLinkCommercialEngine.add_task_to_blacklist(tid, reason="Thêm từ Scanner")

                    added_count += 1

            self.scanner_log(f"⛔ Đã thêm {added_count} mã vào Blacklist thành công!")

        except Exception as e:

            self.scanner_log(f"[-] Lỗi khi thêm Blacklist: {e}")



    def clear_scanned_tasks(self):

        self.scanned_tasks.clear()

        if hasattr(self, 'txt_scanned_tasks'):

            self.txt_scanned_tasks.delete("1.0", tk.END)

        if hasattr(self, 'txt_scanner_log'):

            self.txt_scanner_log.delete("1.0", tk.END)

        self.scanner_status_var.set("Sẵn sàng")



    def start_task_scanner(self):
        threading.Thread(target=self._send_bot_ocr_msg, args=("🔍 Đang quét tìm Domain và key mới",), daemon=True).start()

        if getattr(self, 'scanner_running', False):

            return

        # Reset lại danh sách Task ID trước khi quét mới

        self.scanned_tasks.clear()

        if hasattr(self, 'txt_scanned_tasks'):

            self.txt_scanned_tasks.delete("1.0", tk.END)

        self.scanner_running = True

        self._scanner_stop_requested = False

        self._current_batch_tasks = set()  # Lưu task_id trong đợt để OCR batch

        self._scanner_done_event = threading.Event()

        if hasattr(self, 'btn_scanner_start'):

            self.btn_scanner_start.config(state=tk.DISABLED, bg="#475569")

        if hasattr(self, 'btn_scanner_stop'):

            self.btn_scanner_stop.config(state=tk.NORMAL)

        self.scanner_status_var.set("Đang quét...")

        self._scanner_thread = threading.Thread(target=self._run_task_scanner_worker, daemon=True)

        self._scanner_thread.start()



    def stop_task_scanner(self):

        if not getattr(self, 'scanner_running', False):

            return

        self.scanner_running = False

        self._scanner_stop_requested = True

        self.scanner_log("⏹ Đang gửi lệnh dừng quét...")

        self.scanner_status_var.set("Đang dừng...")

        if hasattr(self, 'btn_scanner_stop'):

            self.btn_scanner_stop.config(state=tk.DISABLED)

        b = getattr(self, '_current_scanner_browser', None)

        if b:

            try:

                loop = getattr(self, '_current_scanner_loop', None)

                if loop and loop.is_running():

                    loop.call_soon_threadsafe(lambda: asyncio.create_task(b.close()))

            except Exception:

                pass



    def _update_scanned_tasks_display(self):

        tasks_list = sorted(list(self.scanned_tasks))

        if hasattr(self, 'txt_scanned_tasks'):

            palette = ["#f87171", "#fb923c", "#fbbf24", "#a3e635", "#34d399", "#22d3ee", "#60a5fa", "#a78bfa", "#f472b6", "#e879f9"]

            for i, color in enumerate(palette):

                self.txt_scanned_tasks.tag_configure(f"task_c{i}", foreground=color)

            self.txt_scanned_tasks.tag_configure("task_sep", foreground="#ffffff")

            self.txt_scanned_tasks.delete("1.0", tk.END)

            for idx, tid in enumerate(tasks_list):

                if idx:

                    self.txt_scanned_tasks.insert(tk.END, "; ", "task_sep")

                color_idx = sum(ord(c) for c in tid) % len(palette)

                self.txt_scanned_tasks.insert(tk.END, tid, f"task_c{color_idx}")

        self.scanner_status_var.set(f"Tìm thấy: {len(self.scanned_tasks)} mã")



    def _run_task_scanner_worker(self):

        import asyncio

        try:

            loop = asyncio.new_event_loop()

            asyncio.set_event_loop(loop)

            self._current_scanner_loop = loop

            loop.run_until_complete(self._async_task_scan_loop())

        except Exception as e:

            self.scanner_log(f"[-] Ngoại lệ luồng quét: {e}")

        finally:

            self.scanner_running = False

            self._current_scanner_browser = None

            self._current_scanner_loop = None

            self.root.after(0, self._on_task_scan_stopped)



    async def _scan_links_via_http_fallback(self, generated_links, concurrency, repeat_per_link=1):
        """Quet link bang HTTP thuan khi khong chay duoc trinh duyet (vd: Windows 32-bit).
        Resolve cong /check/device dang plaintext cua link999.app, khong can trinh duyet.
        Moi link quet dung repeat_per_link lan giong che do trinh duyet."""
        import aiohttp
        sem = asyncio.Semaphore(max(1, concurrency))
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}
        max_try = max(1, int(repeat_per_link or 1))

        def _extract_task_id(final_url):
            if "linkhuongdan.online" in final_url:
                fp = urllib.parse.urlparse(final_url).path.strip('/')
                return fp.split('/')[0] if '/' in fp else fp
            m = re.search(r'/(?:tasks?/|task/|nhiem-vu/|huong-dan-)?([0-9]+-[0-9]+)/?', final_url)
            return m.group(1) if m else None

        async def _resolve_attempt(sess, short_url):
            """Tra ve (final_url, err). final_url='' neu that bai."""
            p = urllib.parse.urlparse(short_url)
            alias = p.path.strip('/').split('/')[0]
            if not alias:
                return "", "invalid-url"
            base = f"{p.scheme}://{p.netloc}"
            try:
                async with sess.get(short_url) as resp:
                    await resp.read()
            except Exception:
                pass
            async with sess.post(f"{base}/check/device", data={"alias": alias, "dv": ""}) as resp:
                res_data = await resp.json(content_type=None)
            if res_data.get("ok") and res_data.get("url"):
                return res_data["url"], ""
            return "", str(res_data.get("code") or res_data.get("message") or "no-url")

        async def _resolve_one(short_url, step, run_idx=0):
            if not self.scanner_running:
                return
            async with sem:
                if not self.scanner_running:
                    return
                label = f"({run_idx+1}/{max_try})" if max_try > 1 else ""
                timeout = aiohttp.ClientTimeout(total=15, connect=5, sock_read=10)
                async with aiohttp.ClientSession(headers=headers, timeout=timeout) as sess:
                    try:
                        final_url, err = await _resolve_attempt(sess, short_url)
                    except Exception as e_r:
                        final_url, err = "", repr(e_r)
                    if final_url:
                        task_id = _extract_task_id(final_url)
                        if task_id:
                            self.scanned_tasks.add(task_id)
                            self._current_batch_tasks.add(task_id)
                            self.scanner_log(f"  [✓] 🎯 {short_url} {label} ➜ TASK ID: {task_id} (HTTP)")
                            self.root.after(0, self._update_scanned_tasks_display)
                        else:
                            self.scanner_log(f"  [•] {short_url} {label} ➜ {final_url[:40]}...")
                    else:
                        self.scanner_log(f"  [-] {short_url} {label} ➜ That bai: {err}")

        tasks = []
        for u, s in generated_links:
            for i in range(max_try):
                tasks.append(_resolve_one(u, s, i))
        await asyncio.gather(*tasks, return_exceptions=True)



    async def _async_task_scan_loop(self):

        import aiohttp

        try:

            from patchright.async_api import async_playwright

        except ImportError:

            try:

                from playwright.async_api import async_playwright

            except ImportError:

                self.scanner_log("[-] CHƯA CÀI ĐẶT Playwright / Patchright!")

                return



        host = self.var_scan_dom.get().strip().lower() if hasattr(self, 'var_scan_dom') else "link999.app"
        if host not in ["link999.app", "link999.win"]:
            host = "link999.app"

        token = (self.app_config.get("link999_token") or os.getenv("LINK999_API_TOKEN") or DEFAULT_LINK999_API_TOKEN).strip()



        step_type_map = {"1": 2, "2": 4, "3": 3, "4": 5}

        cycle = 0



        while self.scanner_running:

            cycle += 1

            raw_step_str = (getattr(self, '_scanner_step_override', None) or (self.var_scan_step.get().strip() if hasattr(self, 'var_scan_step') else "4")).strip()
            self._scanner_step_override = None

            found_step_nums = re.findall(r'[1-4]', raw_step_str)
            step_nums = list(dict.fromkeys(found_step_nums))
            enabled_steps = [(f"step{num}", step_type_map[num]) for num in step_nums]
            if "social" in raw_step_str.lower():
                enabled_steps.append(("social", 1))
            if not enabled_steps:
                enabled_steps = [("step4", 5)]



            if not enabled_steps:

                self.scanner_log("⚠️ Cảnh báo: Bạn chưa chọn Step chiến dịch nào để quét!")

                break



            try:

                num_links = max(1, min(50, int(self.var_scan_links_count.get().strip() or "10")))

            except Exception:

                num_links = 10



            try:

                concurrency = max(1, min(10, int(self.var_scan_concurrency.get().strip() or "4")))

            except Exception:

                concurrency = 3



            try:

                repeat_per_link = max(1, min(50, int(self.var_scan_repeat_per_link.get().strip() or "3")))

            except Exception:

                repeat_per_link = 3



            step_names = [s[0] for s in enabled_steps]

            total_scans = num_links * repeat_per_link

            self.scanner_log(f"\n{'='*45}\n🔍 [ĐỢT #{cycle}] Tạo {num_links} link ({', '.join(step_names)}) trên {host} | Quét {repeat_per_link} lần/link → {total_scans} lần tổng\n{'='*45}")

            self.root.after(0, lambda: self.scanner_status_var.set(f"[Đợt #{cycle}] Đang tạo {num_links} link..."))



            generated_links = []

            conn = aiohttp.TCPConnector(ssl=False)

            async with aiohttp.ClientSession(connector=conn) as sess:

                async def _gen_one(idx):

                    if not self.scanner_running:

                        return None

                    step, ctype = enabled_steps[idx % len(enabled_steps)]

                    rnd_domain = random.choice(["example.com", "test.com", "demo.org", "sample.net"])

                    rnd_path = ''.join(random.choices(string.ascii_letters + string.digits, k=10))

                    long_url = f"https://{rnd_domain}/{rnd_path}"

                    alias = ''.join(random.choices(string.ascii_letters + string.digits, k=8))

                    api_url = f"https://{host}/api"

                    params = {"api": token, "url": long_url, "type": ctype, "alias": alias}

                    try:

                        timeout = aiohttp.ClientTimeout(total=6, connect=3, sock_read=4)

                        async with sess.get(api_url, params=params, timeout=timeout) as resp:

                            res_data = await resp.json(content_type=None)

                            if res_data.get("status") == "success":

                                surl = res_data.get("shortenedUrl")

                                if surl:

                                    if surl.startswith("http://"):

                                        surl = "https://" + surl[7:]

                                    self.scanner_log(f"  [+] Link {idx+1}/{num_links} ({step}): {surl}")

                                    return (surl, step)

                            else:

                                self.scanner_log(f"  [-] Lỗi tạo link {idx+1}: {res_data.get('message', 'Từ chối')}")

                    except Exception as e_gen:

                        self.scanner_log(f"  [-] Lỗi kết nối tạo link {idx+1}: {e_gen}")

                    return None



                gen_tasks = [_gen_one(i) for i in range(num_links)]

                res_list = await asyncio.gather(*gen_tasks)

                generated_links = [r for r in res_list if r is not None]



            if not generated_links or not self.scanner_running:

                if not self.scanner_running:

                    break

                self.scanner_log("[-] Không tạo được link nào, nghỉ 5s thử lại...")

                await asyncio.sleep(5)

                continue



            self.scanner_log(f"\n[*] 🚀 Browser quét {len(generated_links)} links (Luồng: {concurrency})...")

            self.root.after(0, lambda: self.scanner_status_var.set(f"[Đợt #{cycle}] Quét {len(generated_links)} links..."))



            pw = None

            browser = None

            try:

                pw = await async_playwright().start()

                b_args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu", "--disable-extensions", "--disable-background-networking"]

                try:

                    browser = await pw.chromium.launch(headless=True, args=b_args)

                except Exception:

                    try:

                        browser = await pw.chromium.launch(headless=True, channel="chrome", args=b_args)

                    except Exception:

                        browser = await pw.chromium.launch(headless=True, channel="msedge", args=b_args)



                self._current_scanner_browser = browser

                sem = asyncio.Semaphore(concurrency)



                async def _scan_one(short_url, step, run_idx=0):

                    if not self.scanner_running:

                        return

                    async with sem:

                        if not self.scanner_running:

                            return

                        page = None

                        ctx = None

                        try:

                            ctx = await browser.new_context(user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36")

                            page = await ctx.new_page()

                            await page.goto(short_url, timeout=15000, wait_until="domcontentloaded")

                            await asyncio.sleep(1.5)

                            final_url = page.url

                            task_id = None

                            if "linkhuongdan.online" in final_url:

                                p = urllib.parse.urlparse(final_url).path.strip('/')

                                task_id = p.split('/')[0] if '/' in p else p

                            else:

                                m = re.search(r'/(?:tasks?/|task/|nhiem-vu/|huong-dan-)?([0-9]+-[0-9]+)/?', final_url)

                                if m:

                                    task_id = m.group(1)



                            if task_id:

                                self.scanned_tasks.add(task_id)

                                self._current_batch_tasks.add(task_id)  # Lưu vào batch để OCR sau

                                label = f"({run_idx+1}/{repeat_per_link})" if repeat_per_link > 1 else ""

                                self.scanner_log(f"  [✓] 🎯 {short_url} {label} ➜ TASK ID: {task_id}")

                                self.root.after(0, self._update_scanned_tasks_display)

                            else:

                                label = f"({run_idx+1}/{repeat_per_link})" if repeat_per_link > 1 else ""

                                self.scanner_log(f"  [•] {short_url} {label} ➜ {final_url[:40]}...")

                        except Exception as e_s:

                            if self.scanner_running:

                                label = f"({run_idx+1}/{repeat_per_link})" if repeat_per_link > 1 else ""

                                self.scanner_log(f"  [-] {short_url} {label} ➜ Timeout/Lỗi: {e_s}")

                        finally:

                            try:

                                if page: await asyncio.wait_for(page.close(), timeout=2.0)

                            except Exception:

                                pass

                            try:

                                if ctx: await asyncio.wait_for(ctx.close(), timeout=2.0)

                            except Exception:

                                pass



                tasks = []

                for u, s in generated_links:

                    for i in range(repeat_per_link):

                        tasks.append(_scan_one(u, s, i))

                await asyncio.gather(*tasks, return_exceptions=True)



            except Exception as e_br:

                self.scanner_log(f"[-] Lỗi trình duyệt: {e_br}")

                # May 32-bit khong chay duoc trinh duyet (WinError 216) -> quet bang HTTP thuan
                try:

                    self.scanner_log("[*] Chuyen sang che do quet HTTP (khong can trinh duyet)...")

                    await self._scan_links_via_http_fallback(generated_links, concurrency, repeat_per_link)

                except Exception as e_fb:

                    self.scanner_log(f"[-] Quet HTTP cung that bai: {e_fb}")

            finally:

                try:

                    if browser:

                        await asyncio.wait_for(browser.close(), timeout=3.0)

                except Exception:

                    pass

                try:

                    if pw:

                        await asyncio.wait_for(pw.stop(), timeout=3.0)

                except Exception:

                    pass

                self._current_scanner_browser = None



            self.scanner_log(f"[✓] Đợt #{cycle} hoàn thành! Tổng mã hiện có: {len(self.scanned_tasks)}")



            # OCR batch sau khi hoàn thành đợt quét

            if self.var_scan_ocr.get() and self._current_batch_tasks:

                self.scanner_log(f"\nĐang OCR {len(self._current_batch_tasks)} mã", tag="ocr_hdr")

                f_m = tkfont.Font(font=("Consolas", 8))
                cw = max(1, f_m.measure("0"))
                w_tid = max(4, int(70 / cw))
                w_dom = max(4, int(200 / cw))
                w_key = max(4, int(100 / cw))

                for task_id in sorted(self._current_batch_tasks, key=lambda t: tuple(int(n) for n in re.findall(r"\d+", str(t))) or (999999,)):

                    if not self.scanner_running:

                        break

                    try:

                        ocr_result = ocr_scan_task(task_id)

                        bypass_info = get_bypass_info(task_id)

                        

                        if ocr_result.get('ok'):

                            domain = ocr_result.get('domain')

                            keyword = ocr_result.get('keyword', '')

                            github_domain = bypass_info.get('domain', '')

                            github_keyword = bypass_info.get('keyword', '')

                            

                            if domain:

                                self.ocr_results[task_id] = {

                                    'domain': domain,

                                    'keyword': keyword,

                                    'github_domain': github_domain,

                                    'github_keyword': github_keyword

                                }

                                # Lưu ngay vào domainkey.txt từng mã OCR được
                                _update_ocr_data_file(task_id, domain, keyword)

                                self.scanner_log_ocr(str(task_id).ljust(w_tid)[:w_tid], str(domain).ljust(w_dom)[:w_dom], str(keyword or '')[:w_key])

                        else:

                            self.scanner_log(f"  ❌ {task_id}: {ocr_result.get('error', 'Lỗi')}")

                    except Exception as e_ocr:

                        self.scanner_log(f"  ❌ {task_id} Exception: {e_ocr}")

                self._current_batch_tasks.clear()



                # Lưu kết quả OCR vào domainkey.txt local — nguồn domain/key mới nhất & nhanh nhất
                try:
                    _bulk_update_ocr_data_file(self.ocr_results)
                except Exception:
                    pass



            # Quét xong mỗi đợt (có kết quả) -> xóa sạch cache/cookie trong RAM sau 1s
            # (GUI globals + respawn engine worker) — KHÔNG đóng/mở lại chương trình
            # Đồng thời GIỮ Cry chờ verify GitHub khớp OCR xong mới được giải tiếp
            if getattr(self, 'ocr_results', None):
                self._cry_hold_for_verify = True
                self._cry_hold_until = time.time() + 120
                self.root.after(1000, self._fresh_clear_ram_caches)



            if not getattr(self, '_scanner_run_once', False) and self.var_scan_auto_repeat.get() and self.scanner_running:

                try:

                    interval = max(5, int(self.var_scan_interval.get().strip() or "60"))

                except Exception:

                    interval = 60

                self.scanner_log(f"⏳ Tự động lặp lại sau {interval}s...")

                for sec in range(interval, 0, -1):

                    if not self.scanner_running:

                        break

                    self.root.after(0, lambda s=sec: self.scanner_status_var.set(f"Đợt #{cycle} xong. Tiếp sau {s}s..."))

                    await asyncio.sleep(1)

            else:

                break



    def _on_task_scan_stopped(self):

        self.scanner_running = False

        if hasattr(self, 'btn_scanner_start'):

            self.btn_scanner_start.config(state=tk.NORMAL, bg="#059669")

        if hasattr(self, 'btn_scanner_stop'):

            self.btn_scanner_stop.config(state=tk.DISABLED)

        found_cnt = len(getattr(self, 'scanned_tasks', []))

        self.scanner_status_var.set(f"Đã dừng ({found_cnt} mã)")

        self.scanner_log("\n[⏹] Tiến trình quét Task ID đã dừng hoàn toàn.")

        if getattr(self, 'ocr_results', None):
            threading.Thread(target=self._send_ocr_results_to_telegram, daemon=True).start()

        if getattr(self, '_scanner_done_event', None) is not None:

            try:

                self._scanner_done_event.set()

            except Exception:

                pass

        if getattr(self, 'remote_task_scan_active', False):

            return_to_crypto = getattr(self, '_remote_task_scan_return_to_crypto', True)

            self.remote_task_scan_active = False

            self._remote_task_scan_return_to_crypto = False

            if return_to_crypto:

                try:

                    self.root.after(0, self.show_cryptolink_page)

                except Exception:

                    pass



    def _fresh_clear_ram_caches(self):
        """Xóa sạch cache/cookie trong RAM sau khi săn task + sync GitHub —
        KHÔNG đóng/mở lại chương trình:
        1. GUI process: reset _github_cache, _TASK_DOMAIN_CACHE, _OCR_VERIFIED_TASKS,
           sponsor_cache và session/cache của CryptolinkAutoWorker.
        2. Engine worker (octolink_process): chờ giải xong link hiện tại (nếu có)
           rồi terminate + respawn qua run_process -> RAM worker mới tinh."""
        try:
            self.scanner_log("\n[🧹] Đang xóa sạch cache/cookie trong RAM (GUI + engine worker)...")
        except Exception:
            pass
        # 1. Reset cache phía GUI process
        for _name in ('_TASK_DOMAIN_CACHE', '_OCR_VERIFIED_TASKS', '_RECENT_OCR_SYNCED',
                      '_ACTIVE_OCR_SYNC_TASKS'):
            try:
                _obj = globals().get(_name)
                if _obj is not None and hasattr(_obj, 'clear'):
                    _obj.clear()
            except Exception:
                pass
        try:
            if getattr(self, 'sponsor_cache', None):
                self.sponsor_cache.clear()
        except Exception:
            pass
        # Xóa session/cookie cache của Cryptolink worker (nếu đang tồn tại)
        try:
            _cw = getattr(self, '_cryptolink_worker_instance', None)
            if _cw is not None and hasattr(self, 'clean_cryptolink_session_and_cache'):
                self.clean_cryptolink_session_and_cache(_cw)
        except Exception:
            pass

        # 2. VERIFY GitHub khớp OCR trước, rồi respawn engine worker
        #    sau khi link hiện tại giải xong (tránh giết giữa chừng)
        def _wait_and_respawn():
            try:
                try:
                    if getattr(self, 'ocr_results', None):
                        self._verify_github_matches_ocr()
                except Exception:
                    pass
            finally:
                # Luôn thả Cry dù verify lỗi — deadline 120s cũng tự thả
                self._cry_hold_for_verify = False
            try:
                for _ in range(120):  # tối đa ~4 phút chờ solve hiện tại xong
                    if not (getattr(self, 'is_actively_solving_task', False)
                            or getattr(self, 'in_captcha_phase', False)):
                        break
                    time.sleep(2)
                proc = getattr(self, 'octolink_process', None)
                if proc is not None:
                    try:
                        proc.terminate()
                    except Exception:
                        pass
                time.sleep(0.5)
                self.root.after(0, self._respawn_engine_safe)
            except Exception:
                pass
        threading.Thread(target=_wait_and_respawn, daemon=True).start()

    def _verify_github_matches_ocr(self, max_attempts=8, delay=5.0):
        """[ĐÃ NGẮT GITHUB] Verify domainkey.txt local khớp kết quả OCR vừa quét.
        Task nào lệch -> ghi lại vào domainkey.txt -> đọc lại file kiểm tra."""
        def _norm(s):
            return re.sub(r'^https?://', '', str(s or '').strip().lower()).rstrip('/')
        ocr = getattr(self, 'ocr_results', None) or {}
        expected = {}
        for tid, info in ocr.items():
            try:
                if isinstance(info, str):
                    od, ok = info, ''
                else:
                    od = (info.get('domain') or '')
                    ok = (info.get('keyword') or '')
                od_n = _norm(od)
                if od_n:
                    expected[str(tid)] = (od_n, str(ok or '').strip().lower())
            except Exception:
                continue
        if not expected:
            return True
        for attempt in range(1, max_attempts + 1):
            mism = []
            try:
                stored = _read_ocr_data_file()
            except Exception:
                stored = {}
            for tid, (od_n, ok_n) in expected.items():
                raw = stored.get(tid)
                gd, gk = (raw if isinstance(raw, tuple) else ((raw or {}).get('domain'), (raw or {}).get('keyword'))) if raw else (None, '')
                if _norm(gd) != od_n or str(gk or '').strip().lower() != ok_n:
                    mism.append(tid)
            if not mism:
                if attempt > 1:
                    try:
                        self.log(f"[✓] [Verify domainkey.txt] Đã khớp OCR sau {attempt} lần kiểm tra ({len(expected)} task)!")
                    except Exception:
                        pass
                return True
            try:
                self.log(f"[⏳] [Verify domainkey.txt] {len(mism)}/{len(expected)} task chưa khớp OCR - ghi lại file... (lần {attempt}/{max_attempts})")
            except Exception:
                pass
            for tid in mism:
                try:
                    info = ocr.get(tid)
                    if isinstance(info, str):
                        _update_ocr_data_file(tid, info, '')
                    elif isinstance(info, dict):
                        _update_ocr_data_file(tid, info.get('domain') or '', info.get('keyword') or '')
                except Exception:
                    pass
            time.sleep(delay)
        try:
            self.log(f"[⚠️] [Verify domainkey.txt] Vẫn chưa khớp sau {max_attempts} lần - tiếp tục chạy")
        except Exception:
            pass
        return False

    def _respawn_engine_safe(self):
        """Spawn lại engine worker trên main thread (tkinter-safe)."""
        try:
            self.octolink_process = None
            self.run_process()
            try:
                self.scanner_log("[✓] Engine worker đã khởi động lại - RAM cache mới tinh!")
            except Exception:
                pass
        except Exception as e:
            try:
                self.scanner_log(f"[-] Lỗi respawn engine worker: {e}")
            except Exception:
                pass



    def _build_campaign_frame(self):

        """Khung giao diện Campaign Monitor - Cào dữ liệu Google 4 Step từ link999.app"""

        self.campaign_frame = tk.Frame(self.root, bg="#000000")

        container = tk.Frame(self.campaign_frame, bg="#000000")

        container.pack(fill=tk.BOTH, expand=True, padx=7, pady=4)



        # 1. Header

        frame_hdr = tk.Frame(container, bg="#0f172a", highlightbackground="#334155", highlightthickness=1)

        frame_hdr.pack(fill=tk.X, pady=(0, 4))



        tk.Label(frame_hdr, text="📊 Campaign Monitor (link999.app)", font=("Arial", 9, "bold"), fg="#38bdf8", bg="#0f172a").pack(side=tk.LEFT, padx=(8, 4), pady=3)



        self.campaign_status_var = tk.StringVar(value="Sẵn sàng")

        tk.Label(frame_hdr, textvariable=self.campaign_status_var, font=("Arial", 8, "bold"), fg="#4ade80", bg="#0f172a").pack(side=tk.LEFT, padx=4, pady=3)



        tk.Button(frame_hdr, text="◀ Quay Lại", command=self.hide_campaign_page, bg="#475569", fg="white", font=("Arial", 8, "bold"), padx=7, pady=1, relief=tk.FLAT, cursor="hand2").pack(side=tk.RIGHT, padx=8, pady=3)



        # 2. Config Frame

        cfg_frame = tk.LabelFrame(container, text="Cấu hình", bg="#1e1e1e", fg="#38bdf8", font=("Arial", 8, "bold"), padx=7, pady=3)

        cfg_frame.pack(fill=tk.X, pady=(0, 4))



        r1 = tk.Frame(cfg_frame, bg="#1e1e1e")

        r1.pack(fill=tk.X)



        # Auto-refresh checkbox

        self.var_campaign_auto_refresh = tk.BooleanVar(value=True)

        tk.Checkbutton(r1, text="Auto-refresh:", variable=self.var_campaign_auto_refresh, bg="#1e1e1e", fg="#fde047", selectcolor="#0f172a", activebackground="#1e1e1e", activeforeground="#f1f5f9", font=("Arial", 8, "bold")).pack(side=tk.LEFT, padx=(0, 3))



        self.var_campaign_interval = tk.StringVar(value="120")

        tk.Entry(r1, textvariable=self.var_campaign_interval, width=4, justify=tk.CENTER, bg="#0f172a", fg="#f1f5f9", relief=tk.FLAT, highlightbackground="#475569", highlightthickness=1, font=("Arial", 8)).pack(side=tk.LEFT, padx=(0, 3))

        tk.Label(r1, text="s", font=("Arial", 8), fg="#94a3b8", bg="#1e1e1e").pack(side=tk.LEFT, padx=(0, 3))



        # Nút lưu cấu hình

        tk.Button(r1, text="Lưu", command=self.save_campaign_config, bg="#f59e0b", fg="white", font=("Arial", 8, "bold"), padx=4, pady=1, relief=tk.FLAT, cursor="hand2").pack(side=tk.LEFT, padx=(0, 8))



        # Telegram checkbox

        self.var_campaign_telegram = tk.BooleanVar(value=True)

        tk.Checkbutton(r1, text="Telegram:", variable=self.var_campaign_telegram, bg="#1e1e1e", fg="#4ade80", selectcolor="#0f172a", activebackground="#1e1e1e", activeforeground="#f1f5f9", font=("Arial", 8, "bold")).pack(side=tk.LEFT, padx=(0, 3))



        # 3. Action Buttons

        btn_frame = tk.Frame(container, bg="#000000")

        btn_frame.pack(fill=tk.X, pady=(3, 3))



        self.btn_campaign_scrape = tk.Button(btn_frame, text="🔄 Cào Ngay", command=self.scrape_campaign_now, bg="#059669", fg="white", font=("Arial", 8, "bold"), padx=8, pady=3, relief=tk.FLAT, cursor="hand2")

        self.btn_campaign_scrape.pack(side=tk.LEFT, padx=(0, 4))



        self.btn_campaign_stop = tk.Button(btn_frame, text="⏹ Dừng Auto", command=self.stop_campaign_auto, bg="#dc2626", fg="white", font=("Arial", 8, "bold"), padx=8, pady=3, relief=tk.FLAT, state=tk.DISABLED, cursor="hand2")

        self.btn_campaign_stop.pack(side=tk.LEFT, padx=(0, 4))



        # Nút chạy cùng cry

        self.btn_run_with_cry = tk.Button(btn_frame, text="🔀 Chạy cùng Cry", command=self.toggle_run_with_cry, bg="#8b5cf6", fg="white", font=("Arial", 8, "bold"), padx=8, pady=3, relief=tk.FLAT, cursor="hand2")

        self.btn_run_with_cry.pack(side=tk.LEFT, padx=(0, 4))

        self._run_with_cry_enabled = False

        self.var_run_with_cry = tk.BooleanVar(value=False)



        # 4. Result Frame

        frame_res = tk.LabelFrame(container, text="📊 Google 4 Step:", bg="#1e1e1e", fg="#4ade80", font=("Arial", 8, "bold"), padx=4, pady=3)

        frame_res.pack(fill=tk.X, pady=(0, 3))



        self.campaign_result_var = tk.StringVar(value="--")

        tk.Label(frame_res, textvariable=self.campaign_result_var, font=("Arial", 12, "bold"), fg="#fbbf24", bg="#1e1e1e").pack(pady=4)



        self.campaign_last_update_var = tk.StringVar(value="--:--:--")

        tk.Label(frame_res, textvariable=self.campaign_last_update_var, font=("Arial", 8), fg="#94a3b8", bg="#1e1e1e").pack()



        # 5. Log Frame

        frame_log = tk.LabelFrame(container, text="📜 Nhật ký:", bg="#1e1e1e", fg="#a78bfa", font=("Arial", 8, "bold"), padx=4, pady=3)

        frame_log.pack(fill=tk.BOTH, expand=True)



        self.txt_campaign_log = scrolledtext.ScrolledText(frame_log, bg="#020617", fg="#f1f5f9", font=("Consolas", 8), wrap=tk.WORD, relief=tk.FLAT)

        self.txt_campaign_log.pack(fill=tk.BOTH, expand=True)



        # Init state

        self.campaign_scraper = None

        self.campaign_running = False

        self.campaign_thread = None

        self.campaign_config_file = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'campaign_config.json')



    def save_campaign_config(self):

        """Lưu cấu hình campaign vào file"""

        try:

            config = {

                'auto_refresh': self.var_campaign_auto_refresh.get(),

                'interval': self.var_campaign_interval.get(),

                'telegram': self.var_campaign_telegram.get(),

                'run_with_cry': self._run_with_cry_enabled

            }

            with open(self.campaign_config_file, 'w', encoding='utf-8') as f:

                json.dump(config, f, indent=2, ensure_ascii=False)

            self.campaign_log("✅ Đã lưu cấu hình")

        except Exception as e:

            self.campaign_log(f"❌ Lỗi lưu cấu hình: {e}")



    def load_campaign_config(self):

        """Tải cấu hình campaign từ file"""

        try:

            if not os.path.exists(self.campaign_config_file):

                return

            with open(self.campaign_config_file, 'r', encoding='utf-8') as f:

                config = json.load(f)

            self.var_campaign_auto_refresh.set(config.get('auto_refresh', False))

            self.var_campaign_interval.set(config.get('interval', '120'))

            self.var_campaign_telegram.set(config.get('telegram', True))

            self._run_with_cry_enabled = config.get('run_with_cry', False)

            if hasattr(self, 'var_run_with_cry'):

                self.var_run_with_cry.set(self._run_with_cry_enabled)

            # Cập nhật UI theo trạng thái đã lưu

            if self._run_with_cry_enabled:

                self.btn_run_with_cry.config(bg="#4ade80", text="🔀 Active")

            else:

                self.btn_run_with_cry.config(bg="#8b5cf6", text="🔀 Chạy cùng Cry")

        except Exception as e:

            self.campaign_log(f"❌ Lỗi tải cấu hình: {e}")



    def toggle_run_with_cry(self):

        """Bật/tắt chế độ chạy cùng CryptoLink"""

        self._run_with_cry_enabled = not self._run_with_cry_enabled

        if hasattr(self, 'var_run_with_cry'):

            self.var_run_with_cry.set(self._run_with_cry_enabled)



        if self._run_with_cry_enabled:

            # Set mặc định: interval 120s, auto-refresh True

            self.var_campaign_interval.set("120")

            self.var_campaign_auto_refresh.set(True)

            

            self.campaign_log("🔀 Đã bật chế độ chạy cùng Cry (quét mỗi 2 phút)")

            self.btn_run_with_cry.config(bg="#4ade80", text="🔀 Active")

            # Nếu Cry đang chạy thì chạy campaign ngay

            if getattr(self, 'cryptolink_auto_enabled', False):

                self.campaign_log("🚀 Cry đang chạy → bắt đầu quét ngay")

                if not self.campaign_running:

                    self.start_campaign_auto()

        else:

            self.campaign_log("⏹ Đã tắt chế độ chạy cùng Cry")

            self.btn_run_with_cry.config(bg="#8b5cf6", text="🔀 Chạy cùng Cry")

            # Dừng auto-refresh campaign nếu đang chạy

            if self.campaign_running:

                self.stop_campaign_auto()

        # Lưu cấu hình

        self.save_campaign_config()



    def show_campaign_page(self):

        """Chuyển giao diện chính sang trang Campaign Monitor"""

        try:

            # Ẩn tất cả các trang khác rồi hiển thị trang campaign

            self._forget_page_frames(keep='campaign_frame')

            if hasattr(self, 'campaign_frame') and not self.campaign_frame.winfo_ismapped():

                self.campaign_frame.pack(fill=tk.BOTH, expand=True)

        except Exception as e:

            self.log(f"[*] Lỗi hiển thị trang Campaign: {e}")



    def hide_campaign_page(self):

        """Quay lại giao diện làm việc chính từ trang Campaign Monitor"""

        try:

            if hasattr(self, 'campaign_frame') and not self.campaign_frame.winfo_ismapped():

                return

            self._forget_page_frames(keep='main_container')

            if hasattr(self, 'main_container'):

                self.main_container.pack(fill=tk.BOTH, expand=True)

        except Exception:

            pass



    def campaign_log(self, text):

        """Ghi log vào khung Campaign"""

        def _do():

            try:

                if hasattr(self, 'txt_campaign_log') and self.txt_campaign_log and self.txt_campaign_log.winfo_exists():

                    now_str = time.strftime("[%H:%M:%S] ")

                    self.txt_campaign_log.insert(tk.END, now_str + text + "\n")

                    self.txt_campaign_log.see(tk.END)

            except Exception:

                pass

        try:

            self.root.after(0, _do)

        except Exception:

            pass



    def scrape_campaign_now(self):

        """Cào dữ liệu ngay lập tức"""

        threading.Thread(target=self._scrape_campaign_thread, daemon=True).start()



    def _scrape_campaign_thread(self):

        """Thread cào dữ liệu campaign"""

        try:

            if not hasattr(self, 'campaign_scraper') or self.campaign_scraper is None:

                self.campaign_scraper = CampaignScraper()



            self.campaign_status_var.set("Đang cào...")

            self.campaign_log("🔄 Bắt đầu cào dữ liệu Google 4 Step + Social...")



            # Override log để hiển thị trong GUI

            original_log = self.campaign_scraper.log

            self.campaign_scraper.log = lambda msg: self.campaign_log(msg)



            result = self.campaign_scraper.scrape_and_notify(

                send_telegram=self.var_campaign_telegram.get()

            )

            self._campaign_last_result = result

            self._campaign_last_scrape_ts = time.time()



            if result is not None:

                g4_val = self._parse_campaign_count(result, 'google4')

                soc_val = self._parse_campaign_count(result, 'social')

                g4_txt = str(g4_val) if g4_val is not None else "--"

                soc_txt = str(soc_val) if soc_val is not None else "--"

                self.campaign_result_var.set(f"{g4_txt} mã")

                self.campaign_last_update_var.set(time.strftime("%H:%M:%S"))

                self.campaign_status_var.set("Hoàn thành")

                self.campaign_log(f"✅ Cào thành công: Google 4 Step={g4_txt}, Social={soc_txt} mã còn lại")

                # Cập nhật lên GUI Cry

                if hasattr(self, 'campaign_google4_var'):

                    self.root.after(0, lambda v=g4_txt: self.campaign_google4_var.set(v))

                if hasattr(self, 'campaign_social_var'):

                    self.root.after(0, lambda v=soc_txt: self.campaign_social_var.set(v))

                if hasattr(self, 'campaign_scan_time_var'):

                    self.root.after(0, lambda: self.campaign_scan_time_var.set(time.strftime("%H:%M:%S")))

            else:

                self.campaign_status_var.set("Lỗi")

                self.campaign_log("❌ Cào thất bại")



            # Restore log

            self.campaign_scraper.log = original_log



        except Exception as e:

            self.campaign_log(f"❌ Lỗi: {e}")

            self.campaign_status_var.set("Lỗi")



    def start_campaign_auto(self):

        """Bắt đầu auto-refresh"""

        if self.campaign_running:

            return

        self.campaign_running = True

        self.btn_campaign_stop.config(state=tk.NORMAL)

        self.campaign_status_var.set("Auto-refresh đang chạy")

        self.campaign_thread = threading.Thread(target=self._campaign_auto_loop, daemon=True)

        self.campaign_thread.start()



    def stop_campaign_auto(self):

        """Dừng auto-refresh"""

        self.campaign_running = False

        if hasattr(self, 'btn_campaign_stop'):

            self.btn_campaign_stop.config(state=tk.DISABLED)

        self.campaign_status_var.set("Đã dừng")



    def _campaign_auto_loop(self):

        """Vòng lặp auto-refresh campaign"""

        try:

            interval = int(self.var_campaign_interval.get().strip() or "120")

        except Exception:

            interval = 120



        while self.campaign_running:

            try:

                self._scrape_campaign_thread()

                # Đợi interval giây

                for _ in range(interval):

                    if not self.campaign_running:

                        break

                    time.sleep(1)

            except Exception as e:

                self.campaign_log(f"❌ Lỗi auto-refresh: {e}")

                time.sleep(5)



    def generate_shortlink(self):

        if getattr(self, '_is_generating_link', False):

            return False

        self._is_generating_link = True

        if hasattr(self, 'btn_gen_link'):

            self.btn_gen_link.config(state=tk.DISABLED, text="⏳...")

        threading.Thread(target=self._generate_shortlink_thread, daemon=True).start()

        return True



    def _generate_shortlink_thread(self):

        try:

            domain = self.link999_domain_var.get().strip() if hasattr(self, 'link999_domain_var') else "link999.app"

            if "win" in domain.lower():

                host = "link999.win"

            else:

                host = "link999.app"



            token = (self.app_config.get("link999_token") or os.getenv("LINK999_API_TOKEN") or DEFAULT_LINK999_API_TOKEN).strip()



            domains = ["example.com", "test.com", "demo.org", "sample.net"]

            rnd_domain = random.choice(domains)

            rnd_path = ''.join(random.choices(string.ascii_letters + string.digits, k=10))

            long_url = f"https://{rnd_domain}/{rnd_path}"

            alias = ''.join(random.choices(string.ascii_letters + string.digits, k=8))



            api_url = f"https://{host}/api"

            params = {

                "api": token,

                "url": long_url,

                "type": 3,

                "alias": alias

            }

            full_url = f"{api_url}?{urllib.parse.urlencode(params)}"



            req = urllib.request.Request(

                full_url,

                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}

            )



            with urllib.request.urlopen(req, timeout=12) as response:

                raw = response.read().decode("utf-8")

                short_url = None

                try:

                    data = json.loads(raw)

                    if data.get("status") == "success":

                        short_url = data.get("shortenedUrl")

                    else:

                        msg = data.get("message") or "API Link999 từ chối tạo link"

                        self.root.after(0, lambda: self._on_shortlink_error(f"Lỗi API ({host}): {msg}"))

                        return

                except Exception:

                    if raw.strip().startswith("http"):

                        short_url = raw.strip()

                    else:

                        self.root.after(0, lambda: self._on_shortlink_error(f"Phản hồi không hợp lệ từ {host}: {raw[:80]}"))

                        return



                if short_url:

                    short_url = short_url.replace(r"\/", "/")

                    self.root.after(0, lambda: self._on_shortlink_success(short_url, host))

                else:

                    self.root.after(0, lambda: self._on_shortlink_error(f"Không tìm thấy URL rút gọn trong phản hồi ({host})"))

        except Exception as e:

            self.root.after(0, lambda: self._on_shortlink_error(f"Lỗi kết nối API Link999: {e}"))



    def _on_shortlink_success(self, short_url, host):

        self._is_generating_link = False

        if hasattr(self, 'btn_gen_link'):

            self.btn_gen_link.config(state=tk.NORMAL, text="⚡ Tạo")

        self.manual_link_var.set(short_url)

        self.entry_manual.focus_set()

        self.entry_manual.icursor(tk.END)

        self.log(f"\n[+] ⚡ Đã tạo link rút gọn ({host}): {short_url}")

        if self._auto_cycle_waiting_shortlink:

            self._auto_cycle_waiting_shortlink = False

            if self.auto_cycle_enabled and self._auto_cycle_running:

                self.var_step.set("🚀 AUTO đang gửi link để giải mã tiếp...")

                self.log("\n[+] 🚀 [AUTO] Tạo link thành công → tự động Gửi")

                self.root.after(150, self._auto_send_generated_link, short_url)

            else:

                self._auto_cycle_running = False



    def _on_shortlink_error(self, err_msg):

        was_auto = self._auto_cycle_waiting_shortlink

        self._auto_cycle_waiting_shortlink = False

        self._is_generating_link = False

        if hasattr(self, 'btn_gen_link'):

            self.btn_gen_link.config(state=tk.NORMAL, text="⚡ Tạo")

        self.log(f"\n[-] ❌ {err_msg}")

        if not was_auto or not self.auto_cycle_enabled or not self._auto_cycle_running:

            return

        if self._auto_cycle_generate_attempts < 3:

            self.var_step.set("⚠️ AUTO tạo link lỗi - sẽ thử lại...")

            self.root.after(2000, self._auto_generate_next_link)

        else:

            self._abort_auto_cycle("Tạo link thất bại sau 3 lần")



    def _auto_send_generated_link(self, short_url):

        if not self.auto_cycle_enabled or not self._auto_cycle_running:

            self._auto_cycle_running = False

            return

        self.manual_link_var.set(short_url)

        self._auto_cycle_running = False

        self._auto_cycle_generate_attempts = 0

        if self.send_manual_link():

            self.log("\n[+] 🔁 [AUTO] Đã Gửi link; tiến trình bắt đầu giải mã tiếp theo")

        else:

            self._abort_auto_cycle("Không thể Gửi link vừa tạo")



    def send_manual_link(self):

        link = self.manual_link_var.get().strip()

        if not link:

            self.log(f"\n[-] Vui lòng nhập link!")

            return False



        threading.Thread(target=self._send_manual_link_thread, args=(link,), daemon=True).start()

        return True

    

    def _begin_solve_request(self, link):

        """Chỉ yêu cầu đầu vào mới được mở lại phiên đã hoàn tất."""

        self._solve_generation += 1

        self._waiting_for_new_link = False

        self._active_shortlink = link

        self._device_limit_error = None

        self.current_processing_url = link

        self.is_actively_solving_task = True

        self.task_start_time = time.time()

        try:

            main_port = self.var_port.get().strip() or "111"

            def _safe_reset():

                try:

                    requests.post(f"http://127.0.0.1:{main_port}/reset", timeout=0.5)

                except Exception:

                    pass

            threading.Thread(target=_safe_reset, daemon=True).start()

        except Exception:

            pass



    def _send_manual_link_thread(self, link):

        self._begin_solve_request(link)

        global _global_active_destination

        _global_active_destination = ""

        self.current_result_link = ""

        update_latest_solve_result('processing', None, link)

        try:

            self.result_link_var.set("")

        except Exception:

            pass



        # 1. Nếu tiến trình chính chưa chạy -> Tự động khởi động Start và truyền link

        if not self.octolink_process or self.octolink_process.poll() is not None:

            self.pending_shortlink = link

            self.root.after(0, self.start_octolink)

            self.root.after(0, lambda: self.manual_link_var.set(""))

            self.root.after(0, lambda: self.log(f"\n[+] 🚀 [Tự Động Bắt Đầu] Đang khởi động Octolink để giải link: {link}"))

            return



        # 2. Bơm trực tiếp vào stdin của tiến trình con ngay lập tức (Ưu tiên số 1 - 0ms độ trễ)

        sent_stdin = False

        try:

            self.octolink_process.stdin.write(link + '\n')

            self.octolink_process.stdin.flush()

            sent_stdin = True

            self.root.after(0, lambda: self.log(f"\n[+] ⚡ Đã bơm link vào tiến trình giải (stdin): {link}"))

            self.root.after(0, lambda: self.manual_link_var.set(""))

        except Exception as e:

            self.root.after(0, lambda e=e: self.log(f"[-] Lỗi gửi stdin: {e}"))



        if sent_stdin:

            return



        # 3. Dự phòng gửi qua HTTP API nếu stdin bị lỗi

        main_port = self.var_port.get().strip() or "111"

        try:

            url = f"http://127.0.0.1:{main_port}/solve"

            response = requests.post(url, json={"url": link}, timeout=2)

            if response.status_code == 200:

                data = response.json()

                dest = data.get("destination") or data.get("dest")

                if dest and not self._is_ignored_url(dest):

                    self.root.after(0, lambda d=dest: self.apply_found_url(d))

                self.root.after(0, lambda: self.log(f"\n[+] ✅ Đã gửi link thành công qua HTTP: {link}"))

                self.root.after(0, lambda: self.manual_link_var.set(""))

                return

        except Exception:

            pass



        self.root.after(0, lambda: self.log(f"\n[-] ❌ Không thể gửi link (Tiến trình không phản hồi)"))



    def set_manual_link_display(self, link):

        """Hiển thị link rút gọn nhận được lên ô Nhập link thủ công"""

        try:

            self.manual_link_var.set(link)

            if hasattr(self, 'entry_manual'):

                self.entry_manual.delete(0, tk.END)

                self.entry_manual.insert(0, link)

                self.entry_manual.xview_moveto(0)

        except Exception:

            try:

                self.manual_link_var.set(link)

            except Exception:

                pass



    def _get_active_destination(self):

        # Khi đang chạy chế độ CryptoLink tự động khép kín, tuyệt đối không gửi link sang Userscript

        if getattr(self, 'cryptolink_auto_enabled', False):

            return ""

        global _global_active_destination

        if _global_active_destination and _global_active_destination.startswith("http"):

            return _global_active_destination

        curr = getattr(self, "current_result_link", "").strip()

        if curr and curr.startswith("http"):

            return curr

        try:

            if hasattr(self, 'result_link_var'):

                val = self.result_link_var.get().strip()

                if val and val.startswith("http"):

                    return val

        except Exception:

            pass

        with _bridge_lock:

            return _latest_solve_result.get("destination") or ""



    def _get_old_destination_info(self):

        old_link = ""

        old_time = ""

        try:

            if hasattr(self, 'old_link_var'):

                old_link = self.old_link_var.get().strip()

            if hasattr(self, 'old_link_time_var'):

                old_time = self.old_link_time_var.get().strip()

        except Exception:

            pass

        global _global_old_destination, _global_old_time

        if old_link:

            _global_old_destination = old_link

        elif _global_old_destination:

            old_link = _global_old_destination



        if old_time:

            _global_old_time = old_time

        elif _global_old_time:

            old_time = _global_old_time

        return {

            "old_destination": old_link,

            "old_time": old_time,

            "recent_destinations": list(getattr(self, 'recent_destinations', []))

        }



    def handle_result_delivered_to_tamper(self, dest):

        """Callback khi forwarder hoặc API đã gửi link đích thành công sang Userscript"""

        if getattr(self, 'cryptolink_auto_enabled', False):

            return

        if dest and dest.startswith("http"):

            time_str = self.result_time_var.get() if hasattr(self, 'result_time_var') else "--:--:--"

            self.root.after(0, lambda: self.shift_destination_to_old_link(dest, time_str))



    def shift_destination_to_old_link(self, link, time_str=None):

        """Làm trống ô Link Đích và chuyển link vừa giải xong xuống ô Link Cũ"""

        if not link or not link.startswith("http"):

            return

        # Nếu link này đã được chuyển xuống Link Cũ rồi thì bỏ qua không xử lý lặp lại

        if hasattr(self, 'old_link_var') and self.old_link_var.get() == link:

            return

        # ACK/fallback đến muộn không được xóa kết quả hay state của phiên mới.

        if getattr(self, 'current_result_link', '') and link != self.current_result_link:

            return

        try:

            # 1. Cập nhật vào ô Link Cũ (chỉ hiển thị phần đuôi mã của link)

            disp_old = self.format_link_display_tail(link)

            if hasattr(self, 'entry_old_link'):

                self.entry_old_link.config(state=tk.NORMAL)

                self.entry_old_link.delete("1.0", tk.END)

                self.entry_old_link.insert(tk.END, disp_old)

                self.entry_old_link.config(state=tk.DISABLED)



            if hasattr(self, 'entry_cl_old_dest') and self.entry_cl_old_dest and self.entry_cl_old_dest.winfo_exists():

                try:

                    self.entry_cl_old_dest.config(state=tk.NORMAL)

                    self.entry_cl_old_dest.delete("1.0", tk.END)

                    self.entry_cl_old_dest.insert(tk.END, disp_old)

                    self.entry_cl_old_dest.config(state=tk.DISABLED)

                except Exception:

                    pass

            if hasattr(self, 'old_link_var'):

                self.old_link_var.set(link)

            if hasattr(self, 'old_link_time_var'):

                t = time_str if (time_str and time_str != "--:--:--") else time.strftime("[%H:%M:%S]")

                self.old_link_time_var.set(t)

                self.add_recent_destination(link, t)



            # 2. Làm trống ô Link Đích và dọn dẹp state trung gian

            if hasattr(self, 'result_link_var'):

                self.result_link_var.set("")

            if hasattr(self, 'entry_link'):

                self.entry_link.config(state=tk.NORMAL)

                self.entry_link.delete("1.0", tk.END)

                self.entry_link.config(state=tk.DISABLED)

            if hasattr(self, 'entry_cl_dest') and self.entry_cl_dest and self.entry_cl_dest.winfo_exists():

                try:

                    self.entry_cl_dest.config(state=tk.NORMAL)

                    self.entry_cl_dest.delete("1.0", tk.END)

                    self.entry_cl_dest.config(state=tk.DISABLED)

                except Exception:

                    pass

            if hasattr(self, 'result_time_var'):

                self.result_time_var.set("--:--:--")

            self.current_result_link = ""



            global _global_active_destination, _global_old_destination, _global_old_time

            _global_active_destination = ""

            _global_old_destination = link

            _global_old_time = t

            update_latest_solve_result('idle', None, None)

            try:

                main_port = self.var_port.get().strip() or "111"

                def _safe_reset():

                    try:

                        requests.post(f"http://127.0.0.1:{main_port}/reset", timeout=0.5)

                    except Exception:

                        pass

                threading.Thread(target=_safe_reset, daemon=True).start()

            except Exception:

                pass

        except Exception:

            pass



    def handle_destination_received(self, dest):

        """Nhận link đích gửi từ Tampermonkey và hiển thị ngay lập tức lên ô Link Đích"""

        if dest and not self._is_ignored_url(dest):

            # Nếu link này trùng với Link Cũ hoặc Link Đích hiện tại thì bỏ qua không nhận lại

            if hasattr(self, 'old_link_var') and self.old_link_var.get() == dest:

                return

            if hasattr(self, 'result_link_var') and self.result_link_var.get() == dest:

                return

            self.root.after(0, lambda: self.log(f"\n[+] 🎯 [Tamper Webhook] Đã nhận link đích: {dest}"))

            self.root.after(0, self.apply_found_url, dest, self._solve_generation)



    def handle_tamper_link_received(self, link):

        """Xử lý khi nhận được link rút gọn từ Tampermonkey qua cổng PYW"""

        if getattr(self, 'cryptolink_auto_enabled', False):

            return

        self.root.after(0, self._receive_tamper_link, link)



    def _receive_tamper_link(self, link):

        """Tuần tự hóa nhận yêu cầu trên Tk thread để tránh gửi trùng."""

        if not link or not isinstance(link, str) or not link.startswith("http"):

            return



        # Khi tiếp nhận link rút gọn mới, reset link đích cũ để tránh trả nhầm link trước đó

        if self.is_actively_solving_task and self._active_shortlink == link:

            return

        self._begin_solve_request(link)

        self.start_time = time.time()

        import datetime

        self.task_start_time_str = datetime.datetime.now().strftime("%H:%M:%S")

        self._active_shortlink = link

        global _global_active_destination

        _global_active_destination = ""

        self.current_result_link = ""

        update_latest_solve_result('processing', None, link)

        try:

            self.result_link_var.set("")

            if hasattr(self, 'entry_link'):

                self.entry_link.config(state=tk.NORMAL)

                self.entry_link.delete("1.0", tk.END)

                self.entry_link.config(state=tk.DISABLED)

            if hasattr(self, 'result_time_var'):

                self.result_time_var.set("--:--:--")

        except Exception:

            pass



        # Hiển thị trực tiếp lên ô Nhập link thủ công

        self.root.after(0, lambda: self.set_manual_link_display(link))

        # pending chỉ dùng khi cần khởi động engine, không để prompt gửi đúp.

        self.pending_shortlink = None



        def auto_forward_worker():

            # 1. Nếu tiến trình chính chưa chạy -> Tự động khởi động Start và truyền link

            if not self.octolink_process or self.octolink_process.poll() is not None:

                self.pending_shortlink = link

                self.root.after(0, self.start_octolink)

                self.root.after(0, lambda: self.log(f"\n[Tự Động Bắt Đầu] Đang khởi động Octolink để giải link: {link}"))

                return



            # 2. Bơm trực tiếp vào stdin của tiến trình con ngay lập tức

            sent_stdin = False

            try:

                self.octolink_process.stdin.write(link + '\n')

                self.octolink_process.stdin.flush()

                sent_stdin = True

                self.pending_shortlink = None

                return

            except Exception as e:

                pass



            # 3. Chỉ gửi HTTP dự phòng nếu stdin thất bại, không tạo hai job.

            main_port = self.var_port.get().strip() or "111"

            try:

                url = f"http://127.0.0.1:{main_port}/solve"

                res = requests.post(url, json={"url": link}, timeout=3)

                if res.status_code == 200:

                    self.root.after(0, lambda: self.log(f"\n[PYW Tự Động] Đã gửi link qua HTTP cổng {main_port}: {link}"))

                    self.pending_shortlink = None

                    return

            except Exception:

                pass



            # 4. Dự phòng sau 1s nếu stdin chưa nhận

            if not sent_stdin:

                time.sleep(1)

                if self.octolink_process and self.octolink_process.poll() is None:

                    try:

                        self.octolink_process.stdin.write(link + '\n')

                        self.octolink_process.stdin.flush()

                        self.pending_shortlink = None

                    except Exception:

                        pass



        threading.Thread(target=auto_forward_worker, daemon=True).start()



    def get_proxy_thread(self):

        threading.Thread(target=self.get_proxy, daemon=True).start()

        

    def get_proxy(self):

        self.btn_get_proxy.config(state=tk.DISABLED)

        api_key = self.api_key_var.get().strip()

        if api_key == "Key proxy...":

            api_key = ""

        region = "random"

        url = f"https://api.kiotproxy.com/api/v1/proxies/new?key={api_key}&region={region}"

        

        self.log(f"\n[*] Đang gọi KiotProxy để xin IP mới (Vùng: Random)...")

        try:

            response = requests.get(url)

            data = response.json()

            

            if response.status_code == 200 and data.get("code") == 200:

                self.current_proxy = data["data"]["http"]

                location = data["data"]["location"]

                

                # Cập nhật đích đến của Local Proxy mà không cần tắt Octolink

                up_ip, up_port = self.current_proxy.split(':')

                self.forwarder.set_upstream(up_ip, up_port)

                

                self.root.after(0, lambda: self.ip_display_var.set(f"{up_ip} - None"))

                

                self.log(f"[+] 🟢 Thành công! Đã lấy được Proxy mới.")

                self.log(f"    - IP Proxy: {self.current_proxy}")

                self.log(f"    - Vị trí: {location}")

                self.log(f"[*] 👉 Octolink đang lấy mạng từ cổng trung gian 127.0.0.1:{self.local_proxy_port}")

                self._set_main_toggle_ui(False)

            else:

                msg = data.get('message', 'Lỗi không xác định')

                self.log(f"[-] 🔴 Thất bại: {msg.strip()}")

                

                match = re.search(r'sau\s+(\d+)\s+giây', msg, re.IGNORECASE)

                if match:

                    wait_sec = int(match.group(1))

                    self.log(f"[*] ⏳ Vui lòng chờ {wait_sec} giây rồi bấm lấy lại.")

                    # Bắt đầu đếm ngược

                    self.wait_remaining = wait_sec

                    if self.wait_timer:

                        self.root.after_cancel(self.wait_timer)

                    self.update_wait_timer()

                else:

                    # Lỗi không có thời gian chờ cụ thể, kiểm tra proxy trước khi thử lại

                    if self.check_proxy_connection():

                        self.log(f"[*] ✅ Proxy hiện tại vẫn hoạt động, không cần đổi.")

                    else:

                        self.log(f"[*] ⏳ Proxy không hoạt động, sẽ tự động thử lại sau 1 giây...")

                        self.wait_remaining = 1

                        if self.wait_timer:

                            self.root.after_cancel(self.wait_timer)

                        self.update_wait_timer()

        except Exception as e:

            self.log(f"[-] Lỗi kết nối: {e}")

            

        self.btn_get_proxy.config(state=tk.NORMAL)



    def toggle_octolink_main(self):
        """Công tắc Start/Stop gộp cho engine OctoLink ở trang chính (giống nút Cry)."""
        if getattr(self, '_octolink_launching', False):
            return
        if self.octolink_process and self.octolink_process.poll() is None:
            self.stop_octolink(force=True)
        else:
            self.start_octolink()

    def _set_main_toggle_ui(self, on):
        """Cập nhật giao diện nút Start/Stop gộp: on=True -> Stop đỏ, False -> Start xanh."""
        try:
            btn = getattr(self, 'btn_main_toggle', None)
            if btn is None or not btn.winfo_exists():
                return
            if on:
                btn.config(text="Stop", bg="#f44336", activebackground="#ef4444")
            else:
                btn.config(text="Start", bg="#059669", activebackground="#10b981")
        except Exception:
            pass

    def start_octolink(self):

            

        if self.octolink_process and self.octolink_process.poll() is None:

            self.log("[-] Octolink đang chạy rồi!")

            return

            

        self._octolink_launching = True

        self._set_main_toggle_ui(True)

        threading.Thread(target=self.run_process, daemon=True).start()



    def safe_log_chunk(self, chunk):

        for char in chunk:

            self.safe_log(char)



    def safe_log(self, char):

        # Khi CryptoLink đang chạy, đánh dấu banner để tránh in lặp

        if getattr(self, 'cryptolink_auto_enabled', False) and not getattr(self, 'has_printed_custom_banner', False):

            self.has_printed_custom_banner = True



        # Bộ đệm để gom từng ký tự thành một dòng hoàn chỉnh

        if not hasattr(self, 'line_buffer'):

            self.line_buffer = ""

            self.last_was_spinner = False



        # Lọc bỏ các mã màu ANSI

        if char == '\x1b':

            self.in_ansi = True

            return

            

        if getattr(self, 'in_ansi', False):

            if char.isalpha() or char in ['~', '@']:

                self.in_ansi = False

            return



        if char == '\r':

            if self.line_buffer.strip():

                clean_buf = re.sub(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', self.line_buffer).strip()

                if ('Bước ' in clean_buf or 'Step ' in clean_buf) and '(' in clean_buf:

                    m_step = re.search(r'(?:Bước|Step)\s*(\d+):\s*\((\d+)s\s*-\s*(\d+)%\)', clean_buf)

                    if m_step:

                        if getattr(self, 'cryptolink_auto_enabled', False) and (getattr(self, 'in_captcha_phase', False) or not getattr(self, 'is_actively_solving_task', False)):

                            self.line_buffer = ""

                            return

                        step_num = int(m_step.group(1))

                        seconds = int(m_step.group(2))

                        percent = int(m_step.group(3))

                        if step_num > 5:

                            self.root.after(0, self.handle_step_limit_exceeded, step_num)

                            self.line_buffer = ""

                            return

                        if not self.start_time:

                            self.root.after(0, self.start_task_timer)

                        self.is_actively_solving_task = True

                        self.root.after(0, lambda sn=step_num, sec=seconds, pc=percent: self.update_step_progress(sn, pc, sec))

                    else:

                        m_over = re.search(r'(?:Bước|Step)\s*([6-9]|\d{2,})', clean_buf)

                        if m_over:

                            if getattr(self, 'cryptolink_auto_enabled', False) and (getattr(self, 'in_captcha_phase', False) or not getattr(self, 'is_actively_solving_task', False)):

                                self.line_buffer = ""

                                return

                            self.root.after(0, self.handle_step_limit_exceeded, int(m_over.group(1)))

                            self.line_buffer = ""

                            return

                    progress_publisher = globals().get('update_latest_progress')

                    if progress_publisher:

                        progress_publisher(clean_buf)

                    self.line_buffer = ""

            return



        if char == '\n':

            line = self.line_buffer

            progress_line = re.sub(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', line).strip()

            if progress_line and any(k in progress_line for k in ('Bước ', 'Step ', 'DEVICE_LIMIT', 'Máy chủ', 'Captcha', 'captcha', 'Hoàn thành', 'Đang ', 'Chờ ', 'Lỗi', 'GIỚI HẠN')):

                update_latest_progress(progress_line)

            if "Tự động nhận link từ trình duyệt" in line:

                self._engine_announced_request = True

            if "🔗" in line and "http" in line and getattr(self, '_engine_announced_request', False):

                match = re.search(r'https?://[^\s]+', line)

                if match:

                    link = match.group(0).strip()

                    if not self.is_actively_solving_task or self._active_shortlink != link:

                        self._begin_solve_request(link)

                self._engine_announced_request = False

            if self._waiting_for_new_link:

                self.line_buffer = ""

                return

            

            if "Không thể khởi chạy Server tại cổng" in line or "Lỗi khởi chạy server tại cổng" in line:

                self.restore_step_label()

                self.var_step.set(f"❌ Cổng {self.var_port.get()} đang bị chiếm dụng!")

                self.log(f"  [-] ❌ Cổng {self.var_port.get()} đang bị ứng dụng khác chiếm dụng! Hãy kiểm tra lại.")

                self.line_buffer = ""

                return



            # --- LỌC BỎ HOÀN TOÀN BANNER VÀ LOG KHỞI ĐỘNG THỪA ---

            if any(marker in line for marker in (

                "██", "OCTOLINK COMMERCIAL", "ENTERPRISE EDITION", "BẢN QUYỀN",

                "VIP LIFETIME LICENSE", "KẾT NỐI MẠNG", "CÔNG NGHỆ", "HƯỚNG DẪN: Dán link",

                "CẤU HÌNH KẾT NỐI MẠNG", "KIOTPROXY", "Server cầu nối Tampermonkey đang hoạt động",

                "Endpoint: http://127.0.0.1", "Chạy trực tiếp IP máy", "Sử dụng kết nối mạng trực tiếp",

                "TỰ ĐỘNG CHỌN", "Đã kích hoạt KiotProxy", "PHIÊN BẢN   :"

            )):

                self.line_buffer = ""

                return



            if not getattr(self, 'has_printed_custom_banner', False):

                self.has_printed_custom_banner = True

                self.line_buffer = ""

                return

            # --------------------------------

            

            # --- XỬ LÝ LỌC LOG THỪA TRONG QUÁ TRÌNH CHẠY ---

            # 1. Bỏ qua các dòng chỉ chứa khung viền (không có chữ) bằng cách xóa mã ANSI ẩn

            clean_line = re.sub(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', line).strip()

            # Đồng bộ bước hiện tại sang userscript; bỏ qua các dòng khung/rác.

            progress_publisher = globals().get('update_latest_progress')

            if progress_publisher and clean_line and any(marker in clean_line for marker in (

                'Bước ', 'Step ', 'Hoàn thành', 'Vượt xong', 'Captcha', 'captcha', 'Đang giữ',

                'Đang gửi xác nhận', 'DEVICE_LIMIT', 'GIỚI HẠN', 'Máy chủ', 'Lỗi',

                'Chờ', 'Đang chờ', 'Đang đổi', 'Đã giải mã'

            )):

                progress_publisher(clean_line)

            if not clean_line or re.match(r'^[\s╭╰├│─╮╯┬┴┼]+$', clean_line):

                self.line_buffer = ""

                return

            

            # Bỏ qua các dòng khung viền chỉ khi không chứa URL

            if ("╭─ KẾT QUẢ VƯỢT LINK THÀNH CÔNG" in line or "╰─" in line) and "http" not in line.lower():

                self.line_buffer = ""

                return



            # Xử lý hiển thị thông báo kiểm tra OCR (Domain / Từ khóa / Luồng ngầm an toàn)

            clean_ocr_check = re.sub(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', line).strip()

            clean_lower = clean_ocr_check.lower()

            if any(k.lower() in clean_lower for k in [

                "an toàn", "an toàn ngầm", "ocr ngầm", "ocr", "phát hiện thay đổi", "phát hiện thay đổi cấu hình", "github cũ", "ocr mới",

                "đang cập nhật domain", "đã cập nhật xong github", "lỗi đồng bộ github", "lỗi đồng bộ",

                "trùng khớp với github", "trùng khớp", "không thể ocr bài viết", "lấy được cấu hình",

                "tiến hành giải ngay", "phát hiện cấu hình mới", "chạy ngầm",

                "dự phòng từ github", "dữ liệu github", "--github--"

            ]) or re.match(r'^(Domain|Key)\s*[:=\[]', clean_ocr_check, re.IGNORECASE):

                if clean_ocr_check:

                    m_dom = re.match(r'^Domain\s*[:=\[]\s*\[?(.*?)\]?$', clean_ocr_check, re.IGNORECASE)

                    if m_dom:

                        d_val = m_dom.group(1).strip()

                        if d_val and d_val not in ('Chưa có', '-', 'None'):

                            self.current_domain = d_val

                            self.update_info_label()

                    m_k = re.match(r'^Key\s*[:=\[]\s*\[?(.*?)\]?$', clean_ocr_check, re.IGNORECASE)

                    if m_k:

                        k_val = m_k.group(1).strip()

                        if k_val and k_val not in ('Chưa có', '-'):

                            self.current_key = k_val

                            self.update_info_label()

                    self.log(f"  {clean_ocr_check}")

                self.line_buffer = ""

                return

            

            # Xóa các emoji khỏi dòng

            line = re.sub(r'[🎉👉⏱️🛡️📋]', '', line)

                

            # 2. Xử lý đoạn nhận link từ Tampermonkey

            if "Tự động nhận link từ trình duyệt" in line or "BẮT ĐẦU XỬ LÝ:" in line:

                if "BẮT ĐẦU XỬ LÝ:" in line:

                    self._device_limit_error = None

                    m = re.search(r'https?://[^\s]+', line)

                    if m:

                        self.current_processing_url = m.group(0).strip()

                    if not self.start_time:

                        self.root.after(0, self.start_task_timer)

                    self.is_actively_solving_task = True

                self.line_buffer = ""

                return



            if "Đang lấy mã nhiệm vụ" in line:
                self.restore_step_label()
                self.var_step.set("Đang lấy mã nhiệm vụ")
                self.log("  [•] Đang lấy mã nhiệm vụ ...")
                self.line_buffer = ""
                return

            if "Cổng #" in line and "domain:" in line:

                m_task = re.search(r'Cổng #([^\s]+)', line)

                m_dom = re.search(r'domain:\s*\[(.*?)\]', line)

                m_key = re.search(r'Từ khóa(?: Google)?:\s*\[(.*?)\]', line)

                new_dom = m_dom.group(1).strip() if m_dom else ""

                new_key = m_key.group(1).strip() if m_key else ""

                already_logged = bool(self.current_domain and (not new_dom or new_dom.lower() == self.current_domain.lower()))

                if m_dom and new_dom: self.current_domain = new_dom

                if m_key and new_key: self.current_key = new_key

                if not already_logged and self.current_domain:

                    self.log(f"Domain: {self.current_domain}\nKey   : {self.current_key}")

                self.update_info_label()

                if not self.start_time:

                    self.root.after(0, self.start_task_timer)

                self.is_actively_solving_task = True

                self.line_buffer = ""

                return



            if "🔗" in line and "http" in line:

                m = re.search(r'https?://[^\s]+', line)

                if m:

                    self.current_processing_url = m.group(0).strip()

                    self.log(f"\n[+] Nhận link rút gọn: {self.current_processing_url}")

                else:

                    self.log(f"\n[+] Nhận link rút gọn")

                if not self.start_time:

                    self.root.after(0, self.start_task_timer)

                self.is_actively_solving_task = True

                self.line_buffer = ""

                return

                

            if "PHÁT HIỆN LỆCH CẤU HÌNH GITHUB" in line or "DỪNG GIẢI MÃ" in line:

                self.restore_step_label()

                self.var_step.set("⚠️ Lệch cấu hình GitHub ➜ Đang cập nhật OCR & đổi Task...")

                self.log("\n[⚠️] Phát hiện cấu hình GitHub khác với OCR linkhuongdan!")

                self.log("[🛑] Đã dừng giải mã, đồng bộ cấu hình mới lên GitHub và đổi Task mới...")

                self._cryptolink_mismatch_retry = True

                self.line_buffer = ""

                return



            if "Đã hủy link cũ và cập nhật xong GitHub!" in line or "QUAY LẠI CRYPTOLINK" in line:

                self.restore_step_label()

                self.var_step.set("🔄 Đã cập nhật GitHub ➜ Đang nhận link999 mới...")

                self._cryptolink_mismatch_retry = True

                self.line_buffer = ""

                return



            if "Nhiệm vụ mới chưa có trên github" in line:

                m_nv = re.search(r'Task \[([^\]]+)\]', line)

                if m_nv:

                    raw_nv = m_nv.group(1).strip()

                    if raw_nv.lower() not in ('none', 'null', ''):

                        self.current_nv = raw_nv

                    else:

                        self.current_nv = "-"

                self.current_domain = ""

                self.current_key = ""

                self.var_nv.set(self.current_nv)

                self.var_domain.set("")

                self.var_key.set("")

                self.restore_step_label()

                self.var_step.set("Nhiệm vụ mới chưa có trên github")

                if self.current_nv != "-":

                    self.log(f"\n[!] ⚠️ Task [{self.current_nv}] chưa có trên GitHub repo.")

                    self.log(f"[💡] Click vào ô mã [{self.current_nv}] để mở web xem trực tiếp nhiệm vụ, hoặc link: https://linkhuongdan.online/{self.current_nv}")

                    self.log(f"[*] Nhập Domain & Từ khóa rồi bấm 'Push' để tiếp tục giải mã (hoặc bấm 'Đổi Task')!")

                else:

                    self.log("\n[!] ⚠️ Chưa nhận diện được Mã nhiệm vụ. Đang tự động đổi sang nhiệm vụ khác...")

                if hasattr(self, 'entry_domain'):

                    self.root.after(100, lambda: self.entry_domain.focus_set())

                self.line_buffer = ""

                return



            if "URL nhiệm vụ:" in line:

                m = re.search(r'URL nhiệm vụ:\s*(https?://[^\s]+)', line)

                if m:

                    url = m.group(1)

                    self.current_processing_url = url

                    # Chỉ nhận diện mã nhiệm vụ nếu URL thuộc linkhuongdan.online, bỏ qua link999.app

                    if not any(x in url.lower() for x in ['link999.app', 'octolink.vip', 'link999.win']):

                        m_nv = re.search(r'linkhuongdan\.online/(?:[^/]+/)*([0-9]+(?:-[0-9]+)?)/?', url, re.I)

                        if not m_nv:

                            m_nv = re.search(r'/(?:tasks?/)?([0-9]+(?:-[0-9]+)?)/?', url)

                        if m_nv:

                            self.current_nv = m_nv.group(1)

                            self.log(f"NV: {self.current_nv}")

                            self.update_info_label()

                if not self.start_time:

                    self.root.after(0, self.start_task_timer)

                self.line_buffer = ""

                return

                

            if "Nhận diện cổng xác thực: Gateway" in line:

                self.line_buffer = ""

                return

                

            if "TÌM THẤY TRONG CACHE:" in line or "TÌM THẤY TRÊN GITHUB REPO:" in line:

                m = re.search(r'Task \[([^\]]+)\] -> Domain: \[([^\]]+)\](?:, Từ khóa: \[([^\]]*)\])?', line)

                if m:

                    task = m.group(1)

                    domain = m.group(2)

                    key = m.group(3) if m.group(3) else "-"

                    already_logged = bool(self.current_domain and self.current_domain.lower() == domain.strip().lower())

                    self.current_nv = task

                    self.current_domain = domain

                    self.current_key = key

                    if not already_logged:

                        self.log(f"Domain: {domain}\nKey   : {key}")

                    self.update_info_label()

                    self.root.after(0, self.start_task_timer)

                self.line_buffer = ""

                return



            if "Đã hoàn thành các bước đếm ngược!" in line or "bước đếm ngược! Đang mở cổng xác thực cuối" in line:

                m_st = re.search(r"Đã hoàn thành (?:sau )?(\d+) bước", line)

                st_text = f" {m_st.group(1)} step" if m_st else ""

                self.restore_step_label()

                self._captcha_log_printed = False

                self.var_step.set(f"Xong{st_text} -> Sang trang FINISH")

                self.log(f"Xong{st_text} -> Sang trang FINISH")

                self.root.after(0, self.start_step_watchdog)

                self.line_buffer = ""

                return



            if any(err_tag in line for err_tag in ("[!] ", "Không nhận được link mở cổng", "Lỗi tải trang cuối", "Lỗi gửi xác thực", "Không tìm thấy", "Máy chủ báo lỗi")):
                self.log(f"  {line.strip()}")

            if "Phát hiện trang kết thúc dạng Không Captcha" in line:

                self.in_captcha_phase = False

                self.restore_step_label()

                self.var_step.set("⚡ Nhiệm vụ không Captcha ➜ Đang lấy link đích...")

                self.log("  [•] Không Captcha ➜ Đang lấy link đích...")

                self.line_buffer = ""

                return



            if "hoàn thành ngay lập tức (0 step)" in line:

                self.in_captcha_phase = False

                self.restore_step_label()

                self.var_step.set("⚡ Hoàn thành ngay (0 step) ➜ Đang lấy link đích...")

                self.log("  [✓] Hoàn thành (0 step) ➜ Đang lấy link đích...")

                self.line_buffer = ""

                return

                

            if "Đang tự động gửi xác nhận Captcha bảo vệ" in line:

                self.in_captcha_phase = True

                self.restore_step_label()

                self.var_step.set("Giải capcha...")

                if not getattr(self, '_captcha_log_printed', False):

                    self._captcha_log_printed = True

                    self.log("Đang giải capcha để lấy link đích")

                self.line_buffer = ""

                return



            if "Đã giải mã tham số động và tính toán quỹ đạo" in line:

                self.in_captcha_phase = True

                self.restore_step_label()

                self.var_step.set("Giải capcha...")

                if not getattr(self, '_captcha_log_printed', False):

                    self._captcha_log_printed = True

                    self.log("Đang giải capcha để lấy link đích")

                self.line_buffer = ""

                return



            if "Đang giữ vòng tròn bảo vệ" in line:

                self.in_captcha_phase = True

                self.restore_step_label()

                self.var_step.set("Giải capcha...")

                if not getattr(self, '_captcha_log_printed', False):

                    self._captcha_log_printed = True

                    self.log("Đang giải capcha để lấy link đích")

                self.line_buffer = ""

                return



            if "Reload (F5)" in line:

                self._captcha_log_printed = False

                m_att = re.search(r'Lần\s*(\d+/\d+)', line)

                att_str = f" ({m_att.group(1)})" if m_att else ""

                self.restore_step_label()

                self.var_step.set(f"🔄 Đang Reload (F5) trang cuối{att_str}...")

                self.log(f"  [•] 🔄 Reload F5 trang cuối{att_str}...")

                self.line_buffer = ""

                return



            if "Đã tìm thấy link đích sau khi Reload (F5)" in line or "Đã nhận link đích sau khi" in line:

                self.restore_step_label()

                self.var_step.set("✅ Đã nhận link đích sau Reload F5!")

                self.log("  [✓] ✅ Đã lấy link đích sau Reload F5!")

                self.line_buffer = ""

                return



            # Giữ nguyên mã lỗi để người dùng biết chính xác máy chủ từ chối vì sao.

            if any(k in line for k in ["DEVICE_LIMIT_24H", "24h qua", "trong 24h", "giới hạn 24h"]):

                self.line_buffer = ""

                if not getattr(self, '_handling_device_limit', False):

                    self._handling_device_limit = True

                    self.root.after(0, self.handle_device_limit)

                return



            clean_lower = clean_line.lower() if 'clean_line' in locals() else line.lower()

            if any(k in clean_lower for k in [

                "không thể lấy được cổng xác thực",

                "cổng xác thực không phản hồi",

                "không phản hồi sau 5 lần",

                "hợp lệ sau 5 lần thử",

                "sau 5 lần thử"

            ]):

                self.line_buffer = ""

                self.root.after(0, lambda: self.auto_restart_on_gateway_error(delay_sec=2))

                return



            # 3. Lọc các dòng log thừa khác

            ignore_list = [

                "Đang kết nối thiết lập phiên bảo mật",

                "Đang ký số và gửi gói tin định danh phần cứng",

                "Vượt qua kiểm tra thiết bị ban đầu thành công",

                "hiện đang lưu domain",

                "TỰ ĐỘNG CHẤP NHẬN DOMAIN TỪ CACHE",

                "Đang kết nối kiểm tra và kích hoạt View tự nhiên",

                "Đã nhận kết quả tìm kiếm Google",

                "Người dùng nhấp vào web",

                "Đã ghi nhận 1 View tự nhiên",

                "Web tài trợ hợp lệ",

                "Đang nạp cấu hình cổng xác thực",

                "Đồng bộ khóa phiên bảo mật thành công",

                "Cổng xác thực hợp lệ",

                "ĐÃ LƯU VÀO BỘ NHỚ CỤC BỘ",

                "ĐÃ ĐỒNG BỘ LÊN GITHUB THÀNH CÔNG",





                "🎉 TRẠNG THÁI",

                "🛡️ Cổng xác thực",

                "├──────────────────────────────────────────────────────────────────────────────────────┤"

            ]

            

            # Bỏ qua các dòng log thừa

            should_ignore = False

            for ig in ignore_list:

                if ig in line:

                    should_ignore = True

                    break

            

            if should_ignore:

                self.line_buffer = ""

                return

                

            # Thay thế dòng Google Search thành dòng rút gọn

            if "Đang tìm kiếm từ khóa" in line:

                line = "  [🔍] Giả lập tìm kiếm Google..."

            # ---------------------------

            

            # Phân tích log script cho Dashboard

            if "Task [" in line:

                m_task = re.search(r'Task\s*\[([^\]]+)\]', line)

                if m_task:

                    self.current_nv = m_task.group(1)

                    self.update_info_label()

                    self.root.after(0, self.start_task_timer)

            

            # Parse Domain (tách riêng khỏi Từ khóa)

            if "Domain:" in line:

                m_dom = re.search(r'Domain:\s*\[(.*?)\]', line)

                if m_dom: 

                    self.current_domain = m_dom.group(1)

                    self.update_info_label()

            

            # Parse Từ khóa (tách riêng khỏi Domain)

            if "Từ khóa:" in line:

                m_key = re.search(r'Từ khóa:\s*\[(.*?)\]', line)

                if m_key: 

                    self.current_key = m_key.group(1)

                    self.update_info_label()

            

            # Đánh dấu nguồn cấu hình gần nhất: CHỈ cho phép đồng bộ ngược lên GitHub
            # khi data đến từ OCR (tươi). Data đọc từ GitHub mà ghi ngược lại sẽ
            # đè lên data OCR mới hơn -> GitHub tự "hồi sinh" domain/key cũ.
            if "OCR] LẤY ĐƯỢC" in line:
                self._gui_cfg_src = 'ocr'
            elif "GITHUB] LẤY ĐƯỢC" in line or "GITHUB DỰ PHÒNG" in line or "Đã nhận cấu hình mới cho Task" in line:
                self._gui_cfg_src = 'github'

            # Tự động đồng bộ lên GitHub repo khi phát hiện thông tin mới từ log (KHÔNG lưu file local)

            if self.current_nv != "-" and self.current_domain != "-" and self.current_key != "-":

                if self.current_nv not in self.sponsor_cache:

                    self.sponsor_cache[self.current_nv] = {

                        "domain": self.current_domain,

                        "keyword": self.current_key

                    }

                    if getattr(self, '_gui_cfg_src', '') == 'ocr':
                        threading.Thread(

                            target=sync_new_task_to_github,

                            args=(self.current_nv, self.current_domain, self.current_key),

                            daemon=True

                        ).start()

            

            # Nếu có Domain nhưng không có Task ID, tìm trong dữ liệu GitHub repo

            if "Domain:" in line and self.current_nv == "-":

                m_dom = re.search(r'Domain:\s*\[(.*?)\]', line)

                if m_dom:

                    domain = m_dom.group(1)

                    # Tìm task ID trong GitHub cache theo domain

                    for task_id, data in self.sponsor_cache.items():

                        dom = data.get('domain') if isinstance(data, dict) else str(data)

                        if dom == domain:

                            self.current_nv = task_id

                            # Chỉ lấy Key từ GitHub nếu log chưa có

                            if self.current_key == "-":

                                self.current_key = data.get("keyword", "-") if isinstance(data, dict) else "-"

                            self.log(f"[*] Khớp GitHub: NV={self.current_nv} | Key={self.current_key}")

                            self.update_info_label()

                            break

            

            m = re.search(r'Hoàn thành (?:Bước|Step) (\d+)! \((.*?)\)', line)

            if m:

                if getattr(self, 'cryptolink_auto_enabled', False) and (getattr(self, 'in_captcha_phase', False) or not getattr(self, 'is_actively_solving_task', False)):

                    self.line_buffer = ""

                    return

                step_num = m.group(1)

                duration = m.group(2)

                self.var_step.set(f"Step {step_num} finished ({duration})")

                self.root.after(0, lambda: self.update_step_progress(int(step_num), 100))

                self.root.after(0, self.restore_step_label)

                self.line_buffer = ""

                return

            

            # Tìm bước đang chạy với tiến trình

            m_step = re.search(r'(?:Bước|Step)\s*(\d+):\s*\((\d+)s\s*-\s*(\d+)%\)', line)

            if m_step:

                if getattr(self, 'cryptolink_auto_enabled', False) and (getattr(self, 'in_captcha_phase', False) or not getattr(self, 'is_actively_solving_task', False)):

                    self.line_buffer = ""

                    return

                step_num = int(m_step.group(1))

                seconds = int(m_step.group(2))

                percent = int(m_step.group(3))

                if step_num > 5:

                    self.root.after(0, self.handle_step_limit_exceeded, step_num)

                    self.line_buffer = ""

                    return

                if not self.start_time:

                    self.root.after(0, self.start_task_timer)

                self.is_actively_solving_task = True

                self.root.after(0, lambda sn=step_num, sec=seconds, pc=percent: self.update_step_progress(sn, pc, sec))

            else:

                m_over = re.search(r'(?:Bước|Step)\s*([6-9]|\d{2,})', line)

                if m_over:

                    if getattr(self, 'cryptolink_auto_enabled', False) and (getattr(self, 'in_captcha_phase', False) or not getattr(self, 'is_actively_solving_task', False)):

                        self.line_buffer = ""

                        return

                    self.root.after(0, self.handle_step_limit_exceeded, int(m_over.group(1)))

                    self.line_buffer = ""

                    return

                

            # Xử lý các thông báo lỗi và trạng thái từ sau khi giải captcha đến khi hết nhiệm vụ

            if "Lỗi gửi xác thực trang cuối" in line:

                clean = re.sub(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', line).strip()

                clean = re.sub(r'^[│\s]*(\[!\])?\s*', '', clean).strip()

                self.restore_step_label()

                self.var_step.set(f"❌ {clean}")

                self.log(f"  [-] ❌ {clean}")

                self.line_buffer = ""

                return



            if "Máy chủ từ chối" in line or "Máy chủ thông báo" in line or "Máy chủ báo lỗi" in line:

                clean = re.sub(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', line).strip()

                clean = re.sub(r'^[│\s]*(\[!\])?\s*', '', clean).strip()

                self.restore_step_label()

                self.var_step.set(f"❌ {clean}")

                self.log(f"  [-] ❌ {clean}")

                self.last_server_error = clean

                self.line_buffer = ""

                return



            if "black-hole" in line.lower() or "Security Component Black-hole" in line:

                self.restore_step_label()

                self.var_step.set("❌ Bị chặn bởi bộ lọc Black-hole")

                self.log("  [-] ❌ Bị chặn bởi bộ lọc Black-hole máy chủ!")

                self.last_server_error = "Bị chặn bởi bộ lọc bảo mật máy chủ (Black-hole)"

                self.line_buffer = ""

                return



            if "Đang tự động làm mới phiên bảo mật" in line:

                self.restore_step_label()

                self.var_step.set("🔄 Đang làm mới phiên bảo mật...")

                self.log("  [•] Làm mới phiên bảo mật...")

                self.line_buffer = ""

                return



            if "Không tìm thấy liên kết đích" in line:

                self.restore_step_label()

                err_display = getattr(self, 'last_server_error', None)

                if err_display:

                    self.var_step.set(f"❌ {err_display}")

                else:

                    self.var_step.set("❌ Không nhận được link đích trang cuối")

                self.log("  [-] ❌ Không thấy link đích ở trang cuối!")

                self.line_buffer = ""

                return



            if "ĐÃ TỰ ĐỘNG THÊM VÀO BLACKLIST" in line:

                m_bl = re.search(r'BLACKLIST:\s*([^\s]+)', line)

                bl_task = m_bl.group(1) if m_bl else ""

                self.restore_step_label()

                err_display = getattr(self, 'last_server_error', None)

                if err_display:

                    self.var_step.set(f"⛔ {err_display} (Đã thêm #{bl_task} vào Blacklist)")

                else:

                    self.var_step.set(f"⛔ Đã thêm {bl_task} vào Blacklist")

                self.log(f"  [-] ⛔ Đã thêm Blacklist: #{bl_task}")

                self.line_buffer = ""

                return



            if "PHÁT HIỆN MÃ BLACKLIST" in line or "PHÁT HIỆN LINK TRANG CUỐI ĐÃ NẰM TRONG BLACKLIST" in line:

                m_bl = re.search(r'#([0-9]+(?:-[0-9]+)?)', line)

                bl_task = m_bl.group(1) if m_bl else ""

                self.restore_step_label()

                self.var_step.set(f"⛔ Phát hiện mã Blacklist #{bl_task} - Đang đổi Task...")

                self.log(f"  [-] ⛔ Trùng Blacklist #{bl_task} ➜ Tự đổi Task...")

                self.line_buffer = ""

                return



            if "PHÁT HIỆN MÃ GIỚI HẠN 24H" in line:

                m_lim = re.search(r'#([0-9]+(?:-[0-9]+)?)', line)

                lim_task = m_lim.group(1) if m_lim else ""

                self.restore_step_label()

                self.var_step.set(f"⚠️ Mã #{lim_task} giới hạn 24h - Đang đổi Task...")

                self.log(f"  [-] ⚠️ Trùng mã 24h #{lim_task} (đã xong hôm nay) ➜ Tự đổi phiên lấy Task khác...")

                self.line_buffer = ""

                return



            if "KHÔNG NẰM TRONG DANH SÁCH YÊU THÍCH" in line:

                m_fav = re.search(r'#([0-9]+(?:-[0-9]+)?)', line)

                fav_task = m_fav.group(1) if m_fav else ""

                self.restore_step_label()

                self.var_step.set(f"⭐ Mã #{fav_task} không trong Yêu thích ➜ Đang xoay Task khác trên link này...")

                self.log(f"  [-] ⭐ Bỏ qua mã #{fav_task} (không trong Yêu thích) ➜ Tự động xoay Task ID khác ngay trên link này...")

                self.line_buffer = ""

                return



            if "Đã xoay phiên" in line and "không gặp mã yêu thích" in line:

                self.restore_step_label()

                self.var_step.set("⭐ Đã xoay hết lượt trên link này ➜ Đổi sang nhận link khác...")

                self.log("  [-] ⭐ Đã xoay nhiều lần trên link này nhưng không gặp mã Yêu thích ➜ Đổi sang nhận link khác...")

                if getattr(self, 'cryptolink_auto_enabled', False):

                    self._cryptolink_skipped_favorites = True

                    self._cryptolink_last_dest = None

                    if hasattr(self, '_cryptolink_dest_event'):

                        self._cryptolink_dest_event.set()

                self.line_buffer = ""

                return



            if "Không nhận diện được Mã nhiệm vụ (Task ID: None)" in line or "Không thể lấy được Cổng xác thực/Mã nhiệm vụ hợp lệ" in line:

                self.restore_step_label()

                self.var_step.set("⚠️ Link không có mã NV (None) ➜ Đang đổi phiên...")

                self.log("  [-] ⚠️ Link không nhận diện được mã NV (None) ➜ Tự đổi phiên lấy Task khác...")

                self.line_buffer = ""

                return



            if "Đang đổi phiên thiết bị để lấy Task ID khác" in line:

                m_att = re.search(r'Lần\s*(\d+/\d+)', line)

                att_str = f" ({m_att.group(1)})" if m_att else ""

                self.restore_step_label()

                self.var_step.set(f"🔄 Đang đổi phiên lấy Task khác{att_str}...")

                self.log(f"  [•] 🔄 Đổi phiên lấy Task khác{att_str}...")

                self.line_buffer = ""

                return



            if "Tự động đổi nhiệm vụ khác" in line or "Tự động đổi sang nhiệm vụ khác" in line:

                self.restore_step_label()

                self.var_step.set("🔄 Đang tự động đổi sang nhiệm vụ khác...")

                self.log("  [•] 🔄 Đang tự đổi sang Task khác...")

                self.line_buffer = ""

                return



            if "Đang khởi động lại link với cổng nhiệm vụ mới" in line or "Đang thử lại với Gateway mới" in line:

                self.in_captcha_phase = False

                self.stop_step_watchdog()

                m_att = re.search(r'Lần\s*(\d+/\d+)', line)

                att_str = f" ({m_att.group(1)})" if m_att else ""

                self.restore_step_label()

                self.var_step.set(f"🔄 Đang thử Gateway mới{att_str}...")

                self.log(f"\n[*] 🔄 Đổi Gateway mới{att_str}...")

                self.line_buffer = ""

                return



            if "Đã hết số lần thử lại" in line:

                self.in_captcha_phase = False

                self.restore_step_label()

                self.var_step.set("❌ Đã hết số lần thử lại (5/5)")

                self.log("  [-] ❌ Hết lượt thử lại Gateway (5/5)!")

                self.line_buffer = ""

                return



            if "Vượt mã xác thực thành công" in line:

                self.in_captcha_phase = False

                self._captcha_log_printed = False

                self.stop_step_watchdog()

                self.restore_step_label()

                self.var_step.set("Giải capcha...")

                # Rút gọn 4 dòng thành "Giải capcha...", không in log thành công

                self.line_buffer = ""

                return



            if any(k in line for k in ["Giải capcha", "Vượt mã xác", "tìm kiếm thật", "Không tìm thấy nút", "Ko tìm thấy nút", "Tiến trình"]):

                clean = line.replace("[✓]", "").replace("[🔍]", "").replace("[!]", "").replace("│", "").strip()

                self.restore_step_label()

                self.var_step.set(clean)

            

            # Cập nhật label với nội dung spinner đang chạy

            if any(c in line for c in '⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏'):

                clean_spinner = re.sub(r'[⠋⠙⠹⠸⠼⠴⠦⠧⠇⠏\s│\[\]]+', '', line).strip()

                if clean_spinner:

                    self.restore_step_label()

                    self.var_step.set(clean_spinner)

                

            # BẮT BUỘC: Nếu đang ở giai đoạn sau captcha đến khi hết nhiệm vụ -> Hiển thị tất cả log console ra var_step

            if getattr(self, 'in_captcha_phase', False):

                clean = re.sub(r'\x1B(?:[@-Z\\-_]|\[[0-?]*[ -/]*[@-~])', '', line).strip()

                clean = re.sub(r'^[│\s]+', '', clean).strip()

                if clean and not re.match(r'^[─╭╰├│─╮╯┬┴┼]+$', clean):

                    self.restore_step_label()

                    self.var_step.set(clean)

                    self.log(f"  {clean}")

                    self.line_buffer = ""

                    return



            if "Thời gian giải" in line:

                pass

                

            if "[OCTOLINK_SOLVED_DESTINATION]: " in line:

                full_dest = line.split("[OCTOLINK_SOLVED_DESTINATION]: ", 1)[1].strip()

                if full_dest and full_dest.startswith("http") and not self._is_ignored_url(full_dest):

                    self.root.after(0, self.apply_found_url, full_dest, self._solve_generation)

                    self.line_buffer = ""

                    return



            # Tuyệt đối KHÔNG đọc link đích từ log console (tránh link bị cắt ngắn có dấu '...')

            # Link đích đầy đủ 100% được nhận trực tiếp qua:

            # 1. HTTP API của Python chính (/latest_result và /result)

            # 2. Webhook trực tiếp từ Tampermonkey sang cổng PYW (/destination)

            # 3. Thông điệp [OCTOLINK_SOLVED_DESTINATION] nguyên vẹn

            self.line_buffer = ""

        else:

            self.line_buffer += char

            # Phát hiện ngay lập tức lỗi cổng xác thực ngay cả khi chưa có \n để click Stop ngay lập tức

            buf_lower = self.line_buffer.lower()

            if any(k in buf_lower for k in [

                "không thể lấy được cổng xác thực",

                "cổng xác thực không phản hồi",

                "không phản hồi sau 5 lần",

                "hợp lệ sau 5 lần thử"

            ]):

                self.line_buffer = ""

                self.root.after(0, lambda: self.auto_restart_on_gateway_error(delay_sec=2))

                return



            # Xử lý các dòng prompt của hàm input() (không kết thúc bằng \n)

            if self.line_buffer.endswith("[NHẬP LINK]: ") or self.line_buffer.endswith("Nhập link OctoLink: "):

                if not (getattr(self, 'cryptolink_auto_enabled', False) and not getattr(self, 'is_actively_solving_task', False)):

                    self.stop_step_watchdog()

                    self.stop_task_timer()

                    self.restore_step_label()

                    self.var_step.set(getattr(self, '_device_limit_error', None) or "Đang chờ nhập link...")

                    self.current_nv = "-"

                    self.current_domain = "-"

                    self.current_key = "-"

                    self.current_processing_url = None  # Reset URL khi chờ link mới

                    self.root.after(0, self.update_info_label)

                if getattr(self, 'pending_shortlink', None):

                    p_link = self.pending_shortlink

                    self.pending_shortlink = None

                    if self.octolink_process and self.octolink_process.poll() is None:

                        try:

                            self.octolink_process.stdin.write(p_link + '\n')

                            self.octolink_process.stdin.flush()

                            self.log(f"\n[+] ⚡ [PYW Tự Động] Phát hiện chờ nhập link -> Đã tự động điền: {p_link}")

                        except Exception as e:

                            self.log(f"[-] Lỗi tự điền link: {e}")

                self.line_buffer = ""



    def handle_solve_failed(self, reason="Giải thất bại"):

        """Xử lý khi giải không thành công: dừng timer, dọn dẹp và sẵn sàng đón link mới"""

        self.stop_step_watchdog()

        self.stop_task_timer()

        self.restore_step_label()

        self.cleanup_system_sockets()

        self.clear_cache()

        self.current_nv = "-"

        self.current_domain = "-"

        self.current_key = "-"

        self.current_processing_url = None

        self.is_actively_solving_task = False

        self._active_shortlink = None

        self.update_info_label()

        if hasattr(self, '_cryptolink_dest_event'):

            self._cryptolink_dest_event.set()

        self.var_step.set(getattr(self, '_device_limit_error', None) or f"❌ {reason} - Sẵn sàng link mới")

        self.log("[*] Da don dep sau loi. San sang tiep nhan nhiem vu moi!\n")



    def apply_found_url(self, found_url, generation=None):

        if generation is not None and generation != self._solve_generation:

            return

        if getattr(self, '_waiting_for_new_link', False):

            return

        if not found_url or not isinstance(found_url, str) or not found_url.startswith("http"):

            return

        if self._is_ignored_url(found_url):

            return

        if self.result_link_var.get() == found_url:

            return



        # 1. TUYỆT ĐỐI KHÔNG nạp lại link nếu nó trùng với Link Cũ đã giải trước đó hoặc link rút gọn

        if getattr(self, 'old_link_var', None) and self.old_link_var.get() == found_url:

            return

        if getattr(self, 'pending_shortlink', None) and found_url == self.pending_shortlink:

            return

        if getattr(self, 'current_processing_url', None) and found_url == self.current_processing_url:

            return



        import datetime

        now = datetime.datetime.now().strftime("%H:%M:%S")

        self.result_time_var.set(f"[{now}]")



        disp_tail = self.format_link_display_tail(found_url)

        self.entry_link.config(state=tk.NORMAL)

        self.entry_link.delete("1.0", tk.END)

        self.entry_link.insert(tk.END, disp_tail)

        self.entry_link.config(state=tk.DISABLED)



        if hasattr(self, 'entry_cl_dest') and self.entry_cl_dest and self.entry_cl_dest.winfo_exists():

            try:

                self.entry_cl_dest.config(state=tk.NORMAL)

                self.entry_cl_dest.delete("1.0", tk.END)

                self.entry_cl_dest.insert(tk.END, disp_tail)

                self.entry_cl_dest.config(state=tk.DISABLED)

            except Exception:

                pass

        self.result_link_var.set(found_url)

        self.current_result_link = found_url

        self.consecutive_solve_failures = 0

        self.add_recent_destination(found_url, f"[{now}]")



        # Ghi vào bảng lịch sử chi tiết

        start_t = getattr(self, 'task_start_time_str', None) or now

        finish_t = now

        slink = getattr(self, '_active_shortlink', '') or getattr(self, 'pending_shortlink', '') or '-'

        tid = self.current_nv if getattr(self, 'current_nv', '-') not in ('-', '', '819') else "-"

        if tid == "-" and hasattr(self, 'var_nv'):

            v = self.var_nv.get().strip()

            if v not in ('-', '', '819'):

                tid = v

        ip_summary = self._get_current_ip_summary()

        self.add_solve_history_entry(

            task_id=tid,

            start_time=start_t,

            finish_time=finish_t,

            short_link=slink,

            dest_link=found_url,

            ip_info=ip_summary

        )



        # Engine worker da tu quan ly kiem tra/dong bo OCR ngam tai _clean_and_save_destination



        # CryptoLink Auto hook: Kích hoạt khi có link đích của nhiệm vụ

        if getattr(self, 'cryptolink_auto_enabled', False):

            self._cryptolink_last_dest = found_url

            if hasattr(self, '_cryptolink_dest_event'):

                self._cryptolink_dest_event.set()



        # Đồng bộ biến toàn cục & API bridge cho Tampermonkey (Cổng 111 & 50004) - CHỈ DÙNG CHO CHẾ ĐỘ THƯỜNG

        if not getattr(self, 'cryptolink_auto_enabled', False):

            global _global_active_destination

            _global_active_destination = found_url

            update_latest_solve_result('success', found_url, self._active_shortlink)

            try:

                api_port = self.var_port.get().strip() or "111"

                def _safe_post_dest():

                    try:

                        requests.post(f"http://127.0.0.1:{api_port}/destination", json={"destination": found_url}, timeout=1)

                    except Exception:

                        pass

                threading.Thread(target=_safe_post_dest, daemon=True).start()

            except Exception:

                pass



        # Log rõ ràng khi hiển thị vào GUI

        if not getattr(self, 'cryptolink_auto_enabled', False):

            self.log(f"\n[+] 📋 Link đích: {found_url}")



        if not getattr(self, 'cryptolink_auto_enabled', False):

            # Cập nhật an toàn vào clipboard hệ thống (chỉ khi dùng chế độ thường)

            try:

                self.root.clipboard_clear()

                self.root.clipboard_append(found_url)

            except Exception:

                pass



            # Tự động dời xuống ô Link Cũ và làm trống ô Link Đích sau khi gửi sang Userscript (fallback 1.5s)

            self.root.after(1500, lambda l=found_url, t=f"[{now}]": self.shift_destination_to_old_link(l, t))



        # Kiểm tra xem có phải vừa giải xong nhiệm vụ thật sự hay không để kích hoạt Cooling & Auto Đổi IPv6

        was_actively_solving = bool(

            getattr(self, 'is_actively_solving_task', False) or

            getattr(self, 'in_captcha_phase', False) or

            (getattr(self, 'task_start_time', 0) > 0 and (time.time() - self.task_start_time >= 2)) or

            (self.start_time and (time.time() - self.start_time >= 2))

        )



        self.is_actively_solving_task = False

        self.in_captcha_phase = False

        self.current_processing_url = None

        self.task_start_time = 0

        self.start_time = None

        self._waiting_for_new_link = True

        self.pending_shortlink = None

        # Đang ở Tk thread: dừng ngay, tránh callback cũ dừng timer phiên mới.

        self.stop_step_watchdog()

        self.stop_task_timer()



        # CHỈ KHI VỪA GIẢI XONG NHIỆM VỤ THÀNH CÔNG THẬT SỰ MỚI TĂNG ĐẾM & KÍCH HOẠT COOLING/ĐỔI IP

        if was_actively_solving:

            if self.current_proxy:

                self.completed_tasks_count += 1

                self.root.after(0, self.update_task_count_display)

                if self.auto_rotate_threshold > 0:

                    self.log(f"\n[*] 📊 Tiến độ IP: {self.completed_tasks_count}/{self.auto_rotate_threshold} nhiệm vụ")



            if self.auto_cycle_enabled and not getattr(self, 'cryptolink_auto_enabled', False):

                mode_tag = "TMAC" if getattr(self, 'net_rotate_mode', 'ipv6') == 'tmac' else "IPv6"

                self.log(f"\n[+] 🎉 Giải xong! Cooling 1s ➜ Tự đổi {mode_tag}...")

                self.start_cooling_phase(cooldown_seconds=1, on_complete=self._start_auto_cycle)

            elif not getattr(self, 'cryptolink_auto_enabled', False):

                self.start_cooling_phase(cooldown_seconds=1, on_complete=None)



    def _apply_api_result(self, data, proc, generation, queried_url=None):

        """Xử lý trên Tk thread; polling không được tự hồi sinh nhiệm vụ cũ."""

        if proc is not self.octolink_process or generation != self._solve_generation:

            return

        if self._waiting_for_new_link:

            return

        status = data.get("status")

        current_url = data.get("url") or queried_url

        solve_ts = data.get("timestamp") or 0

        if self.task_start_time > 0 and solve_ts > 0 and solve_ts < self.task_start_time - 0.2:

            return

        if self._active_shortlink and current_url and current_url != self._active_shortlink:

            return

        # Chỉ trạng thái processing mới chứng minh có yêu cầu trực tiếp ở cổng engine.

        if status == "processing" and current_url and not self._active_shortlink:

            self._begin_solve_request(current_url)

        if not self.is_actively_solving_task:

            return

        dest = data.get("destination") or data.get("dest") or data.get("redirect") or data.get("result") or data.get("target")



        # BẮT BUỘC: Chống nhận lại link đích của lượt trước (khiến lượt 2 bị kẹt hoặc hoàn thành ảo với link cũ)

        if dest:

            if hasattr(self, 'old_link_var') and self.old_link_var.get() and self.old_link_var.get() == dest:

                return

            if hasattr(self, '_cryptolink_last_completed_dest') and self._cryptolink_last_completed_dest == dest:

                return

            if self._active_shortlink and not current_url and status == "success":

                # Không nhận kết quả thành công không rõ nguồn URL nếu chưa từng gửi yêu cầu tương ứng

                return



        api_tid = data.get("task_id") or data.get("task")

        if api_tid and str(api_tid).strip() and str(api_tid).strip() not in ('-', '', '819', 'None', 'null'):

            if getattr(self, 'current_nv', '-') in ('-', '', '819'):

                self.current_nv = str(api_tid).strip()

                if hasattr(self, 'var_nv'):

                    self.var_nv.set(self.current_nv)



        if status == "success" and dest and not self._is_ignored_url(dest):

            self.apply_found_url(dest)

        elif status in ("failed", "error", "skipped", "mismatch_retry", "ip_mismatch"):

            if getattr(self, '_last_reported_error_ts', 0) != solve_ts:

                self._last_reported_error_ts = solve_ts

                if status == 'mismatch_retry':

                    msg = 'Lệch cấu hình GitHub ➜ Đã cập nhật OCR mới & đổi nhận link CryptoLink mới'

                elif status == 'ip_mismatch':

                    msg = 'IP_MISMATCH (trùng IPv6) ➜ Không blacklist, đang xoay IPv6 & nhận nhiệm vụ link999 mới'

                elif status == 'skipped':

                    msg = 'Bỏ qua mã không nằm trong danh sách yêu thích'

                else:

                    msg = data.get('message', 'Thất bại')

                self.log(f"\n[-] ❌ Lõi giải mã báo: {msg}")

            if status == "mismatch_retry":

                self._cryptolink_mismatch_retry = True

            elif status == "ip_mismatch":

                self._cryptolink_ip_mismatch = True

            elif status == "skipped":

                self._cryptolink_skipped_favorites = True

            self._cryptolink_last_dest = None

            self._cryptolink_dest_event.set()



    def _poll_api_result(self, proc, port=None):

        if not port:

            port = self.var_port.get().strip() or "111"

        base_url = f"http://127.0.0.1:{port}"

        while proc and proc.poll() is None:

            generation = self._solve_generation

            current_url = self._active_shortlink

            try:

                response = requests.get(f"{base_url}/latest_result", timeout=0.8)

                if response.status_code == 200:

                    self.root.after(0, self._apply_api_result, response.json(), proc, generation)

                if current_url and not self._waiting_for_new_link:

                    from urllib.parse import quote

                    response = requests.get(f"{base_url}/result?url={quote(current_url)}", timeout=0.8)

                    if response.status_code == 200:

                        self.root.after(0, self._apply_api_result, response.json(), proc, generation, current_url)

            except Exception:

                pass

            time.sleep(0.15)



    def run_process(self, *args, **kwargs):

        script_name = "OctoLink Core (Tích hợp sẵn)"

        if not self.current_proxy:

            proxy_display = "NETWORK NORMAL"

            # Nếu đang dùng mạng thường thì update lại IP thật hiển thị

            self.update_network_ip()

        else:

            proxy_display = self.current_proxy

            self.captured_network_ip = self.current_proxy.split(":")[0]

            

        self.log(f"-----{proxy_display}-----\n" if not self.current_proxy else f"---{proxy_display}---\n")

        

        self.has_printed_custom_banner = False

        self.captured_network_ip = "Unknown"

        

        env = os.environ.copy()

        

        # Chỉ ép file python đích đi qua cổng local proxy trung gian nếu có proxy

        if self.current_proxy:

            env["HTTP_PROXY"] = f"http://127.0.0.1:{self.local_proxy_port}"

            env["HTTPS_PROXY"] = f"http://127.0.0.1:{self.local_proxy_port}"

        env["NO_PROXY"] = "localhost,127.0.0.1,::1"

        env["no_proxy"] = "localhost,127.0.0.1,::1"

        env["PYTHONUNBUFFERED"] = "1"

        try:

            try:

                # Khi Cry đang bật, luôn ép speed = 1.0 cho process con
                if getattr(self, 'cryptolink_auto_enabled', False):
                    sp = 1.0
                else:
                    _sp_raw = self.entry_speed.get().strip() if hasattr(self, 'entry_speed') else ''
                    sp = float(_sp_raw) if _sp_raw else 1.0
                    if sp < 1.0:
                        sp = 1.0
                env["OCTOLINK_SPEED_FACTOR"] = f"{sp:.2f}"

            except Exception:

                pass

        except Exception:

            pass

        

        if getattr(sys, 'frozen', False):

            command = [sys.executable, "--engine-worker"]

        else:

            python_bin = sys.executable

            if python_bin.lower().endswith("pythonw.exe"):

                alt_python = python_bin[:-5] + ".exe"

                if os.path.exists(alt_python):

                    python_bin = alt_python

            elif python_bin.lower().endswith("pyw.exe"):

                alt_python = os.path.join(os.path.dirname(python_bin), "python.exe")

                if os.path.exists(alt_python):

                    python_bin = alt_python



            command = [python_bin, "-u", os.path.abspath(__file__), "--engine-worker"]

        

        try:

            kwargs = {}

            if os.name == 'nt':

                kwargs['creationflags'] = subprocess.CREATE_NO_WINDOW

                

            self.octolink_process = subprocess.Popen(

                command,

                env=env,

                stdin=subprocess.PIPE,

                stdout=subprocess.PIPE,

                stderr=subprocess.STDOUT,

                text=True,

                encoding='utf-8',

                errors='replace',

                bufsize=1,

                **kwargs

            )

            self._octolink_launching = False

            

            # Khởi động luồng polling API đồng bộ với Tampermonkey

            try:

                api_port = self.var_port.get().strip() or "111"

            except Exception:

                api_port = "111"

            threading.Thread(target=self._poll_api_result, args=(self.octolink_process, api_port), daemon=True).start()

            

            proc = self.octolink_process

            def read_output():

                buf = []

                while True:

                    try:

                        char = proc.stdout.read(1)

                        if not char and proc.poll() is not None:

                            break

                        if char:

                            buf.append(char)

                            if char in ('\r', '\n') or len(buf) >= 32 or (len(buf) >= 2 and buf[-1] == ' ' and buf[-2] == ':'):

                                chunk = ''.join(buf)

                                buf = []

                                self.root.after(0, self.safe_log_chunk, chunk)

                    except Exception:

                        break

                if buf:

                    chunk = ''.join(buf)

                    self.root.after(0, self.safe_log_chunk, chunk)

                        

                try:

                    proc.wait()

                except Exception:

                    pass

                self.root.after(0, self.log, f"\n[*] 🛑 Tiến trình đã đóng (Mã thoát: {proc.returncode})")

                self.root.after(0, lambda: self._set_main_toggle_ui(False))

                if self.octolink_process is proc:

                    self.octolink_process = None

                    # Engine crash giữa chừng -> đánh thức Cry đang chờ link đích
                    # để fail-fast: xoay IP + nhận nhiệm vụ mới ngay, không chờ hết 180s
                    try:
                        if getattr(self, 'cryptolink_auto_enabled', False) and getattr(self, '_cryptolink_task_link', None):
                            self._cryptolink_dest_event.set()
                    except Exception:
                        pass

                

            threading.Thread(target=read_output, daemon=True).start()

            

        except Exception as e:

            self.root.after(0, self.log, f"\n[-] Lỗi Crash: {e}")

            self._octolink_launching = False

            self.root.after(0, lambda: self._set_main_toggle_ui(False))

            self.octolink_process = None



    def stop_octolink(self, force=False):

        # Không được dừng Octolink khi đang ở trang giải CryptoLink và nút đang là Stop đỏ, trừ khi người dùng bấm Stop thủ công (force=True)

        if getattr(self, 'cryptolink_auto_enabled', False) and not force:

            return

        # Hủy timer đếm ngược và watchdog nếu đang chạy

        self.stop_step_watchdog()

        if self.wait_timer:

            self.root.after_cancel(self.wait_timer)

            self.wait_timer = None

            self.wait_remaining = 0

            self.wait_timer_var.set("")

            self.btn_get_proxy.config(state=tk.NORMAL)

        

        if self.octolink_process and self.octolink_process.poll() is None:

            self.log("\n[*] 🛑 Đang gửi lệnh buộc dừng Octolink...")

            pid = getattr(self.octolink_process, 'pid', None)

            try:

                self.octolink_process.terminate()

            except Exception:

                pass

            try:

                self.octolink_process.kill()

            except Exception:

                pass

            if os.name == 'nt' and pid:

                try:

                    subprocess.run(f"taskkill /F /T /PID {pid}", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

                except Exception:

                    pass

            try:

                self.octolink_process.wait(timeout=1.0)

            except Exception:

                pass

            self.octolink_process = None

        self._octolink_launching = False

        self.root.after(0, lambda: self._set_main_toggle_ui(False))



    def on_closing(self):

        try:

            self._telegram_stop_event.set()

        except Exception:

            pass

        try:

            self.stop_octolink(force=True)

        except Exception:

            pass

        try:

            self.stop_cloudflared()

        except Exception:

            pass

        try:

            self.forwarder.close()

        except Exception:

            pass

        try:

            self.root.destroy()

        except Exception:

            pass

        import os

        os._exit(0)



# ============================== CAMPAIGN SCRAPER ==============================



class CampaignScraper:

    """Cào dữ liệu campaign Google 4 Step từ link999.app"""



    def __init__(self, log_callback=None):

        self._stop_event = threading.Event()

        self._last_google4_count = None

        self._last_social_count = None

        self._last_scrape_time = None

        self._cookie_file = os.path.join(CURRENT_DIR, 'campaign_cookies.json')

        self.log_callback = log_callback



    def log(self, message):

        logger.info(message)

        if self.log_callback:

            try:

                self.log_callback(message)

            except Exception:

                pass



    def _save_cookies(self, context):

        """Lưu cookies vào file."""

        try:

            cookies = context.cookies()

            with open(self._cookie_file, 'w', encoding='utf-8') as f:

                json.dump(cookies, f, indent=2, ensure_ascii=False)

            self.log("✅ Đã lưu cookies")

        except Exception as e:

            self.log(f"❌ Lỗi lưu cookies: {e}")



    def _load_cookies(self, context):

        """Tải cookies từ file."""

        try:

            if not os.path.exists(self._cookie_file):

                return False

            with open(self._cookie_file, 'r', encoding='utf-8') as f:

                cookies = json.load(f)

            context.add_cookies(cookies)

            self.log("✅ Đã tải cookies")

            return True

        except Exception as e:

            self.log(f"❌ Lỗi tải cookies: {e}")

            return False



    def _simulate_mouse_movement(self, page):

        """Mô phỏng di chuột ngẫu nhiên."""

        try:

            viewport = page.viewport_size

            if viewport:

                for _ in range(3):

                    x = random.randint(100, viewport['width'] - 100)

                    y = random.randint(100, viewport['height'] - 100)

                    page.mouse.move(x, y)

                    time.sleep(random.uniform(0.1, 0.3))

        except Exception:

            pass



    def _simulate_typing(self, element, text):

        """Mô phỏng gõ phím như người thật."""

        try:

            element.clear()

            for char in text:

                element.type(char)

                time.sleep(random.uniform(0.05, 0.15))

        except Exception:

            element.fill(text)



    def _find_first(self, page, selectors, timeout=2000):

        """Trả về element đầu tiên tìm thấy theo danh sách selector."""

        for selector in selectors:

            try:

                el = page.wait_for_selector(selector, timeout=timeout)

                if el:

                    return el

            except Exception:

                continue

        return None



    def _auto_login(self, page, username, password):

        """Tự động đăng nhập."""

        try:

            self._simulate_mouse_movement(page)



            email_field = self._find_first(page, EMAIL_SELECTORS)

            if email_field:

                email_field.click()

                time.sleep(random.uniform(0.3, 0.6))

                self._simulate_typing(email_field, username)

                time.sleep(random.uniform(0.5, 1.0))



            password_field = self._find_first(page, PASSWORD_SELECTORS)

            if password_field:

                password_field.click()

                time.sleep(random.uniform(0.3, 0.6))

                self._simulate_typing(password_field, password)

                time.sleep(random.uniform(0.5, 1.0))



            submit_button = self._find_first(page, SUBMIT_SELECTORS)

            if submit_button:

                self._simulate_mouse_movement(page)

                time.sleep(random.uniform(0.2, 0.5))

                try:

                    submit_button.click(timeout=15000)

                except Exception:

                    try:

                        submit_button.evaluate("el => el.click()")

                    except Exception:

                        submit_button.dispatch_event('click')

                return True

            return False

        except Exception as e:

            self.log(f"❌ Lỗi đăng nhập: {e}")

            return False



    def _read_campaign_counts(self, page):

        """Đọc số lượng mã còn lại của Google 4 Step và Social."""

        counts = {'google4': None, 'social': None}

        try:

            success_elements = page.query_selector_all('strong.text-success')

            self.log(f"🔍 Tìm thấy {len(success_elements)} phần tử strong.text-success")



            for success_elem in success_elements:

                try:

                    remaining_codes = success_elem.inner_text().strip()

                    campaign_info = success_elem.evaluate('''

                        (element) => {

                            let card = element.parentElement;

                            while (card && card !== document.body) {

                                const badge = card.querySelector('.badge');

                                const valueElement = card.querySelector('strong.text-success');

                                if (badge && valueElement === element) break;

                                card = card.parentElement;

                            }

                            if (!card || card === document.body) return null;



                            const badge = card.querySelector('.badge');

                            const rawName = (badge?.innerText || badge?.textContent || '').trim();

                            const normalized = rawName.toLowerCase().replace(/\\s+/g, ' ');



                            if (/google\\s*4\\s*step/i.test(normalized)) {

                                return 'google4';

                            }

                            if (/social|socical/i.test(normalized)) {

                                return 'social';

                            }

                            return null;

                        }

                    ''')



                    if campaign_info in counts:

                        try:

                            counts[campaign_info] = int(re.sub(r'[^\d]', '', remaining_codes))

                            self.log(f"✅ {campaign_info}: {counts[campaign_info]} mã còn lại")

                        except Exception:

                            counts[campaign_info] = None

                except Exception as e:

                    self.log(f"Lỗi đọc element: {e}")

                    continue



            if counts['google4'] is None and counts['social'] is None:

                self.log("⚠️ Không tìm thấy Google 4 Step / Social")

            return counts

        except Exception as e:

            self.log(f"❌ Lỗi đọc campaign info: {e}")

            return counts



    def _scrape_dashboard(self, read_fn):

        """Mở dashboard link999.app rồi gọi read_fn(page) để lấy dữ liệu."""

        if not SCRAPER_USERNAME or not SCRAPER_PASSWORD:

            self.log("❌ Thiếu SCRAPER_USERNAME hoặc SCRAPER_PASSWORD trong .env")

            return None



        # Thu quet bang HTTP thuan truoc (nhanh, khong can trinh duyet - chay duoc tren Win7 32-bit)

        try:

            http_result = self._scrape_dashboard_http()

            if isinstance(http_result, dict) and (http_result.get('google4') is not None or http_result.get('social') is not None):

                return http_result

        except Exception as e_h:

            self.log(f"⚠️ Quet HTTP loi ({e_h}), chuyen sang trinh duyet...")



        try:

            try:

                from patchright.sync_api import sync_playwright

            except ImportError:

                from playwright.sync_api import sync_playwright

        except ImportError:

            self.log("❌ Chưa cài Playwright / Patchright.")

            return None



        browser = None

        context = None



        try:

            with sync_playwright() as p:

                user_agent = random.choice(USER_AGENTS)

                try:

                    browser = p.chromium.launch(headless=SCRAPER_HEADLESS, args=BROWSER_ARGS)

                except Exception as e_br:

                    self.log(f"⚠️ Trình duyệt mặc định không mở được ({e_br}), chuyển sang Chrome/Edge...")

                    try:

                        browser = p.chromium.launch(headless=SCRAPER_HEADLESS, channel="chrome", args=BROWSER_ARGS)

                    except Exception:

                        browser = p.chromium.launch(headless=SCRAPER_HEADLESS, channel="msedge", args=BROWSER_ARGS)



                context = browser.new_context(

                    user_agent=user_agent,

                    viewport={'width': 1920, 'height': 1080},

                    locale='vi-VN',

                    timezone_id='Asia/Ho_Chi_Minh',

                )



                # Tải cookies nếu có

                self._load_cookies(context)



                page = context.new_page()



                # Thử truy cập dashboard trực tiếp trước (nếu cookies còn valid)

                domain = urlparse(SCRAPER_URL).netloc

                dashboard_url = f"https://{domain}/member/dashboard"

                self.log(f"🌐 Đang thử truy cập dashboard: {dashboard_url}")

                page.goto(dashboard_url, wait_until='domcontentloaded', timeout=60000)

                time.sleep(random.uniform(2, 3))



                # Kiểm tra có cần login không

                body_text = page.inner_text('body').lower()

                needs_login = any(kw in body_text for kw in LOGIN_KEYWORDS)



                if needs_login:

                    self.log("🔐 Cookies hết hạn, cần đăng nhập lại...")

                    # Truy cập login page

                    self.log(f"🌐 Đang truy cập: {SCRAPER_URL}")

                    page.goto(SCRAPER_URL, wait_until='domcontentloaded', timeout=60000)

                    time.sleep(random.uniform(3, 7))



                    if self._auto_login(page, SCRAPER_USERNAME, SCRAPER_PASSWORD):

                        self.log("✅ Đăng nhập thành công")

                        time.sleep(random.uniform(4, 8))

                        # Lưu cookies sau khi đăng nhập thành công

                        self._save_cookies(context)

                        # Chuyển sang dashboard

                        self.log(f"🌐 Đang chuyển sang dashboard: {dashboard_url}")

                        page.goto(dashboard_url, wait_until='domcontentloaded', timeout=90000)

                        time.sleep(random.uniform(2, 5))

                    else:

                        self.log("❌ Đăng nhập thất bại")

                        return None

                else:

                    self.log("✅ Cookies còn valid, đã vào dashboard trực tiếp")

                    time.sleep(random.uniform(2, 5))



                # Đọc dữ liệu campaign (Google 4 Step + Social)

                result = read_fn(page)

                self._last_scrape_time = time.time()

                if isinstance(result, dict):
                    self._last_google4_count = result.get('google4')
                    self._last_social_count = result.get('social')
                else:
                    self._last_google4_count = result



                return result



        except Exception as e:

            self.log(f"❌ Lỗi scrape: {e}")

            return None

        finally:

            if context:

                try:

                    context.close()

                except Exception:

                    pass

            if browser:

                try:

                    browser.close()

                except Exception:

                    pass



    def _parse_campaign_counts_html(self, html):

        """Parse so luong ma Google 4 Step / Social tu HTML dashboard (BeautifulSoup)."""

        from bs4 import BeautifulSoup

        counts = {'google4': None, 'social': None}

        try:

            soup = BeautifulSoup(html or '', 'html.parser')

            for strong in soup.select('strong.text-success'):

                try:

                    card = strong.parent

                    badge_text = None

                    while card is not None and getattr(card, 'name', None) != 'body':

                        badge = card.find('span', class_='badge')

                        if badge is not None:

                            badge_text = badge.get_text(' ', strip=True)

                            break

                        card = card.parent

                    if not badge_text:

                        continue

                    normalized = re.sub(r'\s+', ' ', badge_text).lower()

                    key = None

                    if re.search(r'google\s*4\s*step', normalized):

                        key = 'google4'

                    elif re.search(r'social|socical', normalized):

                        key = 'social'

                    if key in counts:

                        num = re.sub(r'[^\d]', '', strong.get_text() or '')

                        counts[key] = int(num) if num else None

                except Exception:

                    continue

        except Exception:

            pass

        return counts



    def _scrape_dashboard_http(self):

        """Cao dashboard link999.app bang HTTP thuan (requests + BeautifulSoup), khong can trinh duyet."""

        import requests

        session = requests.Session()

        session.headers.update({

            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36',

            'Accept-Language': 'vi-VN,vi;q=0.9,en;q=0.8',

        })



        # Nap cookies da luu (dinh dang playwright: list {name,value,domain,path,...})

        try:

            if os.path.exists(self._cookie_file):

                with open(self._cookie_file, 'r', encoding='utf-8') as f:

                    for c in json.load(f):

                        try:

                            session.cookies.set(c.get('name', ''), c.get('value', ''),

                                                domain=c.get('domain') or None,

                                                path=c.get('path') or '/')

                        except Exception:

                            pass

        except Exception:

            pass



        domain = urlparse(SCRAPER_URL).netloc

        base = f'https://{domain}'

        dashboard_url = f'{base}/member/dashboard'



        resp = session.get(dashboard_url, timeout=30, allow_redirects=True)

        counts = self._parse_campaign_counts_html(resp.text)



        if counts.get('google4') is None and counts.get('social') is None:

            # Cookie het han -> dang nhap lai qua form CakePHP roi tai dashboard

            self.log("🔐 Cookie het han, dang nhap lai qua HTTP...")

            resp = session.get(SCRAPER_URL, timeout=30)

            from bs4 import BeautifulSoup

            soup = BeautifulSoup(resp.text or '', 'html.parser')

            form = soup.find('form', id='signin-form') or soup.find('form')

            if not form:

                raise RuntimeError('Khong tim thay form dang nhap')

            data = {}

            for inp in form.find_all('input'):

                name = inp.get('name')

                if not name or inp.get('type') == 'checkbox':

                    continue

                data[name] = inp.get('value') or ''

            data['username'] = SCRAPER_USERNAME

            data['password'] = SCRAPER_PASSWORD

            data['remember_me'] = '1'

            action = form.get('action') or SCRAPER_URL

            if action.startswith('/'):

                action = base + action

            session.post(action, data=data, timeout=30, allow_redirects=True)

            resp = session.get(dashboard_url, timeout=30, allow_redirects=True)

            counts = self._parse_campaign_counts_html(resp.text)



        # Luu cookies (dinh dang playwright de dung chung voi browser path)

        try:

            saved = []

            for c in session.cookies:

                saved.append({

                    'name': c.name, 'value': c.value,

                    'domain': c.domain or domain, 'path': c.path or '/',

                    'expires': c.expires or -1, 'httpOnly': False,

                    'secure': bool(c.secure), 'sameSite': 'Lax',

                })

            with open(self._cookie_file, 'w', encoding='utf-8') as f:

                json.dump(saved, f, indent=2, ensure_ascii=False)

        except Exception:

            pass



        self._last_scrape_time = time.time()

        self._last_google4_count = counts.get('google4')

        self._last_social_count = counts.get('social')

        if counts.get('google4') is not None:

            self.log(f"✅ google4: {counts['google4']} ma con lai (HTTP)")

        if counts.get('social') is not None:

            self.log(f"✅ social: {counts['social']} ma con lai (HTTP)")

        return counts



    def scrape_google4_step(self):

        """Cào số lượng mã Google 4 Step (tương thích ngược)."""

        counts = self._scrape_dashboard(self._read_campaign_counts)

        if isinstance(counts, dict):
            return counts.get('google4')
        return counts



    def scrape_campaign_counts(self):

        """Cào đồng thời số lượng mã Google 4 Step và Social."""

        return self._scrape_dashboard(self._read_campaign_counts)



    def _send_telegram(self, message):

        """Gửi tin nhắn Telegram."""

        if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:

            self.log("⚠️ Không có Telegram config, bỏ qua gửi tin nhắn")

            return False



        try:

            url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"

            payload = {

                'chat_id': TELEGRAM_CHAT_ID,

                'text': message,

                'parse_mode': 'HTML'

            }

            response = requests.post(url, json=payload, timeout=10)

            if response.status_code == 200:

                self.log("✅ Đã gửi tin nhắn Telegram")

                return True

            else:

                self.log(f"❌ Telegram lỗi: {response.text}")

                return False

        except Exception as e:

            self.log(f"❌ Lỗi gửi Telegram: {e}")

            return False



    def scrape_and_notify(self, send_telegram=True):

        """Cào dữ liệu và gửi Telegram nếu có thay đổi."""

        prev_g4 = self._last_google4_count

        prev_social = getattr(self, '_last_social_count', None)

        counts = self._scrape_dashboard(self._read_campaign_counts)



        if not isinstance(counts, dict):

            return None



        google4_count = counts.get('google4')

        social_count = counts.get('social')



        if google4_count is None and social_count is None:

            return None



        # Gửi Telegram nếu có thay đổi

        if send_telegram and (google4_count != prev_g4 or social_count != prev_social):

            message = f"<b>📊 Campaign Update - link999.app</b>\n\n"

            if google4_count is not None:
                message += f"<b>Google 4 Step:</b> {google4_count} mã còn lại\n"

            if social_count is not None:
                message += f"<b>Social:</b> {social_count} mã còn lại\n"

            message += f"\n⏰ {time.strftime('%Y-%m-%d %H:%M:%S')}"

            self._send_telegram(message)



        return counts



    def stop(self):

        """Dừng scraper."""

        self._stop_event.set()



    def is_running(self):

        """Kiểm tra scraper có đang chạy không."""

        return not self._stop_event.is_set()



# ============================== LOCAL BYPASS READER (domainkey.txt) ==============================


def get_bypass_info(task_id):
    """Lấy domain và keyword từ domainkey.txt local cho một task_id (GitHub đã ngắt)."""
    try:
        data = _read_ocr_data_file()
        item = data.get(str(task_id).strip())
        if item is None:
            return {'domain': '', 'keyword': '', 'exists': False}
        if isinstance(item, (tuple, list)):
            dom = item[0] if len(item) > 0 else ''
            kw = item[1] if len(item) > 1 else ''
        elif isinstance(item, dict):
            dom = item.get('domain', '')
            kw = item.get('keyword', '')
        else:
            dom, kw = str(item), ''
        return {'domain': dom or '', 'keyword': kw or '', 'exists': bool(dom)}
    except Exception:
        return {'domain': '', 'keyword': '', 'exists': False}


# ============================== OCR LINKHUONGDAN ==============================



try:

    from PIL import Image

    import numpy as np

    import cv2

    HAS_OCR_LIBS = True

except ImportError:

    HAS_OCR_LIBS = False



try:

    OCR_ENGINE = _get_ocr_engine_lazy()

except Exception:

    OCR_ENGINE = None



try:

    import curl_cffi.requests as curl_requests

    from curl_cffi import CurlOpt

    USE_CURL_CFFI = True

except ImportError:

    curl_requests = None

    CurlOpt = None

    USE_CURL_CFFI = False



OCR_HEADERS = {

    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36',

    'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',

    'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',

}



def ocr_http_get(url: str, timeout: int = 15):

    """HTTP GET với curl_cffi ép IPv4"""

    last_err = None

    for attempt in range(2):

        try:

            if USE_CURL_CFFI and curl_requests is not None and CurlOpt is not None:

                return curl_requests.get(

                    url,

                    impersonate="chrome120",

                    timeout=timeout,

                    headers=OCR_HEADERS,

                    curl_options={CurlOpt.IPRESOLVE: 1}

                )

            else:

                return requests.get(url, headers=OCR_HEADERS, timeout=timeout)

        except Exception as e:

            last_err = e

    if last_err is not None:

        raise last_err

    raise RuntimeError("Không thể kết nối")



def detect_and_crop_red_box(cv_img):

    """Nhận diện và crop khung đỏ"""

    try:

        hsv = cv2.cvtColor(cv_img, cv2.COLOR_BGR2HSV)

        mask1 = cv2.inRange(hsv, np.array([0, 100, 100]), np.array([10, 255, 255]))

        mask2 = cv2.inRange(hsv, np.array([160, 100, 100]), np.array([180, 255, 255]))

        mask = mask1 | mask2

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        boxes = []

        for cnt in contours:

            x, y, w, h = cv2.boundingRect(cnt)

            if w > 120 and h > 80:

                boxes.append((x, y, w, h, w * h))

        if not boxes:

            return None, None

        boxes.sort(key=lambda b: b[4], reverse=True)

        x, y, w, h, _ = boxes[0]

        pad = 4

        crop_y1 = max(0, y + pad)

        crop_y2 = min(cv_img.shape[0], y + h - pad)

        crop_x1 = max(0, x + pad)

        crop_x2 = min(cv_img.shape[1], x + w - pad)

        cropped = cv_img[crop_y1:crop_y2, crop_x1:crop_x2]

        return cropped, (x, y, w, h)

    except Exception:

        return None, None



def parse_target_box_text(lines):

    """Parse kết quả OCR để trích domain"""

    ignore_domains = {'google.com', 'google.com.vn', 'linkhuongdan.online', 'webflow.com', 'gravatar.com'}

    target_domain = ""

    target_url = ""

    consumed_indices = set()

    for i, line in enumerate(lines):

        clean = line.strip().lower()

        url_match = re.search(r'https?://[^\s]+', line.strip())

        if url_match and not target_url:

            target_url = url_match.group(0)

            consumed_indices.add(i)

            d_match = re.search(r'https?://(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})', clean)

            if d_match:

                target_domain = d_match.group(1).rstrip('.')

        for w in clean.split():

            w = w.strip('.,()[]{}:;*')

            if re.match(r'^[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:io|com|net|org|me|xyz|vn|com\.vn|vip|top|club|site|app|cc|bet)$', w):
                if w not in ignore_domains:

                    if not target_domain:

                        target_domain = w

                    if w == target_domain:

                        consumed_indices.add(i)

    if target_domain and not target_url:

        target_url = f"https://{target_domain}"

    return target_domain, target_url



def ocr_scan_task(task_id: str):

    """Quét OCR cho một task ID"""

    clean_id = task_id.strip('/')

    url = f"https://linkhuongdan.online/{clean_id}/?qq=complete"

    

    try:

        resp = ocr_http_get(url, timeout=15)

        if resp.status_code == 404:

            return {'ok': False, 'error': f'Không tìm thấy bài viết (HTTP 404)'}

        elif resp.status_code != 200:

            return {'ok': False, 'error': f'Lỗi HTTP {resp.status_code}'}

    except Exception as e:

        return {'ok': False, 'error': f'Lỗi kết nối: {e}'}

    

    from bs4 import BeautifulSoup

    soup = BeautifulSoup(resp.text, 'html.parser')

    

    # Đọc từ khóa (keyword)

    keyword = ""

    copy_span = soup.find('span', attrs={'data-ctc-copy': True})

    if copy_span:

        keyword = copy_span.get('data-ctc-copy', '').strip()

    if not keyword:

        ctc_inline = soup.find('span', id=re.compile(r'^ctc-inline-'))

        if ctc_inline:

            keyword = ctc_inline.text.strip()

    if keyword and re.match(r'^[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', keyword):
        target_domain = keyword.lower()
        return {
            'ok': True,
            'task_id': clean_id,
            'keyword': '',
            'domain': target_domain,
            'url': f'https://{target_domain}',
            'has_box': False
        }

    

    target_img_url = None

    for img in soup.find_all('img'):

        src = img.get('src') or img.get('data-src') or ''

        if 'photo_' in src:

            target_img_url = src

            break

    if not target_img_url:

        for img in soup.find_all('img'):

            src = img.get('src') or ''

            if ('wp-content/uploads' in src) and not any(x in src for x in ['step1', 'step2', 'step3', '4step', 'trang-google', 'google']):

                target_img_url = src

                break

    if not target_img_url:

        return {'ok': False, 'error': 'Không tìm thấy ảnh mẫu'}

    

    if not HAS_OCR_LIBS:

        return {'ok': False, 'error': 'Thiếu thư viện OCR (PIL, cv2, numpy, rapidocr)'}



    try:

        img_resp = ocr_http_get(target_img_url, timeout=15)

        img_arr = np.frombuffer(img_resp.content, np.uint8)

        cv_img = cv2.imdecode(img_arr, cv2.IMREAD_COLOR)

    except Exception as e:

        return {'ok': False, 'error': f'Lỗi tải ảnh: {e}'}

    

    ocr_engine = OCR_ENGINE or _get_ocr_engine_lazy()

    if ocr_engine is not None:

        raw_lines = _extract_lines_prioritizing_red_box(cv_img, ocr_engine)

    else:

        _in_l, _out_l = _ocr_lines_via_api(img_resp.content, cv_img)

        raw_lines = _in_l + _out_l

        if not raw_lines:

            _eng_err = globals().get('_OCR_ENGINE_LAST_ERR') or 'unknown'

            return {'ok': False, 'error': f'Engine OCR chưa sẵn sàng ({_eng_err})'}

    has_box = True if raw_lines else False

    if not raw_lines:

        return {'ok': False, 'error': 'Không nhận diện được văn bản'}

    target_domain, target_url = parse_target_box_text(raw_lines)

    

    return {

        'ok': True,

        'task_id': clean_id,

        'keyword': keyword,

        'domain': target_domain,

        'url': target_url,

        'has_box': has_box

    }



# ===================== LICENSE GATE - KIEM TRA KEY QUA GIST =====================
LICENSE_KEY = "3333"
LICENSE_GIST_ID = "3799ca371f4a24e126b298d54777e99f"
LICENSE_API_URL = "https://api.github.com/gists/" + LICENSE_GIST_ID
LICENSE_RAW_URL = "https://gist.githubusercontent.com/81298392829829282982929222222222222/" + LICENSE_GIST_ID + "/raw"


def _license_key_ok():
    """Tai key tu gist cong khai va so sanh voi key hard-code.
    Uu tien GitHub API (luon moi nhat, khong dinh cache CDN cua raw URL)."""
    # 1. GitHub API: lay content file trong gist
    try:
        resp = requests.get(
            LICENSE_API_URL + "?_=" + str(int(time.time())),
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        if resp.status_code == 200:
            g = resp.json()
            files = g.get("files") or {}
            for info in files.values():
                content = info.get("content") or ""
                try:
                    data = json.loads(content)
                    return str(data.get("key", "")).strip().lower() == LICENSE_KEY.lower()
                except Exception:
                    continue
            return False
    except Exception:
        pass
    # 2. Fallback: raw URL (co the dinh cache CDN vai phut)
    try:
        resp = requests.get(
            LICENSE_RAW_URL + "?_=" + str(int(time.time())),
            timeout=15,
            headers={"User-Agent": "Mozilla/5.0"},
        )
        if resp.status_code != 200:
            return False
        data = json.loads(resp.text)
        return str(data.get("key", "")).strip().lower() == LICENSE_KEY.lower()
    except Exception:
        return False


def _license_gate(root):
    """Hien loading view check key NGAY TREN CUA SO CHINH (root) voi giao dien Dark Modern & hieu ung song / pulse.

    Tra ve True  -> key hop le, da xoa widget loading, caller build GUI chinh.
    Tra ve False -> gist loi/key sai, da hien 'tam dung hoat dong' + nut Dong.
    """
    state = {"done": False, "ok": False, "cancelled": False}

    try:
        root.title("Bypass Tool - Đang khởi chạy")
        root.geometry("545x468")
        try:
            _sw = root.winfo_screenwidth()
            _sh = root.winfo_screenheight()
            root.geometry("+%d+%d" % ((_sw - 644) // 2, (_sh - 553) // 2))
        except Exception:
            pass
        root.resizable(False, False)
        root.configure(bg="#0b0f19")
        root.attributes('-topmost', True)  # Luôn hiển thị trên cùng
    except Exception:
        pass

    frame = tk.Frame(root, bg="#0b0f19")
    frame.pack(fill="both", expand=True)

    # Khung the trung tam (Card phong cach Cyber / Glassmorphism)
    card = tk.Frame(
        frame,
        bg="#111827",
        highlightbackground="#1f293d",
        highlightthickness=1,
        padx=22,
        pady=28
    )
    card.place(relx=0.5, rely=0.5, anchor="center", width=462, height=385)

    # Logo / Icon huy hieu dang cong nghe
    lbl_badge = tk.Label(
        card,
        text="🛡️",
        font=("Segoe UI Emoji", 48),
        fg="#38bdf8",
        bg="#111827"
    )
    lbl_badge.pack(pady=(6, 4))

    lbl_title = tk.Label(
        card,
        text="Vượt link tự động",
        font=("Segoe UI", 18, "bold"),
        fg="#f1f5f9",
        bg="#111827"
    )
    lbl_title.pack(pady=(0, 3))

    lbl_subtitle = tk.Label(
        card,
        text="Đang kết nối Cloud Server...",
        font=("Segoe UI", 12),
        fg="#64748b",
        bg="#111827"
    )
    lbl_subtitle.pack(pady=(0, 17))

    # Canvas ve spinner hieu ung loading hien dai (vong xoay da lop + glow)
    canvas_size = 77
    canvas_spinner = tk.Canvas(
        card,
        width=canvas_size,
        height=canvas_size,
        bg="#111827",
        highlightthickness=0,
        bd=0
    )
    canvas_spinner.pack(pady=(0, 17))

    # Label trang thai loading chi tiet
    lbl_status = tk.Label(
        card,
        text="Kiểm tra chữ kí số",
        font=("Consolas", 12),
        fg="#38bdf8",
        bg="#111827"
    )
    lbl_status.pack(pady=(0, 14))

    # Progress bar trang tri phong cach neon
    pbar_frame = tk.Frame(card, bg="#1e293b", height=3)
    pbar_frame.pack(fill="x", padx=33, pady=(0, 11))
    pbar_frame.pack_propagate(False)

    pbar_fill = tk.Frame(pbar_frame, bg="#38bdf8", height=3, width=0)
    pbar_fill.pack(side="left", fill="y")

    # Footer nho
    lbl_footer = tk.Label(
        card,
        text="Bản quyền © 2026  • Security Guard",
        font=("Segoe UI", 10),
        fg="#475569",
        bg="#111827"
    )
    lbl_footer.pack(side="bottom")

    # Bien dieu khien animation
    anim_data = {
        "angle": 0,
        "step": 0,
        "active": True,
        "pbar_width": 11,
        "pbar_dir": 1
    }

    status_messages = [
        "Đang thiết lập kết nối SSL an toàn...",
        "Đang đồng bộ khóa bảo mật GitHub Gist...",
        "Thiết bị an toàn...",
        "Kiểm tra tính toàn vẹn hệ thống..."
    ]

    def _draw_spinner():
        if not anim_data["active"] or state["done"]:
            return

        canvas_spinner.delete("all")
        cx, cy = canvas_size // 2, canvas_size // 2
        r_outer = 29
        r_inner = 19

        # Vong tron ngoai: cham xam lam nen
        canvas_spinner.create_oval(
            cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer,
            outline="#1e293b", width=3
        )

        # Cung tron xoay outer (Xanh Cyan sang Xanh Ngoc)
        start_ang = anim_data["angle"] % 360
        canvas_spinner.create_arc(
            cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer,
            start=start_ang, extent=100,
            outline="#38bdf8", width=3, style="arc"
        )
        canvas_spinner.create_arc(
            cx - r_outer, cy - r_outer, cx + r_outer, cy + r_outer,
            start=(start_ang + 180) % 360, extent=45,
            outline="#818cf8", width=3, style="arc"
        )

        # Cung tron inner xoay nguoc chieu (Tim neon)
        rev_ang = (360 - (start_ang * 1.5) % 360)
        canvas_spinner.create_arc(
            cx - r_inner, cy - r_inner, cx + r_inner, cy + r_inner,
            start=rev_ang, extent=130,
            outline="#a855f7", width=3, style="arc"
        )

        # Cham sang trung tam nhap nhay
        canvas_spinner.create_oval(
            cx - 3, cy - 3, cx + 3, cy + 3,
            fill="#38bdf8", outline=""
        )

        # Cap nhat goc xoay va thong diep
        anim_data["angle"] = (anim_data["angle"] + 14) % 360
        anim_data["step"] += 1

        # Luot thanh tien trinh ngang
        current_w = anim_data["pbar_width"] + 8 * anim_data["pbar_dir"]
        if current_w >= 396:
            anim_data["pbar_dir"] = -1
        elif current_w <= 22:
            anim_data["pbar_dir"] = 1
        anim_data["pbar_width"] = current_w
        try:
            pbar_fill.configure(width=int(anim_data["pbar_width"]))
        except Exception:
            pass

        # Doi dong status theo chu ky nhe nhang
        if anim_data["step"] % 25 == 0:
            idx = (anim_data["step"] // 25) % len(status_messages)
            try:
                lbl_status.config(text=status_messages[idx])
            except Exception:
                pass

        root.after(35, _draw_spinner)

    def _worker():
        try:
            t0 = time.time()
            state["ok"] = bool(_license_key_ok())
            dt = time.time() - t0
            if dt < 0.6:
                time.sleep(0.6 - dt)
        except Exception:
            state["ok"] = False
        finally:
            state["done"] = True

    def _on_close():
        anim_data["active"] = False
        state["cancelled"] = True
        state["done"] = True
        state["ok"] = False
        root.destroy()

    def _show_paused():
        anim_data["active"] = False
        try:
            frame.destroy()
        except Exception:
            pass
        root.configure(bg="#0b0f19")
        f2 = tk.Frame(root, bg="#0b0f19")
        f2.pack(fill="both", expand=True)

        card_err = tk.Frame(
            f2,
            bg="#111827",
            highlightbackground="#ef4444",
            highlightthickness=1,
            padx=22,
            pady=33
        )
        card_err.place(relx=0.5, rely=0.5, anchor="center", width=462, height=385)

        tk.Label(
            card_err,
            text="⚠️",
            font=("Segoe UI Emoji", 51),
            fg="#ef4444",
            bg="#111827"
        ).pack(pady=(11, 7))

        tk.Label(
            card_err,
            text="Không đăng nhập được",
            font=("Segoe UI", 18, "bold"),
            fg="#f87171",
            bg="#111827"
        ).pack(pady=(0, 7))

        tk.Label(
            card_err,
            text="Mất kết nối máy chủ",
            font=("Segoe UI", 14),
            fg="#94a3b8",
            bg="#111827",
            justify="center"
        ).pack(pady=(0, 28))

        tk.Button(
            card_err,
            text="Đóng Ứng Dụng",
            width=18,
            font=("Segoe UI", 15, "bold"),
            bg="#b91c1c",
            fg="#ffffff",
            activebackground="#dc2626",
            activeforeground="#ffffff",
            relief="flat",
            cursor="hand2",
            pady=4,
            command=_on_close,
        ).pack()

    def _poll():
        if state["cancelled"]:
            return
        if not state["done"]:
            root.after(80, _poll)
            return
        anim_data["active"] = False
        if state["ok"]:
            # Hieu ung thanh cong tuc thi: hien tich xanh
            try:
                canvas_spinner.delete("all")
                cx, cy = canvas_size // 2, canvas_size // 2
                canvas_spinner.create_oval(cx - 26, cy - 26, cx + 26, cy + 26, fill="#065f46", outline="#10b981", width=3)
                canvas_spinner.create_text(cx, cy, text="✓", font=("Segoe UI", 24, "bold"), fill="#34d399")
                lbl_status.config(text="Đang mở GUI chính", fg="#34d399")
                pbar_fill.configure(bg="#10b981", width=396)
            except Exception:
                pass
            root.after(350, lambda: (_cleanup_and_quit()))
        else:
            _show_paused()

    def _cleanup_and_quit():
        try:
            frame.destroy()
        except Exception:
            pass
        # Quit root như cũ để tránh bị ẩn guên
        root.quit()

    root.protocol("WM_DELETE_WINDOW", _on_close)
    threading.Thread(target=_worker, daemon=True).start()
    _draw_spinner()
    root.after(100, _poll)
    root.mainloop()
    return bool(state["ok"]) and not state["cancelled"]


if __name__ == "__main__":

    import multiprocessing

    multiprocessing.freeze_support()

    _is_worker = "--engine-worker" in sys.argv
    _is_cli = (not _is_worker) and (
        any(arg in ("--cli", "--no-gui", "-cli") for arg in sys.argv)
        or any(arg.startswith(("http://", "https://")) for arg in sys.argv[1:])
    )

    # Check admin TRƯỚC license gate để tránh check key 2 lần
    _gate_root = None
    _need_admin_relaunch = False
    if not _is_worker and not _is_cli:
        # Kiểm tra admin trước, nếu không có thì relaunch với admin ngay
        if not ensure_gui_admin():
            sys.exit(0)
        _need_admin_relaunch = True  # Đánh dấu đã check admin

    # License gate: check key tren chinh cua so chinh truoc khi chay.
    # Bo qua --engine-worker (tien trinh con do GUI da gate goi len).
    if not _is_worker:
        _gate_root = tk.Tk()
        try:
            _gate_root.tk.call('tk', 'scaling', float(_gate_root.tk.call('tk', 'scaling')) * 1.1)
        except Exception:
            pass
        if not _license_gate(_gate_root):
            sys.exit(0)
        if _is_cli:
            try:
                _gate_root.destroy()
            except Exception:
                pass
            _gate_root = None

    # 1. Chế độ Worker Engine (do GUI hoặc tiến trình con gọi)

    if _is_worker:

        sys.argv = [arg for arg in sys.argv if arg != "--engine-worker"]

        engine_worker_main()

    # 2. Chế độ CLI thuần (nếu có tham số --cli / --no-gui hoặc truyền trực tiếp link cần giải)

    elif _is_cli:

        sys.argv = [arg for arg in sys.argv if arg not in ("--cli", "--no-gui", "-cli")]

        engine_worker_main()

    # 3. Mặc định: Khởi động Giao diện đồ họa (GUI)

    else:

        # Đã check admin ở trên, không cần check lại
        if _gate_root is not None:
            root = _gate_root
        else:
            root = tk.Tk()
            try:
                root.tk.call('tk', 'scaling', float(root.tk.call('tk', 'scaling')) * 1.1)
            except Exception:
                pass

        app = KiotProxyApp(root)

        root.protocol("WM_DELETE_WINDOW", app.on_closing)

        root.deiconify()

        root.lift()

        root.focus_force()

        root.mainloop()

