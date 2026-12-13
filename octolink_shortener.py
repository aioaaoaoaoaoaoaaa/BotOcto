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

# Configuration
GENERATED_LINKS = 10
CONCURRENT_SCAN_PER_LINK = 3
REFRESH_INTERVAL = 60

# Telegram Configuration
BOT_TOKEN = '8832029872:AAGb6Sn0x3MqUeqTx4pYhVR0imkJlaetxlo'
CHAT_ID = '-1004419177767'
AUTHORIZED_USER_ID = '8581799806'

# Link999 API Configuration
LINK999_API_TOKEN = 'c4aa527702c6a8fe6cb1d1427bfbb10dbebfddc2'
LINK999_DOMAIN = 'link999.app'  # link999.app or link999.win

# Link999 Dashboard Credentials
LINK999_USERNAME = 'donam962004@gmail.com'
LINK999_PASSWORD = 'nam523181'
LINK999_LOGIN_URL = 'https://link999.app/auth/signin'

USER_AGENTS = [
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/119.0.0.0 Safari/537.36',
]

ANTI_BOT_INIT_SCRIPT = """
    Object.defineProperty(navigator, 'webdriver', {
        get: () => undefined
    });
    Object.defineProperty(navigator, 'plugins', {
        get: () => [1, 2, 3, 4, 5]
    });
    Object.defineProperty(navigator, 'languages', {
        get: () => ['vi-VN', 'vi', 'en-US', 'en']
    });
    window.chrome = {
        runtime: {}
    };
"""

# Step Campaign Types
STEP_CAMPAIGNS = {
    "step2": 3,  # Google Search 3 Step
    "step3": 4,  # Google Search 2 Step
    "step4": 5,  # Google Search 4 Step
    "social": 1  # Social
}

# Campaign display/scan order and labels for Telegram report
CAMPAIGN_ORDER = ['step4', 'social', 'step2', 'step3']
CAMPAIGN_LABELS = {
    'step4': '4 step',
    'step3': '2 step',
    'step2': '3 step',
    'social': 'Social',
}
# Links per campaign per cycle (default: GENERATED_LINKS)
CAMPAIGN_LINKS = {
    'social': 5,
}

