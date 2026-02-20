"""
meet_joiner.py
--------------
Uses Playwright launch() + new_context() (stable on Windows) to open Chromium.

Session handling
----------------
* First run  : A browser opens → you sign in to Google → session is saved to
               meet_session.json automatically.
* Later runs : meet_session.json is loaded so you are already signed in with no
               extra steps.
"""

import asyncio
import json
from pathlib import Path
from playwright.async_api import async_playwright, Page, BrowserContext, Browser

SESSION_FILE = Path("meet_session.json")


class MeetJoiner:
    """
    Launches Playwright Chromium, handles Google sign-in (once), saves the
    session, and joins the supplied Meet URL.
    """

    def __init__(self, meet_url: str, headless: bool = False, reset_session: bool = False):
        self.meet_url = meet_url
        self.headless = headless
        self.reset_session = reset_session
        self._playwright = None
        self._browser: Browser = None
        self.context: BrowserContext = None
        self.page: Page = None

    async def start(self):
        self._playwright = await async_playwright().start()

        launch_args = [
            "--no-sandbox",
            "--disable-setuid-sandbox",
            "--disable-dev-shm-usage",
            "--disable-blink-features=AutomationControlled",
            "--use-fake-ui-for-media-stream",
            "--disable-infobars",
            "--disable-notifications",
            "--start-maximized",
        ]

        print("[MeetJoiner] Launching Chromium …")
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless,
            args=launch_args,
        )

        # ── Load saved session if available ──────────────────────────────────
        context_kwargs = dict(
            viewport={"width": 1280, "height": 900},
            permissions=["microphone", "camera"],
            ignore_https_errors=True,
        )

        if self.reset_session and SESSION_FILE.exists():
            print(f"[MeetJoiner] Resetting session per request. Deleting {SESSION_FILE} …")
            try:
                SESSION_FILE.unlink()
                print("[MeetJoiner] Session deleted.")
            except Exception as e:
                print(f"[MeetJoiner] Warning: Could not delete session file: {e}")

        if SESSION_FILE.exists():
            print(f"[MeetJoiner] Loading saved session from {SESSION_FILE} …")
            context_kwargs["storage_state"] = str(SESSION_FILE)
        else:
            print("[MeetJoiner] No saved session found — you will be asked to sign in.")

        self.context = await self._browser.new_context(**context_kwargs)
        self.page = await self.context.new_page()

        await self._navigate_and_join()

    async def _navigate_and_join(self):
        print(f"[MeetJoiner] Navigating to {self.meet_url}")
        await self.page.goto(self.meet_url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(4)

        # ── Sign-in check ─────────────────────────────────────────────────────
        if await self._needs_sign_in():
            print()
            print("[MeetJoiner] ═══════════════════════════════════════════════")
            print("[MeetJoiner]  ACTION NEEDED: Sign in to Google in the browser")
            print("[MeetJoiner]  that just opened, then come back here and      ")
            print("[MeetJoiner]  press ENTER to continue.                       ")
            print("[MeetJoiner] ═══════════════════════════════════════════════")
            input("[MeetJoiner]  Press ENTER after signing in … ")

            # Save session so we don't need to sign in again
            await self.context.storage_state(path=str(SESSION_FILE))
            print(f"[MeetJoiner] Session saved to {SESSION_FILE}. Won't need to sign in again.")

            # Re-navigate to the Meet URL after signing in
            await self.page.goto(self.meet_url, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(4)

        # ── Mute and join ─────────────────────────────────────────────────────
        await self._mute_before_join()
        await asyncio.sleep(1)

        # Wait up to 15s for any join button to appear before clicking
        await self._wait_for_join_button(timeout_sec=15)

        joined = await self._click_join_button()
        if joined:
            print("[MeetJoiner] Successfully joined the meeting.")
        else:
            print("[MeetJoiner] WARNING: Could not click join button. "
                  "If a browser window opened, click 'Join now' manually.")
            # Give user 20 seconds to join manually if needed
            print("[MeetJoiner] Waiting 20 s for manual join …")
            await asyncio.sleep(20)

        await asyncio.sleep(3)

    async def _needs_sign_in(self) -> bool:
        try:
            url = self.page.url
            if "accounts.google.com" in url or "ServiceLogin" in url:
                return True
        except Exception:
            pass
        return False

    async def _mute_before_join(self):
        for sel in [
            '[aria-label="Turn off microphone"]',
            '[aria-label="Turn off camera"]',
            '[data-is-muted="false"][aria-label*="microphone"]',
            '[data-is-muted="false"][aria-label*="camera"]',
        ]:
            try:
                btn = self.page.locator(sel)
                if await btn.count() > 0:
                    await btn.first.click(timeout=2000)
                    await asyncio.sleep(0.4)
            except Exception:
                pass

    async def _wait_for_join_button(self, timeout_sec: int = 15):
        """Poll until any join button appears, up to timeout_sec seconds."""
        selectors = [
            '[aria-label="Join now"]',
            '[aria-label="Ask to join"]',
            'button:has-text("Join now")',
            'button:has-text("Ask to join")',
            '[jsname="Qx7uuf"]',
        ]
        for _ in range(timeout_sec * 2):   # check every 500 ms
            for sel in selectors:
                try:
                    if await self.page.locator(sel).count() > 0:
                        print(f"[MeetJoiner] Join button found ({sel}).")
                        return
                except Exception:
                    pass
            await asyncio.sleep(0.5)
        print("[MeetJoiner] Join button not visible after waiting — will attempt JS click.")

    async def _click_join_button(self) -> bool:
        selectors = [
            '[aria-label="Join now"]',
            '[aria-label="Ask to join"]',
            'button:has-text("Join now")',
            'button:has-text("Ask to join")',
            '[jsname="Qx7uuf"]',
            'button:has-text("Join")',
        ]
        for sel in selectors:
            try:
                btn = self.page.locator(sel).first
                if await self.page.locator(sel).count() > 0:
                    await btn.scroll_into_view_if_needed(timeout=2000)
                    await btn.click(timeout=5000, force=True)
                    await asyncio.sleep(1)
                    print(f"[MeetJoiner] Clicked join via: {sel}")
                    return True
            except Exception:
                continue
        # Last resort: raw JS click on any visible button with join text
        try:
            clicked = await self.page.evaluate("""
                () => {
                    const texts = ['Join now', 'Ask to join', 'Join'];
                    for (const txt of texts) {
                        const btn = [...document.querySelectorAll('button')]
                            .find(b => b.innerText.trim() === txt && b.offsetParent !== null);
                        if (btn) { btn.click(); return txt; }
                    }
                    return null;
                }
            """)
            if clicked:
                print(f"[MeetJoiner] JS-clicked join button: '{clicked}'")
                await asyncio.sleep(1)
                return True
        except Exception:
            pass
        return False

    async def stop(self):
        # Save updated session cookies on every exit
        try:
            await self.context.storage_state(path=str(SESSION_FILE))
            print(f"[MeetJoiner] Session saved to {SESSION_FILE}.")
        except Exception:
            pass

        try:
            for sel in ['[aria-label="Leave call"]', 'button:has-text("Leave call")']:
                try:
                    btn = self.page.locator(sel)
                    if await btn.count() > 0:
                        await btn.first.click(timeout=3000)
                        await asyncio.sleep(1)
                        break
                except Exception:
                    continue
        except Exception:
            pass

        if self.context:
            await self.context.close()
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()
        print("[MeetJoiner] Browser closed.")
