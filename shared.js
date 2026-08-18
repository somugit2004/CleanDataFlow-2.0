/* ==================================================
   CLEANDATAFLOW 2.0 - GLOBAL SHARED JAVASCRIPT
   ================================================== */

let globalStockMarketData = [
  { symbol: "RELIANCE", price: 2845.20, change: +1.20, positive: true },
  { symbol: "TCS", price: 3980.50, change: +0.80, positive: true },
  { symbol: "HDFCBANK", price: 1450.10, change: -1.40, positive: false },
  { symbol: "INFY", price: 1620.00, change: +2.10, positive: true },
  { symbol: "ICICIBANK", price: 1080.75, change: +1.50, positive: true },
  { symbol: "SBIN", price: 760.30, change: -1.10, positive: false },
  { symbol: "BHARTIARTL", price: 1210.90, change: +0.40, positive: true },
  { symbol: "ITC", price: 430.25, change: +0.20, positive: true },
  { symbol: "TATAMOTORS", price: 980.40, change: +2.10, positive: true }
];

document.addEventListener("DOMContentLoaded", () => {
  initMobileNav();
  initActiveNavHighlight();
  initGlobalClock();
  initMarketStatus();
  initGlobalTicker();
  initCursorGlow();
});

window.addEventListener("hashchange", () => {
  initActiveNavHighlight();
});

// Mobile Navigation Drawer / Hamburger Toggle Engine
function initMobileNav() {
  const navContainer = document.querySelector(".global-navbar-container");
  const navLinks = document.querySelector(".global-nav-links, #main-nav");
  if (!navContainer || !navLinks) return;

  // Check if toggle already exists
  let toggleBtn = navContainer.querySelector(".global-nav-toggle");
  if (!toggleBtn) {
    toggleBtn = document.createElement("button");
    toggleBtn.className = "global-nav-toggle";
    toggleBtn.type = "button";
    toggleBtn.setAttribute("aria-label", "Toggle Navigation Menu");
    toggleBtn.setAttribute("aria-expanded", "false");
    toggleBtn.setAttribute("aria-controls", "main-nav");
    toggleBtn.innerHTML = `<span class="material-symbols-outlined text-2xl">menu</span>`;
    
    // Insert toggle button before status or at end of container
    const statusEl = navContainer.querySelector(".global-nav-status");
    if (statusEl) {
      navContainer.insertBefore(toggleBtn, statusEl);
    } else {
      navContainer.appendChild(toggleBtn);
    }
  }

  function setMenuOpen(open) {
    if (open) {
      navLinks.classList.add("open");
      toggleBtn.setAttribute("aria-expanded", "true");
      toggleBtn.innerHTML = `<span class="material-symbols-outlined text-2xl">close</span>`;
    } else {
      navLinks.classList.remove("open");
      toggleBtn.setAttribute("aria-expanded", "false");
      toggleBtn.innerHTML = `<span class="material-symbols-outlined text-2xl">menu</span>`;
    }
  }

  toggleBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    const isOpen = navLinks.classList.contains("open");
    setMenuOpen(!isOpen);
  });

  // Close menu when a navigation item is clicked
  navLinks.querySelectorAll(".global-nav-link").forEach(link => {
    link.addEventListener("click", () => {
      setMenuOpen(false);
    });
  });

  // Close when clicking outside
  document.addEventListener("click", (e) => {
    if (navLinks.classList.contains("open") && !e.target.closest(".global-navbar")) {
      setMenuOpen(false);
    }
  });

  // Close on Escape key
  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape" && navLinks.classList.contains("open")) {
      setMenuOpen(false);
      toggleBtn.focus();
    }
  });

  // Close menu on screen resize to desktop
  window.addEventListener("resize", () => {
    if (window.innerWidth > 1024 && navLinks.classList.contains("open")) {
      setMenuOpen(false);
    }
  });
}

// Highlight active navigation link automatically
function initActiveNavHighlight() {
  const currentPath = window.location.pathname.toLowerCase();
  const currentHash = window.location.hash.toLowerCase();
  const navLinks = document.querySelectorAll(".global-nav-link, .nav-item");

  navLinks.forEach(link => {
    const href = link.getAttribute("href");
    if (!href) return;

    const hrefLower = href.toLowerCase();
    link.classList.remove("active");

    if (currentPath.includes("watchlist.html") && hrefLower.includes("watchlist.html")) {
      link.classList.add("active");
    } else if (
      (currentPath.endsWith("index.html") || currentPath.endsWith("/") || currentPath.endsWith("stockstock") || currentPath.endsWith("stockstock/")) &&
      currentHash !== "#watchlist" &&
      (hrefLower === "index.html" || hrefLower === "./" || hrefLower === "/")
    ) {
      link.classList.add("active");
    } else if (currentPath.includes("stocks.html") && hrefLower === "stocks.html") {
      link.classList.add("active");
    } else if (currentPath.includes("analysis.html") && hrefLower === "analysis.html") {
      link.classList.add("active");
    } else if (currentPath.includes("indices.html") && hrefLower === "indices.html") {
      link.classList.add("active");
    }
  });
}

