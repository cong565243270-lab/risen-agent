const { chromium } = require("playwright"),
  fs = require("node:fs"),
  assert = require("node:assert/strict");
const host = "http://127.0.0.1:18280";
(async () => {
  const b = await chromium.launch({
    channel: "chrome",
    headless: true,
    args: ["--disable-background-networking"],
  });
  const p = await b.newPage({
    viewport: { width: 1440, height: 960 },
    locale: "zh-CN",
  });
  p.setDefaultTimeout(10000);
  // Import should finish repainting the order table before the workbench accepts a search.
  let importing = false;
  await p.route("**/api/freight/overview", async (route) => {
    if (importing) await new Promise((done) => setTimeout(done, 400));
    await route.continue();
  });
  const f = p.frameLocator('iframe[title="物流工作台"]');
  const select = async (a, v = "") =>
    f
      .locator('[data-action="' + a + '"]' + (v ? '[data-v="' + v + '"]' : ""))
      .first()
      .click();
  const submit = async () => {
    await f.locator("dialog button[type=submit]").click();
    await f.locator("dialog").waitFor({ state: "hidden" });
  };
  try {
    await p.goto(host + "/freight");
    await p
      .locator("#auth input[type=password]")
      .fill(fs.readFileSync(".runtime/qa/admin.key", "utf8").trim());
    await p.locator("#auth button").click();
    await p.waitForSelector("nav");
    await p.goto(host + "/apps/freight/desk");
    await p.waitForTimeout(2700);
    if (await p.getByText("稍后再说", { exact: true }).count())
      await p.getByText("稍后再说", { exact: true }).first().click();
    await select("page", "box");
    importing = true;
    for (const file of ["轨迹导入模板.csv", "轨迹导入示例.json"]) {
      await select("import");
      await f
        .locator("dialog input[type=file]")
        .setInputFiles("samples/" + file);
      await submit();
      await f
        .locator('[data-action=orderFocus][data-v="EX-1001"]')
        .first()
        .waitFor();
      if (file.endsWith("json")) await f.getByText(/忽略重复 4 条/).waitFor();
    }
    await f.locator("#search input").fill("DE123457");
    await f.locator("#search button").click();
    await f.locator("#track").getByText("EX-1001", { exact: true }).waitFor();
    importing = false;
    assert((await f.locator("#track").innerText()).includes("1 / 2"));
    await select("page", "book");
    await select("editArticle");
    await f.locator("dialog #file").setInputFiles("samples/客户自提须知.md");
    for (
      let n = 0;
      n < 50 && !(await f.locator("dialog input[name=title]").inputValue());
      n++
    )
      await p.waitForTimeout(100);
    assert(
      (await f.locator("dialog textarea[name=content]").inputValue()).includes(
        "自提通知",
      ),
    );
    await f.locator("dialog input[name=version]").fill(String(Date.now()));
    await f.locator("dialog select[name=scope]").selectOption("public");
    await f.locator("dialog input[name=keywords]").fill("自提 网点");
    await submit();
    await f.locator("#detail h2").filter({ hasText: "客户自提须知" }).waitFor();
    await select("publish", "published");
    await submit();
    await f.locator("#detail [data-action=syncNative]").waitFor();
    await select("page", "chat");
    await select("new");
    await f.locator("dialog textarea[name=body]").fill("自提网点有什么要求？");
    await submit();
    await f
      .locator("#refs")
      .getByText(/客户自提须知/)
      .first()
      .waitFor();
    assert((await f.locator("#response").inputValue()).includes("自提通知"));
    await select("handoff");
    await submit();
    await select("ticketFocus");
    await select("process", "working");
    await f.locator('[data-action=process][data-v="closed"]').waitFor();
    await f.locator("#note").fill("虚构客户已确认收到通知。");
    await select("process", "closed");
    await f.locator("#detail").getByText("已结案", { exact: true }).waitFor();
    await select("openChat");
    await select("back");
    await f.locator("[data-action=handoff]").waitFor();
    await f.locator("#response").fill("未保存的草稿");
    await select("page", "gear");
    await f.locator("dialog[open] button[value=no]").click();
    assert.equal(await f.locator("#response").inputValue(), "未保存的草稿");
    await select("page", "gear");
    await f.locator("dialog[open] button[value=yes]").click();
    await f.locator("[data-action=toggle][data-v=auto]").waitFor();
    console.log(
      "PASS native CSV + JSON import/dedup, lookup, Markdown extraction, review/publish, citations, ticket closure and return",
    );
  } catch (e) {
    console.log(e.message.slice(0, 500));
    try {
      console.log(
        (await f.locator("body").innerText({ timeout: 1500 })).slice(-330),
      );
    } catch {}
    await p.screenshot({ path: "tests/artifacts/fail-transaction.png" });
    process.exitCode = 1;
  } finally {
    await b.close();
  }
})();
