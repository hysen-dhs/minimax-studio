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
    await p.route("**/api/state", (r) =>
      r.fulfill({
        json: {
          online: true,
          image_ready: true,
          ram: [12, 48],
          assets: [],
          gpu: [],
          jobs: [{ id: "check", cfg, state: "已完成", created: 1 }],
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
p.setDefaultTimeout(4000)
await p.route("**/api/upload",r=>r.fulfill({json:"abcdef.png"}))
await p.route("**/media/abcdef.png",r=>r.fulfill({path:"frontend/lake.png"}))
await p.goto("http://127.0.0.1:18888")
await p.locator("#recent img[data-kind=video]").waitFor()
await p.selectOption("#model","Ref2VA")
await p.getByText("仅环境音",{exact:true}).click()
assert.equal(await p.locator("#speed button").count(),2)
assert(await p.locator("#mode").isHidden())
const wait=p.waitForEvent("filechooser")
await p.locator(".refbar button").first().click()
await (await wait).setFiles("frontend/lake.png")
await p.locator(".refstrip img").waitFor()
await p.fill("#prompt","")
await p.locator(".refstrip button").first().click()
await p.keyboard.type("山湖泛起涟漪，镜头缓慢向前。")
await p.locator("#speed button").last().click()
await p.locator("#form").screenshot({path:"temp/Ref2VA.png"})
await p.click("#generate")
await p.waitForTimeout(250)
assert.equal(sent.video_model,"Ref2VA")
assert.equal(sent.steps,4)
assert.deepEqual(sent.images,["abcdef.png"])
assert.equal(sent.sound,"仅环境音")
assert(sent.prompt.includes("<Picture 1>"))
await p.selectOption("#model","FL2VA")
assert(await p.locator("#mode").isVisible())
await p.click("#generate")
await p.waitForTimeout(250)
assert.equal(sent.video_model,"FL2VA")
assert.deepEqual(sent.images,[])
console.log("PASS")
}finally{await b.close()}
})()
