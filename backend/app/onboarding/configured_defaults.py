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
        "max-fosh",
        "Max Fosh",
        "Comedy, challenges and unusual adventures.",
        "https://www.youtube.com/@MaxFosh",
    ),
    _youtube(
        "optimum",
        "Optimum",
        "PC hardware, gaming and technology.",
        "https://www.youtube.com/@optimumtech",
    ),
    _youtube(
        "fern",
        "fern",
        "Documentaries about the world and its stories.",
        "https://www.youtube.com/@fern-tv",
    ),
    _news("news-space", "Space exploration", "space exploration"),
    _news("news-archaeology", "Archaeology", "archaeology"),
    _news("news-climate", "Climate solutions", "climate solutions"),
    _news("news-games", "Independent games", "independent video games"),
    _news("news-wildlife", "Wildlife conservation", "wildlife conservation"),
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
