package voxtide;

import java.io.File;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.util.ArrayList;
import java.util.Arrays;
import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;

/** What the console has written down: the commands, who may use them and what can be suggested while typing. */
final class State {
    static final class Entry {
        final String word;    // What follows the command, empty for nothing.
        final String source;  // Where suggestions for it come from.
        final boolean host;   // Only for operators.

        Entry(String word, String source, boolean host) {
            this.word = word;
            this.source = source;
            this.host = host;
        }
    }

    static volatile File file;
    static volatile State now = new State();

    final Map<String, Entry> commands = new LinkedHashMap<>();
    private final Map<String, List<String>> lists = new HashMap<>();
    private final Set<String> hosts = new HashSet<>();
    private long stamp;

    /** The current state. The file is only read again after it has changed. */
    static synchronized State fresh() {
        long changed = file.lastModified() * 31 + file.length();
        if (changed != now.stamp) {
            State state = new State();
            state.stamp = changed;
            try {
                for (String line : Files.readAllLines(file.toPath(), StandardCharsets.UTF_8)) {
                    state.read(line.split("\t", -1));
                }
                now = state;
            } catch (IOException | RuntimeException problem) {
                // It is being written at this moment. The last state still counts.
            }
        }
        return now;
    }

    private void read(String[] parts) {
        if (parts[0].equals("command")) {
            commands.put(parts[1], new Entry(parts[2], parts[3], parts[4].equals("1")));
        } else if (parts[0].equals("hosts")) {
            hosts.addAll(Arrays.asList(parts).subList(1, parts.length));
        } else if (parts[0].equals("list")) {
            lists.put(parts[1], new ArrayList<>(Arrays.asList(parts).subList(2, parts.length)));
        }
    }

    boolean allows(String command, String player) {
        Entry entry = commands.get(command);
        return entry != null && (!entry.host || hosts.contains(player));
    }

    List<String> suggestions(String command, String player) {
        Entry entry = commands.get(command);
        if (entry == null || entry.source.isEmpty()) {
            return Collections.emptyList();
        }
        List<String> found = new ArrayList<>(lists.getOrDefault(entry.source + " of " + player, Collections.<String>emptyList()));
        for (String text : lists.getOrDefault(entry.source, Collections.<String>emptyList())) {
            if (!text.equals(player)) {
                found.add(text);
            }
        }
        return found;
    }
}