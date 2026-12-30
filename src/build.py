#!/usr/bin/env python3
"""Static site builder for Blaise Baptist Church. Renders PAGES into dist/."""
import html, json, os, re, shutil
from urllib.parse import quote_plus

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
DIST = os.path.join(ROOT, "dist")

CC = "https://blaisebaptist.churchcenter.com"

# Canonical address for search engines and link previews. Every page points here,
# so Google treats blaisebaptist.netlify.app as a copy, not a second site.
SITE_URL = "https://blaisebaptist.org"
LINKS = {
    "connection_form": f"{CC}/people/forms/306668",
    "baptism_form": f"{CC}/people/forms/945693",
    "dedication_form": f"{CC}/people/forms/945729",
    "serving_form": f"{CC}/people/forms/1202575",
    "missions_form": f"{CC}/people/forms/1236262",
    "prayer_form": f"{CC}/people/forms/1351726",
    # Childcare enrollment lives in ProCare, not Church Center. Every childcare
    # call-to-action reads from this one constant.
    "childcare_registration": "https://schools.procareconnect.com/register/shining-son",
    "groups": f"{CC}/groups",
    # Church Center group directory filtered to tags Adults + Female (open-to-join groups only).
    # Men's groups all live in the Man Church group type, so its page is the full men's list (open/request-to-join only).
    "men_groups": f"{CC}/groups/man-church-small-groups?enrollment=open_signup%2Crequest_to_join&filter=enrollment",
    "women_groups": f"{CC}/groups/bible-study-small-groups?enrollment=open_signup%2Crequest_to_join&filter=enrollment%2Ctag&tag_id=2043415%2C1514712",
    "calendar": f"{CC}/calendar",
    # A new meal signup is created every week; the category page always lists the current one.
    "wednesday_meals": f"{CC}/registrations/events/category/110362",
    "give": "https://app.easytithe.com/App/Giving/blaise",
    "clubb_fund": "https://app.easytithe.com/App/Form/1f285de5-f9f1-4e97-84e0-38175d376981",
    "facebook": "https://www.facebook.com/BlaiseChurch",
    "youtube": "https://www.youtube.com/@blaisebaptistchurch",
    "youtube_streams": "https://www.youtube.com/@blaisebaptistchurch/streams",
    # The channel's uploads playlist (UC... -> UU...). Embedding it always shows the newest video:
    # the live broadcast during a service, last Sunday's service the rest of the week.
    "youtube_latest_embed": "https://www.youtube.com/embed/videoseries?list=UUKEb9j6ULL2sKGwiOt_sYzQ",
    "directions": "https://www.google.com/maps/dir/?api=1&destination=Blaise+Baptist+Church%2C+134+Blaise+Church+Rd%2C+Mocksville%2C+NC+27028",
    "map_embed": "https://www.google.com/maps?q=Blaise+Baptist+Church,+134+Blaise+Church+Rd,+Mocksville,+NC+27028&output=embed",
    "bfm": "https://bfm.sbc.net/bfm2000/",
    # RightNow Media: the church's free Bible-study video library; this invite link joins Blaise's account.
    "rightnow": "https://app.rightnowmedia.org/en/join/BlaiseBC",
}

# Campus buildings: id, name, and short description. Single source of truth for the campus map.
with open(os.path.join(SRC, "buildings.json")) as f:
    BUILDINGS = json.load(f)
BUILDINGS_BY_ID = {b["id"]: b for b in BUILDINGS}

# Where each regular ministry meets, by building id. Ministry/event pages get their "Find it on the map"
# link from here, and the campus map's panel builds each building's ministry list from the same rows.
MINISTRY_LOCATIONS = [
    # (ministry, page or None, building id, when). A page's first row is its primary building
    # (the one its "Find it on the map" link opens).
    ("Worship Service", "about.html", "family-life-center", "Sundays, 10:30 AM"),
    ("Sunday Bible Fellowship", None, "family-life-center", "Sundays, 9:30 AM"),
    ("Wednesday Meal", "index.html", "family-life-center", "Wednesdays, 5:00 PM"),
    ("Men&rsquo;s Wednesday Night Groups", "small-groups.html", "family-life-center", "Wednesdays, 6:30&ndash;7:45 PM"),
    ("Special Friends", "special-friends.html", "family-life-center", ""),
    ("Bible Fellowship", None, "sanctuary", "Sundays, 9:30 AM"),
    ("Celebrate Recovery", "celebrate-recovery.html", "educational", "Tuesdays, 6:00 PM (starts here, then moves to the Sanctuary)"),
    ("Children&rsquo;s Ministry", "children.html", "educational", "Sundays, 9:30 AM &amp; Wednesdays, 6:30&ndash;7:45 PM"),
    ("Student Ministry", "students.html", "educational", "Sundays, 9:30 AM &amp; Wednesdays, 6:30&ndash;7:45 PM"),
    ("Bible Fellowship", None, "educational", "Sundays, 9:30 AM"),
    ("Bible Fellowship", None, "classrooms", "Sundays, 9:30 AM"),
    ("Small Groups (various)", "small-groups.html", "classrooms", ""),
    ("Church Offices", "contact.html", "offices", "Weekdays"),
    ("Bible Fellowship", None, "offices", "Sundays, 9:30 AM"),
    ("Good Life Lunch", "senior-adults.html", "educational", "Third Thursday of each month, 11:00 AM (Fellowship Hall)"),
    # Secondary locations go last, after every page's primary row.
    ("Celebrate Recovery", "celebrate-recovery.html", "sanctuary", "Tuesdays, 7:00 PM (after supper in the 300 building)"),
    ("Student Bible Fellowship", "students.html", "youth-underground", "Sundays, 9:30 AM"),
    ("Student Ministry", "students.html", "youth-underground", "Wednesdays, 6:30&ndash;7:45 PM"),
    ("Women&rsquo;s Ministry", "small-groups.html", "sanctuary", "Wednesdays, 6:30&ndash;7:45 PM (starts here, then breaks out to classrooms)"),
]
for _m in MINISTRY_LOCATIONS:
    if _m[2] not in BUILDINGS_BY_ID:
        raise SystemExit(f"MINISTRY_LOCATIONS: unknown building id {_m[2]!r} for {_m[0]}")


def map_url(building_id):
    return f"/about?building={building_id}#campus-map"


def find_on_map(page):
    """"Find it on the map" link for the building this page's ministry meets in."""
    building_id = next(m[2] for m in MINISTRY_LOCATIONS if m[1] == page)
    name = BUILDINGS_BY_ID[building_id]["name"]
    return f'<a class="map-link" href="{map_url(building_id)}">Find it on the map <span class="map-link-where">({name})</span></a>'


NAV_ITEMS = [
    ("index.html", "Home"),
]

ABOUT_ITEMS = [
    ("visit.html", "Plan Your Visit"),
    ("about.html", "Who We Are"),
    ("beliefs.html", "Beliefs"),
    ("baptism.html", "Baptism"),
]

# Life-stage order. Men and Women have no pages of their own; they jump to their sections on Small Groups.
MINISTRY_ITEMS = [
    ("children.html", "Children"),
    ("students.html", "Students"),
    ("small-groups.html#men", "Men"),
    ("small-groups.html#women", "Women"),
    ("senior-adults.html", "Senior Adults"),
    ("special-friends.html", "Special Friends"),
    ("small-groups.html", "Small Groups"),
    ("celebrate-recovery.html", "Celebrate Recovery"),
    ("missions.html", "Missions"),
]

NAV_ITEMS_AFTER = [
    # Top level, not under Ministries: parents often come to the site for this alone.
    ("childcare.html", "Childcare"),
    ("events.html", "Events"),
    ("contact.html", "Contact"),
]

LOGO_NAV = '<img src="assets/logo-green.png" alt="Blaise Baptist Church" class="brand-mark">'
LOGO_FOOTER = '<img src="assets/mark-panes.png" alt="Blaise Baptist Church" class="footer-mark">'
def icon_badge(src, alt, extra_class=""):
    return f'<span class="icon-badge {extra_class}"><img src="{src}" alt="{alt}"></span>'


