# CoolCode catalogue for Claude Code

By Jeffrey Dyer

Ask Claude Code which CoolCode tools cover a topic, how to open them and where to find the code. This local [Model Context Protocol](https://modelcontextprotocol.io/) server reads the [public catalogue](https://coolcode.ca/api/). Try the browser preview first if you just want to look up a tool.

## Set up once

Install Git, Node.js 22.13 or newer with npm (Node 24 recommended) and [Claude Code](https://code.claude.com/docs/en/mcp). Use the same environment for all four commands (`git`, `node`, `npm`, `claude`). In a folder you intend to keep, use Bash on Linux, macOS or WSL, or PowerShell on Windows.

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/jsdyer/jsdyer.github.io.git coolcode-mcp
git -C coolcode-mcp sparse-checkout set services/catalogue-mcp
cd coolcode-mcp/services/catalogue-mcp
npm ci --ignore-scripts
npm run verify
```

If you already have the full repository, go to `services/catalogue-mcp` and run the two npm commands. Verification starts the server, checks its three tools against the live index, looks up ATIP Records Explorer and exits. Check your internet connection and the [JSON index](https://coolcode.ca/api/v1/tools.json) if the verification fails.

Register the server from that same folder. User scope makes it available in your Claude Code projects on this computer. Keep the checkout in place because the command saves its absolute path.

```sh
claude mcp add --transport stdio --scope user coolcode -- node "$PWD/server.mjs"
claude mcp get coolcode
```

If the status says **Not checked (folder not trusted)**, switch to a project you already trust in Claude Code and run `claude mcp get coolcode` there. User scope lets you keep the server in its own folder. You do not need to trust a new checkout just to check the connection.

For one project only, copy the absolute path to `server.mjs`, go to the desired project and use `--scope local` with that absolute path in place of `"$PWD/server.mjs"`. Start a new Claude Code session and check `/mcp`. Claude Code launches the process for you.

> Use CoolCode to find browser tools for Canadian ATIP requests. Which one lets me look up released records and request copies? Include links to the tool and its code.

## What the server can do

| Tool | Input | Result |
| --- | --- | --- |
| `list_categories` | `{}` | Category IDs, titles, counts and the catalogue total |
| `search_tools` | `{"query":"ATIP","access":"browser","limit":3}` | Matching summaries with total, offset and nextOffset |
| `get_tool` | `{"id":"atip"}` | One full directory record with tags, description, destination and code link |

Search requires every word to appear somewhere in the ID, title, description or tags. It ignores case and accents. Use up to 160 characters. Optional filters accept a category ID and an access type of `browser` or `install`. The default limit is 8 results and the maximum is 20. Pass the returned `nextOffset` as `offset` to continue until it is null.

The directory lists tools. It does not run them, read Admin, provide traffic figures or redistribute underlying datasets. Follow each tool's source notes for coverage and reuse terms.

## Try WebMCP in the browser

Open [Try WebMCP](https://coolcode.ca/api/#webmcp) and choose **Run search**. Select an ATIP result to call `get_tool`, then expand **See the request and response**. Choose **List categories** to see how the directory is organised. The result shows which interface ran the call.

- **WebMCP ready** means the tab has registered all three tools with the browser. The buttons discover and call them through `document.modelContext`. You can also use a compatible browser assistant while the tab is open.
- **Local preview** runs the same read-only examples in JavaScript. To try Chrome’s experimental interface, enable `chrome://flags/#enable-webmcp-testing` if available, relaunch and return to the page. See [Chrome’s WebMCP guide](https://developer.chrome.com/docs/ai/webmcp).

To test an agent call manually, open **DevTools → Application → WebMCP**. Pick **search_tools** from **Available Tools**, enter `ATIP` for `query` and choose **Run tool**. The result appears in **Invoked Tools** and on the page. A prompt to try with a WebMCP-capable assistant is “Use search_tools for weather archive. Get the first match with get_tool and give me its source code link.”

The page works independently of the Claude Code installation. Both interfaces use [the same search function](search.mjs) and public index. The page downloads the index once per load, displays the latest call in memory and sends no search terms, counter events or results to CoolCode. A connected assistant can see the inputs and results. Following a destination link is a separate visit.

## Privacy and operation

Claude Code communicates with the local process over standard input and output. No listening port, VPS, GitHub token or CoolCode key is needed. The first lookup downloads the same public HTTPS index for every query. The host sees a normal request for that file. Each process caches the validated index in memory for 15 minutes and refreshes on demand. If a refresh fails, retry later.

The server processes searches locally, keeps no search log and never sends keywords or tool IDs to CoolCode. Claude receives your question and the returned entries. Your Claude Code settings govern that conversation. The server does not accept arbitrary URLs or file paths.

On networks that require an HTTPS proxy, run verification and Claude Code with your usual Node proxy settings. With `NODE_USE_ENV_PROXY=1` on a supported Node release, the live verification client passes the HTTPS proxy, bypass list and extra CA certificate settings to its local server process. Keep these settings out of the repository.

## Update or remove

The catalogue refreshes with each site publication. To update the server software, review the changes and run these commands inside this checkout's `services/catalogue-mcp` folder, then restart Claude Code.

```sh
git pull --ff-only
npm ci --ignore-scripts
npm test
npm run verify
```

To unregister a user installation, run `claude mcp remove --scope user coolcode`. For a local installation run the same command with `--scope local` in that project.

## Maintain and publish

In a full site checkout, edit the catalogue in `data/tools.json` and `data/categories.json` following [the site lifecycle](../../docs/tool-lifecycle.md). The builder generates the [index](https://coolcode.ca/api/v1/tools.json), [individual records](https://coolcode.ca/api/v1/tools/atip.json) and [JSON Schema](https://coolcode.ca/api/v1/schema.json) from public fields only. Keep the published version compatible with existing clients. Test from the repository root.

```sh
python3 scripts/check_integration.py
python3 scripts/build.py
python3 scripts/check_integration.py --built
cd services/catalogue-mcp
npm ci --ignore-scripts
npm test
npm run verify -- --built
```

The `--built` option reads the fixed local build at `dist/api/v1/tools.json`. The builder publishes only the dependency-free `search.mjs` helper from this directory. Keep the [WebMCP declarations](../../api/webmcp.mjs) and [local server](server.mjs) aligned. The [Pages workflow](../../.github/workflows/pages.yml) tests the API explorer and browser calls and publishes the site from main. Commit the sources and lockfile only. After deployment, try the browser examples above and run `npm run verify` here against the live API. GitHub distributes the pilot source directly. No npm publication or separate server deployment is needed.
