// Reporte de hoy: el trabajador lo revisa y lo envía a su jefe por WhatsApp.
// El portal reenvía la petición a ms-notificaciones, que usa WAHA para enviarlo.
const $ = (selector) => document.querySelector(selector);

const reportButton = $("#report-button");
const reportPreview = $("#report-preview");
const reportComment = $("#report-comment");
const reportStatus = $("#report-status");
const reportCounter = $("#report-counter");
const reportCsrf = document.querySelector("meta[name='csrf-token']")?.content;
const reportBase = document.body.dataset.basePath || ""; // /c/N si es otra cuenta

let previewText = "";
let todaysForecasts = [];
let selectedFolio = null; // null = todos los tandeos de hoy

function reportMode() {
    return document.querySelector('input[name="report-mode"]:checked')?.value || "todos";
}

// --- Formato de WhatsApp (*negritas*, _cursivas_, ~tachado~) ----------------
function escapeHtml(text) {
    return text.replace(/[&<>"']/g, (char) => ({
        "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;",
    })[char]);
}

function whatsappHtml(text) {
    const before = "(^|[\\s(¿¡>])";
    const after = "(?=$|[\\s.,;:!?)<])";
    return escapeHtml(text)
        .replace(new RegExp(`${before}\\*([^*\\n]+?)\\*${after}`, "gm"), "$1<strong>$2</strong>")
        .replace(new RegExp(`${before}_([^_\\n]+?)_${after}`, "gm"), "$1<em>$2</em>")
        .replace(new RegExp(`${before}~([^~\\n]+?)~${after}`, "gm"), "$1<s>$2</s>");
}

function nameWords(name) {
    const particles = new Set(["de", "del", "la", "las", "los", "y"]);
    return (name || "").split(/\s+/).filter((word) => word && !particles.has(word.toLowerCase()));
}

function shortName(name) {
    const words = nameWords(name);
    if (words.length <= 2) return words.join(" ");
    return `${words[0]} ${words.length <= 3 ? words[1] : words[words.length - 2]}`;
}

function initials(name) {
    const words = nameWords(name);
    if (!words.length) return "JF";
    if (words.length === 1) return words[0].slice(0, 2).toUpperCase();
    const surname = words.length <= 3 ? words[1] : words[words.length - 2];
    return (words[0][0] + surname[0]).toUpperCase();
}

function setText(selector, value) {
    const node = $(selector);
    if (node) node.textContent = value;
}

