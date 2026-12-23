# Ajusta el proyecto Android generado por Capacitor (se ejecuta dentro de android-build)
import os
import re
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

# 4) Registro de cierres: guarda el error si la app se cierra y lo muestra al volver a abrirla
import glob
ma = glob.glob('android/app/src/main/java/**/MainActivity.java', recursive=True)[0]
pkg = re.search(r'package ([\w.]+);', open(ma, encoding='utf-8').read()).group(1)
java = """package __PKG__;

import android.content.Context;
import android.content.SharedPreferences;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import com.getcapacitor.BridgeActivity;
import java.io.PrintWriter;
import java.io.StringWriter;

public class MainActivity extends BridgeActivity {

    public static class CrashBridge {
        private final Context ctx;
        public CrashBridge(Context c) { this.ctx = c; }

        @JavascriptInterface
        public String lastCrash() {
            SharedPreferences p = ctx.getSharedPreferences("crash", Context.MODE_PRIVATE);
            String s = p.getString("last", "");
            p.edit().remove("last").commit();
            return s;
        }
    }

    @Override
    public void onCreate(Bundle savedInstanceState) {
        final Context appCtx = getApplicationContext();
        final Thread.UncaughtExceptionHandler previous = Thread.getDefaultUncaughtExceptionHandler();
        Thread.setDefaultUncaughtExceptionHandler(new Thread.UncaughtExceptionHandler() {
            @Override
            public void uncaughtException(Thread t, Throwable e) {
                try {
                    StringWriter sw = new StringWriter();
                    e.printStackTrace(new PrintWriter(sw));
                    String txt = "Hilo: " + t.getName() + "\\n" + sw.toString();
                    appCtx.getSharedPreferences("crash", Context.MODE_PRIVATE).edit().putString("last", txt).commit();
                } catch (Throwable ignored) {
                }
                if (previous != null) {
                    previous.uncaughtException(t, e);
                }
            }
        });
        super.onCreate(savedInstanceState);
        try {
            getBridge().getWebView().addJavascriptInterface(new CrashBridge(appCtx), "CrashInfo");
        } catch (Throwable ignored) {
        }
    }
}
""".replace('__PKG__', pkg)
open(ma, 'w', encoding='utf-8').write(java)

# 5) Refuerzo del plugin de voz: evita un cierre si el motor informa un rango de texto invalido
tp = glob.glob('node_modules/@capacitor-community/text-to-speech/android/src/main/java/**/TextToSpeechPlugin.java', recursive=True)
if tp:
    t = open(tp[0], encoding='utf-8').read()
    old = 'String spokenWord = text.substring(start, end);'
    if old in t:
        t = t.replace(old, 'String spokenWord = (start >= 0 && end <= text.length() && start <= end) ? text.substring(start, end) : "";')
        open(tp[0], 'w', encoding='utf-8').write(t)
        print('Plugin de voz reforzado')
    else:
        print('AVISO: no se encontro la linea del plugin de voz')

print('Proyecto Android ajustado')
