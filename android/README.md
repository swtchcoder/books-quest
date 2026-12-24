# Packaging Android (WSL/Linux)

`pyside6-android-deploy` ne prend pas en charge un hôte Windows natif. Utilise
WSL Ubuntu (ou Linux/macOS), avec Python 3.10 à 3.14 et JDK 17 ou supérieur.
Le build ci-dessous produit un APK en mode `debug` pour `aarch64`.

## 1. Installer la toolchain hôte

Dans WSL Ubuntu :

```bash
sudo apt update
sudo apt install -y openjdk-17-jdk-headless python3-venv python3-pip build-essential \
  unzip pkg-config autoconf automake libtool zlib1g-dev libncurses-dev \
  libgdbm-dev libnss3-dev libssl-dev libreadline-dev libffi-dev \
  libsqlite3-dev uuid-dev

# Le venv doit rester hors du projet pour ne pas être embarqué dans l'APK.
python3 -m venv "$HOME/.venvs/books-quest-android"
source "$HOME/.venvs/books-quest-android/bin/activate"
pip install -r android/requirements.txt
```

Récupère les outils de deployment Qt dans le cache attendu par `build.sh` :

```bash
mkdir -p "$HOME/.cache"
git clone https://code.qt.io/pyside/pyside-setup.git \
  "$HOME/.cache/pyside-setup"
```

Si ta version de Qt fournit une branche de release correspondante, checkout cette
branche avant de lancer le build. `PYSIDE_SETUP_DIR` peut pointer vers un autre
emplacement.

## 2. Télécharger le SDK, le NDK et les wheels Android

Le script Qt télécharge le SDK et son NDK r28c par défaut dans
`~/.pyside6_android_deploy`. Les wheels Android de PySide6 6.12.1 sont toutefois
compilées avec le NDK r30 : il faut donc aussi installer ce NDK pour éviter une
incompatibilité de `libc++_shared.so` au lancement :

```bash
source "$HOME/.venvs/books-quest-android/bin/activate"
cd "$HOME/.cache/pyside-setup"
python3 tools/cross_compile_android/main.py \
  --download-only --skip-update --auto-accept-license
```

Puis télécharge le NDK r30 officiel :

```bash
mkdir -p "$HOME/.pyside6_android_deploy/android-ndk"
curl -L --fail \
  https://dl.google.com/android/repository/android-ndk-r30-linux.zip \
  -o "$HOME/.cache/android-ndk-r30-linux.zip"
unzip -q "$HOME/.cache/android-ndk-r30-linux.zip" \
  -d "$HOME/.pyside6_android_deploy/android-ndk"
```

Puis télécharge les wheels Android publics correspondant à PySide6 6.12.1 depuis
la page officielle Qt (aucun identifiant commercial n'est nécessaire pour ces
fichiers publics) :

```bash
cd /mnt/c/chemin/vers/books-quest
mkdir -p android/wheels
cd android/wheels
base=https://download.qt.io/official_releases/QtForPython
curl -L --fail \
  "$base/pyside6/pyside6-6.12.1-6.12.1-cp310-abi3-android_aarch64.whl" \
  -o pyside6-6.12.1-android_aarch64.whl
curl -L --fail \
  "$base/shiboken6/shiboken6-6.12.1-6.12.1-cp310-abi3-android_aarch64.whl" \
  -o shiboken6-6.12.1-android_aarch64.whl
```

Adapte le chemin du projet si tu lances les commandes depuis un autre emplacement.
Les wheels sont des fichiers `.whl` pour Android `aarch64`, pas les wheels Windows
installés dans le venv desktop.

## 3. Lancer le build

Depuis la racine du projet, dans le venv Android :

```bash
source "$HOME/.venvs/books-quest-android/bin/activate"
export PYSIDE_ANDROID_WHEEL="$(find android/wheels -iname '*pyside6*aarch64*.whl' | head -1)"
export SHIBOKEN_ANDROID_WHEEL="$(find android/wheels -iname '*shiboken6*aarch64*.whl' | head -1)"
export ANDROID_NDK_PATH="$HOME/.pyside6_android_deploy/android-ndk/android-ndk-r30"
export ANDROID_SDK_PATH="$HOME/.pyside6_android_deploy/android-sdk"

android/build.sh
```

Vérifie que les deux variables de wheels ne sont pas vides avant de lancer le
script. Le script utilise `--no-install` par défaut ; pose
`ANDROID_ALLOW_INSTALL=1` si tu veux laisser Qt installer ses dépendances de build.
Pour conserver les fichiers intermédiaires en cas d'échec, utilise
`ANDROID_KEEP_DEPLOYMENT_FILES=1 android/build.sh`.

Comme python-for-android refuse les chemins avec espaces, le script copie les
sources dans `$HOME/.cache/books-quest-android-build` avant de builder. Tu peux
choisir un autre dossier sans espaces avec `ANDROID_BUILD_DIR`. Le cache de
compilation est conservé entre deux builds ; utilise `ANDROID_CLEAN_BUILD=1` pour
le supprimer. Les APK/AAB produits sont copiés dans `dist/android` dans ton
projet Windows.

`android/deploy.py` délègue à l'outil Qt officiel puis complète le
`buildozer.spec` généré pour :

- inclure les ressources `json`, `qss`, `svg` et les images ;
- ajouter `Pillow`, `requests`, ses dépendances (`urllib3`, `idna`, `certifi`,
  `charset-normalizer`), `dicts_paths_handler` et `widgets_pagination_view`
  aux requirements Android ;
- exclure les données utilisateur, les logs et l'updater desktop ;
- ajouter la permission `INTERNET`.

Le premier build peut être long car python-for-android compile Python et les
dépendances natives. Le script vérifie la présence effective de l'APK/AAB et le
copie dans `dist/android`.

## Vérifications sur Android

- Au premier lancement, les assets statiques sont copiés dans le stockage privé
  de l'application ; les données utilisateur ne sont pas écrasées.
- L'updater Windows `.exe` est désactivé sur Android. Les mises à jour doivent
  passer par Play Store ou l'installation d'un nouvel APK.
- Tester la sélection d'une image de couverture, les liens externes, la rotation
  de l'écran et la navigation tactile sur un appareil/émulateur.
