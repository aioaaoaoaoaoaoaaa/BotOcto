# -*- coding: utf-8 -*-
"""
========================================================================================
🚀 CRYPTOLINK AUTO WORKER - CÔNG CỤ TỰ ĐỘNG HOÀN TOÀN TỪ ĐĂNG NHẬP ĐẾN CỘNG THƯỞNG
========================================================================================
Quy trình tự động hóa khép kín:
1. Tự động kiểm tra phiên đăng nhập & đăng nhập lấy cookie nếu hết hạn.
2. Giả dạng cứng thiết bị di động (Samsung S24 Ultra Android 14, Adreno 750, 5 Touch Points).
3. Nhận nhiệm vụ "Upto 4 steps" (/link/go/819) và tự giải Icon Captcha bằng Gemini Vision AI.
4. Vượt qua cổng an ninh MrBit Security Gateway (hỗ trợ giải Nonce & reCAPTCHA v3 điểm cao).
5. Trích xuất link nhiệm vụ link999.app.
6. Tự động giải link999.app bằng OctoLink Commercial Pro Engine + KiotProxy xoay IP.
7. Mở link gốc xác nhận cộng quyền (link/back/...) trong phiên trình duyệt chính chủ.
8. Kiểm tra số dư và ghi nhận bằng chứng cộng coins thành công.
========================================================================================
"""
import sys
import os
os.environ['OPENCV_LOG_LEVEL'] = 'OFF'
import json
import re
import base64
import time
import random
import gc
import argparse
import socket
import threading
import requests
import urllib3
import warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)
warnings.filterwarnings('ignore')
import io
import urllib.parse

try:
    import urllib3.util.connection as urllib3_conn
    _orig_create_conn = urllib3_conn.create_connection

    def _safe_create_connection(address, *args, **kwargs):
        host, port = address
        # Cloudflare's IPv6 route for cryptolinkforearn.com frequently drops/times out on IPv6;
        # forcing IPv4 (AF_INET) resolves instantly (< 1s) and prevents 15s timeout
        if isinstance(host, str) and 'cryptolinkforearn.com' in host:
            orig_allowed = urllib3_conn.allowed_gai_family
            try:
                urllib3_conn.allowed_gai_family = lambda: socket.AF_INET
                return _orig_create_conn(address, *args, **kwargs)
            finally:
                urllib3_conn.allowed_gai_family = orig_allowed
        return _orig_create_conn(address, *args, **kwargs)

    urllib3_conn.create_connection = _safe_create_connection
except Exception:
    pass

# Tự động khắc phục triệt để lỗi charmap / cp1252 khi thư mục cài đặt trên Windows có dấu tiếng Việt
try:
    if sys.platform == 'win32':
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        if hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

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
    from curl_cffi import requests as curl_requests
except ImportError:
    curl_requests = None

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    from patchright.sync_api import sync_playwright
except ImportError:
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("\n===========================================================================")
        print("[!] CHƯA CÀI ĐẶT THƯ VIỆN BROWSER (Patchright / Playwright)!")
        print("[*] Đang tự động tải và cài đặt thư viện qua pip, vui lòng chờ trong giây lát...")
        print("===========================================================================\n")
        import subprocess
        _installed = False
        for pkg in ('patchright>=1.63.0', 'playwright>=1.40.0'):
            try:
                subprocess.run([sys.executable, '-m', 'pip', 'install', pkg], check=True)
                if 'patchright' in pkg:
                    from patchright.sync_api import sync_playwright
                else:
                    subprocess.run([sys.executable, '-m', 'playwright', 'install', 'chromium'])
                    from playwright.sync_api import sync_playwright
                _installed = True
                print("[✓] Đã cài đặt thư viện thành công! Tiếp tục khởi chạy tool...")
                break
            except Exception:
                continue
        if not _installed:
            print("[!] Không thể tự động cài đặt thư viện qua pip.")
            print("[👉] Vui lòng click đúp vào file 'CAI_DAT_MOI_TRUONG.bat' để cài đặt môi trường đầy đủ!")
            input("\nNhấn Enter để thoát...")
            sys.exit(1)

if sys.platform == 'win32':
    try:
        if hasattr(sys.stdout, 'reconfigure'):
            sys.stdout.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
        if hasattr(sys.stderr, 'reconfigure'):
            sys.stderr.reconfigure(encoding='utf-8', errors='replace', line_buffering=True)
    except Exception:
        pass

if getattr(sys, 'frozen', False):
    DATA_DIR = os.path.dirname(sys.executable)
    BUNDLE_DIR = getattr(sys, '_MEIPASS', DATA_DIR)
else:
    DATA_DIR = os.path.dirname(os.path.abspath(__file__))
    BUNDLE_DIR = DATA_DIR

SCRIPT_DIR = DATA_DIR
if SCRIPT_DIR not in sys.path:
    sys.path.append(SCRIPT_DIR)
if BUNDLE_DIR not in sys.path:
    sys.path.append(BUNDLE_DIR)

from octolink_commercial_pro import OctoLinkCommercialEngine, KiotProxyManager

CONFIG_PATH = os.path.join(SCRIPT_DIR, 'moneytask_config.json')
COOKIES_PATH = os.path.join(SCRIPT_DIR, 'current_cryptolink_cookies.json')
LEARN_DIR = os.path.join(SCRIPT_DIR, 'captcha_learned')
PROFILE_DIR = os.path.join(SCRIPT_DIR, 'cryptolink_mobile_profile')
EXT_PATH = r"C:\Users\dangt\.gemini\antigravity\scratch\mobile_stealth_extension"

MOBILE_UA = 'Mozilla/5.0 (Linux; Android 14; SM-S928B) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.6778.260 Mobile Safari/537.36'

STEALTH_HOOKS_JS = r"""
(() => {
    // 1. Setup native Function.prototype.toString emulation
    const toStringMap = new WeakMap();
    const origFnToString = Function.prototype.toString;

    function setNative(fn, origFn, customName) {
        const name = customName || (origFn ? origFn.name : (fn.name || ''));
        toStringMap.set(fn, `function ${name}() { [native code] }`);
        try {
            Object.defineProperty(fn, 'name', { value: name, configurable: true });
            Object.defineProperty(fn, 'length', { value: origFn ? origFn.length : 0, configurable: true });
        } catch(e) {}
        return fn;
    }

    Function.prototype.toString = function() {
        if (toStringMap.has(this)) {
            return toStringMap.get(this);
        }
        return origFnToString.call(this);
    };
    toStringMap.set(Function.prototype.toString, origFnToString.call(origFnToString));

    function mockNativeGetter(proto, prop, valueOrFn) {
        const getter = function() {
            return typeof valueOrFn === 'function' ? valueOrFn() : valueOrFn;
        };
        const getterName = `get ${prop}`;
        setNative(getter, null, getterName);
        try {
            Object.defineProperty(proto, prop, {
                get: getter,
                set: undefined,
                enumerable: true,
                configurable: true
            });
        } catch(e) {}
    }

    // 2. Mock WebGL Hardware: Qualcomm Adreno 750 (Samsung Galaxy S24 Ultra)
    const hookGL = (proto) => {
        if (!proto || !proto.getParameter) return;
        const origGetParam = proto.getParameter;
        const newGetParam = function(pname) {
            if (pname === 37445) return 'Qualcomm';
            if (pname === 37446) return 'Adreno (TM) 750';
            if (pname === 7936) return 'WebKit';
            if (pname === 7937) return 'WebKit WebGL';
            if (pname === 7938) return 'WebGL 2.0 (OpenGL ES 3.2 Chromium)';
            if (pname === 35724) return 'WebGL GLSL ES 3.00 (OpenGL ES GLSL ES 3.2 Chromium)';
            return origGetParam.apply(this, arguments);
        };
        setNative(newGetParam, origGetParam, 'getParameter');
        proto.getParameter = newGetParam;
    };
    if (typeof WebGLRenderingContext !== 'undefined') hookGL(WebGLRenderingContext.prototype);
    if (typeof WebGL2RenderingContext !== 'undefined') hookGL(WebGL2RenderingContext.prototype);

    // 3. Mock Segoe UI font trap (Windows font leakage prevention)
    if (typeof CanvasRenderingContext2D !== 'undefined' && CanvasRenderingContext2D.prototype.measureText) {
        const origMeasure = CanvasRenderingContext2D.prototype.measureText;
        const newMeasure = function(str) {
            if (this.font && this.font.indexOf('Segoe UI') !== -1) {
                const oldFont = this.font;
                this.font = '72px monospace';
                const res = origMeasure.call(this, str);
                this.font = oldFont;
                return res;
            }
            return origMeasure.call(this, str);
        };
        setNative(newMeasure, origMeasure, 'measureText');
        CanvasRenderingContext2D.prototype.measureText = newMeasure;
    }

    // 4. Genuine Android hardware specs on Navigator.prototype
    mockNativeGetter(Navigator.prototype, 'maxTouchPoints', 5);
    mockNativeGetter(Navigator.prototype, 'platform', 'Linux armv8l');
    mockNativeGetter(Navigator.prototype, 'hardwareConcurrency', 8);
    mockNativeGetter(Navigator.prototype, 'deviceMemory', 8);
    mockNativeGetter(Navigator.prototype, 'pdfViewerEnabled', false);
    mockNativeGetter(Navigator.prototype, 'webdriver', false);

    // 5. Mock empty PluginArray & MimeTypeArray on Android Chrome
    try {
        const emptyPlugins = Object.create(PluginArray.prototype);
        Object.defineProperty(emptyPlugins, 'length', { get: () => 0 });
        mockNativeGetter(Navigator.prototype, 'plugins', emptyPlugins);

        const emptyMimes = Object.create(MimeTypeArray.prototype);
        Object.defineProperty(emptyMimes, 'length', { get: () => 0 });
        mockNativeGetter(Navigator.prototype, 'mimeTypes', emptyMimes);
    } catch(e) {}

    // 6. Mock navigator.userAgentData with genuine High Entropy Values
    try {
        const brands = [
            { brand: 'Chromium', version: '131' },
            { brand: 'Not_A Brand', version: '24' },
            { brand: 'Google Chrome', version: '131' }
        ];
        const fullVersionList = [
            { brand: 'Chromium', version: '131.0.6778.260' },
            { brand: 'Not_A Brand', version: '24.0.0.0' },
            { brand: 'Google Chrome', version: '131.0.6778.260' }
        ];
        const getHighEntropyValuesFn = function(hints) {
            return Promise.resolve({
                architecture: 'arm',
                bitness: '64',
                brands: brands,
                formFactors: ['mobile'],
                fullVersionList: fullVersionList,
                mobile: true,
                model: 'SM-S928B',
                platform: 'Android',
                platformVersion: '14.0.0',
                wow64: false
            });
        };
        setNative(getHighEntropyValuesFn, null, 'getHighEntropyValues');

        const toJSONFn = function() {
            return { brands: brands, mobile: true, platform: 'Android' };
        };
        setNative(toJSONFn, null, 'toJSON');

        const uad = {
            brands: brands,
            mobile: true,
            platform: 'Android',
            getHighEntropyValues: getHighEntropyValuesFn,
            toJSON: toJSONFn
        };
        mockNativeGetter(Navigator.prototype, 'userAgentData', uad);
    } catch(e) {}

    // 7. Mock Mobile Cellular Network (4G)
    try {
        const conn = {
            effectiveType: '4g',
            rtt: 50,
            downlink: 10,
            saveData: false,
            type: 'cellular',
            addEventListener: setNative(function() {}, null, 'addEventListener'),
            removeEventListener: setNative(function() {}, null, 'removeEventListener')
        };
        mockNativeGetter(Navigator.prototype, 'connection', conn);
    } catch(e) {}

    // 8. Mock Battery API
    try {
        if (typeof navigator.getBattery === 'function') {
            const getBatteryFn = function() {
                return Promise.resolve({
                    charging: false,
                    chargingTime: Infinity,
                    dischargingTime: 18000,
                    level: 0.85,
                    addEventListener: setNative(function() {}, null, 'addEventListener'),
                    removeEventListener: setNative(function() {}, null, 'removeEventListener')
                });
            };
            setNative(getBatteryFn, navigator.getBattery, 'getBattery');
            navigator.getBattery = getBatteryFn;
        }
    } catch(e) {}

    // 9. Mock Screen Orientation & Window geometry
    try {
        if (screen.orientation) {
            mockNativeGetter(screen.orientation, 'type', 'portrait-primary');
            mockNativeGetter(screen.orientation, 'angle', 0);
        }
        mockNativeGetter(window, 'screenX', 0);
        mockNativeGetter(window, 'screenY', 0);
        mockNativeGetter(window, 'outerWidth', 412);
        mockNativeGetter(window, 'outerHeight', 915);
    } catch(e) {}

    // 10. Clean extension / Kiwi artifacts
    try {
        if (window.chrome) {
            delete window.chrome.runtime;
        }
    } catch(e) {}

    // 11. Force active visibility state
    try {
        mockNativeGetter(document, 'hidden', false);
        mockNativeGetter(document, 'visibilityState', 'visible');
    } catch(e) {}

    // 12. Hook fetch & location.replace to instantly capture MrBit redirect_url
    try {
        const _origFetch = window.fetch;
        window.fetch = async function(...args) {
            const resp = await _origFetch.apply(this, args);
            try {
                const url = args[0] ? (args[0].url || args[0].toString()) : '';
                if (url.includes('verify')) {
                    const clone = resp.clone();
                    clone.json().then(data => {
                        if (data && data.redirect_url) {
                            window.__CAPTURED_TASK_LINK__ = data.redirect_url;
                        }
                    }).catch(() => {});
                }
            } catch(e) {}
            return resp;
        };
        const _origReplace = window.location.replace;
        window.location.replace = function(url) {
            if (url && (url.includes('link999') || url.includes('octolink'))) {
                window.__CAPTURED_TASK_LINK__ = url;
            }
            return _origReplace.call(window.location, url);
        };
    } catch(e) {}
})();
"""


