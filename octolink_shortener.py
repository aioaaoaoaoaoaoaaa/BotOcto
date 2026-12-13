import asyncio
import aiohttp
import random
import string
import time
import os
import sys
import re
import json
import threading
from datetime import datetime
from urllib.parse import urlparse
from playwright.async_api import async_playwright
from flask import Flask
from dotenv import load_dotenv

# Load environment variables
if getattr(sys, 'frozen', False):
    base_dir = os.path.dirname(sys.executable)
else:
    base_dir = os.path.dirname(os.path.abspath(__file__))
env_path = os.path.join(base_dir, '.env')
if os.path.exists(env_path):
    load_dotenv(env_path)
else:
    load_dotenv()

# Configuration
GENERATED_LINKS = int(os.getenv('GENERATED_LINKS', 10))
CONCURRENT_SCAN_PER_LINK = int(os.getenv('CONCURRENT_SCAN_PER_LINK', 3))
REFRESH_INTERVAL = int(os.getenv('REFRESH_INTERVAL', 60))

# Telegram Configuration from Environment Variables
BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', '')
CHAT_ID = os.getenv('TELEGRAM_CHAT_ID', '')
AUTHORIZED_USER_ID = os.getenv('AUTHORIZED_USER_ID', '')

# Link999 API Configuration
LINK999_API_TOKEN = os.getenv('LINK999_API_TOKEN', '')
LINK999_DOMAIN = os.getenv('LINK999_DOMAIN', 'link999.app')  # link999.app or link999.win

# Step Campaign Types
STEP_CAMPAIGNS = {
    "step2": 3,  # Google Search 3 Step
    "step3": 4,  # Google Search 2 Step
    "step4": 5   # Google Search 4 Step
}


class TelegramSender:
    def __init__(self, bot_token, chat_id):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.last_message_id = None
    
    async def send_message(self, text):
        """Send message to Telegram and return message_id"""
        url = f"{self.base_url}/sendMessage"
        params = {
            "chat_id": self.chat_id,
            "text": text,
            "parse_mode": "HTML"
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=10) as response:
                    result = await response.json()
                    if result.get("ok"):
                        message_id = result.get("result", {}).get("message_id")
                        self.last_message_id = message_id
                        return message_id
                    else:
                        print(f"Telegram error: {result.get('description', 'Unknown error')}")
                        return None
        except Exception as e:
            print(f"Telegram connection error: {e}")
            return None
    

    async def delete_message(self, message_id):
        """Delete Telegram message"""
        url = f"{self.base_url}/deleteMessage"
        params = {
            "chat_id": self.chat_id,
            "message_id": message_id
        }
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=10) as response:
                    result = await response.json()
                    return result.get("ok", False)
        except Exception as e:
            print(f"Telegram delete error: {e}")
            return False

    async def edit_message_text(self, text):
        """Edit existing message text"""
        if not self.last_message_id:
            return await self.send_message(text)
        
        url = f"{self.base_url}/editMessageText"
        params = {
            "chat_id": self.chat_id,
            "message_id": self.last_message_id,
            "text": text
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=10) as response:
                    result = await response.json()
                    if result.get("ok"):
                        return True
                    else:
                        print(f"Telegram edit error: {result.get('description', 'Unknown error')}")
                        # If edit fails, send new message
                        return await self.send_message(text)
        except Exception as e:
            print(f"Telegram edit error: {e}")
            return await self.send_message(text)


