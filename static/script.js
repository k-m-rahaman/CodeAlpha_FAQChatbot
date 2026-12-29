(() => {
  const $ = (id) => document.getElementById(id);

  const state = {
    faqs: [],
    domain: "All",
    dirCategory: "All",
    algorithm: "ensemble",
    threshold: 0.18,
    lastContext: { category: "", tags: [] },
    transcript: [],
    reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    history: JSON.parse(localStorage.getItem("klara_history") || "[]"),
    saved: JSON.parse(localStorage.getItem("klara_saved") || "[]"),
    cmdSelectedIdx: 0,
    cmdFiltered: [],
  };

  function escapeHtml(s) {
    return String(s || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function toast(msg) {
    const el = $("toast");
    if (!el) return;
    el.textContent = msg;
    el.classList.add("show");
    clearTimeout(el._t);
    el._t = setTimeout(() => el.classList.remove("show"), 2300);
  }

  // ===========================================================================
  // MOTION: EDGE GLOW, BLANK-SPACE AURA, FLOATING ICON, PILLS
  // ===========================================================================
  function initEdgeGlow() {
    document.querySelectorAll(".dark-pane, .quiet-card, .nav-bar").forEach((el) => {
      el.classList.add("edge-glow");
      let tx = 0;
      let ty = 0;
      let cx = 0;
      let cy = 0;
      let active = false;
      let raf = null;

      const tick = () => {
        cx += (tx - cx) * 0.18;
        cy += (ty - cy) * 0.18;
        el.style.setProperty("--gx", `${cx}px`);
        el.style.setProperty("--gy", `${cy}px`);
        if (active || Math.abs(tx - cx) > 0.4 || Math.abs(ty - cy) > 0.4) {
          raf = requestAnimationFrame(tick);
        } else {
          raf = null;
        }
      };

      const onMove = (e) => {
        if (state.reducedMotion) return;
        const r = el.getBoundingClientRect();
        tx = e.clientX - r.left;
        ty = e.clientY - r.top;
        if (!active) {
          cx = tx;
          cy = ty;
          active = true;
          el.style.setProperty("--glow-on", "1");
        }
        if (!raf) raf = requestAnimationFrame(tick);
      };

      el.addEventListener("pointermove", onMove);
      el.addEventListener("pointerdown", onMove);
      el.addEventListener("pointerleave", () => {
        active = false;
        el.style.setProperty("--glow-on", "0");
      });
    });
  }

  function initBlankSpaceGlow() {
    const spot = $("cursorAuraSpot");
    if (!spot) return;
    let tx = window.innerWidth / 2;
    let ty = window.innerHeight / 2;
    let cx = tx;
    let cy = ty;
    let active = false;
    let raf = null;

    const loop = () => {
      cx += (tx - cx) * 0.12;
      cy += (ty - cy) * 0.12;
      spot.style.transform = `translate3d(${cx - 280}px, ${cy - 280}px, 0)`;
      if (active || Math.abs(tx - cx) > 0.5 || Math.abs(ty - cy) > 0.5) {
        raf = requestAnimationFrame(loop);
      } else {
        raf = null;
      }
    };

    const move = (e) => {
      if (state.reducedMotion) return;
      tx = e.clientX;
      ty = e.clientY;
      if (!active) {
        cx = tx;
        cy = ty;
        active = true;
        spot.classList.add("visible");
      }
      if (!raf) raf = requestAnimationFrame(loop);
    };

    window.addEventListener("pointermove", move, { passive: true });
    window.addEventListener("pointerdown", move, { passive: true });
    document.addEventListener("mouseleave", () => {
      active = false;
      spot.classList.remove("visible");
    });
  }

  function initFloatingIconMotion() {
    const navMark = document.querySelector(".brand-mark");
    const floatBtn = $("floatingBrandBtn");
    if (!floatBtn) return;

    let lastY = window.scrollY;
    let timer = null;

    if (navMark) {
      navMark.addEventListener(
        "animationend",
        () => {
          navMark.style.animation = "none";
        },
        { once: true }
      );
    }

    window.addEventListener(
      "scroll",
      () => {
        const y = window.scrollY;
        const delta = y - lastY;
        lastY = y;
        floatBtn.classList.toggle("show", y > 90);
        if (state.reducedMotion) return;

        const navOffset = Math.max(-6, Math.min(6, -delta * 0.25));
        const btnOffset = Math.max(-12, Math.min(12, -delta * 0.45));
        if (navMark && navMark.style.animation === "none") {
          navMark.style.transform = `translate3d(0, ${navOffset}px, 0) scale(1.04)`;
        }
        floatBtn.style.setProperty("--scroll-float", `${btnOffset}px`);

        clearTimeout(timer);
        timer = setTimeout(() => {
          if (navMark && navMark.style.animation === "none") {
            navMark.style.transform = "translate3d(0, 0, 0) scale(1)";
          }
          floatBtn.style.setProperty("--scroll-float", "0px");
        }, 140);
      },
      { passive: true }
    );

    floatBtn.addEventListener("click", () => {
      window.scrollTo({ top: 0, behavior: state.reducedMotion ? "auto" : "smooth" });
    });
  }

  function movePill(groupEl, targetItem) {
    if (!groupEl || !targetItem) return;
    const slider = groupEl.querySelector(".pill-slider");
    if (!slider) return;
    const tx = targetItem.offsetLeft - 3;
    const w = targetItem.offsetWidth;
    if (!w) return;
    slider.style.width = `${w}px`;
    slider.style.transform = `translate3d(${tx}px, 0, 0)`;
  }

  function initPillGroups() {
    const align = () => {
      document.querySelectorAll(".pill-group").forEach((g) => {
        const active = g.querySelector(".pill-item.active");
        if (active) movePill(g, active);
      });
    };
    requestAnimationFrame(align);
    window.addEventListener("resize", align);
  }

  function initScrollTracking() {
    const io = new IntersectionObserver(
      (entries) => {
        entries.forEach((e) => {
          if (e.isIntersecting) e.target.classList.add("visible");
        });
      },
      { threshold: 0.08 }
    );
    document.querySelectorAll(".reveal").forEach((el) => io.observe(el));

    const navGroup = $("navPillGroup");
    const secIO = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            const link = navGroup.querySelector(`[data-section="${entry.target.id}"]`);
            if (link) {
              navGroup.querySelectorAll(".pill-item").forEach((a) => a.classList.remove("active"));
              link.classList.add("active");
              movePill(navGroup, link);
            }
            document.querySelectorAll(".dock-item[data-dock]").forEach((d) => {
              d.classList.toggle("active", d.dataset.dock === entry.target.id);
            });
          }
        });
      },
      { rootMargin: "-35% 0px -55% 0px" }
    );
    ["workspace", "features", "directory", "faq"].forEach((id) => {
      const el = $(id);
      if (el) secIO.observe(el);
    });
  }

  // ===========================================================================
  // THEME & MOTION
  // ===========================================================================
  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    $("sunIcon").classList.toggle("hidden", theme === "light");
    $("moonIcon").classList.toggle("hidden", theme === "dark");
  }

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(next);
    localStorage.setItem("klara_theme", next);
  }

  function toggleMotion() {
    state.reducedMotion = !state.reducedMotion;
    document.body.classList.toggle("reduced-motion", state.reducedMotion);
    $("motionToggle").setAttribute("aria-pressed", String(state.reducedMotion));
    $("motionToggle").classList.toggle("active", state.reducedMotion);
    toast(state.reducedMotion ? "Reduced motion on" : "Smooth motion on");
  }

  // ===========================================================================
  // DATA LOADING, KB & DIRECTORY
  // ===========================================================================
  async function loadFAQs() {
    const res = await fetch("/api/faqs");
    const data = await res.json();
    state.faqs = data.faqs || [];
    const totalEl = $("faqTotalPill");
    if (totalEl) totalEl.textContent = `${data.total} FAQs · ${data.vocab_size} vocab terms`;
    $("kbVocabPill").textContent = `${data.total} FAQs · ${data.vocab_size} terms`;
    renderKBList($("kbSearchInput").value);
    renderDirectory();
  }

  function renderKBList(filter = "") {
    const q = filter.trim().toLowerCase();
    const list = state.faqs.filter(
      (f) =>
        !q ||
        f.question.toLowerCase().includes(q) ||
        f.answer.toLowerCase().includes(q) ||
        f.category.toLowerCase().includes(q)
    );

    $("kbList").innerHTML = list
      .map(
        (f) =>
          `<div class="kb-item">` +
          `<div class="kb-item-top">` +
          `<span class="small-pill dark">${escapeHtml(f.category)}</span>` +
          `<div>` +
          `<button type="button" class="msg-mini-btn" data-ask-kb="${escapeHtml(f.question)}">Ask</button> ` +
          `<button type="button" class="msg-mini-btn" data-del-kb="${escapeHtml(f.id)}">Delete</button>` +
          `</div>` +
          `</div>` +
          `<div class="kb-item-q">${escapeHtml(f.question)}</div>` +
          `<div class="kb-item-a">${escapeHtml(f.answer)}</div>` +
          `</div>`
      )
      .join("");

    $("kbList").querySelectorAll("[data-ask-kb]").forEach((btn) => {
      btn.addEventListener("click", () => {
        switchMode("chat");
        askQuestion(btn.dataset.askKb);
      });
    });

    $("kbList").querySelectorAll("[data-del-kb]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const res = await fetch(`/api/faqs/${btn.dataset.delKb}`, { method: "DELETE" });
        if (res.ok) {
          toast("Removed FAQ and re-indexed NLP model");
          await loadFAQs();
        }
      });
    });
  }

  function renderDirectory() {
    const q = $("faqDirSearch").value.trim().toLowerCase();
    const items = state.faqs.filter((f) => {
      const catOk =
        state.dirCategory === "All" ||
        f.category.toLowerCase() === state.dirCategory.toLowerCase();
      const textOk =
        !q ||
        f.question.toLowerCase().includes(q) ||
        f.answer.toLowerCase().includes(q) ||
        (f.tags || []).some((t) => t.includes(q));
      return catOk && textOk;
    });

    $("faqDirGrid").innerHTML = items
      .map(
        (f) =>
          `<button type="button" class="dir-faq-card" data-dir-ask="${escapeHtml(f.question)}">` +
          `<span class="small-pill teal-tint">${escapeHtml(f.category)}</span>` +
          `<span class="dir-faq-q">${escapeHtml(f.question)}</span>` +
          `<span class="dir-faq-a">${escapeHtml(f.answer)}</span>` +
          `</button>`
      )
      .join("");

    $("faqDirGrid").querySelectorAll(".dir-faq-card").forEach((card) => {
      card.addEventListener("click", () => {
        switchMode("chat");
        $("workspace").scrollIntoView({ behavior: "smooth" });
        askQuestion(card.dataset.dirAsk);
      });
    });
  }

  // ===========================================================================
  // CORE CHAT, SMOOTH STREAMING, FEEDBACK & MATCH INSPECTOR
  // ===========================================================================
  function switchMode(mode) {
    const group = $("modePillGroup");
    group.querySelectorAll(".pill-item").forEach((b) => {
      const match = b.dataset.mode === mode;
      b.classList.toggle("active", match);
      b.setAttribute("aria-selected", String(match));
      if (match) movePill(group, b);
    });
    document.querySelectorAll(".mode-panel").forEach((p) => p.classList.remove("active"));
    $(`mode-${mode}`).classList.add("active");
    if (mode === "lab") runNLPLab();
    if (mode === "analytics") loadAnalytics();
  }

  function appendUserMessage(text) {
    const row = document.createElement("div");
    row.className = "msg-row user";
    row.innerHTML = `<div class="msg-bubble user"><p class="msg-text">${escapeHtml(text)}</p></div>`;
    $("chatThread").appendChild(row);
    $("chatThread").scrollTop = $("chatThread").scrollHeight;
  }

  function streamText(el, fullText) {
    if (state.reducedMotion) {
      el.textContent = fullText;
      return;
    }
    const words = fullText.split(" ");
    let i = 0;
    el.textContent = "";
    const step = () => {
      i += 2;
      el.textContent = words.slice(0, i).join(" ");
      $("chatThread").scrollTop = $("chatThread").scrollHeight;
      if (i < words.length) {
        requestAnimationFrame(step);
      } else {
        el.textContent = fullText;
      }
    };
    requestAnimationFrame(step);
  }

  function appendBotMessage(query, data) {
    const pct = Math.round((data.confidence || 0) * 100);
    const fixes = (data.pipeline && data.pipeline.spell_fixes) || [];
    const spellHtml = fixes.length
      ? `<div class="msg-spell-pill">Auto-corrected: ${fixes
          .map((f) => `${escapeHtml(f.from)} → ${escapeHtml(f.to)}`)
          .join(", ")}</div>`
      : "";
    const matchedHtml = data.matched_question
      ? `<div class="msg-matched-q">Matched: ${escapeHtml(data.matched_question)}</div>`
      : "";

    const row = document.createElement("div");
    row.className = "msg-row bot";
    row.innerHTML =
      `<div class="msg-bubble bot">` +
      `<div class="msg-head">` +
      `<span class="small-pill dark">${escapeHtml(data.category)} · ${pct}% match</span>` +
      `<span class="counter-text">${data.latency_ms} ms</span>` +
      `</div>` +
      spellHtml +
      matchedHtml +
      `<p class="msg-text"></p>` +
      `<div class="msg-actions">` +
      `<div class="msg-act-group">` +
      `<button type="button" class="msg-mini-btn act-copy">Copy</button>` +
      `<button type="button" class="msg-mini-btn act-speak">Listen</button>` +
      `<button type="button" class="msg-mini-btn act-save">Save</button>` +
      `<button type="button" class="msg-mini-btn act-lab">NLP Lab</button>` +
      `</div>` +
      `<div class="msg-act-group">` +
      `<button type="button" class="msg-mini-btn act-up" title="Helpful answer">Helpful</button>` +
      `<button type="button" class="msg-mini-btn act-down" title="Not helpful">Flag</button>` +
      `</div>` +
      `</div>` +
      `</div>`;

    const textEl = row.querySelector(".msg-text");
    $("chatThread").appendChild(row);
    streamText(textEl, data.answer);

    row.querySelector(".act-copy").addEventListener("click", async () => {
      await navigator.clipboard.writeText(data.answer);
      toast("Answer copied");
    });

    row.querySelector(".act-speak").addEventListener("click", () => {
      if (!window.speechSynthesis) return toast("Speech unavailable");
      window.speechSynthesis.cancel();
      window.speechSynthesis.speak(new SpeechSynthesisUtterance(data.answer));
    });

    row.querySelector(".act-save").addEventListener("click", (e) => {
      toggleSaveAnswer({
        question: data.matched_question || query,
        answer: data.answer,
        category: data.category,
        confidence: pct,
      });
      e.target.classList.add("active");
      e.target.textContent = "Saved";
    });

    row.querySelector(".act-lab").addEventListener("click", () => {
      $("labInput").value = query;
      switchMode("lab");
    });

    const upBtn = row.querySelector(".act-up");
    const downBtn = row.querySelector(".act-down");
    const sendVote = async (helpful) => {
      upBtn.disabled = true;
      downBtn.disabled = true;
      if (helpful) {
        upBtn.classList.add("active");
        upBtn.textContent = "Helpful ✓";
      } else {
        downBtn.classList.add("down-active");
        downBtn.textContent = "Logged to Gaps";
      }
      await fetch("/api/feedback", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ faq_id: data.matched_id || null, query, helpful }),
      });
      toast(helpful ? "Feedback recorded — boosts relevance" : "Logged to Analytics -> Knowledge Gaps");
    };

    upBtn.addEventListener("click", () => sendVote(true));
    downBtn.addEventListener("click", () => sendVote(false));
  }

  function updateInspector(query, data) {
    const pct = Math.round((data.confidence || 0) * 100);
    $("matchConfPill").textContent = `${pct}% · ${data.category}`;
    $("matchConfFill").style.width = `${Math.max(4, pct)}%`;
    $("matchMetaLine").textContent = `${data.match_type} · ${data.latency_ms} ms`;
    $("matchMatchedQ").textContent =
      data.matched_question ||
      (data.matched ? "Conversational intent" : "Below threshold — logged to Knowledge Gaps");

    const topRank = data.rankings && data.rankings[0];
    if (topRank && data.matched_question) {
      $("signalBreakdown").classList.remove("hidden");
      $("sigWord").textContent = `Cosine ${Math.round(topRank.word_cosine * 100)}%`;
      $("sigBm25").textContent = `BM25 ${Math.round(topRank.bm25_score * 100)}%`;
      $("sigChar").textContent = `Fuzzy ${Math.round(topRank.char_cosine * 100)}%`;
    } else {
      $("signalBreakdown").classList.add("hidden");
    }

    const lemmas = data.matched_tokens && data.matched_tokens.length ? data.matched_tokens : data.pipeline.lemmas;
    const syns = (data.pipeline && data.pipeline.synonyms) || [];
    const pills = [
      ...lemmas.map((t) => `<span class="token-chip">${escapeHtml(t)}</span>`),
      ...syns.slice(0, 4).map((s) => `<span class="token-chip syn">+ ${escapeHtml(s)}</span>`),
    ];
    $("matchTokensWrap").innerHTML = pills.length
      ? pills.join("")
      : `<span class="token-chip muted">No keywords</span>`;

    const runners = data.suggestions || [];
    if (runners.length) {
      $("runnerUpBlock").classList.remove("hidden");
      $("matchRunnersWrap").innerHTML = runners
        .map(
          (q) =>
            `<button type="button" class="runner-btn" data-run-q="${escapeHtml(q)}">${escapeHtml(q)}</button>`
        )
        .join("");
      $("matchRunnersWrap").querySelectorAll(".runner-btn").forEach((b) => {
        b.addEventListener("click", () => askQuestion(b.dataset.runQ));
      });
    } else {
      $("runnerUpBlock").classList.add("hidden");
    }
  }

  async function askQuestion(rawText) {
    const query = rawText.trim();
    if (!query) return;

    $("chatInput").value = "";
    appendUserMessage(query);
    $("chatSignalBar").classList.add("thinking");

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query,
          category: state.domain,
          algorithm: state.algorithm,
          threshold: state.threshold,
          last_category: state.lastContext.category,
          last_tags: state.lastContext.tags,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Unable to match question");

      if (data.matched && data.category !== "Assistant") {
        state.lastContext = { category: data.category, tags: data.tags || [] };
      }

      state.transcript.push({
        user: query,
        bot: data.answer,
        category: data.category,
        confidence: Math.round((data.confidence || 0) * 100),
      });

      appendBotMessage(query, data);
      updateInspector(query, data);

      pushHistory({
        question: query,
        matched_question: data.matched_question || query,
        answer: data.answer,
        category: data.category,
        confidence: Math.round((data.confidence || 0) * 100),
      });
    } catch (err) {
      toast(err.message);
    } finally {
      $("chatSignalBar").classList.remove("thinking");
    }
  }

  // ===========================================================================
  // NLP PIPELINE LAB & ANALYTICS
  // ===========================================================================
  async function runNLPLab() {
    const query = $("labInput").value.trim();
    if (!query) return;

    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query,
          category: state.domain,
          algorithm: state.algorithm,
          threshold: state.threshold,
        }),
      });
      const data = await res.json();
      if (!res.ok) return;

      const p = data.pipeline;
      $("labClean").textContent = p.cleaned || "—";
      $("labSpell").innerHTML = (p.spell_fixes || []).length
        ? p.spell_fixes
            .map((f) => `<span class="dark-token lemma">${escapeHtml(f.from)} → ${escapeHtml(f.to)}</span>`)
            .join("")
        : `<span class="counter-text">No spelling fixes needed</span>`;

      $("labTokens").innerHTML = p.tokens
        .map((t) => `<span class="dark-token">${escapeHtml(t)}</span>`)
        .join("");

      const lemmaTags = p.lemmas.map((t) => `<span class="dark-token lemma">${escapeHtml(t)}</span>`);
      const synTags = (p.synonyms || []).map((s) => `<span class="dark-token syn">+ ${escapeHtml(s)}</span>`);
      $("labLemmas").innerHTML = [...lemmaTags, ...synTags].join("");

      $("labRankings").innerHTML = (data.rankings || [])
        .map((r) => {
          const pct = Math.round(r.score * 100);
          return (
            `<div class="rank-row">` +
            `<div class="rank-top">` +
            `<span>${escapeHtml(r.question)}</span>` +
            `<span class="rank-score">${pct}%</span>` +
            `</div>` +
            `<div class="rank-sub">` +
            `<span>Word Cosine: ${Math.round(r.word_cosine * 100)}%</span>` +
            `<span>BM25: ${Math.round(r.bm25_score * 100)}%</span>` +
            `<span>Fuzzy Char: ${Math.round(r.char_cosine * 100)}%</span>` +
            `</div>` +
            `<div class="rank-bar-bg"><div class="rank-bar-fill" style="width:${pct}%"></div></div>` +
            `</div>`
          );
        })
        .join("");
    } catch (err) {
      toast(err.message);
    }
  }

  async function loadAnalytics() {
    try {
      const res = await fetch("/api/analytics");
      const a = await res.json();

      $("statTotalQ").textContent = String(a.total_queries);
      $("statAvgConf").textContent = `${a.avg_confidence}%`;
      $("statMatchRate").textContent = `${a.match_rate}%`;
      $("statSatisfaction").textContent = `${a.satisfaction}%`;

      const entries = Object.entries(a.category_hits || {});
      if (!entries.length) {
        $("statDomainBars").innerHTML = `<span class="counter-text">Ask a few questions to populate topic analytics.</span>`;
      } else {
        const maxVal = Math.max(...entries.map((e) => e[1]), 1);
        $("statDomainBars").innerHTML = entries
          .sort((x, y) => y[1] - x[1])
          .map(([cat, count]) => {
            const w = Math.round((count / maxVal) * 100);
            return (
              `<div class="dom-bar-item">` +
              `<div class="dom-bar-top"><span>${escapeHtml(cat)}</span><span>${count}</span></div>` +
              `<div class="rank-bar-bg"><div class="rank-bar-fill" style="width:${w}%"></div></div>` +
              `</div>`
            );
          })
          .join("");
      }

      const gaps = a.gaps || [];
      if (!gaps.length) {
        $("statGapsList").innerHTML = `<span class="counter-text">No unanswered gaps detected yet.</span>`;
      } else {
        $("statGapsList").innerHTML = gaps
          .map(
            (g) =>
              `<div class="gap-row">` +
              `<div>` +
              `<div class="gap-q">${escapeHtml(g.query)}</div>` +
              `<div class="gap-meta">Top score: ${g.best_score}% · ${escapeHtml(g.timestamp)}</div>` +
              `</div>` +
              `<button type="button" class="msg-mini-btn act-create-gap" data-gap-q="${escapeHtml(g.query)}">+ Add FAQ</button>` +
              `</div>`
          )
          .join("");

        $("statGapsList").querySelectorAll(".act-create-gap").forEach((btn) => {
          btn.addEventListener("click", () => {
            $("newFaqQ").value = btn.dataset.gapQ;
            switchMode("kb");
            $("newFaqA").focus();
            toast("Pre-filled question in Knowledge Base");
          });
        });
      }
    } catch (err) {
      toast(err.message);
    }
  }

  // ===========================================================================
  // HISTORY, SAVED ANSWERS & DRAWER
  // ===========================================================================
  function pushHistory(item) {
    state.history.unshift(item);
    state.history = state.history.slice(0, 15);
    localStorage.setItem("klara_history", JSON.stringify(state.history));
    renderMemory();
  }

  function toggleSaveAnswer(item) {
    const exists = state.saved.some(
      (s) => s.question === item.question && s.answer === item.answer
    );
    if (!exists) {
      state.saved.unshift(item);
      localStorage.setItem("klara_saved", JSON.stringify(state.saved));
      renderMemory();
      toast("Saved to library");
    } else {
      toast("Already saved");
    }
  }

  function renderMemory() {
    $("savedCount").textContent = String(state.saved.length);
    $("drawerBadge").textContent = String(state.saved.length);
    $("drawerBadge").classList.toggle("hidden", state.saved.length === 0);

    const rec = $("recentQueriesList");
    if (!state.history.length) {
      rec.innerHTML = `<div class="journey-empty">Your recent questions and match scores appear here.</div>`;
    } else {
      rec.innerHTML = state.history
        .slice(0, 4)
        .map(
          (h, i) =>
            `<button type="button" class="journey-item" data-h-idx="${i}">` +
            `<div class="journey-route">` +
            `<span class="journey-code">ASK</span>` +
            `<span class="journey-line" aria-hidden="true"></span>` +
            `<span class="journey-code dest">${escapeHtml(h.category)} · ${h.confidence}%</span>` +
            `</div>` +
            `<div class="journey-q">${escapeHtml(h.question)}</div>` +
            `</button>`
        )
        .join("");

      rec.querySelectorAll(".journey-item").forEach((b) => {
        b.addEventListener("click", () => {
          switchMode("chat");
          askQuestion(state.history[Number(b.dataset.hIdx)].question);
        });
      });
    }

    const drawDrawer = (el, items, emptyMsg) => {
      if (!items.length) {
        el.className = "drawer-list empty";
        el.textContent = emptyMsg;
        return;
      }
      el.className = "drawer-list";
      el.innerHTML = items
        .map(
          (it, idx) =>
            `<button type="button" class="drawer-item" data-d-idx="${idx}">` +
            `<div class="drawer-item-meta">${escapeHtml(it.category)} · ${it.confidence}% match</div>` +
            `<div class="drawer-item-q">${escapeHtml(it.question)}</div>` +
            `<div class="drawer-item-a">${escapeHtml(it.answer)}</div>` +
            `</button>`
        )
        .join("");

      el.querySelectorAll(".drawer-item").forEach((btn) => {
        btn.addEventListener("click", () => {
          closeDrawer();
          switchMode("chat");
          askQuestion(items[Number(btn.dataset.dIdx)].question);
        });
      });
    };

    drawDrawer($("savedList"), state.saved, "Star any chatbot answer to keep it here.");
    drawDrawer($("historyList"), state.history, "Questions you ask appear here for quick replay.");
  }

  function openDrawer(tab = "saved") {
    $("drawerBackdrop").classList.remove("hidden");
    $("memoryDrawer").classList.add("open");
    $("memoryDrawer").setAttribute("aria-hidden", "false");
    switchDrawerTab(tab);
  }

  function closeDrawer() {
    $("drawerBackdrop").classList.add("hidden");
    $("memoryDrawer").classList.remove("open");
    $("memoryDrawer").setAttribute("aria-hidden", "true");
  }

  function switchDrawerTab(tab) {
    const group = $("drawerTabGroup");
    group.querySelectorAll(".pill-item").forEach((b) => {
      const match = b.dataset.drawerTab === tab;
      b.classList.toggle("active", match);
      if (match) requestAnimationFrame(() => movePill(group, b));
    });
    $("drawerSavedPane").classList.toggle("active", tab === "saved");
    $("drawerHistoryPane").classList.toggle("active", tab === "history");
  }

  // ===========================================================================
  // COMMAND PALETTE (CTRL + K)
  // ===========================================================================
  function buildCommands() {
    const actions = [
      { label: "Switch to Chat mode", cat: "Mode", run: () => switchMode("chat") },
      { label: "Open Knowledge Base Manager", cat: "Mode", run: () => switchMode("kb") },
      { label: "Open NLP Pipeline Lab", cat: "Mode", run: () => switchMode("lab") },
      { label: "Open Analytics & Knowledge Gaps", cat: "Mode", run: () => switchMode("analytics") },
      { label: "Open Saved Answers & History", cat: "Library", run: () => openDrawer("saved") },
      { label: "Toggle Light / Dark theme", cat: "Display", run: () => toggleTheme() },
      { label: "Toggle Reduced Motion", cat: "Display", run: () => toggleMotion() },
    ];
    const faqCmds = state.faqs.map((f) => ({
      label: f.question,
      cat: f.category,
      run: () => {
        switchMode("chat");
        $("workspace").scrollIntoView({ behavior: "smooth" });
        askQuestion(f.question);
      },
    }));
    return [...actions, ...faqCmds];
  }

  function openCmd() {
    $("cmdBackdrop").classList.remove("hidden");
    $("cmdModal").classList.remove("hidden");
    $("cmdInput").value = "";
    state.cmdSelectedIdx = 0;
    renderCmd("");
    $("cmdInput").focus();
  }

  function closeCmd() {
    $("cmdBackdrop").classList.add("hidden");
    $("cmdModal").classList.add("hidden");
  }

  function renderCmd(query) {
    const q = query.trim().toLowerCase();
    state.cmdFiltered = buildCommands()
      .filter((c) => !q || c.label.toLowerCase().includes(q) || c.cat.toLowerCase().includes(q))
      .slice(0, 12);
    if (state.cmdSelectedIdx >= state.cmdFiltered.length) state.cmdSelectedIdx = 0;

    $("cmdList").innerHTML = state.cmdFiltered
      .map(
        (c, i) =>
          `<button type="button" class="cmd-item ${i === state.cmdSelectedIdx ? "selected" : ""}" data-ci="${i}">` +
          `<span>${escapeHtml(c.label)}</span>` +
          `<span class="cmd-cat">${escapeHtml(c.cat)}</span>` +
          `</button>`
      )
      .join("");

    $("cmdList").querySelectorAll(".cmd-item").forEach((b) => {
      b.addEventListener("click", () => {
        const cmd = state.cmdFiltered[Number(b.dataset.ci)];
        closeCmd();
        if (cmd) cmd.run();
      });
    });
  }

  // ===========================================================================
  // EVENT WIRING
  // ===========================================================================
  function initEvents() {
    applyTheme(localStorage.getItem("klara_theme") || "light");
    $("themeToggle").addEventListener("click", toggleTheme);

    if (state.reducedMotion) document.body.classList.add("reduced-motion");
    $("motionToggle").setAttribute("aria-pressed", String(state.reducedMotion));
    $("motionToggle").classList.toggle("active", state.reducedMotion);
    $("motionToggle").addEventListener("click", toggleMotion);

    $("modePillGroup").querySelectorAll(".pill-item").forEach((b) => {
      b.addEventListener("click", () => switchMode(b.dataset.mode));
    });

    $("domainPillGroup").querySelectorAll(".pill-item").forEach((b) => {
      b.addEventListener("click", () => {
        $("domainPillGroup").querySelectorAll(".pill-item").forEach((x) => {
          x.classList.remove("active");
          x.setAttribute("aria-checked", "false");
        });
        b.classList.add("active");
        b.setAttribute("aria-checked", "true");
        movePill($("domainPillGroup"), b);
        state.domain = b.dataset.domain;
        toast(`Domain filter: ${state.domain}`);
      });
    });

    $("algoSelect").addEventListener("change", () => {
      state.algorithm = $("algoSelect").value;
      toast(`Retrieval mode: ${$("algoSelect").options[$("algoSelect").selectedIndex].text}`);
    });

    $("thresholdSlider").addEventListener("input", () => {
      const val = Number($("thresholdSlider").value);
      state.threshold = val / 100;
      $("thresholdVal").textContent = `${val}%`;
    });

    $("chatForm").addEventListener("submit", (e) => {
      e.preventDefault();
      askQuestion($("chatInput").value);
    });

    $("quickChipsRow").querySelectorAll(".quick-chip").forEach((c) => {
      c.addEventListener("click", () => askQuestion(c.dataset.ask));
    });

    $("exportChatBtn").addEventListener("click", () => {
      if (!state.transcript.length) return toast("No chat messages to export yet");
      const md = state.transcript
        .map((t, i) => `### Q${i + 1}: ${t.user}\n**Klara (${t.category} · ${t.confidence}%):** ${t.bot}\n`)
        .join("\n");
      const blob = new Blob([md], { type: "text/markdown;charset=utf-8" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "klara_chat_transcript.md";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
      toast("Exported chat transcript");
    });

    $("clearChatBtn").addEventListener("click", () => {
      state.transcript = [];
      state.lastContext = { category: "", tags: [] };
      $("chatThread").innerHTML =
        `<div class="msg-row bot">` +
        `<div class="msg-bubble bot">` +
        `<div class="msg-head"><span class="small-pill dark">Klara</span><span class="counter-text">Reset</span></div>` +
        `<p class="msg-text">Chat reset. Ask another question anytime.</p>` +
        `</div>` +
        `</div>`;
      toast("Chat reset");
    });

    $("micBtn").addEventListener("click", () => {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) return toast("Voice input requires Chrome or Edge");
      const rec = new SR();
      rec.lang = "en-US";
      $("micBtn").classList.add("recording");
      rec.onresult = (e) => askQuestion(e.results[0][0].transcript);
      rec.onend = () => $("micBtn").classList.remove("recording");
      rec.onerror = () => {
        $("micBtn").classList.remove("recording");
        toast("Microphone unavailable");
      };
      rec.start();
    });

    $("addFaqForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const question = $("newFaqQ").value.trim();
      const answer = $("newFaqA").value.trim();
      const category = $("newFaqCat").value;
      const tags = $("newFaqTags").value
        .split(",")
        .map((t) => t.trim())
        .filter(Boolean);

      const res = await fetch("/api/faqs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, answer, category, tags }),
      });
      if (res.ok) {
        $("newFaqQ").value = "";
        $("newFaqA").value = "";
        $("newFaqTags").value = "";
        toast("Added FAQ & re-indexed ensemble model");
        await loadFAQs();
      } else {
        toast("Could not save FAQ");
      }
    });

    $("kbImportInput").addEventListener("change", async (e) => {
      const file = e.target.files[0];
      if (!file) return;
      const form = new FormData();
      form.append("file", file);
      const res = await fetch("/api/faqs/import", { method: "POST", body: form });
      const data = await res.json();
      if (res.ok) {
        toast(`Imported ${data.imported} FAQs & re-indexed model`);
        await loadFAQs();
      } else {
        toast(data.detail || "Import failed");
      }
      e.target.value = "";
    });

    $("kbSearchInput").addEventListener("input", () => renderKBList($("kbSearchInput").value));

    $("labAnalyzeBtn").addEventListener("click", runNLPLab);
    $("labInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter") runNLPLab();
    });

    document.querySelectorAll(".try-query-btn").forEach((b) => {
      b.addEventListener("click", () => {
        switchMode("chat");
        $("workspace").scrollIntoView({ behavior: "smooth" });
        askQuestion(b.dataset.tryQ);
      });
    });

    document.querySelectorAll(".jump-mode-btn").forEach((b) => {
      b.addEventListener("click", () => {
        switchMode(b.dataset.jumpMode);
        $("workspace").scrollIntoView({ behavior: "smooth" });
      });
    });

    $("faqDirSearch").addEventListener("input", renderDirectory);
    $("faqDirFilters").querySelectorAll(".filter-chip").forEach((chip) => {
      chip.addEventListener("click", () => {
        $("faqDirFilters").querySelectorAll(".filter-chip").forEach((c) => c.classList.remove("active"));
        chip.classList.add("active");
        state.dirCategory = chip.dataset.cat;
        renderDirectory();
      });
    });

    $("drawerOpenBtn").addEventListener("click", () => openDrawer("saved"));
    $("mobileDrawerBtn").addEventListener("click", () => openDrawer("saved"));
    $("openDrawerInlineBtn").addEventListener("click", () => openDrawer("history"));
    $("drawerCloseBtn").addEventListener("click", closeDrawer);
    $("drawerBackdrop").addEventListener("click", closeDrawer);
    $("drawerTabGroup").querySelectorAll(".pill-item").forEach((b) => {
      b.addEventListener("click", () => switchDrawerTab(b.dataset.drawerTab));
    });
    $("mobileLabBtn").addEventListener("click", () => {
      switchMode("lab");
      $("workspace").scrollIntoView({ behavior: "smooth" });
    });

    $("clearHistoryBtn").addEventListener("click", () => {
      state.history = [];
      localStorage.removeItem("klara_history");
      renderMemory();
      toast("History cleared");
    });

    $("exportSavedBtn").addEventListener("click", () => {
      if (!state.saved.length) return toast("No saved answers yet");
      const blob = new Blob([JSON.stringify(state.saved, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "klara_saved_answers.json";
      a.click();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    });

    $("cmdOpenBtn").addEventListener("click", openCmd);
    $("mobileCmdBtn").addEventListener("click", openCmd);
    $("cmdBackdrop").addEventListener("click", closeCmd);
    $("cmdInput").addEventListener("input", () => {
      state.cmdSelectedIdx = 0;
      renderCmd($("cmdInput").value);
    });
    $("cmdInput").addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") {
        e.preventDefault();
        state.cmdSelectedIdx = (state.cmdSelectedIdx + 1) % Math.max(1, state.cmdFiltered.length);
        renderCmd($("cmdInput").value);
      } else if (e.key === "ArrowUp") {
        e.preventDefault();
        state.cmdSelectedIdx =
          (state.cmdSelectedIdx - 1 + state.cmdFiltered.length) % Math.max(1, state.cmdFiltered.length);
        renderCmd($("cmdInput").value);
      } else if (e.key === "Enter" && state.cmdFiltered[state.cmdSelectedIdx]) {
        e.preventDefault();
        const cmd = state.cmdFiltered[state.cmdSelectedIdx];
        closeCmd();
        cmd.run();
      }
    });

    document.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        if ($("cmdModal").classList.contains("hidden")) {
          openCmd();
        } else {
          closeCmd();
        }
      } else if (e.key === "Escape") {
        closeCmd();
        closeDrawer();
      }
    });

    document.querySelectorAll(".faq-trigger").forEach((trigger) => {
      trigger.addEventListener("click", () => {
        const item = trigger.parentElement;
        const panel = item.querySelector(".faq-panel");
        const opening = !item.classList.contains("open");
        document.querySelectorAll(".faq-item.open").forEach((other) => {
          other.classList.remove("open");
          other.querySelector(".faq-trigger").setAttribute("aria-expanded", "false");
          other.querySelector(".faq-panel").style.maxHeight = null;
        });
        if (opening) {
          item.classList.add("open");
          trigger.setAttribute("aria-expanded", "true");
          panel.style.maxHeight = `${panel.scrollHeight}px`;
        }
      });
    });
  }

  // ===========================================================================
  // BOOT
  // ===========================================================================
  (async function boot() {
    initEvents();
    initEdgeGlow();
    initBlankSpaceGlow();
    initFloatingIconMotion();
    await loadFAQs();
    renderMemory();
    initPillGroups();
    initScrollTracking();
  })();
})();