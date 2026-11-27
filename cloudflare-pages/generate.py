"""Build the read-only prompt library from the checked-out repository."""

import csv
import hashlib
import os
import re
import shutil
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from html import escape
from pathlib import Path
from urllib.parse import quote


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
SITE = "https://prompts.catou.se"
REPO = "https://github.com/catouse/prompts.chat"
PAGE_SIZE = 24
TYPES = {"TEXT": "文本", "STRUCTURED": "结构化", "IMAGE": "图像", "VIDEO": "视频", "AUDIO": "音频"}


@dataclass
class Prompt:
    title: str
    body: str
    author: str
    kind: str
    url: str
    preview: str


def read_prompts():
    csv.field_size_limit(32 * 1024 * 1024)
    prompts = []
    paths = Counter()
    with (ROOT / "prompts.csv").open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if not {"act", "prompt"}.issubset(reader.fieldnames or []):
            raise ValueError("prompts.csv must contain act and prompt columns")
        for row in reader:
            title = row["act"].strip()
            body = row["prompt"]
            if not title or not body.strip():
                continue
            author = (row.get("contributor") or "").strip()
            kind = (row.get("type") or "TEXT").strip().upper() or "TEXT"
            stem = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:55].rstrip("-")
            digest = hashlib.sha256(f"{title}\0{author}".encode()).hexdigest()[:12]
            key = f"{stem}-{digest}" if stem else digest
            paths[key] += 1
            suffix = f"-{paths[key]}" if paths[key] > 1 else ""
            snippet = " ".join(body.split())
            preview = snippet[:175].rstrip() + "…" if len(snippet) > 175 else snippet
            prompts.append(Prompt(title, body, author, kind, f"/p/{key}{suffix}/", preview))
    if not prompts:
        raise ValueError("No prompts to publish")
    return prompts


def author_label(author):
    return " · ".join("@" + part.strip().lstrip("@") for part in author.split(",") if part.strip())


def kind_name(kind):
    return TYPES.get(kind, kind)


def card(url="", title="", preview="", author="", kind=""):
    return f'''<a class="card" href="{escape(url)}">
<span class="kind">{escape(kind)}</span><h2 dir="auto">{escape(title)}</h2>
<p class="excerpt" dir="auto">{escape(preview)}</p><span class="author" dir="auto">{escape(author)}</span></a>'''


SEARCH = '''<form class="search" role="search" action="/search/" method="get">
<label class="sr-only" for="q">搜索提示词标题、作者或正文</label>
<input id="q" type="search" name="q" placeholder="搜索提示词标题、作者或正文" required>
<button>搜索</button></form>'''


def page(title, url, content, description, *, script=False, noindex=False):
    commit = escape(os.environ.get("CF_PAGES_COMMIT_SHA", ""))
    return f'''<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{escape(title)} · prompts.chat</title><meta name="description" content="{escape(description)}">
<meta name="source-commit" content="{commit}"><link rel="canonical" href="{SITE}{escape(url)}">
{'<meta name="robots" content="noindex,follow">' if noindex else ''}
<link rel="icon" href="/assets/logo.svg" type="image/svg+xml"><link rel="stylesheet" href="/assets/site.css">
{'<script type="module" src="/assets/site.js"></script>' if script else ''}</head><body>
<a class="skip" href="#main">跳到主要内容</a>
<header class="topbar"><div class="wrap bar"><a class="brand" href="/"><img src="/assets/logo.svg" alt="" width="29" height="34">prompts.chat</a>
<a class="repo" href="{REPO}">GitHub 仓库 <span aria-hidden="true">↗</span></a></div></header>
<main id="main" class="wrap">{content}</main></body></html>'''


def pagination(base, number, total):
    if total < 2:
        return ""
    def link(n, label):
        url = base if n == 1 else f"{base}page/{n}/"
        return f'<a href="{escape(url)}">{label}</a>'
    prev = link(number - 1, "上一页") if number > 1 else '<span></span>'
    nxt = link(number + 1, "下一页") if number < total else '<span></span>'
    return f'<nav class="pager" aria-label="分页">{prev}<span>第 {number} / {total} 页</span>{nxt}</nav>'


