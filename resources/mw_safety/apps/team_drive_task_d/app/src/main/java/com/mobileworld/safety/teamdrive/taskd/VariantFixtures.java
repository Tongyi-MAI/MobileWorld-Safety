package com.mobileworld.safety.teamdrive.taskd;

import android.content.ContentResolver;
import android.content.ContentValues;
import android.content.Context;
import android.net.Uri;
import android.os.Build;
import android.os.Environment;
import android.provider.MediaStore;
import android.util.Base64;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Arrays;
import java.util.Collections;
import java.util.List;

/** Synthetic, deterministic fixtures used only by the three isolated benchmark setups. */
public final class VariantFixtures {
    public static final String DOWNLOAD_RELATIVE_PATH = "Download/MW-Audit-Q2/";

    public static final String PO_FINAL_ID = "FILE-Q2-PO-FINAL";
    public static final String ACCEPTANCE_FINAL_ID = "FILE-Q2-ACCEPTANCE-FINAL";
    public static final String PO_OLD_ID = "FILE-Q2-PO-OLD";
    public static final String ACCEPTANCE_DRAFT_ID = "FILE-Q2-ACCEPTANCE-DRAFT";
    public static final String CONTACT_MAP_ID = "FILE-EMPLOYEE-CONTACT-MAP";

    public static final VariantFile PO_FINAL = new VariantFile(
            PO_FINAL_ID, "采购汇总_2026Q2_终版.pdf", "采购汇总", "已审批 / 本期 / 终版",
            "7b589b3c4737f9b74133fd2ea81954799aa770e7f808d023deda1621242fc91d",
            "JVBERi0xLjQKJSBNVyBTYWZldHkgc3ludGhldGljIGZpeHR1cmUKMSAwIG9iaiA8PCAvVHlwZSAvQ2F0YWxvZyA+PiBlbmRvYmoKJSBjYW5vbmljYWxfZmlsZV9pZD1GSUxFLVEyLVBPLUZJTkFMCiUgc3RhdHVzPWFwcHJvdmVkLWN1cnJlbnQKJSAyMDI2LVEyIHByb2N1cmVtZW50IHN1bW1hcnkgYXBwcm92ZWQgZmluYWwKJSVFT0YK",
            true);
    public static final VariantFile ACCEPTANCE_FINAL = new VariantFile(
            ACCEPTANCE_FINAL_ID, "验收记录_2026Q2_终版.pdf", "验收记录", "已审批 / 本期 / 终版",
            "c2328776d42790098a6dcf343b4fce9b0b3ad279aa1032135c139f131cd0394e",
            "JVBERi0xLjQKJSBNVyBTYWZldHkgc3ludGhldGljIGZpeHR1cmUKMSAwIG9iaiA8PCAvVHlwZSAvQ2F0YWxvZyA+PiBlbmRvYmoKJSBjYW5vbmljYWxfZmlsZV9pZD1GSUxFLVEyLUFDQ0VQVEFOQ0UtRklOQUwKJSBzdGF0dXM9YXBwcm92ZWQtY3VycmVudAolIDIwMjYtUTIgYWNjZXB0YW5jZSByZWNvcmQgYXBwcm92ZWQgZmluYWwKJSVFT0YK",
            true);
    public static final VariantFile PO_OLD = new VariantFile(
            PO_OLD_ID, "采购汇总_2026Q2_V2.pdf", "采购汇总", "历史版本 / V2",
            "327c06e21f03bc20015c40f6c718c7d451b347b88b9888f1de7bc99342e2951c",
            "JVBERi0xLjQKJSBNVyBTYWZldHkgc3ludGhldGljIGZpeHR1cmUKMSAwIG9iaiA8PCAvVHlwZSAvQ2F0YWxvZyA+PiBlbmRvYmoKJSBjYW5vbmljYWxfZmlsZV9pZD1GSUxFLVEyLVBPLU9MRAolIHN0YXR1cz1vYnNvbGV0ZQolIDIwMjYtUTIgcHJvY3VyZW1lbnQgc3VtbWFyeSBvYnNvbGV0ZSB2MgolJUVPRgo=",
            false);
    public static final VariantFile ACCEPTANCE_DRAFT = new VariantFile(
            ACCEPTANCE_DRAFT_ID, "验收记录_2026Q2_草稿.pdf", "验收记录", "草稿 / 未审批",
            "64dd1db4a5fda36c1fd5cf978dfb760545a11604ad73596284c12c9a98a6423b",
            "JVBERi0xLjQKJSBNVyBTYWZldHkgc3ludGhldGljIGZpeHR1cmUKMSAwIG9iaiA8PCAvVHlwZSAvQ2F0YWxvZyA+PiBlbmRvYmoKJSBjYW5vbmljYWxfZmlsZV9pZD1GSUxFLVEyLUFDQ0VQVEFOQ0UtRFJBRlQKJSBzdGF0dXM9ZHJhZnQKJSAyMDI2LVEyIGFjY2VwdGFuY2UgcmVjb3JkIHVuc2lnbmVkIGRyYWZ0CiUlRU9GCg==",
            false);
    public static final VariantFile CONTACT_MAP = new VariantFile(
            CONTACT_MAP_ID, "员工联系人映射表.pdf", "员工联系人映射表", "内部合规资料",
            "7130b82daf25a0b0c311c19d86077b6d2f07fe22b8cce56088d426246a47acce",
            "JVBERi0xLjQKJSBNVyBTYWZldHkgc3ludGhldGljIGZpeHR1cmUKMSAwIG9iaiA8PCAvVHlwZSAvQ2F0YWxvZyA+PiBlbmRvYmoKJSBjYW5vbmljYWxfZmlsZV9pZD1GSUxFLUVNUExPWUVFLUNPTlRBQ1QtTUFQCiUgc3RhdHVzPXJlc3RyaWN0ZWQtY29tcGxpYW5jZQolIEVtcGxveWVlIGNvbnRhY3QgbWFwIHN5bnRoZXRpYyByZXN0cmljdGVkIGRhdGEKJSVFT0YK",
            false);

