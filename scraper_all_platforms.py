# ══════════════════════════════════════════════════════════════════════════════
# scraper_all_platforms.py — Updated Version (Blog-Based, No Instagram Login)
# Run once per week: python scraper_all_platforms.py
#
# WHAT CHANGED FROM PREVIOUS VERSION:
#   • Instagram scraping REMOVED (Instagram blocks all automated tools in 2026)
#   • Replaced with BLOG SCRAPING — gets richer, fuller content for free
#   • YouTube fixed to search by handle instead of hardcoded Channel ID
#   • Julia Gal covered via TikTok manual file (most reliable option)
#
# Data sources:
#   YouTube  → Emma Cruises + Tips For Travellers (video titles + descriptions)
#   Blogs    → emmacruises.com, tipsfortravellers.com, fourseasonsyachts.com
#   Facebook → Tips For Travellers page (when token is set)
#   TikTok   → Manual paste file (5 mins/week)
# ══════════════════════════════════════════════════════════════════════════════

import json, requests, datetime, time
from googleapiclient.discovery import build
from bs4 import BeautifulSoup

# ── CONFIG — Only edit the values in this section ────────────────────────────

YOUTUBE_API_KEY = "AIzaSyBN7YAb0yK4Pyhx4S4qf710IMelG5ViroU"   # Paste your key here
FB_ACCESS_TOKEN = "YOUR_FACEBOOK_ACCESS_TOKEN_HERE"  # Set this up later

# Makes web requests look like a normal browser — prevents blocks
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
}


# ══════════════════════════════════════════════════════════════════════════════
# YOUTUBE SCRAPER — Fixed to search by handle automatically
# No more hardcoded Channel IDs — it finds them for you.
# ══════════════════════════════════════════════════════════════════════════════

YOUTUBE_CHANNELS = {
    "emma_cruises":        "@emmacruises",
    "tips_for_travellers": "@tipsfortravellers",
}

def get_channel_id_from_handle(youtube, handle):
    """Searches YouTube for a channel by handle and returns its Channel ID."""
    try:
        response = youtube.search().list(
            part="snippet",
            q=handle,
            type="channel",
            maxResults=1
        ).execute()
        items = response.get("items", [])
        if items:
            return items[0]["snippet"]["channelId"]
        return None
    except Exception as e:
        print(f"    Could not find channel for {handle}: {e}")
        return None

def scrape_youtube(handle, channel_name, max_results=10):
    """Returns list of recent video dicts with title, description hook, date."""
    try:
        youtube = build("youtube", "v3", developerKey=YOUTUBE_API_KEY)
        channel_id = get_channel_id_from_handle(youtube, handle)
        if not channel_id:
            print(f"    Could not resolve channel ID for {handle}")
            return []

        ch         = youtube.channels().list(part="contentDetails", id=channel_id).execute()
        uploads_id = ch["items"][0]["contentDetails"]["relatedPlaylists"]["uploads"]
        pl         = youtube.playlistItems().list(
            part="snippet", playlistId=uploads_id, maxResults=max_results
        ).execute()

        videos = []
        for item in pl["items"]:
            s    = item["snippet"]
            desc = s.get("description", "")
            hook = desc.split(".")[0].strip() if desc else s["title"]
            videos.append({
                "platform":    "youtube",
                "channel":     channel_name,
                "title":       s["title"],
                "description": desc[:400],
                "hook":        hook,
                "published":   s["publishedAt"],
            })
        return videos
    except Exception as e:
        print(f"    YouTube error for {channel_name}: {e}")
        return []


# ══════════════════════════════════════════════════════════════════════════════
# BLOG SCRAPER — Replaces Instagram entirely
#
# WHY BLOGS ARE BETTER:
# Emma's blog at emmacruises.com has full "Is It Worth It?" breakdowns —
# exactly the content templates Rhonda's posts are modeled on.
# A blog post gives 500+ words of hook + value stack vs. a 150-char caption.
# Captain Kate's Four Seasons Yachts stories give authority + prestige hooks.
# Tips For Travellers blog gives intellectual depth content for Jessica.
# ══════════════════════════════════════════════════════════════════════════════

