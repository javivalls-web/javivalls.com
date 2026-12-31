(() => {
  "use strict";

  function iniciarPestanas(contenedor) {
    const botones = Array.from(contenedor.querySelectorAll('[role="tab"]'));
    const paneles = Array.from(contenedor.querySelectorAll('[role="tabpanel"]'));
    if (botones.length < 2 || paneles.length !== botones.length) return;

    function activar(indice, moverFoco = false) {
      botones.forEach((boton, i) => {
        const activo = i === indice;
        boton.setAttribute("aria-selected", String(activo));
        boton.tabIndex = activo ? 0 : -1;
        paneles[i].hidden = !activo;
      });
      if (moverFoco) botones[indice].focus();
    }

    botones.forEach((boton, indice) => {
      boton.addEventListener("click", () => activar(indice));
      boton.addEventListener("keydown", (evento) => {
        let destino = indice;
        if (evento.key === "ArrowRight") destino = (indice + 1) % botones.length;
        else if (evento.key === "ArrowLeft") destino = (indice - 1 + botones.length) % botones.length;
        else if (evento.key === "Home") destino = 0;
        else if (evento.key === "End") destino = botones.length - 1;
        else return;
        evento.preventDefault();
        activar(destino, true);
      });
    });
    activar(Math.max(0, botones.findIndex(b => b.getAttribute("aria-selected") === "true")));
    contenedor.classList.add("pestanas-activas");
  }

  document.querySelectorAll("[data-multilingue]").forEach(iniciarPestanas);
})();

/* Orden aleatorio de las obras en las páginas de sección */
(() => {
  "use strict";
  function mezclar(galeria) {
    const obras = Array.from(galeria.children);
    if (obras.length < 2) return;
    const clave = "orden-galeria:" + location.pathname;
    let anterior = "";
    try { anterior = sessionStorage.getItem(clave) || ""; } catch (_) {}
    for (let i = obras.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [obras[i], obras[j]] = [obras[j], obras[i]];
    }
    const firma = () => obras.map(obra => obra.querySelector("a").getAttribute("href")).join("|");
    if (firma() === anterior) [obras[0], obras[1]] = [obras[1], obras[0]];
    const orden = firma();
    obras.forEach(obra => galeria.appendChild(obra));
    try { sessionStorage.setItem(clave, orden); } catch (_) {}
  }
  function iniciar() {
    document.querySelectorAll("[data-galeria-aleatoria]").forEach(mezclar);
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", iniciar, {once: true});
  else iniciar();
  window.addEventListener("pageshow", evento => { if (evento.persisted) iniciar(); });
})();