ICON_MEN = icon_badge("assets/icon-men.png", "Blaise Men")
ICON_WOMEN = icon_badge("assets/icon-women.png", "Blaise Women")
ICON_YOUTH = icon_badge("assets/icon-youth.png", "Blaise Youth")
ICON_CHILDREN = icon_badge("assets/icon-children.png", "Blaise Kids")
ICON_YOUTH_LG = icon_badge("assets/icon-youth.png", "Blaise Youth", "icon-badge-lg")
ICON_CHILDREN_LG = icon_badge("assets/icon-children.png", "Blaise Kids", "icon-badge-lg")


SF_ICON_PATHS = {
    "heart": '<path d="M19 14c1.5-1.5 3-3.2 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.8 0-3 .5-4.5 2-1.5-1.5-2.7-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4 3 5.5l7 7z"/>',
    "sun": '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M4.9 19.1l1.4-1.4M17.7 6.3l1.4-1.4"/>',
    "moon": '<path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/>',
    "book": '<path d="M2 4h6a4 4 0 0 1 4 4v13a3 3 0 0 0-3-3H2z"/><path d="M22 4h-6a4 4 0 0 0-4 4v13a3 3 0 0 1 3-3h7z"/>',
    "music": '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    "users": '<circle cx="9" cy="8" r="3.5"/><path d="M2 21v-1a6 6 0 0 1 6-6h2a6 6 0 0 1 6 6v1"/><path d="M16 4.5a3.5 3.5 0 0 1 0 7M22 21v-1a6 6 0 0 0-4-5.6"/>',
    "dice": '<rect x="3" y="3" width="18" height="18" rx="3"/><circle cx="8" cy="8" r="1.2"/><circle cx="16" cy="8" r="1.2"/><circle cx="12" cy="12" r="1.2"/><circle cx="8" cy="16" r="1.2"/><circle cx="16" cy="16" r="1.2"/>',
    "palette": '<path d="M12 22a10 10 0 1 1 10-10c0 3-2.5 4-4.5 4H15a2 2 0 0 0-1.5 3.3c.7.9.3 2.7-1.5 2.7z"/><circle cx="7.5" cy="11" r="1.2"/><circle cx="10.5" cy="7" r="1.2"/><circle cx="15.5" cy="7.5" r="1.2"/>',
    "sparkles": '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8zM5 2l.6 1.4L7 4l-1.4.6L5 6l-.6-1.4L3 4l1.4-.6z"/>',
    "home": '<path d="M3 11l9-8 9 8"/><path d="M5 9.5V21h14V9.5"/><path d="M10 21v-6h4v6"/>',
    "pin": '<path d="M12 22s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/>',
    "globe": '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15 15 0 0 1 0 20M12 2a15 15 0 0 0 0 20"/>',
    "hands": '<path d="M11 14l-2.5 2.5a2 2 0 0 1-2.8-2.8L10 9.4M13 10l3.6-3.6a2 2 0 0 1 2.8 2.8L13 15.6a3 3 0 0 1-4.2 0"/><path d="M2 12l4-4M22 12l-4-4"/>',
}


def sf_icon(name, pane="pane-sage", extra_class=""):
    return (f'<span class="sf-icon {pane} {extra_class}" aria-hidden="true">'
            f'<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" '
            f'stroke-linecap="round" stroke-linejoin="round">{SF_ICON_PATHS[name]}</svg></span>')


def modal_link(url, label, classes="btn btn-primary"):
    return f'<a href="{url}" target="_blank" rel="noopener" data-open-in-church-center-modal="true" class="{classes}">{label}</a>'


# The Clubb fund button and page details stop showing at this moment (end of Feb 10, 2027, Eastern).
CLUBB_FUND_ENDS = "2027-02-11T00:00:00-05:00"


def until(ends, content, after=""):
    """Show content until `ends`, then `after`. The visitor's browser checks the date, so no rebuild is needed."""
    return (f'<div data-until="{ends}">{content}</div><div hidden>{after}</div>'
            '<script>(function(){var a=document.currentScript.previousElementSibling,c=a.previousElementSibling;'
            'if(Date.now()>=Date.parse(c.dataset.until)){c.remove();a.hidden=false;}})();</script>')


def plain_link(url, label, classes="btn btn-primary"):
    # Registrations can involve payment; those pages appear to block being
    # framed (the modal hangs on an infinite spinner), so these open normally.
    return f'<a href="{url}" target="_blank" rel="noopener" class="{classes}">{label}</a>'


def nav(active):
    active_style = ' style="color:var(--forest)"'

    def link_items(pairs):
        return "\n".join(
            f'<li><a href="{href}"{active_style if href == active else ""}>{label}</a></li>'
            for href, label in pairs
        )

    def dropdown(label, pairs):
        is_active = any(href == active for href, _ in pairs)
        return f"""<li>
        <!-- Shared name= makes these an exclusive accordion: opening one
             dropdown closes the other, so their panels can't overlap. -->
        <details class="nav-dropdown" name="nav-menu">
          <summary{active_style if is_active else ""}>{label}</summary>
          <ul>
            {link_items(pairs)}
          </ul>
        </details>
      </li>"""

    return f"""
<nav class="site-nav">
  <a class="brand" href="index.html">
    {LOGO_NAV}
    <span class="brand-text"><strong>BLAISE BAPTIST</strong><span>Mocksville, NC</span></span>
  </a>
  <input type="checkbox" id="nav-toggle" class="nav-toggle-input">
  <label for="nav-toggle" class="nav-toggle" aria-label="Toggle menu">
    <span></span><span></span><span></span>
  </label>
  <label for="nav-toggle" class="nav-backdrop" aria-hidden="true"></label>
  <div class="nav-drawer">
    <label for="nav-toggle" class="nav-close" aria-label="Close menu">&times;</label>
    <ul class="nav-links">
      {link_items(NAV_ITEMS)}
      {dropdown("About", ABOUT_ITEMS)}
      {dropdown("Ministries", MINISTRY_ITEMS)}
      {link_items(NAV_ITEMS_AFTER)}
      <li>{plain_link(LINKS['give'], 'Give', 'btn btn-outline')}</li>
    </ul>
    <!-- Phone menu only: what people most often open the menu to find. -->
    <div class="nav-drawer-contact">
      <a href="tel:3367513639"><strong>Call</strong> (336) 751-3639</a>
      <a href="{LINKS['directions']}" target="_blank" rel="noopener"><strong>Directions</strong> 134 Blaise Church Rd, Mocksville</a>
      <a href="watch.html"><strong>Watch</strong> Sundays live, or catch up on past services</a>
    </div>
  </div>
</nav>
"""


FOOTER = f"""
<footer>
  <div class="wrap">
    <div>
      {LOGO_FOOTER}
      <h4>Blaise Baptist Church</h4>
      <p>Rooted in Christ &bull; Growing Together &bull; Reaching Others</p>
    </div>
    <div>
      <h4>Visit</h4>
      <ul>
        <li><a href="visit.html">Plan Your Visit</a></li>
        <li>134 Blaise Church Rd<br>Mocksville, NC 27028</li>
        <li><a href="{LINKS['directions']}" target="_blank" rel="noopener">Get Directions</a></li>
        <li><a href="tel:3367513639">(336) 751-3639</a></li>
        <li><a href="mailto:info@blaisebaptist.org">info@blaisebaptist.org</a></li>
      </ul>
    </div>
    <div>
      <h4>Connect</h4>
      <ul>
        <li><a href="events.html">Events</a></li>
        <li><a href="watch.html">Watch Online</a></li>
        <li><a href="small-groups.html">Small Groups</a></li>
        <li><a href="{LINKS['give']}" target="_blank" rel="noopener">Give</a></li>
        <li><a href="contact.html">Contact</a></li>
      </ul>
    </div>
  </div>
  <div class="footer-bottom wrap">
    <span>&copy; 2026 Blaise Baptist Church</span>
    <span><a href="{LINKS['facebook']}" target="_blank" rel="noopener">Facebook</a> &middot; <a href="{LINKS['youtube']}" target="_blank" rel="noopener">YouTube</a></span>
  </div>
</footer>
"""