# Dashboard campaign type -> step key
CAMPAIGN_TYPE_TO_STEP = {
    'Google 4 Step': 'step4',
    'Google 3 Step': 'step2',
    'Google 2 Step': 'step3',
    'Social': 'social',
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


class KeywordScanner:
    """Scanner to extract keywords and domains from task pages"""

    async def scan_task_info(self, task_id: str, verbose: bool = True) -> tuple:
        """
        Scan task directly from linkhuongdan.online to extract keyword and domain

        Args:
            task_id: Task ID to scan
            verbose: Print detailed logs

        Returns:
            (domain, keyword) tuple or ('', '') if failed
        """
        clean_id = str(task_id).strip('/')
        if not clean_id or clean_id in ('-', '819', 'None'):
            return ('', '')

        url = f"https://linkhuongdan.online/{clean_id}/?qq=complete"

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
                keyword = ''
                copy_span = soup.find('span', attrs={'data-ctc-copy': True})
                if copy_span:
                    keyword = copy_span.get('data-ctc-copy', '').strip()
                if not keyword:
                    ctc_inline = soup.find('span', id=re.compile(r'^ctc-inline-'))
                    if ctc_inline:
                        keyword = ctc_inline.text.strip()

                # Extract domain from page content
                domain = ''
                text_content = soup.get_text()
                # Look for m.domain pattern
                m_domain = re.search(r'\b(m\.[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|net|org|io|vip|top|club|site|app|bet|live|online))\b', text_content, re.IGNORECASE)
                if m_domain:
                    domain = m_domain.group(1).lower()

                return (domain, keyword)
        except Exception as e:
            if verbose:
                print(f"[Scanner] Error: {e}")

        return ('', '')


class ViewScraper:
    """Scrape campaign views from Link999 dashboard"""

    # Login selectors
    EMAIL_SELECTORS = [
        'input[name="username"]',
        'input#username',
        'input#signin-username',
        'input[type="email"]',
        'input[name="email"]',
        'input[placeholder*="email"]',
        'input[placeholder*="Email"]',
        'input[placeholder*="username"]',
        'input[placeholder*="Username"]',
        'input[placeholder*="Tên đăng nhập"]',
        'input[placeholder*="địa chỉ email"]',
    ]

    PASSWORD_SELECTORS = [
        'input[name="password"]',
        'input#password',
        'input#signin-password',
        'input[type="password"]',
        'input[placeholder*="password"]',
        'input[placeholder*="Password"]',
        'input[placeholder*="Mật khẩu"]',
    ]

    SUBMIT_SELECTORS = [
        'button#invisibleCaptchaSignin',
        'button[type="submit"]',
        'button:has-text("Sign In")',
        'button:has-text("Đăng nhập")',
        'button:has-text("Đăng Nhập Ngay")',
        'button:has-text("Login")',
        'input[type="submit"]',
    ]

    LOGIN_KEYWORDS = ['sign in', 'login', 'email', 'password', 'username', 'đăng nhập', 'đăng nhập ngay']

    def __init__(self, username, password, login_url):
        self.username = username
        self.password = password
        self.login_url = login_url
        self.domain = urlparse(login_url).netloc
        self.dashboard_url = f"https://{self.domain}/member/dashboard"

    async def _find_first(self, page, selectors):
        """Find first matching element"""
        for selector in selectors:
            try:
                elem = await page.query_selector(selector)
                if elem:
                    return elem
            except:
                continue
        return None

    async def _simulate_typing(self, page, element, text):
        """Simulate human typing"""
        for char in text:
            await element.type(char, delay=random.randint(50, 150))
            await asyncio.sleep(random.uniform(0.05, 0.15))

    async def auto_login(self, page):
        """Auto login to dashboard"""
        try:
            # Find and fill email
            email_field = await self._find_first(page, self.EMAIL_SELECTORS)
            if email_field:
                await email_field.click()
                await asyncio.sleep(random.uniform(0.3, 0.6))
                await self._simulate_typing(page, email_field, self.username)
                await asyncio.sleep(random.uniform(0.5, 1.0))

            # Find and fill password
            password_field = await self._find_first(page, self.PASSWORD_SELECTORS)
            if password_field:
                await password_field.click()
                await asyncio.sleep(random.uniform(0.3, 0.6))
                await self._simulate_typing(page, password_field, self.password)
                await asyncio.sleep(random.uniform(0.5, 1.0))

            # Click submit
            submit_button = await self._find_first(page, self.SUBMIT_SELECTORS)
            if submit_button:
                await asyncio.sleep(random.uniform(0.2, 0.5))
                try:
                    await submit_button.click(timeout=15000)
                except:
                    try:
                        await submit_button.evaluate("el => el.click()")
                    except:
                        await submit_button.dispatch_event('click')
                return True

            return False
        except Exception as e:
            print(f"Login error: {e}")
            return False

    async def scrape_views(self):
        """Scrape campaign views from dashboard. Returns list of dicts or None on failure."""
        if not self.username or not self.password:
            return None

        try:
            async with async_playwright() as p:
                browser = await p.chromium.launch(headless=True, args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-web-security',
                    '--disable-features=VizDisplayCompositor',
                ])
                context = await browser.new_context(
                    user_agent=random.choice(USER_AGENTS),
                    viewport={'width': 1920, 'height': 1080},
                    locale='vi-VN',
                    timezone_id='Asia/Ho_Chi_Minh',
                    permissions=['geolocation'],
                    geolocation={'latitude': 21.0285, 'longitude': 105.8542},
                )
                page = await context.new_page()

                # Anti-bot init script
                await page.add_init_script(ANTI_BOT_INIT_SCRIPT)

                # Go to login page
                await page.goto(self.login_url, wait_until='domcontentloaded', timeout=60000)
                await asyncio.sleep(random.uniform(3, 7))

                # Check if login form is present (more reliable than body keywords)
                email_field = await self._find_first(page, self.EMAIL_SELECTORS)
                if email_field:
                    print("[ViewScraper] Login form detected, logging in...")
                    if await self.auto_login(page):
                        await asyncio.sleep(random.uniform(4, 8))
                        print(f"[ViewScraper] After login URL: {page.url}")
                    else:
                        print("[ViewScraper] Login failed")
                        await browser.close()
                        return None

                # Go to dashboard
                try:
                    await page.goto(self.dashboard_url, wait_until='domcontentloaded', timeout=90000)
                except Exception as goto_err:
                    print(f"[ViewScraper] Dashboard goto timeout, retrying: {goto_err}")
                    await asyncio.sleep(3)
                    await page.goto(self.dashboard_url, wait_until='domcontentloaded', timeout=90000)
                await asyncio.sleep(random.uniform(2, 5))

                # Wait for campaign cards to render (dashboard is a SPA)
                try:
                    await page.wait_for_selector('strong.text-success', timeout=30000)
                except Exception:
                    print("[ViewScraper] Timeout waiting for campaign cards")
                await asyncio.sleep(random.uniform(1, 3))

                print(f"[ViewScraper] Dashboard URL: {page.url}")

                # Scrape campaign info
                results = await self._read_campaign_info(page)

                await browser.close()
                return results
        except Exception as e:
            print(f"View scrape error: {e}")
            return None

    async def _read_campaign_info(self, page):
        """Read campaign view counts from dashboard - ported from kiemgao.py"""
        results = []
        try:
            success_elements = await page.query_selector_all('strong.text-success')
            print(f"[ViewScraper] Found {len(success_elements)} strong.text-success elements")

            for idx, success_elem in enumerate(success_elements):
                try:
                    remaining_codes = (await success_elem.inner_text()).strip()

                    campaign_info = await success_elem.evaluate('''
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
                            let campType = null;

                            if (/google\\s*4\\s*step/i.test(normalized)) {
                                campType = 'Google 4 Step';
                            } else if (/google\\s*3\\s*step/i.test(normalized)) {
                                campType = 'Google 3 Step';
                            } else if (/google\\s*2\\s*step/i.test(normalized)) {
                                campType = 'Google 2 Step';
                            } else if (/google\\s*\\(?1\\s*step\\)?/i.test(normalized)) {
                                campType = 'Google 1 Step';
                            } else if (/soci(?:al|cal)/i.test(normalized)) {
                                campType = 'Social';
                            }

                            const small = badge?.parentElement?.querySelector('small') || card.querySelector('small');
                            const smallText = small ? (small.innerText || small.textContent || '') : '';
                            const m = smallText.match(/(\\d[\\d,.]*)\\s*camp/i);

                            return campType ? {type: campType, camps: m ? m[1] : null} : null;
                        }
                    ''')

                    if campaign_info:
                        camp_type = campaign_info.get('type') or "Unknown"
                        camps = campaign_info.get('camps') or "0"
                        print(f"[ViewScraper] {camp_type}: {camps} camp | {remaining_codes} mã")
                        results.append({
                            'type': camp_type,
                            'camps': camps,
                            'remaining': remaining_codes
                        })
                    else:
                        print(f"[ViewScraper] Skipping element #{idx + 1} (unsupported campaign)")
                except Exception as e:
                    print(f"[ViewScraper] Error reading element #{idx + 1}: {e}")
                    continue

            if not results:
                # Diagnostics: dump page state so we can see what went wrong
                try:
                    badges = await page.query_selector_all('.badge')
                    badge_texts = []
                    for b in badges[:10]:
                        badge_texts.append((await b.inner_text()).strip())
                    print(f"[ViewScraper] No campaigns parsed. URL={page.url}, badges={badge_texts}")
                except Exception:
                    pass
        except Exception as e:
            print(f"[ViewScraper] Error reading campaign info: {e}")

        order_map = {
            'Google 4 Step': 0,
            'Google 3 Step': 1,
            'Google 2 Step': 2,
            'Google 1 Step': 3,
            'Social': 4,
        }
        results.sort(key=lambda x: order_map.get(x.get('type'), 99))
        return results


