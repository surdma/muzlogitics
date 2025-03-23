import { Application } from "@hotwired/stimulus";
import * as fl from "flowbite";

const application = Application.start();

// reg controller
import NavbarController from "./controllers/navbar_controller";
application.register("navbar", NavbarController)