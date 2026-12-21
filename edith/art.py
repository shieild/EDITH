"""Small inline illustrations. All user content is escaped separately."""

import re
from base64 import b64encode

BRAND = """
<div class="brand"><svg width="36" height="36" viewBox="0 0 40 40" fill="none">
<rect width="40" height="40" rx="12" fill="#62e3c2"/>
<path d="m9 13 11-6 11 6-11 6zM9 20l11 6 11-6M9 27l11 6 11-6" stroke="#0b2825" stroke-width="2.7" stroke-linejoin="round" stroke-linecap="round"/>
</svg>EDITH</div>
"""

HERO = """
<div class="illustration" aria-hidden="true">
<svg viewBox="0 0 360 152" width="350" height="148" fill="none">
<defs>
 <linearGradient id="cover" x1="0" y1="0" x2=".86" y2="1">
 <stop stop-color="#225559"/><stop offset="1" stop-color="#102732"/></linearGradient>
 <linearGradient id="line"><stop stop-color="#3dcaae"/><stop offset=".52" stop-color="#b3ffed"/><stop offset="1" stop-color="#55daba"/></linearGradient>
 <path id="shine" d="M0 -12Q1 -1 10 0Q1 1 0 12Q-1 1 -10 0Q-1 -1 0 -12Z"/>
</defs>
<g stroke="#457b7a" opacity=".36" stroke-dasharray="2 5">
 <ellipse cx="180" cy="80" rx="130" ry="38" transform="rotate(-12 180 80)"/>
 <ellipse cx="180" cy="80" rx="112" ry="60" transform="rotate(12 180 80)"/>
</g>
<g stroke="url(#line)" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.3">
 <path fill="#0e2c30" d="M111 60Q147 57 180 79Q214 57 249 60V120Q210 117 180 133Q152 117 111 120Z"/>
 <path fill="url(#cover)" d="M120 46Q151 46 180 68Q206 46 240 46V110Q207 110 180 129Q152 110 120 110Z"/>
 <path d="M180 68V129"/>
 <path opacity=".65" stroke-width="2" d="M133 64q16 3 32 12M133 76q16 3 32 12M133 88q11 2 21 7M227 64q-16 3-32 12M227 76q-16 3-32 12M227 88q-11 2-21 7"/>
</g>
<g fill="#78f1d1"><use href="#shine" transform="translate(186 33) scale(1.6)"/>
<use href="#shine" transform="translate(160 30) scale(.65)"/>
<use href="#shine" transform="translate(265 52) scale(.8)"/>
<use href="#shine" transform="translate(87 87) scale(.85)"/>
<circle cx="118" cy="25" r="2"/><circle cx="283" cy="94" r="2.5"/></g>
<g fill="#b3a5ff"><use href="#shine" transform="translate(215 19) scale(.64)"/>
<use href="#shine" transform="translate(93 46) scale(.55)"/>
<use href="#shine" transform="translate(261 120) scale(.65)"/></g>
</svg></div>
"""


def inline_image(markup):
    """Keep static vector artwork inside image tags for Streamlit's sanitizer."""

    def render(match):
        svg = match.group().replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ', 1)
        encoded = b64encode(svg.encode()).decode()
        return f'<img alt="" src="data:image/svg+xml;base64,{encoded}">'

    return re.sub(r"<svg .*?</svg>", render, markup, flags=re.DOTALL)


HERO = inline_image(HERO)
BRAND = inline_image(BRAND)