PAGE_TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title} | Blaise Baptist Church</title>
<meta name="description" content="{description}">
{seo}<link rel="icon" type="image/png" sizes="32x32" href="assets/favicon-32.png">
<link rel="icon" type="image/png" sizes="192x192" href="assets/favicon-192.png">
<link rel="apple-touch-icon" href="assets/apple-touch-icon.png">
{head_extra}<link rel="preconnect" href="https://fonts.googleapis.com">
<link href="https://fonts.googleapis.com/css2?family=Josefin+Sans:ital,wght@0,300;0,400;0,600;0,700;1,400&display=swap" rel="stylesheet">
<link rel="stylesheet" href="styles.css">
<script src="https://js.churchcenter.com/modal/v1"></script>
<script src="assets/events.js" defer></script>
<script src="assets/live.js" defer></script>
<script src="assets/nav.js" defer></script>
</head>
<body>
{nav}
<main>
{content}
</main>
{footer}
</body>
</html>
"""


def page_url(path):
    return SITE_URL + "/" + ("" if path == "index.html" else path)


# Tells Google the basics about the church: name, address, phone, social profiles.
CHURCH_SCHEMA = {
    "@context": "https://schema.org",
    "@type": "Church",
    "name": "Blaise Baptist Church",
    "url": SITE_URL + "/",
    "logo": SITE_URL + "/assets/logo-green.png",
    "image": SITE_URL + "/assets/og-image.jpg",
    "telephone": "+1-336-751-3639",
    "email": "info@blaisebaptist.org",
    "address": {
        "@type": "PostalAddress",
        "streetAddress": "134 Blaise Church Rd",
        "addressLocality": "Mocksville",
        "addressRegion": "NC",
        "postalCode": "27028",
        "addressCountry": "US",
    },
    "sameAs": [LINKS["facebook"], LINKS["youtube"]],
}


def seo_tags(path, title, description):
    """Canonical link, link-preview (Open Graph) tags, and, on the home page, church details for Google."""
    full_title = "Blaise Baptist Church" if path == "index.html" else f"{title} | Blaise Baptist Church"
    url = page_url(path)
    full_title, description = html.escape(full_title), html.escape(description)
    tags = f"""<link rel="canonical" href="{url}">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Blaise Baptist Church">
<meta property="og:title" content="{full_title}">
<meta property="og:description" content="{description}">
<meta property="og:url" content="{url}">
<meta property="og:image" content="{SITE_URL}/assets/og-image.jpg">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="The Family Life Center at Blaise Baptist Church">
<meta name="twitter:card" content="summary_large_image">
"""
    if path == "index.html":
        tags += '<script type="application/ld+json">' + json.dumps(CHURCH_SCHEMA) + "</script>\n"
    return tags


def write_sitemap_and_robots():
    urls = "".join(f"  <url><loc>{page_url(path)}</loc></url>\n" for path, *_ in PAGES)
    with open(os.path.join(DIST, "sitemap.xml"), "w") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                f"{urls}</urlset>\n")
    with open(os.path.join(DIST, "robots.txt"), "w") as f:
        f.write(f"User-agent: *\nAllow: /\n\nSitemap: {SITE_URL}/sitemap.xml\n")


def render(path, title, description, content, head_extra=""):
    html = PAGE_TEMPLATE.format(
        title=title,
        description=description,
        seo=seo_tags(path, title, description) if not head_extra else "",
        head_extra=head_extra,
        nav=nav(path),
        content=content,
        footer=FOOTER,
    )
    with open(os.path.join(DIST, path), "w") as f:
        f.write(html)


def build():
    if os.path.exists(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST)
    shutil.copy(os.path.join(SRC, "styles.css"), os.path.join(DIST, "styles.css"))
    shutil.copytree(os.path.join(SRC, "assets"), os.path.join(DIST, "assets"))
    for path, title, description, content_fn in PAGES:
        render(path, title, description, content_fn())
    # Not in the nav or footer, and kept out of search.
    for path, title, description, content_fn in UNLISTED_PAGES:
        render(path, title, description, content_fn(), '<meta name="robots" content="noindex, nofollow">\n')
    write_sitemap_and_robots()
    print(f"Built {len(PAGES) + len(UNLISTED_PAGES)} pages into {DIST}")


def directions_block():
    return f"""<div class="map-block">
      <iframe class="map-embed" src="{LINKS['map_embed']}" title="Map to Blaise Baptist Church" loading="lazy" referrerpolicy="no-referrer-when-downgrade"></iframe>
      <div class="map-info">
        <h3>Blaise Baptist Church</h3>
        <p>134 Blaise Church Rd<br>Mocksville, NC 27028</p>
        <a class="btn btn-primary" href="{LINKS['directions']}" target="_blank" rel="noopener">Get Directions</a>
      </div>
    </div>"""


def campus_svg(filename, label):
    """Inline one of the campus SVGs, making every data-building shape a focusable, labelled button."""
    with open(os.path.join(SRC, filename)) as f:
        svg = re.sub(r"<!--.*?-->\s*", "", f.read(), flags=re.S)
    svg = re.sub(r'<svg class="([^"]+)"', lambda m: f'<svg class="{m.group(1)}" role="group" aria-label="{label}"', svg, count=1)

    def button(m):
        b = BUILDINGS_BY_ID.get(m.group(1))
        if not b:
            raise SystemExit(f"{filename}: unknown building id {m.group(1)!r}")
        name = html.escape(f'{b["name"]} ({b["number"]})')
        classes = " ".join(["campus-building"] + re.findall(r'class="([^"]*)"', m.group(2) or ""))
        return f'data-building="{b["id"]}" class="{classes}" tabindex="0" role="button" aria-pressed="false" aria-label="{name}"'

    return re.sub(r'data-building="([a-z-]+)"( class="[^"]*")?', button, svg)


def campus_map():
    svg = campus_svg("campus-map.svg", "Campus map. Select a building for details.")
    inset = campus_svg("underground-inset.svg", "Youth Underground, lower level of the Educational Building.")
    for b in BUILDINGS:
        if f'data-building="{b["id"]}"' not in svg:
            raise SystemExit(f"campus-map.svg has no shape for building {b['id']!r}")
    data = {
        b["id"]: {
            "name": b["name"],
            "number": b["number"],
            "description": b["description"],
            "hover": b["hover"],
            "ministries": [{"name": html.unescape(n), "url": pg, "when": html.unescape(w)} for n, pg, bid, w in MINISTRY_LOCATIONS if bid == b["id"]],
        }
        for b in BUILDINGS
    }
    data_json = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    return f"""<section id="campus-map" class="campus-section">
  <div class="wrap">
    <h2>Campus Map</h2>
    <p class="campus-intro">Select a building on the map to see its name, details, and the ministries that meet there.</p>
    <div class="campus-map">
      <div class="campus-canvas">
        {svg}
        <figure class="campus-inset" id="campus-inset" hidden>{inset}<figcaption>Lower level of the Educational Building (300)</figcaption></figure>
        <div class="campus-tip" role="tooltip" hidden></div>
      </div>
      <aside class="campus-panel" id="campus-panel" aria-labelledby="campus-panel-title" hidden>
        <button type="button" class="campus-panel-close" aria-label="Close building details">&times;</button>
        <span class="campus-panel-number"></span>
        <h3 id="campus-panel-title"></h3>
        <p class="campus-panel-desc"></p>
        <h4>Regular ministries</h4>
        <ul class="campus-panel-list"></ul>
      </aside>
    </div>
  </div>
  <script type="application/json" id="campus-data">{data_json}</script>
  <script src="assets/campus-map.js" defer></script>
</section>"""


def serve_callout(area):
    return f"""<div class="callout" style="margin-top:40px;">
      <h3>Want to serve with {area}?</h3>
      <p>We'd love to have you on the team. Let us know you're interested and we'll follow up.</p>
      {modal_link(LINKS['serving_form'], "I'm Interested in Serving")}
    </div>"""


# ---------------------------------------------------------------------------
# Page content
# ---------------------------------------------------------------------------

def home():
    return f"""
<section class="stripe stripe-home">
  <div class="wrap" style="text-align:center;">
    <h2 class="tagline"><span class="t-sage">Rooted in Christ.</span> <span class="t-teal">Growing Together.</span> <span class="t-gold">Reaching Others.</span></h2>
  </div>
</section>

<div class="hero-photo" data-live-hero data-youtube="{LINKS['youtube']}">
  <img src="assets/hero-church.webp" srcset="assets/hero-church-900.webp 900w, assets/hero-church.webp 2000w" sizes="100vw" width="2000" height="741" alt="The Blaise Baptist Church building">
</div>

