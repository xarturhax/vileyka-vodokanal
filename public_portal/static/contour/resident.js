const address = document.querySelector("#address");
if (address) {
  const street = address.querySelector("input");
  const answer = address.querySelector("[role=status]");
  address.addEventListener("input", () => { answer.textContent = ""; });
  address.addEventListener("submit", event => {
    event.preventDefault();
    answer.textContent = /[а-яёіўa-z]/i.test(street.value) && /\d/.test(street.value)
      ? "Проверка недоступна. Подтвердить или исключить отключение по этому адресу пока нельзя."
      : "Укажите название улицы и номер дома.";
  });
}

const search = document.querySelector("#site-search");
const normalize = text => text.toLowerCase().replaceAll("ё", "е").trim();
search.querySelector("input").addEventListener("input", event => {
  const words = normalize(event.target.value).split(/\s+/);
  let count = 0;
  for (const link of search.querySelectorAll("a")) {
    link.hidden = !words.every(word => normalize(link.textContent).includes(word));
    if (!link.hidden) count++;
  }
  search.querySelector("[role=status]").textContent = count
    ? "Найдено разделов — " + count : "Такого раздела нет. Попробуйте другое слово.";
});

function showTopic() {
  const section = document.getElementById(location.hash.slice(1));
  if (section?.matches(".reading details")) {
    section.open = true;
    section.querySelector("summary").focus();
  }
}
window.addEventListener("hashchange", showTopic);
showTopic();
