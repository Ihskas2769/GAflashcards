const state = {
  config: {
    siteName: "GAflashcard",
    tagline: "Daily Short Current Affairs & Monthly Capsules for Bank & SSC Aspirants",
    footerNote: "100% Automated Daily Current Affairs for IBPS, SBI, RBI & SSC Exams",
    categories: []
  },
  index: { daily_dates: [], monthly_compilations: [] },
  currentDate: null,
  loadedDailyDate: null,
  currentItems: [],
  selectedCategory: "All",
  selectedExam: "All",
  searchQuery: "",
  savedOnly: false,
  savedIds: new Set(JSON.parse(localStorage.getItem("ga_saved_ids") || "[]"))
};

const els = {
  brandName: document.getElementById("brand-name"),
  brandTagline: document.getElementById("brand-tagline"),
  footerBrand: document.getElementById("footer-brand"),
  footerNote: document.getElementById("footer-note"),
  tabDaily: document.getElementById("tab-daily"),
  tabMonthly: document.getElementById("tab-monthly"),
  viewDaily: document.getElementById("view-daily"),
  viewMonthly: document.getElementById("view-monthly"),
  datePicker: document.getElementById("date-picker"),
  btnPrevDay: document.getElementById("btn-prev-day"),
  btnNextDay: document.getElementById("btn-next-day"),
  btnLatestDay: document.getElementById("btn-latest-day"),
  btnCopyLink: document.getElementById("btn-copy-link"),
  currentDateLabel: document.getElementById("current-date-label"),
  searchInput: document.getElementById("search-input"),
  examFilter: document.getElementById("exam-filter"),
  btnSavedOnly: document.getElementById("btn-saved-only"),
  savedCount: document.getElementById("saved-count"),
  categoryChips: document.getElementById("category-chips"),
  dailyStatus: document.getElementById("daily-status"),
  dailyCards: document.getElementById("daily-cards"),
  monthlyList: document.getElementById("monthly-list"),
  monthlyReader: document.getElementById("monthly-reader"),
  btnBackMonths: document.getElementById("btn-back-months"),
  readerMonthTitle: document.getElementById("reader-month-title"),
  readerPdfBtn: document.getElementById("reader-pdf-btn"),
  readerHighlights: document.getElementById("reader-highlights"),
  readerContent: document.getElementById("reader-content"),
  themeToggle: document.getElementById("theme-toggle"),
  toast: document.getElementById("toast")
};

function showToast(msg) {
  els.toast.textContent = msg;
  els.toast.classList.add("show");
  setTimeout(() => els.toast.classList.remove("show"), 2200);
}

function escapeHtml(str) {
  return String(str || "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function formatReadableDate(isoDate) {
  if (!isoDate) return "";
  const [y, m, d] = isoDate.split("-").map(Number);
  const dt = new Date(y, m - 1, d);
  return dt.toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "long", year: "numeric" });
}

function formatMonthLabel(ym) {
  const [y, m] = ym.split("-").map(Number);
  const dt = new Date(y, m - 1, 1);
  return dt.toLocaleDateString("en-IN", { month: "long", year: "numeric" });
}

function applyTheme(theme) {
  document.documentElement.setAttribute("data-theme", theme);
  localStorage.setItem("ga_theme", theme);
  els.themeToggle.textContent = theme === "dark" ? "☀" : "☾";
}

function initTheme() {
  const saved = localStorage.getItem("ga_theme") || "light";
  applyTheme(saved);
  els.themeToggle.addEventListener("click", () => {
    const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
    applyTheme(next);
  });
}

function switchView(viewName) {
  const isDaily = viewName === "daily";
  els.tabDaily.classList.toggle("active", isDaily);
  els.tabMonthly.classList.toggle("active", !isDaily);
  els.viewDaily.classList.toggle("active", isDaily);
  els.viewMonthly.classList.toggle("active", !isDaily);
}

function updateUrlParam(key, value) {
  const url = new URL(window.location.href);
  url.searchParams.delete("date");
  url.searchParams.delete("month");
  if (value) url.searchParams.set(key, value);
  window.history.replaceState({}, "", url.toString());
}

async function fetchJson(path) {
  const res = await fetch(`${path}?v=${Date.now()}`);
  if (!res.ok) throw new Error(`Failed to load ${path}`);
  return res.json();
}

