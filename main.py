import os
import json
import asyncio
from playwright.async_api import async_playwright

# Apify SDK imports (optional, but good for logging)
try:
    from apify_client import ApifyClient
    from apify_actor import Actor
    USE_APIFY_SDK = True
except ImportError:
    USE_APIFY_SDK = False

def generate_m3u(events):
    """Generate M3U content from extracted events."""
    m3u_content = "#EXTM3U\n"
    for i, event in enumerate(events):
        title = event.get('title', f'Event {i+1}')
        url = event.get('stream_url', '')
        
        # Escape special characters in title
        safe_title = title.replace('#', '').replace('\n', ' ').strip()
        
        m3u_content += f"#EXTINF:-1,{safe_title}\n"
        m3u_content += f"{url}\n"
    return m3u_content

async def extract_stream_url(page):
    """
    Intercept network requests to find the .m3u8 stream URL.
    This is more reliable than parsing HTML.
    """
    stream_url = None
    
    # Listen for network responses
    page.on("response", lambda response: 
        asyncio.create_task(check_response(response))
    )
    
    async def check_response(response):
        nonlocal stream_url
        if stream_url:
            return
        
        # Check if the response is an HLS manifest
        content_type = response.headers.get('content-type', '')
        url = response.url
        
        if 'application/vnd.apple.mpegurl' in content_type or '.m3u8' in url:
            # Verify it's not a small chunk, but the main playlist
            try:
                body = await response.text()
                if '#EXTM3U' in body:
                    stream_url = url
            except:
                pass

    # Wait a bit for network requests to trigger
    await page.wait_for_timeout(3000)
    
    return stream_url

async def main():
    async with async_playwright() as p:
        # Launch Chromium with stealth settings
        browser = await p.chromium.launch(
            headless=True,
            args=[
                '--disable-blink-features=AutomationControlled',
                '--no-sandbox',
                '--disable-dev-shm-usage'
            ]
        )
        
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        
        page = await context.new_page()
        
        events = []
        
        try:
            # 1. Navigate to Zee5 Sports
            print("Navigating to Zee5 Sports...")
            await page.goto("https://www.zee5.com/sports/", wait_until="networkidle", timeout=60000)
            
            # Wait for content to load
            await page.wait_for_selector('.event-card', timeout=10000)
            
            # 2. Extract Event Links
            # Note: Selectors may change. Inspect the page to confirm.
            # Common selectors for Zee5 events:
            event_links = await page.query_selector_all('a[href*="/sports/"]')
            
            seen_urls = set()
            
            for link_elem in event_links:
                href = await link_elem.get_attribute('href')
                if not href or href in seen_urls:
                    continue
                
                # Filter for live events (Zee5 often uses specific classes or URLs)
                # Example: Look for "Live" badge or specific URL patterns
                title_elem = await link_elem.query_selector('.event-title')
                if not title_elem:
                    continue
                    
                title = await title_elem.inner_text()
                
                # Construct full URL
                if href.startswith('/'):
                    full_url = f"https://www.zee5.com{href}"
                else:
                    full_url = href
                    
                seen_urls.add(full_url)
                
                print(f"Processing event: {title}")
                
                # 3. Navigate to Event Page to get Stream URL
                await page.goto(full_url, wait_until="networkidle", timeout=30000)
                
                # Wait for player to load
                await page.wait_for_selector('video', timeout=10000)
                
                # 4. Extract Stream URL
                stream_url = await extract_stream_url(page)
                
                if stream_url:
                    events.append({
                        "title": title.strip(),
                        "stream_url": stream_url
                    })
                    print(f"Found stream: {stream_url}")
                else:
                    # Fallback: Use the page URL if no stream found
                    events.append({
                        "title": title.strip(),
                        "stream_url": full_url
                    })
                    print(f"No stream found, using page URL")
                
                # Go back to sports page to get next event
                await page.goto("https://www.zee5.com/sports/", wait_until="networkidle")
                
        except Exception as e:
            print(f"Error: {e}")
        finally:
            await browser.close()
        
        # 5. Generate M3U
        m3u_content = generate_m3u(events)
        
        # Save to file
        with open('output.m3u', 'w', encoding='utf-8') as f:
            f.write(m3u_content)
        
        print(f"Generated M3U with {len(events)} events.")
        
        # If using Apify SDK, save to storage
        if USE_APIFY_SDK:
            await Actor.upload_file('output.m3u', 'output.m3u')
            await Actor.setValue('events', json.dumps(events, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main())
