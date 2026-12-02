// On the Go — Motion Observer & Shared Alpine Stores

(function initScrollReveals() {
  const revealSelector = ".otg-reveal, .otg-reveal-left, .otg-reveal-scale";

  function revealAll() {
    document.querySelectorAll(revealSelector).forEach((el) => {
      el.classList.add("is-visible");
    });
  }

  document.addEventListener("DOMContentLoaded", () => {
    const prefersReduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (prefersReduced || !("IntersectionObserver" in window)) {
      revealAll();
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) {
            entry.target.classList.add("is-visible");
            observer.unobserve(entry.target);
          }
        });
      },
      { threshold: 0.12, rootMargin: "0px 0px -40px 0px" }
    );

    document.querySelectorAll(revealSelector).forEach((el) => observer.observe(el));
  });
})();

document.addEventListener("alpine:init", () => {
  Alpine.data("shipmentMode", () => ({
    shipmentModes: [
      {
        name: "Air Freight",
        code: "AIR",
        transit: "1–3 business days",
        summary:
          "Priority air cargo for urgent commercial parts, medical supplies, and time-critical documents with airport-to-door handling.",
        image:
          "https://www.ronishlogistics.com/wp-content/uploads/2023/09/Airfreight-delivery-services.jpg",
        specs: [
          "Auto-assigned AIR tracking prefix with customs pre-clearance",
          "Temperature-checked and fragile handling available on request",
          "Direct hub handover with timestamped scan checkpoints",
        ],
      },
      {
        name: "Sea Freight",
        code: "SEA",
        transit: "10–28 business days",
        summary:
          "Consolidated LCL and full-container FCL ocean freight for high-volume inventory, industrial machinery, and palletized stock.",
        image:
          "https://www.cevalogistics.com/_ipx/f_jpeg&s_5120x5840/images-spx/ratio_088_x_large_picture/Logistics-16_9.large_.medium_quality.jpg",
        specs: [
          "Auto-assigned SEA tracking prefix linked to bill of lading",
          "Port drayage, container seal verification, and bonded storage",
          "Cost-effective rate structure for heavy and bulk consignments",
        ],
      },
      {
        name: "Land Freight",
        code: "LAND",
        transit: "Same-day to 5 days",
        summary:
          "Scheduled regional trucking and city-to-city fleet dispatch for warehouse transfers, retail replenishment, and doorstep delivery.",
        image:
          "https://images.unsplash.com/photo-1601584115197-04ecc0da31d7?auto=format&fit=crop&w=1200&q=80",
        specs: [
          "Auto-assigned LAN tracking prefix with live fleet check-ins",
          "Dedicated vans, box trucks, and flatbed trailers by payload",
          "Signed proof of delivery locked automatically upon completion",
        ],
      },
    ],
  }));

  Alpine.data("serviceReason", () => ({
    serviceReasons: [
      {
        title: "Direct Route Dispatch",
        tag: "Operations",
        icon: "route",
        description:
          "Every consignment is routed across our air, sea, and road lanes with logged checkpoints at pickup, hub sorting, and final handover.",
        specs: [
          "Unique tracking ID generated per mode (AIR, SEA, LAN)",
          "Carrier reference numbers assigned automatically at booking",
          "Real-time status transitions from Pending to Enroute to Delivered",
        ],
      },
      {
        title: "Transparent Rate Estimates",
        tag: "Pricing",
        icon: "calculator",
        description:
          "Estimate delivery charges upfront by pickup zone, destination tier, package dimensions, weight, and optional insurance before dispatch.",
        specs: [
          "Clear base freight plus handling breakdown with no hidden surcharges",
          "Instant toggle for fragile handling, express speed, and packaging",
          "Commercial volume rates available for recurring fleet accounts",
        ],
      },
      {
        title: "Locked Delivery Records",
        tag: "Audit Trail",
        icon: "shield",
        description:
          "Once a package is signed and marked delivered, its transit record locks automatically so shippers and receivers share one accurate history.",
        specs: [
          "Timestamped location history recorded by dispatch operators",
          "Tamper-resistant completed records for billing and claims",
          "CSV export support for operations and accounting teams",
        ],
      },
    ],
  }));

  Alpine.data("rateAndTrackWidget", () => ({
    mode: "track",
    trackingId: "",
    trackingMode: "",
    trackError: "",

    pickup: "current_location",
    destination: "domestic",
    width: 30,
    height: 25,
    weight: 5,
    handling: "durable",
    express: false,
    insurance: false,
    packaging: false,
    estimate: null,

    submitTracking() {
      const cleaned = this.trackingId.trim().toUpperCase();
      if (!cleaned) {
        this.trackError = "Enter a tracking number to check shipment status.";
        return;
      }
      this.trackError = "";
      const params = new URLSearchParams({ tracking: cleaned });
      if (this.trackingMode) params.set("mode", this.trackingMode);
      window.location.href = `/shipment?${params.toString()}`;
    },

    stepValue(field, delta, min, max) {
      const next = Number(this[field]) + delta;
      this[field] = Math.min(max, Math.max(min, next));
      if (this.estimate) this.calculateEstimate();
    },

    calculateEstimate() {
      let pricing = {
        currency: "$",
        near_region: 18,
        domestic: 34,
        international: 88,
        pickup_fee: 8,
        per_kg_domestic: 2.8,
        per_kg_international: 6.5,
        fragile_fee: 12,
        express_domestic_fee: 18,
        express_intl_fee: 45,
        insurance_fee: 14,
        packaging_fee: 9,
      };
      try {
        const raw = document.getElementById("otg-site-pricing")?.textContent;
        if (raw) pricing = { ...pricing, ...JSON.parse(raw) };
      } catch (e) {}

      const baseByDest = {
        near_region: Number(pricing.near_region),
        domestic: Number(pricing.domestic),
        international: Number(pricing.international),
      };
      const pickupFee = this.pickup === "current_location" ? Number(pricing.pickup_fee) : 0;
      const volumetricWeight = (this.width * this.height * 20) / 5000;
      const billableKg = Math.max(this.weight, volumetricWeight);
      const weightCost =
        billableKg *
        (this.destination === "international"
          ? Number(pricing.per_kg_international)
          : Number(pricing.per_kg_domestic));
      const fragileFee = this.handling === "fragile" ? Number(pricing.fragile_fee) : 0;
      const expressFee = this.express
        ? this.destination === "international"
          ? Number(pricing.express_intl_fee)
          : Number(pricing.express_domestic_fee)
        : 0;
      const insuranceFee = this.insurance ? Number(pricing.insurance_fee) : 0;
      const packagingFee = this.packaging ? Number(pricing.packaging_fee) : 0;

      const total =
        (baseByDest[this.destination] || Number(pricing.domestic)) +
        pickupFee +
        weightCost +
        fragileFee +
        expressFee +
        insuranceFee +
        packagingFee;

      const etaMap = {
        near_region: this.express ? "Same day (4–6 hrs)" : "1 business day",
        domestic: this.express ? "1–2 business days" : "2–4 business days",
        international: this.express ? "2–4 business days" : "5–9 business days",
      };

      this.estimate = {
        currency: pricing.currency || "$",
        total: total.toFixed(2),
        billableKg: billableKg.toFixed(1),
        eta: etaMap[this.destination],
        base: ((baseByDest[this.destination] || Number(pricing.domestic)) + pickupFee).toFixed(2),
        extras: (fragileFee + expressFee + insuranceFee + packagingFee).toFixed(2),
      };
    },
  }));
});
