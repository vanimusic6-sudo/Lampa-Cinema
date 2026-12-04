# Lampa

Все исходники приложения **lampa**, всем желающим прошу до хаты :)

Приветствуется ваши идеи и правки в коде, сделаем вместе приложение еще лучше!

MSX версия тут: https://github.com/yumata/lampa

## Как запустить

Открываем CMD и запускаем команду `npm install`

Затем запускаем команду `npm run start`

Открываем браузер и вводим адрес `http://localhost:3000`

## Документация

В приложении появилась документация, которая будет постоянно обновляться и дополняться. Выполните команду `npm run doc` затем перейдите в папку `build/doc` и откройте файл `index.html`

И техническая документация от ИИ с обновлением раз в неделю [![DeepWiki](https://deepwiki.com/badge.svg)](https://deepwiki.com/yumata/lampa-source)

## Переход на версию 3.0
В версии 3.0 произошли значительные изменения в структуре проекта и кодовой базе. Пожалуйста, ознакомьтесь с [руководством по миграции](UPGRADE.md), чтобы узнать, как обновить ваше приложение до новой версии.
## Локальная Android-сборка с офлайн-режимом

Ветка основана на `yumata/lampa-source` (`9c2c173`). В APK входят интерфейс и ресурсы Lampa. При запуске без интернета доступны сохранённые карточки, история, закладки и ранее установленные плагины, которые сохранили рабочую копию. Скачанные в Capsule Online проверьте в разделе «Загрузки». Часть сетевых постеров без соединения может заменяться заглушками. Для сохранения плагинов, которые раньше не кэшировались, один раз откройте обновлённое приложение с интернетом и дождитесь загрузки плагинов.

В «Настройки → Плеер» есть два независимых пункта «Тип плеера» и «Плеер для трейлеров». Режим Android передаёт текущий HTTPS-поток приложению, выбранному в Android. Трейлеры YouTube открываются через приложения, зарегистрированные в системе для ссылок YouTube. При невозможности передать ссылку Lampa запускает встроенный плеер. Сеанс внешнего плеера не синхронизирует прогресс и очередь с Lampa.

```sh
npm install
npm run build:offline
ANDROID_SDK_ROOT=/path/to/android-sdk ./android-offline/build.sh
```

Для APK нужны JDK, Android SDK Platform 36 и Build Tools 36.0.0. Скрипт поддерживает параметры `LAMPA_ANDROID_PLATFORM`, `LAMPA_ANDROID_BUILD_TOOLS` и `LAMPA_ANDROID_KEYSTORE`. Файл сборки находится в `build/android-offline/Lampa-Offline-0.3.3-DEV.apk`. В комплекте используется системный шрифт, файлы Segoe UI не упаковываются.

Для установки рядом с 0.2.1 соберите APK с `LAMPA_ANDROID_APPLICATION_ID=com.vanimusic.lampa.offline.player`. У отдельного приложения своё хранилище. Обычная сборка сохраняет идентификатор установленной Lampa Offline и обновляется поверх неё при совпадении подписи.

## 0.3.3 — stock UI refactoring

Source baseline: the local 0.2.2 source archive (upstream revision recorded above); native Android wrapper and signing configuration retained from 0.3.2. All stock JS templates restored byte-for-byte, including the plugin-facing selectors. No Cinema layout/shortcut customization code is retained. The Android-only `index/android-offline/layout.css` is the single small style layer; original `public/css/app.css` is unchanged. Retained correctness fixes for missing metadata, plugin settings registration, input escaping, background rendering and sockets. Background work now ignores stale blur results, uses the bundled bokeh assets, caps cached backgrounds, and avoids an extra full-size fade canvas in the offline bundle. No added runtime dependencies.

The package ID of the delivered APK and manifest is `com.vanimusic.lampa.offline.player`. Version code 16. The supplied APK was repackaged from 0.3.2 (native dex and resources unchanged) with the restored web bundle, not compiled using the Android SDK. `prebuilt/app.min.js` contains the exact delivered web JavaScript. The source build can be regenerated with the commands above on a machine with the SDK and Node dependencies; that full toolchain was not available for this delivery. The permanent PKCS#12 signing key and its password are deliberately not included. See `android-offline/SIGNING.md`.

Checks performed: Node syntax check of deployed bundle, archive CRC and stored-entry alignment, APK v2 signature and content digest verified against the pinned certificate, stock template equality, and Chromium isolated layout checks for 320×640, 390×844, 430×932, 844×390, 1280×720, 1920×1080 (stable header, stable button geometry on focus, no action-row overflow). Full browser startup was blocked by the execution environment; physical Android/TV and live plugins were not tested. No Git branch was modified; this is a local archive build.

## 0.3.4 — stock card polish
Larger adaptive action buttons with stable focus geometry; primary and priority actions get full-width touch targets in portrait. More compact reaction and metadata rows, less empty space before the description and a continuous poster fade. Original templates, callbacks and native code retained. No new dependencies.

## 0.3.5 — stock component refinement
Expanded portrait layout to 580 CSS pixels, with independent landscape touch rules. Larger primary action (56 CSS px) and secondary targets (48 CSS px), consistent neutral surfaces, compact select rows with visible descriptions, inset focus rings, stable navigation, less per-poster backdrop filtering, reduced-motion handling. All existing templates, JS, native resources and handlers retained. No new runtime dependencies. Tested actual stock templates as isolated layout fixtures in Chromium: eight card layouts with seven extra simulated plugin actions, six settings/navigation layouts, long names, hidden settings, focus stability and reduced motion. These are not full Android or live plugin tests. APK repackaged from 0.3.4 with versionCode 18 and versionName 0.3.5, signed with the pinned v2 certificate; signature and content digest, CRC, native byte equality and stored-entry alignment verified. No Git branch changed. Android SDK not installed here; original full-build instructions remain valid.

## 0.3.6 — mobile layout cleanup
Replaced uneven portrait action flex rows with a two-column grid; primary actions span both columns. Disabled vertical edge masks for mobile content/settings/select surfaces, preserving horizontal and TV masks. Aligned simple toggle values beside their names without assuming binary state; kept original handlers and complex plugin rows. Refined catalog heading spacing and inset type/quality badges, navigation labels, and settings typography. No new dependencies. Chromium fixture checks: eight card sizes (including injected buttons), six settings/navigation sizes, four portrait geometry checks. APK repackaged from 0.3.5, versionCode 19, original signing certificate, original native resources and JS. No Android device or live plugin tests; no Git checkout/branch change.

### 0.3.7 DEV
Stock film details refined from 0.3.6. Larger actions, mobile catalog poster sizing, restrained corners, touch feedback, and 41 independently drawn sprite symbols. IDs and callback contracts unchanged. Prebuilt bundle updated to match the sprite template; native binary unchanged. Chromium geometry checks only, not device testing.

## 0.4.0 WebView source archive
This standalone archive excludes the 0.4.1 Compose prototype and its hybrid smoke test. The Java Android wrapper, web sources, startup animation, scroll masks and prebuilt JavaScript are retained. The permanent signing key and password are not included. See UPGRADE-0.4.0.md and android-offline/SIGNING.md.
