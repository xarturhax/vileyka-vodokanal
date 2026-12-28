const drawing = document.querySelector(".drawing");
if (drawing) {
  const panel = document.querySelector(".map");
  const controls = panel.querySelectorAll("[data-zoom]");
  let zoom = 100;
  for (const button of controls) {
    button.addEventListener("click", () => {
      const step = Number(button.dataset.zoom);
      zoom = step ? zoom + step * 25 : 100;
      drawing.style.setProperty("--zoom", zoom / 100);
      panel.querySelector("output").textContent = zoom + "%";
      for (const control of controls) {
        control.disabled = (zoom === 50 && control.dataset.zoom === "-1") ||
          (zoom === 200 && control.dataset.zoom === "1");
      }
    });
  }
}

// Until the registry is connected, filters only report the empty local state.
for (const form of document.querySelectorAll(".filters")) {
  const status = form.querySelector("[role=status]");
  const message = form.querySelector("[type=date]") ? "Журнал пока пуст." : "Реестр пока пуст.";
  form.addEventListener("submit", event => event.preventDefault());
  form.addEventListener("input", () => {
    const active = [...form.querySelectorAll("input, select")].some(field => field.value.trim());
    status.textContent = active ? message : "";
  });
  form.addEventListener("reset", () => { status.textContent = ""; });
}
