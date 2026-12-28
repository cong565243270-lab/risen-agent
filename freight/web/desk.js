"use strict";
function mountDesk(root = document, host = null) {
let disposed = false;
const listener = new AbortController();
const signal = listener.signal;
const hostSidebar = Boolean(host && window.__RISEN_FREIGHT_SIDEBAR__);
const routeByPage = {chat:"customer-service",box:"tracking",ticket:"exceptions",book:"knowledge",board:"monitor",gear:"integrations"};
const pageFromContext = (ctx) => Object.keys(routeByPage).find(k => "/" + routeByPage[k] === ctx?.subPath) || "chat";
const goPage = (next) => {
  page = next;
  if (host && pageFromContext(host.getContext()) !== next) host.navigate("/apps/freight/desk/" + routeByPage[next]);
};
const $ = (s) => root.querySelector(s),
  A = (s) => Array.from(root.querySelectorAll(s));
const app = $("#app"),
  dlg = $("#modal"),
  embed = Boolean(host) || parent !== window;
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icons = {
  box: "M12 2 2 7v10l10 5 10-5V7L12 2Zm0 20V12m10-5-10 5L2 7m5-2 10 5",
  chat: "M21 15a4 4 0 0 1-4 4H9l-6 3 1-6a5 5 0 0 1-1-3V7a4 4 0 0 1 4-4h10a4 4 0 0 1 4 4v8ZM8 9h8M8 13h5",
  ticket: "M3 4h18v5a3 3 0 0 0 0 6v5H3v-5a3 3 0 0 0 0-6V4Zm12 1v2m0 4v2m0 4v2",
  book: "M12 6C9 3 5 3 2 4v15c3-1 7-1 10 2 3-3 7-3 10-2V4c-3-1-7-1-10 2Zm0 0v15",
  board: "M3 3h18v14H3zM12 17v4m-5 0h10M7 12l3-3 3 2 4-5",
  gear: "M4 6h9m4 0h3M4 12h3m4 0h9M4 18h9m4 0h3M17 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0ZM11 12a2 2 0 1 1-4 0 2 2 0 1 1 4 0Zm6 6a2 2 0 1 1-4 0 2 2 0 1 1 4 0Z",
  spark:
    "M10 3l2.5 6.5L19 12l-6.5 2.5L10 21l-2.5-6.5L1 12l6.5-2.5L10 3Zm9-2v6m-3-3h6m-2 13v4m-2-2h4",
  clock: "M21 12a9 9 0 1 1-18 0 9 9 0 1 1 18 0ZM12 7v5l3 2",
  exit: "M10 3H4v18h6m-1-9h12m-4-4 4 4-4 4",
  check: "m4 12 5 5L20 6",
  search: "M18 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0ZM16 15l5 6",
  arrow: "M6 18 18 6M7 6h11v11",
  plus: "M4 12h16M12 4v16",
  close: "M6 6l12 12M6 18 18 6",
  refresh:
    "M3 10A9 9 0 0 1 19 6l2 3m0-6v6h-6M21 14A9 9 0 0 1 5 18l-2-3m0 6v-6h6",
  up: "M12 16V3m-5 5 5-5 5 5M4 14v6h16v-6",
  staff:
    "M3 20v-2a5 5 0 0 1 5-5h4a5 5 0 0 1 5 5v2M14 6a4 4 0 1 1-8 0 4 4 0 1 1 8 0ZM18 4q4 3 0 6m1 4q3 1 3 5",
  plane:
    "M12 2c1 0 2 1 2 3v4l8 5v2l-8-2v4l3 2v2l-5-1-5 1v-2l3-2v-4l-8 2v-2l8-5V5c0-2 1-3 2-3Z",
  ship: "M3 13l9-3 9 3-3 6H6l-3-6ZM6 11V6h12v5m-8-5V3h4v3M2 21h20",
  link: "M9 15l6-6m-5-2 3-3a5 5 0 0 1 7 7l-3 3m-3 3-3 3a5 5 0 0 1-7-7l3-3",
  send: "m22 2-8 20-4-8-8-4 20-8ZM10 14 22 2",
};
const ic = (k) =>
  icons[k]
    ? `<svg class="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.75" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${icons[k]}"/></svg>`
    : "";
const btn = (action, label, icon = "", cls = "", v = "") =>
  `<button type="button" class="${cls}" data-action="${action}" data-v="${esc(v)}" title="${esc(label || action)}">${ic(icon)}${esc(label)}</button>`;
const tag = (s, c = "gray") => `<span class="status ${c}">${esc(s)}</span>`;
const empty = (s) => `<div class="empty">${ic("box")}${esc(s)}</div>`;
const input = (name, label, placeholder = "", val = "", extra = "required") =>
  `<label><span>${esc(label)}</span><input name="${name}" placeholder="${esc(placeholder)}" value="${esc(val)}" ${extra}></label>`;
const ta = (name, label, body = "", rows = 3, required = "required") =>
  `<label><span>${esc(label)}</span><textarea name="${name}" rows="${rows}" ${required}>${esc(body)}</textarea></label>`;
const opt = (choices, value = "") =>
  Object.entries(choices)
    .map(
      ([k, v]) =>
        `<option value="${esc(k)}" ${k === value ? "selected" : ""}>${esc(v)}</option>`,
    )
    .join("");
const select = (n, l, choices, v) =>
  `<label><span>${l}</span><select name="${n}">${opt(choices, v)}</select></label>`;
const head = (title, right = "") =>
  `<div class="between hd wrap"><h2>${esc(title)}</h2>${right}</div>`;
const fmt = (n, short = false) => {
  const d = new Date(n * 1000),
    p = (v) => String(v).padStart(2, "0");
  return (
    (short ? "" : p(d.getMonth() + 1) + "/" + p(d.getDate()) + " ") +
    p(d.getHours()) +
    ":" +
    p(d.getMinutes())
  );
};
const fmtScan = (s) =>
  esc(s.slice(5, 16).replace("T", " ")) + " UTC" + esc(s.slice(19));
const tt = {
  open: "待认领",
  working: "处理中",
  waiting: "待外部反馈",
  followup: "待回访",
  closed: "已结案",
};
const menu = {
  chat: "客服工作台",
  box: "订单轨迹",
  ticket: "异常工单",
  book: "物流知识库",
  board: "运行监控",
  gear: "接入管理",
};
const profile = `<div class="brand"><span class="mark" aria-hidden="true">R</span><div>RiSen<small>国际物流工作台</small></div></div>`;
let page = host ? pageFromContext(host.getContext()) : "chat",
  D,
  thread,
  chatId,
  shipment,
  piece = 0,
  filter = "all",
  query = "",
  ticketFilter = "",
  chosen = 0,
  docs = null,
  ready = false,
  polling = false,
  timer,
  startup = true,
  renderId = 0,
  dirty = false;
const pending = new Map();
if (!host) window.addEventListener("message", (e) => {
  if (!embed || e.source !== parent || e.data?.type !== "octop:api-response")
    return;
  const m = e.data,
    entry = pending.get(m.requestId);
  if (!entry) return;
  pending.delete(m.requestId);
  clearTimeout(entry.timer);
  m.ok
    ? entry.resolve(m.data)
    : entry.reject(new Error(m.message || m.error || "请求未完成"));
}, { signal });
async function api(path, body) {
  if (disposed) throw new Error("工作台已关闭");
  if (host) {
    const result = await host.request(path, {
      method: body ? "POST" : "GET",
      body: body ? JSON.stringify(body) : undefined,
      signal,
    });
    if (disposed) throw new Error("工作台已关闭");
    return result;
  }
  if (embed) {
    return new Promise((resolve, reject) => {
      const requestId = crypto.randomUUID();
      pending.set(requestId, {
        resolve,
        reject,
        timer: setTimeout(() => {
          pending.delete(requestId);
          reject(new Error("请求超时，请刷新后确认处理结果"));
        }, 93000),
      });
      parent.postMessage(
        {
          type: "octop:api-request",
          requestId,
          path,
          method: body ? "POST" : "GET",
          body,
        },
        "*",
      );
    });
  }
  const token =
    sessionStorage.getItem("auth_token") || localStorage.getItem("auth_token");
  const res = await fetch("/api" + path, {
    method: body ? "POST" : "GET",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: "Bearer " + token } : {}),
    },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  const renewal = res.headers.get("x-octop-access-token");
  if (renewal) sessionStorage.setItem("auth_token", renewal);
  if (res.status === 401 && path != "/auth/login") {
    login();
    throw Error("请登录工作台");
  }
  if (!res.ok)
    throw Error(
      typeof data.detail === "string"
        ? data.detail
        : data.message || data.error?.message || "请求失败，请检查权限和输入",
    );
  return data;
}
const call = (op, args = {}) => api("/freight/action", { op, ...args });
function show(text) {
  const el = $("#toast");
  if (disposed || !el) return;
  el.textContent = text;
  el.style.display = "block";
  clearTimeout(timer);
  timer = setTimeout(() => (el.style.display = "none"), 3700);
}
function failure(e) {
  if (disposed) return;
  const message = e.message || String(e);
  if (dlg.open && dlg.querySelector(".error"))
    dlg.querySelector(".error").textContent = message;
  else show(message);
}
function login() {
  D = null;
  app.innerHTML = `<form id="auth" class="surface auth stack">${profile}<h1>登录工作台</h1><p class="muted">使用RiSen 账号。双击项目启动程序也可快捷登录。</p>${input("username", "账号", "", "freight-admin", 'required autocomplete="username"')}${input("password", "密码", "输入本机项目密码", "", 'required type="password" autocomplete="current-password"')}<button class="primary">登录</button><p class="error"></p></form>`;
  $("#auth").onsubmit = async (e) => {
    e.preventDefault();
    try {
      const r = await api(
        "/auth/login",
        Object.fromEntries(new FormData(e.target)),
      );
      if (!r.access_token) throw Error("请先在RiSen 控制台完成登录");
      sessionStorage.setItem("auth_token", r.access_token);
      await init();
    } catch (e) {
      $(".error").textContent = e.message;
    }
  };
}
async function init() {
  if (!embed && location.hash.length > 1) {
    const native = location.search === "?native=1";
    const ticket = location.hash.slice(1);
    history.replaceState(null, "", location.pathname);
    const r = await fetch("/freight/desktop", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ ticket }),
    });
    if (r.ok) {
      sessionStorage.setItem("auth_token", (await r.json()).token);
      if (native) {
        location.replace("/apps/freight/desk");
        return;
      }
    }
  }
  if (
    !embed &&
    !sessionStorage.getItem("auth_token") &&
    !localStorage.getItem("auth_token")
  )
    return login();
  await refresh();
  ready = (await api("/freight/health")).ready;
  paintModel();
  if (
    startup &&
    D.pilot &&
    D.model &&
    thread &&
    thread.id === 4 &&
    thread.messages.length === 1 &&
    page === "chat" &&
    ready
  ) {
    startup = false;
    await gen("zh");
  }
}
function paintModel() {
  const el = $("#model");
  if (el)
    el.innerHTML = `<span class="status ${ready && D.model ? "ok" : "gray"}"><i class="dot"></i>${ready && D.model ? "Qwen3 本机在线" : "规则检索"}</span>`;
}
function linkNative(path) {
  if (host) host.navigate(path);
  else if (embed) parent.postMessage({ type: "octop:navigate", path }, "*");
  else location.href = path;
}
async function refresh() {
  const rev = ++renderId;
  const data = await api("/freight/overview");
  if (rev !== renderId) return;
  D = data;
  if (page === "chat") {
    if (!D.chats.some((c) => c.id === chatId)) chatId = D.chats[0]?.id;
    const t = chatId ? await call("thread", { chat: chatId }) : null;
    if (rev !== renderId) return;
    thread = t;
    shipment = thread?.shipment;
    pickCurrent();
  } else if (page === "box" && (shipment || D.orders.length)) {
    const current = await call("lookup", { ref: shipment?.code || D.orders[0].code });
    if (rev !== renderId) return;
    shipment = current;
    piece = Math.min(piece, current.pieces.length - 1);
  }
  paint();
}
function pickCurrent() {
  piece = Math.max(
    0,
    shipment?.pieces.findIndex((p) => p.state !== "delivered") ?? 0,
  );
}
function paint() {
  const titles = {
    chat: "客服工作台",
    box: "订单轨迹",
    ticket: "异常工单",
    book: "物流知识库",
    board: "运行监控",
    gear: "接入管理",
  };
  let actions = {
    chat: btn("new", "新建咨询", "plus", "primary"),
    box: D.admin ? btn("import", "导入轨迹", "up", "primary") : "",
    ticket: btn("detect", "扫描异常", "refresh", "primary"),
    book: btn("editArticle", "新增资料", "plus", "primary"),
    board: D.hq ? btn("openHQ", "打开 3D 总部", "arrow", "primary") : "",
    gear: btn("native", "RiSen 控制台", "arrow"),
  }[page];
  app.innerHTML = `${hostSidebar ? "" : `<nav class="sidebar">${profile}<div class="sideTitle">WORKSPACE</div>${Object.entries(
    menu,
  )
    .map(([k, l]) => btn("page", l, k, page === k ? "active" : "", k))
    .join(
      "",
    )}<div class="tail">${host ? "" : btn("native", "RiSen 控制台", "arrow", "native")}<div class="user"><span class="avatar">${esc(D.user[0])}</span><div class="clip">${esc(D.user)}<small>${D.admin ? "管理员" : "客服坐席"}</small></div>${host ? "" : btn("logout", "", "exit")}</div></div></nav>`}
 <div class="stage"><div class="stripe between"><div class="row wrap"><h1>${titles[page]}</h1>${D.pilot ? tag("练习库", "warn") : tag("业务库", "blue")}<span id="model"></span></div><div class="tools">${btn("refresh", "", "refresh", "icon")}${actions}</div></div><div id="view"></div></div>`;
  paintModel();
  ({
    chat: renderChats,
    box: renderOrders,
    ticket: renderTickets,
    book: renderKB,
    board: renderBoard,
    gear: renderSettings,
  })[page]();
}
function kpis() {
  const items = [
    [
      "chat",
      "待回复会话",
      D.chats.filter(
        (c) => !["staff", "bot"].includes(c.lastrole) && c.state === "bot",
      ).length,
      "blue",
    ],
    [
      "staff",
      "人工处理中",
      D.chats.filter((c) => c.state === "human").length,
      "ok",
    ],
    [
      "ticket",
      "待办工单",
      D.tickets.filter((t) => t.state !== "closed").length,
      "warn",
    ],
    [
      "box",
      "在途订单",
      D.orders.filter((o) => o.total > o.signed).length,
      "blue",
    ],
  ];
  return `<div class="stats">${items.map(([k, l, n, c]) => `<div class="stat"><span class="box ${c}">${ic(k)}</span><div><small>${l}</small><b>${n}</b></div></div>`).join("")}</div>`;
}
function caseTag(c) {
  if (c.state === "human") return tag("人工中", "warn");
  if (["staff", "bot"].includes(c.lastrole)) return tag("已回复", "ok");
  return tag(c.lastrole === "draft" ? "待审核" : "待回复", "blue");
}
function cases() {
  const rows = D.chats.filter(
    (c) =>
      (filter === "all" ||
        (filter === "human"
          ? c.state === "human"
          : c.state === "bot" && !["staff", "bot"].includes(c.lastrole))) &&
      [c.code, c.question, c.customer]
        .join(" ")
        .toLowerCase()
        .includes(query.toLowerCase()),
  );
  $("#cases").innerHTML =
    rows
      .map(
        (c) =>
          `<button class="case ${chatId === c.id ? "selected" : ""}" data-action="case" data-v="${c.id}"><div class="between"><strong class="clip">${esc(c.code || "公开咨询 #" + c.id)}</strong>${caseTag(c)}</div><p class="clip">${esc(c.question || "等待客户提问")}</p><div class="between"><small>${c.channel === "portal" ? "客户入口" : "坐席录入"}</small><small>${fmt(c.updated)}</small></div></button>`,
      )
      .join("") || empty("暂无相关会话");
}
function renderChats() {
  $("#view").innerHTML =
    kpis() +
    `<div class="desk"><div class="panel"><div class="caseHead">${head("客户会话", tag(D.chats.length + " 条"))}</div><div class="pad caseTools"><div class="search">${ic("search")}<input id="query" placeholder="单号、客户或消息" value="${esc(query)}"></div><div class="tabs pull">${[
      ["all", "全部"],
      ["bot", "待回复"],
      ["human", "人工"],
    ]
      .map(([k, s]) => btn("filter", s, "", filter === k ? "picked" : "", k))
      .join("")}</div></div><div id="cases" class="caseList"></div></div>
 <div id="chat" class="panel"></div><div class="stack"><div class="panel" id="track"></div><div class="panel" id="refs"></div></div></div>`;
  cases();
  $("#query").oninput = (e) => {
    query = e.target.value;
    cases();
  };
  const c = thread;
  dirty = false;
  if (!c) {
    $("#chat").innerHTML =
      empty("新建咨询，或从订单签发客户链接") +
      `<div class="pad">${btn("new", "新建咨询", "plus", "primary")}</div>`;
    $("#track").innerHTML = empty("等待关联订单");
    $("#refs").innerHTML = empty("等待客户问题");
    return;
  }
  const last = c.messages.at(-1),
    draft = last?.role === "draft" ? last : null;
  const ref =
    c.messages.filter((m) => m.role === "draft" || m.role === "customer").at(-1)
      ?.meta || {};
  const t = c.tickets.find((t) => t.state !== "closed");
  const name = c.customer || "访客";
  $("#chat").innerHTML =
    `<div class="between hd wrap"><div class="row"><span class="avatar">${esc(name[0])}</span><div><h2>${esc(name)}</h2><small>${c.channel === "portal" ? "客户入口" : "坐席录入"} · ${c.code ? "已绑定订单" : "仅公开问答"}</small></div></div>
 ${c.state === "human" ? (t ? btn("ticketFocus", "工单 F" + String(t.id).padStart(5, "0"), "ticket", "tiny", t.id) : btn("back", "恢复助手", "refresh", "tiny")) : btn("handoff", "转人工", "staff", "tiny")}</div>
 <div class="conversation" id="history">${
   c.messages
     .filter((m) => m.role !== "draft")
     .map((m) =>
       m.role === "notice"
         ? `<div class="sys">${esc(m.body)}</div>`
         : `<div class="bubble ${m.role === "customer" ? "" : "right"}"><small>${m.role === "customer" ? "客户" : m.role === "bot" ? "事实卡" : "客服坐席"}　${fmt(m.created)}</small><div class="bubbletext">${esc(m.body)}</div></div>`,
     )
     .join("") || empty("等待客户输入")
 }</div>
 <div class="composer"><div class="between wrap"><div class="row blueText">${ic("spark")} ${draft?.meta.ai ? "AI 回复草稿" : draft ? "核验事实草稿" : "客服回复"}</div><div class="row">${btn("gen", "中文", "", draft?.meta.lang === "zh" ? "tiny picked" : "tiny", "zh")}${btn("gen", "EN", "", draft?.meta.lang === "en" ? "tiny picked" : "tiny", "en")}</div></div>
 <textarea rows="5" id="response" maxlength="4000" placeholder="输入回复，或点上方语言按钮生成草稿">${esc(draft?.body || "")}</textarea><div class="between wrap"><small id="review">${c.state === "human" ? "人工接管中 · 自动回复已暂停" : c.channel === "portal" ? "确认后客户可见" : "仅在内部留存"}</small>${btn("send", c.channel === "portal" ? "确认发送" : "确认并留档", "send", "primary")}</div>
 ${c.channel === "desk" ? '<div class="divider"></div>' + btn("follow", "录入客户追问", "plus", "tiny") : ""}</div>`;
  $("#response").oninput = () => (dirty = true);
  $("#history").scrollTop = $("#history").scrollHeight;
  renderTrack();
  $("#refs").innerHTML =
    head("知识依据", btn("page", "查资料", "book", "plain tiny", "book")) +
    `<div class="pad stack">${(ref.citations || []).map((a) => `<div><h3>${esc(a.title)} <small>v${esc(a.version)}</small></h3><p class="muted pull">${esc(a.excerpt.slice(0, 180))}</p><small>${esc(a.source)}</small></div>`).join("") || '<div class="muted">没有匹配引用，请以实际业务记录为准。</div>'}</div>`;
}
function renderTrack() {
  let s = shipment,
    el = $("#track");
  if (!el) return;
  if (!s) {
    el.innerHTML =
      head("订单信息") +
      empty(page === "box" ? "选择订单查看轨迹" : "未绑定订单，仅限公开问答");
    return;
  }
  const p = s.pieces[piece],
    e = p.events[0];
  el.innerHTML =
    head(
      "订单轨迹",
      tag(
        s.label,
        s.alerts.length ? "warn" : s.total === s.signed ? "ok" : "blue",
      ),
    ) +
    `<div class="pad">
 <div class="between"><span class="shiptitle">${esc(s.code)}</span>${btn("orderFocus", "详情", "arrow", "tiny plain", s.code)}</div>
 <div class="route pull"><div class="between"><b>${esc(s.origin)}</b><span class="routeLine">${ic(s.mode.includes("海") ? "ship" : "plane")}</span><b>${esc(s.destination)}</b></div><div class="between pull"><small>${esc(s.product)}</small><small>签收 ${s.signed} / ${s.total}</small></div></div>
 <div class="pieces">${s.pieces.map((x, i) => btn("piece", "包裹 " + x.name + " · " + x.label, "", piece === i ? "picked" : "", i)).join("")}</div>
 ${s.alerts.length ? `<div class="info warn">${esc(s.alerts.join(" · "))}</div>` : ""}
 <small>${esc(e.carrier)}　<span class="mono">${esc(e.ref)}</span></small>
 <div class="timeline ${p.events.length > 4 ? "long" : ""}">${p.events.map((x) => `<div class="step"><b>${esc(x.location)} · ${esc(x.label)}</b><small>${fmtScan(x.happened)}</small>${page === "box" ? `<small>${esc(x.stage)} / ${esc(x.source)} / ${esc(x.ref)}</small>` : ""}</div>`).join("")}</div>
 ${e.eta ? `<div class="info gray">原预计送达　${fmtScan(e.eta)}</div>` : ""}
 ${page === "box" ? `<div class="divider"></div><small>上次扫描距今 ${p.age} 小时　停滞阈值 ${s.threshold} 小时</small><div class="tools pull">${btn("invite", "客户入口", "link", "tint", s.code)}${btn("makeTicket", "建工单", "ticket", "", s.code)}${D.admin ? btn("threshold", "改时限", "", "tiny") : ""}${D.track && D.admin ? btn("provider", "17TRACK", "", "tiny", e.ref) : ""}</div>` : ""}</div>`;
}

