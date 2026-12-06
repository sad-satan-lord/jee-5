import { Actor } from "apify";

const STORE_NAME = "zee5-live-events";
const ZEE5_WORKER_API_URL = "https://zee5-live-event-m3uapi.chatstadium.workers.dev/debug";

await Actor.main(async () => {
  const diagnostics = { updatedAt: new Date().toISOString(), sources: [], unique: 0 };

  try {
    console.log("Fetching M3U from Zee5 Live Events Worker API...");
    
    // Fetch the M3U content from the worker API
    const response = await fetch(ZEE5_WORKER_API_URL);
    
    if (!response.ok) {
      throw new Error(`Worker API request failed with status ${response.status}`);
    }

    const m3uContent = await response.text();
    
    // Parse the M3U content to count items and extract diagnostics
    const lines = m3uContent.split('\n');
    let itemCount = 0;
    const byGroup = {};

    for (const line of lines) {
      if (line.startsWith('#EXTINF')) {
        itemCount++;
        // Extract group-title if present
        const groupMatch = line.match(/group-title="([^"]+)"/);
        if (groupMatch) {
          const group = groupMatch[1];
          byGroup[group] = (byGroup[group] || 0) + 1;
        }
      }
    }

    diagnostics.unique = itemCount;
    diagnostics.byGroup = byGroup;
    diagnostics.sources.push({
      source: "Zee5 Live Events Worker",
      items: itemCount,
      error: "",
    });

    // Save the M3U content to the Key-Value Store
    const store = await Actor.openKeyValueStore(STORE_NAME);
    await store.setValue("zee5-live-events.m3u", m3uContent, { contentType: "audio/x-mpegurl; charset=utf-8" });

    // Generate permanent pre-signed public URLs
    const storeClient = Actor.apifyClient.keyValueStore(store.id);
    const m3uUrl = await storeClient.getRecordPublicUrl("zee5-live-events.m3u");
    const jsonUrl = await storeClient.getRecordPublicUrl("diagnostics.json");

    // Save diagnostics as JSON
    await store.setValue("diagnostics.json", JSON.stringify(diagnostics, null, 2), { contentType: "application/json" });

    console.log(`Saved ${itemCount} live events.`);
    console.log(`Permanent M3U URL: ${m3uUrl}`);
    console.log(`Diagnostics URL: ${jsonUrl}`);

  } catch (e) {
    console.error("Error fetching or saving M3U:", e.message);
    // Save error diagnostics
    const store = await Actor.openKeyValueStore(STORE_NAME);
    await store.setValue("error.json", JSON.stringify({ error: e.message, timestamp: new Date().toISOString() }, null, 2), { contentType: "application/json" });
  }
});
