/*
 * Guardia de sesión por pestaña.
 *
 * El navegador guarda UNA sola sesión por dirección (por ejemplo
 * localhost:8080).  Si en otra pestaña se entra con otra cuenta, esta
 * pestaña ya no es de la persona que la abrió.  En lugar de cambiar de
 * usuario sin avisar, se detiene la navegación y se muestra un aviso.
 *
 * Para tener jefe y operador abiertos a la vez se usan dos direcciones:
 * localhost:PUERTO y 127.0.0.1:PUERTO (cada una guarda su propia sesión).
 */
(function () {
    "use strict";

    const body = document.body;
    const myId = body.dataset.sessionUser || "";
    if (!myId) return;

    const myName = body.dataset.sessionName || "tu cuenta";
    const myRole = body.dataset.sessionRole === "jefe" ? "jefe" : "operador";
    const statusUrl = body.dataset.sessionUrl || "/cuenta/sesion/";
    const logoutUrl = body.dataset.logoutUrl || "/cuenta/cerrar-sesion/";
    let overlay = null;

    function otherAddress() {
        const port = window.location.port ? ":" + window.location.port : "";
        const host = window.location.hostname === "127.0.0.1" ? "localhost" : "127.0.0.1";
        return window.location.protocol + "//" + host + port;
    }

    function csrfToken() {
        const meta = document.querySelector('meta[name="csrf-token"]');
        if (meta) return meta.content;
        const input = document.querySelector('input[name="csrfmiddlewaretoken"]');
        return input ? input.value : "";
    }

    function el(tag, attrs, text) {
        const node = document.createElement(tag);
        Object.entries(attrs || {}).forEach(([key, value]) => node.setAttribute(key, value));
        if (text) node.textContent = text;
        return node;
    }

    function showConflict(current) {
        if (overlay) return;
        const otherName = current && current.id
            ? (current.nombre || "otra cuenta") + (current.rol === "jefe" ? " (jefe)" : " (operador)")
            : null;

        overlay = el("div", { class: "session-guard", role: "alertdialog", "aria-modal": "true" });
        const card = el("div", { class: "session-guard__card" });
        card.appendChild(el("p", { class: "session-guard__eyebrow" }, "Cambio de cuenta detectado"));
        card.appendChild(el("h2", {}, otherName
            ? "En otra pestaña se entró como " + otherName + "."
            : "La sesión de esta pestaña se cerró en otra pestaña."));
        card.appendChild(el("p", {}, "Esta pestaña era de " + myName + " (" + myRole + "). "
            + "Para no mandar nada con la cuenta equivocada, H2Optima detuvo esta pestaña."));

        const tip = el("p", { class: "session-guard__tip" });
        tip.appendChild(document.createTextNode("Para tener jefe y operador abiertos al mismo tiempo, abre uno en "));
        tip.appendChild(el("strong", {}, window.location.host));
        tip.appendChild(document.createTextNode(" y el otro en "));
        tip.appendChild(el("strong", {}, otherAddress().replace(/^https?:\/\//, "")));
        tip.appendChild(document.createTextNode(". Cada dirección guarda su propia sesión."));
        card.appendChild(tip);

        const actions = el("div", { class: "session-guard__actions" });
        const openOther = el("a", {
            class: "session-guard__primary",
            href: otherAddress() + "/cuenta/acceso/",
            target: "_blank",
            rel: "noopener",
        }, "Entrar como " + myName + " en " + otherAddress().replace(/^https?:\/\//, ""));
        actions.appendChild(openOther);

        if (otherName) {
            const keep = el("button", { type: "button" }, "Seguir aquí como " + otherName);
            keep.addEventListener("click", () => window.location.reload());
            actions.appendChild(keep);
        }

        const form = el("form", { method: "post", action: logoutUrl });
        form.appendChild(el("input", { type: "hidden", name: "csrfmiddlewaretoken", value: csrfToken() }));
        form.appendChild(el("button", { type: "submit" },
            otherName ? "Cerrar esa sesión y volver a entrar" : "Volver a entrar"));
        actions.appendChild(form);
        card.appendChild(actions);

        overlay.appendChild(card);
        document.body.appendChild(overlay);
        openOther.focus();
    }

    async function currentSession() {
        try {
            const response = await fetch(statusUrl, {
                credentials: "same-origin",
                cache: "no-store",
                headers: { Accept: "application/json" },
            });
            if (!response.ok) return null;
            return await response.json();
        } catch (error) {
            return null; // Sin red no se bloquea nada; el servidor sigue validando.
        }
    }

    async function stillMine() {
        const current = await currentSession();
        if (current === null) return true;
        if (String(current.id || "") === myId) return true;
        showConflict(current);
        return false;
    }

    // 1) Aviso inmediato cuando otra pestaña de esta misma dirección inicia sesión.
    let channel = null;
    if ("BroadcastChannel" in window) {
        channel = new BroadcastChannel("h2optima-sesion");
        channel.addEventListener("message", (event) => {
            if (event.data && String(event.data.id) !== myId) stillMine();
        });
        channel.postMessage({ id: myId });
    }

    // 2) Al volver a esta pestaña.
    document.addEventListener("visibilitychange", () => {
        if (document.visibilityState === "visible") stillMine();
    });
    window.addEventListener("focus", () => { stillMine(); });

    // 3) Antes de ir a otra página o enviar un formulario.
    document.addEventListener("click", async (event) => {
        const link = event.target.closest("a[href]");
        if (!link || overlay && overlay.contains(link)) return;
        if (link.target === "_blank" || event.ctrlKey || event.metaKey || event.shiftKey) return;
        const url = new URL(link.href, window.location.href);
        if (url.origin !== window.location.origin || url.hash && url.pathname === window.location.pathname) return;
        event.preventDefault();
        if (await stillMine()) window.location.href = link.href;
    }, true);

    document.addEventListener("submit", async (event) => {
        const form = event.target;
        if (form.dataset.sessionChecked === "1" || overlay && overlay.contains(form)) return;
        if (form.action && form.action.indexOf(logoutUrl) !== -1) return;
        // El servidor rechaza el envío si la sesión ya es de otra cuenta.
        if ((form.method || "").toLowerCase() === "post" && !form.querySelector('input[name="_h2o_usuario"]')) {
            form.appendChild(el("input", { type: "hidden", name: "_h2o_usuario", value: myId }));
        }
        event.preventDefault();
        event.stopPropagation(); // que ningún otro script envíe antes de revisar
        const submitter = event.submitter;
        if (await stillMine()) {
            form.dataset.sessionChecked = "1";
            if (form.requestSubmit) form.requestSubmit(submitter || undefined);
            else form.submit();
            window.setTimeout(() => { delete form.dataset.sessionChecked; }, 0);
        }
    }, true);

    // Para que los scripts que mandan reportes por fetch también puedan preguntar.
    window.H2OSession = { stillMine: stillMine, userId: myId };
})();
