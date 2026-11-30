/*
 * Horizon Setup — configurazione iniziale di Horizon OS Tablet, in quattro passi veloci:
 * Benvenuto → Wi-Fi → Account Google (facoltativo) → Pronto.
 * Appena parte segna il dispositivo come configurato (così Home e notifiche funzionano anche se si
 * esce prima), attiva il tema scuro e dimezza le animazioni; alla fine si disattiva e lascia la Home
 * a Horizon Launcher.
 */
package org.horizon.setup;

import android.app.Activity;
import android.app.UiModeManager;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.net.ConnectivityManager;
import android.net.NetworkInfo;
import android.os.Bundle;
import android.os.Handler;
import android.provider.Settings;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

public class SetupActivity extends Activity {
    static final int ACCENT = 0xFFCC4DF0, TEXT = 0xFFF3E6F7, SUB = 0xFFBFA9CC, BG = 0xFF120818,
            CARD = 0xFF1F1229, LINE = 0xFF3A2448, OK = 0xFF60D492;

    private int step = 0;
    private FrameLayout root;
    private final Handler h = new Handler();
    private TextView netStatus;

    @Override
    protected void onCreate(Bundle b) {
        super.onCreate(b);
        getWindow().setStatusBarColor(BG);
        getWindow().setNavigationBarColor(BG);
        applySystemDefaults();
        root = new FrameLayout(this);
        root.setBackgroundColor(BG);
        setContentView(root);
        if (b != null) step = b.getInt("step", 0);
        show();
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putInt("step", step);
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (step == 1) refreshNet();
    }

    @Override
    public void onBackPressed() {
        if (step > 0) { step--; show(); }
    }

    // ------------------------------------------------------------------ impostazioni di sistema
    private void applySystemDefaults() {
        try {
            Settings.Global.putInt(getContentResolver(), Settings.Global.DEVICE_PROVISIONED, 1);
            Settings.Secure.putInt(getContentResolver(), "user_setup_complete", 1);
        } catch (Exception ignored) { }
        try {   // animazioni a metà: il tablet sembra molto più reattivo
            Settings.Global.putFloat(getContentResolver(), Settings.Global.WINDOW_ANIMATION_SCALE, 0.5f);
            Settings.Global.putFloat(getContentResolver(), Settings.Global.TRANSITION_ANIMATION_SCALE, 0.5f);
            Settings.Global.putFloat(getContentResolver(), Settings.Global.ANIMATOR_DURATION_SCALE, 0.5f);
        } catch (Exception ignored) { }
        try {   // navigazione a 3 tasti: i gesti dipendevano dal launcher di LineageOS, che non c'è più
            Object om = getSystemService("overlay");
            om.getClass().getMethod("setEnabledExclusiveInCategory", String.class, android.os.UserHandle.class)
                    .invoke(om, "com.android.internal.systemui.navbar.threebutton", android.os.Process.myUserHandle());
        } catch (Throwable ignored) { }
        try {   // Horizon è scuro
            UiModeManager um = (UiModeManager) getSystemService(Context.UI_MODE_SERVICE);
            um.setNightMode(UiModeManager.MODE_NIGHT_YES);
        } catch (Exception ignored) { }
    }