function renderOrders() {
  $("#view").innerHTML =
    `<div class="split"><div class="panel">${head("运输清单", btn("invite", "访客咨询入口", "link", "tiny"))}<form class="tools pad" id="search"><input placeholder="输入完整订单号或任一段运单号" class="fill" required><button class="primary">${ic("search")}查件</button></form><div class="tablewrap"><table><thead><tr><th>订单 / 客户</th><th>线路</th><th>签收</th><th>状态</th><th>最新扫描</th></tr></thead><tbody>
 ${D.orders.map((o) => `<tr><td>${btn("orderFocus", o.code, "", "plain mono", o.code)}<br><small>　${esc(o.customer)}</small></td><td>${esc(o.origin + " → " + o.destination)}<br><small>${esc(o.product)}</small></td><td>${o.signed} / ${o.total}</td><td>${tag(o.alerts[0] || o.label, o.alerts.length ? "warn" : o.total === o.signed ? "ok" : "blue")}</td><td>${fmt(o.last)}</td></tr>`).join("")}</tbody></table></div>${!D.orders.length ? empty("暂无订单，请导入轨迹数据") : ""}<div class="pad muted">显示最近 ${D.orders.length} 票，点击订单号查看各段单号与完整时间轴。</div></div><div class="panel" id="track"></div></div>`;
  $("#search").onsubmit = (e) => {
    e.preventDefault();
    lookup(e.target.querySelector("input").value).catch(failure);
  };
  renderTrack();
}
async function lookup(ref) {
  const rev = ++renderId;
  const s = await call("lookup", { ref });
  if (rev !== renderId) return;
  goPage("box");
  shipment = s;
  pickCurrent();
  paint();
}
function renderTickets() {
  const rows = D.tickets.filter(
    (t) => !ticketFilter || t.state === ticketFilter,
  );
  $("#view").innerHTML =
    `<div class="split"><div class="panel">${head("工单队列", btn("detect", "扫描异常", "refresh", "tiny"))}<div class="pad filters">${Object.entries(
      { "": "全部", ...tt },
    )
      .map(([k, s]) =>
        btn(
          "tfilter",
          s,
          "",
          "tiny " + (ticketFilter === k ? "picked" : ""),
          k,
        ),
      )
      .join("")}</div>
 ${rows.map((t) => `<button class="listrow ${chosen === t.id ? "picked" : ""}" data-action="focusT" data-v="${t.id}"><div><h3>${tag("P" + t.priority, t.priority === 1 ? "bad" : "blue")}　${esc(t.category)}　${esc(t.code || "访客")}</h3><small>F${String(t.id).padStart(5, "0")} · ${esc(t.team)} · ${esc(t.owner || "未认领")}　${fmt(t.created)}</small></div><div>${tag(tt[t.state], t.state === "closed" ? "ok" : "warn")}${t.state !== "closed" && t.due * 1000 < Date.now() ? "<small>跟进超时</small>" : ""}</div></button>`).join("") || empty("暂无此类工单")}</div><div class="panel" id="detail"></div></div>`;
  const t = rows.find((t) => t.id === chosen) || rows[0];
  if (!t) {
    $("#detail").innerHTML = empty("选择工单查看详情");
    return;
  }
  chosen = t.id;
  call("ticket_detail", { id: chosen })
    .then((res) => {
      if (page !== "ticket" || chosen !== t.id) return;
      $("#detail").innerHTML =
        head(
          "工单 F" + String(t.id).padStart(5, "0"),
          tag(tt[t.state], "blue"),
        ) +
        `<div class="pad stack"><div class="between"><h2>${esc(t.category)}</h2>${t.code ? btn("orderFocus", t.code, "arrow", "tiny", t.code) : ""}</div>
 <div class="soft">${esc(t.team)} · ${esc(t.owner || "等待认领")}<br><small>${t.state === "closed" ? "已结案 " + fmt(t.updated) : "下次跟进 " + fmt(t.due)}</small></div>
 ${res.chats.map((a) => btn("openChat", "打开关联会话 #" + a.chat, "chat", "tiny", a.chat)).join("")}
 ${res.notes.map((n) => `<div class="notes"><small>${esc(n.actor)}　${fmt(n.created)}</small><p class="text">${esc(n.body)}</p></div>`).join("")}
 <textarea id="note" rows="3" placeholder="填写内部处理记录，结案时必填"></textarea>
 <div class="tools">${D.flow[t.state].map((state, i) => btn("process", state === "working" ? (t.state === "closed" ? "重开工单" : "接手处理") : state === "closed" ? "确认结案" : tt[state], "", i ? "" : "primary", state)).join("")}</div></div>`;
    })
    .catch(failure);
}
const ks = { published: "已发布", draft: "待审核", retired: "已下架" };
function renderKB() {
  const rows = docs || D.articles;
  $("#view").innerHTML =
    `<div class="split"><div class="panel">${head("物流资料", btn("showAll", "全部版本", "", "tiny"))}
 <form id="find" class="pad tools"><input name="query" class="fill" placeholder="搜索问题或关键词" required><input name="lane" style="width:120px" placeholder="目的地"><button class="primary">${ic("search")}有效检索</button></form>
 ${rows.map((a) => `<button data-action="article" data-v="${a.id}" class="listrow"><div><h3>${esc(a.title)}　<small style="display:inline">v${esc(a.version)}</small></h3><small>${a.scope === "internal" ? "仅内部" : "对客"} · ${esc(a.lane || "通用")} · ${esc(a.source)}</small></div>${tag(a.stop && a.stop < new Date().toISOString().slice(0, 10) ? "已过期" : ks[a.state], a.state === "published" ? "ok" : a.state === "draft" ? "warn" : "gray")}</button>`).join("") || empty("没有找到资料。仅已发布且有效的内容可参与检索。")}</div><div class="panel" id="detail">${empty("选择资料查看版本")}</div></div>`;
  $("#find").onsubmit = async (e) => {
    e.preventDefault();
    try {
      docs = await call("search", Object.fromEntries(new FormData(e.target)));
      renderKB();
    } catch (e) {
      failure(e);
    }
  };
  if (rows.length) article(rows[0].id).catch(failure);
}
let currentDoc;
async function article(id) {
  const a = await call("article", { id });
  if (page !== "book") return;
  currentDoc = a;
  $("#detail").innerHTML =
    head(
      "资料版本",
      tag(a.scope === "internal" ? "内部专用" : "对客资料", "blue"),
    ) +
    `<div class="pad stack"><h2 class="break">${esc(a.title)}　v${esc(a.version)}</h2><div class="muted">生效区间　${esc(a.start)} 至 ${esc(a.stop || "长期")}<br>来源　${esc(a.source)}<br>关键词　${esc(a.keywords || "未设")}<br>创建人　${esc(a.owner)}　审核人　${esc(a.reviewer || "—")}</div>
 <div class="text kbtext">${esc(a.content)}</div>${a.english ? `<div class="text kbtext secondary">${esc(a.english)}</div>` : ""}
 <div class="tools">${btn("editArticle", "另建版本", "plus", "tiny", id)}${D.admin && a.state === "draft" ? btn("publish", "审核发布", "check", "primary", "published") : ""}${D.admin && a.state !== "retired" ? btn("publish", "下架", "", "", "retired") : ""}${D.admin && a.state === "published" ? btn("syncNative", "归档到RiSen 知识库", "book", "tiny") : ""}</div></div>`;
}
function feed(events) {
  let counts = {};
  for (const e of events) {
    if (!counts[e.agent]) counts[e.agent] = {};
    let s = counts[e.agent];
    if (e.type.startsWith("agent.") && !s.state) s.state = e.type;
    if (e.task && !s.task) s.task = e.task;
  }
  return `<div class="feed">${Object.entries(counts)
    .map(
      ([k, s]) =>
        `<div class="surface"><div class="between"><b class="mono">${esc(k)}</b>${tag({ "agent.done": "已完成", "agent.start": "工作中", "agent.error": "异常", "agent.idle": "待命" }[s.state] || "待命", s.state === "agent.error" ? "bad" : "ok")}</div><h3 class="pull">${esc(s.task || "物流任务")}</h3></div>`,
    )
    .join("")}</div>
 <div class="panel">${head("实时任务记录", tag("每 3 秒更新", "ok"))}<div class="tablewrap"><table><thead><tr><th>序号</th><th>时间</th><th>岗位</th><th>动作</th><th>任务 / 工具</th></tr></thead><tbody>${events.map((e) => `<tr><td class="mono">${e.seq}</td><td>${fmt(e.ts)}</td><td class="mono">${esc(e.agent)}</td><td>${esc(e.type)}</td><td>${esc(e.task || e.tool || e.msg || "—")}</td></tr>`).join("")}</tbody></table></div>${!events.length ? empty("执行查件后会在这里显示任务") : ""}</div>`;
}
function renderBoard() {
  $("#view").innerHTML =
    `<div class="stack"><div class="info blue">${D.hq ? "可通过右上方打开本机 Agent HQ。" : "未检测到本机 Agent HQ，已启用列表视图。"} 这里只记录真实执行的工作步骤，所有岗位使用别名。任务完成不代表包裹已送达。</div><div id="feed" class="stack">${feed(D.events)}</div></div>`;
}
function renderSettings() {
  const list = [
    ["Qwen3 · 本机推理", ready ? "服务已连接" : "模型不可用", D.model, "model"],
    [
      "自动回复",
      "仅限已验证、普通在途查件。只发确定的事实卡。",
      D.auto,
      "auto",
    ],
    ["企业 TMS 回调", "POST /freight/hook/tms", D.tms],
    ["17TRACK 轨迹", "POST /freight/hook/17track", D.track],
    ["Agent HQ", "本机 3D 运行看板", D.hq],
  ];
  $("#view").innerHTML =
    `<div class="split"><div class="stack"><div class="panel">${head("服务与控制", tag(D.pilot ? "练习库 · 隔离环境" : "业务库", "blue"))}
 ${list.map(([l, x, y, k]) => `<div class="listrow row"><div><b>${l}</b><small>${x}</small></div><div class="row">${tag(y ? "启用" : "关闭", y ? "ok" : "gray")}${k && D.admin ? btn("toggle", y ? "关闭" : "开启", "", "tiny", k) : ""}</div></div>`).join("")}</div>
 <div class="panel">${head("客户链接与数据")}<div class="pad stack"><p>从订单详情签发一个仅限该票、15 分钟内可用一次的链接。访客入口只能咨询公开规则。客户登录后会话有效期为 2 小时。</p><div class="tools">${btn("invite", "访客入口", "link")}${D.admin ? btn("revoke", "撤销所有客户链接") : ""}${btn("template", "下载 CSV 模板", "box")}</div><p class="muted">${D.pilot ? "练习库使用虚构数据。真实业务请使用独立的业务库启动入口。" : "请先用脱敏数据核对映射。对外开放客户门户前需配置域名、TLS 和访问控制。"}</p></div></div></div>
 <div class="panel">${head("操作审计")}<div class="tablewrap"><table><thead><tr><th>时间</th><th>操作人</th><th>动作</th><th>对象</th></tr></thead><tbody>${D.audit.map((a) => `<tr><td>${fmt(a.created)}</td><td>${esc(a.actor)}</td><td>${esc(a.action)}</td><td>${esc(a.object)}</td></tr>`).join("")}</tbody></table>${!D.admin ? empty("需要管理员权限") : ""}</div></div></div>`;
}

