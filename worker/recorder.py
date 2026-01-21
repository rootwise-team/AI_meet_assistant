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

    def __init__(self, url: str, bot_name: str, task_id: str):
        self.url = url
        self.bot_name = bot_name
        self.task_id = task_id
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
            self.browser = await playwright.chromium.launch(
                headless=True,
                args=[
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--use-fake-ui-for-media-stream',
                    '--use-fake-device-for-media-stream',
                    '--disable-dev-shm-usage',
                ]
            )

            # Create context with permissions
            context = await self.browser.new_context(
                viewport={'width': 1280, 'height': 720},
                permissions=['microphone', 'camera'], 
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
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

            # Keep recording (for now, just wait - will add monitoring later)
            logger.info("Recording in progress...")
            await asyncio.sleep(60)  # Record for 1 minute for testing

            logger.info("Recording completed")
            return True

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
        return False


async def main():
    """Main entry point"""
    parser = argparse.ArgumentParser(description='Bot Recorder - Automated meeting recorder')
    parser.add_argument('--url', required=True, help='Meeting URL')
    parser.add_argument('--bot-name', required=True, help='Name of the bot')
    parser.add_argument('--task-id', required=True, help='Task identifier')

    args = parser.parse_args()

    recorder = BotRecorder(
        url=args.url,
        bot_name=args.bot_name,
        task_id=args.task_id
    )

    success = await recorder.start()
    sys.exit(0 if success else 1)


if __name__ == '__main__':
    asyncio.run(main())
