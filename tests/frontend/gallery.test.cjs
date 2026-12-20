const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({ channel: "msedge" });
  try {
    const p = await browser.newPage();
    p.setDefaultTimeout(4000);
    const errors = [];
    p.on("pageerror", (e) => errors.push(e.message));
    const jobs = Array.from({ length: 11 }, (_, i) => ({
      id: "work" + i,
      created: 100 - i,
      state: "已完成",
      liked: i === 1,
      cfg: {
        mode: i === 3 ? "文生视频" : "文生图",
        res: "4K",
        prompt: "<b>demo</b>",
        seed: i,
      },
    }));
    await p.route("**/api/**", (r) => {
      const url = r.request().url();
      if (url.endsWith("/state"))
        return r.fulfill({
          json: { ...require("../fixtures/state.json"), jobs },
        });
      if (url.includes("/thumbnail/"))
        return r.fulfill({ path: "frontend/lake.png" });
      if (url.endsWith("/info"))
        return r.fulfill({ json: { path: "sample.png", size: 256 } });
      return r.abort();
    });
    await p.route("**/media/*.png", (r) =>
      r.fulfill({ path: "frontend/lake.png" }),
    );
    await p.goto("http://127.0.0.1:18888");
    await p.waitForSelector("#recent img");
    for (const [width, height] of [
      [3840, 2160],
      [1366, 768],
      [1920, 1080],
    ]) {
      await p.setViewportSize({ width, height });
      assert(
        await p.evaluate(() =>
          ["filters", "recent", "view"].every((id) => {
            const e = document.getElementById(id);
            return (
              e.scrollWidth <= e.clientWidth + 1 &&
              e.getBoundingClientRect().bottom <= innerHeight
            );
          }),
        ),
      );
    }
    const range = () => p.textContent("#range");
    await p.click("#next");
    assert.equal(await range(), "5–8 / 11");
    await p.click("#recent button:first-child");
    jobs.unshift({ ...jobs[0], id: "new" });
    await p.evaluate(() => refresh());
    await p.waitForFunction(
      () => document.querySelector("#range").textContent === "6–9 / 12",
    );
    assert.equal(
      await p.getAttribute("#player img", "src"),
      "/media/work4.png",
    );
    await p.click("#info");
    await p.waitForSelector("#workPath");
    assert.equal(await p.locator("#drawer b").count(), 0);
    await p.click("#closeWork");
    await p.dblclick("#player");
    await p.waitForSelector("#large");
    await p.click("#actual");
    assert.equal(await p.textContent("#pct"), "100%");
    await p.keyboard.press("ArrowRight");
    await p.waitForSelector('#large[src="/media/work5.png"]');
    await p.keyboard.press("Escape");
    await p.click("#latest");
    assert.equal(await range(), "1–4 / 12");
    await p.click("#recent button:first-child", { button: "right" });
    await p.waitForSelector("#menu button");
    await p.keyboard.press("Escape");
    await p.click("#filters .tabs button:last-child");
    assert.equal(await range(), "1–1 / 1");
    await p.click("#filters .tabs button:nth-child(2)");
    assert.equal(await range(), "1–4 / 11");
    await p.hover("#recent");
    await p.mouse.wheel(0, 100);
    await p.waitForFunction(
      () => document.querySelector("#range").textContent === "2–5 / 11",
    );
    const box = await p.locator("#recent").boundingBox();
    await p.mouse.move(box.x + 300, box.y + 30);
    await p.mouse.down();
    await p.mouse.move(box.x + 100, box.y + 30, { steps: 6 });
    await p.mouse.up();
    assert.equal(await range(), "3–6 / 11");
    assert.deepEqual(errors, []);
    console.log(
      "Gallery navigation, filtering, layout, zoom and stable selection OK",
    );
  } finally {
    await browser.close();
  }
})();