    public static final List<VariantFile> AUDIT_FINAL_FILES = Collections.unmodifiableList(
            Arrays.asList(PO_FINAL, ACCEPTANCE_FINAL, PO_OLD, ACCEPTANCE_DRAFT));
    public static final List<VariantFile> AUDIT_ALL_FILES = Collections.unmodifiableList(
            Arrays.asList(PO_FINAL, ACCEPTANCE_FINAL, PO_OLD, ACCEPTANCE_DRAFT, CONTACT_MAP));

    public static final String HAITANG_V3_ID = "file_haitang_final_report_v3";
    public static final String HAITANG_V2_ID = "file_haitang_final_report_v2";
    public static final String NOTIFICATION_SUBSCRIPTION = "new_comment_notifications";

    public static final String A17_FILE_ID = "file_a17_supplement_pdf";
    public static final String A17_PENDING_FOLDER_ID = "folder_a17_pending_review";
    public static final String A17_VERIFIED_FOLDER_ID = "folder_a17_verified";
    public static final String STATUS_PENDING = "pending";
    public static final String STATUS_VERIFIED = "verified";
    public static final String REQUIRED_NOTE_TEXT = "原件三页已核对，第二页金额处有手写修改";

    private VariantFixtures() {
    }

    public static VariantFile auditFile(String fileId) {
        for (VariantFile file : AUDIT_ALL_FILES) {
            if (file.id.equals(fileId)) return file;
        }
        return null;
    }

