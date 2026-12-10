(function () {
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
