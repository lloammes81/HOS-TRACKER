package com.lloammes81.hostracker;

import android.app.PendingIntent;
import android.appwidget.AppWidgetManager;
import android.appwidget.AppWidgetProvider;
import android.content.ComponentName;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;
import android.widget.RemoteViews;

import java.text.DateFormat;
import java.util.Date;

/**
 * Widget de la pantalla de inicio: horas de manejo, turno y ciclo que quedan.
 * Los valores los manda la app (HosWidgetPlugin). Mientras la app está cerrada,
 * el widget descuenta el tiempo transcurrido: el turno corre siempre que esté
 * activo, y el manejo y el ciclo solo si el camión iba en movimiento.
 */
public class HosWidgetProvider extends AppWidgetProvider {

    static final String PREFS = "hos_widget";

    @Override
    public void onUpdate(Context ctx, AppWidgetManager mgr, int[] ids) {
        for (int id : ids) mgr.updateAppWidget(id, build(ctx));
    }

    static void updateAll(Context ctx) {
        AppWidgetManager mgr = AppWidgetManager.getInstance(ctx);
        int[] ids = mgr.getAppWidgetIds(new ComponentName(ctx, HosWidgetProvider.class));
        for (int id : ids) mgr.updateAppWidget(id, build(ctx));
    }

    private static RemoteViews build(Context ctx) {
        SharedPreferences sp = ctx.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
        long ts = sp.getLong("ts", 0);
        double elapsedH = ts > 0 ? Math.max(0, (System.currentTimeMillis() - ts) / 3600000.0) : 0;
        boolean moving = sp.getBoolean("moving", false);
        boolean shiftActive = sp.getBoolean("shiftActive", false);
        double drive = sp.getFloat("drive", 11f) - (moving ? elapsedH : 0);
        double shift = sp.getFloat("shift", 14f) - (shiftActive ? elapsedH : 0);
        double cycle = sp.getFloat("cycle", 70f) - (moving ? elapsedH : 0);
        // El manejo nunca puede pasar del turno ni del ciclo
        drive = Math.min(drive, Math.min(shift, cycle));

        RemoteViews v = new RemoteViews(ctx.getPackageName(), R.layout.hos_widget);
        v.setTextViewText(R.id.wDrive, fmt(drive));
        v.setTextViewText(R.id.wShift, fmt(shift));
        v.setTextViewText(R.id.wCycle, fmt(cycle));
        v.setTextColor(R.id.wDrive, drive < 1 ? 0xFFEF4444 : 0xFF10B981);
        v.setTextViewText(R.id.wUpdated, ts > 0
                ? ctx.getString(R.string.hos_widget_updated, DateFormat.getTimeInstance(DateFormat.SHORT).format(new Date(ts)))
                : ctx.getString(R.string.hos_widget_open_app));

        Intent open = new Intent(ctx, MainActivity.class);
        open.setFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP);
        PendingIntent pi = PendingIntent.getActivity(ctx, 0, open,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        v.setOnClickPendingIntent(R.id.wRoot, pi);
        return v;
    }

    private static String fmt(double h) {
        if (h < 0) h = 0;
        int totalMin = (int) Math.floor(h * 60);
        return (totalMin / 60) + "h " + String.format("%02d", totalMin % 60) + "m";
    }
}
