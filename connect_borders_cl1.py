import os
import re
import json
import base64
import urllib.parse
import urllib.request
import urllib.error
from pathlib import Path

TOKEN = os.environ.get("GITHUB_TOKEN", "").strip()
if not TOKEN or TOKEN == "TOKEN_ASLI_KAMU":
    raise SystemExit("Ganti dulu TOKEN_ASLI_KAMU dengan token GitHub aslimu.")

OWNER = "storefahmzy7-os"
REPO = "Cl1"
BRANCH = "main"
ROOT = Path("/storage/emulated/0/Download/apkgacor/Web_Clone_s1.shinigami.mx")

SECRET_RE = re.compile(r"(?:AIza[0-9A-Za-z\-_]{20,}|ghp_[0-9A-Za-z]{25,}|github_pat_[0-9A-Za-z_]{25,})")

HEADERS = {
    "Authorization": f"Bearer {TOKEN}",
    "Accept": "application/vnd.github+json",
    "Content-Type": "application/json",
    "User-Agent": "FAHMZY-Border-Connector",
}

BORDERS_CATALOG = [
    {"id": "none", "name": "Tanpa bingkai", "tier": "FREE", "unlocked": True},
    # PLUS
    {"id": "angry", "name": "Angry", "tier": "PLUS", "unlocked": True},
    {"id": "cat-ears", "name": "Cat Ears", "tier": "PLUS", "unlocked": True},
    {"id": "deaths-edge", "name": "Death's Edge", "tier": "PLUS", "unlocked": True},
    {"id": "fox-hat", "name": "Fox Hat", "tier": "PLUS", "unlocked": True},
    {"id": "frog-hat", "name": "Frog Hat", "tier": "PLUS", "unlocked": True},
    {"id": "im-a-clown", "name": "I'm a Clown", "tier": "PLUS", "unlocked": True},
    {"id": "in-love", "name": "In Love", "tier": "PLUS", "unlocked": True},
    {"id": "soul-leaving", "name": "Soul Leaving ...", "tier": "PLUS", "unlocked": True},
    {"id": "starry-eyed", "name": "Starry Eyed", "tier": "PLUS", "unlocked": True},
    {"id": "sweat-drops", "name": "Sweat Drops", "tier": "PLUS", "unlocked": True},
    # PRO
    {"id": "astronaut-helmet", "name": "Astronaut Helmet", "tier": "PRO", "unlocked": True},
    {"id": "bunny-zzzs", "name": "Bunny Zzzs", "tier": "PRO", "unlocked": True},
    {"id": "cat-ear-headset", "name": "Cat Ear Headset", "tier": "PRO", "unlocked": True},
    {"id": "cybernetic", "name": "Cybernetic", "tier": "PRO", "unlocked": True},
    {"id": "dog", "name": "Dog", "tier": "PRO", "unlocked": True},
    {"id": "eldritch-ring", "name": "Eldritch Ring", "tier": "PRO", "unlocked": True},
    {"id": "flaming-sword", "name": "Flaming Sword", "tier": "PRO", "unlocked": True},
    {"id": "ghosts", "name": "Ghosts", "tier": "PRO", "unlocked": True},
    {"id": "hood-dark", "name": "Hood Dark", "tier": "PRO", "unlocked": True},
    {"id": "magic-portal", "name": "Magic Portal Bl...", "tier": "PRO", "unlocked": True},
    {"id": "phoenix", "name": "Phoenix", "tier": "PRO", "unlocked": True},
    {"id": "pipedream", "name": "Pipedream", "tier": "PRO", "unlocked": True},
    {"id": "rift-butterfly", "name": "Rift Butterfly", "tier": "PRO", "unlocked": True},
    {"id": "sakura-ink", "name": "Sakura Ink", "tier": "PRO", "unlocked": True},
    {"id": "slither-n-snack", "name": "Slither 'n' Snack", "tier": "PRO", "unlocked": True},
    {"id": "snowfall", "name": "Snowfall", "tier": "PRO", "unlocked": True},
    {"id": "straw-hat", "name": "Straw Hat", "tier": "PRO", "unlocked": True},
    {"id": "torgal-puppy", "name": "Torgal Puppy", "tier": "PRO", "unlocked": True},
    # MAX
    {"id": "akuma", "name": "Akuma", "tier": "MAX", "unlocked": True},
    {"id": "arcane-sigil", "name": "Arcane Sigil", "tier": "MAX", "unlocked": True},
    {"id": "chun-li", "name": "Chun-Li", "tier": "MAX", "unlocked": True},
    {"id": "clyde-invaders", "name": "Clyde Invaders", "tier": "MAX", "unlocked": True},
    {"id": "feelin-awe", "name": "Feelin' Awe", "tier": "MAX", "unlocked": True},
    {"id": "feelin-nervous", "name": "Feelin' Nervous", "tier": "MAX", "unlocked": True},
    {"id": "feelin-panic", "name": "Feelin' Panic", "tier": "MAX", "unlocked": True},
    {"id": "feelin-scrumptious", "name": "Feelin' Scrump...", "tier": "MAX", "unlocked": True},
    {"id": "fishbones", "name": "Fishbones", "tier": "MAX", "unlocked": True},
    {"id": "implant", "name": "Implant", "tier": "MAX", "unlocked": True},
    {"id": "joystick", "name": "Joystick", "tier": "MAX", "unlocked": True},
    {"id": "ken", "name": "Ken", "tier": "MAX", "unlocked": True},
    {"id": "lamball", "name": "Lamball", "tier": "MAX", "unlocked": True},
    {"id": "m-bison", "name": "M. Bison", "tier": "MAX", "unlocked": True},
    {"id": "mallow-jump", "name": "Mallow Jump", "tier": "MAX", "unlocked": True},
    {"id": "mech-flora", "name": "Mech Flora", "tier": "MAX", "unlocked": True},
    {"id": "omens-cowl", "name": "Omen's Cowl", "tier": "MAX", "unlocked": True},
    {"id": "powered-by-s", "name": "Powered By S...", "tier": "MAX", "unlocked": True},
    {"id": "rainy-mood", "name": "Rainy Mood", "tier": "MAX", "unlocked": True},
    {"id": "ryu", "name": "Ryu", "tier": "MAX", "unlocked": True},
    {"id": "tga-controller", "name": "TGA Controller", "tier": "MAX", "unlocked": True},
    {"id": "the-anomaly", "name": "The Anomaly", "tier": "MAX", "unlocked": True},
    {"id": "the-atlas-gauntlet", "name": "The Atlas Gau...", "tier": "MAX", "unlocked": True},
    {"id": "the-hexcore", "name": "The Hexcore", "tier": "MAX", "unlocked": True},
    {"id": "timekeepers", "name": "Timekeeper's ...", "tier": "MAX", "unlocked": True},
    {"id": "valorant-champ", "name": "Valorant Cham...", "tier": "MAX", "unlocked": True},
    {"id": "wingmans-go", "name": "Wingman's Go...", "tier": "MAX", "unlocked": True},
    {"id": "yoru-dimension", "name": "Yoru Dimensio...", "tier": "MAX", "unlocked": True},
]


