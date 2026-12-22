# Biblia en voz alta

Biblia Reina-Valera 1909 con audio (pausa, velocidad, voz), búsqueda inteligente y modo IA opcional. Funciona sin internet.

## Cómo obtener el instalador de Windows

1. Crea una cuenta en github.com y pulsa **New repository** (ponle cualquier nombre, déjalo en Public o Private).
2. Sube TODO el contenido de esta carpeta: **Add file → Upload files**, arrastra los archivos y la carpeta `.github`, y pulsa **Commit changes**.
   Si la carpeta `.github` no se sube, crea el archivo a mano: **Add file → Create new file**, escribe como nombre `.github/workflows/build.yml` y pega el contenido del archivo build.yml.
3. Entra en la pestaña **Actions**. Si aparece un botón verde para activarlas, púlsalo.
4. Elige **Compilar instalador de Windows** → **Run workflow** → **Run workflow**.
5. Espera unos 4-6 minutos (círculo amarillo → check verde).
6. Ve a la página principal del repositorio → a la derecha, **Releases** → descarga **Instalar-Biblia-en-voz-alta.exe**.

Si en el paso 5 sale un error rojo de permisos: Settings → Actions → General → Workflow permissions → **Read and write permissions** → Save, y repite el paso 4.
