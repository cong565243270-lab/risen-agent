const { chromium } = require("playwright"),
  fs = require("fs"),
  assert = require("assert/strict");
const host = "http://127.0.0.1:18260",
  out = "tests/artifacts";
fs.mkdirSync(out, { recursive: true });
(async () => {
  const b = await chromium.launch({
    channel: "chrome",
    headless: true,
    args: ["--disable-background-networking", "--enable-unsafe-swiftshader"],
  });
  const ctx = await b.newContext({
    viewport: { width: 1440, height: 950 },
    locale: "zh-CN",
  });
  const p = await ctx.newPage();
  const errors = [];
  ctx.on("page", (a) => a.on("pageerror", (e) => errors.push(e.message)));
  p.on("pageerror", (e) => errors.push(e.message));
  p.setDefaultTimeout(11000);
  const click = async (a, v = "") =>
    p
      .locator('[data-action="' + a + '"]' + (v ? '[data-v="' + v + '"]' : ""))
      .first()
      .click();
  async function shot(name) {
    await p.waitForTimeout(350);
    await p.screenshot({ path: out + "/" + name + ".png", fullPage: true });
  }
  try {
    await p.goto(host + "/freight");
    await p
      .locator("input[type=password]")
      .fill(fs.readFileSync(".runtime/pilot/admin.key", "utf8").trim());
    await p.locator("#auth button").click();
    await p.waitForSelector("#response");
    const practice = p.locator('#cases [data-action="case"][data-v="4"]');
    if (!(await practice.evaluate((el) => el.classList.contains("selected"))))
      await practice.click();
    await p.locator("#track").getByText("GL-260102", { exact: true }).waitFor();
    await p.locator("#history .bubble").first().waitFor();
    assert((await p.locator("#track").innerText()).includes("1 / 2"));
    await shot("desk");
    await click("page", "box");
    await p.waitForSelector("#search");
    await shot("orders");
    await p.locator("#search input").fill("GB210404");
    await p.locator("#search button").click();
    await p.locator("#track").getByText("GL-260104", { exact: true }).waitFor();
    await p.locator("#search input").fill("DE210202");
    await p.locator("#search button").click();
    await p.locator("#track").getByText("GL-260102", { exact: true }).waitFor();
    await click("page", "ticket");
    await p.waitForSelector("#note");
    await shot("tickets");
    await click("page", "book");
    await p.waitForSelector(".kbtext");
    await shot("kb");
    await click("page", "gear");
    await shot("admin");
    await click("page", "board");
    await p.waitForSelector("#feed");
    await shot("board");
    await click("openHQ");
    const [screen] = await Promise.all([
      ctx.waitForEvent("page"),
      p.click("dialog a"),
    ]);
    await screen.waitForTimeout(3700);
    await screen.screenshot({ path: out + "/hq.png" });
    const txt = await screen.frameLocator("iframe").locator("body").innerText();
    assert(txt.includes("LIVE") && txt.includes("OPS-01"));
    await screen.close();
    await click("close");
    await click("page", "chat");
    await p.waitForSelector("#response");
    await p.setViewportSize({ width: 390, height: 844 });
    await shot("mobile");
    assert(await p.evaluate(() => document.body.scrollWidth <= innerWidth));
    await p.setViewportSize({ width: 1480, height: 1000 });
    const auth = await p.evaluate(() => sessionStorage.getItem("auth_token"));
    const bridge = await p.request.post(host + "/api/freight/desktop", {
      headers: { Authorization: "Bearer " + auth },
    });
    assert(bridge.ok());
    const { ticket } = await bridge.json();
    await p.evaluate(() => {
      sessionStorage.clear();
      localStorage.clear();
    });
    await p.goto(host + "/freight?native=1#" + ticket);
    await p.waitForURL(host + "/apps/freight/desk");
    await p.waitForTimeout(3500);
    if (await p.getByText("稍后再说", { exact: true }).count())
      await p.getByText("稍后再说", { exact: true }).first().click();
    await shot("native");
    assert.equal(await p.locator('iframe[title="物流工作台"]').count(), 0);
    const frame = p.locator('[data-risen-native="true"]');
    await frame.locator("#response").waitFor({ timeout: 10000 });
    assert.equal(await frame.locator("nav.sidebar").count(), 0);
    await p.locator("[data-risen-freight-child=knowledge]").click();
    await frame.locator(".kbtext").first().waitFor();
    console.log(
      "PASS desk, six modules, live HQ, mobile, native Octop plugin",
      errors,
    );
    assert(!errors.length);
  } catch (e) {
    console.log(
      "QA",
      errors,
      e.message.replace(/#[A-Za-z0-9_-]{25,}/g, "#..."),
    );
    await shot("failed");
    process.exitCode = 1;
  } finally {
    await b.close();
  }
})();
