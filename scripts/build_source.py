#!/usr/bin/env python3
# Manual refresh trigger: 2026-12-23 (manual source refresh, retry 4)
"""Build a merged AltStore-compatible source for LiveContainer.

The scheduled workflow refreshes native source feeds and GitHub IPA releases.
"""
import json, re, tempfile, urllib.request, zipfile, plistlib, os, time
from urllib.error import HTTPError, URLError
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "source.json"
HEADERS = {"User-Agent": "livecontainer-source-builder", "Accept": "application/vnd.github+json"}
GITHUB_TOKEN = os.environ.get("GITHUB_TOKEN")
RAW_SOURCES = [
 "https://raw.githubusercontent.com/mengangs/ipadn/main/altstore-source.json",
 "https://yu9191.pages.dev/altsource.json",
 "https://raw.githubusercontent.com/imxieyi/Kernarium/main/sideload/source.json",
]
LC_SIGN_SOURCES = [
 "https://martyrsblog.github.io/playbox/lcsign.json",
]
RELEASE_REPOS = [("huami1314/GestaltX","GestaltX"),("zxsos/HGhubX","HGhubX"),("copymuse/iReloc","iReloc"),("huami1314/Facet","Facet"),("34306/ForceDuoApp","ForceDuoApp"),("beinglida/SDKShift-for-Duo","SDKShift-for-Duo")]
RELEASE_ICONS = {
 "CarWithin":"https://raw.githubusercontent.com/xmz28/CarWithin/main/App/Assets.xcassets/AppIcon.appiconset/AppIcon.png",
 "GestaltX":"https://raw.githubusercontent.com/huami1314/GestaltX/main/GestaltX/Assets.xcassets/AppIcon.appiconset/AppIcon.png",
 "HGhubX":"https://raw.githubusercontent.com/zxsos/HGhubX/main/src-tauri/icons/ios/AppIcon-512@2x.png",
 "iReloc":"https://raw.githubusercontent.com/copymuse/iReloc/main/iReloc/Resources/Assets.xcassets/AppIcon.appiconset/AppIcon-1024-iosDarkGeek.png",
 "Facet":"https://raw.githubusercontent.com/huami1314/Facet/main/Sources/Assets.xcassets/AppIcon.appiconset/AppIcon.png",
}

def get(url):
 headers=dict(HEADERS)
 if GITHUB_TOKEN and url.startswith("https://api.github.com/"):
  headers["Authorization"]="Bearer "+GITHUB_TOKEN
 req=urllib.request.Request(url,headers=headers)
 last_error=None
 for attempt in range(3):
  try:
   with urllib.request.urlopen(req,timeout=60) as r: return r.read()
  except HTTPError as e:
   last_error=e
   if e.code not in (408,429,500,502,503,504): raise
  except (URLError, TimeoutError) as e:
   last_error=e
  if attempt < 2: time.sleep(2 ** attempt)
 raise RuntimeError(f"Request failed after 3 attempts: {url}: {last_error}")
def get_json(url): return json.loads(get(url).decode("utf-8-sig"))
def vk(v):
 nums=re.findall(r"\d+",str(v or "").lstrip("vV"))
 return tuple(map(int,nums)) if nums else (0,)
def inspect_ipa(url):
 with tempfile.TemporaryDirectory() as td:
  p=Path(td)/"app.ipa"; p.write_bytes(get(url))
  with zipfile.ZipFile(p) as z:
   candidates=[n for n in z.namelist() if re.match(r"Payload/[^/]+\.app/Info\.plist$",n)]
   if not candidates: raise RuntimeError("No app Info.plist in IPA")
   return plistlib.loads(z.read(candidates[0]))
def merge(store, app):
 bid=app.get("bundleIdentifier")
 if not bid: return
 old=store.get(bid)
 if old is None: store[bid]=app; return
 for k,v in app.items():
  if k=="versions":
   items={}
   for x in (old.get("versions") or [])+(v or []):
    items[(str(x.get("version","")),x.get("downloadURL"))]=x
   old["versions"]=sorted(items.values(),key=lambda x:(vk(x.get("version")),x.get("date","")),reverse=True)
  elif not old.get(k) and v: old[k]=v

