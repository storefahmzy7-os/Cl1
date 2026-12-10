import os
import re
import json
import base64
import shutil
import subprocess
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path

OWNER = "storefahmzy7-os"
REPO = "fahmzy-manga-api"
BRANCH = "main"
API_BASE = "https://api.shngm.io/v1"
SITE_URL = "https://s1.shinigami.mx/"

MAX_MANGA = 20
MAX_CP_PER_MANGA = 10
KEEP_SUBFOLDERS = {"Chapter", "Label", "kode"}
TMP_DIR = Path("/storage/emulated/0/Download/FAHMZY_MANGA_WEB/.tmp_clean_work")

TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
GH_HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "Content-Type": "application/json",
    "User-Agent": "FAHMZY-Clean-Manga-Sync",
}


def safe_title(name: str) -> str:
    cleaned = re.sub(r'[\\/:*?"<>|]+', " ", str(name or ""))
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned or "Untitled"


def http_fetch_json(url: str):
    cmd = [
        "curl", "-sL", "--compressed", "--max-time", "20",
        "-H", "User-Agent: Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36",
        "-H", "Accept: application/json, text/plain, */*",
        "-H", "Origin: https://s1.shinigami.mx",
        "-H", "Referer: https://s1.shinigami.mx/",
        url,
    ]
    res = subprocess.run(cmd, capture_output=True)
    if res.returncode != 0 or not res.stdout:
        return None
    txt = res.stdout.decode("utf-8", "ignore").strip()
    if not (txt.startswith("{") or txt.startswith("[")):
        return None
    try:
        return json.loads(txt)
    except Exception:
        return None


def http_fetch_bytes(url: str, referer: str = SITE_URL) -> bytes:
    cmd = [
        "curl", "-sL", "--compressed", "--max-time", "25",
        "-H", "User-Agent: Mozilla/5.0 (Linux; Android 14) AppleWebKit/537.36 Chrome/126.0 Mobile Safari/537.36",
        "-H", "Accept: image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
        "-H", f"Referer: {referer}",
        url,
    ]
    res = subprocess.run(cmd, capture_output=True)
    return res.stdout if res.returncode == 0 else b""


def gh_req(method: str, path: str, payload=None):
    if not TOKEN:
        raise RuntimeError("Set dulu GITHUB_TOKEN sebelum upload ke GitHub.")
    url = f"https://api.github.com{path}"
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, headers=GH_HEADERS, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        if e.code == 404 and method == "GET":
            return None
        raise RuntimeError(f"GitHub API {e.code} [{path}]: {e.read().decode('utf-8', 'ignore')}")


def gh_exists(repo_path: str) -> bool:
    enc = "/".join(urllib.parse.quote(p, safe="") for p in repo_path.split("/"))
    return gh_req("GET", f"/repos/{OWNER}/{REPO}/contents/{enc}?ref={BRANCH}") is not None


def gh_put(repo_path: str, content: bytes, msg: str):
    enc = "/".join(urllib.parse.quote(p, safe="") for p in repo_path.split("/"))
    existing = gh_req("GET", f"/repos/{OWNER}/{REPO}/contents/{enc}?ref={BRANCH}")
    sha = existing.get("sha") if isinstance(existing, dict) else None
    payload = {
        "message": msg,
        "content": base64.b64encode(content).decode("ascii"),
        "branch": BRANCH,
    }
    if sha:
        payload["sha"] = sha
    gh_req("PUT", f"/repos/{OWNER}/{REPO}/contents/{enc}", payload)


def extract_items(obj):
    if isinstance(obj, list):
        return obj
    if isinstance(obj, dict):
        for k in ("data", "items", "manga", "komik", "series", "result", "results"):
            v = obj.get(k)
            if isinstance(v, list) and v:
                return v
            if isinstance(v, dict):
                sub = extract_items(v)
                if sub:
                    return sub
    return []


def get_comic_queue():
    extra_titles = [
        # Masukkan judul komik baru di sini jika ingin menambah antrean
    ]
    rows = []
    seen = set()

    for t in extra_titles:
        k = t.strip().lower()
        if k and k not in seen:
            seen.add(k)
            rows.append({"title": safe_title(t), "manga_id": ""})

    api_data = http_fetch_json(f"{API_BASE}/manga/list?page=1&page_size={MAX_MANGA}&sort=latest&sort_order=desc")
    for r in extract_items(api_data):
        if isinstance(r, dict):
            t = safe_title(r.get("title") or r.get("name") or "")
            if t and t.lower() not in seen:
                seen.add(t.lower())
                rows.append({
                    "title": t,
                    "manga_id": str(r.get("manga_id") or r.get("id") or ""),
                    "cover": r.get("cover_image_url") or r.get("cover_portrait_url") or "",
                })

    try:
        req = urllib.request.Request(
            f"https://api.github.com/repos/{OWNER}/{REPO}/contents/api/komik?ref={BRANCH}",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "FAHMZY-Clean-Manga-Sync"},
        )
        with urllib.request.urlopen(req, timeout=20) as resp:
            gh_list = json.loads(resp.read().decode("utf-8"))
        if isinstance(gh_list, list):
            for d in gh_list:
                if d.get("type") == "dir" and d.get("name") and d.get("name") != "kode":
                    t = safe_title(d["name"])
                    if t.lower() not in seen:
                        seen.add(t.lower())
                        rows.append({"title": t, "manga_id": "", "cover": ""})
    except Exception:
        pass

    return rows[:MAX_MANGA]


