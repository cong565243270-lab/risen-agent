"use strict";
const $ = (s) => document.querySelector(s);
const esc = (s) =>
  String(s ?? "").replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
let token = sessionStorage.getItem("freight_portal"),
  busy = false,
  latest = "",
  nonce,
  orderVersion = "",
  readVersion = 0;
async function call(op, params = {}) {
  const r = await fetch("/freight/customer", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "X-Freight-Session": token || "",
    },
    body: JSON.stringify({ op, ...params }),
  });
  const data = await r.json();
  if (!r.ok) {
    if (r.status === 401) {
      token = null;
      sessionStorage.removeItem("freight_portal");
      $("#order").innerHTML = "";
      $("#history").textContent = "";
      $("#state").textContent = "会话已失效";
      $("#human").disabled = $("#post").disabled = true;
    }
    throw Error(data.message || "无法连接，请联系坐席获取新链接");
  }
  return data;
}
function err(e) {
  $("#msg").textContent = e.message;
}
async function read() {
  if (!token) return;
  const request = ++readVersion;
  const d = await call("read");
  if (request !== readVersion || !token) return;
  const s = d.shipment;
  $("#type").textContent =
    (d.pilot ? "练习库 · " : "") + (s ? "已验证订单" : "访客问答");
  $("#state").textContent =
    d.state === "human" ? "人工队列 / Agent" : "客户咨询 / Support";
  $("#human").disabled = d.state === "human";
  $("#post").disabled = busy;
  const version = JSON.stringify(s) || "guest";
  if (orderVersion !== version) {
    const open = Array.from(
      document.querySelectorAll("#order details"),
      (x) => x.open,
    );
    orderVersion = version;
    $("#order").innerHTML = s
      ? `<div class="panel"> <div class="between hd"><h2>${esc(s.code)}</h2><span class="status blue">${esc(s.label)} · ${s.signed}/${s.total}</span></div><div class="pad stack">${s.pieces.map((p) => `<details><summary style="cursor:pointer">${esc(p.name + " · " + p.label)}　<small>${esc(p.events[0]?.location || "等待核实")}</small></summary><div class="timeline long">${p.events.map((e) => `<div class="step">${esc(e.location + " · " + e.label)}<small>${esc(e.happened.replace("T", " ") + " / " + e.source)}</small></div>`).join("")}</div></details>`).join("")}</div></div>`
      : '<div class="info blue">当前会话只提供公开服务说明。查询订单请先联系坐席验证身份。</div>';
    document
      .querySelectorAll("#order details")
      .forEach((el, i) => (el.open = !!open[i]));
  }
  const history =
    d.messages
      .map(
        (m) =>
          `<div class="bubble ${m.role === "customer" ? "right" : ""}"><small>${m.role === "customer" ? "我 / Me" : m.role === "staff" ? "客服 / Agent" : m.role === "bot" ? "订单助手 / Assistant" : "系统 / System"}</small><div class="bubbletext">${esc(m.body)}</div></div>`,
      )
      .join("") ||
    '<p class="muted">您好，请输入问题。我们的客服将在核实后回复您。<br>Welcome! Send us a question and our team will review it.</p>';
  if (latest !== history) {
    $("#history").innerHTML = history;
    $("#history").scrollTop = $("#history").scrollHeight;
    latest = history;
  }
}
$("#body").oninput = () => (nonce = null);
$("#form").onsubmit = async (e) => {
  e.preventDefault();
  if (!token || busy || !$("#body").value.trim()) return;
  busy = true;
  $("#post").disabled = true;
  $("#body").disabled = true;
  nonce = nonce || crypto.randomUUID();
  $("#msg").textContent = "正在提交…";
  try {
    await call("ask", { body: $("#body").value, nonce });
    nonce = null;
    $("#body").value = "";
    $("#msg").textContent = "已提交，请在此等待回复。 / Sent.";
  } catch (e) {
    err(e);
  } finally {
    busy = false;
    $("#body").disabled = false;
    $("#post").disabled = !token;
    await read().catch(err);
  }
};
$("#human").onclick = async () => {
  try {
    $("#human").disabled = true;
    await call("handoff");
    await read();
  } catch (e) {
    err(e);
  }
};
async function start() {
  if (location.hash) {
    const ticket = location.hash.slice(1);
    history.replaceState(null, "", location.pathname);
    token = null;
    sessionStorage.removeItem("freight_portal");
    token = (await call("connect", { ticket })).token;
    sessionStorage.setItem("freight_portal", token);
  }
  if (!token) throw Error("请向客服获取新的单次链接。");
  await read();
  setInterval(() => {
    if (token && !document.hidden) read().catch(err);
  }, 3000);
}
start().catch(err);