function renderCategoryChips() {
  const cats = ["All", ...state.config.categories];
  els.categoryChips.innerHTML = cats
    .map(c => `<button class="chip ${c === state.selectedCategory ? "active" : ""}" data-cat="${escapeHtml(c)}">${escapeHtml(c)}</button>`)
    .join("");

  els.categoryChips.querySelectorAll(".chip").forEach(btn => {
    btn.addEventListener("click", () => {
      state.selectedCategory = btn.dataset.cat;
      renderCategoryChips();
      renderDailyCards();
    });
  });
}

function updateDateNavButtons() {
  const dates = state.index.daily_dates;
  const idx = dates.indexOf(state.currentDate);
  els.btnPrevDay.disabled = idx === -1 || idx >= dates.length - 1;
  els.btnNextDay.disabled = idx <= 0;
}

async function loadDailyDate(dateStr, updateUrl = true) {
  state.currentDate = dateStr;
  els.datePicker.value = dateStr;
  els.currentDateLabel.textContent = formatReadableDate(dateStr);
  if (updateUrl) updateUrlParam("date", dateStr);
  updateDateNavButtons();

  if (!state.index.daily_dates.includes(dateStr)) {
    state.loadedDailyDate = dateStr;
    state.currentItems = [];
    els.dailyStatus.textContent = "";
    const latest = state.index.daily_dates[0];
    els.dailyCards.innerHTML = `
      <div class="empty-state">
        <h3>No news archived for ${escapeHtml(formatReadableDate(dateStr))}</h3>
        <p>Daily news is saved automatically starting from the launch date. Pick another date or jump to the latest issue.</p>
        ${latest ? `<button class="btn btn-primary" id="jump-latest-btn">Go to Latest (${escapeHtml(latest)})</button>` : ""}
      </div>
    `;
    const jumpBtn = document.getElementById("jump-latest-btn");
    if (jumpBtn && latest) {
      jumpBtn.addEventListener("click", () => loadDailyDate(latest));
    }
    return;
  }

  els.dailyCards.innerHTML = `<div class="empty-state"><p>Loading flashcards...</p></div>`;
  try {
    const data = await fetchJson(`data/daily/${dateStr}.json`);
    state.loadedDailyDate = dateStr;
    state.currentItems = data.items || [];
    renderDailyCards();
  } catch (err) {
    state.currentItems = [];
    els.dailyCards.innerHTML = `<div class="empty-state"><h3>Could not load news for ${escapeHtml(dateStr)}</h3><p>Please try again later.</p></div>`;
  }
}

function toggleBookmark(itemId) {
  if (state.savedIds.has(itemId)) {
    state.savedIds.delete(itemId);
  } else {
    state.savedIds.add(itemId);
  }
  localStorage.setItem("ga_saved_ids", JSON.stringify([...state.savedIds]));
  els.savedCount.textContent = state.savedIds.size;
  renderDailyCards();
}

