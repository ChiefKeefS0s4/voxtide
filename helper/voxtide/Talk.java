package voxtide;

import java.io.FileDescriptor;
import java.io.FileOutputStream;
import java.nio.charset.StandardCharsets;

/** Writes single lines for the console. Minecraft's own log does not see them. */
final class Talk {
    private static final FileOutputStream OUT = new FileOutputStream(FileDescriptor.out);
    private static String password = "";

    private Talk() {
    }

    static void start(String given) {
        password = given;
    }

    static synchronized void tell(String... parts) {
        StringBuilder line = new StringBuilder("\u0001voxtide\t").append(password);
        for (String part : parts) {
            line.append('\t').append(part == null ? "" : part.replaceAll("[\\p{Cntrl}]+", " "));
        }
        try {
            OUT.write(line.append('\n').toString().getBytes(StandardCharsets.UTF_8));
            OUT.flush();
        } catch (java.io.IOException gone) {
            // Nobody listens any more.
        }
    }

    static void trouble(Throwable problem) {
        Throwable cause = problem;
        while (cause.getCause() != null) {
            cause = cause.getCause();
        }
        tell("trouble", cause.toString());
    }
}