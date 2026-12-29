from __future__ import annotations

from pathlib import Path

import pytest
from playwright.async_api import async_playwright

FIXTURES_DIR = Path(__file__).resolve().parents[3] / "tests" / "fixtures"


@pytest.mark.e2e
@pytest.mark.parametrize("fixture_name", ["sample.pcap", "sample.pcapng"])
async def test_upload_inspect_filter_and_delete_both_formats(
    live_frontend_url: str,
    fixture_name: str,
) -> None:
    fixture_path = FIXTURES_DIR / fixture_name
    page_errors: list[str] = []
    console_errors: list[str] = []

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        page = await browser.new_page()
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error"
            else None,
        )

        try:
            await page.goto(live_frontend_url, wait_until="networkidle")
            await page.get_by_text("Backend OK").wait_for(timeout=10_000)
            await page.get_by_text("Upload a PCAP or PCAPNG capture to begin.").wait_for()

            await page.locator("input[type='file']").set_input_files(str(fixture_path))

            await page.get_by_text("10 packets · 8 endpoints · 6 flows").wait_for(timeout=15_000)
            await page.get_by_text("Total packets").wait_for()

            # Check Overview protocol ECharts canvas rendered
            overview_canvas = page.locator("canvas").first
            await overview_canvas.wait_for(state="visible", timeout=10_000)
            box = await overview_canvas.bounding_box()
            assert box is not None and box["width"] > 0 and box["height"] > 0

            # Packets tab: filter TCP and inspect packet detail dialog
            await page.get_by_role("tab", name="Packets").click()
            await page.get_by_text("Showing 1–10 of 10").wait_for()
            await page.get_by_label("Protocol").fill("TCP")
            await page.get_by_role("button", name="Apply").click()
            await page.get_by_text("Showing 1–3 of 3").wait_for()

            await page.locator("tbody tr").first.click()
            await page.get_by_text("Source MAC").wait_for()
            await page.keyboard.press("Escape")

            # Flows tab
            await page.get_by_role("tab", name="Flows").click()
            await page.get_by_text("Showing 1–6 of 6").wait_for()

            # Endpoints tab -> Inspect packets cross-navigation
            await page.get_by_role("tab", name="Endpoints").click()
            await page.get_by_text("Showing 1–8 of 8").wait_for()
            await page.get_by_role("button", name="Inspect packets").first.click()
            await page.get_by_role("tab", name="Packets", selected=True).wait_for()

            # Timeline tab
            await page.get_by_role("tab", name="Timeline").click()
            await page.get_by_role("button", name="Update bins").wait_for()
            timeline_canvas = page.locator(".q-tab-panel--active canvas, canvas").nth(0)
            await timeline_canvas.wait_for(state="visible", timeout=10_000)
            tbox = await timeline_canvas.bounding_box()
            assert tbox is not None and tbox["width"] > 0 and tbox["height"] > 0

            # Graph tab
            await page.get_by_role("tab", name="Graph").click()
            await page.get_by_text("Edges 1–5 of 5").wait_for()
            graph_canvases = page.locator("canvas")
            assert await graph_canvases.count() >= 1

            # Delete capture and confirm return to empty landing
            await page.get_by_role("button", name="Delete").click()
            await page.get_by_role("button", name="Confirm delete").click()
            await page.get_by_text("Upload a PCAP or PCAPNG capture to begin.").wait_for()

            assert page_errors == []
            assert console_errors == []
        finally:
            await browser.close()


@pytest.mark.e2e
async def test_corrupt_capture_shows_backend_error_in_browser(
    live_frontend_url: str,
    tmp_path: Path,
) -> None:
    corrupt_path = tmp_path / "corrupt.pcap"
    corrupt_path.write_bytes(b"not-a-valid-pcap-file")
    page_errors: list[str] = []
    console_errors: list[str] = []

    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch()
        page = await browser.new_page()
        page.on("pageerror", lambda err: page_errors.append(str(err)))
        page.on(
            "console",
            lambda msg: console_errors.append(msg.text)
            if msg.type == "error"
            else None,
        )
        try:
            await page.goto(live_frontend_url, wait_until="networkidle")
            await page.get_by_text("Backend OK").wait_for(timeout=10_000)
            await page.locator("input[type='file']").set_input_files(str(corrupt_path))
            await page.locator("[class*='amber']").first.wait_for(state="visible", timeout=10_000)
            await page.get_by_text("Upload a PCAP or PCAPNG capture to begin.").wait_for()
            assert page_errors == []
            assert console_errors == []
        finally:
            await browser.close()
