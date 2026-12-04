(() => {
  "use strict";

  const state = {
    data: null,
    clips: [],
    sources: [],
    topics: [],
    current: null,
    filter: "all",
    timeline: [],
    shelfQuery: "",
    sequenceIndex: 0,
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  function escapeHtml(value) {
    return String(value ?? "")
      .replaceAll("&", "&amp;")
      .replaceAll("<", "&lt;")
      .replaceAll(">", "&gt;")
      .replaceAll('"', "&quot;")
      .replaceAll("'", "&#039;");
  }

  function fmtTime(seconds) {
    const s = Math.max(0, Math.round(Number(seconds) || 0));
    const m = Math.floor(s / 60);
    const r = s % 60;
    if (m >= 60) {
      const h = Math.floor(m / 60);
      return `${h}:${String(m % 60).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
    }
    return `${m}:${String(r).padStart(2, "0")}`;
  }

  function fileUrl(c) {
    return "/" + String(c.file || `clips/${c.id}.mp4`).replace(/^\/+/, "");
  }

  function thumbUrl(c) {
    return "/" + String(c.thumb || `thumbs/${c.id}.jpg`).replace(/^\/+/, "");
  }

  function toast(message, isError = false) {
    const el = $("#toast");
    el.textContent = message;
    el.classList.toggle("error", Boolean(isError));
    el.classList.add("show");
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => el.classList.remove("show"), 2800);
  }

  async function api(path, options = {}) {
    const res = await fetch(path, options);
    let data = {};
    try {
      data = await res.json();
    } catch {
      data = {};
    }
    if (!res.ok) {
      throw new Error(data.detail || "İstek başarısız oldu.");
    }
    return data;
  }

  function setStatus(text, loading = false) {
    const el = $("#answerStatus");
    if (!el) return;
    el.classList.toggle("loading", loading);
    el.innerHTML = `<span class="dot"></span> ${escapeHtml(text)}`;
  }

  // ---------- Veriyi yükle ----------
  async function init() {
    try {
      const data = await api("/api/library");
      state.data = data;
      state.clips = data.clips || [];
      state.sources = data.sources || [];
      state.topics = data.topics || [];
      const statNumbers = document.querySelectorAll(".hero-stats strong");
      if (statNumbers.length >= 2) {
        statNumbers[0].textContent = String(state.clips.length);
        statNumbers[1].textContent = String(state.sources.length);
      }
      renderSuggestedChips();
      renderFilters();
      renderClipGrid();
      renderSourceGrid();
      renderMock();
      renderShelf();
      renderTimeline();
      wireEvents();

      const timeline = loadTimeline();
      if (timeline.length) state.timeline = timeline;

      const requested = new URLSearchParams(window.location.search).get("c");
      const startId = requested || (state.clips[0] && state.clips[0].id);
      if (startId) openClip(startId, { scroll: false, updateUrl: false });
      else setStatus("Kesit yüklenemedi", false);
    } catch (err) {
      console.error(err);
      $("#answerBody").innerHTML = `<div class="empty-answer"><div><strong>Arşiv yüklenemedi.</strong><span>Sunucu çalışıyor mu? `/api/library` yoluna bak.</span></div></div>`;
      setStatus("Hata", false);
    }
  }

  // ---------- Ürünler / filtreler ----------
  function renderSuggestedChips() {
    const picks = [];
    for (const clip of state.clips) {
      if (!picks.some((c) => c.source.video_id === clip.source.video_id)) picks.push(clip);
      if (picks.length === 4) break;
    }
    for (const clip of state.clips) {
      if (picks.length >= 4) break;
      if (!picks.includes(clip)) picks.push(clip);
    }
    const box = $("#suggestedChips");
    box.innerHTML = picks.map((c) => `<button type="button" class="chip" data-question="${escapeHtml(c.questions[0] || c.title)}">${escapeHtml(c.questions[0] || c.title)}</button>`).join("");
  }

  function renderFilters() {
    const box = $("#filters");
    const topics = [{ id: "all", label: "Hepsi" }, ...state.topics];
    box.innerHTML = topics.map((t) => `<button type="button" data-topic="${escapeHtml(t.id)}" class="${state.filter === t.id ? "active" : ""}">${escapeHtml(t.label)}</button>`).join("");
  }

  function renderClipGrid() {
    const grid = $("#clipGrid");
    const items = state.clips.filter((c) => state.filter === "all" || c.topic === state.filter);
    if (!items.length) {
      grid.innerHTML = `<div class="empty-answer" style="grid-column:1/-1"><div><strong>Bu kategoride kesit yok.</strong><span>Filtreyi değiştir veya başka bir soru sor.</span></div></div>`;
      return;
    }
    grid.innerHTML = items.map((c) => `
      <article class="clip-card" data-clip="${escapeHtml(c.id)}">
        <div class="clip-thumb">
          <img src="${escapeHtml(thumbUrl(c))}" alt="${escapeHtml(c.title)} kesiti" loading="lazy">
          <span class="clip-dur">${fmtTime(c.duration)}</span>
        </div>
        <div class="clip-body">
          <div class="clip-top">
            <span class="clip-topic">${escapeHtml(c.topic_label)}</span>
            <span class="clip-lesson clip-source">${escapeHtml(c.source.channel)}</span>
          </div>
          <h3>${escapeHtml(c.title)}</h3>
          <p>${escapeHtml(c.caption)}</p>
          <div class="clip-actions">
            <button class="btn small" type="button" data-open="${escapeHtml(c.id)}">Kesiti aç</button>
            <button class="btn small add" type="button" data-add="${escapeHtml(c.id)}" aria-label="Zaman çizgisine ekle">+ Ekle</button>
          </div>
        </div>
      </article>
    `).join("");
  }

  function renderSourceGrid() {
    const grid = $("#sourceGrid");
    grid.innerHTML = state.sources.map((s) => {
      const first = state.clips.find((c) => c.source.video_id === s.video_id);
      return `
        <button type="button" class="lesson-card source-card" data-source="${escapeHtml(s.id)}">
          <div class="lesson-no">${String(s.clip_count).padStart(2, "0")} KESİT · ${escapeHtml(s.channel)}</div>
          <h3>${escapeHtml(s.title)}</h3>
          <p>${escapeHtml(first ? first.caption : "Kesit yok.")}</p>
          <div class="lesson-foot">
            <span>${s.clip_count} kesit · ${fmtTime(s.duration)}</span>
            <span>İlk kesiti aç →</span>
          </div>
        </button>
      `;
    }).join("");
  }

  function renderMock() {
    const first = state.clips[0];
    if (!first) return;
    const kicker = $("#mockKicker");
    const title = $("#mockTitle");
    const meta = $("#mockMeta");
    const time = $("#mockTime");
    if (kicker) kicker.textContent = `KAYNAK VİDEO · 01/${String(state.clips.length).padStart(2, "0")}`;
    if (title) title.textContent = first.title;
    if (meta) meta.textContent = `${first.source.channel} · ${fmtTime(first.duration)}`;
    if (time) time.textContent = `00:00 / ${fmtTime(first.duration)}`;
    const eyebrow = $("#heroEyebrow");
    if (eyebrow) {
      const totalQuestions = state.clips.reduce((n, c) => n + (c.questions?.length || 0), 0);
      eyebrow.innerHTML = `<span class="pulse"></span> ${state.clips.length} kesit · ${state.sources.length} kaynak video · ${totalQuestions} soru`;
    }
    const footer = $("#footerStats");
    if (footer) footer.textContent = `${state.clips.length} kesit · ${state.sources.length} kaynak video`;
  }

  // ---------- Cevap ----------
  function openClip(id, { scroll = false, updateUrl = true } = {}) {
    const clip = state.clips.find((c) => c.id === id);
    if (!clip) return;
    state.current = clip;
    if (updateUrl) {
      const url = new URL(window.location.href);
      url.searchParams.set("c", clip.id);
      history.replaceState(null, "", url);
    }
    renderAnswer();
    setStatus(`${clip.topic_label} · ${fmtTime(clip.duration)}`);
    if (scroll) {
      $("#answer").scrollIntoView({ behavior: "smooth", block: "start" });
    }
  }

  async function copyQuote(clip) {
    const quote = clip.quote || clip.caption || "";
    const text = `“${quote}”\n${clip.source.title} — ${clip.source.channel}\n${clip.source.url}&t=${Math.floor(clip.start)}s`;
    try {
      await navigator.clipboard.writeText(text);
      toast("Alıntı ve kaynak kopyalandı.");
    } catch {
      toast("Kopyalayamadım; tarayıcı izni kontrol et.", true);
    }
  }

  function placeAside() {
    const aside = $(".player-aside");
    const card = $(".player-card");
    const copy = $(".answer-copy");
    if (!aside || !card || !copy) return;
    if (window.innerWidth < 981) {
      if (aside.parentElement !== copy) copy.appendChild(aside);
    } else if (aside.parentElement !== card) {
      card.appendChild(aside);
    }
  }

  function renderAnswer() {
    const body = $("#answerBody");
    const clip = state.current;
    if (!clip) {
      body.innerHTML = `<div class="empty-answer"><div><strong>Bir soru yaz ya da bir kesit seç.</strong><span>Arşivden bir video aç ya da üstteki aramaya “kesme”, “ses”, “dikey” gibi bir kavram yaz.</span></div></div>`;
      return;
    }

    const sameSource = state.clips.filter((c) => c.source.video_id === clip.source.video_id && c.id !== clip.id);
    const sameTopic = state.clips.filter((c) => c.topic === clip.topic && c.id !== clip.id);
    const related = [...sameSource, ...sameTopic.filter((c) => !sameSource.includes(c))].slice(0, 5);
    const currentIndex = state.clips.findIndex((c) => c.id === clip.id);
    const next = state.clips[(currentIndex + 1) % state.clips.length];
    const added = state.timeline.includes(clip.id);
    const sourceUrl = `${clip.source.url}&t=${Math.floor(clip.start)}s`;
    const quote = clip.quote || clip.caption || "";

    body.innerHTML = `
      <div class="answer-grid">
        <div class="player-card">
          <video id="answerVideo" controls preload="metadata" playsinline poster="${escapeHtml(thumbUrl(clip))}">
            <source src="${escapeHtml(fileUrl(clip))}" type="video/mp4">
            Tarayıcın video oynatmayı desteklemiyor.
          </video>
          <div class="player-meta">
            <span class="pill">${escapeHtml(clip.topic_label)} · ${fmtTime(clip.duration)}</span>
            <span class="mono">${escapeHtml(clip.source.channel)} · ${escapeHtml(clip.source.title)}</span>
          </div>
          <div class="player-extra">
            <div class="player-extra-row">
              <span class="mono">KAYNAK · ${escapeHtml(clip.source.uploaded || "—")}</span>
              <a class="source-link" href="${escapeHtml(sourceUrl)}" target="_blank" rel="noopener">Videoyu aç ↗</a>
            </div>
            <p class="player-extra-title">${escapeHtml(clip.source.title)}</p>
            <div class="player-extra-meta">${escapeHtml(clip.source.channel)} · ${fmtTime(clip.duration)} kesit</div>
          </div>
          <div class="player-aside">
            <p class="answer-note">${escapeHtml(clip.caption)}</p>

            <div class="mini-grid">
              <div class="mini-box">
                <span>Öğrenme çıktısı</span>
                <p>${escapeHtml(clip.takeaway)}</p>
              </div>
              <div class="mini-box">
                <span>Terimler</span>
                <div class="term-row">${(clip.terms || []).map((t) => `<span>${escapeHtml(t)}</span>`).join("")}</div>
              </div>
            </div>

            <div class="answer-actions">
              <button class="btn primary" type="button" data-add="${escapeHtml(clip.id)}">${added ? "Zaman çizgisinde ✓" : "Kurgu salonuna ekle"}</button>
              <button class="btn" type="button" data-next="${escapeHtml(next ? next.id : clip.id)}">Başka cevap</button>
              <button class="btn ghost" type="button" data-copy="1">Alıntıyı kopyala</button>
            </div>

            <div class="related">
              <h4>${sameSource.length ? "Bu kaynaktaki diğer kesitler" : "Bu konudaki diğer kesitler"}</h4>
              <div class="related-list">
                ${related.map((c) => `<button type="button" data-open="${escapeHtml(c.id)}">${escapeHtml(c.title)}</button>`).join("")}
              </div>
            </div>
          </div>
        </div>

        <div class="answer-copy">
          <div class="eyebrow">KESİT · ${escapeHtml(clip.source.channel)}</div>
          <h3>${escapeHtml(clip.title)}</h3>
          <blockquote class="quote">${escapeHtml(quote)}</blockquote>

          <div class="answer-source">
            <div>
              <strong>${escapeHtml(clip.source.title)}</strong>
              <span>${escapeHtml(clip.source.channel)}${clip.source.uploaded ? " · " + escapeHtml(clip.source.uploaded) : ""}</span>
            </div>
            <a class="source-link" href="${escapeHtml(sourceUrl)}" target="_blank" rel="noopener">Kaynağı aç ↗</a>
          </div>

          <div class="answer-questions">
            <h4>Bu kesitle ilgili sorular</h4>
            <div class="question-row">
              ${(clip.questions || []).map((q) => `<button type="button" class="chip" data-ask="${escapeHtml(q)}">${escapeHtml(q)}</button>`).join("")}
            </div>
          </div>
        </div>
      </div>
    `;

    const video = $("#answerVideo");
    placeAside();
    if (video) {
      video.addEventListener("error", () => toast("Video yüklenemedi. Sunucudaki clips klasörüne bak.", true));
    }

    $$("[data-add]", body).forEach((btn) => btn.addEventListener("click", () => toggleAdd(btn.dataset.add, btn)));
    $$("[data-next]", body).forEach((btn) => btn.addEventListener("click", () => openClip(btn.dataset.next, { scroll: false })));
    $$("[data-open]", body).forEach((btn) => btn.addEventListener("click", () => openClip(btn.dataset.open, { scroll: false })));
    $$("[data-copy]", body).forEach((btn) => btn.addEventListener("click", () => copyQuote(clip)));
    $$("[data-ask]", body).forEach((btn) => btn.addEventListener("click", () => {
      const q = btn.dataset.ask;
      $("#heroInput").value = q;
      runSearch(q, { scroll: true });
    }));
  }

  // ---------- Arama ----------
  let searchTimer = null;

  async function runSearch(query, { scroll = true } = {}) {
    const q = (query || "").trim();
    if (!q) return;
    setStatus("Aranıyor...", true);
    try {
      const data = await api(`/api/search?q=${encodeURIComponent(q)}&limit=8`);
      if (!data.results || !data.results.length) {
        setStatus("Sonuç yok", false);
        $("#answerBody").innerHTML = `<div class="empty-answer"><div><strong>Bu soruya hiçbir kesit uymuyor.</strong><span>Daha kısa bir kelime dene: “kesme”, “ses”, “dikey”, “ihraç”.</span></div></div>`;
        return;
      }
      openClip(data.results[0].clip.id, { scroll, updateUrl: true });
      setStatus(`${data.results[0].clip.topic_label} · ${fmtTime(data.results[0].clip.duration)}`);
    } catch (err) {
      console.error(err);
      setStatus("Arama hatası", false);
      toast(err.message, true);
    }
  }

  // ---------- Zaman çizgisi / kurgu salonu ----------
  function loadTimeline() {
    try {
      const raw = JSON.parse(localStorage.getItem("kesit-timeline") || "[]");
      if (!Array.isArray(raw)) return [];
      const valid = new Set(state.clips.map((c) => c.id));
      return raw.filter((id) => valid.has(id)).slice(0, 12);
    } catch {
      return [];
    }
  }

  function saveTimeline() {
    try {
      localStorage.setItem("kesit-timeline", JSON.stringify(state.timeline));
    } catch {
      // private mode vb.
    }
  }

  function toggleAdd(id, btn) {
    const idx = state.timeline.indexOf(id);
    if (idx >= 0) {
      state.timeline.splice(idx, 1);
      toast("Zaman çizgisinden çıkarıldı.");
    } else {
      if (state.timeline.length >= 12) {
        toast("Birleştirme için en fazla 12 kesit ekleyebilirsin.", true);
        return;
      }
      state.timeline.push(id);
      toast("Kesit zaman çizgisine eklendi.");
    }
    saveTimeline();
    renderTimeline();
    renderShelf();
    renderClipGrid();
    if (state.current && state.current.id === id) renderAnswer();
  }

  function renderTimeline() {
    const list = $("#timelineList");
    const empty = $("#timelineEmpty");
    const total = state.timeline.reduce((sum, id) => {
      const c = state.clips.find((x) => x.id === id);
      return sum + (c ? c.duration : 0);
    }, 0);
    $("#timelineTotal").textContent = fmtTime(total);

    if (!state.timeline.length) {
      list.innerHTML = "";
      empty.hidden = false;
    } else {
      empty.hidden = true;
      list.innerHTML = state.timeline.map((id, i) => {
        const c = state.clips.find((x) => x.id === id);
        if (!c) return "";
        return `
          <div class="tl-item" data-tl="${escapeHtml(c.id)}">
            <div class="tl-index">${i + 1}</div>
            <img class="tl-thumb" src="${escapeHtml(thumbUrl(c))}" alt="">
            <div class="tl-title">
              <strong>${escapeHtml(c.title)}</strong>
              <span>${escapeHtml(c.source.channel)} · ${escapeHtml(c.topic_label)} · ${fmtTime(c.duration)}</span>
            </div>
            <div class="tl-controls">
              <button type="button" data-up="${escapeHtml(c.id)}" ${i === 0 ? "disabled" : ""} aria-label="Yukarı taşı">↑</button>
              <button type="button" data-down="${escapeHtml(c.id)}" ${i === state.timeline.length - 1 ? "disabled" : ""} aria-label="Aşağı taşı">↓</button>
              <button type="button" data-remove="${escapeHtml(c.id)}" aria-label="Çıkar">×</button>
            </div>
          </div>
        `;
      }).join("");
    }

    const has = state.timeline.length > 0;
    $("#playSequence").disabled = !has;
    $("#compose").disabled = !has;
  }

  function renderShelf() {
    const q = state.shelfQuery.trim().toLowerCase();
    const items = state.clips.filter((c) => {
      if (!q) return true;
      return [c.title, c.topic_label, c.caption, c.takeaway, c.quote, c.source.channel, c.source.title, ...(c.terms || []), ...(c.questions || [])]
        .join(" ")
        .toLowerCase()
        .includes(q);
    });
    const box = $("#shelfList");
    if (!items.length) {
      box.innerHTML = `<div class="shelf-empty">Rafta böyle bir klip yok.</div>`;
      return;
    }
    box.innerHTML = items.map((c) => {
      const added = state.timeline.includes(c.id);
      return `
        <div class="shelf-item ${added ? "added" : ""}">
          <img class="shelf-thumb" src="${escapeHtml(thumbUrl(c))}" alt="">
          <div class="shelf-info">
            <strong>${escapeHtml(c.title)}</strong>
            <span>${escapeHtml(c.source.channel)} · ${escapeHtml(c.topic_label)} · ${fmtTime(c.duration)}</span>
          </div>
          <button class="shelf-add ${added ? "added" : ""}" type="button" data-add="${escapeHtml(c.id)}" aria-label="${added ? "Çıkar" : "Ekle"}">${added ? "✓" : "+"}</button>
        </div>
      `;
    }).join("");
  }

  function moveClip(id, dir) {
    const idx = state.timeline.indexOf(id);
    const next = idx + dir;
    if (idx < 0 || next < 0 || next >= state.timeline.length) return;
    [state.timeline[idx], state.timeline[next]] = [state.timeline[next], state.timeline[idx]];
    saveTimeline();
    renderTimeline();
    renderShelf();
  }

  function removeClip(id) {
    state.timeline = state.timeline.filter((x) => x !== id);
    saveTimeline();
    renderTimeline();
    renderShelf();
    toast("Kesit çıkarıldı.");
  }

  // ---------- Oynatma ----------
  function playSequence() {
    if (!state.timeline.length) return;
    const modal = $("#playerModal");
    const video = $("#sequenceVideo");
    const info = $("#sequenceInfo");
    modal.hidden = false;
    document.body.style.overflow = "hidden";
    state.sequenceIndex = 0;
    loadSequenceStep();
    video.play().catch(() => {});
  }

  function loadSequenceStep() {
    const video = $("#sequenceVideo");
    const info = $("#sequenceInfo");
    const id = state.timeline[state.sequenceIndex];
    const c = state.clips.find((x) => x.id === id);
    if (!c) return;
    video.src = fileUrl(c);
    info.textContent = `${state.sequenceIndex + 1} / ${state.timeline.length} · ${c.title} · ${fmtTime(c.duration)}`;
  }

  // ---------- Birleştirme ----------
  async function composeVideo() {
    if (!state.timeline.length) return;
    const status = $("#composeStatus");
    const result = $("#composeResult");
    status.classList.remove("error");
    status.textContent = "Video birleştiriliyor... Bu birkaç saniye sürebilir.";
    result.innerHTML = "";
    $("#playSequence").disabled = true;
    $("#compose").disabled = true;
    try {
      const data = await api("/api/compose", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ ids: state.timeline, transition: $("#transitionSelect").value }),
      });
      status.textContent = "Birleştirme tamamlandı.";
      result.innerHTML = `
        <video controls preload="metadata">
          <source src="${escapeHtml(data.url)}" type="video/mp4">
        </video>
        <a href="${escapeHtml(data.url)}" download>↓ Birleştirilmiş videoyu indir (${fmtTime(data.duration)})</a>
      `;
      toast("Video birleştirildi ve hazır.");
    } catch (err) {
      console.error(err);
      status.classList.add("error");
      status.textContent = err.message || "Birleştirme başarısız oldu.";
      toast(err.message, true);
    } finally {
      $("#playSequence").disabled = !state.timeline.length;
      $("#compose").disabled = !state.timeline.length;
    }
  }

  // ---------- Olaylar ----------
  function wireEvents() {
    $("#heroSearch").addEventListener("submit", (e) => {
      e.preventDefault();
      const input = $("#heroInput");
      runSearch(input.value, { scroll: true });
    });

    $("#navSearch").addEventListener("click", () => {
      $("#heroInput").focus();
      $("#top").scrollIntoView({ behavior: "smooth", block: "start" });
    });

    $("#heroInput").addEventListener("input", (e) => {
      clearTimeout(searchTimer);
      const value = e.target.value.trim();
      if (value.length < 2) return;
      searchTimer = setTimeout(() => runSearch(value, { scroll: false }), 320);
    });

    $("#suggestedChips").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-question]");
      if (!btn) return;
      const q = btn.dataset.question;
      $("#heroInput").value = q;
      runSearch(q, { scroll: true });
    });

    $("#filters").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-topic]");
      if (!btn) return;
      state.filter = btn.dataset.topic;
      renderFilters();
      renderClipGrid();
    });

    $("#sourceGrid").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-source]");
      if (!btn) return;
      const source = state.sources.find((s) => s.id === btn.dataset.source);
      const first = state.clips.find((c) => c.source.video_id === source.id);
      if (first) openClip(first.id, { scroll: true });
    });

    $("#clipGrid").addEventListener("click", (e) => {
      const openBtn = e.target.closest("[data-open]");
      if (openBtn) {
        openClip(openBtn.dataset.open, { scroll: true });
        return;
      }
      const addBtn = e.target.closest("[data-add]");
      if (addBtn) toggleAdd(addBtn.dataset.add, addBtn);
    });

    $("#shelfList").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-add]");
      if (!btn) return;
      toggleAdd(btn.dataset.add, btn);
    });

    $("#shelfSearch").addEventListener("input", (e) => {
      state.shelfQuery = e.target.value;
      renderShelf();
    });

    $("#timelineList").addEventListener("click", (e) => {
      const up = e.target.closest("[data-up]");
      const down = e.target.closest("[data-down]");
      const remove = e.target.closest("[data-remove]");
      if (up) moveClip(up.dataset.up, -1);
      else if (down) moveClip(down.dataset.down, 1);
      else if (remove) removeClip(remove.dataset.remove);
    });

    $("#clearTimeline").addEventListener("click", () => {
      if (!state.timeline.length) return;
      if (!confirm("Zaman çizgisini temizlemek istediğinize emin misiniz?")) return;
      state.timeline = [];
      saveTimeline();
      renderTimeline();
      renderShelf();
      toast("Zaman çizgisi temizlendi.");
    });

    $("#playSequence").addEventListener("click", playSequence);
    $("#compose").addEventListener("click", composeVideo);

    $("#closePlayer").addEventListener("click", closePlayer);
    $("#playerModal").addEventListener("click", (e) => {
      if (e.target.id === "playerModal") closePlayer();
    });
    $("#sequenceVideo").addEventListener("ended", () => {
      if (state.sequenceIndex < state.timeline.length - 1) {
        state.sequenceIndex += 1;
        loadSequenceStep();
        $("#sequenceVideo").play().catch(() => {});
      }
    });

    $("#scrollStudio").addEventListener("click", () => {
      $("#kurgu").scrollIntoView({ behavior: "smooth", block: "start" });
    });

    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && !$("#playerModal").hidden) closePlayer();
    });

    window.addEventListener("resize", () => {
      clearTimeout(placeAside._t);
      placeAside._t = setTimeout(placeAside, 120);
    });
    window.matchMedia("(min-width: 981px)").addEventListener("change", placeAside);
  }

  function closePlayer() {
    const video = $("#sequenceVideo");
    video.pause();
    video.removeAttribute("src");
    video.load();
    $("#playerModal").hidden = true;
    document.body.style.overflow = "";
  }

  // Başlangıç
  init();
})();
