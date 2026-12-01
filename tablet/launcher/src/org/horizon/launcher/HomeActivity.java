/*
 * Horizon Launcher — schermata home di Horizon OS Tablet.
 *
 * Come la barra di Horizon OS per PC: barra a pillola viola traslucida sospesa in basso, pulsante
 * "Start" a pillola (cerchio nero con anello chiaro + testo), app fissate in cerchi, orologio e data
 * a destra; sul desktop un orologio grande in alto a destra. "Start" apre il menu con tutte le app.
 *
 * Compilato contro android.jar API 23 (strumenti di Ubuntu): le API più nuove si usano via reflection.
 */
package org.horizon.launcher;

import android.app.Activity;
import android.app.WallpaperManager;
import android.content.BroadcastReceiver;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.content.pm.ResolveInfo;
import android.content.res.Configuration;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.provider.MediaStore;
import android.provider.Settings;
import android.text.Editable;
import android.text.TextWatcher;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.view.inputmethod.InputMethodManager;
import android.widget.AdapterView;
import android.widget.BaseAdapter;
import android.widget.EditText;
import android.widget.FrameLayout;
import android.widget.GridView;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextClock;
import android.widget.TextView;
import android.widget.Toast;

import java.io.InputStream;
import java.text.Collator;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;

public class HomeActivity extends Activity {

    // Colori di Horizon OS (tema Plasma "horizon")
    static final int ACCENT = 0xFFCC4DF0;
    static final int TEXT = 0xFFF3E6F7;
    static final int MUTED = 0xFFCBB7D6;
    static final int BAR = 0x9E4A1F5C;          // #4a1f5c al 62%
    static final int START = 0xB8CC4DF0;        // #cc4df0 al 72%
    static final int CIRCLE = 0x29FFFFFF;       // cerchio chiaro dietro le icone
    static final int PANEL = 0xF01E1029;
    static final int LINE = 0xFF3A2448;

    static final String PREFS = "horizon";
    static final String KEY_PINNED = "pinned";
    static final String KEY_WALLPAPER = "wallpaper_set";

    private final List<App> apps = new ArrayList<>();
    private final List<App> shown = new ArrayList<>();
    private LinearLayout pinnedRow;
    private FrameLayout drawer;
    private EditText search;
    private AppAdapter adapter;
    private TextView hint;
    private LinearLayout bar;
    private View desktopClock;
    private FrameLayout root;
    private SharedPreferences prefs;
    private volatile String updateName, updateUrl;     // app Horizon più nuova trovata online
    // dove si pubblicano le nuove versioni delle app (release GitHub)
    static final String REPO_TABLET = "HorizonDEV-sbx/Horizon-OS-Tablet";
    static final String REPO_KINECT = "HorizonDEV-sbx/Horizon-Kinect";

    static class App {
        final ComponentName component;
        final String label;
        final Drawable icon;
        App(ComponentName c, String l, Drawable i) { component = c; label = l; icon = i; }
    }

