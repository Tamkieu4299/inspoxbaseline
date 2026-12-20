#!/usr/bin/env node
/**
 * Fetch TW Learning Center HTML (bypasses 403 on raw curl).
 * Usage:
 *   node backend/scripts/tw_lc_fetch_html_playwright.mjs --url <url> --out /path/file.html
 *   node backend/scripts/tw_lc_fetch_html_playwright.mjs --urls-file backend/data/tw_lc_urls.txt --out-dir /tmp/tw_lc_html --sleep-ms 1200
 */
import { chromium } from "playwright";
import fs from "fs";
import path from "path";

function parseArgs(argv) {
  const o = { sleepMs: 1200, limit: null };
  for (let i = 2; i < argv.length; i++) {
    const a = argv[i];
    if (a === "--url") o.url = argv[++i];
    else if (a === "--out") o.out = argv[++i];
    else if (a === "--urls-file") o.urlsFile = argv[++i];
    else if (a === "--out-dir") o.outDir = argv[++i];
    else if (a === "--sleep-ms") o.sleepMs = Number(argv[++i]);
    else if (a === "--limit") o.limit = Number(argv[++i]);
  }
  return o;
}

function slugFromUrl(url) {
  const u = new URL(url);
  return u.pathname
    .replace(/^\//, "")
    .replace(/\.html$/i, "")
    .replace(/[^a-z0-9]+/gi, "_")
    .toLowerCase();
}

async function fetchOne(page, url) {
  const res = await page.goto(url, { waitUntil: "domcontentloaded", timeout: 90000 });
  if (!res || res.status() >= 400) {
    throw new Error(`HTTP ${res ? res.status() : "no response"} for ${url}`);
  }
  await page.waitForSelector("#main_content", { timeout: 45000 }).catch(() => null);
  return await page.content();
}

async function main() {
  const args = parseArgs(process.argv);
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({
    userAgent:
      "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    viewport: { width: 1280, height: 900 },
  });

  try {
    if (args.url && args.out) {
      const html = await fetchOne(page, args.url);
      fs.mkdirSync(path.dirname(args.out), { recursive: true });
      fs.writeFileSync(args.out, html, "utf8");
      console.log("wrote", args.out, html.length);
      return;
    }
    if (!args.urlsFile || !args.outDir) {
      console.error("Need --url + --out OR --urls-file + --out-dir");
      process.exit(1);
    }
    const urls = fs
      .readFileSync(args.urlsFile, "utf8")
      .split(/\n/)
      .map((l) => l.trim())
      .filter(Boolean);
    const list = args.limit ? urls.slice(0, args.limit) : urls;
    fs.mkdirSync(args.outDir, { recursive: true });
    const manifest = [];
    for (let i = 0; i < list.length; i++) {
      const url = list[i];
      const slug = slugFromUrl(url);
      const out = path.join(args.outDir, `${slug}.html`);
      process.stdout.write(`[${i + 1}/${list.length}] ${slug} … `);
      try {
        const html = await fetchOne(page, url);
        fs.writeFileSync(out, html, "utf8");
        manifest.push({ url, html_path: out, bytes: html.length });
        console.log("ok", html.length);
      } catch (e) {
        console.log("FAIL", e.message);
        manifest.push({ url, error: String(e.message) });
      }
      if (i + 1 < list.length) await page.waitForTimeout(args.sleepMs);
    }
    fs.writeFileSync(path.join(args.outDir, "manifest.json"), JSON.stringify(manifest, null, 2));
    console.log("manifest", manifest.length);
  } finally {
    await browser.close();
  }
}

main().catch((e) => {
  console.error(e);
  process.exit(1);
});