class Link999Shortener:
    def __init__(self, api_token, domain='link999.app'):
        self.api_token = api_token
        self.domain = domain
        self.base_url = f"https://{domain}/api"

    async def shorten_url(self, long_url, alias=None, campaign_type=0, max_retries=3):
        """
        Shorten URL using Link999 API

        Args:
            long_url: URL to shorten
            alias: Custom alias (optional)
            campaign_type: 0-5 (0=no ads, 1=social, 2=google search, 3=google search 3 step, 4=google search 2 step, 5=google search 4 step)
            max_retries: Number of retries on failure

        Returns:
            Short link or None if error
        """
        params = {
            "api": self.api_token,
            "url": long_url,
            "type": campaign_type
        }

        if alias:
            params["alias"] = alias

        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
        }

        for attempt in range(max_retries):
            if attempt > 0:
                delay = random.uniform(1, 3)
                await asyncio.sleep(delay)

            try:
                timeout = aiohttp.ClientTimeout(total=6, connect=3, sock_read=4)
                async with aiohttp.ClientSession() as session:
                    async with session.get(self.base_url, params=params, headers=headers, timeout=timeout) as response:
                        res_data = await response.json(content_type=None)

                        if res_data.get("status") == "success":
                            surl = res_data.get("shortenedUrl")
                            if surl:
                                if surl.startswith("http://"):
                                    surl = "https://" + surl[7:]
                                return surl
                        else:
                            print(f"API error: {res_data.get('message', 'Unknown error')}")
                            return None
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"Connection error - retry {attempt + 1}/{max_retries}: {e}")
                    await asyncio.sleep(2 ** attempt)
                    continue
                else:
                    print(f"Connection error: {e}")
                    return None

        return None
    
    def generate_random_url(self):
        """Generate a random URL for testing"""
        domains = ["example.com", "test.com", "demo.org", "sample.net"]
        domain = random.choice(domains)
        random_path = ''.join(random.choices(string.ascii_letters + string.digits, k=10))
        return f"https://{domain}/{random_path}"
    
    def generate_random_alias(self, length=8):
        """Generate random alias"""
        return ''.join(random.choices(string.ascii_letters + string.digits, k=length))


class OCREngine:
    """OCR Engine to extract domain and keyword from task images"""

    def __init__(self):
        self.engine = None
        self._lazy_load_engine()

    def _lazy_load_engine(self):
        """Lazy load OCR engine"""
        if self.engine is None:
            try:
                from rapidocr_onnxruntime import RapidOCR
                self.engine = RapidOCR(use_angle_cls=False)
                print("OCR Engine loaded successfully")
            except ImportError:
                print("RapidOCR not installed. Install with: pip install rapidocr_onnxruntime")
                self.engine = None

    async def scan_task_ocr(self, task_id: str, verbose: bool = True) -> tuple:
        """
        Scan task directly from linkhuongdan.online to extract domain and keyword

        Args:
            task_id: Task ID to scan
            verbose: Print detailed logs

        Returns:
            (domain, keyword) tuple or (None, '') if failed
        """
        clean_id = str(task_id).strip('/')
        if not clean_id or clean_id in ('-', '819', 'None'):
            return (None, '')

        url = f"https://linkhuongdan.online/{clean_id}/?qq=complete"
        if verbose:
            print(f"[OCR] Scanning task #{clean_id} from linkhuongdan.online...")

        ocr_domain = None
        ocr_kw = ''

        try:
            import requests
            from bs4 import BeautifulSoup

            headers = {
                'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36'
            }
            resp = requests.get(url, headers=headers, timeout=8)
            if resp.status_code == 200:
                soup = BeautifulSoup(resp.text, 'html.parser')

                # Extract keyword from data-ctc-copy
                copy_span = soup.find('span', attrs={'data-ctc-copy': True})
                if copy_span:
                    ocr_kw = copy_span.get('data-ctc-copy', '').strip()
                if not ocr_kw:
                    ctc_inline = soup.find('span', id=re.compile(r'^ctc-inline-'))
                    if ctc_inline:
                        ocr_kw = ctc_inline.text.strip()

                # Find target image
                target_img_url = None
                for img in soup.find_all('img'):
                    src = img.get('src') or img.get('data-src') or ''
                    if 'photo_' in src or (('wp-content/uploads' in src) and not any(x in src for x in ['step1', 'step2', 'step3', '4step', 'trang-google', 'google'])):
                        target_img_url = src
                        break

                if target_img_url:
                    img_resp = requests.get(target_img_url, headers=headers, timeout=8)
                    if img_resp.status_code == 200:
                        import numpy as np
                        img_arr = np.frombuffer(img_resp.content, np.uint8)
                        try:
                            import cv2
                            cv_img = cv2.imdecode(img_arr, cv2.IMREAD_COLOR)
                            if cv_img is not None:
                                # OCR the image
                                if self.engine:
                                    res_ocr, _ = self.engine(cv_img)
                                    if res_ocr:
                                        lines = [item[1] for item in res_ocr]
                                        ocr_domain = self._extract_domain_from_text(lines)
                                        if verbose and ocr_domain:
                                            print(f"[OCR] Extracted domain: {ocr_domain}")
                        except ImportError:
                            if verbose:
                                print("[OCR] OpenCV not installed. Install with: pip install opencv-python numpy")
        except Exception as e:
            if verbose:
                print(f"[OCR] Error: {e}")

        if ocr_domain:
            return (ocr_domain.strip().lower(), ocr_kw)
        return (None, '')

    def _extract_domain_from_text(self, lines):
        """Extract domain from OCR text lines"""
        ignore_domains = {'google.com', 'google.com.vn', 'linkhuongdan.online', 'webflow.com', 'gravatar.com'}
        candidates = []

        full_text = " ".join(lines).lower()

        # Match http/https links
        for m in re.finditer(r'https?://(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})', full_text):
            dom = m.group(1).rstrip('.')
            if dom not in ignore_domains:
                candidates.append(dom)

        # Match m. domain patterns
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

        # Prioritize m. domains
        m_candidates = [c for c in candidates if c.startswith('m.')]
        if m_candidates:
            return m_candidates[0]
        return candidates[0] if candidates else ""