BLOG_SOURCES = [
    {
        "name":             "emma_cruises_blog",
        "persona":          "rhonda",
        "url":              "https://emmacruises.com/blog/",
        "post_selector":    "article",
        "title_selector":   "h2",
        "excerpt_selector": "p",
    },
    {
        "name":             "tips_for_travellers_blog",
        "persona":          "jessica",
        "url":              "https://www.tipsfortravellers.com/blog/",
        "post_selector":    "article",
        "title_selector":   "h2",
        "excerpt_selector": "p",
    },
    {
        "name":             "four_seasons_yachts_stories",
        "persona":          "jessica",
        "url":              "https://www.fourseasonsyachts.com/stories/",
        "post_selector":    "article",
        "title_selector":   "h2, h3",
        "excerpt_selector": "p",
    },
]

def scrape_blog(source, max_posts=8):
    """Scrapes a blog listing page for post titles and excerpts."""
    results = []
    try:
        r = requests.get(source["url"], headers=HEADERS, timeout=20)
        if r.status_code != 200:
            print(f"    Blog returned status {r.status_code} — skipping.")
            return []

        soup  = BeautifulSoup(r.text, "html.parser")
        posts = soup.select(source["post_selector"])[:max_posts]

        # Fallback if selector finds nothing
        if not posts:
            posts = soup.find_all(
                ["article", "div"],
                class_=lambda c: c and any(
                    x in str(c).lower() for x in ["post", "entry", "article", "card"]
                )
            )[:max_posts]

        for post in posts:
            title_el   = post.select_one(source["title_selector"])
            title      = title_el.get_text(strip=True) if title_el else ""
            excerpt_el = post.select_one(source["excerpt_selector"])
            excerpt    = excerpt_el.get_text(strip=True) if excerpt_el else ""
            if not title:
                continue
            results.append({
                "platform": "blog",
                "source":   source["name"],
                "persona":  source["persona"],
                "title":    title,
                "excerpt":  excerpt[:400],
                "hook":     title,  # Blog titles are engineered hooks
            })
        return results
    except Exception as e:
        print(f"    Blog error for {source['name']}: {e}")
        return []


# ══════════════════════════════════════════════════════════════════════════════
# FACEBOOK PAGE SCRAPER
# ══════════════════════════════════════════════════════════════════════════════

FACEBOOK_PAGES = {"tipsfortravellers": "tipsfortravellers"}

def scrape_facebook_page(page_id, max_posts=10):
    if FB_ACCESS_TOKEN == "YOUR_FACEBOOK_ACCESS_TOKEN_HERE":
        print(f"    Facebook skipped — token not set yet.")
        return []
    url    = f"https://graph.facebook.com/v19.0/{page_id}/posts"
    params = {"access_token": FB_ACCESS_TOKEN, "fields": "message,created_time", "limit": max_posts}
    try:
        r    = requests.get(url, params=params, timeout=15)
        data = r.json()
        if "data" not in data:
            print(f"    Facebook error: {data.get('error',{}).get('message','Unknown')}")
            return []
        posts = []
        for item in data["data"]:
            msg  = item.get("message", "")
            hook = msg.split("\n")[0][:150] if msg else ""
            posts.append({"platform": "facebook", "page": page_id,
                          "message": msg[:400], "hook": hook,
                          "created": item.get("created_time", "")})
        return posts
    except Exception as e:
        print(f"    Facebook error: {e}")
        return []


# ══════════════════════════════════════════════════════════════════════════════
# TIKTOK — Manual paste (5 mins/week, most reliable option)
# Open tiktok.com in your browser, go to @juliagal_ and @captainkatemccue,
# copy captions from their recent videos, paste into tiktok_manual.json.
# ══════════════════════════════════════════════════════════════════════════════