{until(CLUBB_FUND_ENDS, """<section class="section-tight">
  <div class="wrap hero-actions" style="margin-top:0;">
    <a class="btn btn-primary" href="clubb-family-fund.html">Clubb Family Benevolence Fund</a>
  </div>
</section>""")}

<section class="section-tight section-soft">
  <div class="wrap">
    <h2>Sunday Mornings</h2>
  </div>
  <div class="wrap grid-2">
    <div class="schedule-row pane-teal"><span class="time">9:30 AM</span><div><strong>Bible Fellowship</strong><br>Classes for every age</div></div>
    <div class="schedule-row pane-gold"><span class="time">10:30 AM</span><div><strong>Worship Service</strong><br>Family Life Center &mdash; coffee in the lobby beforehand, also streamed live on Facebook &amp; YouTube</div></div>
  </div>
  <div class="wrap">
    <div class="hero-actions">
      <a class="btn btn-primary" href="visit.html">Plan Your Visit</a>
      <a class="btn btn-outline" href="watch.html">Watch Online</a>
    </div>
  </div>
</section>


<section class="section-tight">
  <div class="wrap">
    <h2>Wednesday Nights</h2>
  </div>
  <div class="wrap grid-2">
    <div class="schedule-row pane-teal"><span class="time">5:00 PM</span><div><strong>Wednesday Meal</strong><br>Family Life Center (600). Suggested donation $5 per person, $20 max per family.<br>{plain_link(LINKS['wednesday_meals'], "Sign Up for the Meal", "btn btn-primary btn-in-row")}</div></div>
    <div class="schedule-row pane-gold"><span class="time">6:30 PM</span><div><strong>Something for Everyone</strong><br><a href="children.html">Children</a> &middot; <a href="students.html">Students</a> &middot; <a href="small-groups.html#women">Women</a> &middot; <a href="small-groups.html#men">Men</a> &middot; <a href="special-friends.html">Special Friends</a><br>Until 7:45 PM</div></div>
  </div>
</section>

<section class="section-soft">
  <div class="wrap">
    <span class="eyebrow">Find Your Place</span>
    <h2>Something for every age</h2>
    <div class="grid-4 mc-tiles">
      <a class="ministry-card mc-kids" href="children.html">{ICON_CHILDREN}<div><h3>Children</h3><p>Birth through 5th grade, Sundays and Wednesdays</p></div></a>
      <a class="ministry-card mc-youth" href="students.html">{ICON_YOUTH}<div><h3>Students</h3><p>Grades 6&ndash;12, Sundays and Wednesdays</p></div></a>
      <div class="mc-stack">
        <a class="ministry-card mc-men mc-half" href="small-groups.html#men">{ICON_MEN}<div><h3>Men</h3><p>Small groups and events</p></div></a>
        <a class="ministry-card mc-women mc-half" href="small-groups.html#women">{ICON_WOMEN}<div><h3>Women</h3><p>Small groups and events</p></div></a>
      </div>
      <a class="ministry-card mc-seniors" href="senior-adults.html">{icon_badge("assets/mark-panes.png", "")}<div><h3>Senior Adults</h3><p>Good Life: fellowship meals, day trips, and serving together</p></div></a>
    </div>
    <p style="margin-top:24px;">Also at Blaise: <a href="special-friends.html">Special Friends</a> for adults with special needs &middot; <a href="celebrate-recovery.html">Celebrate Recovery</a> on Tuesday nights &middot; <a href="missions.html">Missions</a>, from Davie County to the world</p>
  </div>
</section>

<section>
  <div class="wrap">
    <span class="eyebrow">Upcoming</span>
    <h2>What's happening at Blaise</h2>
    <p>See the full calendar and sign up for anything below &mdash; everything's handled through Church Center.</p>
    <div class="grid-3" data-pco="home" data-limit="3">
      <div class="event-card"><h3>See what's coming up</h3><p>Our full calendar and registrations live on Church Center.</p></div>
    </div>
    <p style="margin-top:24px;"><a class="btn btn-outline" href="events.html">See All Events &amp; the Full Calendar</a></p>
  </div>
</section>

<section class="section-tight section-soft">
  <div class="wrap card" style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:16px;">
    <div>
      <h3 style="margin-bottom:4px;">Blaise Childcare</h3>
      <p style="margin:0;">Before &amp; after school care and summer day camp in a Christian environment.</p>
    </div>
    <div class="hero-actions" style="margin:0;">
      <a class="btn btn-outline" href="childcare.html">Learn More</a>
    </div>
  </div>
</section>
"""


def about():
    staff = [
        ("Rev. Ken Furches", "Senior Pastor", "ken.furches@blaisebaptist.org"),
        ("Kristen Hollars", "Children's Outreach Director", "kristen.hollars@blaisebaptist.org"),
    ]
    staff_cards = "\n".join(
        f'<div class="card"><h3>{name}</h3><p style="margin-bottom:4px;">{role}</p><a href="mailto:{email}">{email}</a></div>'
        for name, role, email in staff
    )
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">About Blaise</span>
    <h1>Who we are, and why we're here.</h1>
    <p>A church family in Mocksville and across Davie County, helping one another follow Jesus: rooted in Christ, growing together, and reaching others. We&rsquo;re a Southern Baptist church &mdash; <a href="beliefs.html">here&rsquo;s what we believe</a>.</p>
  </div>
</div>

<section>
  <div class="wrap">
    <h2>Our Staff</h2>
    <div class="grid-3">{staff_cards}</div>
    <div class="callout" style="margin-top:40px;max-width:760px;">
      <h3>Planning your first Sunday?</h3>
      <p>Service times, where to park, and what happens with your kids are all on one page.</p>
      <a class="btn btn-primary" href="visit.html">Plan Your Visit</a>
    </div>
  </div>
</section>

{campus_map()}

"""


VISIT_FAQS = [
    ("What should I wear?", "Casual and comfortable. For many that's business casual, for some a suit, for others jeans and a t-shirt. What matters most is the attitude of your heart."),
    ("What's the worship style?", "A praise team leads a mix of hymns, praise songs, and contemporary music &mdash; instrumentation varies, but the focus is always on exalting Jesus."),
    ("What Bible translation do you use?", "No single required version. Our Bible Fellowship teachers use KJV, NKJV, ESV, CSB, or NIV, whichever they prefer."),
]


def visit():
    faq_html = "\n".join(f'<details class="faq"><summary>{q}</summary><p>{a}</p></details>' for q, a in VISIT_FAQS)
    flc = map_url("family-life-center")
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Plan Your Visit</span>
    <h1>We'd love to meet you.</h1>
    <p>Here's what to expect on your first Sunday at Blaise in Mocksville &mdash; where to park, where to go, and what happens with your kids.</p>
    <div class="hero-actions">
      <a class="btn btn-primary" href="{LINKS['directions']}" target="_blank" rel="noopener">Get Directions</a>
      <a class="btn btn-outline" href="watch.html">Watch Online First</a>
    </div>
  </div>
</div>

<section class="section-tight section-soft">
  <div class="wrap">
    <h2>Sunday Mornings</h2>
  </div>
  <div class="wrap grid-2">
    <div class="schedule-row pane-teal"><span class="time">9:30 AM</span><div><strong>Bible Fellowship</strong><br>Small classes for every age, kids and students included</div></div>
    <div class="schedule-row pane-gold"><span class="time">10:30 AM</span><div><strong>Worship Service</strong><br>Family Life Center &mdash; coffee in the lobby beforehand</div></div>
  </div>
</section>

<section>
  <div class="wrap">
    <h2>When You Arrive</h2>
    <div class="grid-3">
      <div class="card"><span class="eyebrow">Step 1</span><h3>Park out front</h3><p style="margin:0;">Visitor parking is right in front of the main building, the Family Life Center (600). <a href="{flc}">See it on the campus map</a>.</p></div>
      <div class="card"><span class="eyebrow">Step 2</span><h3>Come into the lobby</h3><p style="margin:0;">Greeters will meet you at the door and welcome you into the lobby. Grab a cup of coffee before worship.</p></div>
      <div class="card"><span class="eyebrow">Step 3</span><h3>Check in your kids</h3><p style="margin:0;">Children's check-in is just inside the lobby. A volunteer will help get your kids where they need to be.</p></div>
    </div>
  </div>
</section>

