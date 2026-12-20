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
      mode: "文生图",
      res: "2K",
      prompt: "test",
      ratio: "1:1",
      speed: "标准",
      steps: 6,
      seed: 42,
      duration: 5,
    };
    await p.route("**/api/state", (r) =>
      r.fulfill({
        json: {
          online: true,
          image_ready: true, bf16_ready: true, pe_ready: true,
          ram: [12, 48],
          assets: [],
          gpu: [],
          jobs: [{ id: "check", output_name: "20261220002601-42.png", cfg, state: "已完成", created: 1 }],
        },
      }),
    );
    await p.route("**/media/check.png", (r) =>
      r.fulfill({ path: "frontend/lake.png" }),
    );
    let sent;
    await p.route("**/api/jobs", (r) => {
      sent = r.request().postDataJSON();
      return r.fulfill({ json: {} });
    });
    await p.route("**/api/expand", r => r.fulfill({ json: { prompt: "A blue vase." } }));
    await p.goto("http://127.0.0.1:18888");
    await p.locator("#recent img").waitFor({ timeout: 5000 });
    await p.locator("#reuse").click();
    assert.equal(await p.locator("#steps").inputValue(), "6");
    await p.locator("#generate").click();
    await p.waitForTimeout(250);
    assert.equal(sent.mode, "文生图");
    assert(await p.locator("#sound").isHidden());
    assert.equal(await p.inputValue("#model"), "INT8");
    await p.selectOption("#model","BF16");
    await p.click("#expand");
    await p.waitForSelector("#caption");
    assert.equal(await p.inputValue("#prompt"), "test");
    await p.fill("#caption", "x".repeat(2001));
    assert(await p.isDisabled("#applyCaption"));
    await p.keyboard.press("Escape");
    assert.equal(await p.inputValue("#prompt"), "test");
    await p.click("#expand");
    await p.click("#applyCaption");
    assert.equal(await p.inputValue("#prompt"), "A blue vase.");
    await p.click("#generate");
    await p.waitForTimeout(200);
    assert.equal(sent.original_prompt, "test");
    assert.equal(sent.prompt, "A blue vase.");
    await p.click("#opt");
    assert.equal(await p.inputValue("#prompt"), "test");
    p.setDefaultTimeout(4000);
    await p.getByText("4张", { exact: true }).click();
    await p.locator("#generate").click();
    await p.waitForTimeout(200);
    assert.equal(sent.quantity, 4);
    assert.equal(sent.image_model,"BF16");
    await p.locator("#quantity").getByText("自定义").click();
    await p.locator("#qtyInput").fill("33");
    assert(await p.locator("#generate").isDisabled());
    await p.locator("#qtyInput").fill("3");
    await p.locator("#generate").click();
    await p.waitForTimeout(200);
    assert.equal(sent.quantity, 3);
    for (const [name, expected] of [
      [null, "20261220002601-42.png"],
      ["", "20261220002601-42.png"],
      ["山湖.png", "山湖.png"],
      ["测试", "测试.png"],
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
    await p.locator("#extend").click();
    assert.equal(
      await p.locator("#pics img").getAttribute("src"),
      "/media/check.png",
    );
    await p.locator("#generate").click();
    await p.waitForTimeout(250);
    assert.equal(sent.mode, "图生视频");
    assert.equal(sent.first, "check.png");
    console.log("Mock image preview, reuse, submit, first frame OK");
  } finally {
    await b.close();
  }
})();
