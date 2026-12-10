"use strict";

const $ = (selector) => document.querySelector(selector);
const encoder = new TextEncoder();

const TAB_TITLES = {
  attendee: "Attendee wallet",
  organizer: "Organizer desk",
  explorer: "Network observatory",
  lab: "Difficulty lab",
};

let state = null;
let wallet = null;
let adminToken = "";
let currentReceipt = null;
let refreshing = false;
let toastTimer = null;
let lastLabVersion = "";
let lastBlocksKey = "";
const openBlockHeights = new Set();

const escapeHTML = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (ch) => ({
    "&": "&amp;",
    "<": "&lt;",
    ">": "&gt;",
    '"': "&quot;",
    "'": "&#39;",
  }[ch]));

const short = (value, length = 12) => String(value || "").slice(0, length) + "…";
const when = (ms) =>
  new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" });
const canonical = (value) => JSON.stringify(sortValue(value));

function sortValue(value) {
  if (Array.isArray(value)) return value.map(sortValue);
  if (value !== null && typeof value === "object") {
    return Object.fromEntries(
      Object.keys(value).sort().map((key) => [key, sortValue(value[key])])
    );
  }
  return value;
}

function bytes64(bytes) {
  return btoa(Array.from(new Uint8Array(bytes), (b) => String.fromCharCode(b)).join(""));
}

function from64(value) {
  return Uint8Array.from(atob(value), (c) => c.charCodeAt(0));
}

function hex(bytes) {
  return Array.from(new Uint8Array(bytes), (b) => b.toString(16).padStart(2, "0")).join("");
}

function fromHex(value) {
  if (!/^[0-9a-f]{64}$/.test(value)) throw new Error("Invalid SHA-256 value");
  return Uint8Array.from(value.match(/../g), (b) => parseInt(b, 16));
}

async function sha(value) {
  const bytes = typeof value === "string" ? encoder.encode(value) : value;
  return hex(await crypto.subtle.digest("SHA-256", bytes));
}

function pem(bytes) {
  return (
    "-----BEGIN PUBLIC KEY-----\n" +
    bytes64(bytes).match(/.{1,64}/g).join("\n") +
    "\n-----END PUBLIC KEY-----\n"
  );
}

function spki(value) {
  return from64(value.replace(/-----[^-]+-----/g, "").replace(/\s/g, ""));
}

function renderIdenticon(hexId) {
  const clean = (hexId || "").replace(/[^0-9a-f]/gi, "").padEnd(16, "0");
  const cells = [];
  for (let row = 0; row < 5; row++) {
    for (let col = 0; col < 3; col++) {
      const nib = parseInt(clean[(row * 3 + col) % clean.length], 16);
      if (nib % 2 === 0) {
        cells.push(`<rect x="${col * 6}" y="${row * 6}" width="5" height="5" rx="1"/>`);
        if (col !== 2) {
          cells.push(`<rect x="${(4 - col) * 6}" y="${row * 6}" width="5" height="5" rx="1"/>`);
        }
      }
    }
  }
  return `<svg viewBox="0 0 29 29" width="30" height="30" fill="#a5b4fc" aria-hidden="true">${cells.join("")}</svg>`;
}

function toast(message, error = false) {
  clearTimeout(toastTimer);
  const el = $("#toast");
  el.textContent = message;
  el.classList.toggle("error", error);
  el.hidden = false;
  toastTimer = setTimeout(() => {
    el.hidden = true;
  }, error ? 8000 : 5500);
}

async function api(path, body, admin = false) {
  const headers = {};
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (admin) {
    if (!adminToken) {
      $("#unlock-dialog").showModal();
      throw new Error("Unlock organizer controls first.");
    }
    headers.Authorization = "Bearer " + adminToken;
  }
  const response = await fetch(path, {
    method: body === undefined ? "GET" : "POST",
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
    cache: "no-store",
  });
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || `HTTP ${response.status}`);
  return result;
}

function download(value, filename) {
  const url = URL.createObjectURL(
    new Blob([JSON.stringify(value, null, 2)], { type: "application/json" })
  );
  const link = document.createElement("a");
  link.href = url;
  link.download = filename;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function busy(button, action) {
  const text = button?.textContent;
  if (button) {
    button.disabled = true;
    button.textContent = "Working…";
  }
  try {
    await action();
    await refresh();
  } catch (error) {
    toast(error.message || "The operation failed.", true);
  } finally {
    if (button) {
      button.textContent = text;
      button.disabled = false;
    }
    if (state) {
      renderWallet();
      $("#lab-start").disabled = state.lab.status === "running";
      $("#lab-stop").disabled = state.lab.status !== "running";
      $("#lab-mode").disabled = state.lab.status === "running";
    }
  }
}

function bindForm(selector, action) {
  $(selector).addEventListener("submit", (e) => {
    e.preventDefault();
    busy(e.submitter, action);
  });
}

function switchTab(tabName) {
  for (const candidate of document.querySelectorAll("[data-tab]")) {
    const active = candidate.dataset.tab === tabName;
    candidate.classList.toggle("active", active);
    if (active) candidate.setAttribute("aria-current", "page");
    else candidate.removeAttribute("aria-current");
  }
  for (const section of document.querySelectorAll(".workspace")) {
    section.hidden = section.id !== `tab-${tabName}`;
  }
  $("#page-title").textContent = TAB_TITLES[tabName] || "ConferenceChain";
}

async function copyTextFrom(selector, label) {
  const text = $(selector)?.textContent?.trim();
  if (!text || text === "—") return;
  try {
    await navigator.clipboard.writeText(text);
    toast(`${label} copied to clipboard.`);
  } catch {
    toast("Could not access clipboard; select and copy manually.", true);
  }
}

async function derive(password, salt, usages) {
  const material = await crypto.subtle.importKey(
    "raw",
    encoder.encode(password),
    "PBKDF2",
    false,
    ["deriveKey"]
  );
  return crypto.subtle.deriveKey(
    { name: "PBKDF2", salt, iterations: 600000, hash: "SHA-256" },
    material,
    { name: "AES-GCM", length: 256 },
    false,
    usages
  );
}

async function createWallet(name, email, password) {
  const pair = await crypto.subtle.generateKey(
    {
      name: "RSA-PSS",
      modulusLength: 2048,
      publicExponent: new Uint8Array([1, 0, 1]),
      hash: "SHA-256",
    },
    true,
    ["sign", "verify"]
  );
  const pkcs8 = new Uint8Array(await crypto.subtle.exportKey("pkcs8", pair.privateKey));
  const publicKey = pem(await crypto.subtle.exportKey("spki", pair.publicKey));
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const iv = crypto.getRandomValues(new Uint8Array(12));
  const plaintext = encoder.encode(
    JSON.stringify({ pkcs8: bytes64(pkcs8), public_key: publicKey, name, email })
  );
  const aes = await derive(password, salt, ["encrypt"]);
  const encrypted = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, aes, plaintext);
  const privateKey = await crypto.subtle.importKey(
    "pkcs8",
    pkcs8,
    { name: "RSA-PSS", hash: "SHA-256" },
    false,
    ["sign"]
  );
  pkcs8.fill(0);
  plaintext.fill(0);
  return {
    privateKey,
    publicKey,
    name,
    email,
    id: await sha(publicKey),
    backup: {
      wallet_version: 2,
      kdf: "PBKDF2-SHA256",
      iterations: 600000,
      cipher: "AES-256-GCM",
      salt: bytes64(salt),
      iv: bytes64(iv),
      ciphertext: bytes64(encrypted),
    },
  };
}

