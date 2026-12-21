(function () {
  "use strict";
  var REPO = "mrbishalbaniya/bishal-os";
  var API = "https://api.github.com/repos/" + REPO;

  // Mobile navigation
  var toggle = document.getElementById("navToggle");
  var nav = document.getElementById("siteNav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    });
    nav.addEventListener("click", function (e) {
      if (e.target.tagName === "A") {
        nav.classList.remove("open");
        toggle.setAttribute("aria-expanded", "false");
      }
    });
  }

  // Theme toggle
  var themeBtn = document.getElementById("themeToggle");
  if (themeBtn) {
    themeBtn.addEventListener("click", function () {
      var next = document.documentElement.dataset.theme === "light" ? "dark" : "light";
      document.documentElement.dataset.theme = next;
      try { localStorage.setItem("bishal-theme", next); } catch (e) {}
    });
  }

  // Kathmandu clock in the desktop preview
  var clock = document.getElementById("desktopClock");
  function tick() {
    if (!clock) return;
    try {
      clock.textContent = "Kathmandu " + new Intl.DateTimeFormat("en-GB", {
        timeZone: "Asia/Kathmandu", hour: "2-digit", minute: "2-digit"
      }).format(new Date());
    } catch (e) { clock.textContent = "Kathmandu"; }
  }
  tick(); setInterval(tick, 30000);

  // Reveal on scroll
  var revealEls = document.querySelectorAll(".reveal");
  if ("IntersectionObserver" in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("visible"); io.unobserve(en.target); }
      });
    }, { threshold: 0.12 });
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add("visible"); });
  }

  // Copy checksum buttons
  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var el = document.getElementById(btn.getAttribute("data-copy"));
      if (!el) return;
      var done = function () {
        var old = btn.textContent;
        btn.textContent = "Copied";
        setTimeout(function () { btn.textContent = old; }, 1600);
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(el.textContent.trim()).then(done).catch(done);
      } else { done(); }
    });
  });

  var year = document.getElementById("year");
  if (year) year.textContent = String(new Date().getFullYear());

  // ---- Live GitHub sync -------------------------------------------------
  function relTime(iso) {
    var s = Math.max(1, Math.floor((Date.now() - new Date(iso).getTime()) / 1000));
    if (s < 3600) return Math.floor(s / 60) + "m ago";
    if (s < 86400) return Math.floor(s / 3600) + "h ago";
    if (s < 2592000) return Math.floor(s / 86400) + "d ago";
    return new Date(iso).toLocaleDateString();
  }
  function esc(t) {
    return String(t == null ? "" : t).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }
  function getJSON(url) {
    return fetch(url, { headers: { "Accept": "application/vnd.github+json" } })
      .then(function (r) { if (!r.ok) throw new Error("GitHub " + r.status); return r.json(); });
  }
  function setText(id, v) { var el = document.getElementById(id); if (el) el.textContent = v; }

  var synced = false;
  getJSON(API).then(function (repo) {
    synced = true;
    setText("statStars", repo.stargazers_count);
    setText("statForks", repo.forks_count);
    setText("statIssues", repo.open_issues_count);
    setText("statUpdated", relTime(repo.pushed_at));
    setText("syncTitle", "Synced with GitHub");
    setText("syncText", "Repository " + repo.full_name + " · default branch " + repo.default_branch +
      " · last push " + relTime(repo.pushed_at) + ". This site redeploys automatically on every push to main.");
    var dot = document.getElementById("syncDot");
    if (dot) dot.classList.add("ok");
    setText("liveBadge", "live · " + relTime(repo.pushed_at));
  }).catch(function () {
    setText("syncTitle", "GitHub sync unavailable right now");
    setText("syncText", "The repository is at github.com/" + REPO + " — live numbers will return when the GitHub API answers.");
    setText("liveBadge", "offline fallback");
  });

  getJSON(API + "/commits?per_page=4").then(function (commits) {
    var list = document.getElementById("commitList");
    if (!list || !Array.isArray(commits)) return;
    list.innerHTML = commits.map(function (c) {
      var msg = (c.commit.message || "").split("\n")[0];
      return "<li><a href=\"" + esc(c.html_url) + "\" target=\"_blank\" rel=\"noopener\">" + esc(msg) + "</a>" +
        "<small>" + esc(c.sha.slice(0, 7)) + " · " + esc(c.commit.author.name) + " · " + relTime(c.commit.author.date) + "</small></li>";
    }).join("");
  }).catch(function () {
    var list = document.getElementById("commitList");
    if (list) list.innerHTML = "<li><a href=\"https://github.com/" + REPO + "/commits/main\" target=\"_blank\" rel=\"noopener\">View commits on GitHub →</a></li>";
  });

  getJSON(API + "/actions/runs?per_page=4").then(function (data) {
    var list = document.getElementById("runList");
    if (!list || !data.workflow_runs) return;
    list.innerHTML = data.workflow_runs.map(function (r) {
      var state = r.status === "completed" ? (r.conclusion || "completed") : r.status;
      return "<li><a href=\"" + esc(r.html_url) + "\" target=\"_blank\" rel=\"noopener\">" + esc(r.name) + " #" + r.run_number + "</a>" +
        "<small>" + esc(state) + " · " + esc(r.head_branch || "main") + " · " + relTime(r.created_at) + "</small></li>";
    }).join("");
  }).catch(function () {
    var list = document.getElementById("runList");
    if (list) list.innerHTML = "<li><a href=\"https://github.com/" + REPO + "/actions\" target=\"_blank\" rel=\"noopener\">View workflow runs on GitHub →</a></li>";
  });
})();
