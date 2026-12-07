/* 聊天室前端逻辑：轮询热消息、发送、在线列表、历史消息分页。 */
(function () {
  "use strict";

  const cfg = window.CHAT_CONFIG;
  const $ = (id) => document.getElementById(id);
  const state = {
    lastKey: "",
    historyBefore: null,
    historyHasMore: true,
    historyLoading: false,
    historyLoaded: false,
  };

  async function api(url, options) {
    const opts = Object.assign({ headers: { "Content-Type": "application/json" } }, options || {});
    const resp = await fetch(url, opts);
    if (resp.status === 401) {
      window.location.href = "/login";
      throw new Error("未登录");
    }
    let data = null;
    try {
      data = await resp.json();
    } catch (e) {
      data = null;
    }
    return { resp, data };
  }

  function setDegraded(flag) {
    $("degraded-banner").classList.toggle("hidden", !flag);
  }

  function formatTime(value) {
    if (!value) return "";
    // 后端格式：2026-12-07 10:00:00.123，只显示时分秒
    return value.length >= 19 ? value.slice(11, 19) : value;
  }

  function messageElement(msg, isHistory) {
    if (isHistory) {
      const item = document.createElement("div");
      item.className = "history-item";
      const head = document.createElement("div");
      head.className = "history-head";
      const nick = document.createElement("strong");
      nick.textContent = msg.nickname;
      const time = document.createElement("span");
      time.textContent = msg.sent_at;
      head.appendChild(nick);
      head.appendChild(time);
      const body = document.createElement("div");
      body.className = "history-body";
      body.textContent = msg.content;
      item.appendChild(head);
      item.appendChild(body);
      return item;
    }

    const wrap = document.createElement("div");
    wrap.className = "message" + (msg.nickname === cfg.nickname ? " self" : "");

    const avatar = document.createElement("div");
    avatar.className = "avatar";
    avatar.textContent = (msg.nickname || "?").slice(0, 1).toUpperCase();

    const body = document.createElement("div");
    body.className = "bubble-wrap";

    const head = document.createElement("div");
    head.className = "bubble-head";
    const nick = document.createElement("span");
    nick.textContent = msg.nickname + (msg.nickname === cfg.nickname ? "（我）" : "");
    const time = document.createElement("span");
    time.textContent = formatTime(msg.sent_at);
    head.appendChild(nick);
    head.appendChild(time);

    const bubble = document.createElement("div");
    bubble.className = "bubble";
    bubble.textContent = msg.content;

    body.appendChild(head);
    body.appendChild(bubble);
    wrap.appendChild(avatar);
    wrap.appendChild(body);
    return wrap;
  }

  function isNearBottom(el) {
    return el.scrollHeight - el.scrollTop - el.clientHeight < 60;
  }

  function renderMessages(messages) {
    const box = $("messages");
    const stick = isNearBottom(box);
    box.innerHTML = "";
    if (!messages.length) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "还没有消息，发一条打个招呼吧。";
      box.appendChild(empty);
      return;
    }
    // 接口返回“新 -> 旧”，页面按时间正序展示
    messages.slice().reverse().forEach((msg) => box.appendChild(messageElement(msg, false)));
    if (stick) box.scrollTop = box.scrollHeight;
  }

  function renderOnline(users, count) {
    $("online-count").textContent = count;
    const list = $("online-list");
    list.innerHTML = "";
    (users || []).forEach((name) => {
      const li = document.createElement("li");
      const dot = document.createElement("span");
      dot.className = "dot";
      const label = document.createElement("span");
      label.textContent = name + (name === cfg.nickname ? "（我）" : "");
      li.appendChild(dot);
      li.appendChild(label);
      list.appendChild(li);
    });
    if (!users || !users.length) {
      const li = document.createElement("li");
      li.textContent = "暂无在线用户";
      list.appendChild(li);
    }
  }

  async function refresh() {
    try {
      const { data } = await api("/api/messages");
      if (!data || !data.ok) return;
      setDegraded(data.degraded);
      renderOnline(data.online_users, data.online_count);
      const key = JSON.stringify(data.messages.map((m) => m.idem_key));
      if (key !== state.lastKey) {
        state.lastKey = key;
        renderMessages(data.messages);
      }
    } catch (e) {
      /* 轮询失败时不打扰用户，下一轮再试 */
    }
  }

  function showSendTip(text, isError) {
    const tip = $("send-tip");
    tip.textContent = text || "";
    tip.style.color = isError ? "#d93025" : "#147a4a";
    if (text) {
      window.clearTimeout(showSendTip.timer);
      showSendTip.timer = window.setTimeout(() => (tip.textContent = ""), 4000);
    }
  }

  async function sendMessage(event) {
    event.preventDefault();
    const input = $("message-input");
    const content = input.value.trim();
    if (!content) return;
    const button = $("send-form").querySelector("button");
    button.disabled = true;
    try {
      const { resp, data } = await api("/api/send", {
        method: "POST",
        body: JSON.stringify({ content: content }),
      });
      if (resp.ok && data && data.ok) {
        input.value = "";
        $("char-count").textContent = "0/" + cfg.messageMax;
        setDegraded(data.degraded);
        showSendTip("", false);
        await refresh();
      } else {
        const msg = (data && data.error) || "发送失败";
        showSendTip(msg, true);
        if (resp.status === 429 && data && data.retry_after) {
          showSendTip("重复内容被拒绝，请 " + data.retry_after + " 秒后再试", true);
        }
      }
    } catch (e) {
      showSendTip("网络异常，发送失败", true);
    } finally {
      button.disabled = false;
      input.focus();
    }
  }

  async function loadHistory(reset) {
    if (state.historyLoading) return;
    state.historyLoading = true;
    const list = $("history-list");
    const tip = $("history-tip");
    const more = $("load-more-history");
    if (reset) {
      state.historyBefore = null;
      state.historyHasMore = true;
      list.innerHTML = "";
      tip.textContent = "加载中…";
    }
    try {
      let url = "/api/history";
      if (state.historyBefore) url += "?before_id=" + state.historyBefore;
      const { data } = await api(url);
      if (!data || !data.ok) {
        tip.textContent = (data && data.error) || "历史消息加载失败";
        return;
      }
      (data.items || []).forEach((msg) => list.appendChild(messageElement(msg, true)));
      state.historyBefore = data.next_before_id;
      state.historyHasMore = data.has_more;
      more.disabled = !data.has_more;
      if (!list.children.length) {
        tip.textContent = "暂无历史消息";
      } else {
        tip.textContent = data.has_more ? "" : "已经到最早的消息了";
      }
    } catch (e) {
      tip.textContent = "网络异常，请稍后再试";
    } finally {
      state.historyLoading = false;
    }
  }

  function bindEvents() {
    $("send-form").addEventListener("submit", sendMessage);
    $("message-input").addEventListener("input", function () {
      $("char-count").textContent = this.value.length + "/" + cfg.messageMax;
    });
    $("open-history").addEventListener("click", function () {
      $("history-modal").classList.remove("hidden");
      if (!state.historyLoaded) {
        state.historyLoaded = true;
        loadHistory(true);
      }
    });
    $("close-history").addEventListener("click", function () {
      $("history-modal").classList.add("hidden");
    });
    $("load-more-history").addEventListener("click", function () {
      if (state.historyHasMore) loadHistory(false);
    });
    document.addEventListener("visibilitychange", function () {
      if (!document.hidden) refresh();
    });
  }

  bindEvents();
  refresh();
  window.setInterval(refresh, 3000);
})();
