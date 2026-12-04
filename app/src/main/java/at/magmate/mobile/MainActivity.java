package at.magmate.mobile;

import android.Manifest;
import android.app.Activity;
import android.app.AlertDialog;
import android.app.DatePickerDialog;
import android.app.TimePickerDialog;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.ArrayAdapter;
import android.widget.CheckBox;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import android.widget.Toast;

import com.chaquo.python.PyObject;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.time.LocalDate;
import java.time.YearMonth;
import java.time.format.DateTimeFormatter;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final int DARK = 0xff102b33, WHITE = Color.WHITE, INK = 0xff182d33,
        MUTED = 0xff4b6165, MINT = 0xffaaefd7, GREEN = 0xff12604e, BG = 0xffedf4f1,
        LINE = 0xffd3e2dc, AMBER = 0xffffedcf;
    private static final int SCAN = 21, CAMERA = 22;
    private static final Locale AUSTRIA = Locale.forLanguageTag("de-AT");
    private static final DateTimeFormatter DATE = DateTimeFormatter.ofPattern("dd.MM.yyyy", AUSTRIA);
    private static final String[][] WORKPLACES = {
            {"Magazinausgabe", "Arbeitshose, Arbeitsjacke, Sicherheitsschuh", "Sicherheitsschuh"},
            {"Schmiedebereich", "Schmiedehelm, Hitzeschutzvisier, Sicherheitsschuh", "Schmiedehelm, Hitzeschutzvisier, Sicherheitsschuh"},
            {"Werkstattgang", "Leichthelm, Klarsichtvisier", "Leichthelm"}
        };
    private final String[] sections = {"Übersicht", "Lager", "Kalender", "Arbeit", "Mehr"};
    private final String[] symbols = {"⌂", "▤", "▦", "☑", "⋯"};
    private LinearLayout body;
    private ScrollView scroll;
    private JSONObject data;
    private PyObject store;
    private String screen = "Übersicht";
    private boolean lowOnly;
    private String category = "Alle Kategorien", search = "";
    private LocalDate selected = LocalDate.now();
    private YearMonth month = YearMonth.from(selected);
    private Booking activeBooking;
    private String requestPerson = "", requestCategory = "", requestModel = "";

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setStatusBarColor(DARK);
        getWindow().setNavigationBarColor(DARK);
        try {
            if (!Python.isStarted()) Python.start(new AndroidPlatform(this));
            store = Python.getInstance().getModule("magmate");
            store.callAttr("setup", getDatabasePath("magmate.sqlite3").getAbsolutePath());
            data = call("state", args());
            if (saved != null) {
                screen = saved.getString("screen", screen);
                requestPerson = saved.getString("requestPerson", "");
                requestCategory = saved.getString("requestCategory", "");
                requestModel = saved.getString("requestModel", "");
                selected = LocalDate.parse(saved.getString("selected", selected.toString()));
                month = YearMonth.from(selected);
            }
            render();
            if (saved != null && saved.getString("booking") != null) {
                openBooking(saved.getString("booking"), saved.getInt("article"),
                            saved.getString("quantity", "1"), saved.getString("code", ""));
            }
        } catch (Exception error) {
            android.util.Log.e("MagMate", "Start fehlgeschlagen", error);
            setContentView(text("MagMate konnte nicht gestartet werden.", 20, INK, true));
        }
    }

    @Override protected void onSaveInstanceState(Bundle state) {
        state.putString("screen", screen);
        state.putString("requestPerson", requestPerson);
        state.putString("requestCategory", requestCategory);
        state.putString("requestModel", requestModel);
        state.putString("selected", selected.toString());
        if (activeBooking != null) {
            state.putString("booking", activeBooking.mode);
            state.putInt("article", activeBooking.itemId());
            state.putString("quantity", activeBooking.quantity.getText().toString());
            state.putString("code", activeBooking.code.getText().toString());
        }
        super.onSaveInstanceState(state);
    }

    private JSONObject call(String action, JSONObject value) {
        try {
            JSONObject result = new JSONObject(store.callAttr("run", action, value.toString()).toString());
            if (result.has("error")) throw new IllegalArgumentException(result.optString("error"));
            return result;
        } catch (JSONException error) {
            throw new IllegalStateException("Die lokalen Daten konnten nicht gelesen werden.", error);
        }
    }

    private static JSONObject args(Object... pairs) {
        JSONObject value = new JSONObject();
        try {
            for (int i = 0; i < pairs.length; i += 2) value.put((String) pairs[i], pairs[i + 1]);
        } catch (JSONException error) { throw new IllegalArgumentException(error); }
        return value;
    }

    private List<JSONObject> list(String key) {
        JSONArray array = data.optJSONArray(key);
        List<JSONObject> items = new ArrayList<>();
        for (int i = 0; i < array.length(); i++) items.add(array.optJSONObject(i));
        return items;
    }

    private int dp(float value) { return Math.round(value * getResources().getDisplayMetrics().density); }

    private GradientDrawable bg(int fill, int radius, int border) {
        GradientDrawable result = new GradientDrawable();
        result.setColor(fill);
        result.setCornerRadius(dp(radius));
        if (border != 0) result.setStroke(dp(1), border);
        return result;
    }

    private LinearLayout column() {
        LinearLayout group = new LinearLayout(this);
        group.setOrientation(LinearLayout.VERTICAL);
        return group;
    }

    private LinearLayout row() {
        LinearLayout group = new LinearLayout(this);
        group.setGravity(Gravity.CENTER_VERTICAL);
        return group;
    }

    private void add(LinearLayout group, View view, int gap) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2);
        params.bottomMargin = dp(gap);
        group.addView(view, params);
    }

    private void flex(LinearLayout group, View view, int right) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(0, -2, 1);
        params.rightMargin = dp(right);
        group.addView(view, params);
    }

    private TextView text(String value, int size, int color, boolean bold) {
        TextView label = new TextView(this);
        label.setText(value);
        label.setTextColor(color);
        label.setTextSize(size);
        if (bold) label.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return label;
    }

    private TextView button(String value, int fill, int color, Runnable action) {
        TextView label = text(value, 15, color, true);
        label.setGravity(Gravity.CENTER);
        label.setMinHeight(dp(46));
        label.setPadding(dp(8), dp(6), dp(8), dp(6));
        label.setBackground(new android.graphics.drawable.RippleDrawable(
            ColorStateList.valueOf(0x25000000), bg(fill, 10, fill == WHITE ? LINE : 0), null));
        label.setFocusable(true);
        label.setAccessibilityDelegate(new View.AccessibilityDelegate() {
            @Override public void onInitializeAccessibilityNodeInfo(View host, android.view.accessibility.AccessibilityNodeInfo info) {
                super.onInitializeAccessibilityNodeInfo(host, info);
                info.setClassName("android.widget.Button");
            }
        });
        label.setOnClickListener(view -> action.run());
        return label;
    }

    private LinearLayout card(int fill) {
        LinearLayout panel = column();
        int p = dp(15);
        panel.setPadding(p, p, p, p);
        panel.setBackground(bg(fill, 16, fill == WHITE ? LINE : 0));
        return panel;
    }
    private LinearLayout card() { return card(WHITE); }

    private void header(String title, String subtitle) {
        add(body, text(title, 33, INK, true), 4);
        add(body, text(subtitle, 15, MUTED, false), 16);
    }

    private void note(LinearLayout group, String message) { add(group, text(message, 15, MUTED, false), 8); }
    private String pretty(String day) { return LocalDate.parse(day).format(DATE); }
    private boolean needsReplenishment(JSONObject item) {
        return item.optInt("quantity") <= item.optInt("minimum");
    }

    private String replenishmentSuggestion(JSONObject item) {
        return (item.optInt("target") - item.optInt("quantity")) + " nachfüllen";
    }
    private String variant(JSONObject item) { return item.optString("name") + " · " + item.optString("variant"); }

    private void go(String destination) {
        if (destination.equals("Lager") && !screen.equals("Lager")) { lowOnly = false; search = ""; category = "Alle Kategorien"; }
        screen = destination;
        render();
    }

    private void render() {
        LinearLayout root = column();
        root.setBackgroundColor(BG);

        LinearLayout bar = row();
        bar.setBackgroundColor(WHITE);
        bar.setPadding(dp(16), dp(10), dp(16), dp(10));
        ImageView logo = new ImageView(this);
        logo.setImageResource(at.magmate.mobile.R.drawable.logo);
        bar.addView(logo, new LinearLayout.LayoutParams(dp(38), dp(38)));
        TextView brand = text("  MagMate", 23, INK, true);
        bar.addView(brand, new LinearLayout.LayoutParams(0, -2, 1));
        TextView local = text("●  Lokal", 14, GREEN, true);
        local.setPadding(dp(9), dp(5), dp(9), dp(5));
        local.setBackground(bg(0xffdff3eb, 20, 0));
        bar.addView(local);
        root.addView(bar, new LinearLayout.LayoutParams(-1, -2));

        scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        LinearLayout center = column();
        center.setGravity(Gravity.TOP | Gravity.CENTER_HORIZONTAL);
        body = column();
        int max = Math.min(getResources().getDisplayMetrics().widthPixels, dp(800));
        body.setPadding(dp(16), dp(16), dp(16), dp(22));
        center.addView(body, new LinearLayout.LayoutParams(max, -2));
        scroll.addView(center);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));

        LinearLayout nav = row();
        nav.setBackgroundColor(DARK);
        nav.setPadding(dp(3), dp(4), dp(3), dp(4));
        for (int i = 0; i < sections.length; i++) {
            String page = sections[i];
            boolean selectedTab = page.equals(screen) || (page.equals("Mehr") && !List.of(sections).contains(screen));
            TextView tab = button(symbols[i] + "\n" + page, selectedTab ? 0xff23464d : DARK,
                selectedTab ? MINT : WHITE, () -> go(page));
            tab.setTextSize(11);
            tab.setContentDescription(page);
            tab.setSelected(selectedTab);
            flex(nav, tab, 0);
        }
        root.addView(nav, new LinearLayout.LayoutParams(-1, -2));
        setContentView(root);
        switch (screen) {
            case "Lager": stock(); break;
            case "Kalender": calendar(); break;
            case "Arbeit": work(); break;
            case "Mehr": more(); break;
            case "Besorgungsliste": requestList(); break;
            case "Erstausstattung": starterProfiles(); break;
            case "Schnellerfassung": requestEntry(); break;
            case "Kontakte": contacts(); break;
            case "Arbeitsplätze": profiles(); break;
            default: home();
        }
    }

    private void update(String action, JSONObject parameters, String feedback) {
        try {
            data = call(action, parameters);
            int y = scroll.getScrollY();
            render();
            if (y > 0) scroll.post(() -> scroll.scrollTo(0, y));
            if (!feedback.isEmpty()) toast(feedback);
        } catch (RuntimeException error) {
            toast(error.getMessage());
            render();
        }
    }

    private void toast(String message) { Toast.makeText(this, message, Toast.LENGTH_LONG).show(); }

    private void bookingButtons(LinearLayout panel, int id, boolean hero) {
        LinearLayout actions = row();
        flex(actions, button("Entnahme", hero ? MINT : GREEN, hero ? DARK : WHITE,
            () -> openBooking("out", id, "1", "")), 8);
        flex(actions, button("Auffüllen", hero ? 0xff2b5356 : WHITE, hero ? WHITE : INK,
            () -> openBooking("in", id, "1", "")), 0);
        add(panel, actions, 0);
    }

    private void home() {
        LocalDate today = LocalDate.now();
        List<JSONObject> low = new ArrayList<>();
        for (JSONObject item : list("stock")) if (needsReplenishment(item)) low.add(item);
        long tasks = list("tasks").stream().filter(task -> task.optInt("done") == 0 &&
            !LocalDate.parse(task.optString("day")).isAfter(today)).count();

        LinearLayout hero = card(DARK);
        add(hero, text(today.format(DateTimeFormatter.ofPattern("EEEE, d. MMMM yyyy", AUSTRIA)).toUpperCase(AUSTRIA), 12, MINT, true), 10);
        add(hero, text("Dein Magazin im Blick", 29, WHITE, true), 7);
        add(hero, text("Bestände buchen und Aufgaben direkt vor Ort erledigen.", 16, 0xffd3eae3, false), 15);
        bookingButtons(hero, 0, true);
        add(body, hero, 14);
        add(body, button("Besorgungsliste", GREEN, WHITE, () -> go("Besorgungsliste")), 14);

        LinearLayout stats = row();
        flex(stats, metric(list("stock").size(), "Varianten", () -> go("Lager")), 7);
        flex(stats, metric(low.size(), "Nachschub", () -> {
            screen = "Lager"; lowOnly = true; search = ""; category = "Alle Kategorien"; render();
        }), 7);
        flex(stats, metric(tasks, "Fällig", () -> go("Arbeit")), 0);
        add(body, stats, 14);

        LinearLayout reorder = card();
        add(reorder, text("Nachschub nötig", 21, INK, true), 9);
        if (low.isEmpty()) note(reorder, "Alle Varianten liegen über ihrem Meldebestand.");
        for (JSONObject item : low) {
            add(reorder, text(variant(item) + "  ·  " + replenishmentSuggestion(item), 15, INK, false), 8);
        }
        add(body, reorder, 12);

        LinearLayout agenda = card();
        add(agenda, text("Termine heute", 21, INK, true), 9);
        boolean found = false;
        for (JSONObject event : list("events")) if (event.optString("day").equals(today.toString())) {
            found = true;
            note(agenda, event.optString("time") + "  ·  " + event.optString("title"));
        }
        if (!found) note(agenda, "Heute sind keine Termine eingetragen.");
        add(body, agenda, 12);
    }

    private LinearLayout metric(long number, String label, Runnable action) {
        LinearLayout box = card();
        box.setPadding(dp(9), dp(10), dp(7), dp(10));
        add(box, text(Long.toString(number), 25, GREEN, true), 2);
        add(box, text(label, 12, MUTED, true), 0);
        box.setFocusable(true);
        box.setOnClickListener(v -> action.run());
        return box;
    }

    private void stock() {
        header("Lager", "Bestand nach Variante und Regalfach");
        bookingButtons(body, 0, false);
        add(body, button("QR-Testetiketten drucken", WHITE, GREEN, this::printCodes), 6);

        List<String> categories = new ArrayList<>(List.of("Alle Kategorien"));
        for (JSONObject item : list("stock")) if (!categories.contains(item.optString("category"))) categories.add(item.optString("category"));
        EditText query = new EditText(this);
        query.setSingleLine(true);
        query.setHint("Artikel, Größe oder Code");
        query.setText(search);
        add(body, query, 4);
        Spinner groups = spinner(categories);
        groups.setSelection(Math.max(0, categories.indexOf(category)));
        add(body, groups, 4);
        CheckBox reorder = new CheckBox(this);
        reorder.setText("Nur Varianten mit Nachschubbedarf");
        reorder.setChecked(lowOnly);
        add(body, reorder, 6);
        LinearLayout stockList = column();
        add(body, stockList, 12);
        Runnable filter = () -> {
            search = query.getText().toString();
            category = categories.get(groups.getSelectedItemPosition());
            lowOnly = reorder.isChecked();
            fillStock(stockList);
        };
        query.addTextChangedListener(new android.text.TextWatcher() {
            public void beforeTextChanged(CharSequence value, int start, int count, int after) {}
            public void onTextChanged(CharSequence value, int start, int before, int count) { filter.run(); }
            public void afterTextChanged(android.text.Editable value) {}
        });
        select(groups, filter);
        reorder.setOnCheckedChangeListener((view, checked) -> filter.run());
        fillStock(stockList);
        add(body, button("Buchungsverlauf", WHITE, INK, this::showMovements), 0);
        body.setFocusableInTouchMode(true);
        body.requestFocus();
    }

    private void fillStock(LinearLayout target) {
        target.removeAllViews();
        LinearLayout pair = null;
        boolean tablet = getResources().getConfiguration().screenWidthDp >= 620;
        int count = 0;
        for (JSONObject item : list("stock")) {
            String indexed = variant(item) + " " + item.optString("shelf") + " " + item.optString("article");
            if ((lowOnly && !needsReplenishment(item)) || (!category.equals("Alle Kategorien") && !category.equals(item.optString("category"))) ||
                !indexed.toLowerCase(AUSTRIA).contains(search.trim().toLowerCase(AUSTRIA))) continue;
            LinearLayout panel = card();
            add(panel, text(variant(item), 19, INK, true), 3);
            note(panel, item.optString("shelf") + "  ·  " + item.optString("article"));
            LinearLayout numbers = row();
            String[] keys = {"quantity", "minimum", "target"};
            String[] labels = {"Auf Lager", "Meldebestand", "Auffüllziel"};
            for (int i = 0; i < keys.length; i++) {
                LinearLayout value = column();
                add(value, text(item.optString(keys[i]), 23, GREEN, true), 1);
                add(value, text(labels[i], 13, MUTED, false), 0);
                flex(numbers, value, 0);
            }
            add(panel, numbers, 10);
            if (needsReplenishment(item)) {
                TextView label = text("Nachschub nötig · " + replenishmentSuggestion(item), 14, 0xff754414, true);
                label.setPadding(dp(8), dp(5), dp(8), dp(5));
                label.setBackground(bg(AMBER, 7, 0));
                add(panel, label, 9);
            } else {
                add(panel, text("Bestand im Rahmen", 14, GREEN, true), 9);
            }
            bookingButtons(panel, item.optInt("id"), false);
            if (tablet) {
                if (count % 2 == 0) {
                    pair = row();
                    pair.setGravity(Gravity.TOP);
                    add(target, pair, 9);
                }
                flex(pair, panel, count % 2 == 0 ? 8 : 0);
            } else add(target, panel, 9);
            count++;
        }
        if (count == 0) note(target, "Keine passende Artikelvariante.");
        if (tablet && count % 2 == 1) flex(pair, new View(this), 0);
    }

    private void showMovements() {
        List<String> rows = new ArrayList<>();
        for (JSONObject item : list("movements")) {
            int delta = item.optInt("delta");
            rows.add((delta > 0 ? "+" : "") + delta + "  ·  " + variant(item) + "\n" +
                java.time.Instant.parse(item.optString("booked").replace(' ', 'T') + "Z")
                    .atZone(java.time.ZoneId.systemDefault()).format(DateTimeFormatter.ofPattern("dd.MM.yyyy HH:mm", AUSTRIA)));
        }
        if (rows.isEmpty()) rows.add("Noch keine Buchung.");
        new AlertDialog.Builder(this).setTitle("Buchungsverlauf").setItems(rows.toArray(new String[0]), null)
            .setPositiveButton("Schließen", null).show();
    }

    private Spinner spinner(List<String> labels) {
        Spinner spinner = new Spinner(this);
        spinner.setMinimumHeight(dp(46));
        ArrayAdapter<String> adapter = new ArrayAdapter<>(this, android.R.layout.simple_spinner_item, labels);
        adapter.setDropDownViewResource(android.R.layout.simple_spinner_dropdown_item);
        spinner.setAdapter(adapter);
        return spinner;
    }

    private void select(Spinner spinner, Runnable action) {
        spinner.setOnItemSelectedListener(new android.widget.AdapterView.OnItemSelectedListener() {
            public void onItemSelected(android.widget.AdapterView<?> parent, View view, int position, long id) { action.run(); }
            public void onNothingSelected(android.widget.AdapterView<?> parent) {}
        });
    }

    private LinearLayout form() {
        LinearLayout form = column();
        form.setPadding(dp(19), dp(8), dp(19), dp(3));
        return form;
    }

    private ScrollView scroller(LinearLayout form) {
        ScrollView wrap = new ScrollView(this);
        wrap.addView(form);
        return wrap;
    }

    private EditText field(LinearLayout form, String label, String value, int type) {
        TextView title = text(label, 14, MUTED, true);
        add(form, title, 1);
        EditText edit = new EditText(this);
        edit.setId(View.generateViewId());
        title.setLabelFor(edit.getId());
        edit.setContentDescription(label);
        edit.setTextSize(16);
        edit.setInputType(type);
        edit.setText(value);
        edit.setMinHeight(dp(46));
        add(form, edit, 8);
        return edit;
    }

    private static String value(EditText field) { return field.getText().toString(); }

    private void openBooking(String mode, int id, String quantity, String code) {
        activeBooking = new Booking(mode, id, quantity, code);
    }

    private final class Booking {
        final String mode;
        final LinearLayout form;
        final EditText code, quantity;
        final TextView status, stockLabel;
        final LinearLayout selector;
        Spinner articles;
        List<JSONObject> options;

        Booking(String mode, int id, String count, String currentCode) {
            this.mode = mode;
            form = form();
            add(form, button("QR-Kamera öffnen", GREEN, WHITE, MainActivity.this::camera), 9);
            code = field(form, "Fach- oder Artikelcode", currentCode, InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_CHARACTERS);
            code.setHint("FACH-B-04 oder ART-03-05");
            add(form, button("Code anwenden", WHITE, INK, () -> resolve(value(code))), 5);
            status = text("", 14, GREEN, true);
            add(form, status, 7);
            selector = column();
            add(form, selector, 5);
            stockLabel = text("", 14, MUTED, false);
            add(form, stockLabel, 5);
            quantity = field(form, "Menge", count, InputType.TYPE_CLASS_NUMBER);
            options(list("stock"), id);
            if (!currentCode.isEmpty()) resolve(currentCode, id);
            String caption = mode.equals("in") ? "Auffüllen" : "Entnahme";
            dialog(caption, form, "Buchen", () -> {
                if (itemId() == 0) throw new IllegalArgumentException("Bitte eine Artikelvariante wählen.");
                int amount;
                try { amount = Integer.parseInt(value(quantity)); }
                catch (NumberFormatException error) { throw new IllegalArgumentException("Bitte eine ganze Menge eingeben."); }
                data = call("book", args("mode", mode, "stock_id", itemId(), "count", amount));
                toast("Buchung gespeichert.");
            }).setOnDismissListener(d -> {
                if (activeBooking == this) activeBooking = null;
            });
        }

        int itemId() {
            int index = articles.getSelectedItemPosition() - 1;
            return index >= 0 && index < options.size() ? options.get(index).optInt("id") : 0;
        }

        void options(List<JSONObject> items, int selectedId) {
            options = items;
            selector.removeAllViews();
            add(selector, text("Artikelvariante", 14, MUTED, true), 1);
            List<String> labels = new ArrayList<>(List.of("Variante auswählen"));
            int selected = 0;
            for (JSONObject item : items) {
                labels.add(variant(item) + " · " + item.optString("shelf"));
                if (item.optInt("id") == selectedId) selected = labels.size() - 1;
            }
            articles = spinner(labels);
            articles.setContentDescription("Artikelvariante");
            articles.setSelection(selected);
            add(selector, articles, 3);
            if (items.size() != list("stock").size()) add(selector, button("Alle Varianten anzeigen", WHITE, GREEN, () -> {
                code.setText("");
                status.setText("");
                options(list("stock"), 0);
            }), 2);
            select(articles, this::showStock);
            showStock();
        }

        void showStock() {
            int index = articles.getSelectedItemPosition() - 1;
            stockLabel.setText(index < 0 || index >= options.size() ? "" :
                "Auf Lager " + options.get(index).optInt("quantity") + " · " + options.get(index).optString("shelf"));
        }

        void resolve(String raw) { resolve(raw, 0); }

        void resolve(String raw, int selectedId) {
            String token = raw.trim().toUpperCase(Locale.ROOT);
            List<JSONObject> matches = new ArrayList<>();
            boolean articleCode = false;
            for (JSONObject item : list("stock")) {
                if (token.equals(item.optString("article"))) { matches.add(item); articleCode = true; }
                else if (token.equals(item.optString("shelf"))) matches.add(item);
            }
            code.setText(token);
            if (matches.isEmpty()) {
                status.setText("Kein MagMate-Code erkannt. Du kannst die Variante manuell wählen.");
                options(list("stock"), 0);
                return;
            }
            status.setText(articleCode ? "Artikel erkannt. Bitte Menge prüfen." : "Regalfach erkannt. Bitte Variante prüfen.");
            options(matches, matches.size() == 1 ? matches.get(0).optInt("id") : selectedId);
        }
    }

    private void camera() {
        if (!getPackageManager().hasSystemFeature(PackageManager.FEATURE_CAMERA_ANY)) {
            activeBooking.status.setText("Keine Kamera verfügbar. Bitte Code eingeben oder Artikel wählen.");
        } else if (checkSelfPermission(Manifest.permission.CAMERA) != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{Manifest.permission.CAMERA}, CAMERA);
        } else startActivityForResult(new Intent(this, ScanActivity.class), SCAN);
    }

    @Override public void onRequestPermissionsResult(int request, String[] permissions, int[] grants) {
        super.onRequestPermissionsResult(request, permissions, grants);
        if (request == CAMERA && activeBooking != null) {
            if (grants.length > 0 && grants[0] == PackageManager.PERMISSION_GRANTED) camera();
            else activeBooking.status.setText("Kamerazugriff fehlt. Bitte Code eingeben oder Artikel wählen.");
        }
    }

    @Override protected void onActivityResult(int request, int result, Intent intent) {
        super.onActivityResult(request, result, intent);
        if (request == SCAN && result == RESULT_OK && activeBooking != null && intent != null) {
            String code = intent.getStringExtra("code");
            if (code != null) activeBooking.resolve(code);
        }
    }

    private void calendar() {
        header("Kalender", "Termine ansehen und planen");
        add(body, button("Neuer Termin", GREEN, WHITE, () -> edit("events", null)), 12);
        LinearLayout panel = card();
        add(panel, text(month.format(DateTimeFormatter.ofPattern("MMMM yyyy", AUSTRIA)), 22, INK, true), 7);
        LinearLayout toolbar = row();
        flex(toolbar, button("Zurück", WHITE, INK, () -> moveMonth(-1)), 5);
        flex(toolbar, button("Heute", WHITE, INK, () -> {
            selected = LocalDate.now(); month = YearMonth.from(selected); render();
        }), 5);
        flex(toolbar, button("Weiter", WHITE, INK, () -> moveMonth(1)), 0);
        add(panel, toolbar, 8);
        LinearLayout week = row();
        for (String label : new String[]{"Mo", "Di", "Mi", "Do", "Fr", "Sa", "So"}) {
            TextView weekday = text(label, 13, MUTED, true);
            weekday.setGravity(Gravity.CENTER);
            flex(week, weekday, 0);
        }
        add(panel, week, 5);
        List<JSONObject> events = list("events");
        int offset = month.atDay(1).getDayOfWeek().getValue() - 1;
        int cells = ((offset + month.lengthOfMonth() + 6) / 7) * 7;
        for (int i = 0; i < cells; i += 7) {
            LinearLayout days = row();
            for (int j = 0; j < 7; j++) {
                int number = i + j - offset + 1;
                if (number < 1 || number > month.lengthOfMonth()) {
                    flex(days, new View(this), 2);
                    continue;
                }
                LocalDate day = month.atDay(number);
                boolean isSelected = day.equals(selected);
                boolean hasEvents = events.stream().anyMatch(event -> event.optString("day").equals(day.toString()));
                TextView tile = button(number + (hasEvents ? "·" : ""), isSelected ? GREEN : WHITE, isSelected ? WHITE : INK,
                    () -> { selected = day; render(); });
                tile.setContentDescription(day.format(DATE) + (hasEvents ? ", Termine" : ""));
                tile.setTextSize(13);
                tile.setPadding(0, 0, 0, 0);
                flex(days, tile, 2);
            }
            add(panel, days, 4);
        }
        add(body, panel, 12);
        add(body, text(selected.format(DATE), 22, INK, true), 8);
        boolean found = false;
        for (JSONObject item : events) if (item.optString("day").equals(selected.toString())) {
            found = true;
            LinearLayout event = card();
            add(event, text(item.optString("time") + " · " + item.optString("title"), 18, INK, true), 6);
            if (!item.optString("notes").isEmpty()) note(event, item.optString("notes"));
            editButtons(event, "events", item, true);
            add(body, event, 8);
        }
        if (!found) note(body, "Keine Termine für diesen Tag.");
    }

    private void moveMonth(int offset) {
        month = month.plusMonths(offset);
        selected = month.atDay(1);
        render();
    }

    private void contacts() {
        header("Kontaktbuch", "Fiktive Kontakte für die Demo");
        add(body, button("Neuer Kontakt", GREEN, WHITE, () -> edit("contacts", null)), 12);
        if (list("contacts").isEmpty()) note(body, "Das Kontaktbuch ist leer.");
        for (JSONObject item : list("contacts")) {
            LinearLayout contact = card();
            add(contact, text(item.optString("name"), 19, INK, true), 6);
            note(contact, item.optString("email") + "\n" + item.optString("phone"));
            editButtons(contact, "contacts", item, true);
            add(body, contact, 8);
        }
    }

    private void editButtons(LinearLayout panel, String table, JSONObject item, boolean editable) {
        LinearLayout actions = row();
        if (editable) flex(actions, button("Bearbeiten", WHITE, GREEN, () -> edit(table, item)), 6);
        flex(actions, button("Löschen", WHITE, 0xff932933, () -> confirmDelete(table, item.optInt("id"))), 0);
        add(panel, actions, 0);
    }

    private void confirmDelete(String table, int id) {
        new AlertDialog.Builder(this).setTitle("Eintrag löschen?")
            .setNegativeButton("Abbrechen", null)
            .setPositiveButton("Löschen", (dialog, button) ->
                update("delete", args("table", table, "id", id), "Eintrag gelöscht."))
            .show();
    }

    private AlertDialog dialog(String title, LinearLayout fields, String save, Runnable apply) {
        TextView error = text("", 14, 0xff932933, true);
        error.setVisibility(View.GONE);
        add(fields, error, 4);
        fields.setFocusableInTouchMode(true);
        fields.requestFocus();
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle(title).setView(scroller(fields))
            .setNegativeButton("Abbrechen", null).setPositiveButton(save, null).create();
        dialog.show();
        if (dialog.getWindow() != null) {
            dialog.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN |
                android.view.WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        }
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(v -> {
            try {
                apply.run();
                dialog.dismiss();
                int y = scroll.getScrollY();
                render();
                if (y > 0) scroll.post(() -> scroll.scrollTo(0, y));
            } catch (RuntimeException problem) {
                error.setText(problem.getMessage());
                error.setVisibility(View.VISIBLE);
                ((View) fields.getParent()).post(() -> {
                    if (dialog.isShowing() && error.getParent() != null) error.requestRectangleOnScreen(new android.graphics.Rect(0, 0, error.getWidth(), error.getHeight()));
                });
            }
        });
        return dialog;
    }

    private TextView dateField(LinearLayout form, String initial) {
        add(form, text("Datum", 14, MUTED, true), 3);
        TextView field = button(initial, WHITE, GREEN, () -> {});
        field.setContentDescription("Datum");
        field.setOnClickListener(v -> {
            LocalDate current = LocalDate.parse(field.getText());
            new DatePickerDialog(this, (picker, year, month, day) ->
                field.setText(LocalDate.of(year, month + 1, day).toString()),
                current.getYear(), current.getMonthValue() - 1, current.getDayOfMonth()).show();
        });
        add(form, field, 9);
        return field;
    }

    private TextView timeField(LinearLayout form, String initial) {
        add(form, text("Uhrzeit", 14, MUTED, true), 3);
        TextView field = button(initial, WHITE, GREEN, () -> {});
        field.setContentDescription("Uhrzeit");
        field.setOnClickListener(v -> {
            java.time.LocalTime current = java.time.LocalTime.parse(field.getText());
            new TimePickerDialog(this, (picker, hour, minute) ->
                field.setText(String.format(Locale.ROOT, "%02d:%02d", hour, minute)),
                current.getHour(), current.getMinute(), true).show();
        });
        add(form, field, 9);
        return field;
    }

    private void edit(String table, JSONObject original) {
        JSONObject item = original == null ? args() : original;
        LinearLayout fields = form();
        boolean isContact = table.equals("contacts");
        boolean isEvent = table.equals("events");
        boolean isRound = table.equals("rounds");
        String title = isContact ? "Kontakt" : isEvent ? "Termin" : isRound ? "Rundgang" : "Aufgabe";
        int plain = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_SENTENCES;
        int multiline = plain | InputType.TYPE_TEXT_FLAG_MULTI_LINE;
        EditText name = field(fields, isContact ? "Name" : "Titel", item.optString(isContact ? "name" : "title"), plain);
        int id = item.optInt("id");
        Runnable save;
        if (isContact) {
            EditText email = field(fields, "E-Mail", item.optString("email"), InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_VARIATION_EMAIL_ADDRESS);
            EditText phone = field(fields, "Telefon", item.optString("phone"), InputType.TYPE_CLASS_PHONE);
            save = () -> data = call("save", args("table", table, "id", id, "name", value(name), "email", value(email), "phone", value(phone)));
        } else {
            TextView day = dateField(fields, item.optString("day", (isEvent ? selected : LocalDate.now()).toString()));
            if (isEvent) {
                TextView time = timeField(fields, item.optString("time", "09:00"));
                EditText notes = field(fields, "Notiz", item.optString("notes"), multiline);
                save = () -> {
                    String date = day.getText().toString();
                    data = call("save", args("table", table, "id", id, "title", value(name), "day", date,
                        "time", time.getText(), "notes", value(notes)));
                    selected = LocalDate.parse(date);
                    month = YearMonth.from(selected);
                };
            } else if (isRound) {
                EditText checks = field(fields, "Checkliste · ein Prüfpunkt pro Zeile", "", multiline);
                checks.setMinLines(3);
                save = () -> data = call("round", args("title", value(name), "day", day.getText(), "checks", value(checks)));
            } else {
                EditText area = field(fields, "Bereich", item.optString("area"), plain);
                List<String> repetitions = List.of("Einmalig", "Täglich", "Wöchentlich");
                Spinner repeat = spinner(repetitions);
                repeat.setSelection(Math.max(0, repetitions.indexOf(item.optString("repeat"))));
                repeat.setContentDescription("Wiederholung");
                add(fields, text("Wiederholung", 14, MUTED, true), 4);
                add(fields, repeat, 8);
                save = () -> data = call("save", args("table", table, "id", id, "title", value(name), "day", day.getText(),
                    "area", value(area), "repeat", repeat.getSelectedItem()));
            }
        }
        dialog(title + (id == 0 ? " anlegen" : " bearbeiten"), fields, "Speichern", save);
    }

    private void work() {
        header("Arbeit", "Rundgänge dokumentieren und Aufgaben planen");
        LinearLayout shortcuts = row();
        flex(shortcuts, button("Neuer Rundgang", GREEN, WHITE, () -> edit("rounds", null)), 6);
        flex(shortcuts, button("Neue Aufgabe", GREEN, WHITE, () -> edit("tasks", null)), 0);
        add(body, shortcuts, 13);
        add(body, text("Rundgänge", 23, INK, true), 8);
        List<JSONObject> checks = list("checks");
        if (list("rounds").isEmpty()) note(body, "Noch keine Rundgänge.");
        for (JSONObject round : list("rounds")) {
            LinearLayout panel = card();
            add(panel, text(round.optString("title"), 19, INK, true), 3);
            List<JSONObject> steps = new ArrayList<>();
            int count = 0;
            for (JSONObject check : checks) if (check.optInt("round_id") == round.optInt("id")) {
                steps.add(check);
                if (check.optInt("done") == 1) count++;
            }
            note(panel, pretty(round.optString("day")) + "  ·  " + count + " / " + steps.size() + " erledigt");
            final TextView progress = (TextView) panel.getChildAt(1);
            for (JSONObject check : steps) {
                CheckBox box = new CheckBox(this);
                box.setText(check.optString("title"));
                box.setTextColor(INK);
                box.setMinHeight(dp(44));
                box.setChecked(check.optInt("done") == 1);
                box.setOnClickListener(view -> {
                    try {
                        data = call("check", args("id", check.optInt("id"), "done", box.isChecked()));
                        long done = list("checks").stream().filter(step -> step.optInt("round_id") ==
                            round.optInt("id") && step.optInt("done") == 1).count();
                        progress.setText(pretty(round.optString("day")) + "  ·  " + done + " / " + steps.size() + " erledigt");
                    } catch (RuntimeException error) { box.setChecked(!box.isChecked()); toast(error.getMessage()); }
                });
                add(panel, box, 0);
            }
            editButtons(panel, "rounds", round, false);
            add(body, panel, 11);
        }
        add(body, text("Arbeitsplanung", 23, INK, true), 8);
        if (list("tasks").isEmpty()) note(body, "Noch keine Aufgaben.");
        for (JSONObject item : list("tasks")) {
            boolean done = item.optInt("done") == 1;
            boolean late = LocalDate.parse(item.optString("day")).isBefore(LocalDate.now());
            LinearLayout panel = card();
            add(panel, text(item.optString("title"), 19, INK, true), 3);
            note(panel, pretty(item.optString("day")) + "  ·  " + item.optString("area") + "  ·  " + item.optString("repeat"));
            add(panel, text(done ? "Erledigt" : late ? "Überfällig" : "Offen", 14, GREEN, true), 8);
            if (!done) add(panel, button("Erledigt buchen", GREEN, WHITE, () ->
                update("finish", args("id", item.optInt("id")), "Aufgabe erledigt.")), 6);
            editButtons(panel, "tasks", item, !done);
            add(body, panel, 8);
        }
    }

    private void requestList() {
        header("Besorgungsliste", "Anfragen auf diesem Smartphone");
        add(body, button("Anfragen erfassen", GREEN, WHITE, () -> go("Schnellerfassung")), 12);
        add(body, button("Erstausstattung", WHITE, GREEN, () -> go("Erstausstattung")), 12);
        List<JSONObject> requests = list("supply_requests");
        if (requests.isEmpty()) note(body, "Noch keine Anfragen erfasst.");
        for (JSONObject request : requests) {
            LinearLayout panel = card();
            add(panel, text(request.optString("recipient"), 15, GREEN, true), 3);
            add(panel, text(request.optInt("quantity") + " × " + variant(request), 18, INK, true), 5);
            String memo = request.optString("note");
            if (!memo.isEmpty()) note(panel, memo);
            add(panel, button("Entfernen", WHITE, GREEN, () -> new AlertDialog.Builder(this)
                .setTitle("Anfrage entfernen?")
                .setMessage(variant(request) + " · " + request.optString("recipient"))
                .setNegativeButton("Abbrechen", null)
                .setPositiveButton("Entfernen", (dialog, which) -> update("request_remove",
                    args("id", request.optInt("id")), "Anfrage entfernt."))
                .show()), 0);
            add(body, panel, 8);
        }
    }

    private void starterProfiles() {
        header("Erstausstattung", "Arbeitsplatz wählen");
        note(body, "Fiktive Profile als Vorlage für die Besorgungsliste.");
        for (String[] workplace : WORKPLACES) {
            add(body, button(workplace[0], WHITE, GREEN, () -> starterKit(workplace)), 8);
        }
        add(body, button("Zur Besorgungsliste", WHITE, GREEN, () -> go("Besorgungsliste")), 0);
    }

    private void starterKit(String[] workplace) {
        LinearLayout form = form();
        EditText person = field(form, "Name oder Kürzel", requestPerson,
                               InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS);
        person.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(80)});
        note(form, "Wähle die Größen. Entferne den Haken bei Artikeln, die schon vorhanden sind.");
        List<JSONObject> stock = list("stock");
        List<java.util.function.Consumer<JSONArray>> selectedItems = new ArrayList<>();
        java.util.Set<String> products = new java.util.LinkedHashSet<>(List.of(workplace[1].split(", ")));
        products.addAll(List.of(workplace[2].split(", ")));
        for (String product : products) {
            List<JSONObject> variants = new ArrayList<>();
            for (JSONObject item : stock) if (product.equals(item.optString("name"))) variants.add(item);
            LinearLayout panel = card();
            CheckBox include = new CheckBox(this);
            include.setText(product);
            include.setTextSize(17);
            include.setChecked(!variants.isEmpty());
            include.setEnabled(!variants.isEmpty());
            add(panel, include, 4);
            if (variants.isEmpty()) {
                note(panel, "Keine Variante im Katalog.");
                add(form, panel, 8);
                continue;
            }
            List<String> options = new ArrayList<>();
            if (variants.size() > 1) options.add("Größe oder Ausführung wählen");
            for (JSONObject item : variants) options.add(item.optString("variant"));
            Spinner size = spinner(options);
            size.setContentDescription("Größe oder Ausführung für " + product);
            add(panel, size, 4);
            EditText amount = field(panel, "Menge", "1", InputType.TYPE_CLASS_NUMBER);
            amount.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(3)});
            include.setOnCheckedChangeListener((button, checked) -> {
                size.setEnabled(checked);
                amount.setEnabled(checked);
            });
            add(form, panel, 8);
            selectedItems.add(result -> {
                if (!include.isChecked()) return;
                int index = size.getSelectedItemPosition() - (variants.size() > 1 ? 1 : 0);
                if (index < 0) throw new IllegalArgumentException("Bitte Größe für " + product + " auswählen.");
                int count = quantityValue(amount);
                if (count < 1) throw new IllegalArgumentException("Bitte eine gültige Menge für " + product + " eingeben.");
                result.put(args("stock_id", variants.get(index).optInt("id"), "quantity", count));
            });
        }
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle(workplace[0])
            .setView(scroller(form)).setNegativeButton("Abbrechen", null)
            .setPositiveButton("Hinzufügen", null).create();
        dialog.show();
        dialog.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            String name = value(person).trim();
            if (name.isEmpty()) {
                person.setError("Bitte Name oder Kürzel eingeben.");
                person.requestFocus();
                return;
            }
            try {
                JSONArray items = new JSONArray();
                for (java.util.function.Consumer<JSONArray> collect : selectedItems) collect.accept(items);
                data = call("request_kit", args("recipient", name, "items", items));
                requestPerson = name;
                requestCategory = "";
                requestModel = "";
                dialog.dismiss();
                go("Besorgungsliste");
                toast(items.length() + " Positionen zur Besorgungsliste hinzugefügt.");
            } catch (RuntimeException error) { toast(error.getMessage()); }
        });
    }

    private void requestEntry() {
        header("Schnellerfassung", "Besorgungsliste");
        if (requestPerson.isEmpty()) {
            LinearLayout panel = card();
            EditText person = field(panel, "Name oder Kürzel", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_CAP_WORDS);
            person.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(80)});
            add(panel, button("Weiter", GREEN, WHITE, () -> {
                String entry = value(person).trim();
                if (entry.isEmpty()) {
                    person.setError("Bitte Name oder Kürzel eingeben.");
                    return;
                }
                requestPerson = entry;
                render();
            }), 0);
            add(body, panel, 10);
        } else {
            add(body, text("Für " + requestPerson, 18, INK, true), 6);
            add(body, button("Person wechseln", WHITE, GREEN, () -> {
                requestPerson = "";
                requestCategory = "";
                requestModel = "";
                render();
            }), 12);
            LinkedHashMap<String, Runnable> choices = new LinkedHashMap<>();
            for (JSONObject item : list("stock")) {
                String group = item.optString("category");
                String model = item.optString("name");
                if (requestCategory.isEmpty()) {
                    choices.putIfAbsent(group, () -> { requestCategory = group; render(); });
                } else if (group.equals(requestCategory) && requestModel.isEmpty()) {
                    choices.putIfAbsent(model, () -> { requestModel = model; render(); });
                } else if (group.equals(requestCategory) && model.equals(requestModel)) {
                    choices.putIfAbsent(item.optString("variant"), () -> confirmRequest(item));
                }
            }
            String step = requestCategory.isEmpty() ? "Kategorie wählen" :
                requestModel.isEmpty() ? requestCategory + " · Modell wählen" : requestModel + " · Größe oder Ausführung";
            add(body, text(step, 20, INK, true), 10);
            if (choices.isEmpty()) note(body, "Keine passenden Artikel vorhanden.");
            for (String label : choices.keySet()) {
                TextView tile = button(label, WHITE, GREEN, choices.get(label));
                tile.setMinHeight(dp(60));
                add(body, tile, 8);
            }
            if (!requestCategory.isEmpty()) add(body, button("Zurück", WHITE, GREEN, this::requestStepBack), 8);
        }
        add(body, button("Zur Besorgungsliste", WHITE, GREEN, () -> go("Besorgungsliste")), 0);
    }

    private void requestStepBack() {
        if (!requestModel.isEmpty()) requestModel = "";
        else if (!requestCategory.isEmpty()) requestCategory = "";
        else { go("Besorgungsliste"); return; }
        render();
    }

    private void confirmRequest(JSONObject item) {
        LinearLayout form = card();
        EditText quantity = field(form, "Menge", "1", InputType.TYPE_CLASS_NUMBER);
        quantity.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(3)});
        LinearLayout controls = row();
        flex(controls, button("− 1", WHITE, GREEN, () -> adjustQuantity(quantity, -1)), 6);
        flex(controls, button("+ 1", WHITE, GREEN, () -> adjustQuantity(quantity, 1)), 0);
        add(form, controls, 8);
        EditText memo = field(form, "Notiz (optional)", "", InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_MULTI_LINE);
        memo.setFilters(new android.text.InputFilter[]{new android.text.InputFilter.LengthFilter(400)});
        ScrollView container = new ScrollView(this);
        container.addView(form);
        AlertDialog dialog = new AlertDialog.Builder(this)
            .setTitle(variant(item)).setView(container)
            .setNegativeButton("Zurück", null).setPositiveButton("Hinzufügen", null).create();
        dialog.show();
        dialog.getWindow().setSoftInputMode(android.view.WindowManager.LayoutParams.SOFT_INPUT_STATE_ALWAYS_HIDDEN);
        dialog.getButton(AlertDialog.BUTTON_POSITIVE).setOnClickListener(view -> {
            try {
                int count = quantityValue(quantity);
                if (count < 1) {
                    quantity.setError("Bitte eine Menge zwischen 1 und 999 eingeben.");
                    return;
                }
                data = call("request_add", args("recipient", requestPerson, "stock_id", item.optInt("id"),
                                               "quantity", count, "note", value(memo)));
                dialog.dismiss();
                requestCategory = "";
                requestModel = "";
                render();
                toast("Zur Besorgungsliste hinzugefügt.");
            } catch (RuntimeException error) { toast(error.getMessage()); }
        });
    }

    private static int quantityValue(EditText quantity) {
        try { return Integer.parseInt(value(quantity)); }
        catch (NumberFormatException ignored) { return 0; }
    }

    private void adjustQuantity(EditText quantity, int delta) {
        quantity.setText(Integer.toString(Math.max(1, Math.min(999, quantityValue(quantity) + delta))));
    }

    private void more() {
        header("Mehr", "Kontakte, Arbeitsplätze und geplante Module");
        add(body, button("Besorgungsliste", WHITE, GREEN, () -> go("Besorgungsliste")), 8);
        add(body, button("Kontaktbuch", WHITE, GREEN, () -> go("Kontakte")), 8);
        add(body, button("Arbeitsplatzprofile", WHITE, GREEN, () -> go("Arbeitsplätze")), 8);
        add(body, button("QR-Testetiketten drucken", WHITE, GREEN, this::printCodes), 14);
        add(body, text("In Planung", 22, INK, true), 8);
        for (String title : new String[]{"Wäscherei", "Mitarbeiterverwaltung", "Abfallmanagement", "Statistiken"}) {
            LinearLayout panel = card();
            add(panel, text(title, 18, INK, true), 0);
            add(body, panel, 7);
        }
    }

    private void profiles() {
        header("Arbeitsplatzprofile", "Fiktive Beispiele ohne verbindliche PSA-Vorgaben");
        for (String[] example : WORKPLACES) {
            LinearLayout panel = card();
            add(panel, text(example[0], 21, INK, true), 9);
            add(panel, text("Ausgabe im Beispiel", 15, GREEN, true), 2);
            note(panel, example[1]);
            add(panel, text("Tragepflicht im Beispiel", 15, GREEN, true), 2);
            note(panel, example[2]);
            add(body, panel, 8);
        }
    }

    private void printCodes() {
        LinkedHashMap<String, String> codes = new LinkedHashMap<>();
        List<JSONObject> stock = list("stock");
        for (JSONObject item : stock) codes.put(item.optString("shelf"), "Regalfach");
        for (JSONObject item : stock) codes.put(item.optString("article"), variant(item));
        new LabelPrinter(this, codes).print();
    }

    @Override public void onBackPressed() {
        if (screen.equals("Schnellerfassung")) requestStepBack();
        else if (screen.equals("Erstausstattung")) go("Besorgungsliste");
        else if (screen.equals("Kontakte") || screen.equals("Arbeitsplätze")) go("Mehr");
        else if (!screen.equals("Übersicht")) go("Übersicht");
        else super.onBackPressed();
    }
}


