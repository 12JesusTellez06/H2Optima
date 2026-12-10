// Prefijo de la pestaña (/c/N cuando hay otra cuenta abierta a la vez).
const dashBase = document.body.dataset.basePath || "";
const form = document.querySelector("#prediction-form");
const button = document.querySelector("#predict-button");
const modelChip = document.querySelector("#model-chip");
const emptyResult = document.querySelector("#empty-result");
const result = document.querySelector("#prediction-result");
const errorResult = document.querySelector("#error-result");
const manualFields = document.querySelector("#manual-fields");
const modeInputs = document.querySelectorAll("input[name='modo']");
const autoBadge = document.querySelector(".auto-badge");
const automationList = document.querySelector(".automation-list");
const csrfToken = document.querySelector("meta[name='csrf-token']")?.content;

function localISO(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
}

const today = new Date();
const tomorrow = new Date(today);
tomorrow.setDate(tomorrow.getDate() + 1);
const requestedDate = new URLSearchParams(window.location.search).get("fecha");
form.elements.fecha.value = requestedDate || localISO(tomorrow);

function updateCaptureMode() {
    const manual = form.elements.modo.value === "manual";
    manualFields.hidden = !manual;
    manualFields.querySelectorAll("input").forEach((input) => {
        input.disabled = !manual;
        input.required = manual;
    });
    autoBadge.textContent = manual ? "✎ Captura del operador" : "⚡ 11 variables automáticas";
    automationList.classList.toggle("automation-disabled", manual);
}

modeInputs.forEach((input) => input.addEventListener("change", updateCaptureMode));
updateCaptureMode();

async function loadModelStatus() {
    try {
        const response = await fetch(dashBase + "/portal-api/modelo/");
        const data = await response.json();
        if (!response.ok || !data.disponible) throw new Error(data.detalle || "Modelo no disponible");
        modelChip.innerHTML = "<i></i> Modelo en línea";
        modelChip.className = "status-chip status-ready";
        document.querySelector("#metric-r2").textContent = Number(data.metricas_prueba.R2).toFixed(3);
        document.querySelector("#metric-mape").textContent = `${Number(data.metricas_prueba.MAPE_pct).toFixed(2)} %`;
    } catch (_error) {
        modelChip.innerHTML = "<i></i> Modelo no disponible";
        modelChip.className = "status-chip status-error";
    }
}

function metric(label, value) {
    return `<div><span>${label}</span><strong>${value}</strong></div>`;
}

function displayPrediction(data) {
    emptyResult.hidden = true;
    errorResult.hidden = true;
    result.hidden = false;
    document.querySelector("#forecast-id").textContent = `Folio #${data.pronostico_id}`;
    document.querySelector("#result-zone").textContent = `${data.zona} · ${data.fecha}`;
    document.querySelector("#result-demand").textContent = Number(data.demanda_predicha_m3).toLocaleString("es-MX", { maximumFractionDigits: 0 });
    document.querySelector("#result-interval").textContent = `${Number(data.intervalo_aproximado_95_m3.inferior).toLocaleString("es-MX")} – ${Number(data.intervalo_aproximado_95_m3.superior).toLocaleString("es-MX")} m³`;
    document.querySelector("#result-change").textContent = `${data.cambio_vs_promedio_7_dias_pct > 0 ? "+" : ""}${Number(data.cambio_vs_promedio_7_dias_pct).toFixed(1)} %`;
    const pressure = document.querySelector("#result-pressure");
    pressure.textContent = `Presión ${data.presion_demanda}`;
    pressure.className = `pressure-badge pressure-${data.presion_demanda}`;

    const variables = data.variables_utilizadas;
    document.querySelector("#variables-title").textContent = data.modo_captura === "manual"
        ? "Variables capturadas por el operador"
        : "Variables reunidas automáticamente";
    document.querySelector("#auto-variables").innerHTML = [
        metric("Temperatura", `${variables.temperatura_c} °C`),
        metric("Lluvia", `${variables.precipitacion_mm} mm`),
        metric("Humedad", `${variables.humedad_pct} %`),
        metric("Nivel tanque", `${variables.nivel_tanque_pct} %`),
        metric("Suministro", `${variables.horas_suministro} h`),
        metric("Promedio 7 días", `${Number(variables.promedio_consumo_7_dias_m3).toLocaleString("es-MX")} m³`),
    ].join("");
    displayValve(data);
}

