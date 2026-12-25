// Melhorias progressivas: o site funciona sem JavaScript.
(function () {
  "use strict";

  // Se a cópia local não carregar (o arquivo foi apagado, por exemplo), mostra o desenho padrão.
  function usarPlaceholder(img) {
    const reserva = img.dataset.fallback;
    if (reserva && img.getAttribute("src") !== reserva) {
      img.src = reserva;
    }
  }

  document.querySelectorAll("img[data-fallback]").forEach(function (img) {
    img.addEventListener("error", function () { usarPlaceholder(img); }, { once: true });
    // A imagem pode ter falhado antes deste script carregar.
    if (img.complete && img.naturalWidth === 0) {
      usarPlaceholder(img);
    }
  });

  // Pede confirmação antes de remover um café.
  document.querySelectorAll("form[data-confirm]").forEach(function (form) {
    form.addEventListener("submit", function (event) {
      if (!window.confirm(form.dataset.confirm)) {
        event.preventDefault();
      }
    });
  });

  // Aplica os filtros assim que uma opção muda (o botão continua disponível).
  const filterForm = document.getElementById("filter-form");
  if (filterForm) {
    filterForm.querySelectorAll("select, input[type=checkbox]").forEach(function (campo) {
      campo.addEventListener("change", function () { filterForm.requestSubmit(); });
    });
  }
})();
