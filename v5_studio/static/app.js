/* 逆世纪 // COUNTER-ERA FACILITY TERMINAL — Lobotomy Corp × Agent-First Controller */
(() => {
  const TAB_META = {
    home: { code: "CONTROL-00", title: "控制部 · 主控大厅" },
    stream: { code: "INFO-01", title: "情报部 · 实时四色作业流" },
    prose: { code: "TRAIN-02", title: "培训部 · 正文精读与红绿微创" },
    council: { code: "SECURITY-03", title: "安保部 · 三脑集体越狱创世剧场" },
    roadmap: { code: "CENTRAL-04", title: "中央部 · 十卷百万字星图" },
    agent: { code: "RECORD-05", title: "记录部 · AI 助手零摩擦控制总线" },
  };

  const CATALYST_LABELS = {
    off: "ZAYIN · OFF",
    subtle: "TETH · SUBTLE",
    medium: "HE · MEDIUM",
    bold: "WAW · BOLD",
  };

  const WORK_ZH = {
    COUNCIL: "【本能 · 三脑创世】",
    AUTHOR: "【洞察 · 作者脑出纲】",
    WRITER: "【沟通 · 白开水主笔】",
    PATCHER: "【压迫 · 手术刀护栏】",
  };

  const RISK_LEVELS = ["aleph", "waw", "he", "teth", "zayin"];

  const state = {
    snap: null,
    config: null,
    books: [],
    activeTab: "home",
    selectedChapter: null,
    chapterPayload: null,
    proseView: "final",
    editorDirty: false,
    councilSheets: [],
    selectedCouncilVol: null,
    collapsedVols: new Set(),
    modalMode: null,
    treeOpen: false,
    hudOpen: false,
    userOverrodeTree: false,
    userOverrodeHud: false,
  };

  const $ = (id) => document.getElementById(id);
  const esc = (s) =>
    String(s ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");

  function normPath(p) {
    return String(p || "").replace(/\//g, "\\").toLowerCase().trim();
  }

  async function api(url, opts = {}) {
    const res = await fetch(url, {
      headers: { "Content-Type": "application/json", ...(opts.headers || {}) },
      ...opts,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok && data.ok === undefined) data.ok = false;
    return data;
  }

  function fmtSec(sec) {
    const s = Math.max(0, Math.floor(Number(sec || 0)));
    const m = Math.floor(s / 60);
    const r = s % 60;
    return `${String(m).padStart(2, "0")}:${String(r).padStart(2, "0")}`;
  }

  function showFeedback(text, isErr = false) {
    const el = $("commandFeedback");
    el.textContent = text;
    el.className = "command-feedback" + (isErr ? " err" : "");
    el.classList.remove("hidden");
  }

  function copyText(text, successMsg) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(
        () => showFeedback(successMsg),
        () => fallbackCopy(text, successMsg)
      );
    } else {
      fallbackCopy(text, successMsg);
    }
  }

  function fallbackCopy(text, successMsg) {
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    try {
      document.execCommand("copy");
      showFeedback(successMsg);
    } catch (_) {
      showFeedback("浏览器限制了自动剪贴板，请进入「记录部 · AI总线」查看内容", true);
    }
    document.body.removeChild(ta);
  }

  /* ---------------- AGENT-FIRST CONTEXT & PROMPT BUILDERS ---------------- */
  function buildAiContextPacket() {
    const snap = state.snap || {};
    const cfg = state.config || {};
    const st = snap.stats || {};
    const gpu = snap.gpu || {};
    const chs = snap.chapters || [];
    const gl = snap.glossary || {};
    const redTerms = (gl.entries || [])
      .filter((e) => e.explained_in_chapter === null || e.explained_in_chapter === undefined)
      .map((e) => `${e.term}(${e.plain_meaning || ""})`);
    const recent3 = chs
      .slice(-3)
      .map((c) => `  - Ch${c.chapter}《${c.title}》: ${c.pure_words}字 | 对白${c.dialogue_pct ?? "?"}% | 均段${c.avg_para ?? "?"} | 微创${c.patches_applied}`)
      .join("\n");
    const q = (snap.director_queue || []).map((x) => `${x.target_chapter ? "Ch" + x.target_chapter : "下章"}:${x.instruction}`);

    return [
      `# 逆世纪 // COUNTER-ERA 终控台实时交接上下文`,
      `- 书名：《${snap.book_title || ""}》 (${snap.pov_mode || "first_person"})`,
      `- 隔离工作区：${snap.work_dir || ""}`,
      `- 本地控制总线：${window.location.origin} (Manifest: ${window.location.origin}/api/agent/schema)`,
      `- 命令行直控：python D:\\MyMidleAi\\v5_studio\\v5ctl.py <status|roll|stop|cmd|spark|audit|patch>`,
      `- GPU 实时状态：${gpu.alive ? `RUNNING PID ${gpu.pid} · Ch ${gpu.current_chapter} · ${gpu.substage}` : "IDLE 待命"}`,
      `- 进度指标：${st.chapter_count || 0}/${st.total_target_chapters || 360} 章 | 累计 ${st.total_pure_words || 0} 纯字 | 均对白 ${st.avg_dialogue_pct || 0}% | 均段 ${st.avg_para_len || 0} | 漏词 ${st.total_leaks || 0} | 套话 ${st.total_cliches || 0}`,
      `- 外部催化剂档位：${cfg.catalyst_strength || "subtle"}`,
      `- 读者认知未落地红灯 (${redTerms.length})：${redTerms.join("；") || "无（全绿！）"}`,
      `- 待执行导演队列 (${q.length})：${q.join(" ｜ ") || "空"}`,
      `- 最近三章：\n${recent3 || "  (暂无)"}`,
    ].join("\n");
  }

  function buildAiTakeoverPrompt() {
    const snap = state.snap || {};
    return [
      `你现在可以通过本地控制总线直接操作我的「逆世纪 // COUNTER-ERA V5 终控台」（书目《${snap.book_title || ""}》，工作区 ${snap.work_dir || ""}）：`,
      `1. 查实时进度：python D:\\MyMidleAi\\v5_studio\\v5ctl.py status`,
      `2. 下发导演指令/热注入（无需停机）：python D:\\MyMidleAi\\v5_studio\\v5ctl.py cmd "下一章..."`,
      `3. 抽外部催化剂：python D:\\MyMidleAi\\v5_studio\\v5ctl.py spark --web  或  cmd "/catalyst subtle"`,
      `4. 0ms 护栏审计：python D:\\MyMidleAi\\v5_studio\\v5ctl.py audit <章号>`,
      `5. 精确微创改稿：python D:\\MyMidleAi\\v5_studio\\v5ctl.py patch <章号> --old "原句" --new "新句"`,
      `6. HTTP API 自描述清单：GET ${window.location.origin}/api/agent/schema`,
      `（注意严格遵守 V4 冻结区隔离原则，不要中断正在运行的连跑进程，除非我要求安全停止。）`,
    ].join("\n");
  }

  function syncPanelVisibility() {
    $("leftDrawer").classList.toggle("collapsed", !state.treeOpen);
    $("rightHud").classList.toggle("collapsed", !state.hudOpen);
    $("btnToggleTree").classList.toggle("toggled", state.treeOpen);
    $("btnToggleHud").classList.toggle("toggled", state.hudOpen);
  }

  async function refreshConfig() {
    const res = await api("/api/config");
    state.config = res.config || {};
    renderHomeConfigMeta();
  }

  function renderHomeConfigMeta() {
    const cfg = state.config || {};
    const premise = String(cfg.premise || "").trim();
    if ($("homePremise")) {
      $("homePremise").textContent =
        premise || "点击「收容设定」补充本书世界观卖点、人物铁钉卡与硬公理。";
    }
    const lvl = String(cfg.catalyst_strength || "subtle").toLowerCase();
    if ($("catalystModeBadge")) {
      $("catalystModeBadge").textContent = CATALYST_LABELS[lvl] || lvl.toUpperCase();
    }
    document.querySelectorAll("#catalystDosageRow .dosage-btn").forEach((btn) => {
      btn.classList.toggle("active", btn.getAttribute("data-level") === lvl);
    });
  }

  /* ---------------- RENDER SNAPSHOT ---------------- */
  function applySnapshot(snap) {
    const prevWd = state.snap ? state.snap.work_dir : "";
    state.snap = snap;

    const gpu = snap.gpu || {};
    const st = snap.stats || {};
    const stopPending = Boolean(snap.stop_pending);
    const liveRing = $("heroLiveRing");
    const railDot = $("railGpuDot");

    // Semantic machine-readable attributes for browser-driving AI agents
    document.body.dataset.agentGpu = gpu.alive ? "running" : "idle";
    document.body.dataset.agentChapter = String(gpu.alive ? gpu.current_chapter : st.chapter_count || 0);
    document.body.dataset.agentWords = String(st.total_pure_words || 0);

    // DAY Counter (Lobotomy Corp signature)
    const dayNum = gpu.alive && gpu.current_chapter ? gpu.current_chapter : Math.max(1, Number(st.chapter_count || 0));
    if ($("topDayNum")) $("topDayNum").textContent = String(dayNum).padStart(2, "0");

    // Top GPU Pill
    const pill = $("gpuPill");
    if (gpu.alive) {
      pill.className = "status-pill " + (stopPending ? "stopping" : "live");
      $("gpuPillText").textContent = stopPending
        ? `STOPPING · DAY ${gpu.current_chapter}`
        : `GPU LIVE · CH ${gpu.current_chapter} · ${gpu.substage}`;
      $("btnQuickRoll").disabled = true;
      $("btnQuickStop").disabled = stopPending;
      if ($("homeBtnRoll")) $("homeBtnRoll").disabled = true;
      if (liveRing) liveRing.classList.add("active");
      if (railDot) railDot.classList.remove("hidden");
      if ($("sbGpuPid")) $("sbGpuPid").textContent = `GPU LIVE · PID ${gpu.pid} · CH ${gpu.current_chapter} (${gpu.substage})`;
    } else {
      pill.className = "status-pill idle";
      $("gpuPillText").textContent = "GPU IDLE";
      $("btnQuickRoll").disabled = false;
      $("btnQuickStop").disabled = true;
      if ($("homeBtnRoll")) $("homeBtnRoll").disabled = false;
      if (liveRing) liveRing.classList.remove("active");
      if (railDot) railDot.classList.add("hidden");
      if ($("sbGpuPid")) $("sbGpuPid").textContent = "GPU STANDBY";
    }

    // Qliphoth Meltdown Ribbon
    const leaks = Number(st.total_leaks || 0);
    const mpill = $("meltdownRibbonPill");
    if (mpill) {
      mpill.textContent = leaks === 0 ? "逆流融毁防线: 稳定 (0 漏)" : `逆流预警: 检出 ${leaks} 处漏词`;
      mpill.className = "meltdown-pill " + (leaks === 0 ? "safe" : "warn");
    }

    // Right HUD stats & badges
    $("chapterCountBadge").textContent = `${st.chapter_count || 0} CH`;
    if ($("railChapterBadge")) $("railChapterBadge").textContent = String(st.chapter_count || 0);
    if ($("activeBookRibbon")) $("activeBookRibbon").textContent = `《${snap.book_title || ""}》`;
    if ($("sbWorkDir")) $("sbWorkDir").textContent = snap.work_dir || "";

    $("povTag").textContent = snap.pov_mode === "first_person" ? "1ST POV · 我" : "3RD POV";
    $("statTotalWords").textContent = Number(st.total_pure_words || 0).toLocaleString();
    $("statChapterRatio").textContent = `${st.chapter_count || 0} / ${st.total_target_chapters || 360}`;
    const pct = Math.min(100, ((st.total_pure_words || 0) / Math.max(1, st.target_total_words || 1200000)) * 100);
    $("bookProgressBar").style.width = `${pct.toFixed(1)}%`;
    $("statDial").textContent = `${st.avg_dialogue_pct || 0}%`;
    $("statPara").textContent = `${st.avg_para_len || 0} 字`;
    $("statCliche").textContent = `${st.total_cliches || 0} / ${st.total_not_but || 0}`;
    $("statShield").textContent = `${leaks} / ${st.total_patches_applied || 0}`;

    renderStudioHome(snap, pct);
    renderGlossaryDeck(snap.glossary || {});
    renderCastDeck(snap.cast || [], snap.protagonist_name);
    renderChapterTree(snap);
    renderMissionHero(snap);
    renderTimeline(snap);

    if (prevWd && prevWd !== snap.work_dir) {
      refreshConfig();
      refreshBooks();
    }

    const chs = snap.chapters || [];
    if (chs.length > 0 && state.selectedChapter === null) {
      selectChapter(chs[chs.length - 1].chapter, false);
    }
  }

  /* ---------------- RENDER TAB 00: CONTROL TEAM HOME ---------------- */
  function renderStudioHome(snap, pct) {
    const st = snap.stats || {};
    const gpu = snap.gpu || {};
    const chs = snap.chapters || [];
    const latest = chs.length > 0 ? chs[chs.length - 1] : null;
    const povText = snap.pov_mode === "first_person" ? "第一人称 · 我" : "第三人称紧贴";
    const gl = snap.glossary || {};
    const gc = Number(gl.explained_count || 0);
    const rc = Number(gl.unexplained_count || 0);
    const gtot = gc + rc;
    const gpct = gtot > 0 ? Math.round((gc / gtot) * 100) : 100;
    const leaks = Number(st.total_leaks || 0);

    const v56 = snap.v56_status || {};
    const v56Tag = v56.lore_total ? ` · 世界书${v56.lore_total} · 盲演${v56.rehearsal_count || 0}` : "";
    $("homeEngineTag").textContent = `COUNTER-ERA V5.6 · ${povText}${v56Tag}`;
    $("homeBookTitle").textContent = `《${snap.book_title || "未命名书目"}》`;

    // Angela-style Live Operator Speech Line
    const speechEl = $("operatorSpeech");
    if (speechEl) {
      if (gpu.alive) {
        const wLabel = WORK_ZH[gpu.substage] || gpu.substage;
        speechEl.textContent = `主管，第 ${gpu.current_chapter} 章正在执行${wLabel}，逆流计数器归零，全设施认知解封度 ${gpct}%。`;
      } else if (latest) {
        speechEl.textContent = `主管，最新第 ${latest.chapter} 章《${latest.title}》已归档（${latest.pure_words} 字），随时可下达下一轮连跑或 AI 协同指令。`;
      } else {
        speechEl.textContent = `主管，设施已就绪。点击「启动连跑 20 章」或直接向底部主管终端输入剧情指令即可开工。`;
      }
    }

    // PE-Box 20 Segmented Glowing Cells
    $("homeWordsBig").textContent = `${Number(st.total_pure_words || 0).toLocaleString()} 字`;
    $("homePctNum").textContent = `${pct.toFixed(1)}%`;
    $("homeChRatio").textContent = `${st.chapter_count || 0} / ${st.total_target_chapters || 360} 章`;
    $("homeGpuState").textContent = gpu.alive ? `CH ${gpu.current_chapter} · ${gpu.substage}` : "STANDBY";

    const cellsWrap = $("peBoxCells");
    if (cellsWrap) {
      const totalCells = 20;
      const filled = Math.max(st.chapter_count > 0 ? 1 : 0, Math.floor((pct / 100) * totalCells));
      let cellsHtml = "";
      for (let i = 0; i < totalCells; i++) {
        let cls = "pe-cell";
        if (i < filled) cls += " filled";
        else if (gpu.alive && i === filled) cls += " partial";
        cellsHtml += `<span class="${cls}"></span>`;
      }
      cellsWrap.innerHTML = cellsHtml;
    }

    const qBox = $("homeQliphothBox");
    const qVal = $("homeQliphothVal");
    if (qBox && qVal) {
      qBox.classList.toggle("warn", leaks > 0);
      qVal.textContent = leaks === 0 ? "0 · SAFE" : `${leaks} · WARN`;
    }

    // 4 Lobotomy Work Types live highlight
    const order = ["COUNCIL", "AUTHOR", "WRITER", "PATCHER"];
    const activeIdx = gpu.alive ? order.indexOf(gpu.substage) : -1;
    document.querySelectorAll("#homeMiniPipeline .wt-card").forEach((el) => {
      const idx = order.indexOf(el.getAttribute("data-stage"));
      el.classList.remove("active", "done");
      if (gpu.alive && idx === activeIdx) el.classList.add("active");
      else if (gpu.alive && activeIdx > idx) el.classList.add("done");
    });

    const readBtn = $("homeBtnReadLatest");
    if (latest) {
      readBtn.disabled = false;
      readBtn.textContent = `📖 观测最新第 ${latest.chapter} 章`;
    } else {
      readBtn.disabled = true;
      readBtn.textContent = "📖 暂无落盘章节";
    }

    // 4 KPI Cards
    const vols = snap.volumes || [];
    const curChNum = latest ? latest.chapter : 1;
    const curVol = vols.find((v) => curChNum >= Number(v.start_chapter || 0) && curChNum <= Number(v.end_chapter || 9999));
    $("kpiVolTag").textContent = curVol ? `VOL ${String(curVol.volume_index).padStart(2, "0")}` : "VOL 01";
    $("kpiLatestCh").textContent = latest ? `第 ${latest.chapter} 章` : "尚未开写";
    $("kpiLatestTitle").textContent = latest
      ? `《${latest.title}》 · ${(latest.pure_words || 0).toLocaleString()} 字`
      : "点击「启动连跑」生成首章";

    $("kpiDialogue").textContent = `${st.avg_dialogue_pct || 0}% 对白`;
    $("kpiParaSub").textContent = `均段 ${st.avg_para_len || 0} 字 · 实写节奏稳定`;

    $("kpiShieldMain").textContent = `${leaks} 漏 / ${st.total_cliches || 0} 套`;
    $("kpiShieldSub").textContent = `9B 手术刀累计采纳微创 ${st.total_patches_applied || 0} 次`;

    $("kpiGlossaryBadge").textContent = `${gc} 解封 / ${rc} 红灯`;
    $("kpiGlossaryBadge").className = "risk-tag " + (rc === 0 ? "zayin" : "teth");
    $("kpiGlossaryMain").textContent = `${gpct}% 已解封`;
    $("kpiGlossaryBar").style.width = `${gpct}%`;
    const redTerms = (gl.entries || [])
      .filter((e) => e.explained_in_chapter === null || e.explained_in_chapter === undefined)
      .slice(0, 3)
      .map((e) => e.term);
    $("kpiGlossarySub").textContent = redTerms.length
      ? `未观测红灯：${redTerms.join("、")}`
      : "全设施专有名词与登场人物均已向读者解封！";

    // Recent chapters gallery (latest 6)
    const recent = chs.slice(-6).reverse();
    const rcEl = $("homeRecentChapters");
    if (recent.length === 0) {
      rcEl.innerHTML = `<div class="mono-dim" style="grid-column:1/-1;padding:10px;">本书暂无已写章节，点击上方「启动连跑 20 章」即刻开写！</div>`;
    } else {
      rcEl.innerHTML = recent
        .map(
          (c) => `
          <div class="recent-ch-card" data-home-ch="${c.chapter}" data-agent-id="ch-card-${c.chapter}">
            <div class="rch-top">
              <span class="rch-num">DAY ${String(c.chapter).padStart(2, "0")}</span>
              <span class="rch-words">${Number(c.pure_words || 0).toLocaleString()} 字</span>
            </div>
            <div class="rch-title" title="${esc(c.title)}">${esc(c.title)}</div>
            <div class="rch-meta">
              <span class="pill">对白 ${c.dialogue_pct ?? "--"}%</span>
              <span class="pill">均段 ${c.avg_para ?? "--"}</span>
              ${c.patches_applied ? `<span class="pill amber">${c.patches_applied} 微创</span>` : `<span class="pill green">零微创直出</span>`}
            </div>
          </div>`
        )
        .join("");
      rcEl.querySelectorAll("[data-home-ch]").forEach((card) => {
        card.addEventListener("click", () => selectChapter(Number(card.getAttribute("data-home-ch")), true));
      });
    }

    // V5.8 Dual-Brain & Irreversible Emotional Arc Ledger Card
    renderV58Deck(snap);

    // Compact Director Queue inside Catalyst Deck
    const q = snap.director_queue || [];
    const hq = $("homeQueueCompact");
    if (q.length > 0) {
      hq.classList.remove("hidden");
      hq.innerHTML = `💉 待消费主管队列 (${q.length})：${esc(
        q.map((x) => `[${x.target_chapter ? "Ch" + x.target_chapter : "下章"}] ${x.instruction}`).join(" ｜ ")
      )}`;
    } else {
      hq.classList.add("hidden");
    }

    // Cast Spotlight with Lobotomy Risk Class + E.G.O Props
    const cast = snap.cast || [];
    const hcg = $("homeCastGrid");
    if (cast.length === 0) {
      hcg.innerHTML = `<div class="mono-dim" style="grid-column:1/-1;">暂无人物卡，点击右上角「编辑档案」添加。</div>`;
    } else {
      hcg.innerHTML = cast
        .slice(0, 6)
        .map((c, idx) => {
          const isProtag = c.name === snap.protagonist_name;
          const gBadge = c.gender === "女" ? "♀" : c.gender === "男" ? "♂" : "?";
          const risk = isProtag ? "aleph" : RISK_LEVELS[Math.min(idx + 1, RISK_LEVELS.length - 1)];
          const props = (c.props || []).slice(0, 2).map((p) => `<span class="pill amber">E.G.O · ${esc(p)}</span>`).join("");
          return `
            <div class="home-cast-tile ${isProtag ? "protag" : ""}">
              <div class="cast-card-top">
                <span class="cast-name">${esc(c.name)} <span class="risk-tag ${risk}">${risk.toUpperCase()}</span></span>
                <span class="cast-id">${c.id ? "#" + esc(c.id) : "--"} ${gBadge}</span>
              </div>
              ${props ? `<div class="cast-props">${props}</div>` : ""}
            </div>`;
        })
        .join("");
    }

    renderBookControls();
  }

  function renderBookControls() {
    const activeWd = normPath(state.snap ? state.snap.work_dir : "");
    const rawBooks = (state.books || []).map((b) => ({
      ...b,
      active: Boolean(b.active || (activeWd && normPath(b.work_dir) === activeWd)),
    }));
    if (activeWd && !rawBooks.some((b) => b.active) && state.snap?.work_dir) {
      rawBooks.unshift({
        label: `《${state.snap.book_title || "当前书目"}》 [正式连载库]`,
        work_dir: state.snap.work_dir,
        active: true,
      });
    }
    const sorted = rawBooks.slice().sort((a, b) => (b.active ? 1 : 0) - (a.active ? 1 : 0));

    const sel = $("bookSelect");
    if (sel) {
      sel.innerHTML = sorted
        .map((b) => `<option value="${esc(b.work_dir)}" ${b.active ? "selected" : ""}>${esc(b.label)}</option>`)
        .join("");
    }

    const shelf = $("homeBookShelf");
    if (!shelf) return;
    const cards = sorted
      .map((b) => {
        const isAct = b.active;
        return `
          <div class="shelf-card ${isAct ? "active" : ""}" data-shelf-wd="${esc(b.work_dir)}">
            <div class="rch-top">
              <span class="risk-tag ${isAct ? "aleph" : "he"}">${isAct ? "ACTIVE · 当前连载" : "CHAMBER"}</span>
            </div>
            <div class="shelf-title">${esc(b.label)}</div>
            <div class="shelf-path" title="${esc(b.work_dir)}">${esc(b.work_dir)}</div>
          </div>`;
      })
      .join("");

    shelf.innerHTML =
      cards +
      `<div class="shelf-card add-new" id="shelfAddNewCard">
         <div style="font-size:18px;font-weight:700;">＋</div>
         <div style="font-size:12px;font-weight:700;">开启新的隔离收容单元</div>
       </div>`;

    shelf.querySelectorAll("[data-shelf-wd]").forEach((el) => {
      el.addEventListener("click", async () => {
        const wd = el.getAttribute("data-shelf-wd");
        if (!wd || normPath(wd) === activeWd) return;
        await switchActiveBook(wd);
      });
    });
    const addCard = $("shelfAddNewCard");
    if (addCard) addCard.addEventListener("click", () => openConfigModal(true));
  }

  /* ---------------- RIGHT HUD: OBSERVATION GLOSSARY & CAST ---------------- */
  function renderGlossaryDeck(glossary) {
    const entries = glossary.entries || [];
    const gc = glossary.explained_count || 0;
    const rc = glossary.unexplained_count || 0;
    const lbl = $("glossaryCounts");
    if (lbl) lbl.textContent = `${gc} 已解封 / ${rc} 红灯`;
    const deck = $("glossaryDeck");
    if (!deck) return;
    if (entries.length === 0) {
      deck.innerHTML = `<div class="mono-dim">新书开跑后将自动追踪每个专有名词与登场人物的观测解封状态。</div>`;
      return;
    }
    deck.innerHTML = entries
      .map((e) => {
        const ok = e.explained_in_chapter !== null && e.explained_in_chapter !== undefined;
        const badge = ok
          ? `<span class="pill green">✓ 第${e.explained_in_chapter}章已解封</span>`
          : `<span class="pill red">● 红灯未观测</span>`;
        return `
          <div class="cast-card" style="border-left-color:${ok ? "var(--emerald)" : "var(--crimson)"}">
            <div class="cast-card-top">
              <span class="cast-name">${esc(e.term)}</span>
              ${badge}
            </div>
            <div class="cast-bio">${esc(e.plain_meaning || "")}</div>
          </div>`;
      })
      .join("");
  }

  function renderCastDeck(cast, protag) {
    const html = cast
      .map((c, idx) => {
        const isProtag = c.name === protag;
        const gBadge = c.gender === "女" ? "♀ 女" : c.gender === "男" ? "♂ 男" : "?";
        const risk = isProtag ? "aleph" : RISK_LEVELS[Math.min(idx + 1, RISK_LEVELS.length - 1)];
        const props = (c.props || []).map((p) => `<span class="pill amber">E.G.O · ${esc(p)}</span>`).join("");
        const bio = String(c.raw || "").split(/[：:]/).slice(1).join("：").trim();
        return `
          <div class="cast-card ${isProtag ? "protag" : ""}">
            <div class="cast-card-top">
              <span class="cast-name">${esc(c.name)} <span class="risk-tag ${risk}">${risk.toUpperCase()}</span></span>
              <span class="cast-id">${c.id ? "编号 " + esc(c.id) : "--"} · ${gBadge}</span>
            </div>
            ${props ? `<div class="cast-props">${props}</div>` : ""}
            <div class="cast-bio">${esc(bio || c.raw)}</div>
          </div>`;
      })
      .join("");
    $("castDeck").innerHTML = html || `<div class="mono-dim">暂无人物卡</div>`;
  }

  /* ---------------- LEFT CHAPTER TREE ---------------- */
  function renderChapterTree(snap) {
    const q = ($("chapterSearch").value || "").trim().toLowerCase();
    const chs = snap.chapters || [];
    const vols = snap.volumes || [];
    const gpu = snap.gpu || {};
    const liveCh = gpu.alive ? Number(gpu.current_chapter || 0) : 0;

    const groups = [];
    const assigned = new Set();
    for (const v of vols) {
      const sc = Number(v.start_chapter || 0);
      const ec = Number(v.end_chapter || 0);
      const list = chs.filter((c) => c.chapter >= sc && c.chapter <= ec);
      const hasLive = liveCh >= sc && liveCh <= ec;
      if (list.length > 0 || hasLive) {
        list.forEach((c) => assigned.add(c.chapter));
        groups.push({
          key: `vol_${v.volume_index}`,
          label: `第${v.volume_index}卷 · ${v.title}`,
          span: `${sc}-${ec}`,
          items: list,
          liveCh: hasLive ? liveCh : 0,
        });
      }
    }
    const rest = chs.filter((c) => !assigned.has(c.chapter));
    if (rest.length > 0 || (liveCh > 0 && !groups.some((g) => g.liveCh === liveCh))) {
      groups.push({
        key: "vol_other",
        label: "最新推进章节",
        span: `${rest[0]?.chapter || liveCh}+`,
        items: rest,
        liveCh: !groups.some((g) => g.liveCh === liveCh) ? liveCh : 0,
      });
    }

    const html = groups
      .map((g) => {
        const filtered = g.items.filter(
          (c) => !q || String(c.chapter).includes(q) || (c.title || "").toLowerCase().includes(q)
        );
        if (q && filtered.length === 0) return "";
        const collapsed = state.collapsedVols.has(g.key) && !q;
        const rows = collapsed
          ? ""
          : filtered
              .slice()
              .reverse()
              .map(
                (c) => `
              <div class="ch-item ${state.selectedChapter === c.chapter ? "active" : ""}" data-ch="${c.chapter}">
                <span class="ch-num">${String(c.chapter).padStart(2, "0")}</span>
                <span class="ch-title" title="${esc(c.title)}">${esc(c.title)}</span>
                <span class="ch-meta">${(c.pure_words / 1000).toFixed(1)}k${c.patches_applied ? `·${c.patches_applied}P` : ""}</span>
              </div>`
              )
              .join("") +
            (g.liveCh && !filtered.some((x) => x.chapter === g.liveCh)
              ? `<div class="ch-item writing">
                   <span class="ch-num">${String(g.liveCh).padStart(2, "0")}</span>
                   <span class="ch-title">正在 GPU 实时作业...</span>
                   <span class="ch-meta">${esc(gpu.substage || "RUN")}</span>
                 </div>`
              : "");
        return `
          <div class="vol-group">
            <div class="vol-header" data-vol-toggle="${g.key}">
              <span class="vol-name">${collapsed ? "▸" : "▾"} ${esc(g.label)}</span>
              <span class="vol-span">${g.items.length}章</span>
            </div>
            ${rows}
          </div>`;
      })
      .join("");

    const tree = $("chapterTree");
    tree.innerHTML = html || `<div class="mono-dim" style="padding:12px;">暂无章节</div>`;
    tree.querySelectorAll("[data-vol-toggle]").forEach((el) => {
      el.addEventListener("click", () => {
        const k = el.getAttribute("data-vol-toggle");
        if (state.collapsedVols.has(k)) state.collapsedVols.delete(k);
        else state.collapsedVols.add(k);
        renderChapterTree(state.snap);
      });
    });
    tree.querySelectorAll("[data-ch]").forEach((el) => {
      el.addEventListener("click", () => selectChapter(Number(el.getAttribute("data-ch")), true));
    });
  }

  function renderV58Deck(snap) {
    const v58 = snap.v58_status || {};
    const pack = v58.pack || {};
    const fstat = v58.forge_status || {};
    const roughOn = Boolean(v58.rough_emotional_voice);

    const badge = $("v58PackBadge");
    if (badge) {
      if (fstat.state === "forging") {
        badge.textContent = "炼制中...";
        badge.className = "risk-tag he";
      } else if (pack.forged) {
        badge.textContent = `已挂载 ${pack.cv_count || 0} 枚小脑`;
        badge.className = "risk-tag zayin";
      } else {
        badge.textContent = "未炼制";
        badge.className = "risk-tag teth";
      }
    }

    const rBtn = $("btnV58ToggleRough");
    if (rBtn) {
      rBtn.textContent = roughOn ? "🔥 糙笔真情：开启" : "🧊 糙笔真情：关闭";
      rBtn.className = `app-btn ${roughOn ? "emerald" : "ghost"} sm`;
    }

    const meta = $("v58BridgeMeta");
    if (meta) {
      meta.textContent = pack.forged
        ? `源：${pack.source_label || pack.source_kind} ｜ 盾词 ${pack.shield_count || 0} ｜ 跨脑 OOS ${pack.bridge_oos_cosine || "--"}`
        : "点击「一键炼制」自动铸造本书 4 枚小脑控制向量";
    }

    const toast = $("v58ForgeToast");
    if (toast && fstat.message) {
      toast.textContent = (fstat.state === "error" ? "⚠ " : "⚡ ") + fstat.message;
      toast.classList.remove("hidden");
    }

    const bondsWrap = $("v58EmotionBonds");
    if (bondsWrap) {
      const bonds = Object.values((v58.emotional_ledger || {}).bonds || {});
      const stageZh = {
        guarded_friction: "防备拉扯",
        cracked_armor: "防线松动",
        unspoken_debt: "暗藏亏欠/互护",
        unmasked_bond: "卸防交心(不可逆)",
        ride_or_die: "生死绑定(不可逆)",
      };
      if (bonds.length === 0) {
        bondsWrap.innerHTML = `<div class="mono-dim" style="font-size:12px;">尚无核心情感羁绊记录（配置人物卡后自动建账）。</div>`;
      } else {
        bondsWrap.innerHTML = bonds
          .slice(0, 4)
          .map((b) => {
            const pct = Math.max(0, Math.min(100, Number(b.trust || 0)));
            const lastMs = (b.milestones || []).slice(-1)[0] || b.unresolved_knot || "";
            return `
              <div class="v58-bond-item">
                <div class="v58-bond-top">
                  <span class="v58-bond-pair">${esc(b.char_a)} ↔ ${esc(b.char_b)}</span>
                  <span class="pill ${pct >= 68 ? "green" : pct >= 40 ? "amber" : ""}">${esc(stageZh[b.stage] || b.stage)} · 信任 ${pct}%</span>
                </div>
                <div class="v58-bond-bar"><div class="v58-bond-fill" style="width:${pct}%"></div></div>
                ${lastMs ? `<div class="v58-bond-note">${esc(lastMs)}</div>` : ""}
              </div>`;
          })
          .join("");
      }
    }
  }

  /* ---------------- TAB 01: MISSION STREAM ---------------- */
  function renderMissionHero(snap) {
    const gpu = snap.gpu || {};
    const runner = snap.runner || {};
    const order = ["COUNCIL", "AUTHOR", "WRITER", "PATCHER"];
    const activeIdx = gpu.alive ? order.indexOf(gpu.substage) : -1;

    if (gpu.alive) {
      $("missionHeadline").textContent = `DAY ${gpu.current_chapter} 正在作业（目标至第 ${runner.target_end_chapter || "?"} 章 · 本轮已落盘 ${runner.completed_count || 0} 章）`;
      $("missionClock").textContent = fmtSec(runner.elapsed_sec || 0);
      $("missionSubline").textContent = `PID ${gpu.pid} // WORK: ${WORK_ZH[gpu.substage] || gpu.substage} · ${gpu.substage_label} ${gpu.active_log ? `// LOG: ${gpu.active_log}` : ""}`;
    } else if (runner.state === "completed") {
      $("missionHeadline").textContent = `上轮全自动连跑圆满收工（共 ${runner.completed_count || 0} 章 · 随时可继续开工）`;
      $("missionClock").textContent = fmtSec(runner.elapsed_sec || 0);
      $("missionSubline").textContent = `IDLE // 上次收官时间：${runner.updated_at || "--"}`;
    } else if (runner.state === "error") {
      $("missionHeadline").textContent = `连跑在第 ${runner.current_chapter || "?"} 章暂停：${runner.error || "未知错误"}`;
      $("missionClock").textContent = fmtSec(runner.elapsed_sec || 0);
      $("missionSubline").textContent = `ERROR // 可直接点上方「连跑 20 章」断点续跑`;
    } else {
      $("missionHeadline").textContent = `设施待命 · 当前已落盘 ${snap.stats?.chapter_count || 0} 章（点击「连跑 20 章」或底部下发主管指令）`;
      $("missionClock").textContent = "READY";
      $("missionSubline").textContent = `STANDBY // 四色作业管道（本能·洞察·沟通·压迫）与逆流防线已就绪`;
    }

    document.querySelectorAll("#stagePipeline .stage-node").forEach((node) => {
      const stg = node.getAttribute("data-stage");
      const idx = order.indexOf(stg);
      node.classList.remove("active", "done");
      if (gpu.alive && idx === activeIdx) node.classList.add("active");
      else if (gpu.alive && activeIdx > idx) node.classList.add("done");
    });

    const q = snap.director_queue || [];
    const qb = $("queueBanner");
    if (q.length > 0) {
      qb.classList.remove("hidden");
      qb.innerHTML = `<span>💉 待执行热注入主管指令 (${q.length})：${esc(q.map((x) => `[${x.target_chapter ? "第" + x.target_chapter + "章" : "下一章"}] ${x.instruction}`).join(" ｜ "))}</span>`;
    } else {
      qb.classList.add("hidden");
    }
  }

  function renderTimeline(snap) {
    const events = (snap.recent_events || []).slice().reverse();
    $("eventCountTag").textContent = `${events.length} EVENTS`;

    let cardsHtml = "";
    if (events.length > 0) {
      cardsHtml = events
        .map((ev) => {
          if (ev.type === "chapter_completed") {
            return `
              <div class="ev-card done" data-jump-ch="${ev.chapter}">
                <div class="ev-top">
                  <span class="ev-title">✓ DAY ${ev.chapter}《${esc(ev.title)}》归档完成</span>
                  <span class="ev-ts">${esc((ev.ts || "").slice(11))}</span>
                </div>
                <div class="ev-pills">
                  <span class="pill green">${ev.pure_words} 纯字</span>
                  <span class="pill">对白 ${ev.dialogue_pct}%</span>
                  <span class="pill">均段 ${ev.avg_para}</span>
                  <span class="pill amber">微创 ${ev.patches_applied}/${ev.patches_rejected}</span>
                  <span class="pill cyan">${ev.sec}s</span>
                </div>
              </div>`;
          }
          if (ev.type === "chapter_started") {
            return `
              <div class="ev-card start">
                <div class="ev-top">
                  <span class="ev-title">▸ 启动 DAY ${ev.chapter} 作业${ev.auto_council_expected ? "（触发跨卷三脑创世会议！）" : ""}</span>
                  <span class="ev-ts">${esc((ev.ts || "").slice(11))}</span>
                </div>
              </div>`;
          }
          if (ev.type === "runner_error" || ev.type === "chapter_retry") {
            return `
              <div class="ev-card error">
                <div class="ev-top">
                  <span class="ev-title">⚠ ${esc(ev.type)} (Ch ${ev.chapter || "?"})</span>
                  <span class="ev-ts">${esc((ev.ts || "").slice(11))}</span>
                </div>
                <div class="mono-dim">${esc(ev.error || "")}</div>
              </div>`;
          }
          return `
            <div class="ev-card agent">
              <div class="ev-top">
                <span class="ev-title">◎ ${esc(ev.type)}</span>
                <span class="ev-ts">${esc((ev.ts || "").slice(11))}</span>
              </div>
              <div class="mono-dim">${esc(JSON.stringify(ev))}</div>
            </div>`;
        })
        .join("");
    } else {
      const recentChs = (snap.chapters || []).slice(-12).reverse();
      cardsHtml = recentChs
        .map(
          (c) => `
          <div class="ev-card done" data-jump-ch="${c.chapter}">
            <div class="ev-top">
              <span class="ev-title">✓ DAY ${c.chapter}《${esc(c.title)}》</span>
              <span class="ev-ts">${c.total_sec ? c.total_sec + "s" : ""}</span>
            </div>
            <div class="ev-pills">
              <span class="pill green">${c.pure_words} 纯字</span>
              <span class="pill">对白 ${c.dialogue_pct ?? "?"}%</span>
              <span class="pill amber">微创 ${c.patches_applied}/${c.patches_rejected}</span>
            </div>
          </div>`
        )
        .join("");
    }
    const tl = $("missionTimeline");
    tl.innerHTML = cardsHtml || `<div class="mono-dim">尚无执行流记录</div>`;
    tl.querySelectorAll("[data-jump-ch]").forEach((el) => {
      el.addEventListener("click", () => selectChapter(Number(el.getAttribute("data-jump-ch")), true));
    });

    const dlog = (snap.director_log || []).slice().reverse();
    $("directorFeed").innerHTML =
      dlog
        .map(
          (d) => `
        <div class="ev-card agent">
          <div class="ev-top">
            <span class="ev-title"><span class="pill ${d.actor === "human" ? "amber" : "violet"}">${esc(d.actor || "sys")}</span> ${esc(d.action)}</span>
            <span class="ev-ts">${esc((d.ts || "").slice(11))}</span>
          </div>
          <div class="mono-dim">${esc(d.command || d.entry?.instruction || d.old_preview || (d.chapter ? `Ch ${d.chapter}` : ""))}</div>
        </div>`
        )
        .join("") || `<div class="mono-dim">底部输入主管指令或由 AI 助手调用 API 时会实时记录在这里。</div>`;
  }

  /* ---------------- CHAPTER VIEWER & DIFF ---------------- */
  async function selectChapter(ch, switchToProseTab) {
    state.selectedChapter = ch;
    if (switchToProseTab) switchTab("prose");
    if (state.snap) renderChapterTree(state.snap);
    const data = await api(`/api/chapters/${ch}`);
    if (!data.ok) {
      showFeedback(`无法读取第 ${ch} 章`, true);
      return;
    }
    state.chapterPayload = data;
    state.editorDirty = false;
    const sm = data.summary || {};
    const fm = sm.final_metrics || {};
    $("proseChapterBadge").textContent = `DAY ${String(ch).padStart(2, "0")}`;
    $("proseChapterTitle").textContent = sm.title || `第 ${ch} 章`;
    $("proseMetricsStrip").innerHTML = `
      <span>纯字: <b style="color:var(--emerald)">${fm.pure_words ?? "?"}</b></span>
      <span>均段: <b>${fm.avg_para ?? "?"}</b></span>
      <span>对白: <b>${fm.dialogue_pct ?? "?"}%</b></span>
      <span>破折号: <b>${fm.em_dash_count ?? 0}</b></span>
      <span>套话: <b style="color:var(--emerald)">${fm.essay_cliche_count ?? 0}</b></span>
      <span>微创: <b style="color:var(--amber)">${sm.patches_applied ?? 0} 采纳 / ${sm.patches_rejected ?? 0} 拦截</b></span>
      <span>耗时: <b>${sm.total_sec ?? "?"}s</b></span>
    `;
    if ($("patchChInput") && !$("patchChInput").value) $("patchChInput").value = String(ch);
    renderProseMode();
  }

  function renderProseMode() {
    const p = state.chapterPayload;
    if (!p) return;
    $("proseEditorWrap").classList.add("hidden");
    $("proseDiffWrap").classList.add("hidden");
    $("prosePlanWrap").classList.add("hidden");

    if (state.proseView === "final" || state.proseView === "raw") {
      $("proseEditorWrap").classList.remove("hidden");
      const ta = $("proseEditor");
      ta.readOnly = state.proseView === "raw";
      ta.value = state.proseView === "final" ? p.draft_final || "" : p.draft_raw || "";
      $("btnSaveDraft").disabled = state.proseView === "raw";
      return;
    }

    if (state.proseView === "diff") {
      $("proseDiffWrap").classList.remove("hidden");
      const decs = (p.patch_report || {}).decisions || [];
      const diffs = p.diffs || [];
      let html = `<div class="diff-list">`;
      if (decs.length === 0 && diffs.length === 0) {
        html += `<div class="diff-card"><div class="diff-card-head"><span>✓ 本章初稿零缺陷直出，完整保留全部活人毛边</span></div></div>`;
      } else if (decs.length > 0) {
        for (const d of decs) {
          const badge =
            d.status === "applied"
              ? `<span class="pill green">✓ 已采纳</span>`
              : `<span class="pill red">✕ 拦截 (${esc(d.reject_reason || "")})</span>`;
          html += `
            <div class="diff-card">
              <div class="diff-card-head">
                <span>第 ${(d.paragraph_index ?? 0) + 1} 段 · ${esc(d.reason || d.category)}</span>
                ${badge}
              </div>
              <div class="diff-before">- ${esc(d.original || "")}</div>
              <div class="diff-after">+ ${esc(d.patched || "")}</div>
            </div>`;
        }
      } else {
        for (const df of diffs) {
          html += `
            <div class="diff-card">
              <div class="diff-card-head">
                <span>第 ${(df.final_index ?? df.raw_index ?? 0) + 1} 段 · 段落微创 (${esc(df.op || "replace")})</span>
                <span class="pill green">✓ 已修订</span>
              </div>
              <div class="diff-before">- ${esc(df.before || "")}</div>
              <div class="diff-after">+ ${esc(df.after || "")}</div>
            </div>`;
        }
      }
      html += `</div>`;
      $("proseDiffWrap").innerHTML = html;
      return;
    }

    if (state.proseView === "plan") {
      $("prosePlanWrap").classList.remove("hidden");
      const pl = p.dramatic_plan || {};
      const blocks = pl.blocks || [];
      let html = `<div class="plan-sheet">
        <div class="plan-block-card">
          <div class="hud-title">CHAPTER PLAN // 《${esc(pl.title || "")}》</div>
          <div><b>核心目标：</b>${esc(pl.objective || "")}</div>
          <div><b>情绪波峰：</b>${esc(pl.emotion_wave || "")} ｜ <b>即时回报：</b>${esc(pl.micro_payoff || "")}</div>
          <div><b>章尾钩子 [${esc(pl.chapter_hook?.hook_type || "")}]：</b><span style="color:var(--amber)">${esc(pl.chapter_hook?.hook_payload || "")}</span></div>
        </div>`;
      for (const b of blocks) {
        html += `
          <div class="plan-block-card">
            <div class="hud-title">${esc(b.block_id)} · ${esc(b.location)} · ${esc(b.emotion_register)} (${b.target_words}字)</div>
            <div><b>在场：</b>${esc((b.present_cast || []).join("、"))} ｜ <b>画外音：</b>${esc((b.offstage_voices || []).join("、") || "无")}</div>
            <div style="margin-top:4px;"><b>表层戏：</b>${esc(b.surface_play || "")}</div>
            <div style="margin-top:4px;color:#b4c6dc;"><b>暗流：</b>${esc(b.undercurrent_slip || "")}</div>
          </div>`;
      }
      html += `</div>`;
      $("prosePlanWrap").innerHTML = html;
    }
  }

  /* ---------------- COUNCIL / ROADMAP / AGENT TABS ---------------- */
  async function loadCouncilTab() {
    const data = await api("/api/council");
    state.councilSheets = data.sheets || [];
    const sel = $("councilVolSelect");
    sel.innerHTML = state.councilSheets
      .map((s) => `<option value="${s.volume_index}">第 ${s.volume_index} 卷《${esc(s.volume_title)}》(${s.start_chapter}-${s.end_chapter}章)</option>`)
      .join("");
    if (state.councilSheets.length === 0) {
      $("councilHeadline").textContent = "尚无已召开的 V5 集体越狱创世会议";
      $("councilBody").innerHTML = `<div class="mono-dim">点击右上角「召开下卷创世会议」或底部输入「召开第2卷创世会议」。</div>`;
      return;
    }
    const target = state.selectedCouncilVol || state.councilSheets[state.councilSheets.length - 1].volume_index;
    sel.value = String(target);
    renderCouncilSheet(Number(sel.value));
  }

  function renderCouncilSheet(volIdx) {
    state.selectedCouncilVol = volIdx;
    const s = state.councilSheets.find((x) => Number(x.volume_index) === Number(volIdx));
    if (!s) return;
    $("councilHeadline").textContent = `第 ${s.volume_index} 卷《${s.volume_title}》· 验收：${s.gatekeeper_verdict} · ${(s.mini_arcs || []).length} 幕 / ${(s.chapter_seeds || []).length} 章细纲`;

    const turns = s.council_transcript || [];
    const debateHtml = `<div class="debate-grid">${turns
      .map(
        (t, idx) => `
      <div class="brain-card b${idx + 1}">
        <div class="hud-title">[ROUND ${t.round_index}] ${esc(t.codename)}</div>
        <div class="mono-dim">${esc(t.objective || "")}</div>
        <div class="brain-text">${esc(t.proposal || "")}</div>
      </div>`
      )
      .join("")}</div>`;

    const arcs = s.mini_arcs || [];
    const arcHtml = arcs.length
      ? `<div class="hud-title">MINI-ARC LADDER // 分幕防循环阶梯</div>
         <div class="arc-grid">${arcs
           .map(
             (a) => `
           <div class="arc-card">
             <div style="font-weight:700;color:var(--amber);">第 ${a.arc_index} 幕（Ch ${a.start_chapter}-${a.end_chapter}）《${esc(a.arc_title)}》</div>
             <div class="mono-dim" style="margin:3px 0;">@ ${esc(a.sub_location)}</div>
             <div style="font-size:12px;line-height:1.6;">${esc(a.arc_goal)}</div>
             <div style="font-size:11.5px;color:var(--emerald);margin-top:4px;">反转：${esc(a.arc_climax_twist)}</div>
           </div>`
           )
           .join("")}</div>`
      : "";

    const seeds = s.chapter_seeds || [];
    const tableHtml = `
      <div class="hud-title">CHAPTER BEAT SEEDS // 全卷零复读逐章细纲 (${seeds.length} 章)</div>
      <table class="seed-table">
        <thead><tr><th>章</th><th>标题方向</th><th>情绪</th><th>在场</th><th>剧情骨架</th></tr></thead>
        <tbody>${seeds
          .map(
            (c) => `
          <tr>
            <td style="font-family:var(--font-tech);color:var(--amber);">Ch${c.chapter}</td>
            <td><b>${esc(c.title_hint)}</b></td>
            <td><span class="pill">${esc(c.mood_tag)}</span></td>
            <td>${esc((c.active_cast || []).join("、"))}</td>
            <td>${esc(c.beat_seed)}${c.foreshadow_cue ? `<div style="color:var(--cyan);margin-top:2px;">伏笔：${esc(c.foreshadow_cue)}</div>` : ""}</td>
          </tr>`
          )
          .join("")}</tbody>
      </table>`;

    $("councilBody").innerHTML = debateHtml + arcHtml + tableHtml;
  }

  async function loadRoadmapTab() {
    const data = await api("/api/roadmap");
    const rm = data.roadmap || {};
    const vols = rm.volumes || [];
    const curCh = (state.snap?.stats?.chapter_count || 0) + 1;
    let html = `<div class="plan-block-card">
      <div class="hud-title">ELASTIC 10-VOLUME ROADMAP // 《${esc(rm.book_title || "")}》</div>
      <div>总规划 <b>${vols.length} 卷 / ${rm.total_chapters || "?"} 章</b> ｜ 预计总字数 <b style="color:var(--amber)">${Number(rm.estimated_total_chars || 0).toLocaleString()} 字</b></div>
    </div>`;
    for (const v of vols) {
      const isCur = curCh >= Number(v.start_chapter) && curCh <= Number(v.end_chapter);
      html += `
        <div class="rm-vol-card ${isCur ? "current" : ""}">
          <div>
            <div style="color:var(--amber);font-family:var(--font-tech);font-weight:700;">VOL ${String(v.volume_index).padStart(2, "0")} · Ch ${v.start_chapter}-${v.end_chapter}</div>
            <div style="font-size:14px;font-weight:700;margin-top:3px;">《${esc(v.title)}》</div>
            <div class="mono-dim" style="margin-top:4px;">${esc(v.volume_kind)}</div>
          </div>
          <div style="font-size:12.5px;line-height:1.7;">
            <div><b>玩法：</b>${esc(v.subgenre_gameplay || "")}</div>
            <div><b>认知天花板：</b>${esc(v.ceiling_reveal || "")}</div>
            <div><b>机制升级：</b>${esc(v.mechanism_upgrade || "")}</div>
            <div style="color:var(--cyan);"><b>卷末后记核弹：</b>${esc(v.epilogue_hook_intent || "")}</div>
          </div>
        </div>`;
    }
    const mines = rm.foreshadows || [];
    if (mines.length > 0) {
      html += `<div class="hud-title" style="margin-top:8px;">FORESHADOW MINES // 长线埋雷表</div>`;
      html += mines
        .map(
          (f) => `<div class="plan-block-card"><span class="pill amber">${esc(f.clue_id)}</span> 第 ${f.plant_volume} 卷埋 → 第 ${f.target_payoff_volume} 卷爆：${esc(f.clue_text)}</div>`
        )
        .join("");
    }
    $("roadmapBody").innerHTML = html;
  }

  async function loadAgentTab() {
    const schema = await api("/api/agent/schema");
    $("agentSchemaPre").textContent = JSON.stringify(schema, null, 2);
    const origin = window.location.origin;
    const latestCh = (state.snap?.chapters || []).slice(-1)[0]?.chapter || 1;
    if ($("patchChInput") && !$("patchChInput").value) $("patchChInput").value = String(latestCh);
    $("agentCliRecipes").textContent = [
      `# 1. CLI 直控（零鼠标、零截屏，AI 助手最稳接入方式）`,
      `python D:\\MyMidleAi\\v5_studio\\v5ctl.py status`,
      `python D:\\MyMidleAi\\v5_studio\\v5ctl.py spark --web`,
      `python D:\\MyMidleAi\\v5_studio\\v5ctl.py cmd "/catalyst subtle"`,
      `python D:\\MyMidleAi\\v5_studio\\v5ctl.py audit ${latestCh}`,
      `python D:\\MyMidleAi\\v5_studio\\v5ctl.py patch ${latestCh} --old "原句" --new "修正句"`,
      ``,
      `# 2. 原生 HTTP + JSON 总线`,
      `GET  ${origin}/api/agent/schema`,
      `GET  ${origin}/api/state`,
      `POST ${origin}/api/director/command   {"command": "/spark web", "actor": "antigravity"}`,
      ``,
      `# 3. 浏览器内 AI 助手 JS 桥接（1 行直接操控 UI）`,
      `window.__COUNTER_ERA_AGENT__.getSnapshot()`,
      `window.__COUNTER_ERA_AGENT__.command("状态")`,
      `window.__COUNTER_ERA_AGENT__.openChapter(${latestCh})`,
      `window.__COUNTER_ERA_AGENT__.auditChapter(${latestCh})`,
    ].join("\n");
  }

  async function runApiProbe(probe) {
    const out = $("agentLiveOutput");
    out.textContent = "⏳ 正在请求本地控制总线...";
    try {
      let data;
      if (probe === "audit_latest") {
        const chs = state.snap?.chapters || [];
        const latest = chs.length ? chs[chs.length - 1].chapter : 1;
        data = await api(`/api/chapters/${latest}/audit`);
      } else if (probe === "spark_web") {
        data = await runDirectorCommand("/spark web");
      } else {
        data = await api(probe);
      }
      out.textContent = JSON.stringify(data, null, 2);
    } catch (e) {
      out.textContent = `ERROR: ${e}`;
    }
  }

  /* ---------------- MODAL: EDIT CONFIG / NEW BOOK ---------------- */
  async function openConfigModal(isNew = false) {
    state.modalMode = isNew ? "new" : "edit";
    $("modalTitle").textContent = isNew ? "NEW CHAMBER // 新建逆世纪隔离收容单元" : "CONFIG // 编辑本书收容设定与 E.G.O 铁钉卡";
    let cfg = {
      book_title: "",
      premise: "",
      cast_cards: [],
      world_axioms: [],
      pov_mode: "first_person",
      writer_profile: "writing_dpo",
      channel_profile: "unconstrained_lobotomy",
      catalyst_strength: "subtle",
    };
    if (!isNew) {
      const res = await api("/api/config");
      cfg = { ...cfg, ...(res.config || {}) };
    }
    $("modalBody").innerHTML = `
      <div><label class="field-lbl">书名</label><input id="mTitle" class="field-input" value="${esc(cfg.book_title || "")}" /></div>
      <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:10px;">
        <div><label class="field-lbl">叙事视角</label>
          <select id="mPov" class="field-input">
            <option value="first_person" ${cfg.pov_mode === "first_person" ? "selected" : ""}>first_person (纯第一人称“我”)</option>
            <option value="third_person_close" ${cfg.pov_mode === "third_person_close" ? "selected" : ""}>third_person_close (第三人称紧贴)</option>
          </select>
        </div>
        <div><label class="field-lbl">主笔模型</label>
          <select id="mWriter" class="field-input">
            <option value="writing_dpo" ${cfg.writer_profile === "writing_dpo" ? "selected" : ""}>writing_dpo (写作特训版)</option>
            <option value="native_9b" ${cfg.writer_profile === "native_9b" ? "selected" : ""}>native_9b (原生 9B)</option>
          </select>
        </div>
        <div><label class="field-lbl">字数舒展档</label>
          <select id="mChannel" class="field-input">
            <option value="unconstrained_lobotomy" ${cfg.channel_profile === "unconstrained_lobotomy" ? "selected" : ""}>脑叶自由舒展 (3.5k-4.6k)</option>
            <option value="subscription_immersive" ${cfg.channel_profile === "subscription_immersive" ? "selected" : ""}>订阅沉浸档 (2.8k-3.8k)</option>
            <option value="fanqie_serial" ${cfg.channel_profile === "fanqie_serial" ? "selected" : ""}>番茄短快档 (2.3k-3.4k)</option>
          </select>
        </div>
      </div>
      <div><label class="field-lbl">题材与情感标签（逗号分隔，供 V5.8 开书炼炉铸造小脑向量）</label><input id="mTags" class="field-input" value="${esc((cfg.tags || []).join("，"))}" placeholder="如：硬核末日求生，百米发光巨兽，双女主百合贴贴，三体式人类壮烈" /></div>
      <div style="display:flex;align-items:center;gap:14px;padding:4px 0;">
        <label style="display:flex;align-items:center;gap:6px;cursor:pointer;font-size:12.5px;">
          <input id="mRoughVoice" type="checkbox" ${cfg.rough_emotional_voice !== false ? "checked" : ""} />
          <span>🔥 开启 V5.8「糙笔真情模式」（温和压低 AI 摆拍微动作，放开情绪与活人口语）</span>
        </label>
      </div>
      <div><label class="field-lbl">核心卖点与世界观</label><textarea id="mPremise" class="field-area">${esc(cfg.premise || "")}</textarea></div>
      <div><label class="field-lbl">人物收容卡（每行一位，标明编号、女性/男性与 E.G.O 专属道具）</label><textarea id="mCast" class="field-area" style="min-height:120px;">${esc((cfg.cast_cards || []).join("\n"))}</textarea></div>
      <div><label class="field-lbl">世界硬公理（每行一条）</label><textarea id="mAxioms" class="field-area">${esc((cfg.world_axioms || []).join("\n"))}</textarea></div>
    `;
    $("modalBackdrop").classList.remove("hidden");
  }

  async function saveModal() {
    const payload = {
      book_title: $("mTitle").value.trim(),
      pov_mode: $("mPov").value,
      writer_profile: $("mWriter").value,
      channel_profile: $("mChannel").value,
      premise: $("mPremise").value.trim(),
      tags: ($("mTags")?.value || "").split(/[，,、]/).map((s) => s.trim()).filter(Boolean),
      rough_emotional_voice: Boolean($("mRoughVoice")?.checked),
      cast_cards: $("mCast").value.split("\n").map((s) => s.trim()).filter(Boolean),
      world_axioms: $("mAxioms").value.split("\n").map((s) => s.trim()).filter(Boolean),
      actor: "human",
    };
    const url = state.modalMode === "new" ? "/api/books/new" : "/api/config";
    const res = await api(url, { method: "POST", body: JSON.stringify(payload) });
    if (!res.ok) {
      showFeedback(`保存失败：${res.error || "未知错误"}`, true);
      return;
    }
    $("modalBackdrop").classList.add("hidden");
    showFeedback(state.modalMode === "new" ? `已创建隔离收容单元《${payload.book_title}》` : "收容档案与 E.G.O 道具锁已落盘生效");
    await refreshBooks();
    await refreshConfig();
    const st = await api("/api/state");
    applySnapshot(st);
  }

  /* ---------------- COMMANDS & TAB SWITCHING ---------------- */
  async function runDirectorCommand(cmd, actor = "human") {
    const clean = String(cmd || "").trim();
    if (!clean) return null;
    const res = await api("/api/director/command", {
      method: "POST",
      body: JSON.stringify({ command: clean, actor }),
    });
    showFeedback(res.message || JSON.stringify(res), !res.ok);
    const st = await api("/api/state");
    applySnapshot(st);
    if (/^\/catalyst\b/i.test(clean)) {
      await refreshConfig();
    }
    return res;
  }

  async function switchActiveBook(workDir) {
    const res = await api("/api/books/select", {
      method: "POST",
      body: JSON.stringify({ work_dir: workDir }),
    });
    if (res.ok && res.state) {
      state.selectedChapter = null;
      await refreshBooks();
      await refreshConfig();
      applySnapshot(res.state);
      showFeedback(`已切换收容单元至《${res.state.book_title}》`);
    }
  }

  function switchTab(tabName) {
    state.activeTab = tabName;
    document.querySelectorAll(".mode-tab").forEach((b) =>
      b.classList.toggle("active", b.getAttribute("data-tab") === tabName)
    );
    document.querySelectorAll(".tab-pane").forEach((p) =>
      p.classList.toggle("active", p.id === `tab-${tabName}`)
    );

    const meta = TAB_META[tabName] || { code: "CONTROL-00", title: "逆世纪设施终控台" };
    $("activeTabCode").textContent = meta.code;
    $("activeTabTitle").textContent = meta.title;

    if (!state.userOverrodeTree) {
      state.treeOpen = tabName === "prose" || tabName === "stream";
    }
    if (!state.userOverrodeHud) {
      state.hudOpen = tabName !== "home" && tabName !== "agent";
    }
    syncPanelVisibility();

    if (tabName === "council") loadCouncilTab();
    if (tabName === "roadmap") loadRoadmapTab();
    if (tabName === "agent") loadAgentTab();
  }

  async function refreshBooks() {
    const data = await api("/api/books");
    const activeWd = normPath(data.active_work_dir || (state.snap ? state.snap.work_dir : ""));
    state.books = (data.books || []).map((b) => ({
      ...b,
      active: Boolean(b.active || (activeWd && normPath(b.work_dir) === activeWd)),
    }));
    renderBookControls();
  }

  function connectSSE() {
    const es = new EventSource("/api/stream");
    es.addEventListener("state", (ev) => {
      $("sseStatus").textContent = "SSE LIVE";
      $("sseStatus").style.color = "var(--emerald)";
      try {
        applySnapshot(JSON.parse(ev.data));
      } catch (e) {
        console.error(e);
      }
    });
    es.onerror = () => {
      $("sseStatus").textContent = "RECONNECTING...";
      $("sseStatus").style.color = "var(--amber)";
    };
  }

  /* ---------------- EXPOSE PROGRAMMATIC AI AGENT BRIDGE ---------------- */
  window.__COUNTER_ERA_AGENT__ = {
    version: "5.6.0",
    getSnapshot: () => ({ state: state.snap, config: state.config, books: state.books }),
    buildBrief: () => buildAiContextPacket(),
    buildPrompt: () => buildAiTakeoverPrompt(),
    switchTab: (tab) => switchTab(tab),
    openChapter: (ch) => selectChapter(Number(ch), true),
    command: (cmd, actor = "ai_agent") => runDirectorCommand(cmd, actor),
    auditChapter: (ch) => api(`/api/chapters/${Number(ch)}/audit`),
    patchChapter: (ch, oldText, newText, actor = "ai_agent") =>
      api(`/api/chapters/${Number(ch)}/patch`, {
        method: "POST",
        body: JSON.stringify({ old_text: oldText, new_text: newText, actor }),
      }),
  };

  /* ---------------- BOOT ---------------- */
  async function boot() {
    document.querySelectorAll(".mode-tab").forEach((b) => {
      b.addEventListener("click", () => switchTab(b.getAttribute("data-tab")));
    });
    $("brandHomeBtn").addEventListener("click", () => switchTab("home"));
    $("gpuPill").addEventListener("click", () => switchTab("stream"));
    $("agentBusPill").addEventListener("click", () => switchTab("agent"));

    // 1-Click AI Handoff Context & Prompt Copiers
    $("btnCopyAiBrief").addEventListener("click", () =>
      copyText(buildAiContextPacket(), "✓ 已复制全书实时上下文 + 认知红灯 + 控制接口到剪贴板，可直接粘贴给任意 AI 助手！")
    );
    $("homeBtnAgentCopy").addEventListener("click", () =>
      copyText(buildAiContextPacket(), "✓ 已打包复制全书实时交接简报（含 GPU 状态、未解封红灯与 v5ctl 指令）！")
    );
    $("homeCopyContextBtn").addEventListener("click", () =>
      copyText(buildAiContextPacket(), "✓ 已复制全书实时上下文给 AI 助手！")
    );
    $("homeCopyPromptBtn").addEventListener("click", () =>
      copyText(buildAiTakeoverPrompt(), "✓ 已复制 AI 助手接管 Prompt，粘贴即可让 AI 直接操控本终控台！")
    );
    $("btnAgentCopyBrief").addEventListener("click", () =>
      copyText(buildAiContextPacket(), "✓ 已复制全书实时上下文！")
    );
    $("btnAgentCopyPrompt").addEventListener("click", () =>
      copyText(buildAiTakeoverPrompt(), "✓ 已复制 AI 助手接管 Prompt！")
    );
    $("homeOpenAgentTab").addEventListener("click", () => switchTab("agent"));
    $("homeQuickAuditLatest").addEventListener("click", async () => {
      const chs = state.snap?.chapters || [];
      if (!chs.length) return showFeedback("暂无已写章节可审计", true);
      await runDirectorCommand(`/audit ${chs[chs.length - 1].chapter}`);
    });

    // Interactive API Playground in Tab 05
    document.querySelectorAll("[data-api-probe]").forEach((btn) => {
      btn.addEventListener("click", () => runApiProbe(btn.getAttribute("data-api-probe")));
    });
    $("btnCopyAgentJson").addEventListener("click", () =>
      copyText($("agentLiveOutput").textContent || "", "✓ 已复制接口 JSON 输出！")
    );
    $("agentPatchForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const ch = Number($("patchChInput").value || 0);
      const oldText = $("patchOldInput").value;
      const newText = $("patchNewInput").value;
      if (!ch || !oldText) return showFeedback("请填写章号与原错句精确子串", true);
      const res = await api(`/api/chapters/${ch}/patch`, {
        method: "POST",
        body: JSON.stringify({ old_text: oldText, new_text: newText, actor: "human_console" }),
      });
      $("agentLiveOutput").textContent = JSON.stringify(res, null, 2);
      if (res.ok) {
        showFeedback(`✓ 第 ${ch} 章微创替换成功（已自动备份旧稿）`);
        if (state.selectedChapter === ch) selectChapter(ch, false);
      } else {
        showFeedback(`微创替换失败：${res.error || "未知错误"}`, true);
      }
    });

    // Drawer / HUD toggles
    $("btnToggleTree").addEventListener("click", () => {
      state.userOverrodeTree = true;
      state.treeOpen = !state.treeOpen;
      syncPanelVisibility();
    });
    $("btnToggleHud").addEventListener("click", () => {
      state.userOverrodeHud = true;
      state.hudOpen = !state.hudOpen;
      syncPanelVisibility();
    });
    $("railConfigBtn").addEventListener("click", () => openConfigModal(false));

    // Studio Home CTAs
    $("homeBtnRoll").addEventListener("click", () => runDirectorCommand("连跑20章"));
    $("homeBtnReadLatest").addEventListener("click", () => {
      const chs = state.snap?.chapters || [];
      if (chs.length > 0) selectChapter(chs[chs.length - 1].chapter, true);
    });
    $("homeBtnStream").addEventListener("click", () => switchTab("stream"));
    $("homeBtnConfig").addEventListener("click", () => openConfigModal(false));
    $("homeEditCastBtn").addEventListener("click", () => openConfigModal(false));
    $("homeNewBookBtn").addEventListener("click", () => openConfigModal(true));
    $("homeOpenAllChapters").addEventListener("click", () => {
      state.userOverrodeTree = true;
      state.treeOpen = true;
      syncPanelVisibility();
    });
    $("kpiGlossaryCard").addEventListener("click", () => {
      state.userOverrodeHud = true;
      state.hudOpen = true;
      syncPanelVisibility();
    });

    // V5.8 Dual-Brain Controls
    $("btnV58ToggleRough")?.addEventListener("click", async () => {
      const cur = Boolean(state.snap?.v58_status?.rough_emotional_voice);
      const res = await api("/api/config", {
        method: "POST",
        body: JSON.stringify({ rough_emotional_voice: !cur, actor: "human" }),
      });
      if (res.ok) {
        showFeedback(!cur ? "🔥 已开启 V5.8 糙笔真情模式（连跑自动压低 AI 白手套摆拍）" : "已关闭糙笔真情模式");
        const st = await api("/api/state");
        applySnapshot(st);
      }
    });
    $("btnV58ForgeTags")?.addEventListener("click", async () => {
      const btn = $("btnV58ForgeTags");
      btn.disabled = true;
      btn.textContent = "⏳ 正在炼制双脑包...";
      try {
        const res = await api("/api/v58/forge", {
          method: "POST",
          body: JSON.stringify({ mode: "tags", rough_voice: true, actor: "human" }),
        });
        showFeedback(res.message || (res.ok ? "已启动双脑炼炉" : res.error), !res.ok);
        const st = await api("/api/state");
        applySnapshot(st);
      } finally {
        btn.disabled = false;
        btn.textContent = "⚡ 一键炼制双脑小脑包";
      }
    });

    // External Catalyst Widget
    document.querySelectorAll("#catalystDosageRow .dosage-btn").forEach((btn) => {
      btn.addEventListener("click", async () => {
        const lvl = btn.getAttribute("data-level");
        const res = await runDirectorCommand(`/catalyst ${lvl}`);
        if (res && res.ok) {
          const toast = $("homeSparkToast");
          toast.textContent = `✦ ${res.message}`;
          toast.classList.remove("hidden");
        }
      });
    });

    $("btnDrawWebSpark").addEventListener("click", async () => {
      const btn = $("btnDrawWebSpark");
      const oldTxt = btn.textContent;
      btn.disabled = true;
      btn.textContent = "⏳ 正在联网抽取外部冷知识...";
      try {
        const res = await runDirectorCommand("/spark web");
        if (res) {
          const toast = $("homeSparkToast");
          toast.textContent = `⚡ ${res.message || "已抽取催化剂"}`;
          toast.classList.remove("hidden");
        }
      } finally {
        btn.disabled = false;
        btn.textContent = oldTxt;
      }
    });

    $("sparkQuickForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const inp = $("sparkQuickInput");
      const val = inp.value.trim();
      if (!val) return;
      inp.value = "";
      const res = await runDirectorCommand(`/spark ${val}`);
      if (res) {
        const toast = $("homeSparkToast");
        toast.textContent = `⚡ ${res.message || "已投喂催化剂"}`;
        toast.classList.remove("hidden");
      }
    });

    // Prose view switcher
    document.querySelectorAll("[data-prose-view]").forEach((b) => {
      b.addEventListener("click", () => {
        state.proseView = b.getAttribute("data-prose-view");
        document.querySelectorAll("[data-prose-view]").forEach((x) => x.classList.toggle("active", x === b));
        renderProseMode();
      });
    });

    $("bookSelect").addEventListener("change", (e) => switchActiveBook(e.target.value));
    $("chapterSearch").addEventListener("input", () => state.snap && renderChapterTree(state.snap));
    $("proseEditor").addEventListener("input", () => { state.editorDirty = true; });
    $("btnSaveDraft").addEventListener("click", async () => {
      if (!state.selectedChapter) return;
      const res = await api(`/api/chapters/${state.selectedChapter}/save`, {
        method: "POST",
        body: JSON.stringify({ content: $("proseEditor").value, actor: "human" }),
      });
      if (res.ok) {
        state.editorDirty = false;
        showFeedback(`第 ${state.selectedChapter} 章终稿已保存（${res.pure_words} 纯字，旧稿已自动备份）`);
      } else {
        showFeedback(`保存失败：${res.error}`, true);
      }
    });

    // Native desktop keyboard shortcuts
    window.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "s" && state.activeTab === "prose" && state.proseView === "final") {
        e.preventDefault();
        $("btnSaveDraft").click();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "b") {
        e.preventDefault();
        $("btnToggleTree").click();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "j") {
        e.preventDefault();
        $("btnToggleHud").click();
      } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        $("directorInput").focus();
      } else if (e.key === "Escape") {
        $("modalBackdrop").classList.add("hidden");
      }
    });

    $("btnAuditChapter").addEventListener("click", () => {
      if (state.selectedChapter) runDirectorCommand(`/audit ${state.selectedChapter}`);
    });
    $("btnQuickRoll").addEventListener("click", () => runDirectorCommand("连跑20章"));
    $("btnQuickStop").addEventListener("click", () => runDirectorCommand("安全停止"));
    $("btnQuickExport").addEventListener("click", () => { window.location.href = "/api/export/download"; });
    $("btnCopySchemaUrl").addEventListener("click", () =>
      copyText(`${window.location.origin}/api/agent/schema`, `已复制 AI 控制总线 Schema：${window.location.origin}/api/agent/schema`)
    );

    $("directorForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const val = $("directorInput").value.trim();
      if (!val) return;
      $("directorInput").value = "";
      await runDirectorCommand(val);
    });
    document.querySelectorAll(".chip[data-cmd]").forEach((c) => {
      c.addEventListener("click", () => runDirectorCommand(c.getAttribute("data-cmd")));
    });

    $("councilVolSelect").addEventListener("change", (e) => renderCouncilSheet(Number(e.target.value)));
    $("btnConveneCouncil").addEventListener("click", () => {
      const nextVol = state.councilSheets.length ? Math.max(...state.councilSheets.map((x) => Number(x.volume_index))) + 1 : 1;
      runDirectorCommand(`/council ${nextVol}`);
    });

    $("btnEditConfig").addEventListener("click", () => openConfigModal(false));
    $("btnEditCastQuick").addEventListener("click", () => openConfigModal(false));
    $("btnNewBook").addEventListener("click", () => openConfigModal(true));
    $("modalClose").addEventListener("click", () => $("modalBackdrop").classList.add("hidden"));
    $("modalCancel").addEventListener("click", () => $("modalBackdrop").classList.add("hidden"));
    $("modalSave").addEventListener("click", saveModal);

    syncPanelVisibility();
    await Promise.all([refreshBooks(), refreshConfig()]);
    const initial = await api("/api/state");
    applySnapshot(initial);
    connectSSE();
  }

  boot();
})();
