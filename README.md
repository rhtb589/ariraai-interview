# Nookwell Home Care

A local support website for refunds, returns, cancellations and late deliveries. These instructions use macOS Terminal with zsh.

## Start on this Mac

If the server is already running, open [Nookwell Home Care](http://127.0.0.1:3000). Otherwise, run the following in Terminal.

```zsh
cd "$HOME/Documents/ChatGPT/ai chabot asistant"
if [ -f .venv/bin/activate ]; then source .venv/bin/activate; fi
npm start
```

Wait for **Order support ready**, then open [http://127.0.0.1:3000](http://127.0.0.1:3000). Keep Terminal open while using the website. Press **Control+C** in that terminal to stop the server. If you activated a virtual environment, run `deactivate` when finished.

## What belongs in Git

Commit the application code, tests, `README.md`, `.gitignore`, dependency manifests, `package-lock.json`, `inbox.schema.json`, `template.csv`, the blank `.env.example` and the synthetic `examples/customers.json`. Keep both examples free of real credentials and customer information.

The [ignore rules](.gitignore) keep these files local.

| Local files | How to restore them after cloning |
| --- | --- |
| `.env` and private keys | Create `.env` from `.env.example` and supply your own key. |
| `data/`, including customer records, the policy and SQLite history | Restore the inputs and any existing database from a secure backup. |
| `output/`, Excel workbooks and `results.csv` | The next archive update rebuilds the exports from SQLite. |
| `node_modules`, the archive runtime link and Python environments | Follow the setup steps below. |
| Caches, logs and local test reports | Tools recreate them when needed. |

Before committing, review the files Git can see and the changes already staged.

```zsh
git status --short --untracked-files=all
git diff --cached --name-only
git ls-files --cached --ignored --exclude-standard
```

The last command should print nothing. Ignore rules leave local files in place and do not affect files Git already tracks. If a private file is tracked, use `git rm --cached -- "path/to/file"` to stop tracking it while retaining the local copy. Rotate any exposed key. Removing a file from the index leaves earlier commits unchanged.

## First-time setup

Skip this section if the project is already configured. Run all commands from the project root in the same terminal. The project uses Node.js 24 or newer, npm, Python 3.12 and the local Codex spreadsheet runtime. The archive uses Unix file locking.

### 1. Check prerequisites and install dependencies

```zsh
node --version
npm --version
python3 --version
npm ci
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

Activate the virtual environment in each new terminal so the server can find Pydantic.

### 2. Configure Gemini

```zsh
if [ ! -f .env ]; then cp .env.example .env; fi
chmod 600 .env
nano .env
```

Both startup commands read the project’s .env file directly. Set `GEMINI_API_KEY` to your key. The optional `GEMINI_MODEL` defaults to `gemini-3.5-flash-lite`. In nano, press **Control+O**, **Enter**, then **Control+X**. Restart the server after changing these settings. Gemini needs internet access. Never commit or share the key.

### 3. Check local data and Excel support

These private inputs are excluded from Git. On a fresh checkout, create the directories and copy the original files from your secure backup into the paths below.

```zsh
mkdir -p data output
ls data/01_Orders.csv data/02_Products.csv data/03_Support_Policy.md
```

Restore `data/support.sqlite3` before starting if you want to retain existing history. A new installation creates an empty database on its first archive write. The inbox importer also needs `data/customers.json`.

The website saves each exchange to Excel. This requires the Codex runtime even for interactive chats. Check the runtime and create the project link if absent.

```zsh
runtime="$HOME/.cache/codex-runtimes/codex-primary-runtime/dependencies/node"
ls "$runtime/bin/node" "$runtime/node_modules/@oai/artifact-tool/package.json"
if [ ! -e archive/node_modules ] && [ ! -L archive/node_modules ]; then
  ln -s "$runtime/node_modules" archive/node_modules
fi
"$runtime/bin/node" --input-type=module -e "import {createRequire} from 'node:module'; console.log(createRequire(process.cwd() + '/archive/build.mjs').resolve('@oai/artifact-tool'))"
```

If the runtime files are missing, restore the Codex spreadsheet runtime on this Mac before starting. The project’s `npm ci` does not install it.

### 4. Test and launch

```zsh
npm test
npm start
```

The offline tests check validation and policy decisions. They do not call Gemini or verify Excel writes. For a full check, ask a support question on the website and look for the new rows in `output/Nookwell.xlsx`. This saves the test exchange in the archive.

## Troubleshooting

- **Port already in use** — Open the existing server first. To use another port, run `PORT=3001 npm start` and open [http://127.0.0.1:3001](http://127.0.0.1:3001).
- **Python cannot import Pydantic** — Run `source .venv/bin/activate` and `python3 -m pip install -r requirements.txt` before restarting.
- **The site loads but replies fail** — Check the Gemini key, network access, private input files and spreadsheet runtime. The server can start before these dependencies are checked.
- **Policy version error** — Restore the original Nookwell v3 Markdown file. Its exact contents are checked against the policy implementation.

## Import an inbox

From the project root with the Python environment active, run `npm run inbox` for `data/customers.json` or `npm run inbox -- "/path/to/04_Customer_Chats.json"` for another file. This updates the same archive as the website.

Use the exact JSON object in examples/customers.json as the input format for data/customers.json. See inbox.schema.json for required fields. Email and WhatsApp chats support customer and agent messages. Only customer messages enter classification. Photo descriptions in brackets count as attachment markers. Use one entry per template ID. The order number comes from message text and verification compares from_contact with the order email. Eligibility uses the local received_at date. Original transcripts remain in the local archive.

Run npm run inbox to merge imported chats. Website questions and replies append to the Messages sheet in output/Nookwell.xlsx. Each evaluated answer adds a decision to the same workbook and output/results.csv. Menu prompts appear only in Messages. SQLite is authoritative. Manual changes to exports are overwritten on refresh. Files contain private information. Keep data, output and .env local.

## Decision process

LangGraph screens messages. Gemini extracts structured intent and item facts from supported questions with the product catalog. Separate order and contact fields stay local. Messages may contain personal information, so redact sensitive details before import. Python checks order identity, line items, stock and Nookwell policy v3. Pydantic validates facts and all eight output fields. Policy changes require updating the rules and checksum in records.py.

The local prototype compares contact values without authenticating the sender. Verify sender ownership before deploying. Website photo uploads are unavailable. Photo evidence requires separate review. All actions are proposed for staff review. No money, orders, courier requests or escalations are processed automatically. An escalated refund amount is proposed only.

Each successful inbox run also refreshes data/support.sqlite3 and output/Nookwell.xlsx using the local Codex spreadsheet runtime. Chat identity uses company, chat ID and timestamp. Reimporting identical conversations preserves one transcript and refreshes the proposed decision. New messages can be appended. Changed identities or conflicting text are rejected. The archive also records website sessions. Keep both files private.
