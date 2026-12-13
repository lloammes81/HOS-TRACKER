package com.lloammes81.hostracker;

import android.content.Context;
import android.content.SharedPreferences;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * Recibe desde la app web las horas que le quedan al conductor y las guarda
 * para que el widget de la pantalla de inicio las muestre.
 */
@CapacitorPlugin(name = "HosWidget")
public class HosWidgetPlugin extends Plugin {

    @PluginMethod
    public void update(PluginCall call) {
        Context ctx = getContext();
        SharedPreferences.Editor ed = ctx.getSharedPreferences(HosWidgetProvider.PREFS, Context.MODE_PRIVATE).edit();
        ed.putFloat("drive", (float) call.getDouble("drive", 11.0).doubleValue());
        ed.putFloat("shift", (float) call.getDouble("shift", 14.0).doubleValue());
        ed.putFloat("cycle", (float) call.getDouble("cycle", 70.0).doubleValue());
        ed.putBoolean("moving", call.getBoolean("moving", false));
        ed.putBoolean("shiftActive", call.getBoolean("shiftActive", false));
        ed.putLong("ts", System.currentTimeMillis());
        ed.apply();
        HosWidgetProvider.updateAll(ctx);
        call.resolve(new JSObject());
    }
}