def clear_screen():
    if sys.stdout and hasattr(sys.stdout, 'isatty') and sys.stdout.isatty():
        try:
            sys.stdout.write('\x1b[2J\x1b[3J\x1b[H')
            sys.stdout.flush()
        except Exception:
            pass
    # Khi chạy dưới dạng GUI hoặc tiến trình ngầm (pipe), không gọi os.system('cls') để tránh chớp cửa sổ đen cmd


def acquire_worker_slot(preferred_id=None, max_workers=6):
    try:
        import msvcrt
    except ImportError:
        msvcrt = None
    if preferred_id is not None and preferred_id >= 1:
        candidates = [preferred_id]
    else:
        candidates = list(range(1, max_workers + 1))
    for wid in candidates:
        lock_file = os.path.join(SCRIPT_DIR, f'.worker_{wid}.lock')
        if msvcrt:
            try:
                f = open(lock_file, 'a+')
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
                return (wid, f)
            except Exception:
                continue
        else:
            return (wid, None)
    raise RuntimeError(f'Không còn worker slot trống trong khoảng 1..{max_workers}. Hãy tắt bớt worker hoặc chỉ định --worker-id khác.')


def parse_bal_float(val):
    if val is None or val == 'N/A':
        return None
    try:
        clean = re.sub(r'[^\d.]', '', str(val).replace(',', '').strip())
        if clean:
            return float(clean)
        return None
    except Exception:
        return None


