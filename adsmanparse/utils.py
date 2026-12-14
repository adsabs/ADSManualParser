import html
import re

from bs4 import BeautifulSoup

from adsmanparse.custom_entity_conversions import ASCII_CUST_MAP

ENTITY_RE = re.compile(r"&([a-zA-Z#][a-zA-Z0-9]+);")
# DASH_RE to be used on contributor names only
DASH_RE = re.compile(
    r"(?:"
    # decimal code points
    r"&#(?:173|8208|8209|8210|8211|8212|8213|8231|8259|8722|11834|11835);"
    # hex code points (case-insensitive hex, optional leading zeros)
    r"|&#[xX](?:00)?(?:[aA][dD]|201[0-5]|2027|2043|2212|2[eE]3[aAbB]);"
    # named entities
    r"|&(?:shy|hyphen|dash|ndash|mdash|horbar|hybull|minus);"
    # the literal Unicode characters
    r"|[\u00AD\u2010-\u2015\u2027\u2043\u2212\u2E3A\u2E3B]"
    # plain ASCII hyphen (so -- and --- collapse too)
    r"|-{2,3}"
    r")"
)

def convert_to_hyphen(text: str) -> str:
    """Replace any run of dash-like entities/characters with a single '-'."""
    return DASH_RE.sub("-", text)


AFFIL_DELIMITERS = ",;"


def balance_parentheses(text: str, delimiters: str = AFFIL_DELIMITERS) -> str:
    """
    Repair unbalanced parentheses in an affiliation string, so that the
    string can be safely wrapped in an ADS tagged-format affil label
    such as "AA(...)".

    - An unmatched "(" is closed just before the next delimiter (comma or
      semicolon) at the same nesting depth, or at the end of the string:
        "Felix Aguilar (OAFA, San Juan" -> "Felix Aguilar (OAFA), San Juan"
    - An unmatched ")" gets an opener just after the previous delimiter
      at the same nesting depth, or at the start of the string:
        "Univ. X, OAFA), San Juan" -> "Univ. X, (OAFA), San Juan"
    - A stray paren that would enclose nothing is removed instead:
        "Univ. X (, San Juan" -> "Univ. X , San Juan"

    Strings that are already balanced are returned unchanged.
    """
    if not text or ("(" not in text and ")" not in text):
        return text

    # Find unmatched openers (left on the stack) and unmatched closers.
    stack: list[int] = []
    unmatched_close: list[int] = []
    for i, c in enumerate(text):
        if c == "(":
            stack.append(i)
        elif c == ")":
            if stack:
                stack.pop()
            else:
                unmatched_close.append(i)
    if not stack and not unmatched_close:
        return text

    n = len(text)
    # insert[p] holds text to insert before text[p] (p may equal n)
    insert: dict[int, str] = {}
    remove: set[int] = set()

    # Innermost unmatched opener first, so its closer lands first; outer
    # openers then jump over the already-repaired inner group.
    close_pos: dict[int, int] = {}
    for i in reversed(stack):
        depth = 0
        j = n
        k = i + 1
        while k < n:
            c = text[k]
            if k in close_pos:
                k = close_pos[k]
                continue
            if c == "(":
                depth += 1
            elif c == ")":
                depth -= 1
            elif depth == 0 and c in delimiters:
                j = k
                break
            k += 1
        # don't leave whitespace between the content and the new ")"
        while j > i + 1 and text[j - 1].isspace():
            j -= 1
        if text[i + 1 : j].strip():
            insert[j] = insert.get(j, "") + ")"
            close_pos[i] = j
        else:
            remove.add(i)
            close_pos[i] = i + 1

    # Leftmost unmatched closer first; later ones jump back over it.
    open_pos: dict[int, int] = {}
    for i in unmatched_close:
        depth = 0
        j = 0
        k = i - 1
        while k >= 0:
            c = text[k]
            if k in open_pos:
                k = open_pos[k] - 1
                continue
            if c == ")":
                depth += 1
            elif c == "(":
                depth -= 1
            elif depth == 0 and c in delimiters:
                j = k + 1
                break
            k -= 1
        # don't leave whitespace between the new "(" and the content
        while j < i and text[j].isspace():
            j += 1
        if text[j:i].strip():
            insert[j] = insert.get(j, "") + "("
            open_pos[i] = j
        else:
            remove.add(i)
            open_pos[i] = i

    out: list[str] = []
    for p in range(n + 1):
        out.append(insert.get(p, ""))
        if p < n and p not in remove:
            out.append(text[p])
    return "".join(out)


def has_body(data):
    try:
        soup = BeautifulSoup(data, "lxml-xml")
    except Exception as err:
        print("soupify failed:", err)
    else:
        try:
            body = soup.find("body")
        except Exception as err:
            print("find failed:", err)
        else:
            if body:
                return True
    return False


def suppress_title(record, suppressed_titles):
    title = record.get("title", {}).get("textEnglish", None)
    if title:
        for dtitle in suppressed_titles:
            if re.search(dtitle, title, flags=re.IGNORECASE):
                return True


