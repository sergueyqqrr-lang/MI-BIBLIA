# Ajusta el proyecto Android generado por Capacitor (se ejecuta dentro de android-build)
import os
import re
import glob

run = os.environ.get('RUN', '1')

# 1) Pagina: scripts nativos y margenes seguros
p = 'www/index.html'
s = open(p, encoding='utf-8').read()
extra = ('<style>:root{padding-top:var(--safe-area-inset-top,env(safe-area-inset-top,0px))!important;'
         'padding-bottom:var(--safe-area-inset-bottom,env(safe-area-inset-bottom,0px))!important}'
         'body::before{height:var(--safe-area-inset-top,env(safe-area-inset-top,0px))!important}</style>'
         '<script src="native.js"></script>')
assert '</head>' in s
open(p, 'w', encoding='utf-8').write(s.replace('</head>', extra + '</head>', 1))

# 2) Permisos + servicio TTS nativo
p = 'android/app/src/main/AndroidManifest.xml'
s = open(p, encoding='utf-8').read()
perms = ('<uses-permission android:name="android.permission.FOREGROUND_SERVICE" />\n'
         '    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />\n'
         '    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />\n'
         '    <uses-permission android:name="android.permission.WAKE_LOCK" />\n')
if 'FOREGROUND_SERVICE_MEDIA_PLAYBACK' not in s:
    assert '<!-- Permissions -->' in s
    s = s.replace('<!-- Permissions -->', '<!-- Permissions -->\n    ' + perms, 1)

svc = '''
        <service
            android:name=".TtsReaderService"
            android:exported="false"
            android:foregroundServiceType="mediaPlayback" />
'''
if 'TtsReaderService' not in s:
    assert '</application>' in s
    s = s.replace('</application>', svc + '    </application>', 1)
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

# 4) MainActivity + puente JS TtsReader
ma = glob.glob('android/app/src/main/java/**/MainActivity.java', recursive=True)[0]
pkg = re.search(r'package ([\w.]+);', open(ma, encoding='utf-8').read()).group(1)
java_dir = os.path.dirname(ma)

java_main = r'''package __PKG__;

import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.ServiceConnection;
import android.content.SharedPreferences;
import android.os.Build;
import android.os.Bundle;
import android.os.IBinder;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import com.getcapacitor.BridgeActivity;
import java.io.PrintWriter;
import java.io.StringWriter;

public class MainActivity extends BridgeActivity {

    private TtsReaderService ttsService;
    private boolean bound = false;

    private final ServiceConnection conn = new ServiceConnection() {
        @Override public void onServiceConnected(ComponentName n, IBinder b) {
            TtsReaderService.LocalBinder lb = (TtsReaderService.LocalBinder) b;
            ttsService = lb.getService();
            bound = true;
            ttsService.setWebView(getBridge().getWebView());
            if (pendingJson != null) {
                ttsService.startReading(pendingJson, pendingRate);
                pendingJson = null;
            }
        }
        @Override public void onServiceDisconnected(ComponentName n) {
            bound = false;
            ttsService = null;
        }
    };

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

    private String pendingJson = null;
    private float pendingRate = 1f;

    public class TtsBridge {
        @JavascriptInterface
        public void start(String itemsJson, float rate) {
            runOnUiThread(() -> {
                pendingJson = itemsJson;
                pendingRate = rate;
                ensureService();
                if (ttsService != null) {
                    ttsService.startReading(itemsJson, rate);
                    pendingJson = null;
                }
            });
        }
        @JavascriptInterface
        public void append(String itemsJson) {
            runOnUiThread(() -> {
                if (ttsService != null) ttsService.append(itemsJson);
            });
        }
        @JavascriptInterface
        public void pause() {
            runOnUiThread(() -> { if (ttsService != null) ttsService.pauseReading(); });
        }
        @JavascriptInterface
        public void resume() {
            runOnUiThread(() -> { if (ttsService != null) ttsService.resumeReading(); });
        }
        @JavascriptInterface
        public void stop() {
            runOnUiThread(() -> {
                pendingJson = null;
                if (ttsService != null) ttsService.stopReading();
            });
        }
    }

    private void ensureService() {
        Intent i = new Intent(this, TtsReaderService.class);
        if (Build.VERSION.SDK_INT >= 26) startForegroundService(i);
        else startService(i);
        if (!bound) bindService(i, conn, Context.BIND_AUTO_CREATE);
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
                    appCtx.getSharedPreferences("crash", Context.MODE_PRIVATE)
                            .edit().putString("last", "Hilo: " + t.getName() + "\n" + sw).commit();
                } catch (Throwable ignored) {}
                if (previous != null) previous.uncaughtException(t, e);
            }
        });
        super.onCreate(savedInstanceState);
        try {
            WebView wv = getBridge().getWebView();
            wv.addJavascriptInterface(new CrashBridge(appCtx), "CrashInfo");
            wv.addJavascriptInterface(new TtsBridge(), "TtsReader");
            wv.getSettings().setMediaPlaybackRequiresUserGesture(false);
        } catch (Throwable ignored) {}
    }

    @Override
    public void onDestroy() {
        try {
            if (bound) { unbindService(conn); bound = false; }
            stopService(new Intent(this, TtsReaderService.class));
        } catch (Throwable ignored) {}
        super.onDestroy();
    }
}
'''.replace('__PKG__', pkg)
open(ma, 'w', encoding='utf-8').write(java_main)

