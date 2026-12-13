# -*- coding: utf-8 -*-
"""
TOOL CHẠY NGẦM KHÔNG GIAO DIỆN (CONSOLE / HEADLESS RUNNER)
- Cho phép xác nhận hoặc nhập tài khoản CryptoLink (Gmail & Mật khẩu).
- Cho phép lựa chọn chế độ xoay mạng: [1] AUTO IPv6 hoặc [2] AUTO TMAC.
- Tự động xóa sạch log sau khi chọn chế độ và xóa log lượt cũ trước khi giải lượt mới.
- Tự động nhận nhiệm vụ từ CryptoLink (#819).
- Giải link qua lõi OctoLink với bộ lọc mã yêu thích (từ favorite_tasks.json).
- Tự động xác nhận nhận thưởng và cập nhật số dư.
- Tự động xoay IP (IPv6 hoặc TMAC) sau mỗi lượt để tránh giới hạn và cooldown.
- Hỗ trợ điều khiển qua Telegram: hẹn giờ tắt, xem/set mã yêu thích, trạng thái.
- Không mở cửa sổ giao diện Tkinter (0% lag, chạy cực nhẹ trong Terminal / CMD / PowerShell).
"""
import sys, os, time, json, threading, requests, datetime

CURRENT_DIR = os.path.dirname(os.path.abspath(__file__))
GUEST1_DIR = os.path.join(CURRENT_DIR, 'Guest1')
sys.path.insert(0, CURRENT_DIR)
if os.path.exists(GUEST1_DIR):
    sys.path.insert(0, GUEST1_DIR)

# 1. Nạp Lõi Giải Link và Hàm đổi mạng từ 111(port50004).pyw mà không bật giao diện GUI Tkinter
import importlib.util
pyw_path = os.path.join(CURRENT_DIR, '111(port50004).pyw')
spec = importlib.util.spec_from_file_location('engine_mod', pyw_path)
mod = importlib.util.module_from_spec(spec)
mod.ensure_gui_admin = lambda *args, **kwargs: True
try:
    spec.loader.exec_module(mod)
except SystemExit:
    pass

OctoLinkCommercialEngine = getattr(mod, 'OctoLinkCommercialEngine')
KiotProxyApp = getattr(mod, 'KiotProxyApp', None)
run_ipv6_change = getattr(mod, 'run_ipv6_change', None)
run_mac_change = getattr(mod, 'run_mac_change', None)
_save_rotate_mode = getattr(mod, '_save_rotate_mode', None)
_load_rotate_mode = getattr(mod, '_load_rotate_mode', None)

# Telegram Configuration (lấy từ module 111(port50004).pyw)
TELEGRAM_DEFAULT_TOKEN = getattr(mod, 'TELEGRAM_DEFAULT_TOKEN', '')
TELEGRAM_DEFAULT_CHAT = getattr(mod, 'TELEGRAM_DEFAULT_CHAT', '')
TELEGRAM_CONTROL_CHAT = getattr(mod, 'TELEGRAM_CONTROL_CHAT', '')
TELEGRAM_CONTROL_CHANNEL = getattr(mod, 'TELEGRAM_CONTROL_CHANNEL', '')
TELEGRAM_ALT_TOKEN = getattr(mod, 'TELEGRAM_ALT_TOKEN', '')
TELEGRAM_ALT_CHAT = getattr(mod, 'TELEGRAM_ALT_CHAT', '')

TELEGRAM_BOT_CHAT_PAIRS = getattr(mod, 'TELEGRAM_BOT_CHAT_PAIRS', None) or [
    pair for pair in (
        (TELEGRAM_DEFAULT_TOKEN, TELEGRAM_DEFAULT_CHAT),
        (TELEGRAM_ALT_TOKEN, TELEGRAM_ALT_CHAT),
    ) if pair[0] and pair[1]
]

TELEGRAM_TOKEN_BY_CHAT = {
    str(chat): token
    for token, chat in (
        *TELEGRAM_BOT_CHAT_PAIRS,
        (TELEGRAM_DEFAULT_TOKEN, TELEGRAM_CONTROL_CHAT),
        (TELEGRAM_DEFAULT_TOKEN, TELEGRAM_CONTROL_CHANNEL),
    )
    if token and chat
}
TELEGRAM_KNOWN_CHAT_IDS = frozenset(TELEGRAM_TOKEN_BY_CHAT)

def _telegram_token_for_chat(chat_id):
    return TELEGRAM_TOKEN_BY_CHAT.get(str(chat_id), TELEGRAM_DEFAULT_TOKEN)

# Telegram Control Variables
_telegram_stop_event = threading.Event()
_telegram_update_offset = 0
_telegram_error_logged = False
_shutdown_target_time = None
_shutdown_enabled = False

# 2. Nạp Worker CryptoLink động (tránh cảnh báo tĩnh missing-import từ linter/IDE)
def get_cryptolink_worker_class():
    if KiotProxyApp and hasattr(KiotProxyApp, '_get_cryptolink_worker_class'):
        cls = KiotProxyApp._get_cryptolink_worker_class()
        if cls:
            return cls
    for cand in [CURRENT_DIR, GUEST1_DIR, os.path.join(CURRENT_DIR, 'Guest1', 'Guest1')]:
        worker_file = os.path.join(cand, 'cryptolink_auto_worker.py')
        if os.path.exists(worker_file):
            if cand not in sys.path:
                sys.path.insert(0, cand)
            try:
                import importlib
                cl_mod = importlib.import_module("cryptolink_auto_worker")
                return getattr(cl_mod, "CryptolinkAutoWorker", None)
            except Exception:
                pass
    return None