    private void finishSetup() {
        applySystemDefaults();
        // la Home diventa Horizon Launcher: questa attività non comparirà più
        getPackageManager().setComponentEnabledSetting(new ComponentName(this, SetupActivity.class),
                PackageManager.COMPONENT_ENABLED_STATE_DISABLED, PackageManager.DONT_KILL_APP);
        Intent home = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TASK);
        home.setPackage("org.horizon.launcher");
        try { startActivity(home); } catch (Exception e) {
            startActivity(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME).addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
        }
        finish();
    }

    // ------------------------------------------------------------------ passi
    private void show() {
        root.removeAllViews();
        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setGravity(Gravity.CENTER_HORIZONTAL);
        col.setPadding(dp(48), dp(48), dp(48), dp(48));
        FrameLayout.LayoutParams clp = new FrameLayout.LayoutParams(Math.min(dp(760), getResources().getDisplayMetrics().widthPixels),
                ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.CENTER);
        root.addView(col, clp);
        col.addView(dots());

        switch (step) {
            case 0:
                col.addView(logo());
                col.addView(title("Benvenuto su Horizon OS"));
                col.addView(sub("Il tablet è quasi pronto. Bastano pochi secondi."));
                col.addView(primary("Inizia", new View.OnClickListener() {
                    @Override public void onClick(View v) { step = 1; show(); }
                }));
                break;
            case 1:
                col.addView(title("Connettiti al Wi-Fi"));
                col.addView(sub("Serve per Google Play, gli aggiornamenti e Horizon Kinect."));
                netStatus = sub("");
                col.addView(netStatus);
                col.addView(primary("Scegli la rete Wi-Fi", new View.OnClickListener() {
                    @Override public void onClick(View v) {
                        open(new Intent("android.settings.panel.action.WIFI"), new Intent(Settings.ACTION_WIFI_SETTINGS));
                    }
                }));
                col.addView(secondary("Avanti", new View.OnClickListener() {
                    @Override public void onClick(View v) { step = 2; show(); }
                }));
                refreshNet();
                break;
            case 2:
                col.addView(title("Account Google"));
                col.addView(sub("Facoltativo: serve per il Play Store. Puoi aggiungerlo anche dopo da Impostazioni → Account."));
                col.addView(primary("Accedi con Google", new View.OnClickListener() {
                    @Override public void onClick(View v) {
                        Intent i = new Intent(Settings.ACTION_ADD_ACCOUNT)
                                .putExtra(Settings.EXTRA_ACCOUNT_TYPES, new String[]{"com.google"});
                        open(i, new Intent(Settings.ACTION_SYNC_SETTINGS));
                    }
                }));
                col.addView(secondary("Avanti", new View.OnClickListener() {
                    @Override public void onClick(View v) { step = 3; show(); }
                }));
                break;
            default:
                col.addView(logo());
                col.addView(title("Tutto pronto"));
                col.addView(sub("Tema scuro attivo e animazioni più rapide. Tocca Start nella barra per le tue app; "
                        + "con Horizon Kinect il tablet diventa il secondo schermo del PC."));
                col.addView(primary("Inizia a usare Horizon", new View.OnClickListener() {
                    @Override public void onClick(View v) { finishSetup(); }
                }));
                break;
        }
    }

    private void refreshNet() {
        if (netStatus == null) return;
        ConnectivityManager cm = (ConnectivityManager) getSystemService(Context.CONNECTIVITY_SERVICE);
        NetworkInfo ni = cm == null ? null : cm.getActiveNetworkInfo();
        boolean on = ni != null && ni.isConnected();
        netStatus.setText(on ? "✓ Connesso" : "Non connesso");
        netStatus.setTextColor(on ? OK : SUB);
        h.removeCallbacksAndMessages(null);
        if (step == 1) h.postDelayed(new Runnable() { @Override public void run() { refreshNet(); } }, 2000);
    }

    private void open(Intent first, Intent fallback) {
        try { startActivity(first); } catch (Exception e) {
            try { startActivity(fallback); } catch (Exception ignored) { }
        }
    }

    // ------------------------------------------------------------------ grafica in stile Horizon
    int dp(float v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    private View dots() {
        LinearLayout row = new LinearLayout(this);
        row.setGravity(Gravity.CENTER);
        for (int i = 0; i < 4; i++) {
            View d = new View(this);
            GradientDrawable g = new GradientDrawable();
            g.setCornerRadius(dp(4));
            g.setColor(i == step ? ACCENT : LINE);
            d.setBackground(g);
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(i == step ? dp(28) : dp(8), dp(8));
            lp.setMargins(dp(4), 0, dp(4), dp(36));
            row.addView(d, lp);
        }
        return row;
    }

    private View logo() {
        TextView t = new TextView(this);
        t.setText("H");
        t.setTextColor(ACCENT);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 64);
        t.setGravity(Gravity.CENTER);
        GradientDrawable g = new GradientDrawable();
        g.setColor(CARD);
        g.setCornerRadius(dp(32));
        g.setStroke(dp(1), LINE);
        t.setBackground(g);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(128), dp(128));
        lp.bottomMargin = dp(28);
        t.setLayoutParams(lp);
        return t;
    }

    private TextView title(String s) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(TEXT);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 34);
        t.setGravity(Gravity.CENTER);
        return t;
    }

    private TextView sub(String s) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(SUB);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        t.setGravity(Gravity.CENTER);
        t.setPadding(0, dp(12), 0, dp(8));
        return t;
    }

    private TextView pillButton(String s, int bg, int fg, View.OnClickListener l) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextColor(fg);
        t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        t.setGravity(Gravity.CENTER);
        t.setPadding(dp(36), dp(15), dp(36), dp(15));
        GradientDrawable g = new GradientDrawable();
        g.setColor(bg);
        g.setCornerRadius(dp(999));
        if (bg == Color.TRANSPARENT) g.setStroke(dp(1), LINE);
        t.setBackground(g);
        t.setOnClickListener(l);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        lp.topMargin = dp(18);
        t.setLayoutParams(lp);
        return t;
    }

    private TextView primary(String s, View.OnClickListener l) { return pillButton(s, ACCENT, Color.WHITE, l); }

    private TextView secondary(String s, View.OnClickListener l) { return pillButton(s, Color.TRANSPARENT, TEXT, l); }
}
