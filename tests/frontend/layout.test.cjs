const { chromium } = require("playwright-core");
(async () => {
  let b = await chromium.launch({ channel: "msedge", headless: true });
  try {
    let p = await b.newPage();
    p.on("pageerror", console.error);
    await p.goto("http://127.0.0.1:18888");
    await p.waitForTimeout(700);
    for (let [width, height] of [
      [2560, 1440],
      [1920, 1080],
      [1536, 864],
      [1280, 720],
    ]) {
      await p.setViewportSize({ width, height });
      console.log(
        width,
        await p.evaluate(() => [
          online.textContent,
          hw.innerText,
          form.scrollHeight - form.clientHeight,
          hw.scrollWidth - hw.clientWidth,
          document.body.scrollWidth - innerWidth,
        ]),
      );
      if (width === 1536) await p.screenshot({ path: "temp/page.png" });
    }
    await p.getByText("首尾帧", { exact: true }).click();
    console.log(await p.locator("#pics").innerText());
    await p.locator("#nav button").nth(2).click();
    console.log(await p.locator("#dialog[open]").innerText());
  } finally {
    await b.close();
  }
})();
