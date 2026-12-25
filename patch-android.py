# Ajusta el proyecto Android generado por Capacitor (se ejecuta dentro de android-build)
import os
import re
import glob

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
perms = ('<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />\n'
         '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />\n'
         '    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />\n'
         '    <uses-permission android:name="android.permission.WAKE_LOCK" />\n')
assert '<!-- Permissions -->' in s
s = s.replace('<!-- Permissions -->', '<!-- Permissions -->\n    ' + perms, 1)

# Registrar el servicio de audio en segundo plano
svc = '''
        <service
            android:name=".AudioKeepAliveService"
            android:exported="false"
            android:foregroundServiceType="mediaPlayback" />
'''
if 'AudioKeepAliveService' not in s:
    if '</application>' in s:
        s = s.replace('</application>', svc + '    </application>', 1)
    else:
        raise SystemExit('No </application> in manifest')
open(p, 'w', encoding='utf-8').write(s)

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

# 4) MainActivity: crash log + KeepAlive bridge + no pausar WebView mientras habla
ma = glob.glob('android/app/src/main/java/**/MainActivity.java', recursive=True)[0]
pkg = re.search(r'package ([\w.]+);', open(ma, encoding='utf-8').read()).group(1)
java_main = r'''package __PKG__;

import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Bundle;
import android.os.PowerManager;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import com.getcapacitor.BridgeActivity;
import java.io.PrintWriter;
import java.io.StringWriter;

public class MainActivity extends BridgeActivity {

    private static boolean keepAliveOn = false;
    private PowerManager.WakeLock wakeLock;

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

    public static class KeepAliveBridge {
        private final MainActivity act;
        public KeepAliveBridge(MainActivity a) { this.act = a; }

        @JavascriptInterface
        public void set(int on) {
            act.runOnUiThread(() -> act.setKeepAlive(on != 0));
        }
    }

    void setKeepAlive(boolean on) {
        keepAliveOn = on;
        try {
            if (on) {
                if (wakeLock == null) {
                    PowerManager pm = (PowerManager) getSystemService(Context.POWER_SERVICE);
                    wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "biblia:tts");
                    wakeLock.setReferenceCounted(false);
                }
                if (!wakeLock.isHeld()) wakeLock.acquire();
                Intent i = new Intent(this, AudioKeepAliveService.class);
                if (Build.VERSION.SDK_INT >= 26) startForegroundService(i);
                else startService(i);
            } else {
                if (wakeLock != null && wakeLock.isHeld()) wakeLock.release();
                stopService(new Intent(this, AudioKeepAliveService.class));
            }
        } catch (Throwable ignored) {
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
                    String txt = "Hilo: " + t.getName() + "\n" + sw.toString();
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
            WebView wv = getBridge().getWebView();
            wv.addJavascriptInterface(new CrashBridge(appCtx), "CrashInfo");
            wv.addJavascriptInterface(new KeepAliveBridge(this), "KeepAlive");
            // Evita que el WebView congele los timers en segundo plano
            wv.getSettings().setMediaPlaybackRequiresUserGesture(false);
        } catch (Throwable ignored) {
        }
    }

    @Override
    public void onPause() {
        super.onPause();
        // Si está leyendo, reanudar el WebView para que se recarguen los 7 versículos
        if (keepAliveOn) {
            try {
                getBridge().getWebView().onResume();
            } catch (Throwable ignored) {
            }
        }
    }

    @Override
    public void onDestroy() {
        try { setKeepAlive(false); } catch (Throwable ignored) {}
        super.onDestroy();
    }
}
'''.replace('__PKG__', pkg)
open(ma, 'w', encoding='utf-8').write(java_main)

# Servicio en primer plano (mantiene el proceso vivo con pantalla apagada)
svc_path = os.path.join(os.path.dirname(ma), 'AudioKeepAliveService.java')
java_svc = r'''package __PKG__;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.os.Build;
import android.os.IBinder;
import androidx.core.app.NotificationCompat;

public class AudioKeepAliveService extends Service {
    private static final String CH = "biblia_audio";
    private static final int ID = 4242;

    @Override
    public void onCreate() {
        super.onCreate();
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel c = new NotificationChannel(CH, "Lectura en voz alta", NotificationManager.IMPORTANCE_LOW);
            c.setDescription("Mantiene la lectura con la pantalla apagada");
            c.setSound(null, null);
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(c);
        }
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        Intent open = new Intent(this, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int piFlags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= 23) piFlags |= PendingIntent.FLAG_IMMUTABLE;
        PendingIntent pi = PendingIntent.getActivity(this, 0, open, piFlags);

        Notification n = new NotificationCompat.Builder(this, CH)
                .setContentTitle("Biblia en voz alta")
                .setContentText("Leyendo…")
                .setSmallIcon(getApplicationInfo().icon)
                .setContentIntent(pi)
                .setOngoing(true)
                .setSilent(true)
                .build();

        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(ID, n, android.content.pm.ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        } else {
            startForeground(ID, n);
        }
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        stopForeground(true);
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }
}
'''.replace('__PKG__', pkg)
open(svc_path, 'w', encoding='utf-8').write(java_svc)

# 5) Refuerzo del plugin de voz: evita un cierre si el motor informa un rango de texto invalido
tp = glob.glob('node_modules/@capacitor-community/text-to-speech/android/src/main/java/**/TextToSpeechPlugin.java', recursive=True)
if tp:
    t = open(tp[0], encoding='utf-8').read()
    old = 'String spokenWord = text.substring(start, end);'
    if old in t:
        t = t.replace(old,
            'String spokenWord = (start >= 0 && end > start && end <= text.length()) ? text.substring(start, end) : "";')
        open(tp[0], 'w', encoding='utf-8').write(t)

print('patch-android.py applied OK')