<section class="section-soft">
  <div class="wrap wrap-narrow">
    <h2>For Your Kids</h2>
    <div class="schedule-row"><span class="time">Nursery</span><div><strong>Birth&ndash;age 3</strong><br>During Bible Fellowship and the Worship Service</div></div>
    <div class="schedule-row"><span class="time">Children</span><div><strong>Pre-K&ndash;5th grade</strong><br>Bible Fellowship classes at 9:30 AM, plus Children's Church for Pre-K (age 4) through 1st grade during the Worship Service</div></div>
    <div class="schedule-row"><span class="time">Students</span><div><strong>Grades 6&ndash;12</strong><br>Student Bible Fellowship at 9:30 AM</div></div>
    <p style="margin-top:24px;"><a class="btn btn-outline" href="children.html">More About Children</a> <a class="btn btn-outline" href="students.html">More About Students</a></p>
  </div>
</section>

<section>
  <div class="wrap wrap-narrow">
    <h2>Common Questions</h2>
    <div class="faq-list">{faq_html}</div>
  </div>
</section>

<section class="section-soft">
  <div class="wrap">
    <h2>Getting Here</h2>
    {directions_block()}
  </div>
</section>

<section>
  <div class="wrap">
    <div class="callout">
      <h3>Let us know you're coming</h3>
      <p>Fill out our Connection Form and we'll be looking for you. Questions before Sunday? Call the church office at <a href="tel:3367513639">(336) 751-3639</a>.</p>
      {modal_link(LINKS['connection_form'], 'Fill Out the Connection Form')}
    </div>
  </div>
</section>
"""


def watch():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Watch Online</span>
    <h1>Worship with us from anywhere.</h1>
    <p>Sunday worship streams live at 10:30 AM. Can&rsquo;t make it, or want to hear a message again? Every service is posted afterward.</p>
    <div class="hero-actions">
      <a class="btn btn-primary" href="{LINKS['youtube']}" target="_blank" rel="noopener">Open on YouTube</a>
      <a class="btn btn-outline" href="{LINKS['facebook']}" target="_blank" rel="noopener">Watch on Facebook</a>
    </div>
  </div>
</div>

<section>
  <div class="wrap">
    <h2>Latest Service</h2>
    <p>During Sunday worship this shows the live stream. The rest of the week it&rsquo;s last Sunday&rsquo;s full service. Use the timeline under the video to skip ahead to the message.</p>
    <div class="video-frame">
      <iframe src="{LINKS['youtube_latest_embed']}" title="Latest Blaise Baptist Church service" loading="lazy" allow="encrypted-media; picture-in-picture" referrerpolicy="strict-origin-when-cross-origin" allowfullscreen></iframe>
    </div>
    <p style="margin-top:24px;"><a class="btn btn-outline" href="{LINKS['youtube_streams']}" target="_blank" rel="noopener">See All Past Services</a></p>
  </div>
</section>

<section class="section-soft">
  <div class="wrap">
    <h2>Keep Growing During the Week</h2>
    <p>Blaise members and friends get free access to RightNow Media, a streaming library of thousands of Bible studies and videos for adults, students, and kids. Watch on your phone, computer, or TV.</p>
    <p><a class="btn btn-primary" href="{LINKS['rightnow']}" target="_blank" rel="noopener">Get Free Access to RightNow Media</a></p>
    <div class="callout" style="margin-top:40px;">
      <h3>We&rsquo;d love to see you in person</h3>
      <p>Bible Fellowship classes at 9:30 AM, worship at 10:30 AM in the Family Life Center, 134 Blaise Church Rd, Mocksville.</p>
      <a class="btn btn-primary" href="visit.html">Plan Your Visit</a>
    </div>
  </div>
</section>
"""


def ministry_upcoming(category, heading):
    """Upcoming sign-ups and events in one Church Center category (hidden when there are none)."""
    return (
        '<section data-reveal hidden>\n  <div class="wrap">\n'
        f'    <h2>{heading}</h2>\n'
        f'    <div class="grid-2" data-pco="category" data-category="{category}" data-show-description></div>\n'
        '  </div>\n</section>'
    )


def ministry_block(anchor, heading, blurb, link_url, link_label, category):
    """A permanent, jump-linkable block for one ministry on Small Groups: copy, a link into Church
    Center's groups, and an events list that only appears when something is tagged to it."""
    return (
        f'<section id="{anchor}" class="jump-target">\n  <div class="wrap">\n'
        f'    <h2>{heading}</h2>\n'
        f'    <p>{blurb}</p>\n'
        f'    <p><a class="btn btn-primary" href="{link_url.replace("&", "&amp;")}" target="_blank" rel="noopener">{link_label}</a></p>\n'
        '    <div data-reveal hidden style="margin-top:32px;">\n'
        '      <h3>Coming Up</h3>\n'
        f'      <div class="grid-2" data-pco="category" data-category="{category}" data-show-description></div>\n'
        '    </div>\n  </div>\n</section>'
    )


def students():
    return f"""
<div class="page-hero" style="background:var(--youth);">
  <div class="wrap hero-icon-row">
    {ICON_YOUTH_LG}
    <div>
      <span class="eyebrow" style="color:#fff;">Grades 6&ndash;12</span>
      <h1 style="color:#fff;">Students</h1>
      <p style="color:#fff;">Built for the real terrain of the teen years &mdash; a community that challenges students to keep climbing toward Christ.</p>
    </div>
  </div>
</div>
<section>
  <div class="wrap wrap-narrow">
    <p>Our student ministry, Blaise Youth, is for middle and high schoolers &mdash; 6th grade through seniors. We're focused on growing into vibrant, enthusiastic followers of Jesus Christ &mdash; studying the Bible, praying for each other, ministering to people, playing games, and joining church-wide mission trips all over the world.</p>
    <div class="schedule-row"><span class="time">Sundays</span><div><strong>Bible Fellowship</strong><br>9:30 AM</div></div>
    <div class="schedule-row"><span class="time">Wednesdays</span><div><strong>Student Night</strong><br>6:30&ndash;7:45 PM</div></div>
    {find_on_map("students.html")}
    {serve_callout("Blaise Youth")}
  </div>
</section>
{ministry_upcoming("Youth Ministry", "Coming Up for Students")}
"""


def children():
    return f"""
<div class="page-hero" style="background:var(--kids);">
  <div class="wrap hero-icon-row">
    {ICON_CHILDREN_LG}
    <div>
      <span class="eyebrow" style="color:#fff;">Birth &ndash; 5th Grade</span>
      <h1 style="color:#fff;">Children</h1>
      <p style="color:#fff;">Blaise Kids is a safe, joyful place where children are rooted in faith from the earliest age.</p>
    </div>
  </div>
</div>
<section>
  <div class="wrap wrap-narrow">
    <h2>Sundays</h2>
    <div class="schedule-row"><span class="time">9:30 AM</span><div><strong>Bible Fellowship Classes</strong><br>Nursery (birth&ndash;age 3) &middot; Pre-K&ndash;2nd Grade &middot; 3rd&ndash;5th Grade</div></div>
    <div class="schedule-row pane-gold"><span class="time">10:30 AM</span><div><strong>Worship Service</strong><br>Nursery, plus Children's Church for Pre-K (age 4) through 1st grade</div></div>
    <h2 style="margin-top:40px;">Wednesdays, 6:30&ndash;7:45 PM</h2>
    <div class="schedule-row"><span class="time">Mission Friends</span><div>Age 3 (potty trained) through Kindergarten</div></div>
    <div class="schedule-row"><span class="time">Mission Journey</span><div>1st&ndash;5th grade</div></div>
    {find_on_map("children.html")}
    <div class="callout" style="margin-top:32px;">
      <h3>Celebrating a Parent/Child Dedication?</h3>
      <p>Child Dedication is a chance to publicly give thanks for your child and commit, with the congregation, to raise them in the Lord.</p>
      {modal_link(LINKS['dedication_form'], "I'm Interested")}
    </div>
    {serve_callout("Blaise Kids")}
  </div>
</section>
{ministry_upcoming("Children's Ministry", "Coming Up for Kids")}
"""


def senior_adults():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Senior Adults</span>
    <h1>Good Life</h1>
    <p>Growing in faith &middot; Building friendships &middot; Sharing God's love</p>
  </div>