async function importWallet(backup, password) {
  if (
    backup.wallet_version !== 2 ||
    backup.kdf !== "PBKDF2-SHA256" ||
    backup.iterations !== 600000 ||
    backup.cipher !== "AES-256-GCM"
  ) {
    throw new Error("Expected a Studio v2 .ccwallet file.");
  }
  if (typeof backup.ciphertext !== "string" || backup.ciphertext.length > 50000) {
    throw new Error("Invalid wallet size.");
  }
  const salt = from64(backup.salt);
  const iv = from64(backup.iv);
  if (salt.length !== 16 || iv.length !== 12) {
    throw new Error("Invalid wallet encryption parameters.");
  }
  let plaintext;
  try {
    plaintext = new Uint8Array(
      await crypto.subtle.decrypt(
        { name: "AES-GCM", iv },
        await derive(password, salt, ["decrypt"]),
        from64(backup.ciphertext)
      )
    );
  } catch {
    throw new Error("Incorrect password or damaged wallet file.");
  }
  const contents = JSON.parse(new TextDecoder().decode(plaintext));
  const pkcs8 = from64(contents.pkcs8);
  const privateKey = await crypto.subtle.importKey(
    "pkcs8",
    pkcs8,
    { name: "RSA-PSS", hash: "SHA-256" },
    false,
    ["sign"]
  );
  const publicKey = contents.public_key;
  const publicCryptoKey = await crypto.subtle.importKey(
    "spki",
    spki(publicKey),
    { name: "RSA-PSS", hash: "SHA-256" },
    false,
    ["verify"]
  );
  const challenge = crypto.getRandomValues(new Uint8Array(32));
  const proof = await crypto.subtle.sign({ name: "RSA-PSS", saltLength: 32 }, privateKey, challenge);
  if (!(await crypto.subtle.verify({ name: "RSA-PSS", saltLength: 32 }, publicCryptoKey, proof, challenge))) {
    throw new Error("Wallet's public and private keys do not match.");
  }
  pkcs8.fill(0);
  plaintext.fill(0);
  return {
    privateKey,
    publicKey,
    name: contents.name,
    email: contents.email,
    id: await sha(publicKey),
    backup,
  };
}

async function signed(payload) {
  if (!wallet) throw new Error("Create or unlock your own wallet first.");
  const signature = bytes64(
    await crypto.subtle.sign(
      { name: "RSA-PSS", saltLength: 32 },
      wallet.privateKey,
      encoder.encode(canonical(payload))
    )
  );
  const record = { payload, signature };
  record.tx_id = await sha(canonical(record));
  return record;
}

function updateOptions(selector, options, placeholder) {
  const el = $(selector);
  const selected = el.value;
  const content =
    `<option value="">${placeholder}</option>` +
    options
      .map(([value, label]) => `<option value="${escapeHTML(value)}">${escapeHTML(label)}</option>`)
      .join("");
  if (el.dataset.content !== content) {
    el.innerHTML = content;
    el.dataset.content = content;
    el.value = selected;
  }
}

function renderWallet() {
  $("#wallet-empty").hidden = !!wallet;
  $("#wallet-loaded").hidden = !wallet;

  const registered = !!(wallet && state && state.view.attendees.some((p) => p.attendee_id === wallet.id));
  const pendingReg = !!(
    wallet &&
    state &&
    state.pending.some((r) => r.payload.type === "registration" && r.payload.attendee_id === wallet.id)
  );
  const hasCheckin = !!(
    wallet &&
    state &&
    (state.view.attendance.some((r) => r.attendee_id === wallet.id) ||
      state.pending.some((r) => r.payload.type === "attendance" && r.payload.attendee_id === wallet.id))
  );

  $("#sidebar-wallet-pill").textContent = wallet
    ? `${wallet.name} (${registered ? "Registered" : pendingReg ? "Pending" : "Unlocked"})`
    : "Wallet locked";

  $("#step-wallet").className = "step-item " + (wallet ? "done" : "active");
  $("#step-register").className =
    "step-item " + (registered ? "done" : wallet ? "active" : "");
  $("#step-checkin").className =
    "step-item " + (hasCheckin ? "done" : registered ? "active" : "");

  if (!wallet || !state) return;

  $("#wallet-avatar").textContent = wallet.name.slice(0, 1).toUpperCase();
  $("#pass-identicon").innerHTML = renderIdenticon(wallet.id);
  $("#identity-name").textContent = wallet.name;
  $("#identity-email").textContent = wallet.email;
  $("#identity-id").textContent = wallet.id;
  $("#identity-status").textContent = registered
    ? "REGISTERED ON-CHAIN"
    : pendingReg
    ? "REGISTRATION PENDING"
    : "WALLET READY · NOT REGISTERED";
  $("#identity-status").className =
    "tag " + (registered ? "success" : pendingReg ? "pending" : "");

  const button = $("#register-button");
  button.disabled = registered || pendingReg;
  button.textContent = registered
    ? "Registration confirmed ✓"
    : pendingReg
    ? "Waiting for block confirmation…"
    : "Sign & submit registration";

  const hint = $("#attendee-next-hint");
  if (pendingReg && !registered) {
    $("#attendee-hint-text").textContent = "Registration is in the mempool. Mine a block to unlock check-in.";
    hint.hidden = false;
  } else if (!registered) {
    $("#attendee-hint-text").textContent = "Sign and broadcast your registration, then mine a block.";
    hint.hidden = false;
  } else {
    hint.hidden = true;
  }
}

