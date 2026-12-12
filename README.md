# PaseYa 🎫

**PaseYa** es una aplicación web responsiva desarrollada para el **Hackatón México 2026** enfocada en generar *cobros instantáneos mediante códigos QR* y liberar accesos, fichas o comprobantes digitales de forma automática al confirmar el pago vía **webhooks en tiempo real**, construida con **Python (Flask)** y **MySQL**.

---

## Características y módulos incluidos

- **Escenarios dinámicos de cobro (`/`):** Selector rápido entre 3 moldes preconfigurados (**Renta Wi-Fi**, **Dona y Café** y **Entradas Concierto**) con opciones predeterminadas y campos editables de concepto y monto en MXN.
- **Generación de QR y espera en tiempo real (`/api/crear-cobro` & `/api/orden/<id>`):** Creación de órdenes únicas con código QR dinámico y actualización automática mediante polling cada 2 segundos hasta recibir la liquidación bancaria.
- **Confirmación por Webhook y liberación automática (`/webhook/pey`):** Procesamiento asíncrono de notificaciones de pago que cambia el estado de la orden a `PAGADO`, genera un código/ficha de acceso único con hora de expiración y emite un comprobante digital verificable.
- **Historial y corte de caja (`/ordenes`):** Vista administrativa conectada a **MySQL** que muestra el total recaudado en órdenes pagadas, el conteo de operaciones completadas y la tabla completa de registros en base de datos.
- **Modal de Ajustes y protección de entorno:** Interfaz de configuración para alternar visualmente entre **Modo Simulación** y **Modo Producción**, bloqueando el envío de credenciales productivas (`API Key`, `Webhook Secret` y `CLABE`) en la demo pública para resguardar los datos personales del usuario.

---

## Arquitectura y persistencia de datos

**PaseYa** opera bajo una arquitectura cliente-servidor ligera preparada para despliegue en la nube con HTTPS:

1. `app.py` — Servidor principal en **Flask** que gestiona las vistas HTML, la generación de códigos QR en Base64, los endpoints REST de órdenes y la recepción de webhooks.
2. `database.py` — Capa de conexión a **MySQL** (compatible con servidor local o instancias en la nube como **Aiven** mediante TLS/SSL) utilizando `PyMySQL` para crear la tabla `ordenes`, registrar solicitudes y liquidar pases.
3. `templates/index.html` & `templates/ordenes.html` — Vistas responsivas renderizadas con Jinja2 en tonos claros con acentos azul y cian.
4. `static/js/script.js` & `static/css/styles.css` — Lógica del cliente para el cambio entre moldes, seguimiento en tiempo real del estado de pago y control del modal de ajustes.

---

## Requisitos previos

- [Python](https://www.python.org/) (v3.10 o superior) y `pip`.
- Servidor de base de datos [MySQL](https://www.mysql.com/) (local o instancia gratuita en [Aiven](https://aiven.io/)).
- Cuenta y credenciales de API en [pey.build](https://pey.build/) (para entorno productivo).

---

## Configuración e instalación

1. **Clonar el repositorio:**
   ```bash
   git clone https://github.com/Andrey-Enrique-GM/PaseYa
   cd PaseYa
   ```

2. **Crear y activar el entorno virtual:**
   ```bash
   python -m venv venv
   # En Windows (PowerShell):
   .\venv\Scripts\Activate.ps1
   # En Linux / macOS:
   source venv/bin/activate
   ```

3. **Instalar dependencias:**
   ```bash
   pip install -r requirements.txt
   ```

4. **Configurar variables de entorno:**
   Copia el archivo `.env.example` a `.env` y completa tus credenciales de MySQL:
   ```env
   FLASK_ENV=development
   SECRET_KEY=tu_clave_secreta
   DB_HOST=localhost
   DB_PORT=3306
   DB_USER=root
   DB_PASSWORD=tu_password
   DB_NAME=paseya_db
   SIMULATION_MODE=true
   ```

5. **Ejecutar en entorno de desarrollo:**
   ```bash
   python app.py
   ```
   Abre tu navegador en `http://127.0.0.1:5000`.

---

## Despliegue en producción (Render)

1. **Conectar el repositorio** en un nuevo *Web Service* en [Render](https://render.com/).
2. **Configurar comandos de compilación e inicio:**
   - **Build Command:** `pip install -r requirements.txt`
   - **Start Command:** `gunicorn app:app`
3. **Añadir las variables de entorno** (`DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `SECRET_KEY` y `SIMULATION_MODE`) en el panel *Environment* del servicio.