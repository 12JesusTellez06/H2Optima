const toggle = document.querySelector("#access-toggle");
const card = document.querySelector("#access-card");

toggle?.addEventListener("change", () => {
    card.classList.toggle("is-register", toggle.checked);
});

document.querySelectorAll("[data-password-toggle]").forEach((button) => {
    button.addEventListener("click", () => {
        const input = button.closest(".password-field").querySelector("input");
        const visible = input.type === "text";
        input.type = visible ? "password" : "text";
        button.textContent = visible ? "Ver" : "Ocultar";
        button.setAttribute("aria-label", visible ? "Mostrar contraseña" : "Ocultar contraseña");
    });
});

document.querySelectorAll("[data-copy]").forEach((button) => {
    button.addEventListener("click", async () => {
        await navigator.clipboard.writeText(button.dataset.copy);
        button.textContent = "Copiado";
        window.setTimeout(() => { button.textContent = "Copiar"; }, 1400);
    });
});
