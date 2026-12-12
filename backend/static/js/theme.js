function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem("theme", theme);
}

function setTheme(theme) {
    if (theme === "system") {
        const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
        applyTheme(prefersDark ? "dark" : "light");
    } else {
        applyTheme(theme);
    }
}

function toggleTheme() {
    const current = localStorage.getItem("theme") || "light";
    applyTheme(current === "light" ? "dark" : "light");
}

window.onload = () => {
    const saved = localStorage.getItem("theme") || "system";
    setTheme(saved);
};