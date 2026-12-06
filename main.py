import os
import json
import asyncio
from playwright.async_api import async_playwright

# Apify SDK imports
try:
    from apify_client import ApifyClient
    from apify_actor import Actor
    USE_APIFY_SDK = True
except ImportError:
    USE_APIFY_SDK = False

async def extract_stream_url(page):
    """
    Intercept network requests to find the .m3u8 stream URL.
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
            try:
                body = await response.text()
                if '#EXTM3U' in body:
                    stream_url = url
            except:
                pass

    # Wait for network requests to trigger
    await page.wait_for_timeout(3000)
    
    return stream_url

async def main():
    async with async_playwright() as p:
        # Launch Chromium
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
            event_links = await page.query_selector_all('a[href*="/sports/"]')
            
            seen_urls = set()
            
            for link_elem in event_links:
                href = await link_elem.get_attribute('href')
                if not href or href in seen_urls:
                    continue
                
                # Filter for live events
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
                
                event_data = {
                    "title": title.strip(),
                    "stream_url": stream_url if stream_url else full_url,
                    "page_url": full_url
                }
                
                events.append(event_data)
                
                if stream_url:
                    print(f"Found stream: {stream_url}")
                else:
                    print(f"No stream found, using page URL")
                
                # Go back to sports page to get next event
                await page.goto("https://www.zee5.com/sports/", wait_until="networkidle")
                
        except Exception as e:
            print(f"Error: {e}")
        finally:
            await browser.close()
        
        # 5. Generate M3U
        m3u_content = "#EXTM3U\n"
        for i, event in enumerate(events):
            title = event.get('title', f'Event {i+1}')
            url = event.get('stream_url', '')
            
            # Escape special characters in title
            safe_title = title.replace('#', '').replace('\n', ' ').strip()
            
            m3u_content += f"#EXTINF:-1,{safe_title}\n"
            m3u_content += f"{url}\n"
        
        # Save M3U file
        with open('zee5.m3u', 'w', encoding='utf-8') as f:
            f.write(m3u_content)
        
        # Save JSON debug file
        with open('zee5.json', 'w', encoding='utf-8') as f:
            json.dump(events, f, ensure_ascii=False, indent=2)
        
        print(f"Generated zee5.m3u and zee5.json with {len(events)} events.")
        
        # If using Apify SDK, save to storage
        if USE_APIFY_SDK:
            await Actor.upload_file('zee5.m3u', 'zee5.m3u')
            await Actor.upload_file('zee5.json', 'zee5.json')
            await Actor.setValue('events', json.dumps(events, ensure_ascii=False))

if __name__ == "__main__":
    asyncio.run(main())