def main():
 apps={}; notes=[]; successful_sources=0
 # Preserve last known-good records when an upstream release API is temporarily unavailable.
 if OUT.exists():
  try:
   previous=json.loads(OUT.read_text(encoding="utf-8"))
   for app in previous.get("apps",[]):
    if app.get("name") not in {"Reloc", "WCLab"} and app.get("bundleIdentifier") != "com.huami.wclab": merge(apps,dict(app))
  except Exception as e:
   notes.append({"name":"previous-source","status":"warning","message":str(e)})
 for url in RAW_SOURCES:
  try:
   data=get_json(url)
   if not isinstance(data,dict) or not isinstance(data.get("apps"),list): raise RuntimeError("Invalid source schema: expected an apps array")
   successful_sources += 1
   notes.append({"name":data.get("name",url),"url":url,"status":"ok"})
   for app in data.get("apps",[]):
    if isinstance(app,dict): merge(apps,dict(app))
  except Exception as e: notes.append({"url":url,"status":"error","message":str(e)})
 # LCSign uses a flat app-version schema rather than AltStore's versions array.
 for url in LC_SIGN_SOURCES:
  try:
   data=get_json(url)
   if not isinstance(data,dict) or not isinstance(data.get("apps"),list): raise RuntimeError("Invalid LCSign source schema: expected an apps array")
   successful_sources += 1
   notes.append({"name":data.get("name",url),"url":url,"status":"ok","format":"lcsign"})
   for item in data.get("apps",[]):
    if not isinstance(item,dict): continue
    app=dict(item)
    version={}
    for src,dst in (("version","version"),("versionDate","date"),("versionDescription","localizedDescription"),("downloadURL","downloadURL"),("size","size")):
     if app.get(src) is not None: version[dst]=app[src]
    normalized={k:app[k] for k in ("name","bundleIdentifier","developerName","subtitle","localizedDescription","iconURL","tintColor") if app.get(k) is not None}
    if version.get("version") and version.get("downloadURL"): normalized["versions"]=[version]
    merge(apps,normalized)
  except Exception as e: notes.append({"url":url,"status":"error","message":str(e)})
 for repo,label in RELEASE_REPOS:
  try:
   releases=get_json(f"https://api.github.com/repos/{repo}/releases?per_page=100")
   if not isinstance(releases,list): raise RuntimeError("Invalid GitHub releases response")
   rows=[]
   for rel in releases:
    if rel.get("draft"): continue
    assets=[a for a in rel.get("assets",[]) if a.get("name","").lower().endswith(".ipa")]
    if not assets: continue
    release_version=str(rel.get("tag_name") or rel.get("name") or "").lstrip("vV")
    assets.sort(key=lambda a:((release_version not in a["name"],("ios" not in a["name"].lower() and "iphone" not in a["name"].lower()),a["name"].lower())))
    a=assets[0]
    rows.append({"version":str(rel.get("tag_name") or rel.get("name") or "").lstrip("vV"),
      "date":rel.get("published_at") or rel.get("created_at") or "",
      "downloadURL":a["browser_download_url"],"size":a.get("size"),
      "notes":rel.get("body") or ""})
   if not rows:
    notes.append({"name":label,"repo":repo,"status":"no-ipa-releases"}); continue
   rows.sort(key=lambda x:(vk(x["version"]),x["date"]),reverse=True)
   info=inspect_ipa(rows[0]["downloadURL"])
   bid=info.get("CFBundleIdentifier")
   if not bid: raise RuntimeError("No CFBundleIdentifier in latest IPA")
   minimum=str(info.get("MinimumOSVersion") or "")
   versions=[]
   for row in rows:
    v={"version":row["version"],"date":row["date"],"downloadURL":row["downloadURL"]}
    if row["size"] is not None: v["size"]=row["size"]
    if row["notes"]: v["localizedDescription"]=row["notes"]
    if minimum: v["minOSVersion"]=minimum
    versions.append(v)
   name=info.get("CFBundleDisplayName") or info.get("CFBundleName") or label
   app_record={"name":name,"bundleIdentifier":bid,"developerName":repo.split("/")[0],
     "subtitle":label+" — GitHub Releases",
     "localizedDescription":f"IPA releases collected from https://github.com/{repo}/releases",
     "versions":versions}
   if label in RELEASE_ICONS: app_record["iconURL"]=RELEASE_ICONS[label]
   merge(apps,app_record)
   successful_sources += 1
   notes.append({"name":label,"repo":repo,"status":"ok","versions":len(versions),"bundleIdentifier":bid})
  except Exception as e: notes.append({"name":label,"repo":repo,"status":"error","message":str(e)})
 if successful_sources == 0:
  raise RuntimeError("All upstream sources failed; refusing to overwrite the last known-good source.json")
 excluded_ids={"com.huami.awe","com.hanlinzhou.SameDeviceCarPlayPoC","com.huami.wclab"}
 excluded_names={"Awe","CarWithin","WCLab"}
 final=[]
 for app in apps.values():
  if app.get("bundleIdentifier") in excluded_ids or app.get("name") in excluded_names: continue
  unique={}
  for v in app.get("versions") or []: unique[(str(v.get("version","")),v.get("downloadURL"))]=v
  app["versions"]=sorted(unique.values(),key=lambda x:(vk(x.get("version")),x.get("date","")),reverse=True)
  if app["versions"]:
   latest=app["versions"][0]
   app["version"]=latest.get("version","")
   app["versionDate"]=(latest.get("date","") or "")[:10]
   app["downloadURL"]=latest.get("downloadURL","")
   if latest.get("size") is not None: app["size"]=latest["size"]
   if latest.get("minOSVersion"): app["minOSVersion"]=latest["minOSVersion"]
   if latest.get("localizedDescription"): app["versionDescription"]=latest["localizedDescription"]
   final.append(app)
 final.sort(key=lambda a:(a.get("name") or "").casefold())
 result={"name":"LiveContainer Unified Source","identifier":"com.ericzqh-tech.livecontainer.source",
  "website":"https://github.com/ericzqh-tech/livecontainer-source",
  "subtitle":"A combined source for LiveContainer",
  "description":"A unified collection of selected iOS apps. ryP0 is maintained as a separate source.",
  "tintColor":"#2878D0","apps":final,"news":[]}
 payload=json.dumps(result,ensure_ascii=False,indent=2)+"\n"
 with tempfile.NamedTemporaryFile("w",encoding="utf-8",dir=ROOT,delete=False) as tmp:
  tmp.write(payload); temp_path=Path(tmp.name)
 temp_path.replace(OUT)
 print(f"Wrote {len(final)} apps")
 for n in notes: print(json.dumps(n,ensure_ascii=False))
if __name__=="__main__": main()
