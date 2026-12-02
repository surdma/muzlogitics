// On the Go — Enterprise Fleet & Freight Command Console

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(";").shift();
  return "";
}

document.addEventListener("alpine:init", () => {
  Alpine.data("otgAdminConsole", () => ({
    activeTab: "overview",
    sidebarOpen: false,
    globalSearch: "",
    operatorName: "Admin",
    operatorRole: "Staff Operator",

    // Live Database Collections
    shipments: [],
    invoices: [],
    expenses: [],
    vehicles: [],
    drivers: [],
    messages: [],
    shippers: [],
    receivers: [],
    staff: [],
    faqs: [],
    auditLogs: [],
    siteConfig: {},

    // Filters, Pagination & Fleet Map State
    shipmentStatusFilter: "ALL",
    shipmentModeFilter: "ALL",
    shipmentPage: 1,
    shipmentPageSize: 10,
    financeSubTab: "invoices",
    invoiceStatusFilter: "ALL",
    fleetStatusFilter: "ALL",
    selectedFleetUnit: null,
    accountSubTab: "shippers",
    chatChannel: "general",

    // Chart.js & Mapbox Instances
    pnlChart: null,
    modeChart: null,
    expenseChart: null,
    fleetMap: null,
    fleetMapStyle: "dark",
    fleetMapViewMode: "3d",
    fleetTrafficOn: false,
    mapboxEnv: { token: "", style: "mapbox://styles/mapbox/dark-v11" },

    // Modals & Dialogs
    showShipmentModal: false,
    showCheckpointModal: false,
    showReceiptModal: false,
    showPaymentModal: false,
    showExpenseModal: false,
    showVehicleModal: false,
    showDriverModal: false,
    showAccountModal: false,
    showFaqModal: false,
    confirmDialog: {
      open: false,
      title: "",
      message: "",
      confirmLabel: "Confirm",
      onConfirm: null,
    },

    // Active Targets
    receiptShipment: null,
    receiptInvoice: null,
    checkpointTarget: null,
    paymentTarget: null,
    saving: false,

    // Forms
    newShipment: {
      shipper_id: "",
      shipper_name: "",
      receiver_id: "",
      receiver_name: "",
      origin: "",
      origin_lat: "",
      origin_lng: "",
      destination: "",
      destination_lat: "",
      destination_lng: "",
      product: "",
      shipment_mode: "AIR",
      payment_mode: "ONLINE",
      status: "PENDING",
      weight: 5,
      package_count: 1,
      total_freight: 120,
      eta_days: 3,
      carrier: "On the Go Fleet Dispatch",
      comments: "",
    },
    checkpointForm: { location: "", latitude: "", longitude: "", status: "ENROUTE", updated_by: "", remarks: "" },
    geoSuggestions: { origin: [], destination: [], checkpoint: [] },
    geoTimer: null,
    paymentForm: { amount: 0, payment_method: "ONLINE", notes: "" },
    expenseForm: { category: "FUEL", vendor: "", amount: 0, reference: "", vehicle_id: "", notes: "" },
    vehicleForm: { unit_code: "", mode: "LAND", vehicle_type: "", registration_no: "", capacity_kg: 5000, assigned_corridor: "", fuel_level_pct: 90 },
    driverForm: { full_name: "", phone: "", license_number: "", vehicle_id: "" },
    chatForm: { body: "", shipment_ref: "", priority: "NORMAL" },
    newAccount: { type: "shipper", name: "", phone: "", address: "" },
    faqForm: { id: null, title: "", description: "" },

    // Accessible Toast Queue
    toasts: [],

    init() {
      try {
        const raw = document.getElementById("otg-console-data")?.textContent || "{}";
        const data = JSON.parse(raw);
        this.shipments = data.shipments || [];
        this.invoices = data.invoices || [];
        this.expenses = data.expenses || [];
        this.vehicles = data.vehicles || [];
        this.drivers = data.drivers || [];
        this.messages = data.messages || [];
        this.shippers = data.shippers || [];
        this.receivers = data.receivers || [];
        this.staff = data.staff || [];
        this.faqs = data.faqs || [];
        this.auditLogs = data.audit_logs || [];
        this.siteConfig = data.site_config || {};
        this.operatorName = data.operator_name || "Admin";
        this.operatorRole = data.operator_role || "Staff Operator";
        const mbRaw = document.getElementById("otg-mapbox-env")?.textContent;
        if (mbRaw) this.mapboxEnv = JSON.parse(mbRaw);
      } catch (e) {
        this.notify("Could not load operations data.", "error");
      }

      const hash = window.location.hash.replace("#", "");
      const validTabs = ["overview", "shipments", "fleet", "finance", "chat", "accounts", "cms", "audit"];
      if (validTabs.includes(hash)) this.activeTab = hash;

      this.$nextTick(() => {
        this.renderCharts();
        if (this.activeTab === "fleet") this.initFleetMap();
      });
      this.$watch("activeTab", (tab) => {
        window.history.replaceState(null, "", `#${tab}`);
        this.sidebarOpen = false;
        if (tab === "overview" || tab === "finance") {
          this.$nextTick(() => this.renderCharts());
        }
        if (tab === "fleet") {
          this.$nextTick(() => this.initFleetMap());
        }
      });
    },

    initFleetMap() {
      if (typeof window.OtgMapEngine === "undefined") return;
      if (!document.getElementById("otg-fleet-command-map")) return;
      if (!this.fleetMap) {
        this.fleetMap = new window.OtgMapEngine("otg-fleet-command-map", {
          token: this.mapboxEnv.token,
          style: this.mapboxEnv.style,
        });
      }
      setTimeout(() => {
        this.fleetMap.resize();
        this.fleetMap.renderFleet(this.filteredFleetVehicles, (v) => {
          this.selectedFleetUnit = v;
        });
        if (!this.selectedFleetUnit && this.vehicles.length) {
          this.selectedFleetUnit = this.vehicles[0];
        }
      }, 120);
    },

    get filteredFleetVehicles() {
      if (this.fleetStatusFilter === "ALL") return this.vehicles;
      return this.vehicles.filter((v) => v.status === this.fleetStatusFilter);
    },

    setFleetStatusFilter(status) {
      this.fleetStatusFilter = status;
      if (this.fleetMap) {
        this.fleetMap.renderFleet(this.filteredFleetVehicles, (v) => {
          this.selectedFleetUnit = v;
        });
      }
    },

    selectFleetUnit(v) {
      this.selectedFleetUnit = v;
      if (this.fleetMap && v.current_lat != null && v.current_lng != null) {
        this.fleetMap.flyTo(v.current_lat, v.current_lng, 15.5);
      }
    },

    setFleetMapViewMode(mode) {
      this.fleetMapViewMode = mode;
      if (this.fleetMap) this.fleetMap.setViewMode(mode);
    },

    switchFleetMapStyle(preset) {
      this.fleetMapStyle = preset;
      if (this.fleetMap) this.fleetMap.setStyle(preset);
    },

    toggleFleetTraffic() {
      if (this.fleetMap) this.fleetTrafficOn = this.fleetMap.toggleTraffic();
    },

    get paginatedShipments() {
      const start = (this.shipmentPage - 1) * Number(this.shipmentPageSize);
      return this.filteredShipments.slice(start, start + Number(this.shipmentPageSize));
    },

    get totalShipmentPages() {
      return Math.max(1, Math.ceil(this.filteredShipments.length / Number(this.shipmentPageSize)));
    },

    focusVehicleOnMap(v) {
      if (!this.fleetMap) this.initFleetMap();
      if (this.fleetMap && v.current_lat != null && v.current_lng != null) {
        this.fleetMap.flyTo(v.current_lat, v.current_lng, 15.5);
        document.getElementById("otg-fleet-command-map")?.scrollIntoView({ behavior: "smooth", block: "center" });
      }
    },

    notify(message, tone = "success") {
      const id = Date.now() + Math.random();
      this.toasts.push({ id, message, tone });
      setTimeout(() => {
        this.toasts = this.toasts.filter((t) => t.id !== id);
      }, 4200);
    },

    dismissToast(id) {
      this.toasts = this.toasts.filter((t) => t.id !== id);
    },

    get currency() {
      return this.siteConfig.currency_symbol || "₦";
    },

    get kpis() {
      const total = this.shipments.length;
      const enroute = this.shipments.filter((s) => s.status === "ENROUTE").length;
      const delivered = this.shipments.filter((s) => s.status === "DELIVERED").length;
      const pending = this.shipments.filter((s) => s.status === "PENDING").length;

      const billedRevenue = this.invoices.reduce((a, i) => a + Number(i.total_amount || 0), 0);
      const collectedCash = this.invoices.reduce((a, i) => a + Number(i.amount_paid || 0), 0);
      const outstandingAr = this.invoices.reduce((a, i) => a + Number(i.balance_due || 0), 0);
      const totalExpenses = this.expenses.reduce((a, e) => a + Number(e.amount || 0), 0);
      const netMargin = collectedCash - totalExpenses;
      const marginPct = collectedCash > 0 ? Math.round((netMargin / collectedCash) * 100) : 0;

      const activeVehicles = this.vehicles.filter((v) => v.status !== "MAINTENANCE").length;
      const totalWeight = this.shipments.reduce((a, s) => a + Number(s.weight || 0), 0);

      return {
        total,
        enroute,
        delivered,
        pending,
        billedRevenue,
        collectedCash,
        outstandingAr,
        totalExpenses,
        netMargin,
        marginPct,
        activeVehicles,
        totalWeight,
      };
    },

    get filteredShipments() {
      const q = this.globalSearch.trim().toLowerCase();
      return this.shipments.filter((s) => {
        const statusOk = this.shipmentStatusFilter === "ALL" || s.status === this.shipmentStatusFilter;
        const modeOk = this.shipmentModeFilter === "ALL" || s.shipment_mode === this.shipmentModeFilter;
        const queryOk =
          !q ||
          s.tracking_number.toLowerCase().includes(q) ||
          s.shipper_name.toLowerCase().includes(q) ||
          s.receiver_name.toLowerCase().includes(q) ||
          s.origin.toLowerCase().includes(q) ||
          s.destination.toLowerCase().includes(q) ||
          s.product.toLowerCase().includes(q);
        return statusOk && modeOk && queryOk;
      });
    },

    get filteredInvoices() {
      const q = this.globalSearch.trim().toLowerCase();
      return this.invoices.filter((inv) => {
        const stOk = this.invoiceStatusFilter === "ALL" || inv.status === this.invoiceStatusFilter;
        const qOk =
          !q ||
          inv.invoice_number.toLowerCase().includes(q) ||
          inv.tracking_number.toLowerCase().includes(q) ||
          inv.shipper_name.toLowerCase().includes(q);
        return stOk && qOk;
      });
    },

    get channelMessages() {
      return this.messages.filter((m) => m.channel === this.chatChannel);
    },

    get activeTransitShipments() {
      return this.shipments.filter((s) => s.status !== "DELIVERED");
    },

    formatMoney(val) {
      return `${this.currency}${Number(val || 0).toLocaleString(undefined, {
        minimumFractionDigits: 2,
        maximumFractionDigits: 2,
      })}`;
    },

    statusBadgeClass(status) {
      if (status === "DELIVERED" || status === "PAID" || status === "ACTIVE" || status === "ON_DUTY")
        return "bg-emerald-50 text-emerald-800 border-emerald-200";
      if (status === "ENROUTE" || status === "DISPATCHED" || status === "IN_TRANSIT" || status === "PARTIAL")
        return "bg-orange-50 text-[#C2410C] border-orange-200";
      if (status === "OVERDUE" || status === "MAINTENANCE" || status === "URGENT")
        return "bg-red-50 text-red-800 border-red-200";
      return "bg-amber-50 text-amber-800 border-amber-200";
    },

    statusDotClass(status) {
      if (status === "DELIVERED" || status === "PAID" || status === "ACTIVE") return "bg-emerald-600";
      if (status === "ENROUTE" || status === "DISPATCHED" || status === "PARTIAL") return "bg-[#EA580C]";
      if (status === "OVERDUE" || status === "MAINTENANCE") return "bg-red-600";
      return "bg-amber-500";
    },

    // =========================================================================
    // Enterprise Charts (Overview P&L + Mode Mix + Expense Breakdown)
    // =========================================================================
    renderCharts() {
      if (typeof Chart === "undefined") return;

      const pnlCanvas = document.getElementById("otg-pnl-chart");
      if (pnlCanvas) {
        if (this.pnlChart) this.pnlChart.destroy();
        const modes = ["AIR", "SEA", "LAND"];
        const revByMode = modes.map((m) =>
          this.shipments.filter((s) => s.shipment_mode === m).reduce((a, b) => a + Number(b.total_freight || 0), 0)
        );
        const expTotal = this.kpis.totalExpenses;
        const expSplit = [expTotal * 0.35, expTotal * 0.25, expTotal * 0.4];

        this.pnlChart = new Chart(pnlCanvas, {
          type: "bar",
          data: {
            labels: ["Air Freight", "Sea Freight", "Land Fleet"],
            datasets: [
              {
                label: `Freight Revenue (${this.currency})`,
                data: revByMode,
                backgroundColor: "#EA580C",
                borderRadius: 6,
                maxBarThickness: 40,
              },
              {
                label: `Allocated OpEx (${this.currency})`,
                data: expSplit.map((v) => Number(v.toFixed(2))),
                backgroundColor: "#292524",
                borderRadius: 6,
                maxBarThickness: 40,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: {
              legend: { position: "top", align: "end", labels: { usePointStyle: true, color: "#44403C", font: { size: 11 } } },
              tooltip: { backgroundColor: "#1C1917", padding: 10, cornerRadius: 8 },
            },
            scales: {
              y: { beginAtZero: true, grid: { color: "#E7E5E4" }, ticks: { color: "#57534E", font: { family: "JetBrains Mono, monospace", size: 11 } } },
              x: { grid: { display: false }, ticks: { color: "#1C1917", font: { size: 12, weight: "600" } } },
            },
          },
        });
      }

      const modeCanvas = document.getElementById("otg-mode-chart");
      if (modeCanvas) {
        if (this.modeChart) this.modeChart.destroy();
        const counts = [
          this.shipments.filter((s) => s.status === "DELIVERED").length,
          this.shipments.filter((s) => s.status === "ENROUTE").length,
          this.shipments.filter((s) => s.status === "PENDING").length,
        ];
        this.modeChart = new Chart(modeCanvas, {
          type: "doughnut",
          data: {
            labels: ["Delivered (Locked)", "Enroute", "Pending Intake"],
            datasets: [
              {
                data: counts.some((c) => c > 0) ? counts : [1, 1, 1],
                backgroundColor: ["#15803D", "#EA580C", "#D97706"],
                borderColor: "#FFFFFF",
                borderWidth: 3,
              },
            ],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "66%",
            plugins: {
              legend: { position: "bottom", labels: { usePointStyle: true, padding: 14, color: "#44403C", font: { size: 11 } } },
            },
          },
        });
      }

      const expCanvas = document.getElementById("otg-expense-chart");
      if (expCanvas) {
        if (this.expenseChart) this.expenseChart.destroy();
        const map = {};
        this.expenses.forEach((e) => {
          map[e.category_label] = (map[e.category_label] || 0) + Number(e.amount || 0);
        });
        const labels = Object.keys(map);
        const vals = Object.values(map);
        this.expenseChart = new Chart(expCanvas, {
          type: "bar",
          data: {
            labels: labels.length ? labels : ["No expenses logged"],
            datasets: [
              {
                label: `Expenses (${this.currency})`,
                data: vals.length ? vals : [0],
                backgroundColor: "#1C1917",
                borderRadius: 6,
                maxBarThickness: 32,
              },
            ],
          },
          options: {
            indexAxis: "y",
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
              x: { beginAtZero: true, grid: { color: "#E7E5E4" }, ticks: { font: { family: "JetBrains Mono, monospace", size: 11 } } },
              y: { grid: { display: false }, ticks: { color: "#1C1917", font: { size: 11 } } },
            },
          },
        });
      }
    },

    // =========================================================================
    // API Helpers & Mutations
    // =========================================================================
    async postJson(url, body) {
      const res = await fetch(url, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          "X-CSRFToken": getCookie("csrftoken"),
        },
        body: JSON.stringify(body),
      });
      const json = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(json.error || "Request failed.");
      return json;
    },

    openNewShipmentModal() {
      this.geoSuggestions = { origin: [], destination: [], checkpoint: [] };
      this.newShipment = {
        shipper_id: this.shippers[0]?.id ? String(this.shippers[0].id) : "",
        shipper_name: "",
        receiver_id: this.receivers[0]?.id ? String(this.receivers[0].id) : "",
        receiver_name: "",
        origin: "",
        origin_lat: "",
        origin_lng: "",
        destination: "",
        destination_lat: "",
        destination_lng: "",
        product: "",
        shipment_mode: "AIR",
        payment_mode: "ONLINE",
        status: "PENDING",
        weight: 5,
        package_count: 1,
        total_freight: 120,
        eta_days: 3,
        carrier: "On the Go Fleet Dispatch",
        comments: "",
      };
      this.showShipmentModal = true;
    },

    searchGeo(field, query) {
      clearTimeout(this.geoTimer);
      const q = (query || "").trim();
      if (q.length < 2) {
        this.geoSuggestions[field] = [];
        return;
      }
      this.geoTimer = setTimeout(async () => {
        try {
          const res = await fetch(`/dashboard/api/geo/search/?q=${encodeURIComponent(q)}`);
          if (!res.ok) return;
          const data = await res.json();
          this.geoSuggestions[field] = data.results || [];
        } catch (e) {}
      }, 240);
    },

    pickGeo(field, item) {
      if (field === "origin") {
        this.newShipment.origin = item.label;
        this.newShipment.origin_lat = item.lat;
        this.newShipment.origin_lng = item.lng;
      } else if (field === "destination") {
        this.newShipment.destination = item.label;
        this.newShipment.destination_lat = item.lat;
        this.newShipment.destination_lng = item.lng;
      } else if (field === "checkpoint") {
        this.checkpointForm.location = item.label;
        this.checkpointForm.latitude = item.lat;
        this.checkpointForm.longitude = item.lng;
      }
      this.geoSuggestions[field] = [];
    },

    captureDeviceGpsForCheckpoint() {
      if (!navigator.geolocation) {
        this.notify("Geolocation is not supported by this browser.", "error");
        return;
      }
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          this.checkpointForm.latitude = Number(pos.coords.latitude.toFixed(6));
          this.checkpointForm.longitude = Number(pos.coords.longitude.toFixed(6));
          if (!this.checkpointForm.location.trim()) {
            this.checkpointForm.location = `Live GPS (${this.checkpointForm.latitude}, ${this.checkpointForm.longitude})`;
          }
          this.notify("Device GPS coordinates captured.");
        },
        () => this.notify("Location permission denied or unavailable.", "error"),
        { enableHighAccuracy: true, timeout: 8000 }
      );
    },

    async submitNewShipment() {
      this.saving = true;
      try {
        const res = await this.postJson("/dashboard/api/shipments/create/", this.newShipment);
        this.shipments.unshift(res.shipment);
        if (res.invoice) this.invoices.unshift(res.invoice);
        this.showShipmentModal = false;
        this.notify(`Shipment ${res.shipment.tracking_number} + Invoice ${res.invoice?.invoice_number} created.`);
        this.$nextTick(() => this.renderCharts());
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    openCheckpointModal(shipment) {
      if (shipment.status === "DELIVERED") {
        this.notify("Delivered shipments are locked.", "error");
        return;
      }
      this.checkpointTarget = shipment;
      this.geoSuggestions.checkpoint = [];
      this.checkpointForm = {
        location: shipment.destination || "",
        latitude: "",
        longitude: "",
        status: shipment.status === "PENDING" ? "ENROUTE" : "DELIVERED",
        updated_by: this.operatorName,
        remarks: "",
      };
      this.showCheckpointModal = true;
    },

    async submitCheckpoint() {
      if (!this.checkpointTarget) return;
      this.saving = true;
      try {
        const res = await this.postJson(`/dashboard/api/shipments/${this.checkpointTarget.id}/checkpoint/`, this.checkpointForm);
        const idx = this.shipments.findIndex((s) => s.id === res.shipment.id);
        if (idx !== -1) this.shipments[idx] = res.shipment;
        this.showCheckpointModal = false;
        this.notify(`Checkpoint saved for ${res.shipment.tracking_number} (${res.shipment.status}).`);
        this.$nextTick(() => this.renderCharts());
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    askDeleteShipment(shipment) {
      if (shipment.status === "DELIVERED") return;
      this.confirmDialog = {
        open: true,
        title: `Delete shipment ${shipment.tracking_number}?`,
        message: "This permanently removes the shipment, its checkpoint history, and linked invoice.",
        confirmLabel: "Delete Shipment",
        onConfirm: async () => {
          try {
            await this.postJson(`/dashboard/api/shipments/${shipment.id}/delete/`, {});
            this.shipments = this.shipments.filter((s) => s.id !== shipment.id);
            this.invoices = this.invoices.filter((i) => i.shipment_id !== shipment.id);
            this.notify(`Shipment ${shipment.tracking_number} deleted.`);
            this.$nextTick(() => this.renderCharts());
          } catch (err) {
            this.notify(err.message, "error");
          } finally {
            this.confirmDialog.open = false;
          }
        },
      };
    },

    openReceipt(shipment) {
      this.receiptShipment = shipment;
      this.receiptInvoice = this.invoices.find((i) => i.shipment_id === shipment.id) || null;
      this.showReceiptModal = true;
    },

    openReceiptByInvoice(inv) {
      this.receiptInvoice = inv;
      this.receiptShipment = this.shipments.find((s) => s.id === inv.shipment_id) || null;
      this.showReceiptModal = true;
    },

    printReceipt() {
      window.print();
    },

    openPaymentModal(inv) {
      this.paymentTarget = inv;
      this.paymentForm = {
        amount: inv.balance_due,
        payment_method: inv.payment_method || "ONLINE",
        notes: inv.notes || "",
      };
      this.showPaymentModal = true;
    },

    async submitPayment() {
      if (!this.paymentTarget) return;
      this.saving = true;
      try {
        const res = await this.postJson(`/dashboard/api/invoices/${this.paymentTarget.id}/payment/`, this.paymentForm);
        const idx = this.invoices.findIndex((i) => i.id === res.invoice.id);
        if (idx !== -1) this.invoices[idx] = res.invoice;
        this.showPaymentModal = false;
        this.notify(`Payment recorded on ${res.invoice.invoice_number} (${res.invoice.status}).`);
        this.$nextTick(() => this.renderCharts());
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    async submitExpense() {
      this.saving = true;
      try {
        const res = await this.postJson("/dashboard/api/expenses/create/", this.expenseForm);
        this.expenses.unshift(res.expense);
        this.showExpenseModal = false;
        this.expenseForm = { category: "FUEL", vendor: "", amount: 0, reference: "", vehicle_id: "", notes: "" };
        this.notify(`Expense logged (${res.expense.category_label}).`);
        this.$nextTick(() => this.renderCharts());
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    askDeleteExpense(exp) {
      this.confirmDialog = {
        open: true,
        title: `Delete expense (${exp.vendor})?`,
        message: `Remove ${this.formatMoney(exp.amount)} from the operating expense ledger?`,
        confirmLabel: "Delete Expense",
        onConfirm: async () => {
          try {
            await this.postJson(`/dashboard/api/expenses/${exp.id}/delete/`, {});
            this.expenses = this.expenses.filter((e) => e.id !== exp.id);
            this.notify("Expense removed.");
            this.$nextTick(() => this.renderCharts());
          } catch (err) {
            this.notify(err.message, "error");
          } finally {
            this.confirmDialog.open = false;
          }
        },
      };
    },

    async submitVehicle() {
      this.saving = true;
      try {
        const res = await this.postJson("/dashboard/api/vehicles/create/", this.vehicleForm);
        this.vehicles.push(res.vehicle);
        this.showVehicleModal = false;
        this.vehicleForm = { unit_code: "", mode: "LAND", vehicle_type: "", registration_no: "", capacity_kg: 5000, assigned_corridor: "", fuel_level_pct: 90 };
        this.notify(`Fleet unit ${res.vehicle.unit_code} added.`);
        if (this.fleetMap) this.fleetMap.renderFleet(this.vehicles);
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    async cycleVehicleStatus(v, nextStatus) {
      try {
        const res = await this.postJson(`/dashboard/api/vehicles/${v.id}/update/`, { status: nextStatus });
        const idx = this.vehicles.findIndex((item) => item.id === res.vehicle.id);
        if (idx !== -1) this.vehicles[idx] = res.vehicle;
        this.notify(`${res.vehicle.unit_code} set to ${res.vehicle.status}.`);
        if (this.fleetMap) this.fleetMap.renderFleet(this.vehicles);
      } catch (err) {
        this.notify(err.message, "error");
      }
    },

    async submitDriver() {
      this.saving = true;
      try {
        const res = await this.postJson("/dashboard/api/drivers/create/", this.driverForm);
        this.drivers.push(res.driver);
        this.showDriverModal = false;
        this.driverForm = { full_name: "", phone: "", license_number: "", vehicle_id: "" };
        this.notify(`Driver ${res.driver.full_name} registered.`);
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    async sendChatMessage() {
      if (!this.chatForm.body.trim()) return;
      this.saving = true;
      try {
        const res = await this.postJson("/dashboard/api/chat/send/", {
          channel: this.chatChannel,
          body: this.chatForm.body,
          shipment_ref: this.chatForm.shipment_ref,
          priority: this.chatForm.priority,
        });
        this.messages.push(res.message);
        this.chatForm.body = "";
        this.chatForm.shipment_ref = "";
        this.chatForm.priority = "NORMAL";
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    openAccountModal(type = "shipper") {
      this.newAccount = { type, name: "", phone: "", address: "" };
      this.showAccountModal = true;
    },

    async submitNewAccount() {
      this.saving = true;
      try {
        const res = await this.postJson("/dashboard/api/accounts/create/", this.newAccount);
        if (res.type === "receiver") this.receivers.unshift(res.account);
        else this.shippers.unshift(res.account);
        this.showAccountModal = false;
        this.notify(`${res.type === "receiver" ? "Receiver" : "Shipper"} "${res.account.name}" added.`);
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    openFaqModal(existing = null) {
      this.faqForm = existing
        ? { id: existing.id, title: existing.title, description: existing.description }
        : { id: null, title: "", description: "" };
      this.showFaqModal = true;
    },

    async submitFaq() {
      this.saving = true;
      try {
        const res = await this.postJson("/dashboard/api/faqs/save/", this.faqForm);
        const idx = this.faqs.findIndex((f) => f.id === res.faq.id);
        if (idx !== -1) this.faqs[idx] = res.faq;
        else this.faqs.unshift(res.faq);
        this.showFaqModal = false;
        this.notify("FAQ published to /faq.");
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },

    askDeleteFaq(faq) {
      this.confirmDialog = {
        open: true,
        title: "Delete this FAQ entry?",
        message: `"${faq.title}" will be removed from /faq immediately.`,
        confirmLabel: "Delete FAQ",
        onConfirm: async () => {
          try {
            await this.postJson(`/dashboard/api/faqs/${faq.id}/delete/`, {});
            this.faqs = this.faqs.filter((f) => f.id !== faq.id);
            this.notify("FAQ removed.");
          } catch (err) {
            this.notify(err.message, "error");
          } finally {
            this.confirmDialog.open = false;
          }
        },
      };
    },

    async saveSiteConfig() {
      this.saving = true;
      try {
        const res = await this.postJson("/dashboard/api/site-config/save/", this.siteConfig);
        this.siteConfig = res.site_config;
        this.notify("Storefront branding, pricing, and billing rules published live.");
      } catch (err) {
        this.notify(err.message, "error");
      } finally {
        this.saving = false;
      }
    },
  }));
});
