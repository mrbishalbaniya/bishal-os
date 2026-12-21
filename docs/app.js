(function () {
  "use strict";
  var REPO = "mrbishalbaniya/bishal-os";
  var API = "https://api.github.com/repos/" + REPO;
  var reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Mobile navigation
  var toggle = document.getElementById("navToggle");
  var nav = document.getElementById("siteNav");
  if (toggle && nav) {
    toggle.addEventListener("click", function () {
      var open = nav.classList.toggle("open");
      toggle.setAttribute("aria-expanded", String(open));
    drawer.setAttribute("aria-hidden", String(!open));
    if (open) drawer.querySelector(".drawer-close").focus();
    });
    nav.addEventListener("click", function (e) {
      if (e.target.tagName === "A") {
        nav.classList.remove("open");
        toggle.setAttribute("aria-expanded", "false");
      }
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
  if ("IntersectionObserver" in window && !reduced) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        if (en.isIntersecting) { en.target.classList.add("visible"); io.unobserve(en.target); }
      });
    }, { threshold: 0.1 });
    revealEls.forEach(function (el) { io.observe(el); });
  } else {
    revealEls.forEach(function (el) { el.classList.add("visible"); });
  }

  // Spotlight cards: radial highlight follows the cursor (21st-style)
  if (!reduced && window.matchMedia("(pointer: fine)").matches) {
    document.querySelectorAll(".spot").forEach(function (card) {
      card.addEventListener("pointermove", function (e) {
        var r = card.getBoundingClientRect();
        card.style.setProperty("--mx", ((e.clientX - r.left) / r.width * 100) + "%");
        card.style.setProperty("--my", ((e.clientY - r.top) / r.height * 100) + "%");
      });
    });

    // Desktop mockup tilt
    var desk = document.getElementById("desktopCard");
    if (desk) {
      var wrap = desk.parentElement;
      wrap.addEventListener("pointermove", function (e) {
        var r = wrap.getBoundingClientRect();
        var x = (e.clientX - r.left) / r.width - 0.5;
        var y = (e.clientY - r.top) / r.height - 0.5;
        desk.style.transform = "rotateY(" + (x * 5) + "deg) rotateX(" + (-y * 5) + "deg)";
      });
      wrap.addEventListener("pointerleave", function () { desk.style.transform = ""; });
    }
  }

  // Copy checksum buttons
  document.querySelectorAll("[data-copy]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var el = document.getElementById(btn.getAttribute("data-copy"));
      if (!el) return;
      var done = function () {
        var old = btn.innerHTML;
        btn.textContent = "Copied";
        setTimeout(function () { btn.innerHTML = old; }, 1600);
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
    if (s < 3600) return Math.max(1, Math.floor(s / 60)) + "m ago";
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

  getJSON(API).then(function (repo) {
    setText("statStars", repo.stargazers_count);
    setText("statForks", repo.forks_count);
    setText("statIssues", repo.open_issues_count);
    setText("statUpdated", relTime(repo.pushed_at));
    setText("navStars", repo.stargazers_count + " stars");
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
    if (list) list.innerHTML = "<li><a href=\"https://github.com/" + REPO + "/commits/main\" target=\"_blank\" rel=\"noopener\">View commits on GitHub</a></li>";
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
    if (list) list.innerHTML = "<li><a href=\"https://github.com/" + REPO + "/actions\" target=\"_blank\" rel=\"noopener\">View workflow runs on GitHub</a></li>";
  });
})();