/* Central Environment-Aware API Endpoint Resolver */
function getApiUrl(endpoint) {
  const path = endpoint.startsWith("/") ? endpoint : `/${endpoint}`;
  
  // 1. Window or Meta Tag Explicit API Base URL Override
  if (window.API_BASE_URL) {
    return `${window.API_BASE_URL.replace(/\/$/, "")}${path}`;
  }
  const metaApi = document.querySelector('meta[name="api-base-url"]');
  if (metaApi && metaApi.content) {
    return `${metaApi.content.replace(/\/$/, "")}${path}`;
  }

  // 2. Local Development Fallback (file:// protocol or non-8000 localhost dev server port like 5500, 5173, 3000, 8080)
  const isLocalhost = window.location.hostname === "localhost" || window.location.hostname === "127.0.0.1" || window.location.hostname === "";
  const isFileProtocol = window.location.protocol === "file:";
  
  if (isFileProtocol || (isLocalhost && window.location.port !== "8000")) {
    return `http://localhost:8000${path}`;
  }

  // 3. Same-origin deployment (Vercel production, FastAPI serving frontend on port 8000, etc.)
  return path;
}


// Fetch Live Market Status from FastAPI Backend
async function initMarketStatus() {
  const statusElements = document.querySelectorAll(".global-nav-status span:last-child, .market-status-text");
  const badgeElements = document.querySelectorAll(".market-status-badge");

  async function updateStatus() {
    try {
      const resp = await fetch(getApiUrl("/api/market-status"));
      if (resp.ok) {
        const data = await resp.json();
        const statusText = (data.market_status || "CLOSED").replace(/_/g, " ");
        const dots = document.querySelectorAll(".global-nav-status span:first-child, .market-status-dot");

        statusElements.forEach(el => {
          el.textContent = `MARKET ${statusText}`;
        });

        badgeElements.forEach(badge => {
          const textEl = badge.querySelector(".badge-text") || badge;
          textEl.textContent = statusText;
        });

        dots.forEach(dotElement => {
          if (data.market_status === "OPEN") {
            dotElement.className = "w-2 h-2 rounded-full bg-emerald-500 animate-pulse";
          } else if (data.market_status === "PRE_OPEN" || data.market_status === "TRANSITION") {
            dotElement.className = "w-2 h-2 rounded-full bg-amber-500 animate-pulse";
          } else {
            dotElement.className = "w-2 h-2 rounded-full bg-slate-500";
          }
        });
      }
    } catch (e) {
      // Keep fallback static text if backend starting
    }
  }

  updateStatus();
  setInterval(updateStatus, 15000);
}

// Live Time Display (IST / UTC)
function initGlobalClock() {
  function updateClock() {
    const clockElements = document.querySelectorAll("#live-time, .live-time-display");
    if (clockElements.length === 0) return;

    const now = new Date();
    const timeString = now.toLocaleTimeString("en-IN", { hour12: false, timeZone: "Asia/Kolkata" });
    
    clockElements.forEach(el => {
      el.textContent = `${timeString} IST`;
    });
  }

  setInterval(updateClock, 1000);
  updateClock();
}

/* Global XSS HTML Escaper Utility */
function escapeHTML(str) {
  if (str === null || str === undefined) return "";
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}
window.escapeHTML = escapeHTML;

// Populate and Update Global Stock Ticker from Backend API (No Math.random)
async function initGlobalTicker() {
  const tickerContainers = document.querySelectorAll(".global-ticker, #ticker-content, #stocks-ticker, #analysis-ticker, #indices-ticker, #watchlist-ticker");
  if (tickerContainers.length === 0) return;

  function renderTickerHTML() {
    let html = "";
    const items = [...globalStockMarketData, ...globalStockMarketData, ...globalStockMarketData];
    items.forEach(s => {
      const isPos = s.positive;
      const colorClass = isPos ? "ticker-up" : "ticker-down";
      const sign = isPos ? "▲ +" : "▼ ";
      const safeSym = escapeHTML(s.symbol);
      html += `
        <span class="ticker-item cursor-pointer" onclick="handleTickerClick('${safeSym}')">
          <span class="ticker-sym">${safeSym}</span>
          <span class="ticker-price">${s.price ? '₹' + Number(s.price).toFixed(2) : 'N/A'}</span>
          <span class="${colorClass}">${sign}${Math.abs(s.change_pct || s.change || 0).toFixed(2)}%</span>
        </span> | 
      `;
    });

    tickerContainers.forEach(container => {
      container.innerHTML = html;
    });
  }

  async function fetchTickerData() {
    try {
      const resp = await fetch(getApiUrl("/api/stocks"));
      if (resp.ok) {
        const res = await resp.json();
        if (res.stocks && res.stocks.length > 0) {
          globalStockMarketData = res.stocks.map(st => ({
            symbol: st.symbol,
            price: st.price,
            change: st.change,
            change_pct: st.change_pct,
            positive: (st.change_pct >= 0)
          }));
          renderTickerHTML();
        }
      }
    } catch (e) {
      renderTickerHTML();
    }
  }

  fetchTickerData();
  setInterval(fetchTickerData, 30000);
}

