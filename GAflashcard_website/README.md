# GAflashcard — 100% Automated Daily Bank & SSC Current Affairs Website (Gemini API)

A zero-cost, 100% automated static website powered by **GitHub Pages**, **GitHub Actions**, and the **free-tier Gemini API**.

## One-Time Setup on GitHub (Free)

1. **Create a Public GitHub Repository**
   - Create a new **public** repo on GitHub (e.g., `gaflashcard`).
   - Unzip `GAflashcard_website.zip` and upload all files & folders (including the hidden `.github/workflows/` folder and `.nojekyll`) to the root of your repo.

2. **Add Your Gemini API Key to GitHub Secrets**
   - Go to **Settings → Secrets and variables → Actions → New repository secret**.
   - Name: `GEMINI_API_KEY`
   - Secret: paste your `AIza...` Gemini API key and click **Add secret**.

3. **Enable GitHub Pages**
   - Go to **Settings → Pages**.
   - Under **Build and deployment → Branch**, select `main` and `/ (root)`, then click **Save**.
   - Your site goes live at `https://<your-username>.github.io/<repo-name>/`.

4. **Run Your First Live Fetch**
   - Go to the **Actions** tab → select **Daily Bank & SSC News Update** → click **Run workflow**.
   - Within ~30 seconds, today's real Gemini-curated flashcards will appear on your live website!

## Rename Anytime in 1 Line
Edit `"siteName"` inside `config.json` to change the website header, browser title, footer, and all future monthly PDFs.
