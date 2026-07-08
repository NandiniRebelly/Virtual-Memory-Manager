const tabs = document.querySelectorAll(".auth-tab");
const loginForm = document.getElementById("loginForm");
const registerForm = document.getElementById("registerForm");
const messageEl = document.getElementById("authMessage");

// If already logged in, skip straight to the dashboard.
if (localStorage.getItem("vmm_token")) {
    window.location.href = "/";
}

tabs.forEach(tab => {
    tab.addEventListener("click", () => {
        tabs.forEach(t => t.classList.remove("active"));
        tab.classList.add("active");

        const target = tab.dataset.tab;
        loginForm.classList.toggle("hidden", target !== "login");
        registerForm.classList.toggle("hidden", target !== "register");
        setMessage("", "");
    });
});

function setMessage(text, kind) {
    messageEl.textContent = text;
    messageEl.className = "auth-message" + (kind ? " " + kind : "");
}

loginForm.addEventListener("submit", async (e) => {
    e.preventDefault();

    const username = document.getElementById("loginUsername").value.trim();
    const password = document.getElementById("loginPassword").value;

    setMessage("Signing in…", "");

    try {
        const res = await fetch("/api/login", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password })
        });

        const data = await res.json();

        if (!res.ok) {
            setMessage(data.error || "Sign in failed", "error");
            return;
        }

        localStorage.setItem("vmm_token", data.token);
        localStorage.setItem("vmm_username", data.username);
        window.location.href = "/";

    } catch (err) {
        setMessage("Could not reach the server", "error");
    }
});

registerForm.addEventListener("submit", async (e) => {
    e.preventDefault();

    const username = document.getElementById("registerUsername").value.trim();
    const password = document.getElementById("registerPassword").value;

    setMessage("Creating account…", "");

    try {
        const res = await fetch("/api/register", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ username, password })
        });

        const data = await res.json();

        if (!res.ok) {
            setMessage(data.error || "Registration failed", "error");
            return;
        }

        setMessage("Account created — you can sign in now.", "success");
        tabs[0].click();
        document.getElementById("loginUsername").value = username;

    } catch (err) {
        setMessage("Could not reach the server", "error");
    }
});
