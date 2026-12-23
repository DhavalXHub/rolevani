"""Turn listing HTML into plain text and split it into sentences."""
import html
import re
from html.parser import HTMLParser

BLOCK_TAGS = {"p", "div", "br", "li", "ul", "ol", "tr", "table", "section", "h1", "h2", "h3", "h4", "h5", "h6"}
SKIPPED_TAGS = {"script", "style", "template", "noscript"}
MAX_LENGTH = 20_000
MAX_HTML = 400_000
# A "<" with no ">" before the next "<" is not a tag. Python's parser reads long runs of them very slowly.
NOT_A_TAG = re.compile(r"<(?=[^<>]*(?:<|$))")


class _TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skipping = 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIPPED_TAGS:
            self.skipping += 1
        elif tag == "li":
            self.parts.append("\n- ")
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in SKIPPED_TAGS:
            self.skipping = max(0, self.skipping - 1)
        elif tag in BLOCK_TAGS:
            self.parts.append("\n")

    def handle_data(self, data):
        if not self.skipping:
            self.parts.append(data)


def _without_comments(value):
    kept, at = [], 0
    while (start := value.find("<!--", at)) >= 0 and (end := value.find("-->", start)) >= 0:
        kept.append(value[at:start])
        at = end + 3
    return "".join(kept) + value[at:]


def plain_text(value):
    """Return readable text without tags, control characters or repeated space."""
    if not value:
        return ""
    value = value[:MAX_HTML]
    if "&lt;" in value and "<" not in value:
        value = html.unescape(value)
    extractor = _TextExtractor()
    extractor.feed(NOT_A_TAG.sub("&lt;", _without_comments(value)))
    extractor.close()
    text = "".join(extractor.parts)
    text = re.sub(r"[\x00-\x08\x0b-\x1f\x7f\u200b-\u200f\u202a-\u202e\u2060\ufeff]", "", text)
    text = re.sub(r"[^\S\n]+", " ", text)
    text = re.sub(r" ?\n ?", "\n", text)
    text = re.sub(r"\n- ?\n+", "\n- ", text)
    return re.sub(r"\n{3,}", "\n\n", text).strip()[:MAX_LENGTH]


def sentences(text):
    return [part.strip() for part in re.split(r"(?<=[.!?])\s+(?=[A-Z₹])|\n+", text) if part.strip()]


def normalised(value):
    return re.sub(r"[^a-z0-9+#]+", " ", value.lower()).strip()
