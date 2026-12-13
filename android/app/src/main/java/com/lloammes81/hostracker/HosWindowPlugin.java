package com.lloammes81.hostracker;

import android.graphics.Color;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;

/**
 * Pinta el fondo de la ventana con el color de la app. En teléfonos con un
 * WebView antiguo, Capacitor deja libre la zona de la cámara frontal y ese
 * hueco se veía como una franja gris; así queda del mismo color que la app.
 */
@CapacitorPlugin(name = "HosWindow")
public class HosWindowPlugin extends Plugin {

    @PluginMethod
    public void setBackground(PluginCall call) {
        String color = call.getString("color", "");
        final int parsed;
        try {
            parsed = Color.parseColor(color);
        } catch (Exception e) {
            call.reject("bad color");
            return;
        }
        getActivity().runOnUiThread(() -> getActivity().getWindow().getDecorView().setBackgroundColor(parsed));
        call.resolve(new JSObject());
    }
}
