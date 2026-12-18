const { chromium } = require("playwright-core");
const assert = require("node:assert/strict");
const fs = require("node:fs");

(async () => {
  const version = fs.readFileSync("VERSION", "utf8").trim();
  const browser = await chromium.launch({channel: "msedge", headless: true});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(5000);
    await page.goto(process.argv.includes("--live") ? "http://127.0.0.1:8888" : "http://127.0.0.1:18888");
    const button = page.getByText("Studio v" + version, {exact:true});
    for (const [width,height] of [[1280,720],[3840,2160]]) {
      await page.setViewportSize({width,height});
      const bounds = await button.boundingBox();
      assert(bounds.y > height * .7 && bounds.y + bounds.height <= height);
      await button.click();
      await page.locator("#releaseDialog[open]").waitFor();
      assert((await page.locator("#releaseList section").count()) >= 2);
      assert((await page.locator("#releaseList h3").first().innerText()).includes(version));
      await page.getByLabel("关闭版本说明").click();
      assert(await page.locator("#releaseDialog").isHidden());
    }
  } finally {
    await browser.close();
  }
})();