class TaskScanner:
    def __init__(self, shortener, telegram_sender):
        self.shortener = shortener
        self.telegram_sender = telegram_sender
        self.task_ids = set()
        self.ocr_results = {}  # task_id -> (domain, keyword)
        self.browser = None
        self.playwright = None
        self.semaphore = asyncio.Semaphore(5)  # Limit concurrent browser operations
        self.ocr_engine = OCREngine()

        # Step states
        self.step2_enabled = False
        self.step3_enabled = False
        self.step4_enabled = True

        # Scanner state
        self.paused = False
        self.refresh_interval = REFRESH_INTERVAL
        self.next_scan_time = None
        self.scanning = False
    
    async def init_browser(self):
        """Initialize Playwright browser"""
        if self.browser is None:
            self.playwright = await async_playwright().start()
            browser_args = [
                "--no-sandbox",
                "--disable-setuid-sandbox",
                "--disable-dev-shm-usage",
                "--disable-gpu",
                "--disable-software-rasterizer",
                "--disable-extensions",
                "--disable-background-networking",
                "--disable-background-timer-throttling",
                "--disable-renderer-backgrounding",
                "--disable-features=site-per-process",
            ]
            try:
                self.browser = await self.playwright.chromium.launch(
                    headless=True,
                    args=browser_args
                )
            except Exception as e:
                print(f"Warning: Default Chromium launch failed ({e}). Trying system Edge/Chrome...")
                try:
                    self.browser = await self.playwright.chromium.launch(
                        headless=True,
                        channel="msedge",
                        args=browser_args
                    )
                    print("Successfully launched with Microsoft Edge.")
                except Exception as e2:
                    try:
                        self.browser = await self.playwright.chromium.launch(
                            headless=True,
                            channel="chrome",
                            args=browser_args
                        )
                        print("Successfully launched with Google Chrome.")
                    except Exception as e3:
                        print(f"Error launching browser: {e3}")
                        raise e3
    
    async def close_browser(self):
        """Close Playwright browser"""
        if self.browser:
            await self.browser.close()
            self.browser = None
        if self.playwright:
            await self.playwright.stop()
            self.playwright = None
    
    async def scan_link(self, short_url, max_retries=3):
        """
        Scan a single short link to extract task ID
        
        Args:
            short_url: Short link to scan
            max_retries: Number of retries on failure
        
        Returns:
            Task ID or None
        """
        async with self.semaphore:  # Limit concurrent operations
            for attempt in range(max_retries):
                page = None
                context = None
                try:
                    # Check if browser is still connected, re-init if needed
                    if not self.browser or not self.browser.is_connected():
                        print("Browser disconnected, re-initializing...")
                        await self.close_browser()
                        await self.init_browser()
                    
                    context = await self.browser.new_context(
                        user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/138.0 Safari/537.36"
                    )
                    page = await context.new_page()
                    
                    # Navigate to short link
                    await page.goto(short_url, timeout=30000, wait_until="domcontentloaded")
                    
                    # Wait for redirect
                    await asyncio.sleep(2)
                    
                    # Get final URL
                    final_url = page.url
                    
                    # Close page and context
                    await page.close()
                    await context.close()
                    page = None
                    context = None
                    
                    # Extract task ID from URL
                    # Expected format: https://linkhuongdan.online/<task-id>/?qq=complete
                    if "linkhuongdan.online" in final_url:
                        parsed = urlparse(final_url)
                        path = parsed.path.strip('/')
                        # Remove query parameters
                        if '/' in path:
                            path = path.split('/')[0]
                        if path:
                            return path
                    
                    return None
                    
                except Exception as e:
                    # Clean up resources on error
                    if page:
                        try:
                            await page.close()
                        except:
                            pass
                    if context:
                        try:
                            await context.close()
                        except:
                            pass
                    
                    if attempt < max_retries - 1:
                        print(f"Scan error for {short_url}, retry {attempt + 1}/{max_retries}: {e}")
                        await asyncio.sleep(2)
                        continue
                    else:
                        print(f"Scan failed for {short_url}: {e}")
                        return None
    
    async def scan_link_concurrent(self, short_url, concurrent_count=CONCURRENT_SCAN_PER_LINK):
        """
        Scan a single link sequentially multiple times using HTTP fallback (faster than browser)
        """
        task_ids = set()
        for i in range(concurrent_count):
            result = await self.scan_link_via_http(short_url)
            if result:
                task_ids.add(result)
        return task_ids

    async def scan_link_via_http(self, short_url, max_retries=3):
        """
        Scan link using HTTP fallback - call /check/device API directly (much faster than browser)

        Args:
            short_url: Short link to scan
            max_retries: Number of retries

        Returns:
            Task ID or None
        """
        p = urlparse(short_url)
        alias = p.path.strip('/').split('/')[0]
        if not alias:
            return None

        base = f"{p.scheme}://{p.netloc}"
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"}

        for attempt in range(max_retries):
            try:
                async with aiohttp.ClientSession() as session:
                    # First, GET the short URL to trigger cookies
                    try:
                        async with session.get(short_url, timeout=5) as resp:
                            await resp.read()
                    except:
                        pass

                    # Then POST to /check/device to get the final URL
                    async with session.post(f"{base}/check/device", data={"alias": alias, "dv": ""}, headers=headers, timeout=10) as resp:
                        res_data = await resp.json(content_type=None)

                        if res_data.get("ok") and res_data.get("url"):
                            final_url = res_data["url"]
                            # Extract task ID from final URL
                            if "linkhuongdan.online" in final_url:
                                fp = urlparse(final_url).path.strip('/')
                                task_id = fp.split('/')[0] if '/' in fp else fp
                                if task_id:
                                    return task_id
                            else:
                                m = re.search(r'/(?:tasks?/|task/|nhiem-vu/|huong-dan-)?([0-9]+-[0-9]+)/?', final_url)
                                if m:
                                    return m.group(1)
            except Exception as e:
                if attempt < max_retries - 1:
                    print(f"HTTP scan error for {short_url}, retry {attempt + 1}/{max_retries}: {e}")
                    await asyncio.sleep(1)
                    continue
                else:
                    print(f"HTTP scan failed for {short_url}: {e}")

        return None
    
    async def scan_cycle(self):
        """
        Perform one complete scan cycle
        
        Returns:
            Set of all task IDs found
        """
        self.task_ids.clear()
        self.scanning = True
        
        try:
            # Get enabled steps
            enabled_steps = []
            if self.step2_enabled:
                enabled_steps.append("step2")
            if self.step3_enabled:
                enabled_steps.append("step3")
            if self.step4_enabled:
                enabled_steps.append("step4")
            
            if not enabled_steps:
                print("No steps enabled, skipping scan")
                return set()
            
            # Generate exactly GENERATED_LINKS total, distributed among enabled steps
            all_links = []
            for i in range(GENERATED_LINKS):
                # Round-robin through enabled steps
                step = enabled_steps[i % len(enabled_steps)]
                short_url = await self.shortener.shorten_url(
                    long_url=self.shortener.generate_random_url(),
                    alias=self.shortener.generate_random_alias(),
                    campaign_type=STEP_CAMPAIGNS[step]
                )
                if short_url:
                    print(f"✓ Link {i+1}/{GENERATED_LINKS} ({step}): {short_url}")
                    all_links.append(short_url)
                else:
                    print(f"✗ Failed to create link {i+1}/{GENERATED_LINKS} ({step})")
            
            if not all_links:
                print("No links generated, skipping scan")
                return set()
            
            # Scan all links concurrently (10 pages per link)
            scan_tasks = []
            for link in all_links:
                scan_tasks.append(self.scan_link_concurrent(link))
            
            results = await asyncio.gather(*scan_tasks, return_exceptions=True)
            
            # Collect all task IDs
            for result in results:
                if isinstance(result, set):
                    self.task_ids.update(result)

            print(f"Found {len(self.task_ids)} unique task IDs:")
            for task_id in self.task_ids:
                print(f"  - {task_id}")

            # Run OCR for all task IDs and wait for completion
            await self._run_ocr_async()

            return self.task_ids
            
        finally:
            self.scanning = False

    async def _run_ocr_async(self):
        """Run OCR for all task IDs async and wait for completion"""
        task_ids_copy = set(self.task_ids)
        results = []

        for task_id in task_ids_copy:
            if task_id not in self.ocr_results:
                try:
                    domain, keyword = await self.ocr_engine.scan_task_ocr(task_id, verbose=False)
                    if domain:
                        self.ocr_results[task_id] = (domain, keyword)
                        results.append(f"{task_id}: {domain}:{keyword or 'None'}")
                except Exception as e:
                    pass  # Silent error

        # Print results compactly
        if results:
            print("[OCR] Results:")
            for result in results:
                print(f"  {result}")
        print(f"[OCR] Completed. Found {len(results)} domains.")

    async def send_telegram_report(self):
        """Send report to Telegram"""
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        if self.task_ids:
            # Build message with task IDs and OCR results
            message_lines = [f"<u>{len(self.task_ids)} Mã</u>:"]
            for task_id in self.task_ids:
                if task_id in self.ocr_results:
                    domain, keyword = self.ocr_results[task_id]
                    line = f"• {task_id}: {domain}"
                    if keyword:
                        line += f" | {keyword}"
                    message_lines.append(line)
                else:
                    message_lines.append(f"• {task_id}: (scanning...)")

            message = "\n".join(message_lines)
        else:
            message = "HẾT MÃ"
        
        if self.telegram_sender.last_message_id:
            try:
                await self.telegram_sender.delete_message(
                    self.telegram_sender.last_message_id
                )
            except Exception as e:
                print(f"Delete old message failed: {e}")
            self.telegram_sender.last_message_id = None

        await self.telegram_sender.send_message(message)
    
    async def run_scan_loop(self):
        """Main scan loop"""
        print("Starting scanner loop...")
        
        while True:
            if self.paused:
                print("Scanner paused, waiting...")
                await asyncio.sleep(5)
                continue
            
            try:
                # Perform scan
                await self.scan_cycle()
                
                # Send report
                await self.send_telegram_report()
                
                # Clear task IDs after sending
                self.task_ids.clear()
                
                # Wait for next scan
                self.next_scan_time = time.time() + self.refresh_interval
                print(f"Next scan in {self.refresh_interval} seconds...")
                
                # Wait with ability to be interrupted by /refresh
                start_wait = time.time()
                while time.time() - start_wait < self.refresh_interval:
                    if self.paused:
                        break
                    await asyncio.sleep(1)
                    
            except Exception as e:
                print(f"Error in scan loop: {e}")
                await asyncio.sleep(5)
    
    async def refresh_now(self):
        """Trigger immediate refresh"""
        self.next_scan_time = time.time()
        print("Refresh triggered")
    
    async def pause(self):
        """Pause scanning"""
        self.paused = True
        print("Scanner paused")
    
    async def resume(self):
        """Resume scanning"""
        self.paused = False
        print("Scanner resumed")
    
    async def restart(self):
        """Restart scanner"""
        self.task_ids.clear()
        self.paused = False
        print("Scanner restarted")


