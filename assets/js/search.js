(() => {
  "use strict";
  const root = document.querySelector("#search");
  const query = root.querySelector("#query");
  const kind = root.querySelector("#kind");
  const status = root.querySelector("#status");
  const results = root.querySelector("#results");
  const retry = root.querySelector("#retry");
  const segments = new Intl.Segmenter("ja", { granularity: "grapheme" });
  const fold = text => text.normalize("NFKC").toLowerCase();
  const entities = { amp: "&", lt: "<", gt: ">", quot: '"', apos: "'", nbsp: " " };
  const plain = text => text.replace(/&(amp|lt|gt|quot|apos|nbsp);/g, (_, key) => entities[key])
    .replace(/\s+/gu, " ").trim();
  let articles;
  let timer;

  // Map normalized offsets back to complete original graphemes only for hits.
  function ranges(text, normalized, words) {
    const hits = words.map(word => [normalized.indexOf(word), word.length])
      .filter(([start]) => start >= 0).sort((a, b) => a[0] - b[0]);
    if (!hits.length) return [];
    const last = Math.max(...hits.map(([start, length]) => start + length));
    const mapped = [];
    let offset = 0;
    for (const { segment, index } of segments.segment(text)) {
      const next = offset + fold(segment).length;
      for (const [start, length] of hits) {
        if (start >= next || start + length <= offset) continue;
        const prev = mapped.at(-1);
        if (prev && prev.end >= index) prev.end = index + segment.length;
        else mapped.push({ start: index, end: index + segment.length });
        break;
      }
      offset = next;
      if (offset >= last) break;
    }
    return mapped;
  }

  function highlight(node, text, hits, from = 0, to = text.length) {
    if (from) node.append("…");
    let cursor = from;
    for (const { start, end } of hits) {
      if (start < from || end > to) continue;
      const mark = document.createElement("mark");
      mark.textContent = text.slice(start, end);
      node.append(text.slice(cursor, start), mark);
      cursor = end;
    }
    node.append(text.slice(cursor, to));
    if (to < text.length) node.append("…");
  }

  function render(item, words) {
    const card = document.createElement("article");
    const meta = document.createElement("div");
    meta.textContent = item.type + " ・ " + (item.date || "日付不明");
    const heading = document.createElement("h2");
    const link = document.createElement("a");
    link.href = item.url;
    highlight(link, item.title, ranges(item.title, item.key, words));
    heading.append(link);
    card.append(meta, heading);
    const hits = ranges(item.content, item.body, words);
    const parts = segments.segment(item.content);
    let until = -1;
    let count = 0;
    for (const hit of hits.length ? hits : [{ start: 0, end: 70 }]) {
      if (hit.end <= until) continue;
      const from = parts.containing(Math.max(0, hit.start - 70))?.index ?? 0;
      until = parts.containing(hit.end + 70)?.index ?? item.content.length;
      const p = document.createElement("p");
      highlight(p, item.content, hits, from, until);
      card.append(p);
      if (++count === 3) break;
    }
    results.append(card);
  }

  function search() {
    if (!articles) return;
    results.replaceChildren();
    const words = [...new Set(fold(query.value).split(/\s+/u).filter(Boolean))];
    if (!words.length) {
      status.textContent = "キーワードを入力してください。";
      return;
    }
    const matches = articles.filter(item => (!kind.value || kind.value === item.type)
      && words.every(word => item.key.includes(word) || item.body.includes(word)));
    const score = item => words.filter(word => item.key.includes(word)).length;
    matches.sort((a, b) => score(b) - score(a) || b.date.localeCompare(a.date));
    status.textContent = matches.length ? "検索結果 " + matches.length + " 件" : "検索結果 0 件。別のキーワードをお試しください。";
    for (const item of matches) render(item, words);
  }

  async function load() {
    retry.hidden = true;
    status.textContent = "検索データを読み込んでいます…";
    try {
      const response = await fetch(root.dataset.index, { mode: "same-origin" });
      if (!response.ok) throw new Error();
      const data = await response.json();
      articles = data.map(item => {
        const url = new URL(item.url, location.href);
        if (url.origin !== location.origin || !/^https?:$/.test(url.protocol)) throw new Error();
        const title = plain(item.title);
        const content = plain(item.content);
        return { ...item, url: url.href, title, content, key: fold(title), body: fold(content) };
      });
    } catch {
      status.textContent = "検索データを読み込めませんでした。";
      retry.hidden = false;
      return;
    }
    search();
  }

  query.addEventListener("input", event => {
    clearTimeout(timer);
    if (!event.isComposing) timer = setTimeout(search, 180);
  });
  query.addEventListener("compositionend", search);
  kind.addEventListener("change", search);
  retry.addEventListener("click", load);
  load();
})();
