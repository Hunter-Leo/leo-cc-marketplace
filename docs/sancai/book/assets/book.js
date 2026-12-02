/* Shared navigation and reading chrome for the Sancai book. */
(function () {
  "use strict";

  var BOOK = {
    title: "Sancai Loop 设计之书",
    subtitle: "Agent-in-the-Loop 的工程控制论",
    version: "v0.12.0-rc.3",
    chapters: [
      { id: "00", part: "序", title: "为什么写这本书", file: "00-preface.html" },
      { id: "01", part: "I · 问题的形状", title: "Agent 工程的控制危机", file: "01-control-crisis.html" },
      { id: "02", part: "I · 问题的形状", title: "第一性原理：九原则、六契约", file: "02-first-principles.html" },
      { id: "03", part: "I · 问题的形状", title: "信任模型：证据、独立性、能力", file: "03-trust-model.html" },
      { id: "04", part: "II · 运行机制", title: "三平面、四环与 Run 生命周期", file: "04-architecture.html" },
      { id: "05", part: "II · 运行机制", title: "H1 Intent：把意图变成合同", file: "05-intent.html" },
      { id: "06", part: "II · 运行机制", title: "Work Order：最小授权单元", file: "06-work-order.html" },
      { id: "07", part: "II · 运行机制", title: "L1 执行：在护栏内迭代", file: "07-execution.html" },
      { id: "08", part: "II · 运行机制", title: "G0/G3：让证据先于结论", file: "08-verification.html" },
      { id: "09", part: "II · 运行机制", title: "测试治理：Expected Change 与 Oracle", file: "09-test-governance.html" },
      { id: "10", part: "II · 运行机制", title: "G0-R 与 H3 Closeout", file: "10-integration-closeout.html" },
      { id: "11", part: "III · 控制与观察", title: "Loop Control：三个参数", file: "11-loop-control.html" },
      { id: "12", part: "III · 控制与观察", title: "可观测性：状态、动作、卡片", file: "12-observability.html" },
      { id: "13", part: "III · 控制与观察", title: "角色与协作：星形拓扑", file: "13-roles.html" },
      { id: "14", part: "III · 控制与观察", title: "安全边界：Hooks 与能力表", file: "14-security.html" },
      { id: "15", part: "IV · 运营与演化", title: "运行一个 Run", file: "15-operations.html" },
      { id: "16", part: "IV · 运营与演化", title: "失败模式、反模式与限制", file: "16-failure-modes.html" },
      { id: "17", part: "IV · 运营与演化", title: "演进：扩展 Policy、Role、Gate", file: "17-evolution.html" },
      { id: "18", part: "IV · 运营与演化", title: "评估：没有 Eval 就没有自治", file: "18-evaluation.html" },
      { id: "A", part: "附录", title: "Schema 速查", file: "appendix-a-schema.html" },
      { id: "B", part: "附录", title: "状态机与目录", file: "appendix-b-states.html" },
      { id: "C", part: "附录", title: "命令与脚本", file: "appendix-c-commands.html" },
      { id: "D", part: "附录", title: "术语表", file: "appendix-d-glossary.html" },
      { id: "E", part: "附录", title: "设计文档考古", file: "appendix-e-archaeology.html" }
    ]
  };

  function el(tag, attrs, text) {
    var node = document.createElement(tag);
    if (attrs) {
      Object.keys(attrs).forEach(function (k) { node.setAttribute(k, attrs[k]); });
    }
    if (text) node.textContent = text;
    return node;
  }

  function currentId() {
    return document.body.getAttribute("data-chapter") || "";
  }

  function renderSidebar() {
    var mount = document.getElementById("sidebar");
    if (!mount) return;

    var brand = el("div", { class: "brand" });
    brand.appendChild(el("div", { class: "brand-mark", "aria-hidden": "true" }, "三"));
    var brandText = el("div");
    brandText.appendChild(el("p", { class: "brand-title" }, BOOK.title));
    brandText.appendChild(el("p", { class: "brand-sub" }, BOOK.subtitle + " · " + BOOK.version));
    brand.appendChild(brandText);
    mount.appendChild(brand);

    mount.appendChild(el("p", { class: "nav-part" }, "开始"));
    mount.appendChild(navLink({ id: "index", title: "总览与阅读路径", file: "index.html" }, "◎"));

    var lastPart = null;
    BOOK.chapters.forEach(function (ch) {
      if (ch.part !== lastPart) {
        mount.appendChild(el("p", { class: "nav-part" }, ch.part));
        lastPart = ch.part;
      }
      mount.appendChild(navLink(ch, ch.id));
    });

    var tools = el("div", { class: "sidebar-tools" });
    var theme = el("button", { class: "icon-btn", type: "button", id: "theme-toggle" }, "切换主题");
    var top = el("a", { class: "icon-btn", href: "#top" }, "回到顶部");
    tools.appendChild(theme);
    tools.appendChild(top);
    mount.appendChild(tools);

    theme.addEventListener("click", toggleTheme);
  }

  function navLink(ch, num) {
    var active = currentId() === ch.id || (ch.id === "index" && currentId() === "index");
    var a = el("a", { class: "nav-link", href: ch.file });
    if (active) a.setAttribute("aria-current", "page");
    a.appendChild(el("span", { class: "num" }, num));
    a.appendChild(el("span", null, ch.title));
    return a;
  }

  function renderChapterNav() {
    var mount = document.getElementById("chapter-nav");
    if (!mount) return;
    var idx = BOOK.chapters.map(function (c) { return c.id; }).indexOf(currentId());
    if (idx < 0) idx = -1;

    var prev = idx > 0 ? BOOK.chapters[idx - 1] : (idx === 0 ? { title: "总览与阅读路径", file: "index.html" } : null);
    var next = idx >= 0 && idx < BOOK.chapters.length - 1 ? BOOK.chapters[idx + 1] : null;

    if (prev) mount.appendChild(navCard("← 上一章", prev, ""));
    if (next) mount.appendChild(navCard("下一章 →", next, "next"));
    if (!prev && !next) mount.style.display = "none";
  }

  function navCard(dir, ch, cls) {
    var a = el("a", { class: cls || "", href: ch.file });
    a.appendChild(el("span", { class: "dir" }, dir));
    a.appendChild(el("span", { class: "title" }, ch.title));
    return a;
  }

  function renderProgress() {
    var bar = document.querySelector(".progress span");
    if (!bar) return;
    function update() {
      var doc = document.documentElement;
      var max = doc.scrollHeight - window.innerHeight;
      var pct = max > 0 ? (window.scrollY / max) * 100 : 0;
      bar.style.width = Math.min(100, Math.max(0, pct)).toFixed(2) + "%";
    }
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
  }

  function setupMenu() {
    var btn = document.querySelector(".menu-toggle");
    var sidebar = document.getElementById("sidebar");
    if (!btn || !sidebar) return;
    btn.addEventListener("click", function () {
      sidebar.classList.toggle("open");
      btn.setAttribute("aria-expanded", sidebar.classList.contains("open") ? "true" : "false");
    });
    sidebar.addEventListener("click", function (e) {
      if (e.target.closest("a")) sidebar.classList.remove("open");
    });
  }

  function setupTheme() {
    try {
      var saved = localStorage.getItem("sancai-book-theme");
      if (saved === "dark" || saved === "light") {
        document.documentElement.setAttribute("data-theme", saved);
      }
    } catch (e) { /* file:// privacy modes */ }
  }

  function toggleTheme() {
    var root = document.documentElement;
    var next = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
    root.setAttribute("data-theme", next);
    try { localStorage.setItem("sancai-book-theme", next); } catch (e) { /* ignore */ }
  }

  function setupKeys() {
    document.addEventListener("keydown", function (e) {
      if (e.target.matches("input, textarea, select") || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key !== "ArrowLeft" && e.key !== "ArrowRight") return;
      var idx = BOOK.chapters.map(function (c) { return c.id; }).indexOf(currentId());
      if (idx < 0) return;
      var target = e.key === "ArrowLeft" ? idx - 1 : idx + 1;
      if (target >= 0 && target < BOOK.chapters.length) {
        window.location.href = BOOK.chapters[target].file;
      }
    });
  }

  function markExternalLinks() {
    document.querySelectorAll('a[href^="http"]').forEach(function (a) {
      a.setAttribute("rel", "noreferrer noopener");
    });
  }

  setupTheme();
  renderSidebar();
  renderChapterNav();
  renderProgress();
  setupMenu();
  setupKeys();
  markExternalLinks();
})();
