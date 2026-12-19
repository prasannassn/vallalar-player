"""Rebuild playlists.json: the videos (id and title) in each playlist in playlists.txt.

Uses yt-dlp's flat playlist listing (no API key, whole playlist). If that fails for a
playlist, falls back to YouTube's RSS feed (newest 15), and if that fails too, keeps the
list from the last good run, so the app never loses its list.
"""
import json, re, subprocess, sys, urllib.request, xml.etree.ElementTree as ET
from datetime import datetime, timezone

def ids():
    for line in open("playlists.txt", encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#"):
            yield line.split()[0]

def by_ytdlp(pl):
    out = subprocess.run(["yt-dlp", "--flat-playlist", "-J", "--no-warnings",
                          "https://www.youtube.com/playlist?list=" + pl],
                         capture_output=True, text=True, timeout=300)
    if out.returncode != 0:
        print(pl, "yt-dlp failed:", out.stderr.strip()[-300:])
        return []
    data = json.loads(out.stdout)
    items = []
    for e in data.get("entries") or []:
        vid, title = e.get("id"), (e.get("title") or "").strip()
        if not vid or not re.fullmatch(r"[A-Za-z0-9_-]{11}", vid): continue
        if title in ("[Private video]", "[Deleted video]"): continue
        items.append({"id": vid, "title": title})
    return items

def by_rss(pl):
    try:
        with urllib.request.urlopen("https://www.youtube.com/feeds/videos.xml?playlist_id=" + pl, timeout=30) as r:
            root = ET.fromstring(r.read())
    except Exception as e:
        print(pl, "rss failed:", e)
        return []
    ns = {"a": "http://www.w3.org/2005/Atom", "yt": "http://www.youtube.com/xml/schemas/2015"}
    items = []
    for en in root.findall("a:entry", ns):
        vid = en.findtext("yt:videoId", default="", namespaces=ns)
        if re.fullmatch(r"[A-Za-z0-9_-]{11}", vid):
            items.append({"id": vid, "title": (en.findtext("a:title", default="", namespaces=ns) or "").strip()})
    return items  # the feed lists newest first

try:
    old = json.load(open("playlists.json", encoding="utf-8")).get("playlists", {})
except Exception:
    old = {}

lists = {}
for pl in ids():
    items = by_ytdlp(pl) or by_rss(pl) or old.get(pl, [])
    print(pl, len(items), "videos")
    lists[pl] = items

if not any(lists.values()):
    sys.exit("No videos found for any playlist; leaving playlists.json as it is.")
if lists == old:
    print("No change.")
    sys.exit(0)
json.dump({"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ"), "playlists": lists},
          open("playlists.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("playlists.json written.")
