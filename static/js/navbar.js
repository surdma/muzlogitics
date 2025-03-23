document.addEventListener("alpine:init", () => {
    Alpine.data("navbar", () => ({
      pages: [
        { name: "Home", link: "/" },
        { name: "Our Service", link: "service" },
        { name: "FAQ", link: "faq" },
        { name: "Track Shipment", link: "shipment" },
        { name: "Contact", link: "contact" }
      ]
    }));
  });
  