// The original Octop plugin sandbox blocks window.confirm.
function approve(question) {
  return new Promise((resolve) => {
    const box = document.createElement("dialog");
    box.innerHTML =
      head("确认操作") +
      '<form method="dialog" class="stack"><p>' +
      esc(question) +
      '</p><div class="formend"><button value="no" autofocus>取消</button><button class="primary" value="yes">确认</button></div></form>';
    box.addEventListener(
      "close",
      () => {
        const ok = box.returnValue === "yes";
        box.remove();
        resolve(ok);
      },
      { once: true },
    );
    (host ? root : document.body).append(box);
    box.showModal();
  });
}
function form(title, html, label, handler) {
  dlg.innerHTML =
    head(title, btn("close", "", "close", "icon")) +
    `<form class="stack">${html}<p class="error"></p><div class="formend">${btn("close", "取消")}<button class="primary" type="submit">${label}</button></div></form>`;
  if (!dlg.open) dlg.showModal();
  dlg.querySelector("form").onsubmit = async (e) => {
    e.preventDefault();
    const sub = e.submitter;
    if (sub?.disabled) return;
    if (sub) {
      sub.disabled = true;
      sub.textContent = "正在处理…";
    }
    try {
      const data = Object.fromEntries(new FormData(e.target));
      const result = await handler(data);
      if (result === false) return;
      // Keep the modal over the old controls until their replacement is ready.
      try {
        await refresh();
      } catch {
        dlg.close();
        show("已提交，页面刷新失败。请刷新核对结果，避免重复提交。");
        return;
      }
      dlg.close();
      if (typeof result === "string") show(result);
    } catch (err) {
      failure(err);
    } finally {
      if (sub) {
        sub.disabled = false;
        sub.textContent = label;
      }
    }
  };
}
async function gen(lang) {
  if (!thread) return;
  const id = thread.id;
  if (dirty && !(await approve("重新生成会覆盖尚未提交的内容，继续吗？")))
    return;
  const review = $("#review");
  if (review)
    review.innerHTML = '<span class="loading">正在核对轨迹与资料…</span>';
  A("[data-action=gen], [data-action=send]").forEach(
    (b) => (b.disabled = true),
  );
  try {
    const r = await call("draft", { chat: id, lang });
    if (r.stale) show("会话或资料已变化，请重新生成");
  } finally {
    if (page === "chat" && chatId === id) await refresh();
  }
}
function template() {
  const text =
    D.labels.join(",") +
    "\r\n" +
    "EX-1001,CUST-01,深圳,柏林,德国专线,空运,72,A,DE123456,DHL,尾程,sorting,柏林,2026-10-01T12:00:00+02:00,承运商,EV-0001,\r\n";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(
    new Blob(["\ufeff" + text], { type: "text/csv;charset=utf-8" }),
  );
  a.download = "轨迹导入模板.csv";
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1500);
}
const uuid = () => crypto.randomUUID();
async function act(k, v, el) {
  if (
    [
      "case",
      "page",
      "new",
      "refresh",
      "orderFocus",
      "openChat",
      "ticketFocus",
      "native",
      "follow",
      "logout",
    ].includes(k) &&
    dirty
  ) {
    if (!(await approve("离开会丢失未提交的修改，继续吗？"))) return;
    dirty = false;
  }
  if (k === "close") {
    dlg.close();
    return;
  }
  if (k === "native") {
    linkNative("/");
    return;
  }
  if (k === "logout") {
    if (embed) {
      linkNative("/");
      return;
    }
    sessionStorage.removeItem("auth_token");
    localStorage.removeItem("auth_token");
    login();
    return;
  }
  if (k === "refresh") {
    await refresh();
    ready = (await api("/freight/health")).ready;
    paintModel();
    return;
  }
  if (k === "page") {
    goPage(v);
    docs = null;
    if (page === "box" && D.orders.length && !shipment)
      return lookup(D.orders[0].code);
    return refresh();
  }
  if (k === "filter") {
    filter = v;
    A("[data-action=filter]").forEach((b) =>
      b.classList.toggle("picked", b.dataset.v === filter),
    );
    cases();
    return;
  }
  if (k === "case" || k === "openChat") {
    goPage("chat");
    chatId = Number(v);
    return refresh();
  }
  if (k === "orderFocus") return lookup(v);
  if (k === "piece") {
    piece = Number(v);
    renderTrack();
    return;
  }
  if (k === "gen") return gen(v);
  if (k === "new" || k === "follow") {
    const nonce = uuid();
    form(
      k === "new" ? "新建坐席咨询" : "录入客户追问",
      (k === "new"
        ? input("ref", "完整订单号或运单号", "留空时仅查询公开规则", "", "")
        : "") +
        ta("body", "客户问题", "", 4) +
        '<div class="info blue">只在本机留档，输入前请确认订单归属。需客户直接参与时，从订单详情创建客户入口。</div>',
      "生成回复",
      async (d) => {
        const result = await call("ask", {
          ...d,
          nonce,
          chat: k === "follow" ? chatId : null,
        });
        goPage("chat");
        chatId = result.chat;
        query = "";
        filter = "all";
        return result.ticket
          ? "已转交人工队列"
          : result.manual
            ? "已追加到人工会话"
            : "已录入问题";
      },
    );
    return;
  }
  if (k === "send") {
    const text = $("#response").value.trim();
    if (!text) return show("请先填写回复");
    await call("send", { body: text, chat: chatId, revision: thread.revision });
    show(thread.channel === "desk" ? "已在内部留存" : "已回复到客户会话");
    return refresh();
  }
  if (k === "handoff" || k === "makeTicket") {
    const cats = Object.fromEntries(
      Object.entries(D.teams).map(([cat, team]) => [cat, cat + " · " + team]),
    );
    form(
      k === "handoff" ? "转交人工" : "创建异常工单",
      select(
        "category",
        "问题及负责部门",
        cats,
        shipment?.alerts[0] || "人工咨询",
      ) +
        ta("note", "内部备注", "", "3", "") +
        '<p class="muted">同一订单、同一问题会复用在办工单。人工接管后暂停自动回复。</p>',
      "确认交接",
      async (d) => {
        const r = await call(k === "handoff" ? "handoff" : "ticket", {
          ...d,
          code: v,
          chat: chatId,
        });
        return "已登记工单 F" + String(r.ticket).padStart(5, "0");
      },
    );
    return;
  }
  if (k === "back") {
    await call("back", { chat: chatId });
    show("已恢复助手");
    return refresh();
  }
  if (k === "detect") {
    const r = await call("detect");
    show("扫描完成，新增 " + r.new + " 张工单");
    return refresh();
  }
  if (k === "tfilter") {
    ticketFilter = v;
    renderTickets();
    return;
  }
  if (k === "focusT" || k === "ticketFocus") {
    goPage("ticket");
    chosen = Number(v);
    ticketFilter = "";
    return refresh();
  }
  if (k === "process") {
    await call("process", { id: chosen, state: v, note: $("#note").value });
    ticketFilter = "";
    return refresh();
  }
  if (k === "threshold") {
    form(
      "修改停滞时限",
      input(
        "hours",
        "无新扫描时触发工单的小时数",
        "",
        shipment.threshold,
        'type="number" min="1" max="8760" required',
      ),
      "保存",
      async (d) => {
        await call("threshold", { code: shipment.code, ...d });
        shipment = await call("lookup", { ref: shipment.code });
      },
    );
    return;
  }
  if (k === "template") {
    template();
    return;
  }
  if (k === "import") {
    form(
      "导入轨迹",
      `<div class="between"><small>UTF-8 CSV · 每行一条事件 · 最多 3,000 行</small>${btn("template", "下载示例模板", "box", "tiny")}</div><input type="file" name="data" required accept=".csv,.json"><div class="info warn">模板包含一条虚构示例，请替换后导入。时间必须带时区。相同事件会被忽略，归属冲突时整批不写入。</div><small>支持状态　${Object.entries(
        D.states,
      )
        .filter(([k]) => !["pending", "conflict"].includes(k))
        .map(([k, a]) => k + " " + a[0])
        .join(" · ")}</small>`,
      "校验并导入",
      async (d) => {
        if (d.data.size > 4000000) throw Error("文件超过 4 MB");
        let s = await d.data.text();
        const r = await call(
          "ingest",
          d.data.name.toLowerCase().endsWith(".json")
            ? { rows: JSON.parse(s) }
            : { csv: s },
        );
        shipment = null;
        return (
          "新增 " +
          r.added +
          " 条，忽略重复 " +
          r.duplicates +
          " 条，新增工单 " +
          r.tickets +
          " 张"
        );
      },
    );
    return;
  }
  if (k === "invite") {
    form(
      v ? "签发单票查询链接" : "创建公开问答链接",
      `<div class="info blue">${v ? "只允许查看 " + esc(v) + " 的对客轨迹。" : "此链接不允许查看订单。"}链接 15 分钟内有效，只可使用一次。本机部署仅适合本机试用。</div>` +
        (v
          ? '<label class="check"><input type="checkbox" required>已确认当前客户有权查询该订单</label>'
          : ""),
      "生成链接",
      async () => {
        const r = await call("invite", { code: v, verified: !!v });
        dlg.innerHTML =
          head("客户专属入口", btn("close", "", "close", "icon")) +
          `<div class="pad stack"><input readonly value="${esc(r.link)}" id="share"><small>仅交给已核验的客户。打开后此链接失效。</small><div class="tools">${btn("copyLink", "复制链接", "link")}<a class="btn primary" href="${esc(r.link)}" target="_blank" rel="noopener noreferrer">本机打开客户页 ↗</a></div></div>`;
        return false;
      },
    );
    return;
  }
  if (k === "copyLink") {
    try {
      await navigator.clipboard.writeText($("#share").value);
      el.textContent = "已复制";
    } catch {
      $("#share").select();
      el.textContent = "已选中，请按 Ctrl+C";
    }
    return;
  }
  if (k === "revoke") {
    if (!(await approve("确认撤销所有未使用链接和已建立的客户会话吗？")))
      return;
    await call("revoke");
    show("客户链接与会话已撤销");
    return refresh();
  }
  if (k === "provider") {
    form(
      "17TRACK · " + v,
      select("action", "服务商操作", {
        gettrackinfo: "读取已注册快照",
        register: "注册跟踪",
      }) +
        '<div class="info warn">将向 17TRACK 提交该运单号，可能产生费用。仅在获得公司授权后操作。</div>',
      "提交",
      async (d) => {
        const r = await call("provider", { ...d, ref: v });
        shipment = await call("lookup", { ref: shipment.code });
        return r.registered
          ? "已注册"
          : "更新 " + r.added + " 条，需核实 " + r.ignored + " 条";
      },
    );
    return;
  }
  if (k === "article") return article(v);
  if (k === "showAll") {
    docs = null;
    renderKB();
    return;
  }
  if (k === "editArticle") {
    const a = v ? currentDoc : {};
    form(
      v ? "创建资料新版本" : "录入知识资料",
      `<div class="grid2">${input("title", "资料名称", "例如 德国专线操作说明", a.title)}${input("version", "版本", "例如 1.0", v ? "" : "1.0")}${select("scope", "可见范围", { internal: "仅内部", public: "可对客引用" }, a.scope)}${input("lane", "适用目的地", "留空为通用", a.lane, "")}${input("start", "生效日", "", new Date().toISOString().slice(0, 10), 'type="date" required')}${input("stop", "有效期至", "", "", 'type="date"')}</div>${input("source", "来源与章节", "文件名 / 章节或页码", a.source)}${input("keywords", "关键词", "空格分隔，中英文均可", a.keywords, "")}
    <label>导入文字版 PDF、DOCX、TXT、MD 或 CSV<input type="file" id="file" accept=".pdf,.docx,.txt,.md,.csv"></label>
    ${ta("content", "正文（提取后请复核）", a.content, 5)}${ta("english", "英文说明（可选）", a.english, 2, "")}`,
      "保存草稿",
      async (d) => {
        await call("save", d);
        docs = null;
        return "已保存，审核发布后可检索";
      },
    );
    $("#file").onchange = async (e) => {
      try {
        const file = e.target.files[0];
        if (!file) return;
        if (file.size > 5000000) throw Error("附件最多 5 MB");
        const reader = new FileReader();
        const b = await new Promise((resolve, reject) => {
          reader.onload = () => resolve(reader.result.split(",")[1]);
          reader.onerror = reject;
          reader.readAsDataURL(file);
        });
        const out = await call("extract", { name: file.name, encoded: b });
        const f = dlg.querySelector("form");
        f.elements.content.value = out.text;
        f.elements.source.value = file.name;
        if (!f.elements.title.value)
          f.elements.title.value = file.name.split(".")[0];
      } catch (err) {
        failure(err);
      }
    };
    return;
  }
  if (k === "publish") {
    form(
      v === "published" ? "审核并发布" : "下架资料",
      `<div class="info warn">${esc(currentDoc.title)} · v${esc(currentDoc.version)}<br>${v === "published" ? "确认内容与适用范围已核实。同名、同范围的旧版本将自动下架。" : "下架后不再用于物流检索。已归档的副本需到RiSen 知识库单独处理。"}</div>`,
      "确认",
      async () => {
        await call("publish", { id: currentDoc.id, state: v });
        docs = null;
      },
    );
    return;
  }
  if (k === "syncNative") {
    const caps = await api("/knowledge-bases/capability");
    if (!caps.usable) {
      show("请先在RiSen 启用知识库并配置嵌入模型");
      return;
    }
    const bases = await api("/knowledge-bases");
    if (!bases.length) return show("请先在RiSen 知识库中建立目标库");
    const a = currentDoc;
    form(
      "归档资料副本",
      select(
        "kb",
        "目标知识库",
        Object.fromEntries(bases.map((b) => [b.id, b.name])),
      ) +
        '<div class="info warn">归档为独立副本，请核实目标库可见性。后续下架和版本变化不会同步。</div>',
      "归档",
      async (d) => {
        await api(
          "/knowledge-bases/" + encodeURIComponent(d.kb) + "/documents/text",
          {
            name: a.title + "-" + a.version + ".md",
            format: "md",
            content: [a.title, a.version, a.source, a.content, a.english].join(
              "\n\n",
            ),
          },
        );
        return "已提交RiSen 知识库索引";
      },
    );
    return;
  }
  if (k === "openHQ") {
    const r = await call("board");
    dlg.innerHTML =
      head("Agent HQ · 只读大屏", btn("close", "", "close", "icon")) +
      `<div class="pad stack"><p>使用当前工作台产生的脱敏事件。大屏的内置初始值不用于考核或结算。</p><a class="primary btn" href="${esc(r.link)}" target="_blank" rel="noopener noreferrer">打开实时 3D 视图 ↗</a></div>`;
    dlg.showModal();
    return;
  }
  if (k === "toggle") {
    if (
      v === "auto" &&
      !D.auto &&
      !(await approve(
        "仅在已验证的客户门户自动回复普通在途事实卡。确认启用吗？",
      ))
    )
      return;
    await call("settings", { key: v, value: !D[v] });
    return refresh();
  }
}
root.addEventListener("click", async (e) => {
  const b = e.target.closest("[data-action]");
  if (!b || b.disabled) return;
  b.disabled = true;
  try {
    await act(b.dataset.action, b.dataset.v, b);
  } catch (err) {
    failure(err);
  } finally {
    b.disabled = false;
  }
}, { signal });
const pollTimer = setInterval(async () => {
  if (
    disposed ||
    !D ||
    dlg.open ||
    document.hidden ||
    polling ||
    root.querySelector("button[data-action]:disabled")
  )
    return;
  polling = true;
  try {
    if (page === "board") {
      const data = await api("/freight/events");
      if ($("#feed")) $("#feed").innerHTML = feed(data);
    } else if (page === "chat") {
      const chats = await api("/freight/chats");
      if (page !== "chat" || !D) return;
      const next = chats.find((c) => c.id === chatId);
      if (next && thread && next.revision !== thread.revision) {
        if (dirty) {
          $("#review").textContent = "会话已更新，请刷新核对";
        } else await refresh();
      } else if (JSON.stringify(D.chats) !== JSON.stringify(chats)) {
        if (!thread) await refresh();
        else {
          D.chats = chats;
          cases();
          if ($(".stats")) $(".stats").outerHTML = kpis();
        }
      }
    }
  } catch (err) {
    if (D) show("同步中断，请刷新");
  } finally {
    polling = false;
  }
}, 3200);
const unsubscribe = host ? host.subscribeContext((ctx) => {
  const next = pageFromContext(ctx);
  if (disposed || page === next) return;
  page=next;
  docs=null;
  dirty=false;
  if (dlg.open) dlg.close();
  if (D) refresh().catch(failure);
}) : null;
if (hostSidebar) window.addEventListener("risen:before-freight-navigation", (event) => {
  if (dirty && !window.confirm("离开会丢失未提交的修改，继续吗？")) event.preventDefault();
  else dirty = false;
}, {signal});
init().catch((e) => {
  if (disposed) return;
  if (!D && !embed) login();
  if (!D && embed)
    app.innerHTML = empty("工作台加载失败，请确认已启动物流扩展并授予权限");
  failure(e);
});

return () => {
  disposed = true;
  listener.abort();
  if (unsubscribe) unsubscribe();
  clearTimeout(timer);
  clearInterval(pollTimer);
  for (const entry of pending.values()) {
    clearTimeout(entry.timer);
    entry.reject(new Error("工作台已关闭"));
  }
  pending.clear();
  for (const dialog of root.querySelectorAll("dialog[open]")) dialog.close();
};
}