function renderSessions() {
  const registered = !!(wallet && state.view.attendees.some((p) => p.attendee_id === wallet.id));
  $("#session-count").textContent = `${state.view.sessions.length} SESSIONS`;
  $("#session-list").innerHTML =
    state.view.sessions
      .map((event) => {
        const confirmed =
          wallet &&
          state.view.attendance.some(
            (row) => row.attendee_id === wallet.id && row.session_id === event.session_id
          );
        const pending =
          wallet &&
          state.pending.some(
            (row) =>
              row.payload.type === "attendance" &&
              row.payload.attendee_id === wallet.id &&
              row.payload.session_id === event.session_id
          );
        const open = state.now_ms >= event.opens_ms && state.now_ms <= event.closes_ms;
        const count = state.view.attendance.filter(
          (row) => row.session_id === event.session_id
        ).length;
        const label = confirmed
          ? "Confirmed ✓"
          : pending
          ? "Pending…"
          : !open
          ? "Window closed"
          : !wallet
          ? "Unlock wallet"
          : !registered
          ? "Register first"
          : "Sign check-in →";
        return `<div class="session-card">
          <span class="session-number">${escapeHTML(event.session_id)}</span>
          <div>
            <h3>${escapeHTML(event.title)}</h3>
            <p>
              <span class="status-dot ${open ? "" : "closed"}"></span>
              <span>${open ? "Check-in open" : "Check-in closed"}</span>
              <span>·</span>
              <span>${escapeHTML(event.room)}</span>
              <span>·</span>
              <span>${count} confirmed</span>
            </p>
          </div>
          <button class="button ${confirmed ? "subtle" : "secondary"}" data-checkin="${escapeHTML(event.session_id)}" ${
          !registered || !open || confirmed || pending ? "disabled" : ""
        }>${label}</button>
        </div>`;
      })
      .join("") || '<div class="empty-state">No confirmed sessions yet.</div>';

  const own = wallet
    ? state.view.attendance.filter((row) => row.attendee_id === wallet.id)
    : [];
  const pending = wallet
    ? state.pending.filter(
        (row) => row.payload.type === "attendance" && row.payload.attendee_id === wallet.id
      )
    : [];
  $("#my-attendance").innerHTML = !wallet
    ? "Unlock a wallet to view your signed check-ins and receipts."
    : own
        .map(
          (row) =>
            `<div class="trail-row"><div><strong>${escapeHTML(row.session_id)}</strong><small>${when(
              row.timestamp_ms
            )} · block #${row.block_height}</small></div><button class="text-button" data-receipt="${
              row.tx_id
            }">Verify receipt ↗</button></div>`
        )
        .join("") +
        pending
          .map(
            (row) =>
              `<div class="trail-row"><div><strong>${escapeHTML(
                row.payload.session_id
              )}</strong><small>Signed at ${when(
                row.payload.timestamp_ms
              )}</small></div><span class="tag pending">PENDING</span></div>`
          )
          .join("") || "No check-ins yet.";
}