    // ------------------------------------------------------------------ ciclo di vita
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WALLPAPER);
        getWindow().setStatusBarColor(Color.TRANSPARENT);
        getWindow().setNavigationBarColor(Color.TRANSPARENT);

        root = new FrameLayout(this);
        immersive();
        desktopClock = buildDesktopClock();
        root.addView(desktopClock);
        root.addView(buildHint());
        root.addView(buildBar());
        root.addView(buildDrawer());
        root.setOnApplyWindowInsetsListener(new View.OnApplyWindowInsetsListener() {
            @Override public WindowInsets onApplyWindowInsets(View v, WindowInsets in) {
                int bottom = in.getSystemWindowInsetBottom(), top = in.getSystemWindowInsetTop();
                setMargins(bar, dp(12), 0, dp(12), dp(10) + bottom);
                setMargins(hint, 0, 0, 0, dp(10) + bottom + dp(76));
                View panel = drawer.getChildAt(0);
                setMargins(panel, dp(12), top + dp(16), dp(12), dp(10) + bottom + dp(76));
                setMargins(desktopClock, 0, top + dp(36), dp(48), 0);
                return in;
            }
        });
        setContentView(root);

        loadApps();
        firstRun();
        IntentFilter f = new IntentFilter();
        f.addAction(Intent.ACTION_PACKAGE_ADDED);
        f.addAction(Intent.ACTION_PACKAGE_REMOVED);
        f.addAction(Intent.ACTION_PACKAGE_CHANGED);
        f.addDataScheme("package");
        registerReceiver(packages, f);
    }

    @Override
    protected void onResume() {
        super.onResume();
        renderPinned();
        updateHint();
        checkOnline();
    }

    // ------------------------------------------------------------------ aggiornamenti via Internet
    // Le nuove versioni delle app Horizon si pubblicano nelle release GitHub del progetto
    // (HorizonLauncher-0.2.1.apk, HorizonKinect-0.2.1.apk...). Al massimo un controllo ogni 6 ore.
    private void checkOnline() {
        long last = prefs.getLong("online_check", 0);
        if (System.currentTimeMillis() - last < 6 * 3600 * 1000L) return;
        prefs.edit().putLong("online_check", System.currentTimeMillis()).apply();
        new Thread(new Runnable() {
            @Override public void run() {
                try {
                    String[][] apps = {{"HorizonLauncher", getPackageName(), "Horizon", REPO_TABLET},
                                       {"HorizonKinect", "org.horizon.kinect", "Horizon Kinect", REPO_KINECT}};
                    for (String[] a : apps) {
                        org.json.JSONArray rels;
                        try { rels = releases(a[3]); } catch (Exception e) { continue; }
                        String installed;
                        try { installed = getPackageManager().getPackageInfo(a[1], 0).versionName; }
                        catch (Exception e) { continue; }
                        String bestV = installed, bestUrl = null;
                        for (int i = 0; i < rels.length(); i++) {
                            org.json.JSONObject r = rels.getJSONObject(i);
                            if (r.optBoolean("draft") || r.optBoolean("prerelease")) continue;
                            org.json.JSONArray as = r.optJSONArray("assets");
                            for (int j = 0; as != null && j < as.length(); j++) {
                                String n = as.getJSONObject(j).optString("name");
                                if (n.startsWith(a[0] + "-") && n.endsWith(".apk")) {
                                    String v = n.substring(a[0].length() + 1, n.length() - 4);
                                    if (newer(v, bestV)) { bestV = v; bestUrl = as.getJSONObject(j).optString("browser_download_url"); }
                                }
                            }
                        }
                        if (bestUrl != null) {
                            updateName = a[2] + " " + bestV;
                            updateUrl = bestUrl;
                            runOnUiThread(new Runnable() { @Override public void run() { updateHint(); } });
                            return;
                        }
                    }
                } catch (Exception ignored) {       // niente rete: si riprova più tardi
                }
            }
        }).start();
    }

    static org.json.JSONArray releases(String repo) throws Exception {
        java.net.HttpURLConnection c = (java.net.HttpURLConnection)
                new java.net.URL("https://api.github.com/repos/" + repo + "/releases?per_page=20").openConnection();
        c.setRequestProperty("Accept", "application/vnd.github+json");
        c.setRequestProperty("User-Agent", "horizon-launcher");
        c.setConnectTimeout(15000);
        c.setReadTimeout(20000);
        java.io.InputStream in = c.getInputStream();
        java.io.ByteArrayOutputStream bo = new java.io.ByteArrayOutputStream();
        byte[] buf = new byte[8192];
        for (int n; (n = in.read(buf)) > 0; ) bo.write(buf, 0, n);
        in.close();
        return new org.json.JSONArray(bo.toString("UTF-8"));
    }

    static boolean newer(String a, String b) {
        String[] x = a.split("[.-]"), y = b.split("[.-]");
        for (int i = 0; i < Math.max(x.length, y.length); i++) {
            int p = i < x.length ? num(x[i]) : 0, q = i < y.length ? num(y[i]) : 0;
            if (p != q) return p > q;
        }
        return false;
    }

    static int num(String s) {
        try { return Integer.parseInt(s.replaceAll("[^0-9]", "")); } catch (Exception e) { return 0; }
    }

    // Sulla Home la barra di Horizon sostituisce quella di Android (barra di navigazione e taskbar dei
    // tablet): si nascondono, e tornano scorrendo dal bordo in basso. Nelle app restano visibili.
    private void immersive() {
        root.setSystemUiVisibility(View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) immersive();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        closeDrawer();                        // tasto Home con il menu aperto: lo chiude
    }

    @Override
    protected void onDestroy() {
        unregisterReceiver(packages);
        super.onDestroy();
    }

    @Override
    public void onBackPressed() {
        closeDrawer();                        // la home non si chiude mai con Indietro
    }

    private final BroadcastReceiver packages = new BroadcastReceiver() {
        @Override public void onReceive(Context c, Intent i) { loadApps(); }
    };

    // ------------------------------------------------------------------ desktop
    private View buildDesktopClock() {
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setGravity(Gravity.CENTER_HORIZONTAL);
        TextClock time = new TextClock(this);
        time.setFormat24Hour("HH:mm");
        time.setFormat12Hour("HH:mm");
        time.setTextColor(TEXT);
        time.setTextSize(TypedValue.COMPLEX_UNIT_SP, 88);
        time.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
        time.setShadowLayer(dp(6), 0, dp(1), 0x66000000);
        TextClock date = new TextClock(this);
        date.setFormat24Hour("EEEE d\nMMMM yyyy");
        date.setFormat12Hour("EEEE d\nMMMM yyyy");
        date.setGravity(Gravity.CENTER_HORIZONTAL);
        date.setTextColor(TEXT);
        date.setTextSize(TypedValue.COMPLEX_UNIT_SP, 22);
        date.setShadowLayer(dp(4), 0, dp(1), 0x66000000);
        box.addView(time);
        box.addView(date);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT, Gravity.TOP | Gravity.END);
        box.setLayoutParams(lp);
        return box;
    }

    // Avviso sopra la barra: Horizon non è ancora la Home predefinita, oppure il tema scuro è spento
    private View buildHint() {
        hint = new TextView(this);
        hint.setTextColor(TEXT);
        hint.setTextSize(TypedValue.COMPLEX_UNIT_SP, 15);
        hint.setPadding(dp(18), dp(10), dp(18), dp(10));
        hint.setBackground(pill(BAR));
        hint.setVisibility(View.GONE);
        hint.setLayoutParams(new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT,
                Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));
        return hint;
    }

    private void updateHint() {
        if (!isDefaultHome()) {
            hint.setText("Tocca qui per usare Horizon come schermata Home");
            hint.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) { requestHomeRole(); }
            });
            hint.setVisibility(View.VISIBLE);
        } else if (updateUrl != null) {
            hint.setText("Disponibile " + updateName + ": tocca per scaricarlo e installarlo");
            hint.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) {
                    startSafely(new Intent(Intent.ACTION_VIEW, android.net.Uri.parse(updateUrl)));
                }
            });
            hint.setVisibility(View.VISIBLE);
        } else if (!usageAllowed() && !prefs.getBoolean("usage_hint_done", false)) {
            hint.setText("Tocca per vedere nella barra le app aperte (attiva Horizon nell'elenco)");
            hint.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) {
                    prefs.edit().putBoolean("usage_hint_done", true).apply();
                    Intent i = new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS)
                            .setData(android.net.Uri.parse("package:" + getPackageName()));
                    if (!startSafely(i)) startSafely(new Intent(Settings.ACTION_USAGE_ACCESS_SETTINGS));
                }
            });
            hint.setVisibility(View.VISIBLE);
        } else if ((getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                != Configuration.UI_MODE_NIGHT_YES && !prefs.getBoolean("dark_hint_done", false)) {
            hint.setText("Horizon è più bello con il tema scuro: tocca per attivarlo");
            hint.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) {
                    prefs.edit().putBoolean("dark_hint_done", true).apply();
                    startSafely(new Intent(Settings.ACTION_DISPLAY_SETTINGS));
                }
            });
            hint.setVisibility(View.VISIBLE);
        } else {
            hint.setVisibility(View.GONE);
        }
    }

    private boolean isDefaultHome() {
        Intent home = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_HOME);
        ResolveInfo r = getPackageManager().resolveActivity(home, PackageManager.MATCH_DEFAULT_ONLY);
        return r != null && r.activityInfo != null && getPackageName().equals(r.activityInfo.packageName);
    }

    private void requestHomeRole() {
        try {   // RoleManager (Android 10+): finestra di sistema "Usare Horizon come app Home?"
            Object rm = getSystemService("role");
            Intent i = (Intent) rm.getClass().getMethod("createRequestRoleIntent", String.class)
                    .invoke(rm, "android.app.role.HOME");
            startActivityForResult(i, 1);
        } catch (Exception e) {
            startSafely(new Intent(Settings.ACTION_HOME_SETTINGS));
        }
    }

    // ------------------------------------------------------------------ barra a pillola
    private View buildBar() {
        bar = new LinearLayout(this);
        bar.setOrientation(LinearLayout.HORIZONTAL);
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setBackground(pill(BAR));
        bar.setPadding(dp(7), dp(6), dp(16), dp(6));
        bar.setElevation(dp(6));
        bar.setLayoutParams(new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(64), Gravity.BOTTOM));

        // Pulsante Start: cerchio nero con anello chiaro + "Start"
        LinearLayout start = new LinearLayout(this);
        start.setOrientation(LinearLayout.HORIZONTAL);
        start.setGravity(Gravity.CENTER_VERTICAL);
        start.setBackground(pill(START));
        start.setPadding(dp(6), 0, dp(22), 0);
        start.addView(new StartDot(this), new LinearLayout.LayoutParams(dp(40), dp(40)));
        TextView label = new TextView(this);
        label.setText("Start");
        label.setTextColor(TEXT);
        label.setTextSize(TypedValue.COMPLEX_UNIT_SP, 21);
        label.setTypeface(Typeface.DEFAULT_BOLD);
        label.setPadding(dp(10), 0, 0, 0);
        start.addView(label);
        start.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { toggleDrawer(); }
        });
        bar.addView(start, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, dp(52)));

        pinnedRow = new LinearLayout(this);
        pinnedRow.setOrientation(LinearLayout.HORIZONTAL);
        pinnedRow.setGravity(Gravity.CENTER_VERTICAL);
        pinnedRow.setPadding(dp(14), 0, 0, 0);
        bar.addView(pinnedRow, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1));

        // Orologio e data a destra, come nella barra di Plasma
        LinearLayout clock = new LinearLayout(this);
        clock.setOrientation(LinearLayout.VERTICAL);
        clock.setGravity(Gravity.CENTER);
        TextClock t = new TextClock(this);
        t.setFormat24Hour("HH:mm"); t.setFormat12Hour("HH:mm");
        t.setTextColor(TEXT); t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 19);
        TextClock d = new TextClock(this);
        d.setFormat24Hour("dd/MM/yy"); d.setFormat12Hour("dd/MM/yy");
        d.setTextColor(TEXT); d.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
        clock.addView(t); clock.addView(d);
        clock.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) {
                startSafely(new Intent("android.intent.action.SHOW_ALARMS"));
            }
        });
        bar.addView(clock);
        return bar;
    }

    private void renderPinned() {
        pinnedRow.removeAllViews();
        List<App> pinned = pinnedApps();
        List<App> all = new ArrayList<>(pinned);
        List<App> recent = recentApps(pinned);
        all.addAll(recent);
        for (final App a : all) {
            FrameLayout circle = new FrameLayout(this);
            GradientDrawable bg = new GradientDrawable();
            bg.setShape(GradientDrawable.OVAL);
            bg.setColor(CIRCLE);
            circle.setBackground(bg);
            ImageView icon = new ImageView(this);
            icon.setImageDrawable(a.icon);
            circle.addView(icon, new FrameLayout.LayoutParams(dp(36), dp(36), Gravity.CENTER));
            circle.setContentDescription(a.label);
            if (recent.contains(a)) {          // puntino viola: app aperta di recente
                View dot = new View(this);
                GradientDrawable dg = new GradientDrawable();
                dg.setColor(ACCENT);
                dg.setCornerRadius(dp(3));
                dot.setBackground(dg);
                circle.addView(dot, new FrameLayout.LayoutParams(dp(14), dp(4), Gravity.BOTTOM | Gravity.CENTER_HORIZONTAL));
            }
            circle.setOnClickListener(new View.OnClickListener() {
                @Override public void onClick(View v) { launch(a); }
            });
            circle.setOnLongClickListener(new View.OnLongClickListener() {
                @Override public boolean onLongClick(View v) { togglePin(a); return true; }
            });
            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(dp(50), dp(50));
            lp.setMargins(dp(5), 0, dp(5), 0);
            pinnedRow.addView(circle, lp);
        }
    }

    // ------------------------------------------------------------------ menu Start
    private View buildDrawer() {
        drawer = new FrameLayout(this);
        drawer.setBackgroundColor(0x99000000);
        drawer.setVisibility(View.GONE);
        drawer.setOnClickListener(new View.OnClickListener() {
            @Override public void onClick(View v) { closeDrawer(); }
        });

        LinearLayout panel = new LinearLayout(this);
        panel.setOrientation(LinearLayout.VERTICAL);
        GradientDrawable bg = new GradientDrawable();
        bg.setColor(PANEL);
        bg.setCornerRadius(dp(28));
        bg.setStroke(dp(1), LINE);
        panel.setBackground(bg);
        panel.setPadding(dp(22), dp(20), dp(22), dp(12));
        panel.setClickable(true);   // i tocchi sul pannello non lo chiudono

        TextView title = new TextView(this);
        title.setText("Horizon OS");
        title.setTextColor(ACCENT);
        title.setTypeface(Typeface.DEFAULT_BOLD);
        title.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        panel.addView(title);

        search = new EditText(this);
        search.setHint("Cerca un'app");
        search.setHintTextColor(MUTED);
        search.setTextColor(TEXT);
        search.setSingleLine(true);
        search.setTextSize(TypedValue.COMPLEX_UNIT_SP, 17);
        search.setPadding(dp(18), dp(10), dp(18), dp(10));
        search.setBackground(pill(0xFF2C1A38));
        search.addTextChangedListener(new TextWatcher() {
            @Override public void beforeTextChanged(CharSequence s, int a, int b, int c) { }
            @Override public void onTextChanged(CharSequence s, int a, int b, int c) { filter(s.toString()); }
            @Override public void afterTextChanged(Editable s) { }
        });
        search.setOnEditorActionListener(new TextView.OnEditorActionListener() {
            @Override public boolean onEditorAction(TextView v, int id, KeyEvent e) {
                if (!shown.isEmpty()) launch(shown.get(0));
                return true;
            }
        });
        LinearLayout.LayoutParams slp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.WRAP_CONTENT);
        slp.setMargins(0, dp(12), 0, dp(12));
        panel.addView(search, slp);

        GridView grid = new GridView(this);
        grid.setNumColumns(GridView.AUTO_FIT);
        grid.setColumnWidth(dp(112));
        grid.setVerticalSpacing(dp(10));
        grid.setStretchMode(GridView.STRETCH_COLUMN_WIDTH);
        grid.setSelector(new GradientDrawable());
        adapter = new AppAdapter();
        grid.setAdapter(adapter);
        grid.setOnItemClickListener(new AdapterView.OnItemClickListener() {
            @Override public void onItemClick(AdapterView<?> p, View v, int pos, long id) { launch(shown.get(pos)); }
        });
        grid.setOnItemLongClickListener(new AdapterView.OnItemLongClickListener() {
            @Override public boolean onItemLongClick(AdapterView<?> p, View v, int pos, long id) {
                togglePin(shown.get(pos));
                return true;
            }
        });
        panel.addView(grid, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));

        TextView tip = new TextView(this);
        tip.setText("Tieni premuta un'app per fissarla nella barra o toglierla");
        tip.setTextColor(MUTED);
        tip.setTextSize(TypedValue.COMPLEX_UNIT_SP, 13);
        tip.setGravity(Gravity.CENTER);
        tip.setPadding(0, dp(8), 0, 0);
        panel.addView(tip);

        FrameLayout.LayoutParams plp = new FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT, Gravity.BOTTOM);
        drawer.addView(panel, plp);
        return drawer;
    }

    private void toggleDrawer() {
        if (drawer.getVisibility() == View.VISIBLE) { closeDrawer(); return; }
        search.setText("");
        filter("");
        drawer.setAlpha(0f);
        drawer.setVisibility(View.VISIBLE);
        drawer.animate().alpha(1f).setDuration(160).start();   // la barra resta sopra (elevation)
    }

    private void closeDrawer() {
        if (drawer == null || drawer.getVisibility() != View.VISIBLE) return;
        InputMethodManager imm = (InputMethodManager) getSystemService(INPUT_METHOD_SERVICE);
        imm.hideSoftInputFromWindow(search.getWindowToken(), 0);
        drawer.setVisibility(View.GONE);
    }

    private void filter(String q) {
        shown.clear();
        String s = q.trim().toLowerCase(Locale.getDefault());
        for (App a : apps) if (s.isEmpty() || a.label.toLowerCase(Locale.getDefault()).contains(s)) shown.add(a);
        adapter.notifyDataSetChanged();
    }

    class AppAdapter extends BaseAdapter {
        @Override public int getCount() { return shown.size(); }
        @Override public Object getItem(int p) { return shown.get(p); }
        @Override public long getItemId(int p) { return p; }
        @Override public View getView(int p, View v, ViewGroup parent) {
            LinearLayout cell;
            if (v instanceof LinearLayout) {
                cell = (LinearLayout) v;
            } else {
                cell = new LinearLayout(HomeActivity.this);
                cell.setOrientation(LinearLayout.VERTICAL);
                cell.setGravity(Gravity.CENTER_HORIZONTAL);
                cell.setPadding(dp(4), dp(8), dp(4), dp(8));
                FrameLayout circle = new FrameLayout(HomeActivity.this);
                GradientDrawable cbg = new GradientDrawable();
                cbg.setShape(GradientDrawable.OVAL);
                cbg.setColor(CIRCLE);
                circle.setBackground(cbg);
                ImageView i = new ImageView(HomeActivity.this);
                circle.addView(i, new FrameLayout.LayoutParams(dp(44), dp(44), Gravity.CENTER));
                cell.addView(circle, new LinearLayout.LayoutParams(dp(68), dp(68)));
                TextView t = new TextView(HomeActivity.this);
                t.setTextColor(TEXT);
                t.setTextSize(TypedValue.COMPLEX_UNIT_SP, 14);
                t.setGravity(Gravity.CENTER);
                t.setMaxLines(2);
                t.setPadding(0, dp(6), 0, 0);
                cell.addView(t);
            }
            App a = shown.get(p);
            ((ImageView) ((FrameLayout) cell.getChildAt(0)).getChildAt(0)).setImageDrawable(a.icon);
            ((TextView) cell.getChildAt(1)).setText(a.label);
            return cell;
        }
    }

    // ------------------------------------------------------------------ app
    private void loadApps() {
        PackageManager pm = getPackageManager();
        Intent main = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER);
        List<ResolveInfo> list = pm.queryIntentActivities(main, 0);
        apps.clear();
        for (ResolveInfo r : list) {
            if (getPackageName().equals(r.activityInfo.packageName)) continue;
            apps.add(new App(new ComponentName(r.activityInfo.packageName, r.activityInfo.name),
                    String.valueOf(r.loadLabel(pm)), r.loadIcon(pm)));
        }
        final Collator col = Collator.getInstance(Locale.getDefault());
        Collections.sort(apps, new Comparator<App>() {
            @Override public int compare(App x, App y) { return col.compare(x.label, y.label); }
        });
        if (search != null) filter(search.getText().toString());
        renderPinned();
    }

    private App find(ComponentName c) {
        for (App a : apps) if (a.component.equals(c)) return a;
        return null;
    }

    private App findPackage(String pkg) {
        for (App a : apps) if (a.component.getPackageName().equals(pkg)) return a;
        return null;
    }

    private App resolve(Intent i) {
        ResolveInfo r = getPackageManager().resolveActivity(i, PackageManager.MATCH_DEFAULT_ONLY);
        if (r == null || r.activityInfo == null || "android".equals(r.activityInfo.packageName)) return null;
        return findPackage(r.activityInfo.packageName);
    }

    // App fissate: scelte dall'utente, altrimenti browser, Play Store, File, Fotocamera, Impostazioni
    private List<App> pinnedApps() {
        List<App> out = new ArrayList<>();
        String saved = prefs.getString(KEY_PINNED, null);
        if (saved != null) {
            for (String s : saved.split(";")) {
                ComponentName c = ComponentName.unflattenFromString(s);
                App a = c == null ? null : find(c);
                if (a != null) out.add(a);
            }
            return out;
        }
        App[] defaults = {
            resolve(Intent.makeMainSelectorActivity(Intent.ACTION_MAIN, Intent.CATEGORY_APP_BROWSER)),
            findPackage("com.android.vending"),
            firstNonNull(findPackage("com.google.android.documentsui"), findPackage("com.android.documentsui")),
            resolve(new Intent(MediaStore.INTENT_ACTION_STILL_IMAGE_CAMERA)),
            findPackage("com.android.settings"),
            findPackage("org.horizon.kinect"),
        };
        for (App a : defaults) if (a != null && !out.contains(a)) out.add(a);
        return out;
    }

    private static App firstNonNull(App a, App b) { return a != null ? a : b; }

    /** App usate nelle ultime 12 ore (al massimo 4, escluse quelle fissate). Serve "Accesso ai dati di utilizzo". */
    private List<App> recentApps(List<App> pinned) {
        List<App> out = new ArrayList<>();
        if (!usageAllowed()) return out;
        try {
            android.app.usage.UsageStatsManager um =
                    (android.app.usage.UsageStatsManager) getSystemService("usagestats");
            long now = System.currentTimeMillis();
            // eventi "app in primo piano" delle ultime 12 ore: aggiornati subito (le statistiche aggregate no)
            android.app.usage.UsageEvents ev = um.queryEvents(now - 12 * 3600 * 1000L, now);
            android.app.usage.UsageEvents.Event e = new android.app.usage.UsageEvents.Event();
            java.util.LinkedHashMap<String, Long> last = new java.util.LinkedHashMap<>();
            while (ev.hasNextEvent()) {
                ev.getNextEvent(e);
                if (e.getEventType() == android.app.usage.UsageEvents.Event.MOVE_TO_FOREGROUND)
                    last.put(e.getPackageName(), e.getTimeStamp());
            }
            List<java.util.Map.Entry<String, Long>> byTime = new ArrayList<>(last.entrySet());
            Collections.sort(byTime, new Comparator<java.util.Map.Entry<String, Long>>() {
                @Override public int compare(java.util.Map.Entry<String, Long> x, java.util.Map.Entry<String, Long> y) {
                    return Long.compare(y.getValue(), x.getValue());
                }
            });
            for (java.util.Map.Entry<String, Long> en : byTime) {
                String pkg = en.getKey();
                if (pkg.equals(getPackageName()) || pkg.equals("org.horizon.setup")) continue;
                App a = findPackage(pkg);
                if (a == null || pinned.contains(a) || out.contains(a)) continue;
                out.add(a);
                if (out.size() >= 4) break;
            }
        } catch (Exception ignored) { }
        return out;
    }

    private boolean usageAllowed() {
        try {
            android.app.AppOpsManager ops = (android.app.AppOpsManager) getSystemService(APP_OPS_SERVICE);
            return ops.checkOpNoThrow("android:get_usage_stats", android.os.Process.myUid(), getPackageName())
                    == android.app.AppOpsManager.MODE_ALLOWED;
        } catch (Exception e) {
            return false;
        }
    }

    private void togglePin(App a) {
        List<App> cur = pinnedApps();
        boolean removed = cur.remove(a);
        if (!removed) cur.add(a);
        StringBuilder sb = new StringBuilder();
        for (App x : cur) { if (sb.length() > 0) sb.append(';'); sb.append(x.component.flattenToString()); }
        prefs.edit().putString(KEY_PINNED, sb.toString()).apply();
        Toast.makeText(this, removed ? a.label + " tolta dalla barra" : a.label + " fissata nella barra",
                Toast.LENGTH_SHORT).show();
        renderPinned();
    }

    private void launch(App a) {
        Intent i = new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                .setComponent(a.component)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_RESET_TASK_IF_NEEDED);
        if (startSafely(i)) closeDrawer();
    }

    private boolean startSafely(Intent i) {
        try {
            startActivity(i.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            return true;
        } catch (Exception e) {
            Toast.makeText(this, "Impossibile aprire", Toast.LENGTH_SHORT).show();
            return false;
        }
    }

    // ------------------------------------------------------------------ primo avvio: sfondo Horizon
    private void firstRun() {
        if (prefs.getBoolean(KEY_WALLPAPER, false)) return;
        new Thread(new Runnable() {
            @Override public void run() {
                try (InputStream in = getAssets().open("wallpaper.jpg")) {
                    // Android 14 ricava dallo sfondo i colori del sistema (Material You): viola Horizon
                    WallpaperManager.getInstance(HomeActivity.this).setStream(in);
                    prefs.edit().putBoolean(KEY_WALLPAPER, true).apply();
                } catch (Exception ignored) { }
            }
        }).start();
    }

    // ------------------------------------------------------------------ utilità grafiche
    int dp(float v) {
        return Math.round(TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics()));
    }

    GradientDrawable pill(int color) {
        GradientDrawable g = new GradientDrawable();
        g.setColor(color);
        g.setCornerRadius(dp(999));
        return g;
    }

    static void setMargins(View v, int l, int t, int r, int b) {
        ViewGroup.MarginLayoutParams lp = (ViewGroup.MarginLayoutParams) v.getLayoutParams();
        lp.setMargins(l, t, r, b);
        v.setLayoutParams(lp);
    }

    /** Il simbolo del pulsante Start: cerchio nero con un anello chiaro al centro. */
    static class StartDot extends View {
        final Paint fill = new Paint(Paint.ANTI_ALIAS_FLAG);
        final Paint ring = new Paint(Paint.ANTI_ALIAS_FLAG);
        StartDot(Context c) {
            super(c);
            fill.setColor(Color.BLACK);
            ring.setColor(TEXT);
            ring.setStyle(Paint.Style.STROKE);
        }
        @Override protected void onDraw(Canvas c) {
            float r = Math.min(getWidth(), getHeight()) / 2f, cx = getWidth() / 2f, cy = getHeight() / 2f;
            c.drawCircle(cx, cy, r, fill);
            ring.setStrokeWidth(r * 0.225f);
            c.drawCircle(cx, cy, r * 0.525f, ring);
        }
    }
}