</div>
<section>
  <div class="wrap wrap-narrow">
    <p>Good Life is a special time for senior adults in Mocksville and across Davie County to come together for Christian fellowship, friendship, fun, and encouragement. We believe life is better when we share it with others, and we love creating opportunities to laugh together, make new friends, grow in our faith, and serve our community.</p>
    <p>Throughout the year, we enjoy a variety of activities and gatherings, including fellowship meals, special celebrations, day trips and outings, and opportunities to serve others in Jesus' name.</p>
    <p>But Good Life is about more than activities. It's about people &mdash; caring for one another, encouraging one another, and enjoying the blessings God gives us each day.</p>
    <h2 style="margin-top:32px;">When We Meet</h2>
    <div class="schedule-row pane-gold"><span class="time">11:00 AM</span><div><strong>Good Life Lunch</strong><br>Third Thursday of each month &middot; Fellowship Hall, Educational Building (300)</div></div>
    <p>{find_on_map("senior-adults.html")}</p>
    <div class="callout" style="margin-top:32px;">
      <h3>Come Join Us!</h3>
      <p>Everyone is welcome &mdash; bring a friend. For this month's date or any questions, call the church office at <a href="tel:3367513639">(336) 751-3639</a>.</p>
      <a class="btn btn-primary" href="tel:3367513639">Call (336) 751-3639</a>
      <a class="btn btn-outline" href="{LINKS['calendar']}" target="_blank" rel="noopener">Open the Calendar</a>
    </div>
  </div>
</section>
{ministry_upcoming("Senior Adults / Good Life", "Coming Up for Good Life")}
"""


def special_friends():
    return f"""
<div class="page-hero">
  <div class="wrap hero-icon-row">
    {sf_icon("heart", "pane-gold", "sf-icon-hero")}
    <div>
      <span class="eyebrow">Adults with Special Needs</span>
      <h1>Special Friends</h1>
      <p>Every one of God's children is &ldquo;fearfully and wonderfully made.&rdquo; Our Special Friends ministry welcomes adults with physical and intellectual disabilities to worship, learn, and belong.</p>
    </div>
  </div>
</div>
<section>
  <div class="wrap wrap-narrow">
    <p>Blaise's Special Friends Ministry is open to special needs adults here in Mocksville and across Davie County. There's a place for you on Sunday mornings and again on Wednesday nights. Our friends come from Impact of the Piedmont Agency, from group homes, and from their own families' homes.</p>
    <h2 style="margin-top:32px;">When We Meet</h2>
    <div class="schedule-row pane-gold">{sf_icon("sun", "pane-gold")}<span class="time">Sundays</span><div><strong>Special Friends Class</strong><br>9:30 AM &middot; 100 Building</div></div>
    <div class="schedule-row pane-blue">{sf_icon("moon", "pane-blue")}<span class="time">Wednesdays</span><div><strong>Special Friends Night</strong><br>6:30 PM &middot; 600 Building, Family Life Center</div></div>
    {find_on_map("special-friends.html")}
  </div>
</section>
{ministry_upcoming("Special Friends", "Coming Up for Special Friends")}
<section class="section-soft">
  <div class="wrap">
    <h2>What Wednesday Nights Look Like</h2>
    <p>Our Wednesday program is full and varied, so there's always something to enjoy. Plenty of Blaise volunteers join us every week, so each Special Friend has a companion beside them and a great experience.</p>
    <div class="grid-3 sf-tiles">
      <div class="card sf-tile match-accent">{sf_icon("book", "pane-sage")}<h3>Bible Lessons</h3></div>
      <div class="card sf-tile match-accent">{sf_icon("music", "pane-gold")}<h3>Music</h3></div>
      <div class="card sf-tile match-accent">{sf_icon("users", "pane-blue")}<h3>Small Group Activities</h3></div>
      <div class="card sf-tile match-accent">{sf_icon("dice", "pane-mauve")}<h3>Games</h3></div>
      <div class="card sf-tile match-accent">{sf_icon("palette", "pane-teal")}<h3>Crafts</h3></div>
      <div class="card sf-tile match-accent">{sf_icon("sparkles", "pane-gold")}<h3>Seasonal &amp; Holiday Events</h3></div>
    </div>
  </div>
</section>
<section>
  <div class="wrap wrap-narrow">
    {serve_callout("Special Friends")}
  </div>
</section>
"""


def small_groups():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Get Connected</span>
    <h1>Small Groups</h1>
    <p>Getting involved in a community of believers at Blaise is easy &mdash; there's a group for every season of life.</p>
  </div>
</div>
<section>
  <div class="wrap">
    <div class="grid-4">
      <a class="ministry-card mc-women" href="#women">{ICON_WOMEN}<h3>Women</h3><p>Bible studies &amp; ministry teams</p></a>
      <a class="ministry-card mc-men" href="#men">{ICON_MEN}<h3>Men</h3><p>Man Church &amp; discipleship groups</p></a>
      <div class="ministry-card mc-youth">{ICON_YOUTH}<h3>Students</h3><p>Wednesday nights, 6:30&ndash;7:45 PM</p></div>
      <div class="ministry-card mc-kids">{ICON_CHILDREN}<h3>Families</h3><p>Parents of Youth &amp; more</p></div>
    </div>
    <div class="callout" style="margin-top:32px;">
      <h3>See every group &amp; find one that fits</h3>
      <p>Our full group directory &mdash; men's, women's, college &amp; young adult, Bible studies, and ministry teams &mdash; lives on Church Center.</p>
      <a class="btn btn-primary" href="{LINKS['groups']}" target="_blank" rel="noopener">Browse All Groups</a>
    </div>
    <div class="callout" style="margin-top:24px;">
      <h3>Interested in leading a group?</h3>
      <p>Let us know &mdash; at your home or on the Blaise campus.</p>
      {modal_link(LINKS['serving_form'], "I'm Interested in Leading")}
    </div>
  </div>
</section>
{ministry_block("women", "Women's Ministry", "Women's Bible studies and ministry teams gather Wednesday nights, 6:30&ndash;7:45 PM. Everyone starts in the Sanctuary, then breaks out to classrooms.", LINKS['women_groups'], "Browse Women's Groups", "Women's Ministry")}
{ministry_block("men", "Men's Ministry", "Our Man Church small groups help men pursue a masculinity centered in Christ rather than a shifting culture. These weekly gatherings give men a place to grow together, rooting their identity in the new life made possible through faith in Jesus. Men's Wednesday night groups meet 6:30&ndash;7:45 PM in the Family Life Center.", LINKS['men_groups'], "Browse Man Church Groups", "Men's Ministry")}
"""


def childcare():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Before &amp; After School Care &amp; Summer Day Camp</span>
    <h1>Blaise Childcare</h1>
    <p>Safe, dependable care for grades K&ndash;8 in a Christian environment &mdash; during the school year and all summer long.</p>
    <div class="hero-actions">
      {plain_link(LINKS['childcare_registration'], "Enroll Your Child")}
      <a class="btn btn-outline" href="tel:3366958937">Call 336-695-8937</a>
    </div>
  </div>
</div>
<section>
  <div class="wrap grid-2">
    <div class="card">
      <h3>Before &amp; After School Care</h3>
      <p>Grades K&ndash;8 during the school year. Safe, reliable transportation from multiple schools, quality counselors, homework help, and activities in a biblical, value-based environment.</p>
    </div>
    <div class="card">
      <h3>Summer Day Camp</h3>
      <p>Rising kindergarten through completed 8th grade. Bible lessons, worship, swimming, sports, crafts, and field trips &mdash; with the older grades grouped separately so camp fits middle schoolers too.</p>
    </div>
  </div>
  <div class="wrap" style="margin-top:32px;">
    <div class="callout">
      <h3>Questions or pricing?</h3>
      <p>Director Kristen Hollars is happy to help. Email <a href="mailto:childcare@blaisebaptist.org">childcare@blaisebaptist.org</a> or call <a href="tel:3366958937">336-695-8937</a>.</p>
    </div>
  </div>
</section>
"""


def celebrate_recovery():
    return f"""
<div class="page-hero">
  <div class="wrap hero-split">
    <div>
      <span class="eyebrow">Hurts, Habits &amp; Hang-Ups</span>
      <h1>Celebrate Recovery</h1>
      <p>If you have a desire to see broken people transformed by the power of Christ, come check out CR &mdash; a biblical and balanced program that helps us overcome our hurts, hang-ups, and habits.</p>
    </div>
    <img src="assets/celebrate-recovery-logo.svg" alt="Celebrate Recovery" class="page-hero-logo">
  </div>
