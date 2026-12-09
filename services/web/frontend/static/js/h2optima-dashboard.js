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
        const response = await fetch("/portal-api/modelo/");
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
}

function displayError(message) {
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
        const response = await fetch("/portal-api/demanda/", {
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