class TaskScanner:
    def __init__(self, shortener, telegram_sender):
        self.shortener = shortener
        self.telegram_sender = telegram_sender
        self.task_ids = set()
        self.step_task_ids = {}  # step -> set of task_ids
        self.keyword_results = {}  # task_id -> (domain, keyword)
        self.last_campaigns = None  # last dashboard scrape result
        self.browser = None
        self.playwright = None
        self.semaphore = asyncio.Semaphore(5)  # Limit concurrent browser operations
        self.keyword_scanner = KeywordScanner()
        self.view_scraper = ViewScraper(LINK999_USERNAME, LINK999_PASSWORD, LINK999_LOGIN_URL)

        # Step states
        self.step2_enabled = False
        self.step3_enabled = False
        self.step4_enabled = True
        self.social_enabled = True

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
        self.step_task_ids.clear()
        self.scanning = True
        
        try:
            # Scrape dashboard first: skip campaigns with 0 mã còn lại
            campaigns = await self.view_scraper.scrape_views()
            self.last_campaigns = campaigns

            remaining_by_step = {}
            if campaigns:
                for item in campaigns:
                    key = CAMPAIGN_TYPE_TO_STEP.get(item.get('type'))
                    if not key:
                        continue
                    try:
                        remaining_by_step[key] = int(
                            str(item.get('remaining', '0')).replace(',', '').replace('.', '')
                        )
                    except (ValueError, TypeError):
                        remaining_by_step[key] = None

            # Scan each enabled campaign in batches: generate its links, scan them, then next
            for step in CAMPAIGN_ORDER:
                if not getattr(self, f"{step}_enabled", False):
                    continue

                remaining = remaining_by_step.get(step)
                if remaining == 0:
                    print(f"[{step}] 0 mã còn lại trên dashboard, bỏ qua quét")
                    continue

                n_links = CAMPAIGN_LINKS.get(step, GENERATED_LINKS)
                all_links = []
                for i in range(n_links):
                    short_url = await self.shortener.shorten_url(
                        long_url=self.shortener.generate_random_url(),
                        alias=self.shortener.generate_random_alias(),
                        campaign_type=STEP_CAMPAIGNS[step]
                    )
                    if short_url:
                        print(f"✓ Link {i+1}/{n_links} ({step}): {short_url}")
                        all_links.append(short_url)
                    else:
                        print(f"✗ Failed to create link {i+1}/{n_links} ({step})")

                if not all_links:
                    print(f"No links generated for {step}, skipping")
                    continue

                # Scan all links of this campaign concurrently (each link scanned CONCURRENT_SCAN_PER_LINK times)
                scan_tasks = []
                for link in all_links:
                    scan_tasks.append(self.scan_link_concurrent(link))

                results = await asyncio.gather(*scan_tasks, return_exceptions=True)

                # Collect task IDs for this campaign
                for result in results:
                    if isinstance(result, set):
                        self.task_ids.update(result)
                        self.step_task_ids.setdefault(step, set()).update(result)

            print(f"Found {len(self.task_ids)} unique task IDs:")
            for task_id in self.task_ids:
                print(f"  - {task_id}")

            # Scan keywords for all task IDs and wait for completion
            await self._run_keyword_async()

            return self.task_ids
            
        finally:
            self.scanning = False

    async def _run_keyword_async(self):
        """Scan keywords and domains for all task IDs async and wait for completion"""
        task_ids_copy = set(self.task_ids)
        results = []

        for task_id in task_ids_copy:
            if task_id not in self.keyword_results:
                try:
                    domain, keyword = await self.keyword_scanner.scan_task_info(task_id, verbose=False)
                    self.keyword_results[task_id] = (domain, keyword)
                    if keyword:
                        results.append(f"{task_id}: {keyword}")
                    elif domain:
                        results.append(f"{task_id}: {domain}")
                except Exception as e:
                    pass  # Silent error

        # Print results compactly
        if results:
            print("[Scanner] Results:")
            for result in results:
                print(f"  {result}")
        print(f"[Scanner] Completed. Found {len(results)} results.")

    async def send_telegram_report(self):
        """Send report to Telegram with view counts"""
        current_time = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Reuse dashboard scrape from scan_cycle; scrape again only if unavailable
        campaigns = self.last_campaigns
        if campaigns is None:
            campaigns = await self.view_scraper.scrape_views()
            self.last_campaigns = campaigns

        # Map scraped campaign types to step keys
        view_counts = {}
        if campaigns:
            for item in campaigns:
                key = CAMPAIGN_TYPE_TO_STEP.get(item.get('type'))
                if key:
                    view_counts[key] = item.get('remaining', '0')

        # Build message split by campaign section (shows even when 0 mã)
        # Dedup: a task ID already shown in an earlier section is skipped in later ones
        message_lines = []
        first_section = True
        seen_task_ids = set()
        for key in CAMPAIGN_ORDER:
            if not getattr(self, f"{key}_enabled", False):
                continue
            if not first_section:
                message_lines.append("")
            first_section = False

            tasks = sorted(self.step_task_ids.get(key, set()) - seen_task_ids)
            seen_task_ids.update(tasks)
            message_lines.append(
                f"<u><code>{CAMPAIGN_LABELS[key]}</code></u>: {view_counts.get(key, '?')} - {len(tasks)} mã"
            )
            for task_id in tasks:
                if task_id in self.keyword_results:
                    domain, keyword = self.keyword_results[task_id]
                    if keyword:
                        line = f"{task_id}: <code>{keyword}</code>"
                    elif domain:
                        line = f"{task_id}: <code>{domain}</code>"
                    else:
                        line = f"{task_id}"
                else:
                    line = f"{task_id}"
                message_lines.append(line)

        message = "\n".join(message_lines) if message_lines else "HẾT MÃ"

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
                self.step_task_ids.clear()
                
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
        self.step_task_ids.clear()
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
/social on - Enable Social
/social off - Disable Social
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
Social : {'ON' if self.scanner.social_enabled else 'OFF'}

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
        
        elif text == "/social on":
            self.scanner.social_enabled = True
            await self.send_message(chat_id, "✓ Social enabled")
        
        elif text == "/social off":
            self.scanner.social_enabled = False
            await self.send_message(chat_id, "✓ Social disabled")
        
        elif text == "/all on":
            self.scanner.step2_enabled = True
            self.scanner.step3_enabled = True
            self.scanner.step4_enabled = True
            self.scanner.social_enabled = True
            await self.send_message(chat_id, "✓ All steps enabled")
        
        elif text == "/all off":
            self.scanner.step2_enabled = False
            self.scanner.step3_enabled = False
            self.scanner.step4_enabled = False
            self.scanner.social_enabled = False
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
