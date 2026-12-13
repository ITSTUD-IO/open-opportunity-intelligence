"""Conservative, inspectable text context; never infer purchase intent."""
from html import unescape
from html.parser import HTMLParser
import re

# Strip URLs, bare domains and email addresses, but keep descriptive anchor text.
LINK = re.compile(r"(?:https?://|www\.)[^\s<>]+|(?<![\w/])(?:[\w.+-]+@)?(?:[\w-]+\.)+[a-z]{2,63}(?:[/:?#][^\s<>]*)?", re.I)
COMPANY = re.compile(r"^(?:about (?!the role|this role|you|your)(?:us|the company|[\w -]+)|who we are|our (?:company|story|culture)|benefits|our benefits|what we offer|what.s in it for you|why join us)\b", re.I)
ROLE_SECTION = re.compile(r"^(?:about (?:the|this) role|your (?:mission|impact|role|main goal)|what (?:you|we).*(?:do|bring|looking)|who you are|requirements|responsibilities|must.haves|nice.to.haves|you (?:will|bring)|what sets you apart)\b", re.I)
COMMERCIAL_ROLE = re.compile(r"\b(?:account executive|sales|business development|recruit\w*|marketing|designer|data protection|compliance|finance|accountant|talent)\b", re.I)
TECHNICAL_ROLE = re.compile(r"\b(?:engineer\w*|developer|architect\w*|devops|sre|product (?:manager|lead))\b", re.I)
ACTION = re.compile(r"\b(?:build(?:s|ing)?|built|develop(?:s|ing|ed)?|implement(?:s|ing|ed)?|design(?:s|ing|ed)?|operat(?:e|es|ing|ed)|maintain(?:s|ing|ed)?|migrat(?:e|es|ing|ed)|deploy(?:s|ing|ed)?|secur(?:e|es|ing|ed)|automat(?:e|es|ing|ed)|integrat(?:e|es|ing|ed)|architect(?:ing|ed)?|optimi[sz](?:e|es|ing|ed)|evaluat(?:e|es|ing|ed))\b", re.I)
AUDIENCE = re.compile(r"\b(?:sell(?:ing)? (?:to|into)|technical buyers?|target (?:buyers?|customers?|audience)|(?:engage|outbound|messages?) (?:with |for |to )?(?:c.level|cios?|ctos?|heads? of|technical)|(?:cloud|aws|azure|google cloud) marketplaces?|cloud hyperscalers?|co.sell|brand assets|branding|campaign)\b", re.I)


def without_links(value: str) -> str:
    return LINK.sub(" ", value)


class _Blocks(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts, self.blocks = [], []
        self.hidden = 0
        self.heading = False

    def flush(self):
        for line in "".join(self.parts).splitlines():
            value = " ".join(line.split())
            if value:
                self.blocks.append((self.heading, value))
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.hidden += 1
        if tag in ("p", "div", "section", "li", "br", "h1", "h2", "h3", "h4", "h5", "h6"):
            self.flush()
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading = True

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.hidden = max(0, self.hidden - 1)
        if tag in ("p", "div", "section", "li", "h1", "h2", "h3", "h4", "h5", "h6"):
            self.flush()
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self.heading = False

    def handle_data(self, data):
        if not self.hidden:
            self.parts.append(data)


def evidence_contexts(description: str) -> list[tuple[str, str]]:
    """Keep role sections, omit labelled company/benefit sections; unknowns survive."""
    parser = _Blocks()
    # Greenhouse commonly returns escaped HTML; Ashby usually returns HTML.
    parser.feed(unescape(unescape(description)))
    parser.flush()
    section, excluded = "description", False
    result = []
    for heading, block in parser.blocks:
        label = re.sub(r"^[^\w]+", "", block).strip()
        company = len(label) < 100 and COMPANY.search(label)
        role = ROLE_SECTION.search(label)
        if company or role or heading:
            section = label[:120]
            excluded = bool(company)
        if excluded:
            continue
        clean = without_links(block)
        for sentence in re.split(r"(?<=[.!?;])\s+", clean):
            sentence = " ".join(sentence.split())
            if sentence:
                result.append((section, sentence))
    return result


def supports_role(title: str, context: str) -> bool:
    if AUDIENCE.search(context):
        return False
    # A non-engineering commercial role needs explicit implementation evidence
    # in the matched sentence. Technical sales/product work is not blanket-banned.
    if COMMERCIAL_ROLE.search(title) and not TECHNICAL_ROLE.search(title):
        return bool(ACTION.search(context))
    return True