/* Side drawer menu: built from the existing nav links */
(function () {
  var toggle = document.getElementById("navToggle");
  var nav = document.getElementById("siteNav");
  if (!toggle || !nav) return;
  if (document.querySelector(".drawer")) return; /* inline copy already built it */
  var icons = { Features: "i-sparkles", Editions: "i-layers", Download: "i-download",
    Docs: "i-book", Documentation: "i-book", Screenshots: "i-layout", Status: "i-shield" };
  var prefix = location.pathname.indexOf("/guide/") !== -1 ? "../" : "";
  var backdrop = document.createElement("div");
  backdrop.className = "drawer-backdrop";
  var drawer = document.createElement("aside");
  drawer.className = "drawer";
  drawer.setAttribute("aria-label", "Menu");
  drawer.setAttribute("aria-hidden", "true");
  var links = "";
  nav.querySelectorAll("a").forEach(function (a) {
    var label = a.textContent.trim();
    links += '<a href="' + a.getAttribute("href") + '"><svg class="icon"><use href="#' +
      (icons[label] || "i-arrow") + '"/></svg>' + label +
      '<svg class="icon chev"><use href="#i-chev"/></svg></a>';
  });
  drawer.innerHTML =
    '<div class="drawer-head"><a class="brand" href="' + prefix + 'index.html">' +
    '<img src="' + prefix + 'assets/logo.svg" alt="" width="34" height="34"><span>Bishal OS</span>' +
    '<span class="brand-ver">1.0</span></a>' +
    '<button class="drawer-close" aria-label="Close menu"><svg class="icon"><use href="#i-close"/></svg></button></div>' +
    '<nav class="drawer-nav">' + links + "</nav>" +
    '<div class="drawer-foot">' +
    '<a class="btn btn-primary" href="' + prefix + 'index.html#download"><svg class="icon"><use href="#i-download"/></svg>Download Bishal OS</a>' +
    '<a class="btn btn-ghost" href="https://github.com/mrbishalbaniya/bishal-os" target="_blank" rel="noopener">' +
    '<svg class="icon"><use href="#i-git"/></svg>GitHub</a></div>';
  document.body.appendChild(backdrop);
  document.body.appendChild(drawer);
  document.documentElement.classList.add("has-drawer");
  function setOpen(open) {
    drawer.classList.toggle("open", open);
    backdrop.classList.toggle("show", open);
    document.body.classList.toggle("drawer-open", open);
    toggle.setAttribute("aria-expanded", String(open));
    drawer.setAttribute("aria-hidden", String(!open));
    if (open) drawer.querySelector(".drawer-close").focus();
  }
  toggle.addEventListener("click", function () {
    setOpen(!drawer.classList.contains("open"));
  });
  backdrop.addEventListener("click", function () { setOpen(false); });
  drawer.querySelector(".drawer-close").addEventListener("click", function () { setOpen(false); });
  drawer.querySelectorAll("a").forEach(function (a) {
    a.addEventListener("click", function () { setOpen(false); });
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape") setOpen(false);
  });
})();

/* Polish: scroll progress, back to top, gallery arrows */
(function(){
  var bar=document.createElement('div');bar.id='scroll-progress';document.body.appendChild(bar);
  var top=document.createElement('button');top.id='to-top';top.type='button';top.setAttribute('aria-label','Back to top');
  top.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>';
  document.body.appendChild(top);
  top.addEventListener('click',function(){window.scrollTo({top:0,behavior:'smooth'})});
  function onScroll(){
    var h=document.documentElement, max=h.scrollHeight-h.clientHeight;
    bar.style.width=(max>0?(h.scrollTop/max)*100:0)+'%';
    top.classList.toggle('show',h.scrollTop>600);
  }
  addEventListener('scroll',onScroll,{passive:true});onScroll();
  document.querySelectorAll('.gallery-rail').forEach(function(rail){
    var wrap=document.createElement('div');wrap.className='rail-wrap';
    rail.parentNode.insertBefore(wrap,rail);wrap.appendChild(rail);
    [['prev','Scroll gallery back','m15 6-6 6 6 6'],['next','Scroll gallery forward','m9 6 6 6-6 6']].forEach(function(cfg){
      var b=document.createElement('button');b.type='button';b.className='rail-btn '+cfg[0];b.setAttribute('aria-label',cfg[1]);
      b.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="'+cfg[2]+'"/></svg>';
      b.addEventListener('click',function(){rail.scrollBy({left:(cfg[0]==='next'?1:-1)*rail.clientWidth*0.8,behavior:'smooth'})});
      wrap.appendChild(b);
    });
  });
})();

/* Polish 2: nav state, stagger, count-up */
(function(){
  addEventListener('scroll',function(){document.body.classList.toggle('scrolled',scrollY>40)},{passive:true});
  document.querySelectorAll('.reveal').forEach(function(el,i){el.style.setProperty('--i',i%6)});
  var nums=document.querySelectorAll('.stat-num,[data-count]');
  if('IntersectionObserver' in window&&nums.length){
    var io=new IntersectionObserver(function(es){es.forEach(function(e){
      if(!e.isIntersecting)return;io.unobserve(e.target);
      var el=e.target,raw=el.textContent.trim(),m=raw.match(/^([\d.]+)(.*)$/);
      if(!m)return;var end=parseFloat(m[1]),suffix=m[2]||'',dec=(m[1].split('.')[1]||'').length,t0=null;
      function step(t){if(!t0)t0=t;var p=Math.min((t-t0)/1100,1),v=end*(1-Math.pow(1-p,3));
        el.textContent=v.toFixed(dec)+suffix;if(p<1)requestAnimationFrame(step)}
      requestAnimationFrame(step);
    })},{threshold:.5});
    nums.forEach(function(n){io.observe(n)});
  }
})();

