const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
    p.on("pageerror", (e) => {
      console.error(e);
      process.exitCode = 1;
    });
    p.setDefaultTimeout(4000);
    await p.goto("http://127.0.0.1:18888");
    await p.getByTitle("图片创作").click();
    await p.locator("#res").getByText("自定义", { exact: true }).click();
    console.log(await p.locator("#dimensions").innerText());
    await p.locator("#swap").click();
    assert.equal(await p.locator("#height").inputValue(), "1920");
    await p.locator("#width").fill("8192");
    assert(await p.locator("#generate").isDisabled());
    await p.locator("#width").fill("1080");
    await p.getByText("图片编辑", { exact: true }).click();
    assert.equal(await p.locator("#width").inputValue(), "1080");
    assert(await p.locator("#generate").isEnabled());
    console.log(await p.locator("#dimensions").innerText());
    await p.getByText("2K", { exact: true }).click();
    assert.equal(await p.locator("#width").count(), 0);
  } finally {
    await b.close();
  }
})();
