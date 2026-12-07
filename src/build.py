#!/usr/bin/env python3
"""Build the public RailRoad Empire wiki as a static site for GitHub Pages.

A read-only reference built from the game client's own config: story tasks with their
dependency graph, factories and their recipes and slot upgrades, mines, the warehouse and
repair stations, and a level calculator. No server, no database, no accounts — plain HTML,
CSS, images and a little JavaScript for the filters and the calculator. All links are
relative, so the site works under any path (a project page `user.github.io/<repo>/`, a
user page or a custom domain).

Everything it needs is vendored under `lib/` (the data layer and a snapshot of the game
config), so this folder is self-contained and builds on its own.

The site is built in every language the game ships (17): the default (English) at the
site root, each other language under /<code>/ (e.g. /de/, /ru/). Game text comes from the
client's own localisation table; the wiki's own interface strings are translated through
lib/web/locales/<lang>.json. A language switcher links the same page across languages.

usage:  build.py [out-dir]        (default: ../site; GitHub Pages publishes it via Actions)
"""
import html
import json
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))   # src/
REPO = os.path.dirname(HERE)                          # repository root
LIB = os.path.join(HERE, "lib")          # vendored data layer + game-config snapshot
WEB = os.path.join(LIB, "web")
sys.path.insert(0, LIB)

import jinja2  # noqa: E402

from web import i18n  # noqa: E402

i18n.activate("en")
from web import buildings, tasks, task_graph  # noqa: E402

# image folders copied from lib/web/static/ into the site's img/
IMG_FOLDERS = ("resources", "factories", "mines", "persons")
MINUTE, HOUR, DAY = 60, 3600, 86400


# template filters

def num(n):
    return f"{int(n):,}".replace(",", " ") if n is not None else ""


def dur(seconds):
    if seconds is None or seconds < 0:
        return ""
    days, hours, minutes = seconds // DAY, seconds % DAY // HOUR, seconds % HOUR // MINUTE
    if days:
        return f"{days}d {hours}h"
    return f"{hours}h {minutes}m" if hours else f"{minutes}m"


def imgpath(static_path):
    """'/static/resources/x.png' -> 'resources/x.png' (served under the site's img/)."""
    if not static_path:
        return None
    return static_path.split("/static/", 1)[-1]


def client_version():
    try:
        with open(os.path.join(WEB, "GAME_VERSION"), encoding="utf-8") as f:
            return f.read().strip() or None
    except OSError:
        return None


def env():
    e = jinja2.Environment(
        loader=jinja2.FileSystemLoader(os.path.join(HERE, "templates")),
        autoescape=True, trim_blocks=True, lstrip_blocks=True)
    e.filters.update(num=num, dur=dur, imgpath=imgpath)
    e.globals.update(game_version=client_version(), production_chain=buildings.production_chain)
    i18n.install(e)   # _(), gettext(), ngettext() translate to the active UI language
    return e


DEFAULT_LANG = "en"


def site_languages():
    """(code, native name) for the languages we build: English at the root, Ukrainian under
    /uk/ (Ukrainian interface with Russian game text, as the game has no Ukrainian)."""
    return [("en", i18n.UI_LANGS["en"]), ("uk", i18n.UI_LANGS["uk"])]


def activate(code):
    """Make `code` the active language: its own interface if we translate it, else
    English interface, and the game's own text in that language."""
    i18n.activate(code if code in i18n.UI_LANGS else "en", code)


def js_strings():
    """Interface strings the client-side scripts need, translated to the active language."""
    return {
        "exp_n": i18n._("%(n)s exp"),
        "reached": i18n._("reached"),
        "open": i18n._("open"),
        "opens_at": i18n._("opens at %(lvl)s"),
        "from_to": i18n._("from level %(a)s to level %(b)s"),
        "in_level": i18n._("%(done)s / %(total)s exp in level %(lvl)s"),
    }


def switch_urls(root, segments):
    """Where the current page lives in each language, relative to this page."""
    tail = ("/".join(segments) + "/") if segments else ""
    urls = []
    for code, name in site_languages():
        prefix = "" if code == DEFAULT_LANG else code + "/"
        urls.append({"code": code, "name": name, "url": (root + prefix + tail) or "./"})
    return urls


