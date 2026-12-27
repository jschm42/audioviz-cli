"""Copyright, license and AI note inside a finished video, as MP4 tags and as XMP."""

from __future__ import annotations

import re
import uuid
from typing import TYPE_CHECKING
from xml.sax.saxutils import escape

if TYPE_CHECKING:
    from clipweaver.studio.projects import Rights

# The box in which XMP is stored in MP4 files, defined by Adobe.
XMP_BOX = uuid.UUID("be7acfcb-97a9-42e8-9c71-999491e3afac")
AI_NOTES = {"created": "Created by AI", "edited": "Created with the help of AI"}
# Machine-readable terms of the IPTC, which platforms and image programs look for.
_AI_SOURCES = {
    "created": "http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia",
    "edited": "http://cv.iptc.org/newscodes/digitalsourcetype/compositeWithTrainedAlgorithmicMedia",
}
_XMP = """<?xpacket begin="\ufeff" id="W5M0MpCehiHzreSzNTczkc9d"?>
<x:xmpmeta xmlns:x="adobe:ns:meta/">
<rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">
<rdf:Description rdf:about=""
 xmlns:dc="http://purl.org/dc/elements/1.1/"
 xmlns:xmpRights="http://ns.adobe.com/xap/1.0/rights/"
 xmlns:Iptc4xmpExt="http://iptc.org/std/Iptc4xmpExt/2008-02-29/">
{properties}
</rdf:Description>
</rdf:RDF>
</x:xmpmeta>
<?xpacket end="r"?>"""


def mp4_tags(rights: Rights) -> dict[str, str]:
    """What players show. MP4 has no tag for a license, so it goes into the comment."""
    license_text = _clean(rights.license)
    notes = [AI_NOTES.get(rights.ai, ""), license_text and f"License: {license_text}"]
    tags = {"copyright": _clean(rights.copyright), "comment": ". ".join(filter(None, notes))}
    return {name: value for name, value in tags.items() if value}


def xmp_box(rights: Rights) -> bytes:
    """An MP4 box to append to the file, or nothing if there is nothing to say."""
    properties = []
    if text := _clean(rights.copyright):
        properties += [_text("dc:rights", text), "<xmpRights:Marked>True</xmpRights:Marked>"]
    if text := _clean(rights.license):
        properties.append(_text("xmpRights:UsageTerms", text))
    if source := _AI_SOURCES.get(rights.ai):
        properties.append(_text("dc:description", AI_NOTES[rights.ai]))
        name = "Iptc4xmpExt:DigitalSourceType"
        properties.append(f"<{name}>{source}</{name}>")
    if not properties:
        return b""
    content = XMP_BOX.bytes + _XMP.format(properties="\n".join(properties)).encode()
    return (len(content) + 8).to_bytes(4, "big") + b"uuid" + content


def _text(name: str, text: str) -> str:
    item = f'<rdf:li xml:lang="x-default">{escape(text)}</rdf:li>'
    return f"<{name}><rdf:Alt>{item}</rdf:Alt></{name}>"


def _clean(text: str) -> str:
    """Control characters are neither allowed in XML nor in the arguments of a program."""
    return re.sub(r"[\x00-\x1f\x7f\ufffe\uffff]+", " ", text).strip()
