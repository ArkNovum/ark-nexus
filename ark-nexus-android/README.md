# ARK NEXUS para Android (APK con Qwen local)

1. Crea un repositorio en github.com y sube **todo el contenido de esta carpeta** (incluida `.github`).
2. Pestaña **Actions → Build APK** (corre sola al subir; o pulsa *Run workflow*). Tarda ~15–40 min la primera vez.
3. Al terminar, descarga `app-debug.apk` desde **Releases** (o desde *Artifacts*) e instálalo en el celular
   (permite «instalar apps desconocidas»).
4. En la app: Asistente → **Modelos** → descarga Qwen3 0.6B / 1.7B / 4B (una vez, con Wi-Fi) → **Usar**.

Sin modelo, el asistente funciona igual con el motor de reglas. Requiere Android con procesador de 64 bits (arm64).
Si el build falla, copia las últimas líneas del log rojo en Actions y pídele a Claude que lo corrija.
