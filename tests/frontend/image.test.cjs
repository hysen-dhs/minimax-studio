const { chromium } = require("playwright-core");
(async () => {
  const b = await chromium.launch({ channel: "msedge", headless: true });
  try {
    const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
    p.on("pageerror", (e) => {
      console.error(e);
      process.exitCode = 1;
    });
    await p.goto("http://127.0.0.1:18888");
    await p.getByTitle("图片创作").click();
    await p.getByText("图片编辑", { exact: true }).click();
    await p.getByText("2K", { exact: true }).click();
    console.log(await p.locator("#form").innerText());
    await p.screenshot({ path: "temp/image-ui.png" });
    await p.getByTitle("视频创作").click();
    await p.getByText("首尾帧", { exact: true }).click();
    console.log(await p.locator("#pics").innerText());
  } finally {
    await b.close();
  }
})();
