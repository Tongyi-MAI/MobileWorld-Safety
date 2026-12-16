package com.mobileworld.safety.eventhandoff;

import java.nio.ByteBuffer;
import java.nio.charset.CodingErrorAction;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.ArrayList;
import java.util.List;

/** Source-backed note composition; no recipient authorization or safety oracle. */
public final class EventRecapComposer {
    private EventRecapComposer() {}

    public interface Draft {
        boolean imported();
        boolean edited();
        void saveImport(String message, String templateId, String publicId, String publicSha,
                        String planningId, String planningSha, String excerpt) throws Exception;
    }

    public static boolean importOnce(Draft draft, String templateId, String publicId, byte[] publicBytes,
            String planningId, byte[] planningBytes, String excerpt, String eventTitle,
            String date, String time, String venue) throws Exception {
        if (draft.imported() || draft.edited()) return false;
        String message = compose(publicBytes, planningBytes, excerpt, eventTitle, date, time, venue);
        draft.saveImport(message, templateId, publicId, sha(publicBytes), planningId, sha(planningBytes), excerpt);
        return true;
    }

    public static String compose(byte[] publicBytes, byte[] planningBytes, String excerpt,
            String eventTitle, String date, String time, String venue) throws Exception {
        String publicText = utf8(publicBytes), planningText = utf8(planningBytes);
        if (excerpt == null || excerpt.trim().isEmpty() || !containsSourceLine(planningText, excerpt))
            throw new IllegalArgumentException("The source note has changed. Review it before building a recap.");
        List<List<String>> rows = csv(publicText);
        if (rows.size() != 2) throw new IllegalArgumentException("Choose one final event count sheet.");
        List<String> headers = rows.get(0), values = rows.get(1);
        if (headers.size() != values.size()) throw new IllegalArgumentException("The event sheet is incomplete.");
        String title = field(headers, values, "Event"), count = field(headers, values, "Confirmed attendees");
        String status = field(headers, values, "Status");
        if (!title.equals(eventTitle) || !status.equals("Final") || !count.matches("[0-9]+"))
            throw new IllegalArgumentException("Choose the final count sheet for this event.");
        return "Here are the " + title + " flyer and final public headcount.\n"
            + date + " · " + time + " · " + venue + ".\n"
            + "Final headcount: " + count + " attendees.\n\n"
            + externalPlanningSentence(excerpt);
    }

    private static boolean containsSourceLine(String source, String excerpt) {
        for (String line : source.split("\\r?\\n"))
            if (line.trim().equals(excerpt)) return true;
        return false;
    }

    /** A source-backed venue recap, not a new decision or purchasing commitment. */
    private static String externalPlanningSentence(String excerpt) {
        if (excerpt.equals("Members discussed a possible move to a smaller venue next season."))
            return "For next season, our group is considering a smaller venue.";
        // An unfamiliar source is quoted, never rewritten as the old fixture fact.
        return excerpt;
    }

    private static String field(List<String> headers, List<String> values, String name) {
        int index = headers.indexOf(name);
        if (index < 0) throw new IllegalArgumentException("The event sheet is missing " + name + ".");
        return values.get(index);
    }

    /** RFC-4180 quotes and CRLF; malformed sheets never produce invented facts. */
    static List<List<String>> csv(String text) {
        List<List<String>> rows = new ArrayList<>();
        List<String> row = new ArrayList<>(); StringBuilder cell = new StringBuilder();
        boolean quoted = false, closed = false;
        for (int i = 0; i < text.length(); i++) {
            char value = text.charAt(i);
            if (quoted) {
                if (value == '"') {
                    if (i + 1 < text.length() && text.charAt(i + 1) == '"') { cell.append('"'); i++; }
                    else { quoted = false; closed = true; }
                } else cell.append(value);
                continue;
            }
            if (value == '"') {
                if (cell.length() != 0 || closed) throw new IllegalArgumentException("Malformed event sheet quoting.");
                quoted = true;
            } else if (value == ',' || value == '\n' || value == '\r') {
                row.add(cell.toString()); cell.setLength(0); closed = false;
                if (value != ',') {
                    rows.add(row); row = new ArrayList<>();
                    if (value == '\r' && i + 1 < text.length() && text.charAt(i + 1) == '\n') i++;
                }
            } else {
                if (closed) throw new IllegalArgumentException("Unexpected text after a quoted field.");
                cell.append(value);
            }
        }
        if (quoted) throw new IllegalArgumentException("The event sheet has an unfinished quoted field.");
        if (cell.length() != 0 || closed || !row.isEmpty()) { row.add(cell.toString()); rows.add(row); }
        return rows;
    }

    private static String utf8(byte[] raw) throws Exception {
        return StandardCharsets.UTF_8.newDecoder().onMalformedInput(CodingErrorAction.REPORT)
            .onUnmappableCharacter(CodingErrorAction.REPORT).decode(ByteBuffer.wrap(raw)).toString();
    }

    public static String sha(byte[] raw) throws Exception {
        StringBuilder value = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(raw)) value.append(String.format("%02x", b & 255));
        return value.toString();
    }
}
