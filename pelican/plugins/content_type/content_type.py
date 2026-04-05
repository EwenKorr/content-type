from collections import defaultdict
import logging

from pelican import signals
from pelican.generators import PelicanTemplateNotFound
from pelican.urlwrappers import URLWrapper

log = logging.getLogger(__name__)


class Type(URLWrapper):
    """Class for a new taxonomy: Type."""

    pass


def set_article_type(generator, metadata):
    """Get article type from metadata (or default to article) and set template."""
    type = str(metadata.get("type", "article"))
    type = Type(type, generator.settings)
    metadata["type"] = type
    try:
        template = generator.get_template(type.slug).name or "article.html"
    except PelicanTemplateNotFound:
        template = "article.html"
    metadata["template"] = template.split(".")[0]


def create_types(generator):
    """Generate content types."""
    generator.types = []
    types_dct = defaultdict(list)
    for article in generator.articles:
        types_dct[article.type].append(article)
    generator.types = types_dct


def generate_types_pages(generator, writer):
    """Generate the pages that list articles by type."""
    for type, articles in generator.types.items():
        if type != "article":
            dates = [article for article in generator.dates if article in articles]
            writer.write_file(
                type.save_as,
                generator.get_template("type"),
                generator.context,
                type=type,
                url=type.url,
                articles=articles,
                dates=dates,
                template_name="type",
                blog=True,
                page_name=type.page_name,
                all_articles=generator.articles,
            )


def register():  # noqa: D103
    signals.article_generator_context.connect(set_article_type)
    signals.article_generator_finalized.connect(create_types)
    signals.article_writer_finalized.connect(generate_types_pages)
