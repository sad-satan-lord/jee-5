import os
import json
from playwright.async_api import async_playwright

async def main():
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        context = await browser.new_context(
            user_agent="Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
            viewport={"width": 1920, "height": 1080}
        )
        page = await context.new_page()
        
        try:
            # Navigate to Zee5 Sports
            await page.goto("https://www.zee5.com/sports/", wait_until="networkidle")
            
            # Wait for content to load
            await page.wait_for_timeout(5000)  # Give it time to load
            
            # Extract events and their stream URLs
            events = []
            items = await page.query_selector_all('.event-item')  # Adjust selector
            
            for item in items:
                title = await item.inner_text()
                link = await item.get_attribute('href')
                
                if title and link:
                    full_url = f"https://www.zee5.com{link}" if link.startswith('/') else link
                    
                    # Open the event page to get the stream URL
                    await page.goto(full_url, wait_until="networkidle")
                    await page.wait_for_timeout(3000)  # Wait for player to load
                    
                    # Try to find the video source
                    # Option 1: Look for <video> tag src
                    video_src = await page.evaluate("""
                        () => {
                            const video = document.querySelector('video');
                            return video ? video.src : null;
                        }
                    """)
                    
                    # Option 2: Look for HLS manifest in network requests
                    # (More reliable if video src is dynamic)
                    hls_url = await page.evaluate("""
                        () => {
                            // Search for .m3u8 in the page source or console logs
                            const scripts = document.querySelectorAll('script');
                            for (let script of scripts) {
                                if (script.textContent && script.textContent.includes('.m3u8')) {
                                    const match = script.textContent.match(/["']([^"']*\.m3u8)["']/);
                                    if (match) return match[1];
                                }
                            }
                            return null;
                        }
                    """)
                    
                    stream_url = video_src or hls_url
                    
                    events.append({
                        "title": title.strip(),
                        "stream_url": stream_url or full_url  # Fallback to page URL
                    })
            
            # Generate M3U with stream URLs
            m3u = "#EXTM3U\n"
            for event in events:
                m3u += f"#EXTINF:-1,{event['title']}\n{event['stream_url']}\n"
            
            # Save to Apify storage
            with open('output.m3u', 'w', encoding='utf-8') as f:
                f.write(m3u)
            
            print(f"Extracted {len(events)} events with stream URLs.")
            
        except Exception as e:
            print(f"Error: {e}")
        finally:
            await browser.close()

if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
