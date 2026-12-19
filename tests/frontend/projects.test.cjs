const {chromium} = require("playwright-core");
const assert = require("node:assert/strict");
(async () => {
  const browser = await chromium.launch({channel:"msedge",headless:true});
  try {
    const page = await browser.newPage();
    page.setDefaultTimeout(4000);
    const errors = [];
    page.on("pageerror", e => errors.push(e.message));
    const item = {id:"a".repeat(32),name:"测试项目",path:"F:\\mock\\测试项目"};
    let items = [];
    await page.route("**/api/projects**", route => {
      const path = new URL(route.request().url()).pathname;
      if (path.endsWith("/create")) items = [item];
      return route.fulfill({json:path.endsWith("/projects") ? {items,default:"F:\\mock"} : item});
    });
    const task = {id:"other",state:"运行中",part:1,parts:1,pct:5,cfg:{mode:"文生视频"}};
    await page.route("**/api/state?project=*", route => route.fulfill({json:{
      online:true,ram:[12,48],cpu:10,gpu:[],jobs:[],assets:[],queue:[task],image_ready:true,
    }}));
    await page.goto("http://127.0.0.1:18888");
    const click = async name => page.getByRole("button",{name,exact:true}).click();
    const wait = async name => page.waitForFunction(n => document.getElementById("project").textContent===n,name);
    await wait("自由创作");
    await page.fill("#prompt","自由创作草稿");
    await page.click("#project");
    await click("＋ 新建项目");
    await page.fill("#projectName",item.name);
    await page.click("#saveProject");
    await wait(item.name);
    await page.waitForFunction(() => document.querySelector("#progress").textContent.includes("剩余 估算中"));
    task.start = Date.now()/1000 - 10;
    await page.evaluate(() => refresh());
    assert.match(await page.textContent("#progress"),/剩余 3:\d\d/);
    assert.notEqual(await page.inputValue("#prompt"),"自由创作草稿");
    await page.fill("#prompt","项目草稿");
    await page.evaluate(() => { cfg.res="1080P"; cfg.duration=10; });
    await page.click("#project");
    await click("自由创作");
    await wait("自由创作");
    assert.equal(await page.inputValue("#prompt"),"自由创作草稿");
    await page.click("#project");
    await click(item.name);
    await wait(item.name);
    assert.equal(await page.inputValue("#prompt"),"项目草稿");
    assert.equal(await page.evaluate(() => cfg.res),"1080P");
    for (const [width,height] of [[3840,2160],[1280,720]]) {
      await page.setViewportSize({width,height});
      const box = await page.locator("#project").boundingBox();
      assert(box && box.x>0 && box.x+box.width < width);
    }
    await page.reload();
    await wait("自由创作");
    assert.deepEqual(errors,[]);
    console.log("Project menu and draft isolation OK");
  } finally {await browser.close();}
})().catch(e => {console.error(e);process.exitCode=1;});
