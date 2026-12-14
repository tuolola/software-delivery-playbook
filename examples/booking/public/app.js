"use strict";

const element = id => document.getElementById(id);
const form = element("choose");
const submit = form.querySelector("button");
const receipt = element("receipt");
const cancelButton = element("cancel");
const retryButton = element("retry");
const message = element("message");
const heading = element("heading");
let current = null;
let pending = null;
let busy = false;

/**
 * 只在收到服务端结果后更新界面。超时表示状态未知，此处不重放写入。
 * @param {string} path 站内 API 路径。
 * @param {object} [payload] 省略时执行查询。
 * @returns {Promise<object>} 已解析的业务结果。
 * @throws {Error} 请求失败、超时或业务冲突时由调用方重新查询。
 */
async function request(path, payload) {
  const control = new AbortController();
  const timer = setTimeout(() => control.abort(), 6000);
  try {
    const options = payload ? {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload)
    } : {};
    const response = await fetch(path, { ...options, signal: control.signal, cache: "no-store" });
    const body = await response.json();
    if (!response.ok) throw new Error(body.error);
    return body;
  } finally {
    clearTimeout(timer);
  }
}

function slotOption(slot) {
  const label = document.createElement("label");
  const radio = document.createElement("input");
  radio.type = "radio";
  radio.name = "slot";
  radio.value = slot.code;
  radio.required = true;
  radio.disabled = slot.free <= 0;
  label.append(radio);
  const seats = slot.free > 0 ? `余 ${slot.free} 位` : "已约满";
  for (const [name, value] of [["day", slot.title], ["time", slot.time], ["free", seats]]) {
    const part = document.createElement("span");
    part.className = name;
    part.textContent = value;
    label.append(part);
  }
  return label;
}

function render(state) {
  current = state.mine;
  form.hidden = Boolean(current);
  receipt.hidden = !current;
  retryButton.hidden = true;
  if (current) {
    const slot = state.slots.find(item => item.code === current.slot);
    element("chosen").textContent = `${slot.title}　${slot.time}`;
    heading.textContent = "预约成功";
    pending = null;
    return;
  }
  heading.textContent = "选择体验时段";
  element("slots").replaceChildren(...state.slots.map(slotOption));
  submit.disabled = true;
  if (state.slots.every(slot => slot.free <= 0)) {
    message.textContent = "本周时段已约满，可稍后刷新查看余位。";
    retryButton.hidden = false;
  }
}

/**
 * 所有写操作都以回读收尾。断线时隐藏可能过期的操作入口，保留同一次请求的键。
 * @param {string} [path] 有值时先执行一次写入，再回读。
 * @param {object} [payload] 对应的时段和请求键，或待取消的预约号。
 * @param {boolean} [focus] 用户触发时将焦点移到新的页面状态。
 */
async function refresh(path, payload, focus = true) {
  if (busy) return;
  busy = true;
  element("options").disabled = submit.disabled = cancelButton.disabled = retryButton.disabled = true;
  message.textContent = "正在核对预约…";
  let notice = "";
  try {
    if (path) {
      try {
        const result = await request(path, payload);
        pending = null;
        if (!result.active) notice = "这次预约已取消。";
      } catch (error) {
        const reasons = {
          full: "刚刚约满了，请换一个时段。", already_booked: "当前会话已有预约。",
          session: "会话已失效，无法找回原会话的预约，请勿重复下单。",
          key_mismatch: "请求与原时段不符，已停止本次操作。",
          not_found: "无法取消该预约，已刷新当前记录。"
        };
        notice = reasons[error.message] || "网络中断，已重新查询。请以当前预约记录为准。";
      }
    }
    const state = await request("/api/state");
    message.textContent = notice;
    render(state);
    if (focus) heading.focus();
  } catch {
    form.hidden = receipt.hidden = true;
    heading.textContent = "预约状态待确认";
    message.textContent = "暂时无法核实结果。请恢复连接后先查询，避免重复预约。";
    retryButton.hidden = false;
    retryButton.disabled = false;
    if (focus) retryButton.focus();
  } finally {
    element("options").disabled = cancelButton.disabled = retryButton.disabled = false;
    busy = false;
  }
}

form.addEventListener("change", () => {
  submit.disabled = busy || !form.querySelector("input:checked");
});
form.addEventListener("submit", event => {
  event.preventDefault();
  const slot = new FormData(form).get("slot");
  if (busy || !slot || current) return;
  if (pending?.slot !== slot) pending = { slot, key: crypto.randomUUID().replaceAll("-", "") };
  refresh("/api/book", pending);
});
cancelButton.addEventListener("click", () => {
  if (current) refresh("/api/cancel", { id: current.id });
});
retryButton.addEventListener("click", () => refresh());
refresh(null, null, false);
