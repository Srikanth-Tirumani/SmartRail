function toggleCollapse() {
    document.getElementById("sidebar").classList.toggle("collapsed");
}

function toggleMobile() {
    document.getElementById("sidebar").classList.toggle("mobile-active");
    document.getElementById("overlay").classList.toggle("active");
}

function toggleDarkMode() {
    document.body.classList.toggle("light-mode");
    localStorage.setItem("theme",
        document.body.classList.contains("light-mode") ? "light" : "dark"
    );
}

// Load saved theme
if (localStorage.getItem("theme") === "light") {
    document.body.classList.add("light-mode");
}