function renderQueries() {
  updateOptions(
    "#query-attendee",
    state.view.attendees.map((p) => [p.attendee_id, `${p.name} · ${p.email}`]),
    "Choose a registered attendee"
  );
  updateOptions(
    "#query-session",
    state.view.sessions.map((s) => [s.session_id, `${s.session_id} · ${s.title}`]),
    "Choose a session"
  );
  const identity = $("#query-attendee").value;
  const sessionId = $("#query-session").value;
  const receiptButton = (row) =>
    `<button class="text-button" data-receipt="${row.tx_id}">Receipt ↗</button>`;

  const attendeeRows = identity
    ? state.view.attendance.filter((row) => row.attendee_id === identity)
    : [];
  $("#query-attendee-result").innerHTML = !identity
    ? "Choose a participant above."
    : attendeeRows
        .map(
          (row) =>
            `<div class="query-row"><div><strong>${escapeHTML(
              row.session_id
            )} · ${escapeHTML(
              state.view.sessions.find((s) => s.session_id === row.session_id)?.title
            )}</strong><small>${when(row.timestamp_ms)} · confirmed in block #${
              row.block_height
            }</small></div>${receiptButton(row)}</div>`
        )
        .join("") || "No confirmed attendance for this participant.";

  if (!sessionId) {
    $("#query-session-result").innerHTML = "Choose a session above.";
  } else {
    const confirmedRows = state.view.attendance.filter((row) => row.session_id === sessionId);
    const checkedIds = new Set(confirmedRows.map((row) => row.attendee_id));
    const absent = state.view.attendees.filter((p) => !checkedIds.has(p.attendee_id));
    const totalReg = state.view.attendees.length;
    const pct = totalReg ? Math.round((confirmedRows.length / totalReg) * 100) : 0;
    const summaryHtml = totalReg
      ? `<div class="query-summary-box">
           <div class="query-summary-text">${confirmedRows.length} / ${totalReg} registered attendees confirmed (${pct}%)</div>
           <div class="progress-track"><div class="progress-fill" id="query-session-bar-fill"></div></div>
         </div>`
      : "";
    const rowsHtml = confirmedRows
      .map((row) => {
        const person = state.view.attendees.find((p) => p.attendee_id === row.attendee_id);
        return `<div class="query-row"><div><strong>${escapeHTML(
          person?.name
        )}</strong><small>${escapeHTML(person?.email)} · ${when(
          row.timestamp_ms
        )}</small></div>${receiptButton(row)}</div>`;
      })
      .join("");
    const absentHtml = absent.length
      ? `<details class="absent-details"><summary>Registered but not checked in (${absent.length})</summary><div class="absent-list">${absent
          .map(
            (person) =>
              `<span class="absent-chip">${escapeHTML(person.name)} · ${escapeHTML(
                person.email
              )}</span>`
          )
          .join("")}</div></details>`
      : "";
    $("#query-session-result").innerHTML =
      summaryHtml + (rowsHtml || "No confirmed participants in this session.") + absentHtml;
    const barFill = $("#query-session-bar-fill");
    if (barFill) barFill.style.width = `${pct}%`;
  }

  const pendingRegs = state.pending.filter((r) => r.payload.type === "registration");
  $("#directory-count").textContent = `${state.view.attendees.length} REGISTERED`;
  const dirContent =
    state.view.attendees
      .map((person) => {
        const count = state.view.attendance.filter(
          (row) => row.attendee_id === person.attendee_id
        ).length;
        return `<div class="directory-card">
          <div>
            <strong>${escapeHTML(person.name)}</strong>
            <small>${escapeHTML(person.email)} · ${count} session${count === 1 ? "" : "s"}</small>
          </div>
          <button type="button" class="text-button" data-inspect-attendee="${escapeHTML(
            person.attendee_id
          )}">Sessions →</button>
        </div>`;
      })
      .join("") +
    pendingRegs
      .map(
        (rec) => `<div class="directory-card">
          <div>
            <strong>${escapeHTML(rec.payload.name)}</strong>
            <small>${escapeHTML(rec.payload.email)} · pending confirmation</small>
          </div>
          <span class="pill pill-amber">PENDING</span>
        </div>`
      )
      .join("");
  $("#attendee-directory").innerHTML = dirContent
    ? `<div class="directory-list">${dirContent}</div>`
    : "No registered attendees confirmed yet.";
}

function summarizePending(record) {
  const p = record.payload || {};
  if (p.type === "registration") {
    return {
      pill: "pill-registration",
      badge: "REGISTRATION",
      title: `${p.name} <${p.email}>`,
      meta: `attendee ${short(p.attendee_id, 14)} · signed ${when(p.timestamp_ms)}`,
    };
  }
  if (p.type === "attendance") {
    const person = state.view.attendees.find((a) => a.attendee_id === p.attendee_id);
    const who = person ? person.name : short(p.attendee_id, 12);
    return {
      pill: "pill-attendance",
      badge: "ATTENDANCE",
      title: `${who} → ${p.session_id}`,
      meta: `signed ${when(p.timestamp_ms)}`,
    };
  }
  return {
    pill: "pill-session",
    badge: "SESSION",
    title: `${p.session_id}: ${p.title}`,
    meta: `${p.room} · signed ${when(p.timestamp_ms)}`,
  };
}

function summarizeBlockTx(tx) {
  if (tx.type === "registration") {
    return { pill: "pill-registration", tag: "REGISTER", text: tx.name };
  }
  if (tx.type === "attendance") {
    const person = state.view.attendees.find((a) => a.attendee_id === tx.attendee_id);
    return {
      pill: "pill-attendance",
      tag: "CHECK-IN",
      text: `${person ? person.name : short(tx.attendee_id, 10)} → ${tx.session_id}`,
    };
  }
  return { pill: "pill-session", tag: "SESSION", text: `${tx.session_id} (${tx.title})` };
}