def gh_req(method: str, path: str, payload=None):
    url = f"https://api.github.com{path}"
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    req = urllib.request.Request(url, data=body, headers=HEADERS, method=method)
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            raw = r.read().decode("utf-8")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        if e.code == 404 and method == "GET":
            return None
        raise RuntimeError(f"GitHub API {e.code} [{path}]: {e.read().decode('utf-8', 'ignore')}")


def enc_path(p: str) -> str:
    return "/".join(urllib.parse.quote(seg, safe="") for seg in p.split("/"))


def gh_put(repo_path: str, raw_bytes: bytes, msg: str):
    try:
        txt = raw_bytes.decode("utf-8")
        raw_bytes = SECRET_RE.sub("REDACTED_SECRET", txt).encode("utf-8")
    except UnicodeDecodeError:
        pass

    existing = gh_req("GET", f"/repos/{OWNER}/{REPO}/contents/{enc_path(repo_path)}?ref={BRANCH}")
    sha = existing.get("sha") if isinstance(existing, dict) else None
    payload = {
        "message": msg,
        "content": base64.b64encode(raw_bytes).decode("ascii"),
        "branch": BRANCH,
    }
    if sha:
        payload["sha"] = sha
    gh_req("PUT", f"/repos/{OWNER}/{REPO}/contents/{enc_path(repo_path)}", payload)