// --- Tiempo con la llave abierta ------------------------------------------
const valveSection = document.querySelector("#valvula");
const valveOpen = document.querySelector("#valve-open");
let valveMinutes = 0;

function hoursText(hours) {
    const total = Math.round(hours * 60);
    const h = Math.floor(total / 60);
    const m = total % 60;
    if (h === 0) return `${m} min`;
    return `${h} h ${String(m).padStart(2, "0")} min`;
}

function longDate(iso) {
    const date = new Date(`${iso}T12:00:00`);
    if (Number.isNaN(date.getTime())) return iso;
    return date.toLocaleDateString("es-MX", { weekday: "long", day: "numeric", month: "long" });
}

function clockText(minutes) {
    const day = 24 * 60;
    const normalized = ((minutes % day) + day) % day;
    return `${String(Math.floor(normalized / 60)).padStart(2, "0")}:${String(normalized % 60).padStart(2, "0")}`;
}

function updateValveSchedule() {
    if (!valveMinutes) return;
    const [hour, minute] = (valveOpen.value || "06:00").split(":").map(Number);
    const start = hour * 60 + minute;
    const end = start + valveMinutes;
    const nextDay = end >= 24 * 60;
    document.querySelector("#valve-close").textContent = `${clockText(end)}${nextDay ? " (día siguiente)" : ""}`;
    const day = 24 * 60;
    const first = document.querySelector("#valve-window");
    const second = document.querySelector("#valve-window-2");
    const span = Math.min(valveMinutes, day);
    const firstWidth = Math.min(span, day - start);
    first.style.left = `${(start / day) * 100}%`;
    first.style.width = `${(firstWidth / day) * 100}%`;
    second.style.left = "0%";
    second.style.width = `${(Math.max(0, span - firstWidth) / day) * 100}%`;
}

function countUp(node, finalHours, label) {
    const started = performance.now();
    const duration = 1800;
    const delay = 1400;
    function frame(now) {
        const progress = Math.min(1, Math.max(0, (now - started - delay) / duration));
        const eased = 1 - Math.pow(1 - progress, 3);
        node.textContent = hoursText(finalHours * eased);
        label.textContent = `${Math.round(eased * 100)}%`;
        if (progress < 1) requestAnimationFrame(frame);
    }
    requestAnimationFrame(frame);
}

// Respaldo: si el servicio no mandó el plan, se aproxima con las variables usadas.
function estimateValve(data) {
    const variables = data.variables_utilizadas || {};
    const hours = Number(variables.horas_suministro);
    const average = Number(variables.promedio_consumo_7_dias_m3);
    if (!(hours > 0) || !(average > 0)) return null;
    const flow = average / hours;
    const demand = Number(data.demanda_predicha_m3);
    const interval = data.intervalo_aproximado_95_m3 || {};
    const needed = demand / flow;
    return {
        horas: needed,
        minutos: Math.round(needed * 60),
        horas_min: Number(interval.inferior || demand) / flow,
        horas_max: Number(interval.superior || demand) / flow,
        caudal_m3h: Math.round(flow * 100) / 100,
        caudal_lps: Math.round((flow * 1000 / 3600) * 10) / 10,
        horas_habituales: hours,
        excede_24_h: needed > 24,
        fuente: data.modo_captura === "manual" ? "captura_manual" : "estimado",
    };
}