function renderNetwork() {
  $("#node-grid").innerHTML = state.nodes
    .map(
      (node) => `<article class="node-card ${node.online ? "" : "offline"}">
        <div class="node-top">
          <strong>Node ${node.node}</strong>
          <span class="pill ${node.online && node.in_sync ? "pill-green" : node.online ? "pill-amber" : ""}">${
        !node.online ? "OFFLINE" : node.in_sync ? "IN SYNC" : "BEHIND"
      }</span>
        </div>
        <div class="node-figures">
          <div><span>HEIGHT</span><strong>${node.height}</strong></div>
          <div><span>PENDING</span><strong>${node.pending}</strong></div>
          <div><span>NEXT BITS</span><strong>${node.difficulty.next.toFixed(1)}</strong></div>
        </div>
        <code title="${node.tip_hash}">${short(node.tip_hash, 28)}</code>
        <button class="button subtle" data-node="${node.node}" data-online="${!node.online}">${
        node.online ? "Take offline" : "Reconnect & verify catch-up"
      }</button>
      </article>`
    )
    .join("");

  const miningSelect = $("#mining-node");
  for (const opt of miningSelect.options) {
    const idx = Number(opt.value);
    const node = state.nodes[idx];
    if (!node) continue;
    opt.disabled = !node.online;
    opt.textContent = node.online ? `Node ${idx}` : `Node ${idx} (offline)`;
  }
  if (state.nodes[Number(miningSelect.value)]?.online === false) {
    const fallback = state.nodes.find((n) => n.online);
    if (fallback) miningSelect.value = String(fallback.node);
  }

  const diff = state.difficulty;
  const interval = state.config.interval || 10;
  const height = state.blocks.length - 1;
  const progressInWindow = diff.window_complete ? interval : height % interval;
  $("#difficulty-progress-fill").style.width = `${Math.round((progressInWindow / interval) * 100)}%`;

  let diffText = `${diff.next.toFixed(3)} effective bits · ${diff.blocks_until_adjustment} block${
    diff.blocks_until_adjustment === 1 ? "" : "s"
  } until next adjustment`;
  if (diff.window_complete && diff.adjusted) {
    diffText += ` · adjusted from ${diff.previous.toFixed(2)} bits`;
  }
  $("#next-difficulty").textContent = diffText;

  $("#pending-pool-count").textContent = `${state.pending.length} PENDING`;
  $("#pending-pool").innerHTML = state.pending.length
    ? `<div class="mempool-list">${state.pending
        .map((rec) => {
          const item = summarizePending(rec);
          return `<div class="mempool-row">
            <div class="mempool-left">
              <span class="pill ${item.pill}">${item.badge}</span>
              <div><strong>${escapeHTML(item.title)}</strong><small>${escapeHTML(item.meta)}</small></div>
            </div>
            <code class="hash-chip" title="${rec.tx_id}">${short(rec.tx_id, 14)}</code>
          </div>`;
        })
        .join("")}</div>`
    : "Pending pool is empty. Submit a registration, session, or check-in to inspect it here.";

  const blocksKey = state.blocks.map((b) => b.hash).join(",");
  if (blocksKey !== lastBlocksKey) {
    lastBlocksKey = blocksKey;
    $("#block-list").innerHTML = [...state.blocks]
      .reverse()
      .slice(0, 25)
      .map((block) => {
        const isOpen = openBlockHeights.has(block.height) ? " open" : "";
        const bitsText = block.height
          ? (256 - Math.log2(Number(BigInt("0x" + block.target)) + 1)).toFixed(2) + " bits"
          : "pinned genesis";
        const txItems = (block.tx_summaries || [])
          .map((tx) => {
            const info = summarizeBlockTx(tx);
            return `<div class="block-tx-item">
              <span><span class="pill ${info.pill}">${info.tag}</span> ${escapeHTML(info.text)}</span>
              <button class="text-button" data-receipt="${tx.tx_id}">Receipt ↗</button>
            </div>`;
          })
          .join("");
        return `<details class="block-row-details" data-block-height="${block.height}"${isOpen}>
          <summary class="block-row-summary">
            <span class="block-badge"><small>Bk</small>#${block.height}</span>
            <div>
              <strong>${block.records} record${block.records === 1 ? "" : "s"} · ${escapeHTML(
          block.miner
        )}</strong>
              <code title="${block.hash}">${block.hash}</code>
              <small>${when(block.timestamp_ms)} · nonce ${block.nonce} · ${bitsText}</small>
            </div>
            <span class="block-chevron">▾</span>
          </summary>
          <div class="block-expanded">
            <div class="block-header-grid">
              <div><span>prev</span><code>${block.prev}</code></div>
              <div><span>tx_root</span><code>${block.tx_root}</code></div>
              <div><span>target</span><code>${block.target}</code></div>
              <div><span>time_ms</span><code>${block.timestamp_ms}</code></div>
            </div>
            ${
              txItems
                ? `<div class="block-tx-list">${txItems}</div>`
                : '<small class="muted">No transactions in this block.</small>'
            }
          </div>
        </details>`;
      })
      .join("");
  }

  $("#event-list").innerHTML =
    [...state.events]
      .reverse()
      .slice(0, 30)
      .map(
        (event) => `<div class="event ${escapeHTML(event.kind)}">
          <strong>${escapeHTML(event.message)}</strong>
          <small>${when(event.timestamp_ms)} · ${escapeHTML(event.kind)}${
          event.recovered_blocks != null ? ` · ${event.recovered_blocks} blocks recovered` : ""
        }</small>
        </div>`
      )
      .join("") || '<div class="empty-state">No events yet.</div>';
}

function renderChart(selector, records, key, target, label) {
  if (!records.length) return;
  const width = 960;
  const height = 250;
  const left = 54;
  const right = 20;
  const top = 30;
  const bottom = 42;
  const plotW = width - left - right;
  const plotH = height - top - bottom;
  const values = records.map((row) => row[key]);
  const max = Math.max(target || 0, ...values) * 1.2 || 1;
  const min = key === "difficulty_bits" ? Math.max(0, Math.min(...values) - 1) : 0;
  const x = (n) => left + (n / 60) * plotW;
  const y = (n) => top + plotH - ((n - min) / (max - min)) * plotH;
  const yUnit = key === "difficulty_bits" ? "bits" : "ms";
  const gradId = `area-${key}`;

  let svg = `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="${escapeHTML(label)}">
    <defs>
      <linearGradient id="${gradId}" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0%" stop-color="#635bff" stop-opacity="0.18"/>
        <stop offset="100%" stop-color="#635bff" stop-opacity="0.01"/>
      </linearGradient>
    </defs>
    <rect x="${x(20)}" y="${top}" width="${x(40) - x(20)}" height="${plotH}" fill="#f1f5f9"/>
    <text x="${x(10)}" y="14" text-anchor="middle">STEADY</text>
    <text x="${x(30)}" y="14" text-anchor="middle">4× LOWER RATE CAP</text>
    <text x="${x(50)}" y="14" text-anchor="middle">RATE CAP RESTORED</text>
    <text x="${left - 10}" y="${top - 8}" text-anchor="end">${yUnit}</text>
    <text x="${left + plotW / 2}" y="${height - 4}" text-anchor="middle">Block height</text>`;

  for (let i = 0; i <= 4; i++) {
    const value = min + ((max - min) * i) / 4;
    svg += `<line x1="${left}" x2="${width - right}" y1="${y(value)}" y2="${y(value)}" stroke="#e3e8ee"/>
      <text x="${left - 9}" y="${y(value) + 3}" text-anchor="end">${
      key === "difficulty_bits" ? value.toFixed(1) : (value * 1000).toFixed(0)
    }</text>`;
  }
  for (const n of [0, 10, 20, 30, 40, 50, 60]) {
    svg += `<text x="${x(n)}" y="${height - 20}" text-anchor="middle">${n}</text>`;
  }
  if (target !== null) {
    svg += `<line x1="${left}" x2="${width - right}" y1="${y(target)}" y2="${y(
      target
    )}" stroke="#00c48c" stroke-width="1.5" stroke-dasharray="5 4"/>`;
  }
  for (const [mode, color] of [
    ["fixed", "#94a3b8"],
    ["adaptive", "#635bff"],
  ]) {
    const points = records.filter((row) => row.mode === mode);
    if (!points.length) continue;
    const coords = points.map((row) => `${x(row.height)},${y(row[key])}`);
    if (mode === "adaptive" && points.length > 1) {
      const baseY = top + plotH;
      const area = `${x(points[0].height)},${baseY} ${coords.join(" ")} ${x(
        points[points.length - 1].height
      )},${baseY}`;
      svg += `<polygon points="${area}" fill="url(#${gradId})"/>`;
    }
    svg += `<polyline points="${coords.join(" ")}" fill="none" stroke="${color}" stroke-width="2.3" stroke-linejoin="round"/>`;
    for (const row of points) {
      svg += `<circle cx="${x(row.height)}" cy="${y(row[key])}" r="2.5" fill="${color}"><title>${mode}, block ${
        row.height
      }: ${
        key === "difficulty_bits"
          ? row[key].toFixed(3) + " bits"
          : (row[key] * 1000).toFixed(1) + " ms"
      }</title></circle>`;
    }
  }
  $(selector).classList.remove("empty-state");
  $(selector).innerHTML = svg + "</svg>";
}

