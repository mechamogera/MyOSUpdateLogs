---
title: サイト内検索
permalink: /search.html
---
<div id="search" lang="ja" data-index="{{ '/search.json' | relative_url }}">
  <h1>サイト内検索</h1>
  <p id="hint">タイトルと本文を検索します。空白で区切ると、すべての語を含む記事に絞り込めます。Icebox の記事も対象です。</p>
  <label for="query">キーワード</label>
  <input id="query" type="search" placeholder="例　対話 違和感" aria-describedby="hint" autocomplete="off" spellcheck="false" maxlength="160">
  <label for="kind">記事の種別</label>
  <select id="kind">
    <option value="">すべて</option>
    <option>Raw</option>
    <option>Insight</option>
    <option>Update</option>
    <option>理論</option>
  </select>
  <p id="status" role="status">検索データを読み込んでいます…</p>
  <button id="retry" hidden>再読み込み</button>
  <div id="results"></div>
  <noscript>検索には JavaScript を有効にしてください。</noscript>
</div>
<style>
  #search { overflow-wrap: anywhere; }
  #search input, #search select, #search button {
    box-sizing: border-box; font: inherit; min-height: 44px; padding: 8px;
    background: white; color: #24292f; border: 1px solid #687584; border-radius: 5px;
  }
  #search input { display: block; width: 100%; margin: 4px 0 14px; }
  #search select { margin-left: 8px; }
  #search article { border-top: 1px solid #c5cbd2; padding: 16px 0; }
  #search h2 { font-size: 1.2em; background: none; margin: 4px 0; padding: 0; }
  #search article p { margin: 6px 0; }
  #search mark { background: #ffe790; color: #231c00; }
</style>
<script defer src="{{ '/assets/js/search.js' | relative_url }}"></script>
