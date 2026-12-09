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

  function iniciarFotoBio(figura) {
    let fotos;
    try { fotos = JSON.parse(figura.dataset.fotos || "[]"); }
    catch (_) { return; }
    if (!Array.isArray(fotos) || fotos.length < 2) return;

    const imagen = figura.querySelector("img");
    const pie = figura.querySelector("figcaption");
    if (!imagen) return;

    const clave = "javivalls-bio-foto-anterior";
    let anterior = null;
    try { anterior = sessionStorage.getItem(clave); } catch (_) { /* almacenamiento opcional */ }
    const candidatas = fotos.filter(foto => String(foto.id) !== anterior);
    const seleccion = candidatas[Math.floor(Math.random() * candidatas.length)] || fotos[0];

    imagen.src = seleccion.src;
    if (seleccion.srcset) imagen.srcset = seleccion.srcset;
    imagen.alt = seleccion.alt || "";
    imagen.width = seleccion.ancho;
    imagen.height = seleccion.alto;
    if (pie) {
      pie.textContent = seleccion.pie || "";
      pie.hidden = !seleccion.pie;
    }
    try { sessionStorage.setItem(clave, String(seleccion.id)); } catch (_) { /* almacenamiento opcional */ }
  }

  document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-multilingue]").forEach(iniciarPestanas);
    document.querySelectorAll("[data-bio-foto]").forEach(iniciarFotoBio);
  });
})();
