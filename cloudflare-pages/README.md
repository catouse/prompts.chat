# prompts.catou.se

Cloudflare Pages publishes [prompts.catou.se](https://prompts.catou.se/) from the production branch's `prompts.csv` on every push to `main`.
The site serves static HTML and indexes the prompt text with Pagefind at build time.

| Pages setting | Value |
| --- | --- |
| Production branch | `main` |
| Root directory | Repository root |
| Build output | `dist` |
| Environment variable | `SKIP_DEPENDENCY_INSTALL=true` |

The Pages build command loads this directory from the deployment branch when it is absent from the checked-out revision.

```sh
(test -f cloudflare-pages/build.sh || (git fetch -q --depth=1 https://github.com/catouse/prompts.chat.git cloudflare-pages && git checkout FETCH_HEAD -- cloudflare-pages)) && sh cloudflare-pages/build.sh
```

To build locally from this branch, run `sh cloudflare-pages/build.sh` from the repository root. Python 3 and npm are required.
