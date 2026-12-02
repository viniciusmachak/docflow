import { api, auth, setUnauthorizedHandler } from "./api.js";
import { toast } from "./ui.js";
import { renderAgentTask, renderAgents } from "./views/agents.js";
import { renderDocument, renderDocuments } from "./views/documents.js";
import { renderGenerate } from "./views/generate.js";
import { renderHistory } from "./views/history.js";

const loginView = document.getElementById("login-view");
const appView = document.getElementById("app-view");
const view = document.getElementById("view");

// Views may register a cleanup (e.g. stop polling) that runs on navigation.
let cleanup = null;

const routes = [
  [/^documentos$/, () => renderDocuments(view)],
  [/^documentos\/([\w-]+)$/, (id) => renderDocument(view, id)],
  [/^gerar$/, () => renderGenerate(view)],
  [/^historico$/, () => renderHistory(view)],
  [/^agentes$/, () => renderAgents(view)],
  [/^agentes\/([\w-]+)$/, (id) => renderAgentTask(view, id)],
];

async function route() {
  if (!auth.token) return showLogin();
  const path = location.hash.replace(/^#\/?/, "") || "documentos";

  if (cleanup) cleanup();
  cleanup = null;

  document.querySelectorAll(".nav a").forEach((link) => {
    link.classList.toggle("active", path.split("/")[0] === link.dataset.route);
  });

  for (const [pattern, render] of routes) {
    const match = path.match(pattern);
    if (match) {
      view.replaceChildren();
      cleanup = (await render(...match.slice(1))) || null;
      view.focus({ preventScroll: true });
      return;
    }
  }
  location.hash = "#/documentos";
}

async function showApp() {
  try {
    const user = await api.me();
    document.getElementById("user-email").textContent = user.email;
  } catch {
    return showLogin();
  }
  loginView.hidden = true;
  appView.hidden = false;
  route();
}

function showLogin() {
  if (cleanup) cleanup();
  cleanup = null;
  appView.hidden = true;
  loginView.hidden = false;
  document.getElementById("auth-email").focus();
}

// ---------- Login / sign-up ----------
let mode = "login";
const tabLogin = document.getElementById("tab-login");
const tabRegister = document.getElementById("tab-register");
const submit = document.getElementById("auth-submit");
const errorBox = document.getElementById("auth-error");
const passwordInput = document.getElementById("auth-password");

function setMode(next) {
  mode = next;
  tabLogin.setAttribute("aria-selected", String(mode === "login"));
  tabRegister.setAttribute("aria-selected", String(mode === "register"));
  submit.textContent = mode === "login" ? "Entrar" : "Criar conta";
  passwordInput.autocomplete = mode === "login" ? "current-password" : "new-password";
  document.getElementById("password-hint").hidden = mode === "login";
  errorBox.hidden = true;
}
tabLogin.addEventListener("click", () => setMode("login"));
tabRegister.addEventListener("click", () => setMode("register"));

document.getElementById("auth-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const email = document.getElementById("auth-email").value.trim();
  const password = passwordInput.value;
  errorBox.hidden = true;

  if (!email || !password) return showAuthError("Informe e-mail e senha.");
  if (mode === "register" && password.length < 8) {
    return showAuthError("A senha deve ter pelo menos 8 caracteres.");
  }

  submit.disabled = true;
  try {
    if (mode === "register") await api.register(email, password);
    const { access_token } = await api.login(email, password);
    auth.token = access_token;
    passwordInput.value = "";
    if (!location.hash) location.hash = "#/documentos";
    await showApp();
  } catch (error) {
    showAuthError(
      error.status === 401 ? "E-mail ou senha incorretos."
        : error.status === 409 ? "Este e-mail já está cadastrado."
        : error.message,
    );
  } finally {
    submit.disabled = false;
  }
});

function showAuthError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}

document.getElementById("logout").addEventListener("click", () => {
  auth.token = null;
  showLogin();
});

setUnauthorizedHandler(() => {
  toast("Sua sessão expirou. Entre novamente.", "error");
  showLogin();
});

window.addEventListener("hashchange", () => { if (auth.token) route(); });

if (auth.token) showApp();
else showLogin();
