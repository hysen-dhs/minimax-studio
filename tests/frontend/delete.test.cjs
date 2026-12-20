const { chromium } = require("playwright-core"),
  assert = require("node:assert/strict");
(async () => {
  const b = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
    p.setDefaultTimeout(6000);
    p.on("pageerror", (e) => {
      console.error(e);
      process.exitCode = 1;
    });
    await p.route("**/api/**", (r) =>
      r.request().method() === "POST" ? r.abort() : r.continue(),
    );
    await p.goto("http://127.0.0.1:18888");
    let jobs = Array.from({ length: 6 }, (_, i) => ({
      id: "mock" + i,
      cfg: { mode: "文生图", res: "1K", prompt: "demo" },
      state: "已完成",
      created: 1,
    }));
    await p.route("**/api/**", (r) => {
      const path = new URL(r.request().url()).pathname;
      if (path === "/api/state")
        return r.fulfill({
          json: { online: true, ram: [12, 48], gpu: [], assets: [], jobs },
        });
      if (path === "/api/mock0/delete") {
        jobs = jobs.filter((x) => x.id !== "mock0");
        return r.fulfill({ json: true });
      }
      return r.abort();
    });
    await p.route("**/media/mock*.png", (r) =>
      r.fulfill({ path: "frontend/lake.png" }),
    );
    await p.reload();
    await p.locator("#recent img").first().waitFor();
    await p.route("**/media/mock0.png", (r) => r.fulfill({ status: 404 }));
    await p.reload();
    await p.waitForSelector('#recent img[src="/api/thumbnail/mock0"]', {
      state: "attached",
    });
    await p.evaluate(() => refresh());
    assert.equal(
      await p.locator('#recent img[src="/api/thumbnail/mock4"]').count(),
      0,
    );
    await p.waitForSelector('#player img[src="/media/mock0.png"]');
    assert.equal(await p.locator("#recent img").count(), 4);
    p.once("dialog", (d) => d.dismiss());
    await p.locator("#removeWork").click();
    assert.equal(jobs.length, 6);
    p.once("dialog", (d) => d.accept());
    await p.locator("#removeWork").click();
    await p.waitForSelector('#player img[src="/media/mock1.png"]');
    assert.equal(jobs.length, 5);
    await p.getByTitle("历史记录").click();
    await p.locator("#content .danger").first().waitFor();
    console.log("Missing file stays listed, cancel, confirm, history OK");
  } finally {
    await b.close();
  }
})();
