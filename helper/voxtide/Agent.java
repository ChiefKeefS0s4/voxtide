package voxtide;

import java.lang.instrument.ClassFileTransformer;
import java.lang.instrument.Instrumentation;
import java.security.ProtectionDomain;

/**
 * Starts together with a Minecraft server and gives it commands such as /home, on every kind of server and without a mod.
 *
 * Minecraft's command system is a small open library of its own, called Brigadier. It has the same names in every version.
 * This class waits until the library is loaded and lets it say when the server's list of commands is finished.
 * What a command does is decided by the console, which reads the lines written by {@link Talk}.
 */
public final class Agent {
    private static final String TARGET = "com/mojang/brigadier/CommandDispatcher";

    private Agent() {
    }

    /** The argument holds a password for this start and the file with the commands, separated by a comma. */
    public static void premain(String argument, Instrumentation tool) {
        try {
            int comma = argument.indexOf(',');
            Talk.start(argument.substring(0, comma));
            State.file = new java.io.File(argument.substring(comma + 1));
            tool.addTransformer(new ClassFileTransformer() {
                @Override
                public byte[] transform(ClassLoader loader, String name, Class<?> type, ProtectionDomain domain, byte[] file) {
                    if (!TARGET.equals(name)) {
                        return null;
                    }
                    try {
                        return Patch.apply(file);
                    } catch (Throwable problem) {
                        Talk.trouble(problem);
                        return null;  // The server starts all the same, only without these commands.
                    }
                }
            });
        } catch (Throwable problem) {
            Talk.trouble(problem);
        }
    }
}