function updateLabModeLabels(mode) {
  $("#lab-window-label").textContent = mode === "sliding" ? "10 blocks (CW)" : "5 blocks";
}

function renderLab() {
  const lab = state.lab;
  const activeMode = lab.retarget_mode || $("#lab-mode").value;
  updateLabModeLabels(activeMode);

  const version = `${lab.run_id}-${lab.status}-${lab.progress}`;
  if (version === lastLabVersion) return;
  lastLabVersion = version;

  if (lab.retarget_mode) $("#lab-mode").value = lab.retarget_mode;
  $("#lab-start").disabled = lab.status === "running";
  $("#lab-stop").disabled = lab.status !== "running";
  $("#lab-mode").disabled = lab.status === "running";
  $("#lab-progress").textContent = `${lab.progress || 0} / 120`;
  $("#lab-progress-fill").style.width = `${Math.round(((lab.progress || 0) / 120) * 100)}%`;

  $("#lab-status").textContent =
    lab.status === "running"
      ? "Mining real blocks. Live measurements arrive after each block…"
      : lab.status === "complete"
      ? "Experiment complete. Inspect both phase means and raw measurements."
      : lab.status === "error"
      ? `Experiment failed: ${lab.error}`
      : lab.status === "cancelled"
      ? "Stopped. Partial measurements remain available."
      : "Ready. Results vary because Proof of Work is random.";

  renderChart(
    "#interval-chart",
    lab.records,
    "rolling_seconds",
    0.06,
    "Measured rolling block interval in milliseconds"
  );
  renderChart(
    "#difficulty-chart",
    lab.records,
    "difficulty_bits",
    null,
    "Measured effective mining difficulty in bits"
  );

  if (lab.summary) {
    $("#lab-summary").classList.remove("empty-state");
    $("#lab-summary").innerHTML = `<table>
      <thead>
        <tr>
          <th>Mode / phase</th>
          <th>All 20 blocks</th>
          <th>Final 10 blocks</th>
          <th>Mean abs error</th>
          <th>Target</th>
        </tr>
      </thead>
      <tbody>
        ${lab.summary
          .map(
            (row) => `<tr>
              <td>${row.mode} · ${["steady", "lower cap", "restored"][row.phase]}</td>
              <td>${(row.mean_seconds * 1000).toFixed(1)} ms</td>
              <td>${(row.late_mean_seconds * 1000).toFixed(1)} ms</td>
              <td>${(row.mean_abs_error_seconds * 1000).toFixed(1)} ms</td>
              <td>60.0 ms</td>
            </tr>`
          )
          .join("")}
      </tbody>
    </table>`;
  } else if (lab.status === "running") {
    $("#lab-summary").textContent = "Both modes are being measured; results will appear when complete.";
  }
}

function render() {
  $("#network-id").textContent = state.network_id;
  $("#footer-network").textContent = short(state.network_id, 23);
  $("#metric-blocks").textContent = state.blocks.length - 1;
  $("#metric-attendees").textContent = state.view.attendees.length;
  $("#metric-checkins").textContent = state.view.attendance.length;
  $("#metric-pending").textContent = state.pending.length;

  $("#metric-pending-card").classList.toggle("has-pending", state.pending.length > 0);
  const badge = $("#pending-tab-badge");
  badge.textContent = String(state.pending.length);
  badge.hidden = state.pending.length === 0;

  renderWallet();
  renderSessions();
  renderQueries();
  renderNetwork();
  renderLab();
}

async function refresh() {
  if (refreshing) return;
  refreshing = true;
  try {
    state = await api("/api/state");
    $("#connection").textContent = "Local network connected";
    $("#connection").classList.remove("error");
    render();
  } catch {
    $("#connection").textContent = "Connection interrupted";
    $("#connection").classList.add("error");
  } finally {
    refreshing = false;
  }
}

