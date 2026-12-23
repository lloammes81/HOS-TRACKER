# HOS Tracker Admin (programa de escritorio)

Programa de Windows que abre el panel de administración (`admin/index.html`).

- La pantalla se carga desde `https://lloammes81.github.io/HOS-TRACKER/admin/`,
  así que cada cambio en `admin/index.html` llega solo al abrir el programa.
  Sin internet abre la copia que trae adentro.
- El instalador lo arma GitHub Actions (`.github/workflows/escritorio.yml`) cuando
  cambia algo en `escritorio/`, y lo publica en Releases:
  https://github.com/lloammes81/HOS-TRACKER/releases/latest/download/HOS-Tracker-Admin-Setup.exe
