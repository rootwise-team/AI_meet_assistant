#!/usr/bin/env python3
"""Bot Recorder - Selenium version"""
import argparse, logging, re, sys, time
from typing import Optional
from threading import Thread, Event
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException, WebDriverException
from webdriver_manager.chrome import ChromeDriverManager

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class MeetingPlatform:
    GOOGLE_MEET = "google_meet"
    TELEMOST = "telemost"
    ZOOM = "zoom"

def detect_platform(url: str) -> Optional[str]:
    if re.match(r'https?://meet\.google\.com/', url): return MeetingPlatform.GOOGLE_MEET
    elif re.match(r'https?://.*zoom\.us/', url): return MeetingPlatform.ZOOM
    elif re.match(r'https?://telemost\.yandex\.ru/', url): return MeetingPlatform.TELEMOST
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
        self.bot_status = "unknown"
    
    def setup_browser(self):
        chrome_options = Options()
        chrome_options.add_argument("--start-maximized")
        chrome_options.add_argument("--window-position=0,0")
        chrome_options.add_argument("--no-sandbox")
        chrome_options.add_argument("--disable-dev-shm-usage")
        chrome_options.add_argument("--window-size=1280,720")
        chrome_options.add_argument("--enable-audio-service-sandbox=false")
        chrome_options.add_argument("--autoplay-policy=no-user-gesture-required")
        chrome_options.add_argument("--use-fake-ui-for-media-stream")
        chrome_options.add_argument("--use-fake-device-for-media-stream")
        chrome_options.add_argument("--disable-blink-features=AutomationControlled")
        service = Service('/usr/local/bin/chromedriver')
        self.driver = webdriver.Chrome(service=service, options=chrome_options)
        self.driver.execute_cdp_cmd('Page.addScriptToEvaluateOnNewDocument', {'source': 'Object.defineProperty(navigator, "webdriver", {get: () => undefined});'})
        logger.info("Browser launched")
    
    def bot_monitoring(self, check_interval: int = 5 ):
        self.monitoring_active.set()
        monitor_thread = Thread(target=self._monitor_bot_status, args=(check_interval,), daemon=True)
        monitor_thread.start()
        logger.info("Bot monitoring started...")

    def _bot_monitoring_stop(self):
        self.monitoring_active.clear()
        logger.info("Bot monitoring stopped...")

    def _monitor_bot_status(self, check_interval: int = 5):
        while self.monitoring_active.is_set():
            try:
                status, details = self.check_bot_status()

                if status != self.bot_status:
                    logger.info(f"Bot status changed: {self.bot_status} -> {status} ({details})")
                    self.bot_status = status

                    if status == "disconnected":
                        logger.warning("Bot was disconnected from meeting!")

                    elif status == "error":
                        logger.error(f"Bot encountered an error: {details}")

                time.sleep(check_interval)

            except Exception as e:
                logger.error(f"Error in monitoring thread: {e}")
                time.sleep(check_interval)

    def check_bot_status(self):
        if not self.driver:
            return "error", "Driver not initialized"
        
        try:
            current_url = self.driver.current_url
            if not current_url:
                return "error", "Browser window closed"
            
            if self.platform == MeetingPlatform.TELEMOST:
                return self._check_telemost_status()
            # elif self.platform == MeetingPlatform.GOOGLE_MEET:
            #     return self._check_google_meet_status()
            # elif self.platform == MeetingPlatform.ZOOM:       WILL BE LATER!!!
            #     return self._check_zoom_status()
            # else:
                # return "unknown", f"Unknown platform: {self.platform}"
                
        except WebDriverException as e:
            return "error", f"WebDriver error: {str(e)}"
        except Exception as e:
            return "error", f"Unexpected error: {str(e)}"
        
    def _check_telemost_status(self):
        try:
            # Check if browser is still working
            try:
                current_url = self.driver.current_url
            except:
                logger.info("Browser closed")
                return "disconnected", "Browser closed"

            if "telemost.yandex.ru" in current_url:
                # Check for main page (meeting ended)
                try:
                    main_title = self.driver.find_elements(By.XPATH, '//*[contains(text(), "Яндекс Телемост - видеовстречи по ссылке")]')
                    if main_title:
                        return "disconnected", "On main page (not in meeting)"
                except:
                    pass

                # Check for meeting ended messages
                try:
                    ended = self.driver.find_elements(By.XPATH, '//*[contains(text(), "Встреча завершена") or contains(text(), "Вы покинули")]')
                    if ended:
                        return "disconnected", "Meeting ended message found"
                except:
                    pass

            return "connected", "In meeting"
        except WebDriverException as e:
            logger.info(f"WebDriver error: {e}")
            return "disconnected", "Browser error"
        except Exception as e:
            return "error", f"Check error: {str(e)}"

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

                # Wait for meeting page to fully load before starting monitoring
                time.sleep(10)

                # Start monitoring and wait for meeting to end or duration to expire
                self.bot_monitoring(check_interval=3)
                end_time = time.time() + self.duration
                start_time = time.time()

                while time.time() < end_time:
                    # Check if meeting ended or bot was disconnected
                    if self.bot_status in ["disconnected", "error"]:
                        elapsed = int(time.time() - start_time)
                        logger.info(f"=== MEETING ENDED ===")
                        logger.info(f"Status: {self.bot_status}, Duration: {elapsed}s")
                        break
                    time.sleep(3)

                self._bot_monitoring_stop()
                logger.info("=== RECORDING FINISHED ===")
                return True
            return False
        finally:
            if self.driver:
                self.driver.quit()
    
    def join_telemost(self) -> bool:
        try:
            self.driver.get(self.url)
            time.sleep(3)
            try:
                btn = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.XPATH, '//button[contains(@class, "continueInBrowserButton")]')))
                btn.click()
                logger.info("Successfully pressed the continue button")
                time.sleep(2)
            except: pass

            try:
                inp = WebDriverWait(self.driver, 5).until(EC.presence_of_element_located((By.XPATH, '//input[@type="text"]')))
                inp.send_keys(self.bot_name)
                logger.info("Successfully inserted the name")
            except: pass

            try:
                btn = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.XPATH,  '//button[contains(@class, "Button2") and @title="Выключить микрофон"]')))
                btn.click()
                logger.info("Successfully turn off the microphone")
                time.sleep(2)
            except: pass

            try:
                btn = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.XPATH, '//button[contains(@class, "Button2") and @title="Выключить камеру"]')))
                btn.click()
                logger.info("Successfully turn off the camera")
                time.sleep(2)
            except: pass

            try:
                btn = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.XPATH, '//button[@data-test-id="enter-conference-button"]')))
                btn.click()
                logger.info("Successfully pressed the join button")
                time.sleep(5)
                return True
            except: return False
        except: return False
    
    def join_google_meet(self) -> bool:
        try:
            self.driver.get(self.url)
            time.sleep(3)
            try:
                inp = WebDriverWait(self.driver, 5).until(EC.presence_of_element_located((By.XPATH, '//input[@type="text"]')))
                inp.send_keys(self.bot_name)
            except: pass
            try:
                btn = WebDriverWait(self.driver, 5).until(EC.element_to_be_clickable((By.XPATH, '//button[contains(., "Join")]')))
                btn.click()
                time.sleep(5)
                return True
            except: return False
        except: return False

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
