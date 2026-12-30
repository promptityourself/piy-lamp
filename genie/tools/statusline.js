#!/usr/bin/env node
// Claude Code status line: one line with icons, parts separated by a grey " │ ".
//   🧠 context left │ 📂 folder (clickable) │ 🐙 git branch + state │ ⏳ 5-hour limit │ 📅 weekly limit ↻ reset
// Any part whose information is missing is left out. It never prints an error.
'use strict';

const { execFileSync } = require('child_process');
const path = require('path');
const { pathToFileURL } = require('url');

const ESC = '\x1b';
const RESET = `${ESC}[0m`;
const BOLD = `${ESC}[1m`;
const hex = (h) => {
  const n = parseInt(h.slice(1), 16);
  return `${ESC}[38;2;${(n >> 16) & 255};${(n >> 8) & 255};${n & 255}m`;
};
const GREY = hex('#8b96ac');
const GREEN = hex('#3fb950');
const AMBER = hex('#f5a524');
const RED = hex('#f85149');

const isNum = (v) => typeof v === 'number' && Number.isFinite(v);

// 🧠 context left: green 50%+, amber 20-49%, red under 20%
function contextPart(d) {
  const cw = d.context_window || {};
  let left = cw.remaining_percentage;
  if (!isNum(left) && isNum(cw.used_percentage)) left = 100 - cw.used_percentage;
  if (!isNum(left)) return null;
  left = Math.max(0, Math.min(100, Math.round(left)));
  const color = left >= 50 ? GREEN : left >= 20 ? AMBER : RED;
  return `🧠 ${BOLD}${color}${left}%${RESET}`;
}

// 📂 folder name, as a link that opens the folder in the file manager
function folderPart(d) {
  const dir = (d.workspace && d.workspace.current_dir) || d.cwd;
  if (!dir) return null;
  const name = path.basename(dir) || dir;
  let url;
  try { url = pathToFileURL(dir).href; } catch { return `📂 ${name}`; }
  return `📂 ${ESC}]8;;${url}${ESC}\\${name}${ESC}]8;;${ESC}\\`;
}

// A downloaded folder can carry Git settings that start programs. These switch them off,
// so looking at a folder never runs anything from it.
const SAFE = ['--no-optional-locks', '-c', 'core.fsmonitor=false', '-c', 'core.hooksPath=/dev/null'];

function git(dir, args) {
  return execFileSync('git', [...SAFE, '-C', path.resolve(dir), ...args], {
    encoding: 'utf8',
    cwd: __dirname, // Windows looks for git.exe in the current folder first: not in the project
    env: { ...process.env, GIT_NO_LAZY_FETCH: '1', GIT_ALLOW_PROTOCOL: 'none' }, // never download
    stdio: ['ignore', 'pipe', 'ignore'],
    timeout: 2000,
    windowsHide: true,
  });
}

// Filters are programs Git runs on files. They can't be switched off one by one, so with a filter
// set by the folder itself (not by the user's own Git settings) the changed files aren't counted.
function hasOwnFilters(dir) {
  try {
    return git(dir, ['config', '--show-scope', '--name-only', '--get-regexp', '^filter\\.'])
      .split('\n').some((l) => l.trim() && !/^(system|global)\t/.test(l));
  } catch (e) {
    return e.status !== 1; // 1 = no filters at all; anything else: can't tell, so be careful
  }
}

// 🐙 branch with a green ✓ (all committed) or amber ●<changed files>; "no git" outside a repo
function gitPart(d) {
  const dir = (d.workspace && d.workspace.current_dir) || d.cwd;
  if (!dir) return null;
  try {
    git(dir, ['rev-parse', '--is-inside-work-tree']);
  } catch (e) {
    // git itself missing or too slow: leave the part out. Otherwise: not a repo.
    if (e.code === 'ENOENT' || e.code === 'ETIMEDOUT' || e.signal) return null;
    return '🐙 no git';
  }
  try {
    let branch = git(dir, ['branch', '--show-current']).trim();
    if (!branch) branch = git(dir, ['rev-parse', '--short', 'HEAD']).trim(); // detached
    if (hasOwnFilters(dir)) return `🐙 ${branch}`;
    const changed = git(dir, ['status', '--porcelain', '--untracked-files=all', '--ignore-submodules=all'])
      .split('\n').filter((l) => l.trim()).length;
    const state = changed === 0 ? `${GREEN}✓${RESET}` : `${AMBER}●${changed}${RESET}`;
    return `🐙 ${branch} ${state}`;
  } catch {
    return null;
  }
}

// Usage colors: grey under 50%, amber 50-79%, red 80%+
function usageColor(p) {
  return p >= 80 ? RED : p >= 50 ? AMBER : GREY;
}

function usedPct(limit) {
  if (!limit || !isNum(limit.used_percentage)) return null;
  return Math.max(0, Math.round(limit.used_percentage));
}

// "1d 3h", "5h 20m" or "45m"
function timeLeft(resetsAt) {
  if (!isNum(resetsAt)) return null;
  const ms = resetsAt > 1e12 ? resetsAt : resetsAt * 1000; // seconds or milliseconds
  const mins = Math.max(0, Math.floor((ms - Date.now()) / 60000));
  const days = Math.floor(mins / 1440);
  const hours = Math.floor((mins % 1440) / 60);
  const m = mins % 60;
  if (days > 0) return `${days}d ${hours}h`;
  if (hours > 0) return `${hours}h ${m}m`;
  return `${m}m`;
}

function fiveHourPart(d) {
  const p = usedPct(d.rate_limits && d.rate_limits.five_hour);
  if (p === null) return null;
  return `⏳ ${usageColor(p)}${p}%${RESET}`;
}

function weeklyPart(d) {
  const week = d.rate_limits && d.rate_limits.seven_day;
  const p = usedPct(week);
  if (p === null) return null;
  const left = timeLeft(week.resets_at);
  return `📅 ${usageColor(p)}${p}%${RESET}` + (left ? ` ${GREY}↻ ${left}${RESET}` : '');
}

let input = '';
process.stdin.setEncoding('utf8');
process.stdin.on('data', (c) => { input += c; });
process.stdin.on('end', () => {
  let d = {};
  try { d = JSON.parse(input) || {}; } catch { d = {}; }
  const parts = [contextPart, folderPart, gitPart, fiveHourPart, weeklyPart]
    .map((fn) => { try { return fn(d); } catch { return null; } })
    .filter(Boolean);
  process.stdout.write(parts.join(`${GREY} │ ${RESET}`));
});
