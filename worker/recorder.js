#!/usr/bin/env node
'use strict';

const puppeteer = require('puppeteer');
const CODE_VERSION = '2026-02-16-v4-puppeteer';

// ---- Logging ----
function log(level, msg) {
    const ts = new Date().toISOString().replace('T', ' ').replace('Z', '');
    process.stdout.write(`${ts} - ${level} - ${msg}\n`);
}
const info = (msg) => log('INFO', msg);
const warn = (msg) => log('WARNING', msg);
const error = (msg) => log('ERROR', msg);

// ---- Argument parsing ----
function parseArgs() {
    const args = process.argv.slice(2);
    const opts = {};
    for (let i = 0; i < args.length; i++) {
        if (args[i].startsWith('--') && i + 1 < args.length) {
            const key = args[i].slice(2).replace(/-/g, '_');
            opts[key] = args[i + 1];
            i++;
        }
    }
    return opts;
}

// ---- Platform detection ----
function detectPlatform(url) {
    if (/https?:\/\/meet\.google\.com\//.test(url)) return 'google_meet';
    if (/https?:\/\/.*zoom\.us\//.test(url)) return 'zoom';
    if (/https?:\/\/telemost\.(yandex\.ru|360\.yandex\.ru)\//.test(url)) return 'telemost';
    return null;
}

const sleep = (ms) => new Promise(r => setTimeout(r, ms));

// ---- Helper: click first matching selector ----
async function clickSelector(page, selectors, timeout = 3000) {
    for (const sel of selectors) {
        try {
            await page.waitForSelector(sel, { timeout, visible: true });
            await page.click(sel);
            return sel;
        } catch {
            continue;
        }
    }
    return null;
}

// ---- Helper: click button by text content ----
async function clickButtonByText(page, texts, timeout = 10000) {
    const start = Date.now();
    while (Date.now() - start < timeout) {
        for (const text of texts) {
            const clicked = await page.evaluate((t) => {
                const buttons = document.querySelectorAll('button');
                for (const btn of buttons) {
                    if (btn.textContent.includes(t) && !btn.disabled && btn.offsetParent !== null) {
                        btn.click();
                        return true;
                    }
                }
                return false;
            }, text);
            if (clicked) return text;
        }
        await new Promise(r => setTimeout(r, 500));
    }
    return null;
}

// ---- Main class ----
class BotRecorder {
    constructor(url, botName, taskId, duration) {
        this.url = url;
        this.botName = botName;
        this.taskId = taskId;
        this.duration = duration;
        this.platform = detectPlatform(url);
        this.browser = null;
        this.page = null;
        this.botStatus = 'unknown';
    }

    async setupBrowser() {
        this.browser = await puppeteer.launch({
            headless: false,
            args: [
                '--no-sandbox',
                '--disable-setuid-sandbox',
                '--disable-dev-shm-usage',
                '--disable-gpu',
                '--disable-software-rasterizer',
                '--window-size=1280,720',
                '--window-position=0,0',
                '--start-maximized',
                '--enable-audio-service-sandbox=false',
                '--autoplay-policy=no-user-gesture-required',
                '--use-fake-ui-for-media-stream',
                '--use-fake-device-for-media-stream',
                '--disable-blink-features=AutomationControlled',
                '--disable-features=ProtocolHandlerSecurityDialog',
            ],
            defaultViewport: { width: 1280, height: 720 },
            ignoreDefaultArgs: ['--enable-automation'],
        });

        const pages = await this.browser.pages();
        this.page = pages[0] || await this.browser.newPage();

        // Stealth: hide automation
        await this.page.evaluateOnNewDocument(() => {
            Object.defineProperty(navigator, 'webdriver', { get: () => undefined });
        });

        info(`Browser launched (code version: ${CODE_VERSION})`);
    }

    // ---- Telemost ----
    async joinTelemost() {
        const startTime = Date.now();
        info(`=== Starting Telemost join process for task ${this.taskId} ===`);

        try {
            // Load page
            info(`Loading Telemost page: ${this.url}`);
            await this.page.goto(this.url, { waitUntil: 'networkidle2', timeout: 30000 });
            const loadTime = Date.now();
            info(`Page loaded in ${((loadTime - startTime) / 1000).toFixed(2)}s`);
            info(`Current URL: ${this.page.url()}`);


            // Continue in browser button
            info('Checking for continue button...');
            try {
                const continueBtn = await clickSelector(this.page, [
                    'button[class*="continueInBrowser"]',
                ], 2000);
                if (continueBtn) {
                    info('Continue button pressed');
                    await sleep(1000);

                } else {
                    info('No continue button found (may not be needed)');
                }
            } catch {
                info('No continue button found (may not be needed)');
            }

            // Enter bot name
            info('Entering bot name...');
            try {
                await this.page.waitForSelector('input[type="text"]', { timeout: 2000 });
                await this.page.click('input[type="text"]', { clickCount: 3 });
                await this.page.keyboard.press('Delete');
                await this.page.type('input[type="text"]', this.botName);
                info(`Successfully inserted name: ${this.botName}`);

            } catch {
                info('Name input not found (may already be filled)');
            }

            // Mute microphone
            info('Checking microphone...');
            const micSel = await clickSelector(this.page, [
                'button[data-testid="turn-off-mic-button"]',
            ], 2000);
            info(micSel ? `Microphone muted using: ${micSel}` : 'Microphone button not found (may already be muted)');

            // Mute camera
            info('Checking camera...');
            const camSel = await clickSelector(this.page, [
                'button[data-testid="turn-off-cam-button"]',
                'button[title="Выключить камеру"]',
                'button[aria-label="Выключить камеру"]',
            ], 2000);
            info(camSel ? `Camera muted using: ${camSel}` : 'Camera button not found (may already be muted)');

            info('Pressing join button...');

            let joinResult = await clickSelector(this.page, [
                'button[data-testid="enter-conference-button"]',
            ], 2000);

            if (!joinResult) {
                info('data-testid selector not found, trying by text...');
                joinResult = await clickButtonByText(this.page, [
                    'Подключиться',
                    'Войти',
                    'Join',
                ], 3000);
            }

            if (!joinResult) {
                error('Join button not found with any selector');
                return false;
            }

            info(`Join button pressed using: ${joinResult}`);
            await sleep(5000);

            // Check URL after join
            const currentUrl = this.page.url();
            info(`URL after join: ${currentUrl}`);

            if (currentUrl.includes('telemost') && !currentUrl.includes('/j/')) {
                error('Redirected to main page - meeting may not have started');
                return false;
            }

            info(`Telemost join completed in ${((Date.now() - startTime) / 1000).toFixed(2)}s`);
            return true;

        } catch (e) {
            error(`Failed to join Telemost: ${e.message}`);
            return false;
        }
    }

    // ---- Zoom ----
    async joinZoom() {
        const startTime = Date.now();
        info(`=== Starting Zoom join process for task ${this.taskId} ===`);

        try {
            let zoomUrl = this.url.replace(/\/j\//, '/wc/join/'); // Transform url
            info(`Loading Zoom web client: ${zoomUrl}`);
            await this.page.goto(zoomUrl, { waitUntil: 'networkidle2', timeout: 30000 });
            info(`Page loaded in ${((Date.now() - startTime) / 1000).toFixed(2)}s`);
            info(`Current URL: ${this.page.url()}`);

            // "Continue in browser" / "Join from Your Browser" link
            info('Looking for "Join from Browser" link...');
            try {
                const browserLink = await clickSelector(this.page, [
                    'a[id="join_from_browser"]',
                ], 2000);
                if (browserLink) {
                    info('Clicked "Join from Browser" link');
                    await sleep(2000);
                } else {
                    const continueBtn = await clickSelector(this.page, [
                        'button[class*="zoom-button--secondary"]',
                    ], 3000);
                    if (continueBtn) {
                        info('Clicked continue button');
                        await sleep(2000);
                    } else {
                        info('No continue/browser link found (may not be needed)');
                    }
                }
            } catch {
                info('No continue button found (may not be needed)');
            }

            info(`URL after continue: ${this.page.url()}`);

            // Switch to webclient iframe
            info('Looking for webclient iframe...');
            let inIframe = false;
            try {
                await this.page.waitForSelector('iframe#webclient', { timeout: 3000 });
                const iframeElement = await this.page.$('iframe#webclient');
                const frame = await iframeElement.contentFrame();
                if (frame) {
                    this.zoomFrame = frame;
                    inIframe = true;
                    info('Switched to webclient iframe');
                }
            } catch {
                info('No webclient iframe found, continuing on main page');
                this.zoomFrame = this.page;
            }

            const ctx = this.zoomFrame || this.page;

            // Mute microphone and camera
            info('Muting microphone...');
            try {
                const micBtn = await ctx.$('#preview-audio-control-button');
                if (micBtn) {
                    const micLabel = await ctx.evaluate(el => el.getAttribute('aria-label'), micBtn);
                    info(`Mic button label: "${micLabel}"`);
                    if (micLabel && micLabel.includes('Mute')) {
                        await micBtn.click();
                        info('Microphone muted');
                    } else {
                        info('Microphone already muted');
                    }
                } else {
                    info('Mic button not found');
                }
            } catch {
                info('Mic mute failed or not needed');
            }

            info('Muting camera...');
            try {
                const camBtn = await ctx.$('#preview-video-control-button');
                if (camBtn) {
                    const camLabel = await ctx.evaluate(el => el.getAttribute('aria-label'), camBtn);
                    info(`Camera button label: "${camLabel}"`);
                    if (camLabel && camLabel.includes('Stop Video')) {
                        await camBtn.click();
                        info('Camera muted');
                    } else {
                        info('Camera already muted');
                    }
                } else {
                    info('Camera button not found');
                }
            } catch {
                info('Camera mute failed or not needed');
            }

            await sleep(500);

            // Enter bot name
            info('Entering bot name...');
            try {
                const nameSelectors = [
                    '#input-for-name',
                    '#inputname',
                    'input[placeholder*="name" i]',
                    'input[data-testid="input-for-name"]',
                ];
                let nameInput = null;
                for (const sel of nameSelectors) {
                    try {
                        await ctx.waitForSelector(sel, { timeout: 1500, visible: true });
                        nameInput = sel;
                        break;
                    } catch { continue; }
                }
                if (nameInput) {
                    await ctx.click(nameInput, { clickCount: 3 });
                    await ctx.keyboard.press('Delete');
                    await ctx.type(nameInput, this.botName);
                    info(`Successfully inserted name: ${this.botName}`);
                } else {
                    info('Name input not found');
                }
            } catch {
                warn('Could not find name input');
            }

            // Click Join button
            info('Pressing join button...');
            let joinResult = await clickSelector(ctx, [
                '#joinBtn',
                '#join-btn',
                'button[data-testid="join-button"]',
            ], 2000);

            if (!joinResult) {
                joinResult = await clickButtonByText(ctx, [
                    'Join',
                    'Присоединиться',
                ], 2000);
            }

            if (!joinResult) {
                error('Join button not found');
                return false;
            }

            info(`Join button pressed using: ${joinResult}`);
            await sleep(3000);

            // Switch back to main frame if we were in iframe
            if (inIframe) {
                info('Switching back to main frame');
            }

            info(`Zoom join completed in ${((Date.now() - startTime) / 1000).toFixed(2)}s`);
            return true;

        } catch (e) {
            error(`Failed to join Zoom: ${e.message}`);
            return false;
        }
    }

    // ---- Status checks ----
    async checkZoomStatus() {
        try {
            const ctx = this.zoomFrame || this.page;

            // Check for "meeting ended" indicators
            const ended = await ctx.evaluate(() => {
                const body = document.body ? document.body.innerText : '';
                const endPhrases = [
                    'This meeting has been ended',
                    'The host has ended this meeting',
                    'Meeting has ended',
                    'You have been removed',
                    'This meeting has been ended by host',
                    'Конференция завершена',
                    'Хост завершил конференцию',
                    'Вы были удалены',
                ];
                for (const phrase of endPhrases) {
                    if (body.includes(phrase)) return phrase;
                }
                return null;
            });

            if (ended) {
                info(`Zoom meeting ended: ${ended}`);
                return ['disconnected', ended];
            }

            const url = await this.page.evaluate(() => window.location.href);
            if (!url.includes('zoom.us')) {
                info(`Redirected away from Zoom: ${url}`);
                return ['disconnected', 'Redirected away from Zoom'];
            }

            return ['connected', 'In meeting'];
        } catch (e) {
            info(`Browser not responding: ${e.message}`);
            return ['disconnected', `Browser error: ${e.message}`];
        }
    }

    async checkTelemostStatus() {
        try {
            // Use evaluate to verify browser is alive and get actual URL
            const url = await this.page.evaluate(() => window.location.href);
            info(`[DEBUG] Telemost check: URL = ${url}`);

            const cleanUrl = url.replace(/\/$/, '');
            const baseUrls = [
                'https://telemost.yandex.ru',
                'https://telemost.360.yandex.ru',
            ];

            if (baseUrls.includes(cleanUrl)) {
                info(`Redirected to main page - meeting ended: ${url}`);
                return ['disconnected', 'Redirected to main page'];
            }

            return ['connected', 'In meeting'];
        } catch (e) {
            info(`Browser not responding: ${e.message}`);
            return ['disconnected', `Browser error: ${e.message}`];
        }
    }

    // ---- Main loop ----
    async start() {
        if (!this.platform) {
            error(`Unknown platform for URL: ${this.url}`);
            return false;
        }

        try {
            await this.setupBrowser();

            let success = false;
            if (this.platform === 'telemost') {
                success = await this.joinTelemost();
            } else if (this.platform === 'zoom') {
                success = await this.joinZoom();
            } else {
                error(`Platform ${this.platform} not yet supported`);
                return false;
            }

            if (!success) {
                return false;
            }

            info('=== BOT JOINED MEETING ===');
            this.botStatus = 'connected';

            // Wait for meeting page to fully load
            await sleep(10000);

            // Grace period before status checks
            info('Grace period: waiting 15 seconds for meeting to fully load...');
            await sleep(15000);
            info('Grace period ended, starting status checks');

            const endTime = Date.now() + this.duration * 1000;
            const startTime = Date.now();
            let loopCount = 0;
            let consecutiveDisconnected = 0;
            const maxConsecutive = 3;

            info(`Starting main loop, will run for max ${this.duration} seconds`);

            while (Date.now() < endTime) {
                loopCount++;

                // Check meeting status
                const [meetingStatus, details] = this.platform === 'zoom'
                    ? await this.checkZoomStatus()
                    : await this.checkTelemostStatus();
                this.botStatus = meetingStatus;

                if (meetingStatus === 'disconnected') {
                    consecutiveDisconnected++;
                    warn(`Disconnected detected (${consecutiveDisconnected}/${maxConsecutive}): ${details}`);
                    if (consecutiveDisconnected >= maxConsecutive) {
                        const elapsed = Math.round((Date.now() - startTime) / 1000);
                        info('=== MEETING ENDED ===');
                        info(`Status: ${this.botStatus}, Duration: ${elapsed}s`);
                        break;
                    }
                } else {
                    consecutiveDisconnected = 0;
                }

                // Log every minute
                if (loopCount % 20 === 0) {
                    const elapsed = Math.round((Date.now() - startTime) / 1000);
                    info(`Still recording... Status: ${this.botStatus}, Duration: ${elapsed}s`);
                }

                await sleep(3000);
            }

            info('=== RECORDING FINISHED ===');
            return true;

        } finally {
            if (this.browser) {
                try {
                    await this.browser.close();
                    info('Browser closed successfully');
                } catch (e) {
                    info(`Browser already closed or error: ${e.message}`);
                }
            }
        }
    }
}

// ---- Entry point ----
async function main() {
    const opts = parseArgs();

    if (!opts.url || !opts.bot_name || !opts.task_id) {
        error('Required arguments: --url, --bot-name, --task-id');
        process.exit(1);
    }

    const duration = parseInt(opts.duration || '3600', 10);
    info(`Starting bot recorder: url=${opts.url}, bot_name=${opts.bot_name}, task_id=${opts.task_id}, duration=${duration}`);

    const recorder = new BotRecorder(opts.url, opts.bot_name, opts.task_id, duration);
    const success = await recorder.start();
    process.exit(success ? 0 : 1);
}

main().catch(e => {
    error(`Fatal error: ${e.message}`);
    process.exit(1);
});