function renderDailyCards() {
  els.savedCount.textContent = state.savedIds.size;
  const q = state.searchQuery.trim().toLowerCase();

  const filtered = state.currentItems.filter(item => {
    const itemId = `${state.currentDate}:${item.id || item.headline}`;
    if (state.savedOnly && !state.savedIds.has(itemId)) return false;
    if (state.selectedCategory !== "All" && item.category !== state.selectedCategory) return false;
    if (state.selectedExam !== "All") {
      if (state.selectedExam === "Both" && item.exam_tag !== "Both") return false;
      if (state.selectedExam === "Bank" && item.exam_tag !== "Bank" && item.exam_tag !== "Both") return false;
      if (state.selectedExam === "SSC" && item.exam_tag !== "SSC" && item.exam_tag !== "Both") return false;
    }
    if (q) {
      const hay = `${item.headline} ${(item.bullets || []).join(" ")} ${item.static_gk || ""} ${item.category}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });

  els.dailyStatus.textContent = `Showing ${filtered.length} of ${state.currentItems.length} flashcards for ${formatReadableDate(state.currentDate)}`;

  if (!filtered.length) {
    els.dailyCards.innerHTML = `
      <div class="empty-state">
        <h3>No matching flashcards</h3>
        <p>Try clearing your search or switching category/exam filters.</p>
      </div>
    `;
    return;
  }

  els.dailyCards.innerHTML = filtered.map(item => {
    const itemId = `${state.currentDate}:${item.id || item.headline}`;
    const isSaved = state.savedIds.has(itemId);
    const bulletsHtml = (item.bullets || []).map(b => `<li>${escapeHtml(b)}</li>`).join("");
    const staticHtml = item.static_gk
      ? `<div class="static-gk"><strong>Static GK Hook:</strong> ${escapeHtml(item.static_gk)}</div>`
      : "";
    const sourceLink = item.url
      ? `<a href="${escapeHtml(item.url)}" target="_blank" rel="noopener noreferrer">Source: ${escapeHtml(item.source || "Read")} &nearr;</a>`
      : `<span>${escapeHtml(item.source || "")}</span>`;

    return `
      <article class="news-card">
        <div class="card-top">
          <div class="badges">
            <span class="badge badge-cat">${escapeHtml(item.category)}</span>
            <span class="badge badge-exam">${escapeHtml(item.exam_tag || "Both")}</span>
          </div>
          <button class="bookmark-btn ${isSaved ? "saved" : ""}" data-id="${escapeHtml(itemId)}" title="Bookmark for revision" aria-label="Bookmark">
            ${isSaved ? "★" : "☆"}
          </button>
        </div>
        <h2 class="card-title">${escapeHtml(item.headline)}</h2>
        <ul class="card-bullets">${bulletsHtml}</ul>
        ${staticHtml}
        <div class="card-footer">
          <span>${escapeHtml(state.currentDate)}</span>
          ${sourceLink}
        </div>
      </article>
    `;
  }).join("");

  els.dailyCards.querySelectorAll(".bookmark-btn").forEach(btn => {
    btn.addEventListener("click", () => toggleBookmark(btn.dataset.id));
  });
}

function renderMonthlyList() {
  const months = state.index.monthly_compilations || [];
  els.monthlyReader.classList.add("hidden");
  els.monthlyList.classList.remove("hidden");

  if (!months.length) {
    els.monthlyList.innerHTML = `
      <div class="empty-state">
        <h3>No monthly compilations yet</h3>
        <p>The first monthly capsule and PDF will be generated automatically at the end of the month.</p>
      </div>
    `;
    return;
  }

  els.monthlyList.innerHTML = months.map(m => {
    const dayWord = m.days_covered === 1 ? "day" : "days";
    return `
      <article class="month-card">
        <div><span class="badge badge-cat">Monthly Capsule</span></div>
        <h3>${escapeHtml(m.label || formatMonthLabel(m.month))}</h3>
        <p class="muted small">${escapeHtml(m.total_items)} curated exam items across ${escapeHtml(m.days_covered)} ${dayWord}</p>
        <div class="month-actions">
          <button class="btn btn-primary btn-sm" data-open-month="${escapeHtml(m.month)}">Read Online</button>
          ${m.pdf_path ? `<a class="btn btn-outline btn-sm" href="${escapeHtml(m.pdf_path)}" download>Download PDF</a>` : ""}
        </div>
      </article>
    `;
  }).join("");

  els.monthlyList.querySelectorAll("[data-open-month]").forEach(btn => {
    btn.addEventListener("click", () => openMonthlyReader(btn.dataset.openMonth));
  });
}

async function openMonthlyReader(monthStr) {
  switchView("monthly");
  updateUrlParam("month", monthStr);
  els.monthlyList.classList.add("hidden");
  els.monthlyReader.classList.remove("hidden");
  els.readerMonthTitle.textContent = formatMonthLabel(monthStr);
  els.readerContent.innerHTML = `<p class="muted">Loading monthly compilation...</p>`;

  try {
    const data = await fetchJson(`data/monthly/${monthStr}.json`);
    if (data.pdf_path) {
      els.readerPdfBtn.href = data.pdf_path;
      els.readerPdfBtn.classList.remove("hidden");
    } else {
      els.readerPdfBtn.classList.add("hidden");
    }

    if (data.top_highlights && data.top_highlights.length) {
      els.readerHighlights.classList.remove("hidden");
      els.readerHighlights.innerHTML = `
        <h3>Top Exam Highlights of ${escapeHtml(formatMonthLabel(monthStr))}</h3>
        <ul>${data.top_highlights.map(h => `<li>${escapeHtml(h)}</li>`).join("")}</ul>
      `;
    } else {
      els.readerHighlights.classList.add("hidden");
    }

    const grouped = data.categories || {};
    const sectionsHtml = Object.keys(grouped).map(cat => {
      const items = grouped[cat] || [];
      if (!items.length) return "";
      return `
        <section class="cat-section">
          <h3>${escapeHtml(cat)} (${items.length})</h3>
          ${items.map(it => `
            <div class="digest-item">
              <h4>${escapeHtml(it.headline)} <span class="muted small">(${escapeHtml(it.date || monthStr)} &bull; ${escapeHtml(it.exam_tag || "Both")})</span></h4>
              <ul>${(it.bullets || []).map(b => `<li>${escapeHtml(b)}</li>`).join("")}</ul>
              ${it.static_gk ? `<p class="small muted"><strong>Static GK:</strong> ${escapeHtml(it.static_gk)}</p>` : ""}
            </div>
          `).join("")}
        </section>
      `;
    }).join("");

    els.readerContent.innerHTML = sectionsHtml || `<p class="muted">No items compiled for this month.</p>`;
  } catch (err) {
    els.readerContent.innerHTML = `<p class="muted">Could not load compilation for ${escapeHtml(monthStr)}.</p>`;
  }
}

function bindEvents() {
  els.tabDaily.addEventListener("click", () => {
    switchView("daily");
    if (state.currentDate) {
      if (state.loadedDailyDate !== state.currentDate) {
        loadDailyDate(state.currentDate, true);
      } else {
        updateUrlParam("date", state.currentDate);
      }
    }
  });

  els.tabMonthly.addEventListener("click", () => {
    switchView("monthly");
    renderMonthlyList();
  });

  els.btnBackMonths.addEventListener("click", () => {
    renderMonthlyList();
    updateUrlParam("month", null);
  });

  els.datePicker.addEventListener("change", e => {
    if (e.target.value) loadDailyDate(e.target.value);
  });

  els.btnPrevDay.addEventListener("click", () => {
    const idx = state.index.daily_dates.indexOf(state.currentDate);
    if (idx >= 0 && idx < state.index.daily_dates.length - 1) {
      loadDailyDate(state.index.daily_dates[idx + 1]);
    }
  });

  els.btnNextDay.addEventListener("click", () => {
    const idx = state.index.daily_dates.indexOf(state.currentDate);
    if (idx > 0) {
      loadDailyDate(state.index.daily_dates[idx - 1]);
    }
  });

  els.btnLatestDay.addEventListener("click", () => {
    if (state.index.daily_dates.length) loadDailyDate(state.index.daily_dates[0]);
  });

  els.btnCopyLink.addEventListener("click", async () => {
    const url = new URL(window.location.href);
    url.searchParams.delete("month");
    if (state.currentDate) url.searchParams.set("date", state.currentDate);
    try {
      await navigator.clipboard.writeText(url.toString());
      showToast(`Link copied for ${state.currentDate || "today"}!`);
    } catch {
      showToast("Copy the URL from your address bar.");
    }
  });

  els.searchInput.addEventListener("input", e => {
    state.searchQuery = e.target.value;
    renderDailyCards();
  });

  els.examFilter.addEventListener("change", e => {
    state.selectedExam = e.target.value;
    renderDailyCards();
  });

  els.btnSavedOnly.addEventListener("click", () => {
    state.savedOnly = !state.savedOnly;
    els.btnSavedOnly.classList.toggle("active", state.savedOnly);
    els.btnSavedOnly.setAttribute("aria-pressed", String(state.savedOnly));
    renderDailyCards();
  });
}

async function init() {
  initTheme();
  bindEvents();

  try {
    state.config = await fetchJson("config.json");
  } catch (e) {
    console.warn("Using default config", e);
  }

  document.title = `${state.config.siteName} — Daily Bank & SSC Current Affairs`;
  els.brandName.textContent = state.config.siteName;
  els.brandTagline.textContent = state.config.tagline;
  els.footerBrand.textContent = state.config.siteName;
  els.footerNote.textContent = state.config.footerNote;

  renderCategoryChips();

  try {
    state.index = await fetchJson("data/index.json");
  } catch (e) {
    state.index = { daily_dates: [], monthly_compilations: [] };
  }

  const params = new URLSearchParams(window.location.search);
  const requestedMonth = params.get("month");
  const requestedDate = params.get("date");

  if (requestedMonth) {
    if (state.index.daily_dates.length) state.currentDate = state.index.daily_dates[0];
    openMonthlyReader(requestedMonth);
  } else if (requestedDate) {
    switchView("daily");
    await loadDailyDate(requestedDate, false);
  } else if (state.index.daily_dates.length) {
    switchView("daily");
    await loadDailyDate(state.index.daily_dates[0], false);
  } else {
    switchView("daily");
    els.currentDateLabel.textContent = "No issues yet";
    els.dailyCards.innerHTML = `<div class="empty-state"><h3>Welcome to ${escapeHtml(state.config.siteName)}</h3><p>Run the Daily News GitHub Action once to publish your first issue.</p></div>`;
  }
}

init();
