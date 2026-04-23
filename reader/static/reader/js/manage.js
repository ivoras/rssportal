(function () {
  "use strict";

  var root = document.getElementById("rp-groups-root");
  if (!root) return;

  function csrf() {
    var m = document.querySelector('meta[name="csrf-token"]');
    return m ? m.getAttribute("content") : "";
  }

  function postJson(url, body) {
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: {
        "X-CSRFToken": csrf(),
        "Content-Type": "application/json",
      },
      body: JSON.stringify(body || {}),
    });
  }

  function postForm(url, formData) {
    return fetch(url, {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": csrf() },
      body: formData,
    });
  }

  root.querySelectorAll(".js-rename-group").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var name = window.prompt("New group name");
      if (!name || !name.trim()) return;
      postJson(btn.dataset.url, { name: name.trim() }).then(function (r) {
        if (r.ok) location.reload();
        else alert("Could not rename.");
      });
    });
  });

  root.querySelectorAll(".js-delete-group-form").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm('Delete group "' + form.dataset.name + '" and all its feeds?')) {
        e.preventDefault();
      }
    });
  });

  root.querySelectorAll(".js-delete-feed-form").forEach(function (form) {
    form.addEventListener("submit", function (e) {
      if (!window.confirm("Remove this feed?")) e.preventDefault();
    });
  });

  root.querySelectorAll(".js-move-feed").forEach(function (sel) {
    sel.addEventListener("change", function () {
      var li = sel.closest("li");
      if (!li) return;
      var fid = parseInt(sel.dataset.feedId || li.dataset.feedId, 10);
      var newGid = parseInt(sel.value, 10);
      var url = li.dataset.moveUrl;
      postJson(url, { group_id: newGid }).then(function (r) {
        if (r.ok) location.reload();
        else alert("Move failed.");
      });
    });
  });

  var reorderGroupsUrl = root.dataset.reorderGroupsUrl;
  var reorderFeedsUrl = root.dataset.reorderFeedsUrl;

  var dragGroup = null;
  var dragFeedLi = null;

  root.querySelectorAll(".group-handle").forEach(function (h) {
    h.addEventListener("mousedown", function () {
      var card = h.closest(".group-card");
      if (card) card.setAttribute("draggable", "true");
    });
  });
  root.querySelectorAll(".group-card").forEach(function (card) {
    card.addEventListener("dragstart", function (e) {
      dragGroup = card;
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", "group");
    });
    card.addEventListener("dragend", function () {
      card.removeAttribute("draggable");
      dragGroup = null;
    });
    card.addEventListener("dragover", function (e) {
      if (!dragGroup || dragGroup === card) return;
      e.preventDefault();
    });
    card.addEventListener("drop", function (e) {
      e.preventDefault();
      if (!dragGroup || dragGroup === card) return;
      root.insertBefore(dragGroup, card);
      var order = Array.from(root.querySelectorAll(".group-card")).map(function (n) {
        return parseInt(n.dataset.groupId, 10);
      });
      postJson(reorderGroupsUrl, { order: order }).then(function (r) {
        if (r.ok) location.reload();
      });
    });
  });

  root.querySelectorAll(".feed-handle").forEach(function (h) {
    h.addEventListener("mousedown", function () {
      var li = h.closest("li[data-feed-id]");
      if (li) li.setAttribute("draggable", "true");
    });
  });

  root.querySelectorAll(".feed-list").forEach(function (ul) {
    ul.addEventListener("dragover", function (e) {
      e.preventDefault();
      ul.classList.add("drop-target");
    });
    ul.addEventListener("dragleave", function () {
      ul.classList.remove("drop-target");
    });
    ul.addEventListener("drop", function (e) {
      e.preventDefault();
      ul.classList.remove("drop-target");
      if (!dragFeedLi) return;
      var targetGid = parseInt(ul.dataset.groupId, 10);
      var sourceUl = dragFeedLi.closest(".feed-list");
      var sourceGid = parseInt(sourceUl.dataset.groupId, 10);
      var ref = e.target.closest("li[data-feed-id]");
      if (ref && ref !== dragFeedLi) {
        ul.insertBefore(dragFeedLi, ref);
      } else {
        ul.appendChild(dragFeedLi);
      }
      if (targetGid !== sourceGid) {
        postJson(dragFeedLi.dataset.moveUrl, { group_id: targetGid }).then(function (r) {
          if (r.ok) location.reload();
        });
      } else {
        var order = Array.from(ul.querySelectorAll("li[data-feed-id]")).map(function (li) {
          return parseInt(li.dataset.feedId, 10);
        });
        postJson(reorderFeedsUrl, { group_id: targetGid, order: order }).then(function (r) {
          if (r.ok) location.reload();
        });
      }
    });
  });

  root.querySelectorAll("li[data-feed-id]").forEach(function (li) {
    li.addEventListener("dragstart", function (e) {
      dragFeedLi = li;
      e.dataTransfer.effectAllowed = "move";
      e.dataTransfer.setData("text/plain", "feed");
    });
    li.addEventListener("dragend", function () {
      li.removeAttribute("draggable");
      dragFeedLi = null;
    });
  });
})();
