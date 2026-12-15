import { _t } from "@web/core/l10n/translation";

document.addEventListener("click", (event) => {
    const button = event.target.closest(".ejrf_show_password");
    if (!button) return;
    const input = document.getElementById("password");
    const show = input.type === "password";
    input.type = show ? "text" : "password";
    button.setAttribute("aria-pressed", String(show));
    button.setAttribute("aria-label", show ? _t("Hide password") : _t("Show password"));
    button.querySelector(".ejrf_show_text").hidden = show;
    button.querySelector(".ejrf_hide_text").hidden = !show;
});

// Prevent accidental repeated submissions while the server processes a request.
document.addEventListener("submit", (event) => {
    const form = event.target;
    if (!form.matches(".ejrf_detail_form, .ejrf_request_form")) return;
    if (form.dataset.submitting) {
        event.preventDefault();
        return;
    }
    form.dataset.submitting = "true";
    form.setAttribute("aria-busy", "true");
    const button = form.querySelector('[type="submit"]');
    if (button) {
        button.dataset.originalLabel = button.textContent;
        button.disabled = true;
        button.textContent = _t("Sending…");
    }
});

window.addEventListener("pageshow", () => {
    document.querySelectorAll("form[data-submitting]").forEach(form => {
        delete form.dataset.submitting;
        form.removeAttribute("aria-busy");
        const button = form.querySelector('[type="submit"]');
        if (button) {
            button.disabled = false;
            button.textContent = button.dataset.originalLabel || _t("Send request");
        }
    });
});
