#!/usr/bin/env python3
"""أداة Claude لإدارة بيانات الموقع في Firestore عبر REST.
يقرأ: JOBSYS_FB_API_KEY, JOBSYS_FB_PROJECT, JOBSYS_FB_EMAIL, JOBSYS_FB_PASSWORD من متغيرات البيئة.
الاستخدام:
  fsadmin.py get meta/settings
  fsadmin.py list companies
  fsadmin.py set companies/CMP-X '{"name":"..."}'
  fsadmin.py import backup.json      # {collection: [docs...], meta: {settings:{}, profile:{}}}
  fsadmin.py delete companies/CMP-X
"""
import json, os, sys, urllib.request, urllib.error

API = os.environ.get("JOBSYS_FB_API_KEY")
PROJ = os.environ.get("JOBSYS_FB_PROJECT")
BASE = f"https://firestore.googleapis.com/v1/projects/{PROJ}/databases/(default)/documents"
_tok = None

def req(method, url, body=None, token=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=method, headers={"Content-Type": "application/json"})
    if token:
        r.add_header("Authorization", "Bearer " + token)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            t = resp.read()
            return json.loads(t) if t else {}
    except urllib.error.HTTPError as e:
        sys.exit(f"HTTP {e.code}: {e.read().decode()[:500]}")

def token():
    global _tok
    if not _tok:
        em, pw = os.environ.get("JOBSYS_FB_EMAIL"), os.environ.get("JOBSYS_FB_PASSWORD")
        if not (API and PROJ and em and pw):
            sys.exit("missing JOBSYS_FB_* environment variables")
        _tok = req("POST", f"https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword?key={API}",
                   {"email": em, "password": pw, "returnSecureToken": True})["idToken"]
    return _tok

def enc(v):
    if v is None: return {"nullValue": None}
    if isinstance(v, bool): return {"booleanValue": v}
    if isinstance(v, int): return {"integerValue": str(v)}
    if isinstance(v, float): return {"doubleValue": v}
    if isinstance(v, str): return {"stringValue": v}
    if isinstance(v, list): return {"arrayValue": {"values": [enc(x) for x in v]}}
    if isinstance(v, dict): return {"mapValue": {"fields": {k: enc(x) for k, x in v.items()}}}
    return {"stringValue": str(v)}

def dec(v):
    k, x = next(iter(v.items()))
    if k == "nullValue": return None
    if k == "integerValue": return int(x)
    if k == "arrayValue": return [dec(i) for i in x.get("values", [])]
    if k == "mapValue": return {a: dec(b) for a, b in x.get("fields", {}).items()}
    return x

def get(path):
    d = req("GET", f"{BASE}/{path}", token=token())
    return {k: dec(v) for k, v in d.get("fields", {}).items()}

def put(path, obj):
    obj = {k: v for k, v in obj.items() if v is not None or True}
    return req("PATCH", f"{BASE}/{path}", {"fields": {k: enc(v) for k, v in obj.items()}}, token=token())

def lst(col):
    out, page = [], ""
    while True:
        d = req("GET", f"{BASE}/{col}?pageSize=300" + (f"&pageToken={page}" if page else ""), token=token())
        for doc in d.get("documents", []):
            o = {k: dec(v) for k, v in doc.get("fields", {}).items()}
            o["id"] = doc["name"].rsplit("/", 1)[1]
            out.append(o)
        page = d.get("nextPageToken")
        if not page:
            return out

def delete(path):
    return req("DELETE", f"{BASE}/{path}", token=token())

if __name__ == "__main__":
    cmd, arg = sys.argv[1], sys.argv[2]
    if cmd == "get": print(json.dumps(get(arg), ensure_ascii=False, indent=1))
    elif cmd == "list": print(json.dumps(lst(arg), ensure_ascii=False, indent=1))
    elif cmd == "set": put(arg, json.loads(sys.argv[3])); print("ok")
    elif cmd == "delete": delete(arg); print("ok")
    elif cmd == "import":
        data = json.load(open(arg, encoding="utf8")); n = 0
        for col, docs in data.items():
            if col == "meta":
                for k, v in docs.items(): put(f"meta/{k}", v); n += 1
            else:
                for d in docs: put(f"{col}/{d['id']}", d); n += 1
        print("imported", n)