</div>
<section>
  <div class="wrap wrap-narrow">
    <p>The principles of CR are based on the actual words of Jesus rather than psychological theory. Celebrate Recovery began at Saddleback Church in California in 1991 and is now part of thousands of churches around the world.</p>
    <p style="font-style:italic;color:var(--sage);">"But we will give ourselves continually to prayer, and to the ministry of the word." &mdash; Acts 6:4</p>
    <h2 style="margin-top:32px;">Tuesdays</h2>
    <div class="schedule-row"><span class="time">6:00 PM</span><div>Supper (suggested $3 donation)</div></div>
    <div class="schedule-row"><span class="time">7:00 PM</span><div>Worship / Large Group (personal testimony, music)</div></div>
    <div class="schedule-row"><span class="time">8:00 PM</span><div>Open Share Small Groups &mdash; Men's Addictions, Women's Addictions, Men's A&ndash;Z, Women's A&ndash;Z</div></div>
    <div class="schedule-row"><span class="time">9:00 PM</span><div>Solid Rock Cafe &mdash; coffee, desserts, fellowship, mentoring</div></div>
    {find_on_map("celebrate-recovery.html")}
    {serve_callout("Celebrate Recovery")}
  </div>
</section>
"""


def missions():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Local &amp; Global</span>
    <h1>Missions</h1>
    <p>Blaise shares the Gospel and serves people right here in Davie County, across the country, and around the world.</p>
  </div>
</div>
<section>
  <div class="wrap">
    <h2>How We&rsquo;re Involved</h2>
    <p>Blaise partners with missionaries serving throughout the world, and there&rsquo;s always a way to get involved &mdash; from handyman projects here at home to trips abroad.</p>
    <div class="grid-3" style="margin-top:28px;">
      <div class="card sf-tile match-accent">{sf_icon("home", "pane-sage")}<h3>Local</h3><p style="margin:0;">Serving neighbors in Mocksville and across Davie County, including handyman and repair projects for people who need a hand.</p></div>
      <div class="card sf-tile match-accent">{sf_icon("pin", "pane-teal")}<h3>Domestic</h3><p style="margin:0;">Mission trips and service projects in other communities across North Carolina and the U.S.</p></div>
      <div class="card sf-tile match-accent">{sf_icon("globe", "pane-gold")}<h3>International</h3><p style="margin:0;">Supporting the missionaries we partner with around the world, and joining them on trips abroad.</p></div>
    </div>
  </div>
</section>
{ministry_upcoming("Missions", "Upcoming Missions")}
<section>
  <div class="wrap">
    <div class="callout">
      <h3>Want to be part of it?</h3>
      <p>Whether it's local outreach or an international trip, let us know you're interested and we'll follow up.</p>
      {modal_link(LINKS['missions_form'], "I'm Interested in Missions")}
    </div>
  </div>
</section>
"""


def events():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Stay in the Loop</span>
    <h1>Events &amp; Calendar</h1>
    <p>Everything happening at Blaise lives on our Church Center calendar &mdash; browse it, subscribe, and register right there.</p>
    <a class="btn btn-primary" href="{LINKS['calendar']}" target="_blank" rel="noopener">Open the Full Calendar</a>
  </div>
</div>
<section>
  <div class="wrap">
    <h2>Open for Registration</h2>
    <div class="grid-2" data-pco="signups" data-empty="Nothing is open for registration right now &mdash; check back soon.">
      <div class="event-card"><h3>Registrations</h3><p>See everything open for sign-up on Church Center.</p><a class="btn btn-primary" href="{CC}/registrations" target="_blank" rel="noopener">View Registrations</a></div>
    </div>
    <h2 style="margin-top:48px;">Coming Up</h2>
    <div class="grid-3" data-pco="events" data-empty="No upcoming events posted yet.">
      <div class="event-card"><h3>Full calendar</h3><p>Browse every upcoming event on Church Center.</p><a class="btn btn-primary" href="{LINKS['calendar']}" target="_blank" rel="noopener">Open the Calendar</a></div>
    </div>

  </div>
</section>
"""


def contact():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">We'd Love to Hear From You</span>
    <h1>Contact Us</h1>
    <p>Call, email, or stop by &mdash; we&rsquo;re at 134 Blaise Church Rd in Mocksville.</p>
  </div>
</div>
<section>
  <div class="wrap grid-2">
    <div class="card">
      <h3>Have a question?</h3>
      <p>Call or email the church office and we'll get back to you.</p>
      <p><a href="tel:3367513639">(336) 751-3639</a><br><a href="mailto:info@blaisebaptist.org">info@blaisebaptist.org</a></p>
      <p>134 Blaise Church Rd<br>Mocksville, NC 27028</p>
      <p>{find_on_map("contact.html")}</p>
      <a class="btn btn-outline" href="{LINKS['directions']}" target="_blank" rel="noopener">Get Directions</a>
    </div>
    <div class="callout">
      <h3>Ready to get plugged in?</h3>
      <p>New to Blaise or looking for your place here? Fill out our Connection Form and we'll help you get connected.</p>
      {modal_link(LINKS['connection_form'], 'Fill Out the Connection Form')}
      <p style="margin-top:20px;">Need prayer? Our church family would be honored to pray for you.</p>
      {modal_link(LINKS['prayer_form'], 'Submit a Prayer Request', "btn btn-outline")}
      <p style="margin-top:20px;">Interested in Baptism?</p>
      {modal_link(LINKS['baptism_form'], "I'm Interested in Baptism", "btn btn-outline")}
    </div>
  </div>
</section>
"""


def scripture_links(refs):
    """Link each reference in a "Book 1:2; 3:4; Other 5" list to Bible Gateway (NIV).
    A segment with no book name (e.g. "4:24") continues the previous book."""
    links, book = [], ""
    for seg in refs.split("; "):
        m = re.match(r"((?:I{1,3} )?[A-Z][a-z]+) (.+)", seg)
        if m:
            book, verses = m.groups()
        else:
            verses = seg
        search_book = re.sub(r"^(I{1,3}) ", lambda n: f"{len(n.group(1))} ", book)
        search = f"{search_book} {verses}".replace("&ndash;", "-").replace(" ", "")
        search = re.sub(r"(\d)[ab]\b", r"\1", search)  # "47a" -> "47"
        search = re.sub(r"^(\d?)([A-Za-z]+)", r"\1 \2 ", search).strip()
        url = f"https://www.biblegateway.com/passage/?search={quote_plus(search)}&version=NIV"
        links.append(f'<a href="{url}" target="_blank" rel="noopener">{seg}</a>')
    return "; ".join(links)


