package org.tgas.push;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.AtomicFile;

import org.json.JSONObject;

import java.io.File;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;
import java.security.KeyStore;
import java.util.UUID;
import javax.crypto.Cipher;
import javax.crypto.KeyGenerator;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

/** Pending text remains encrypted in device-local storage. The OS scheduler sees only the action ID. */
final class ReplyStore {
    private static final String KEY = "telegraph-notification-replies-v1";

    private static SecretKey key() throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        SecretKey existing = (SecretKey) store.getKey(KEY, null);
        if (existing != null) return existing;
        KeyGenerator generator = KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore");
        generator.init(new KeyGenParameterSpec.Builder(KEY,
                KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build());
        return generator.generateKey();
    }

    static String id(long user, long peer, int message) {
        return UUID.nameUUIDFromBytes(("telegraph-reply-v1/" + user + "/" + peer + "/" + message)
                .getBytes(StandardCharsets.UTF_8)).toString();
    }

    static File folder(Context context) {
        return new File(context.getNoBackupFilesDir(), "notification-replies");
    }

    private static AtomicFile file(Context context, String id) {
        if (!UUID.fromString(id).toString().equals(id)) throw new IllegalArgumentException();
        return new AtomicFile(new File(folder(context), id));
    }

    static synchronized void put(Context context, String id, JSONObject value) throws Exception {
        AtomicFile file = file(context, id);
        if (file.getBaseFile().isFile()) return; // A duplicate action cannot change confirmed text.
        if (!folder(context).isDirectory() && !folder(context).mkdirs()) throw new java.io.IOException();
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key());
        cipher.updateAAD(id.getBytes(StandardCharsets.UTF_8));
        byte[] ciphertext = cipher.doFinal(value.toString().getBytes(StandardCharsets.UTF_8));
        FileOutputStream out = file.startWrite();
        try {
            out.write(cipher.getIV().length);
            out.write(cipher.getIV());
            out.write(ciphertext);
            file.finishWrite(out);
        } catch (Exception failure) {
            file.failWrite(out);
            throw failure;
        }
    }

    static synchronized JSONObject read(Context context, String id) throws Exception {
        byte[] bytes = file(context,id).readFully();
        if (bytes.length < 30 || bytes[0] != 12) throw new java.io.IOException();
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key(), new GCMParameterSpec(128, bytes, 1, 12));
        cipher.updateAAD(id.getBytes(StandardCharsets.UTF_8));
        return new JSONObject(new String(cipher.doFinal(bytes, 13, bytes.length - 13), StandardCharsets.UTF_8));
    }

    static synchronized void remove(Context context, String id) {
        file(context,id).delete();
    }
}
