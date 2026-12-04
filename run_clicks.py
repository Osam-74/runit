import asyncio
import time
from playwright.async_api import async_playwright

# --- EDIT ONLY THESE TWO VALUES ---
TARGET_URL = "https://veritapost.com/polls/best-provost-of-the-year-southwest"
TARGET_TEXT = "Federal College of Education, Iwo"
# ----------------------------------

TOTAL_RUNS = 1500
CONCURRENCY = 5

async def run_single_click(browser, run_id, semaphore):
    async with semaphore:
        # 1. Isolated incognito-style session (clean cookies & storage)
        context = await browser.new_context(ignore_https_errors=True)
        page = await context.new_page()

        # 2. Block heavy media AND bypass HTTP cache on every request
        async def handle_route(route):
            if route.request.resource_type in ["image", "media", "font"]:
                await route.abort()
            else:
                headers = {
                    **route.request.headers,
                    "Cache-Control": "no-cache",
                    "Pragma": "no-cache",
                }
                await route.continue_(headers=headers)

        await page.route("**/*", handle_route)

        try:
            await page.goto(TARGET_URL, wait_until="domcontentloaded", timeout=15000)

            locator = page.get_by_text(TARGET_TEXT, exact=False).first
            await locator.wait_for(state="visible", timeout=10000)
            await locator.click()

            await page.wait_for_timeout(300)

            # 3. Save one visual screenshot on Run 1 so you can verify the click
            if run_id == 1:
                await page.screenshot(path="run_1_after_click.png")

            return True, None
        except Exception as e:
            return False, f"Run {run_id}: {str(e).splitlines()[0]}"
        finally:
            await context.close()

async def main():
    start_time = time.time()
    semaphore = asyncio.Semaphore(CONCURRENCY)

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        tasks = [
            run_single_click(browser, i + 1, semaphore)
            for i in range(TOTAL_RUNS)
        ]

        # 4. Live progress tracker (updates every 10 completed runs)
        completed = 0
        successes = 0
        errors = []

        for coro in asyncio.as_completed(tasks):
            ok, err = await coro
            completed += 1
            if ok:
                successes += 1
            else:
                errors.append(err)

            if completed % 10 == 0 or completed == TOTAL_RUNS:
                print(f"Progress: {completed}/{TOTAL_RUNS} | OK: {successes} | Failed: {len(errors)}")

        await browser.close()

    elapsed = time.time() - start_time
    print(f"\nFinished in {elapsed:.2f} seconds | Total Success: {successes}/{TOTAL_RUNS}")
    if errors:
        print("Sample errors:")
        for err in errors[:5]:
            print(" -", err)

if __name__ == "__main__":
    asyncio.run(main())
