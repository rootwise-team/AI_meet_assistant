#!/usr/bin/env python3
"""Bot Recorder - Selenium version"""
import argparse, logging, re, sys, time
from typing import Optional
import os
from threading import Thread, Event
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager
from selenium.webdriver.common.keys import Keys

# IMPORTANT: Unbuffered output to see logs immediately
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)
# Force stdout to be unbuffered
sys.stdout.reconfigure(line_buffering=True)
logger = logging.getLogger(__name__)
CODE_VERSION = "2026-02-16-v3"  # Change this to verify correct image is running

class MeetingPlatform:
    GOOGLE_MEET = "google_meet"
    TELEMOST = "telemost"
    ZOOM = "zoom"

def detect_platform(url: str) -> Optional[str]:
    if re.match(r'https?://meet\.google\.com/', url): return MeetingPlatform.GOOGLE_MEET
    elif re.match(r'https?://.*zoom\.us/', url): return MeetingPlatform.ZOOM
    elif re.match(r'https?://telemost\.yandex\.ru/', url): return MeetingPlatform.TELEMOST
    elif re.match(r'https?://telemost\.360\.yandex\.ru/', url): return MeetingPlatform.TELEMOST
    return None

class BotRecorder:
    def __init__(self, url: str, bot_name: str, task_id: str, duration: int = 3600):
        self.url = url
        self.bot_name = bot_name
        self.task_id = task_id
        self.duration = duration
        self.platform = detect_platform(url)
        self.driver = None
        self.monitoring_active = Event()
        self.meeting_ended = Event()
        self.bot_status = "unknown"
        self.join_attempts = 0  # Track join attempts
    
    def setup_browser(self):
        chrome_options = Options()
        chrome_options.add_argument("--start-maximized")
        chrome_options.add_argument("--window-position=0,0")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--disable-gpu")
        chrome_options.add_argument("--disable-software-rasterizer")
        chrome_options.add_argument("--window-size=1280,720")
        chrome_options.add_argument("--enable-audio-service-sandbox=false")
        chrome_options.add_argument("--autoplay-policy=no-user-gesture-required")
        chrome_options.add_argument("--use-fake-ui-for-media-stream")
        chrome_options.add_argument("--use-fake-device-for-media-stream")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        service = Service('/usr/local/bin/chromedriver')
        self.driver = webdriver.Chrome(service=service, options=chrome_options)
        self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {'source': 'Object.defineProperty(navigator, "webdriver", {get: () => undefined});'})
        logger.info(f"Browser launched (code version: {CODE_VERSION})")
        sys.stdout.flush()
    
    def bot_monitoring(self, check_interval: int = 3):
        self.monitoring_active.set()
        self.monitor_thread = Thread(
            target=self._monitor_bot_status,
            args=(check_interval,),
            daemon=False
        )
        self.monitor_thread.start()
        logger.info("Bot monitoring started")

    def _bot_monitoring_stop(self):
        self.monitoring_active.clear()
        self.monitor_thread.join(timeout=5)

        logger.info("Bot monitoring stopped...")

    def _monitor_bot_status(self, check_interval: int = 3):
        # Grace period: wait 15 seconds before starting status checks
        # This gives the meeting time to fully load
        logger.info("Grace period: waiting 15 seconds for meeting to fully load...")
        time.sleep(15)
        logger.info("Grace period ended, starting status checks")
        
        consecutive_disconnected = 0
        max_disallowed_consecutive = 3  # Need 3 consecutive failures to consider ended
        
        while self.monitoring_active.is_set() and not self.meeting_ended.is_set():
            try:
                status, details = self.check_bot_status()
                self.bot_status = status

                if status == "disconnected":
                    consecutive_disconnected += 1
                    logger.warning(f"Disconnected detected ({consecutive_disconnected}/{max_disallowed_consecutive}): {details}")
                    
                    if consecutive_disconnected >= max_disallowed_consecutive:
                        logger.warning(f"Meeting ended detected: {details}")
                        self.meeting_ended.set()
                        return
                else:
                    consecutive_disconnected = 0  # Reset counter if connected

                time.sleep(check_interval)

            except Exception as e:
                logger.error(f"Error in monitoring thread: {e}")
                self.bot_status = "error"
                self.meeting_ended.set()
                return

    def check_bot_status(self):
        if not self.driver:
            return "disconnected", "Driver not initialized"

        try:
            current_url = self.driver.current_url
            if not current_url:
                return "disconnected", "Browser window closed"

            if self.platform == MeetingPlatform.TELEMOST:
                return self._check_telemost_status()
            elif self.platform == MeetingPlatform.GOOGLE_MEET:
                return self._check_google_meet_status()
            # elif self.platform == MeetingPlatform.ZOOM:       WILL BE LATER!!!
            #     return self._check_zoom_status()
            else:
                return "connected", "In meeting"

        except WebDriverException as e:
            logger.info(f"WebDriver exception - browser likely closed: {str(e)[:100]}")
            return "disconnected", "Browser connection lost"
        except Exception as e:
            logger.error(f"Unexpected error in status check: {str(e)}")
            return "disconnected", f"Status check failed: {str(e)}"
        
    def _check_telemost_status(self):
        try:
            try:
                current_url = self.driver.current_url
            except Exception:
                return "disconnected", "Browser closed"
            
            logger.info(f"[DEBUG] Telemost check: URL = {current_url}")
            
            # Check if redirected to main page (meeting ended)
            # If URL is exactly the base URL without any path, meeting has ended
            base_urls = [
                "https://telemost.yandex.ru",
                "https://telemost.360.yandex.ru",
                "https://telemost.yandex.ru/",
                "https://telemost.360.yandex.ru/"
            ]
            
            if current_url.rstrip('/') in base_urls:
                logger.info(f"Redirected to main page - meeting ended: {current_url}")
                return "disconnected", "Redirected to main page"
            
            # If URL has any path (like /j/12345), meeting is ongoing
            return "connected", "In meeting (on meeting page)"

        except Exception as e:
            return "disconnected", f"Telemost check failed: {e}"

    def _check_google_meet_status(self):
        pass

    def start(self):
        if not self.platform:
            return False
        try:
            self.setup_browser()
            if self.platform == MeetingPlatform.TELEMOST:
                success = self.join_telemost()
            elif self.platform == MeetingPlatform.GOOGLE_MEET:
                success = self.join_google_meet()
            else:
                return False
            if success:
                logger.info("=== BOT JOINED MEETING ===")
                self.bot_status = "connected"
                sys.stdout.flush()

                # Wait for meeting page to fully load before starting monitoring
                time.sleep(10)

                # Start monitoring and wait for meeting to end or duration to expire
                self.bot_monitoring(check_interval=3)

                end_time = time.time() + self.duration
                start_time = time.time()
                loop_count = 0

                logger.info(f"Starting main loop, will run for max {self.duration} seconds")

                while time.time() < end_time:
                    loop_count += 1

                    if self.meeting_ended.is_set():
                        elapsed = int(time.time() - start_time)
                        logger.info("=== MEETING ENDED ===")
                        logger.info(f"Status: {self.bot_status}, Duration: {elapsed}s")
                        break

                    # Просто лог раз в минуту
                    if loop_count % 20 == 0:
                        elapsed = int(time.time() - start_time)
                        logger.info(
                            f"Still recording... Status: {self.bot_status}, Duration: {elapsed}s"
                        )

                    time.sleep(3)

                self._bot_monitoring_stop()
                logger.info("=== RECORDING FINISHED ===")
                sys.stdout.flush()
                os._exit(0)
                return True
            return False
        finally:
            # Safely close browser (may already be closed)
            if self.driver:
                try:
                    self.driver.quit()
                    logger.info("Browser closed successfully")
                    sys.stdout.flush()
                except Exception as e:
                    logger.info(f"Browser already closed or error during quit: {e}")
                    sys.stdout.flush()
    
    def join_telemost(self) -> bool:
        start_time = time.time()
        logger.info(f"=== Starting Telemost join process for task {self.task_id} ===")
        
        try:
            # Load page
            logger.info(f"Loading Telemost page: {self.url}")
            self.driver.get(self.url)
            load_time = time.time()
            logger.info(f"Page loaded in {load_time - start_time:.2f}s")
            logger.info(f"Current URL after load: {self.driver.current_url}")
            
            # Скриншот после загрузки
            self.driver.save_screenshot(f'/output/telemost_1_loaded_{self.task_id}.png')
            
            # Step 1: Continue button
            logger.info("Checking for continue button...")
            try:
                btn = WebDriverWait(self.driver, 3).until(
                    EC.element_to_be_clickable((By.XPATH, '//button[contains(@class, "continueInBrowserButton")]'))
                )
                btn.click()
                logger.info(f"Continue button pressed at {time.time() - load_time:.2f}s")
                time.sleep(1)
                self.driver.save_screenshot(f'/output/telemost_2_after_continue_{self.task_id}.png')
            except TimeoutException:
                logger.info("No continue button found (may not be needed)")
            except Exception as e:
                logger.warning(f"Error with continue button: {e}")

            # Step 2: Enter name
            logger.info("Entering bot name...")
            try:
                inp = WebDriverWait(self.driver, 5).until(
                    EC.element_to_be_clickable((By.XPATH, '//input[@type="text"]'))
                )
                inp.click()
                inp.send_keys(Keys.CONTROL, 'a')
                inp.send_keys(Keys.DELETE)
                inp.send_keys(self.bot_name)
                logger.info(f"Successfully inserted name: {self.bot_name}")
                self.driver.save_screenshot(f'/output/telemost_3_after_name_{self.task_id}.png')
            except TimeoutException:
                logger.info("Name input not found (may already be filled)")
            except Exception as e:
                logger.warning(f"Error entering name: {e}")

            # Step 3: Mute microphone
            logger.info("Checking microphone...")
            sys.stdout.flush()
            try:
                btn = WebDriverWait(self.driver, 3).until(
                    EC.element_to_be_clickable((By.XPATH, '//button[@data-testid="turn-off-mic-button"]'))
                )
                btn.click()
                logger.info(f"Microphone muted at {time.time() - load_time:.2f}s")
            except TimeoutException:
                logger.info("Microphone button not found (may already be muted)")
            except Exception as e:
                logger.warning(f"Error muting microphone: {e}")
            sys.stdout.flush()

            # Step 4: Mute camera
            logger.info("Checking camera...")
            sys.stdout.flush()
            try:
                camera_selectors = [
                    (By.XPATH, '//button[@data-testid="turn-off-cam-button"]'),
                    (By.XPATH, '//button[contains(@class, "Button2") and @title="Выключить камеру"]'),
                    (By.XPATH, '//button[@aria-label="Выключить камеру"]')
                ]
                cam_clicked = False
                for by, selector in camera_selectors:
                    try:
                        btn = WebDriverWait(self.driver, 2).until(EC.element_to_be_clickable((by, selector)))
                        btn.click()
                        logger.info(f"Camera muted using selector: {selector}")
                        cam_clicked = True
                        break
                    except:
                        continue
                if not cam_clicked:
                    logger.info("Camera button not found (may already be muted)")
            except Exception as e:
                logger.warning(f"Error muting camera: {e}")
            sys.stdout.flush()

            # Step 5: Join meeting
            logger.info("Pressing join button...")
            sys.stdout.flush()
            # Use "." instead of "text()" — text may be inside nested <span> elements
            join_selectors = [
                (By.XPATH, '//button[contains(., "Подключиться")]'),
                (By.XPATH, '//button[@data-testid="enter-conference-button"]'),
                (By.XPATH, '//button[contains(., "Войти")]'),
                (By.XPATH, '//button[contains(., "Join")]'),
                (By.XPATH, '//button[contains(@class, "joinMeetingButton")]'),
            ]
            join_success = False
            for by, selector in join_selectors:
                try:
                    btn = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((by, selector)))
                    btn.click()
                    logger.info(f"Join button pressed using selector: {selector}")
                    join_success = True
                    break
                except:
                    logger.info(f"Join selector not found: {selector}")
                    sys.stdout.flush()
                    continue
            if not join_success:
                logger.error("Join button not found with any selector")
                sys.stdout.flush()
                self.driver.save_screenshot(f'/output/telemost_error_join_{self.task_id}.png')
                return False
            logger.info("Join button clicked successfully")
            sys.stdout.flush()
            self.driver.save_screenshot(f'/output/telemost_4_after_join_click_{self.task_id}.png')
            time.sleep(5)  # Ждем загрузки конференции

            # После входа проверяем URL
            current_url = self.driver.current_url
            logger.info(f"URL after join: {current_url}")
            self.driver.save_screenshot(f'/output/telemost_5_after_join_{self.task_id}.png')
            
            # Проверяем, не редиректнуло ли на главную (значит встреча не создалась)
            if "telemost.yandex.ru" in current_url and not "/j/" in current_url:
                logger.error("Redirected to main page - meeting may not have started")
                return False

            total_time = time.time() - start_time
            logger.info(f"✅ Telemost join completed successfully in {total_time:.2f}s")
            return True

        except Exception as e:
            logger.error(f"❌ Failed to join Telemost: {e}", exc_info=True)
            try:
                self.driver.save_screenshot(f'/output/telemost_error_fatal_{self.task_id}.png')
            except:
                pass
            return False
        
        def join_google_meet(self) -> bool:
            start_time = time.time()
            logger.info(f"Starting Google Meet join process at {start_time}")
            
            try:
                # Load page
                logger.info("Loading Google Meet page...")
                self.driver.get(self.url)
                load_time = time.time()
                logger.info(f"Page loaded in {load_time - start_time:.2f}s")
                
                # Enter name
                logger.info("Entering bot name...")
                try:
                    inp = WebDriverWait(self.driver, 3).until(EC.presence_of_element_located((By.XPATH, '//input[@type="text"]')))
                    inp.send_keys(self.bot_name)
                    logger.info(f"Name entered at {time.time() - load_time:.2f}s")
                except TimeoutException:
                    logger.info("Name input not found (may already be filled)")
                except Exception as e:
                    logger.warning(f"Error entering name: {e}")

                # Join meeting
                logger.info("Pressing join button...")
                try:
                    btn = WebDriverWait(self.driver, 3).until(EC.element_to_be_clickable((By.XPATH, '//button[contains(., "Join")]')))
                    btn.click()
                    logger.info(f"Join button pressed at {time.time() - load_time:.2f}s")
                    time.sleep(2)  # Minimal wait for meeting to load
                except TimeoutException:
                    logger.error("Join button not found - cannot join meeting")
                    return False
                except Exception as e:
                    logger.error(f"Error pressing join button: {e}")
                    return False

                total_time = time.time() - start_time
                logger.info(f"Google Meet join completed in {total_time:.2f}s")
                return True
                
            except Exception as e:
                logger.error(f"Failed to join Google Meet: {e}")
                return False

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', required=True)
    parser.add_argument('--bot-name', required=True)
    parser.add_argument('--task-id', required=True)
    parser.add_argument('--duration', type=int, default=3600)
    args = parser.parse_args()
    recorder = BotRecorder(args.url, args.bot_name, args.task_id, args.duration)
    sys.exit(0 if recorder.start() else 1)

if __name__ == '__main__':
    main()
