let accessToken = null;

const accessPanel = document.querySelector("#access-panel");
const catalogPanel = document.querySelector("#catalog-panel");
const catalog = document.querySelector("#catalog");
const message = document.querySelector("#message");
const loginForm = document.querySelector("#login-form");
const registerForm = document.querySelector("#register-form");

function credentials(form) {
  const data = new FormData(form);
  return { email: data.get("email"), password: data.get("password") };
}

function setBusy(form, busy) {
  form.querySelector("button").disabled = busy;
}

function showMessage(text, isError = false) {
  message.textContent = text;
  message.className = isError ? "error" : "success";
}

async function responseDetail(response, fallback) {
  try {
    const body = await response.json();
    if (typeof body.detail === "string") return body.detail;
  } catch (_) {
    // Una respuesta sin JSON usa el mensaje estable de la interfaz.
  }
  return fallback;
}

function endSession(text = "") {
  accessToken = null;
  catalog.replaceChildren();
  catalogPanel.hidden = true;
  accessPanel.hidden = false;
  if (text) showMessage(text, true);
}

function renderCatalog(items) {
  catalog.replaceChildren();
  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.textContent = "Todavía no hay libros activos.";
    catalog.append(empty);
    return;
  }
  for (const item of items) {
    const card = document.createElement("article");
    const title = document.createElement("h3");
    const metadata = document.createElement("p");
    const availability = document.createElement("p");
    title.textContent = item.titulo;
    metadata.textContent = `${item.editorial} · ISBN ${item.isbn}`;
    availability.textContent = item.disponible ? "Disponible" : "Sin ejemplares disponibles";
    availability.className = item.disponible ? "available" : "unavailable";
    card.append(title, metadata, availability);
    catalog.append(card);
  }
}

async function loadCatalog() {
  const response = await fetch("/catalogo", {
    headers: { Authorization: `Bearer ${accessToken}` },
  });
  if (response.status === 401) {
    endSession("La sesión venció. Ingresá nuevamente.");
    return;
  }
  if (!response.ok) throw new Error("No se pudo cargar el catálogo.");
  renderCatalog(await response.json());
  accessPanel.hidden = true;
  catalogPanel.hidden = false;
  showMessage("");
}

loginForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setBusy(loginForm, true);
  try {
    const response = await fetch("/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(credentials(loginForm)),
    });
    if (!response.ok) {
      showMessage(await responseDetail(response, "No se pudo iniciar sesión."), true);
      return;
    }
    const body = await response.json();
    accessToken = body.access_token;
    await loadCatalog();
  } catch (_) {
    endSession("No se pudo conectar con el servidor.");
  } finally {
    setBusy(loginForm, false);
  }
});

registerForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  setBusy(registerForm, true);
  try {
    const response = await fetch("/register", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(credentials(registerForm)),
    });
    if (!response.ok) {
      showMessage(await responseDetail(response, "No se pudo crear la cuenta."), true);
      return;
    }
    const body = await response.json();
    loginForm.elements.email.value = body.email;
    registerForm.reset();
    showMessage("Cuenta creada. Ya podés iniciar sesión.");
    loginForm.elements.password.focus();
  } catch (_) {
    showMessage("No se pudo conectar con el servidor.", true);
  } finally {
    setBusy(registerForm, false);
  }
});

document.querySelector("#logout").addEventListener("click", () => endSession());