// Handle clicking a ticker item (preserves symbol parameter)
function handleTickerClick(symbol) {
  if (window.location.pathname.includes("analysis.html") && typeof switchAnalysisStock === "function") {
    switchAnalysisStock(symbol);
  } else {
    window.location.href = `analysis.html?symbol=${encodeURIComponent(symbol)}`;
  }
}

// High-Tech Smooth Cursor Highlight & Pulse Animation Engine
// Only enabled on devices with fine pointer (mouse/trackpad) and when reduced motion is not requested
function initCursorGlow() {
  const hasFinePointer = window.matchMedia && window.matchMedia("(hover: hover) and (pointer: fine)").matches;
  const prefersReducedMotion = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // Touch devices and reduced-motion users have fake cursor disabled
  if (!hasFinePointer || prefersReducedMotion) {
    const existing = document.querySelectorAll(".global-cursor-glow, .global-cursor-ring, .global-cursor-dot");
    existing.forEach(el => el.remove());
    return;
  }

  let glow = document.querySelector(".global-cursor-glow, #cursor-glow");
  if (!glow) {
    glow = document.createElement("div");
    glow.className = "global-cursor-glow";
    glow.id = "cursor-glow";
    document.body.appendChild(glow);
  }

  let ring = document.querySelector(".global-cursor-ring");
  if (!ring) {
    ring = document.createElement("div");
    ring.className = "global-cursor-ring";
    document.body.appendChild(ring);
  }

  let dot = document.querySelector(".global-cursor-dot");
  if (!dot) {
    dot = document.createElement("div");
    dot.className = "global-cursor-dot";
    document.body.appendChild(dot);
  }

  let mouseX = window.innerWidth / 2;
  let mouseY = window.innerHeight / 2;
  let ringX = mouseX;
  let ringY = mouseY;
  let glowX = mouseX;
  let glowY = mouseY;
  let isMoving = false;
  let rafId = null;

  // Performance-optimized RAF Loop that pauses when stationary
  function renderCursor() {
    ringX += (mouseX - ringX) * 0.25;
    ringY += (mouseY - ringY) * 0.25;
    glowX += (mouseX - glowX) * 0.12;
    glowY += (mouseY - glowY) * 0.12;

    dot.style.left = `${mouseX}px`;
    dot.style.top = `${mouseY}px`;
    ring.style.left = `${ringX}px`;
    ring.style.top = `${ringY}px`;
    glow.style.left = `${glowX}px`;
    glow.style.top = `${glowY}px`;

    const delta = Math.abs(mouseX - ringX) + Math.abs(mouseY - ringY) + Math.abs(mouseX - glowX) + Math.abs(mouseY - glowY);
    if (delta > 0.1 || isMoving) {
      rafId = requestAnimationFrame(renderCursor);
    } else {
      rafId = null;
    }
  }

  function startRaf() {
    if (!rafId) {
      rafId = requestAnimationFrame(renderCursor);
    }
  }

  window.addEventListener("mousemove", e => {
    mouseX = e.clientX;
    mouseY = e.clientY;
    if (!isMoving) {
      isMoving = true;
      glow.style.opacity = "1";
      ring.style.opacity = "1";
      dot.style.opacity = "1";
    }
    startRaf();
  }, { passive: true });

  window.addEventListener("mouseleave", () => {
    isMoving = false;
    glow.style.opacity = "0";
    ring.style.opacity = "0";
    dot.style.opacity = "0";
  });

  window.addEventListener("mouseenter", () => {
    isMoving = true;
    glow.style.opacity = "1";
    ring.style.opacity = "1";
    dot.style.opacity = "1";
    startRaf();
  });

  // Interactive Hover Target Highlighting
  const interactiveSelector = "a, button, input, select, textarea, .ticker-item, .stock-row, .card, .btn, [role='button'], .cursor-pointer, .nav-item, .stock-tf-btn, .idx-tf-btn";

  document.addEventListener("mouseover", e => {
    if (e.target.closest(interactiveSelector)) {
      glow.classList.add("cursor-hovering");
      ring.classList.add("cursor-hovering");
      dot.classList.add("cursor-hovering");
    }
  }, { passive: true });

  document.addEventListener("mouseout", e => {
    if (e.target.closest(interactiveSelector)) {
      glow.classList.remove("cursor-hovering");
      ring.classList.remove("cursor-hovering");
      dot.classList.remove("cursor-hovering");
    }
  }, { passive: true });

  // Click Ripple Burst Animation
  window.addEventListener("click", e => {
    const ripple = document.createElement("div");
    ripple.className = "cursor-click-ripple";
    ripple.style.left = `${e.clientX}px`;
    ripple.style.top = `${e.clientY}px`;
    document.body.appendChild(ripple);

    setTimeout(() => {
      ripple.remove();
    }, 600);
  }, { passive: true });
}

