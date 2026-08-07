# feeds.py
# Your sources, grouped by the section they appear under in the email.
# Add, remove, or reorder freely. Each entry is ("Display name", "RSS URL").
# If a feed ever dies or changes URL, the script just skips it — it won't crash.

FEEDS = {
    "The World": [
        ("BBC World", "https://feeds.bbci.co.uk/news/world/rss.xml"),
        ("NPR News", "https://feeds.npr.org/1001/rss.xml"),
        ("Guardian World", "https://www.theguardian.com/world/rss"),
        ("Al Jazeera", "https://www.aljazeera.com/xml/rss/all.xml"),
        # Business / markets flavor (the Morning Brew part):
        ("CNBC Top News", "https://search.cnbc.com/rs/search/combinedcms/view.xml?partnerId=wrss01&id=100003114"),
        ("Guardian Business", "https://www.theguardian.com/uk/business/rss"),
    ],
    "AI": [
        ("VentureBeat AI", "https://venturebeat.com/category/ai/feed/"),
        ("TechCrunch AI", "https://techcrunch.com/category/artificial-intelligence/feed/"),
        ("MIT Tech Review AI", "https://www.technologyreview.com/topic/artificial-intelligence/feed/"),
        ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/technology-lab"),
        ("The Verge", "https://www.theverge.com/rss/index.xml"),
    ],
}