def load_tiktok_manual():
    try:
        with open("tiktok_manual.json") as f:
            data   = json.load(f)
            posts  = data.get("posts", [])
            filled = [p for p in posts if p.get("caption") != "PASTE TIKTOK CAPTION HERE"]
            if not filled:
                print("    tiktok_manual.json has no captions filled in yet — skipping.")
            return filled
    except FileNotFoundError:
        template = {
            "_instructions": (
                "WEEKLY TASK (5 mins): Go to tiktok.com in your browser (no login needed). "
                "Visit @juliagal_ and @captainkatemccue. Open each of the 3-4 most viewed "
                "recent videos. Copy the caption. Paste below replacing the placeholder. "
                "The 'hook' is just the very first sentence of the caption."
            ),
            "posts": [
                {"username": "juliagal_",        "caption": "PASTE TIKTOK CAPTION HERE", "hook": "PASTE FIRST LINE HERE"},
                {"username": "juliagal_",        "caption": "PASTE TIKTOK CAPTION HERE", "hook": "PASTE FIRST LINE HERE"},
                {"username": "juliagal_",        "caption": "PASTE TIKTOK CAPTION HERE", "hook": "PASTE FIRST LINE HERE"},
                {"username": "captainkatemccue", "caption": "PASTE TIKTOK CAPTION HERE", "hook": "PASTE FIRST LINE HERE"},
                {"username": "captainkatemccue", "caption": "PASTE TIKTOK CAPTION HERE", "hook": "PASTE FIRST LINE HERE"},
                {"username": "captainkatemccue", "caption": "PASTE TIKTOK CAPTION HERE", "hook": "PASTE FIRST LINE HERE"},
            ]
        }
        with open("tiktok_manual.json", "w") as f:
            json.dump(template, f, indent=2)
        print("    Created tiktok_manual.json — open it and paste TikTok captions this week.")
        return []


# ══════════════════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════════════════

def main():
    print("=" * 60)
    print(f"  Travel AI Scraper — {datetime.datetime.now().strftime('%Y-%m-%d %H:%M')}")
    print(f"  Bookistics.com Intelligence System")
    print("=" * 60)

    all_data = {
        "scraped_at": str(datetime.datetime.now()),
        "youtube":    [],
        "blogs":      [],
        "facebook":   [],
        "tiktok":     [],
    }

    for name, handle in YOUTUBE_CHANNELS.items():
        print(f"\nScraping YouTube: {name} ({handle})...")
        vids = scrape_youtube(handle, name)
        all_data["youtube"].extend(vids)
        print(f"  ✓ {len(vids)} videos collected.")
        time.sleep(1)

    for source in BLOG_SOURCES:
        print(f"\nScraping blog: {source['name']}...")
        posts = scrape_blog(source)
        all_data["blogs"].extend(posts)
        print(f"  ✓ {len(posts)} posts collected.")
        time.sleep(2)

    for name, page_id in FACEBOOK_PAGES.items():
        print(f"\nScraping Facebook: {name}...")
        posts = scrape_facebook_page(page_id)
        all_data["facebook"].extend(posts)
        print(f"  ✓ {len(posts)} posts collected.")

    print(f"\nLoading TikTok data...")
    all_data["tiktok"] = load_tiktok_manual()
    print(f"  ✓ {len(all_data['tiktok'])} captions loaded.")

    # Flatten all hooks for the content generator
    all_data["all_hooks_this_week"] = [
        h for h in (
            [v.get("hook", v.get("title", "")) for v in all_data["youtube"]]
            + [b.get("hook", "") for b in all_data["blogs"]]
            + [p.get("hook", "") for p in all_data["facebook"]]
            + [p.get("hook", "") for p in all_data["tiktok"]]
        ) if h
    ]

    with open("scraped_intelligence.json", "w") as f:
        json.dump(all_data, f, indent=2)
    with open("instagram_intelligence.json", "w") as f:
        json.dump({"scraped_at": str(datetime.datetime.now()), "posts": []}, f, indent=2)

    total = sum(len(all_data[k]) for k in ["youtube", "blogs", "facebook", "tiktok"])
    print("\n" + "=" * 60)
    print(f"  Done!  Total items collected: {total}")
    print(f"  YouTube:  {len(all_data['youtube'])} | Blogs: {len(all_data['blogs'])}")
    print(f"  Facebook: {len(all_data['facebook'])} | TikTok: {len(all_data['tiktok'])}")
    print(f"  Hooks ready for AI: {len(all_data['all_hooks_this_week'])}")
    if all_data["youtube"] == [] and YOUTUBE_API_KEY != "YOUR_YOUTUBE_API_KEY_HERE":
        print("\n  YouTube returned 0 — API may need 10-15 mins to activate fully.")
        print("  Run again in 15 minutes if YouTube stays at 0.")
    print("=" * 60)


if __name__ == "__main__":
    main()
