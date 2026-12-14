const MOLDES = {
  wifi: {
    titulo: "Renta de Wi-Fi",
    opciones: [
      { titulo: "Wi-Fi 1 Hora", concepto: "Renta Wi-Fi (1 Hora)", monto: "5.00" },
      { titulo: "Wi-Fi 3 Horas", concepto: "Renta Wi-Fi (3 Horas)", monto: "12.00" },
    ],
  },
  cafe: {
    titulo: "Cafetería: Dona y Café",
    opciones: [
      { titulo: "Dona Glaseada", concepto: "Dona Glaseada Clásica", monto: "18.00" },
      { titulo: "Combo Dona + Café", concepto: "Combo Dona + Café Americano", monto: "45.00" },
    ],
  },
  concierto: {
    titulo: "Entradas Concierto",
    opciones: [
      { titulo: "Entrada Básica", concepto: "Boleto Concierto — Entrada Básica", monto: "150.00" },
      { titulo: "Entrada Especial VIP", concepto: "Boleto Concierto — Entrada Especial VIP", monto: "350.00" },
    ],
  },
};

let moldeActual = "wifi";
let ordenActualId = null;
let pollingInterval = null;

const stepSelect = document.getElementById("step-select");
const stepQr = document.getElementById("step-qr");
const stepUnlocked = document.getElementById("step-unlocked");

const moldeTitulo = document.getElementById("molde-titulo");
const opcion1Btn = document.getElementById("opcion-1");
const opcion2Btn = document.getElementById("opcion-2");
const conceptoInput = document.getElementById("concepto-input");
const montoInput = document.getElementById("monto-input");

const btnVerOrdenes = document.getElementById("btn-ver-ordenes");
const navActions = document.getElementById("nav-actions");
const headerIntro = document.getElementById("header-intro");
const moldesBar = document.getElementById("moldes-bar");


function cargarMolde(clave) {
  moldeActual = clave;
  const data = MOLDES[clave];
  moldeTitulo.textContent = data.titulo;

  document.getElementById("opcion-1-titulo").textContent = data.opciones[0].titulo;
  document.getElementById("opcion-1-precio").textContent = `$${data.opciones[0].monto} MXN`;

  document.getElementById("opcion-2-titulo").textContent = data.opciones[1].titulo;
  document.getElementById("opcion-2-precio").textContent = `$${data.opciones[1].monto} MXN`;

  document.getElementById("cfg-vigencia").value = clave === "concierto" ? "1440" : "60";

  seleccionarOpcion(0);
}


function seleccionarOpcion(indice) {
  const op = MOLDES[moldeActual].opciones[indice];
  opcion1Btn.classList.toggle("active", indice === 0);
  opcion2Btn.classList.toggle("active", indice === 1);
  conceptoInput.value = op.concepto;
  montoInput.value = op.monto;
}

// Cambio entre los 3 botones superiores de moldes
document.querySelectorAll(".molde-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    document.querySelectorAll(".molde-btn").forEach((b) => b.classList.remove("active"));
    btn.classList.add("active");
    cargarMolde(btn.dataset.molde);
  });
});

opcion1Btn.addEventListener("click", () => seleccionarOpcion(0));
opcion2Btn.addEventListener("click", () => seleccionarOpcion(1));


// Generar QR de pago
document.getElementById("btn-generar").addEventListener("click", async () => {
  const concepto = conceptoInput.value.trim();
  const monto = parseFloat(montoInput.value);
  const vigenciaMinutos = parseInt(document.getElementById("cfg-vigencia").value, 10) || 60;

  if (!concepto || isNaN(monto) || monto <= 0) {
    alert("Ingresa un concepto y un monto válido.");
    return;
  }

  const resp = await fetch("/api/crear-cobro", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      concepto,
      monto,
      vigencia_minutos: vigenciaMinutos,
    }),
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

  const btnPdf = document.getElementById("btn-descargar-pdf");
  if (btnPdf) {
    btnPdf.href = `/api/orden/${orden.id}/comprobante.pdf`;
  }

  mostrarVista(stepUnlocked);
  stepUnlocked.classList.remove("unlock-pop");
  void stepUnlocked.offsetWidth; // Reinicia animación CSS
  stepUnlocked.classList.add("unlock-pop");
  reproducirSonidoConfirmacion();
}


