# 🚀 Deploy Dhanvantari to GitHub Pages (100% free)

The site is fully self-contained — just static files. Two options:

---

## Option A — Upload on GitHub.com (easiest, ~3 minutes, no token)

1. **Create account** (if needed): https://github.com/signup — free.
2. **New repository**: click **+** (top right) → **New repository**
   - Repository name: `dhanvantari`
   - Choose **Public**
   - Tick **Add a README file**
   - → **Create repository**
3. **Enable Pages first**: **Settings** → left menu **Pages**
   - Source: **Deploy from a branch**
   - Branch: **main**, folder: **/ (root)** → **Save**
4. **Upload the files**: go back to the repo root → **Add file** → **Upload files**
   - Drag these from the workspace (or use the zip provided):
     - `index.html`
     - `css/` (folder)
     - `js/` (folder)
     - `tests/` (folder)
     - `scripts/` (folder)
     - `README.md`
     - `package.json`
     - `DEPLOY.md`
   - → **Commit changes**
5. **Done!** Your site is live at:
   **https://YOUR-USERNAME.github.io/dhanvantari/**
   (first load takes 1–3 minutes)

---

## Option B — Let the agent push it (needs a one-time token)

1. GitHub → **Settings** → **Developer settings** → **Personal access tokens** → **Tokens (classic)** → **Generate new token**
2. Tick only: **repo** (full control of private repositories — for a public repo, `public_repo` is enough)
3. Send the agent: your **username** + the **token** (it will be used once, never saved)
4. The agent creates the repo, pushes everything, and enables Pages.

---

### ✅ What goes in the repo
| Include | Exclude |
|---|---|
| index.html, css/, js/ (the live site) | node_modules/ |
| tests/ (129 automated asserts — great portfolio signal) | video/ (123 MB workfiles, not needed at runtime) |
| scripts/ (asset-pipeline scripts) | uploads/ (design reference screenshots) |
| README.md (34-row build log), package.json, DEPLOY.md | audio/, _build, _film_video.mp4 |

### 💡 Tips
- The repo README shows the whole 34-step build history — recruiters love this.
- After Pages is live, add the URL to your résumé: **"Live site: https://YOUR-USERNAME.github.io/dhanvantari/"**
- Any future change = re-upload the changed file (or re-push).
