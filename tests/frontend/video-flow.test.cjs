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
    const cfg = {
      mode: "文生视频",
      res: "720P",
      prompt: "test",
      ratio: "1:1",
      speed: "标准",
      steps: 20,
      seed: 42,
      duration: 5,
    };
    let outputName;
    await p.route("**/api/state", (r) =>
      r.fulfill({
        json: {
          online: true,
          image_ready: true,
          ram: [12, 48],
          assets: [],
          gpu: [],
          jobs: [{ id: "check", output_name: outputName, cfg, state: "已完成", created: 1 }],
        },
      }),
    );
    await p.route("**/media/check.mp4", (r) =>
      r.fulfill({ body: "mock", contentType: "video/mp4" }),
    );
    let sent;
    await p.route("**/api/jobs", (r) => {
      sent = r.request().postDataJSON();
      return r.fulfill({ json: {} });
    });
    await p.goto("http://127.0.0.1:18888");
    await p.locator("#recent img[data-kind=video]").waitFor({ timeout: 5000 });
    await p.locator("#reuse").click();
    assert.equal(await p.locator("#steps").inputValue(), "20");
    await p.locator("#generate").click();
    await p.waitForTimeout(250);
    assert.equal(sent.mode, "文生视频");
    assert.equal(sent.sound, "模型原声");
    await p.getByText("完全静音", {exact:true}).click();
    p.setDefaultTimeout(4000);
    await p.getByText("4条", { exact: true }).click();
    await p.locator("#generate").click();
    await p.waitForTimeout(200);
    assert.equal(sent.quantity, 4);
    assert.equal(sent.sound,"完全静音");
    await p.locator("#quantity").getByText("自定义").click();
    await p.locator("#qtyInput").fill("33");
    assert(await p.locator("#generate").isDisabled());
    await p.locator("#qtyInput").fill("3");
    await p.locator("#generate").click();
    await p.waitForTimeout(200);
    assert.equal(sent.quantity, 3);
    await p.locator("#download").click();
    assert.equal(await p.inputValue("#picName"), "H3-check");
    await p.click("#dismiss");
    outputName = "20261220002601-42.mp4";
    await p.evaluate(() => refresh());
    for (const [name, expected] of [
      [null, "20261220002601-42.mp4"],
      ["", "20261220002601-42.mp4"],
      ["山湖.MP4", "山湖.mp4"],
      ["测试", "测试.mp4"],
    ]) {
      await p.locator("#download").click();
      if (name !== null) await p.locator("#picName").fill(name);
      const event = p.waitForEvent("download");
      await p.locator("#savePic .chosen").click();
      assert.equal((await event).suggestedFilename(), expected);
    }
    await p.locator("#download").click();
    await p.locator("#dismiss").click();
    console.log("Download names and quantity OK");
  } finally {
    await b.close();
  }
})();