# pages: (output segments, template, context builder). The output path is
# <out>/<segments>/index.html, so the URL is <segments>/ with a trailing slash.

def region_pages():
    for r in tasks.regions_overview():
        rid = r["id"]
        yield (("tasks", rid), "tasks_region.html",
               lambda rid=rid, r=r: region_context(rid, r))


def region_context(rid, overview):
    projects = task_graph.in_order(rid, tasks.projects_in(rid))
    graph = task_graph.layout(rid)
    resources = sorted({t["resource"] for p in projects for t in p.steps},
                       key=lambda r: tasks.resource(r)["name"])
    return {"region": overview, "name": tasks.region_name(rid), "projects": projects,
            "graph": graph, "resources": [tasks.resource(r) for r in resources], "t": tasks}


def levels_context():
    exp = [tasks.LEVEL_EXP.get(lv, 0) for lv in range(1, tasks.MAX_LEVEL + 1)]
    regions = [{"id": rid, "name": tasks.region_name(rid), "level": lv,
                "story": sum(t["rewards"].get("Experience", 0) for t in tasks.TASKS if t["region"] == rid)}
               for rid, lv in tasks.MAIN_REGIONS]
    data = {"exp": exp, "max": tasks.MAX_LEVEL,
            "regions": [{"name": r["name"], "level": r["level"]} for r in regions]}
    table = [{"level": lv, "exp": tasks.LEVEL_EXP.get(lv, 0), "total": tasks.total_exp(lv)}
             for lv in range(1, tasks.MAX_LEVEL + 1)]
    return {"max_level": tasks.MAX_LEVEL, "regions": regions, "table": table,
            "data_json": json.dumps(data)}


def pages():
    overview = tasks.regions_overview()
    yield ((), "index.html", lambda: {
        "tasks_total": len(tasks.TASKS), "projects": len(tasks.PROJECTS),
        "factories": len(buildings.factories()),
        "mines": sum(len(m) for _, _, m in buildings.mines()),
        "storage_levels": len(buildings.storage()), "stations": len(buildings.repair_stations()),
        "max_level": tasks.MAX_LEVEL})
    yield (("tasks",), "tasks.html", lambda: {
        "main": [r for r in overview if r["main"]], "events": [r for r in overview if not r["main"]],
        "total": len(tasks.TASKS), "projects": len(tasks.PROJECTS)})
    yield from region_pages()
    yield (("factories",), "factories.html", lambda: {"factories": buildings.factories()})
    yield (("mines",), "mines.html", lambda: {"groups": buildings.mines()})
    yield (("warehouse",), "warehouse.html", lambda: {"levels": buildings.storage()})
    yield (("repair",), "repair.html", lambda: {"stations": buildings.repair_stations()})
    yield (("levels",), "levels.html", levels_context)


def build(out):
    jenv = env()
    if os.path.isdir(out):
        shutil.rmtree(out)
    os.makedirs(out)
    count = 0
    for code, _name in site_languages():
        activate(code)
        lang_prefix = () if code == DEFAULT_LANG else (code,)
        for segments, template, make_context in pages():
            full = lang_prefix + segments
            root = "../" * len(full)         # from this page to the site root (assets, img)
            base = root + ("" if code == DEFAULT_LANG else code + "/")  # to this language's root
            ctx = {"root": root, "base": base, "lang": code,
                   "langs": switch_urls(root, segments), "page": "/".join(segments),
                   "js_i18n": json.dumps(js_strings(), ensure_ascii=False), **make_context()}
            rendered = jenv.get_template(template).render(**ctx)
            path = os.path.join(out, *full, "index.html")
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as f:
                f.write(rendered)
            count += 1

    assets = os.path.join(out, "assets")
    shutil.copytree(os.path.join(HERE, "assets"), assets)
    images = 0
    for folder in IMG_FOLDERS:
        src = os.path.join(WEB, "static", folder)
        if os.path.isdir(src):
            dst = os.path.join(out, "img", folder)
            shutil.copytree(src, dst)
            images += len(os.listdir(dst))
    open(os.path.join(out, ".nojekyll"), "w").close()  # serve files starting with _ as-is

    print(f"built {count} pages in {len(site_languages())} languages, {images} images -> {out}")


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else os.path.join(REPO, "site"))