async function verifyReceipt(receipt) {
  const checks = [];
  const check = (name, pass) => checks.push({ name, pass });
  const record = receipt.record;
  check(
    "Receipt version and signed network domain match",
    receipt.receipt_version === 2 && receipt.network_id === record.payload.network_id
  );
  check(
    "Transaction ID matches the payload and signature",
    (await sha(canonical({ payload: record.payload, signature: record.signature }))) === record.tx_id &&
      record.tx_id === receipt.tx_id
  );
  const publicKey = await crypto.subtle.importKey(
    "spki",
    spki(receipt.public_key),
    { name: "RSA-PSS", hash: "SHA-256" },
    false,
    ["verify"]
  );
  check(
    "RSA-PSS signature is valid",
    await crypto.subtle.verify(
      { name: "RSA-PSS", saltLength: 32 },
      publicKey,
      from64(record.signature),
      encoder.encode(canonical(record.payload))
    )
  );
  if (record.payload.attendee_id) {
    check(
      "Attendee identity is bound to the signing public key",
      (await sha(receipt.public_key)) === record.payload.attendee_id
    );
  }
  const proof = receipt.proof;
  let current = record.tx_id;
  let index = proof.index;
  let count = proof.count;
  let valid = Number.isInteger(index) && Number.isInteger(count) && index >= 0 && index < count;
  for (const sibling of proof.siblings) {
    const side = index % 2 ? "left" : "right";
    if (count <= 1 || sibling.side !== side || (count % 2 && index === count - 1 && sibling.hash !== current)) {
      valid = false;
    }
    const a = fromHex(side === "left" ? sibling.hash : current);
    const b = fromHex(side === "left" ? current : sibling.hash);
    const joined = new Uint8Array(64);
    joined.set(a);
    joined.set(b, 32);
    current = await sha(joined);
    index = Math.floor(index / 2);
    count = Math.ceil(count / 2);
  }
  check(
    "Merkle inclusion path reaches the committed transaction root",
    valid && count === 1 && current === receipt.tx_root && receipt.header.tx_root === receipt.tx_root
  );
  check(
    "Header hash matches the receipt",
    (await sha(canonical(receipt.header))) === receipt.block_hash
  );
  check(
    "Displayed block height matches the committed header",
    receipt.block_height === receipt.header.height
  );
  check(
    "Header satisfies its claimed Proof-of-Work target",
    BigInt("0x" + receipt.block_hash) <= BigInt("0x" + receipt.header.target)
  );
  const anchored =
    state?.network_id === receipt.network_id &&
    state.blocks.some((block) => block.hash === receipt.block_hash);
  return { checks, anchored };
}

function showReceipt(receipt) {
  currentReceipt = receipt;
  const payload = receipt.record.payload;
  const fields = [
    ["Record type", payload.type],
    ["Session", payload.session_id || "Registration"],
    ["Signed at", new Date(payload.timestamp_ms).toLocaleString()],
    ["Block", `#${receipt.block_height}`],
    ["Transaction ID", receipt.tx_id],
    ["Block hash", receipt.block_hash],
    ["Merkle root", receipt.tx_root],
  ];
  $("#receipt-banner").hidden = true;
  $("#receipt-details").innerHTML = fields
    .map(
      ([name, value]) =>
        `<div class="receipt-field"><span>${name}</span><code>${escapeHTML(value)}</code></div>`
    )
    .join("");
  $("#receipt-checks").textContent = "Ready to recompute this receipt inside your browser.";
  $("#receipt-anchor").textContent =
    "Signature and inclusion checks establish consistency with a header. Trusted chain membership requires comparing its hash with an independently trusted node.";
  $("#receipt-dialog").showModal();
}

for (const button of document.querySelectorAll("[data-tab]")) {
  button.addEventListener("click", () => switchTab(button.dataset.tab));
}
for (const button of document.querySelectorAll("[data-close]")) {
  button.addEventListener("click", () => $("#" + button.dataset.close).close());
}

$("#toast").addEventListener("click", () => {
  $("#toast").hidden = true;
});

$("#metric-pending-card").addEventListener("click", () => switchTab("explorer"));
$("#metric-pending-card").addEventListener("keydown", (e) => {
  if (e.key === "Enter" || e.key === " ") {
    e.preventDefault();
    switchTab("explorer");
  }
});

$("#lab-mode").addEventListener("change", (e) => updateLabModeLabels(e.target.value));

$("#unlock-button").addEventListener("click", () => $("#unlock-dialog").showModal());
bindForm("#unlock-form", async () => {
  const previous = adminToken;
  adminToken = $("#organizer-token").value.trim();
  try {
    await api("/api/export", undefined, true);
  } catch (error) {
    adminToken = previous;
    throw error;
  }
  $("#organizer-token").value = "";
  $("#unlock-dialog").close();
  $("#unlock-button").textContent = "Organizer unlocked ✓";
  toast("Organizer controls unlocked in this tab.");
});

bindForm("#wallet-create", async () => {
  if (!crypto.subtle) {
    throw new Error("WebCrypto requires the localhost URL printed by the server.");
  }
  const name = $("#wallet-name").value.trim();
  const email = $("#wallet-email").value.trim();
  const password = $("#wallet-password").value;
  if (!name || !email || password.length < 8) {
    throw new Error("Enter a name, identifier and password of at least eight characters.");
  }
  wallet = await createWallet(name, email, password);
  $("#wallet-password").value = "";
  download(wallet.backup, `${name.replace(/[^a-z0-9_-]/gi, "_")}.ccwallet`);
  toast("Encrypted wallet downloaded. Next, sign and submit your registration.");
});

bindForm("#wallet-import", async () => {
  const file = $("#wallet-file").files[0];
  if (!file || file.size > 100000) {
    throw new Error("Choose a valid .ccwallet file under 100 KB.");
  }
  wallet = await importWallet(JSON.parse(await file.text()), $("#import-password").value);
  $("#import-password").value = "";
  toast("Wallet unlocked locally. Your private key was not sent to the server.");
});

$("#wallet-download").addEventListener("click", () => {
  if (wallet) download(wallet.backup, `${wallet.name.replace(/[^a-z0-9_-]/gi, "_")}.ccwallet`);
});

$("#wallet-lock").addEventListener("click", () => {
  wallet = null;
  render();
  toast("Wallet locked. Use your encrypted backup to unlock it again.");
});

$("#register-button").addEventListener("click", (e) =>
  busy(e.currentTarget, async () => {
    const record = await signed({
      type: "registration",
      network_id: state.network_id,
      attendee_id: wallet.id,
      name: wallet.name,
      email: wallet.email,
      public_key: wallet.publicKey,
      timestamp_ms: Date.now(),
    });
    await api("/api/tx", record);
    toast("Signed registration is pending. Mine a block in the Network observatory to confirm it.");
  })
);

$("#query-attendee").addEventListener("change", renderQueries);
$("#query-session").addEventListener("change", renderQueries);

bindForm("#session-create", async () => {
  await api(
    "/api/session",
    {
      session_id: $("#new-session-id").value.trim(),
      title: $("#new-session-title").value.trim(),
      room: $("#new-session-room").value.trim(),
      opens_ms: new Date($("#new-session-open").value).getTime(),
      closes_ms: new Date($("#new-session-close").value).getTime(),
    },
    true
  );
  toast("Organizer-signed session is pending. Mine a block to publish it.");
});