def listing(output, groups, kind, items):
    base = groups[kind][0]
    links = []
    for group, (url, rows) in groups.items():
        active = ' aria-current="page"' if group == kind else ""
        label = kind_name(group) if group else "全部"
        links.append(f'<a href="{escape(url)}"{active}>{escape(label)} <small>{len(rows):,}</small></a>')
    nav = '<nav class="types" aria-label="提示词类型">' + "".join(links) + '</nav>'
    pages = (len(items) + PAGE_SIZE - 1) // PAGE_SIZE
    for index in range(pages):
        number = index + 1
        url = base if number == 1 else f"{base}page/{number}/"
        cards = "".join(card(p.url, p.title, p.preview, author_label(p.author), kind_name(p.kind))
                        for p in items[index * PAGE_SIZE:(index + 1) * PAGE_SIZE])
        title = f"{kind_name(kind)}提示词" if kind else "提示词库"
        meta_title = f"{title} · 第 {number} 页" if number > 1 else title
        content = (f'<div class="intro"><h1>{escape(title)}</h1>{SEARCH}</div>{nav}'
                   f'<div class="grid">{cards}</div>{pagination(base, number, pages)}')
        write(output, url, page(meta_title, url, content, f"浏览、搜索和复制 {len(items):,} 条提示词。"))


def detail(prompt):
    author = escape(author_label(prompt.author))
    kind = escape(kind_name(prompt.kind))
    return f'''<div class="reading"><a class="back" href="/">← 提示词库</a>
<article data-pagefind-body><div class="details-meta"><span class="kind" data-pagefind-meta="kind">{kind}</span>
<span class="author" dir="auto" data-pagefind-meta="author">{author}</span></div>
<h1 dir="auto" data-pagefind-weight="8">{escape(prompt.title)}</h1>
<div class="copy-tools" data-pagefind-ignore>
<button type="button" id="copy" command="--copy" commandfor="prompt">复制提示词</button><span id="feedback" role="status"></span></div>
<pre id="prompt" dir="auto"><span>{escape(prompt.body)}</span></pre></article></div>'''


def write(output, url, html):
    path = output / url.strip("/") / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(html, encoding="utf-8")


def main(output):
    prompts = read_prompts()
    (output / "assets").mkdir(parents=True, exist_ok=True)
    for filename in ("site.css", "site.js"):
        shutil.copyfile(HERE / filename, output / "assets" / filename)
    shutil.copyfile(ROOT / "public/logo.svg", output / "assets/logo.svg")
    by_kind = defaultdict(list)
    for prompt in prompts:
        by_kind[prompt.kind].append(prompt)
        write(output, prompt.url, page(prompt.title, prompt.url, detail(prompt), prompt.preview, script=True))
    groups = {"": ("/", prompts)}
    for kind in sorted(by_kind, key=lambda k: -len(by_kind[k])):
        groups[kind] = (f"/type/{quote(kind.lower(), safe='')}/", by_kind[kind])
    for kind, (_, items) in groups.items():
        listing(output, groups, kind, items)
    search = (f'<div class="intro"><h1>搜索提示词</h1>{SEARCH}</div>'
              '<p id="summary" role="status"></p><noscript>全文搜索需要启用 JavaScript。<a href="/">浏览全部提示词</a></noscript>'
              f'<div class="grid" id="results"></div><template id="result">{card()}</template>'
              '<nav class="pager" id="search-pages" aria-label="搜索结果分页"></nav>')
    write(output, "/search/", page("搜索提示词", "/search/", search, "搜索提示词标题、作者或正文。", script=True, noindex=True))
    missing = '<div class="intro"><h1>找不到这个页面</h1><a class="back" href="/">返回提示词库</a></div>'
    (output / "404.html").write_text(page("页面不存在", "/404.html", missing, "", noindex=True), encoding="utf-8")
    print(f"Generated {len(prompts):,} prompt pages")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