CryptolinkAutoWorker = get_cryptolink_worker_class()

FAVORITE_TASKS_FILE = os.path.join(CURRENT_DIR, 'favorite_tasks.json')

# Trạng thái hiển thị ở dòng đầu tiên của terminal: Tên gmail - Số CLC - Time cập nhật
TERMINAL_STATUS = {
    "email": "",
    "balance": "0.0",
    "updated_at": ""
}

def update_terminal_status(email=None, balance=None):
    if email:
        TERMINAL_STATUS["email"] = str(email)
    if balance is not None and str(balance) != "N/A":
        TERMINAL_STATUS["balance"] = str(balance)
    TERMINAL_STATUS["updated_at"] = time.strftime("[%H:%M:%S]")

def to_fullwidth(text):
    """Chuyển đổi ký tự sang Unicode Fullwidth (kích thước bề rộng x2)"""
    return ''.join(chr(ord(c) + 0xFEE0) if 0x21 <= ord(c) <= 0x7E else (' ' if c == ' ' else c) for c in text)

def print_first_status_line():
    """Luôn in dòng đầu tiên của terminal cỡ chữ x2: Tên gmail - Số CLC - Time cập nhật"""
    email = TERMINAL_STATUS.get("email") or "Unknown"
    bal = TERMINAL_STATUS.get("balance") or "0.0"
    t_up = TERMINAL_STATUS.get("updated_at") or time.strftime("[%H:%M:%S]")
    fw_email = to_fullwidth(email)
    fw_bal = to_fullwidth(f"{bal} CLC")
    fw_time = to_fullwidth(t_up)
    sys.stdout.write(f"\033[1;36m{fw_email}\033[0m － \033[1;32m{fw_bal}\033[0m － \033[1;33m{fw_time}\033[0m\n")
    sys.stdout.flush()

def clear_screen():
    """Xóa sạch màn hình console để hiển thị giao diện dòng lệnh gọn gàng"""
    os.system('cls' if os.name == 'nt' else 'clear')

def find_account_dir():
    if KiotProxyApp and hasattr(KiotProxyApp, '_find_cryptolink_account_dir'):
        acc = KiotProxyApp._find_cryptolink_account_dir()
        if acc and os.path.exists(acc):
            return acc
    try:
        for item in os.listdir(CURRENT_DIR):
            sub = os.path.join(CURRENT_DIR, item)
            if os.path.isdir(sub) and os.path.exists(os.path.join(sub, 'cryptolink_auto_worker.py')):
                return sub
    except Exception:
        pass
    for cand in ('Guest1', 'Guest', 'lehien810901@gmail.com'):
        p = os.path.join(CURRENT_DIR, cand)
        if os.path.exists(p):
            return p
    return CURRENT_DIR

