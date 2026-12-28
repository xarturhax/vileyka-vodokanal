for (const opener of document.querySelectorAll("[data-open]")) {
  const panel = document.getElementById(opener.dataset.open);
  opener.addEventListener("click", () => panel.showModal());
  panel.querySelector("[data-close]").addEventListener("click", () => panel.close());
  for (const link of panel.querySelectorAll("a")) {
    link.addEventListener("click", () => panel.close());
  }
}
