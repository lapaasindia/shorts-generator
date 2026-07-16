function openSetupPanel(id) {
  const panel = document.getElementById(id);
  if (!panel) return;
  document.querySelectorAll("[data-setup-panel]").forEach(function(item) {
    if (item.id !== id) item.classList.add("hidden");
  });
  document.querySelectorAll("[data-setup-trigger]").forEach(function(button) {
    button.setAttribute(
      "aria-expanded",
      button.getAttribute("data-setup-trigger") === id ? "true" : "false",
    );
  });
  panel.classList.remove("hidden");
  panel.scrollIntoView({ behavior: "smooth", block: "nearest" });
}

document.querySelectorAll("[data-setup-trigger]").forEach(function(button) {
  button.addEventListener("click", function() {
    openSetupPanel(button.getAttribute("data-setup-trigger"));
  });
});

if (window.location.hash) {
  const id = window.location.hash.slice(1);
  if (id) window.setTimeout(function() { openSetupPanel(id); }, 80);
}
