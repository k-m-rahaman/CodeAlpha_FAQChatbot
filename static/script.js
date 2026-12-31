(() => {
  const $ = (id) => document.getElementById(id);

  const state = {
    faqs: [],
    docs: [],
    domain: "All",
    dirCategory: "All",
    allowGeneral: true,
    chatMemory: [],
    reducedMotion: window.matchMedia("(prefers-reduced-motion: reduce)").matches,
    history: JSON.parse(localStorage.getItem("faqbot_history") || "[]"),
    saved: JSON.parse(localStorage.getItem("faqbot_saved") || "[]"),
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
    el._t = setTimeout(() => el.classList.remove("show"), 2600);
  }

  // ===========================================================================
  // VISUAL MOTION: EDGE LIGHT, BLANK-SPACE AURA, FLOATING ICON, PILLS
  // ===========================================================================
  function initEdgeGlow() {
    document.querySelectorAll(".dark-pane, .quiet-card, .nav-bar").forEach((el) => {
      el.classList.add("edge-glow");
      let tx = 0, ty = 0, cx = 0, cy = 0, active = false, raf = null;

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
    let tx = window.innerWidth / 2, ty = window.innerHeight / 2;
    let cx = tx, cy = ty, active = false, raf = null;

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
      navMark.addEventListener("animationend", () => {
        navMark.style.animation = "none";
      }, { once: true });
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

  function alignPills() {
    document.querySelectorAll(".pill-group").forEach((g) => {
      const active = g.querySelector(".pill-item.active");
      if (active) movePill(g, active);
    });
  }

  function initPillGroups() {
    requestAnimationFrame(alignPills);
    if (document.fonts && document.fonts.ready) {
      document.fonts.ready.then(() => requestAnimationFrame(alignPills));
    }
    window.addEventListener("resize", alignPills);
  }

  function initScrollTracking() {
    const io = new IntersectionObserver(
      (entries) => entries.forEach((e) => e.isIntersecting && e.target.classList.add("visible")),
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
  // THEME & REDUCED MOTION
  // ===========================================================================
  function applyTheme(theme) {
    document.documentElement.dataset.theme = theme;
    $("sunIcon").classList.toggle("hidden", theme === "light");
    $("moonIcon").classList.toggle("hidden", theme === "dark");
  }

  function toggleTheme() {
    const next = document.documentElement.dataset.theme === "dark" ? "light" : "dark";
    applyTheme(next);
    localStorage.setItem("faqbot_theme", next);
  }

  function toggleMotion() {
    state.reducedMotion = !state.reducedMotion;
    document.body.classList.toggle("reduced-motion", state.reducedMotion);
    $("motionToggle").setAttribute("aria-pressed", String(state.reducedMotion));
    $("motionToggle").classList.toggle("active", state.reducedMotion);
    toast(state.reducedMotion ? "Reduced motion on" : "Smooth motion on");
  }

  // ===========================================================================
  // DATA LOADING & RENDERING
  // ===========================================================================
  async function loadFAQs() {
    try {
      const res = await fetch("/api/faqs");
      if (!res.ok) throw new Error("Backend mismatch on port 8000");
      const data = await res.json();
      state.faqs = data.faqs || [];
      state.docs = data.docs || [];

      $("faqTotalPill").textContent = `${data.total} Entries`;
      $("nlpBackendBadge").textContent = data.nlp_backend || "4-Tier Hybrid NLP";

      const statusEl = $("ollamaStatusText");
      if (statusEl) {
        if (data.llm_available && data.llm_model) {
          statusEl.textContent = `${data.llm_provider.toUpperCase()} Ready (${data.llm_model})`;
        } else if (data.web_enabled && data.semantic_enabled) {
          statusEl.textContent = "FastEmbed + Live Web Active";
        } else if (data.web_enabled) {
          statusEl.textContent = "Hybrid NLP + Live Web Active";
        } else {
          statusEl.textContent = "Hybrid NLP Active";
        }
      }

      renderUploadedDocs();
      renderKBList($("kbSearchInput").value || "");
      renderDirectory();
    } catch {
      toast("Check that FAQ Chatbot's app.py is running on port 8000");
    }
  }

  function renderUploadedDocs() {
    const row = $("uploadedDocsRow");
    if (!state.docs.length) {
      row.classList.add("hidden");
      row.innerHTML = "";
      return;
    }
    row.classList.remove("hidden");
    row.innerHTML = state.docs
      .map(
        (d) => `
        <span class="doc-pill">
          <span>${escapeHtml(d.filename)} (${d.chunks} chunks)</span>
          <button type="button" data-del-doc="${escapeHtml(d.doc_id)}" title="Remove document">×</button>
        </span>`
      )
      .join("");

    row.querySelectorAll("[data-del-doc]").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const res = await fetch(`/api/docs/${btn.dataset.delDoc}`, { method: "DELETE" });
        if (res.ok) {
          toast("Removed document & re-indexed model");
          await loadFAQs();
        }
      });
    });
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
        (f) => `
        <div class="kb-item">
          <div class="kb-item-top">
            <span class="small-pill dark">${escapeHtml(f.category)}</span>
            <div>
              <button type="button" class="msg-mini-btn" data-ask-kb="${escapeHtml(f.question)}">Ask</button>
              <button type="button" class="msg-mini-btn" data-del-kb="${escapeHtml(f.id)}">Delete</button>
            </div>
          </div>
          <div class="kb-item-q">${escapeHtml(f.question)}</div>
          <div class="kb-item-a">${escapeHtml(f.answer)}</div>
        </div>`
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
          toast("Removed entry and re-indexed model");
          await loadFAQs();
        }
      });
    });
  }

  function renderDirectory() {
    const q = $("faqDirSearch").value.trim().toLowerCase();
    const items = state.faqs.filter((f) => {
      const catOk = state.dirCategory === "All" || f.category.toLowerCase() === state.dirCategory.toLowerCase();
      const textOk =
        !q ||
        f.question.toLowerCase().includes(q) ||
        f.answer.toLowerCase().includes(q) ||
        (f.tags || []).some((t) => t.includes(q));
      return catOk && textOk;
    });

    $("faqDirGrid").innerHTML = items
      .slice(0, 36)
      .map(
        (f) => `
        <button type="button" class="dir-faq-card" data-dir-ask="${escapeHtml(f.question)}">
          <span class="small-pill teal-tint">${escapeHtml(f.category)}</span>
          <span class="dir-faq-q">${escapeHtml(f.question)}</span>
          <span class="dir-faq-a">${escapeHtml(f.answer)}</span>
        </button>`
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
  // CORE CHAT & LIVE MATCH INSPECTOR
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
  }

  function appendUserMessage(text) {
    const row = document.createElement("div");
    row.className = "msg-row user";
    row.innerHTML = `<div class="msg-bubble user"><p class="msg-text">${escapeHtml(text)}</p></div>`;
    $("chatThread").appendChild(row);
    $("chatThread").scrollTop = $("chatThread").scrollHeight;
  }

  function appendBotMessage(query, data) {
    const pct = Math.round((data.confidence || 0) * 100);
    const badge = `${data.mode_label || data.category} · ${pct}%`;

    const sourcesHtml = (data.sources || []).length
      ? `<div class="msg-sources">${data.sources
          .slice(0, 3)
          .map((s) => {
            const label = s.title ? s.title.slice(0, 38) + (s.title.length > 38 ? "…" : "") : s.category;
            if (s.url) {
              return `<a class="source-tag" href="${escapeHtml(s.url)}" target="_blank" rel="noopener noreferrer">${escapeHtml(s.category)}: ${escapeHtml(label)} ↗</a>`;
            }
            return `<span class="source-tag">${escapeHtml(s.category)} (${Math.round((s.score || 0) * 100)}%)</span>`;
          })
          .join("")}</div>`
      : "";

    const teachBtnHtml = data.can_save_to_kb
      ? `<button type="button" class="msg-mini-btn teach act-teach">+ Teach KB</button>`
      : "";

    const row = document.createElement("div");
    row.className = "msg-row bot";
    row.innerHTML = `
      <div class="msg-bubble bot">
        <div class="msg-head">
          <span class="small-pill dark">${escapeHtml(badge)}</span>
          <span class="counter-text">${data.latency_ms} ms</span>
        </div>
        ${data.matched_question ? `<div class="msg-matched-q">${escapeHtml(data.matched_question)}</div>` : ""}
        <p class="msg-text">${escapeHtml(data.answer)}</p>
        ${sourcesHtml}
        <div class="msg-actions">
          <button type="button" class="msg-mini-btn act-copy">Copy</button>
          <button type="button" class="msg-mini-btn act-speak">Listen</button>
          <button type="button" class="msg-mini-btn act-save">Save</button>
          ${teachBtnHtml}
          <button type="button" class="msg-mini-btn act-lab">Inspect NLP</button>
        </div>
      </div>`;

    row.querySelector(".act-copy").addEventListener("click", async () => {
      await navigator.clipboard.writeText(data.answer);
      toast("Answer copied");
    });

    row.querySelector(".act-speak").addEventListener("click", () => {
      if (!window.speechSynthesis) return toast("Speech unavailable");
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(data.answer);
      window.speechSynthesis.speak(u);
    });

    row.querySelector(".act-save").addEventListener("click", (e) => {
      toggleSaveAnswer({
        question: query,
        answer: data.answer,
        category: data.category,
        confidence: pct,
      });
      e.target.classList.add("active");
      e.target.textContent = "Saved";
    });

    const teachBtn = row.querySelector(".act-teach");
    if (teachBtn) {
      teachBtn.addEventListener("click", async () => {
        teachBtn.disabled = true;
        const res = await fetch("/api/faqs", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            question: query,
            answer: data.answer,
            category: "Custom",
            tags: (data.matched_tokens || []).slice(0, 5),
          }),
        });
        if (res.ok) {
          teachBtn.textContent = "Learned ✓";
          toast("Saved permanently to Knowledge Base & re-indexed");
          await loadFAQs();
        } else {
          teachBtn.disabled = false;
          toast("Could not save to Knowledge Base");
        }
      });
    }

    row.querySelector(".act-lab").addEventListener("click", () => {
      $("labInput").value = query;
      switchMode("lab");
    });

    $("chatThread").appendChild(row);
    $("chatThread").scrollTop = $("chatThread").scrollHeight;
  }

  function updateInspector(query, data) {
    const pct = Math.round((data.confidence || 0) * 100);
    $("matchConfPill").textContent = `${pct}% · ${data.mode_label || data.category}`;
    $("matchConfFill").style.width = `${Math.max(4, pct)}%`;
    $("matchMetaLine").textContent = `${data.match_type} · ${data.latency_ms} ms`;
    $("matchMatchedQ").textContent = data.matched_question || "Direct response";

    const sb = data.score_breakdown || {};
    $("scoreSemantic").textContent = sb.semantic ? `${Math.round(sb.semantic * 100)}%` : "—";
    $("scoreBm25").textContent = sb.bm25 ? `${Math.round(sb.bm25 * 100)}%` : "—";
    $("scoreTfidf").textContent = sb.tfidf_word ? `${Math.round(sb.tfidf_word * 100)}%` : "—";

    const tokens = data.matched_tokens && data.matched_tokens.length
      ? data.matched_tokens
      : (data.pipeline && data.pipeline.lemmas) || [];
    $("matchTokensWrap").innerHTML = tokens.length
      ? tokens.slice(0, 10).map((t) => `<span class="token-chip">${escapeHtml(t)}</span>`).join("")
      : `<span class="token-chip muted">Direct query</span>`;

    const runners = data.suggestions || [];
    if (runners.length) {
      $("runnerUpBlock").classList.remove("hidden");
      $("matchRunnersWrap").innerHTML = runners
        .map((q) => `<button type="button" class="runner-btn" data-run-q="${escapeHtml(q)}">${escapeHtml(q)}</button>`)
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
    $("sendBtn").disabled = true;
    appendUserMessage(query);
    $("chatSignalBar").classList.add("thinking");

    try {
      const res = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          query,
          category: state.domain,
          history: state.chatMemory.slice(-6),
          allow_general: state.allowGeneral,
          use_llm: true,
        }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Unable to answer question");

      appendBotMessage(query, data);
      updateInspector(query, data);

      state.chatMemory.push({ role: "user", content: query });
      state.chatMemory.push({ role: "assistant", content: data.answer });
      if (state.chatMemory.length > 12) {
        state.chatMemory = state.chatMemory.slice(-12);
      }

      pushHistory({
        question: query,
        matched_question: data.matched_question || query,
        answer: data.answer,
        category: data.mode_label || data.category,
        confidence: Math.round((data.confidence || 0) * 100),
      });
    } catch (err) {
      toast(err.message);
    } finally {
      $("sendBtn").disabled = false;
      $("chatSignalBar").classList.remove("thinking");
    }
  }

  // ===========================================================================
  // DOCUMENT UPLOAD & NLP LAB
  // ===========================================================================
  async function uploadDocumentFile(file) {
    if (!file) return;
    $("docDropLabel").innerHTML = `Indexing <strong>${escapeHtml(file.name)}</strong>…`;

    const form = new FormData();
    form.append("file", file);

    try {
      const res = await fetch("/api/docs/upload", { method: "POST", body: form });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || "Document upload failed");

      toast(`Indexed ${data.doc.filename} (${data.doc.chunks} passages)`);
      await loadFAQs();
    } catch (err) {
      toast(err.message);
    } finally {
      $("docDropLabel").innerHTML = `Drop a <strong>.PDF, .TXT, or .MD</strong> file to index its contents`;
    }
  }

  async function runNLPLab() {
    const query = $("labInput").value.trim();
    if (!query) return;

    try {
      const res = await fetch("/api/analyze", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ query, category: state.domain }),
      });
      const data = await res.json();
      if (!res.ok) return;

      const p = data.pipeline;
      $("labClean").textContent = p.cleaned || "—";
      $("labTokens").innerHTML = (p.tokens || [])
        .map((t) => `<span class="dark-token">${escapeHtml(t)}</span>`)
        .join("");

      const lemmaChips = (p.lemmas || []).map((t) => `<span class="dark-token lemma">${escapeHtml(t)}</span>`);
      const synChips = (p.expanded_synonyms || []).map((t) => `<span class="dark-token syn">+${escapeHtml(t)}</span>`);
      $("labLemmas").innerHTML = [...lemmaChips, ...synChips].join("");

      $("labRankings").innerHTML = (data.rankings || [])
        .map((r) => {
          const pct = Math.round(r.score * 100);
          return `
            <div class="rank-row">
              <div class="rank-top">
                <span>${escapeHtml(r.question)}</span>
                <span class="rank-score">${pct}% (${r.score.toFixed(2)})</span>
              </div>
              <div class="rank-sub">Semantic ${Math.round(r.semantic * 100)}% · BM25 ${Math.round(r.bm25 * 100)}% · Word TF-IDF ${Math.round(r.tfidf_word * 100)}% · Char ${Math.round(r.tfidf_char * 100)}%</div>
              <div class="rank-bar-bg"><div class="rank-bar-fill" style="width:${pct}%"></div></div>
            </div>`;
        })
        .join("");
    } catch (err) {
      toast(err.message);
    }
  }

  // ===========================================================================
  // HISTORY, SAVED LIBRARY & COMMAND PALETTE
  // ===========================================================================
  function pushHistory(item) {
    state.history.unshift(item);
    state.history = state.history.slice(0, 15);
    localStorage.setItem("faqbot_history", JSON.stringify(state.history));
    renderMemory();
  }

  function toggleSaveAnswer(item) {
    if (!state.saved.some((s) => s.question === item.question && s.answer === item.answer)) {
      state.saved.unshift(item);
      localStorage.setItem("faqbot_saved", JSON.stringify(state.saved));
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
          (h, i) => `
          <button type="button" class="journey-item" data-h-idx="${i}">
            <div class="journey-route">
              <span class="journey-code">ASK</span>
              <span class="journey-line" aria-hidden="true"></span>
              <span class="journey-code dest">${escapeHtml(h.category)} · ${h.confidence}%</span>
            </div>
            <div class="journey-q">${escapeHtml(h.question)}</div>
          </button>`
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
          (it, idx) => `
          <button type="button" class="drawer-item" data-d-idx="${idx}">
            <div class="drawer-item-meta">${escapeHtml(it.category)} · ${it.confidence}%</div>
            <div class="drawer-item-q">${escapeHtml(it.question)}</div>
            <div class="drawer-item-a">${escapeHtml(it.answer)}</div>
          </button>`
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

  function buildCommands() {
    const actions = [
      { label: "Switch to Chat mode", cat: "Mode", run: () => switchMode("chat") },
      { label: "Open Knowledge Base & Upload PDF/Docs", cat: "Mode", run: () => switchMode("kb") },
      { label: "Open NLP Pipeline Lab", cat: "Mode", run: () => switchMode("lab") },
      { label: "Toggle Smart AI / Strict KB Mode", cat: "AI Mode", run: () => $("ragModeToggle").click() },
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
        (c, i) => `
        <button type="button" class="cmd-item ${i === state.cmdSelectedIdx ? "selected" : ""}" data-ci="${i}">
          <span>${escapeHtml(c.label)}</span>
          <span class="cmd-cat">${escapeHtml(c.cat)}</span>
        </button>`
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
    applyTheme(localStorage.getItem("faqbot_theme") || "light");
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

    $("ragModeToggle").addEventListener("click", () => {
      state.allowGeneral = !state.allowGeneral;
      $("ragModeToggle").classList.toggle("active", state.allowGeneral);
      $("ragModeToggle").textContent = state.allowGeneral ? "Smart AI" : "Strict KB";
      toast(
        state.allowGeneral
          ? "Smart AI on: KB + Logic + Live Web + Local LLM"
          : "Strict KB on: answers only from indexed FAQs & docs"
      );
    });

    $("chatForm").addEventListener("submit", (e) => {
      e.preventDefault();
      askQuestion($("chatInput").value);
    });

    $("quickChipsRow").querySelectorAll(".quick-chip").forEach((c) => {
      c.addEventListener("click", () => askQuestion(c.dataset.ask));
    });

    $("clearChatBtn").addEventListener("click", () => {
      state.chatMemory = [];
      $("chatThread").innerHTML = `
        <div class="msg-row bot">
          <div class="msg-bubble bot">
            <div class="msg-head"><span class="small-pill dark">Assistant</span><span class="counter-text">Cleared</span></div>
            <p class="msg-text">Chat and conversation memory cleared. Ask another question anytime.</p>
          </div>
        </div>`;
      toast("Chat & memory reset");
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

    $("docUploadInput").addEventListener("change", (e) => {
      uploadDocumentFile(e.target.files[0]);
      e.target.value = "";
    });

    ["dragenter", "dragover"].forEach((evt) => {
      $("docDropZone").addEventListener(evt, (e) => {
        e.preventDefault();
        $("docDropZone").classList.add("drag-over");
      });
    });

    ["dragleave", "drop"].forEach((evt) => {
      $("docDropZone").addEventListener(evt, (e) => {
        e.preventDefault();
        $("docDropZone").classList.remove("drag-over");
      });
    });

    $("docDropZone").addEventListener("drop", (e) => {
      uploadDocumentFile(e.dataTransfer.files[0]);
    });

    $("addFaqForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const question = $("newFaqQ").value.trim();
      const answer = $("newFaqA").value.trim();
      const category = $("newFaqCat").value;
      const tags = $("newFaqTags").value.split(",").map((t) => t.trim()).filter(Boolean);

      const res = await fetch("/api/faqs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question, answer, category, tags }),
      });
      if (res.ok) {
        $("newFaqQ").value = "";
        $("newFaqA").value = "";
        $("newFaqTags").value = "";
        toast("Added FAQ & re-indexed hybrid model");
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
        toast(`Imported ${data.imported} FAQs`);
        await loadFAQs();
      } else {
        toast(data.detail || "Import failed");
      }
      e.target.value = "";
    });

    $("kbSearchInput").addEventListener("input", () => renderKBList($("kbSearchInput").value));
    $("labAnalyzeBtn").addEventListener("click", runNLPLab);
    $("labInput").addEventListener("keydown", (e) => e.key === "Enter" && runNLPLab());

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
      localStorage.removeItem("faqbot_history");
      renderMemory();
      toast("History cleared");
    });

    $("exportSavedBtn").addEventListener("click", () => {
      if (!state.saved.length) return toast("No saved answers yet");
      const blob = new Blob([JSON.stringify(state.saved, null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "faq_saved_answers.json";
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