def beliefs():
    statements = [
        ("the Bible is the verbally and plenarily inspired Word of God, inerrant in its original manuscripts. The Bible is our supreme and final authority in faith and life.", "II Timothy 3:16; II Peter 1:20, 21"),
        ("in one God, eternally existing in three persons; Father, Son, and Holy Spirit.", "Genesis 1:1, 26; Matthew 28:19; John 1:1, 3; 4:24; Acts 5:3, 4; Romans 1:20; Ephesians 4:5, 6; II Corinthians 13:14"),
        ("that Jesus Christ was conceived by the Holy Spirit, and born of the Virgin Mary, and is true God and true man.", "Matthew 1:18&ndash;25; Luke 1:26&ndash;38; Romans 9:5; Titus 2:13"),
        ("that man was created in the image of God, that he sinned and thereby incurred not only physical death but also that spiritual death which is separation from God, and that all human beings are born with a sinful nature, and become guilty sinners in thought, word, and deed.", "Genesis 1:26, 27; 3:1&ndash;24; Romans 3:25; 5:12&ndash;18; I John 1:8"),
        ("that the Lord Jesus died for our sins according to the scriptures as a representative and substitutionary sacrifice; that He rose victorious from the grave on the third day; and that all who believe in Him are justified on the ground of His shed blood.", "Isaiah 53; Matthew 20:28; John 3:16; Romans 3:24&ndash;26; 5:1; I Corinthians 15:3; II Corinthians 5:21; Ephesians 1:7; I John 2:2; Matthew 28:6; Romans 10:9; I Corinthians 15:14"),
        ("in the personal and imminent return of our Lord Jesus Christ.", "Acts 1:11; I Thessalonians 4:16, 17"),
        ("that all who come by grace through faith to accept the Lord Jesus Christ are born again of the Holy Spirit and thereby become children of God.", "John 3:3, 5; 1:12, 13; James 1:18; I Peter 1:23; Ephesians 2:8, 9"),
        ("in the bodily resurrection of the just and the unjust, the everlasting joy of the saved and the everlasting conscious punishment of the lost.", "John 5:28&ndash;29; I Corinthians 15; II Corinthians 5:10; Matthew 25:31&ndash;46; Revelation 20:4&ndash;6, 11&ndash;15"),
        ("that all Christians are baptized by the Holy Spirit when they are born again. We believe that water baptism by immersion is the biblical testimony of the professed believer in the name of the Father, Son, and Holy Spirit.", "Acts 2:38&ndash;41, 47; Matthew 28:18&ndash;20; Acts 8:36&ndash;40; 10:47; 18:8; Romans 6:3, 4; I Corinthians 12:13"),
        ("that those who partake of the Lord&rsquo;s Supper should be born-again believers, walking in fellowship with the Lord Jesus Christ.", "Acts 2:42&ndash;46; I Corinthians 11:23&ndash;29"),
        ("that as Christians we are to meet together regularly for worship, ordinances, and the encouragement of each other.", "Hebrews 10:24, 25; Acts 2:42, 46, 47a"),
    ]
    items = "\n".join(
        f'<li><p><strong>We believe</strong> {text}</p><span class="refs">{scripture_links(refs)}</span></li>'
        for text, refs in statements
    )
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">About Blaise</span>
    <h1>Beliefs &amp; Core Values</h1>
    <p>We are an autonomous Southern Baptist church, and our beliefs align with the Baptist Faith and Message.</p>
  </div>
</div>
<section>
  <div class="wrap">
    <h2>Our Core Values</h2>
    <div class="grid-3">
      <div class="card value-card pane-sage"><h3>Rooted in Christ</h3><p style="margin:0;">Everything starts with Jesus and His Word.</p></div>
      <div class="card value-card pane-teal"><h3>Growing Together</h3><p style="margin:0;">Following Jesus is a community endeavor, not a solo project.</p></div>
      <div class="card value-card pane-gold"><h3>Reaching Others</h3><p style="margin:0;">From Davie County to the nations, we share the Gospel.</p></div>
    </div>
  </div>
</section>
<section class="section-soft">
  <div class="wrap wrap-narrow">
    <h2>What We Believe</h2>
    <ol class="beliefs">
      {items}
    </ol>
    <p style="margin-top:32px;">Want to go deeper? Read the full statement of faith Southern Baptists share.</p>
    <a class="btn btn-outline" href="{LINKS['bfm']}" target="_blank" rel="noopener">The Baptist Faith &amp; Message</a>
  </div>
</section>
"""


def baptism():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Next Steps</span>
    <h1>Baptism</h1>
    <p>A public profession of faith in Jesus Christ, and an outward expression of the inward change He has made in us.</p>
  </div>
</div>
<section>
  <div class="wrap grid-2">
    <div>
      <p>Here at Blaise Baptist Church we understand baptism to be a public profession of our faith in Jesus Christ and outward expression of the inward change that Christ has made in us.</p>
      <p>Baptism by immersion is a one-time act of obedient identification with Jesus as Lord. It serves as an outward sign of our conscious confession of repentance and faith.</p>
    </div>
    <div class="callout">
      <h3>Ready to take the next step?</h3>
      <p>Fill out the baptism form and one of our pastors will follow up with you very soon.</p>
      {modal_link(LINKS['baptism_form'], "I'm Interested in Baptism")}
    </div>
  </div>
</section>
"""


def classifieds():
    openings = [
        ("Part-Time Church Admin", "Administrative &amp; Communications Assistant, about 25 hours per week.", "assets/jobs/part-time-church-admin.pdf"),
        ("Part-Time Church Bookkeeper", "Financial record-keeping and support for the church office.", "assets/jobs/part-time-church-bookkeeper.pdf"),
    ]
    cards = "\n".join(
        f'<div class="card"><h3>{title}</h3><p>{blurb}</p><a class="btn btn-primary" href="{pdf}" target="_blank" rel="noopener">Job Description (PDF)</a></div>'
        for title, blurb, pdf in openings
    )
    return f"""
<div class="page-hero">
  <div class="wrap">
    <span class="eyebrow">Join Our Team</span>
    <h1>Open Positions</h1>
    <p>Please find the job description below for each available position. If you're interested, download the document and follow the instructions to submit your application. We look forward to hearing from you!</p>
  </div>
</div>
<section>
  <div class="wrap grid-2">
    {cards}
  </div>
</section>
"""


def clubb_family_fund():
    return f"""
<div class="page-hero">
  <div class="wrap">
    <h1>Benevolence Fund for the Clubb Family</h1>
  </div>
</div>
<section>
  <div class="wrap wrap-narrow">
{until(CLUBB_FUND_ENDS, f"""
    <p>Blaise Baptist is receiving financial donations on behalf of Chris and Leah Clubb&rsquo;s sons through the link below. These funds will eventually be transferred into a trust being established for the boys.</p>
    <p>For those wishing to give by cash or check, please make checks payable to Blaise Baptist Church and designate to the Clubb Family Benevolence Fund.</p>
    <p>At this time, the Clubb family&rsquo;s immediate needs are provided for, and these donations will be set aside for the boys&rsquo; future needs.</p>
    <p style="margin-top:24px;">{plain_link(LINKS['clubb_fund'], "Give to the Clubb Family Fund")}</p>
""", """<p>This page is no longer active. For questions about the fund, call the church office at <a href="tel:3367513639">(336) 751-3639</a>.</p>""")}
  </div>
</section>
"""


PAGES = [
    ("index.html", "Home", "A place to belong. A faith worth living. Blaise Baptist Church, Mocksville, NC.", home),
    ("visit.html", "Plan Your Visit", "What to expect on your first Sunday at Blaise Baptist Church in Mocksville, NC: service times, parking, kids check-in, and directions.", visit),
    ("watch.html", "Watch Online", "Watch Blaise Baptist Church worship live on Sundays at 10:30 AM, or catch up on past services.", watch),
    ("about.html", "About", "Staff, service times, and a campus map for Blaise Baptist Church.", about),
    ("beliefs.html", "Beliefs & Core Values", "What Blaise Baptist Church believes.", beliefs),
    ("baptism.html", "Baptism", "Baptism at Blaise Baptist Church.", baptism),
    ("students.html", "Students", "Student ministry for grades 6-12 at Blaise Baptist Church in Mocksville, NC.", students),
    ("children.html", "Children", "Children's ministry for birth through 5th grade at Blaise Baptist Church in Mocksville, NC.", children),
    ("senior-adults.html", "Senior Adults", "Good Life, the senior adult ministry at Blaise Baptist Church.", senior_adults),
    ("special-friends.html", "Special Friends", "Special Friends ministry at Blaise Baptist Church.", special_friends),
    ("small-groups.html", "Small Groups", "Find a small group at Blaise Baptist Church.", small_groups),
    ("childcare.html", "Childcare", "Before and after school care and summer day camp for grades K-8 at Blaise Baptist Church in Mocksville, NC.", childcare),
    ("celebrate-recovery.html", "Celebrate Recovery", "A biblical recovery program for hurts, habits, and hang-ups.", celebrate_recovery),
    ("missions.html", "Missions", "Local and global missions at Blaise Baptist Church.", missions),
    ("events.html", "Events", "Upcoming events and the full Blaise Baptist Church calendar.", events),
    ("contact.html", "Contact", "Get in touch with Blaise Baptist Church.", contact),
]

UNLISTED_PAGES = [
    ("classifieds.html", "Open Positions", "Job openings at Blaise Baptist Church.", classifieds),
    # Linked from the homepage until CLUBB_FUND_ENDS.
    ("clubb-family-fund.html", "Clubb Family Benevolence Fund", "Give to the Clubb Family Benevolence Fund through Blaise Baptist Church.", clubb_family_fund),
]

if __name__ == "__main__":
    build()
