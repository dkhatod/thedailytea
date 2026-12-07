"""Trusted configured sources followed for each new starter paper."""

from app.onboarding.catalog import StarterSource


def _youtube(alias: str, name: str, description: str, url: str) -> StarterSource:
    return StarterSource(
        alias, name, "video", description, url, url, "youtube", ("youtube", "video"), {"url": url}
    )


def _news(alias: str, name: str, query: str) -> StarterSource:
    return StarterSource(
        alias,
        name,
        "news",
        f"Reporting about {query} from many outlets.",
        "https://news.google.com",
        "https://news.google.com",
        "google_news",
        ("google_news", "article"),
        {"feed": f"search:{query}"},
    )


CONFIGURED_DEFAULTS = (
    _youtube(
        "ethoslab",
        "EthosLab",
        "Minecraft builds, experiments and survival adventures.",
        "https://www.youtube.com/user/EthosLab",
    ),
    _youtube(
        "super-eyepatch-wolf",
        "Super Eyepatch Wolf",
        "Video essays on anime, games and culture.",
        "https://www.youtube.com/channel/UCtGoikgbxP4F3rgI9PldI9g",
    ),
    _youtube(
        "michael-reeves",
        "Michael Reeves",
        "Inventive engineering projects and experiments.",
        "https://www.youtube.com/@MichaelReeves",
    ),
    _youtube(
        "optimum",
        "Optimum",
        "PC hardware, gaming and technology.",
        "https://www.youtube.com/@optimumtech",
    ),
    _youtube(
        "nevertoosmall",
        "NEVER TOO SMALL",
        "featuring award-winning designers and their tiny / micro apartments",
        "https://www.youtube.com/@nevertoosmall",
    ),
    _news("news-space", "Space exploration", "space exploration"),
    StarterSource(
        "the-verge",
        "The Verge",
        "technology",
        "Technology news, reviews and culture.",
        "https://www.theverge.com/",
        "https://www.theverge.com/rss/index.xml",
        "rss",
        ("rss", "article"),
        {"url": "https://www.theverge.com/rss/index.xml"},
    ),
    StarterSource(
        "smitten-kitchen",
        "Smitten Kitchen",
        "food",
        "Recipes and stories from a home kitchen.",
        "https://smittenkitchen.com/",
        "https://smittenkitchen.com/",
        "web_recipe",
        ("web_recipe", "article"),
        {
            "url": "https://smittenkitchen.com/",
            "items": "article",
            "fields": {
                "title": {"selector": "h1.entry-title a"},
                "url": {"selector": "h1.entry-title a", "attr": "href"},
                "body": {"selector": ".entry-summary", "html": True, "required": False},
            },
        },
    ),
)