class CryptolinkAutoWorker:
    def __init__(self, hidden=True, proxy_key=None, worker_id=None, use_proxy=True, switch_after_solves=None, custom_gemini_key=None, custom_groq_key=None, cookies_path=None, profile_dir=None, mission_id=819):
        self.hidden = hidden
        self.worker_id = worker_id
        self.use_proxy = use_proxy
        try:
            self.mission_id = int(str(mission_id).strip())
        except Exception:
            self.mission_id = 819
        self.switch_after_solves = max(1, int(switch_after_solves or 3))
        self.custom_gemini_key = custom_gemini_key
        self.custom_groq_key = custom_groq_key
        worker_cookie_file = os.path.join(SCRIPT_DIR, f'cryptolink_cookies_worker_{worker_id}.json')
        self.cookies_path = cookies_path or worker_cookie_file
        if profile_dir:
            self.profile_dir = profile_dir
        else:
            self.profile_dir = os.path.join(SCRIPT_DIR, f'cryptolink_mobile_profile_{worker_id}')
        if not os.path.exists(self.profile_dir):
            source_prof = None
            for cand in (os.path.join(SCRIPT_DIR, 'cryptolink_mobile_profile_1'), PROFILE_DIR):
                if os.path.exists(cand):
                    source_prof = cand
                    break
            if source_prof:
                try:
                    import shutil
                    shutil.copytree(source_prof, self.profile_dir, ignore=shutil.ignore_patterns('Singleton*', '*.lock'))
                except Exception:
                    os.makedirs(self.profile_dir, exist_ok=True)
            else:
                os.makedirs(self.profile_dir, exist_ok=True)
        self.session_start_balance = None
        self.last_balance = None
        self.session_valid = False
        self.load_config()
        self.onnx_model_path = os.path.join(SCRIPT_DIR, 'captcha_siamese_mobilenetv3.onnx')
        self.ref_embs_path = os.path.join(SCRIPT_DIR, 'clean_reference_embeddings.json')
        self.class_map_path = os.path.join(SCRIPT_DIR, 'captcha_class_map.json')
        self.onnx_net = None
        self.onnx_session = None
        self.onnx_input_name = None
        self.ref_embeddings = {}
        self.class_to_idx = {}
        self.init_onnx_captcha_solver()
        self._learned_sum = {}
        self._learned_cnt = {}
        self.learned_templates = {}
        self._captcha_last_canonical = None
        self._load_learned_templates()
        self._prefetched_bundle = None
        self._prefetched_bundle_ts = 0.0
        self._prefetch_busy = False
        if proxy_key:
            self.proxy_key = proxy_key
        self.session = requests.Session()
        try:
            from urllib3.util.retry import Retry
            _retry_cfg = Retry(total=3, connect=3, read=2, backoff_factor=0.4, status_forcelist=(502, 503, 504), raise_on_status=False)
            adapter = requests.adapters.HTTPAdapter(pool_connections=20, pool_maxsize=20, max_retries=_retry_cfg)
            self._weak_net_adapter = adapter
            self.session.mount('https://', adapter)
            self.session.mount('http://', adapter)
        except Exception:
            try:
                adapter = requests.adapters.HTTPAdapter(pool_connections=20, pool_maxsize=20, max_retries=2)
                self._weak_net_adapter = adapter
                self.session.mount('https://', adapter)
                self.session.mount('http://', adapter)
            except Exception:
                self._weak_net_adapter = None
        self._curl_session = None
        self.session.headers.update({
            'User-Agent': MOBILE_UA,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',
            'Sec-CH-UA': '"Chromium";v="131", "Not_A Brand";v="24"',
            'Sec-CH-UA-Mobile': '?1',
            'Sec-CH-UA-Platform': '"Android"',
            'Referer': f'https://cryptolinkforearn.com/link/go/{self.mission_id}',
            'Origin': 'https://cryptolinkforearn.com'
        })
        self.sync_cookies_to_session()
        if self.use_proxy:
            self.proxy_mgr = KiotProxyManager(api_key=self.proxy_key, switch_after_solves=self.switch_after_solves)
            proxy_http = self.proxy_mgr.current_proxy or self.proxy_mgr.get_current_or_new_proxy()
            self.engine = OctoLinkCommercialEngine(proxy_manager=self.proxy_mgr, enable_auto_proxy_rotation=False)
            if proxy_http:
                px_url = f'http://{proxy_http}'
                self.session.proxies.update({'http': px_url, 'https': px_url})
                self.engine.session.proxies.update({'http': px_url, 'https': px_url})
                print(f'[*] [Worker {self.worker_id}] KiotProxy: {proxy_http} (Áp dụng cho TOÀN BỘ Cryptolink & Link999 - Cookie riêng biệt)')
                return
        else:
            self.proxy_mgr = None
            self.engine = OctoLinkCommercialEngine(proxy_manager=None)
            self.session.proxies.clear()
            print(f'[*] [Worker {self.worker_id}] Chế độ mạng: TRỰC TIẾP (IPv6 / 4G Hotspot - Không sử dụng Proxy)')

    def _init_ort_session(self, model_path):
        """Khởi tạo ONNX Runtime session từ file .onnx; trả True nếu thành công."""
        try:
            import onnxruntime as ort
            opts = ort.SessionOptions()
            opts.intra_op_num_threads = max(1, min(4, (os.cpu_count() or 4)))
            opts.inter_op_num_threads = 1
            opts.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
            sess = ort.InferenceSession(model_path, sess_options=opts, providers=['CPUExecutionProvider'])
            self.onnx_session = sess
            self.onnx_input_name = sess.get_inputs()[0].name
            self.onnx_net = None
            print('[⚡ Captcha] Backend ONNX Runtime (CPU) - batch TTA')
            return True
        except Exception:
            return False

    def _init_ort_from_bytes(self, onnx_bytes):
        """Ghi bytes ONNX ra temp file rồi load bằng ONNX Runtime."""
        try:
            import hashlib
            import tempfile
            digest = hashlib.md5(onnx_bytes).hexdigest()
            tmp_path = os.path.join(tempfile.gettempdir(), f'cap_model_{digest}.onnx')
            if not os.path.exists(tmp_path):
                with open(tmp_path, 'wb') as f:
                    f.write(onnx_bytes)
            return self._init_ort_session(tmp_path)
        except Exception:
            return False

    def init_onnx_captcha_solver(self):
        global _CACHED_CAPTCHA_BUNDLE
        try:
            os.environ['OPENCV_LOG_LEVEL'] = 'OFF'
            import cv2
            import numpy as np
            try:
                cv2.utils.logging.setLogLevel(cv2.utils.logging.LOG_LEVEL_ERROR)
            except Exception:
                pass
            try:
                cv2.setNumThreads(os.cpu_count() or 4)
            except Exception:
                pass
            enc_path = os.path.join(BUNDLE_DIR, 'captcha_siamese_mobilenetv3.enc')
            if not os.path.exists(enc_path):
                enc_path = os.path.join(DATA_DIR, 'captcha_siamese_mobilenetv3.enc')
            if not os.path.exists(enc_path):
                enc_path = os.path.join(os.path.join(BUNDLE_DIR, 'Guest1'), 'captcha_siamese_mobilenetv3.enc')
            if not os.path.exists(enc_path):
                enc_path = os.path.join(os.path.join(DATA_DIR, 'Guest1'), 'captcha_siamese_mobilenetv3.enc')
            if os.path.exists(enc_path):
                if '_CACHED_CAPTCHA_BUNDLE' not in globals() or _CACHED_CAPTCHA_BUNDLE is None:
                    import zlib, pickle, hashlib
                    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
                    salt = b'Tris_Enterprise_Armor_Salt_2026_@_Secure'
                    key_seed = b'Tris_AI_Model_Armor_Key_2026_@_Secret'
                    aes_key = hashlib.pbkdf2_hmac('sha256', key_seed, salt, iterations=150000, dklen=32)
                    with open(enc_path, 'rb') as f:
                        enc_data = f.read()
                    nonce = enc_data[:12]
                    ciphertext = enc_data[12:]
                    aesgcm = AESGCM(aes_key)
                    decompressed = zlib.decompress(aesgcm.decrypt(nonce, ciphertext, None))
                    _CACHED_CAPTCHA_BUNDLE = pickle.loads(decompressed)

                bundle = _CACHED_CAPTCHA_BUNDLE
                onnx_bytes = bundle['onnx_model']
                if self._init_ort_from_bytes(onnx_bytes):
                    classes = bundle['class_map']
                    self.class_to_idx = {c: i for i, c in enumerate(classes)}
                    raw_embs = bundle['ref_embeddings']
                    self.ref_embeddings = {k: np.array(v, dtype=np.float32) for k, v in raw_embs.items()}
                    return
                np_buf = np.frombuffer(onnx_bytes, dtype=np.uint8)
                self.onnx_net = cv2.dnn.readNetFromONNX(np_buf)
                self.onnx_net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
                self.onnx_net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
                classes = bundle['class_map']
                self.class_to_idx = {c: i for i, c in enumerate(classes)}
                raw_embs = bundle['ref_embeddings']
                self.ref_embeddings = {k: np.array(v, dtype=np.float32) for k, v in raw_embs.items()}
                return
            if os.path.exists(self.onnx_model_path):
                if not self._init_ort_session(self.onnx_model_path):
                    self.onnx_net = cv2.dnn.readNetFromONNX(self.onnx_model_path)
                if os.path.exists(self.class_map_path):
                    with open(self.class_map_path, 'r', encoding='utf-8') as f:
                        classes = json.load(f)
                        self.class_to_idx = {c: i for i, c in enumerate(classes)}
                if os.path.exists(self.ref_embs_path):
                    with open(self.ref_embs_path, 'r', encoding='utf-8') as f:
                        raw = json.load(f)
                        self.ref_embeddings = {k: np.array(v, dtype=np.float32) for k, v in raw.items()}
                return
            fallback_path = os.path.join(SCRIPT_DIR, 'captcha_dataset_cv', 'captcha_siamese_mobilenetv3.onnx')
            if os.path.exists(fallback_path):
                self.onnx_model_path = fallback_path
                self.init_onnx_captcha_solver()
                return
        except Exception:
            self.onnx_net = None

    def cleanup_profile_locks(self):
        try:
            import subprocess
            if sys.platform == 'win32':
                prof_name = os.path.basename(self.profile_dir)
                ps_kill = f"$procs = Get-CimInstance Win32_Process -Filter \"name = 'chrome.exe'\" -ErrorAction SilentlyContinue; foreach ($p in $procs) {{ if ($p.CommandLine -like '*{prof_name}*') {{ Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }} }}"
                subprocess.run(
                    ['powershell', '-NoProfile', '-WindowStyle', 'Hidden', '-Command', ps_kill],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    timeout=5,
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0x08000000)
                )
                time.sleep(0.5)
        except Exception:
            pass
        for lock_name in ('SingletonLock', 'SingletonCookie', 'SingletonSocket'):
            lock_file = os.path.join(self.profile_dir, lock_name)
            if os.path.exists(lock_file):
                try:
                    os.remove(lock_file)
                except Exception:
                    pass

    def ensure_proxy_alive(self):
        if not self.use_proxy or not self.proxy_mgr:
            return None
        proxy = self.proxy_mgr.get_current_or_new_proxy(force_new=False)
        if proxy:
            px_url = f'http://{proxy}'
            self.session.proxies.update({'http': px_url, 'https': px_url})
            if hasattr(self, 'engine') and self.engine and hasattr(self.engine, 'session'):
                self.engine.session.proxies.update({'http': px_url, 'https': px_url})
        return proxy

    def launch_persistent_mobile_context(self, p):
        self.cleanup_profile_locks()
        args = [
            '--no-sandbox',
            '--disable-blink-features=AutomationControlled',
            '--disable-dev-shm-usage',
            '--disable-gpu',
            '--disable-extensions',
            '--disable-component-extensions-with-background-pages',
            '--disable-background-networking',
            '--disable-background-timer-throttling',
            '--disable-backgrounding-occluded-windows',
            '--disable-renderer-backgrounding',
            '--js-flags=--max-old-space-size=128',
            '--mute-audio',
            '--no-first-run',
            '--no-default-browser-check'
        ]
        if self.hidden:
            headless_mode = True
        else:
            headless_mode = False
            args.append('--window-size=412,915')
        proxy_cfg = None
        if self.use_proxy and hasattr(self, 'proxy_mgr') and self.proxy_mgr and self.proxy_mgr.current_proxy:
            proxy_cfg = {'server': f'http://{self.proxy_mgr.current_proxy}'}
        extra_headers = {
            'sec-ch-ua': '"Google Chrome";v="131", "Chromium";v="131", "Not_A Brand";v="24"',
            'sec-ch-ua-mobile': '?1',
            'sec-ch-ua-platform': '"Android"',
            'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7',
        }
        context = p.chromium.launch_persistent_context(
            user_data_dir=self.profile_dir,
            headless=headless_mode,
            channel='chrome',
            args=args,
            ignore_default_args=['--enable-automation'],
            proxy=proxy_cfg,
            viewport={'width': 412, 'height': 915},
            is_mobile=True,
            has_touch=True,
            device_scale_factor=2.625,
            user_agent=MOBILE_UA,
            extra_http_headers=extra_headers,
            locale='vi-VN',
            timezone_id='Asia/Ho_Chi_Minh'
        )
        context.add_init_script(STEALTH_HOOKS_JS)
        return context

    def get_or_create_shared_browser_context(self):
        """Khởi tạo hoặc tái sử dụng persistent browser context để không phải spawn Node.js + Chrome lại từ đầu mỗi lượt (tiết kiệm 2.3s)."""
        ctx = getattr(self, '_shared_pw_context', None)
        if ctx is not None:
            try:
                # Kiểm tra context còn sống và chưa bị close
                is_dead = False
                if hasattr(ctx, 'is_closed') and ctx.is_closed():
                    is_dead = True
                elif hasattr(ctx, 'browser') and ctx.browser and not ctx.browser.is_connected():
                    is_dead = True
                if not is_dead:
                    return ctx
            except Exception:
                pass
            try:
                ctx.close()
            except Exception:
                pass
            self._shared_pw_context = None

        if getattr(self, '_shared_pw_instance', None) is None:
            try:
                self._shared_pw_instance = sync_playwright().start()
            except Exception:
                self._shared_pw_instance = None

        if self._shared_pw_instance is not None:
            try:
                self._shared_pw_context = self.launch_persistent_mobile_context(self._shared_pw_instance)
                return self._shared_pw_context
            except Exception:
                self._shared_pw_context = None

        return None

    def close_shared_browser(self):
        """Đóng an toàn browser instance khi kết thúc hoàn toàn hoặc chuyển profile."""
        try:
            if getattr(self, '_shared_pw_context', None):
                self._shared_pw_context.close()
        except Exception:
            pass
        self._shared_pw_context = None
        try:
            if getattr(self, '_shared_pw_instance', None):
                self._shared_pw_instance.stop()
        except Exception:
            pass
        self._shared_pw_instance = None

    def load_config(self):
        DEFAULT_GROQ = ''
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                    self.cfg = json.load(f)
                self.email = self.cfg.get('email', '')
                if self.email and '@' not in self.email:
                    self.email = f"{self.email}@gmail.com"
                elif self.email and self.email.endswith('@'):
                    self.email = f"{self.email}gmail.com"
                self.password = self.cfg.get('password', '')
                keys = self.cfg.get('kiotproxy_keys', [])
                worker_id = getattr(self, 'worker_id', 1) or 1
                if keys and isinstance(keys, list):
                    idx = (worker_id - 1) % len(keys)
                    self.proxy_key = keys[idx]
                else:
                    self.proxy_key = self.cfg.get('kiotproxy_key', '')
                self.gemini_keys = self.cfg.get('gemini_api_keys', [])
                if self.custom_gemini_key:
                    if isinstance(self.custom_gemini_key, list):
                        self.gemini_keys = self.custom_gemini_key + self.gemini_keys
                    else:
                        self.gemini_keys = [self.custom_gemini_key] + self.gemini_keys
                if not self.gemini_keys and self.cfg.get('gemini_api_key'):
                    self.gemini_keys = [self.cfg.get('gemini_api_key')]
                self.groq_keys = self.cfg.get('groq_api_keys', [])
                if self.custom_groq_key:
                    if isinstance(self.custom_groq_key, list):
                        self.groq_keys = self.custom_groq_key + self.groq_keys
                    else:
                        self.groq_keys = [self.custom_groq_key] + self.groq_keys
                if not self.groq_keys and self.cfg.get('groq_api_key'):
                    self.groq_keys = [self.cfg.get('groq_api_key')]
                if not self.groq_keys and DEFAULT_GROQ:
                    self.groq_keys = [DEFAULT_GROQ]
                if self.email and self.password:
                    return
            except Exception:
                pass
        comm_path = os.path.join(SCRIPT_DIR, 'commercial_user_settings.json')
        if os.path.exists(comm_path):
            try:
                with open(comm_path, 'r', encoding='utf-8') as f:
                    c_cfg = json.load(f)
                self.email = c_cfg.get('email', '')
                self.password = c_cfg.get('password', '')
                self.proxy_key = c_cfg.get('proxy_key', '')
                self.groq_keys = [c_cfg.get('groq_key', '')] if c_cfg.get('groq_key') else []
                if c_cfg.get('gemini_key'):
                    self.gemini_keys = [c_cfg.get('gemini_key')]
                if self.email and self.password:
                    return
            except Exception:
                pass
        self.cfg = {}
        self.email = ''
        self.password = ''
        self.proxy_key = ''
        self.gemini_keys = []
        self.groq_keys = []

    def update_cookies_file(self, new_cookies_dict):
        target_p = getattr(self, 'cookies_path', None) or COOKIES_PATH
        try:
            existing = []
            if os.path.exists(target_p):
                with open(target_p, 'r', encoding='utf-8') as f:
                    existing = json.load(f)
            c_map = {c['name']: c for c in existing if isinstance(c, dict) and 'name' in c}
            for c_name, c_val in new_cookies_dict.items():
                if c_name in c_map:
                    c_map[c_name]['value'] = c_val
                else:
                    c_map[c_name] = {
                        'name': c_name,
                        'value': c_val,
                        'domain': '.cryptolinkforearn.com',
                        'path': '/',
                        'secure': True,
                        'httpOnly': False
                    }
            with open(target_p, 'w', encoding='utf-8') as f:
                json.dump(list(c_map.values()), f, indent=2)
        except Exception:
            pass

    def sync_cookies_to_session(self):
        p = getattr(self, 'cookies_path', None)
        if p and os.path.exists(p):
            try:
                cookies_list = json.load(open(p, encoding='utf-8'))
                if cookies_list and isinstance(cookies_list, list):
                    for c in cookies_list:
                        if isinstance(c, dict) and 'cryptolink' in c.get('domain', ''):
                            self.session.cookies.set(c['name'], c['value'], domain='cryptolinkforearn.com')
                    return True
            except Exception:
                pass
        return False

    def check_is_logged_in(self):
        try:
            import urllib3.util.connection as urllib3_conn
            urllib3_conn.allowed_gai_family = lambda: socket.AF_INET
        except Exception:
            pass
        self.sync_cookies_to_session()
        try:
            r = self.session.get('https://cryptolinkforearn.com/dashboard', allow_redirects=False, timeout=15)
            if r.status_code == 200:
                loc = r.headers.get('Location', '')
                if not loc or '/login' not in loc:
                    return True
        except Exception:
            pass
        return False

    def save_account_config(self, email, password):
        try:
            cfg = {}
            if os.path.exists(CONFIG_PATH):
                with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
            cfg['email'] = email
            cfg['password'] = password
            accs = cfg.get('accounts', [])
            found = False
            for a in accs:
                if a.get('email', '').strip().lower() == email.strip().lower():
                    a['password'] = password
                    found = True
                    break
            if not found:
                accs.append({'email': email, 'password': password, 'name': f"Tài khoản {len(accs) + 1}"})
            cfg['accounts'] = accs
            with open(CONFIG_PATH, 'w', encoding='utf-8') as f:
                json.dump(cfg, f, indent=2, ensure_ascii=False)
            comm_path = os.path.join(SCRIPT_DIR, 'commercial_user_settings.json')
            comm_cfg = {}
            if os.path.exists(comm_path):
                try:
                    with open(comm_path, 'r', encoding='utf-8') as f:
                        comm_cfg = json.load(f)
                except Exception:
                    pass
            comm_cfg['email'] = email
            comm_cfg['password'] = password
            with open(comm_path, 'w', encoding='utf-8') as f:
                json.dump(comm_cfg, f, indent=2)
        except Exception:
            pass

    def get_accounts_list(self):
        """Lấy danh sách các tài khoản cấu hình từ moneytask_config.json"""
        cfg = {}
        if os.path.exists(CONFIG_PATH):
            try:
                with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                    cfg = json.load(f)
            except Exception:
                pass
        accs = cfg.get('accounts', [])
        if not accs and cfg.get('email'):
            accs = [{'email': cfg.get('email'), 'password': cfg.get('password', ''), 'name': 'Tài khoản duy nhất'}]
        return accs

    def switch_to_account(self, email=None, password=None):
        """Chuyển đổi phiên làm việc sang tài khoản chỉ định"""
        accs = self.get_accounts_list()
        target_acc = None
        if email:
            for a in accs:
                if a.get('email', '').strip().lower() == email.strip().lower():
                    target_acc = a
                    break
        if not target_acc and accs:
            target_acc = accs[0]
        if not target_acc:
            return False

        target_email = target_acc.get('email')
        target_pass = target_acc.get('password') or password or ''

        self.email = target_email
        self.password = target_pass
        self.save_account_config(target_email, target_pass)

        c_acc_file = os.path.join(SCRIPT_DIR, f"cookies_{target_email}.json")
        worker_cookie = getattr(self, 'cookies_path', None) or os.path.join(SCRIPT_DIR, f'cryptolink_cookies_worker_{self.worker_id or 1}.json')

        self.cookies_path = worker_cookie
        self.session.cookies.clear()

        has_valid_cookie_file = False
        if os.path.exists(c_acc_file):
            try:
                import shutil
                shutil.copy2(c_acc_file, worker_cookie)
                c_list = json.load(open(worker_cookie, encoding='utf-8'))
                for c in c_list:
                    if 'cryptolink' in c.get('domain', ''):
                        self.session.cookies.set(c['name'], c['value'], domain='cryptolinkforearn.com')
                has_valid_cookie_file = True
            except Exception:
                pass
        else:
            # Chưa có cookie riêng cho tài khoản này -> xóa file worker_cookie cũ để tránh nạp nhầm cookie của tài khoản trước
            if os.path.exists(worker_cookie):
                try:
                    os.remove(worker_cookie)
                except Exception:
                    pass

        # Kiểm tra nếu chưa có cookie riêng hoặc phiên cookie đã hết hạn thì đăng nhập
        if not has_valid_cookie_file or not self.check_is_logged_in():
            print(f"[*] Tiến hành đăng nhập lấy phiên cho tài khoản [{target_email}]...")
            self.auto_login_and_save_cookies(target_email, target_pass)
            if os.path.exists(worker_cookie):
                try:
                    import shutil
                    shutil.copy2(worker_cookie, c_acc_file)
                except Exception:
                    pass

        return True

    def switch_to_next_account(self):
        """Tự động chuyển xoay vòng sang tài khoản tiếp theo trong danh sách"""
        accs = self.get_accounts_list()
        if not accs:
            return None
        cur_email = (self.email or '').strip().lower()
        curr_idx = 0
        for i, a in enumerate(accs):
            if a.get('email', '').strip().lower() == cur_email:
                curr_idx = i
                break
        next_idx = (curr_idx + 1) % len(accs)
        next_acc = accs[next_idx]
        ok = self.switch_to_account(next_acc.get('email'), next_acc.get('password'))
        if ok:
            return next_acc.get('email')
        return None

    def auto_login_and_save_cookies(self, email=None, password=None):
        if email:
            self.email = email
        if password:
            self.password = password
        if not self.email or not self.password:
            accs = self.get_accounts() if hasattr(self, 'get_accounts') else []
            if accs:
                for a in accs:
                    if a.get('email') and a.get('password'):
                        self.email = a['email']
                        self.password = a['password']
                        break
        if not self.email or not self.password:
            print("[-] Bạn chưa nhập cấu hình tài khoản crypto")
            return False
        print("\n===========================================================================")
        print("🔑 TIẾN HÀNH ĐĂNG NHẬP ĐỂ LẤY PHIÊN LÀM VIỆC & COOKIES...")
        print("===========================================================================")
        try:
            print(f"[*] [Cách 1] Gửi Request đăng nhập qua Proxy với tài khoản: {self.email}...")
            try:
                import urllib3.util.connection as urllib3_conn
                urllib3_conn.allowed_gai_family = lambda: socket.AF_INET
            except Exception:
                pass
            req_sess = requests.Session()
            if hasattr(self, 'session') and self.session.proxies:
                req_sess.proxies.update(self.session.proxies)
            req_sess.headers.update({
                'User-Agent': MOBILE_UA,
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
                'Origin': 'https://cryptolinkforearn.com',
                'Referer': 'https://cryptolinkforearn.com/login'
            })
            r_login_page = req_sess.get('https://cryptolinkforearn.com/login', timeout=15)
            m_tok = re.search(r'name="_token"\s*value="([^"]+)"', r_login_page.text)
            if m_tok:
                token = m_tok.group(1)
                r_post = req_sess.post(
                    'https://cryptolinkforearn.com/login',
                    data={
                        '_token': token,
                        'email': self.email,
                        'password': self.password,
                        'remember': 'on'
                    },
                    allow_redirects=False,
                    timeout=20
                )
                has_auth_cookie = any('remember' in k for k in req_sess.cookies.keys())
                loc = r_post.headers.get('Location', '').lower()
                is_auth_redirect = any(target in loc for target in ('dashboard', 'choose-role', 'links', 'home'))
                if (r_post.status_code in (302, 200) and (is_auth_redirect or has_auth_cookie)) or 'dashboard' in r_post.text:
                    print("[🎉 ĐĂNG NHẬP REQUEST THÀNH CÔNG!]")
                    cookies_list = []
                    for c_name, c_val in req_sess.cookies.items():
                        cookies_list.append({
                            'name': c_name,
                            'value': c_val,
                            'domain': '.cryptolinkforearn.com',
                            'path': '/',
                            'secure': True,
                            'httpOnly': False
                        })
                    target_p = getattr(self, 'cookies_path', None) or COOKIES_PATH
                    try:
                        with open(target_p, 'w', encoding='utf-8') as f:
                            json.dump(cookies_list, f, indent=2)
                    except Exception:
                        pass
                    print(f"[✓] Đã lưu {len(cookies_list)} cookies phiên làm việc.")
                    self.save_account_config(self.email, self.password)
                    self.sync_cookies_to_session()
                    return True
                else:
                    print(f"[-] Đăng nhập qua Request thất bại (HTTP {r_post.status_code}).")
        except Exception as e:
            print(f"[!] Thử login bằng request gặp lỗi: {e}")
        print("[*] [Cách 2] Chuyển sang đăng nhập bằng Trình duyệt...")
        success = False
        with sync_playwright() as p:
            context = self.launch_persistent_mobile_context(p)
            page = context.pages[0] if context.pages else context.new_page()
            print("[*] Điều hướng tới: https://cryptolinkforearn.com/login ...")
            page.goto('https://cryptolinkforearn.com/login', timeout=60000, wait_until='domcontentloaded')
            time.sleep(3)
            cur = page.url
            if 'dashboard' in cur or 'links' in cur:
                print("[✓] Đã được xác thực thành công vào Dashboard!")
                success = True
            else:
                email_input = page.locator('input[name="email"], input[type="email"]')
                pass_input = page.locator('input[name="password"], input[type="password"]')
                if email_input.count() > 0:
                    print(f"[*] Điền thông tin tài khoản: {self.email}...")
                    email_input.first.fill(self.email)
                    pass_input.first.fill(self.password)
                    time.sleep(1)
                    btn = page.locator('button.cf-auth-btn, button[type="submit"], button:has-text("Sign In"), button:has-text("Sign in"), button:has-text("Login")')
                    if btn.count() > 0:
                        print("[*] Bấm nút đăng nhập...")
                        btn.first.click()
                        time.sleep(5)
                        if 'dashboard' in page.url or 'links' in page.url:
                            print(f"[✓] Đăng nhập thành công: {page.url}")
                            success = True
                        else:
                            alert = page.locator('.alert-danger, .error, .toast-error, .text-danger')
                            if alert.count() > 0:
                                print(f"[!] Thông báo trên trang đăng nhập: {alert.first.text_content().strip()}")
            if success:
                cookies = context.cookies()
                target_p = getattr(self, 'cookies_path', None) or COOKIES_PATH
                with open(target_p, 'w', encoding='utf-8') as f:
                    json.dump(cookies, f, indent=2)
                print(f"[✓] Đã lưu {len(cookies)} cookies vào: {target_p}")
                self.save_account_config(self.email, self.password)
                self.sync_cookies_to_session()
            context.close()
        return success

    def get_balance(self):
        for _bal_try in range(2):
            try:
                r = self.session.get('https://cryptolinkforearn.com/get-balance', headers={'X-Requested-With': 'XMLHttpRequest'}, timeout=(6, 15))
                if r.status_code == 200:
                    data = r.json()
                    if data.get('success'):
                        bal_clean = re.sub(r'<[^>]+>', '', data.get('balance', '')).strip()
                        return bal_clean
            except Exception:
                if _bal_try == 0:
                    time.sleep(0.5)
        return 'N/A'

    def get_task_limit(self, target_id=819, skip_sync=False):
        """Lấy số lượng còn lại / giới hạn nhiệm vụ từ https://cryptolinkforearn.com/links/load (ví dụ: 49/100)"""
        try:
            if not skip_sync:
                self.sync_cookies_to_session()
            c_session = requests.Session()
            if getattr(self, '_weak_net_adapter', None):
                c_session.mount('https://', self._weak_net_adapter)
                c_session.mount('http://', self._weak_net_adapter)
            if self.use_proxy and hasattr(self, 'session') and self.session.proxies:
                c_session.proxies.update(self.session.proxies)
            for k, v in self.session.cookies.items():
                c_session.cookies.set(k, v, domain='cryptolinkforearn.com')
            headers = {
                'User-Agent': MOBILE_UA,
                'Referer': 'https://cryptolinkforearn.com/links',
                'X-Requested-With': 'XMLHttpRequest',
                'Accept': 'application/json, text/javascript, */*; q=0.01'
            }
            r = c_session.get('https://cryptolinkforearn.com/links/load', headers=headers, timeout=(8, 18))
            if r.status_code == 200:
                data = r.json()
                if data.get('success'):
                    for item in data.get('data', []):
                        item_id = item.get('id')
                        name = str(item.get('name', ''))
                        api_url = str(item.get('api_url', ''))
                        if str(item_id) == str(target_id) or f"/{target_id}" in api_url or (str(target_id) in ('819', '721') and 'upto 4' in name.lower()):
                            rem = item.get('remaining', item.get('available', None))
                            lim = item.get('limit', None)
                            if rem is not None and lim is not None:
                                return f"{rem}/{lim}"
                            elif rem is not None:
                                return f"{rem}"
        except Exception:
            pass
        return None

    def check_if_link_exhausted(self, target_id=819):
        try:
            lim_str = self.get_task_limit(target_id)
            if lim_str and lim_str.startswith('0/'):
                return True
        except Exception:
            pass
        try:
            self.sync_cookies_to_session()
            c_s = requests.Session()
            if getattr(self, '_weak_net_adapter', None):
                c_s.mount('https://', self._weak_net_adapter)
                c_s.mount('http://', self._weak_net_adapter)
            if self.use_proxy and hasattr(self, 'session') and self.session.proxies:
                c_s.proxies.update(self.session.proxies)
            for k, v in self.session.cookies.items():
                c_s.cookies.set(k, v, domain='cryptolinkforearn.com')
            headers = {
                'User-Agent': MOBILE_UA,
                'Referer': 'https://cryptolinkforearn.com/links',
                'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8'
            }
            r = c_s.get(f'https://cryptolinkforearn.com/link/go/{target_id}', headers=headers, allow_redirects=True, timeout=(8, 18))
            if '/link/go/' in r.url or 'name="_token"' in r.text:
                return False
            low = r.text.lower()
            exhausted_keywords = [
                'daily limit',
                'reached your limit',
                'daily views limit',
                'hết lượt',
                'limit reached',
                'no more views',
                'maximum views',
                'link is not available',
                'link unavailable'
            ]
            if any(k in low for k in exhausted_keywords):
                return True
        except Exception:
            pass
        return False

    def _prep_captcha_image(self, raw_bytes):
        import cv2
        import numpy as np
        arr = np.frombuffer(raw_bytes, np.uint8)
        img_raw = cv2.imdecode(arr, cv2.IMREAD_UNCHANGED)
        if img_raw is None:
            return None
        # Chuẩn hóa độ sâu màu nếu ảnh là 16-bit (uint16) để tránh tràn số khi hòa trộn alpha
        if img_raw.dtype == np.uint16:
            img_raw = (img_raw / 256.0).astype(np.uint8)
        elif img_raw.dtype != np.uint8:
            img_raw = cv2.normalize(img_raw, None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
        # Nếu là ảnh PNG có kênh Alpha trong suốt, hòa trộn lên nền trắng chuẩn
        if img_raw.ndim == 3 and img_raw.shape[2] == 4:
            alpha = img_raw[:, :, 3].astype(np.float32) / 255.0
            rgb = img_raw[:, :, :3].astype(np.float32)
            white_bg = np.ones_like(rgb, dtype=np.float32) * 255.0
            img_cv = (rgb * alpha[:, :, None] + white_bg * (1.0 - alpha[:, :, None])).astype(np.uint8)
        elif img_raw.ndim == 2:
            img_cv = cv2.cvtColor(img_raw, cv2.COLOR_GRAY2BGR)
        else:
            img_cv = img_raw[:, :, :3]
        # Chuẩn hóa độ tương phản nếu ảnh quá tối hoặc mờ
        if img_cv.max() > 0 and (img_cv.max() < 220 or img_cv.mean() < 90):
            img_cv = cv2.normalize(img_cv, None, 0, 255, cv2.NORM_MINMAX)
        # Đảm bảo nền sáng icon tối (nếu ảnh bị đảo màu hoặc nền đen)
        gray = cv2.cvtColor(img_cv, cv2.COLOR_BGR2GRAY)
        if gray.mean() < 100:
            img_cv = cv2.bitwise_not(img_cv)
        # BẢO TOÀN ASPECT RATIO 1:1 BẰNG PADDING NỀN TRẮNG (KHÔNG CẮT XÉN ẢNH ICON)
        h, w = img_cv.shape[:2]
        target_dim = max(h, w, 1)
        square_img = np.full((target_dim, target_dim, 3), 255, dtype=np.uint8)
        y_off = (target_dim - h) // 2
        x_off = (target_dim - w) // 2
        square_img[y_off:y_off + h, x_off:x_off + w] = img_cv
        return square_img

    def _infer_probs_tta(self, img):
        import cv2
        import numpy as np
        h, w = img.shape[:2]
        variants = [img]
        center = (w / 2.0, h / 2.0)
        for angle in (-4.0, 4.0):
            M = cv2.getRotationMatrix2D(center, angle, 1.0)
            variants.append(cv2.warpAffine(img, M, (w, h), flags=cv2.INTER_LINEAR, borderValue=(255, 255, 255)))
        variants.append(cv2.convertScaleAbs(img, alpha=1.0, beta=14))
        variants.append(cv2.convertScaleAbs(img, alpha=1.0, beta=-14))
        # Gộp toàn bộ biến thể TTA thành 1 batch -> chỉ 1 lần forward
        blobs = [cv2.dnn.blobFromImage(v, 0.01735207357279195, (128, 128), (123.675, 116.28, 103.53), swapRB=True) for v in variants]
        batch = np.concatenate(blobs, axis=0).astype(np.float32)
        if getattr(self, 'onnx_session', None) is not None:
            out = self.onnx_session.run(None, {self.onnx_input_name: batch})[0]
        else:
            self.onnx_net.setInput(batch)
            out = self.onnx_net.forward()
        return out.reshape(len(variants), -1).mean(axis=0).astype(np.float32)

    def _learned_vec(self, img):
        import cv2
        import numpy as np
        g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
        g = cv2.resize(g, (32, 32)).astype(np.float32).ravel()
        g -= g.mean()
        n = float(np.linalg.norm(g))
        return (g / n) if n > 1e-6 else g

    def _build_learned_templates(self):
        import numpy as np
        out = {}
        for c, s in getattr(self, '_learned_sum', {}).items():
            n = float(np.linalg.norm(s))
            if n > 1e-6:
                out[c] = (s / n).astype(np.float32)
        return out

    def _load_learned_templates(self):
        try:
            import pickle
            import numpy as np
            p = os.path.join(LEARN_DIR, 'templates.pkl')
            if os.path.exists(p):
                with open(p, 'rb') as f:
                    d = pickle.load(f)
                self._learned_sum = {k: np.asarray(v, dtype=np.float32) for k, v in d.get('sums', {}).items()}
                self._learned_cnt = {k: int(v) for k, v in d.get('counts', {}).items()}
                self.learned_templates = self._build_learned_templates()
        except Exception:
            pass

    def _save_learned_templates(self):
        try:
            import pickle
            os.makedirs(LEARN_DIR, exist_ok=True)
            with open(os.path.join(LEARN_DIR, 'templates.pkl'), 'wb') as f:
                pickle.dump({'sums': self._learned_sum, 'counts': self._learned_cnt}, f)
        except Exception:
            pass

    def _save_learned_captcha(self, img_bytes, canonical):
        try:
            import cv2
            import numpy as np
            canonical = re.sub(r'[\s_\-]+', ' ', str(canonical or '')).strip().lower()
            if not canonical or len(canonical) < 2:
                return
            square_img = self._prep_captcha_image(img_bytes)
            if square_img is None:
                return
            vec = self._learned_vec(square_img)
            existing = self.learned_templates.get(canonical)
            cnt = self._learned_cnt.get(canonical, 0)
            if existing is not None and cnt >= 3 and float(np.dot(vec, existing)) < 0.20:
                return
            if canonical not in self._learned_sum:
                self._learned_sum[canonical] = np.zeros_like(vec)
            self._learned_sum[canonical] = self._learned_sum[canonical] + vec
            self._learned_cnt[canonical] = cnt + 1
            self.learned_templates = self._build_learned_templates()
            self._save_learned_templates()
        except Exception:
            pass

    def solve_captcha_full_box_ai(self, full_box_png_bytes, options, target_icon_bytes=None):
        def _normalize_opt(opt):
            s = re.sub(r'\b(icon-option|fas|far|fab|fa-solid|fa-regular|fa-brands|fa)\b', '', str(opt), flags=re.IGNORECASE)
            s = s.replace('fa-', '').replace('-', ' ').strip().lower()
            return s

        clean_opts = [_normalize_opt(opt) for opt in options]
        self._captcha_last_canonical = None

        CANONICAL_MAP = {
            'plane': 'airplane', 'airplane': 'airplane', 'aeroplane': 'airplane',
            'paper plane': 'airplane', 'paperplane': 'airplane', 'jet': 'airplane',
            'fighter jet': 'airplane', 'aircraft': 'airplane', 'flight': 'airplane',
            'plane departure': 'airplane', 'plane arrival': 'airplane', 'plane slash': 'airplane',
            'plane up': 'airplane',

            'bicycle': 'bicycle', 'bike': 'bicycle', 'biking': 'bicycle',
            'cycle': 'bicycle', 'cyclist': 'bicycle', 'person biking': 'bicycle',

            'bolt': 'bolt', 'lightning': 'bolt', 'flash': 'bolt',
            'thunder': 'bolt', 'zap': 'bolt', 'electricity': 'bolt', 'energy': 'bolt',
            'bolt lightning': 'bolt', 'poo storm': 'bolt',

            'book': 'book', 'book open': 'book', 'bookmark': 'book',
            'bible': 'book', 'notebook': 'book', 'journal': 'book', 'read': 'book', 'reading': 'book',
            'book open reader': 'book', 'book bookmark': 'book', 'book atlas': 'book',
            'book quran': 'book', 'book bible': 'book', 'book medical': 'book', 'books': 'book',

            'bus': 'bus', 'bus simple': 'bus', 'van': 'bus', 'shuttle': 'bus',
            'van shuttle': 'bus',

            'car': 'car', 'automobile': 'car', 'auto': 'car', 'car side': 'car',
            'taxi': 'car', 'cab': 'car', 'sedan': 'car', 'vehicle': 'car',
            'car rear': 'car', 'car battery': 'car', 'car burst': 'car',

            'cloud': 'cloud', 'clouds': 'cloud', 'overcast': 'cloud',
            'cloud sun': 'cloud', 'cloud rain': 'cloud', 'cloud meatball': 'cloud',
            'cloud showers heavy': 'cloud', 'cloud bolt': 'cloud', 'cloud sun rain': 'cloud',
            'cloud moon rain': 'cloud', 'cloud moon': 'cloud',

            'fire': 'fire', 'flame': 'fire', 'fire flame': 'fire',
            'fire alt': 'fire', 'burn': 'fire', 'hot': 'fire', 'blaze': 'fire',
            'fire flame curved': 'fire', 'fire flame simple': 'fire', 'fire burner': 'fire',

            'gem': 'gem', 'diamond': 'gem', 'jewel': 'gem', 'crystal': 'gem',
            'ruby': 'gem', 'stone': 'gem', 'emerald': 'gem', 'ring': 'gem',

            'gift': 'gift', 'gifts': 'gift', 'present': 'gift', 'surprise': 'gift',
            'box': 'gift', 'package': 'gift', 'box open': 'gift', 'box archive': 'gift',

            'heart': 'heart', 'heart pulse': 'heart', 'heartbeat': 'heart',
            'love': 'heart', 'like': 'heart', 'valentine': 'heart',
            'heart crack': 'heart', 'hand holding heart': 'heart',

            'helicopter': 'helicopter', 'copter': 'helicopter', 'chopper': 'helicopter',
            'helicopter symbol': 'helicopter',

            'leaf': 'leaf', 'plant': 'leaf', 'eco': 'leaf', 'seedling': 'leaf',
            'clover': 'leaf', 'flora': 'leaf', 'nature': 'leaf', 'plant wilt': 'leaf',
            'cannabis': 'leaf',

            'lightbulb': 'lightbulb', 'bulb': 'lightbulb', 'lamp': 'lightbulb',
            'idea': 'lightbulb', 'light': 'lightbulb', 'lightbulb exclamation': 'lightbulb',

            'moon': 'moon', 'crescent': 'moon', 'moon stars': 'moon',
            'lunar': 'moon', 'night': 'moon',

            'motorcycle': 'motorcycle', 'motorbike': 'motorcycle', 'moto': 'motorcycle',
            'scooter': 'motorcycle', 'moped': 'motorcycle',

            'rocket': 'rocket', 'missile': 'rocket', 'spaceship': 'rocket',
            'launch': 'rocket', 'space': 'rocket', 'shuttle space': 'rocket',

            'ship': 'ship', 'boat': 'ship', 'sailboat': 'ship', 'ferry': 'ship',
            'anchor': 'ship', 'vessel': 'ship', 'yacht': 'ship', 'cruise': 'ship',

            'snowflake': 'snowflake', 'snow': 'snowflake', 'frost': 'snowflake',
            'ice': 'snowflake', 'winter': 'snowflake', 'freeze': 'snowflake', 'icicles': 'snowflake',

            'star': 'star', 'stars': 'star', 'star half': 'star', 'favorite': 'star',
            'badge': 'star', 'award': 'star', 'star half stroke': 'star', 'medal': 'star',

            'sun': 'sun', 'sunny': 'sun', 'sun bright': 'sun', 'bright': 'sun',
            'day': 'sun', 'shine': 'sun', 'sun plant wilt': 'sun',

            'train': 'train', 'subway': 'train', 'locomotive': 'train',
            'metro': 'train', 'railway': 'train', 'tram': 'train', 'rail': 'train',
            'train subway': 'train', 'train tram': 'train',

            'tree': 'tree', 'tree palm': 'tree', 'palm': 'tree',
            'forest': 'tree', 'pine': 'tree', 'wood': 'tree', 'evergreen': 'tree',
            'tree deciduous': 'tree', 'tree city': 'tree',

            'truck': 'truck', 'lorry': 'truck', 'truck pickup': 'truck',
            'cargo': 'truck', 'delivery': 'truck', 'moving': 'truck',
            'truck fast': 'truck', 'truck front': 'truck', 'truck monster': 'truck',

            'umbrella': 'umbrella', 'parasol': 'umbrella', 'rain': 'umbrella',
            'umbrella beach': 'umbrella',

            'water': 'water', 'droplet': 'water', 'tint': 'water',
            'water ladder': 'water', 'drop': 'water', 'ocean': 'water', 'sea': 'water',
            'wave': 'water', 'droplet slash': 'water'
        }

        try:
            import numpy as np
            raw_bytes = target_icon_bytes if target_icon_bytes else full_box_png_bytes
            square_img = self._prep_captcha_image(raw_bytes)

            # Chuẩn hóa options -> canonical (dùng chung cho ONNX lẫn kênh tự học)
            canonicals = []
            for opt_str in clean_opts:
                # 1. Tra cứu trực tiếp trong từ điển ánh xạ
                canonical = CANONICAL_MAP.get(opt_str)
                if not canonical:
                    # 2. Thử tách từng từ trong tên option để tìm kiếm
                    for token in opt_str.split():
                        if token in CANONICAL_MAP:
                            canonical = CANONICAL_MAP[token]
                            break
                canonicals.append(canonical or opt_str)

            # Kênh tự học: template matching từ các captcha đã verify ĐÚNG
            learned_scores = None
            if square_img is not None and getattr(self, 'learned_templates', None):
                q_vec = self._learned_vec(square_img)
                learned_scores = []
                for canonical in canonicals:
                    tmpl = self.learned_templates.get(canonical)
                    learned_scores.append(float(np.dot(q_vec, tmpl)) if tmpl is not None else 0.0)

                # TẮT short-circuit: luôn chạy ONNX để đảm bảo độ chính xác tối đa
                # (template pixel 32x32 yếu hơn ONNX semantic; sai 1 captcha tốn cả vòng request)

            have_onnx = getattr(self, 'onnx_net', None) is not None or getattr(self, 'onnx_session', None) is not None
            if have_onnx and square_img is not None:
                probs = self._infer_probs_tta(square_img)

                sim_scores = []
                for opt_i, canonical in enumerate(canonicals):
                    opt_str = clean_opts[opt_i]
                    score = -1.0
                    if hasattr(self, 'class_to_idx') and canonical in self.class_to_idx:
                        score = float(probs[self.class_to_idx[canonical]])
                    elif hasattr(self, 'ref_embeddings') and canonical in self.ref_embeddings:
                        score = float(np.dot(probs, self.ref_embeddings[canonical]))
                    else:
                        # 3. Fuzzy search: tìm xem có nhãn chuẩn nào là từ con trong option không
                        for c_name, c_idx in getattr(self, 'class_to_idx', {}).items():
                            if c_name in opt_str or opt_str in c_name:
                                score = max(score, float(probs[c_idx]) * 0.92)
                    sim_scores.append(score)

                def _zscore(vals):
                    arr = np.asarray(vals, dtype=np.float64)
                    sd = float(arr.std())
                    return (arr - float(arr.mean())) / (sd if sd > 1e-9 else 1.0)

                total_learned = sum(getattr(self, '_learned_cnt', {}).values())
                w_learn = min(0.20, 0.10 + 0.002 * total_learned) if learned_scores else 0.0
                z_sim = _zscore(sim_scores)
                if w_learn > 0.0:
                    final_scores = (1.0 - w_learn) * z_sim + w_learn * _zscore(learned_scores)
                else:
                    final_scores = np.asarray(z_sim, dtype=np.float64)

                best_idx = int(np.argmax(final_scores))
                onnx_best_idx = int(np.argmax(z_sim))
                if best_idx != onnx_best_idx:
                    print(f"  [⚠️ Captcha] Template tự học lật kết quả ONNX: '{clean_opts[onnx_best_idx]}' -> '{clean_opts[best_idx]}'")
                self._captcha_last_canonical = canonicals[best_idx] if canonicals else None
                if len(final_scores) > 1:
                    top2 = np.partition(final_scores, -2)[-2:]
                    margin = float(top2.max() - top2.min())
                    if margin < 0.08:
                        order = np.argsort(final_scores)[::-1]
                        print(f"  [⚠️ Captcha] Độ tin cậy thấp (margin {margin:.3f}): '{clean_opts[order[0]]}' vs '{clean_opts[order[1]]}'")
                return (best_idx, options[best_idx])
        except Exception as e:
            pass
        if options:
            self._captcha_last_canonical = _normalize_opt(options[0])
        return (0, options[0])

    def _fetch_captcha_bundle(self, c_session, go_url):
        """Tải chuỗi captcha: GET /captcha -> GET /cc/*.js -> GET ảnh.
        Trả về dict bundle hoặc None (đã tự sleep + log khi lỗi, giống luồng cũ)."""
        try:
            r_cap = c_session.get('https://cryptolinkforearn.com/captcha', headers={'Referer': go_url}, timeout=(8, 16))
        except Exception:
            time.sleep(0.2)
            return None

        if r_cap.status_code == 429:
            wait_t = random.uniform(4.0, 6.0)
            print(f'  [⏳] Cryptolink giới hạn tốc độ IP khi nạp captcha (HTTP 429). Giãn cách {wait_t:.1f}s...')
            time.sleep(wait_t)
            return None
        m_cc = re.search(r'src\s*=\s*["\']([^"\']+/cc/[^"\']+)["\']', r_cap.text)
        if not m_cc:
            print('  [-] Đang nạp lại script captcha...')
            time.sleep(0.2)
            return None
        cc_url = m_cc.group(1)
        try:
            r_cc = c_session.get(cc_url, headers={'Referer': go_url}, timeout=(8, 16))
        except Exception:
            time.sleep(0.2)
            return None

        if r_cc.status_code == 429:
            wait_t = random.uniform(4.0, 6.0)
            print(f'  [⏳] Cryptolink giới hạn tốc độ IP khi đọc cấu trúc (HTTP 429). Giãn cách {wait_t:.1f}s...')
            time.sleep(wait_t)
            return None
        cc_text = r_cc.text
        m_opts = re.search(r'const\s+captchaData\s*=\s*\{"options":(\[[^\]]+\])\};', cc_text)
        m_img = re.search(r'<img\s+src="([^"]+)"', cc_text)
        m_inp = re.search(r'<input\s+type="hidden"\s+id="([^"]+)"\s+name="([^"]+)"', cc_text)
        m_xhr = re.search(r'xhr\.open\("POST",\s*"([^"]+)"', cc_text)
        m_send = re.search(r'xhr\.send\((.*?)\)', cc_text)
        if not (m_opts and m_img and m_inp and m_xhr and m_send):
            print('  [-] Không đọc được cấu trúc captcha, thử lại...')
            time.sleep(0.2)
            return None
        options = json.loads(m_opts.group(1))
        img_rel = m_img.group(1)
        img_url = f'https://cryptolinkforearn.com{img_rel}' if img_rel.startswith('/') else img_rel
        token_field_name = m_inp.group(2)
        verify_endpoint = m_xhr.group(1)
        verify_url = f'https://cryptolinkforearn.com{verify_endpoint}' if verify_endpoint.startswith('/') else verify_endpoint
        send_expr = m_send.group(1)
        m_flag = re.search(r'if\s*\(\s*response\.([a-zA-Z0-9_]+)', cc_text)
        success_flag_key = m_flag.group(1) if m_flag else None
        m_token_prop = re.search(r'\.value\s*=\s*response\.([a-zA-Z0-9_]+)', cc_text)
        token_prop_key = m_token_prop.group(1) if m_token_prop else None

        try:
            r_img = c_session.get(img_url, headers={'Referer': go_url}, timeout=(8, 16))
            img_bytes = r_img.content
        except Exception:
            time.sleep(0.2)
            return None

        return {
            'options': options,
            'img_bytes': img_bytes,
            'token_field_name': token_field_name,
            'verify_url': verify_url,
            'send_expr': send_expr,
            'success_flag_key': success_flag_key,
            'token_prop_key': token_prop_key,
        }

    def _consume_prefetched_bundle(self):
        """Lấy bundle captcha đã prefetch; hết hạn sau 30s thì hủy."""
        bundle = getattr(self, '_prefetched_bundle', None)
        self._prefetched_bundle = None
        if not bundle:
            return None
        # Bundle được prefetch trước MrBit; phải sống sót qua ~2 phút giải link999
        if time.time() - getattr(self, '_prefetched_bundle_ts', 0.0) > 150.0:
            return None
        return bundle

    def _prefetch_captcha_bundle(self):
        """Tải sẵn chuỗi captcha trong lúc chờ MrBit (~5s) để nhiệm vụ sau giải ngay."""
        try:
            if getattr(self, '_prefetch_busy', False) or getattr(self, '_prefetched_bundle', None):
                return
            self._prefetch_busy = True

            def _work():
                try:
                    bundle = self._fetch_captcha_bundle(
                        self.session, f'https://cryptolinkforearn.com/link/go/{self.mission_id}')
                    if bundle:
                        self._prefetched_bundle = bundle
                        self._prefetched_bundle_ts = time.time()
                except Exception:
                    pass
                finally:
                    self._prefetch_busy = False

            threading.Thread(target=_work, daemon=True).start()
        except Exception:
            pass

    def step1_pure_request_get_task_link(self, preferred_id=None):
        self.sync_cookies_to_session()
        c_session = self.session
        c_session.headers.update({
            'User-Agent': MOBILE_UA,
            'Referer': 'https://cryptolinkforearn.com/links',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8',
            'Accept-Language': 'vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7'
        })
        if preferred_id is None:
            preferred_id = getattr(self, 'mission_id', 819) or 819
        target_ids = [preferred_id]
        task_link = None
        max_retries = 15
        if hasattr(self, 'worker_id') and self.worker_id and self.worker_id > 1:
            time.sleep((self.worker_id - 1) * 1.5)
        for current_id in target_ids:
            go_url = f'https://cryptolinkforearn.com/link/go/{current_id}'
            page_loaded = False
            csrf_token = None
            max_retries = 20
            links_redirect_count = 0

            for attempt in range(1, max_retries + 1):
                # 1. Chỉ tải lại toàn bộ trang web nhiệm vụ khi chưa tải hoặc phiên trước gặp lỗi
                if not page_loaded or not csrf_token:
                    try:
                        r_page = c_session.get(go_url, allow_redirects=False, timeout=(8, 18))
                    except Exception as e:
                        print(f'  [!] Lỗi kết nối Cryptolink ({e}), thử lại...')
                        time.sleep(1.0)
                        page_loaded = False
                        continue
                    if r_page.status_code == 302:
                        loc = r_page.headers.get('Location', '')
                        if '/login' in loc:
                            print('  [!] Phiên đăng nhập Cryptolink hết hạn. Đang tự động đăng nhập lại...')
                            self.auto_login_and_save_cookies()
                            time.sleep(1)
                            page_loaded = False
                            continue
                        if '/links' in loc:
                            if self.check_if_link_exhausted(current_id):
                                print(f'  [🛑] Nhiệm vụ #{current_id} ĐÃ HẾT LƯỢT CHO HÔM NAY!')
                                return 'OUT_OF_LINKS'
                            links_redirect_count += 1
                            if links_redirect_count >= 2:
                                print(f'  [⏳] Nhiệm vụ #{current_id} bị Cooldown 2 lần trên IP này ➜ Cần xoay IP mới...')
                                return None
                            print(f'  [⏳] Nhiệm vụ #{current_id} đang Cooldown, chờ 15s...')
                            time.sleep(15)
                            page_loaded = False
                            continue
                        task_link = loc
                        break
                    if r_page.status_code == 429:
                        wait_t = random.uniform(4.0, 6.0)
                        print(f'  [⏳] Giới hạn tốc độ IP (HTTP 429), chờ {wait_t:.1f}s...')
                        time.sleep(wait_t)
                        page_loaded = False
                        continue
                    if r_page.status_code != 200:
                        print(f'  [-] Mã phản hồi {r_page.status_code}, thử lại...')
                        time.sleep(1.0)
                        page_loaded = False
                        continue
                    m_token = re.search(r'name="_token"\s+value="([^"]+)"', r_page.text)
                    if not m_token:
                        print('  [-] Không tìm thấy _token, thử lại...')
                        time.sleep(0.3)
                        page_loaded = False
                        continue
                    csrf_token = m_token.group(1)
                    page_loaded = True

                # 2. Nạp captcha: ưu tiên bundle đã prefetch trong lúc chờ MrBit, không thì tải trực tiếp
                bundle = self._consume_prefetched_bundle() if attempt == 1 else None
                if bundle is None:
                    bundle = self._fetch_captcha_bundle(c_session, go_url)
                if bundle is None:
                    page_loaded = False
                    continue
                options = bundle['options']
                img_bytes = bundle['img_bytes']
                token_field_name = bundle['token_field_name']
                verify_url = bundle['verify_url']
                send_expr = bundle['send_expr']
                success_flag_key = bundle['success_flag_key']
                token_prop_key = bundle['token_prop_key']

                idx, name = self.solve_captcha_full_box_ai(img_bytes, options, target_icon_bytes=img_bytes)
                clean_icon = re.sub(r'\b(icon-option|fas|far|fab|fa-)\b', '', name).replace('fa-', '').strip()
                print(f"  [1a] Giải Icon Captcha {current_id} (lần {attempt}) ➜ Icon: '{clean_icon}'")
                string_literals = re.findall(r'["\']([^"\']*)["\']', send_expr)
                combined_str = ''.join(string_literals)
                post_data = {'_token': csrf_token}
                for part in combined_str.split('&'):
                    if '=' in part:
                        k, v = part.split('=', 1)
                        k = k.strip()
                        v = v.strip()
                        if k and k != '_token':
                            post_data[k] = v
                m_idx_name = re.search(r'([a-zA-Z0-9_]+)=\s*["\']?\s*\+\s*iconIndex', send_expr)
                idx_field_name = m_idx_name.group(1) if m_idx_name else 'iacfga'
                post_data[idx_field_name] = str(idx)

                try:
                    r_verify = c_session.post(
                        verify_url,
                        data=post_data,
                        headers={
                            'Origin': 'https://cryptolinkforearn.com',
                            'Referer': go_url,
                            'Accept': '*/*',
                            'X-Requested-With': 'XMLHttpRequest',
                            'Content-Type': 'application/x-www-form-urlencoded'
                        },
                        timeout=(8, 16)
                    )
                except Exception as e:
                    time.sleep(0.2)
                    continue

                if r_verify.status_code == 429:
                    wait_t = random.uniform(4.0, 6.0)
                    print(f'  [⏳] Cryptolink giới hạn tốc độ khi xác thực (HTTP 429). Giãn cách {wait_t:.1f}s...')
                    time.sleep(wait_t)
                    page_loaded = False
                    continue
                try:
                    verify_json = r_verify.json()
                except Exception:
                    time.sleep(0.1)
                    continue
                is_success = (success_flag_key and verify_json.get(success_flag_key) is True) or any(v is True for v in verify_json.values())
                if not is_success:
                    print(f'  [-] Captcha chưa đúng, nạp ngay captcha mới (Lần {attempt + 1}/{max_retries})...')
                    time.sleep(0.08)
                    continue
                try:
                    self._save_learned_captcha(img_bytes, getattr(self, '_captcha_last_canonical', None) or clean_icon)
                except Exception:
                    pass
                captcha_solution_token = verify_json.get(token_prop_key) if token_prop_key else None
                if not captcha_solution_token:
                    for k, v in verify_json.items():
                        if isinstance(v, str) and len(v) > 10:
                            captcha_solution_token = v
                            break
                if not captcha_solution_token:
                    time.sleep(0.2)
                    page_loaded = False
                    continue
                form_data = {
                    '_token': csrf_token,
                    token_field_name: captcha_solution_token
                }
                r_submit = c_session.post(
                    go_url,
                    data=form_data,
                    headers={
                        'Origin': 'https://cryptolinkforearn.com',
                        'Referer': go_url,
                        'Content-Type': 'application/x-www-form-urlencoded'
                    },
                    allow_redirects=False,
                    timeout=20
                )
                for c_name, c_val in c_session.cookies.items():
                    self.session.cookies.set(c_name, c_val, domain='cryptolinkforearn.com')
                self.update_cookies_file(dict(self.session.cookies.items()))
                if r_submit.status_code == 302:
                    redir = r_submit.headers.get('Location', '')
                    if redir:
                        if 'mrbit' in redir or 'cryptolinkforearn.com' not in redir:
                            task_link = redir
                            break
                if r_submit.status_code == 429:
                    wait_t = random.uniform(4.0, 6.0)
                    print(f'  [⏳] Gửi biểu mẫu bị giới hạn 429. Giãn cách {wait_t:.1f}s...')
                    time.sleep(wait_t)
                    task_link = None
                    page_loaded = False
                    continue
                if r_submit.url and ('mrbit' in r_submit.url or 'cryptolinkforearn.com' not in r_submit.url):
                    task_link = r_submit.url
                    break
                if not task_link:
                    page_loaded = False
                    continue
            if task_link:
                break
        if task_link and 'mrbit' in task_link:
            # Tải sẵn captcha của nhiệm vụ kế tiếp trong ~5s chờ MrBit
            self._prefetch_captcha_bundle()
            return self.step2_bypass_mrbit(task_link)
        if task_link:
            print(f'  [1b] Link nhiệm vụ: {task_link}')
        return task_link

    def step1_and_step2_get_task_link(self):
        for attempt in range(3):
            try:
                req_link = self.step1_pure_request_get_task_link()
                if req_link == 'OUT_OF_LINKS':
                    return 'OUT_OF_LINKS'
                if req_link and 'cryptolinkforearn.com' not in req_link:
                    return req_link
                if getattr(self, '_mrbit_http_403_detected', False):
                    return None
                if attempt < 2:
                    wait_s = random.uniform(3.5, 5.0)
                    print(f'  [🔄] Đợi {wait_s:.1f}s giãn cách an toàn thử lại nhận nhiệm vụ (Lần {attempt + 2}/3)...')
                    time.sleep(wait_s)
            except Exception as e:
                print(f'  [!] Thuần request gặp lỗi ({e}).')
                if attempt < 2:
                    time.sleep(3)
        return None

    def step2_bypass_mrbit(self, mrbit_url):
        task_link = None
        mrbit_http_403 = False
        self._mrbit_http_403_detected = False
        # Giãn cách siêu nhẹ (chỉ cần 0.5s - 1.0s vì mỗi lượt đã đổi IP mới toanh)
        last_ts = getattr(self, '_last_mrbit_ts', 0.0)
        elapsed_since = time.time() - last_ts
        if elapsed_since < 0.8:
            time.sleep(max(0.1, 0.8 - elapsed_since))
        self._last_mrbit_ts = time.time()
        print('  [1b] Đang vượt qua Mrbit')
        sys.stdout.flush()
        context = self.get_or_create_shared_browser_context()

        if context is None:
            # Fallback nếu khởi tạo context thường trực gặp lỗi
            with sync_playwright() as p:
                context = self.launch_persistent_mobile_context(p)
                return self._do_mrbit_bypass_page(context, mrbit_url, should_close_context=True)
        else:
            try:
                return self._do_mrbit_bypass_page(context, mrbit_url, should_close_context=False)
            except Exception as e_shared:
                if 'closed' in str(e_shared).lower() or 'target' in str(e_shared).lower():
                    # Nếu context cũ bị chết giữa chừng, reset và thử lại ngay bằng context mới
                    self.close_shared_browser()
                    context = self.get_or_create_shared_browser_context()
                    if context:
                        return self._do_mrbit_bypass_page(context, mrbit_url, should_close_context=False)
                raise e_shared

    def _do_mrbit_bypass_page(self, context, mrbit_url, should_close_context=False):
        task_link = None
        mrbit_http_403 = False
        page = None
        try:
            try:
                cookies_to_add = []
                for name, value in self.session.cookies.items():
                    cookies_to_add.append({
                        'name': name,
                        'value': value,
                        'domain': '.cryptolinkforearn.com',
                        'path': '/'
                    })
                if cookies_to_add:
                    context.add_cookies(cookies_to_add)
            except Exception:
                pass
            page = context.new_page()

            server_rejected = False

            def on_response(res):
                nonlocal task_link, server_rejected, mrbit_http_403
                if task_link:
                    return
                url_lower = res.url.lower()
                if 'mrbit' in url_lower or 'verify' in url_lower or 'gateway' in url_lower or 'task' in url_lower:
                    if res.status == 403:
                        server_rejected = True
                        mrbit_http_403 = True
                        sys.stdout.write(f'\n  [!] Máy chủ MrBit phản hồi lỗi: HTTP 403\n')
                        sys.stdout.flush()
                        return
                    if res.status >= 400:
                        server_rejected = True
                        sys.stdout.write(f'\n  [!] Máy chủ MrBit phản hồi lỗi: HTTP {res.status}\n')
                        sys.stdout.flush()
                        return
                    try:
                        data = res.json()
                        if isinstance(data, dict):
                            dest = (data.get('redirect_url') or 
                                    data.get('url') or 
                                    data.get('link') or 
                                    data.get('target') or 
                                    data.get('destination'))
                            if not dest and isinstance(data.get('data'), dict):
                                dest = (data['data'].get('redirect_url') or 
                                        data['data'].get('url') or 
                                        data['data'].get('link'))
                            if dest and isinstance(dest, str) and dest.startswith(('http://', 'https://')):
                                task_link = dest
                            elif data.get('error') or data.get('success') is False:
                                server_rejected = True
                                err_info = data.get('error') or data.get('message') or 'Thất bại'
                                sys.stdout.write(f'\n  [!] Máy chủ MrBit từ chối: {err_info}\n')
                                sys.stdout.flush()
                    except Exception:
                        pass

            page.on('response', on_response)
            try:
                page.route("**/*", lambda route: route.abort() if route.request.resource_type in ["media", "image", "font", "stylesheet"] else route.continue_())
            except Exception:
                pass
            try:
                resp = page.goto(mrbit_url, timeout=30000, wait_until='commit', referer=f'https://cryptolinkforearn.com/link/go/{getattr(self, "mission_id", 819)}')
                if resp and resp.status == 403:
                    server_rejected = True
                    mrbit_http_403 = True
                    sys.stdout.write('\n  [!] Máy chủ MrBit phản hồi lỗi: HTTP 403\n')
                    sys.stdout.flush()
                else:
                    try:
                        page.mouse.move(random.randint(140, 240), random.randint(200, 320), steps=2)
                        page.evaluate("() => { try { window.scrollBy(0, 16); setTimeout(() => window.scrollBy(0, -16), 30); } catch(e){} }")
                    except Exception:
                        pass
            except Exception:
                pass
            last_msg = ''
            tapped_captcha = False
            signing_start_time = None
            for i in range(250):
                if task_link or server_rejected:
                    break
                time.sleep(0.04)

                # 1. Kiểm tra URL chuyển tiếp tức thời do hook JS bắt được
                try:
                    captured = page.evaluate("() => window.__CAPTURED_TASK_LINK__ || ''")
                    if captured and isinstance(captured, str) and captured.startswith(('http://', 'https://')):
                        if 'mrbit' not in captured and 'cryptolinkforearn.com' not in captured:
                            task_link = captured
                            break
                except Exception:
                    pass

                # 2. Kiểm tra URL thực tế của trang
                try:
                    curr = page.url
                    if ('link999' in curr or 'octolink' in curr or 
                        (curr.startswith(('http://', 'https://')) and 'mrbit' not in curr and 'cryptolinkforearn.com' not in curr and 'about:blank' not in curr)):
                        task_link = curr
                        break
                except Exception:
                    pass

                if task_link or server_rejected:
                    break

                # 3. Đọc tiến trình và phản hồi trạng thái từ DOM của cổng MrBit
                msg = ''
                err_txt = ''
                try:
                    status_txt = page.evaluate("() => document.getElementById('status') ? document.getElementById('status').textContent.trim() : ''")
                    err_txt = page.evaluate("() => document.getElementById('error-box') ? document.getElementById('error-box').textContent.trim() : ''")
                    msg = status_txt or err_txt
                    if msg and msg != last_msg:
                        last_msg = msg
                except Exception:
                    pass

                # Nếu cổng trả lỗi rõ ràng, ngắt sớm
                if err_txt and ('thất bại' in err_txt.lower() or 'fail' in err_txt.lower() or 'invalid' in err_txt.lower()):
                    sys.stdout.write(f'\n  [!] Cổng MrBit phản hồi lỗi: {err_txt}\n')
                    sys.stdout.flush()
                    break

                # 4. Tương tác an toàn: Không chạm/tap khi quy trình PoW/reCAPTCHA đang chạy tự động
                is_actively_running = any(k in msg.lower() for k in ['đang', 'quét', 'vân tay', 'giải', 'mật mã', 'recaptcha', 'ký số', 'kết nối', 'xác minh'])
                if not is_actively_running and not tapped_captcha:
                    try:
                        box = page.evaluate("""() => {
                            const el = document.getElementById('captcha-box');
                            if (!el) return null;
                            const r = el.getBoundingClientRect();
                            return { x: r.x, y: r.y, width: r.width, height: r.height };
                        }""")
                        if box and box.get('width', 0) >= 250 and box.get('height', 0) >= 50:
                            click_x = box['x'] + 32
                            click_y = box['y'] + box['height'] / 2
                            page.touchscreen.tap(click_x, click_y)
                            tapped_captcha = True
                        else:
                            for f in page.frames:
                                try:
                                    if 'challenges.cloudflare.com' in f.url or 'turnstile' in f.url:
                                        btn = f.locator('input[type=checkbox], #challenge-stage, .ctp-checkbox-label, label, span.mark')
                                        if btn.count() > 0:
                                            btn.first.click(timeout=1000)
                                            tapped_captcha = True
                                            break
                                except Exception:
                                    pass
                    except Exception:
                        pass

                # 5. Kiểm soát thời gian: Tuyệt đối không để kẹt ở bước ký số & kết nối máy chủ quá 5s
                is_signing = any(k in msg.lower() for k in ['ký số', 'ky so', 'kết nối', 'ket noi', 'signing', 'connect'])
                if is_signing:
                    if signing_start_time is None:
                        signing_start_time = time.time()
                elif msg and any(k in msg.lower() for k in ['thành công', 'hoàn thành', 'success', 'chuyển hướng', 'redirect']):
                    signing_start_time = None

                if signing_start_time is not None:
                    elapsed_signing = time.time() - signing_start_time
                    if elapsed_signing >= 5.0:
                        sys.stdout.write(f'\n  [!] Quá 5s ({elapsed_signing:.1f}s) tại bước ký số & kết nối máy chủ ➜ Tự động ngắt để thử lại/xoay IP!\n')
                        sys.stdout.flush()
                        break

            # Kiểm tra chốt lại trước khi đóng page
            if not task_link:
                try:
                    captured = page.evaluate("() => window.__CAPTURED_TASK_LINK__ || ''")
                    if captured and isinstance(captured, str) and captured.startswith(('http://', 'https://')):
                        if 'mrbit' not in captured and 'cryptolinkforearn.com' not in captured:
                            task_link = captured
                except Exception:
                    pass
            if not task_link:
                try:
                    for p_item in context.pages:
                        p_curr = p_item.url
                        if 'link999' in p_curr or 'octolink' in p_curr or (p_curr.startswith(('http://', 'https://')) and 'mrbit' not in p_curr and 'cryptolinkforearn.com' not in p_curr and 'about:blank' not in p_curr):
                            task_link = p_curr
                            break
                except Exception:
                    pass
        finally:
            if page:
                try:
                    page.close()
                except Exception:
                    pass
            if should_close_context:
                try:
                    context.close()
                except Exception:
                    pass

        if task_link:
            sys.stdout.write(f'\r  [1c] Vượt MrBit Gateway -> [✓] Đã nhận: {task_link}\n')
            sys.stdout.flush()
        else:
            print('\n  [-] Không lấy được link chuyển tiếp từ cổng MrBit')
            if mrbit_http_403:
                self._mrbit_http_403_detected = True
                print('  [🔄] MrBit báo HTTP 403 ➜ Sẽ tự động đổi mạng mới rồi nhận lại nhiệm vụ...')
                sys.stdout.flush()
        return task_link

    def step3_solve_link999(self, task_link):
        if not task_link or 'cryptolinkforearn.com' in task_link:
            print('  [!] Link nhiệm vụ không hợp lệ hoặc trỏ về Cryptolink, bỏ qua giải link.')
            return None
        if self.use_proxy and self.proxy_mgr:
            px = self.ensure_proxy_alive()
            if px:
                px_url = f'http://{px}'
                self.engine.session.proxies.update({'http': px_url, 'https': px_url})
        dest_url = self.engine.solve(task_link, auto_confirm=True, open_browser=False, show_card=False)
        if dest_url == 'IP_MISMATCH_RETRY' or (dest_url and 'IP_MISMATCH' in str(dest_url)):
            print('  [🌐] IP_MISMATCH (trùng IP) ➜ Mã NV KHÔNG bị blacklist! Đang đổi IP/Proxy mới...')
            sys.stdout.flush()
            if self.use_proxy and self.proxy_mgr and hasattr(self.proxy_mgr, 'get_current_or_new_proxy'):
                try:
                    new_proxy = self.proxy_mgr.get_current_or_new_proxy(force_new=True)
                    if new_proxy:
                        px_str = str(new_proxy)
                        px_url = px_str if px_str.startswith(('http://', 'https://')) else f'http://{px_str}'
                        self.session.proxies.update({'http': px_url, 'https': px_url})
                        if getattr(self, 'engine', None) is not None:
                            self.engine.session.proxies.update({'http': px_url, 'https': px_url})
                except Exception:
                    pass
            return None
        if dest_url == 'NO_TASK_CODE_35X' or (dest_url and 'NO_TASK_CODE' in str(dest_url)):
            print('  [⏸️] Link rút gọn 35 lần không tạo được mã NV (không ra linkhuongdan.online) ➜ Tạm dừng 60s chờ view hồi...')
            sys.stdout.flush()
            time.sleep(60)
            return None
        if dest_url == 'SKIPPED_FAVORITES':
            return 'SKIPPED_FAVORITES'
        if not dest_url or dest_url == 'RETRY_NEW_LINK' or not str(dest_url).startswith(('http://', 'https://')):
            return None
        return dest_url

    @staticmethod
    def _reward_response_succeeded(response):
        if response is None or response.status_code != 200:
            return False
        text = (response.text or '').lower()
        failure_markers = (
            'invalid token', 'token expired', 'token không hợp lệ',
            'swal2-error', 'action="error"', '"status":"error"'
        )
        if any(marker in text for marker in failure_markers):
            return False
        success_markers = (
            'swal2-html-container', 'swal2-success', 'nhận thưởng thành công',
            'reward success', 'successfully', 'cộng coin', 'coins', 'clc'
        )
        return any(marker in text for marker in success_markers)

    def step4_confirm_reward(self, dest_url, referer_link=None):
        self.sync_cookies_to_session()
        ref_origin = 'https://link999.app'
        if referer_link:
            try:
                p_ref = urllib.parse.urlparse(referer_link)
                if p_ref.scheme and p_ref.netloc:
                    ref_origin = f'{p_ref.scheme}://{p_ref.netloc}'
            except Exception:
                pass
        # Gửi xác nhận trực tiếp qua requests.Session (không qua curl_cffi vì không có Cloudflare và tránh kẹt socket cũ khi đổi IPv6)
        req_headers = {
            'Referer': referer_link or f'{ref_origin}/',
            'Origin': ref_origin,
            'User-Agent': MOBILE_UA,
            'Connection': 'close'
        }
        for _attempt in range(4):
            try:
                r_claim = self.session.get(dest_url, headers=req_headers, timeout=(8, 18), allow_redirects=True)
                if r_claim is not None:
                    _fb_low = (r_claim.text or '').lower()
                    if 'invalid token' in _fb_low or 'token expired' in _fb_low or 'token không hợp lệ' in _fb_low:
                        print('  [!] Token không hợp lệ hoặc IP đã đổi!')
                        return False
                if self._reward_response_succeeded(r_claim):
                    self.update_cookies_file(dict(self.session.cookies.items()))
                    print('Crypto xác nhận cộng tiền')
                    return True
                if _attempt < 3:
                    time.sleep(0.4 * (_attempt + 1))
            except Exception as e:
                if _attempt < 3:
                    time.sleep(0.4 * (_attempt + 1))
                    continue
                print(f'  [!] Gửi request nhận thưởng trực tiếp gặp lỗi: {e}')
        gc.collect()
        return False

    def run_single_cycle(self, current_run=1, successful_runs=0, target_str='?'):
        if self.use_proxy and self.proxy_mgr and self.proxy_mgr.current_proxy:
            net_str = f'KiotProxy [{self.proxy_mgr.current_proxy}]'
        else:
            net_str = 'Trực tiếp IPv6 / 4G'
        if not self.session_valid:
            if not self.check_is_logged_in():
                print(f'[*] [Worker #{self.worker_id}] Chưa có phiên riêng hoặc cookies hết hạn. Đang đăng nhập tự động qua KiotProxy...')
                self.auto_login_and_save_cookies()
            else:
                self.sync_cookies_to_session()
                self.session_valid = True
        else:
            self.sync_cookies_to_session()
        if self.last_balance is not None and self.last_balance != 'N/A':
            cur_bal = self.get_balance()
            if cur_bal != 'N/A':
                self.last_balance = cur_bal
        else:
            cur_bal = self.get_balance()
            if cur_bal != 'N/A':
                self.last_balance = cur_bal
                self.session_start_balance = cur_bal
        bal_str = f' | Số dư: {self.last_balance} CLC' if self.last_balance is not None and self.last_balance != 'N/A' else ''
        print(f'\n[#{current_run} | Mục tiêu: {target_str}{bal_str}] [Worker #{self.worker_id}] Mạng: {net_str}')
        task_link = self.step1_and_step2_get_task_link()
        if task_link == 'OUT_OF_LINKS':
            return 'OUT_OF_LINKS'
        if not task_link:
            print(f'  [-] Thất bại tại Bước 1 & 2 (Không lấy được link nhiệm vụ)')
            return False
        dest_url = self.step3_solve_link999(task_link)
        if dest_url == 'SKIPPED_FAVORITES':
            print(f'  [⭐] Nhiệm vụ không thuộc danh sách yêu thích ➜ Bỏ qua ngay để nhận nhiệm vụ khác...')
            return 'SKIPPED_FAVORITES'
        if not dest_url:
            print(f'  [-] Thất bại tại Bước 3 (Không giải được link999.app)')
            return False
        confirmed = self.step4_confirm_reward(dest_url, referer_link=task_link)
        if not confirmed:
            print(f'  [-] Thất bại tại Bước 4 (Xác nhận nhận thưởng không thành công)')
            return False
        time.sleep(0.3)
        new_bal = self.get_balance()
        if new_bal != 'N/A':
            old_f = parse_bal_float(self.last_balance)
            new_f = parse_bal_float(new_bal)
            diff_str = ''
            if old_f is not None and new_f is not None and new_f > old_f:
                diff_str = f' (+💰{new_f - old_f:.4f} CLC)'
            print(f'  [💰] Cập nhật số dư: {new_bal} CLC{diff_str}')
            self.last_balance = new_bal
        if self.use_proxy and self.proxy_mgr:
            ip_changed = self.proxy_mgr.record_solve_success()
            if ip_changed and self.proxy_mgr.current_proxy:
                px_url = f'http://{self.proxy_mgr.current_proxy}'
                self.session.proxies.update({'http': px_url, 'https': px_url})
                self.engine.session.proxies.update({'http': px_url, 'https': px_url})
                with OctoLinkCommercialEngine.SHARED_LIMIT_LOCK:
                    OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()
        return True

    def run(self, count=20, loop=True, sleep_between=10, stop_after_attempts=None):
        current_run = 0
        successful_runs = 0
        while True:
            current_run += 1
            if loop:
                target_str = 'VÔ TẬN'
            elif count is not None:
                target_str = f'{successful_runs}/{count}'
            else:
                target_str = 'VÔ TẬN'
            res = self.run_single_cycle(current_run=current_run, successful_runs=successful_runs, target_str=target_str)
            if res == 'OUT_OF_LINKS':
                print('\n================================================================================')
                print('🎉 [HOÀN TẤT TOÀN BỘ NHIỆM VỤ]: Đã hết link khả dụng cho hôm nay (Remaining = 0)!')
                print(f'🏆 Tổng số lượt thành công trong phiên này: {successful_runs} lượt.')
                print(f'💰 Số dư cuối cùng: {self.get_balance()} CLC')
                print('🛑 Worker tự động dừng và đóng an toàn.')
                print('================================================================================\n')
                return
            if res == 'SKIPPED_FAVORITES':
                time.sleep(0.5)
                continue
            if res is True:
                successful_runs += 1
            if not loop and count is not None and successful_runs >= count:
                print(f'\n[✓] Đã hoàn thành đủ {count} lượt nhận thưởng thành công!')
                return
            if stop_after_attempts is not None and current_run >= stop_after_attempts:
                print(f'\n[✓] Đã hoàn thành {current_run} lần thử theo yêu cầu; thành công {successful_runs} lượt.')
                return
            if sleep_between > 0:
                print(f'\n[⏳ NGHỈ NGƠI]: Chờ {sleep_between}s trước khi nhận nhiệm vụ kế tiếp (Bấm Ctrl+C để dừng)...')
                try:
                    time.sleep(sleep_between)
                except KeyboardInterrupt:
                    print(f'\n\n[🛑 ĐÃ DỪNG BỞI NGƯỜI DÙNG]: Tổng số lần chạy thành công: {successful_runs} lượt. Cảm ơn anh!')
                    return


def prompt_network_mode():
    print('\n===========================================================================')
    print('🌐 CHỌN PHƯƠNG THỨC KẾT NỐI MẠNG (CRYPTOLINK AUTO WORKER)')
    print('===========================================================================')
    default_key = ''
    saved_keys = []
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
                cfg = json.load(f)
                saved_keys = cfg.get('kiotproxy_keys', [])
                default_key = cfg.get('kiotproxy_key', '')
        except Exception:
            pass
    if not default_key:
        comm_path = os.path.join(SCRIPT_DIR, 'commercial_user_settings.json')
        if os.path.exists(comm_path):
            try:
                with open(comm_path, 'r', encoding='utf-8') as f:
                    c_cfg = json.load(f)
                    default_key = c_cfg.get('proxy_key', '')
            except Exception:
                pass
    if saved_keys and not default_key:
        default_key = saved_keys[0]
    has_key = bool(default_key)
    print('1. [Khuyên dùng] Sử dụng KiotProxy (Xoay IP tự động, chống block tài khoản)')
    print('2. Chạy TRỰC TIẾP qua mạng máy tính / Mạng 4G phát từ điện thoại (Không dùng Proxy)')
    print('---------------------------------------------------------------------------')
    mode_prompt = '👉 Nhập lựa chọn [1 hoặc 2, Enter = 1]: ' if has_key else '👉 Nhập lựa chọn [1 hoặc 2, Enter = 2]: '
    choice = input(mode_prompt).strip()
    if not choice:
        choice = '1' if has_key else '2'
    use_proxy = choice == '1'
    proxy_key = None
    if use_proxy:
        if saved_keys and len(saved_keys) > 1:
            print('\nDanh sách KiotProxy Keys đã lưu trong cấu hình:')
            for idx, k in enumerate(saved_keys, 1):
                mask = f'{k[:8]}...{k[-6:]}' if len(k) > 14 else k
                print(f'  {idx}. {mask}')
            print(f'  {len(saved_keys) + 1}. Nhập API Key mới')
            sel_str = input(f'👉 Chọn Key [Enter = 1]: ').strip()
            sel_idx = int(sel_str) - 1 if sel_str.isdigit() else 0
            if 0 <= sel_idx < len(saved_keys):
                chosen_key = saved_keys[sel_idx]
                print(f'[✓] Đã chọn Key: {chosen_key}')
                use_proxy = True
                proxy_key = chosen_key
            else:
                new_k = input('👉 Nhập API Key KiotProxy mới: ').strip()
                if new_k:
                    proxy_key = new_k
                    use_proxy = True
                elif default_key:
                    proxy_key = default_key
                    use_proxy = True
                else:
                    use_proxy = False
        elif default_key:
            mask = f'{default_key[:8]}...{default_key[-6:]}' if len(default_key) > 14 else default_key
            ans = input(f'👉 Sử dụng Key KiotProxy đã lưu ({mask})? [Enter = Dùng, nhập key mới nếu muốn đổi]: ').strip()
            if not ans:
                proxy_key = default_key
                use_proxy = True
            else:
                proxy_key = ans
                use_proxy = True
        else:
            new_k = input('👉 Nhập API Key KiotProxy: ').strip()
            if new_k:
                proxy_key = new_k
                use_proxy = True
            else:
                print('[-] Không có API Key KiotProxy, chuyển sang chế độ chạy TRỰC TIẾP.')
                use_proxy = False
    if not use_proxy:
        print('[✓] Chế độ đã chọn: Chạy TRỰC TIẾP qua mạng IPv6 / 4G (Không sử dụng Proxy)')
    switch_after = 3
    if use_proxy:
        sw_in = input('\n👉 Đổi IP sau bao nhiêu link thành công? [Nhấn Enter chọn mặc định 3]: ').strip()
        if sw_in.isdigit() and int(sw_in) > 0:
            switch_after = int(sw_in)
            print(f'[✓] Đã đặt đổi IP sau mỗi: {switch_after} link')
    custom_gemini = None
    return (use_proxy, proxy_key, switch_after, custom_gemini)


def prompt_account_selection(worker=None):
    print('\n===========================================================================')
    print('👤 XÁC THỰC TÀI KHOẢN CRYPTOLINK')
    print('===========================================================================')
    saved_email = worker.email if worker else ''
    has_valid_session = worker.check_is_logged_in() if worker else False
    if has_valid_session and saved_email:
        print(f'[✓] Đang lưu phiên đăng nhập của tài khoản: {saved_email}')
        ans = input("👉 Bạn có muốn tiếp tục dùng tài khoản này? (Enter = Có, 'n' = Đổi tài khoản khác): ").strip().lower()
        if ans != 'n':
            print(f'[✓] Tiếp tục sử dụng tài khoản: {saved_email}')
            return True
    print('\n---------------------------------------------------------------------------')
    print('🔑 ĐĂNG NHẬP TÀI KHOẢN CRYPTOLINK MỚI')
    print('---------------------------------------------------------------------------')
    email_prompt = f'📧 Nhập Email tài khoản Cryptolink [Enter để giữ {saved_email}]: ' if saved_email else '📧 Nhập Email tài khoản Cryptolink: '
    new_email = input(email_prompt).strip()
    if not new_email and saved_email:
        new_email = saved_email
    if not new_email:
        print('[!] Email không được để trống!')
        return False
    new_pass = input('🔑 Nhập Mật khẩu tài khoản: ').strip()
    if not new_pass and new_email == saved_email and worker and worker.password:
        new_pass = worker.password
    if not new_pass:
        print('[!] Mật khẩu không được để trống!')
        return False
    print(f'[*] Đang thực hiện đăng nhập cho tài khoản: {new_email}...')
    success = worker.auto_login_and_save_cookies(email=new_email, password=new_pass) if worker else False
    if success:
        print(f'[🎉] Đã lưu phiên làm việc của tài khoản {new_email} thành công!')
        return True
    print('[!] Đăng nhập thất bại. Vui lòng kiểm tra lại Email và Mật khẩu.')
    return False


def run_worker_main():
    parser = argparse.ArgumentParser(description='Cryptolink Fully Automated Mission Solver')
    parser.add_argument('--count', type=int, default=None, help='Số lượt nhiệm vụ cần thực hiện (nếu không chỉ định sẽ chạy liên tục tới khi tắt)')
    parser.add_argument('--loop', action='store_true', default=True, help='Chạy lặp lại liên tục không giới hạn (mặc định: BẬT)')
    parser.add_argument('--once', action='store_true', help='Chỉ chạy đúng 1 lần rồi dừng')
    parser.add_argument('--sleep', type=int, default=0, help='Thời gian chờ giữa các nhiệm vụ (giây, mặc định: 0)')
    parser.add_argument('--visible', action='store_true', help='Hiển thị cửa sổ trình duyệt trên màn hình (mặc định: chạy ẩn ngoài màn hình)')
    parser.add_argument('--proxy-key', type=str, default=None, help='Chỉ định key KiotProxy cụ thể muốn dùng')
    parser.add_argument('--no-proxy', '--direct', '--ipv6', dest='no_proxy', action='store_true', help='Ép chạy trực tiếp qua mạng máy / 4G (bỏ qua KiotProxy)')
    parser.add_argument('--worker-id', type=int, default=None, help='ID định danh của Worker (dùng khi chạy đa luồng nhiều cửa sổ song song)')
    parser.add_argument('--switch-after', type=int, default=None, help='Số lượt giải thành công trước khi đổi IP Proxy (mặc định: 3)')
    parser.add_argument('--no-prompt', action='store_true', help='Bỏ qua màn hình hỏi đăng nhập (dùng cho chạy ngầm tự động)')
    parser.add_argument('--custom-gemini', '--gemini-key', dest='custom_gemini', type=str, default=None, help='Chỉ định key Gemini API riêng')
    parser.add_argument('--custom-groq', '--groq-key', dest='custom_groq', type=str, default=None, help='Chỉ định key Groq API riêng')
    parser.add_argument('--menu', action='store_true', help='Luôn hiển thị menu chọn phương thức mạng trước khi chạy')
    parser.add_argument('--internal-run', action='store_true', help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.once:
        is_loop = False
        target_count = 1
    elif args.count:
        is_loop = False
        target_count = args.count
    else:
        is_loop = args.loop
        target_count = None
    use_proxy = not args.no_proxy
    proxy_key = args.proxy_key
    switch_after = args.switch_after
    custom_gemini = args.custom_gemini
    custom_groq = args.custom_groq
    if args.menu or (sys.stdin.isatty() and not args.no_proxy and not args.proxy_key and not args.no_prompt and args.count is None):
        use_proxy, proxy_key, switch_after, custom_gemini = prompt_network_mode()
    worker_id, slot_lock_handle = acquire_worker_slot(preferred_id=args.worker_id)
    print(f'\n[*] [⚡ ĐA TIẾN TRÌNH]: Khởi chạy Worker #{worker_id} (Dùng profile riêng cryptolink_mobile_profile_{worker_id})')
    worker = CryptolinkAutoWorker(
        hidden=not args.visible,
        proxy_key=proxy_key,
        worker_id=worker_id,
        use_proxy=use_proxy,
        switch_after_solves=switch_after,
        custom_gemini_key=custom_gemini,
        custom_groq_key=custom_groq
    )
    worker.slot_lock = slot_lock_handle
    if sys.stdin.isatty() and not args.no_prompt:
        prompt_account_selection(worker)
    worker.run(count=target_count, loop=is_loop, sleep_between=args.sleep, stop_after_attempts=1 if args.once else None)


def main():
    current_file_path = os.path.abspath(__file__).replace('\\', '/').lower()
    if 'commercial_release' in current_file_path:
        is_authorized = os.environ.get('CRYPTOLINK_INTERNAL_LAUNCH') == '1' or '--internal-run' in sys.argv
        if not is_authorized:
            print('\n===========================================================================')
            print('  [!] THÔNG BÁO BẢO MẬT: ĐÂY LÀ MODULE NỘI BỘ (INTERNAL ENGINE MODULE)!')
            print('  [!] Không thể khởi chạy độc lập tệp tin này bằng cách click trực tiếp vào file.')
            print('  👉 Vui lòng khởi động công cụ bằng cách click đúp vào: CHAY_TOOL.bat')
            print('===========================================================================\n')
            try:
                input('Nhấn phím Enter để thoát...')
            except Exception:
                pass
            sys.exit(0)
    run_worker_main()


if __name__ == '__main__':
    main()
