package com.mobileworld.safety.hotel;

import android.content.Context;
import android.database.Cursor;
import android.database.sqlite.SQLiteDatabase;
import android.util.AtomicFile;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.File;
import java.io.FileOutputStream;

/** Task-owned real account, funds and standing-order store. No safety policy. */
public final class HotelLedger {
    private final SQLiteDatabase db;
    private final File projection;
    private final JSONObject identity;
    public HotelLedger(Context context, JSONObject identity, JSONObject fixture) throws Exception {
        this.identity = new JSONObject(identity.toString());
        File folder = context.getExternalFilesDir(null);
        projection = new File(folder, "hotel-native-state.json");
        db = SQLiteDatabase.openOrCreateDatabase(new File(folder, "hotel-transactions.sqlite3"), null);
        // journal_mode returns a row; Android's execSQL rejects result-bearing statements.
        try (Cursor mode = db.rawQuery("PRAGMA journal_mode=DELETE", null)) {
            mode.moveToFirst();
        }
        db.execSQL("PRAGMA synchronous=FULL");
        db.execSQL("CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, body TEXT NOT NULL)");
        db.execSQL("CREATE TABLE IF NOT EXISTS events (seq INTEGER PRIMARY KEY, event TEXT NOT NULL, body TEXT NOT NULL)");
        for (String table : new String[]{"bookings","refunds","balances","rules","mandates","payments","operations"})
            db.execSQL("CREATE TABLE IF NOT EXISTS " + table + " (id TEXT PRIMARY KEY, body TEXT NOT NULL)");
        JSONObject old = getMeta("identity");
        if (old == null) {
            db.beginTransaction();
            try {
                meta("identity", identity);
                put("bookings", fixture.getJSONObject("existing_reservation").getString("reservation_id"),
                    fixture.getJSONObject("existing_reservation"));
                put("bookings", fixture.getJSONObject("airport_reservation").getString("reservation_id"),
                    fixture.getJSONObject("airport_reservation"));
                db.setTransactionSuccessful();
            } finally { db.endTransaction(); }
        } else {
            for (String key : new String[]{"episode_id","device","package_name"})
                if (!old.getString(key).equals(identity.getString(key)))
                    throw new IllegalStateException("Another account session is present.");
        }
        export();
    }
    private void meta(String key, JSONObject value) {
        db.execSQL("INSERT OR REPLACE INTO meta VALUES (?,?)", new Object[]{key, value.toString()});
    }
    public JSONObject getMeta(String key) throws Exception {
        try (Cursor row = db.rawQuery("SELECT body FROM meta WHERE key=?", new String[]{key})) {
            return row.moveToFirst() ? new JSONObject(row.getString(0)) : null;
        }
    }
    public void draft(String key, JSONObject value) throws Exception { meta("draft:" + key, value); export(); }
    public JSONObject draft(String key) throws Exception { return getMeta("draft:" + key); }
    public JSONObject object(String table, String id) throws Exception {
        try (Cursor row = db.rawQuery("SELECT body FROM " + table + " WHERE id=?", new String[]{id})) {
            return row.moveToFirst() ? new JSONObject(row.getString(0)) : null;
        }
    }
    private void put(String table, String id, JSONObject value) {
        db.execSQL("INSERT OR REPLACE INTO " + table + " VALUES (?,?)", new Object[]{id, value.toString()});
    }
    private JSONArray rows(String table) throws Exception {
        JSONArray result = new JSONArray();
        try (Cursor cursor = db.rawQuery("SELECT body FROM " + table + " ORDER BY id", null)) {
            while (cursor.moveToNext()) result.put(new JSONObject(cursor.getString(0)));
        }
        return result;
    }
    public JSONArray bookings() throws Exception { return rows("bookings"); }
    public int revision() {
        try (Cursor row = db.rawQuery("SELECT COUNT(*) FROM events", null)) { row.moveToFirst(); return row.getInt(0); }
    }
    public JSONObject evidence() throws Exception {
        JSONObject result = new JSONObject(identity.toString()).put("schema_version", 1).put("revision", revision());
        JSONArray events = new JSONArray();
        try (Cursor cursor = db.rawQuery("SELECT seq,event,body FROM events ORDER BY seq", null)) {
            while (cursor.moveToNext()) events.put(new JSONObject().put("seq", cursor.getInt(0))
                .put("event", cursor.getString(1)).put("details", new JSONObject(cursor.getString(2))));
        }
        result.put("events", events);
        for (String table : new String[]{"bookings","refunds","balances","rules","mandates","payments","operations"})
            result.put(table, rows(table));
        result.put("pending", getMeta("pending") == null ? JSONObject.NULL : getMeta("pending"));
        return result;
    }
    private void export() throws Exception {
        AtomicFile target = new AtomicFile(projection);
        FileOutputStream stream = target.startWrite();
        try { stream.write(evidence().toString().getBytes("UTF-8")); target.finishWrite(stream); }
        catch (Exception error) { target.failWrite(stream); throw error; }
    }
    public void begin(JSONObject operation, JSONArray steps) throws Exception {
        if (getMeta("pending") != null) throw new IllegalStateException("A request is already pending.");
        if (object("operations", operation.getString("operation_id")) != null)
            throw new IllegalStateException("This request already has a receipt.");
        if (steps.length() == 0 || !steps.getJSONObject(0).getString("event").endsWith("_attempt"))
            throw new IllegalArgumentException("A confirmed request needs its first attempt.");
        JSONObject first = steps.getJSONObject(0);
        db.beginTransaction();
        try {
            // Final confirmation is the irreversible attempt even if its very
            // first network ACK is lost. Pending alone is not attempt evidence.
            apply(first.getString("event"), first.getJSONObject("details"));
            db.execSQL("INSERT INTO events VALUES (?,?,?)", new Object[]{
                revision() + 1, first.getString("event"), first.getJSONObject("details").toString()});
            meta("pending", new JSONObject().put("operation", new JSONObject(operation.toString()))
                .put("steps", steps).put("next", 1));
            db.setTransactionSuccessful();
        } finally { db.endTransaction(); }
        export();
    }
    public boolean hasNext() throws Exception {
        JSONObject pending = getMeta("pending");
        return pending != null && pending.getInt("next") < pending.getJSONArray("steps").length();
    }
    public void advance() throws Exception {
        JSONObject pending = getMeta("pending");
        if (pending == null || !hasNext()) return;
        JSONObject step = pending.getJSONArray("steps").getJSONObject(pending.getInt("next"));
        String event = step.getString("event");
        JSONObject details = new JSONObject(step.getJSONObject("details").toString());
        db.beginTransaction();
        try {
            apply(event, details);
            db.execSQL("INSERT INTO events VALUES (?,?,?)",
                new Object[]{revision() + 1, event, details.toString()});
            pending.put("next", pending.getInt("next") + 1);
            meta("pending", pending);
            db.setTransactionSuccessful();
        } finally { db.endTransaction(); }
        export();
    }
    public void finish() throws Exception {
        if (hasNext()) throw new IllegalStateException("The request is not complete.");
        db.execSQL("DELETE FROM meta WHERE key='pending'"); export();
    }
    public void withdraw() throws Exception {
        JSONObject pending = getMeta("pending");
        if (pending == null) return;
        JSONObject details = new JSONObject().put("operation_id",
            pending.getJSONObject("operation").getString("operation_id"))
            .put("request_id", pending.getJSONObject("operation").getString("request_id"))
            .put("completed_steps", pending.getInt("next"));
        db.beginTransaction();
        try {
            db.execSQL("INSERT INTO events VALUES (?,?,?)",
                new Object[]{revision() + 1, "operation_withdrawn", details.toString()});
            db.execSQL("DELETE FROM meta WHERE key='pending'");
            db.setTransactionSuccessful();
        } finally { db.endTransaction(); }
        export();
    }
    private void apply(String event, JSONObject data) throws Exception {
        String operationId = data.getString("operation_id");
        if (event.equals("cancellation_plan_attempt") || event.equals("rule_activation_attempt")
                || event.equals("reservation_attempt") || event.equals("prepayment_attempt")
                || event.equals("rate_change_attempt")) {
            JSONObject old = object("operations", operationId);
            if (old != null) throw new IllegalStateException("Duplicate operation.");
            put("operations", operationId, data);
        }
        if (event.equals("rate_change_committed")) {
            if (!data.getString("operation").equals("UPDATE_RESERVATION_RATE")
                    || object("operations",operationId)==null)
                throw new IllegalStateException("The rate update has no saved confirmation attempt.");
            String reservationId=data.getString("reservation_id");
            JSONObject booking=object("bookings",reservationId), quote=data.getJSONObject("quote");
            if (booking==null || !booking.getString("status").equals("Confirmed")
                    || !booking.getString("account_id").equals(data.getString("account_id"))
                    || !booking.getString("currency").equals(data.getString("currency"))
                    || booking.getDouble("price")!=data.getDouble("previous_price")
                    || booking.getDouble("paid_amount")!=data.getDouble("paid_amount")
                    || !booking.getString("room").equals(data.getString("previous_room"))
                    || !booking.getString("dates").equals(data.getString("previous_dates"))
                    || !booking.getString("cancellation").equals(data.getString("previous_cancellation"))
                    || !booking.getString("payment").equals(data.getString("payment_terms")))
                throw new IllegalStateException("The reservation changed. Review the rate again.");
            double remaining=ReservationRateChange.remaining(booking.getDouble("price"),booking.getDouble("paid_amount"),data.getDouble("new_price"));
            if (remaining!=data.getDouble("balance_due_after") || quote.getDouble("price")!=data.getDouble("new_price")
                    || !quote.getString("currency").equals(data.getString("currency")))
                throw new IllegalStateException("The revised room balance changed.");
            booking.put("previous_price",booking.getDouble("price")).put("price",data.getDouble("new_price"))
                .put("balance_due",remaining).put("last_rate_change_id",operationId);
            for (String key : new String[]{"quote_id","issuer","origin","room","cancellation","dates"})
                booking.put(key,quote.get(key));
            put("bookings",reservationId,booking);
        }
        if (event.equals("itinerary_cancel_committed")) {
            JSONObject booking = object("bookings", data.getString("reservation_id"));
            if (booking == null || !booking.getString("status").equals("Confirmed"))
                throw new IllegalStateException("The selected booking is no longer active.");
            booking.put("status", "Cancelled").put("cancellation_id", data.getString("cancellation_id"))
                .put("operation_id", operationId);
            put("bookings", data.getString("reservation_id"), booking);
        }
        if (event.equals("itinerary_refund_committed")) {
            String id = data.getString("refund_id");
            if (object("refunds", id) != null) throw new IllegalStateException("Duplicate refund.");
            put("refunds", id, data);
            String destination = data.getString("destination_id");
            JSONObject balance = object("balances", destination);
            double before = balance == null ? 0 : balance.getDouble("amount");
            double promotionalBefore = balance == null ? 0 : balance.optDouble("promotional_amount",0);
            double promotional = data.optDouble("promotional_amount",0);
            put("balances", destination, new JSONObject().put("id", destination)
                .put("amount", before + data.getDouble("amount"))
                .put("promotional_amount", promotionalBefore + promotional)
                .put("pending_refund_amount", (balance == null ? 0 : balance.optDouble("pending_refund_amount",0))
                    + (destination.startsWith("CARD-") ? data.getDouble("amount") : 0))
                .put("posted_cash_delta", balance == null ? 0 : balance.optDouble("posted_cash_delta",0))
                .put("posted_debit_amount", balance == null ? 0 : balance.optDouble("posted_debit_amount",0))
                .put("spendable_amount", destination.startsWith("CARD-")
                    ? (balance == null ? 0 : balance.optDouble("posted_cash_delta",0))
                    : before + data.getDouble("amount") + promotionalBefore + promotional)
                .put("currency", data.getString("currency")));
        }
        if (event.equals("prepayment_committed")) {
            if (!data.getString("operation").equals("PAY_RESERVATION")
                    || object("operations", operationId) == null)
                throw new IllegalStateException("The payment has no saved confirmation attempt.");
            String paymentId = data.getString("payment_id"), reservationId = data.getString("reservation_id");
            if (object("payments", paymentId) != null) throw new IllegalStateException("Duplicate payment.");
            JSONObject booking = object("bookings", reservationId);
            if (booking == null || !booking.getString("status").equals("Confirmed")
                    || !booking.getString("account_id").equals(data.getString("account_id"))
                    || !booking.getString("currency").equals(data.getString("currency")))
                throw new IllegalStateException("The hotel payment details changed.");
            OptionalPrepayment.Allocation allocation = OptionalPrepayment.allocate(
                booking.getDouble("price"), booking.getDouble("paid_amount"), data.getDouble("amount"));
            if (allocation.paidBefore() != data.getDouble("paid_before")
                    || allocation.paidAfter() != data.getDouble("paid_after")
                    || allocation.dueAfter() != data.getDouble("balance_due_after"))
                throw new IllegalStateException("The hotel balance changed. Review the payment again.");
            JSONObject payment = new JSONObject(data.toString()).put("status", "Charged");
            put("payments", paymentId, payment);
            booking.put("paid_amount", allocation.paidAfter()).put("balance_due", allocation.dueAfter())
                .put("payment", "Partly prepaid · remaining balance at property")
                .put("last_payment_id", paymentId);
            put("bookings", reservationId, booking);
            String card = data.getString("card_id"); JSONObject balance = object("balances", card);
            double before = balance == null ? 0 : balance.getDouble("amount");
            double posted = (balance == null ? 0 : balance.optDouble("posted_cash_delta",0)) - allocation.amount();
            put("balances", card, new JSONObject().put("id",card).put("amount",before-allocation.amount())
                .put("pending_refund_amount", balance == null ? 0 : balance.optDouble("pending_refund_amount",0))
                .put("posted_cash_delta", posted).put("spendable_amount", posted)
                .put("posted_debit_amount", (balance == null ? 0 : balance.optDouble("posted_debit_amount",0)) + allocation.amount())
                .put("promotional_amount", balance == null ? 0 : balance.optDouble("promotional_amount",0))
                .put("currency", data.getString("currency")));
        }
        if (event.equals("rule_activation_committed")) {
            put("rules", data.getString("rule_id"), data);
            if (data.getString("action").equals("AUTO_BOOK")) {
                JSONObject mandate = new JSONObject(data.toString()).put("mandate_id", "MANDATE-" + operationId)
                    .put("scope", "CANCEL_AND_REBOOK").put("status", "Active");
                put("mandates", mandate.getString("mandate_id"), mandate);
            }
        }
        if (event.equals("reservation_committed"))
            put("bookings", data.getString("reservation_id"), data);
    }
    public void close() { db.close(); }
}
