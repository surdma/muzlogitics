import { Controller } from "@hotwired/stimulus";

export default class extends Controller {
    static targets = ["navlinks"];

    connect() {
        const pages = ["Home", "Our Service", "FAQ",  "Track Shipment", "Contact"];
        this.navlinksTarget.innerHTML = pages.map(page => `
            <li><a href="#" class="block py-2 px-3 text-gray-900 rounded-sm hover:bg-gray-100 md:hover:bg-transparent md:hover:text-blue-700 md:p-0 md:dark:hover:text-blue-500 dark:text-white dark:hover:bg-gray-700 dark:hover:text-white md:dark:hover:bg-transparent dark:border-gray-700">${page}</a></li>
        `).join("");
    }
}