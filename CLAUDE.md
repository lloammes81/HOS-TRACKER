# Reglas de trabajo (acordadas con el dueño del repo)

1. **Hacer SOLO el cambio exacto que se pide.** Nada más.
2. **No tocar ningún otro código sin consultar primero.** Si creo que algo
   adicional hace falta (cache, estilos vecinos, refactors, versiones, etc.),
   lo pregunto ANTES de hacerlo. No lo hago por mi cuenta.
3. No bumpear versiones de cache/build ni tocar el Service Worker salvo que se
   pida explícitamente.
4. Cuidado especial con la funcionalidad del **clima** — no modificar su lógica
   salvo pedido directo.
5. La app **no es un ELD** (libro electrónico de registro); es una ayuda para
   el día a día del conductor. No implementar reglas del ciclo de 70 horas.
   Excepción acordada con el dueño: al calcular la ruta, el conductor escribe
   las horas de ciclo que le quedan (copiadas de su ELD) y se usan solo para
   estimar la llegada (sumando el reinicio de 34 h si no alcanzan).
