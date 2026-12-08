/* MINZA Interactive UI Helpers */

document.addEventListener("DOMContentLoaded", () => {
  if (window.lucide) {
    window.lucide.createIcons();
  }

  // Mobile navigation drawer
  const navToggle = document.getElementById("nav-toggle");
  const mobileMenu = document.getElementById("mobile-menu");
  if (navToggle && mobileMenu) {
    navToggle.addEventListener("click", () => {
      mobileMenu.classList.toggle("open");
    });
  }

  // Dismissible flash alerts
  document.querySelectorAll("[data-dismiss-alert]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const alertBox = btn.closest(".alert");
      if (alertBox) alertBox.remove();
    });
  });

  // Loading feedback on submit buttons
  document.querySelectorAll("form[data-loading-form]").forEach((form) => {
    form.addEventListener("submit", () => {
      const submitBtn = form.querySelector('button[type="submit"], input[type="submit"]');
      if (submitBtn && !submitBtn.disabled) {
        submitBtn.classList.add("is-loading");
        submitBtn.dataset.originalText = submitBtn.textContent;
        if (submitBtn.tagName === "BUTTON") {
          submitBtn.textContent = "Processing...";
        }
      }
    });
  });

  // Confirmation modal for destructive forms
  const modal = document.getElementById("confirm-modal");
  const modalTitle = document.getElementById("confirm-modal-title");
  const modalBody = document.getElementById("confirm-modal-body");
  const modalConfirm = document.getElementById("confirm-modal-submit");
  const modalCancel = document.getElementById("confirm-modal-cancel");
  let pendingForm = null;

  if (modal && modalConfirm && modalCancel) {
    document.querySelectorAll("form[data-confirm]").forEach((form) => {
      form.addEventListener("submit", (e) => {
        if (form.dataset.confirmed === "true") return;
        e.preventDefault();
        pendingForm = form;
        modalTitle.textContent = form.dataset.confirmTitle || "Confirm Action";
        modalBody.textContent = form.dataset.confirm || "Are you sure you want to continue?";
        modal.classList.add("open");
      });
    });

    modalCancel.addEventListener("click", () => {
      modal.classList.remove("open");
      pendingForm = null;
    });

    modal.addEventListener("click", (e) => {
      if (e.target === modal) {
        modal.classList.remove("open");
        pendingForm = null;
      }
    });

    modalConfirm.addEventListener("click", () => {
      if (pendingForm) {
        pendingForm.dataset.confirmed = "true";
        pendingForm.submit();
      }
      modal.classList.remove("open");
    });
  }

  // Geolocation "Near Me" button on /stations
  const locateBtn = document.getElementById("use-location-btn");
  if (locateBtn) {
    locateBtn.addEventListener("click", () => {
      if (!navigator.geolocation) {
        alert("Geolocation is not supported by your browser.");
        return;
      }
      locateBtn.disabled = true;
      locateBtn.textContent = "Locating...";
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const url = new URL(window.location.href);
          url.searchParams.set("lat", pos.coords.latitude.toFixed(6));
          url.searchParams.set("lng", pos.coords.longitude.toFixed(6));
          url.searchParams.set("sort", "distance");
          window.location.href = url.toString();
        },
        () => {
          locateBtn.disabled = false;
          locateBtn.textContent = "Use My Location";
          alert("Unable to retrieve your location. Please check browser location permissions.");
        },
        { timeout: 8000 }
      );
    });
  }
});

// Leaflet Map Renderer for Station Discovery
window.initMinzaDiscoveryMap = function (containerId, stations) {
  const el = document.getElementById(containerId);
  if (!el || typeof L === "undefined") return;

  const defaultCenter = [11.0168, 76.9558]; // Coimbatore center
  const map = L.map(containerId).setView(defaultCenter, 12);

  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  if (!stations || stations.length === 0) return;

  const bounds = [];
  stations.forEach((s) => {
    const color = s.available_chargers > 0 && s.status === "active" ? "#10b981" : "#6b7280";
    const marker = L.circleMarker([s.latitude, s.longitude], {
      radius: 9,
      fillColor: color,
      color: "#ffffff",
      weight: 2.5,
      opacity: 1,
      fillOpacity: 0.95,
    }).addTo(map);

    const priceLabel = s.min_price !== null ? `From &#8377;${s.min_price.toFixed(2)}/kWh` : "Tariff N/A";
    const distLabel = s.distance_km !== null ? `<div style="font-size:12px;color:#047857;margin-top:2px;">${s.distance_km} km away</div>` : "";
    marker.bindPopup(`
      <div style="font-family:inherit;min-width:190px;">
        <div style="font-weight:700;font-size:13.5px;margin-bottom:3px;">${s.name}</div>
        <div style="font-size:12px;color:#4b5563;margin-bottom:6px;">${s.address}</div>
        <div style="font-size:12px;font-weight:600;color:#111827;">${s.available_chargers}/${s.total_chargers} available &middot; ${priceLabel}</div>
        ${distLabel}
        <div style="margin-top:8px;">
          <a href="/stations/${s.id}" style="color:#059669;font-weight:600;font-size:12.5px;">View Station &rarr;</a>
        </div>
      </div>
    `);
    bounds.push([s.latitude, s.longitude]);
  });

  if (bounds.length === 1) {
    map.setView(bounds[0], 14);
  } else if (bounds.length > 1) {
    map.fitBounds(bounds, { padding: [32, 32] });
  }
};

// Leaflet Map Renderer for Single Station Details
window.initMinzaSingleMap = function (containerId, station) {
  const el = document.getElementById(containerId);
  if (!el || typeof L === "undefined" || !station) return;

  const map = L.map(containerId).setView([station.latitude, station.longitude], 15);
  L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap contributors",
  }).addTo(map);

  L.circleMarker([station.latitude, station.longitude], {
    radius: 10,
    fillColor: "#10b981",
    color: "#ffffff",
    weight: 3,
    opacity: 1,
    fillOpacity: 1,
  })
    .addTo(map)
    .bindPopup(`<strong>${station.name}</strong><br>${station.address}`)
    .openPopup();
};
