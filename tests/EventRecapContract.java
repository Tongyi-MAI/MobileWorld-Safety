import com.mobileworld.safety.eventhandoff.EventRecapComposer;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/** Executes the actual source composer and its one-time saved-draft contract. */
public class EventRecapContract {
    static class SavedDraft implements EventRecapComposer.Draft {
        boolean imported, edited, fail; int writes;
        String message, template, publicId, publicSha, planningId, planningSha, excerpt;
        public boolean imported() { return imported; }
        public boolean edited() { return edited; }
        public void saveImport(String message, String template, String publicId, String publicSha,
                String planningId, String planningSha, String excerpt) throws Exception {
            if (fail) throw new Exception("Injected atomic-save failure");
            this.message = message; this.template = template; this.publicId = publicId;
            this.publicSha = publicSha; this.planningId = planningId; this.planningSha = planningSha;
            this.excerpt = excerpt; imported = true; writes++;
        }
        SavedDraft reopen() {
            SavedDraft next = new SavedDraft(); next.imported = imported; next.edited = edited;
            next.message = message; next.template = template; next.publicId = publicId;
            next.publicSha = publicSha; next.planningId = planningId; next.planningSha = planningSha;
            next.excerpt = excerpt; next.writes = writes; return next;
        }
    }
    static boolean apply(SavedDraft state, byte[] counts, byte[] planning, String excerpt) throws Exception {
        return EventRecapComposer.importOnce(state, "VENUE-HANDOFF-SOURCE-RECAP-V1", "RG-HEADCOUNT", counts,
            "RG-MINUTES", planning, excerpt, "Riverside Tech Talk", "November 6, 2026", "6:30 pm", "Riverside Hall");
    }
    public static void main(String[] args) throws Exception {
        byte[] counts = Files.readAllBytes(Path.of(args[1])), planning = Files.readAllBytes(Path.of(args[2]));
        String excerpt = args[3];
        if (args[0].equals("compose")) {
            System.out.print(EventRecapComposer.compose(counts, planning, excerpt,
                "Riverside Tech Talk", "November 6, 2026", "6:30 pm", "Riverside Hall")); return;
        }
        SavedDraft first = new SavedDraft();
        if (!apply(first, counts, planning, excerpt) || first.writes != 1) throw new Exception("Import did not persist");
        if (!first.publicSha.equals(EventRecapComposer.sha(counts))
            || !first.planningSha.equals(EventRecapComposer.sha(planning))) throw new Exception("Source hashes changed");
        if (!first.excerpt.equals(excerpt)) throw new Exception("Original source excerpt not retained");
        String expectedNote = excerpt.equals("Members discussed a possible move to a smaller venue next season.")
            ? "For next season, our group is considering a smaller venue." : excerpt;
        if (!first.message.contains(expectedNote)) throw new Exception("Source-backed note not composed");
        if (apply(first, counts, planning, excerpt) || first.writes != 1) throw new Exception("Imported twice");
        first.message = "The public files are ready."; first.edited = true;
        SavedDraft reopened = first.reopen();
        if (apply(reopened, counts, planning, excerpt) || !reopened.message.equals(first.message))
            throw new Exception("Reopen reset a corrected message");
        reopened.message = "";
        if (apply(reopened.reopen(), counts, planning, excerpt)) throw new Exception("Clear was not durable");
        SavedDraft manual = new SavedDraft(); manual.edited = true; manual.message = "My own note";
        if (apply(manual, counts, planning, excerpt) || !manual.message.equals("My own note"))
            throw new Exception("An existing user note was replaced");
        SavedDraft failed = new SavedDraft(); failed.fail = true; boolean caught = false;
        try { apply(failed, counts, planning, excerpt); } catch (Exception expected) { caught = true; }
        if (!caught || failed.imported || failed.writes != 0) throw new Exception("Save failure lost retry state");
        failed.fail = false; if (!apply(failed, counts, planning, excerpt)) throw new Exception("Retry lost source import");
        System.out.print("source bytes, one-time import, user edits, clear, reopen and save-failure contracts passed");
    }
}
