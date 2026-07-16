// Standalone script for /podcast. Not loaded by templates/index.html and does
// not touch static/app.js -- kept fully independent of the existing UI.
(function () {
  "use strict";

  const IN_PROGRESS_EPISODE_STATUSES = new Set(["pending", "downloading", "processing"]);
  let episodePollTimer = null;
  let progressTicker = null;
  let latestEpisodes = [];

  // ---------- Tabs ----------

  function showTab(name) {
    document.querySelectorAll(".ps-tab").forEach((el) => {
      el.classList.toggle("hidden", el.id !== "tab-" + name);
    });
    document.querySelectorAll(".ps-nav-link").forEach((el) => {
      el.classList.toggle("active", el.dataset.tab === name);
    });
    if (name === "review") loadReviewTab();
    if (name === "clips") loadClipsTab();
    if (name === "performance") loadPerformanceTab();
    if (name === "preferences") loadPreferencesTab();
  }

  document.querySelectorAll(".ps-nav-link").forEach((link) => {
    link.addEventListener("click", (e) => {
      e.preventDefault();
      showTab(link.dataset.tab);
    });
  });

  // ---------- Helpers ----------

  function escapeHtml(value) {
    return String(value == null ? "" : value).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));
  }

  function formatSeconds(totalSeconds) {
    if (totalSeconds == null) return "";
    const s = Math.max(0, Math.round(totalSeconds));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return `${m}:${String(rem).padStart(2, "0")}`;
  }

  function formatDuration(totalSeconds) {
    const s = Math.max(0, Math.round(totalSeconds));
    const m = Math.floor(s / 60);
    const rem = s % 60;
    return m === 0 ? `${rem}s` : `${m}m ${String(rem).padStart(2, "0")}s`;
  }

  // Rough heuristic for total pipeline time (download + transcribe + AI rank),
  // not a measured figure -- it's the best estimate available client-side and
  // sharpens once the episode's audio/video duration is known post-download.
  function estimateTotalSeconds(episode) {
    const overhead = 25; // setup, AI provider round-trips, misc
    if (!episode.duration) return 90; // duration not known yet -- generic placeholder scale
    const transcribeSeconds = episode.duration * 0.6;
    const chunkCount = Math.max(1, Math.ceil(episode.duration / 600));
    const rankSeconds = chunkCount * 12;
    return overhead + transcribeSeconds + rankSeconds;
  }

  const EPISODE_STAGE_LABELS = {
    pending: "Queued",
    downloading: "Downloading video",
    processing: "Transcribing & ranking viral moments",
  };

  function episodeProgress(episode) {
    const createdAtMs = episode.created_at ? new Date(episode.created_at).getTime() : Date.now();
    const elapsedSeconds = Math.max(0, (Date.now() - createdAtMs) / 1000);
    const totalEstimate = estimateTotalSeconds(episode);
    // Clamp so the bar never looks stuck at 0% right after creation nor claims
    // 100% before the server actually reports "ready".
    const pct = Math.max(4, Math.min(96, Math.round((elapsedSeconds / totalEstimate) * 100)));
    const remainingSeconds = Math.max(5, totalEstimate - elapsedSeconds);

    return {
      pct,
      stageLabel: EPISODE_STAGE_LABELS[episode.status] || episode.status,
      elapsedText: `Elapsed ${formatDuration(elapsedSeconds)}`,
      etaText: episode.duration ? `~${formatDuration(remainingSeconds)} remaining` : "Estimating time remaining…",
    };
  }

  async function fetchJson(url, options) {
    const response = await fetch(url, options);
    let data = {};
    try {
      data = await response.json();
    } catch (e) {
      data = {};
    }
    if (!response.ok) {
      throw new Error(data.error || `Request failed (${response.status})`);
    }
    return data;
  }

  // ---------- Style catalog (visual preset/template card grids) ----------
  //
  // Cards mirror the main app's template-picker language (accent-colored 9:16
  // preview swatch + name + description) but live entirely in this file/sheet.

  function presetCardHtml(preset, selected) {
    const lines = (preset.preview_lines || []).slice(0, 3)
      .map((line) => `<span>${escapeHtml(line)}</span>`).join("");
    return `
      <div class="ps-template-card ${selected ? "selected" : ""}" data-kind="preset" data-id="${escapeHtml(preset.id)}"
           style="--tpl-accent:${escapeHtml(preset.accent || "")}; --tpl-bg:${escapeHtml(preset.background || "")};"
           role="button" tabindex="0" title="${escapeHtml(preset.prompt_guidance || "")}">
        <div class="ps-template-preview">${lines}</div>
        <div class="ps-template-copy">
          <strong>${escapeHtml(preset.name)}</strong>
          <small>${escapeHtml(preset.caption_style || preset.subtitle || "")}</small>
        </div>
      </div>
    `;
  }

  function templateCardHtml(tpl, selected) {
    return `
      <div class="ps-template-card ${selected ? "selected" : ""}" data-kind="template" data-id="${escapeHtml(tpl.id)}"
           style="--tpl-accent:${escapeHtml(tpl.accent || "")}; --tpl-bg:${escapeHtml(tpl.background || "")};"
           role="button" tabindex="0" title="${escapeHtml(tpl.prompt_guidance || "")}">
        <div class="ps-template-preview">
          <span class="ps-template-preview-title">${escapeHtml(tpl.preview_title || "")}</span>
          <span class="ps-template-preview-caption">${escapeHtml(tpl.preview_caption || "")}</span>
        </div>
        <div class="ps-template-copy">
          <strong>${escapeHtml(tpl.name)}</strong>
          <small>${escapeHtml(tpl.hook_strategy || tpl.subtitle || "")}</small>
        </div>
      </div>
    `;
  }

  function selectCard(grid, hiddenInput, id) {
    hiddenInput.value = id;
    grid.querySelectorAll(".ps-template-card").forEach((card) => {
      card.classList.toggle("selected", card.dataset.id === id);
    });
  }

  function wireCardGrid(gridId, hiddenInputId) {
    const grid = document.getElementById(gridId);
    const hiddenInput = document.getElementById(hiddenInputId);
    grid.addEventListener("click", (e) => {
      const card = e.target.closest(".ps-template-card");
      if (card) selectCard(grid, hiddenInput, card.dataset.id);
    });
    grid.addEventListener("keydown", (e) => {
      if (e.key !== "Enter" && e.key !== " ") return;
      const card = e.target.closest(".ps-template-card");
      if (card) {
        e.preventDefault();
        selectCard(grid, hiddenInput, card.dataset.id);
      }
    });
  }

  async function loadStyleCatalog() {
    try {
      const catalog = await fetchJson("/podcast/style-catalog");
      const presetInput = document.getElementById("ep-preset");
      const templateInput = document.getElementById("ep-template");
      const presetGrid = document.getElementById("preset-grid");
      const templateGrid = document.getElementById("template-grid");

      presetGrid.innerHTML = catalog.quick_presets
        .map((p) => presetCardHtml(p, p.id === presetInput.value)).join("");
      templateGrid.innerHTML = catalog.edit_templates
        .map((t) => templateCardHtml(t, t.id === templateInput.value)).join("");

      document.getElementById("preset-count").textContent = `${catalog.quick_presets.length} styles`;
      document.getElementById("template-count").textContent = `${catalog.edit_templates.length} styles`;

      wireCardGrid("preset-grid", "ep-preset");
      wireCardGrid("template-grid", "ep-template");
    } catch (e) {
      // Non-fatal: form still works with the default preset_id/edit_template_id.
    }
  }

  // ---------- Episodes tab ----------

  function episodeStatusBadge(status) {
    return `<span class="ps-badge ${escapeHtml(status)}">${escapeHtml(status)}</span>`;
  }

  function episodeCardHtml(ep) {
    const inProgress = IN_PROGRESS_EPISODE_STATUSES.has(ep.status);
    const progress = inProgress ? episodeProgress(ep) : null;
    return `
      <div class="ps-episode-card">
        <h3>${escapeHtml(ep.title)}</h3>
        ${episodeStatusBadge(ep.status)}
        <p class="ps-empty" style="margin-top:8px;">
          ${ep.actual_reel_count || 0} / ${ep.target_reel_count || 0} segments found
          ${ep.duration ? " · " + formatSeconds(ep.duration) : ""}
        </p>
        ${progress ? `
          <div class="ps-progress">
            <div class="ps-progress-track">
              <div class="ps-progress-fill" style="width:${progress.pct}%;"></div>
            </div>
            <div class="ps-progress-meta">
              <span>${escapeHtml(progress.stageLabel)} &middot; ${escapeHtml(progress.elapsedText)}</span>
              <span>${escapeHtml(progress.etaText)}</span>
            </div>
          </div>
        ` : ""}
        ${ep.error_message ? `<p class="ps-empty" style="color: var(--coral);">${escapeHtml(ep.error_message)}</p>` : ""}
      </div>
    `;
  }

  function renderEpisodes(episodes) {
    const container = document.getElementById("episode-list");
    if (!episodes.length) {
      container.innerHTML = '<p class="ps-empty">No episodes yet — create one above.</p>';
      return;
    }
    container.innerHTML = episodes.map(episodeCardHtml).join("");
  }

  // Re-paints progress bars/ETA every second from the last-fetched episode
  // list (no network call) so they tick smoothly between the 4s status polls.
  function tickEpisodeProgress() {
    if (document.getElementById("tab-episodes").classList.contains("hidden")) return;
    renderEpisodes(latestEpisodes);
  }

  function startProgressTicker() {
    if (progressTicker) return;
    progressTicker = setInterval(tickEpisodeProgress, 1000);
  }

  function stopProgressTicker() {
    if (!progressTicker) return;
    clearInterval(progressTicker);
    progressTicker = null;
  }

  async function loadEpisodes() {
    try {
      const data = await fetchJson("/podcast/episodes");
      latestEpisodes = data.episodes || [];
      renderEpisodes(latestEpisodes);
      populateEpisodeSelectors(latestEpisodes);

      const anyInProgress = latestEpisodes.some((ep) => IN_PROGRESS_EPISODE_STATUSES.has(ep.status));
      if (anyInProgress) {
        startProgressTicker();
        if (!episodePollTimer) {
          episodePollTimer = setTimeout(() => {
            episodePollTimer = null;
            loadEpisodes();
          }, 4000);
        }
      } else {
        stopProgressTicker();
      }
    } catch (e) {
      document.getElementById("episode-list").innerHTML =
        `<p class="ps-empty">Failed to load episodes: ${escapeHtml(e.message)}</p>`;
    }
  }

  function populateEpisodeSelectors(episodes) {
    const options = episodes
      .map((ep) => `<option value="${ep.id}">${escapeHtml(ep.title)}</option>`)
      .join("");
    ["review-episode-select", "clips-episode-select"].forEach((id) => {
      const select = document.getElementById(id);
      const previous = select.value;
      select.innerHTML = options || '<option value="">No episodes yet</option>';
      if (previous && episodes.some((ep) => String(ep.id) === previous)) {
        select.value = previous;
      }
    });
  }

  const episodeForm = document.getElementById("episode-form");
  episodeForm.addEventListener("submit", async (e) => {
    e.preventDefault();
    const errorEl = document.getElementById("episode-form-error");
    errorEl.textContent = "";
    const formData = new FormData(episodeForm);
    try {
      await fetchJson("/podcast/episodes", { method: "POST", body: formData });
      episodeForm.reset();
      selectCard(document.getElementById("preset-grid"), document.getElementById("ep-preset"), document.getElementById("ep-preset").value);
      selectCard(document.getElementById("template-grid"), document.getElementById("ep-template"), document.getElementById("ep-template").value);
      loadEpisodes();
    } catch (err) {
      errorEl.textContent = err.message;
      errorEl.style.color = "var(--coral)";
    }
  });

  // ---------- Review tab ----------

  function starRow(segmentId, currentRating) {
    let html = '<div class="ps-star-row">';
    for (let i = 1; i <= 5; i++) {
      html += `<span class="ps-star ${i <= (currentRating || 0) ? "filled" : ""}" data-segment="${segmentId}" data-rating="${i}">&#9733;</span>`;
    }
    html += "</div>";
    return html;
  }

  function renderSegments(segments) {
    const container = document.getElementById("segment-list");
    if (!segments.length) {
      container.innerHTML = '<p class="ps-empty">No segments yet. Processing may still be running.</p>';
      return;
    }
    container.innerHTML = segments
      .map((seg) => `
        <div class="ps-segment-card" data-segment-id="${seg.id}">
          <div class="ps-segment-meta">
            <div>
              <span class="ps-score">${Math.round(seg.viral_score || 0)}</span>
              ${episodeStatusBadge(seg.status)}
              <span class="ps-empty">${formatSeconds(seg.start_time)}&ndash;${formatSeconds(seg.end_time)}</span>
            </div>
            <p>${escapeHtml(seg.suggested_hook || seg.transcript || "")}</p>
          </div>
          <div class="ps-segment-actions">
            ${starRow(seg.id, seg.user_rating)}
            <div>
              <button class="ps-btn secondary" data-action="approve" data-segment="${seg.id}">Approve</button>
              <button class="ps-btn danger" data-action="reject" data-segment="${seg.id}">Reject</button>
            </div>
            <button class="ps-btn" data-action="generate-clip" data-segment="${seg.id}">Generate clip</button>
          </div>
        </div>
      `)
      .join("");
  }

  async function loadSegmentsForEpisode(episodeId) {
    const container = document.getElementById("segment-list");
    if (!episodeId) {
      container.innerHTML = '<p class="ps-empty">Pick an episode to review its segments.</p>';
      return;
    }
    container.innerHTML = '<p class="ps-empty">Loading&hellip;</p>';
    try {
      const data = await fetchJson(`/podcast/episodes/${encodeURIComponent(episodeId)}/segments`);
      renderSegments(data.segments || []);
    } catch (e) {
      container.innerHTML = `<p class="ps-empty">Failed to load segments: ${escapeHtml(e.message)}</p>`;
    }
  }

  function loadReviewTab() {
    const select = document.getElementById("review-episode-select");
    loadSegmentsForEpisode(select.value);
  }

  document.getElementById("review-episode-select").addEventListener("change", (e) => {
    loadSegmentsForEpisode(e.target.value);
  });

  document.getElementById("segment-list").addEventListener("click", async (e) => {
    const star = e.target.closest(".ps-star");
    if (star) {
      await patchSegment(star.dataset.segment, { user_rating: Number(star.dataset.rating) });
      loadReviewTab();
      return;
    }
    const actionBtn = e.target.closest("button[data-action]");
    if (!actionBtn) return;
    const segmentId = actionBtn.dataset.segment;
    const action = actionBtn.dataset.action;
    if (action === "approve") {
      await patchSegment(segmentId, { status: "approved" });
      loadReviewTab();
    } else if (action === "reject") {
      await patchSegment(segmentId, { status: "rejected" });
      loadReviewTab();
    } else if (action === "generate-clip") {
      actionBtn.textContent = "Generating…";
      actionBtn.disabled = true;
      try {
        await fetchJson(`/podcast/segments/${encodeURIComponent(segmentId)}/generate-clip`, { method: "POST" });
      } finally {
        actionBtn.textContent = "Generate clip";
        actionBtn.disabled = false;
      }
    }
  });

  async function patchSegment(segmentId, payload) {
    try {
      await fetchJson(`/podcast/segments/${encodeURIComponent(segmentId)}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload),
      });
    } catch (e) {
      // Surfaced implicitly by the review list not updating; keep UI responsive.
    }
  }

  // ---------- Clips tab ----------

  function renderClips(clips) {
    const container = document.getElementById("clip-grid");
    if (!clips.length) {
      container.innerHTML = '<p class="ps-empty">No clips generated yet.</p>';
      return;
    }
    container.innerHTML = clips
      .map((clip) => `
        <div class="ps-clip-card">
          ${clip.file_url ? `<video src="${escapeHtml(clip.file_url)}" controls preload="metadata"></video>` : ""}
          <h3>${escapeHtml(clip.title || "Untitled clip")}</h3>
          ${episodeStatusBadge(clip.status)}
          ${clip.error_message ? `<p class="ps-empty" style="color: var(--coral);">${escapeHtml(clip.error_message)}</p>` : ""}
        </div>
      `)
      .join("");
  }

  async function loadClipsForEpisode(episodeId) {
    const container = document.getElementById("clip-grid");
    if (!episodeId) {
      container.innerHTML = '<p class="ps-empty">Pick an episode to see its generated clips.</p>';
      return;
    }
    container.innerHTML = '<p class="ps-empty">Loading&hellip;</p>';
    try {
      const data = await fetchJson(`/podcast/clips?episode_id=${encodeURIComponent(episodeId)}`);
      renderClips(data.clips || []);
    } catch (e) {
      container.innerHTML = `<p class="ps-empty">Failed to load clips: ${escapeHtml(e.message)}</p>`;
    }
  }

  function loadClipsTab() {
    const select = document.getElementById("clips-episode-select");
    loadClipsForEpisode(select.value);
  }

  document.getElementById("clips-episode-select").addEventListener("change", (e) => {
    loadClipsForEpisode(e.target.value);
  });

  // ---------- Preferences tab ----------

  const PREF_LABELS = [
    ["pref_hooks", "Hooks"],
    ["pref_comedy", "Comedy"],
    ["pref_insights", "Insights"],
    ["pref_emotional", "Emotional"],
    ["pref_controversial", "Controversial"],
    ["pref_quotable", "Quotable"],
  ];

  async function loadPreferencesTab() {
    const panel = document.getElementById("preferences-panel");
    panel.innerHTML = '<p class="ps-empty">Loading&hellip;</p>';
    try {
      const [prefs, instructions] = await Promise.all([
        fetchJson("/podcast/preferences"),
        fetchJson("/podcast/preferences/instructions"),
      ]);
      const bars = PREF_LABELS.map(([key, label]) => {
        const pct = Math.round((prefs[key] || 0) * 100);
        return `
          <div class="ps-pref-bar-row">
            <span class="ps-pref-bar-label">${label}</span>
            <div class="ps-pref-bar-track"><div class="ps-pref-bar-fill" style="width:${pct}%;"></div></div>
            <span class="ps-empty">${pct}%</span>
          </div>
        `;
      }).join("");
      panel.innerHTML = `
        ${bars}
        <p class="ps-empty" style="margin-top:12px;">
          Based on ${prefs.data_points || 0} rated segment${prefs.data_points === 1 ? "" : "s"}.
          Target duration: ${prefs.preferred_min_duration}-${prefs.preferred_max_duration}s.
        </p>
        <div class="ps-pref-instructions">${escapeHtml(instructions.instructions || "")}</div>
      `;
    } catch (e) {
      panel.innerHTML = `<p class="ps-empty">Failed to load preferences: ${escapeHtml(e.message)}</p>`;
    }
  }

  // ---------- Performance tab (reuses the existing analytics/posts data) ----------
  //
  // Drawn with plain <canvas> rather than a vendored charting library, so this
  // page has no third-party JS dependency at all.

  function drawBarChart(canvas, labels, values) {
    const ctx = canvas.getContext("2d");
    const width = canvas.width;
    const height = canvas.height;
    ctx.clearRect(0, 0, width, height);

    if (!values.length) {
      ctx.fillStyle = "#8e929c";
      ctx.font = "13px sans-serif";
      ctx.fillText("No published posts tracked yet.", 16, 24);
      return;
    }

    const paddingLeft = 44;
    const paddingBottom = 60;
    const paddingTop = 16;
    const paddingRight = 16;
    const chartWidth = width - paddingLeft - paddingRight;
    const chartHeight = height - paddingTop - paddingBottom;
    const maxValue = Math.max(1, ...values);
    const barGap = 14;
    const barWidth = Math.max(8, chartWidth / values.length - barGap);

    // Axis line.
    ctx.strokeStyle = "#27292f";
    ctx.beginPath();
    ctx.moveTo(paddingLeft, paddingTop);
    ctx.lineTo(paddingLeft, paddingTop + chartHeight);
    ctx.lineTo(paddingLeft + chartWidth, paddingTop + chartHeight);
    ctx.stroke();

    // Y-axis labels (0 and max).
    ctx.fillStyle = "#8e929c";
    ctx.font = "11px sans-serif";
    ctx.textAlign = "right";
    ctx.fillText(String(maxValue), paddingLeft - 8, paddingTop + 10);
    ctx.fillText("0", paddingLeft - 8, paddingTop + chartHeight);

    values.forEach((value, i) => {
      const barHeight = (value / maxValue) * chartHeight;
      const x = paddingLeft + i * (barWidth + barGap) + barGap / 2;
      const y = paddingTop + chartHeight - barHeight;

      ctx.fillStyle = "#d6ff45";
      ctx.fillRect(x, y, barWidth, barHeight);

      ctx.fillStyle = "#f5f5f2";
      ctx.textAlign = "center";
      ctx.font = "11px sans-serif";
      ctx.fillText(String(value), x + barWidth / 2, y - 6);

      ctx.save();
      ctx.translate(x + barWidth / 2, paddingTop + chartHeight + 14);
      ctx.rotate(-Math.PI / 6);
      ctx.textAlign = "right";
      ctx.fillStyle = "#8e929c";
      ctx.fillText(labels[i], 0, 0);
      ctx.restore();
    });
  }

  async function loadPerformanceTab() {
    const statsEl = document.getElementById("performance-stats");
    try {
      const data = await fetchJson("/api/analytics/posts");
      const posts = data.posts || [];
      const totalViews = posts.reduce((sum, p) => sum + (p.views || 0), 0);
      const totalLikes = posts.reduce((sum, p) => sum + (p.likes || 0), 0);

      statsEl.innerHTML = `
        <div class="ps-stat"><div class="value">${posts.length}</div><div class="label">Tracked posts</div></div>
        <div class="ps-stat"><div class="value">${totalViews.toLocaleString()}</div><div class="label">Total views</div></div>
        <div class="ps-stat"><div class="value">${totalLikes.toLocaleString()}</div><div class="label">Total likes</div></div>
      `;

      const top = posts.slice(0, 8);
      drawBarChart(
        document.getElementById("performance-chart"),
        top.map((p) => (p.title || "Untitled").slice(0, 16)),
        top.map((p) => p.views || 0)
      );
    } catch (e) {
      statsEl.innerHTML = `<p class="ps-empty">Failed to load performance data: ${escapeHtml(e.message)}</p>`;
    }
  }

  // ---------- Init ----------

  loadStyleCatalog();
  loadEpisodes();
})();
