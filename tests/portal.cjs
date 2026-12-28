const { chromium } = require("playwright"),
  fs = require("fs"),
  assert = require("assert/strict");
const host = "http://127.0.0.1:18280",
  out = "tests/artifacts";
fs.mkdirSync(out, { recursive: true });
(async () => {
  const b = await chromium.launch({
    channel: "chrome",
    headless: true,
    args: ["--disable-background-networking"],
  });
  const p = await b.newPage({
    viewport: { width: 1440, height: 940 },
    locale: "zh-CN",
  });
  const g = await b.newPage({
    viewport: { width: 390, height: 844 },
    locale: "zh-CN",
  });
  const errors = [];
  for (const page of [p, g]) {
    page.on("pageerror", (e) => errors.push(e.message));
    page.setDefaultTimeout(11000);
  }
  const select = async (a, v = "") =>
    p
      .locator('[data-action="' + a + '"]' + (v ? '[data-v="' + v + '"]' : ""))
      .first()
      .click();
  try {
    await p.goto(host + "/freight");
    await p
      .locator("#auth input[type=password]")
      .fill(fs.readFileSync(".runtime/qa/admin.key", "utf8").trim());
    await p.locator("#auth button").click();
    await select("page", "box");
    await select("orderFocus", "GL-260104");
    await p.locator('#track [data-action=invite][data-v="GL-260104"]').click();
    await p.locator("dialog input[type=checkbox]").check();
    await p.locator("dialog button[type=submit]").click();
    const link = await p.locator("#share").inputValue();
    assert(link.startsWith(host + "/freight/customer#"));
    await p.locator("dialog [data-action=close]").click();
    await g.goto(link);
    await g.locator("#order").getByText("GL-260104").waitFor();
    assert(!g.url().includes("#"));
    const question = "请查一下包裹到哪里了，现在是否派送？";
    const ask = async (text) => {
      await g.locator("#body").fill(text);
      await g.click("#post");
      await g.locator("#history").getByText(text).waitFor();
    };
    await ask(question);
    assert.equal(await g.locator("#history .bubble").count(), 1);
    await p.bringToFront();
    await select("page", "chat");
    await p
      .locator("#cases button.case")
      .filter({ hasText: question })
      .first()
      .click();
    await p.waitForFunction(() =>
      document.querySelector("#response")?.value.includes("伦敦"),
    );
    const reply = "包裹已在伦敦派送，暂无确认送达时间。";
    await p.locator("#response").fill(reply);
    await select("send");
    await g.bringToFront();
    await g.locator("#history").getByText(reply).waitFor();
    await g.locator("details summary").first().click();
    await g.waitForTimeout(3250);
    assert(
      await g
        .locator("details")
        .first()
        .evaluate((el) => el.open),
    );
    await g.screenshot({ path: out + "/customer.png", fullPage: true });
    assert(await g.evaluate(() => document.body.scrollWidth <= innerWidth));
    await g.click("#human");
    await g
      .locator("#state")
      .getByText(/人工队列/)
      .waitFor();
    await ask("请坐席继续帮我跟进。");
    assert.equal(await g.locator("#history .bubble").count(), 4);
    await p.bringToFront();
    await p
      .locator("#review")
      .getByText(/人工接管/)
      .waitFor();
    const replay = await b.newPage();
    await replay.goto(link);
    await replay.locator("#msg").getByText(/失效/).waitFor({ timeout: 5000 });
    assert.deepEqual(errors, []);
    console.log(
      "PASS single-use customer link, draft hidden, real two-way messaging, handoff pauses bot, replay blocked",
    );
  } catch (e) {
    console.log(
      "QA",
      errors,
      e.message.replace(/#[A-Za-z0-9_-]{25,}/g, "#..."),
    );
    await g.screenshot({ path: out + "/fail-guest.png" });
    process.exitCode = 1;
  } finally {
    await b.close();
  }
})();
