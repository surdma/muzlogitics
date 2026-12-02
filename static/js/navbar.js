document.addEventListener("alpine:init", () => {
  Alpine.data("navbar", () => ({
    mobileOpen: false,
    quickTrack: "",
    currentPath: window.location.pathname.replace(/\/+$/, "") || "/",
    pages: [
      { name: "Home", link: "/" },
      { name: "Services", link: "/service" },
      { name: "Track Shipment", link: "/shipment" },
      { name: "FAQ", link: "/faq" },
      { name: "About", link: "/about" },
      { name: "Contact", link: "/contact" },
    ],
    isActive(link) {
      const normalized = link.replace(/\/+$/, "") || "/";
      return this.currentPath === normalized;
    },
    submitQuickTrack() {
      const code = this.quickTrack.trim();
      if (!code) {
        window.location.href = "/shipment";
        return;
      }
      window.location.href = `/shipment?tracking=${encodeURIComponent(code)}`;
    },
  }));
});