class TelegramCommandHandler:
    def __init__(self, bot_token, chat_id, authorized_user_id, scanner):
        self.bot_token = bot_token
        self.chat_id = chat_id
        self.authorized_user_id = authorized_user_id
        self.scanner = scanner
        self.base_url = f"https://api.telegram.org/bot{bot_token}"
        self.offset = 0
        self.running = True
    
    async def get_updates(self):
        """Get updates from Telegram"""
        url = f"{self.base_url}/getUpdates"
        params = {
            "offset": self.offset,
            "timeout": 30
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=35) as response:
                    result = await response.json()
                    if result.get("ok"):
                        updates = result.get("result", [])
                        if updates:
                            self.offset = updates[-1]["update_id"] + 1
                        return updates
        except Exception as e:
            print(f"Error getting updates: {e}")
        
        return []
    
    async def send_message(self, chat_id, text):
        """Send message to Telegram"""
        url = f"{self.base_url}/sendMessage"
        params = {
            "chat_id": chat_id,
            "text": text
        }
        
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, params=params, timeout=10) as response:
                    result = await response.json()
                    return result.get("ok")
        except Exception as e:
            print(f"Error sending message: {e}")
            return False
    
    def is_authorized(self, user_id):
        """Check if user is authorized"""
        return str(user_id) == self.authorized_user_id
    
    async def handle_command(self, message):
        """Handle incoming command"""
        user_id = message.get("from", {}).get("id")
        text = message.get("text", "")
        chat_id = message.get("chat", {}).get("id")
        
        if not self.is_authorized(user_id):
            print(f"Unauthorized command from user {user_id}")
            return
        
        print(f"Command from authorized user {user_id}: {text}")
        
        if text == "/help":
            help_text = """Available Commands:

/help - Show this help message
/status - Show scanner status
/step2 on - Enable Step 2
/step2 off - Disable Step 2
/step3 on - Enable Step 3
/step3 off - Disable Step 3
/step4 on - Enable Step 4
/step4 off - Disable Step 4
/all on - Enable all steps
/all off - Disable all steps
/pause - Pause scanning
/resume - Resume scanning
/refresh - Immediate refresh
/restart - Restart scanner
/time <seconds> - Set refresh interval (30-3600)
/info - Show configuration"""
            await self.send_message(chat_id, help_text)
        
        elif text == "/status":
            next_scan = max(0, int(self.scanner.next_scan_time - time.time())) if self.scanner.next_scan_time else 0
            status_text = f"""🟢 Scanner Running

Step 2 : {'ON' if self.scanner.step2_enabled else 'OFF'}
Step 3 : {'ON' if self.scanner.step3_enabled else 'OFF'}
Step 4 : {'ON' if self.scanner.step4_enabled else 'OFF'}

Refresh Interval : {self.scanner.refresh_interval} seconds
Next Scan : {next_scan} seconds"""
            await self.send_message(chat_id, status_text)
        
        elif text == "/step2 on":
            self.scanner.step2_enabled = True
            await self.send_message(chat_id, "✓ Step 2 enabled")
        
        elif text == "/step2 off":
            self.scanner.step2_enabled = False
            await self.send_message(chat_id, "✓ Step 2 disabled")
        
        elif text == "/step3 on":
            self.scanner.step3_enabled = True
            await self.send_message(chat_id, "✓ Step 3 enabled")
        
        elif text == "/step3 off":
            self.scanner.step3_enabled = False
            await self.send_message(chat_id, "✓ Step 3 disabled")
        
        elif text == "/step4 on":
            self.scanner.step4_enabled = True
            await self.send_message(chat_id, "✓ Step 4 enabled")
        
        elif text == "/step4 off":
            self.scanner.step4_enabled = False
            await self.send_message(chat_id, "✓ Step 4 disabled")
        
        elif text == "/all on":
            self.scanner.step2_enabled = True
            self.scanner.step3_enabled = True
            self.scanner.step4_enabled = True
            await self.send_message(chat_id, "✓ All steps enabled")
        
        elif text == "/all off":
            self.scanner.step2_enabled = False
            self.scanner.step3_enabled = False
            self.scanner.step4_enabled = False
            await self.send_message(chat_id, "✓ All steps disabled")
        
        elif text == "/pause":
            await self.scanner.pause()
            await self.send_message(chat_id, "✓ Scanner paused")
        
        elif text == "/resume":
            await self.scanner.resume()
            await self.send_message(chat_id, "✓ Scanner resumed")
        
        elif text == "/refresh":
            await self.scanner.refresh_now()
            await self.send_message(chat_id, "✓ Refresh triggered")
        
        elif text == "/restart":
            await self.scanner.restart()
            await self.send_message(chat_id, "✓ Scanner restarted")
        
        elif text.startswith("/time "):
            try:
                seconds = int(text.split()[1])
                if 30 <= seconds <= 3600:
                    self.scanner.refresh_interval = seconds
                    await self.send_message(chat_id, f"✓ Refresh interval set to {seconds} seconds")
                else:
                    await self.send_message(chat_id, "✗ Interval must be between 30 and 3600 seconds")
            except:
                await self.send_message(chat_id, "✗ Invalid format. Use: /time <seconds>")
        
        elif text == "/info":
            info_text = f"""Generated Links : {GENERATED_LINKS}
Concurrent Per Link : {CONCURRENT_SCAN_PER_LINK}
Refresh Interval : {self.scanner.refresh_interval}
Browser : Playwright
Mode : Async"""
            await self.send_message(chat_id, info_text)
    
    async def run(self):
        """Run command listener loop"""
        print("Starting Telegram command handler...")
        
        while self.running:
            try:
                updates = await self.get_updates()
                
                for update in updates:
                    message = update.get("message")
                    if message and message.get("text"):
                        await self.handle_command(message)
                
            except Exception as e:
                print(f"Error in command handler: {e}")
                await asyncio.sleep(5)
    
    def stop(self):
        """Stop command handler"""
        self.running = False