$("#mine-button").addEventListener("click", (e) =>
  busy(e.currentTarget, async () => {
    const result = await api("/api/mine", { node: Number($("#mining-node").value) }, true);
    toast(
      `Block #${result.block.height} confirmed at ${result.accepted.length} node(s). ${result.block.transactions.length} records included.`
    );
  })
);

$("#export-button").addEventListener("click", (e) =>
  busy(e.currentTarget, async () => {
    download(
      await api("/api/export", undefined, true),
      `conferencechain-evidence-${Date.now()}.json`
    );
    toast("Evidence exported without private keys or organizer credentials.");
  })
);

$("#attack-button").addEventListener("click", (e) =>
  busy(e.currentTarget, async () => {
    const result = await api("/api/attack", {}, true);
    $("#attack-results").innerHTML = result.outcomes
      .map(
        (row) =>
          `<div class="attack-result"><div><strong>${escapeHTML(row.name)}</strong><small>${escapeHTML(
            row.reason
          )}</small></div><span>${row.blocked ? "BLOCKED ✓" : "ACCEPTED ✕"}</span></div>`
      )
      .join("");
    toast(
      result.all_blocked && result.live_chain_unchanged
        ? "All five probes blocked. Live ledger unchanged."
        : "Inspect the attack results: a check did not pass.",
      !result.all_blocked
    );
  })
);

$("#lab-start").addEventListener("click", (e) =>
  busy(e.currentTarget, async () => {
    await api("/api/lab/start", { mode: $("#lab-mode").value }, true);
    toast("Experiment started. Actual PoW measurements will appear as blocks finish.");
  })
);

$("#lab-stop").addEventListener("click", (e) =>
  busy(e.currentTarget, async () => {
    await api("/api/lab/stop", {}, true);
    toast("Stopping the experiment…");
  })
);

$("#block-list").addEventListener(
  "toggle",
  (e) => {
    const details = e.target;
    if (details.matches?.("[data-block-height]")) {
      const h = Number(details.dataset.blockHeight);
      if (details.open) openBlockHeights.add(h);
      else openBlockHeights.delete(h);
    }
  },
  true
);

document.addEventListener("click", (e) => {
  const copyBtn = e.target.closest("[data-copy-target]");
  if (copyBtn) {
    copyTextFrom(copyBtn.dataset.copyTarget, "Identifier");
    return;
  }
  const jumpBtn = e.target.closest("[data-jump-tab]");
  if (jumpBtn) {
    switchTab(jumpBtn.dataset.jumpTab);
    return;
  }
  const inspectBtn = e.target.closest("[data-inspect-attendee]");
  if (inspectBtn) {
    $("#query-attendee").value = inspectBtn.dataset.inspectAttendee;
    renderQueries();
    $("#query-attendee").scrollIntoView({ behavior: "smooth", block: "center" });
    return;
  }
  const receipt = e.target.closest("[data-receipt]");
  if (receipt) {
    busy(receipt, async () =>
      showReceipt(await api(`/api/receipt?tx_id=${encodeURIComponent(receipt.dataset.receipt)}`))
    );
  }
  const checkin = e.target.closest("[data-checkin]");
  if (checkin) {
    busy(checkin, async () => {
      const record = await signed({
        type: "attendance",
        network_id: state.network_id,
        attendee_id: wallet.id,
        session_id: checkin.dataset.checkin,
        timestamp_ms: Date.now(),
      });
      await api("/api/tx", record);
      toast("Check-in signed locally and broadcast. It is pending block confirmation.");
    });
  }
  const node = e.target.closest("[data-node]");
  if (node) {
    busy(node, async () => {
      const result = await api(
        "/api/node",
        { node: Number(node.dataset.node), online: node.dataset.online === "true" },
        true
      );
      toast(
        `${result.message}${
          result.recovered_blocks
            ? `; ${result.recovered_blocks} blocks independently verified and recovered`
            : ""
        }.`
      );
    });
  }
});

$("#receipt-verify").addEventListener("click", (e) =>
  busy(e.currentTarget, async () => {
    const result = await verifyReceipt(currentReceipt);
    const allOk = result.checks.every((c) => c.pass);
    const banner = $("#receipt-banner");
    banner.hidden = false;
    banner.className = "receipt-banner " + (allOk ? "ok" : "bad");
    banner.textContent = allOk
      ? "✓ All cryptographic checks passed locally."
      : "✕ Verification failed — one or more cryptographic checks did not match.";
    $("#receipt-checks").innerHTML = result.checks
      .map(
        (check) =>
          `<div class="check ${check.pass ? "" : "fail"}">${check.pass ? "✓" : "✕"} ${escapeHTML(
            check.name
          )}</div>`
      )
      .join("");
    $("#receipt-anchor").textContent = result.anchored
      ? "Anchor: this block hash matches a block in the connected local ledger. For independent assurance, compare it with another trusted node. These checks do not prove physical presence."
      : "Anchor unknown: this header is not in the connected network. Cryptographic consistency alone does not prove trusted chain membership.";
  })
);

$("#receipt-download").addEventListener("click", () => {
  if (currentReceipt) {
    download(currentReceipt, `receipt-${currentReceipt.tx_id.slice(0, 12)}.json`);
  }
});

$("#receipt-file").addEventListener("change", async (e) => {
  try {
    const file = e.target.files[0];
    if (!file || file.size > 1000000) throw new Error("Choose a receipt JSON under 1 MB.");
    showReceipt(JSON.parse(await file.text()));
  } catch (error) {
    toast(error.message, true);
  } finally {
    e.target.value = "";
  }
});

function localInput(date) {
  const shifted = new Date(date.getTime() - date.getTimezoneOffset() * 60000);
  return shifted.toISOString().slice(0, 16);
}

$("#new-session-open").value = localInput(new Date(Date.now() - 300000));
$("#new-session-close").value = localInput(new Date(Date.now() + 8 * 3600000));

refresh();
setInterval(refresh, 1200);
