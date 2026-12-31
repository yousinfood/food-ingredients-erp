(function () {
  var list = document.getElementById("delivery-order-list");
  if (!list) return;

  var form = document.getElementById("delivery-form");
  var checkboxes = list.querySelectorAll("[data-order-checkbox]");
  var countEl = document.getElementById("selected-count");
  var openBtn = document.getElementById("open-confirm-btn");
  var modal = document.getElementById("confirm-modal");
  var postponeModal = document.getElementById("postpone-remaining-modal");
  var cancelBtn = document.getElementById("confirm-cancel-btn");
  var submitBtn = document.getElementById("confirm-submit-btn");
  var rescheduleUrl = form && form.getAttribute("data-reschedule-url");
  var fromDate = form && form.getAttribute("data-trip-date");
  var csrf = form && form.querySelector("[name=csrfmiddlewaretoken]");
  var submitting = false;
  var postponeDaysInput = document.getElementById("postpone-days-input");
  var postponeIdsWrap = document.getElementById("postpone-ids-wrap");
  var dragId = null;

  function selectedCards() {
    return Array.prototype.filter.call(list.querySelectorAll("[data-order-card]"), function (card) {
      var cb = card.querySelector("[data-order-checkbox]");
      return cb && cb.checked;
    });
  }

  function uncheckedCards() {
    return Array.prototype.filter.call(list.querySelectorAll("[data-order-card]"), function (card) {
      var cb = card.querySelector("[data-order-checkbox]");
      return cb && !cb.checked;
    });
  }

  function renumberSequences() {
    var cards = list.querySelectorAll("[data-order-card]");
    cards.forEach(function (card, index) {
      var el = card.querySelector("[data-seq-label]");
      if (el) el.textContent = String(index + 1);
    });
  }

  function refreshUI() {
    var selected = selectedCards();
    countEl.textContent = "已選 " + selected.length + " 張訂單";
    openBtn.disabled = selected.length === 0;
    list.querySelectorAll("[data-order-card]").forEach(function (card) {
      var cb = card.querySelector("[data-order-checkbox]");
      card.classList.toggle("delivery-order-card--selected", cb && cb.checked);
    });
    renumberSequences();
  }

  function removeCard(card) {
    if (card && card.parentNode) card.parentNode.removeChild(card);
    refreshUI();
  }

  function postponeViaApi(orderId, days, onDone) {
    if (!rescheduleUrl || !csrf) {
      onDone(new Error("設定錯誤"));
      return;
    }
    var body = new URLSearchParams();
    body.set("order_id", String(orderId));
    body.set("days", String(days));
    body.set("from_date", fromDate || "");
    fetch(rescheduleUrl, {
      method: "POST",
      headers: { "X-CSRFToken": csrf.value },
      body: body,
      credentials: "same-origin",
    })
      .then(function (r) { return r.json(); })
      .then(function (data) {
        if (!data.ok) onDone(new Error(data.error || "無法延期"));
        else onDone(null);
      })
      .catch(function () { onDone(new Error("沒有網路")); });
  }

  var uncheckModal = document.getElementById("uncheck-postpone-modal");
  var pendingUncheck = { card: null, cb: null };

  function closeUncheckModal() {
    if (uncheckModal) uncheckModal.hidden = true;
    if (pendingUncheck.cb) pendingUncheck.cb.checked = true;
    pendingUncheck = { card: null, cb: null };
  }

  list.querySelectorAll("[data-order-checkbox]").forEach(function (cb) {
    cb.addEventListener("change", function () {
      if (cb.checked) {
        refreshUI();
        return;
      }
      pendingUncheck = { card: cb.closest("[data-order-card]"), cb: cb };
      cb.checked = true;
      if (uncheckModal) uncheckModal.hidden = false;
    });
  });

  document.querySelectorAll("[data-uncheck-days]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var days = btn.getAttribute("data-uncheck-days");
      var card = pendingUncheck.card;
      var cb = pendingUncheck.cb;
      if (!card || !cb) return;
      var orderId = cb.value;
      postponeViaApi(orderId, days, function (err) {
        if (err) {
          alert(err.message);
          closeUncheckModal();
          return;
        }
        if (uncheckModal) uncheckModal.hidden = true;
        removeCard(card);
        pendingUncheck = { card: null, cb: null };
      });
    });
  });

  var uncheckCancel = document.getElementById("uncheck-postpone-cancel");
  if (uncheckCancel) uncheckCancel.addEventListener("click", closeUncheckModal);

  document.getElementById("select-all-btn").addEventListener("click", function () {
    checkboxes.forEach(function (cb) { cb.checked = true; });
    refreshUI();
  });

  list.querySelectorAll("[data-order-card]").forEach(function (card) {
    card.setAttribute("draggable", "true");
    card.addEventListener("dragstart", function (e) {
      dragId = card.getAttribute("data-order-id");
      card.classList.add("delivery-order-card--dragging");
      e.dataTransfer.effectAllowed = "move";
    });
    card.addEventListener("dragend", function () {
      card.classList.remove("delivery-order-card--dragging");
      dragId = null;
      renumberSequences();
    });
    card.addEventListener("dragover", function (e) {
      e.preventDefault();
      e.dataTransfer.dropEffect = "move";
    });
    card.addEventListener("drop", function (e) {
      e.preventDefault();
      if (!dragId) return;
      var dragged = list.querySelector('[data-order-id="' + dragId + '"]');
      var target = card;
      if (!dragged || dragged === target) return;
      list.insertBefore(dragged, dragged.compareDocumentPosition(target) & Node.DOCUMENT_POSITION_FOLLOWING ? target : target.nextSibling);
      renumberSequences();
    });
  });

  function fillPostponeRemaining(days) {
    if (!postponeIdsWrap || !postponeDaysInput) return;
    postponeIdsWrap.innerHTML = "";
    uncheckedCards().forEach(function (card) {
      var cb = card.querySelector("[data-order-checkbox]");
      if (!cb) return;
      var input = document.createElement("input");
      input.type = "hidden";
      input.name = "postpone_order_ids";
      input.value = cb.value;
      postponeIdsWrap.appendChild(input);
    });
    postponeDaysInput.value = String(days);
  }

  function openTripConfirmModal() {
    var selected = selectedCards();
    document.getElementById("confirm-order-count").textContent = "共 " + selected.length + " 張訂單";
    document.getElementById("confirm-customer-count").textContent = "共 " + selected.length + " 站";
    modal.hidden = false;
  }

  if (openBtn) {
    openBtn.addEventListener("click", function () {
      var remaining = uncheckedCards();
      if (remaining.length > 0 && postponeModal) {
        document.getElementById("postpone-remaining-count").textContent = String(remaining.length);
        postponeModal.hidden = false;
        return;
      }
      openTripConfirmModal();
    });
  }

  document.querySelectorAll("[data-postpone-remaining-days]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var days = btn.getAttribute("data-postpone-remaining-days");
      var remaining = uncheckedCards();
      fillPostponeRemaining(days);
      remaining.forEach(function (card) { removeCard(card); });
      if (postponeModal) postponeModal.hidden = true;
      openTripConfirmModal();
    });
  });

  var postponeRemainingCancel = document.getElementById("postpone-remaining-cancel");
  if (postponeRemainingCancel) {
    postponeRemainingCancel.addEventListener("click", function () {
      if (postponeModal) postponeModal.hidden = true;
    });
  }

  if (cancelBtn) {
    cancelBtn.addEventListener("click", function () {
      modal.hidden = true;
    });
  }

  if (form) {
    form.addEventListener("submit", function () {
      if (submitting) return false;
      list.querySelectorAll("[data-order-checkbox]").forEach(function (cb) {
        if (!cb.checked) cb.disabled = true;
      });
      submitting = true;
      submitBtn.disabled = true;
      openBtn.disabled = true;
    });
  }

  checkboxes.forEach(function (cb) { cb.checked = true; });
  refreshUI();
})();