# Ajusta el proyecto Android generado por Capacitor (se ejecuta dentro de android-build)
import os
run = os.environ.get('RUN', '1')

# 1) Pagina: scripts nativos y margenes seguros (pantalla completa de Android)
p = 'www/index.html'
s = open(p, encoding='utf-8').read()
extra = ('<style>:root{padding-top:var(--safe-area-inset-top,env(safe-area-inset-top,0px))!important;'
         'padding-bottom:var(--safe-area-inset-bottom,env(safe-area-inset-bottom,0px))!important}'
         'body::before{height:var(--safe-area-inset-top,env(safe-area-inset-top,0px))!important}</style>'
         '<script src="native.js"></script>')
assert '</head>' in s
open(p, 'w', encoding='utf-8').write(s.replace('</head>', extra + '</head>', 1))

# 2) Permisos de audio en segundo plano y notificaciones
p = 'android/app/src/main/AndroidManifest.xml'
s = open(p, encoding='utf-8').read()
perms = ('<uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />\n'
         '    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />\n'
         '    <uses-permission android:name="android.permission.WAKE_LOCK" />\n')
assert '<!-- Permissions -->' in s
open(p, 'w', encoding='utf-8').write(s.replace('<!-- Permissions -->', '<!-- Permissions -->\n    ' + perms, 1))

# 3) Version y firma
p = 'android/app/build.gradle'
g = open(p, encoding='utf-8').read()
assert 'versionCode 1' in g and '    buildTypes {' in g and 'minifyEnabled false' in g
g = g.replace('versionCode 1', 'versionCode ' + run, 1).replace('versionName "1.0"', 'versionName "1.0.' + run + '"', 1)
sign = '''    signingConfigs {
        release {
            if (System.getenv("KS_PATH")) {
                storeFile file(System.getenv("KS_PATH"))
                storePassword System.getenv("KS_PASS")
                keyAlias System.getenv("KEY_ALIAS")
                keyPassword System.getenv("KEY_PASS")
            }
        }
    }
'''
g = g.replace('    buildTypes {', sign + '    buildTypes {', 1)
g = g.replace('        release {\n            minifyEnabled false',
              '        release {\n            if (System.getenv("KS_PATH")) { signingConfig signingConfigs.release }\n            minifyEnabled false', 1)
assert 'signingConfig signingConfigs.release' in g
open(p, 'w', encoding='utf-8').write(g)
print('Proyecto Android ajustado')
