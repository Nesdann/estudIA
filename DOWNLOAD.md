# Descargar y ejecutar estudIA en Ubuntu o Windows

Esta guía instala estudIA como una app web local dentro de Docker. No hace falta instalar Python ni las librerías del proyecto: Docker construye y ejecuta todo. La primera compilación descarga la imagen base y las dependencias, así que requiere conexión a Internet.

## 1. Descargar el proyecto

1. Abrí el [repositorio de estudIA en GitHub](https://github.com/Nesdann/estudIA).
2. Elegí **Code → Download ZIP** y extraé el ZIP, por ejemplo, en `~/Aplicaciones/estudIA`.
3. Abrí una terminal dentro de esa carpeta. Allí deben estar `compose.yaml` e `iniciar.sh`.

También podés clonar el repositorio si tenés Git:

```bash
git clone https://github.com/Nesdann/estudIA.git
cd estudIA
```

> El repositorio debe ser accesible para tu cuenta de GitHub. Si no tenés acceso, pedile al responsable una copia o un paquete de lanzamiento.

## 2. Instalar Docker en Ubuntu

Instalá Docker Engine y el complemento Docker Compose siguiendo la [guía oficial para Ubuntu](https://docs.docker.com/engine/install/ubuntu/). Al terminar, verificá que funcionen:

```bash
docker --version
docker compose version
docker info
```

Si Docker requiere permisos, seguí la sección de [Linux post-install](https://docs.docker.com/engine/install/linux-postinstall/). Agregar el usuario al grupo `docker` equivale a darle permisos de administrador sobre el equipo; revisá esa advertencia en la documentación oficial. Como alternativa, usá Docker con `sudo` y modificá los scripts para anteponer `sudo` a cada comando `docker`.

## Windows 10/11

1. Instalá [Docker Desktop para Windows](https://docs.docker.com/desktop/setup/install/windows-install/) y habilitá el backend WSL 2 si el instalador lo solicita.
2. Abrí Docker Desktop y esperá a que indique que el motor está iniciado. Usá el modo **Linux containers**; la imagen de estudIA es Linux y Docker Desktop la ejecuta dentro de su entorno WSL 2.
3. Extraé el ZIP del proyecto.
4. Hacé doble clic en `iniciar-windows.bat`. Se abre una consola, construye y arranca la app y muestra la dirección local. No cierres Docker Desktop mientras la estés usando.

También podés abrir PowerShell en la carpeta del proyecto (clic derecho → **Abrir en Terminal**) y ejecutar el lanzador directamente:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\iniciar.ps1
```

El script construye y arranca la app, y muestra la dirección local real al terminar. Abrila en el navegador; normalmente será `http://127.0.0.1:8000/ui`. Si el puerto está ocupado, cambiá `ESTUDIA_PORT` en `.env` y ejecutá el lanzador de nuevo.

Para detenerla sin borrar los datos, abrí PowerShell en la carpeta del proyecto y ejecutá:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\detener.ps1
```

Para crear un respaldo mientras la app está activa:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\respaldo.ps1
```

Para restaurar un archivo `.tar.gz` creado por el respaldo, primero guardá una copia del estado actual. La restauración detiene la app, reconstruye la imagen si hace falta y extrae el respaldo en el volumen persistente:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\restaurar.ps1 .\respaldo\estudia-AAAAMMDD-HHMMSS.tar.gz
```

Después, volvé a arrancar con `iniciar.ps1`. Los scripts también se pueden ejecutar desde PowerShell 7 (`pwsh`) cambiando `powershell` por `pwsh`.

## 3. Ubuntu: arrancar

Desde la carpeta del proyecto:

```bash
bash iniciar.sh
```

El lanzador comprueba Docker, prepara `.env` si todavía no existe y construye/arranca la app. Abrí:

**http://127.0.0.1:8000/ui**

La primera compilación puede tardar unos minutos. Para ver el estado y los registros:

```bash
docker compose ps
docker compose logs -f app
```

Para salir de los registros, presioná `Ctrl+C`; eso no detiene la app.

Si el puerto 8000 ya está ocupado, editá `.env` y cambiá `ESTUDIA_PORT`, por ejemplo a `8001`, y abrí `http://127.0.0.1:8001/ui`.

## 4. Ubuntu: configurar Gemini (opcional)

La app se puede abrir y organizar sin una clave de Gemini; las funciones de IA necesitan una.

- **Desde la interfaz:** entrá a **Ajustes** y guardá tu clave de Gemini.
- **Por entorno:** editá `.env` y completá `GEMINI_API_KEY=...`; luego reiniciá con `docker compose up -d`.

No compartas ni publiques el archivo `.env`. Está excluido del repositorio. La clave que se guarda desde la interfaz se almacena en la base de datos local; esta aplicación está pensada para uso personal en tu equipo.

## 5. Ubuntu: detener, actualizar y respaldar

Detener sin borrar datos:

```bash
bash detener.sh
```

Volver a arrancar:

```bash
bash iniciar.sh
```

Crear un respaldo de la base de datos y los archivos subidos (con la app en ejecución):

```bash
bash respaldo.sh
```

En Windows, usá `respaldo.ps1` como se indica arriba; transmite el archivo como bytes para no dañarlo con la codificación de PowerShell.

El archivo comprimido queda en `respaldo/`. Guardalo en un lugar seguro. Para restaurar, primero detené la app y guardá una copia del estado actual. Luego importá el respaldo al volumen y arrancá de nuevo:

```bash
docker compose down
docker compose run --rm -T --entrypoint tar app -xzf - -C /data < respaldo/ARCHIVO.tar.gz
bash iniciar.sh
```

Reemplazá `ARCHIVO.tar.gz` por el nombre real. La restauración reemplaza archivos con el mismo nombre y conserva cualquier dato adicional que ya estuviera en el volumen. No ejecutes `docker compose down -v`: eso elimina el volumen con los datos.

Para actualizar desde Git:

```bash
git pull
bash iniciar.sh
```

Si instalaste desde ZIP, descargá y extraé la nueva versión sobre la carpeta existente (sin borrar `.env` ni `respaldo/`) y ejecutá `bash iniciar.sh`. La base de datos y los archivos quedan en un volumen Docker persistente llamado `estudia-data`, separado del código.

## Seguridad y alcance

- La app escucha únicamente en `127.0.0.1` por defecto; no la publiques en Internet ni abras el puerto en el router. No incluye autenticación multiusuario.
- La base de datos y los archivos subidos se guardan en el volumen Docker `estudia-data`. `bash detener.sh` conserva ese volumen.
- Si ya usabas una copia de estudIA directamente con Python, sus datos locales no se importan automáticamente a Docker. Conservá esa carpeta `data/` hasta migrar o respaldar su base y archivos.
- Esta instalación funciona en Ubuntu con Docker Engine/Compose v2 y Windows 10/11 con Docker Desktop/WSL 2. El código se descarga desde GitHub; no se distribuye un paquete nativo `.deb` ni un `.exe` compilado.
- Para soporte de PDF, el contenedor instala `poppler-utils` automáticamente.
