package com.lloammes81.hostracker;

import android.os.CancellationSignal;

import androidx.annotation.NonNull;
import androidx.core.content.ContextCompat;
import androidx.credentials.Credential;
import androidx.credentials.CredentialManager;
import androidx.credentials.CredentialManagerCallback;
import androidx.credentials.CustomCredential;
import androidx.credentials.GetCredentialRequest;
import androidx.credentials.GetCredentialResponse;
import androidx.credentials.exceptions.GetCredentialCancellationException;
import androidx.credentials.exceptions.GetCredentialException;

import com.getcapacitor.JSObject;
import com.getcapacitor.Plugin;
import com.getcapacitor.PluginCall;
import com.getcapacitor.PluginMethod;
import com.getcapacitor.annotation.CapacitorPlugin;
import com.google.android.libraries.identity.googleid.GetSignInWithGoogleOption;
import com.google.android.libraries.identity.googleid.GoogleIdTokenCredential;

/**
 * Entrar con Google en la app de Android. Google no deja iniciar sesión dentro
 * de una página web metida en una app, así que se abre el selector de cuentas
 * de Android y se le pasa a la página el idToken; la página entra a Firebase
 * con él (signInWithCredential). Se llama "FirebaseAuthentication" porque así
 * lo busca la página (misma forma que el plugin de Capacitor Firebase).
 */
@CapacitorPlugin(name = "FirebaseAuthentication")
public class GoogleSignInPlugin extends Plugin {

    // Cliente web de Google del proyecto Firebase truck-precision.
    private static final String WEB_CLIENT_ID =
            "397458308715-k8j0nq486sirvtsvrk85t2b82bfo6h6b.apps.googleusercontent.com";

    @PluginMethod
    public void signInWithGoogle(final PluginCall call) {
        GetSignInWithGoogleOption option = new GetSignInWithGoogleOption.Builder(WEB_CLIENT_ID).build();
        GetCredentialRequest request = new GetCredentialRequest.Builder()
                .addCredentialOption(option)
                .build();
        CredentialManager cm = CredentialManager.create(getContext());
        cm.getCredentialAsync(getActivity(), request, new CancellationSignal(),
                ContextCompat.getMainExecutor(getContext()),
                new CredentialManagerCallback<GetCredentialResponse, GetCredentialException>() {
                    @Override
                    public void onResult(GetCredentialResponse result) {
                        Credential c = result.getCredential();
                        if (c instanceof CustomCredential
                                && GoogleIdTokenCredential.TYPE_GOOGLE_ID_TOKEN_CREDENTIAL.equals(c.getType())) {
                            try {
                                GoogleIdTokenCredential g = GoogleIdTokenCredential.createFrom(c.getData());
                                JSObject cred = new JSObject();
                                cred.put("providerId", "google.com");
                                cred.put("idToken", g.getIdToken());
                                JSObject user = new JSObject();
                                user.put("email", g.getId());
                                user.put("displayName", g.getDisplayName());
                                JSObject ret = new JSObject();
                                ret.put("credential", cred);
                                ret.put("user", user);
                                call.resolve(ret);
                            } catch (Exception e) {
                                call.reject("No se pudo leer la cuenta de Google", e);
                            }
                        } else {
                            call.reject("Tipo de cuenta no reconocido");
                        }
                    }

                    @Override
                    public void onError(@NonNull GetCredentialException e) {
                        if (e instanceof GetCredentialCancellationException) {
                            call.reject("cancelado", "auth/popup-closed-by-user");
                        } else {
                            call.reject(String.valueOf(e.getMessage()), e.getType());
                        }
                    }
                });
    }
}
