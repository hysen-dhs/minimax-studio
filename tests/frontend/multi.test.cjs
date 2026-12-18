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
          image_ready: true,
          ram: [12, 48],
          assets: [],
          gpu: [],
          jobs: [{ id: "check", cfg, state: "已完成", created: 1 }],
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
    await p.goto("http://127.0.0.1:18888");
    await p.locator("#recent img").waitFor({ timeout: 5000 });
    await p.locator("#reuse").click();
p.setDefaultTimeout(4000)
await p.getByText("图片编辑",{exact:true}).click()
let i=0
await p.route("**/api/upload",r=>r.fulfill({json:"test"+(++i)+".png"}))
await p.route("**/media/test*.png",r=>r.fulfill({path:"frontend/lake.png"}))
const chooser=p.waitForEvent("filechooser")
await p.locator(".refbar button").first().click()
await (await chooser).setFiles(["frontend/lake.png","frontend/lake.png"])
await p.locator(".refstrip img").nth(1).waitFor()
await p.fill("#prompt","将 <Picture 1> 的天空替换为 <Picture 2> 的晚霞。")
await p.getByText("设为底图").click()
assert((await p.inputValue("#prompt")).startsWith("将 <Picture 2>"))
await p.locator("#form").screenshot({path:"temp/H3-multi.png"})
await p.click("#generate")
await p.waitForTimeout(250)
assert.deepEqual(sent.images,["test2.png","test1.png"])
await p.locator(".refstrip [title^=移除]").first().click()
assert(!(await p.inputValue("#prompt")).includes("<Picture 2>"))
console.log("PASS")
}finally{await b.close()}
})()
