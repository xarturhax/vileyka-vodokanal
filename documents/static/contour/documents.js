const pending = document.querySelector("[data-status]");
if (pending) {
  let remaining = 45;
  async function checkStatus() {
    try {
      const response = await fetch(pending.dataset.status, { redirect: "error" });
      if (!response.ok) throw new Error();
      const job = await response.json();
      if (["ready", "partial", "failed"].includes(job.status)) {
        window.location.reload();
        return;
      }
      document.querySelector("section [role=status]").textContent = job.message;
      if (--remaining) {
        setTimeout(checkStatus, 2500);
        return;
      }
    } catch {
      // The ordinary link also works if a session expired or network access was lost.
    }
    pending.textContent = "Автоматическая проверка остановлена. Обновите статус вручную.";
  }
  setTimeout(checkStatus, 2000);
}

const searchForm = document.querySelector(".find-doc");
if (searchForm) {
  const hint = searchForm.querySelector("[role=status]");
  searchForm.addEventListener("submit", () => { hint.textContent = "Ищем фрагменты…"; });
  window.addEventListener("pageshow", () => { hint.textContent = ""; });
}

const form = document.querySelector(".upload");
if (form) {
  const button = form.querySelector("button");
  const status = form.querySelector('[role="status"]');
  form.addEventListener("submit", (event) => {
    const file = form.querySelector("input[type=file]").files[0];
    if (!file.size || file.size > 10 * 1024 * 1024) {
      event.preventDefault();
      document.querySelector("#upload-error").textContent = "Выберите непустой файл до 10 МиБ.";
      return;
    }
    button.disabled = true;
    status.textContent = "Отправляем файл…";
  });
  window.addEventListener("pageshow", () => {
    button.disabled = false;
    status.textContent = "";
  });
}