def inspect_cl1_repo():
    print(f"=== 1. CEK ISI & API DI GITHUB ({OWNER}/{REPO}) ===")
    tree = gh_req("GET", f"/repos/{OWNER}/{REPO}/git/trees/{BRANCH}?recursive=1") or {}
    entries = tree.get("tree", [])
    paths = [e["path"] for e in entries if e.get("type") == "blob"]
    print(f"Total file di repo Cl1: {len(paths)}")

    api_candidates = [p for p in paths if any(k in p.lower() for k in ("app.py", "server.js", "border", "frame", "avatar", "user"))]
    print("File terkait API / Avatar / Border di Cl1:")
    for p in api_candidates[:30]:
        print(" -", p)

    # Scan rute API di app.py & server.js lokal / repo
    for fname in ["app.py", "server.js"]:
        lp = ROOT / fname
        if lp.exists():
            txt = lp.read_text(encoding="utf-8", errors="ignore")
            routes = sorted(set(re.findall(r'["\'](/api/[a-zA-Z0-9_./:-]+)["\']', txt)))
            print(f"Rute API terdeteksi di {fname}: {routes[:20]}")


def write_border_files_and_connect():
    print("\n=== 2. SAMBUNGKAN KATALOG BINGKAI & API KE BACKEND + FRONTEND ===")
    pub_data = ROOT / "public" / "data"
    pub_js = ROOT / "public" / "js"
    pub_data.mkdir(parents=True, exist_ok=True)
    pub_js.mkdir(parents=True, exist_ok=True)

    # 1. Simpan katalog JSON lengkap
    catalog_file = pub_data / "avatar_borders.json"
    catalog_payload = {
        "tiers": ["Semua", "PLUS", "PRO", "MAX"],
        "avatars": [f"Avatar {i}" for i in range(2, 11)],
        "borders": BORDERS_CATALOG,
    }
    catalog_file.write_text(json.dumps(catalog_payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Buat connector frontend (menyambungkan klik bingkai & tombol Pakai/Batal ke API + localStorage)
    js_file = pub_js / "fahmzy_border_connect.js"
    js_code = """(function () {
  const KEY = "fahmzy_user_profile_border_v1";
  let bordersCache = [];

  function getSavedProfile() {
    try {
      return JSON.parse(localStorage.getItem(KEY)) || { borderId: "none", borderName: "Tanpa bingkai", avatar: "" };
    } catch (_) {
      return { borderId: "none", borderName: "Tanpa bingkai", avatar: "" };
    }
  }

  function setSavedProfile(data) {
    try {
      localStorage.setItem(KEY, JSON.stringify(data));
    } catch (_) {}
  }

  async function loadBordersApi() {
    try {
      const res = await fetch("/api/user/borders");
      if (res.ok) {
        const json = await res.json();
        bordersCache = json.borders || [];
        return bordersCache;
      }
    } catch (_) {}
    try {
      const fallback = await fetch("/data/avatar_borders.json");
      if (fallback.ok) {
        const json = await fallback.json();
        bordersCache = json.borders || [];
      }
    } catch (_) {}
    return bordersCache;
  }

  async function syncProfileToBackend(profile) {
    setSavedProfile(profile);
    try {
      await fetch("/api/user/avatar", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(profile)
      });
    } catch (_) {}
  }

  function bindAvatarModal() {
    const saved = getSavedProfile();
    let pendingBorder = { id: saved.borderId, name: saved.borderName };

    // Buka kunci tampilan card bingkai & sambungkan klik pilihan bingkai
    document.addEventListener("click", (e) => {
      const card = e.target.closest("[data-border-id], .border-card, button, div");
      if (!card) return;
      const labelTxt = (card.textContent || "").trim();
      const matched = bordersCache.find((b) => labelTxt.includes(b.name));
      if (matched) {
        pendingBorder = { id: matched.id, name: matched.name };
        const statusEl = Array.from(document.querySelectorAll("*")).find(
          (el) => el.children.length === 0 && /Foto kamu\s*·/i.test(el.textContent || "")
        );
        if (statusEl) {
          statusEl.textContent = "Foto kamu · " + matched.name;
        }
      }

      if (/^Pakai$/i.test(labelTxt)) {
        const current = getSavedProfile();
        syncProfileToBackend({
          ...current,
          borderId: pendingBorder.id,
          borderName: pendingBorder.name,
          updatedAt: Date.now()
        });
      }
    });
  }

  document.addEventListener("DOMContentLoaded", async () => {
    await loadBordersApi();
    bindAvatarModal();
  });
})();
"""
    js_file.write_text(js_code, encoding="utf-8")

    # 3. Suntikkan script connector ke HTML tanpa mengubah CSS/style
    tag = '<script src="/js/fahmzy_border_connect.js" defer></script>'
    for html_f in ROOT.rglob("*.html"):
        htxt = html_f.read_text(encoding="utf-8", errors="ignore")
        if "fahmzy_border_connect.js" not in htxt and "</body>" in htxt:
            html_f.write_text(htxt.replace("</body>", f"  {tag}\n</body>", 1), encoding="utf-8")

    # 4. Sambungkan endpoint /api/user/borders, /api/user/me, /api/user/avatar ke app.py (Flask/FastAPI) jika ada
    app_py = ROOT / "app.py"
    if app_py.exists():
        ptxt = app_py.read_text(encoding="utf-8", errors="ignore")
        if "/api/user/borders" not in ptxt and "Flask" in ptxt:
            flask_addon = '''

# === FAHMZY AVATAR & BORDER API ===
@app.route("/api/user/borders", methods=["GET"])
def fahmzy_get_borders():
    p = os.path.join(os.path.dirname(__file__), "public", "data", "avatar_borders.json")
    if os.path.exists(p):
        with open(p, "r", encoding="utf-8") as f:
            return jsonify(json.load(f))
    return jsonify({"borders": []})

@app.route("/api/user/avatar", methods=["POST"])
def fahmzy_save_avatar():
    data = request.get_json(silent=True) or {}
    return jsonify({"ok": True, "profile": data})
'''
            if 'if __name__ == "__main__":' in ptxt:
                ptxt = ptxt.replace('if __name__ == "__main__":', flask_addon + '\nif __name__ == "__main__":', 1)
            else:
                ptxt += flask_addon
            app_py.write_text(ptxt, encoding="utf-8")
            print("[OK] Endpoint /api/user/borders & /api/user/avatar disambungkan ke app.py")

    # 5. Upload file hasil sambungan ke GitHub storefahmzy7-os/Cl1
    to_sync = [
        (catalog_file, "public/data/avatar_borders.json", "Add full PLUS/PRO/MAX avatar borders catalog"),
        (js_file, "public/js/fahmzy_border_connect.js", "Connect avatar border selector to API without altering UI style"),
    ]
    if app_py.exists():
        to_sync.append((app_py, "app.py", "Add /api/user/borders and /api/user/avatar routes"))
    for html_f in ROOT.rglob("*.html"):
        rel = html_f.relative_to(ROOT).as_posix()
        to_sync.append((html_f, rel, f"Inject border connector script in {rel}"))

    for loc, rpath, msg in to_sync:
        gh_put(rpath, loc.read_bytes(), msg)
        print(f"  [SYNCED] -> {rpath}")


def main():
    inspect_cl1_repo()
    write_border_files_and_connect()
    print("\nSELESAI! API bingkai & avatar sudah dicek dan disambungkan ke storefahmzy7-os/Cl1.")


if __name__ == "__main__":
    main()