def process_one(item: dict):
    title = safe_title(item["title"])
    manga_id = item.get("manga_id", "")
    cover_url = item.get("cover", "")
    base_repo = f"api/komik/{title}"
    work_dir = TMP_DIR / title
    work_dir.mkdir(parents=True, exist_ok=True)

    try:
        label_file = f"{base_repo}/Label/label.json"
        if not gh_exists(label_file):
            payload = {
                "title": title,
                "manga_id": manga_id,
                "source": SITE_URL,
                "folders": list(KEEP_SUBFOLDERS),
            }
            gh_put(label_file, json.dumps(payload, ensure_ascii=False, indent=2).encode("utf-8"), f"Sync {title}/Label/label.json")

        if cover_url and not gh_exists(f"{base_repo}/Label/cover.png"):
            raw_cov = http_fetch_bytes(cover_url)
            if raw_cov:
                tmp_c = work_dir / "cover.png"
                tmp_c.write_bytes(raw_cov)
                gh_put(f"{base_repo}/Label/cover.png", tmp_c.read_bytes(), f"Sync {title}/Label/cover.png")
                tmp_c.unlink(missing_ok=True)

        if not manga_id:
            return

        ch_list_obj = http_fetch_json(f"{API_BASE}/chapter/{urllib.parse.quote(manga_id)}/list?page=1&page_size=50&sort_by=chapter_number&sort_order=asc")
        chapters = extract_items(ch_list_obj)[:MAX_CP_PER_MANGA]

        for idx, ch in enumerate(chapters, 1):
            if not isinstance(ch, dict):
                continue
            ch_id = str(ch.get("chapter_id") or ch.get("id") or "")
            ch_num = ch.get("chapter_number")
            cp_name = f"cp{ch_num}" if ch_num is not None else f"cp{idx}"
            if not ch_id:
                continue

            kode_file = f"{base_repo}/kode/{cp_name}.json"
            if gh_exists(kode_file):
                print(f"  [SKIP] {title}/{cp_name} sudah ada di GitHub")
                continue

            detail = http_fetch_json(f"{API_BASE}/chapter/detail/{urllib.parse.quote(ch_id)}") or {}
            pdata = detail.get("data") if isinstance(detail.get("data"), dict) else detail
            ch_obj = pdata.get("chapter") if isinstance(pdata.get("chapter"), dict) else pdata
            base_cdn = str(pdata.get("base_url") or "https://delivery.shngm.id").rstrip("/")
            path_cdn = str(ch_obj.get("path") or "").strip("/")
            filenames = ch_obj.get("data") or ch_obj.get("images") or ch_obj.get("pages") or []

            cp_local = work_dir / "Chapter" / cp_name
            cp_local.mkdir(parents=True, exist_ok=True)
            uploaded_pages = []

            for p_idx, fn in enumerate(filenames, 1):
                if not isinstance(fn, str) or not fn.strip():
                    continue
                fname = f"{p_idx:04d}.jpg"
                ch_img_path = f"{base_repo}/Chapter/{cp_name}/{fname}"
                if gh_exists(ch_img_path):
                    uploaded_pages.append(fname)
                    continue

                img_url = fn if fn.startswith("http") else f"{base_cdn}/{path_cdn}/{fn.lstrip('/')}"
                raw_img = http_fetch_bytes(img_url)
                if not raw_img:
                    continue

                tmp_img = cp_local / fname
                tmp_img.write_bytes(raw_img)
                gh_put(ch_img_path, tmp_img.read_bytes(), f"Upload {ch_img_path}")
                tmp_img.unlink(missing_ok=True)
                uploaded_pages.append(fname)

            shutil.rmtree(cp_local, ignore_errors=True)
            if not uploaded_pages:
                continue

            kode_obj = {
                "title": title,
                "manga_id": manga_id,
                "chapter": cp_name,
                "chapter_id": ch_id,
                "pages": uploaded_pages,
            }
            tmp_j = work_dir / f"{cp_name}.json"
            tmp_j.write_text(json.dumps(kode_obj, ensure_ascii=False, indent=2), encoding="utf-8")
            gh_put(kode_file, tmp_j.read_bytes(), f"Upload {kode_file}")
            tmp_j.unlink(missing_ok=True)
            print(f"  [OK] {title}/{cp_name} ({len(uploaded_pages)} hal) ter-upload & lokal dihapus")

    finally:
        shutil.rmtree(work_dir, ignore_errors=True)


def main():
    TMP_DIR.mkdir(parents=True, exist_ok=True)
    try:
        queue = get_comic_queue()
        print(f"Antrean bersih: {len(queue)} judul (maks {MAX_CP_PER_MANGA} cp/judul)")
        for i, item in enumerate(queue, 1):
            print(f"[{i}/{len(queue)}] {item['title']}")
            try:
                process_one(item)
            except Exception as e:
                print(f"  [WARN] {item['title']}: {e}")
    finally:
        shutil.rmtree(TMP_DIR, ignore_errors=True)
    print("SELESAI! Folder lokal sudah dirapikan dan file sementara dihapus.")


if __name__ == "__main__":
    main()