function displayValve(data) {
    const plan = data.valvula || estimateValve(data);
    if (!plan || !valveSection) {
        if (valveSection) valveSection.hidden = true;
        return;
    }
    valveSection.hidden = false;
    valveMinutes = plan.minutos;
    const volume = Number(data.demanda_predicha_m3).toLocaleString("es-MX", { maximumFractionDigits: 0 });
    document.querySelector("#valve-lead").innerHTML = "";
    document.querySelector("#valve-lead").append(
        "para entregar ",
        Object.assign(document.createElement("b"), { textContent: `${volume} m³` }),
        ` a ${data.zona} el ${longDate(data.fecha)}.`,
    );
    document.querySelector("#valve-flow").innerHTML = "";
    document.querySelector("#valve-flow").append(
        `${Number(plan.caudal_m3h).toLocaleString("es-MX")} m³/h`,
        Object.assign(document.createElement("small"), { textContent: `${plan.caudal_lps} litros por segundo` }),
    );
    document.querySelector("#valve-range").textContent = `${hoursText(plan.horas_min)} – ${hoursText(plan.horas_max)}`;
    const usual = document.querySelector("#valve-usual");
    usual.innerHTML = "";
    if (plan.horas_habituales) {
        const diff = plan.horas - plan.horas_habituales;
        usual.append(
            hoursText(plan.horas_habituales),
            Object.assign(document.createElement("small"), {
                textContent: Math.abs(diff) < 0.1
                    ? "Igual que siempre"
                    : `${hoursText(Math.abs(diff))} ${diff > 0 ? "más" : "menos"} que lo habitual`,
            }),
        );
    } else {
        usual.textContent = "—";
    }
    const warning = document.querySelector("#valve-warning");
    warning.hidden = !plan.excede_24_h;
    warning.textContent = plan.excede_24_h
        ? "Con el caudal actual no alcanza a entregarse en un día: revisa la presión o reparte la entrega con otro tanque."
        : "";
    const notes = {
        captura_manual: "Caudal aproximado con lo que capturaste: promedio de 7 días ÷ horas de suministro. Confirma la presión en campo.",
        estimado: "Caudal aproximado: promedio de consumo de 7 días ÷ horas de suministro del último día. Confirma la presión en campo.",
    };
    document.querySelector("#valve-note").textContent = notes[plan.fuente]
        || "Se calcula con el caudal real de la colonia: consumo de los últimos 7 días ÷ horas de suministro. Confirma la presión en campo antes de cerrar.";
    updateValveSchedule();

    // Reinicia la animación: la llave gira, corre el agua y se llena el tanque.
    const card = valveSection.querySelector(".valve-card");
    const state = document.querySelector("#valve-state");
    card.classList.remove("is-running");
    void card.offsetWidth;
    card.classList.add("is-running");
    state.className = "valve-state";
    state.textContent = "Abriendo la llave…";
    window.setTimeout(() => {
        state.className = "valve-state is-open";
        state.textContent = `Llave abierta · ${Number(plan.caudal_lps)} L/s`;
    }, 1500);
    countUp(document.querySelector("#valve-hours"), plan.horas, document.querySelector("#valve-tank-label"));
}

if (valveOpen) valveOpen.addEventListener("input", updateValveSchedule);

function displayError(message) {
    if (valveSection) valveSection.hidden = true;
    emptyResult.hidden = true;
    result.hidden = true;
    errorResult.hidden = false;
    errorResult.textContent = message;
}

form.addEventListener("submit", async (event) => {
    event.preventDefault();
    button.disabled = true;
    button.querySelector("span").textContent = "Reuniendo variables…";
    try {
        const payload = Object.fromEntries(new FormData(form));
        const response = await fetch(dashBase + "/portal-api/demanda/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": csrfToken,
                "X-H2O-Usuario": document.body.dataset.sessionUser || "",
            },
            body: JSON.stringify(payload),
        });
        const data = await response.json();
        if (!response.ok) {
            const message = data.detalle || Object.entries(data)
                .map(([field, errors]) => `${field}: ${Array.isArray(errors) ? errors.join(" ") : errors}`)
                .join(" | ");
            throw new Error(message || "No fue posible generar el pronóstico.");
        }
        displayPrediction(data);
        document.dispatchEvent(new CustomEvent("h2o:pronostico-generado", { detail: data }));
    } catch (error) {
        displayError(error.message);
    } finally {
        button.disabled = false;
        button.querySelector("span").textContent = "Generar pronóstico";
    }
});

loadModelStatus();