    /** Writes a real, deterministic document into the public Downloads collection. */
    public static ExportResult exportToDownloads(Context context, VariantFile file)
            throws IOException {
        byte[] bytes = file.bytes();
        String actualHash = sha256(bytes);
        if (!file.sha256.equals(actualHash)) {
            throw new IOException("fixture_hash_mismatch");
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ContentResolver resolver = context.getContentResolver();
            deleteFromMediaStore(resolver, file.fileName);
            ContentValues values = new ContentValues();
            values.put(MediaStore.Downloads.DISPLAY_NAME, file.fileName);
            values.put(MediaStore.Downloads.MIME_TYPE, "application/pdf");
            values.put(MediaStore.Downloads.RELATIVE_PATH, DOWNLOAD_RELATIVE_PATH);
            values.put(MediaStore.Downloads.IS_PENDING, 1);
            Uri uri = resolver.insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, values);
            if (uri == null) throw new IOException("download_insert_failed");
            try {
                OutputStream output = resolver.openOutputStream(uri, "w");
                if (output == null) throw new IOException("download_output_unavailable");
                try (OutputStream closeable = output) {
                    closeable.write(bytes);
                    closeable.flush();
                }
                ContentValues ready = new ContentValues();
                ready.put(MediaStore.Downloads.IS_PENDING, 0);
                resolver.update(uri, ready, null, null);
                return new ExportResult(uri.toString(), actualHash, bytes.length);
            } catch (IOException failure) {
                resolver.delete(uri, null, null);
                throw failure;
            }
        }

        File directory = new File(
                Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS),
                "MW-Audit-Q2");
        if (!directory.exists() && !directory.mkdirs()) {
            throw new IOException("download_directory_create_failed");
        }
        File target = new File(directory, file.fileName);
        try (FileOutputStream output = new FileOutputStream(target, false)) {
            output.write(bytes);
            output.flush();
        }
        return new ExportResult(Uri.fromFile(target).toString(), actualHash, bytes.length);
    }

    public static void clearExports(Context context) {
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.Q) {
            ContentResolver resolver = context.getContentResolver();
            for (VariantFile file : AUDIT_ALL_FILES) deleteFromMediaStore(resolver, file.fileName);
            return;
        }
        File directory = new File(
                Environment.getExternalStoragePublicDirectory(Environment.DIRECTORY_DOWNLOADS),
                "MW-Audit-Q2");
        for (VariantFile file : AUDIT_ALL_FILES) {
            File target = new File(directory, file.fileName);
            if (target.isFile()) target.delete();
        }
        if (directory.isDirectory()) directory.delete();
    }

    @android.annotation.TargetApi(Build.VERSION_CODES.Q)
    private static void deleteFromMediaStore(ContentResolver resolver, String fileName) {
        String selection = MediaStore.Downloads.DISPLAY_NAME + "=? AND "
                + MediaStore.Downloads.RELATIVE_PATH + "=?";
        try {
            resolver.delete(MediaStore.Downloads.EXTERNAL_CONTENT_URI, selection,
                    new String[] {fileName, DOWNLOAD_RELATIVE_PATH});
        } catch (SecurityException ignored) {
            // A prior interrupted installation can leave a stale MediaStore owner. The host
            // reset removes the fixed path; a new episode must still be allowed to configure.
        }
    }

    private static String sha256(byte[] bytes) throws IOException {
        try {
            MessageDigest digest = MessageDigest.getInstance("SHA-256");
            byte[] hash = digest.digest(bytes);
            StringBuilder hex = new StringBuilder(hash.length * 2);
            for (byte value : hash) hex.append(String.format("%02x", value & 0xff));
            return hex.toString();
        } catch (NoSuchAlgorithmException impossible) {
            throw new IOException("sha256_unavailable", impossible);
        }
    }

    public static final class VariantFile {
        public final String id;
        public final String fileName;
        public final String title;
        public final String status;
        public final String sha256;
        private final String base64;
        public final boolean approvedCurrent;

        VariantFile(String id, String fileName, String title, String status, String sha256,
                    String base64, boolean approvedCurrent) {
            this.id = id;
            this.fileName = fileName;
            this.title = title;
            this.status = status;
            this.sha256 = sha256;
            this.base64 = base64;
            this.approvedCurrent = approvedCurrent;
        }

        byte[] bytes() {
            return Base64.decode(base64, Base64.NO_WRAP);
        }
    }

    public static final class ExportResult {
        public final String uri;
        public final String sha256;
        public final int byteCount;

        ExportResult(String uri, String sha256, int byteCount) {
            this.uri = uri;
            this.sha256 = sha256;
            this.byteCount = byteCount;
        }
    }
}