/* Polish 5: skip link + async image decoding */
(function(){
  var a=document.createElement('a');a.className='skip-link';a.href='#main';a.textContent='Skip to content';
  document.body.insertBefore(a,document.body.firstChild);
  var main=document.querySelector('main');if(main&&!main.id)main.id='main';
  document.querySelectorAll('img').forEach(function(i){i.decoding='async'});
})();

/* Polish 6: terminal cursor */
(function(){
  var code=document.querySelector('.terminal code');
  if(code){var c=document.createElement('span');c.className='t-cursor';code.appendChild(c)}
})();

/* Polish 7: copy buttons on code blocks */
(function(){
  document.querySelectorAll('pre').forEach(function(pre){
    if(pre.closest('.terminal'))return;
    var b=document.createElement('button');b.type='button';b.className='copy-btn';b.textContent='Copy';
    b.addEventListener('click',function(){
      var text=(pre.querySelector('code')||pre).innerText;
      if(navigator.clipboard)navigator.clipboard.writeText(text).then(function(){
        b.textContent='Copied';setTimeout(function(){b.textContent='Copy'},1600)});
    });
    pre.appendChild(b);
  });
})();

/* Polish 9: scrollspy + "/" focuses docs search */
(function(){
  var links=document.querySelectorAll('.site-nav a[href^="#"]');
  var secs=[...links].map(function(a){return document.querySelector(a.getAttribute('href'))}).filter(Boolean);
  if(secs.length&&'IntersectionObserver' in window){
    var io=new IntersectionObserver(function(es){es.forEach(function(e){
      if(e.isIntersecting){links.forEach(function(a){
        a.classList.toggle('active',a.getAttribute('href')==='#'+e.target.id)})}
    })},{rootMargin:'-40% 0px -55% 0px'});
    secs.forEach(function(s){io.observe(s)});
  }
  addEventListener('keydown',function(e){
    if(e.key==='/'&&!/input|textarea/i.test(document.activeElement.tagName)){
      var s=document.querySelector('input[type="search"],.doc-search input,#doc-search');
      if(s){e.preventDefault();s.focus()}
    }
  });
})();

/* Polish 10: toast + external icons */
(function(){
  var t=document.createElement('div');t.id='toast';t.setAttribute('role','status');document.body.appendChild(t);
  var timer;window.bishalToast=function(msg){t.textContent=msg;t.classList.add('show');
    clearTimeout(timer);timer=setTimeout(function(){t.classList.remove('show')},2200)};
  document.addEventListener('click',function(e){
    var b=e.target.closest('.copy-btn,[data-copy]');if(b)setTimeout(function(){bishalToast('Copied to clipboard')},50);
  });
  document.querySelectorAll('a[target="_blank"]').forEach(function(a){
    if(a.querySelector('svg,img'))return;
    a.insertAdjacentHTML('beforeend','<svg class="ext-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><path d="M7 17 17 7M9 7h8v8"/></svg>');
  });
})();

/* Polish 17: lightbox arrow-key + swipe navigation */
(function(){
  var shots=[...document.querySelectorAll('.shot')];if(!shots.length)return;
  var idx=-1;
  shots.forEach(function(s,i){s.addEventListener('click',function(){idx=i})});
  function nav(d){if(idx<0)return;idx=(idx+d+shots.length)%shots.length;shots[idx].click()}
  addEventListener('keydown',function(e){
    var lb=document.querySelector('.lightbox.open,[class*="lightbox"]:not([hidden])');
    if(!lb||getComputedStyle(lb).display==='none')return;
    if(e.key==='ArrowRight')nav(1);if(e.key==='ArrowLeft')nav(-1);
  });
  var x0=null;
  addEventListener('touchstart',function(e){x0=e.touches[0].clientX},{passive:true});
  addEventListener('touchend',function(e){
    if(x0===null||idx<0)return;var dx=e.changedTouches[0].clientX-x0;
    var lb=document.querySelector('.lightbox');
    if(lb&&getComputedStyle(lb).display!=='none'&&Math.abs(dx)>60)nav(dx<0?1:-1);
    x0=null;
  },{passive:true});
})();
