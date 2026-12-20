// Sardi Saathi frontend: Amma's screen, the family view and demo controls.
(() => {
  const cfg = window.SARDI_CONFIG || {};
  const API = (cfg.API_BASE || "").replace(/\/$/, "");
  const ELDER = cfg.ELDER_ID || "kamla";
  const params = new URLSearchParams(location.search);
  const $ = (id) => document.getElementById(id);

  if (params.get("view") === "amma") document.body.classList.add("amma-only");

  const CITIES = {
    Varanasi: [25.3176, 82.9739], Prayagraj: [25.4358, 81.8463], Lucknow: [26.8467, 80.9462],
    Kanpur: [26.4499, 80.3319], Agra: [27.1767, 78.0081], Delhi: [28.6139, 77.209],
    Patna: [25.5941, 85.1376], Gaya: [24.7955, 85.0002], Amritsar: [31.634, 74.8723],
    Chandigarh: [30.7333, 76.7794], Jaipur: [26.9124, 75.7873], Dehradun: [30.3165, 78.0322],
  };

  // ---- time, always in India time ----------------------------------------
  const pad = (n) => String(n).padStart(2, "0");
  const IST_MS = 330 * 60000;
  function istParts(date) {
    const d = new Date(date.getTime() + IST_MS);
    return { y: d.getUTCFullYear(), m: d.getUTCMonth() + 1, d: d.getUTCDate(), h: d.getUTCHours(), min: d.getUTCMinutes() };
  }
  function istISO(y, m, d, h, min) {
    const t = new Date(Date.UTC(y, m - 1, d, h, min) ); // normalises day overflow
    return `${t.getUTCFullYear()}-${pad(t.getUTCMonth() + 1)}-${pad(t.getUTCDate())}T${pad(h)}:${pad(min)}:00+05:30`;
  }
  function clockText(iso) {
    const p = istParts(new Date(iso));
    const h12 = ((p.h + 11) % 12) + 1;
    return `${h12}:${pad(p.min)} ${p.h < 12 ? "AM" : "PM"}`;
  }
  function dayText(iso) {
    return new Date(iso).toLocaleDateString("en-IN", { weekday: "short", day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
  }

  let demoAt = null; // simulated time in demo mode, null = real time
  const nowISO = () => demoAt || new Date().toISOString();

  function demoNight() {
    const p = istParts(new Date());
    return { y: p.y, m: p.m, d: p.d };
  }
  function demoTime(hhmm, nextDay) {
    const n = demoNight();
    const [h, min] = hhmm.split(":").map(Number);
    return istISO(n.y, n.m, n.d + (nextDay ? 1 : 0), h, min);
  }

  // ---- API ----------------------------------------------------------------
  async function api(method, path, body) {
    // Cache-buster: some previews (like a CloudFront port proxy) cache GET responses.
    const bust = method === "GET" ? (path.includes("?") ? "&" : "?") + "_=" + Date.now() : "";
    const res = await fetch(API + path + bust, {
      method,
      headers: body ? { "content-type": "application/json" } : undefined,
      body: body ? JSON.stringify(body) : undefined,
    });
    const data = await res.json().catch(() => ({}));
    if (!res.ok) throw Object.assign(new Error(data.error || res.statusText), { status: res.status });
    return data;
  }
  const atQuery = () => (demoAt ? `?at=${encodeURIComponent(demoAt)}` : "");

  // ---- rendering ------------------------------------------------------------
  let lastBriefText = "";

  function renderAmma(elder, status) {
    const hour = istParts(new Date(status.now)).h;
    const greeting = hour < 12 ? "सुप्रभात" : hour < 17 ? "नमस्ते" : "शुभ संध्या";
    $("greet").textContent = `${greeting}, ${elder.name} जी`;

    const brief = status.brief && status.brief.data;
    const card = $("tonight");
    $("tonight-when").textContent = brief && hour < 12 ? "बीती रात" : "आज रात";
    if (brief) {
      card.dataset.level = brief.risk.level;
      $("deg").textContent = `${Math.round(brief.risk.min_temp)}°`;
      $("level").textContent = brief.risk.label.hi;
      $("letter").textContent = brief.message_hi;
      $("listen").hidden = false;
      lastBriefText = brief.message_hi;
    } else {
      delete card.dataset.level;
      $("deg").textContent = "";
      $("level").textContent = "";
      $("letter").textContent = "आज शाम 6 बजे हम आपको रात के मौसम का हाल बताएँगे।";
      $("listen").hidden = true;
      lastBriefText = "";
    }

    $("nudge").hidden = !status.nudge_pending;
    const bed = status.bedtime && status.bedtime.data;
    $("bedtime").hidden = !bed;
    if (bed) $("bedtime-text").textContent = bed.message_hi;

    const done = Boolean(status.checkin);
    $("fine").dataset.done = String(done);
    $("thanks").hidden = !done;
    if (done) $("thanks").textContent = `धन्यवाद! घरवालों को बता दिया है। (${clockText(status.checkin.ts)})`;
  }

  const LOG_TEXT = {
    BRIEF: (e, n) => `Tonight's message sent to ${n} (${e.data.risk.label.en.toLowerCase()}, ${Math.round(e.data.risk.min_temp)}°C)`,
    BEDTIME: (e, n) => `Bedtime reminder to ${n}: put the angithi out`,
    CHECKIN: (e, n) => `${n} pressed "I'm fine"`,
    NUDGE: (e, n) => `Reminded ${n} to check in`,
    ALERT: () => "Emailed you: no check-in yet",
    ALL_CLEAR: () => "Emailed you: all is well",
  };

  function renderFamily(elder, status, events) {
    const name = elder.name_en || elder.name;
    $("who").textContent = `${elder.relation ? elder.relation + " (" + name + ")" : name} in ${elder.city}`;
    $("status").dataset.state = status.state;
    $("status-line").textContent = status.headline;

    const brief = status.brief && status.brief.data;
    if (brief) {
      const f = brief.forecast;
      $("facts").innerHTML = "";
      [["Low", `${f.min_temp}°C`], ["Feels like", `${f.feels_like_min}°C`], ["Coldest at", clock24(f.coldest_hour)]].forEach(([k, v]) => {
        const div = document.createElement("div");
        div.innerHTML = `<dt></dt><dd></dd>`;
        div.querySelector("dt").textContent = k;
        div.querySelector("dd").textContent = v;
        $("facts").appendChild(div);
      });
      $("reasons").innerHTML = "";
      brief.risk.reasons.forEach((r) => {
        const li = document.createElement("li");
        li.textContent = r;
        $("reasons").appendChild(li);
      });
      $("told-hi").textContent = brief.message_hi;
      $("told-en").textContent = brief.message_en;
      const byAgent = (brief.composed_by || "").startsWith("agent:");
      $("byline").textContent = byAgent
        ? `Written by the Strands agent on Amazon Bedrock (${brief.composed_by.slice(6)}). The danger level comes from fixed IMD rules, never from the model.`
        : "Fixed safety message, used because the model was unavailable. The danger level comes from fixed IMD rules.";
      $("told-note").hidden = !brief.family_note;
      $("told-note").textContent = brief.family_note ? `For you: ${brief.family_note}` : "";
    } else {
      $("facts").innerHTML = "<div><dt>Low</dt><dd>—</dd></div>";
      $("reasons").innerHTML = "";
      $("told-hi").textContent = "Nothing yet. Tonight's message goes out at 6 PM.";
      $("told-en").textContent = "";
      $("told-note").hidden = true;
      $("byline").textContent = "";
    }

    const log = $("log");
    log.innerHTML = "";
    if (!events.length) log.innerHTML = '<li class="log-empty">Nothing yet tonight.</li>';
    events.slice(0, 20).forEach((e) => {
      const li = document.createElement("li");
      li.dataset.type = e.type;
      const t = document.createElement("time");
      t.dateTime = e.ts;
      t.textContent = clockText(e.ts);
      const body = document.createElement("div");
      const p = document.createElement("p");
      p.textContent = (LOG_TEXT[e.type] || (() => e.type))(e, name);
      body.appendChild(p);
      if (e.data && e.data.body) {
        const d = document.createElement("details");
        d.innerHTML = "<summary>Read the email</summary><pre></pre>";
        d.querySelector("pre").textContent = `${e.data.subject}\n\n${e.data.body}`;
        body.appendChild(d);
      }
      li.append(t, body);
      log.appendChild(li);
    });

    renderBand(elder, status, events);
  }

  function clock24(hhmm) {
    if (!hhmm) return "—";
    const [h, m] = hhmm.split(":").map(Number);
    return `${((h + 11) % 12) + 1}:${pad(m)} ${h < 12 ? "AM" : "PM"}`;
  }

  // The night strip: 6 PM to 1 PM, solid lines = done, dashed = planned.
  const SPAN_MS = 19 * 3600 * 1000;
  function nightStartMs(iso) {
    const p = istParts(new Date(iso));
    const d = p.h >= 12 ? p.d : p.d - 1;
    return new Date(istISO(p.y, p.m, d, 18, 0)).getTime();
  }

  function renderBand(elder, status, events) {
    const band = $("band");
    band.querySelectorAll(".mark").forEach((m) => m.remove());
    const start = nightStartMs(status.now);
    const pos = (ms) => ((ms - start) / SPAN_MS) * 100;
    const inWindow = (ms) => ms >= start && ms <= start + SPAN_MS;
    const marks = [];
    const kinds = new Set(events.filter((e) => inWindow(Date.parse(e.ts))).map((e) => e.type));

    const EV = { BRIEF: "Brief sent", BEDTIME: "Bedtime reminder", CHECKIN: "I'm fine", NUDGE: "Reminder", ALERT: "Family emailed", ALL_CLEAR: "All clear" };
    events.forEach((e) => {
      const ms = Date.parse(e.ts);
      if (!inWindow(ms) || !EV[e.type]) return;
      marks.push({ p: pos(ms), name: EV[e.type], time: clockText(e.ts), cls: e.type === "ALERT" ? "alert" : e.type === "CHECKIN" || e.type === "ALL_CLEAR" ? "ok" : "", row: "top" });
    });

    const brief = status.brief && status.brief.data;
    if (brief) {
      const ch = brief.forecast.coldest_hour;
      if (ch) {
        const [h, m] = ch.split(":").map(Number);
        const ms = start + (((h - 18 + 24) % 24) * 60 + m) * 60000;
        marks.push({ p: pos(ms), name: `Coldest ${Math.round(brief.forecast.min_temp)}°C`, cls: "planned", row: "top" });
      }
      const morning = start + 11 * 3600 * 1000; // 05:00 next day
      const [wh, wm] = (elder.wake_by || "08:30").split(":").map(Number);
      const wake = morning + ((wh - 5) * 60 + wm) * 60000;
      const esc = brief.risk.escalation;
      if (!status.checkin) {
        if (!kinds.has("NUDGE")) marks.push({ p: pos(wake + esc.remind_after_min * 60000), name: "Reminder", cls: "planned", row: "bottom" });
        if (!kinds.has("ALERT")) marks.push({ p: pos(wake + esc.alert_family_after_min * 60000), name: "Email family", cls: "planned", row: "bottom" });
      }
      if (["HIGH", "SEVERE"].includes(brief.risk.level) && brief.risk.co_warning && !kinds.has("BEDTIME")) {
        marks.push({ p: pos(start + 3.5 * 3600 * 1000), name: "Bedtime reminder", cls: "planned", row: "bottom" });
      }
      $("band-caption").textContent = `Solid lines have happened. Dashed lines are what Sardi Saathi will do if ${elder.name_en || elder.name} doesn't check in.`;
    } else {
      $("band-caption").textContent = "Planned steps appear here once tonight's brief goes out.";
    }

    // Marks within a few minutes of each other become one line with a combined label.
    const merged = [];
    marks.sort((a, b) => a.p - b.p).forEach((mk) => {
      const prev = merged[merged.length - 1];
      if (prev && mk.p - prev.p < 3 && (prev.cls === "planned") === (mk.cls === "planned")) {
        prev.names.push(mk.name);
        prev.time = mk.time || prev.time;
        if (mk.cls === "ok" || (mk.cls === "alert" && prev.cls !== "ok")) prev.cls = mk.cls;
      } else {
        merged.push({ ...mk, names: [mk.name] });
      }
    });
    const RANK = ["I'm fine", "All clear", "Family emailed", "Reminder", "Email family"];
    const rank = (n) => (RANK.includes(n) ? RANK.indexOf(n) : 9);
    merged.forEach((mk) => {
      const shown = [...mk.names].sort((a, b) => rank(a) - rank(b)).slice(0, 2);
      mk.label = shown.join(", ") + (mk.time ? ` ${mk.time}` : "");
    });

    // Lay labels out by their real size: flip a label to the left of its line if it
    // would run off the strip, and move it to the other row if it would overlap.
    const bandBox = band.getBoundingClientRect();
    const rowEnd = { top: -Infinity, bottom: -Infinity };
    merged.forEach((mk) => {
      const el = document.createElement("div");
      el.className = `mark ${mk.row} ${mk.cls}`;
      el.style.left = `${Math.max(0, Math.min(100, mk.p))}%`;
      const s = document.createElement("span");
      s.textContent = mk.label;
      el.appendChild(s);
      band.appendChild(el);
      let box = s.getBoundingClientRect();
      if (box.right > bandBox.right - 4) {
        el.classList.add("flip");
        box = s.getBoundingClientRect();
      }
      const other = mk.row === "top" ? "bottom" : "top";
      let row = mk.row;
      if (box.left < rowEnd[row] + 8 && box.left >= rowEnd[other] + 8) {
        el.classList.replace(row, other);
        row = other;
      }
      rowEnd[row] = Math.max(rowEnd[row], box.right);
    });

    const nowP = pos(Date.parse(status.now));
    $("now-line").hidden = !(nowP >= 0 && nowP <= 100);
    $("now-line").style.left = `${nowP}%`;
  }

  // ---- data flow -------------------------------------------------------------
  let busy = false;
  async function refresh() {
    if (busy) return;
    try {
      const [{ elder, status }, events] = await Promise.all([
        api("GET", `/elders/${ELDER}${atQuery()}`),
        api("GET", `/elders/${ELDER}/timeline${atQuery()}`),
      ]);
      renderAmma(elder, status);
      renderFamily(elder, status, events);
      fillProfile(elder);
    } catch (err) {
      if (err.status === 404) {
        try { await api("POST", "/demo/reset", { elder_id: ELDER }); return refresh(); } catch (_) { /* demo routes off */ }
        $("status-line").textContent = "Add the person you look after under \u201cWho you look after\u201d.";
      } else {
        $("status-line").textContent = API.includes("REPLACE-ME")
          ? "Set API_BASE in config.js to the ApiUrl from sam deploy."
          : `Can't reach the server: ${err.message}`;
      }
    }
  }

  function showClock() {
    $("clock").textContent = demoAt ? `${dayText(demoAt)}, ${clockText(demoAt)}` : "Real time";
  }

  async function withBusy(btn, fn) {
    btn.setAttribute("aria-busy", "true");
    btn.disabled = true;
    busy = true;
    try { await fn(); } catch (err) { alertBox(err.message); }
    finally { busy = false; btn.removeAttribute("aria-busy"); btn.disabled = false; showClock(); await refresh(); }
  }
  function alertBox(msg) { $("status-line").textContent = `Something went wrong: ${msg}`; }

  $("run-brief").addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    const t = $("temp").value;
    await api("POST", "/demo/brief", { elder_id: ELDER, min_temp: t === "" ? null : Number(t) });
    demoAt = demoTime("18:05", false);
  }));

  document.querySelectorAll("[data-jump]").forEach((btn) => btn.addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    const at = demoTime(btn.dataset.jump, btn.dataset.next === "1");
    await api("POST", "/demo/watch", { elder_id: ELDER, at });
    demoAt = at;
  })));

  $("reset").addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    await api("POST", "/demo/reset", { elder_id: ELDER });
    demoAt = null;
  }));

  $("fine").addEventListener("click", (e) => withBusy(e.currentTarget, async () => {
    await api("POST", `/elders/${ELDER}/checkin`, demoAt ? { at: demoAt } : {});
    $("thanks").hidden = false;
    $("thanks").textContent = "धन्यवाद! घरवालों को बता दिया है।";
    if (demoAt) demoAt = new Date(Date.parse(demoAt) + 60000).toISOString();
  }));

  $("listen").addEventListener("click", async () => {
    if (!lastBriefText) return;
    try {
      const { audio_b64 } = await api("POST", "/speak", { text: lastBriefText });
      await new Audio(`data:audio/mp3;base64,${audio_b64}`).play();
    } catch (_) {
      // Fallback: the browser's own Hindi voice.
      const u = new SpeechSynthesisUtterance(lastBriefText);
      u.lang = "hi-IN";
      speechSynthesis.speak(u);
    }
  });

  // ---- profile form ------------------------------------------------------------
  const citySel = $("city");
  Object.keys(CITIES).forEach((c) => citySel.add(new Option(c, c)));
  let profileFilled = false;
  function fillProfile(elder) {
    if (profileFilled) return;
    profileFilled = true;
    const f = $("profile");
    ["name", "name_en", "relation", "heating", "wake_by"].forEach((k) => { if (elder[k] != null && f[k]) f[k].value = elder[k]; });
    if (CITIES[elder.city]) citySel.value = elder.city;
  }
  $("profile").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(e.currentTarget);
    const city = f.get("city");
    try {
      await api("POST", "/elders", {
        id: ELDER, name: f.get("name"), name_en: f.get("name_en"), relation: f.get("relation"),
        city, lat: CITIES[city][0], lon: CITIES[city][1], heating: f.get("heating"), wake_by: f.get("wake_by"),
      });
      $("profile-note").textContent = "Saved. Tonight's brief will use these details.";
      await refresh();
    } catch (err) {
      $("profile-note").textContent = `Not saved: ${err.message}`;
    }
  });

  showClock();
  refresh();
  setInterval(refresh, 5000);
})();