async def main():
    # Initialize components
    shortener = Link999Shortener(LINK999_API_TOKEN, LINK999_DOMAIN)
    telegram_sender = TelegramSender(BOT_TOKEN, CHAT_ID)
    scanner = TaskScanner(shortener, telegram_sender)
    command_handler = TelegramCommandHandler(BOT_TOKEN, CHAT_ID, AUTHORIZED_USER_ID, scanner)
    
    # Initialize browser
    await scanner.init_browser()
    
    # Create Flask app for health check
    app = Flask(__name__)
    
    @app.route('/')
    def health_check():
        return {"status": "ok", "service": "octolink-scanner"}
    
    @app.route('/health')
    def health():
        return {"status": "healthy"}
    
    # Run Flask in background thread
    import threading
    port = int(os.environ.get('PORT', 5000))
    flask_thread = threading.Thread(
        target=lambda: app.run(host='0.0.0.0', port=port, use_reloader=False)
    )
    flask_thread.daemon = True
    flask_thread.start()
    print(f"Flask server running on port {port}")
    
    # Run scanner and command handler concurrently
    try:
        await asyncio.gather(
            scanner.run_scan_loop(),
            command_handler.run()
        )
    except KeyboardInterrupt:
        print("\nShutting down...")
        command_handler.stop()
        await scanner.close_browser()


if __name__ == "__main__":
    asyncio.run(main())
