const copy = document.querySelector("#copy");

if (copy) {
  const body = document.querySelector("#prompt");
  const feedback = document.querySelector("#feedback");
  let clearFeedback;
  let previousMessage = "";
  async function copyPrompt() {
    let message;
    try {
      await navigator.clipboard.writeText(body.textContent);
      message = "已复制";
    } catch {
      const selection = window.getSelection();
      const range = document.createRange();
      range.selectNodeContents(body);
      selection.removeAllRanges();
      selection.addRange(range);
      message = "已选中正文，请使用系统复制。";
    }
    if (message === previousMessage) message += "\u00a0";
    previousMessage = message;
    feedback.textContent = message;
    clearTimeout(clearFeedback);
    clearFeedback = setTimeout(() => { feedback.textContent = ""; }, 3500);
  }
  if ("CommandEvent" in window) {
    body.addEventListener("command", event => {
      if (event.command === "--copy") copyPrompt();
    });
  } else {
    copy.addEventListener("click", copyPrompt);
  }
}

const results = document.querySelector("#results");
if (results) {
  const params = new URLSearchParams(location.search);
  const query = (params.get("q") || "").trim();
  const summary = document.querySelector("#summary");
  document.querySelector("#q").value = query;
  if (query) {
    search().catch(() => { summary.textContent = "搜索索引加载失败，请刷新重试。"; });
  }

  async function search() {
    summary.textContent = "正在搜索…";
    const index = await import("/pagefind/pagefind.js");
    const { results: matches } = await index.search(query);
    if (!matches.length) {
      summary.textContent = "没有找到匹配的提示词，试试其他关键词。";
      return;
    }
    const pageSize = 12;
    const total = Math.ceil(matches.length / pageSize);
    const requested = Number.parseInt(params.get("page"), 10) || 1;
    const number = Math.max(1, Math.min(requested, total));
    const start = (number - 1) * pageSize;
    const items = await Promise.all(matches.slice(start, start + pageSize).map(hit => hit.data()));
    const template = document.querySelector("#result");
    for (const item of items) {
      const tile = template.content.firstElementChild.cloneNode(true);
      tile.href = item.url;
      tile.querySelector("h2").textContent = item.meta.title;
      tile.querySelector(".author").textContent = item.meta.author || "";
      tile.querySelector(".kind").textContent = item.meta.kind || "";
      tile.querySelector(".excerpt").textContent = item.excerpt.replace(/<\/?mark>/gi, "");
      results.append(tile);
    }
    summary.textContent = `找到 ${matches.length.toLocaleString("zh-CN")} 条提示词`;
    if (total > 1) {
      const nav = document.querySelector("#search-pages");
      const link = (n, title) => {
        if (n < 1 || n > total) return document.createElement("span");
        const a = document.createElement("a");
        a.href = "/search/?" + new URLSearchParams({ q: query, page: String(n) });
        a.textContent = title;
        return a;
      };
      const position = document.createElement("span");
      position.textContent = `第 ${number} / ${total} 页`;
      nav.append(link(number - 1, "上一页"), position, link(number + 1, "下一页"));
    }
  }
}
