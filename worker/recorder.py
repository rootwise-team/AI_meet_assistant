#!/usr/bin/env python3
"""
Bot Recorder - Automated meeting recorder using Playwright
"""
import argparse
import asyncio
import logging
import re
import sys
from typing import Optional
from playwright.async_api import async_playwright, Page, Browser
from playwright_stealth import Stealth

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[logging.StreamHandler(sys.stdout)]
)
logger = logging.getLogger(__name__)


class MeetingPlatform:
    """Supported meeting platforms"""
    GOOGLE_MEET = "google_meet"
    ZOOM = "zoom"
    TELEMOST = "telemost"


def detect_platform(url: str) -> Optional[str]:
    """
    Detect meeting platform from URL

    Args:
        url: Meeting URL

    Returns:
        Platform identifier or None
    """
    if re.match(r'https?://meet\.google\.com/', url):
        return MeetingPlatform.GOOGLE_MEET
    elif re.match(r'https?://.*zoom\.us/', url):
        return MeetingPlatform.ZOOM
    elif re.match(r'https?://telemost\.yandex\.ru/', url):
        return MeetingPlatform.TELEMOST
    return None


class BotRecorder:
    """Main recorder class"""

    def __init__(self, url: str, bot_name: str, task_id: str, duration: int = 3600):
        self.url = url
        self.bot_name = bot_name
        self.task_id = task_id
        self.duration = duration  # Recording duration in seconds
        self.platform = detect_platform(url)
        self.browser: Optional[Browser] = None
        self.page: Optional[Page] = None

    async def start(self):
        """Start the recording process"""
        logger.info(f"Starting recorder for task {self.task_id}")
        logger.info(f"URL: {self.url}")
        logger.info(f"Bot name: {self.bot_name}")
        logger.info(f"Platform: {self.platform}")

        if not self.platform:
            logger.error("Unsupported platform")
            return False

        async with Stealth().use_async(async_playwright()) as playwright:
            # Launch browser with specific flags
            # NOTE: Using headless=True with Playwright video recording instead of FFmpeg x11grab
            self.browser = await playwright.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--use-fake-ui-for-media-stream',
                    '--use-fake-device-for-media-stream',
                    '--disable-dev-shm-usage',
                    '--autoplay-policy=no-user-gesture-required',
                    # '--mute-audio',  # Mute browser audio to prevent feedback loop
                    # '--disable-features=AudioServiceOutOfProcess',  # Disable audio service
                ]
            )

            # Create context with Playwright's built-in video recording
            context = await self.browser.new_context(
                viewport={'width': 1280, 'height': 720},
                permissions=['microphone', 'camera'],
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                record_video_dir=f'/output/{self.task_id}',
                record_video_size={'width': 1280, 'height': 720},
            )

            self.page = await context.new_page()

            # try:
            #     stealth_config = Stealth()
            #     await stealth_config.apply_stealth_async(self.page)
            #     logger.info("✅ Applied stealth mode successfully")
            # except Exception as e:
            #     logger.warning(f"⚠️ Failed to apply stealth mode: {e}")

            # Join meeting based on platform
            if self.platform == MeetingPlatform.GOOGLE_MEET:
                success = await self.join_google_meet()
            elif self.platform == MeetingPlatform.ZOOM:
                success = await self.join_zoom()
            elif self.platform == MeetingPlatform.TELEMOST:
                success = await self.join_telemost()
            else:
                logger.error(f"Platform {self.platform} not implemented")
                return False

            if not success:
                logger.error("Failed to join meeting")
                return False

            logger.info("Successfully joined meeting")

            # Monitor meeting and record until it ends or timeout
            logger.info(f"Recording in progress (max duration: {self.duration} seconds / {self.duration/60:.1f} minutes)...")
            meeting_ended = await self.monitor_meeting(self.duration)

            if meeting_ended:
                logger.info("Meeting ended, stopping recording...")
            else:
                logger.info("Maximum duration reached, stopping recording...")

            logger.info("Recording completed, saving video...")

            # Close page to finalize video recording
            await self.page.close()

            # Close context to save the video file
            await context.close()

            logger.info("Video saved successfully")
            return True

    async def monitor_meeting(self, max_duration: int) -> bool:
        """
        Monitor the meeting and detect when it ends.

        Args:
            max_duration: Maximum duration to monitor in seconds

        Returns:
            True if meeting ended naturally, False if timeout reached
        """
        logger.info("Starting meeting monitor...")

        # Selectors that indicate meeting has ended (platform-specific)
        end_indicators = {
            MeetingPlatform.GOOGLE_MEET: [
                'text="You left the meeting"',
                'text="Your meeting code has expired"',
                'text="This call has ended"',
                '[data-call-ended="true"]',
            ],
            MeetingPlatform.TELEMOST: [
                'text="Встреча завершена"',
                'text="Звонок завершён"',
                'text="Вы покинули встречу"',
                'text="Яндекс Телемост — видеовстречи по ссылке"',
                '.content.dSyw0',
                '.mainTitle.Y5D3g',
                '[data-test-id="create-call-button"]',
                '.Button2.Button2_view_default.CreateCallButton_OEiow',
            ],
            MeetingPlatform.ZOOM: [
                'text="This meeting has been ended by host"',
                'text="The host has ended the meeting"',
                '.meeting-ended',
            ]
        }

        platform_selectors = end_indicators.get(self.platform, [])

        # Check every 5 seconds
        check_interval = 5
        elapsed = 0

        while elapsed < max_duration:
            # Check if any end indicator is visible
            for selector in platform_selectors:
                try:
                    element = await self.page.query_selector(selector)
                    if element:
                        is_visible = await element.is_visible()
                        if is_visible:
                            logger.info(f"Meeting end detected: found selector '{selector}'")
                            return True
                except Exception as e:
                    # Selector might not be valid, continue checking others
                    pass

            # Also check if we got disconnected (page closed/navigated)
            try:
                if self.page.is_closed():
                    logger.info("Page was closed, meeting likely ended")
                    return True
            except Exception:
                pass

            # Wait before next check
            await asyncio.sleep(check_interval)
            elapsed += check_interval

            # Log progress every minute
            if elapsed % 60 == 0:
                logger.info(f"Recording: {elapsed}s elapsed, {max_duration - elapsed}s remaining")

        # Timeout reached
        logger.info(f"Maximum duration of {max_duration}s reached")
        return False

    async def join_google_meet(self) -> bool:
        """
        Join Google Meet meeting

        Returns:
            True if successful, False otherwise
        """
        logger.info("Joining Google Meet...")

        try:
            # Navigate to meeting URL
            logger.info(f"Navigating to {self.url}")
            
            await self.page.goto(self.url, wait_until='networkidle', timeout=30000)

            screenshot_path = f"/output/{self.task_id}/screenshot_of_a_first_page.png"
            await self.page.screenshot(path=screenshot_path, full_page=True)
            logger.info(f"Saved initial screenshot to {screenshot_path}")

            # Wait a bit for page to load
            await asyncio.sleep(2)

            # Take a screenshot for debugging
            screenshot_path = f"/output/{self.task_id}/screenshot_initial.png"
            await self.page.screenshot(path=screenshot_path, full_page=True)
            logger.info(f"Saved initial screenshot to {screenshot_path}")

            # Log page title and URL for debugging
            page_title = await self.page.title()
            page_url = self.page.url
            logger.info(f"Page title: {page_title}")
            logger.info(f"Current URL: {page_url}")

            # Log page HTML for debugging (first 1000 chars)
            html_content = await self.page.content()
            logger.info(f"Page HTML preview: {html_content[:500]}...")

            # Google Meet shows a modal dialog first
            # Step 1: Look for name input field (visible immediately or after dismissing camera prompt)
            logger.info("Looking for name input field...")

            # Wait for the page to fully load the dialog
            await asyncio.sleep(3)

            # Try to find and fill name input
            name_filled = False
            name_selectors = [
                # By placeholder text (most reliable based on screenshot)
                'input[placeholder="Укажите свое имя"]',
                'input[placeholder*="имя" i]',
                'input[placeholder*="name" i]',
                # By aria-label
                'input[aria-label*="имя" i]',
                'input[aria-label*="name" i]',
                # By ID (from screenshot we saw id="c14")
                'input[type="text"][maxlength="60"]',
                # Generic fallback
                'input[type="text"]',
            ]

            for selector in name_selectors:
                try:
                    name_input = await self.page.wait_for_selector(selector, timeout=3000, state='visible')
                    if name_input:
                        # Check if input is actually visible and interactable
                        is_visible = await name_input.is_visible()
                        if is_visible:
                            await name_input.click()
                            await asyncio.sleep(0.3)
                            await name_input.fill(self.bot_name)
                            logger.info(f"✅ Entered bot name '{self.bot_name}' using selector: {selector}")
                            name_filled = True
                            await asyncio.sleep(1)
                            break
                except Exception as e:
                    logger.debug(f"Name input selector '{selector}' failed: {e}")
                    continue

            if not name_filled:
                logger.warning("Could not find or fill name input field")

            # Try to turn off microphone and camera
            logger.info("Attempting to turn off microphone and camera...")

            # Look for mic button
            mic_selectors = [
                # English
                '[aria-label*="microphone" i]',
                '[data-tooltip*="microphone" i]',
                'button[aria-label*="mic" i]',
                # Russian
                '[aria-label*="микрофон" i]',
                '[data-tooltip*="микрофон" i]',
            ]

            for selector in mic_selectors:
                try:
                    mic_button = await self.page.query_selector(selector)
                    if mic_button:
                        # Check if it's enabled (we want to disable it)
                        aria_label = await mic_button.get_attribute('aria-label')
                        if aria_label:
                            label_lower = aria_label.lower()
                            # Check if already disabled (off/выкл/откл)
                            if 'off' not in label_lower and 'выкл' not in label_lower and 'откл' not in label_lower:
                                await mic_button.click()
                                logger.info("Turned off microphone")
                                await asyncio.sleep(0.5)
                        break
                except Exception as e:
                    logger.debug(f"Mic button selector failed: {e}")

            # Look for camera button
            camera_selectors = [
                # English
                '[aria-label*="camera" i]',
                '[data-tooltip*="camera" i]',
                'button[aria-label*="video" i]',
                # Russian
                '[aria-label*="камера" i]',
                '[data-tooltip*="камера" i]',
                '[aria-label*="видео" i]',
            ]

            for selector in camera_selectors:
                try:
                    camera_button = await self.page.query_selector(selector)
                    if camera_button:
                        aria_label = await camera_button.get_attribute('aria-label')
                        if aria_label:
                            label_lower = aria_label.lower()
                            # Check if already disabled (off/выкл/откл)
                            if 'off' not in label_lower and 'выкл' not in label_lower and 'откл' not in label_lower:
                                await camera_button.click()
                                logger.info("Turned off camera")
                                await asyncio.sleep(0.5)
                        break
                except Exception as e:
                    logger.debug(f"Camera button selector failed: {e}")

            # Take screenshot before looking for join button
            screenshot_before_join = f"/output/{self.task_id}/screenshot_before_join.png"
            await self.page.screenshot(path=screenshot_before_join, full_page=True)
            logger.info(f"Saved screenshot before join to {screenshot_before_join}")

            # Find and click "Join" or "Ask to join" button
            logger.info("Looking for join button...")

            # Wait a bit for any animations
            await asyncio.sleep(1)

            join_clicked = False
            join_selectors = [
                # Text-based selectors (most reliable)
                'button:has-text("Присоединиться")',
                'button:has-text("Join now")',
                'button:has-text("Ask to join")',
                'button:has-text("Join")',
                'button:has-text("Запросить доступ")',
                # Try finding by visible text in any clickable element
                '*:has-text("Присоединиться"):visible',
                # Aria-label based
                '[aria-label*="присоединиться" i]',
                '[aria-label*="join" i]',
                # Data attributes
                '[data-tooltip*="присоединиться" i]',
                '[data-tooltip*="join" i]',
            ]

            for selector in join_selectors:
                try:
                    # Wait for button to be visible and ready
                    join_button = await self.page.wait_for_selector(
                        selector,
                        timeout=3000,
                        state='visible'
                    )

                    if join_button:
                        # Verify it's actually visible and clickable
                        is_visible = await join_button.is_visible()
                        is_enabled = await join_button.is_enabled()

                        if is_visible and is_enabled:
                            logger.info(f"✅ Found join button with selector: {selector}")
                            await join_button.click()
                            logger.info("✅ Clicked join button successfully")
                            join_clicked = True
                            await asyncio.sleep(2)  # Wait for join action
                            break
                except Exception as e:
                    logger.debug(f"Join button selector '{selector}' failed: {e}")
                    continue

            if not join_clicked:
                logger.warning("⚠️ Could not find or click join button")
                # Try one more approach: click any button that looks like a primary action
                try:
                    # Primary buttons usually have specific classes
                    primary_button = await self.page.query_selector('button[jsname]')
                    if primary_button:
                        text = await primary_button.inner_text()
                        logger.info(f"Trying to click primary button with text: {text}")
                        await primary_button.click()
                        join_clicked = True
                except Exception as e:
                    logger.error(f"Failed to click any button: {e}")

            # Wait to confirm we're in the meeting
            await asyncio.sleep(5)

            logger.info("Successfully joined Google Meet")
            return True

        except Exception as e:
            logger.error(f"Error joining Google Meet: {e}")
            return False

    async def join_zoom(self) -> bool:
        """Join Zoom meeting (placeholder)"""
        logger.warning("Zoom support not yet implemented")
        return False

    async def join_telemost(self) -> bool:
        """Join Yandex Telemost meeting (placeholder)"""
        logger.warning("Telemost support not yet implemented")
        logger.info("Joining Yandex Telemost Meet...")

        try:
            # Navigate to meeting URL
            logger.info(f"Navigating to {self.url}")
            
            await self.page.goto(self.url, wait_until='networkidle', timeout=30000)

            # Wait a bit for page to load
            await asyncio.sleep(2)

            # Take a screenshot for debugging
            screenshot_path = f"/output/{self.task_id}/screenshot_initial.png"
            await self.page.screenshot(path=screenshot_path, full_page=True)
            logger.info(f"Saved initial screenshot to {screenshot_path}")

            # Log page title and URL for debugging
            page_title = await self.page.title()
            page_url = self.page.url
            logger.info(f"Page title: {page_title}")
            logger.info(f"Current URL: {page_url}")

            # Log page HTML for debugging (first 1000 chars)
            # html_content = await self.page.content()
            # logger.info(f"Page HTML preview: {html_content[:500]}...")

            logger.info("Looking for button continue in browser...")

            await asyncio.sleep(3)

            # Try to find button continue in browser
            button = False
            button_selectors = [
                'button.continueInBrowserButton_-wewF',
                'button.Orb-Button.Orb-Button_view_brand.Orb-Button_size_lg',
                'button[data-testid="orb-button"]',
                'button[type="button"].Orb-Button_view_brand',
                '.waitContinueContainer_Tb-2H button.Orb-Button',
                '.waitContinueContainer_Tb-2H button',
            ]

            for selector in button_selectors:
                try:
                    browser_button = await self.page.wait_for_selector(
                        selector,
                        timeout=3000,
                        state='visible'
                    )
                    if browser_button:
                        # Verify it's actually visible and clickable
                        is_visible = await browser_button.is_visible()
                        is_enabled = await browser_button.is_enabled()

                        if is_visible and is_enabled:
                            logger.info(f"✅ Found join button with selector: {selector}")
                            await browser_button.click()
                            logger.info("✅ Clicked browser button successfully")
                            button = True
                            await asyncio.sleep(2)
                            break
                except Exception as e:
                    logger.debug(f"The button was not found")
                    continue

            if not button:
                logger.warning("Could not find button continue in browser")

            # Step 1: Look for name input field (visible immediately or after dismissing camera prompt)
            logger.info("Looking for name input field...")

            # Wait for the page to fully load the dialog
            await asyncio.sleep(3)

            # Try to find and fill name input
            name_filled = False
            name_selectors = [
                '[data-testid="orb-textinput"] input',
                '.Orb-Textinput-textInputWrapper input',
                '.displayNameInput_SW-iJ input',
                '.displayNameBlock_Ud+LC input[type="text"]',
                'div:has(div:contains("Ваше имя на встрече")) input',
                '.displayNameBlock_Ud+LC input',
                'input[maxlength="60"]',
                'input[placeholder*="имя" i]',
                'input[placeholder*="name" i]',
                'input[aria-label*="имя" i]',
                'input[aria-label*="name" i]',
                'input[type="text"]',
                'input:text',

            ]

            for selector in name_selectors:
                try:
                    name_input = await self.page.wait_for_selector(selector, timeout=3000, state='visible')
                    if name_input:
                        # Check if input is actually visible and interactable
                        is_visible = await name_input.is_visible()
                        if is_visible:
                            await name_input.click()
                            await asyncio.sleep(0.3)
                            await name_input.fill('')
                            await name_input.fill(self.bot_name)
                            logger.info(f"✅ Entered bot name '{self.bot_name}' using selector: {selector}")
                            name_filled = True
                            await asyncio.sleep(1)
                            break
                except Exception as e:
                    logger.debug(f"Name input selector '{selector}' failed: {e}")
                    continue

            if not name_filled:
                logger.warning("Could not find or fill name input field")

            # Try to turn off microphone and camera
            logger.info("Attempting to turn off microphone and camera...")

            # Look for mic button
            mic_selectors = [
                    'button[data-test-id="button"][title="Включить микрофон"]',
                    'button[title="Включить микрофон"]',
                    '.MicrophoneButton_XysKF button[data-test-id="button"]',
                    '.MicrophoneButton_XysKF button.Button2',
                    '.left_1CgPD button[data-test-id="button"]',
                    'button.Button2.Button2_size_xxl.Button2_view_default',
                    'button[aria-label*="микрофон" i]',
                    'button[aria-label*="microphone" i]',
                    'button[title*="микрофон" i]',
                    'button[title*="microphone" i]',
            ]

            mic_handled = False
            for selector in mic_selectors:
                try:
                    mic_button = await self.page.query_selector(selector)
                    if mic_button:
                        is_visible = await mic_button.is_visible()
                        if not is_visible:
                            logger.debug(f"Mic button found with {selector} but not visible")
                            continue

                        # Check the current state
                        title = await mic_button.get_attribute('title')
                        if title:
                            title_lower = title.lower()
                            logger.info(f"Found microphone button with title: '{title}'")
                            # If button says "Выключить микрофон" - mic is ON, need to turn OFF
                            if 'выключить' in title_lower:
                                await mic_button.click()
                                logger.info("✅ Clicked to turn OFF microphone (was ON)")
                                await asyncio.sleep(0.5)
                                mic_handled = True
                                break
                            # If button says "Включить микрофон" - mic is already OFF
                            elif 'включить' in title_lower:
                                logger.info("✅ Microphone already OFF")
                                mic_handled = True
                                break
                        else:
                            logger.warning(f"Mic button found but has no title attribute")
                        break
                except Exception as e:
                    logger.debug(f"Mic button selector '{selector}' failed: {e}")

            if not mic_handled:
                logger.warning("⚠️ Could not verify microphone state")

            # Look for camera button
            camera_selectors = [
                'button[data-test-id="button"][title="Включить камеру"]',
                'button[title="Включить камеру"]',
                '.CameraButton_ktcfg button[data-test-id="button"]',
                '.CameraButton_ktcfg button.Button2',
                'button.collapsible_NQDjx.small_zfbBT',
                'button.Button2.Button2_size_xxl.Button2_view_defau1t',
                'button.Button2.Button2_size_xxl[title="Включить камеру"]',
            ]

            for selector in camera_selectors:
                try:
                    camera_button = await self.page.query_selector(selector)
                    if camera_button:
                        title = await camera_button.get_attribute('title')
                        if title:
                            label_lower = title.lower()
                            # Check if already disabled (off/выкл/откл)
                            if 'выключить' in label_lower:
                                await camera_button.click()
                                logger.info("Turned off camera")
                                await asyncio.sleep(0.5)
                        break
                except Exception as e:
                    logger.debug(f"Camera button selector failed: {e}")

            # Take screenshot before looking for join button
            screenshot_before_join = f"/output/{self.task_id}/screenshot_before_join.png"
            await self.page.screenshot(path=screenshot_before_join, full_page=True)
            logger.info(f"Saved screenshot before join to {screenshot_before_join}")

            # Find and click "Join" or "Ask to join" button
            logger.info("Looking for join button...")

            # Wait a bit for any animations
            await asyncio.sleep(1)

            join_clicked = False
            join_selectors = [
                '[data-test-id="enter-conference-button"]',
                'button[data-test-id="enter-conference-button"]',
                '.joinMeetingButton_M38VH',
                'button.joinMeetingButton_M38VH',
                '.Button2_view_action.Button2_size_xl',
                'button.Button2.Button2_view_action',
                'button:has(span:contains("Подключиться"))',
                'button:has-text("Подключиться")',
                '[aria-label*="подключиться" i]',
                '[aria-label*="join" i]',
                'button:contains("Подключиться")',
                'button.Button2[type="button"]',
            ]

            for selector in join_selectors:
                try:
                    # Wait for button to be visible and ready
                    join_button = await self.page.wait_for_selector(
                        selector,
                        timeout=3000,
                        state='visible'
                    )

                    if join_button:
                        # Verify it's actually visible and clickable
                        is_visible = await join_button.is_visible()
                        is_enabled = await join_button.is_enabled()

                        if is_visible and is_enabled:
                            logger.info(f"✅ Found join button with selector: {selector}")
                            await join_button.click()
                            logger.info("✅ Clicked join button successfully")
                            join_clicked = True
                            await asyncio.sleep(2)  # Wait for join action
                            break
                except Exception as e:
                    logger.debug(f"Join button selector '{selector}' failed: {e}")
                    continue

            if not join_clicked:
                logger.warning("⚠️ Could not find or click join button")
                # Try one more approach: click any button that looks like a primary action
                try:
                    # Primary buttons usually have specific classes
                    primary_button = await self.page.query_selector('button[jsname]')
                    if primary_button:
                        text = await primary_button.inner_text()
                        logger.info(f"Trying to click primary button with text: {text}")
                        await primary_button.click()
                        join_clicked = True
                except Exception as e:
                    logger.error(f"Failed to click any button: {e}")

            # Wait to confirm we're in the meeting
            await asyncio.sleep(5)

            logger.info("Successfully joined Yandex Telemost")
            return True

        except Exception as e:
            logger.error(f"Error joining Yandex Telemost: {e}")
            return False


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Bot Recorder - Automated meeting recorder')
    parser.add_argument('--url', required=True, help='Meeting URL')
    parser.add_argument('--bot-name', required=True, help='Name of the bot')
    parser.add_argument('--task-id', required=True, help='Task identifier')
    parser.add_argument('--duration', type=int, default=3600, help='Recording duration in seconds (default: 3600 = 1 hour)')

    args = parser.parse_args()

    recorder = BotRecorder(
        url=args.url,
        bot_name=args.bot_name,
        task_id=args.task_id,
        duration=args.duration
    )

    success = await recorder.start()
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    asyncio.run(main())