# 5) Servicio nativo TTS continuo
java_svc = r'''package __PKG__;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.os.Binder;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import android.speech.tts.TextToSpeech;
import android.speech.tts.UtteranceProgressListener;
import android.webkit.WebView;
import androidx.core.app.NotificationCompat;
import org.json.JSONArray;
import org.json.JSONObject;
import java.util.ArrayList;
import java.util.HashMap;
import java.util.Locale;

public class TtsReaderService extends Service implements TextToSpeech.OnInitListener {

    public class LocalBinder extends Binder {
        TtsReaderService getService() { return TtsReaderService.this; }
    }

    private final IBinder binder = new LocalBinder();
    private final Handler main = new Handler(Looper.getMainLooper());
    private TextToSpeech tts;
    private boolean ttsReady = false;
    private final ArrayList<Item> queue = new ArrayList<>();
    private int index = 0;
    private boolean paused = false;
    private boolean running = false;
    private float rate = 1f;
    private WebView webView;
    private PowerManager.WakeLock wakeLock;
    private static final String CH = "biblia_tts";
    private static final int NID = 4242;

    static class Item {
        String text; int b, c, v;
        Item(String t, int b, int c, int v) { text = t; this.b = b; this.c = c; this.v = v; }
    }

    @Override
    public void onCreate() {
        super.onCreate();
        tts = new TextToSpeech(this, this);
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationChannel ch = new NotificationChannel(CH, "Lectura en voz alta", NotificationManager.IMPORTANCE_LOW);
            ch.setSound(null, null);
            NotificationManager nm = getSystemService(NotificationManager.class);
            if (nm != null) nm.createNotificationChannel(ch);
        }
        PowerManager pm = (PowerManager) getSystemService(POWER_SERVICE);
        wakeLock = pm.newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "biblia:tts");
        wakeLock.setReferenceCounted(false);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        startFg();
        return START_STICKY;
    }

    private void startFg() {
        Intent open = new Intent(this, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP);
        int fl = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= 23) fl |= PendingIntent.FLAG_IMMUTABLE;
        PendingIntent pi = PendingIntent.getActivity(this, 0, open, fl);
        Notification n = new NotificationCompat.Builder(this, CH)
                .setContentTitle("Biblia en voz alta")
                .setContentText("Leyendo…")
                .setSmallIcon(getApplicationInfo().icon)
                .setContentIntent(pi)
                .setOngoing(true)
                .setSilent(true)
                .build();
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(NID, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        } else {
            startForeground(NID, n);
        }
    }

    public void setWebView(WebView wv) { this.webView = wv; }

    @Override
    public void onInit(int status) {
        ttsReady = (status == TextToSpeech.SUCCESS);
        if (ttsReady) {
            tts.setLanguage(new Locale("es", "ES"));
            tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
                @Override public void onStart(String id) {
                    try {
                        int i = Integer.parseInt(id);
                        if (i >= 0 && i < queue.size()) {
                            Item it = queue.get(i);
                            js("window.__ttsProgress&&window.__ttsProgress(" + it.b + "," + it.c + "," + it.v + ")");
                        }
                    } catch (Throwable ignored) {}
                }
                @Override public void onDone(String id) {
                    main.post(() -> onUtteranceDone(id));
                }
                @Override public void onError(String id) {
                    main.post(() -> js("window.__ttsError&&window.__ttsError('Error de voz')"));
                }
            });
            if (running && !paused) speakCurrent();
        } else {
            js("window.__ttsError&&window.__ttsError('No hay motor de voz')");
        }
    }

    private void onUtteranceDone(String id) {
        if (paused || !running) return;
        try {
            int i = Integer.parseInt(id);
            if (i != index) return;
        } catch (Throwable ignored) {}
        index++;
        if (index >= queue.size()) {
            running = false;
            releaseLock();
            js("window.__ttsEnded&&window.__ttsEnded()");
            return;
        }
        if (queue.size() - index <= 8) {
            js("window.__ttsNeedMore&&window.__ttsNeedMore()");
        }
        speakCurrent();
    }

    private void speakCurrent() {
        if (!ttsReady || paused || !running || index >= queue.size()) return;
        acquireLock();
        Item it = queue.get(index);
        tts.setSpeechRate(rate);
        HashMap<String, String> params = new HashMap<>();
        params.put(TextToSpeech.Engine.KEY_PARAM_UTTERANCE_ID, String.valueOf(index));
        tts.speak(it.text, TextToSpeech.QUEUE_FLUSH, params);
    }

    public void startReading(String itemsJson, float r) {
        stopEngine();
        queue.clear();
        index = 0;
        paused = false;
        rate = r > 0.1f ? r : 1f;
        parseAppend(itemsJson);
        running = !queue.isEmpty();
        startFg();
        if (ttsReady && running) speakCurrent();
    }

    public void append(String itemsJson) {
        parseAppend(itemsJson);
        if (running && !paused && ttsReady && !tts.isSpeaking() && index < queue.size()) {
            speakCurrent();
        }
    }

    private void parseAppend(String itemsJson) {
        try {
            JSONArray arr = new JSONArray(itemsJson);
            for (int i = 0; i < arr.length(); i++) {
                JSONObject o = arr.getJSONObject(i);
                queue.add(new Item(o.getString("t"), o.getInt("b"), o.getInt("c"), o.getInt("v")));
            }
        } catch (Throwable ignored) {}
    }

    public void pauseReading() {
        paused = true;
        if (tts != null) tts.stop();
        releaseLock();
    }

    public void resumeReading() {
        if (!running) return;
        paused = false;
        if (ttsReady) speakCurrent();
    }

    public void stopReading() {
        running = false;
        paused = false;
        stopEngine();
        queue.clear();
        index = 0;
        releaseLock();
        try { stopForeground(true); } catch (Throwable ignored) {}
        stopSelf();
    }

    private void stopEngine() {
        try { if (tts != null) tts.stop(); } catch (Throwable ignored) {}
    }

    private void acquireLock() {
        try { if (wakeLock != null && !wakeLock.isHeld()) wakeLock.acquire(); } catch (Throwable ignored) {}
    }

    private void releaseLock() {
        try { if (wakeLock != null && wakeLock.isHeld()) wakeLock.release(); } catch (Throwable ignored) {}
    }

    private void js(String code) {
        final WebView wv = webView;
        if (wv == null) return;
        main.post(() -> {
            try { wv.evaluateJavascript(code, null); } catch (Throwable ignored) {}
        });
    }

    @Override
    public IBinder onBind(Intent intent) { return binder; }

    @Override
    public void onDestroy() {
        stopEngine();
        releaseLock();
        if (tts != null) {
            try { tts.shutdown(); } catch (Throwable ignored) {}
            tts = null;
        }
        super.onDestroy();
    }
}
'''.replace('__PKG__', pkg)
open(os.path.join(java_dir, 'TtsReaderService.java'), 'w', encoding='utf-8').write(java_svc)

# 6) Refuerzo plugin Capacitor TTS (fallback)
tp = glob.glob('node_modules/@capacitor-community/text-to-speech/android/src/main/java/**/TextToSpeechPlugin.java', recursive=True)
if tp:
    t = open(tp[0], encoding='utf-8').read()
    old = 'String spokenWord = text.substring(start, end);'
    if old in t:
        t = t.replace(old,
            'String spokenWord = (start >= 0 && end > start && end <= text.length()) ? text.substring(start, end) : "";')
        open(tp[0], 'w', encoding='utf-8').write(t)

print('patch-android.py: TtsReaderService nativo listo')