def load_doi_bibcode(infile):
    doi_bibc = {}
    try:
        with open(infile, "r") as fd:
            for line in fd.readlines():
                (bibcode, doi) = line.strip().split("\t")
                if ".tmp" not in bibcode:
                    if not doi_bibc.get(doi, None):
                        doi_bibc[doi] = bibcode
                    # else:
                    #     print("WARNING: multiple canonical bibs for one DOI: %s\t%s\t%s" % (doi, doi_bibc[doi], bibcode))
    except Exception as err:
        print("Failed to load doi-bibcode mapping: %s" % err)
    return doi_bibc


class ConvertEntities(object):
    def __init__(self):
        pass

    def convert(self, text):
        try:
            new_text = self._convert_html5_to_html4(text)
            new_text = self._convert_entities_to_ascii(new_text)
            new_text = self._enforce_ascii(new_text)
        except Exception as err:
            raise Exception("Entity conversion failed: %s" % err)
        else:
            return new_text

    def _enforce_ascii(self, text: str) -> str:
        """
        Safety net: guarantee the returned text is strictly ASCII.

        Every code point above ASCII should already have been turned into
        a named or decimal entity by _convert_html5_to_html4. This pass
        exists so that if a future change to the rules there (or an
        unanticipated code point) ever lets a raw Unicode character slip
        through, it still comes out as an ASCII-safe decimal NCR instead
        of unescaped Unicode.
        """
        if text.isascii():
            return text
        else:
            out = []
            for ch in text:
                cp = ord(ch)
                out.append(ch if cp < 128 else f"&#{cp};")
            return "".join(out)

    def _convert_entities_to_ascii(self, text: str) -> str:
        def replacer(match):
            name = match.group(1)

            # If it's in our ASCII conversion map, convert it
            if name in ASCII_CUST_MAP:
                return ASCII_CUST_MAP[name]

            # Otherwise leave unchanged
            return match.group(0)

        return ENTITY_RE.sub(replacer, text)

    def _convert_html5_to_html4(self, text):
        """
        Convert HTML5 content to HTML4-compatible output.

        Rules:
          1. ASCII characters are preserved.
          2. HTML4 Latin accented letters and Greek letters use named entities.
          3. Cyrillic characters always become decimal NCRs.
          4. Mathematical, logical, arrow, and technical symbols always become
             decimal NCRs.
          5. Other HTML4 entities use their named form.
          6. Everything else above ASCII becomes a decimal NCR.

        Examples:
          &alpha;         -> &alpha;
          &Acy;           -> &#1040;
          &forall;        -> &#8704;
          &GreaterEqual;  -> &#8805;
          &inodot;        -> &#305;
        """

        decoded = html.unescape(text)

        out = []

        for ch in decoded:
            cp = ord(ch)

            # Preserve ASCII
            if cp < 128:
                if ch == "&":
                    out.append("&")
                    # out.append('&amp;')
                elif ch == "<":
                    out.append("<")
                    # out.append('&lt;')
                elif ch == ">":
                    out.append(">")
                    # out.append('&gt;')
                else:
                    out.append(ch)
                continue

            # Cyrillic -> decimal NCR
            if (
                0x0400 <= cp <= 0x04FF
                or 0x0500 <= cp <= 0x052F
                or 0x2DE0 <= cp <= 0x2DFF
                or 0xA640 <= cp <= 0xA69F
            ):
                out.append(f"&#{cp};")
                continue

            # Math, logic, arrows, technical symbols -> decimal NCR
            if (
                0x2190 <= cp <= 0x21FF
                or 0x2200 <= cp <= 0x22FF
                or 0x27C0 <= cp <= 0x27EF
                or 0x2980 <= cp <= 0x29FF
                or 0x2A00 <= cp <= 0x2AFF
                or 0x2300 <= cp <= 0x23FF
            ):
                out.append(f"&#{cp};")
                continue

            # Latin Extended (Turkish, etc.)
            if 0x0100 <= cp <= 0x017F or 0x0180 <= cp <= 0x024F:
                if cp in html.entities.codepoint2name:
                    name = html.entities.codepoint2name[cp]

                    # Preserve traditional HTML4 accented Latin entities
                    if name.startswith(
                        (
                            "A",
                            "a",
                            "E",
                            "e",
                            "I",
                            "i",
                            "O",
                            "o",
                            "U",
                            "u",
                            "Y",
                            "y",
                            "C",
                            "c",
                            "N",
                            "n",
                            "S",
                            "s",
                        )
                    ):
                        out.append(f"&{name};")
                    else:
                        out.append(f"&#{cp};")
                else:
                    out.append(f"&#{cp};")
                continue

            # Greek -> prefer named HTML4 entities
            if 0x0370 <= cp <= 0x03FF:
                if cp in html.entities.codepoint2name:
                    out.append(f"&{html.entities.codepoint2name[cp]};")
                else:
                    out.append(f"&#{cp};")
                continue

            # Everything else
            if cp in html.entities.codepoint2name:
                out.append(f"&{html.entities.codepoint2name[cp]};")
            else:
                out.append(f"&#{cp};")

        return "".join(out)
