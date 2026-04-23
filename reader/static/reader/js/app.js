(function () {
  "use strict";

  function csrf() {
    var m = document.querySelector('meta[name="csrf-token"]');
    return m ? m.getAttribute("content") : "";
  }

  function showToast(message, variant) {
    variant = variant || "info";
    var root = document.getElementById("rp-toast-root");
    if (!root) return;
    var el = document.createElement("div");
    el.className = "toast align-items-center text-bg-" + (variant === "error" ? "danger" : variant === "success" ? "success" : "primary");
    el.setAttribute("role", "alert");
    el.innerHTML =
      '<div class="d-flex"><div class="toast-body">' +
      message +
      '</div><button type="button" class="btn-close btn-close-white me-2 m-auto" data-bs-dismiss="toast"></button></div>';
    root.appendChild(el);
    var t = new bootstrap.Toast(el, { delay: 4000 });
    t.show();
    el.addEventListener("hidden.bs.toast", function () {
      el.remove();
    });
  }

  window.rpShowToast = showToast;

  function itemApiUrl(id) {
    return "/api/item/" + id + "/";
  }

  function openLightbox(id) {
    var modalEl = document.getElementById("rp-lightbox");
    if (!modalEl) return;
    fetch(itemApiUrl(id), { credentials: "same-origin" })
      .then(function (r) {
        if (!r.ok) throw new Error("Failed to load item");
        return r.json();
      })
      .then(function (data) {
        var titleEl = document.getElementById("rp-lightbox-title");
        var imgEl = document.getElementById("lb-image");
        var metaEl = document.getElementById("lb-meta");
        var descEl = document.getElementById("lb-description");
        var audioEl = document.getElementById("lb-audio");
        titleEl.textContent = data.title || "";
        metaEl.textContent = [data.feed_title, data.author, data.published_at].filter(Boolean).join(" · ");
        descEl.innerHTML = data.description_html || "";
        if (data.image_url) {
          imgEl.src = data.image_url;
          imgEl.classList.remove("d-none");
        } else {
          imgEl.removeAttribute("src");
          imgEl.classList.add("d-none");
        }
        if (data.audio_url) {
          audioEl.classList.remove("d-none");
          audioEl.src = data.audio_url;
          if (data.audio_mime) audioEl.type = data.audio_mime;
        } else {
          audioEl.classList.add("d-none");
          audioEl.removeAttribute("src");
        }
        var modal = bootstrap.Modal.getOrCreateInstance(modalEl);
        modal.show();
      })
      .catch(function () {
        showToast("Could not load item details.", "error");
      });
  }

  document.addEventListener("click", function (ev) {
    if (ev.target.closest(".rss-star-btn")) return;
    var card = ev.target.closest(".rss-card, .rp-item-row");
    if (!card) return;
    if (ev.target.closest(".rss-zoom-btn")) {
      ev.preventDefault();
      ev.stopPropagation();
      openLightbox(card.dataset.itemId);
      return;
    }
    if (ev.target.closest(".rss-star-btn")) {
      ev.preventDefault();
      ev.stopPropagation();
      return;
    }
    var link = card.dataset.link;
    if (link) window.open(link, "_blank", "noopener");
  });

  document.addEventListener("keydown", function (ev) {
    var row = ev.target.closest && ev.target.closest(".rp-item-row");
    if (!row) return;
    if (ev.key === "Enter") {
      ev.preventDefault();
      var link = row.dataset.link;
      if (link) window.open(link, "_blank", "noopener");
    }
  });

  document.addEventListener("keydown", function (ev) {
    if (ev.target.closest("input, textarea, select, [contenteditable]")) return;
    if (ev.key === "/" && !ev.ctrlKey && !ev.metaKey) {
      ev.preventDefault();
      var s = document.getElementById("rp-search");
      if (s) s.focus();
    }
    if (ev.key === "s" || ev.key === "S") {
      var foc = document.activeElement && document.activeElement.closest(".rss-card");
      if (foc) {
        var btn = foc.querySelector(".rss-star-btn");
        if (btn) btn.click();
      }
    }
  });

  document.querySelectorAll(".rss-star-btn").forEach(function (btn) {
    btn.addEventListener("click", function (ev) {
      ev.preventDefault();
      ev.stopPropagation();
      var url = btn.dataset.url;
      if (!url) return;
      fetch(url, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "X-CSRFToken": csrf(),
          "Content-Type": "application/json",
        },
        body: "{}",
      })
        .then(function (r) {
          if (r.status === 403 || r.status === 404) throw new Error("auth");
          return r.json();
        })
        .then(function (data) {
          var on = data.starred;
          btn.dataset.starred = on ? "1" : "0";
          btn.setAttribute("aria-pressed", on ? "true" : "false");
          btn.querySelector(".star-glyph").textContent = on ? "★" : "☆";
          if (!window.matchMedia("(prefers-reduced-motion: reduce)").matches) {
            btn.classList.add("pop");
            setTimeout(function () {
              btn.classList.remove("pop");
            }, 300);
          }
        })
        .catch(function () {
          showToast("Sign in to save items.", "error");
        });
    });
  });

  function refreshUrl(url, btn) {
    if (!url) return;
    if (btn) {
      btn.classList.add("spinning");
      btn.setAttribute("aria-busy", "true");
    }
    fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": csrf(), "Content-Type": "application/json" },
      body: "{}",
    })
      .then(function (r) {
        return r.json().then(function (j) {
          return { ok: r.ok, status: r.status, body: j };
        });
      })
      .then(function (res) {
        if (btn) {
          btn.classList.remove("spinning");
          btn.removeAttribute("aria-busy");
        }
        if (res.status === 429) {
          showToast("Already refreshed recently.", "secondary");
          return;
        }
        if (!res.ok || !res.body.ok) {
          showToast((res.body && res.body.error) || "Refresh failed", "error");
          return;
        }
        var b = res.body;
        if (typeof b.created === "number") {
          showToast("+" + b.created + " new · ~" + (b.updated || 0) + " updated", "success");
        } else {
          showToast("Group refreshed.", "success");
        }
      })
      .catch(function () {
        if (btn) {
          btn.classList.remove("spinning");
          btn.removeAttribute("aria-busy");
        }
        showToast("Refresh failed.", "error");
      });
  }

  document.querySelectorAll(".js-refresh-feed").forEach(function (btn) {
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      refreshUrl(btn.dataset.url, btn);
    });
  });
  document.querySelectorAll(".js-refresh-group").forEach(function (btn) {
    btn.addEventListener("click", function (e) {
      e.preventDefault();
      refreshUrl(btn.dataset.url, btn);
    });
  });

  var lb = document.getElementById("rp-lightbox");
  if (lb) {
    lb.addEventListener("hidden.bs.modal", function () {
      var a = document.getElementById("lb-audio");
      if (a) {
        a.pause();
        a.removeAttribute("src");
      }
    });
  }

  document.querySelectorAll(".js-star-remove").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var row = btn.closest("[data-star-id]");
      fetch(btn.dataset.toggleUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-CSRFToken": csrf(), "Content-Type": "application/json" },
        body: "{}",
      }).then(function (r) {
        if (r.ok && row) row.remove();
      });
    });
  });

  document.querySelectorAll(".rp-star-note").forEach(function (el) {
    el.addEventListener("keydown", function (e) {
      if (e.key === "Enter") {
        e.preventDefault();
        el.blur();
      }
    });
    el.addEventListener("blur", function () {
      var row = el.closest("[data-note-url]");
      if (!row) return;
      var url = row.dataset.noteUrl;
      var text = (el.textContent || "").trim();
      fetch(url, {
        method: "POST",
        credentials: "same-origin",
        headers: { "X-CSRFToken": csrf(), "Content-Type": "application/json" },
        body: JSON.stringify({ note: text }),
      });
    });
  });
})();
