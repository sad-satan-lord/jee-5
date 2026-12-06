import { Actor } from "apify";
import { chromium } from "playwright";

const STORE_NAME = "zee5-sports-live";
const MAX_ITEMS = 100; // Max items to keep in memory/output
const THUMB_BASE = "https://assets.zee5.com/assets"; // Common base for Zee5 images

// Zee5 Sports URLs for different sports
const SPORTS_URLS = [
  "https://www.zee5.com/sports/cricket",
  "https://www.zee5.com/sports/football",
  "https://www.zee5.com/sports/basketball",
  "https://www.zee5.com/sports/tennis",
];

const IGNORED_SLUGS = new Set([
  "cricket",
  "football",
  "basketball",
  "tennis",
  "hockey",
  "badminton",
  "kabbadi",
]);

const BROWSER_HEADERS = {
  "User-Agent":
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
  Accept:
    "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
  "Accept-Language": "en-US,en;q=0.9",
};

function decodeEntities(str) {
  return (str || "")
    .replace(/&amp;/g, "&")
    .replace(/&quot;/g, '"')
    .replace(/&#x27;|&#39;/g, "'")
    .replace(/&lt;/g, "<")
    .replace(/&gt;/g, ">")
    .replace(/&nbsp;/g, " ");
}

function extractVideoId(text) {
  // Zee5 often uses video IDs in data attributes or URLs
  const m = text.match(/video-id["\s:=]+(\d+)/i);
  return m ? m[1] : "";
}

function extractThumbnail(html) {
  // Try to find a thumbnail URL from the HTML
  const m = html.match(/src="(https:\/\/assets\.zee5\.com\/[^"]+\.jpg)"/i);
  if (m) return m[1];
  
  // Fallback to a generic sports image
  return "https://assets.zee5.com/assets/images/sports-placeholder.jpg";
}

function groupLabel(title) {
  const hay = (title || "").toLowerCase();
  if (hay.includes("cricket")) return "Cricket";
  if (hay.includes("football") || hay.includes("soccer")) return "Football";
  if (hay.includes("basketball")) return "Basketball";
  if (hay.includes("tennis")) return "Tennis";
  if (hay.includes("hockey")) return "Hockey";
  if (hay.includes("kabaddi")) return "Kabaddi";
  return "Sports";
}

async function renderEvents(browser, url) {
  const context = await browser.newContext({
    userAgent: BROWSER_HEADERS["User-Agent"],
  });
  const page = await context.newPage();

  // Block heavy assets to keep runs fast
  await page.route("**/*", (route) => {
    const type = route.request().resourceType();
    if (["image", "font", "media", "stylesheet"].includes(type)) {
      return route.abort();
    }
    return route.continue();
  });

  try {
    await page.goto(url, { waitUntil: "networkidle", timeout: 45000 });
    
    // Get all event cards
    const events = await page.evaluate(() => {
      const cards = document.querySelectorAll('[data-testid="event-card"], .event-card, .sports-event');
      const results = [];
      cards.forEach(card => {
        const titleEl = card.querySelector('.title, h3, h2');
        const liveBadge = card.querySelector('[data-testid="live-badge"], .live-indicator');
        const timeEl = card.querySelector('.time, .schedule-time');
        
        if (titleEl && (liveBadge || true)) { // Include all for now, filter later if needed
          results.push({
            title: titleEl.innerText.trim(),
            live: !!liveBadge,
            time: timeEl ? timeEl.innerText.trim() : "",
            html: card.outerHTML.substring(0, 2000) // Capture snippet for parsing
          });
        }
      });
      return results;
    });

    return { events, error: "" };
  } catch (e) {
    return { events: [], error: String(e) };
  } finally {
    await context.close();
  }
}

await Actor.main(async () => {
  const browser = await chromium.launch({ headless: true });
  const diagnostics = { updatedAt: new Date().toISOString(), sources: [], unique: 0 };
  const merged = new Map();

  try {
    for (const sportUrl of SPORTS_URLS) {
      const r = await renderEvents(browser, sportUrl);
      const wanted = r.events.slice(0, 20); // Limit per sport
      
      for (const item of wanted) {
        const title = item.title;
        if (!title) continue;
        
        // Skip if it's just a category name
        if (IGNORED_SLUGS.has(title.toLowerCase())) continue;

        const group = groupLabel(title);
        const slug = title.replace(/[^a-zA-Z0-9]/g, "-").toLowerCase();
        
        // Create a unique key based on title + time to avoid duplicates
        const key = `${slug}-${item.time}`;
        
        if (!merged.has(key)) {
          merged.set(key, {
            slug,
            title,
            group,
            live: item.live,
            time: item.time,
            logo: extractThumbnail(item.html),
            m3u8: `https://stream.zee5.com/live/${slug}.m3u8`, // Placeholder stream URL
            externalId: slug
          });
        }
      }

      diagnostics.sources.push({
        sport: sportUrl.split("/").pop(),
        items: wanted.length,
        error: r.error,
      });
    }
  } finally {
    await browser.close();
  }

  const items = [...merged.values()].slice(0, MAX_ITEMS);
  diagnostics.unique = items.length;

  const byGroup = {};
  for (const item of items) byGroup[item.group] = (byGroup[item.group] || 0) + 1;
  diagnostics.byGroup = byGroup;

  let m3u = "#EXTM3U\n";
  for (const item of items) {
    const safeGroup = item.group.replace(/["\r\n]+/g, "").trim();
    const safeTitle = item.title.replace(/[\r\n]+/g, " ").trim();
    const duration = item.live ? "0" : "3600"; // Default 1 hour if no duration
    
    m3u += `#EXTINF:${duration} tvg-id="${item.externalId}" tvg-logo="${item.logo}" group-title="${safeGroup}",${safeTitle}\n`;
    m3u += `${item.m3u8}\n`;
  }

  // Named store persists indefinitely and overwrites in place on each scheduled run
  const store = await Actor.openKeyValueStore(STORE_NAME);
  await store.setValue("zee5-sports.m3u", m3u, { contentType: "audio/x-mpegurl; charset=utf-8" });
  await store.setValue("sports-diagnostics.json", {
    totalItems: items.length,
    byGroup,
    diagnostics,
  });

  // Generate permanent pre-signed public URLs
  const storeClient = Actor.apifyClient.keyValueStore(store.id);
  const m3uUrl = await storeClient.getRecordPublicUrl("zee5-sports.m3u");
  const jsonUrl = await storeClient.getRecordPublicUrl("sports-diagnostics.json");

  console.log(`Saved ${items.length} sports events.`);
  console.log(`Permanent M3U URL: ${m3uUrl}`);
  console.log(`Diagnostics URL: ${jsonUrl}`);
});
