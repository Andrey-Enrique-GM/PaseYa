let ordenActualId = null;
let pollingInterval = null;

const stepSelect = document.getElementById("step-select");
const stepQr = document.getElementById("step-qr");
const stepUnlocked = document.getElementById("step-unlocked");

const conceptoInput = document.getElementById("concepto-input");
const montoInput = document.getElementById("monto-input");


// Botones de planes rápidos
document.querySelectorAll(".plan-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".plan-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    conceptoInput.value = btn.dataset.concepto;
    montoInput.value = btn.dataset.monto;
  });
});


// Generar QR de pago
document.getElementById("btn-generar").addEventListener("click", async () => {
  const concepto = conceptoInput.value.trim();
  const monto = parseFloat(montoInput.value);

  if (!concepto || isNaN(monto) || monto <= 0) {
    alert("Ingresa un concepto y un monto válido.");
    return;
  }

  const resp = await fetch("/api/crear-cobro", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ concepto, monto }),
  });

  const data = await resp.json();
  if (!resp.ok) {
    alert(data.error || "No se pudo generar el cobro.");
    return;
  }

  ordenActualId = data.id;
  document.getElementById("qr-concepto").textContent = data.concepto;
  document.getElementById("qr-monto").textContent = `$${Number(data.monto).toFixed(2)} MXN`;
  document.getElementById("qr-image").src = `data:image/png;base64,${data.qr_base64}`;
  document.getElementById("qr-orden-id").textContent = data.id;

  mostrarVista(stepQr);
  iniciarPolling(data.id);
});


// Consultar estado cada 2 segundos hasta que llegue el webhook
function iniciarPolling(ordenId) {
  detenerPolling();
  pollingInterval = setInterval(async () => {
    const resp = await fetch(`/api/orden/${ordenId}`);
    if (!resp.ok) return;
    const orden = await resp.json();
    if (orden.estatus === "PAGADO") {
      detenerPolling();
      mostrarPaseDesbloqueado(orden);
    }
  }, 2000);
}


function detenerPolling() {
  if (pollingInterval) {
    clearInterval(pollingInterval);
    pollingInterval = null;
  }
}


function mostrarPaseDesbloqueado(orden) {
  document.getElementById("unlocked-code").textContent = orden.codigo_acceso;
  document.getElementById("unlocked-expiry").textContent = orden.expira_en;
  document.getElementById("rec-id").textContent = orden.id;
  document.getElementById("rec-ref").textContent = orden.referencia_pey;
  document.getElementById("rec-concepto").textContent = orden.concepto;
  document.getElementById("rec-monto").textContent = `$${Number(orden.monto).toFixed(2)} MXN`;
  document.getElementById("rec-hora").textContent = orden.pagado_en;
  mostrarVista(stepUnlocked);
}


function mostrarVista(vistaActiva) {
  [stepSelect, stepQr, stepUnlocked].forEach((v) => v.classList.add("hidden"));
  vistaActiva.classList.remove("hidden");
}


// Botón de simulación local (solo aparece si SIMULATION_MODE=true)
const btnSimular = document.getElementById("btn-simular");
if (btnSimular) {
  btnSimular.addEventListener("click", async () => {
    if (!ordenActualId) return;
    await fetch("/webhook/pey", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ orden_id: ordenActualId, estatus: "PAGADO" }),
    });
  });
}


document.getElementById("btn-cancelar").addEventListener("click", () => {
  detenerPolling();
  mostrarVista(stepSelect);
});

document.getElementById("btn-nuevo").addEventListener("click", () => {
  mostrarVista(stepSelect);
});