def setup_account_prompt(acc_dir):
    comm_file = os.path.join(acc_dir, "commercial_user_settings.json")
    cfg_file = os.path.join(acc_dir, "moneytask_config.json")
    
    cur_email = ""
    cur_pass = ""
    
    if os.path.exists(comm_file):
        try:
            with open(comm_file, "r", encoding="utf-8") as f:
                d = json.load(f)
                cur_email = str(d.get("email", "")).strip()
                cur_pass = str(d.get("password", "")).strip()
        except Exception:
            pass
            
    if not cur_email and os.path.exists(cfg_file):
        try:
            with open(cfg_file, "r", encoding="utf-8") as f:
                d = json.load(f)
                cur_email = str(d.get("email", "")).strip()
                cur_pass = str(d.get("password", "")).strip()
        except Exception:
            pass

    # Nếu đã có tài khoản: hỏi người dùng có muốn tiếp tục giải link cho tài khoản này không
    if cur_email and cur_pass:
        if any(arg in sys.argv for arg in ("-y", "--yes", "-yes")):
            return cur_email, cur_pass
        print("\n" + "=" * 70)
        print(f"👤 TÀI KHOẢN CRYPTOLINK HIỆN TẠI: {cur_email}")
        print("=" * 70)
        try:
            ans = input(f"👉 Bạn muốn tiếp tục giải link cho tài khoản [{cur_email}]? [Y/n] (Enter để tiếp tục): ").strip().lower()
        except (EOFError, KeyboardInterrupt):
            ans = "y"
            
        if ans not in ("n", "no", "change", "doi", "đổi"):
            return cur_email, cur_pass

    # Nếu chưa có tài khoản hoặc muốn đổi tài khoản: bắt người dùng nhập đầy đủ
    print("\n" + "=" * 70)
    print("🔑 CÀI ĐẶT TÀI KHOẢN CRYPTOLINK (GMAIL & MẬT KHẨU):")
    print("=" * 70)
    
    new_email = ""
    while not new_email:
        try:
            new_email = input("👉 Nhập Gmail CryptoLink: ").strip()
        except (EOFError, KeyboardInterrupt):
            new_email = cur_email or ""
        if not new_email:
            print("  [-] Gmail không được để trống! Vui lòng nhập lại.")

    new_pass = ""
    while not new_pass:
        try:
            new_pass = input("👉 Nhập Mật khẩu: ").strip()
        except (EOFError, KeyboardInterrupt):
            new_pass = cur_pass or ""
        if not new_pass:
            print("  [-] Mật khẩu không được để trống! Vui lòng nhập lại.")

    # Lưu vào commercial_user_settings.json
    try:
        with open(comm_file, "w", encoding="utf-8") as f:
            json.dump({"email": new_email, "password": new_pass}, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[-] Lỗi lưu {comm_file}: {e}")

    # Lưu vào moneytask_config.json
    try:
        cfg_data = {}
        if os.path.exists(cfg_file):
            try:
                with open(cfg_file, "r", encoding="utf-8") as f:
                    cfg_data = json.load(f)
            except Exception:
                cfg_data = {}
        cfg_data["email"] = new_email
        cfg_data["password"] = new_pass
        cfg_data["accounts"] = [{"email": new_email, "password": new_pass, "name": "Tài khoản chính"}]
        with open(cfg_file, "w", encoding="utf-8") as f:
            json.dump(cfg_data, f, indent=2, ensure_ascii=False)
    except Exception as e:
        print(f"[-] Lỗi lưu {cfg_file}: {e}")

    # Reset cookie phiên cũ nếu đổi tài khoản
    email_changed = (cur_email.lower() != new_email.lower() or cur_pass != new_pass)
    worker_cookie = os.path.join(acc_dir, "cryptolink_cookies_worker_1.json")
    if email_changed and os.path.exists(worker_cookie):
        try:
            with open(worker_cookie, "w", encoding="utf-8") as f:
                f.write("[]\n")
        except Exception:
            pass

    print(f"[✓] Đã lưu thông tin tài khoản CryptoLink: {new_email}")
    return new_email, new_pass

def load_favorites():
    paths = [FAVORITE_TASKS_FILE]
    alt = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'favorite_tasks.json')
    if alt not in paths:
        paths.append(alt)
    for p in paths:
        if os.path.exists(p):
            try:
                with open(p, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        res = [str(x).strip() for x in data if str(x).strip()]
                        if res:
                            return res
            except Exception:
                pass
    return []

def save_favorites(favorites):
    try:
        with open(FAVORITE_TASKS_FILE, 'w', encoding='utf-8') as f:
            json.dump(favorites, f, indent=2, ensure_ascii=False)
        return True
    except Exception:
        return False

def choose_favorites():
    """Cho phép người dùng nhập mã yêu thích để lọc khi giải link"""
    current_favs = load_favorites()

    print("\n" + "=" * 70)
    print("⭐ CẤU HÌNH MÃ YÊU THÍCH (CHỈ LÀM NHỮNG MÃ NÀY):")
    print("=" * 70)

    if current_favs:
        print(f"📋 Mã yêu thích hiện tại: {', '.join(current_favs)}")
    else:
        print("📋 Chưa có mã yêu thích nào (sẽ giải tất cả các mã)")

    print("  [1] Giữ nguyên mã hiện tại")
    print("  [2] Nhập mã mới (cách nhau bằng dấu phẩy)")
    print("  [3] Xóa hết mã yêu thích (giải tất cả)")
    print("=" * 70)

    try:
        user_input = input("👉 Bạn muốn chọn [1/2/3]? (Bấm Enter để chọn [1]): ").strip()
    except (EOFError, KeyboardInterrupt):
        user_input = "1"

    if user_input == "3":
        # Xóa hết
        if save_favorites([]):
            print("[✓] Đã xóa hết mã yêu thích. Sẽ giải tất cả các mã.")
        else:
            print("[-] Lỗi khi xóa mã yêu thích.")
        return []

    elif user_input == "2":
        # Nhập mã mới
        try:
            new_input = input("👉 Nhập mã yêu thích (cách nhau bằng dấu phẩy, ví dụ: 155-2,180-2): ").strip()
        except (EOFError, KeyboardInterrupt):
            new_input = ""

        if new_input:
            # Tách và lọc mã
            new_favs = [x.strip() for x in new_input.replace("，", ",").split(",") if x.strip()]
            new_favs = list(set(new_favs))  # Loại bỏ trùng

            if save_favorites(new_favs):
                print(f"[✓] Đã lưu {len(new_favs)} mã yêu thích: {', '.join(new_favs)}")
            else:
                print("[-] Lỗi khi lưu mã yêu thích.")
            return new_favs
        else:
            print("[-] Không nhập mã nào, giữ nguyên mã cũ.")
            return current_favs

    else:
        # Giữ nguyên (mặc định)
        return current_favs

def choose_rotate_mode():
    if any(arg in sys.argv for arg in ("--tmac", "--mac", "-tmac")):
        return "tmac"
    if any(arg in sys.argv for arg in ("--ipv6", "--v6", "-ipv6")):
        return "ipv6"

    saved_mode = "ipv6"
    if _load_rotate_mode:
        try:
            saved_mode = _load_rotate_mode()
        except Exception:
            pass

    print("\n" + "=" * 70)
    print("⚙️  CHỌN CHẾ ĐỘ XOAY IP TỰ ĐỘNG KHI GIẢI LINK CRYPTOLINK:")
    print("  [1] AUTO IPv6  ➜ Khuyên dùng: Đổi IPv6 siêu tốc 1s, không ngắt mạng Wi-Fi")
    print("  [2] AUTO TMAC  ➜ Đổi MAC Address card mạng & xin cấp IP mới từ Modem")
    print("=" * 70)
    
    default_hint = "1 - IPv6" if saved_mode == "ipv6" else "2 - TMAC"
    try:
        user_input = input(f"👉 Bạn muốn chọn chế độ nào? [1/2] (Bấm Enter để chọn [{default_hint}]): ").strip()
    except (EOFError, KeyboardInterrupt):
        user_input = "1" if saved_mode == "ipv6" else "2"

    if user_input in ("2", "tmac", "mac", "TMAC", "MAC"):
        mode = "tmac"
    elif user_input in ("1", "ipv6", "v6", "IPV6", "V6"):
        mode = "ipv6"
    else:
        mode = saved_mode or "ipv6"

    if _save_rotate_mode:
        try:
            _save_rotate_mode(mode)
        except Exception:
            pass

    return mode

# ========== TELEGRAM CONTROL FUNCTIONS ==========
def parse_telegram_control_command(text):
    """Parse lệnh điều khiển Telegram; trả tuple (command, argument)."""
    parts = (text or "").strip().split(None, 1)
    if not parts:
        return "", ""
    command = parts[0].split("@", 1)[0].lower()
    return command, parts[1].strip() if len(parts) > 1 else ""

def telegram_send_message(chat_id, text, reply_markup=None, token=None):
    """Gửi tin nhắn Telegram cơ bản qua đúng bot của chat_id."""
    token = token or _telegram_token_for_chat(chat_id)
    if not token or not chat_id:
        return False
    try:
        data = {"chat_id": chat_id, "text": text}
        if reply_markup:
            data['reply_markup'] = json.dumps(reply_markup)
        response = requests.post(
            f'https://api.telegram.org/bot{token}/sendMessage',
            data=data,
            timeout=8,
        )
        return response.status_code == 200
    except Exception:
        return False

def telegram_control_menu():
    """Menu điều khiển Telegram."""
    return {
        'inline_keyboard': [
            [
                {'text': '⏱️ +30 Phút', 'callback_data': 'add_min:30'},
                {'text': '⏱️ +1 Tiếng', 'callback_data': 'add_min:60'},
                {'text': '⏱️ +2 Tiếng', 'callback_data': 'add_min:120'},
            ],
            [
                {'text': '🌙 23:30', 'callback_data': 'set_time:23:30'},
                {'text': '🌙 00:00', 'callback_data': 'set_time:00:00'},
                {'text': '🌙 01:00', 'callback_data': 'set_time:01:00'},
            ],
            [
                {'text': '📊 Trạng thái', 'callback_data': 'cmd:status'},
                {'text': '⭐ Mã Yêu Thích', 'callback_data': 'cmd:favorites'},
                {'text': '🛑 HỦY HẸN GIỜ', 'callback_data': 'cmd:cancel'},
            ],
            [
                {'text': '⚠️ TẮT MÁY NGAY (SHUTDOWN)', 'callback_data': 'cmd:now'},
            ]
        ]
    }

def telegram_favorites_menu():
    """Menu quản lý mã yêu thích."""
    favs = load_favorites()
    keyboard = []

    # Hiển thị top 10 mã phổ biến
    common_tasks = ["155-2", "180-2", "204-2", "173-2", "169-2", "176-2", "186-2", "198-2", "181-2", "199-2"]
    for i in range(0, len(common_tasks), 3):
        row = []
        for task in common_tasks[i:i+3]:
            is_fav = task in favs
            icon = "✅" if is_fav else "➕"
            row.append({'text': f'{icon} {task}', 'callback_data': f'fav_toggle:{task}'})
        if row:
            keyboard.append(row)

    action_row = []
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

def telegram_favorites_list():
    """Danh sách mã yêu thích hiện tại."""
    favs = load_favorites()
    if not favs:
        return "⭐ DANH SÁCH MÃ YÊU THÍCH:\n(Chưa có mã yêu thích nào được chọn)"

    lines = [f"⭐ DANH SÁCH MÃ YÊU THÍCH ({len(favs)} mã):"]
    for idx, tid in enumerate(favs, 1):
        lines.append(f"  {idx}. 📌 {tid}")

    lines.append("\n⚡ Hệ thống luôn tự động ưu tiên nhận và giải các mã này.")
    return "\n".join(lines)

def telegram_status(worker=None):
    """Trạng thái hiện tại của tool."""
    favs = load_favorites()
    favs_str = ', '.join(favs) if favs else 'Tất cả (không lọc)'

    shutdown_info = ""
    if _shutdown_target_time:
        shutdown_info = f"\n⏰ Hẹn tắt lúc: {_shutdown_target_time.strftime('%H:%M:%S')}"

    lines = [
        "📊 TRẠNG THÁI TOOL CONSOLE:",
        f"👤 Tài khoản: {TERMINAL_STATUS.get('email', 'Unknown')}",
        f"💰 Số dư: {TERMINAL_STATUS.get('balance', '0.0')} CLC",
        f"⭐ Mã yêu thích: {favs_str}",
        f"🌐 Chế độ xoay IP: {'IPv6' if getattr(choose_rotate_mode, '__self__', None) else 'Auto'}",
        shutdown_info,
        f"📅 Cập nhật: {TERMINAL_STATUS.get('updated_at', '')}",
    ]
    return "\n".join([line for line in lines if line])

def handle_telegram_callback(cb_id, cb_data, chat_id, msg_id=None, token=None):
    """Xử lý callback từ Telegram (bấm nút)."""
    import datetime
    global _shutdown_target_time, _shutdown_enabled
    token = token or _telegram_token_for_chat(chat_id)

    reply = ''
    menu_to_send = telegram_control_menu()

    # 1. Hẹn giờ tắt máy (+Phút)
    if cb_data.startswith('add_min:'):
        try:
            mins = int(cb_data.split(':', 1)[1])
            target_dt = datetime.datetime.now() + datetime.timedelta(minutes=mins)
            time_str = target_dt.strftime('%H:%M')
            reply = f'❓ XÁC NHẬN: Bạn có chắc chắn muốn hẹn tắt máy sau {mins} phút (lúc {time_str}) không?'
            menu_to_send = {
                'inline_keyboard': [
                    [
                        {'text': f'✅ Đồng ý ({time_str})', 'callback_data': f'confirm_set:{time_str}'},
                        {'text': '❌ Hủy bỏ', 'callback_data': 'cancel_action'},
                    ]
                ]
            }
        except Exception:
            reply = '❌ Lỗi khi xử lý thời gian.'

    # 2. Set giờ cụ thể
    elif cb_data.startswith('set_time:'):
        time_str = cb_data.split(':', 1)[1]
        reply = f'❓ XÁC NHẬN: Bạn có chắc chắn muốn hẹn tắt máy lúc {time_str} không?'
        menu_to_send = {
            'inline_keyboard': [
                [
                    {'text': f'✅ Đồng ý ({time_str})', 'callback_data': f'confirm_set:{time_str}'},
                    {'text': '❌ Hủy bỏ', 'callback_data': 'cancel_action'},
                ]
            ]
        }

    # 3. Xác nhận set giờ
    elif cb_data.startswith('confirm_set:'):
        time_str = cb_data.split(':', 1)[1]
        try:
            now = datetime.datetime.now()
            hour, minute = map(int, time_str.split(':'))
            target = now.replace(hour=hour, minute=minute, second=0, microsecond=0)
            if target < now:
                target += datetime.timedelta(days=1)
            _shutdown_target_time = target
            _shutdown_enabled = True
            reply = f'✅ Đã hẹn tắt máy lúc {time_str}!'
            menu_to_send = telegram_control_menu()
        except Exception:
            reply = '❌ Lỗi khi hẹn giờ.'

    # 4. Hủy bỏ action
    elif cb_data == 'cancel_action':
        reply = '❌ Đã hủy bỏ.'
        menu_to_send = telegram_control_menu()

    # 5. Trạng thái
    elif cb_data == 'cmd:status':
        reply = telegram_status()
        menu_to_send = telegram_control_menu()

    # 6. Mã yêu thích
    elif cb_data == 'cmd:favorites':
        reply, menu_to_send = telegram_favorites_menu()

    # 7. Hủy hẹn giờ
    elif cb_data == 'cmd:cancel':
        _shutdown_target_time = None
        _shutdown_enabled = False
        reply = '✅ Đã hủy hẹn giờ tắt máy.'
        menu_to_send = telegram_control_menu()

    # 8. Tắt máy ngay
    elif cb_data == 'cmd:now':
        reply = '⚠️ Đang tắt máy ngay...'
        os.system('shutdown /s /t 0')

    # 9. Toggle mã yêu thích
    elif cb_data.startswith('fav_toggle:'):
        task = cb_data.split(':', 1)[1]
        favs = load_favorites()
        if task in favs:
            favs.remove(task)
            reply = f'➕ Đã bỏ chọn mã {task}'
        else:
            favs.append(task)
            reply = f'✅ Đã chọn mã {task}'
        save_favorites(favs)
        reply, menu_to_send = telegram_favorites_menu()

    # 10. Xóa hết mã yêu thích
    elif cb_data == 'fav_action:clear':
        save_favorites([])
        reply = '✅ Đã xóa hết mã yêu thích.'
        reply, menu_to_send = telegram_favorites_menu()

    # 11. Quay lại menu chính
    elif cb_data == 'fav_action:back':
        reply = '🔙 Quay lại menu chính.'
        menu_to_send = telegram_control_menu()

    # Gửi phản hồi
    if msg_id:
        try:
            requests.post(
                f'https://api.telegram.org/bot{token}/editMessageText',
                data={'chat_id': chat_id, 'message_id': msg_id, 'text': reply, 'reply_markup': json.dumps(menu_to_send)},
                timeout=8,
            )
        except Exception:
            pass
    else:
        telegram_send_message(chat_id, reply, menu_to_send, token)

    # Answer callback
    try:
        requests.post(
            f'https://api.telegram.org/bot{token}/answerCallbackQuery',
            data={'callback_query_id': cb_id},
            timeout=6,
        )
    except Exception:
        pass

def handle_telegram_text_command(command, argument, chat_id, token=None):
    """Xử lý lệnh văn bản từ Telegram."""
    import datetime
    global _shutdown_target_time, _shutdown_enabled
    token = token or _telegram_token_for_chat(chat_id)

    if command == 'status':
        telegram_send_message(chat_id, telegram_status(), telegram_control_menu(), token)

    elif command == 'favorites':
        reply, menu = telegram_favorites_menu()
        telegram_send_message(chat_id, reply, menu, token)

    elif command == 'cancel':
        _shutdown_target_time = None
        _shutdown_enabled = False
        telegram_send_message(chat_id, '✅ Đã hủy hẹn giờ tắt máy.', telegram_control_menu(), token)

    elif command == 'now':
        telegram_send_message(chat_id, '⚠️ Đang tắt máy ngay...', token=token)
        os.system('shutdown /s /t 0')

    elif command == 'set':
        # Set mã yêu thích từ text: vd: 155-2; 180-2
        if argument:
            new_favs = [x.strip() for x in argument.replace('，', ';').replace(',', ';').split(';') if x.strip()]
            new_favs = list(set(new_favs))
            save_favorites(new_favs)
            reply = f'✅ Đã set {len(new_favs)} mã yêu thích: {", ".join(new_favs)}'
            telegram_send_message(chat_id, reply, telegram_control_menu(), token)

def start_telegram_polling():
    """Bắt đầu polling Telegram cho tất cả các bot đã cấu hình."""
    tokens = [t for t in dict.fromkeys(t for t, _ in TELEGRAM_BOT_CHAT_PAIRS) if t]

    if not tokens:
        print("[!] Không có Telegram token, bỏ qua Telegram control.")
        return

    print("[*] Đang khởi động Telegram control...")

    def poll_worker(token):
        url = f'https://api.telegram.org/bot{token}/getUpdates'
        offset = 0
        error_logged = False
        while not _telegram_stop_event.is_set():
            try:
                response = requests.get(
                    url,
                    params={
                        'timeout': 5,  # Giảm timeout xuống 5s
                        'offset': offset,
                        'allowed_updates': json.dumps(['message', 'edited_message', 'channel_post', 'edited_channel_post', 'callback_query']),
                    },
                    timeout=10,  # Request timeout ngắn hơn
                )
                data = response.json()
                if not data.get('ok'):
                    desc = str(data.get('description', 'không rõ lỗi'))
                    if 'Conflict' in desc:
                        time.sleep(20)
                        continue
                    if not error_logged:
                        error_logged = True
                        print(f"[-] Telegram polling lỗi: {desc}")
                    time.sleep(5)
                    continue
                error_logged = False
                for update in data.get('result', []):
                    offset = int(update.get('update_id', 0)) + 1

                    # Xử lý callback query
                    if 'callback_query' in update:
                        cb = update['callback_query']
                        cb_id = cb.get('id')
                        cb_data = cb.get('data', '')
                        msg = cb.get('message') or {}
                        msg_id = msg.get('message_id')
                        chat = msg.get('chat') or cb.get('from') or {}
                        chat_id = str(chat.get('id', ''))
                        if chat_id in TELEGRAM_KNOWN_CHAT_IDS:
                            handle_telegram_callback(cb_id, cb_data, chat_id, msg_id, token)
                        continue

                    # Xử lý tin nhắn văn bản
                    message = update.get('message') or update.get('edited_message') or update.get('channel_post') or update.get('edited_channel_post') or {}
                    chat = message.get('chat') or {}
                    chat_id = str(chat.get('id', ''))
                    if chat_id not in TELEGRAM_KNOWN_CHAT_IDS:
                        continue
                    command, argument = parse_telegram_control_command(message.get('text', ''))
                    if command:
                        handle_telegram_text_command(command, argument, chat_id, token)
                # Sleep ngắn giữa các lần poll để không spam API
                time.sleep(1)
            except Exception as error:
                err_str = str(error)
                is_transient = any(k in err_str for k in ("10054", "Connection aborted", "forcibly closed", "timed out", "Max retries exceeded", "RemoteDisconnected"))
                if not error_logged and not is_transient:
                    error_logged = True
                    print(f"[-] Không kết nối được Telegram polling: {err_str}")
                _telegram_stop_event.wait(2)

    for token in tokens:
        threading.Thread(target=poll_worker, args=(token,), daemon=True).start()

    # Gửi menu khởi động
    def send_welcome():
        time.sleep(1.2)
        welcome_text = '🖥️ BẢNG ĐIỀU KHIỂN CONSOLE:'
        for token, cid in TELEGRAM_BOT_CHAT_PAIRS:
            if token and cid:
                telegram_send_message(cid, welcome_text, telegram_control_menu(), token)

    threading.Thread(target=send_welcome, daemon=True).start()

def check_shutdown_time():
    """Kiểm tra và thực hiện tắt máy khi đến giờ hẹn."""
    global _shutdown_target_time, _shutdown_enabled
    if _shutdown_enabled and _shutdown_target_time:
        if datetime.datetime.now() >= _shutdown_target_time:
            print("\n[⏰] Đến giờ hẹn tắt máy, đang shutdown...")
            os.system('shutdown /s /t 0')


def execute_network_rotate(mode, worker):
    """Thực hiện đổi IP theo chế độ đã chọn (TMAC hoặc IPv6) và dọn sạch session cache."""
    res = {}
    if mode == "tmac" and run_mac_change:
        print("  [*] 🔄 [AUTO TMAC] Đang đổi MAC card mạng và xin IP mới từ Modem...")
        try:
            res = run_mac_change()
            new_mac = res.get("ACTIVE_MAC") or res.get("NEW", "")
            new_v6 = res.get("LOCAL_IPV6", "")
            ip_disp = new_v6 or res.get("WEB") or res.get("LOCAL_IPV4") or "Đang kết nối"
            if new_mac:
                print(f"  [✓] 🔄 [TMAC] Đổi MAC thành công: {new_mac} | IP mới: {ip_disp}")
            else:
                print(f"  [-] ❌ Đổi MAC thất bại: {res.get('ERR', 'Không nhận được MAC mới')}")
        except Exception as e:
            print(f"  [-] Lỗi tiến trình đổi MAC: {e}")
    else:
        print("  [*] 🌐 [AUTO IPv6] Xoay IPv6 mới")
        if run_ipv6_change:
            try:
                res = run_ipv6_change()
                new_v6 = res.get("NEW", "")
                if new_v6:
                    print(f"  [✓] 🌐 IPv6 mới: {new_v6}")
                else:
                    print(f"  [-] ❌ Đổi IPv6 thất bại: {res.get('ERR', 'Lỗi không xác định')}")
            except Exception as e:
                print(f"  [-] Lỗi tiến trình đổi IPv6: {e}")

    # Xóa sạch giới hạn phiên cũ để mở khóa các mã yêu thích trên IP mới
    OctoLinkCommercialEngine.SHARED_SESSION_LIMIT.clear()
    if worker and hasattr(worker, '_curl_session') and worker._curl_session:
        try:
            worker._curl_session.close()
        except Exception:
            pass
        worker._curl_session = None

    return res

def print_top_banner(account_email, mode_name, favs):
    print("=" * 70)
    print("🚀 KHỞI CHẠY TOOL GIẢI LINK CRYPTOLINK (CHẾ ĐỘ CONSOLE)")
    print(f"👤 Tài khoản sử dụng : {account_email}")
    print(f"🌐 Chế độ xoay mạng  : 【 {mode_name} 】")
    print(f"⭐ Mã yêu thích lọc  : {favs if favs else 'Tất cả (Không lọc)'}")
    print("=" * 70)

def main():
    acc_dir = find_account_dir()
    account_email, account_pass = setup_account_prompt(acc_dir)
    mode = choose_rotate_mode()
    favs = choose_favorites()  # Thêm dòng này: cho phép nhập mã yêu thích
    mode_name = "AUTO TMAC (Đổi MAC Modem)" if mode == "tmac" else "AUTO IPv6 (Đổi IPv6 Siêu Tốc)"

    # Bắt đầu Telegram control
    start_telegram_polling()

    # 1. Sau khi chọn xoay ip tự động theo ipv6/tmac: auto xóa log trước đó đi và bắt đầu in từ dòng đầu tiên
    clear_screen()
    print_top_banner(account_email, mode_name, favs)

    # Khởi tạo Worker và Engine
    worker_cls = CryptolinkAutoWorker or get_cryptolink_worker_class()
    if not worker_cls:
        print("[!] Lỗi: Không thể tìm thấy lớp CryptolinkAutoWorker.")
        return
    worker = worker_cls(hidden=True, worker_id=1, use_proxy=False)
    worker.concise_mode = True
    engine = OctoLinkCommercialEngine(proxy_manager=None)
    engine.quiet_dest = True
    engine.status_line_hook = print_first_status_line
    try:
        setattr(OctoLinkCommercialEngine, 'STATUS_LINE_HOOK', staticmethod(print_first_status_line))
        setattr(OctoLinkCommercialEngine, 'QUIET_DEST', True)
    except Exception:
        pass

    # Đảm bảo phiên đăng nhập với tài khoản được chọn
    if not worker.check_is_logged_in():
        print("[*] Đang đăng nhập tài khoản CryptoLink...")
        worker.auto_login_and_save_cookies(account_email, account_pass)

    init_bal = worker.get_balance()
    init_lim = worker.get_task_limit(819)
    email = getattr(worker, 'email', account_email)
    update_terminal_status(email=email, balance=init_bal)

    print(f"[*] Tài khoản đã kết nối: {email}")
    print(f"[*] Số dư ban đầu: {init_bal} CLC")
    print(f"[*] Lượt nhiệm vụ #819 còn: {init_lim}")
    print("=" * 70)

    success_count = 0
    run_idx = 0
    target_count = 0
    for idx_arg, arg in enumerate(sys.argv):
        if arg in ("--count", "-n", "--target") and idx_arg + 1 < len(sys.argv):
            try:
                target_count = int(sys.argv[idx_arg + 1])
            except Exception:
                pass

    while True:
        run_idx += 1
        t_start = time.time()
        time_str = time.strftime("[%H:%M:%S]")
        cur_bal = worker.get_balance()
        if cur_bal != "N/A":
            update_terminal_status(balance=cur_bal)
        cur_lim = worker.get_task_limit(819)

        # Cứ mỗi lần bắt đầu giải lượt: auto xóa toàn bộ log cũ, dòng 1 luôn là cập nhật số dư
        clear_screen()
        print_first_status_line()
        print("=" * 70)
        print(f"LƯỢT #{run_idx} (Đã thành công: {success_count}) | L999: {cur_lim} | {time_str}")
        print(f"🌐 {mode_name} | ⭐ Lọc: {favs}")
        print("=" * 70)

        # BƯỚC 1: LẤY LINK NHIỆM VỤ TỪ CRYPTOLINK
        task_link = None
        for attempt in range(1, 4):
            print(f"  [1] Nhận link từ CryptoLink qua MrBit (lần {attempt}/3)...")
            try:
                task_link = worker.step1_and_step2_get_task_link()
            except Exception as e:
                print(f"  [-] Lỗi kết nối Cryptolink: {e}")

            if task_link == 'OUT_OF_LINKS':
                print("\n[🛑] TÀI KHOẢN ĐÃ HẾT LƯỢT NHIỆM VỤ HÔM NAY!")
                return

            if task_link:
                break

            print(f"  [🔄] Cooldown hoặc chưa nhận được link ➜ Tự động xoay {mode.upper()} mới...")
            execute_network_rotate(mode, worker)
            time.sleep(2)

        if not task_link:
            print("  [-] Không nhận được link nhiệm vụ ở lượt này. Đang chuẩn bị thử lại...")
            time.sleep(3)
            continue

        print(f"  [✓] Đã nhận link nhiệm vụ: {task_link}")

        # BƯỚC 2: GIẢI MÃ VỚI BỘ LỌC YÊU THÍCH
        print("  [2] Đang nạp link vào Lõi OctoLink để giải...")
        dest = None
        try:
            dest = engine.solve(task_link, auto_confirm=True, open_browser=False)
        except Exception as e_solve:
            print(f"  [-] Lỗi giải mã: {e_solve}")

        if not dest or 'cryptolinkforearn.com' not in str(dest):
            print(f"  [-] ❌ Không giải được link đích (Kết quả: {dest})")
            if dest == 'DEVICE_LIMIT_24H' or 'DEVICE_LIMIT' in str(dest):
                print(f"  [⚡] Gặp giới hạn thiết bị ➜ Lập tức xoay {mode.upper()} mới...")
                execute_network_rotate(mode, worker)
            elif dest == 'IP_MISMATCH_RETRY' or 'IP_MISMATCH' in str(dest):
                print(f"  [🌐] IP_MISMATCH (trùng IP) ➜ Mã NV không bị blacklist! Đang xoay {mode.upper()} mới...")
                execute_network_rotate(mode, worker)
            elif dest == 'NO_TASK_CODE_35X' or 'NO_TASK_CODE' in str(dest):
                print(f"  [⏸️] Link rút gọn 35 lần không tạo được mã NV (không ra linkhuongdan.online) ➜ Tạm dừng 60s chờ view hồi...")
                time.sleep(60)
            time.sleep(2)
            continue

        confirm_ok = False
        try:
            confirm_ok = worker.step4_confirm_reward(dest, referer_link=task_link)
        except Exception as e_cf:
            print(f"  [-] Lỗi xác nhận thưởng: {e_cf}")

        time.sleep(0.5)
        new_bal = worker.get_balance()
        if new_bal != "N/A":
            update_terminal_status(balance=new_bal)
        diff = 0.0
        try:
            diff = float(str(new_bal).replace(',', '')) - float(str(cur_bal).replace(',', ''))
        except Exception:
            pass

        if confirm_ok or diff > 0:
            success_count += 1
            elapsed = time.time() - t_start
            diff_msg = f"+{diff:.1f} CLC" if diff > 0 else "Đã nhận thưởng"
            print(f"\n🎉 HOÀN THÀNH LƯỢT #{success_count}! ({diff_msg} | Số dư mới: {new_bal} CLC) [Thời gian: {elapsed:.1f}s]")

            if target_count > 0 and success_count >= target_count:
                print(f"\n🏁 ĐÃ HOÀN THÀNH MỤC TIÊU {target_count} LƯỢT NHIỆM VỤ! TỰ ĐỘNG DỪNG.")
                break

            # BƯỚC 4: XOAY MẠNG TỰ ĐỘNG THEO CHẾ ĐỘ ĐÃ CHỌN
            print(f"  [4] 🔄 [AUTO {mode.upper()}] Đang đổi mạng mới để chuẩn bị lượt tiếp theo...")
            execute_network_rotate(mode, worker)
            time.sleep(1.0)
        else:
            print(f"  [-] ⚠️ Chưa nhận được xác nhận cộng tiền (Số dư: {new_bal})")
            time.sleep(2)

if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print("\n\n[⏹] Người dùng đã dừng chương trình (Ctrl+C). Tạm biệt!")