function mostrarVista(vistaActiva) {
  [stepSelect, stepQr, stepUnlocked].forEach((v) => v.classList.add("hidden"));
  vistaActiva.classList.remove("hidden");

  const enSeleccion = vistaActiva === stepSelect;
  if (navActions) navActions.classList.toggle("hidden", !enSeleccion);
  if (headerIntro) headerIntro.classList.toggle("hidden", !enSeleccion);
  if (moldesBar) moldesBar.classList.toggle("hidden", !enSeleccion);
}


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


// Lógica del modal de Ajustes
const modalAjustes = document.getElementById("modal-ajustes");
const modeSimBtn = document.getElementById("mode-sim-btn");
const modeProdBtn = document.getElementById("mode-prod-btn");
const prodSecurityAlert = document.getElementById("prod-security-alert");
const prodFields = document.getElementById("prod-fields");

document.getElementById("btn-ajustes").addEventListener("click", () => {
  modalAjustes.classList.remove("hidden");
});


function cerrarModalAjustes() {
  // Al cerrar, regresa visualmente el selector al modo activo real (Simulación)
  modeSimBtn.classList.add("active");
  modeProdBtn.classList.remove("active");
  prodSecurityAlert.classList.add("hidden");
  prodFields.classList.add("hidden");
  modalAjustes.classList.add("hidden");
}

document.getElementById("btn-cerrar-modal").addEventListener("click", cerrarModalAjustes);
document.getElementById("btn-guardar-ajustes").addEventListener("click", cerrarModalAjustes);

modalAjustes.addEventListener("click", (e) => {
  if (e.target === modalAjustes) cerrarModalAjustes();
});

// Al hacer clic en "Modo Producción", muestra los campos requeridos bloqueados y la explicación de seguridad
modeProdBtn.addEventListener("click", () => {
  modeProdBtn.classList.add("active");
  modeSimBtn.classList.remove("active");
  prodSecurityAlert.classList.remove("hidden");
  prodFields.classList.remove("hidden");
});

modeSimBtn.addEventListener("click", () => {
  modeSimBtn.classList.add("active");
  modeProdBtn.classList.remove("active");
  prodSecurityAlert.classList.add("hidden");
  prodFields.classList.add("hidden");
});


function reproducirSonidoConfirmacion() {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;

    const ctx = new AudioCtx();
    const ahora = ctx.currentTime;

    // Dos notas ascendentes (Do6 -> Mi6) tipo campanita de cobro aprobado
    const notas = [1046.5, 1318.5];
    notas.forEach((freq, i) => {
      const osc = ctx.createOscillator();
      const gain = ctx.createGain();

      osc.type = "sine";
      osc.frequency.setValueAtTime(freq, ahora + i * 0.12);

      gain.gain.setValueAtTime(0.001, ahora + i * 0.12);
      gain.gain.exponentialRampToValueAtTime(0.18, ahora + i * 0.12 + 0.02);
      gain.gain.exponentialRampToValueAtTime(0.0001, ahora + i * 0.12 + 0.35);

      osc.connect(gain);
      gain.connect(ctx.destination);

      osc.start(ahora + i * 0.12);
      osc.stop(ahora + i * 0.12 + 0.36);
    });
  } catch (e) {
    // Si el navegador bloquea el audio, continúa sin interrumpir el flujo
  }
}


const btnCopiarCodigo = document.getElementById("btn-copiar-codigo");
if (btnCopiarCodigo) {
  btnCopiarCodigo.addEventListener("click", async () => {
    const codigo = document.getElementById("unlocked-code").textContent.trim();
    try {
      await navigator.clipboard.writeText(codigo);
      btnCopiarCodigo.textContent = "¡Copiado!";
      setTimeout(() => {
        btnCopiarCodigo.textContent = "Copiar Código";
      }, 1800);
    } catch (e) {
      alert("Código: " + codigo);
    }
  });
}
