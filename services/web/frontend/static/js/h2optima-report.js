// Reporte de hoy: el trabajador lo revisa y lo envía a su jefe por WhatsApp.
// El portal reenvía la petición a ms-notificaciones, que usa WAHA para enviarlo.
const reportButton = document.querySelector("#report-button");
const reportPreview = document.querySelector("#report-preview");
const reportBoss = document.querySelector("#report-boss");
const reportCount = document.querySelector("#report-count");
const reportComment = document.querySelector("#report-comment");
const reportStatus = document.querySelector("#report-status");
const reportCsrf = document.querySelector("meta[name='csrf-token']")?.content;

let previewText = "";

function renderPreview() {
    const comment = reportComment.value.trim();
    let text = previewText;
    if (comment) {
        text = text.replace("\n\n_Enviado desde H2Optima_", `\n\n📝 *Comentario:* ${comment}\n\n_Enviado desde H2Optima_`);
    }
    reportPreview.textContent = text;
}

function setStatus(message, kind) {
    reportStatus.textContent = message;
    reportStatus.className = `report-status ${kind || ""}`;
}

async function loadPreview() {
    try {
        const response = await fetch("/portal-api/reporte/vista-previa/");
        const data = await response.json();
        if (!response.ok) throw new Error(data.detalle || "No se pudo preparar el reporte.");
        previewText = data.texto;
        reportCount.textContent = data.pronosticos_hoy;
        if (data.jefe) {
            reportBoss.textContent = data.jefe.nombre_completo;
            reportButton.disabled = false;
        } else {
            reportBoss.textContent = "Sin número registrado";
            reportButton.disabled = true;
            setStatus(data.aviso_jefe || "Tu jefe todavía no registra su WhatsApp.", "error");
        }
        renderPreview();
    } catch (error) {
        reportPreview.textContent = error.message;
        reportButton.disabled = true;
    }
}

reportComment.addEventListener("input", renderPreview);
document.addEventListener("h2o:pronostico-generado", loadPreview);

reportButton.addEventListener("click", async () => {
    // Si en otra pestaña se entró con otra cuenta, no se manda nada.
    if (window.H2OSession && !(await window.H2OSession.stillMine())) return;
    reportButton.disabled = true;
    setStatus("Enviando por WhatsApp…");
    try {
        const response = await fetch("/portal-api/reporte/", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
                "X-CSRFToken": reportCsrf,
                "X-H2O-Usuario": document.body.dataset.sessionUser || "",
            },
            body: JSON.stringify({ comentario: reportComment.value.trim() }),
        });
        const data = await response.json();
        if (!response.ok) throw new Error(data.detalle || "No se pudo enviar el reporte.");
        const simulated = data.mensaje.estado === "simulado";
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
    }
});

loadPreview();
