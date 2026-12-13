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
        button.disabled = true;
        button.textContent = "Enviando…";
    }
});

window.addEventListener("pageshow", () => {
    document.querySelectorAll("form[data-submitting]").forEach(form => {
        delete form.dataset.submitting;
        form.removeAttribute("aria-busy");
        const button = form.querySelector('[type="submit"]');
        if (button) {
            button.disabled = false;
            button.textContent = "Enviar solicitud";
        }
    });
});