// --- Vista previa ----------------------------------------------------------
function renderPreview() {
    const comment = reportComment.value.trim();
    let text = previewText;
    if (comment && text) {
        text = text.replace("\n\n_Enviado desde H2Optima_", `\n\n📝 *Comentario:* ${comment}\n\n_Enviado desde H2Optima_`);
    }
    reportPreview.innerHTML = text ? whatsappHtml(text) : "Cargando vista previa…";
    reportCounter.textContent = `${reportComment.value.length}/500`;
    const now = new Date();
    setText("#phone-time", now.toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit", hour12: false }));
}

function setStatus(message, kind) {
    reportStatus.textContent = message;
    reportStatus.className = `report-status ${kind || ""}`;
}

function showBoss(boss) {
    const name = boss ? boss.nombre_completo : "Sin jefe con WhatsApp";
    const short = initials(boss ? boss.nombre_completo : "");
    setText("#report-boss", boss ? shortName(name) : "Sin número");
    setText("#report-boss-name", name);
    setText("#report-boss-phone", boss && boss.whatsapp ? `+${boss.whatsapp} · Jefatura` : "Jefatura");
    setText("#phone-name", boss ? name : "Jefatura");
    setText("#report-boss-avatar", short);
    setText("#phone-avatar", short);
}

function showForecastCount(count) {
    setText("#report-count", count);
    setText("#rx-step-count", count === 1 ? "1 folio hoy" : `${count} folios hoy`);
    const step = document.querySelector('[data-step="pronosticos"]');
    const check = $("#rx-check-folios");
    if (step) step.classList.toggle("is-done", count > 0);
    if (step) step.classList.toggle("is-warn", count === 0);
    if (check) {
        check.classList.toggle("is-ok", count > 0);
        check.classList.toggle("is-warn", count === 0);
        check.textContent = count > 0
            ? `${count} folio${count === 1 ? "" : "s"} de pronóstico de hoy`
            : "Sin pronósticos hoy (puedes enviarlo igual)";
    }
}

function shortDate(iso) {
    const [year, month, day] = String(iso).slice(0, 10).split("-");
    return `${day}/${month}/${year}`;
}

// Lista de tandeos de hoy para elegir uno.
function renderFolios() {
    const box = $("#rx-folios");
    if (!box) return;
    box.innerHTML = "";
    [...todaysForecasts].reverse().forEach((item) => { // el más reciente arriba
        const option = document.createElement("label");
        option.className = "rx-folio";

        const radio = document.createElement("input");
        radio.type = "radio";
        radio.name = "report-folio";
        radio.value = item.id;
        radio.checked = item.id === selectedFolio;
        radio.addEventListener("change", () => {
            selectedFolio = item.id;
            loadPreview();
        });

        const main = document.createElement("span");
        main.className = "rx-folio__main";
        const title = document.createElement("strong");
        title.textContent = `Folio #${item.id} · ${item.zona.nombre}`;
        const detail = document.createElement("small");
        const mode = item.modo === "manual" ? "manual" : "automático";
        detail.textContent = `Para el ${shortDate(item.fecha_objetivo)} · ${mode}`;
        main.append(title, detail);
        if (item.llave) {
            const valve = document.createElement("span");
            valve.className = "rx-folio__valve";
            valve.textContent = `🚰 Llave abierta ${item.llave}`;
            main.append(valve);
        }

        const side = document.createElement("span");
        side.className = "rx-folio__side";
        const volume = document.createElement("b");
        volume.textContent = `${Number(item.demanda_m3).toLocaleString("es-MX", { maximumFractionDigits: 0 })} m³`;
        const tag = document.createElement("span");
        tag.className = `rx-folio__tag ${item.presion}`;
        tag.textContent = `presión ${item.presion}`;
        side.append(volume, tag);

        option.append(radio, main, side);
        box.append(option);
    });
}

function updateModeTexts() {
    const count = todaysForecasts.length;
    setText("#rx-mode-all", count
        ? `${count} tandeo${count === 1 ? "" : "s"} de hoy en un solo mensaje`
        : "Hoy no has generado pronósticos");
    const oneLabel = $("#rx-mode-one-label");
    const oneInput = oneLabel?.querySelector("input");
    if (oneInput) oneInput.disabled = count === 0;
    if (oneLabel) oneLabel.classList.toggle("is-disabled", count === 0);
    setText("#rx-mode-one", count ? "Escoge el tandeo que quieres mandar" : "Genera un pronóstico primero");

    const single = reportMode() === "uno" && selectedFolio;
    const button = reportButton.querySelector("span");
    if (button) button.textContent = single ? `Enviar tandeo #${selectedFolio}` : "Enviar reporte de hoy";
    const check = $("#rx-check-folios");
    if (check && single) {
        check.classList.add("is-ok");
        check.classList.remove("is-warn");
        const chosen = todaysForecasts.find((item) => item.id === selectedFolio);
        check.textContent = chosen && chosen.llave
            ? `Solo el folio #${selectedFolio} con su tiempo de llave (${chosen.llave})`
            : `Solo el folio #${selectedFolio}`;
    }
}

async function loadPreview() {
    try {
        const single = reportMode() === "uno" && selectedFolio;
        const url = single
            ? `${reportBase}/portal-api/reporte/vista-previa/?folio=${encodeURIComponent(selectedFolio)}`
            : reportBase + "/portal-api/reporte/vista-previa/";
        const response = await fetch(url);
        const data = await response.json();
        if (!response.ok) throw new Error(data.detalle || "No se pudo preparar el reporte.");
        previewText = data.texto;
        todaysForecasts = data.pronosticos || [];
        showForecastCount(data.pronosticos_hoy);
        showBoss(data.jefe);
        renderFolios();
        updateModeTexts();
        if (data.jefe) {
            reportButton.disabled = false;
        } else {
            reportButton.disabled = true;
            setStatus(data.aviso_jefe || "Tu jefe todavía no registra su WhatsApp.", "error");
        }
        renderPreview();
    } catch (error) {
        reportPreview.textContent = error.message;
        reportButton.disabled = true;
    }
}

// Todos los tandeos o uno solo.
document.querySelectorAll('input[name="report-mode"]').forEach((input) => {
    input.addEventListener("change", () => {
        const box = $("#rx-folios");
        if (reportMode() === "uno") {
            if (!selectedFolio && todaysForecasts.length) {
                selectedFolio = todaysForecasts[todaysForecasts.length - 1].id; // el más reciente
            }
            if (box) box.hidden = false;
        } else {
            selectedFolio = null;
            if (box) box.hidden = true;
        }
        loadPreview();
    });
});

// --- Comentarios rápidos ---------------------------------------------------
document.querySelectorAll("[data-chip]").forEach((chip) => {
    chip.addEventListener("click", () => {
        const current = reportComment.value.trim();
        const addition = chip.dataset.chip;
        reportComment.value = current ? `${current} ${addition}` : addition;
        reportComment.focus();
        reportComment.setSelectionRange(reportComment.value.length, reportComment.value.length);
        renderPreview();
    });
});

reportComment.addEventListener("input", renderPreview);
document.addEventListener("h2o:pronostico-generado", loadPreview);

// --- Enviar ----------------------------------------------------------------
function markSent(time) {
    const state = $("#rx-state");
    if (state) {
        state.className = "rx-state-big is-done";
        state.innerHTML = `<span class="rx-state-big__icon">✓</span><div><strong>Enviado a las ${time}</strong><small>Tu jefe ya lo tiene en WhatsApp.</small></div>`;
    }
    const step = $("#rx-step-send");
    if (step) {
        step.classList.add("is-done");
        step.querySelector("small").textContent = `Listo ${time}`;
    }
    document.querySelectorAll("#rx-steps li").forEach((item) => item.classList.remove("is-current"));
}

reportButton.addEventListener("click", async () => {
    // Si en otra pestaña se entró con otra cuenta, no se manda nada.
    if (window.H2OSession && !(await window.H2OSession.stillMine())) return;
    reportButton.disabled = true;
    reportButton.classList.add("is-loading");
    setStatus("Enviando por WhatsApp…");
    try {
        const response = await fetch(reportBase + "/portal-api/reporte/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": reportCsrf,
                "X-H2O-Usuario": document.body.dataset.sessionUser || "",
            },
            body: JSON.stringify({
                comentario: reportComment.value.trim(),
                folio: reportMode() === "uno" ? selectedFolio : null,
            }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detalle || "No se pudo enviar el reporte.");
        const simulated = data.mensaje.estado === "simulado";
        const time = new Date().toLocaleTimeString("es-MX", { hour: "2-digit", minute: "2-digit", hour12: false });
        markSent(time);
        reportButton.classList.add("is-sent");
        setStatus(
            simulated
                ? "Reporte guardado en modo simulado (WhatsApp no está conectado)."
                : `✓ Reporte enviado por WhatsApp a ${data.mensaje.destinatario.nombre_completo}.`,
            "ok",
        );
        reportComment.value = "";
        renderPreview();
        // Actualiza el historial de mensajes de la página.
        window.setTimeout(() => window.location.reload(), 2500);
    } catch (error) {
        setStatus(error.message, "error");
    } finally {
        reportButton.disabled = false;
        reportButton.classList.remove("is-loading");
    }
});

loadPreview();
