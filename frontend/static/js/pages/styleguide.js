import { byId } from "../core/dom.js";
import { showToast } from "../components/toast.js";

byId("styleguide-toast").addEventListener("click", () => showToast("Toast component rendered."));
byId("styleguide-open-dialog").addEventListener("click", () => byId("styleguide-dialog").showModal());
byId("styleguide-close-dialog").addEventListener("click", () => byId("styleguide-dialog").close());
